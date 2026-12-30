"""Experimentos a 24, 48 y 72 h en SPJC. Los índices siempre representan la hora objetivo."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from modelos.plazos import HORIZONS, subfolder
from analisis.explorar import ROOT, TARGET, metrics, read, variables

HORIZON = 24
DELAYS = (1, 2, 3)
YEARS = (2024, 2025)
KINDS = ("local", "hibrido")
PARAMS = dict(max_iter=120, max_leaf_nodes=15, learning_rate=0.065,
              min_samples_leaf=50, l2_regularization=10, early_stopping=False,
              loss="squared_error", random_state=42)


def candidates(horizon):
    return ["ultima", f"hace_{horizon+24}h", "open_meteo", "gfs", *KINDS]


def features(data, delay, horizon=HORIZON):
    """Separar el tiempo observado del objetivo antes de calcular cualquier ventana."""
    if delay not in DELAYS:
        raise ValueError("La demora debe ser 1, 2 o 3 horas")
    if horizon not in HORIZONS:
        raise ValueError("Horizonte no validado")
    lag = horizon + delay
    prior = variables(data).shift(lag)
    t = prior[TARGET]
    idx = data.index
    x = prior.copy()
    x["demora"] = delay
    for unit, angle in (("hora", 2*np.pi*idx.hour/24),
                        ("anio", 2*np.pi*(idx.dayofyear-1)/365.25)):
        x[unit+"_sin"] = np.sin(angle)
        x[unit+"_cos"] = np.cos(angle)
    for hours in (1, 3, 6, 12, 24, 48):
        x[f"cambio_{hours}"] = t - t.shift(hours)
    for name in ("rocio_c", "qnh_hpa", "viento_kt", "humedad_pct"):
        x[name+"_cambio_24"] = prior[name].diff(24)
    for hours in (6, 24, 72):
        window = t.rolling(hours, min_periods=hours//2)
        x[f"media_{hours}"] = window.mean() - t
        x[f"rango_{hours}"] = window.max() - window.min()
    # Con demora positiva la misma hora del día de emisión aún no está disponible.
    first = horizon//24 + 1
    past = pd.concat([data[TARGET].shift(24*k) for k in range(first, first+7)], axis=1)
    x[f"misma_hora_{horizon+24}"] = past.iloc[:, 0] - t
    x["misma_hora_semana"] = past.mean(axis=1) - t
    x["paso_horario"] = past.mean(axis=1) - past.shift(delay).mean(axis=1)
    return x


def hybrid_features(data, x, delay, horizon=HORIZON):
    """GFS al plazo elegido para el objetivo y errores ya observables según la demora."""
    gfs = data[f"gfs_{horizon}h_c"]
    bias = gfs.shift(horizon + delay) - x[TARGET]
    return x.assign(gfs=gfs, brecha=gfs-x[TARGET], sesgo_reciente=bias,
                    sesgo_dia=bias.rolling(24, min_periods=12).mean(),
                    sesgo_semana=bias.rolling(168, min_periods=84).mean(),
                    sesgo_hora=pd.concat([bias.shift(24*k-delay)
                                         for k in range(1, 8)], axis=1).mean(axis=1))


def design(data, delay, horizon=HORIZON):
    local = features(data, delay, horizon)
    return {"local": (local, local[TARGET]),
            "hibrido": (hybrid_features(data, local, delay, horizon), data[f"gfs_{horizon}h_c"])}


def cutoff(year, horizon=HORIZON):
    # El ajuste queda congelado antes de la primera decisión, aun con la mayor demora.
    return pd.Timestamp(year=year, month=1, day=1, tz="-05:00") - pd.Timedelta(
        hours=horizon+max(DELAYS))


def fit(data, designs, year, kind, horizon=HORIZON):
    inputs, outputs = [], []
    for delay in DELAYS:
        x, base = designs[delay][kind]
        valid = ((x.index <= cutoff(year, horizon)) & data[TARGET].notna()
                 & x[TARGET].notna() & base.notna())
        inputs.append(x.loc[valid])
        outputs.append((data[TARGET]-base).loc[valid])
    X = pd.concat(inputs)
    y = pd.concat(outputs)
    model = HistGradientBoostingRegressor(**PARAMS).fit(X, y)
    audit = dict(inicio_validacion=year, modelo=kind, muestras=len(y),
                 horas_distintas=y.index.nunique(), ultima_etiqueta=y.index.max().isoformat(),
                 limite=cutoff(year, horizon).isoformat(), variables=X.shape[1])
    return model, audit


def predict(model, design_pair, index):
    x, base = design_pair
    x = x.loc[index]
    valid = x[TARGET].notna() & base.loc[index].notna()
    forecast = pd.Series(np.nan, index=index)
    if valid.any():
        forecast.loc[valid] = base.loc[index][valid] + model.predict(x.loc[valid])
    return forecast


def forecast_year(data, designs, models, year, horizon=HORIZON):
    frames = []
    index = data.index[data.index.year == year]
    for delay, pair in designs.items():
        last = pair["local"][1]
        rows = pd.DataFrame({
            "observado": data[TARGET], "ultima": last, f"hace_{horizon+24}h": data[TARGET].shift(horizon+24),
            "open_meteo": data[f"meteo_{horizon}h_c"], "gfs": data[f"gfs_{horizon}h_c"],
            "cambio": last.diff(24).abs(),
        }, index=index)
        for kind, model in models.items():
            rows[kind] = predict(model, pair[kind], index)
        rows["demora"] = delay
        frames.append(rows)
    return frames


def evaluate(data, designs, horizon=HORIZON):
    logs, frames = [], []
    for year in YEARS:
        models = {}
        for kind in KINDS:
            models[kind], audit = fit(data, designs, year, kind, horizon)
            logs.append(audit)
        frames.extend(forecast_year(data, designs, models, year, horizon))
    return pd.concat(frames).sort_index(kind="stable"), logs


CANDIDATES = candidates(HORIZON)


def matched(rows, horizon=HORIZON):
    return rows.dropna(subset=["observado", *candidates(horizon)])


def summarize(rows, horizon=HORIZON):
    """Comparaciones pareadas. Para las demoras se exige la misma hora en los tres casos."""
    main = matched(rows.loc[rows.demora == 1], horizon)
    valid = matched(rows, horizon)
    common = valid.groupby(level=0).demora.nunique()
    delayed = valid.loc[valid.index.isin(common[common == len(DELAYS)].index)]
    records = []

    def add(section, label, sample, rounded=False):
        values = sample[candidates(horizon)]
        if rounded:
            values = np.floor(values + 0.5)
        for name, errors in values.sub(sample.observado, axis=0).items():
            records.append(dict(grupo=section, valor=label, modelo=name, **metrics(errors)))

    label = "-".join(map(str, sorted(main.index.year.unique())))
    add("total", label, main)
    add("grados_enteros", label, main, rounded=True)
    for key, groups in (("anio", main.index.year), ("hora", main.index.hour),
                        ("mes", main.index.strftime("%Y-%m"))):
        for label, sample in main.groupby(groups):
            add(key, label, sample)
    add("cambio_24h", ">=3 C", main.loc[main.cambio >= 3])
    add("cambio_24h", "<3 C", main.loc[main.cambio < 3])
    for delay, sample in delayed.groupby("demora"):
        add("demora_h", delay, sample)
    return pd.DataFrame(records)


def paired_intervals(rows, repeats=2000, horizon=HORIZON):
    """Remuestrear semanas consecutivas, conservando las parejas y las horas sin datos."""
    main = matched(rows.loc[rows.demora == 1], horizon)
    errors = main[candidates(horizon)].sub(main.observado, axis=0).abs()
    dates = pd.date_range(rows.index.min().normalize(), rows.index.max().normalize(), freq="D")
    rng = np.random.default_rng(42)
    starts = rng.integers(0, len(dates), size=(repeats, (len(dates)+6)//7))
    ids = (starts[:, :, None] + np.arange(7)).reshape(repeats, -1)[:, :len(dates)] % len(dates)
    records = []
    comparisons = [("local", "ultima"), ("hibrido", "ultima"), ("hibrido", "local")]
    if horizon != 24:
        comparisons.extend([("local", "open_meteo"), ("local", "gfs"), ("local", f"hace_{horizon+24}h")])
    for left, right in comparisons:
        diff = errors[left] - errors[right]
        daily = diff.groupby(diff.index.normalize()).agg(["sum", "count"]).reindex(dates, fill_value=0)
        means = (daily["sum"].to_numpy()[ids].sum(axis=1) /
                 daily["count"].to_numpy()[ids].sum(axis=1))
        low, high = np.quantile(means, [.025, .975])
        records.append(dict(modelo=left, referencia=right, n=len(diff), diferencia_mae=diff.mean(),
                            inferior_95=low, superior_95=high))
    return pd.DataFrame(records)


def run(db, output, artifacts, horizon=HORIZON):
    data = read(db)
    designs = {delay: design(data, delay, horizon) for delay in DELAYS}
    predictions, logs = evaluate(data, designs, horizon)
    scores = summarize(predictions, horizon)
    intervals = paired_intervals(predictions, horizon=horizon)
    coverage = []
    for (year, delay), df in predictions.groupby([predictions.index.year, "demora"]):
        coverage.append(dict(anio=year, demora_h=delay, calendario=len(df),
                             comparables=len(matched(df, horizon)), **df[["observado", *candidates(horizon)]].count().to_dict()))
    artifacts.mkdir(parents=True, exist_ok=True)
    # Ajuste para una prueba posterior. Este código nunca consulta observaciones de 2026.
    for kind in KINDS:
        model, audit = fit(data, designs, 2026, kind, horizon)
        logs.append(audit)
        joblib.dump(model, artifacts / (kind+".joblib"), compress=3)
    predictions.to_csv(artifacts / "validacion.csv.gz", float_format="%.10f")
    config = dict(horizonte_h=horizon, demoras_h=DELAYS, validaciones=YEARS, parametros=PARAMS)
    output.mkdir(parents=True, exist_ok=True)
    if horizon != 24:
        files = sorted(artifacts / (k+".joblib") for k in KINDS)
        (output / "modelos.sha256").write_text("".join(
            f"{sha256(file.read_bytes()).hexdigest()}  {file.name}\n" for file in files))
    (output / "configuracion.json").write_text(json.dumps(config, indent=2)+"\n", encoding="utf-8")
    for name, frame in (("metricas", scores), ("intervalos", intervals),
                        ("cortes", pd.DataFrame(logs)), ("cobertura", pd.DataFrame(coverage))):
        frame.to_csv(output / (name+".csv"), index=False, float_format="%.6f", lineterminator="\n")
    print(scores.loc[scores.grupo == "total"].to_string(index=False))
    print(intervals.to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=ROOT/"datos/spjc.sqlite3")
    parser.add_argument("--horizonte", type=int, choices=HORIZONS, default=HORIZON)
    parser.add_argument("--salida", type=Path)
    parser.add_argument("--artefactos", type=Path)
    args = parser.parse_args()
    folder = ROOT/"modelos"
    subdir = subfolder(args.horizonte)
    with threadpool_limits(limits=1):
        run(args.base, args.salida or folder/subdir/"resultados",
            args.artefactos or folder/"artefactos"/subdir, args.horizonte)
