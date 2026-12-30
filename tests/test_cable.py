# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic records only. No devices or physical approval."""

import json
import unittest
from pathlib import Path

import candidate204
from carplay import inspect_apple
from package import Blocked

ROOT = Path(__file__).resolve().parents[1]


class Cable(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / "examples/synthetic.json").read_bytes())[
            "apple_carplay"
        ]

    def check(self):
        return inspect_apple(self.record, expected_digest=candidate204.DIGEST)

    def declare(self):
        self.record["origin"] = "bench_declaration"
        for row in self.record["sequence"]:
            row["cable"] = {
                "connected_before_boot": True,
                "data_before_sleep_ms": 2500,
                "manual_replugs": 0,
                "oem_process_stops": 0,
            }

    def test_synthetic_stays_synthetic(self):
        self.assertEqual(self.check(), "synthetic")

    def test_unobserved_continuity(self):
        self.record["origin"] = "bench_declaration"
        self.assertRaises(Blocked, self.check)

    def test_complete_declaration_is_only_a_declaration(self):
        self.declare()
        self.assertEqual(self.check(), "bench_declaration")

    def test_manual_replug(self):
        self.declare()
        self.record["sequence"][1]["cable"]["manual_replugs"] = 1
        self.assertRaises(Blocked, self.check)

    def test_oem_interruption(self):
        self.declare()
        self.record["sequence"][-1]["cable"]["oem_process_stops"] = 1
        self.assertRaises(Blocked, self.check)

    def test_late_connection(self):
        self.declare()
        self.record["sequence"][0]["cable"]["connected_before_boot"] = False
        self.assertRaises(Blocked, self.check)

    def test_missing_fields_and_invalid_types(self):
        self.declare()
        for row in self.record["sequence"]:
            note = row["cable"]
            for name in tuple(note):
                before = note.pop(name)
                self.assertRaises(Blocked, self.check)
                for invalid in (
                    None,
                    1 if name == "connected_before_boot" else False,
                    "0",
                    -1,
                    0.0,
                ):
                    note[name] = invalid
                    self.assertRaises(Blocked, self.check)
                note[name] = before
        self.assertEqual(self.check(), "bench_declaration")

    def test_data_must_precede_sleep(self):
        self.declare()
        for row in self.record["sequence"]:
            for ms in (0, 5000, 15000, -1):
                row["cable"]["data_before_sleep_ms"] = ms
                self.assertRaises(Blocked, self.check)
            row["cable"]["data_before_sleep_ms"] = 2500

    def test_every_event_field_remains_required(self):
        self.declare()
        attempts = 0
        for row in self.record["sequence"]:
            for event in row["events"]:
                for i, original in enumerate(event):
                    event[i] = None
                    self.assertRaises(Blocked, self.check)
                    event[i] = original
                    attempts += 1
        self.assertEqual(self.check(), "bench_declaration")
        print("Campos de eventos alterados y rechazados", attempts)

    def test_missing_cycle_or_extra_key(self):
        self.declare()
        for row in self.record["sequence"]:
            note = row.pop("cable")
            self.assertRaises(Blocked, self.check)
            row["cable"] = dict(note, unverified=True)
            self.assertRaises(Blocked, self.check)
            row["cable"] = note
        self.assertEqual(self.check(), "bench_declaration")

    def test_distinct_usb_sessions_still_required(self):
        self.declare()
        first, second = self.record["sequence"][:2]
        second["usb_before"] = first["usb_after"]
        second["events"][0][5] = first["usb_after"]
        self.assertRaises(Blocked, self.check)

    def test_pdc_still_required(self):
        self.declare()
        self.record["sequence"][1]["events"][9][2] = "carplay"
        self.assertRaises(Blocked, self.check)


if __name__ == "__main__":
    unittest.main(verbosity=2)
