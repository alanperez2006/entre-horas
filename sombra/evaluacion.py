"""Prueba prospectiva de 14 días. Solo genera evidencia para la revisión manual."""
import csv
from dataclasses import dataclass
from io import StringIO
from math import ceil, isfinite, sqrt
from statistics import mean

from etl.almacen import iso, replace_file
from modelos.plazos import HORIZONS
from .local import HOUR

WINDOW = 14 * 24
MIN_PAIRS = ceil(0.90 * WINDOW)
FIELDS = (("local", "local", "local_c"), ("ultima", "local", "ultima_c"),
          ("meteo", "meteo", "open_meteo_c"))


def metrics(errors):
    if not errors:
        return None
    return dict(mae=mean(map(abs, errors)), sesgo=mean(errors),
                rmse=sqrt(mean(x*x for x in errors)),
                dentro_1c=100*mean(abs(x) <= 1 for x in errors))


def valid(value):
    return type(value) in (int, float) and isfinite(value) and -20 <= value <= 50


@dataclass
class Evaluation:
    rows: list
    count: int
    scores: dict
    lost: int
    closed: bool

    def conclusion(self):
        if len(self.rows) < WINDOW:
            if WINDOW - self.lost < MIN_PAIRS:
                return "Cobertura insuficiente incluso si se completan las emisiones restantes."
            if not self.rows:
                return "En espera de la primera hora objetivo común."
            return "En curso. Aún no se puede decidir el reemplazo."
        if not self.closed:
            return "Pendiente de una lectura de SPJC de la última hora o posterior."
        if self.count < MIN_PAIRS:
            return "Cobertura insuficiente. Mantener Open-Meteo y revisar los faltantes."
        failed = [f"{h} h" for h, m in self.scores.items()
                  if m["local"]["mae"] >= m["meteo"]["mae"]]
        if failed:
            return "Mantener Open-Meteo. Entre Horas no reduce el error en " + ", ".join(failed) + "."
        return "Resultado favorable para revisar la fase 7.4. El cambio de fuente es manual."


def evaluate(logs, observed, first, last, now):
    """Una fila por hora transcurrida. Los huecos de emisión se detectan al vencer el plazo."""
    rows = []
    lost = count = 0
    errors = {h: {key: [] for key, _, _ in FIELDS} for h in HORIZONS}
    for i in range((last-first)//HOUR + 1):
        stamp = first + i*HOUR
        missing = []
        values = {}
        for h in HORIZONS:
            pair = logs[h].get(stamp, {})
            for key, kind, field in FIELDS:
                value = pair.get(kind, {}).get(field)
                values[h, key] = value if valid(value) else None
                if values[h, key] is None and stamp-h*HOUR < now:
                    # La lectura anterior se guarda dentro de la emisión local.
                    if key != "ultima" or values[h, "local"] is not None:
                        missing.append(f"{key}_{h}h")
        if missing:
            lost += 1
        if stamp > now:
            continue
        actual = observed.get(stamp)
        if not valid(actual):
            actual = None
            missing.append("SPJC")
        if not missing:
            count += 1
            for (h, key), value in values.items():
                errors[h][key].append(value-actual)
        rows.append([iso(stamp), " | ".join(missing) or "comparable", actual, *values.values()])
    scores = {h: {key: metrics(series) for key, series in groups.items()}
              for h, groups in errors.items()}
    closed = any(last <= t <= now and valid(v) for t, v in observed.items())
    return Evaluation(rows, count, scores, lost, closed)


def save_detail(folder, result):
    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["hora_lima", "estado_o_faltantes", "spjc_c"] + [
        f"{key}_{h}h_c" for h in HORIZONS for key, _, _ in FIELDS])
    writer.writerows(result.rows)
    path = folder / "evaluacion.csv"
    content = buffer.getvalue().encode()
    if not path.exists() or path.read_bytes() != content:
        replace_file(path, content)


def review(result):
    elapsed = len(result.rows)
    coverage = f"{100*result.count/elapsed:.1f} %" if elapsed else "pendiente"
    lines = ["### Fase 7.3 · Evaluación en vivo", "", f"**{result.conclusion()}**", "",
             f"- Cobertura de las horas transcurridas · {coverage}.",
             f"- Horas con al menos una emisión perdida · {result.lost} de {WINDOW}, "
             "incluidas las horas objetivo futuras ya afectadas.",
             f"- Horas transcurridas sin medición de SPJC · {sum(row[2] is None for row in result.rows)}.",
             "", "Una hora puede tener varios faltantes. [Consultar el detalle por hora](evaluacion.csv).", "",
             f"Para considerar el cambio se requieren al menos {MIN_PAIRS} de {WINDOW} horas comunes "
             "(90 %) y un error absoluto medio menor que el de Open-Meteo en cada plazo. "
             "La referencia se captura en vivo y puede diferir del archivo de la web.", ""]
    if result.count:
        lines += ["Una reducción positiva favorece a Entre Horas. El sesgo positivo indica que "
                  "el modelo pronosticó temperaturas más altas de lo observado en promedio.", "",
                  "| Plazo | Reducción del error medio absoluto | Sesgo local | Dentro de ±1 °C (local) |",
                  "|---|---:|---:|---:|"]
        for h, scores in result.scores.items():
            own = scores["local"]
            diff = scores["meteo"]["mae"] - own["mae"]
            lines.append(f"| {h} h | {diff:+.3f} °C | {own['sesgo']:+.3f} °C | {own['dentro_1c']:.1f} % |")
        lines.append("")
    return lines
