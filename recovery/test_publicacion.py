# SPDX-License-Identifier: GPL-3.0-only
"""A full receipt must cover previously written objects, even at the last step."""

import unittest

import ensayo
from ensayo import Lab, Stop


class Publication(unittest.TestCase):
    def test_last_step_damage(self):
        for damage in ("content", "replace", "remove", "additional", "mode", "orphan"):
            with self.subTest(damage=damage):
                case = Lab()
                with case.temp:
                    steps = iter(range(172))

                    def inject(steps=steps, case=case, damage=damage):
                        if next(steps) != 171:
                            return
                        target = case.live / "obj-0"
                        if damage == "content":
                            target.write_bytes(b"broken")
                        elif damage == "replace":
                            other = case.home / "another"
                            other.write_bytes(ensayo.TRIAL[0])
                            other.chmod(0o600)
                            other.replace(target)
                        elif damage == "remove":
                            target.unlink()
                        elif damage == "additional":
                            (case.live / "extra").touch()
                        elif damage == "mode":
                            target.chmod(0o644)
                        elif damage == "orphan":
                            (case.live / "tmp.partial").touch()

                    with self.assertRaises((Stop, OSError)):
                        case.install(inject)
                    self.assertTrue((case.live / "pendiente").is_file())
                    case.reopen()
                    case.verify()

    def test_healthy_install_remains_pending(self):
        case = Lab()
        with case.temp:
            case.install(lambda: None)
            self.assertTrue((case.live / "pendiente").is_file())
            self.assertFalse((case.home / "resultado.ref").exists())
