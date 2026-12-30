"""Seguimiento retrospectivo del diario prospectivo. No altera las emisiones."""
from collections import Counter
from contextlib import closing
from datetime import datetime
import math
import sqlite3
from statistics import mean

from etl.almacen import DB, dumps, iso, replace_file
from modelos.plazos import HORIZONS, subfolder
from .emision import FOLDER, HOUR, clock, download, emit, parse

WINDOW = 14 * 24
LABELS = {"local": "Entre Horas", "ultima": "Última lectura", "meteo": "Open-Meteo"}


def metrics(errors):
    if not errors:
        return None
    return dict(mae=mean(map(abs, errors)), sesgo=mean(errors),
                rmse=math.sqrt(mean(x*x for x in errors)),
                dentro_1c=100*mean(abs(x) <= 1 for x in errors))


def assess(records, observed, first, end, now, horizon=24):
    counts = Counter()
    errors = {key: [] for key in LABELS}
    stamp = first
    while stamp <= end:
        pair = records.get(stamp, {})
        local = pair.get("local")
        meteo = pair.get("meteo")
        for key in ("local", "meteo"):
            if key in pair:
                counts[key] += 1
            elif stamp - horizon*HOUR < now:
                counts["sin_"+key] += 1
        if local:
            counts[f"demora_{local['demora_h']}"] += 1
        if stamp <= now:
            counts["vencidas"] += 1
            actual = observed.get(stamp)
            if actual is None:
                counts["sin_medicion"] += 1
            elif local and meteo:
                counts["pares"] += 1
                errors["local"].append(local["local_c"] - actual)
                errors["ultima"].append(local["ultima_c"] - actual)
                errors["meteo"].append(meteo["open_meteo_c"] - actual)
        stamp += HOUR
    return counts, {key: metrics(err) for key, err in errors.items()}


def section(title, first, last, counts, scores):
    lines = [f"## {title}", "", f"Del {first:%d/%m/%Y %H:%M} al {last:%d/%m/%Y %H:%M}.",
             "", f"- Pronósticos guardados de Entre Horas y Open-Meteo: {counts['local']} y {counts['meteo']}.",
             f"- Horas sin emisión al vencer el plazo, respectivamente: {counts['sin_local']} y {counts['sin_meteo']}.",
             f"- Lecturas con 1, 2 y 3 h de margen: {counts['demora_1']}, {counts['demora_2']} y {counts['demora_3']}.",
             f"- Horas transcurridas: {counts['vencidas']}. Sin medición: {counts['sin_medicion']}. "
             f"Comparables: {counts['pares']}.", ""]
    if not counts["pares"]:
        return lines + ["Aún no hay horas con ambas predicciones y medición.", ""]
    lines += ["| Método | MAE °C | Sesgo °C | RMSE °C | Dentro de ±1 °C |",
              "|---|---:|---:|---:|---:|"]
    for key, m in scores.items():
        lines.append(f"| {LABELS[key]} | {m['mae']:.3f} | {m['sesgo']:+.3f} | "
                     f"{m['rmse']:.3f} | {m['dentro_1c']:.1f} % |")
    if counts["pares"] >= 24:
        for key in ("ultima", "meteo"):
            if scores["local"]["mae"] > scores[key]["mae"]:
                lines += ["", f"**Revisar precisión.** El error absoluto medio local supera al de {LABELS[key]}."]
    return lines + [""]


def common_scores(logs, observed, first, last, now):
    """Una hora solo entra si las tres parejas se emitieron y SPJC ya la midió."""
    common = {t: v for t, v in observed.items()
              if first <= t <= last and t <= now and v is not None
              and all(logs[h].get(t, {}).keys() >= {"local", "meteo"} for h in HORIZONS)}
    scores = {}
    for h in HORIZONS:
        scores[h] = {key: metrics([logs[h][t][kind][field] - value for t, value in common.items()])
                     for key, kind, field in (("local", "local", "local_c"),
                                              ("ultima", "local", "ultima_c"),
                                              ("meteo", "meteo", "open_meteo_c"))}
    return len(common), scores


def joint_section(title, logs, observed, first, last, now):
    count, scores = common_scores(logs, observed, first, last, now)
    elapsed = max(0, min(WINDOW, (now-first)//HOUR + 1))
    lines = [f"## {title}", "", f"Del {first:%d/%m/%Y %H:%M} al {last:%d/%m/%Y %H:%M}.",
             "", f"**{count} de {WINDOW} horas comparables** · {elapsed} transcurridas.",
             "", "Cada hora requiere una medición de SPJC y los pronósticos de Entre Horas "
             "y Open-Meteo a 24, 48 y 72 horas.", ""]
    if count:
        lines += ["Error absoluto medio en °C sobre las mismas horas. Un valor menor indica menos error.", "",
                  "| Plazo | Entre Horas | Open-Meteo | Última lectura |", "|---|---:|---:|---:|"]
        for h, m in scores.items():
            lines.append(f"| {h} h | {m['local']['mae']:.3f} | {m['meteo']['mae']:.3f} | "
                         f"{m['ultima']['mae']:.3f} |")
        lines.append("")
    return lines


def report(db, folder, batches, now):
    logs = {h: result[0] for h, result in batches.items()}
    starts = [min(log) for log in logs.values() if log]
    current = now.replace(minute=0, second=0, microsecond=0)
    observed = {datetime.fromisoformat(t): v for t, v in db.execute(
        "SELECT hora_lima, temperatura_c FROM horas WHERE hora_lima BETWEEN ? AND ?",
        (iso(min(starts, default=current)), iso(current)))}
    lines = ["# Entre Horas · Prueba en vivo en el Callao", "",
             f"Última hora revisada: {current:%d/%m/%Y %H:%M} (Lima).",
             "", "## Última ronda de pronósticos", "",
             "| Plazo | Hora objetivo | Entre Horas | Open-Meteo | Lectura usada |",
             "|---|---|---:|---:|---|"]
    for h, (log, target, _, _) in batches.items():
        pair = log.get(target, {})
        own, ref = pair.get("local"), pair.get("meteo")
        a = f"{own['local_c']:.2f} °C" if own else "Pendiente"
        b = f"{ref['open_meteo_c']:.2f} °C" if ref else "Pendiente"
        reading = datetime.fromisoformat(own["lectura"]).strftime("%d/%m %H:%M") if own else "—"
        lines.append(f"| {h} h | {target:%d/%m/%Y %H:%M} | {a} | {b} | {reading} |")
    lines += ["", "Cada fila apunta a una fecha distinta. Los resultados se evalúan al llegar la "
              "medición del aeropuerto. Las revisiones actualizan los errores y conservan los pronósticos.", ""]
    if len(starts) == len(HORIZONS):
        first = max(starts)
        last = first + (WINDOW-1)*HOUR
        lines += joint_section("Comparación conjunta · primeros 14 días", logs, observed, first, last, now)
        if current > last:
            lines += joint_section("Comparación conjunta · últimos 14 días", logs, observed,
                                   current-(WINDOW-1)*HOUR, current, now)
    else:
        lines += ["La comparación conjunta espera la primera emisión de cada plazo.", ""]
    for h, log in logs.items():
        if not log:
            continue
        first = min(log)
        last = first + (WINDOW-1)*HOUR
        lines += section(f"{h} h · Primeras 336 horas objetivo", first, last,
                         *assess(log, observed, first, last, now, h))
        if current > last:
            start = current - (WINDOW-1)*HOUR
            lines += section(f"{h} h · Últimas 336 horas", start, current,
                             *assess(log, observed, start, current, now, h))
    lines += ["[Método y fuentes](../../../sombra/README.md)", ""]
    path = folder / "README.md"
    content = "\n".join(lines).encode()
    if not path.exists() or path.read_bytes() != content:
        replace_file(path, content)


def cycle(db, folder, now=clock, request=download):
    started = now()
    base = started.replace(minute=0, second=0, microsecond=0) + HOUR
    # Una sola descarga por ronda, únicamente si queda alguna referencia pendiente.
    cache = {}

    def fetch(target):
        if not cache:
            try:
                cache["data"] = request((base+min(HORIZONS)*HOUR).date(),
                                        (base+max(HORIZONS)*HOUR).date())
            except Exception as exc:
                cache["error"] = str(exc)
        if "error" in cache:
            raise ValueError(cache["error"])
        return parse(cache["data"], target)

    batches = {}
    failures = []
    for h in HORIZONS:
        try:
            batches[h] = emit(db, folder/subfolder(h), now, fetch, horizon=h, started=started)
        except Exception as exc:
            failures.append(f"{h} h: {exc}")
            continue
        _, target, events, issues = batches[h]
        for issue in issues:
            print(f"::warning::{h} h · "+issue.replace("\n", " ").replace("\r", " "))
        print(dumps(dict(horizonte_h=h, objetivo=iso(target),
                         guardados=[e["tipo"] for e in events], avisos=issues)))
    if failures:
        raise ValueError(" | ".join(failures))
    report(db, folder, batches, now())
    return batches


def run(database=DB, folder=FOLDER):
    with closing(sqlite3.connect(database.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        cycle(db, folder)


if __name__ == "__main__":
    run()
