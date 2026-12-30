"""Pruebas de aislamiento temporal e inferencia a 48 horas."""
import json
import unittest

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from modelos.entrenar import DELAYS, KINDS, TARGET, cutoff, design, predict
from modelos.evaluar import ART, HERE, frozen_models, original_cut
from modelos.test_entrenar import sample
from sombra import local


class Test48(unittest.TestCase):
    def test_entradas_al_emitir(self):
        d = sample()
        d["gfs_48h_c"] = 23.
        target = d.index[-1]
        for delay in DELAYS:
            limit = target - pd.Timedelta(hours=48+delay)
            changed = d.copy()
            changed.loc[changed.index > limit] = 999.
            changed.loc[target, "gfs_48h_c"] = 23.
            before = design(d, delay, 48)
            after = design(changed, delay, 48)
            for kind in KINDS:
                pd.testing.assert_series_equal(before[kind][0].loc[target], after[kind][0].loc[target])
                self.assertEqual(before[kind][1].loc[target], after[kind][1].loc[target])
            x, base = before["local"]
            self.assertEqual(base.loc[target], d.loc[limit, TARGET])
            self.assertNotIn("misma_hora_48", x)
            self.assertEqual(x.loc[target, "misma_hora_72"] + base.loc[target],
                             d.loc[target-pd.Timedelta(hours=72), TARGET])
            self.assertEqual(before["hibrido"][1].loc[target], 23.)

    def test_separacion_del_entrenamiento(self):
        self.assertEqual(cutoff(2026, 48).isoformat(), "2025-12-29T21:00:00-05:00")
        self.assertEqual(cutoff(2026).isoformat(), "2025-12-30T21:00:00-05:00")

    @unittest.skipUnless(all((ART/"h48"/f"{k}.joblib").exists() for k in KINDS),
                         "Ejecutar primero el entrenamiento a 48 horas")
    def test_equivalencia_portable(self):
        data = original_cut()
        history = {t.to_pydatetime(): row for t, row in
                   data.astype(object).where(data.notna(), None).to_dict("index").items()}
        portable = json.loads((HERE/"h48/local.json").read_text())
        self.assertEqual(portable["horizonte_h"], 48)
        with threadpool_limits(limits=1):
            model = frozen_models(ART/"h48", HERE/"h48")["local"]
            for delay in DELAYS:
                pair = design(data, delay, 48)["local"]
                expected = predict(model, pair, data.loc["2026"].index).dropna()
                actual = [local.predict(local.vector(history, t.to_pydatetime(), delay, portable),
                                        portable) for t in expected.index]
                np.testing.assert_allclose(actual, expected.to_numpy(), rtol=0, atol=1e-9)
