# SPDX-License-Identifier: GPL-3.0-only
"""Preserve unexpected records in a synthetic, single-writer recovery."""

import os
import unittest
from unittest.mock import patch

from ensayo import Cut, Lab, Stop, interrupt, put
from test_cambio import at
from test_continuidad import substitute


class Receipts(unittest.TestCase):
    def setUp(self):
        self.x = x = Lab()
        self.addCleanup(x.temp.cleanup)
        self.final = x.home / "resultado.ref"
        self.old = x.home / "aislada"
        (x.live / "sistema").write_bytes(b"fallo")

    def gap(self):
        self.assertRaises(Cut, self.x.restore, interrupt(29))

    def published(self):
        self.assertRaises(Cut, self.x.restore, receipt_step=interrupt(3))
        return self.final.stat(), self.final.read_bytes()

    def unchanged(self, info, content):
        self.assertTrue(os.path.samestat(info, self.final.lstat()))
        self.assertEqual(self.final.read_bytes(), content)
        self.assertFalse(self.x.live.exists())
        self.assertEqual((self.old / "sistema").read_bytes(), b"fallo")

    def test_before_quarantine(self):
        self.final.write_bytes(b"other")
        with self.assertRaises((Stop, OSError)):
            self.x.restore()
        self.assertFalse(self.old.exists())
        self.assertEqual(self.final.read_bytes(), b"other")

    def test_unknown_in_gap(self):
        self.gap()
        self.final.write_bytes(b"other")
        stamp = self.final.stat()
        with self.assertRaises((Stop, OSError)):
            self.x.reopen()
        self.unchanged(stamp, b"other")

    def test_late_collision(self):
        def insert():
            self.final.write_bytes(b"other")

        with self.assertRaises((Stop, OSError)):
            self.x.restore(receipt_step=at(2, insert))
        self.assertEqual(self.final.read_bytes(), b"other")
        self.assertFalse(self.x.live.exists())

    def test_link(self):
        self.gap()
        self.final.symlink_to(self.x.home / "missing")
        with self.assertRaises((Stop, OSError)):
            self.x.reopen()
        self.assertTrue(self.final.is_symlink())

    def test_replaced_after_cut(self):
        _, data = self.published()
        substitute(self.final, self.x.home)
        info = self.final.stat()
        with self.assertRaises((Stop, OSError)):
            self.x.reopen()
        self.unchanged(info, data)

    def test_torn_after_cut(self):
        self.published()
        self.final.write_bytes(b"[")
        info = self.final.stat()
        with self.assertRaises((Stop, OSError)):
            self.x.reopen()
        self.unchanged(info, b"[")

    def test_prior_receipt_preserved(self):
        info, data = self.published()
        self.x.reopen()
        self.x.verify()
        self.x.reopen()
        kept = [p for p in self.x.home.iterdir() if os.path.samestat(info, p.lstat())]
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].read_bytes(), data)

    def test_missing_witness(self):
        info, data = self.published()
        (seal,) = self.x.home.glob("sello-*")
        seal.unlink()
        with self.assertRaises((Stop, OSError)):
            self.x.reopen()
        self.unchanged(info, data)

    def test_other_origin(self):
        info, data = self.published()
        other = Lab()
        self.addCleanup(other.temp.cleanup)
        (seal,) = self.x.home.glob("sello-*")
        seal.write_bytes((other.home / "original.ref").read_bytes())
        with self.assertRaises((Stop, OSError)):
            self.x.reopen()
        self.unchanged(info, data)

    def test_archive_occupied(self):
        info, data = self.published()
        (seal,) = self.x.home.glob("sello-*")
        occupied = self.x.home / seal.name.replace("sello-", "previo-")
        occupied.write_bytes(b"other")
        with self.assertRaises((Stop, OSError)):
            self.x.reopen()
        self.assertEqual(occupied.read_bytes(), b"other")
        self.unchanged(info, data)

    def test_interrupted_witness(self):
        for cut in range(4):
            with self.subTest(cut=cut):
                x = Lab()
                self.addCleanup(x.temp.cleanup)

                def stop_at_seal(path, data, step, cut=cut):
                    boundary = (
                        interrupt(cut) if path.name.startswith("sello-") else step
                    )
                    put(path, data, boundary)

                with patch("ensayo.put", stop_at_seal):
                    self.assertRaises(Cut, x.restore)
                self.assertFalse(x.live.exists())
                self.assertFalse((x.home / "resultado.ref").exists())
                x.reopen()
                x.verify()

    def test_two_failed_attempts(self):
        info, data = self.published()
        with patch("ensayo.publish_receipt", side_effect=OSError(28, "simulado")):
            self.assertRaises(OSError, self.x.reopen)
        self.assertFalse(self.x.live.exists())
        self.assertFalse(self.final.exists())
        self.x.reopen()
        self.x.verify()
        (archive,) = self.x.home.glob("previo-*")
        self.assertTrue(os.path.samestat(info, archive.stat()))
        self.assertEqual(archive.read_bytes(), data)

    def test_replaced_after_success(self):
        self.x.restore()
        substitute(self.final, self.x.home)
        with self.assertRaises((Stop, OSError)):
            self.x.reopen()
