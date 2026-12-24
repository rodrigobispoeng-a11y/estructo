"""Que obras têm vínculo de ponta nas vigas do pórtico (engaste parcial, articulação, momento imposto)?

Conferência da PRE.6a (24/12/2026): no Modelo VI a viga dividida pelos nós da laje repetia esses vínculos em cada
pedaço. Só muda de resultado a obra em Modelo VI com viga assim; nas outras o pórtico é o mesmo antes e depois.

Uso (na pasta do repositório; a pasta do TQS só é lida): python tools/bench/pontas_vigas_modelo_vi.py <pasta do TQS> [...]
Uma linha por obra: modelo estrutural, barras de viga, pontas com cada vínculo e as vigas delas. Não resolve nada.
"""
from __future__ import annotations

import os
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

CAMPOS = ("fixidez", "articulacao", "momento_imposto", "rotula_caso")


def projeto_da_pasta(pasta: str):
    """(projeto, edifício) importados como no `validar_obra`."""
    from pathlib import Path

    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from estructo.tqs.importar_rpus import criterios_sem_hiperestatico
    from tools.validar_obra import _fck_do_tqs
    fck_v, fck_p = _fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    ed, _avisos = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta).name}", fck_vigas_por_planta=True)
    if fck_p:
        ed.fck_pilares = fck_p
    return Projeto(obra=Obra(ed.nome, autores=["Eng. Rodrigo"]), edificios=[ed],
                   criterios=[*ep.criterios_do_tqs(lido, ed), *criterios_sem_hiperestatico(lido, ed)]), ed


def main(argv: list[str]) -> int:
    from estructo.analitico import portico
    for pasta in argv[1:]:
        t = time.perf_counter()
        try:
            proj, ed = projeto_da_pasta(pasta)
            snap = portico.gerar(proj, ed)
        except Exception as erro:                                # noqa: BLE001 (uma obra não derruba as outras)
            print(f"{pasta}: não gerou ({erro!r})", flush=True)
            continue
        n, vigas = Counter(), set()
        for b in snap.barras:
            for c in CAMPOS:
                for p in ("i", "j"):
                    if getattr(b, f"{c}_{p}"):
                        n[c] += 1
                        vigas.add(b.origem[0].elemento_id)
        print(f"{pasta}: modelo {ed.modelo_estrutural}, {len(snap.barras)} barras, {dict(n) or 'nenhum vínculo de ponta'}, "
              f"{len(vigas)} vigas, {time.perf_counter() - t:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
