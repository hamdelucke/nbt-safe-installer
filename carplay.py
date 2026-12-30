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
        keys.update(("cable", "pdc_samples", "continuity", "call_audio"))
    for sample, row in zip(sessions, cycles, strict=True):
        require(
            type(row) is dict
            and set(row) == keys
            and type(row["cycle"]) is int
            and row["cycle"] == sample["cycle"],
            "204 · Registro de arranque incompleto o incoherente.",
        )
        for key in ("usb_before", "usb_after"):
            ident = row[key]
            require(
                type(ident) is int and ident > 0 and ident not in previous_usb,
                "#245 · Sesión USB ausente, reutilizada o ambigua.",
            )
            previous_usb.add(ident)
        _inspect_cycle(row, sample, contexts, bench=require_cable)
        if require_cable:
            _inspect_cable(row)
            _inspect_pdc_samples(row)
            _inspect_continuity(row)
    require(
        contexts == {"music", "call", "navigation"},
        "204 · Falta repetir PDC con música, llamada y navegación.",
    )


# Lab sampling policy, not a hardware tolerance or an OEM timing guarantee.
MAX_SAMPLE_GAP_MS = 60_000


def _inspect_continuity(row):
    """Do not count a long idle gap as observed USB and OEM audio continuity."""
    observations = row["continuity"]
    require(
        type(observations) is list and observations,
        "Faltan observaciones de continuidad.",
    )
    events = row["events"]
    previous, end = events[3][0], events[-1][0]
    counter = 0
    for sample in observations:
        require(type(sample) is list and len(sample) == 5, "Muestra USB incompleta.")
        ms, generation, packets, sound, controls = sample
        require(
            type(ms) is int
            and previous < ms < end
            and ms - previous <= MAX_SAMPLE_GAP_MS
            and type(generation) is int
            and generation == row["usb_after"]
            and type(packets) is int
            and packets > counter
            and sound is True
            and controls is True,
            "Hueco de observación, sesión USB, audio o mando original sin confirmar.",
        )
        previous, counter = ms, packets
    require(end - previous <= MAX_SAMPLE_GAP_MS, "Falta cubrir el final de la sesión.")


def _inspect_pdc_samples(row):
    """Two observations per active phase. No assumed OEM distance threshold."""
    frames = row["pdc_samples"]
    events = row["events"]
    require(type(frames) is list, "Faltan muestras de estacionamiento.")
    expected = {"front_button": "front", "reverse": "rear", "forward": "front"}
    pending = iter(frames)
    for index, event in enumerate(events):
        # _inspect_cycle validates event order, separators and successors first.
        if event[1] not in expected:
            continue
        axle = expected[event[1]]
        until = events[index + 1][0]
        previous = None
        for zone in ("far", "near"):
            frame = next(pending, None)
            require(
                type(frame) is list and len(frame) == 6,
                "Faltan medidas de imagen, distancia o tono del PDC.",
            )
            ms, display, tone, mm, band, interval = frame
            require(
                type(ms) is int
                and event[0] <= ms < until
                and display == tone == axle
                and type(mm) is int
                and mm > 0
                and band == zone
                and type(interval) is int
                and interval >= 0,
                "Muestra PDC fuera de fase, incompleta o de otro eje.",
            )
            if previous is not None:
                start, distance, pulse = previous
                require(
                    start < ms and mm < distance and interval < pulse,
                    "No se acredita respuesta visual y acústica al acercamiento.",
                )
            previous = (ms, mm, interval)
    require(not list(pending), "Muestras de PDC adicionales.")


def _inspect_cycle(row, sample, contexts, *, bench):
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
            and last < ms < (sample["minutes"] * 60000 + (60000 if bench else 1))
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
        return ms

    before, after = row["usb_before"], row["usb_after"]
    event("boot_confirmed", "bmw", "bmw", before)
    event("sleep", "off", "off", 0)
    event("wake", "bmw", "bmw", after)
    event("usb_data", "carplay", "music", after)
    call_started = event("call", "carplay", "call", after)
    call_ended = event("hangup", "carplay", "music", after)
    if bench:
        observed = row["call_audio"]
        require(
            type(observed) is dict
            and set(observed) == {"mic_audible_at_remote_ms", "remote_audible_in_car_ms"}
            and all(type(ms) is int and call_started < ms < call_ended for ms in observed.values()),
            "204 · Falta confirmar el audio en ambos sentidos durante la llamada.",
        )
        event("siri", "carplay", "siri", after)
        event("siri_end", "carplay", "music", after)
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
        during_call = bench and source == "call"
        if during_call:
            event("call", "carplay", "call", after)
        event("front_button", "pdc", "front", after, proximity=True)
        event("reverse", "pdc", "rear", after, proximity=True)
        event("forward", "pdc", "front", after, proximity=True)
        event("pdc_off", "bmw", source, after)
        event("return", "carplay", source, after)
        if during_call:
            event("hangup", "carplay", "music", after)
    event("menu", "bmw", "bmw", after)
    require(
        not list(pending),
        "204 · Eventos sin evaluar.",
    )
    if bench:
        require(
            events[0][0] == 0 and last // 60000 == sample["minutes"],
            "Duración de la secuencia incompatible con los minutos declarados.",
        )
