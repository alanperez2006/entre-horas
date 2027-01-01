"""Prepara un único commit local. La autenticación solo se usa al subirlo."""
from datetime import datetime
import json
import os
from pathlib import Path

from actualizar import run_pipeline
from etl.entrega import STATE, git, prepare
from historico.preparar import LIMA


def covered(state, now):
    last = state.get("ultima_automatica") or {}
    if last.get("estado") != "ok" or not last.get("ultima_medicion"):
        return False
    start = now.astimezone(LIMA).replace(minute=0, second=0, microsecond=0)
    return (start <= datetime.fromisoformat(last["inicio"]) <= now
            and start <= datetime.fromisoformat(last["ultima_medicion"]) <= now)


def stage(files):
    if git("diff", "--cached", "--name-only"):
        raise ValueError("El índice no estaba vacío")
    expected = {path: sha for path, sha, _ in files}
    git("add", "--", *expected)
    changed = git("diff", "--cached", "--name-only", "-z").decode().split("\0")[:-1]
    if set(changed) != set(expected):
        raise ValueError("Cambios ajenos a la entrega")
    for path, sha in expected.items():
        if git("rev-parse", ":" + path).decode().strip() != sha:
            raise ValueError(f"Contenido alterado en {path}")


def main():
    state = json.loads(STATE.read_bytes()) if STATE.exists() else {}
    if covered(state, datetime.now(LIMA)):
        print("SPJC ya tiene una entrega completa para esta hora.")
        return
    code = run_pipeline(executor="AlanBot")
    last, files = prepare(code, "AlanBot")
    stage(files)
    message = "Registrar fallo de ingesta" if code == 3 else "Actualizar observaciones y pronósticos"
    git("-c", "user.name=AlanBot", "-c", "user.email=146782109+AlanAPS@users.noreply.github.com",
        "commit", "-m", f"{message} de SPJC · {last['inicio'][:13].replace('T', ' ')} h Lima")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as out:
        print("publish=true", file=out)
        print(f"code={code}", file=out)
        print("sha=" + git("rev-parse", "HEAD").decode().strip(), file=out)


if __name__ == "__main__":
    main()
