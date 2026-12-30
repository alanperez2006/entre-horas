"""Casos sintéticos de la fase 7.3. Sin red ni escrituras en el diario real."""
import csv
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from historico.preparar import LIMA
from modelos.plazos import HORIZONS
from sombra.evaluacion import MIN_PAIRS, WINDOW, evaluate, review, save_detail
from sombra.local import HOUR

FIRST = datetime(2027, 1, 2, 14, tzinfo=LIMA)
LAST = FIRST + (WINDOW-1)*HOUR


class TestEvaluation(unittest.TestCase):
    def setUp(self):
        self.observed = {FIRST+i*HOUR: 25 for i in range(WINDOW)}
        self.logs = {h: {t: {"local": {"local_c": 24.5, "ultima_c": 23},
                             "meteo": {"open_meteo_c": 26}} for t in self.observed}
                     for h in HORIZONS}

    def result(self, now=LAST):
        return evaluate(self.logs, self.observed, FIRST, LAST, now)

    def test_ninguna_decision_antes_del_cierre(self):
        early = self.result(FIRST-HOUR)
        self.assertIn("espera", early.conclusion())
        self.assertIsNone(early.scores[24]["local"])
        self.assertEqual(early.rows, [])
        self.assertIn("pendiente", " ".join(review(early)))
        partial = self.result(LAST-HOUR)
        self.assertEqual(partial.count, 335)
        self.assertIn("En curso", partial.conclusion())
        self.assertFalse(partial.closed)
        self.observed[LAST] = None
        self.assertIn("Pendiente", self.result().conclusion())
        self.observed[LAST+HOUR] = 25
        result = self.result(LAST+HOUR)
        self.assertEqual(result.count, 335)
        self.assertIn("favorable", result.conclusion())

    def test_cobertura_y_errores_se_calculan_en_horas_comunes(self):
        for i in range(33):
            del self.logs[48][FIRST+i*HOUR]["meteo"]
        self.logs[24][FIRST]["local"]["local_c"] = 50
        result = self.result()
        self.assertEqual(MIN_PAIRS, 303)
        self.assertEqual(result.count, 303)
        self.assertIn("favorable", result.conclusion())
        self.assertEqual(result.scores[24]["local"]["mae"], .5)
        self.assertEqual(result.scores[72]["local"]["sesgo"], -.5)
        self.observed[FIRST+33*HOUR] = None
        self.assertIn("insuficiente", self.result().conclusion())

    def test_empate_o_perdida_en_un_plazo_impide_recomendar_el_cambio(self):
        for pair in self.logs[72].values():
            pair["local"]["local_c"] = 24
        self.assertIn("72 h", self.result().conclusion())
        for pair in self.logs[48].values():
            pair["local"]["local_c"] = 23.9
        self.assertIn("48 h, 72 h", self.result().conclusion())

    def test_vencimiento_y_faltantes_simultaneos(self):
        del self.logs[72][FIRST]
        del self.logs[24][FIRST]["local"]
        self.observed[FIRST] = None
        self.assertEqual(self.result(FIRST-72*HOUR).lost, 0)
        early = self.result(FIRST-71*HOUR)
        self.assertEqual(early.lost, 1)
        self.assertEqual(len(early.rows), 0)
        result = self.result(FIRST)
        self.assertEqual(result.lost, 1)
        self.assertEqual(result.rows[0][1], "local_24h | local_72h | meteo_72h | SPJC")
        self.assertEqual(result.count, 0)
        self.logs[72] = {}
        self.assertIn("insuficiente", self.result(FIRST).conclusion())

    def test_detalle_horario_se_corrige_sin_incluir_horas_futuras(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            self.observed[FIRST] = float("nan")
            self.logs[72][FIRST+HOUR]["meteo"]["open_meteo_c"] = None
            save_detail(folder, self.result(FIRST+HOUR))
            path = folder/"evaluacion.csv"
            with path.open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["spjc_c"], "")
            self.assertEqual(rows[1]["estado_o_faltantes"], "meteo_72h")
            self.observed[FIRST] = 24
            fixed = self.result(FIRST+HOUR)
            save_detail(folder, fixed)
            self.assertEqual(fixed.count, 1)
            self.assertEqual(fixed.scores[72]["local"]["sesgo"], .5)
            self.assertIn("comparable,24,24.5,23,26", path.read_text())
