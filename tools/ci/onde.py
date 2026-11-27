"""Onde roda o CI do PR: no Predator (de graça) ou no Linux do GitHub (pago, só de reforço). 27/11/2026.

Decisão do Eng. Rodrigo: CI no Predator (2 runners) e, para zerar a fila sem esperar, os runners Linux do GitHub,
economizando ao máximo os minutos pagos. Regra: se há runner do Predator livre (jobs self-hosted rodando ou na
espera abaixo de PREDATOR_RUNNERS), o PR vai para o Predator; senão, para o Linux.

Uso no CI: `python3 tools/ci/onde.py` grava `alvo=windows` ou `alvo=linux` em GITHUB_OUTPUT. Só biblioteca padrão.
Erro ao consultar a API = Predator (nunca gasta minuto pago por engano).
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

PADRAO_RUNNERS = 2


def jobs_no_predator(rodadas: list[dict], jobs_da_rodada, ignorar_id: int | None = None) -> int:
    """Jobs em runner próprio (rótulo self-hosted) rodando ou esperando, fora a rodada atual."""
    total = 0
    for r in rodadas:
        if r["id"] == ignorar_id:
            continue
        for j in jobs_da_rodada(r["id"]):
            if j.get("status") in ("queued", "in_progress", "waiting", "pending") and "self-hosted" in j.get("labels", []):
                total += 1
    return total


def escolher(ocupados: int, runners: int) -> str:
    return "windows" if ocupados < runners else "linux"


def _api(caminho: str) -> dict:
    repo = os.environ["GITHUB_REPOSITORY"]
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}{caminho}", headers={
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def main() -> int:
    try:
        runners = int(os.environ.get("PREDATOR_RUNNERS") or PADRAO_RUNNERS)
    except ValueError:
        runners = PADRAO_RUNNERS
    atual = int(os.environ["GITHUB_RUN_ID"]) if os.environ.get("GITHUB_RUN_ID") else None
    try:
        rodadas = []
        for status in ("in_progress", "queued"):
            rodadas += _api(f"/actions/runs?status={status}&per_page=100")["workflow_runs"]
        ocupados = jobs_no_predator(rodadas, lambda rid: _api(f"/actions/runs/{rid}/jobs")["jobs"], atual)
        alvo = escolher(ocupados, runners)
        print(f"Predator: {ocupados} job(s) rodando ou esperando, {runners} runner(s) -> {alvo}")
    except Exception as e:  # noqa: BLE001 - na dúvida, o Predator (de graça)
        alvo = "windows"
        print(f"erro ao consultar a fila ({e}); vai para o Predator")
    destino = os.environ.get("GITHUB_OUTPUT")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            f.write(f"alvo={alvo}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
