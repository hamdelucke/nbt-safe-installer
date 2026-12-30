# SPDX-License-Identifier: GPL-3.0-only
"""Read-only 204 verifier. Never import archive code."""

import io
import re
import stat
import zipfile

from carplay import check_payload
from package import PLUGIN, REF, RT, Blocked, decode, read_local, require, sha

VERSION = "2026.12.29.204-ba7d80a2"
STEM = f"NBT-AndroidAuto-Installer-{VERSION}-python"
DIGEST = "39930cc61608b120c5967b394827887e1929fde4cd4f87cc621fdc9e3943ccbf"
MANIFEST = "541d11c35006d8b9f12cc74f73927b49721edb66ef3a3e170c11dac4a1888123"
EXCLUDED = {
    "srm/srm.cfg",
    "srm/libnbt_aa_guard.so",
    "slot/dropbear",
    "slot/sftp-server",
}
ROOTS = {"slot": "{slot}/", "rt": RT, "plugin": PLUGIN, "srm": "/var/opt/sys/"}
EXTRAS = {
    "",
    "NOTICE.md",
    "README.md",
    "requirements.txt",
    "nbt_aa_installer.py",
    "nbt_ssh_unlock.py",
    "payload/",
    "payload/manifest.json",
    "payload/plugin/",
    "payload/rt/",
    "payload/rt/wifi-firmware/",
    "payload/slot/",
    "payload/srm/",
}


def policy():
    raw = read_local(REF / "manifest204.json", 65536)
    require(sha(raw) == MANIFEST, "Manifiesto 204 alterado.")
    m = decode(raw)
    require(set(m) == {"version", "layout", "files"} and m["layout"] == "slots")
    require(m["version"] == VERSION + "+CLEAN" and len(m["files"]) == 46)
    rows, targets = {}, set()
    for row in m["files"]:
        require(set(row) == {"source", "target", "size", "mode", "sha256"})
        name = row["source"]
        require(
            re.fullmatch(
                r"(?:plugin|rt|slot|srm)/(?:wifi-firmware/)?[A-Za-z0-9_.-]+", name
            )
        )
        group, suffix = name.split("/", 1)
        require(
            name not in rows
            and ".." not in name
            and row["mode"] in {"600", "644", "700", "755"}
        )
        require(
            row["target"] == ROOTS[group] + suffix
            and row["target"].casefold() not in targets
        )
        require(type(row["size"]) is int and row["size"] > 0)
        rows[name] = row
        targets.add(row["target"].casefold())
    require(EXCLUDED <= rows.keys() and sum(k.startswith("slot/") for k in rows) == 36)
    return rows


def inspect(path):
    """Validate all bytes, return only the pinned object digests to the RAM model."""
    try:
        raw = read_local(path, 6 << 20)
        require(
            sha(raw) == DIGEST,
            "ZIP 204 alterado. No se admite sustituirlo por otra versión.",
        )
        rows = policy()
        expected = EXTRAS | {"payload/" + k for k in rows}
        prefix = STEM + "/"
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos = z.infolist()
            require(
                len(infos) == len(expected) == 59
                and sum(i.file_size for i in infos) < 20 << 20
            )
            require(set(z.namelist()) == {prefix + n for n in expected})
            for item in infos:
                kind = stat.S_ISDIR if item.is_dir() else stat.S_ISREG
                require(kind(item.external_attr >> 16) and not item.flag_bits & 1)
                require(
                    item.filename == item.orig_filename
                    and (not item.is_dir() or item.file_size == 0)
                )
            require(
                z.testzip() is None
                and sha(z.read(prefix + "payload/manifest.json")) == MANIFEST
            )
            native = {}
            for name, row in rows.items():
                data = z.read(prefix + "payload/" + name)
                require(len(data) == row["size"] and sha(data) == row["sha256"])
                if data.startswith(b"\x7fELF"):
                    require(data[4:6] == b"\x01\x01" and data[18:20] == b"\x03\x00")
                if name in {
                    "slot/" + k
                    for k in (
                        "boot.sh",
                        "nbt_carplay",
                        "nbt_decoder",
                        "nbt_knob",
                        "native_service",
                    )
                }:
                    native[name] = data
            check_payload(native)
        return {name: row["sha256"] for name, row in rows.items()}
    except (OSError, zipfile.BadZipFile, EOFError):
        raise Blocked("No se pudo verificar la distribución 204.") from None


class Interrupted(Blocked):
    """Only detached metadata from the synthetic RAM transaction."""

    def __init__(self, target, position, committed):
        super().__init__("Interrupción antes de publicar.")
        self.target = target
        self.position = position
        self.surviving = {name: dict(objects) for name, objects in committed.items()}


def exercise(items, *, remove=False, cut=None, phase="first"):
    """No target paths, writes, native execution or media. Slots contain hashes only."""
    require(
        items == {n: e["sha256"] for n, e in policy().items()},
        "Mezcla de versiones bloqueada.",
    )
    allowed = {n: h for n, h in items.items() if n not in EXCLUDED}
    shared = {n: h for n, h in allowed.items() if not n.startswith("slot/")}
    slot = {n: h for n, h in allowed.items() if n.startswith("slot/")}
    require(len(slot) == 34 and len(shared) == 8)
    require(type(remove) is bool and phase in ("first", "update"))
    require(
        cut is None
        or (
            type(cut) is int
            and 0 <= cut <= (len(allowed) if phase == "first" else len(slot))
        )
    )
    committed = {}

    def stage(target, active):
        require(target in ("a", "b") and target != active and target not in committed)
        pending = {}
        boundary = cut if phase == ("update" if active else "first") else None
        for name, digest in (slot if active else allowed).items():
            if len(pending) == boundary:
                raise Interrupted(target, len(pending), committed)
            pending[name] = digest
        if len(pending) == boundary:
            raise Interrupted(target, len(pending), committed)
        if active:
            require(committed[active] == allowed)
            pending.update(shared)
        require(pending == allowed)
        return pending

    def boot(target, active, confirmed):
        pending = stage(target, active)
        if confirmed is not True:
            return active
        committed[target] = pending
        return target

    first = boot("a", None, None)
    require(first is None and not committed, "Arranque sin confirmar.")
    active = boot("a", None, True)
    original = committed[active].copy()
    recovered = boot("b", active, False)
    require(recovered == "a" and committed == {"a": original})
    if remove:
        require(committed == {"a": allowed})
        del committed["a"]
        require(not committed)
    return {
        "objects": sum(len(v) for v in committed.values()),
        "first_failure_fallback": first,
        "first_failure_state": "blocked",
        "after_failed_update": recovered,
        "removed": remove,
        "transport": "RAM",
        "excluded": sorted(EXCLUDED),
    }


def check_cuts(items):
    """Reject a missing cut, a wrong target or any drift of the committed slot."""
    retained = {n: h for n, h in items.items() if n not in EXCLUDED}
    require(len(retained) == 42)
    counts = {"first": 0, "update": 0}
    for phase, target, total, expected in (
        ("first", "a", 43, {}),
        ("update", "b", 35, {"a": retained}),
    ):
        for position in range(total):
            try:
                exercise(items, cut=position, phase=phase)
            except Interrupted as fault:
                require(
                    (fault.target, fault.position, fault.surviving)
                    == (target, position, expected),
                    "El corte no conservó el estado esperado.",
                )
                counts[phase] += 1
            else:
                raise Blocked("El modelo omitió un corte. Simulación incompleta.")
    return counts
