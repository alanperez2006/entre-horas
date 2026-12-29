import unittest
from datetime import date
from unittest.mock import patch

from actualizar import merge_days, observations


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
