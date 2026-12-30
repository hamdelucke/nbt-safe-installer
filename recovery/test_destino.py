# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic publication conflicts, confined to a temporary directory."""

import tempfile
import unittest
from pathlib import Path

from ensayo import Cut, Lab, Stop, interrupt, put
from test_cambio import at


class Publication(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.final = self.root / "obj-0"
        self.tmp = self.root / "obj-0.partial"

    def test_existing(self):
        self.final.write_bytes(b"prior")
        self.assertRaises(
            (FileExistsError, Stop), put, self.final, b"next", lambda: None
        )
        self.assertEqual(self.final.read_bytes(), b"prior")

    def test_late_collision(self):
        def insert():
            self.final.write_bytes(b"concurrent")

        self.assertRaises(
            (FileExistsError, Stop), put, self.final, b"next", at(2, insert)
        )
        self.assertEqual(self.final.read_bytes(), b"concurrent")

    def test_broken_link(self):
        def insert():
            self.final.symlink_to(self.root / "missing")

        self.assertRaises(
            (FileExistsError, Stop), put, self.final, b"next", at(2, insert)
        )
        self.assertTrue(self.final.is_symlink())
        self.assertFalse((self.root / "missing").exists())

    def test_changed_temporary(self):
        def change():
            self.tmp.write_bytes(b"bad!")

        self.assertRaises(Stop, put, self.final, b"next", at(2, change))
        self.assertFalse(self.final.exists())

    def test_same_bytes_other_temporary(self):
        def change():
            self.tmp.rename(self.root / "kept")
            self.tmp.write_bytes(b"next")

        self.assertRaises(Stop, put, self.final, b"next", at(2, change))
        self.assertFalse(self.final.exists())

    def test_second_link_before_publication(self):
        alias = self.root / "alias"

        def link():
            alias.hardlink_to(self.tmp)

        self.assertRaises(Stop, put, self.final, b"next", at(2, link))
        self.assertFalse(self.final.exists())
        self.assertEqual(alias.read_bytes(), b"next")

    def test_stop_after_publication(self):
        x = Lab()
        self.addCleanup(x.temp.cleanup)
        self.assertRaises(Cut, x.install, interrupt(3))
        self.assertTrue((x.live / "pendiente").is_file())
        self.assertFalse((x.live / "obj-0").exists())
        self.assertRaises(Stop, x.install, lambda: None)
        x.reopen()
        x.verify()
        self.assertTrue((x.home / "aislada" / "pendiente").is_file())

    def test_success(self):
        put(self.final, b"next", lambda: None)
        self.assertEqual(self.final.read_bytes(), b"next")
        self.assertFalse(self.tmp.exists())
        self.assertEqual(self.final.stat().st_nlink, 1)
