"""Fase 1. Conserva huecos, separa excepciones y mide cobertura sin imputación."""
import csv
import gzip
import hashlib
import io
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .descargar import FIELDS, LEADS, periods, check, query

LIMA = timezone(timedelta(hours=-5))
OBS = ["temperatura_c", "rocio_c", "humedad_pct", "viento_kt", "direccion_deg",
       "qnh_hpa", "visibilidad_mi", "capa1", "base1_ft", "cavok", "viento_variable"]
FORE = [f"{s}_{h}h_c" for s in ("meteo", "gfs") for h in LEADS]
COLUMNS = ["hora_lima", "hora_utc", "estado", *OBS, *FORE]


def number(value):
    if value in ("M", "", None):
        return None
    x = float(value)
    if not math.isfinite(x):
        raise ValueError(f"Número no finito: {value}")
    return x


def observation(row):
    when = datetime.fromisoformat(row["valid"]).replace(tzinfo=LIMA)
    if row["station"] != "SPJC":
        raise ValueError("Estación no válida")
    if when.minute or when.second:
        return {}, ["fuera_de_hora"]
    report = row["metar"].strip()
    utc = when.astimezone(timezone.utc).strftime("%d%H%MZ")
    if not re.match(r"^(?:COR )?SPJC " + utc, report):
        return {"estado": "cabecera_invalida"}, ["cabecera_invalida"]
    if len(re.findall(r"[A-Z]{4} \d{6}Z", report)) != 1:
        return {"estado": "informe_multiple"}, ["informe_multiple"]
    issues = []
    t, dew, rh, speed, direction, visibility, height = [
        number(row[k]) for k in ("tmpc", "dwpc", "relh", "sknt", "drct", "vsby", "skyl1")]
    if t is None:
        issues.append("sin_temperatura")
    elif not -20 <= t <= 50 or not re.search(r"\b%02d/" % t, report):
        t = None
        issues.append("revisar_temperatura")
    if dew is not None and t is not None and dew > t:
        dew = rh = None
        issues.append("rocio_superior")
    if rh is not None and not 0 <= rh <= 100:
        rh = None
        issues.append("humedad_invalida")
    if speed is not None and not 0 <= speed <= 50:
        speed = None
        issues.append("revisar_viento")
    if direction is not None and not 0 <= direction <= 360:
        direction = None
        issues.append("direccion_invalida")
    if speed == 0 or "VRB" in report:
        direction = None
    q = re.search(r"\bQ(\d{4})\b", report)
    pressure = int(q[1]) if q and 950 <= int(q[1]) <= 1050 else None
    if pressure is None:
        issues.append("sin_qnh_valido")
    alt = number(row["alti"])
    if alt is not None and not 28 <= alt <= 31:
        issues.append("alti_atipico")
    sky = row["skyc1"].strip()
    cavok = int("CAVOK" in report.split(" RMK")[0].split(" BECMG")[0].split(" TEMPO")[0].split())
    values = [t, dew, rh, speed, direction, pressure, visibility,
              None if sky == "M" else sky, height, cavok, int("VRB" in report)]
    return dict(estado="con_temperatura" if t is not None else "sin_temperatura",
                **dict(zip(OBS, values, strict=True))), issues


def read_source(folder, src, a, b, metadata):
    p = folder / f"{src}-{a.year}.{'csv' if src == 'iem' else 'json'}"
    data = p.read_bytes()
    meta = json.loads(p.with_suffix(".meta.json").read_text())
    if meta["url"] != query(src, a, b) or meta["sha256"] != hashlib.sha256(data).hexdigest():
        raise ValueError(f"Origen o contenido alterado: {p}")
    content = data.decode("utf-8-sig")
    check(src, content, a, b)
    metadata[p.name] = meta
    if src == "iem":
        return list(csv.DictReader(io.StringIO(content)))
    forecast = json.loads(content)
    meta["grid"] = [forecast["latitude"], forecast["longitude"]]
    return forecast["hourly"]


def hourly(reports, a, b, forecasts, exceptions):
    by_time = defaultdict(list)
    for r in reports:
        when = datetime.fromisoformat(r["valid"])
        by_time[when].append(r)
    observations = {}
    for when, group in by_time.items():
        if len(group) > 1:
            obs, flags = {"estado": "duplicado"}, ["duplicado"]
        else:
            obs, flags = observation(group[0])
        for r in group:
            if flags:
                exceptions.append(dict(hora_lima=r["valid"], motivo="|".join(flags),
                                       tmpc=r["tmpc"], metar=r["metar"]))
        if not when.minute and not when.second:
            observations[when] = obs
    for i in range((b - a).days * 24):
        t = datetime(a.year, a.month, a.day) + timedelta(hours=i)
        local = t.replace(tzinfo=LIMA)
        row = dict(hora_lima=local.isoformat(timespec="minutes"),
                   hora_utc=local.astimezone(timezone.utc).isoformat(timespec="minutes"),
                   **observations.get(t, {"estado": "sin_informe"}))
        for src, series in forecasts.items():
            if series["time"][i] != t.isoformat(timespec="minutes"):
                raise ValueError("Desalineación de pronósticos")
            for lead, key in zip(LEADS, FIELDS, strict=True):
                row[f"{src}_{lead}h_c"] = number(series[key][i])
        yield row


def summarize(rows):
    counts = {k: sum(r.get(k) is not None for r in rows) for k in OBS + FORE}
    common = sum(all(r.get(k) is not None for k in ("temperatura_c", *FORE[:3])) for r in rows)
    return dict(horas=len(rows), **counts, comunes_meteo=common)


def gaps(rows, fields):
    for field in fields:
        start = None
        for i in range(len(rows) + 1):
            missing = i < len(rows) and rows[i].get(field) is None
            if missing and start is None:
                start = i
            if not missing and start is not None:
                yield dict(variable=field, desde=rows[start]["hora_lima"],
                           hasta=rows[i-1]["hora_lima"], horas=i-start)
                start = None


def as_csv(rows, columns):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def run(folder=Path("datos/raw"), out=Path("historico/corte")):
    out.mkdir(parents=True, exist_ok=True)
    provenance, exceptions, rows, months, years, inventory = {}, [], [], {}, {}, {}
    for a, b in periods():
        reports, meteo, gfs = [read_source(folder, src, a, b, provenance)
                               for src in ("iem", "meteo", "gfs")]
        part = list(hourly(reports, a, b, {"meteo": meteo, "gfs": gfs}, exceptions))
        rows.extend(part)
        years[a.year] = summarize(part)
        for m in range(1, 13):
            key = f"{a.year}-{m:02}"
            months[key] = summarize([r for r in part if r["hora_lima"].startswith(key)])
        payload = as_csv(part, COLUMNS)
        path = out / f"SPJC-{a.year}.csv.gz"
        path.write_bytes(gzip.compress(payload, mtime=0))
        inventory[path.name] = dict(sha256_csv=hashlib.sha256(payload).hexdigest(), filas=len(part))
    report = dict(total=summarize(rows), anual=years, estados=Counter(r["estado"] for r in rows),
                  incidencias=Counter(k for e in exceptions for k in e["motivo"].split("|")),
                  archivos=inventory)
    summary = [dict(mes=k, **v) for k, v in months.items()]
    holes = list(gaps(rows, ["temperatura_c", *FORE]))
    for name, entries, columns in [
        ("cobertura_mensual", summary, list(summary[0])),
        ("incidencias", exceptions, ["hora_lima", "motivo", "tmpc", "metar"]),
        ("huecos", holes, ["variable", "desde", "hasta", "horas"]),
    ]:
        (out / f"{name}.csv").write_bytes(as_csv(entries, columns))
    for name, obj in [("fuentes", provenance), ("resumen", report)]:
        (out / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    run()
