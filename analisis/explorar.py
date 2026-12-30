"""Fase 3. Análisis descriptivo de SPJC con 2026 reservado desde la consulta."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
START, END = "2022-01-01", "2026-01-01"
TARGET = "temperatura_c"
LEADS = (24, 48, 72)


def read(db_path):
    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as con:
        data = pd.read_sql_query(
            "SELECT * FROM horas WHERE hora_lima>=? AND hora_lima<? ORDER BY hora_lima",
            con, params=[START, END])
    data.index = pd.to_datetime(data.pop("hora_lima"))
    expected = pd.date_range(START, END, freq="h", tz="-05:00", inclusive="left")
    if not data.index.equals(expected) or not pd.to_datetime(data.hora_utc, utc=True).equals(
            pd.Series(expected.tz_convert("UTC"), index=data.index)):
        raise ValueError("El calendario debe ser continuo y coincidir con UTC antes de aplicar rezagos")
    if not data[TARGET].notna().equals(data.estado.eq("con_temperatura")):
        raise ValueError("Observaciones y banderas de calidad incompatibles")
    return data


def metrics(err):
    x = err.dropna()
    if x.empty:
        return dict(n=0)
    return dict(n=len(x), mae=x.abs().mean(), sesgo=x.mean(), rmse=np.sqrt(x.pow(2).mean()),
                p90=x.abs().quantile(.9), dentro_1c_pct=x.abs().le(1).mean()*100,
                sobre_pct=x.gt(0).mean()*100, bajo_pct=x.lt(0).mean()*100)


def compare(target, candidates, parts):
    # Eliminar vacíos solo después de construir todos los rezagos sobre el calendario.
    aligned = pd.DataFrame(candidates).sub(target, axis=0).dropna()
    rows = []
    for dim, labels in parts.items():
        for group, errors in aligned.groupby(labels.reindex(aligned.index)):
            for model, err in errors.items():
                rows.append(dict(dimension=dim, grupo=group, referencia=model, **metrics(err)))
    return pd.DataFrame(rows)


def adjusted_corr(x, y):
    pairs = pd.DataFrame({"x": x, "y": y}).dropna()
    avg = pairs.groupby([pairs.index.month, pairs.index.hour]).transform("mean")
    centered = pairs - avg
    return dict(n=len(pairs), r=pairs.x.corr(pairs.y),
                r_sin_ciclo=centered.x.corr(centered.y))


def variables(d):
    out = d[[TARGET, "rocio_c", "humedad_pct", "viento_kt", "qnh_hpa", "visibilidad_mi",
             "base1_ft", "cavok", "viento_variable"]].copy()
    theta = np.deg2rad(d.direccion_deg)
    out["viento_este_kt"] = -d.viento_kt * np.sin(theta)
    out["viento_norte_kt"] = -d.viento_kt * np.cos(theta)
    out.loc[d.viento_kt.eq(0), ["viento_este_kt", "viento_norte_kt"]] = 0
    out["depresion_rocio_c"] = d[TARGET] - d.rocio_c
    return out


def analyze(d):
    target = d[TARGET]
    idx = d.index
    parts = dict(total=pd.Series("todo", index=idx), anio=idx.year.to_series(index=idx),
                 mes=idx.month.to_series(index=idx), hora=idx.hour.to_series(index=idx),
                 periodo=pd.Series(idx.strftime("%Y-%m"), index=idx))
    stats = []
    for dim, labels in parts.items():
        for group, values in target.groupby(labels):
            stats.append(dict(dimension=dim, grupo=group, horas=len(values), n=values.count(),
                              media=values.mean(), desviacion=values.std(), minimo=values.min(),
                              p10=values.quantile(.1), mediana=values.median(), p90=values.quantile(.9),
                              maximo=values.max()))
    heat = pd.DataFrame({"mes":idx.month, "hora":idx.hour, "medido":target,
                         "error":d.meteo_24h_c-target})
    heat["absoluto"] = heat.error.abs()
    cells = heat.groupby(["mes","hora"]).agg(n=("medido","count"), media=("medido","mean"),
        pares=("error","count"), mae_24h=("absoluto","mean"), sesgo_24h=("error","mean")).reset_index()
    v = variables(d)
    correlations = []
    for name, x in v.items():
        for lag in ([1, 3, 6, 12, 24, 25, 26, 27, 30, 36, 48, 72, 168] if name == TARGET else [0, 25, 48]):
            correlations.append(dict(variable=name, rezago_h=lag, **adjusted_corr(x.shift(lag), target)))
    baselines = {"Open-Meteo 24 h":d.meteo_24h_c, "GFS 24 h":d.gfs_24h_c,
                 "Medición 25 h antes":target.shift(25), "Medición 48 h antes":target.shift(48)}
    forecast = {f"{s}_{h}h":d[f"{s}_{h}h_c"] for s in ("meteo", "gfs") for h in LEADS}
    prior = d.shift(25)
    change = (prior.temperatura_c - d.temperatura_c.shift(49)).abs()
    sky = prior.capa1.fillna("Sin capa").mask(prior.cavok.eq(1),"CAVOK").where(prior.cavok.notna())
    segments = dict(
        cambio_previo_c=pd.cut(change,[-1,0,1,2,np.inf], labels=["0","1","2","3 o más"]).astype("string"),
        cielo_previo=sky,
        viento_previo_kt=pd.cut(prior.viento_kt,[-1,4,9,np.inf],labels=["0-4","5-9","10 o más"]).astype("string"),
        humedad_previa_pct=pd.cut(prior.humedad_pct,[0,70,80,90,100],include_lowest=True,
                                   labels=["0 a 70",">70 a 80",">80 a 90",">90 a 100"]).astype("string"))
    # Diagnóstico de sensibilidad al redondeo de SPJC, sin alterar las métricas principales.
    rounded = {k: np.floor(x + .5) for k, x in baselines.items()}
    # Qué se asocia con el error de repetir la última lectura y con el de Open-Meteo.
    signals = v.shift(25).assign(cambio_c=prior.temperatura_c - d.temperatura_c.shift(49),
                                 tendencia_3h_c=prior.temperatura_c - d.temperatura_c.shift(28))
    residual = []
    for name, source in baselines.items():
        for key, x in signals.items():
            residual.append(dict(referencia=name, variable=key, **adjusted_corr(x,source-target)))
    delays = {f"rezago_{lag}h":target.shift(lag) for lag in [24, 25, 26, 27, 48]}
    delays["meteo_24h"] = d.meteo_24h_c
    quality = pd.DataFrame([dict(campo=k, disponibles=d[k].count(), faltantes=d[k].isna().sum(),
                                cobertura_pct=100*d[k].notna().mean()) for k in d.columns])
    return {"temperatura":pd.DataFrame(stats), "mes_hora":cells,
            "correlaciones":pd.DataFrame(correlations), "cobertura":quality,
            "anticipaciones":compare(target,forecast,parts),
            "referencias_24h":compare(target,baselines,parts),
            "condiciones_24h":compare(target,baselines,segments),
            "redondeo":compare(target,rounded,{k: parts[k] for k in ["total", "anio"]}),
            "correlacion_error":pd.DataFrame(residual),
            "demoras":compare(target,delays,{k: parts[k] for k in ["total", "anio"]})}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",type=Path,default=ROOT/"datos/spjc.sqlite3")
    parser.add_argument("--salida",type=Path,default=ROOT/"analisis/resultados")
    args = parser.parse_args()
    result = analyze(read(args.base))
    args.salida.mkdir(parents=True,exist_ok=True)
    for name, table in result.items():
        table.to_csv(args.salida / (name+".csv"), index=False, float_format="%.6f", lineterminator="\n")
    print(result["referencias_24h"].query("dimension == 'total'").to_string(index=False))
