import unittest
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from actualizar import LIMA, merge_days, observations, update


class TemperatureTest(unittest.TestCase):
    def test_local_hour_gaps_and_corrections(self):
        start = date(2026, 12, 26)
        stop = date(2026, 12, 27)
        csv = """station,valid,tmpc
SPJC,2026-12-26 00:00,27.00
SPJC,2026-12-26 01:00,M
SPJC,2026-12-26 01:30,26.00
SPJC,2026-12-26 02:00,28.00
"""
        with patch("actualizar.download", return_value=csv):
            measured = observations(start, stop)
        days = {}
        merge_days(days, start, stop, measured, {"24": {"2026-12-26T02:00": 27.5}})
        day = days["2026-12-26"]
        self.assertEqual(day["observed"][:3], [27, None, 28])
        self.assertEqual(day["24"][:3], [None, None, 27.5])
        merge_days(days, start, stop, {"2026-12-26T02:00": 29}, {"24": {}})
        self.assertEqual(day["observed"][:3], [27, None, 29])
        self.assertEqual(day["24"][2], 27.5)
        self.assertEqual(len(day["observed"]), 24)

    def test_today_is_available_before_the_first_measurement_and_then_fills_in(self):
        today = date(2026, 12, 29)
        previous = today - timedelta(days=1)
        start = today - timedelta(days=7)
        stop = today + timedelta(days=1)
        previous_day = {key: [26] * 24 for key in ("24", "48", "72", "observed")}
        forecasts = {str(lead): {f"{today}T{hour:02d}:00": 25 + hour / 10 for hour in range(24)}
                     for lead in (24, 48, 72)}
        readings = {f"{previous}T23:00": 26}
        with TemporaryDirectory() as directory:
            archive = Path(directory) / "spjc.json"
            archive.write_text(json.dumps({"days": {str(previous): previous_day}}), encoding="utf-8")
            with patch("actualizar.ARCHIVE", archive), \
                    patch("actualizar.observations", return_value=readings) as observe, \
                    patch("actualizar.forecasts", return_value=(forecasts, [-12, -77])) as predict:
                update(datetime(2026, 12, 29, 0, 35, tzinfo=LIMA))
                observe.assert_called_once_with(start, stop)
                predict.assert_called_once_with(start, stop)
                days = json.loads(archive.read_text(encoding="utf-8"))["days"]
                self.assertEqual(days[str(previous)], previous_day)
                self.assertEqual(days[str(today)]["observed"], [None] * 24)
                self.assertTrue(all(len(days[str(today)][str(lead)]) == 24 for lead in (24, 48, 72)))
                self.assertEqual(days[str(today)]["24"][23], 27.3)

                # Incluso si la fuente devuelve un registro posterior al momento de consulta,
                # se mantienen pendientes las horas que no han transcurrido.
                observe.return_value = {**readings, f"{today}T00:00": 25.0,
                                        f"{today}T01:00": 25.5, f"{today}T23:00": 99.0}
                update(datetime(2026, 12, 29, 1, 35, tzinfo=LIMA))
                day = json.loads(archive.read_text(encoding="utf-8"))["days"][str(today)]
                self.assertEqual(day["observed"], [25.0, 25.5] + [None] * 22)
                self.assertEqual(day["72"][23], 27.3)

                # Una demora en la fuente no borra las mediciones ya publicadas.
                observe.return_value = {**readings, f"{today}T02:00": 26.0}
                update(datetime(2026, 12, 29, 2, 35, tzinfo=LIMA))
                day = json.loads(archive.read_text(encoding="utf-8"))["days"][str(today)]
                self.assertEqual(day["observed"], [25.0, 25.5, 26.0] + [None] * 21)
