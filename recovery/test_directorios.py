# SPDX-License-Identifier: GPL-3.0-only
"""A destination appears between an absence check and a synthetic move."""

import errno
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ensayo import Lab, Stop, _rename_exclusive, publish_new


class LateDirectory(unittest.TestCase):
    def setUp(self):
        self.x = x = Lab()
        self.addCleanup(x.temp.cleanup)
        self.old = x.home / "aislada"
        self.original = x.live.lstat()
        (x.live / "sistema").write_bytes(b"fallo")

    def conflict(self, target, kind):
        x = self.x
        exists = os.path.lexists
        injected = []
        if kind == "valid_link":
            other = tempfile.TemporaryDirectory()
            self.addCleanup(other.cleanup)
            outside = Path(other.name)
            outside_stamp = outside.lstat()
            (outside / "note").write_bytes(b"outside")

        def late(p):
            result = exists(p)
            if p == target and not result and not injected:
                if kind == "valid_link":
                    target.symlink_to(outside)
                elif kind == "link":
                    target.symlink_to(x.home / "missing")
                else:
                    target.mkdir()
                    if kind == "occupied":
                        (target / "note").write_bytes(b"other")
                injected.append(target.lstat())
            return result

        stopped = False
        with patch("os.path.lexists", late):
            try:
                x.restore()
            except (Stop, OSError):
                stopped = True
        self.assertEqual(len(injected), 1)
        self.assertTrue(
            os.path.samestat(injected[0], target.lstat()), "destination lost"
        )
        self.assertTrue(stopped)
        if kind == "empty":
            self.assertEqual(list(target.iterdir()), [])
        elif kind == "valid_link":
            self.assertEqual(target.readlink(), outside)
            self.assertTrue(os.path.samestat(outside_stamp, outside.lstat()))
            self.assertEqual(list(outside.iterdir()), [outside / "note"])
            self.assertEqual((outside / "note").read_bytes(), b"outside")
        elif kind == "link":
            self.assertEqual(target.readlink(), x.home / "missing")
        else:
            self.assertEqual((target / "note").read_bytes(), b"other")
        original = x.live if target == self.old else self.old
        self.assertTrue(os.path.samestat(original.lstat(), self.original))
        self.assertEqual((original / "sistema").read_bytes(), b"fallo")
        with self.assertRaises((Stop, OSError)):
            x.reopen()
        self.assertTrue(os.path.samestat(injected[0], target.lstat()))
        self.assertTrue(os.path.samestat(original.lstat(), self.original))

    def test_empty_before_isolation(self):
        self.conflict(self.old, "empty")

    def test_empty_before_activation(self):
        self.conflict(self.x.live, "empty")

    def test_nonempty_before_isolation(self):
        self.conflict(self.old, "occupied")

    def test_nonempty_before_activation(self):
        self.conflict(self.x.live, "occupied")

    def test_symlink_before_isolation(self):
        self.conflict(self.old, "link")

    def test_symlink_before_activation(self):
        self.conflict(self.x.live, "link")

    def test_link_to_other_tree_before_isolation(self):
        self.conflict(self.old, "valid_link")

    def test_link_to_other_tree_before_activation(self):
        self.conflict(self.x.live, "valid_link")

    def test_files_stay_within_parent(self):
        x = self.x
        with self.assertRaises(Stop):
            publish_new(x.live / "audio", x.home / "moved")
        self.assertTrue((x.live / "audio").is_file())
        self.assertFalse((x.home / "moved").exists())

    def move_failure(self, destination, completed):
        x = self.x
        seen = []
        code = errno.EIO if completed else errno.ENOTSUP

        def fault(source, target):
            if target != destination:
                return _rename_exclusive(source, target)
            seen.append(target)
            if completed:
                _rename_exclusive(source, target)
            raise OSError(code, "simulado")

        with patch("ensayo._rename_exclusive", fault):
            with self.assertRaises(OSError) as exc:
                x.restore()
            self.assertEqual(exc.exception.errno, code)
        self.assertEqual(seen, [destination])
        isolated = destination == x.live or completed
        original = self.old if isolated else x.live
        self.assertTrue(os.path.samestat(original.lstat(), self.original))
        self.assertEqual((original / "sistema").read_bytes(), b"fallo")
        self.assertEqual(destination.exists(), completed)
        self.assertFalse(any(x.home.glob("tmp*")))
        x.reopen()
        x.verify()
        self.assertTrue(os.path.samestat(self.old.lstat(), self.original))
        self.assertEqual((self.old / "sistema").read_bytes(), b"fallo")

    def test_unsupported_isolation(self):
        self.move_failure(self.old, False)

    def test_unsupported_activation(self):
        self.move_failure(self.x.live, False)

    def test_lost_ack_isolation(self):
        self.move_failure(self.old, True)

    def test_lost_ack_activation(self):
        self.move_failure(self.x.live, True)
