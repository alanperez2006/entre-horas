import csv
import gzip
import hashlib
import io
import json
import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from historico.descargar import START, STOP
from historico.preparar import observation, gaps, FORE, OBS, COLUMNS


class Reportes(unittest.TestCase):
    def setUp(self):
        self.row = dict(station="SPJC", valid="2026-12-31 21:00", tmpc="22", dwpc="19",
                        relh="82", sknt="0", drct="0", vsby="6.21", skyl1="M",
                        skyc1="M", alti="29.88",
                        metar="COR SPJC 010200Z 00000KT CAVOK 22/19 Q1012 NOSIG")

    def test_cambio_de_ano_y_calma(self):
        obs, issues = observation(self.row)
        self.assertEqual(issues, [])
        self.assertEqual(obs["temperatura_c"], 22)
        self.assertEqual(obs["qnh_hpa"], 1012)
        self.assertEqual(obs["viento_kt"], 0)
        self.assertIsNone(obs["direccion_deg"])
        self.assertIsNone(obs["capa1"])
        self.assertEqual(obs["cavok"], 1)

    def test_informe_con_dos_estaciones(self):
        self.row["metar"] = "SPJC 010200ZMETAR SPJJ 010200Z 17002KT 9999 12/10 Q1031"
        obs, issues = observation(self.row)
        self.assertIn("informe_multiple", issues)
        self.assertIsNone(obs.get("temperatura_c"))

    def test_fuera_de_hora_y_cabecera(self):
        self.assertIn("fuera_de_hora", observation(dict(self.row, valid="2026-12-31 21:01"))[1])
        self.assertIn("cabecera_invalida", observation(dict(self.row, valid="2026-12-31 22:00"))[1])

    def test_ausencias_y_extremos(self):
        obs, issues = observation(dict(self.row, tmpc="M", sknt="64", alti="80"))
        self.assertIsNone(obs["temperatura_c"])
        self.assertIsNone(obs["viento_kt"])
        self.assertEqual(obs["qnh_hpa"], 1012)
        self.assertCountEqual(issues, ["sin_temperatura", "revisar_viento", "alti_atipico"])
        rows = [{"hora_lima": i, "valor": v} for i, v in enumerate([None, 0, None, None])]
        self.assertEqual([x["horas"] for x in gaps(rows, ["valor"])], [1, 2])


class Corte(unittest.TestCase):
    def test_integridad_calendario_y_cobertura(self):
        folder = Path(__file__).resolve().parents[1] / "historico" / "corte"
        report = json.loads((folder / "resumen.json").read_text())
        local = timezone(timedelta(hours=-5))
        cursor = datetime.combine(START, datetime.min.time(), local)
        count, states = Counter(), Counter()
        for path in sorted(folder.glob("SPJC-*.csv.gz")):
            data = gzip.decompress(path.read_bytes())
            self.assertEqual(hashlib.sha256(data).hexdigest(), report["archivos"][path.name]["sha256_csv"])
            records = csv.DictReader(io.StringIO(data.decode()))
            self.assertEqual(records.fieldnames, COLUMNS)
            for r in records:
                self.assertEqual(cursor.isoformat(timespec="minutes"), r["hora_lima"])
                self.assertEqual(cursor.astimezone(timezone.utc).isoformat(timespec="minutes"), r["hora_utc"])
                self.assertEqual(bool(r["temperatura_c"]), r["estado"] == "con_temperatura")
                states[r["estado"]] += 1
                count["horas"] += 1
                for k in OBS + FORE:
                    count[k] += bool(r[k])
                count["comunes_meteo"] += all(r[k] for k in ["temperatura_c", *FORE[:3]])
                cursor += timedelta(hours=1)
        self.assertEqual(cursor, datetime.combine(STOP, datetime.min.time(), local))
        self.assertEqual(dict(count), report["total"])
        self.assertEqual(dict(states), report["estados"])
        with (folder / "huecos.csv").open() as file:
            holes = list(csv.DictReader(file))
        for k in ["temperatura_c", *FORE]:
            self.assertEqual(sum(int(r["horas"]) for r in holes if r["variable"] == k),
                             count["horas"] - count[k])
