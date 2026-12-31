"""Comprueba el registro operativo sin tocar el diario real ni consultar la red."""
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import unittest

from actualizar import run_pipeline, UpdateFailure
from etl.monitoreo import record, summarize, save_attempt, read_attempts
from historico.preparar import LIMA
from modelos.plazos import HORIZONS

HOUR = timedelta(hours=1)
FIRST = datetime(2026, 12, 31, 22, tzinfo=LIMA)


class MonitorTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.archive = self.path/"spjc.json"
        self.archive.write_text(json.dumps({"days":{"2026-12-31":{"observed":[25]*22+[None]*2}}}))
        self.result = dict(errores=[], revisiones=2, ciclos_consultados=0)

    def attempt(self, when, executor="AlanBot", scheduled=None):
        batches = {}
        for h in HORIZONS:
            target = when.replace(minute=0)+(h+1)*HOUR
            batches[h]=({target:{"local":{}}},target,[],["Open-Meteo pendiente: HTTP Error 429"])
        return record(when,when+timedelta(seconds=15),executor,scheduled,self.result,batches,self.archive)

    def test_fuente_limitada_y_hora_programada_con_evidencia(self):
        start = FIRST+timedelta(minutes=26)
        entry = self.attempt(start,scheduled=FIRST+timedelta(minutes=20))
        self.assertEqual(entry["estado"],"parcial")
        self.assertEqual(entry["emisiones"]["72"]["referencia"],"limite")
        self.assertEqual(entry["fuentes"]["gfs_global_run"],"sin_consulta")
        self.assertEqual(entry["retraso_s"],360)
        self.assertEqual(entry["duracion_s"],15)
        self.assertEqual(entry["ultima_medicion"],"2026-12-31T21:00:00-05:00")
        self.assertIsNone(self.attempt(start)["retraso_s"])

    def test_horas_cerradas_reintento_y_medicion_independiente(self):
        entries=[self.attempt(FIRST+timedelta(minutes=20)),
                 self.attempt(FIRST+timedelta(minutes=40)),
                 self.attempt(FIRST+HOUR,"manual"),
                 self.attempt(FIRST+3*HOUR)]
        logs={h:{FIRST+(h+1)*HOUR:{"local":{},"meteo":{}},
                 FIRST+(h+2)*HOUR:{"local":{}}} for h in HORIZONS}
        state=summarize(entries,logs,FIRST+3*HOUR,since=FIRST)
        w=state["ventana"]
        self.assertEqual(w["horas"],3)
        self.assertEqual(w["con_ejecucion"],1)
        self.assertEqual(w["emisiones"]["48"],{"local":2,"referencia":1})
        self.assertEqual(w["detalle"][2]["local"],0)
        self.assertEqual(w["hasta"],"2027-01-01T01:00:00-05:00")
        self.assertEqual(summarize(entries,logs,FIRST+30*HOUR,since=FIRST)["ventana"]["horas"],24)
        self.assertEqual(summarize(entries,logs,FIRST-HOUR,since=FIRST)["ventana"]["horas"],0)

    def test_diario_append_only_y_estado_sin_conexiones(self):
        folder=self.path/"monitor"
        first=self.attempt(FIRST+timedelta(minutes=20))
        save_attempt(first,folder,self.path/"sombra",FIRST)
        p=folder/"2026-12.jsonl"
        initial=p.read_bytes()
        save_attempt(self.attempt(FIRST+timedelta(minutes=40)),folder,self.path/"sombra",FIRST)
        self.assertTrue(p.read_bytes().startswith(initial))
        self.assertEqual(len(read_attempts(folder)),2)
        self.assertEqual(json.loads((folder/"estado.json").read_text())["ventana"]["horas"],0)

    def test_fallo_de_ingesta_persiste_registro_y_no_emite(self):
        with patch("actualizar.update",side_effect=UpdateFailure({"errores":[{"fuente":"iem","error":"timeout"}]})), \
             patch("sombra.seguimiento.run") as shadow, patch("etl.monitoreo.save_attempt") as saved:
            self.assertEqual(run_pipeline(executor="AlanBot"),3)
            shadow.assert_not_called()
            entry=saved.call_args.args[0]
            self.assertEqual(entry["estado"],"fallo")
            self.assertEqual(entry["evaluacion"],"sin_registro")
            self.assertEqual(entry["fuentes"]["iem"],"demora")
            self.assertEqual(entry["emisiones"]["24"]["local"],"sin_registro")
