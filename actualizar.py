"""Actualización incremental de Entre Horas. Las correcciones conservan sus versiones."""
import argparse
import json
import sqlite3
from datetime import date, datetime, timedelta, timezone

from etl.ciclos import pending, fetch_cycle
from etl.almacen import DB, DELTA, ROOT, SOURCES, apply, calendar, dumps, replace_file, restore, save
from etl.fuentes import fetch
from historico.descargar import IEM, METEO, LEADS, START, STOP
from historico.preparar import LIMA

ARCHIVE = ROOT / "data" / "spjc.json"


def web_data(db, old, today, grid):
    first = min(old.get("days", {}), default=str(today - timedelta(days=30)))
    days = {}
    for r in db.execute("SELECT * FROM horas WHERE hora_lima >= ? AND hora_lima < ? ORDER BY hora_lima",
                        (first, str(today + timedelta(days=1)))):
        day = days.setdefault(r["hora_lima"][:10], {k: [] for k in ("24", "48", "72", "observed")})
        for h in LEADS:
            day[str(h)].append(r[f"meteo_{h}h_c"])
        day["observed"].append(r["temperatura_c"])
    if not days or not grid or any(len(d["observed"]) != 24 for d in days.values()):
        raise ValueError("Archivo web incompleto")
    return dict(days=days, station="SPJC", coordinates=[-12.02329, -77.10802],
                elevation=13, grid=grid, timezone="America/Lima",
                sources={"forecast": METEO, "observed": IEM})


def sync(db, now, download=fetch, since=None):
    today = now.date()
    stop = today + timedelta(days=1)
    calendar(db, STOP, stop)
    events, errors, notices = [], [], []
    grid = None
    for src in SOURCES:
        field = {"iem": "temperatura_c", "meteo": "meteo_24h_c", "gfs": "gfs_24h_c"}[src]
        last = db.execute(f"SELECT max(hora_lima) FROM horas WHERE {field} IS NOT NULL").fetchone()[0]
        start = min(today - timedelta(days=7), date.fromisoformat(last[:10]) if last else STOP)
        if since:
            start = min(start, since)
        start = max(START, start)
        while start < stop:
            end = min(stop, start + timedelta(days=30))
            try:
                rows, issues, point = download(src, start, end, now)
            except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
                errors.append(dict(fuente=src, desde=str(start), error=str(exc)))
                # No avanzar más allá del lote fallido. Se reintentará en la próxima ejecución.
                break
            received = datetime.now(timezone.utc).isoformat(timespec="seconds")
            if src == "meteo":
                grid = point
            notices.extend([src, *issue] for issue in issues)
            for key, data, flags in rows:
                event = dict(hora_lima=key, fuente=src, recibido_utc=received,
                             datos=data, incidencias=flags)
                if point:
                    event["cuadricula"] = point
                if apply(db, event):
                    events.append(event)
            start = end
    return events, errors, notices, grid


class UpdateFailure(RuntimeError):
    def __init__(self, report):
        super().__init__("Todas las fuentes fallaron. Se conserva el último estado.")
        self.report = report


def update(archive=ARCHIVE, journal=DELTA, database=DB, since=None):
    now = datetime.now(LIMA)
    old = json.loads(archive.read_text(encoding="utf-8")) if archive.exists() else {}
    if since and not START <= since <= now.date():
        raise ValueError("Fecha de recuperación fuera del histórico")
    db = sqlite3.connect(":memory:")
    try:
        restore(db, journal)
        events, errors, notices, grid = sync(db, now, since=since)
        failures = len(errors)
        cycles = 0
        if failures < len(SOURCES):
            for run in pending(db, now):
                cycles += 1
                try:
                    cycle = fetch_cycle(run)
                except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
                    errors.append(dict(fuente="gfs_global_run", desde=run.isoformat(), error=str(exc)))
                    break
                apply(db, cycle)
                events.append(cycle)
        report = dict(inicio=now.isoformat(timespec="seconds"), revisiones=len(events),
                      errores=errors, incidencias=notices, ciclos_consultados=cycles, estado="parcial" if errors else "ok")
        if failures == len(SOURCES) and not events:
            print(dumps(report), flush=True)
            raise UpdateFailure(report)
        web = web_data(db, old, now.date(), grid or old.get("grid"))
        report["ultima_medicion"] = db.execute(
            "SELECT max(hora_lima) FROM horas WHERE temperatura_c IS NOT NULL").fetchone()[0]
        report["horas_hoy"] = sum(v is not None for v in web["days"][str(now.date())]["observed"])
        payload = (json.dumps(web, sort_keys=True, ensure_ascii=False, allow_nan=False)+"\n").encode()
        # El historial es la fuente persistente. Las dos salidas se pueden reconstruir.
        if events:
            path = journal / f"{now:%Y-%m}.jsonl"
            previous = path.read_bytes() if path.exists() else b""
            replace_file(path, previous + "".join(dumps(e)+"\n" for e in events).encode())
        save(db, database)
        if not archive.exists() or archive.read_bytes() != payload:
            replace_file(archive, payload)
        print(dumps(report), flush=True)
        return report
    finally:
        db.close()


def run_pipeline(since=None, executor="manual", scheduled=None):
    from etl.monitoreo import record, save_attempt
    from sombra.seguimiento import run
    started = datetime.now(LIMA)
    result = batches = None
    fatal = shadow_error = False
    try:
        result = update(since=since)
    except Exception as exc:
        fatal = True
        if isinstance(exc, UpdateFailure):
            result = exc.report
        print("::error::Fallo de ingesta de SPJC", flush=True)
        print(dumps({"error_actualizacion": str(exc)}), flush=True)
    if not fatal:
        try:
            batches = run()
        except Exception as exc:
            shadow_error = True
            print("::error::Fallo en la evaluación en paralelo de SPJC", flush=True)
            print(dumps({"error_sombra": str(exc)}), flush=True)
    entry = record(started, datetime.now(LIMA), executor, scheduled, result, batches, ARCHIVE,
                   fatal=fatal, shadow_error=shadow_error)
    save_attempt(entry)
    print(dumps({"monitoreo": entry}), flush=True)
    return 3 if fatal else 2 if entry["estado"] != "ok" else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--desde", type=date.fromisoformat, help="Revisar desde AAAA-MM-DD en Lima")
    parser.add_argument("--ejecutor", choices=("AlanBot", "manual"), default="manual")
    parser.add_argument("--programada", type=datetime.fromisoformat,
                        help="Instante programado con zona, solo si consta en el programador")
    args = parser.parse_args()
    if args.programada and args.programada.utcoffset() is None:
        parser.error("--programada requiere una zona horaria")
    raise SystemExit(run_pipeline(args.desde, args.ejecutor, args.programada))
