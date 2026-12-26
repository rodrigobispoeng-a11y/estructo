"""Cortantes dos pilares de um piso, Estructo × TQS, para achar esforço horizontal ou giro de diafragma que falta num deles
(VI.11b2c6, 23/12/2026).

Em cada lance entre as cotas pedidas, V = (soma dos momentos das pontas)/h nas duas direções, para PP, Permanente e Variável
(casos «- VTN» do TQS). O sinal do TQS não vem do arquivo nos eixos globais: vale o par de sinais mais perto do Estructo.

    python tools/bench/cortantes_pilares_piso.py <pasta TQS> <portico.pkl> <cota da base> [<cota da base> …]

O .pkl é o do `momentos_pilares_rsx.py --guardar`. Dados das obras ficam fora do repositório."""
from __future__ import annotations

import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
TF = 9.80665


def main() -> None:
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.tqs import portico_rsx as pr
    from tools.bench.momentos_pilares_rsx import CASOS
    pasta, pkl, cotas = sys.argv[1], sys.argv[2], [float(c) for c in sys.argv[3:]]
    with open(pkl, "rb") as fh:
        d = pickle.load(fh)
    snap, res, nomes = d["snap"], d["res"], d["nomes"]
    f_por, f_rsx, _b = pr.arquivos(pasta)
    por = pr.ler_por(f_por.read_bytes())
    casos_t = pr.ler_rsx(f_rsx, len(por.barras))
    xy = {b.origem[0].elemento_id: (snap.no(b.no_i).x, snap.no(b.no_i).y) for b in snap.barras
          if b.origem and b.origem[0].motivo == "lance_pilar"}
    for caso, titulo in CASOS:
        comb = cm.CombinacaoAnalise(caso, cb.CARACTERISTICA, ((caso, 1.0),), "diag")
        est: dict = {}
        for e in cm.esforcos_de_pilares(snap, res, [comb]):
            if e.estacao in ("base", "topo"):
                est.setdefault((e.pilar, e.lance), {})[e.estacao] = e
        trechos = pr.trechos_de_pilar(por, casos_t[por.titulos.index(titulo)])
        for z in cotas:
            print(f"{caso}, lance de {z:g}: M do pé e do topo e V = ΔM/h (kN·m, kN), Estructo × TQS")
            total = [0.0] * 4
            for (pid, _la), par in sorted(est.items(), key=lambda kv: int("0" + "".join(filter(str.isdigit, nomes[kv[0][0]])))):
                b, t = par["base"], par["topo"]
                tq = next((q for q in trechos if abs(q.z_base - z) < 0.1 and abs(b.cota - z) < 0.1
                           and abs(q.x - xy[pid][0]) < 0.15 and abs(q.y - xy[pid][1]) < 0.15), None)
                if tq is None:
                    continue
                h, linha = t.cota - b.cota, f"  {nomes[pid]:4s}"
                for k, (mb, mt, m) in enumerate(((b.Mx, t.Mx, tq.my), (b.My, t.My, tq.mz))):
                    tb, tt = min(((s1 * abs(m[0]) * TF, s2 * abs(m[1]) * TF) for s1 in (1, -1) for s2 in (1, -1)),
                                 key=lambda q: abs(q[0] - mb) + abs(q[1] - mt))
                    ve, vt = (mt - mb) / h, (tt - tb) / h
                    total[2 * k] += ve
                    total[2 * k + 1] += vt
                    linha += (f" | {'Mx' if k == 0 else 'My'} {mb:7.2f} {mt:7.2f} × {tb:7.2f} {tt:7.2f}"
                              f"  V {ve:6.2f} × {vt:6.2f} ({ve - vt:+.2f})")
                print(linha)
            print("  soma V: Mx {:.2f} × {:.2f}   My {:.2f} × {:.2f}".format(*total))


if __name__ == "__main__":
    main()
