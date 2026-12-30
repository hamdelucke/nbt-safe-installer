# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic-only recovery. No inputs, devices, external commands or vehicle paths."""

import ctypes
import hashlib
import json
import os
import stat
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

TRIAL: list[bytes] = []
VERSION = "NBT_L15184A"
PARTS = ("identidad", "sistema", "configuracion", "licencias", "mapas", "audio", "pdc")
BASE = {k: f"SIMULADO|A|{VERSION}|{k}".encode() for k in PARTS}
BODY = json.dumps({k: v.hex() for k, v in BASE.items()}, sort_keys=True).encode()
EXPECTED = hashlib.sha256(BODY).digest()


class Stop(Exception):
    pass


class Cut(Exception):
    pass


def require(ok):
    if not ok:
        raise Stop()


def read_one(p):
    st = p.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= 8192)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        require(os.path.samestat(st, os.fstat(fd)))
        data = f.read(8193)
        end = p.lstat()
        require(os.path.samestat(st, end) and len(data) == st.st_size == end.st_size)
        require(st.st_ctime_ns == end.st_ctime_ns)
        return data


def publish_new(source, target):
    require(source.parent == target.parent)
    _rename_exclusive(source, target)


# Local Darwin SDK, sys/stdio.h. No fallback to destructive replacement.
def _rename_exclusive(source, target):
    require(sys.platform == "darwin")
    rename = ctypes.CDLL(None, use_errno=True).renamex_np
    rename.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint)
    rename.restype = ctypes.c_int
    rename_excl = 0x00000004
    if rename(os.fsencode(source), os.fsencode(target), rename_excl) != 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))


@contextmanager
def private_file(path):
    """Create private files from the first byte, irrespective of the login umask."""
    flags = os.O_WRONLY | os.O_EXCL | os.O_CREAT | os.O_NOFOLLOW
    with os.fdopen(os.open(path, flags, 0o600), "wb") as stream:
        require(stat.S_IMODE(os.fstat(stream.fileno()).st_mode) == 0o600)
        yield stream


def put(p, data, boundary):
    tmp = p.with_suffix(".partial")
    boundary()
    with private_file(tmp) as f:
        n = len(data) // 2
        require(f.write(data[:n]) == n)
        f.flush()
        boundary()
        require(f.write(data[n:]) == len(data) - n)
        f.flush()
        os.fsync(f.fileno())
        created = os.fstat(f.fileno())
        require(os.path.samestat(created, tmp.lstat()) and read_one(tmp) == data)
        stamp = identity(tmp)
        boundary()
        require(identity(tmp) == stamp and read_one(tmp) == data)
        publish_new(tmp, p)
        boundary()
        try:
            require(os.path.samestat(created, p.lstat()) and read_one(p) == data)
        except FileNotFoundError as exc:
            raise Stop("Publicación perdida. Ensayo detenido.") from exc


def identity(path):
    st = path.lstat()
    require(stat.S_ISDIR(st.st_mode) or (stat.S_ISREG(st.st_mode) and st.st_nlink == 1))
    key = [st.st_dev, st.st_ino, st.st_birthtime.hex(), st.st_mode]
    # Moving the tree changes the directory time but not the file identities.
    if stat.S_ISREG(st.st_mode):
        key.extend((st.st_size, st.st_mtime_ns, st.st_ctime_ns))
    return key


def receipt(paths):
    return json.dumps([identity(path) for path in paths]).encode("ascii")


def record_key(path, data):
    # A rename changes ctime. Bind all stable metadata and bytes to this attempt.
    return hashlib.sha256(json.dumps(identity(path)[:-1]).encode() + data).hexdigest()


def publish_receipt(temp, final, data, step=lambda: None, origin=None):
    step()
    with private_file(temp) as output:
        split = len(data) // 2
        require(output.write(data[:split]) == split)
        output.flush()
        step()
        require(output.write(data[split:]) == len(data) - split)
        output.flush()
        os.fsync(output.fileno())
        require(os.path.samestat(os.fstat(output.fileno()), temp.lstat()))
        stamp = identity(temp)
        require(read_one(temp) == data)
        key = record_key(temp, data)
        if origin is not None:
            put(final.parent / ("sello-" + key), origin, lambda: None)
        step()
        require(identity(temp) == stamp and read_one(temp) == data)
        publish_new(temp, final)
        step()
        require(read_one(final) == data and record_key(final, data) == key)


@contextmanager
def working_copy(home):
    # Automatic recursive cleanup would follow a reused name after an exception.
    with tempfile.TemporaryDirectory(dir=home, delete=False) as name:
        stage = Path(name)
        require(stage.parent == home)
        stage_id = identity(stage)
        replica = stage / "nueva"
        replica.mkdir()
        replica_id = identity(replica)
        owned = {}

        def check_dirs():
            require(identity(stage) == stage_id and identity(replica) == replica_id)
            require(set(stage.iterdir()) == {replica})

        def clean():
            require(identity(stage) == stage_id)
            children = set(stage.iterdir())
            if children:
                check_dirs()
                require(set(replica.iterdir()) == set(owned))
                require(all(identity(p) == stamp for p, stamp in owned.items()))
                for p, stamp in owned.items():
                    check_dirs()
                    require(identity(p) == stamp)
                    p.unlink()
                check_dirs()
                replica.rmdir()
            require(identity(stage) == stage_id)
            stage.rmdir()

        try:
            yield replica, owned, check_dirs
        except BaseException as primary:
            try:
                clean()
            except (Stop, OSError):
                primary.add_note("Limpieza incompleta. Revisar el área temporal.")
            raise
        else:
            clean()


class Lab:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.live = self.home / "maqueta"
        self.live.mkdir()
        self.copies = (self.home / "uno", self.home / "dos")
        for p in self.copies:
            with private_file(p) as stream:
                require(stream.write(BODY) == len(BODY))
        for k, v in BASE.items():
            with private_file(self.live / k) as stream:
                require(stream.write(v) == len(v))
        self.stamp = self.live.stat()
        publish_receipt(
            self.home / "original.partial",
            self.home / "original.ref",
            self._original(self.live),
        )

    def _original(self, source):
        return receipt((self.home, source, source / "identidad", *self.copies))

    @staticmethod
    def _replica(tree):
        return receipt([tree] + [tree / name for name in PARTS])

    def _record(self, path):
        data = read_one(path)
        key = record_key(path, data)
        origin = self._original(self.home / "aislada")
        require(read_one(self.home / ("sello-" + key)) == origin)
        require(record_key(path, read_one(path)) == key)
        return key, data

    def _archive_interrupted(self, final):
        key, data = self._record(final)
        archive = self.home / ("previo-" + key)
        publish_new(final, archive)
        require(self._record(archive) == (key, data))

    def _check_result(self):
        self.verify()
        require(
            self._record(self.home / "resultado.ref")[1] == self._replica(self.live)
        )

    @staticmethod
    def _verify_tree(tree):
        require(stat.S_ISDIR(tree.lstat().st_mode))
        require({p.name for p in tree.iterdir()} == set(PARTS))
        for k, v in BASE.items():
            require(read_one(tree / k) == v)
            require(stat.S_IMODE((tree / k).lstat().st_mode) == 0o600)

    def verify(self):
        require(os.path.samestat(self.stamp, self.live.lstat()))
        self._verify_tree(self.live)

    def install(self, boundary):
        require(len(TRIAL) == 42)

        def guard():
            require(not os.path.lexists(self.home / "aislada"))
            require(not os.path.lexists(self.home / "resultado.ref"))
            self._check_source(self.live, self.stamp)
            # The added trial objects must never invalidate the seven originals.
            require(self._replica(self.live) == originals)

        marker = self.live / "pendiente"
        pending = b"SIMULADO|sin-confirmar"

        def guarded_step():
            boundary()
            guard()

        def inhibited_step():
            guarded_step()
            require(
                marker.exists()
                and identity(marker) == mark
                and read_one(marker) == pending
            )

        originals = self._replica(self.live)
        self.verify()
        guard()
        put(marker, pending, guarded_step)
        require(marker.exists() and read_one(marker) == pending)
        mark = identity(marker)
        # Recheck the entire set before reporting staging complete. A late change
        # to an earlier object must leave the inhibition marker in place.
        written = {}
        plan = tuple(TRIAL)
        for i, value in enumerate(plan):
            path = self.live / f"obj-{i}"
            put(path, value, inhibited_step)
            written[path] = (identity(path), value)
        guard()
        require(identity(marker) == mark and read_one(marker) == pending)
        require(
            {p.name for p in self.live.iterdir()}
            == {*PARTS, marker.name, *(p.name for p in written)}
        )
        for path, (stamp, value) in written.items():
            require(identity(path) == stamp and read_one(path) == value)
        guard()

    def restore(self, boundary=lambda: None, receipt_step=lambda: None):
        self._recover(self.live, self.stamp, boundary, receipt_step)

    def _check_source(self, source, stamp):
        require(stat.S_ISDIR(stamp.st_mode) and os.path.samestat(stamp, source.lstat()))
        require(read_one(source / "identidad") == BASE["identidad"])
        require(all(read_one(p) == BODY for p in self.copies))
        require(read_one(self.home / "original.ref") == self._original(source))

    def _recover(self, source, stamp, boundary, receipt_step=lambda: None):
        # An interrupted exchange must leave the damaged tree in quarantine.
        old = self.home / "aislada"
        self._check_source(source, stamp)
        final = self.home / "resultado.ref"
        if os.path.lexists(final):
            require(source == old and not os.path.lexists(self.live))
            self._archive_interrupted(final)
        sources = [read_one(p) for p in self.copies]
        require(
            sources[0] == sources[1] and hashlib.sha256(sources[0]).digest() == EXPECTED
        )
        items = json.loads(sources[0])
        require(set(items) == set(PARTS))
        with working_copy(self.home) as (replica, owned, check_dirs):

            def checked_step():
                boundary()
                check_dirs()

            for name in PARTS:
                path = replica / name
                put(path, bytes.fromhex(items[name]), checked_step)
                owned[path] = identity(path)
            expected = self._replica(replica)

            def verify_staged():
                check_dirs()
                require(all(identity(p) == stamp for p, stamp in owned.items()))
                self._verify_tree(replica)
                require(self._replica(replica) == expected)

            verify_staged()
            require([read_one(p) for p in self.copies] == sources)
            boundary()
            verify_staged()
            # Keep the expected identities outside both trees across process loss.
            if source == self.live:
                self._check_source(self.live, stamp)
                require(not os.path.lexists(old) and not os.path.lexists(final))
                publish_new(self.live, old)
            boundary()
            self._check_source(old, stamp)
            verify_staged()
            publish_receipt(
                self.home / (replica.parent.name + ".partial"),
                final,
                expected,
                receipt_step,
                self._original(old),
            )
            self._check_source(old, stamp)
            require(not os.path.lexists(self.live))
            require(self._record(final)[1] == expected)
            verify_staged()
            # The only cross-directory move is from this attempt's private staging tree.
            require(self.live == self.home / "maqueta")
            _rename_exclusive(replica, self.live)
            boundary()
            self._check_source(old, stamp)
            self.stamp = self.live.lstat()
            self._check_result()
            require([read_one(p) for p in self.copies] == sources)

    def reopen(self):
        # Reconstruct after a cut using only the test directory, never RAM state.
        old = self.home / "aislada"
        if os.path.lexists(old):
            stamp = old.lstat()
            self._check_source(old, stamp)
            if os.path.lexists(self.live):
                self.stamp = self.live.lstat()
                self._check_result()
                self._check_source(old, stamp)
            else:
                self._recover(old, stamp, lambda: None)
            return
        self.stamp = self.live.lstat()
        self.restore()


def interrupt(index):
    position = 0

    def next_step():
        nonlocal position
        if position == index:
            raise Cut()
        position += 1

    return next_step


class Recovery(unittest.TestCase):
    def lab(self):
        x = Lab()
        self.addCleanup(x.temp.cleanup)
        return x

    def test_install_cuts(self):
        for cut in range((len(TRIAL) + 1) * 4):
            with self.subTest(cut=cut):
                x = self.lab()
                self.assertRaises(Cut, x.install, interrupt(cut))
                x.reopen()
                x.verify()
                x.temp.cleanup()

    def test_restore_cuts(self):
        for cut in range(len(PARTS) * 4 + 3):
            with self.subTest(cut=cut):
                x = self.lab()
                (x.live / "sistema").write_bytes(b"averia")
                self.assertRaises(Cut, x.restore, interrupt(cut))
                x.reopen()
                x.verify()
                x.temp.cleanup()

    def test_never_started(self):
        x = self.lab()
        x.install(lambda: None)
        (x.live / "sistema").unlink()
        x.restore()
        x.verify()

    def test_other_unit(self):
        x = self.lab()
        (x.live / "identidad").write_bytes(b"B")
        self.assertRaises(Stop, x.restore)

    def test_lost_identity(self):
        x = self.lab()
        (x.live / "identidad").unlink()
        self.assertRaises(OSError, x.restore)

    def test_two_identical_bad_copies(self):
        for content in (BODY[:-1], BODY + b"!", BODY.replace(b"41", b"42"), b"{}"):
            x = self.lab()
            for p in x.copies:
                p.write_bytes(content)
            self.assertRaises(Stop, x.restore)
            x.verify()

    def test_different_copies(self):
        x = self.lab()
        x.copies[1].write_bytes(b"X")
        self.assertRaises(Stop, x.restore)

    def test_link(self):
        x = self.lab()
        x.copies[1].unlink()
        x.copies[1].symlink_to(x.copies[0])
        self.assertRaises(Stop, x.restore)

    def test_hardlink(self):
        x = self.lab()
        x.copies[1].unlink()
        os.link(*x.copies)
        self.assertRaises(Stop, x.restore)

    def test_storage_and_io(self):
        for owner, operation, error in (
            (os, "fsync", 28),
            (sys.modules[__name__], "publish_new", 5),
            (sys.modules[__name__], "publish_receipt", 5),
        ):
            x = self.lab()
            with patch.object(
                owner, operation, side_effect=OSError(error, "simulado")
            ) as fault:
                self.assertRaises(OSError, x.restore)
                fault.assert_called_once()
            if operation == "publish_receipt":
                self.assertFalse(x.live.exists())
                self.assertTrue((x.home / "aislada").is_dir())
                x.reopen()
            x.verify()

    def test_late_change(self):
        x = self.lab()
        x.install(lambda: None)

        def change():
            x.copies[1].write_bytes(b"cambio")

        self.assertRaises(Stop, x.restore, change)
        self.assertTrue((x.live / "pendiente").exists())

    def test_residue_after_publish(self):
        x = self.lab()
        self.assertRaises(Cut, x.restore, interrupt(30))
        (x.live / "residuo").touch()
        self.assertRaises(Stop, x.reopen)

    def test_bad_audio_or_pdc(self):
        for k in ("pdc", "audio"):
            x = self.lab()
            self.assertRaises(Cut, x.restore, interrupt(30))
            (x.live / k).write_bytes(b"mal")
            self.assertRaises(Stop, x.reopen)

    def test_wrong_permissions(self):
        x = self.lab()
        (x.live / "mapas").chmod(0o400)
        self.assertRaises(Stop, x.verify)
