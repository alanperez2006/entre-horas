"""Inferencia del modelo de SPJC sin dependencias del entorno de entrenamiento."""
from datetime import timedelta
import json
import math
from pathlib import Path

MODEL = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
HOUR = timedelta(hours=1)
TEMP = "temperatura_c"
FIELDS = MODEL["variables"][:9]


def difference(a, b):
    return None if a is None or b is None else a - b


def average(values):
    valid = [v for v in values if v is not None]
    return sum(valid)/len(valid) if valid else None


def vector(history, target, delay):
    """history usa horas locales conscientes de zona y conserva huecos de calendario."""
    if delay not in (1, 2, 3):
        raise ValueError("Demora fuera del entrenamiento")
    stamp = target - (24 + delay)*HOUR
    row = history[stamp]
    t = row[TEMP]
    x = {key: row[key] for key in FIELDS}
    speed, direction = row["viento_kt"], row["direccion_deg"]
    for name, fn in (("este", math.sin), ("norte", math.cos)):
        wind = None
        if speed == 0:
            wind = 0
        elif speed is not None and direction is not None:
            wind = -speed * fn(math.radians(direction))
        x[f"viento_{name}_kt"] = wind
    x["depresion_rocio_c"] = difference(t, row["rocio_c"])
    x["demora"] = delay
    for key, angle in (("hora", 2*math.pi*target.hour/24),
                       ("anio", 2*math.pi*(target.timetuple().tm_yday-1)/365.25)):
        x[key+"_sin"], x[key+"_cos"] = math.sin(angle), math.cos(angle)

    def get(time, key=TEMP):
        return history[time][key] if time in history else None

    for h in (1, 3, 6, 12, 24, 48):
        x[f"cambio_{h}"] = difference(t, get(stamp - h*HOUR))
    for key in ("rocio_c", "qnh_hpa", "viento_kt", "humedad_pct"):
        x[key+"_cambio_24"] = difference(row[key], get(stamp - 24*HOUR, key))
    temps = [get(stamp - h*HOUR) for h in range(72)]
    for h in (6, 24, 72):
        valid = [v for v in temps[:h] if v is not None]
        ok = len(valid) >= h//2
        x[f"media_{h}"] = average(valid)-t if ok else None
        x[f"rango_{h}"] = max(valid)-min(valid) if ok else None
    past = [target - 24*k*HOUR for k in range(2, 9)]
    same = average(get(time) for time in past)
    x["misma_hora_48"] = difference(get(past[0]), t)
    x["misma_hora_semana"] = difference(same, t)
    x["paso_horario"] = difference(same, average(get(time-delay*HOUR) for time in past))
    return [x[key] for key in MODEL["variables"]]


def predict(values):
    residual = MODEL["base"]
    for tree in MODEL["arboles"]:
        node = tree[0]
        while isinstance(node, list):
            k, threshold, missing_left, left, right = node
            value = values[k]
            go_left = missing_left if value is None else value <= threshold
            node = tree[left if go_left else right]
        residual += node
    return values[0] + residual
