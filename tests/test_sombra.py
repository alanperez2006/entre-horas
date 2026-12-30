"""Pruebas de emisión sin conexión. Solo utilizan bases y diarios temporales."""
from datetime import datetime, timezone
import json
from unittest.mock import Mock, patch
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from etl.almacen import apply, calendar, iso, schema
from historico.preparar import LIMA
from sombra.emision import candidate, emit, parse, read_log
from sombra.local import HOUR, MODEL, predict
from sombra.seguimiento import WINDOW, assess, report

NOW = datetime(2026, 12, 31, 23, 20, tzinfo=LIMA)
TARGET = NOW.replace(minute=0) + 25*HOUR


def external(target):
    return {"open_meteo_c": 26.5, "cuadricula": [-12.0, -77.1]}


class TestShadow(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)
        schema(self.db)
        calendar(self.db, NOW.date(), TARGET.date()+24*HOUR)

    def reading(self, offset, temp, received=NOW):
        apply(self.db, dict(fuente="iem", hora_lima=iso(NOW.replace(minute=0)-offset*HOUR),
                            datos=dict(temperatura_c=temp, estado="con_temperatura"),
                            incidencias=[], recibido_utc=received.astimezone(timezone.utc).isoformat()))

    def test_reintento_no_reescribe_prediccion(self):
        self.reading(1, 25)
        def offline(target):
            raise TimeoutError("sin red")
        _, target, events, issues = emit(self.db, self.folder, lambda: NOW, offline)
        self.assertEqual(target, TARGET)
        self.assertEqual(events[0]["demora_h"], 2)
        self.assertTrue(issues)
        self.reading(0, 26)
        before = (self.folder/"2027-01.jsonl").read_bytes()
        _, _, added, _ = emit(self.db, self.folder, lambda: NOW, external)
        self.assertEqual([a["tipo"] for a in added], ["meteo"])
        self.assertTrue((self.folder/"2027-01.jsonl").read_bytes().startswith(before))
        item = read_log(self.folder)[target]["local"]
        self.assertEqual(item["ultima_c"], 25)
        self.assertEqual(item["local_c"], predict(item["entradas"]))
        self.assertEqual(len(MODEL["arboles"]), 120)
        self.assertEqual(emit(self.db, self.folder, lambda: NOW, self.fail)[2], [])

    def test_lectura_vencida_o_recibida_despues(self):
        self.reading(3, 21)
        self.reading(0, 26, NOW+HOUR)
        self.assertIsNone(candidate(self.db, TARGET, NOW))
        self.reading(2, 24)
        self.assertEqual(candidate(self.db, TARGET, NOW)["demora_h"], 3)

    def test_no_rellena_el_pasado(self):
        self.reading(0, 26)
        times = iter([NOW, NOW, NOW+HOUR])
        records, _, events, issues = emit(self.db, self.folder, lambda: next(times), external)
        self.assertEqual(len(events), 1)
        self.assertTrue(issues)
        self.assertNotIn("meteo", records[TARGET])
        records, _, _, _ = emit(self.db, self.folder, lambda: NOW+2*HOUR, external)
        self.assertNotIn(TARGET+HOUR, records)
        self.assertNotIn("meteo", records[TARGET])

    def test_solo_puntua_pares_vencidos(self):
        self.reading(0, 26)
        r, t, _, _ = emit(self.db, self.folder, lambda: NOW, external)
        obs = {t: 27, t+HOUR: 22}
        _, pending = assess(r, obs, t, t, NOW)
        self.assertIsNone(pending["local"])
        counts, scores = assess(r, obs, t, t+HOUR, t+2*HOUR)
        self.assertEqual(counts["pares"], 1)
        self.assertEqual(counts["sin_local"], 1)
        self.assertEqual(scores["meteo"]["mae"], .5)
        self.assertEqual(scores["ultima"]["sesgo"], -1)
        report(self.db, self.folder, {24: (r, t, [], [])}, t+WINDOW*HOUR)
        self.assertIn("Últimas 336", (self.folder/"README.md").read_text())

    def test_referencia_exige_misma_hora_y_unidades(self):
        payload = dict(utc_offset_seconds=-18000, elevation=13, latitude=-12., longitude=-77.1,
                       hourly_units=dict(temperature_2m="°C"),
                       hourly=dict(time=[TARGET.strftime("%Y-%m-%dT%H:00")], temperature_2m=[21]))
        self.assertEqual(parse(payload, TARGET)["open_meteo_c"], 21)
        with self.assertRaises(ValueError):
            parse(payload, TARGET+HOUR)
        payload["hourly_units"]["temperature_2m"] = "°F"
        with self.assertRaises(ValueError):
            parse(payload, TARGET)

    @patch("sombra.seguimiento.print")
    def test_ronda_con_tres_plazos_y_un_solo_pedido(self, log):
        from sombra.seguimiento import cycle
        self.reading(0, 27)
        targets = [TARGET + k*HOUR for k in (0, 24, 48)]
        payload = dict(utc_offset_seconds=-18000, elevation=13, latitude=-12., longitude=-77.1,
                       hourly_units=dict(temperature_2m="°C"),
                       hourly=dict(time=[t.strftime("%Y-%m-%dT%H:00") for t in targets],
                                   temperature_2m=[21., None, 23.]))
        fetch = Mock(return_value=payload)
        batches = cycle(self.db, self.folder, lambda: NOW, fetch)
        fetch.assert_called_once_with(targets[0].date(), targets[-1].date())
        identifiers = set()
        for h, target in zip((24, 48, 72), targets):
            records, stamp, _, _ = batches[h]
            self.assertEqual(stamp, target)
            item = records[stamp]["local"]
            self.assertEqual(item["horizonte_h"], h)
            self.assertEqual(item["lectura"], iso(NOW.replace(minute=0)))
            self.assertEqual(item["ultima_c"], 27)
            identifiers.add(item["modelo"])
        self.assertEqual(len(identifiers), 3)
        self.assertNotIn("meteo", batches[48][0][targets[1]])
        before = (self.folder/"h48/2027-01.jsonl").read_bytes()
        payload["hourly"]["temperature_2m"][1] = 22.
        retried = cycle(self.db, self.folder, lambda: NOW, fetch)
        self.assertEqual([len(r[2]) for r in retried.values()], [0, 1, 0])
        self.assertTrue((self.folder/"h48/2027-01.jsonl").read_bytes().startswith(before))
        cycle(self.db, self.folder, lambda: NOW, fetch)
        self.assertEqual(fetch.call_count, 2)
        with self.assertRaises(ValueError):
            read_log(self.folder/"h48", 72)

    def test_solo_se_comparan_las_mismas_horas(self):
        from sombra.seguimiento import common_scores
        t = TARGET
        observed = {t: 25, t+HOUR: 26, t+2*HOUR: None, t+3*HOUR: 30}
        logs = {h: {stamp: {"local": {"local_c": 25+h/24, "ultima_c": 24},
                            "meteo": {"open_meteo_c": 23}} for stamp in observed}
                for h in (24, 48, 72)}
        del logs[72][t+HOUR]["meteo"]
        count, scores = common_scores(logs, observed, t, t+3*HOUR, t+2*HOUR)
        self.assertEqual(count, 1)
        self.assertEqual([scores[h]["local"]["mae"] for h in logs], [1, 2, 3])
        self.assertEqual(scores[48]["meteo"]["sesgo"], -2)
        self.assertEqual(scores[72]["ultima"]["mae"], 1)

    def test_plazo_distinto_y_compatibilidad_diario_24h(self):
        self.reading(0, 26)
        _, t, events, _ = emit(self.db, self.folder, lambda: NOW, external)
        for item in events:
            item.pop("horizonte_h")
        path = self.folder / "2027-01.jsonl"
        path.write_text("".join(json.dumps(item)+"\n" for item in events))
        self.assertIn(t, read_log(self.folder))
        with self.assertRaises(ValueError):
            read_log(self.folder, 48)
        counts, _ = assess({}, {}, t, t, NOW, 48)
        self.assertEqual(counts["sin_local"], 1)
        counts, _ = assess({}, {}, t, t, NOW, 24)
        self.assertEqual(counts["sin_local"], 0)
