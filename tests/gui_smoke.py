# SPDX-License-Identifier: GPL-3.0-only
"""Open the real widget tree. No file dialog, external process or user input."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from offline import restrict

restrict(read_only=True)
import tkinter as tk

import gui
from lab import EXAMPLE, Session


class Window(unittest.TestCase):
    def test_session(self):
        for strict in (True, False):
            with (
                self.subTest(strict=strict),
                patch.object(gui.messagebox, "showerror") as error,
            ):
                root = tk.Tk()
                try:
                    app = Session(strict=strict)
                    buttons = gui.build(root, app)
                    root.update()
                    self.assertTrue(root.winfo_ismapped())
                    self.assertIn("OFFLINE", app.events[0])
                    self.assertEqual(buttons["export"].instate(["disabled"]), strict)
                    buttons["demo"].invoke()
                    self.assertIn("Sintético", app.status()["Escenario"])
                    buttons["simulate"].invoke()
                    self.assertIn("43 + 35", app.status()["Simulación"])
                    buttons["uninstall"].invoke()
                    self.assertIn("0 objetos", app.status()["Simulación"])
                    with patch.object(
                        gui.filedialog, "askopenfilename", return_value=str(EXAMPLE)
                    ):
                        buttons["diagnose"].invoke()
                        error.assert_not_called()
                        buttons["verify"].invoke()
                        error.assert_called_once()
                    for key in ("install", "rollback"):
                        self.assertTrue(buttons[key].instate(["disabled"]))
                    self.assertEqual(buttons["export"].instate(["disabled"]), strict)
                    self.assertEqual(root.cget("cursor"), "")
                    root.update()
                finally:
                    root.destroy()


unittest.main(verbosity=2)
