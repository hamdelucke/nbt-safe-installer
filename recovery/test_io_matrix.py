# SPDX-License-Identifier: GPL-3.0-only
"""Inject one I/O fault at a time. All objects live under a fresh test directory."""

import errno
import os
import unittest
from unittest.mock import patch

import ensayo
from ensayo import BASE, BODY, Lab, read_one


def fail_at(function, position, error):
    calls = 0

    def wrapped(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == position:
            raise OSError(error, "simulado")
        return function(*args, **kwargs)

    return wrapped


class FaultMatrix(unittest.TestCase):
    def test_each_flush(self):
        for operation, count in (("install", 43), ("restore", 9)):
            for error in (errno.EIO, errno.ENOSPC):
                for position in range(1, count + 1):
                    with self.subTest(phase=operation, errno=error, position=position):
                        case = Lab()
                        with case.temp:
                            if operation == "restore":
                                (case.live / "sistema").write_bytes(b"sin arranque")
                            failure = fail_at(os.fsync, position, error)
                            with patch.object(
                                os, "fsync", side_effect=failure
                            ) as flush:
                                with self.assertRaises(OSError) as raised:
                                    getattr(case, operation)(lambda: None)
                                self.assertEqual(raised.exception.errno, error)
                                self.assertEqual(flush.call_count, position)
                            self.assertFalse((case.home / "resultado.ref").exists())
                            self.assertTrue(
                                all(read_one(x) == BODY for x in case.copies)
                            )
                            case.reopen()
                            case.verify()
                            self.assertTrue((case.home / "aislada").is_dir())

    def test_read_each_copy_during_verification(self):
        for index in (0, 1):
            for position in (1, 2, 3, 4):
                with self.subTest(copy=index, position=position):
                    case = Lab()
                    with case.temp:
                        case.install(lambda: None)
                        (case.live / "audio").unlink()
                        (case.live / "pdc").unlink()
                        broken = fail_at(read_one, position, errno.EIO)
                        with patch.object(
                            ensayo,
                            "read_one",
                            side_effect=on_path(case.copies[index], broken),
                        ):
                            with self.assertRaises(OSError) as raised:
                                case.restore()
                            self.assertEqual(raised.exception.errno, errno.EIO)
                        case.reopen()
                        case.verify()
                        for part in ("audio", "pdc"):
                            self.assertEqual(read_one(case.live / part), BASE[part])
                            self.assertFalse((case.home / "aislada" / part).exists())


def on_path(target, broken):
    def reader(path):
        return broken(path) if path == target else read_one(path)

    return reader
