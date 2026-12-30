# SPDX-License-Identifier: GPL-3.0-only
import contextlib
import io
import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import candidate204
import carplay
import engine
import lab
import package
from package import Blocked


class Local(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.sample = self.home / "sample.json"
        self.record = json.loads(lab.EXAMPLE.read_bytes())

    def review(self):
        self.sample.write_text(json.dumps(self.record))
        return lab.review(self.sample)

    def test_example_read_only(self):
        self.assertEqual(self.review(), "synthetic")
        before = self.sample.stat()
        session = lab.Session()
        session.diagnose(self.sample)
        self.assertEqual(before.st_mtime_ns, self.sample.stat().st_mtime_ns)
        self.assertEqual(json.loads(self.sample.read_bytes()), self.record)
        self.assertEqual(list(self.home.iterdir()), [self.sample])
        self.assertEqual(session.status()["Paquete"], "Sin verificar")

    def test_inventory(self):
        for key, value in (
            ("arch", "arm64"),
            ("firmware", "unknown"),
            ("os", "Linux"),
            ("release", "7.0"),
            ("unit", "EVO"),
            ("idrive", True),
            ("free_bytes", 0),
            ("links", ["unknown"]),
            ("addons", ["unknown"]),
            ("installation", "partial"),
        ):
            with self.subTest(key=key), patch.dict(self.record, {key: value}):
                self.assertRaises(Blocked, self.review)
        for name in engine.COMPONENTS:
            with (
                self.subTest(component=name),
                patch.dict(self.record["components"], {name: None}),
            ):
                self.assertRaises(Blocked, self.review)

    def test_both_axles_required_in_all_phases(self):
        pdc = self.record["apple_carplay"]["pdc"]
        for phase in carplay.PDC_PHASES:
            for axle in carplay.PDC_AXLES:
                for signal in carplay.PDC_SIGNALS:
                    with (
                        self.subTest(phase=phase, axle=axle, signal=signal),
                        patch.dict(pdc["observations"][phase][axle], {signal: False}),
                    ):
                        self.assertRaises(Blocked, self.review)
        for key in (
            "front_without_reverse",
            "reverse_to_forward",
            "no_early_overlay",
            "no_pdc_faults",
        ):
            with patch.dict(pdc, {key: False}):
                self.assertRaises(Blocked, self.review)

    def test_rejected_incomplete_scenario(self):
        data = self.record["apple_carplay"]
        del data["sequence"]
        self.assertRaises(Blocked, self.review)

    def test_audio_usb_restart(self):
        sample = self.record["apple_carplay"]["sessions"][0]
        for key in carplay.FAILURES:
            with patch.dict(sample, {key: 1}):
                self.assertRaises(Blocked, self.review)

    def test_inhibitors(self):
        data = self.record["apple_carplay"]["inhibitors"]
        for key in data:
            with patch.dict(data, {key: True}):
                self.assertRaises(Blocked, self.review)

    def test_reject_links(self):
        self.review()
        other = self.home / "link"
        other.symlink_to(self.sample)
        self.assertRaises(Blocked, lab.review, other)
        folder = self.home / "folder"
        folder.symlink_to(self.home, target_is_directory=True)
        self.assertRaises(Blocked, lab.review, folder / self.sample.name)
        self.assertRaises(Blocked, lab.Session().export, folder / "report.json")
        (self.home / "second").hardlink_to(self.sample)
        self.assertRaises(Blocked, lab.review, self.sample)

    def test_no_overwrite_or_path_disclosure(self):
        app = lab.Session()
        app.demo()
        self.record["unit"] = "RAW_INPUT_SENTINEL"
        self.sample.write_text(json.dumps(self.record))
        self.assertRaises(Blocked, app.diagnose, self.sample)
        self.assertEqual(app.status()["Escenario"], "Bloqueado")
        target = self.home / "report.json"
        app.export(target)
        initial = target.read_text()
        self.assertFalse(json.loads(initial)["vehicle_go"])
        self.assertNotIn("RAW_INPUT_SENTINEL", initial)
        self.assertNotIn(str(self.home), initial)
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        self.assertRaises(Blocked, app.export, target)
        self.assertEqual(target.read_text(), initial)

    def test_report_error_cleaned(self):
        with patch("os.fsync", side_effect=OSError):
            self.assertRaises(OSError, lab.Session().export, self.sample)
        self.assertFalse(list(self.home.iterdir()))

    def test_zip_invalid(self):
        self.sample.write_bytes(b"invalid")
        self.assertRaises(Blocked, lab.check_zip, self.sample)
        self.assertRaises(Blocked, candidate204.inspect, self.sample)
        self.assertRaises(Blocked, package.verify, self.sample)

    def test_pinned_manifests(self):
        for module, name, count in (
            (package, "manifest.json", 29),
            (candidate204, "manifest204.json", 46),
        ):
            self.assertEqual(len(module.policy()), count)
            for data in (
                b"{}",
                b"",
                b'{"files":[]}',
                (module.REF / name).read_bytes() + b" ",
            ):
                (self.home / name).write_bytes(data)
                with patch.object(module, "REF", self.home):
                    self.assertRaises(Blocked, module.policy)
        self.assertRaises(Blocked, package.decode, b'{"x":0,"x":1}')

    def test_manifest_schema_without_native_payload(self):
        value = json.loads((package.REF / "manifest.json").read_bytes())
        files = {}
        for i, row in enumerate(value["files"]):
            data = str(i).encode()
            row.update(sha256=package.sha(data), size=len(data))
            files[row["source"]] = data
        reference = {r["source"]: dict(r) for r in value["files"]}
        with patch.object(package, "policy", return_value=reference):
            package.validate(value, files)
            for field, bad in (
                ("size", True),
                ("mode", "777"),
                ("source", "../unsafe"),
                ("target", "/original"),
                ("sha256", "0" * 64),
            ):
                with patch.dict(value["files"][0], {field: bad}):
                    self.assertRaises(Blocked, package.validate, value, files)
            value["files"][1] = value["files"][0]
            self.assertRaises(Blocked, package.validate, value, files)
            value["files"].pop()
            self.assertRaises(Blocked, package.validate, value, files)

    def test_no_transport_with_consent(self):
        for mode in (engine.Mode.INSTALL, engine.Mode.ROLLBACK):
            for consent in (False, True):
                self.assertRaises(Blocked, engine.authorize, mode, consent=consent)
        self.assertRaises(Blocked, engine.Inventory(engine.Mode.READ_ONLY, {}).send)
        self.assertRaises(PermissionError, socket.socket)
        for action in ("install", "rollback"):
            with (
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                lab.main([action])

    def test_reboot(self):
        channel = Mock()
        channel.exit_status_ready.return_value = False
        self.assertIs(engine.observe_reboot(channel), engine.Reboot.UNKNOWN)
        channel.recv_exit_status.assert_not_called()
        channel.exit_status_ready.return_value = True
        channel.recv_exit_status.side_effect = TimeoutError()
        self.assertIs(engine.observe_reboot(channel), engine.Reboot.UNKNOWN)
        for reply, after, expected in (
            ("ack", "b", engine.Reboot.CONFIRMED),
            ("ack", "a", engine.Reboot.REQUESTED),
            ("refused", None, engine.Reboot.FAILED),
        ):
            self.assertIs(engine.reboot_result(reply, "a", after, True), expected)

    def test_cuts_and_removal(self):
        items = lab.model()
        self.assertEqual(candidate204.check_cuts(items), {"first": 43, "update": 35})
        state = candidate204.exercise(items)
        self.assertIsNone(state["first_failure_fallback"])
        self.assertEqual(state["after_failed_update"], "a")
        self.assertEqual(state["objects"], 42)
        self.assertEqual(candidate204.exercise(items, remove=True)["objects"], 0)
        items.popitem()
        self.assertRaises(Blocked, candidate204.exercise, items)

    def test_strict_and_cli(self):
        self.assertRaises(Blocked, lab.Session(strict=True).export, self.sample)
        for action in ("demo", "simulate", "uninstall"):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(lab.main(["--dry-run", action]), 0)
            self.assertIn("NO-GO", out.getvalue())
        self.assertFalse(list(self.home.iterdir()))
