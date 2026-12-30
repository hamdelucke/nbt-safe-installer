# SPDX-License-Identifier: GPL-3.0-only
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from offline import restrict

restrict()
tests = unittest.defaultTestLoader.discover(str(HERE))
result = unittest.TextTestRunner(verbosity=2).run(tests)
if not result.wasSuccessful() or result.testsRun < 30:
    raise SystemExit(1)
