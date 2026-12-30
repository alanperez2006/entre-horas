"""Diario de emisiones prospectivas. Solo se agregan pronósticos con 24 h de margen."""
from datetime import datetime
import json
import math
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from etl.almacen import DELTA, dumps, iso, replace_file
from historico.preparar import LIMA
from .local import HOUR, MODEL, TEMP, predict, vector

FOLDER = DELTA / "sombra"
API = "https://api.open-meteo.com/v1/forecast"


def clock():
    return datetime.now(LIMA)


def live_reference(target):
    params = dict(latitude=-12.02329, longitude=-77.10802, elevation=13,
                  hourly="temperature_2m", timezone="America/Lima",
                  start_date=target.date(), end_date=target.date())
    req = Request(API+"?"+urlencode(params), headers={"User-Agent": "EntreHoras/3.0"})
    with urlopen(req, timeout=12) as response:
        return parse(json.load(response), target)


def parse(data, target):
    if (data["utc_offset_seconds"] != -18000 or data["hourly_units"]["temperature_2m"] != "°C"
            or data["elevation"] != 13 or not abs(data["latitude"]+12.02329) < 0.5
            or not abs(data["longitude"]+77.10802) < 0.5):
        raise ValueError("Metadatos incompatibles en Open-Meteo")
    hourly = data["hourly"]
    stamp = target.strftime("%Y-%m-%dT%H:00")
    if hourly["time"].count(stamp) != 1 or len(hourly["temperature_2m"]) != len(hourly["time"]):
        raise ValueError("Hora objetivo ausente o ambigua")
    value = hourly["temperature_2m"][hourly["time"].index(stamp)]
    if type(value) not in (float, int) or not -20 <= value <= 50:
        raise ValueError("Temperatura de referencia inválida")
    return dict(open_meteo_c=value, cuadricula=[data["latitude"], data["longitude"]])


def candidate(db, target, now):
    # Se usa la instantánea ya persistida por el ETL, nunca una hora futura.
    anchor = target - 24*HOUR
    start = iso(target - 195*HOUR)
    history = {}
    for row in db.execute("""
        SELECT o.*, (SELECT recibido_utc FROM revisiones r
            WHERE r.fuente='iem' AND r.hora_lima=o.hora_lima
            ORDER BY r.id DESC LIMIT 1) recibido
        FROM observaciones o WHERE o.hora_lima>=? AND o.hora_lima<?""", (start, iso(anchor))):
        stamp = datetime.fromisoformat(row["hora_lima"])
        if stamp <= now and (not row["recibido"] or datetime.fromisoformat(row["recibido"]) <= now):
            history[stamp] = row
    for delay in (1, 2, 3):
        last = anchor - delay*HOUR
        row = history.get(last)
        if row is None or row[TEMP] is None or not row["recibido"]:
            continue
        values = vector(history, target, delay)
        value = predict(values)
        if not math.isfinite(value) or not -20 <= value <= 50:
            raise ValueError("Predicción local inválida")
        return dict(local_c=value, ultima_c=row[TEMP], lectura=iso(last), demora_h=delay,
                    recibido_utc=row["recibido"], modelo=MODEL["sha256"], entradas=values)
    return None


def read_log(folder):
    records = {}
    for path in sorted(folder.glob("????-??.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            stamp = datetime.fromisoformat(event["objetivo"])
            sent = datetime.fromisoformat(event["emitido"])
            kind = event["tipo"]
            pair = records.setdefault(stamp, {})
            if (kind not in ("local", "meteo") or kind in pair
                    or not 24*HOUR <= stamp-sent <= 25*HOUR):
                raise ValueError(f"Emisión duplicada o fuera de plazo en {path}")
            pair[kind] = event
    return records


def emit(db, folder=FOLDER, now=clock, fetch=live_reference):
    started = now().astimezone(LIMA)
    target = started.replace(minute=0, second=0, microsecond=0) + 25*HOUR
    records = read_log(folder)
    pair = records.get(target, {})
    events, issues = [], []

    def add(kind, data):
        sent = now().astimezone(LIMA)
        if not 24*HOUR <= target-sent <= 25*HOUR:
            issues.append("se cruzó el límite de emisión")
            return
        event = dict(objetivo=iso(target), emitido=sent.isoformat(timespec="seconds"),
                     tipo=kind, **data)
        events.append(event)
        records.setdefault(target, {})[kind] = event

    if "local" not in pair:
        forecast = candidate(db, target, started)
        if forecast:
            add("local", forecast)
        else:
            issues.append("sin lectura de SPJC en las tres horas admitidas")
    if "meteo" not in pair:
        try:
            add("meteo", fetch(target))
        except (OSError, ValueError, KeyError, TypeError, IndexError, EOFError) as exc:
            issues.append("Open-Meteo pendiente: "+str(exc))
    if events:
        path = folder / f"{target:%Y-%m}.jsonl"
        previous = path.read_bytes() if path.exists() else b""
        replace_file(path, previous + "".join(dumps(e)+"\n" for e in events).encode())
    return records, target, events, issues
