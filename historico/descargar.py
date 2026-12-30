"""Extrae observaciones IEM y pronósticos archivados para SPJC por año local."""
import argparse
import csv
import hashlib
import io
import json
import time
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
METEO = "https://previous-runs-api.open-meteo.com/v1/forecast"
VARIABLES = "tmpc dwpc relh drct sknt alti mslp vsby skyc1 skyl1 p01i metar".split()
LEADS = (24, 48, 72)
FIELDS = [f"temperature_2m_previous_day{h // 24}" for h in LEADS]
START, STOP = date(2022, 1, 1), date(2026, 12, 30)  # final exclusivo


def periods():
    start = START
    while start < STOP:
        end = min(STOP, date(start.year + 1, 1, 1))
        yield start, end
        start = end


def query(source, a, b):
    if source == "iem":
        return IEM + "?" + urlencode(dict(
            station="SPJC", data=VARIABLES,
            year1=a.year, month1=a.month, day1=a.day,
            year2=b.year, month2=b.month, day2=b.day,
            tz="America/Lima", format="onlycomma", latlon="no", elev="no",
            missing="M", trace="T", direct="no", report_type=3), doseq=True)
    params = dict(latitude=-12.02329, longitude=-77.10802, elevation=13,
                  hourly=",".join(FIELDS), timezone="America/Lima",
                  start_date=a, end_date=b - timedelta(days=1))
    if source == "gfs":
        params["models"] = "gfs_global"
    return METEO + "?" + urlencode(params)


def check(source, body, start, end):
    if source == "iem":
        rows = csv.DictReader(io.StringIO(body))
        if not set(["station", "valid", *VARIABLES]) <= set(rows.fieldnames or ()):
            raise ValueError("Columnas inesperadas de IEM")
        times = []
        for r in rows:
            t = datetime.fromisoformat(r["valid"])
            if r["station"] != "SPJC" or not start <= t.date() < end or r["metar"] is None:
                raise ValueError(f"Registro fuera de la consulta o incompleto: {r}")
            times.append(t)
        if not times or min(times).date() > start + timedelta(days=2) or max(times).date() < end - timedelta(days=3):
            raise ValueError(f"Revisar límites IEM: {len(times)} registros")
        return len(times)
    d = json.loads(body)
    if d["utc_offset_seconds"] != -18000 or d["timezone"] != "America/Lima":
        raise ValueError("Huso horario inesperado")
    h = d["hourly"]
    expected = [(datetime.combine(start, datetime.min.time()) + timedelta(hours=i)).isoformat(timespec="minutes")
                for i in range((end-start).days * 24)]
    if expected != h["time"]:
        raise ValueError(f"Calendario incompleto: {len(h['time'])} / {len(expected)}")
    for f in FIELDS:
        if len(h[f]) != len(expected) or d["hourly_units"][f] != "°C":
            raise ValueError(f"Serie no válida: {f}")
    return [sum(x is not None for x in h[f]) for f in FIELDS]


def fetch(folder, source, a, b, refresh=False):
    url = query(source, a, b)
    path = folder / f"{source}-{a.year}.{'csv' if source == 'iem' else 'json'}"
    metadata = path.with_suffix(".meta.json")
    if path.exists() and metadata.exists() and not refresh:
        meta = json.loads(metadata.read_text())
        if meta["url"] == url and meta["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest():
            return
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent": "EntreHoras/1.0 (github.com/alanperez2006/entre-horas)"})
            with urlopen(req, timeout=120) as response:
                data = response.read()
            count = check(source, data.decode("utf-8-sig"), a, b)
            meta = dict(url=url, retrieved_utc=datetime.now(timezone.utc).isoformat(),
                        sha256=hashlib.sha256(data).hexdigest(), count=count)
            path.write_bytes(data)
            metadata.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
            print(path, len(data), count, flush=True)
            return
        except (OSError, ValueError, KeyError) as exc:
            print(source, a, exc, flush=True)
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--destino", type=Path, default=Path("datos/raw"))
    parser.add_argument("--fuente", choices=["iem", "meteo", "gfs", "todas"], default="todas")
    parser.add_argument("--renovar", action="store_true")
    args = parser.parse_args()
    args.destino.mkdir(parents=True, exist_ok=True)
    for src in (["iem", "meteo", "gfs"] if args.fuente == "todas" else [args.fuente]):
        for first, stop in periods():
            fetch(args.destino, src, first, stop, args.renovar)
