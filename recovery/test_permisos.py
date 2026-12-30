# SPDX-License-Identifier: GPL-3.0-only
"""An ordinary login shell and CI must produce the same private fixture."""

import os
import stat
import unittest

from ensayo import Lab


class PrivateFiles(unittest.TestCase):
    def test_private_files_across_umasks(self):
        for mask in (0o022, 0o000, 0o077):
            with self.subTest(mask=oct(mask)):
                previous = os.umask(mask)
                try:
                    case = Lab()
                    with case.temp:
                        case.verify()
                        case.install(lambda: None)
                        case.reopen()
                        case.verify()
                        for path in case.home.rglob("*"):
                            if path.is_file():
                                self.assertEqual(
                                    stat.S_IMODE(path.stat().st_mode), 0o600
                                )
                finally:
                    self.assertEqual(os.umask(previous), mask)
