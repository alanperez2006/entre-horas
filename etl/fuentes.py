"""Descarga y normaliza lotes de SPJC. Solo acepta horas locales completas."""
import csv
import io
import json
import math
import time
from collections import defaultdict
from datetime import datetime, timedelta
from urllib.request import Request, urlopen

from historico.descargar import FIELDS, LEADS, VARIABLES, check, query
from historico.preparar import LIMA, OBS, observation
from .almacen import iso


def observed(text, start, stop, now):
    rows = csv.DictReader(io.StringIO(text))
    if not {"station", "valid", *VARIABLES} <= set(rows.fieldnames or []):
        raise ValueError("IEM sin las columnas solicitadas")
    groups = defaultdict(list)
    issues = []
    for row in rows:
        local = datetime.fromisoformat(row["valid"])
        if (local.tzinfo is not None or row["station"] != "SPJC"
                or not start <= local.date() < stop or row["metar"] is None):
            raise ValueError("Estación, zona, fecha o informe inválido en IEM")
        local = local.replace(tzinfo=LIMA)
        if local > now:
            continue
        if local.minute or local.second:
            issues.append([local.isoformat(), "fuera_de_hora"])
            continue
        groups[iso(local)].append(row)
    result = []
    for key, group in sorted(groups.items()):
        unique = {tuple(row.items()) for row in group}
        if len(unique) > 1:
            issues.append([key, "duplicado_conflictivo"])
            continue
        data, flags = observation(group[0])
        if flags:
            issues.append([key, *flags])
        if data["estado"] in ("cabecera_invalida", "informe_multiple"):
            # Una atribución inválida sí retira el dato, incluso si estaba publicado.
            data.update(dict.fromkeys(OBS))
        elif data["estado"] == "sin_temperatura":
            # No sustituir una medición válida por una respuesta incompleta.
            continue
        result.append((key, data, flags))
    if not result:
        raise ValueError("IEM sin informes horarios utilizables")
    return result, issues, None


def predicted(text, source, start, stop):
    check(source, text, start, stop)
    response = json.loads(text)
    grid = [response["latitude"], response["longitude"]]
    if not (all(math.isfinite(x) for x in grid) and abs(grid[0]+12.02329) < 0.5
            and abs(grid[1]+77.10802) < 0.5 and response["elevation"] == 13):
        raise ValueError("Ubicación o altitud inesperada")
    h = response["hourly"]
    result, issues = [], []
    for i, stamp in enumerate(h["time"]):
        key = iso(datetime.fromisoformat(stamp).replace(tzinfo=LIMA))
        values = {}
        for lead, field in zip(LEADS, FIELDS):
            x = h[field][i]
            if x is None:
                continue
            if type(x) not in (int, float) or not math.isfinite(x) or not -20 <= x <= 50:
                raise ValueError(f"Pronóstico fuera de rango en {stamp}")
            values[f"{source}_{lead}h_c"] = x
        if values:
            result.append((key, values, []))
    if not result:
        raise ValueError("Pronósticos vacíos")
    if sum(len(v) for _, v, _ in result) < len(h["time"]) * len(LEADS):
        issues.append([str(start), "pronosticos_incompletos"])
    return result, issues, grid


def fetch(source, start, stop, now):
    request = Request(query(source, start, stop),
                      headers={"User-Agent": "EntreHoras/2.0 (github.com/alanperez2006/entre-horas)"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=35) as response:
                text = response.read().decode("utf-8-sig")
            if source == "iem":
                return observed(text, start, stop, now)
            return predicted(text, source, start, stop)
        except (OSError, ValueError, KeyError, TypeError) as error:
            if attempt == 2:
                raise
            print(f"Reintento {attempt + 1} · {source} · {error}", flush=True)
            time.sleep(2 ** attempt)
