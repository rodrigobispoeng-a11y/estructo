"""Negativos separados no meio do vão: como o CAD/Vigas do TQS os arma (CAL.20, D-2707).

Lê os pares VGESFS.LST e VIGAS.REP de uma pasta (edifícios do TQS, só leitura) e lista cada vão com trecho de M[-] que
não toca as pontas: os momentos nos 13 pontos, as barras da esquerda, do M[-] máximo e da direita, e a As de cima ao
longo do vão (`DIAG_ANCNEG`, Y necessária e YAS existente, cm²).

Uso: python tools/bench/negativos_do_vao_tqs.py <pasta>. Os dados das obras ficam fora do repositório.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

RUIDO = 0.05          # tf·m, a última casa da listagem


def trechos(m_min) -> list[tuple[int, int]]:
    """Trechos (primeiro e último ponto) de M[-] que não tocam as pontas do vão."""
    saida, i = [], 0
    while i < len(m_min):
        if m_min[i] > -RUIDO:
            i += 1
            continue
        j = i
        while j + 1 < len(m_min) and m_min[j + 1] <= -RUIDO:
            j += 1
        if i > 0 and j < len(m_min) - 1:
            saida.append((i, j))
        i = j + 1
    return saida


def main() -> int:
    from estructo.tqs.resultados_vigas import ler_vgesfs
    from tools.bench.positivo_no_apoio_tqs import _f, ler, lista
    n = 0
    for rep in sorted(Path(sys.argv[1]).rglob("VIGAS.REP")):
        lst = rep.parent / "VGESFS.LST"
        if not lst.exists():
            continue
        vigas, _avisos = ler_vgesfs(lst.read_bytes())
        do_rep = {b.get("NAME"): b for b in lista(ler(rep), "BEAM")}
        for v in vigas.values():
            for s in v.vaos:
                if v.nome not in do_rep or not trechos(s.m_min):
                    continue
                n += 1
                vao = lista(do_rep[v.nome], "SPAN")[s.numero - 1]
                pontos = lista(vao, "DIAG_ANCNEG")
                barras = " ".join(f"{int(_f(vao, 'N_AS_' + q))}ø{1000 * _f(vao, 'FI_AS_' + q):g}"
                                  for q in ("LEFT", "NEGMAX", "RIGHT"))
                print(rep.parent.parent.name, v.nome, s.numero, f"{s.b * 100:.0f}x{s.h * 100:.0f} L={s.comprimento:.2f}",
                      barras)
                print("   M[-]:", [round(x, 2) for x in s.m_min])
                if pontos:
                    perto = [min(pontos, key=lambda q: abs(_f(q, "X") - x)) for x in s.abscissas]
                    print("   Y/YAS:", [(round(_f(p, "Y"), 2), round(_f(p, "YAS"), 2)) for p in perto])
    print(f"{n} vãos com negativo separado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
