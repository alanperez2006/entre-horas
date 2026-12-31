"""Registro de operación. Separa las ejecuciones de la precisión de los modelos."""
from datetime import datetime, timedelta
from pathlib import Path
import json

from etl.almacen import DELTA, dumps, replace_file
from historico.preparar import LIMA
from modelos.plazos import HORIZONS, subfolder
from sombra.emision import FOLDER, read_log

FOLDER_MONITOR = DELTA / "monitoreo"
START = datetime(2026, 12, 31, 10, 0, tzinfo=LIMA)
HOUR = timedelta(hours=1)
SOURCES = ("iem", "meteo", "gfs", "gfs_global_run")


def stamp(value):
    return value.astimezone(LIMA).isoformat(timespec="seconds")


def hour(value):
    return value.astimezone(LIMA).replace(minute=0, second=0, microsecond=0)


def classify(error):
    text = str(error).lower()
    if "429" in text or "too many requests" in text:
        return "limite"
    if isinstance(error, TimeoutError) or "timeout" in text or "timed out" in text:
        return "demora"
    return "error"


def observation(archive):
    try:
        days = json.loads(archive.read_text())["days"]
        return max((datetime.fromisoformat(f"{d}T{i:02d}:00-05:00")
                    for d, data in days.items() for i, v in enumerate(data["observed"])
                    if v is not None), default=None)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def record(started, finished, executor, scheduled, result, batches, archive, fatal=False, shadow_error=False):
    errors = {e.get("fuente"): classify(e.get("error")) for e in (result or {}).get("errores", [])}
    sources = {key: errors.get(key, "ok" if result and not fatal else "sin_registro") for key in SOURCES}
    if result and not result.get("ciclos_consultados") and "gfs_global_run" not in errors:
        sources["gfs_global_run"] = "sin_consulta"
    forecasts = {}
    for h in HORIZONS:
        batch = (batches or {}).get(h)
        if batch is None:
            forecasts[str(h)] = {"local": "sin_registro", "referencia": "sin_registro"}
            continue
        journal, target, _, issues = batch
        pair = journal.get(target, {})
        reference_issue = next((i for i in issues if "Open-Meteo" in i), None)
        forecasts[str(h)] = {"objetivo": stamp(target), "local": "ok" if "local" in pair else "pendiente",
                             "referencia": "ok" if "meteo" in pair else classify(reference_issue) if reference_issue else "pendiente"}
    reading = observation(archive)
    failed = fatal or shadow_error
    partial = (failed or bool(errors) or any(x["local"] != "ok" or x["referencia"] != "ok"
                                            for x in forecasts.values()))
    return dict(inicio=stamp(started), fin=stamp(finished), ejecutor=executor,
                programada=stamp(scheduled) if scheduled else None,
                retraso_s=int((started-scheduled).total_seconds()) if scheduled else None,
                duracion_s=max(0, int((finished-started).total_seconds())),
                estado="fallo" if fatal else "parcial" if partial else "ok",
                fuentes=sources, emisiones=forecasts,
                evaluacion="sin_registro" if fatal else "error" if shadow_error else "ok",
                ultima_medicion=stamp(reading) if reading is not None else None,
                revisiones=(result or {}).get("revisiones"))


def read_attempts(folder):
    rows = []
    for file in sorted(folder.glob("????-??.jsonl")):
        rows.extend(json.loads(line) for line in file.read_text().splitlines() if line.strip())
    return sorted(rows,key=lambda x: x["fin"])


def summarize(entries, logs, now, since=START):
    # Solo horas cerradas desde el inicio programado. La hora en curso se muestra aparte.
    end = hour(now)
    first = max(hour(since), end-24*HOUR)
    slots = [first+i*HOUR for i in range(max(0, (end-first)//HOUR))]
    attempts = {hour(datetime.fromisoformat(e["inicio"])) for e in entries if e["ejecutor"] == "AlanBot"}
    statuses = []
    for slot in slots:
        local, reference = [], []
        for h in HORIZONS:
            pair = logs[h].get(slot+(h+1)*HOUR, {})
            local.append("local" in pair)
            reference.append("meteo" in pair)
        statuses.append(dict(hora=stamp(slot), ejecucion=slot in attempts,
                             local=sum(local), referencia=sum(reference)))
    prev = next((x for x in reversed(entries) if x["ejecutor"] == "AlanBot"), None)
    coverage = {str(h): dict(local=sum("local" in logs[h].get(slot+(h+1)*HOUR,{}) for slot in slots),
                              referencia=sum("meteo" in logs[h].get(slot+(h+1)*HOUR,{}) for slot in slots))
                for h in HORIZONS}
    return dict(version=1, inicio_seguimiento=stamp(since), generado=stamp(now),
                ultima=entries[-1] if entries else None, ultima_automatica=prev,
                ventana=dict(desde=stamp(first) if slots else None, hasta=stamp(end),
                             horas=len(slots), con_ejecucion=sum(s["ejecucion"] for s in statuses),
                             emisiones=coverage, detalle=statuses))


def save_attempt(entry, folder=FOLDER_MONITOR, shadow=FOLDER, since=START):
    path = folder / f"{entry['inicio'][:7]}.jsonl"
    previous = path.read_bytes() if path.exists() else b""
    replace_file(path, previous + (dumps(entry)+"\n").encode())
    logs = {}
    for h in HORIZONS:
        try:
            logs[h] = read_log(shadow/subfolder(h), h)
        except (ValueError, OSError, KeyError, TypeError):
            logs[h] = None
    # No etiquetar un diario ilegible como emisiones perdidas.
    if any(v is None for v in logs.values()):
        summary = dict(version=1, inicio_seguimiento=stamp(since), generado=entry["fin"],
                       ultima=entry, ventana=None, advertencia="diario_no_verificable")
    else:
        summary = summarize(read_attempts(folder), logs, datetime.fromisoformat(entry["fin"]), since)
    replace_file(folder/"estado.json", (dumps(summary)+"\n").encode())
    return summary
