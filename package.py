# SPDX-License-Identifier: GPL-3.0-only
"""Closed-world verifier for the official, unmodified Python release."""

import hashlib
import io
import json
import os
import stat
import sys
import zipfile
from contextlib import contextmanager
from pathlib import Path

BASE = Path(__file__).resolve().parent
REF = (
    BASE.parent / "Resources" if getattr(sys, "frozen", False) else BASE
) / "references"
STEM = "NBT-AndroidAuto-Python-2026.12.14"
DIGEST = "8d73e42c5c69e4403a22ba83c05d0fe87f92498b71c0b85ef2bce10c5dd96aea"
MANIFEST = "12ff0ade4d95647adb2a1063b049c46b6f55d4cb10fc36f3d2c4dd59dc5abff8"
PLUGIN = "/var/opt/hmi/data/rw/Plugins/NbtAndroidAuto/"
RT = "/var/opt/hmi/data/rw/NbtAndroidAutoRT/"
ROOT_FILES = {
    "nbt_aa_installer.py",
    "requirements.txt",
    "README.md",
    "LICENSE.md",
    "LICENSE-GPL-3.0.txt",
    "LICENSE-PolyForm-Noncommercial-1.0.0.md",
    "PERMISSION-valinet-binary-releases.txt",
    "NOTICE.md",
    "CHANGELOG.md",
}


class Blocked(ValueError):
    """Only constant messages may be shown or logged."""


def require(ok, message="Datos incompletos o inconsistentes. Operación bloqueada."):
    if not ok:
        raise Blocked(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


@contextmanager
def parent_handle(path):
    """Walk under pinned directory descriptors, never follow a swapped link."""
    path = Path(path).absolute()
    require(path.name and ".." not in path.parts, "Ruta con segmentos inseguros.")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags)
    try:
        for segment in path.parts[1:-1]:
            child = os.open(segment, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def read_local(path, limit):
    path = Path(path).absolute()
    require(
        not any(v.is_symlink() for v in (*path.parents, path)),
        "Ruta con enlaces inseguros.",
    )
    with parent_handle(path) as parent:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(path.name, flags, dir_fd=parent), "rb") as stream:
            info = os.fstat(stream.fileno())
            require(
                stat.S_ISREG(info.st_mode)
                and info.st_nlink == 1
                and 0 < info.st_size <= limit,
                "Archivo vacío, enlazado o no permitido.",
            )
            data = stream.read(limit + 1)
            final = os.fstat(stream.fileno())
            require(
                len(data) == info.st_size == final.st_size
                and info.st_mtime_ns == final.st_mtime_ns
                and info.st_ctime_ns == final.st_ctime_ns
                and final.st_nlink == 1,
                "El archivo cambió durante la lectura.",
            )
            return data


def decode(data):
    def unique(items):
        result = dict(items)
        require(len(result) == len(items), "Clave JSON repetida.")
        return result

    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise Blocked("JSON inválido o ambiguo.") from None


def policy():
    data = read_local(REF / "manifest.json", 65536)
    require(sha(data) == MANIFEST, "La referencia local fue alterada.")
    return {e["source"]: e for e in decode(data)["files"]}


def validate(manifest, files):
    expected = policy()
    require(
        type(manifest) is dict
        and set(manifest) == {"version", "layout", "files"}
        and manifest["version"] == "2026.12.14"
        and manifest["layout"] == "slots"
    )
    entries = manifest["files"]
    require(
        type(entries) is list
        and len(entries) == len(expected) == 29
        and files.keys() == expected.keys(),
        "Inventario incompleto o con archivos adicionales.",
    )
    seen, destinations = set(), set()
    for entry in entries:
        require(
            type(entry) is dict
            and set(entry) == {"source", "target", "size", "mode", "sha256"}
        )
        name = entry["source"]
        require(
            type(name) is str and name in expected and name not in seen,
            "Origen no permitido o repetido.",
        )
        group, leaf = name.split("/")
        target = {"slot": "{slot}/", "plugin": PLUGIN, "rt": RT}[group] + leaf
        require(
            entry["target"] == target and target not in destinations,
            "Destino no permitido o repetido.",
        )
        require(
            type(entry["size"]) is int and entry == expected[name],
            "Metadatos distintos de la publicación.",
        )
        data = files[name]
        require(
            0 < len(data) == entry["size"] and sha(data) == entry["sha256"],
            "Integridad incorrecta.",
        )
        if data.startswith(b"\x7fELF"):
            require(
                data[4:6] == b"\x01\x01" and data[18:20] == b"\x03\x00",
                "ELF distinto de x86 de 32 bits.",
            )
        seen.add(name)
        destinations.add(target)


def verify(path):
    data = read_local(path, 4 << 20)
    require(sha(data) == DIGEST, "El ZIP no coincide con el SHA-256 publicado.")
    prefix = STEM + "/"
    names = set(policy())
    allowed = ROOT_FILES | {"payload/manifest.json"} | {"payload/" + n for n in names}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        require(
            len(infos) == len(allowed)
            and {i.filename for i in infos} == {prefix + n for n in allowed}
        )
        require(
            sum(i.file_size for i in infos) < 10 << 20
            and all(stat.S_ISREG(i.external_attr >> 16) for i in infos)
        )
        root = prefix + "payload/"
        files = {n: archive.read(root + n) for n in sorted(names)}
        validate(decode(archive.read(root + "manifest.json")), files)
        return files
