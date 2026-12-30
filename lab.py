# SPDX-License-Identifier: GPL-3.0-only
"""Offline NBT lab. No transport adapter, executable payload or physical GO."""

import argparse
import json
import os
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

import candidate204
import package
from carplay import inspect_apple
from engine import inspect_inventory
from offline import restrict
from package import Blocked, decode, parent_handle, read_local, require

EXAMPLE = ROOT / "examples" / "synthetic.json"


def model():
    return {name: row["sha256"] for name, row in candidate204.policy().items()}


def review(path):
    record = decode(read_local(path, 256 << 10))
    require(
        type(record) is dict and "apple_carplay" in record,
        "Falta el escenario CarPlay.",
    )
    apple = record.pop("apple_carplay")
    require(
        type(apple) is dict and "sequence" in apple, "Falta la secuencia de eventos."
    )
    size = sum(r["size"] for r in candidate204.policy().values())
    inspect_inventory(record, size, candidate204=True)
    return inspect_apple(apple, expected_digest=candidate204.DIGEST)


def check_zip(path):
    # Select by content, then the verifier pins the bytes it actually processes.
    digest = package.sha(read_local(path, 6 << 20))
    if digest == package.DIGEST:
        return f"Base · {len(package.verify(path))} archivos íntegros"
    require(digest == candidate204.DIGEST, "ZIP alterado o versión sin referencia.")
    return f"204 · {len(candidate204.inspect(path))} archivos íntegros"


def write_report(path, data):
    path = Path(path).absolute()
    require(
        path.suffix.lower() == ".json"
        and ".." not in path.parts
        and not any(p.is_symlink() for p in path.parents),
        "Destino no permitido.",
    )
    require(not os.path.lexists(path), "Elige un nombre nuevo para el informe.")
    with parent_handle(path) as parent:
        temp = ".nbt-" + secrets.token_hex(16)
        fd = os.open(
            temp,
            os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_RDWR,
            0o600,
            dir_fd=parent,
        )
        try:
            with os.fdopen(fd, "w+b") as output:
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
                output.seek(0)
                require(output.read() == data)
                try:
                    os.link(
                        temp,
                        path.name,
                        src_dir_fd=parent,
                        dst_dir_fd=parent,
                        follow_symlinks=False,
                    )
                except OSError:
                    raise Blocked(
                        "Usa un nombre nuevo en una carpeta local APFS con permisos de escritura."
                    ) from None
        finally:
            os.unlink(temp, dir_fd=parent)


class Session:
    def __init__(self, *, strict=False):
        self.strict = strict
        self.events = []
        self.states = {
            "Paquete": "Sin verificar",
            "Escenario": "Sin revisar",
            "Simulación": "Sin ejecutar",
        }
        self.log("OFFLINE · NO-GO físico. Sin conexión al vehículo.")

    def log(self, message):
        self.events.append(
            datetime.now(UTC).isoformat(timespec="seconds") + "  " + message
        )

    def status(self):
        return self.states.copy()

    def _run(self, key, action):
        self.states[key] = "Bloqueado"
        try:
            message = action()
        except Blocked as exc:
            self.log(f"{key} · Bloqueado · {exc}")
            raise
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            OverflowError,
            RecursionError,
        ):
            self.log(f"{key} · Lectura o formato no válido.")
            raise Blocked("Lectura o formato no válido.") from None
        self.states[key] = message
        self.log(f"{key} · {message} · NO-GO físico.")

    def verify(self, path):
        self._run("Paquete", lambda: check_zip(path))

    def diagnose(self, path):
        def check():
            origin = review(path)
            if origin == "synthetic":
                return "Sintético · coherente"
            return "Declaración · sin verificar en banco"

        self._run("Escenario", check)

    def demo(self):
        self.diagnose(EXAMPLE)

    def simulate(self):
        def run():
            items = model()
            result = candidate204.exercise(items)
            cuts = candidate204.check_cuts(items)
            require(
                result["first_failure_fallback"] is None
                and result["after_failed_update"] == "a"
            )
            self.log("Primer fallo sin reserva. Actualización fallida conserva A.")
            return f"RAM · {cuts['first']} + {cuts['update']} cortes · 42 objetos"

        self._run("Simulación", run)

    def uninstall(self):
        def run():
            outcome = candidate204.exercise(model(), remove=True)
            require(outcome["removed"] and outcome["objects"] == 0)
            return "RAM · retiro en escenario nuevo · 0 objetos"

        self._run("Simulación", run)

    def export(self, path):
        require(not self.strict, "Exportación bloqueada en dry-run.")
        report = {
            "mode": "OFFLINE",
            "vehicle_go": False,
            "events": self.events,
            "status": self.status(),
        }
        write_report(
            path, json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8")
        )
        self.log("Informe local creado.")

    @staticmethod
    def credits():
        return (
            "NBT Safe Installer · Laboratorio público\n"
            "Código del laboratorio bajo GPLv3. Referencias externas con términos propios.\n"
            "JayJay3071, Valentin Radu, nanaisu y colaboradores. Ver NOTICE.md.\n"
            "Proyecto independiente, sin certificación de BMW ni Apple."
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Laboratorio OFFLINE · NO-GO físico")
    parser.add_argument(
        "--dry-run", action="store_true", help="Bloquea también la exportación local"
    )
    parser.add_argument(
        "action",
        nargs="?",
        choices=("gui", "demo", "simulate", "uninstall", "verify", "review"),
        default="gui",
    )
    parser.add_argument("path", nargs="?", type=Path)
    args = parser.parse_args(argv)
    if (args.path is not None) != (args.action in ("review", "verify")):
        parser.error("Solo verify y review requieren un archivo local.")
    if __name__ == "__main__":
        restrict(read_only=args.dry_run or args.action != "gui")
    session = Session(strict=args.dry_run)
    try:
        if args.action == "gui":
            import tkinter as tk

            from gui import build

            try:
                root = tk.Tk()
                build(root, session)
                root.mainloop()
            except tk.TclError:
                raise Blocked("Tk requiere una sesión gráfica local.") from None
            return 0
        if args.action == "review":
            session.diagnose(args.path)
        elif args.action == "verify":
            session.verify(args.path)
        else:
            {
                "simulate": session.simulate,
                "uninstall": session.uninstall,
                "demo": session.demo,
            }[args.action]()
    except (Blocked, ImportError) as exc:
        print(
            str(exc)
            if isinstance(exc, Blocked)
            else "Falta Tk para la interfaz gráfica.",
            file=sys.stderr,
        )
        return 1
    print(*session.events, sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
