"""Validar el plazo de tres días y la equivalencia con el modelo de entrenamiento."""
import json
import unittest

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from modelos.entrenar import DELAYS, KINDS, TARGET, cutoff, design, predict
from modelos.evaluar import ART, HERE, frozen_models, original_cut
from modelos.plazos import subfolder
from modelos.test_entrenar import sample
from sombra import local


class Test72(unittest.TestCase):
    def test_plazos_separados(self):
        self.assertEqual([subfolder(h) for h in (24, 48, 72)], ["", "h48", "h72"])
        with self.assertRaises(ValueError):
            subfolder(96)
        self.assertEqual(cutoff(2026, 72).isoformat(), "2025-12-28T21:00:00-05:00")

    def test_solo_datos_disponibles(self):
        data = sample()
        data["gfs_72h_c"] = 22.
        data["gfs_48h_c"] = 28.
        target = data.index[-1]
        for delay in DELAYS:
            limit = target - pd.Timedelta(hours=72+delay)
            altered = data.copy()
            altered.loc[altered.index > limit] = 999.
            altered.loc[target, "gfs_72h_c"] = 22.
            before, after = (design(frame, delay, 72) for frame in (data, altered))
            for kind in KINDS:
                pd.testing.assert_series_equal(before[kind][0].loc[target], after[kind][0].loc[target])
                self.assertEqual(before[kind][1][target], after[kind][1][target])
            x, base = before["local"]
            self.assertEqual(base[target], data.loc[limit, TARGET])
            self.assertEqual(before["hibrido"][1][target], 22.)
            self.assertNotIn("misma_hora_72", x)
            self.assertEqual(x.loc[target, "misma_hora_96"] + base[target],
                             data.loc[target-pd.Timedelta(hours=96), TARGET])

    def test_sin_pronosticos_externos(self):
        data = sample()
        data["gfs_72h_c"] = 19.
        x = design(data, 1, 72)["local"][0]
        data[["gfs_72h_c", "gfs_24h_c"]] = np.nan
        pd.testing.assert_frame_equal(x, design(data, 1, 72)["local"][0])

    @unittest.skipUnless(all((ART/"h72"/f"{k}.joblib").exists() for k in KINDS),
                         "Ejecutar primero el entrenamiento a 72 horas")
    def test_portable_72(self):
        data = original_cut()
        history = {t.to_pydatetime(): row for t, row in
                   data.astype(object).where(data.notna(), None).to_dict("index").items()}
        portable = json.loads((HERE/"h72/local.json").read_text())
        self.assertEqual(portable["horizonte_h"], 72)
        with threadpool_limits(limits=1):
            model = frozen_models(ART/"h72", HERE/"h72")["local"]
            for delay in DELAYS:
                pair = design(data, delay, 72)["local"]
                expected = predict(model, pair, data.loc["2026"].index).dropna()
                actual = [local.predict(local.vector(history, t.to_pydatetime(), delay, portable),
                                        portable) for t in expected.index]
                np.testing.assert_allclose(actual, expected.to_numpy(), rtol=0, atol=1e-9)
