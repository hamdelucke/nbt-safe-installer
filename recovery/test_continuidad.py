# SPDX-License-Identifier: GPL-3.0-only
"""Simulated power loss. The new instance has no file identities in RAM."""

import shutil
import unittest

from ensayo import Cut, Lab, Stop, interrupt


def substitute(p, home):
    detached = home / "copia-aparte"
    p.rename(detached)
    if detached.is_dir():
        shutil.copytree(detached, p)
    else:
        shutil.copy2(detached, p)


class Continuity(unittest.TestCase):
    def restart(self, cut):
        first = Lab()
        self.addCleanup(first.temp.cleanup)
        (first.live / "sistema").write_bytes(b"fallo")
        self.assertRaises(Cut, first.restore, interrupt(cut))
        fresh = Lab.__new__(Lab)
        fresh.home = first.home
        fresh.live = first.live
        fresh.copies = first.copies
        return fresh

    def expect_block(self, cut, relative):
        x = self.restart(cut)
        substitute(x.home / relative, x.home)
        self.assertRaises((Stop, OSError), x.reopen)
        if cut == 29:
            self.assertFalse(x.live.exists())

    def test_before_quarantine(self):
        self.expect_block(28, "maqueta")

    def test_old_during_gap(self):
        self.expect_block(29, "aislada")

    def test_old_after_publish(self):
        self.expect_block(30, "aislada")

    def test_identity_file(self):
        self.expect_block(29, "aislada/identidad")

    def test_first_copy(self):
        self.expect_block(29, "uno")

    def test_second_copy(self):
        self.expect_block(30, "dos")

    def test_result_tree(self):
        self.expect_block(30, "maqueta")

    def test_result_audio(self):
        self.expect_block(30, "maqueta/audio")

    def test_lost_quarantine(self):
        x = self.restart(30)
        (x.home / "aislada").rename(x.home / "apartada")
        self.assertRaises((Stop, OSError), x.reopen)

    def test_missing_origin_record(self):
        x = self.restart(29)
        (x.home / "original.ref").unlink()
        self.assertRaises((Stop, OSError), x.reopen)
        self.assertFalse(x.live.exists())

    def test_torn_publication_record(self):
        x = self.restart(30)
        (x.home / "resultado.ref").write_bytes(b"[")
        self.assertRaises((Stop, OSError), x.reopen)

    def test_foreign_origin(self):
        x, y = self.restart(29), self.restart(29)
        (x.home / "original.ref").write_bytes((y.home / "original.ref").read_bytes())
        self.assertRaises((Stop, OSError), x.reopen)
        self.assertFalse(x.live.exists())

    def test_failed_receipt_write_leaves_quarantine(self):
        x = self.restart(29)
        from unittest.mock import patch

        with patch("ensayo.publish_receipt", side_effect=OSError(28, "simulado")):
            self.assertRaises(OSError, x.reopen)
        self.assertFalse(x.live.exists())
        self.assertTrue((x.home / "aislada").exists())
        x.reopen()
        x.verify()

    def test_unrelated_noise(self):
        x = self.restart(29)
        (x.home / "otra-nota").touch()
        x.reopen()
        x.verify()
        x.reopen()
        x.verify()
