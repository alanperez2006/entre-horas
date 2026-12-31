import json
import unittest
from pathlib import Path
from unittest.mock import patch

from etl.entrega import validate, prepare, MONITOR, STATE


class Entrega(unittest.TestCase):
    def test_preserva_diario_y_valida_json(self):
        path = MONITOR / "2027-01.jsonl"
        validate(path, b'{}\n', b'{}\n{"x":1}\n')
        for data in (b'{"x":1}\n', b'{}\n{\n', b'{}\n{}'):
            with self.assertRaises(ValueError):
                validate(path, b'{}\n', data)

    def test_restringe_rutas(self):
        for name in ("modelos/modelo.json", "datos/incremental/.env",
                     "datos/incremental/sombra/h96/2027-01.jsonl"):
            with self.assertRaises(ValueError):
                validate(Path(name), b"", b'{}\n')

    def test_fallo_solo_entrega_monitoreo(self):
        last = dict(inicio="2027-01-01T00:10:00-05:00", estado="fallo", ejecutor="AlanBot")
        journal = MONITOR / "2027-01.jsonl"
        def contents(path):
            return (json.dumps({"ultima":last} if path == STATE else last)+"\n").encode()
        def git(*args, **kwargs):
            if args[0] in ("diff", "ls-files"):
                self.assertEqual(args[args.index("--")+1:], (str(MONITOR),))
                return f"{STATE}\0{journal}\0".encode() if args[0]=="ls-files" else b""
            self.assertEqual(args[0], "hash-object")
            return b"0"*40
        with patch("etl.entrega.git", git), patch.object(Path, "read_bytes", contents), \
             patch.object(Path, "is_file", return_value=True):
            _, files = prepare(3, "AlanBot")
            self.assertEqual({f[0] for f in files}, {str(STATE), str(journal)})
            with self.assertRaises(ValueError):
                prepare(3, "manual")
