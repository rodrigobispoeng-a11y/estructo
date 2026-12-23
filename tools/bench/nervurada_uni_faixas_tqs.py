"""Nervurada × TQS (VI.11e3e3, D-2552; bidirecional desde a D-2616): As necessário de cada nervura e de cada faixa maciça das pontas do
Estructo ao lado das faixas positivas do TQS (FAP), pela posição. Monta o projeto como o `tools/validar_obra.py`, só
com os passos das vigas (a grelha), e dimensiona as lajes da planta. O CSV é o `faixas.csv` do leitor do PLACAR3
(separado por vírgula ou ponto e vírgula).

Uso: python tools/bench/nervurada_uni_faixas_tqs.py <pasta TQS> <faixas.csv> <planta>
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _faixa_do_tqs(linhas, lp, d: str, n):
    """A faixa do TQS na linha da nervura `n`; na linha cortada por furo, a do mesmo trecho. Na bidirecional a faixa do TQS cobre
    várias nervuras: a que passa pela nervura, com a seção do mesmo tipo (tira maciça ou T); a nervura da borda, que o TQS calcula
    como faixa retangular até a viga, fica sem par."""
    uni = lp.nervurada.unidirecional

    def na_linha(q):
        x = float(q["xy"[1 - k] + "_meio"]) / 100
        if uni:
            return abs(x - n.coord) < 0.02
        if n.faixa:
            return abs(x - n.coord) < 0.02 and abs(float(q["b"]) / 100 - n.faixa) < 0.002
        return abs(x - n.coord) < float(q["largura"]) / 200 + 0.01 and q["tipo"] == "nervura_T"
    k = "xy".index(d)
    g0, g1 = lp.painel.faces(d)
    u0, u1 = (g0 if n.pontas[0] is None else n.pontas[0]), (g1 if n.pontas[1] is None else n.pontas[1])
    achadas = [q for q in linhas if q["lajes"] == lp.nome and q["dir"] == d.upper() and q["tipo"] != "macica"
               and na_linha(q)
               and u0 - 0.05 < float(q["xy"[k] + "_meio"]) / 100 < u1 + 0.05]
    return max(achadas, key=lambda q: float(q["As_gravado"]) / float(q["b"]), default=None)


def main(argv=None) -> int:
    pasta, faixas, planta = (argv or sys.argv[1:])[:3]
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import validar_obra as vo
    from estructo import execucao_global as eg
    from estructo.lajes import processamento as pl
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep

    fck_v, fck_p = vo._fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    ed, _a = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta).name}", fck_vigas_por_planta=True)
    if fck_p:
        ed.fck_pilares = fck_p
    proj = Projeto(obra=Obra("diagnóstico", autores=["Eng. Rodrigo"]), edificios=[ed],
                   criterios=ep.criterios_do_tqs(lido, ed))
    r = eg.executar(proj, ed, vo.GRUPOS_VIGAS, processos=1)
    pav = vo._pavimento(ed, planta)
    proc = pl.processar_pavimento(proj, ed, pav.id, proc=r.vigas[pav.id])
    texto = Path(faixas).read_text(encoding="utf-8")
    linhas = [q for q in csv.DictReader(texto.splitlines(), delimiter=";" if ";" in texto.splitlines()[0] else ",")
              if q["planta"] == planta and q["sinal"] == "+"]
    difs = []
    print("laje dir coord  b(cm)  Md Estructo × TQS (kN·m)   As nec. Estructo × TQS (cm²)   dif.")
    for lp in sorted(proc.lajes.values(), key=lambda x: x.nome):
        if lp.nervurada is None:
            print(lp.nome, lp.erro or "não é nervurada")
            continue
        for d in lp.nervurada.ordem:
            for n in lp.nervurada.nervuras[d]:
                t = _faixa_do_tqs(linhas, lp, d, n)
                if t is None:
                    print(f"{lp.nome} {d} {n.coord:.3f} sem faixa no TQS")
                    continue
                b = n.faixa or float(t["b"]) / 100                    # as tiras juntas do furo (D-2558): por largura
                md = 1.4 * float(t["Mk"]) * b * 9.80665
                as_t = float(t["As_gravado"]) * b / (float(t["b"]) / 100)
                difs.append(100 * (n.as_necessaria / as_t - 1))
                print(f"{lp.nome:4} {d} {n.coord:7.3f} {b * 100:5.1f} {n.md:8.3f} {md:8.3f} "
                      f"{n.as_necessaria:8.4f} {as_t:8.4f} {difs[-1]:+6.2f} %")
        for reg in lp.nervurada.regioes:                              # capitel (D-2558): cm²/m
            for d, r in reg.direcoes.items():
                do_tqs = [q for q in linhas if q["lajes"] == lp.nome and q["dir"] == d.upper() and q["tipo"] == "macica"]
                if do_tqs:
                    as_t = max(float(q["As_gravado"]) for q in do_tqs)
                    difs.append(100 * (r.as_necessaria / as_t - 1))
                    print(f"{lp.nome:4} {d} capitel, por metro: As {r.as_necessaria:.3f} × {as_t:.3f} cm²/m {difs[-1]:+6.2f} %")
    if difs:
        print(f"{len(difs)} faixas; diferença de {min(difs):+.2f} a {max(difs):+.2f} %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
