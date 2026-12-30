# SPDX-License-Identifier: GPL-3.0-only
"""Read-only checks on exported data. No protocol or USB implementation."""

from package import DIGEST, require

PHONE = "iPhone (synthetic)"
CHECKS = (
    "usb_data",
    "siri",
    "calls_in",
    "calls_out",
    "microphone",
    "music",
    "navigation_audio",
    "idrive_return",
    "oem_audio",
    "steering_wheel",
    "parking_priority",
    "parking_return",
    "sleep_wake",
)
FAILURES = ("usb_drops", "restarts", "frozen_frames", "audio_losses")
COUNTS = ("minutes", "parking_cycles", *FAILURES)
RUNTIME = (
    "carplay.off",
    "decoder.off",
    "disabled",
    "boot_guard_blocked",
    "unproven",
    "plugin_swap_pending",
)


PDC_PROFILE = {"front": True, "rear": True, "rear_camera": False}
PDC_AXLES = ("front", "rear")
PDC_PHASES = ("bmw_baseline", "carplay_music", "carplay_call", "carplay_navigation")
PDC_SIGNALS = ("display", "audible", "distance_response")


def inspect_pdc(pdc, sessions):
    """Validate declared observations only. Both axles must work in each context."""
    require(
        type(pdc) is dict
        and set(pdc)
        == {
            "profile",
            "observations",
            "front_without_reverse",
            "reverse_to_forward",
            "no_early_overlay",
            "no_pdc_faults",
        },
        "Falta el detalle de sensores delanteros y traseros.",
    )
    profile = pdc["profile"]
    require(
        type(profile) is dict
        and set(profile) == set(PDC_PROFILE)
        and all(profile[k] is expected for k, expected in PDC_PROFILE.items()),
        "Perfil incorrecto. Se requiere PDC delantero y trasero sin cámara.",
    )
    observations = pdc["observations"]
    require(
        type(observations) is dict and set(observations) == set(PDC_PHASES),
        "Falta la referencia BMW o un escenario de CarPlay.",
    )
    for phase in PDC_PHASES:
        readings = observations[phase]
        require(
            type(readings) is dict and set(readings) == set(PDC_AXLES),
            "Se necesitan observaciones de ambos ejes.",
        )
        for axle in PDC_AXLES:
            signals = readings[axle]
            if type(signals) is dict and axle == "front":
                require(
                    signals.get("audible") is True,
                    "#135 · Sin confirmación del tono PDC delantero.",
                )
            require(
                type(signals) is dict
                and set(signals) == set(PDC_SIGNALS)
                and all(value is True for value in signals.values()),
                "Falta confirmar imagen, sonido o respuesta a distancia del PDC "
                + ("delantero." if axle == "front" else "trasero."),
            )
    require(
        all(
            pdc[k] is True
            for k in (
                "front_without_reverse",
                "reverse_to_forward",
                "no_early_overlay",
                "no_pdc_faults",
            )
        ),
        "PDC sin confirmar en avance, transición de marcha o prioridad de pantalla.",
    )
    require(
        all(s["parking_cycles"] >= 1 for s in sessions),
        "Confirmar al menos un ciclo de PDC en cada arranque declarado.",
    )


def inspect_apple(record, *, expected_digest=DIGEST):
    """Return the declared source, never a physical go decision."""
    trace_required = (
        expected_digest != DIGEST
        and type(record) is dict
        and record.get("origin") == "bench_declaration"
    )
    traced = type(record) is dict and "sequence" in record
    require(
        not trace_required or traced,
        "204 · Falta la secuencia de PDC, llamada y reposo USB.",
    )
    require(
        type(record) is dict
        and set(record)
        == {
            "origin",
            "phone",
            "transport",
            "package_sha256",
            "ios_version",
            "inhibitors",
            "checks",
            "sessions",
            "pdc",
        }
        | ({"sequence"} if traced else set()),
        "Informe CarPlay incompleto.",
    )
    require(
        record["origin"] in ("synthetic", "bench_declaration")
        and record["phone"] == PHONE
        and record["transport"] == "USB"
        and record["package_sha256"] == expected_digest,
        "Perfil USB, teléfono o paquete incorrecto.",
    )
    ios = record["ios_version"]
    require(
        type(ios) is str
        and 2 <= len(ios.split(".")) <= 3
        and all(0 < len(v) <= 3 and v.isascii() and v.isdigit() for v in ios.split("."))
        and int(ios.split(".")[0]) > 0,
        "Versión de iOS incompleta.",
    )
    flags = record["inhibitors"]
    require(
        type(flags) is dict
        and set(flags) == set(RUNTIME)
        and all(v is False for v in flags.values()),
        "CarPlay bloqueado por marcador, arranque o intercambio pendiente.",
    )
    checks = record["checks"]
    if type(checks) is dict:
        require(
            checks.get("idrive_return") is True,
            "#313 · Retorno a iDrive sin confirmar.",
        )
        require(
            checks.get("sleep_wake") is True,
            "#173 · Pantalla sin verificar después del reposo.",
        )
        require(
            checks.get("usb_data") is True,
            "#245 · Conexión de datos USB sin confirmar.",
        )
    require(
        type(checks) is dict
        and set(checks) == set(CHECKS)
        and all(v is True for v in checks.values()),
        "Faltan controles de CarPlay, audio, iDrive o estacionamiento.",
    )
    sessions = record["sessions"]
    require(
        type(sessions) is list and 3 <= len(sessions) <= 100,
        "Se requieren al menos tres ciclos independientes.",
    )
    for index, sample in enumerate(sessions, 1):
        require(
            type(sample) is dict
            and set(sample) == {"cycle", *COUNTS}
            and all(type(v) is int and v >= 0 for v in sample.values())
            and sample["cycle"] == index
            and 1 <= sample["minutes"] <= 1440,
            "Ciclos incompletos o repetidos.",
        )
        require(
            not sample["restarts"],
            "#59 · Reinicio detectado. Detener y revisar recuperación independiente.",
        )
        require(
            not sample["audio_losses"],
            "#313 · Pérdida de audio. Comprobar llamadas, fuente BMW y retorno.",
        )
        require(
            not sample["usb_drops"],
            "#245 · Desconexión USB. Revisar cable de datos y repetir en banco.",
        )
        require(
            not any(sample[k] for k in FAILURES),
            "Incidencia de USB, reinicio, imagen o audio. Suspender ensayo.",
        )
    require(
        max(s["minutes"] for s in sessions) >= 60
        and sum(s["parking_cycles"] for s in sessions) >= 5,
        "Faltan una sesión de 60 minutos o cinco ciclos de estacionamiento.",
    )
    inspect_pdc(record["pdc"], sessions)
    if traced:
        inspect_sequence(sessions, record["sequence"], require_cable=trace_required)
    return record["origin"]


def check_payload(files):
    for name in ("nbt_carplay", "nbt_decoder", "native_service", "nbt_knob"):
        data = files.get("slot/" + name)
        require(
            type(data) is bytes
            and data[:6] == b"\x7fELF\x01\x01"
            and data[18:20] == b"\x03\x00",
            "Falta un componente nativo de CarPlay.",
        )
    boot = files.get("slot/boot.sh", b"")
    require(
        b"test -f $S/nbt_carplay -a ! -e $P/carplay.off -a -e $R/decoder.mode" in boot
        and b"test -f $S/nbt_decoder -a ! -e $P/decoder.off" in boot,
        "No se reconoce la selección del decodificador de CarPlay.",
    )


def _inspect_cable(row):
    """Session identifiers alone cannot establish that the cable stayed attached."""
    note = row["cable"]
    require(
        type(note) is dict
        and set(note)
        == {
            "connected_before_boot",
            "data_before_sleep_ms",
            "manual_replugs",
            "oem_process_stops",
        }
        and note["connected_before_boot"] is True,
        "204 · Falta confirmar el cable antes del arranque.",
    )
    for key in ("manual_replugs", "oem_process_stops"):
        require(
            type(note[key]) is int and note[key] == 0,
            "204 · Reconexión manual o interrupción de procesos originales sin descartar.",
        )
    ms = note["data_before_sleep_ms"]
    # _inspect_cycle has already validated the complete event order and types.
    require(
        type(ms) is int and row["events"][0][0] < ms < row["events"][1][0],
        "204 · Faltan datos USB entre el arranque y el reposo.",
    )


def inspect_sequence(sessions, cycles, *, require_cable=False):
    """Check declared transition order, never infer physical success from a trace."""
    require(
        type(cycles) is list and len(cycles) == len(sessions),
        "204 · Falta una secuencia de observaciones por arranque.",
    )
    contexts = set()
    previous_usb = set()
    keys = {"cycle", "usb_before", "usb_after", "events"}
    if require_cable:
        keys.add("cable")
    for sample, row in zip(sessions, cycles, strict=True):
        require(
            type(row) is dict
            and set(row) == keys
            and type(row["cycle"]) is int
            and row["cycle"] == sample["cycle"]
        )
        for key in ("usb_before", "usb_after"):
            ident = row[key]
            require(
                type(ident) is int and ident > 0 and ident not in previous_usb,
                "#245 · Sesión USB ausente, reutilizada o ambigua.",
            )
            previous_usb.add(ident)
        _inspect_cycle(row, sample, contexts)
        if require_cable:
            _inspect_cable(row)
    require(
        contexts == {"music", "call", "navigation"},
        "204 · Falta repetir PDC con música, llamada y navegación.",
    )


def _inspect_cycle(row, sample, contexts):
    events = row["events"]
    require(type(events) is list and events, "Sin observaciones de transición.")
    last = -1
    pending = iter(events)

    def event(name, owner, sound, generation, *, proximity=False):
        nonlocal last
        entry = next(pending, None)
        require(type(entry) is list and len(entry) == 6, "204 · Secuencia incompleta.")
        ms, kind, screen, audio, distance, usb = entry
        require(
            type(ms) is int
            and last < ms <= sample["minutes"] * 60000
            and type(usb) is int
            and usb == generation
            and kind == name,
            "204 · Señal desordenada, de otra sesión o sin confirmar.",
        )
        require(
            screen == owner and audio == sound and distance is proximity,
            "204 · Prioridad, tono, distancia o retorno de audio sin confirmar.",
        )
        last = ms

    before, after = row["usb_before"], row["usb_after"]
    event("boot_confirmed", "bmw", "bmw", before)
    event("sleep", "off", "off", 0)
    event("wake", "bmw", "bmw", after)
    event("usb_data", "carplay", "music", after)
    event("call", "carplay", "call", after)
    event("hangup", "carplay", "music", after)
    for _ in range(sample["parking_cycles"]):
        # Fixed observation points. OFF and the return to the map are separate.
        context = next(pending, None)
        require(
            type(context) is list
            and len(context) == 2
            and context[0] == "context"
            and context[1] in ("music", "call", "navigation")
        )
        source = context[1]
        contexts.add(source)
        event("front_button", "pdc", "front", after, proximity=True)
        event("reverse", "pdc", "rear", after, proximity=True)
        event("forward", "pdc", "front", after, proximity=True)
        event("pdc_off", "bmw", source, after)
        event("return", "carplay", source, after)
    event("menu", "bmw", "bmw", after)
    require(
        len(events) == 7 + 6 * sample["parking_cycles"],
        "204 · Eventos sin evaluar.",
    )
