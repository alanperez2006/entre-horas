"""Exportar el candidato local congelado para inferencia con Python estándar."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path

import joblib

from modelos.plazos import HORIZONS, subfolder

HERE = Path(__file__).resolve().parent


def export(horizon=24):
    subdir = subfolder(horizon)
    destination = HERE / subdir if horizon != 24 else HERE.parent / "sombra"
    raw = (HERE / "artefactos" / subdir / "local.joblib").read_bytes()
    digest = sha256(raw).hexdigest()
    if f"{digest}  local.joblib" not in (HERE / subdir / "resultados/modelos.sha256").read_text().splitlines():
        raise ValueError("El modelo difiere del candidato local validado")
    model = joblib.load(io.BytesIO(raw))
    trees = []
    for predictor, in model._predictors:
        tree = []
        for node in predictor.nodes:
            if node["is_categorical"]:
                raise ValueError("Solo se admiten entradas numéricas")
            if node["is_leaf"]:
                tree.append(float(node["value"]))
            else:
                tree.append([int(node["feature_idx"]), float(node["num_threshold"]),
                             int(node["missing_go_to_left"]), int(node["left"]), int(node["right"])])
        trees.append(tree)
    payload = dict(sha256=digest, variables=list(model.feature_names_in_),
                   base=float(model._baseline_prediction.item()), arboles=trees)
    if horizon != 24:
        payload["horizonte_h"] = horizon
    (destination / "local.json").write_text(
        json.dumps(payload, separators=(",", ":"), allow_nan=False)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--horizonte", type=int, choices=HORIZONS, default=24)
    export(parser.parse_args().horizonte)
