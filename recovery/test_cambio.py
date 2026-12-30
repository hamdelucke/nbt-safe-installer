# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic identity and quarantine checks across the two directory moves."""

import unittest

from ensayo import Cut, Lab, Stop, interrupt


def at(index, action):
    steps = iter(range(31))

    def callback():
        if next(steps) == index:
            action()

    return callback


class Moves(unittest.TestCase):
    def setUp(self):
        self.x = Lab()
        self.addCleanup(self.x.temp.cleanup)
        self.old = self.x.home / "aislada"
        self.live = self.x.live
        (self.live / "sistema").write_bytes(b"fallo")

    def test_swap_identity_before_move(self):
        def change():
            (self.live / "identidad").write_bytes(b"otra")

        self.assertRaises(Stop, self.x.restore, at(28, change))
        self.assertFalse(self.old.exists())

    def test_changed_archive_in_gap(self):
        def change():
            (self.old / "identidad").write_bytes(b"otra")

        self.assertRaises(Stop, self.x.restore, at(29, change))
        self.assertFalse(self.live.exists())

    def test_quarantine_collision(self):
        self.old.mkdir()
        self.assertRaises(Stop, self.x.restore)
        self.assertEqual((self.live / "sistema").read_bytes(), b"fallo")

    def test_copy_lost_before_move(self):
        self.assertRaises(
            Stop, self.x.restore, at(28, lambda: self.x.copies[0].write_bytes(b"X"))
        )
        self.assertFalse(self.old.exists())

    def test_reopen_bad_identity_after_publish(self):
        self.assertRaises(Cut, self.x.restore, interrupt(30))
        (self.old / "identidad").write_bytes(b"otra")
        self.assertRaises(Stop, self.x.reopen)

    def test_gap_with_unusable_source_keeps_quarantine(self):
        self.assertRaises(Cut, self.x.restore, interrupt(29))
        self.x.copies[0].write_bytes(b"X")
        self.assertRaises(Stop, self.x.reopen)
        self.assertTrue(self.old.is_dir())
        self.assertFalse(self.live.exists())

    def test_no_automatic_reactivation(self):
        self.assertRaises(Cut, self.x.restore, interrupt(29))
        self.x.reopen()
        self.x.verify()
        self.assertEqual((self.old / "sistema").read_bytes(), b"fallo")
        self.x.reopen()
        self.x.verify()
