"""Reconstruye SQLite a partir del corte validado y las revisiones incrementales."""
import csv
import gzip
import hashlib
import io
import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from historico.descargar import LEADS, START, STOP
from historico.preparar import COLUMNS, OBS, FORE, LIMA

ROOT = Path(__file__).resolve().parents[1]
CUT = ROOT / "historico" / "corte"
DB = ROOT / "datos" / "spjc.sqlite3"
DELTA = ROOT / "datos" / "incremental"
SOURCES = ("iem", "meteo", "gfs")
TEXT = {"estado", "hora_lima", "hora_utc", "capa1"}


def iso(value):
    return value.isoformat(timespec="minutes")


def dumps(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def replace_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)


def schema(db):
    definitions = ", ".join(f"{k} {'TEXT' if k in TEXT else 'REAL'}" for k in COLUMNS)
    db.execute(f"""CREATE TABLE horas ({definitions}, PRIMARY KEY(hora_lima),
               UNIQUE(hora_utc), CHECK(hora_lima IS NOT NULL AND hora_utc IS NOT NULL),
               CHECK(humedad_pct BETWEEN 0 AND 100))""")
    db.execute("""CREATE TABLE revisiones (
        id INTEGER PRIMARY KEY, fuente TEXT NOT NULL, hora_lima TEXT NOT NULL,
        recibido_utc TEXT NOT NULL, datos TEXT NOT NULL, incidencias TEXT NOT NULL,
        FOREIGN KEY(hora_lima) REFERENCES horas(hora_lima))""")
    db.execute("CREATE INDEX por_hora ON revisiones(fuente,hora_lima,id)")
    db.execute("""CREATE VIEW observaciones AS SELECT hora_lima, hora_utc, estado, """
               + ", ".join(OBS) + " FROM horas")
    db.execute("""CREATE TABLE ciclos_gfs (
        inicio_utc TEXT NOT NULL, objetivo_utc TEXT NOT NULL, recibido_utc TEXT NOT NULL,
        temperatura_c REAL NOT NULL, PRIMARY KEY(inicio_utc, objetivo_utc),
        CHECK(temperatura_c BETWEEN -20 AND 50))""")
    views = []
    for src in ("meteo", "gfs"):
        for lead in LEADS:
            field = f"{src}_{lead}h_c"
            views.append(f"""SELECT hora_lima, hora_utc AS objetivo_utc,
                '{src}' AS fuente, {lead} AS plazo_h,
                strftime('%Y-%m-%dT%H:%M+00:00', hora_utc, '-{lead} hours') AS referencia_nominal_utc,
                NULL AS emision_confirmada_utc, {field} AS temperatura_c
                FROM horas WHERE {field} IS NOT NULL""")
    db.execute("CREATE VIEW pronosticos AS " + " UNION ALL ".join(views))


def seed(db, folder):
    manifest = json.loads((folder / "resumen.json").read_text())["archivos"]
    cursor = datetime.combine(START, datetime.min.time(), LIMA)
    for name, meta in sorted(manifest.items()):
        content = gzip.decompress((folder / name).read_bytes())
        if hashlib.sha256(content).hexdigest() != meta["sha256_csv"]:
            raise ValueError(f"El corte cambió sin validación: {name}")
        rows = csv.DictReader(io.StringIO(content.decode()))
        if rows.fieldnames != COLUMNS:
            raise ValueError("Columnas incompatibles en el histórico")
        batch = []
        for row in rows:
            if row["hora_lima"] != iso(cursor) or row["hora_utc"] != iso(cursor.astimezone(timezone.utc)):
                raise ValueError(f"Error de calendario en {name}: {cursor}")
            batch.append(tuple((row[k] if k in TEXT else float(row[k])) if row[k] else None for k in COLUMNS))
            cursor += timedelta(hours=1)
        db.executemany("INSERT INTO horas VALUES (" + ",".join("?" for _ in COLUMNS) + ")", batch)
    if cursor.date() != STOP or cursor.hour:
        raise ValueError("Histórico incompleto")


def calendar(db, first, stop):
    t = datetime.combine(first, datetime.min.time(), LIMA)
    end = datetime.combine(stop, datetime.min.time(), LIMA)
    while t < end:
        db.execute("""INSERT INTO horas (hora_lima,hora_utc,estado) VALUES (?,?, 'sin_informe')
                      ON CONFLICT(hora_lima) DO NOTHING""", (iso(t), iso(t.astimezone(timezone.utc))))
        t += timedelta(hours=1)


def apply(db, event):
    if event["fuente"] == "gfs_global_run":
        start = datetime.fromisoformat(event["inicio_utc"])
        received = datetime.fromisoformat(event["recibido_utc"])
        if (len(event["temperaturas_c"]) != 97 or start > received
                or start.utcoffset() != timedelta(0) or start.hour % 6 or start.minute):
            raise ValueError("Ciclo de referencia inválido")
        db.executemany("INSERT INTO ciclos_gfs VALUES (?,?,?,?)", [
            (iso(start), iso(start + timedelta(hours=i)), event["recibido_utc"], value)
            for i, value in enumerate(event["temperaturas_c"])])
        return True
    key, source, data = event["hora_lima"], event["fuente"], event["datos"]
    t = datetime.fromisoformat(key)
    received = datetime.fromisoformat(event["recibido_utc"])
    if (source not in SOURCES or not data or t.utcoffset() != timedelta(hours=-5)
            or t.minute or key != iso(t) or received.utcoffset() != timedelta(0)
            or (source == "iem" and t > received)):
        raise ValueError(f"Revisión inválida para {key}")
    allowed = {"estado", *OBS} if source == "iem" else {k for k in FORE if k.startswith(source + "_")}
    if not data.keys() <= allowed:
        raise ValueError("Las columnas no corresponden a la fuente")
    current = db.execute("SELECT * FROM horas WHERE hora_lima=?", (key,)).fetchone()
    if current is None:
        raise ValueError(f"Hora fuera de calendario: {key}")
    if all(current[k] == v for k, v in data.items()):
        return False
    db.execute("UPDATE horas SET " + ", ".join(f"{k}=?" for k in data) + " WHERE hora_lima=?",
               (*data.values(), key))
    db.execute("INSERT INTO revisiones(fuente,hora_lima,recibido_utc,datos,incidencias) VALUES(?,?,?,?,?)",
               (source, key, event["recibido_utc"], dumps(data), dumps(event["incidencias"])))
    return True


def restore(db, journal=DELTA, cut=CUT):
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    schema(db)
    seed(db, cut)
    end = STOP
    for file in sorted(journal.glob("????-??.jsonl")):
        for line in file.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            if event["fuente"] == "gfs_global_run":
                apply(db, event)
                continue
            day = datetime.fromisoformat(event["hora_lima"]).date()
            if day >= end:
                calendar(db, end, day + timedelta(days=1))
                end = day + timedelta(days=1)
            apply(db, event)


def save(db, target=DB):
    db.commit()
    if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
        raise ValueError("Base SQLite inconsistente")
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        dest = sqlite3.connect(path)
        try:
            db.backup(dest)
        finally:
            dest.close()
        os.replace(path, target)
    finally:
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    conn = sqlite3.connect(":memory:")
    try:
        restore(conn)
        save(conn)
        print(DB, dict(conn.execute("SELECT count(*) horas, count(temperatura_c) temperaturas FROM horas").fetchone()))
    finally:
        conn.close()
