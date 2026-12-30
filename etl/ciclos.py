"""Guarda ciclos GFS identificables sin mezclarlos con la comparación de la web."""
import json
import math
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .almacen import iso

API = "https://single-runs-api.open-meteo.com/v1/forecast"


def pending(db, now):
    # Ventana conservadora de 6 horas para que el proveedor publique el ciclo.
    ref = now.astimezone(timezone.utc) - timedelta(hours=6)
    latest = ref.replace(hour=ref.hour // 6 * 6, minute=0, second=0, microsecond=0)
    last = db.execute("SELECT max(inicio_utc) FROM ciclos_gfs").fetchone()[0]
    first = datetime.fromisoformat(last) + timedelta(hours=6) if last else latest
    # Límite de cuatro consultas por ejecución para ponerse al día.
    for i in range(4):
        run = first + timedelta(hours=i*6)
        if run > latest:
            break
        yield run


def fetch_cycle(run):
    q = urlencode(dict(latitude=-12.02329, longitude=-77.10802, elevation=13,
                       hourly="temperature_2m", models="gfs_global", timezone="UTC",
                       run=run.strftime("%Y-%m-%dT%H:%M")))
    req = Request(API + "?" + q, headers={"User-Agent": "EntreHoras/2.0 (github.com/alanperez2006/entre-horas)"})
    with urlopen(req, timeout=30) as response:
        payload = json.load(response)
    return parse_cycle(payload, run, datetime.now(timezone.utc))


def parse_cycle(payload, run, received):
    if (payload["utc_offset_seconds"] != 0 or payload["hourly_units"]["temperature_2m"] != "°C"
            or payload["elevation"] != 13 or abs(payload["latitude"] + 12.02329) > .5
            or abs(payload["longitude"] + 77.10802) > .5):
        raise ValueError("Metadatos de ciclo incompatibles")
    h = payload["hourly"]
    targets = [(run + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(97)]
    values = h["temperature_2m"][:97]
    if h["time"][:97] != targets or len(values) != 97 or any(
            type(v) not in (float, int) or not math.isfinite(v) or not -20 <= v <= 50 for v in values):
        raise ValueError("Ciclo GFS incompleto o desalineado")
    return dict(fuente="gfs_global_run", inicio_utc=iso(run),
                recibido_utc=received.isoformat(timespec="seconds"),
                cuadricula=[payload["latitude"], payload["longitude"]], temperaturas_c=values)
