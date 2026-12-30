"""Prueba de 2026 en el corte original. No ajusta modelos ni lee el diario incremental."""
from contextlib import closing
import hashlib
import io
from pathlib import Path
import sqlite3

import joblib
import pandas as pd
from threadpoolctl import threadpool_limits

from etl.almacen import CUT, schema, seed
from modelos.entrenar import (CANDIDATES, DELAYS, KINDS, design, forecast_year,
                              matched, paired_intervals, summarize)

HERE = Path(__file__).resolve().parent
OUT = HERE / "prueba_2026"
ART = HERE / "artefactos"


def frozen_models(folder=ART):
    manifest = (HERE / "resultados/modelos.sha256").read_text().splitlines()
    expected = {name: digest for digest, name in map(str.split, manifest)}
    models = {}
    for kind in KINDS:
        name = kind + ".joblib"
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected[name]:
            raise ValueError(f"El fichero {name} difiere del modelo fijado en la fase 4")
        models[kind] = joblib.load(io.BytesIO(raw))
    return models


def original_cut():
    with closing(sqlite3.connect(":memory:")) as db:
        schema(db)
        seed(db, CUT)
        data = pd.read_sql_query("SELECT * FROM horas ORDER BY hora_lima", db)
    data.index = pd.to_datetime(data.pop("hora_lima"))
    expected = pd.date_range("2022-01-01", "2026-12-30", tz="-05:00", freq="h", inclusive="left")
    if not data.index.equals(expected):
        raise ValueError("El calendario no corresponde al corte fijado")
    return data


def run():
    models = frozen_models()
    data = original_cut()
    designs = {k: design(data, k) for k in DELAYS}
    predictions = pd.concat(forecast_year(data, designs, models, 2026)).sort_index(kind="stable")
    scores = summarize(predictions)
    intervals = paired_intervals(predictions)
    coverage = []
    for delay, part in predictions.groupby("demora"):
        coverage.append(dict(demora_h=delay, calendario=len(part), comparables=len(matched(part)),
                             **part[["observado", *CANDIDATES]].count().to_dict()))
    OUT.mkdir(exist_ok=True)
    predictions.to_csv(ART/"prueba_2026.csv.gz", float_format="%.10f")
    for name, table in (("metricas", scores), ("intervalos", intervals),
                        ("cobertura", pd.DataFrame(coverage))):
        table.to_csv(OUT/(name+".csv"), index=False, float_format="%.6f", lineterminator="\n")
    print(scores.loc[scores.grupo == "total"].to_string(index=False))
    print(intervals.to_string(index=False))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run()
