# SPDX-License-Identifier: GPL-3.0-only
"""Foreign data must survive a failed synthetic staging attempt."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from ensayo import BASE, Cut, Lab, Stop
from test_cambio import at


class Cleanup(unittest.TestCase):
    def setUp(self):
        self.x = Lab()
        self.addCleanup(self.x.temp.cleanup)

    def exercise(self, step, kind):
        x = self.x
        found = []

        def change():
            (stage,) = x.home.glob("tmp*")
            if kind == "other":
                stage.rename(x.home / "separada")
                stage.mkdir()
            if kind == "inner":
                stage = stage / "nueva"
            note = stage / "externo"
            note.write_bytes(b"conservar")
            found.append((note, note.lstat()))
            if kind != "other" or step != 30:
                raise Cut()

        try:
            x.restore(at(step, change))
        except (Cut, OSError, Stop) as exc:
            failure = exc
        else:
            failure = None
        ((note, stamp),) = found
        self.assertTrue(note.is_file(), "archivo ajeno eliminado")
        self.assertTrue(os.path.samestat(stamp, note.lstat()))
        self.assertEqual(note.read_bytes(), b"conservar")
        if kind == "other" and step == 30:
            self.assertIsInstance(failure, (Stop, OSError))
        else:
            self.assertIsInstance(failure, Cut)
            self.assertTrue(getattr(failure, "__notes__", []))
        x.reopen()
        x.verify()
        self.assertEqual(note.read_bytes(), b"conservar")

    def test_replaced_before_isolation(self):
        self.exercise(28, "other")

    def test_replaced_after_isolation(self):
        self.exercise(29, "other")

    def test_replaced_after_publish(self):
        self.exercise(30, "other")

    def test_unrelated_sibling(self):
        self.exercise(28, "sibling")

    def test_unrelated_nested(self):
        self.exercise(28, "inner")

    def test_sibling_stops_before_quarantine(self):
        x = self.x

        def insert():
            (stage,) = x.home.glob("tmp*")
            (stage / "externo").write_bytes(b"other")

        with self.assertRaises((Stop, OSError)):
            x.restore(at(28, insert))
        self.assertFalse((x.home / "aislada").exists())
        x.verify()
        self.assertEqual(next(x.home.glob("tmp*/externo")).read_bytes(), b"other")

    def test_same_bytes_different_file(self):
        x = self.x
        saved = []

        def exchange():
            file = next(x.home.glob("tmp*/nueva/pdc"))
            data = file.read_bytes()
            file.rename(x.home / "original-apartado")
            file.write_bytes(data)
            saved.append((file, file.lstat()))
            raise Cut()

        with self.assertRaises(Cut):
            x.restore(at(28, exchange))
        ((file, info),) = saved
        self.assertTrue(os.path.samestat(file.lstat(), info))
        self.assertTrue((file.parent / "identidad").is_file())
        self.assertFalse((x.home / "aislada").exists())

    def test_failed_cleanup_preserves_primary_error(self):
        x = self.x
        original = Cut("primario")

        def stop():
            raise original

        with (
            patch.object(Path, "unlink", side_effect=OSError(5, "simulado")),
            self.assertRaises(Cut) as found,
        ):
            x.restore(at(28, stop))
        self.assertIs(found.exception, original)
        self.assertTrue(original.__notes__)
        x.verify()
        x.reopen()
        x.verify()

    def test_refuse_replaced_stage_during_copy(self):
        x = self.x

        def swap():
            (stage,) = x.home.glob("tmp*")
            stage.rename(x.home / "apartada")
            (stage / "nueva").mkdir(parents=True)
            (stage / "nueva" / "externo").touch()

        with self.assertRaises((Stop, OSError)):
            x.restore(at(0, swap))
        (tree,) = x.home.glob("tmp*/nueva")
        self.assertEqual(list(tree.iterdir()), [tree / "externo"])
        x.verify()

    def test_each_unlink_failure_preserves_originals(self):
        unlink = Path.unlink
        for position in range(len(BASE)):
            with self.subTest(position=position):
                x = Lab()
                self.addCleanup(x.temp.cleanup)
                original = Cut()
                removed = []

                def stop(error=original):
                    raise error

                def fail(path, removed=removed, index=position):
                    if len(removed) == index:
                        raise OSError(5, "simulado")
                    unlink(path)
                    removed.append(path)

                with (
                    patch.object(Path, "unlink", fail),
                    self.assertRaises(Cut) as found,
                ):
                    x.restore(at(28, stop))
                self.assertIs(found.exception, original)
                self.assertTrue(original.__notes__)
                (partial,) = x.home.glob("tmp*/nueva")
                self.assertEqual(len(removed), position)
                self.assertEqual(len(list(partial.iterdir())), len(BASE) - position)
                x.verify()
                x.reopen()
                x.verify()
                for name, value in BASE.items():
                    self.assertEqual((x.home / "aislada" / name).read_bytes(), value)

    def test_fail_while_registering_file(self):
        x = self.x
        saved = []

        def stop():
            (path,) = x.home.glob("tmp*/nueva/identidad")
            saved.append((path, path.lstat()))
            raise Cut()

        with self.assertRaises(Cut) as found:
            x.restore(at(3, stop))
        self.assertTrue(found.exception.__notes__)
        ((path, info),) = saved
        self.assertTrue(os.path.samestat(path.lstat(), info))
        self.assertEqual(path.read_bytes(), BASE["identidad"])
        x.verify()

    def test_io_error_after_publish_is_reported(self):
        x = self.x
        with (
            patch.object(Path, "rmdir", side_effect=OSError(5, "simulado")),
            self.assertRaises(OSError) as found,
        ):
            x.restore()
        self.assertEqual(found.exception.errno, 5)
        x.reopen()
        x.verify()

    def test_success_cleans_scratch(self):
        self.x.restore()
        self.x.verify()
        self.assertFalse(any(self.x.home.glob("tmp*")))
