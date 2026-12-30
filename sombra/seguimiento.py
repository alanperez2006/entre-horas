"""Seguimiento retrospectivo del diario prospectivo. No altera las emisiones."""
from collections import Counter
from contextlib import closing
from datetime import datetime
import math
import sqlite3
from statistics import mean

from etl.almacen import DB, dumps, iso, replace_file
from .emision import FOLDER, HOUR, clock, emit

WINDOW = 14 * 24
LABELS = {"local": "Entre Horas", "ultima": "Última lectura", "meteo": "Open-Meteo"}


def metrics(errors):
    if not errors:
        return None
    return dict(mae=mean(map(abs, errors)), sesgo=mean(errors),
                rmse=math.sqrt(mean(x*x for x in errors)),
                dentro_1c=100*mean(abs(x) <= 1 for x in errors))


def assess(records, observed, first, end, now):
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
            elif stamp - 24*HOUR < now:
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


def report(db, folder, records, target, now):
    if not records:
        return
    first = min(records)
    last = first + (WINDOW-1)*HOUR
    current = now.replace(minute=0, second=0, microsecond=0)
    observed = {datetime.fromisoformat(t): v for t, v in db.execute(
        "SELECT hora_lima, temperatura_c FROM horas WHERE hora_lima BETWEEN ? AND ?",
        (iso(first), iso(current)))}
    # El informe cambia al cambiar la hora o los datos, no con cada reintento.
    lines = ["# Entre Horas · Seguimiento de SPJC", "",
             f"Última hora revisada: {current:%d/%m/%Y %H:%M} (Lima).",
             "", "Solo se puntúan horas con ambos pronósticos previos y una medición válida. "
             "Las correcciones del aeropuerto actualizan las métricas sin modificar los pronósticos.", ""]
    if target in records:
        lines += [f"## Objetivo del {target:%d/%m/%Y a las %H:%M}", ""]
        for kind, field in (("local", "local_c"), ("meteo", "open_meteo_c")):
            item = records[target].get(kind)
            if item:
                sent = datetime.fromisoformat(item["emitido"])
                lines += [f"- {LABELS[kind]}: {item[field]:.2f} °C, guardado el {sent:%d/%m a las %H:%M:%S}."]
            else:
                lines += [f"- {LABELS[kind]} pendiente."]
        lines += [""]
    lines += section("Primeras 336 horas objetivo", first, last,
                     *assess(records, observed, first, last, now))
    if current > last:
        start = current - (WINDOW-1)*HOUR
        lines += section("Últimas 336 horas", start, current, *assess(records, observed, start, current, now))
    lines += ["[Método y fuentes](../../../sombra/README.md)", ""]
    path = folder / "README.md"
    content = "\n".join(lines).encode()
    if not path.exists() or path.read_bytes() != content:
        replace_file(path, content)


def run(database=DB, folder=FOLDER):
    with closing(sqlite3.connect(database.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        records, target, events, issues = emit(db, folder)
        report(db, folder, records, target, clock())
        for issue in issues:
            print("::warning::"+issue.replace("\n", " ").replace("\r", " "))
        print(dumps(dict(objetivo=iso(target), guardados=[e["tipo"] for e in events], avisos=issues)))


if __name__ == "__main__":
    run()
