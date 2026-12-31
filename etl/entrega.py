"""Prepara resultados verificables para AlanBot sin credenciales de escritura."""
import base64
import json
import re
import subprocess
import sys
from pathlib import Path

from actualizar import run_pipeline
from modelos.plazos import HORIZONS, subfolder
from sombra.emision import read_log

ROOT = Path("datos/incremental")
MONITOR = ROOT / "monitoreo"
STATE = MONITOR / "estado.json"
MONTH = r"\d{4}-(?:0[1-9]|1[0-2])\.jsonl"
ALLOWED = re.compile(
    rf"data/spjc\.json|datos/incremental/(?:(?:monitoreo/|sombra/(?:h48/|h72/)?)?{MONTH}"
    r"|monitoreo/estado\.json|sombra/(?:evaluacion\.csv|README\.md))"
)


def git(*args, data=None):
    return subprocess.check_output(["git", *args], input=data)


def validate(path, before, after):
    if not ALLOWED.fullmatch(str(path)) or not after:
        raise ValueError(f"Salida inesperada o vacía en {path}")
    if path.suffix == ".jsonl":
        if not after.startswith(before) or not after.endswith(b"\n"):
            raise ValueError(f"Diario reescrito o truncado en {path}")
        for line in after.splitlines():
            json.loads(line)
    elif path.suffix == ".json":
        json.loads(after)


def prepare(code, executor):
    if code not in (0, 2, 3):
        raise ValueError("Código de salida desconocido")
    last = json.loads(STATE.read_bytes())["ultima"]
    if last["ejecutor"] != executor or last["estado"] != {0:"ok", 2:"parcial", 3:"fallo"}[code]:
        raise ValueError("El monitoreo no corresponde al cálculo")
    journal = MONITOR / (last["inicio"][:7] + ".jsonl")
    if json.loads(journal.read_bytes().splitlines()[-1]) != last:
        raise ValueError("El diario no coincide con el resumen")
    if code != 3:
        for horizon in HORIZONS:
            read_log(ROOT / "sombra" / subfolder(horizon), horizon)

    scope = [str(MONITOR)] if code == 3 else ["data/spjc.json", str(ROOT)]
    tracked = git("diff", "--name-only", "-z", "HEAD", "--", *scope)
    new = git("ls-files", "--others", "-z", "--", *scope)
    paths = {Path(p) for p in (tracked + new).decode().split("\0") if p}
    if not {journal, STATE} <= paths:
        raise ValueError("Falta el registro nuevo del intento")
    results = []
    for path in sorted(paths):
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Archivo ausente o enlace en {path}")
        previous = git("show", f"HEAD:{path}") if str(path).encode() in tracked.split(b"\0") else b""
        data = path.read_bytes()
        validate(path, previous, data)
        sha = git("hash-object", "--stdin", data=data).decode().strip()
        results.append((str(path), sha, base64.b64encode(data).decode("ascii")))
    return last, results


def main(executor):
    base = git("rev-parse", "HEAD").decode().strip()
    code = run_pipeline(executor=executor)
    last, files = prepare(code, executor)
    # Las líneas numeradas permiten detectar registros incompletos antes de publicar.
    manifest = dict(base=base, code=code, last=last, files=[])
    for index, (path, sha, data) in enumerate(files):
        chunks = [data[i:i+4096] for i in range(0, len(data), 4096)]
        manifest["files"].append(dict(path=path, sha=sha, chunks=len(chunks)))
        for n, chunk in enumerate(chunks):
            print(f"SPJC_DATA {index} {n} {chunk}")
    print("SPJC_RESULT " + json.dumps(manifest, separators=(",", ":")))


if __name__ == "__main__":
    main(sys.argv[1])
