"""Pruebas del análisis, independientes del entorno del ETL horario."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from analisis.explorar import compare, metrics, read


class AnalisisTest(unittest.TestCase):
    def test_errores_opuestos_no_anulan_mae(self):
        m = metrics(pd.Series([1., -1., np.nan, 0.]))
        self.assertEqual(m["n"], 3)
        self.assertAlmostEqual(m["mae"], 2/3)
        self.assertEqual(m["sesgo"], 0)
        self.assertAlmostEqual(m["rmse"], np.sqrt(2/3))

    def test_interseccion_y_rezagos_con_huecos(self):
        y = pd.Series([19., np.nan, 20., 21., 22.])
        f = pd.Series([19., 19., 28., 20., np.nan])
        table = compare(y, {"persistencia":y.shift(1), "externa":f},
                        {"total":pd.Series(["todo"]*5)}).set_index("referencia")
        # Únicamente la posición 3 tiene dato actual, dato previo y pronóstico.
        self.assertEqual(table.n.to_list(), [1, 1])
        self.assertEqual(table.sesgo.to_list(), [-1, -1])

    def test_limite_local_y_calendario(self):
        idx = pd.date_range("2022-01-01", "2026-01-01", freq="h", tz="-05:00")
        data = pd.DataFrame({"hora_lima":idx.strftime("%Y-%m-%dT%H:%M-05:00"),
                             "hora_utc":idx.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M+00:00"),
                             "estado":"con_temperatura", "temperatura_c":20})
        data.loc[len(idx)-1,"temperatura_c"] = 99
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder)/"test.db"
            con = sqlite3.connect(db)
            try:
                data.to_sql("horas", con, index=False)
                self.assertEqual(read(db).temperatura_c.max(),20)
                con.execute("DELETE FROM horas WHERE hora_lima LIKE '2024-02-29%'")
                con.commit()
                with self.assertRaises(ValueError):
                    read(db)
            finally:
                con.close()
