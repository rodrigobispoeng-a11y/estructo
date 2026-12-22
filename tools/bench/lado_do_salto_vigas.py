"""Lado do salto nos 13 pontos da VGESFS do TQS: em cada ponto de vão em que o diagrama do Estructo salta (carga
concentrada da laje no ponto), qual lado (esquerdo, direito) o TQS lista (VI.11c2n, D-2422, 21/12/2026).

Para cada viga do pickle do `diag_vigas_obra.py --guardar` e cada ponto 1 a 11 do vão (o vão de
`comparar_vigas._trecho_eixo`), lê o máximo e o mínimo das combinações ELU dos dois lados (Mk e Vk, ÷ 1,4) e conta o
lado que bate com a VGESFS (só quando um lado bate a 0,12 e o outro passa de 0,2), por metade do vão.

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/diag_vigas_obra.py <pasta TQS> --guardar /tmp/vigas.pkl "Tipo:V1" ...
    python tools/bench/lado_do_salto_vigas.py <pasta TQS> /tmp/vigas.pkl [--detalhe]
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import collections
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

TF, GAMA = 9.80665, 1.4


def main() -> None:
    from estructo.tqs import comparar_vigas as cv
    from estructo.vigas.esforcos import ELU
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("pickle")
    ap.add_argument("--detalhe", action="store_true")
    a = ap.parse_args()
    with open(a.pickle, "rb") as fh:
        dados = pickle.load(fh)
    plantas = {p.upper(): p for p in cv.plantas_com_resultados(a.pasta)}
    contagem, linhas = collections.Counter(), []
    for pl, vigas in dados.items():
        vg, _rg, _av = cv.ler_planta(a.pasta, plantas[pl])
        for nome, vp in vigas.items():
            if nome not in vg or vp.esforco is None or vp.dimensionamento is None:
                continue
            diags = vp.esforco.do_tipo(ELU)
            for iv, vao in enumerate(vp.entrada.vaos):
                if iv >= len(vg[nome].vaos) or vao.apoio_esq is None or vao.apoio_dir is None:
                    continue
                vt = vg[nome].vaos[iv]
                if len(vt.m_max) != 13:
                    continue
                ini, fim = cv._trecho_eixo(vao, list(vp.dimensionamento.envoltoria.x))
                for i in range(1, 12):
                    s = ini + (fim - ini) * i / 12
                    for gr, ts, fn, ler in (("Mk máx", vt.m_max, max, lambda d, x, l: d.momento(x, l)),
                                            ("Mk mín", vt.m_min, min, lambda d, x, l: d.momento(x, l)),
                                            ("Vk máx", vt.q_max, max, lambda d, x, l: d.valor("v", x, l)),
                                            ("Vk mín", vt.q_min, min, lambda d, x, l: d.valor("v", x, l))):
                        e = [fn(ler(d, s, lado) for d in diags) / GAMA for lado in ("esq", "dir")]
                        if abs(e[0] - e[1]) < 0.05:
                            continue
                        t = ts[i] * TF
                        dist = sorted([(abs(t - e[0]), "esq"), (abs(t - e[1]), "dir")])
                        if not (dist[0][0] < 0.12 and dist[1][0] > 0.2):
                            continue
                        metade = "1ª metade" if i < 6 else ("meio" if i == 6 else "2ª metade")
                        contagem[(gr, metade, dist[0][1])] += 1
                        linhas.append(f"{pl} {nome} vão {iv + 1} ponto {i} (s = {s:.3f}) {gr}: TQS {t:.2f}, "
                                      f"esq {e[0]:.2f}, dir {e[1]:.2f} → {dist[0][1]}")
    for k in sorted(contagem):
        print(f"{k[0]:7s} {k[1]:10s} {k[2]}: {contagem[k]}")
    if a.detalhe:
        print("\n".join(linhas))


if __name__ == "__main__":
    main()
