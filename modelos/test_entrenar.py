"""Pruebas de separación temporal y comparación en horas comunes."""
import unittest

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from modelos.entrenar import (DELAYS, KINDS, TARGET, cutoff, design, fit, matched,
                              predict, CANDIDATES)


def sample():
    idx = pd.date_range("2023-12-15", "2024-01-02", freq="h", tz="-05:00")
    fields = [TARGET, "rocio_c", "humedad_pct", "viento_kt", "qnh_hpa", "visibilidad_mi",
              "base1_ft", "cavok", "viento_variable", "direccion_deg", "gfs_24h_c"]
    d = pd.DataFrame(1., index=idx, columns=fields)
    d[TARGET] = np.arange(len(d)) % 11 + 15.
    d["gfs_24h_c"] = d[TARGET] + 0.4
    return d


class TestForecast(unittest.TestCase):
    def test_futuro_no_modifica_variables(self):
        d = sample()
        target = d.index[-3]
        for delay in DELAYS:
            limit = target - pd.Timedelta(hours=24+delay)
            changed = d.copy()
            changed.loc[changed.index > limit] = 999.
            changed.loc[target, "gfs_24h_c"] = d.loc[target, "gfs_24h_c"]
            old, new = design(d, delay), design(changed, delay)
            for kind in KINDS:
                pd.testing.assert_series_equal(old[kind][0].loc[target], new[kind][0].loc[target])
                self.assertEqual(old[kind][1].loc[target], new[kind][1].loc[target])
            self.assertEqual(old["local"][1].loc[target], d.loc[limit, TARGET])

    def test_local_independiente_de_gfs(self):
        d = sample()
        missing = d.copy()
        missing["gfs_24h_c"] = np.nan
        pd.testing.assert_frame_equal(design(d, 1)["local"][0], design(missing, 1)["local"][0])

    def test_corte_y_ausencias(self):
        with threadpool_limits(limits=1):
            d = sample()
            d.loc[d.index[-1], "gfs_24h_c"] = np.nan
            d.loc[d.index[-27], TARGET] = np.nan
            designs = {delay: design(d, delay) for delay in DELAYS}
            for kind in KINDS:
                model, audit = fit(d, designs, 2024, kind)
                self.assertEqual(cutoff(2024).isoformat(), "2023-12-30T21:00:00-05:00")
                self.assertEqual(audit["ultima_etiqueta"], cutoff(2024).isoformat())
                pred = predict(model, designs[1][kind], d.index[-3:])
                self.assertTrue(np.isfinite(pred.iloc[0]))
                self.assertTrue(np.isnan(pred.iloc[1]))
                self.assertEqual(bool(np.isnan(pred.iloc[-1])), kind == "hibrido")

    def test_comparacion_pareada(self):
        rows = pd.DataFrame(17., index=range(4), columns=["observado", *CANDIDATES])
        rows.loc[0, "observado"] = rows.loc[1, "local"] = rows.loc[2, "gfs"] = np.nan
        rows["cambio"] = np.nan
        self.assertEqual(matched(rows).index.tolist(), [3])


if __name__ == "__main__":
    unittest.main()
