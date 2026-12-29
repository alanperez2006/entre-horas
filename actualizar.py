"""Actualiza el archivo de temperaturas horarias del aeropuerto Jorge Chávez."""
import csv
import io
import json
import math
import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from time import sleep
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

LIMA = timezone(timedelta(hours=-5))
STATION = "SPJC"
LATITUDE, LONGITUDE = -12.02329, -77.10802
HORIZONS = (24, 48, 72)
ARCHIVE = Path(__file__).parent / "data" / "spjc.json"
IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
OPEN_METEO = "https://previous-runs-api.open-meteo.com/v1/forecast"


def download(url, params):
    request = Request(url + "?" + urlencode(params), headers={
        "User-Agent": "EntreHoras/1.0 (github.com/alanperez2006/entre-horas)"
    })
    for attempt in range(3):
        try:
            with urlopen(request, timeout=45) as response:
                return response.read().decode("utf-8-sig")
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            sleep(2 ** attempt)


def observations(start, stop):
    # IEM excluye el límite final. El tipo 3 selecciona los informes de rutina.
    payload = download(IEM, {
        "station": STATION, "data": "tmpc",
        "year1": start.year, "month1": start.month, "day1": start.day,
        "year2": stop.year, "month2": stop.month, "day2": stop.day,
        "tz": "America/Lima", "format": "onlycomma", "latlon": "no",
        "elev": "no", "missing": "M", "trace": "T", "direct": "no",
        "report_type": 3
    })
    readings = {}
    for row in csv.DictReader(io.StringIO(payload)):
        when = datetime.fromisoformat(row["valid"])
        if row["station"] != STATION or not start <= when.date() < stop:
            raise ValueError("Registro de estación fuera de la consulta")
        if when.minute or when.second or row["tmpc"] in ("", "M"):
            continue
        value = float(row["tmpc"])
        if math.isfinite(value):
            readings[when.isoformat(timespec="minutes")] = value
    if not readings:
        raise ValueError("IEM no devolvió mediciones horarias")
    return readings


def forecasts(start, stop):
    fields = [f"temperature_2m_previous_day{lead // 24}" for lead in HORIZONS]
    response = json.loads(download(OPEN_METEO, {
        "latitude": LATITUDE, "longitude": LONGITUDE, "elevation": 13, "hourly": ",".join(fields),
        "timezone": "America/Lima", "start_date": start, "end_date": stop - timedelta(days=1)
    }))
    if response["utc_offset_seconds"] != -18000:
        raise ValueError("Zona horaria incompatible")
    hours = response["hourly"]
    series = {}
    for lead, field in zip(HORIZONS, fields):
        if response["hourly_units"][field] != "°C":
            raise ValueError("Unidad de temperatura incompatible")
        series[str(lead)] = {
            key: value for key, value in zip(hours["time"], hours[field], strict=True)
            if value is not None and math.isfinite(value)
        }
        if not series[str(lead)]:
            raise ValueError(f"Faltan los pronósticos de {lead} horas")
    return series, [response["latitude"], response["longitude"]]


def merge_days(days, start, stop, readings, series):
    for offset in range((stop - start).days):
        day = (start + timedelta(days=offset)).isoformat()
        values = days.setdefault(day, {})
        for label, records in {"observed": readings, **series}.items():
            previous = values.setdefault(label, [None] * 24)
            for hour in range(24):
                key = f"{day}T{hour:02d}:00"
                # Un corte temporal del proveedor nunca borra valores ya comprobados.
                if key in records:
                    previous[hour] = records[key]


def update(now=None):
    now = (now or datetime.now(LIMA)).astimezone(LIMA)
    today = now.date()
    stop = today + timedelta(days=1)
    archive = json.loads(ARCHIVE.read_text(encoding="utf-8")) if ARCHIVE.exists() else {"days": {}}
    days = archive["days"]
    # Recupera días omitidos y vuelve a consultar la semana más reciente por correcciones.
    start = today - timedelta(days=30)
    if days:
        start = min(date.fromisoformat(max(days)), today - timedelta(days=7))
    latest_hour = now.strftime("%Y-%m-%dT%H:00")
    while start < stop:
        end = min(stop, start + timedelta(days=30))
        readings = observations(start, end)
        # Los pronósticos cubren todo el día; la estación solo puede medir horas transcurridas.
        readings = {key: value for key, value in readings.items() if key <= latest_hour}
        series, grid = forecasts(start, end)
        merge_days(days, start, end, readings, series)
        start = end
    # Incluso antes del primer METAR del día, se publican los pronósticos disponibles.
    # Los registros anteriores quedan intactos y las horas sin medición conservan null.
    archive.update(station=STATION, coordinates=[LATITUDE, LONGITUDE], elevation=13, grid=grid,
                   timezone="America/Lima", sources={"forecast": OPEN_METEO, "observed": IEM})
    ARCHIVE.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=ARCHIVE.parent, mode="w", encoding="utf-8",
                                     delete=False) as output:
        json.dump(archive, output, ensure_ascii=False, sort_keys=True)
        output.write("\n")
    os.replace(output.name, ARCHIVE)
    print(f"{STATION} · {len(days)} días hasta {max(days)}")


if __name__ == "__main__":
    update()
