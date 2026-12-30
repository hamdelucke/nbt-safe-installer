# SPDX-License-Identifier: GPL-3.0-only
"""Defense in depth for the Python entry points. Not an OS sandbox."""

import os
import sys


def restrict(*, read_only=False):
    def deny(event, args):
        if event.startswith(
            (
                "socket.",
                "subprocess.",
                "os.exec",
                "os.spawn",
                "os.posix_spawn",
                "os.system",
                "os.fork",
            )
        ):
            raise PermissionError("Red y procesos externos bloqueados.")
        if not read_only:
            return
        if event == "open":
            flags = args[2]
            if flags & (
                os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
            ):
                raise PermissionError("Escritura bloqueada.")
        if event in {
            "os.remove",
            "os.rename",
            "os.mkdir",
            "os.rmdir",
            "os.link",
            "os.symlink",
            "os.chmod",
            "os.chown",
            "os.truncate",
            "os.utime",
        }:
            raise PermissionError("Cambio local bloqueado.")

    sys.addaudithook(deny)
