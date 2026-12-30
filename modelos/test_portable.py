"""Comprobación adicional con los artefactos originales de la fase 4."""
import unittest

import numpy as np
from threadpoolctl import threadpool_limits

from modelos.entrenar import DELAYS, design, predict
from modelos.evaluar import ART, frozen_models, original_cut
from sombra import local


@unittest.skipUnless(all((ART/f"{name}.joblib").exists() for name in ("local", "hibrido")),
                     "Generar los artefactos originales con python -m modelos.entrenar")
class TestPortable(unittest.TestCase):
    def test_equivalencia_2026(self):
        data = original_cut()
        history = {k.to_pydatetime(): v for k, v in
                   data.astype(object).where(data.notna(), None).to_dict("index").items()}
        with threadpool_limits(limits=1):
            model = frozen_models()["local"]
            for delay in DELAYS:
                expected = predict(model, design(data, delay)["local"], data.loc["2026"].index).dropna()
                actual = [local.predict(local.vector(history, t.to_pydatetime(), delay))
                          for t in expected.index]
                np.testing.assert_allclose(actual, expected.to_numpy(), rtol=0, atol=1e-9)
