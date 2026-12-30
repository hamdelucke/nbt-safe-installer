# SPDX-License-Identifier: GPL-3.0-only
"""No SSH, network adapter, shell, or filesystem writer in the simulation."""

from enum import StrEnum

from package import Blocked, require, sha

FIRMWARE = "NBT_L15184A"
COMPONENTS = (
    "hmi_rw",
    "NmeCmdLine",
    "cinemo_classes.xml",
    "libsys_dsi_colibry.so.3",
    "DisplayManager:0",
    "HmiMain3D",
    "REMOTE_HMI",
    "TERMINAL_UI",
)
PROFILE = {
    "unit": "HU_NBT",
    "idrive": 4,
    "firmware": FIRMWARE,
    "os": "QNX",
    "release": "6.5.0",
    "arch": "x86pc",
}
MARGIN = 16 << 20  # local conservative policy, not an OEM specification


class Mode(StrEnum):
    OFFLINE = "OFFLINE"
    READ_ONLY = "READ_ONLY"
    INSTALL = "INSTALL"
    ROLLBACK = "ROLLBACK"


class Reboot(StrEnum):
    REQUESTED = "solicitado"
    CONFIRMED = "confirmado"
    FAILED = "fallido"
    UNKNOWN = "desconocido"


def reboot_result(reply, before=None, after=None, healthy=False):
    if reply == "refused":
        return Reboot.FAILED
    if reply != "ack":
        return Reboot.UNKNOWN
    if (
        type(before) is str
        and type(after) is str
        and before.strip()
        and after.strip()
        and before.strip() != after.strip()
        and healthy is True
    ):
        return Reboot.CONFIRMED
    return Reboot.REQUESTED


def observe_reboot(channel):
    """Interpret an already issued request on a mock channel. Never send or retry."""
    try:
        channel.settimeout(10)
        if not channel.exit_status_ready():
            return Reboot.UNKNOWN
        code = channel.recv_exit_status()
    except (OSError, EOFError):
        return Reboot.UNKNOWN
    finally:
        try:
            channel.close()
        except (OSError, EOFError):
            code = None
    if type(code) is not int or code < 0:
        return Reboot.UNKNOWN
    return reboot_result("ack" if code == 0 else "refused")


def authorize(mode, *, consent=False):
    require(type(mode) is Mode)
    if mode in (Mode.INSTALL, Mode.ROLLBACK):
        require(consent is True, "Falta autorización expresa.")
        raise Blocked(
            "Transporte físico ausente. Recuperación y reversibilidad SSH sin validar."
        )


def match_host_key(trusted_digest, presented_key):
    """Offline pin comparison only. Neither key nor fingerprint is logged."""
    require(
        type(trusted_digest) is str
        and len(trusted_digest) == 64
        and type(presented_key) is bytes
        and presented_key
        and sha(presented_key) == trusted_digest,
        "Identidad SSH sin confirmar.",
    )
    return True


class Inventory:
    """Local data only. No command strings from inputs reach an interpreter."""

    def __init__(self, mode, record):
        authorize(mode)
        require(mode is Mode.READ_ONLY and type(record) is dict)
        self._record = record

    def read(self, field):
        require(
            field
            in (*PROFILE, "components", "addons", "free_bytes", "installation", "links")
        )
        require(field in self._record, "Inventario incompleto.")
        return self._record[field]

    def send(self, *args, **kwargs):
        raise Blocked("Transporte al vehículo inhabilitado.")


def inspect_inventory(record, size, *, slots_checked=False, candidate204=False):
    require(type(size) is int and size > 0)
    inv = Inventory(Mode.READ_ONLY, record)
    require(
        set(record)
        == {*PROFILE, "components", "addons", "free_bytes", "installation", "links"}
    )
    for k, v in PROFILE.items():
        actual = inv.read(k)
        valid = (
            actual in ("x86pc", "i386", "x86")
            if k == "arch"
            else type(actual) is type(v) and actual == v
        )
        require(valid, "Perfil incompatible en " + k + ".")
    parts = inv.read("components")
    require(
        type(parts) is dict and set(parts) == set(COMPONENTS),
        "Inventario de componentes incompleto.",
    )
    if candidate204:
        require(
            parts["REMOTE_HMI"] is True,
            "204 sin SRM bloqueada. REMOTE_HMI sin acreditar.",
        )
        require(
            type(parts["TERMINAL_UI"]) is bool, "Estado de TERMINAL_UI sin identificar."
        )
    require(
        all(
            parts[k] is True
            for k in COMPONENTS
            if not (candidate204 and k == "TERMINAL_UI")
        ),
        "Componentes NBT sin acreditar.",
    )
    require(
        inv.read("addons") == [], "Complemento coexistente o inventario desconocido."
    )
    require(inv.read("links") == [], "Hay rutas con enlaces o sin verificar.")
    require(
        inv.read("installation") == "absent"
        or (slots_checked is True and inv.read("installation") == "present"),
        "Instalación existente o parcial. Revisión manual.",
    )
    free = inv.read("free_bytes")
    require(
        type(free) is int and free >= 2 * size + MARGIN,
        "Espacio insuficiente o sin acreditar.",
    )
