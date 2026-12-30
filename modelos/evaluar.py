"""Prueba de 2026 en el corte original. No ajusta modelos ni lee el diario incremental."""
import argparse
from contextlib import closing
import hashlib
import io
from pathlib import Path
import sqlite3

import joblib
import pandas as pd
from threadpoolctl import threadpool_limits

from modelos.plazos import HORIZONS, subfolder
from etl.almacen import CUT, schema, seed
from modelos.entrenar import (candidates, DELAYS, KINDS, design, forecast_year,
                              matched, paired_intervals, summarize)

HERE = Path(__file__).resolve().parent
ART = HERE / "artefactos"


def frozen_models(folder=ART, manifest_root=HERE):
    manifest = (manifest_root / "resultados/modelos.sha256").read_text().splitlines()
    expected = {name: digest for digest, name in map(str.split, manifest)}
    models = {}
    for kind in KINDS:
        name = kind + ".joblib"
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected[name]:
            raise ValueError(f"El fichero {name} difiere del modelo fijado para este horizonte")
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


def run(horizon=24):
    subdir = subfolder(horizon)
    output = HERE / subdir / "prueba_2026"
    artifacts = ART / subdir
    models = frozen_models(artifacts, HERE / subdir)
    data = original_cut()
    designs = {k: design(data, k, horizon) for k in DELAYS}
    predictions = pd.concat(forecast_year(data, designs, models, 2026, horizon)).sort_index(kind="stable")
    scores = summarize(predictions, horizon)
    intervals = paired_intervals(predictions, horizon=horizon)
    coverage = []
    for delay, part in predictions.groupby("demora"):
        coverage.append(dict(demora_h=delay, calendario=len(part), comparables=len(matched(part, horizon)),
                             **part[["observado", *candidates(horizon)]].count().to_dict()))
    output.mkdir(exist_ok=True)
    predictions.to_csv(artifacts/"prueba_2026.csv.gz", float_format="%.10f")
    for name, table in (("metricas", scores), ("intervalos", intervals),
                        ("cobertura", pd.DataFrame(coverage))):
        table.to_csv(output/(name+".csv"), index=False, float_format="%.6f", lineterminator="\n")
    print(scores.loc[scores.grupo == "total"].to_string(index=False))
    print(intervals.to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--horizonte", type=int, choices=HORIZONS, default=24)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        run(args.horizonte)
