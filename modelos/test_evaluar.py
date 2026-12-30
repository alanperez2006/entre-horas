"""Pruebas de aislamiento para la evaluación temporal."""
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from modelos.entrenar import CANDIDATES, DELAYS, summarize
from modelos.evaluar import frozen_models, original_cut


class TestHoldout(unittest.TestCase):
    def test_rechaza_artefacto_distinto(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder)/"local.joblib").write_bytes(b"otro modelo")
            with self.assertRaisesRegex(ValueError, "difiere"):
                frozen_models(Path(folder))

    def test_corte_sin_incrementos(self):
        data = original_cut()
        self.assertEqual(len(data.loc["2026"]), 8712)
        self.assertEqual(str(data.index.max()), "2026-12-29 23:00:00-05:00")

    def test_horas_pareadas_entre_demoras(self):
        ix = pd.date_range("2026-01-01", periods=3, freq="h", tz="-05:00")
        df = pd.DataFrame(20., index=ix, columns=["observado", *CANDIDATES])
        df["cambio"] = [0, 1, 3]
        rows = pd.concat([df.assign(demora=k) for k in DELAYS])
        rows.loc[(rows.demora == 2) & (rows.index == ix[0]), "local"] = float("nan")
        table = summarize(rows)
        self.assertEqual(table.loc[table.grupo == "total", "n"].unique().tolist(), [3])
        self.assertEqual(table.loc[table.grupo == "demora_h", "n"].unique().tolist(), [2])


if __name__ == "__main__":
    unittest.main()
