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
        for row, session in zip(
            self.record["sequence"], self.record["sessions"], strict=True
        ):
            events = row["events"]
            after = row["usb_after"]
            events[6:6] = [
                [26000, "siri", "carplay", "siri", False, after],
                [27000, "siri_end", "carplay", "music", False, after],
            ]
            events[-1][0] = session["minutes"] * 60000
            for index in reversed(range(len(events))):
                if events[index] == ["context", "call"]:
                    start = events[index + 1][0] - 1
                    end = events[index + 5][0] + 1
                    events.insert(index + 6, [end, "hangup", "carplay", "music", False, after])
                    events.insert(index + 1, [start, "call", "carplay", "call", False, after])
            row["continuity"] = [
                [t, after, n, True, True]
                for n, t in enumerate(range(60000, events[-1][0], 60000), 1)
            ]
            row["pdc_samples"] = [
                [entry[0] + offset, entry[3], entry[3], distance, zone, interval]
                for entry in events
                if entry[1] in ("front_button", "reverse", "forward")
                for offset, distance, zone, interval in (
                    (10, 800, "far", 500),
                    (1000, 400, "near", 200),
                )
            ]
            row["cable"] = {
                "connected_before_boot": True,
                "data_before_sleep_ms": 2500,
                "manual_replugs": 0,
                "oem_process_stops": 0,
            }
            row["call_audio"] = {
                "mic_audible_at_remote_ms": events[4][0] + 10,
                "remote_audible_in_car_ms": events[4][0] + 20,
            }

    def test_synthetic_stays_synthetic(self):
        self.assertEqual(self.check(), "synthetic")

    def test_unobserved_continuity(self):
        self.record["origin"] = "bench_declaration"
        self.assertRaises(Blocked, self.check)

    def test_complete_declaration_is_only_a_declaration(self):
        self.declare()
        self.assertEqual(self.check(), "bench_declaration")

    def test_call_started_and_ended_without_audio_observations(self):
        self.declare()
        for row in self.record["sequence"]:
            note = row.pop("call_audio", None)
            with self.subTest(cycle=row["cycle"]):
                self.assertRaises(Blocked, self.check)
            if note is not None:
                row["call_audio"] = note

    def test_call_audio_requires_both_directions_inside_call(self):
        self.declare()
        row = self.record["sequence"][0]
        start, end = [entry[0] for entry in row["events"][4:6]]
        note = row["call_audio"]
        for name, recorded in tuple(note.items()):
            for value in (None, False, str(recorded), start, end, end + 1):
                with self.subTest(direction=name, value=value):
                    note[name] = value
                    with self.assertRaisesRegex(Blocked, "audio en ambos sentidos"):
                        self.check()
            del note[name]
            with self.assertRaisesRegex(Blocked, "audio en ambos sentidos"):
                self.check()
            note[name] = recorded
        self.assertEqual(self.check(), "bench_declaration")

    def test_parking_call_label_without_an_active_call_is_rejected(self):
        self.declare()
        for row in self.record["sequence"]:
            events = row["events"]
            if ["context", "call"] not in events:
                continue
            at = events.index(["context", "call"])
            if events[at + 1][1] == "call":
                del events[at + 7]
                del events[at + 1]
        self.assertRaises(Blocked, self.check)

    def test_parking_call_cannot_end_before_the_return_from_pdc(self):
        self.declare()
        events = self.record["sequence"][1]["events"]
        at = events.index(["context", "call"])
        hangup = events.pop(at + 7)
        hangup[0] = events[at + 6][0] - 1
        events.insert(at + 6, hangup)
        self.assertRaises(Blocked, self.check)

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

    def test_no_short_session_or_missing_siri(self):
        self.declare()
        events = self.record["sequence"][0]["events"]
        for ms in (120000, 3599999, 3660000):
            events[-1][0] = ms
            self.assertRaises(Blocked, self.check)
        events[-1][0] = 3600000
        self.assertEqual(self.check(), "bench_declaration")
        del events[6:8]
        self.assertRaises(Blocked, self.check)

    def test_time_gap_unsupported_by_observations(self):
        self.declare()
        samples = self.record["sequence"][0]["continuity"]
        for index in (0, 5, -1):
            reduced = samples.copy()
            del reduced[index]
            self.record["sequence"][0]["continuity"] = reduced
            self.assertRaises(Blocked, self.check)
        self.record["sequence"][0]["continuity"] = samples
        self.assertEqual(self.check(), "bench_declaration")

    def test_packets_frozen_wrong_session_audio_and_controller(self):
        self.declare()
        samples = self.record["sequence"][0]["continuity"]
        for field, bad in (
            (0, 60000),
            (0, 120001),
            (1, 1),
            (2, 1),
            (2, True),
            (3, False),
            (4, False),
        ):
            old = samples[1][field]
            samples[1][field] = bad
            self.assertRaises(Blocked, self.check)
            samples[1][field] = old

    def test_every_pdc_sample_field(self):
        self.declare()
        for row in self.record["sequence"]:
            for sample in row["pdc_samples"]:
                for i, value in enumerate(sample):
                    sample[i] = None
                    self.assertRaises(Blocked, self.check)
                    sample[i] = value
        self.assertEqual(self.check(), "bench_declaration")

    def test_incoherent_visual_or_audible_response(self):
        self.declare()
        samples = self.record["sequence"][0]["pdc_samples"]
        for i, bad in (
            (0, 30010),
            (0, 35000),
            (1, "rear"),
            (2, "rear"),
            (3, 800),
            (3, True),
            (4, "far"),
            (5, 500),
            (5, False),
        ):
            with self.subTest(field=i, value=bad):
                original = samples[1][i]
                samples[1][i] = bad
                self.assertRaises(Blocked, self.check)
                samples[1][i] = original
        samples.append(samples[-1])
        self.assertRaises(Blocked, self.check)
        samples.pop()
        del samples[2]
        self.assertRaises(Blocked, self.check)

    def test_siri_does_not_keep_audio_or_usb(self):
        self.declare()
        events = self.record["sequence"][1]["events"]
        for field, bad in ((2, "bmw"), (3, "siri"), (5, 1)):
            old = events[7][field]
            events[7][field] = bad
            self.assertRaises(Blocked, self.check)
            events[7][field] = old

    def test_pdc_still_required(self):
        self.declare()
        self.record["sequence"][1]["events"][11][2] = "carplay"
        self.assertRaises(Blocked, self.check)


if __name__ == "__main__":
    unittest.main(verbosity=2)
