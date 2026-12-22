"""Momentos das pontas de um pilar nos eixos principais, caso a caso, de um pickle do `momentos_pilares_rsx.py`
(VI.11z32, D-2360, 19/12/2026).

O placar compara o «|M| menor» do pilar em L/U nos eixos principais (D-2301, `comparar_pilares._eixos_principais`);
o `momentos_pilares_rsx.py` imprime os do Estructo nos eixos globais. Aqui saem, por lance e ponta, os momentos
projetados em u1 e u2 para PP, Permanente e Variável, com o sinal, para somar e comparar com os My/Mz do RSX.

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/momentos_pilares_rsx.py <pasta TQS> --guardar /tmp/p.pkl P1 [--criterio NOME=VALOR]
    python tools/bench/momentos_pilar_principais.py /tmp/p.pkl P1 [/tmp/outro.pkl ...]
"""
from __future__ import annotations

import os
import pickle
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main() -> None:
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.combinacoes import CombinacaoAnalise
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.tqs.comparar_pilares import _eixos_principais
    *pickles, nome = sys.argv[1:]
    for f in pickles:
        with open(f, "rb") as fh:
            d = pickle.load(fh)
        snap, res = d["snap"], d["res"]
        pid = next(k for k, v in d["nomes"].items() if v == nome)
        eixos = _eixos_principais(snap, res)
        print(f"{f}: {nome} (u1, u2 em kN·m)")
        for caso in ("PP", "Permanente", "Variável"):
            comb = CombinacaoAnalise(caso, cb.CARACTERISTICA, ((caso, 1.0),), "diag")
            linhas = []
            for e in cm.esforcos_de_pilares(snap, res, [comb]):
                if e.pilar != pid or e.estacao not in ("base", "topo"):
                    continue
                u = eixos.get((pid, e.lance), ((1.0, 0.0), (0.0, 1.0)))
                m1 = e.Mx * u[0][0] + e.My * u[0][1]
                m2 = e.Mx * u[1][0] + e.My * u[1][1]
                linhas.append((e.cota, e.estacao, m1, m2))
            print(f"  {caso}")
            for cota, est, m1, m2 in sorted(linhas, key=lambda t: (t[0], t[1] == "base")):
                print(f"    {est:4s} z {cota:6.2f}  u1 {m1:7.2f}  u2 {m2:7.2f}")


if __name__ == "__main__":
    main()
