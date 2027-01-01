"""Diario de emisiones prospectivas. Cada plazo conserva sus emisiones originales."""
from datetime import datetime
from functools import lru_cache
from http.client import HTTPException
import json
import math
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from etl.almacen import DELTA, ROOT, dumps, iso, replace_file
from modelos.plazos import subfolder
from historico.preparar import LIMA
from .local import HOUR, MODEL, TEMP, predict, vector

FOLDER = DELTA / "sombra"
API = "https://api.open-meteo.com/v1/forecast"


def clock():
    return datetime.now(LIMA)


def download(first, last):
    params = dict(latitude=-12.02329, longitude=-77.10802, elevation=13,
                  hourly="temperature_2m", timezone="America/Lima",
                  start_date=first, end_date=last)
    req = Request(API+"?"+urlencode(params), headers={"User-Agent": "EntreHoras/3.0"})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=12) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in (500, 502, 503, 504) or attempt == 2:
                raise
            exc.close()
        except (TimeoutError, URLError, ConnectionError, HTTPException):
            if attempt == 2:
                raise
        sleep(3 * (attempt + 1))


def live_reference(target):
    return parse(download(target.date(), target.date()), target)


@lru_cache(maxsize=3)
def load_model(horizon):
    subdir = subfolder(horizon)
    if horizon == 24:
        return MODEL
    base = ROOT / "modelos" / subdir
    model = json.loads((base/"local.json").read_text(encoding="utf-8"))
    manifest = (base/"resultados/modelos.sha256").read_text().splitlines()
    if (model["horizonte_h"] != horizon or f"{model['sha256']}  local.joblib" not in manifest):
        raise ValueError(f"Modelo incompatible con el plazo de {horizon} h")
    return model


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


def candidate(db, target, now, horizon=24):
    # Se usa la instantánea ya persistida por el ETL, nunca una hora futura.
    model = load_model(horizon)
    anchor = target - horizon*HOUR
    # Siete días anteriores a la emisión más tres horas de posible demora.
    start = iso(anchor - (7*24+3)*HOUR)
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
        values = vector(history, target, delay, model)
        value = predict(values, model)
        if not math.isfinite(value) or not -20 <= value <= 50:
            raise ValueError("Predicción local inválida")
        return dict(local_c=value, ultima_c=row[TEMP], lectura=iso(last), demora_h=delay,
                    recibido_utc=row["recibido"], modelo=model["sha256"], entradas=values)
    return None


def read_log(folder, horizon=24):
    records = {}
    for path in sorted(folder.glob("????-??.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            stamp = datetime.fromisoformat(event["objetivo"])
            sent = datetime.fromisoformat(event["emitido"])
            kind = event["tipo"]
            pair = records.setdefault(stamp, {})
            if (kind not in ("local", "meteo") or kind in pair
                    or event.get("horizonte_h", 24) != horizon
                    or not horizon*HOUR <= stamp-sent <= (horizon+1)*HOUR):
                raise ValueError(f"Emisión duplicada o fuera de plazo en {path}")
            pair[kind] = event
    return records


def emit(db, folder=FOLDER, now=clock, fetch=live_reference, *, horizon=24, started=None):
    started = (started or now()).astimezone(LIMA)
    target = started.replace(minute=0, second=0, microsecond=0) + (horizon+1)*HOUR
    records = read_log(folder, horizon)
    pair = records.get(target, {})
    events, issues = [], []

    def add(kind, data):
        sent = now().astimezone(LIMA)
        if not horizon*HOUR <= target-sent <= (horizon+1)*HOUR:
            issues.append("se cruzó el límite de emisión")
            return
        event = dict(objetivo=iso(target), emitido=sent.isoformat(timespec="seconds"),
                     tipo=kind, horizonte_h=horizon, **data)
        events.append(event)
        records.setdefault(target, {})[kind] = event

    if "local" not in pair:
        forecast = candidate(db, target, started, horizon)
        if forecast:
            add("local", forecast)
        else:
            issues.append("sin lectura de SPJC en las tres horas admitidas")
    if "meteo" not in pair:
        try:
            add("meteo", fetch(target))
        except (OSError, HTTPException, ValueError, KeyError, TypeError, IndexError, EOFError) as exc:
            issues.append("Open-Meteo pendiente: "+str(exc))
    if events:
        path = folder / f"{target:%Y-%m}.jsonl"
        previous = path.read_bytes() if path.exists() else b""
        replace_file(path, previous + "".join(dumps(e)+"\n" for e in events).encode())
    return records, target, events, issues
