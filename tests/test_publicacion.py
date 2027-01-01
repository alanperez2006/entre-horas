import unittest
from datetime import datetime
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import patch

from sombra.emision import download


class Referencia(unittest.TestCase):
    @patch("sombra.emision.sleep")
    @patch("sombra.emision.urlopen")
    def test_recuperar_503(self, request, sleep):
        request.side_effect = [HTTPError("url", 503, "unavailable", {}, None),
                               BytesIO(b'{"hourly":{}}')]
        self.assertEqual(download("2027-01-02", "2027-01-04"), {"hourly": {}})
        sleep.assert_called_once_with(3)

    @patch("sombra.emision.sleep")
    @patch("sombra.emision.urlopen")
    def test_no_reintentar_limite(self, request, sleep):
        request.side_effect = HTTPError("url", 429, "limit", {}, None)
        with self.assertRaises(HTTPError):
            download("2027-01-02", "2027-01-04")
        self.assertEqual(request.call_count, 1)
        sleep.assert_not_called()

    @patch("sombra.emision.sleep")
    @patch("sombra.emision.urlopen", side_effect=TimeoutError)
    def test_demora_acotada(self, request, sleep):
        with self.assertRaises(TimeoutError):
            download("2027-01-02", "2027-01-04")
        self.assertEqual(request.call_count, 3)
        self.assertEqual(sleep.call_count, 2)


class Publicacion(unittest.TestCase):
    def test_hora_cubierta(self):
        from etl.publicar import covered
        now = datetime.fromisoformat("2027-01-01T00:35:00-05:00")
        last = dict(estado="ok", inicio="2027-01-01T00:20:00-05:00",
                    ultima_medicion="2027-01-01T00:00:00-05:00")
        state = {"ultima_automatica": last}
        self.assertTrue(covered(state, now))
        self.assertFalse(covered({}, now))
        self.assertFalse(covered(state, now.replace(hour=1)))
        last["estado"] = "parcial"
        self.assertFalse(covered(state, now))
        last.update(estado="ok", ultima_medicion="2026-12-31T23:00:00-05:00")
        self.assertFalse(covered(state, now))

    @patch("etl.publicar.git")
    def test_indice_inesperado(self, git):
        from etl.publicar import stage
        git.return_value = b"otro.json"
        with self.assertRaises(ValueError):
            stage([("data/spjc.json", "abc", "")])
        git.side_effect = [b"", b"", b"data/spjc.json\0", b"distinto\n"]
        with self.assertRaises(ValueError):
            stage([("data/spjc.json", "abc", "")])
