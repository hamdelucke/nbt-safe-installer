# SPDX-License-Identifier: GPL-3.0-only
"""Independent test oracle for one overlapping parking, call and Siri episode."""

import itertools
import unittest


class Episode:
    """Conservative synthetic policy. No real display, audio or vehicle adapter."""

    def __init__(self):
        self.open = set()
        self.seen = set()
        self.invalid = False
        self.last = -1
        self.pending = False

    def signal(self, cause, start, time):
        self.pending = False
        if (
            cause not in ("pdc", "call", "siri")
            or type(start) is not bool
            or type(time) is not int
            or time <= self.last
            or (start and cause in self.seen)
            or (not start and cause not in self.open)
        ):
            self.invalid = True
            return
        self.last = time
        if start:
            self.seen.add(cause)
            self.open.add(cause)
        else:
            self.open.remove(cause)

    def request(self):
        self.pending = not self.invalid and not self.open

    def take(self):
        answer = self.pending
        self.pending = False
        return answer


class Priorities(unittest.TestCase):
    def test_interleavings(self):
        events = list(itertools.product(("pdc", "call", "siri"), (True, False)))
        orders = prefixes = 0
        for sequence in itertools.permutations(events):
            if any(
                sequence.index((k, True)) > sequence.index((k, False))
                for k in ("pdc", "call", "siri")
            ):
                continue
            orders += 1
            episode = Episode()
            episode.request()
            for time, (cause, start) in enumerate(sequence):
                prefixes += 1
                episode.signal(cause, start, time)
                self.assertFalse(episode.take(), "Old request survived a transition")
                busy = any(
                    old_start and (key, False) not in sequence[: time + 1]
                    for key, old_start in sequence[: time + 1]
                )
                episode.request()
                self.assertEqual(episode.take(), not busy)
                self.assertFalse(episode.take())
                episode.request()
        self.assertEqual((orders, prefixes), (90, 540))

    def test_unreliable_sequence_latches_closed(self):
        for anomaly in (
            ("pdc", True, 1),
            ("call", False, 2),
            ("other", True, 3),
            ("pdc", False, 0),
            ("siri", 1, 1),
        ):
            episode = Episode()
            episode.signal("pdc", True, 0)
            episode.signal(*anomaly)
            episode.signal("pdc", False, 4)
            episode.request()
            self.assertFalse(episode.take())
