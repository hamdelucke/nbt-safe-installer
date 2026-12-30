# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic recovery tests on a macOS local temporary filesystem."""

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from offline import restrict

restrict()
if sys.platform != "darwin" or sys.version_info < (3, 12):
    raise SystemExit("La maqueta requiere macOS y Python 3.12 o superior.")
if not sys.flags.isolated or not __debug__:
    raise SystemExit("Usa python3 -I -B recovery/run.py")

import ensayo

import candidate204

ensayo.TRIAL = [
    row["sha256"].encode("ascii")
    for name, row in candidate204.policy().items()
    if name not in candidate204.EXCLUDED
]
ensayo.require(len(ensayo.TRIAL) == 42)
tests = unittest.defaultTestLoader.loadTestsFromModule(ensayo)
tests.addTests(unittest.defaultTestLoader.discover(str(HERE)))
result = unittest.TextTestRunner(verbosity=1).run(tests)
if not result.wasSuccessful() or result.testsRun < 96:
    raise SystemExit(1)
print("Maqueta local · 172 cortes de instalación y 31 de restauración · NO-GO físico.")
