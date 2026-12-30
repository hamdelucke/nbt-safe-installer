# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import patch

import ensayo
from ensayo import BASE, Lab, Stop
from test_cambio import at


class Custody(unittest.TestCase):
    def setUp(self):
        self.x = x = Lab()
        self.addCleanup(x.temp.cleanup)
        trials = patch.object(ensayo, "TRIAL", [b"SIMULADO"] * 42, create=True)
        trials.start()
        self.addCleanup(trials.stop)

    def test_first_file_must_be_inhibited(self):
        x = self.x
        self.assertRaises(ensayo.Cut, x.install, ensayo.interrupt(3))
        self.assertTrue((x.live / "pendiente").is_file())
        self.assertFalse((x.live / "obj-0").exists())
        self.assertRaises(Stop, x.install, lambda: None)
        x.reopen()
        x.verify()

    def test_marker_loss_aborts_before_first_payload(self):
        x = self.x
        self.assertRaises(
            Stop, x.install, lambda: (x.live / "pendiente").unlink(missing_ok=True)
        )
        self.assertFalse((x.live / "obj-0").exists())

    def test_no_copy_no_install(self):
        x = self.x
        x.copies[0].unlink()
        with self.assertRaises((Stop, OSError)):
            x.install(lambda: None)
        x.verify()

    def test_replaced_copy_no_install(self):
        x = self.x
        x.copies[1].write_bytes(ensayo.BODY)
        self.assertRaises(Stop, x.install, lambda: None)
        x.verify()

    def test_copy_changed_during_install(self):
        x = self.x
        steps = iter(range(172))

        def change():
            if next(steps) == 2:
                x.copies[1].write_bytes(b"bad")

        self.assertRaises(Stop, x.install, change)
        self.assertFalse((x.live / "obj-0").exists())

    def test_no_second_trial_after_restore(self):
        x = self.x
        x.restore()
        self.assertRaises(Stop, x.install, lambda: None)
        x.verify()

    def test_late_audio_damage_before_quarantine(self):
        x = self.x

        def change():
            next(x.home.glob("*/nueva/audio")).write_bytes(b"bad")

        self.assertRaises(Stop, x.restore, at(28, change))
        self.assertFalse((x.home / "aislada").exists())
        x.verify()

    def test_late_pdc_damage_during_receipt(self):
        x = self.x

        def change():
            next(x.home.glob("*/nueva/pdc")).write_bytes(b"bad")

        self.assertRaises(Stop, x.restore, lambda: None, at(3, change))
        self.assertFalse(x.live.exists())
        x.reopen()
        x.verify()

    def test_result_ref_lost_before_publish(self):
        x = self.x

        def change():
            (x.home / "resultado.ref").unlink()

        self.assertRaises((Stop, OSError), x.restore, lambda: None, at(3, change))
        self.assertFalse(x.live.exists())

    def test_ambiguous_quarantine(self):
        x = self.x
        (x.home / "aislada").mkdir()
        self.assertRaises(Stop, x.install, lambda: None)
        self.assertEqual({p.name for p in x.live.iterdir()}, set(BASE))
