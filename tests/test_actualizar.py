import csv
import io
import json
import sqlite3
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from actualizar import sync, update, web_data
from etl.almacen import apply, calendar, dumps, iso, restore, schema
from etl.ciclos import parse_cycle, pending
from etl.fuentes import observed, predicted
from historico.descargar import FIELDS, VARIABLES
from historico.preparar import LIMA

DAY = date(2026, 12, 30)
NOW = datetime(2026, 12, 30, 1, 25, tzinfo=LIMA)
KEY = iso(NOW.replace(minute=0))


def record(hhmm, tmp=25, metar=None):
    return ["SPJC", f"{DAY} {hhmm}", str(tmp), "20", "74", "160", "7", "29.91", "M",
            "6", "BKN", "1000", "0", metar or f"SPJC 300600Z 16007KT 9999 BKN010 {tmp}/20 Q1013"]


def read(*rows):
    csv_text = io.StringIO()
    writer = csv.writer(csv_text)
    writer.writerow(["station", "valid", *VARIABLES])
    writer.writerows(rows)
    return observed(csv_text.getvalue(), DAY, DAY + timedelta(days=1), NOW)


def mock_forecast():
    return dict(latitude=-11.98594, longitude=-77.07361, elevation=13,
                timezone="America/Lima", utc_offset_seconds=-18000,
                hourly_units={k: "°C" for k in FIELDS},
                hourly=dict(time=[f"{DAY}T{h:02d}:00" for h in range(24)],
                            **{k: [26.5]*24 for k in FIELDS}))


class TemperatureTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        schema(self.db)
        calendar(self.db, DAY, DAY + timedelta(days=1))

    def test_local_hour_gaps_and_corrections(self):
        a = record("01:00")
        rows, issues, _ = read(a, a, record("00:30"), record("02:00"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], KEY)
        self.assertEqual(issues[0][1], "fuera_de_hora")
        with self.assertRaises(ValueError):
            read(a, record("01:00", 26))
        with self.assertRaises(ValueError):
            read(["SPJJ", *a[1:]])
        def load(row):
            key, data, flags = read(row)[0][0]
            return apply(self.db, dict(hora_lima=key, fuente="iem", datos=data,
                                       recibido_utc=NOW.astimezone(timezone.utc).isoformat(), incidencias=flags))
        self.assertTrue(load(a))
        self.assertFalse(load(a))
        self.assertTrue(load(record("01:00", 26)))
        self.assertEqual(self.db.execute("SELECT max(temperatura_c) FROM horas").fetchone()[0], 26)
        self.assertTrue(load(record("01:00", 12, "SPJC 300600ZMETAR SPJJ 300600Z 12/10 Q1031")))
        self.assertEqual(self.db.execute("SELECT count(temperatura_c) FROM horas").fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM revisiones").fetchone()[0], 3)

    def test_today_is_available_before_the_first_measurement_and_then_fills_in(self):
        def download(src, a, b, now):
            if src == "iem":
                raise TimeoutError("demora")
            return predicted(json.dumps(mock_forecast()), src, DAY, DAY + timedelta(days=1))
        def today():
            return web_data(self.db, {"days": {str(DAY): {}}}, DAY, [-12, -77])["days"][str(DAY)]
        events, errors, *_ = sync(self.db, NOW.replace(hour=0), download)
        self.assertEqual(len(errors), 1)
        self.assertEqual(today()["observed"], [None]*24)
        self.assertEqual(today()["24"], [26.5]*24)
        def recover(src, a, b, now):
            return read(record("01:00")) if src == "iem" else download(src, a, b, now)
        self.assertEqual(len(sync(self.db, NOW, recover)[0]), 1)
        self.assertEqual(sync(self.db, NOW, download)[0], [])
        self.assertEqual(today()["observed"], [None, 25] + [None]*22)
        reference = self.db.execute("SELECT * FROM pronosticos WHERE hora_lima=? AND plazo_h=24", (KEY,)).fetchone()
        self.assertEqual(reference["referencia_nominal_utc"], "2026-12-29T06:00+00:00")
        self.assertIsNone(reference["emision_confirmada_utc"])

    def test_invalid_forecasts(self):
        for key in ("time", "units", "timezone", "value"):
            payload = mock_forecast()
            if key == "time":
                payload["hourly"]["time"][1] = payload["hourly"]["time"][0]
            if key == "units":
                payload["hourly_units"][FIELDS[0]] = "°F"
            if key == "timezone":
                payload["utc_offset_seconds"] = 0
            if key == "value":
                payload["hourly"][FIELDS[0]][0] = 120
            with self.subTest(key=key), self.assertRaises(ValueError):
                predicted(json.dumps(payload), "meteo", DAY, DAY + timedelta(days=1))

    def test_replay_and_failures(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            journal = path / "incremental"
            journal.mkdir()
            data = read(record("01:00"))[0][0][1]
            event = dict(hora_lima=KEY, fuente="iem", datos=data, incidencias=[],
                         recibido_utc="2026-12-30T06:20:00+00:00")
            file = journal / "2026-12.jsonl"
            file.write_text(dumps(event)+"\n")
            db = sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            restore(db, journal)
            self.assertIsNone(db.execute("SELECT temperatura_c FROM horas WHERE hora_lima='2026-12-15T05:00-05:00'").fetchone()[0])
            self.assertEqual(db.execute("SELECT temperatura_c FROM horas WHERE hora_lima=?", (KEY,)).fetchone()[0], 25)
            page = path / "web.json"
            page.write_text('{"days":{}}')
            with patch("actualizar.sync", return_value=([], [{"error":"timeout"}]*3, [], None)):
                with self.assertRaises(RuntimeError):
                    update(page, journal, path / "demo.sqlite3")
            self.assertEqual(page.read_text(), '{"days":{}}')
            self.assertEqual(file.read_text(), dumps(event)+"\n")

    def test_gfs_distinguishes_run_and_reception(self):
        start = list(pending(self.db, NOW))[0]
        self.assertEqual(iso(start), "2026-12-30T00:00+00:00")
        payload = dict(utc_offset_seconds=0, longitude=-77.1, latitude=-12.1, elevation=13,
                       hourly_units={"temperature_2m": "°C"},
                       hourly={"time":[(start+timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(97)],
                               "temperature_2m":[24]*97})
        event = parse_cycle(payload, start, NOW.astimezone(timezone.utc))
        apply(self.db, event)
        self.assertEqual(list(pending(self.db, NOW)), [])
        self.assertEqual(len(list(pending(self.db, NOW+timedelta(hours=13)))), 2)
        self.assertNotEqual(event["inicio_utc"], event["recibido_utc"])
        payload["hourly"]["time"].pop()
        with self.assertRaises(ValueError):
            parse_cycle(payload, start, NOW)
