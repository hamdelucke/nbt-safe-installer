# SPDX-License-Identifier: GPL-3.0-only
"""Fault injection in temporary synthetic originals, before any service."""

import unittest
from unittest.mock import patch

import ensayo
from ensayo import BASE, Lab, Stop


class Originals(unittest.TestCase):
    def exercise(self, part, step, same_bytes=False):
        x = Lab()
        self.addCleanup(x.temp.cleanup)
        position = iter(range(172))
        target = x.live / part

        def change():
            if next(position) == step:
                if same_bytes:
                    replacement = x.home / "sustituto"
                    replacement.write_bytes(BASE[part])
                    replacement.replace(target)
                else:
                    target.write_bytes(b"averia")

        with patch.object(ensayo, "TRIAL", [b"prueba"] * 42, create=True):
            self.assertRaises(Stop, x.install, change)
        self.assertEqual(target.read_bytes(), BASE[part] if same_bytes else b"averia")
        published = {p.name for p in x.live.glob("obj-*") if not p.suffix}
        expected = max(0, (step + 1) // 4 - 1)
        self.assertEqual(published, {f"obj-{i}" for i in range(expected)})
        x.reopen()
        x.verify()

    def test_before_pending(self):
        self.exercise("sistema", 0)

    def test_reverse_display(self):
        self.exercise("pdc", 6)

    def test_audio_identity(self):
        self.exercise("audio", 84, same_bytes=True)

    def test_final_licences(self):
        self.exercise("licencias", 171)
