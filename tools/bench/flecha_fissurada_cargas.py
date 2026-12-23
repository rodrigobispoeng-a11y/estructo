"""VI.11d3c14 (D-2603): flecha final da grelha NÃO linear do modelo-padrão de cargas especiais × TQS (FOR<nnnn>N.*), sem o
notebook. A grelha é a do Estructo; o aço de cada barra é o que o TQS usou (as áreas do FOR<nnnn>N.GRE), para comparar só o método
(Branson, incrementos e α por parcela), e não o detalhamento. `--proprio` usa o aço do Estructo.

O TQS só faz a análise completa com o «Cálculo simplificado» desligado no GRELHANL.DAT (`ISIMPLIFYPROCGLO` 0): ligado, o
processamento global usa 1 incremento e o α1 em todas as cargas, e o resultado não serve para esta comparação.

Uso (na pasta do repositório, ~2 min):
    python -m tools.bench.flecha_fissurada_cargas "Tipo 1" --tqs PASTA/FOR0005N [--metodo parcelas] [--proprio]
"""
from __future__ import annotations

import argparse
import math
from dataclasses import replace
from pathlib import Path

from estructo.tqs import texto_de_bytes


def aco_das_barras(gre: bytes) -> dict[int, tuple[float, float]]:
    """{barra: (As de cima, As de baixo) em cm²}, as duas últimas colunas das BARRAS do FOR<nnnn>N.GRE."""
    linhas = texto_de_bytes(gre).split("\n")
    k = next(i for i, l in enumerate(linhas) if l.startswith("BARRAS"))
    campos = (l.split() for l in linhas[k + 1:k + 1 + int(linhas[k].split()[1])])
    return {int(v[0]): (float(v[-2]), float(v[-1])) for v in campos if len(v) >= 12}


def _mais_perto(barras: dict, p, q, limite: float = 0.30) -> int | None:
    """A barra do TQS paralela à nossa e mais perto do meio dela, até `limite` m (as duas grelhas dividem a linha em pontos
    diferentes: junto do apoio, do capitel e nas transversais da treliçada)."""
    mx, my, dx, dy = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2, q[0] - p[0], q[1] - p[1]
    comp = math.hypot(dx, dy)
    melhor, menor = None, limite
    for i, ((x1, y1), (x2, y2)) in barras.items():
        ux, uy = x2 - x1, y2 - y1
        c = math.hypot(ux, uy)
        if c < 1e-6 or comp < 1e-6 or abs(ux * dy - uy * dx) > 0.02 * c * comp:
            continue
        t = min(max(((mx - x1) * ux + (my - y1) * uy) / c ** 2, 0.0), 1.0)
        d = math.hypot(mx - x1 - t * ux, my - y1 - t * uy)
        if d < menor:
            melhor, menor = i, d
    return melhor


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pavimento")
    ap.add_argument("--tqs", required=True, help="caminho do FOR<nnnn>N, sem a extensão")
    ap.add_argument("--combinacao", default="CQPERM")
    ap.add_argument("--tipos", type=int, default=16)
    ap.add_argument("--metodo", choices=("tqs", "parcelas"), default="tqs", help="parcelas = o de antes da D-2605")
    ap.add_argument("--proprio", action="store_true")
    ap.add_argument("--vao", type=float, default=6.0, help="lado do painel para o resumo (m)")
    ap.add_argument("--pasta-tqs", default="", help="pasta do edifício no TQS (outro modelo que não o de cargas)")
    ap.add_argument("--parcelas", default="", help="«caso=fator;…» no lugar da quase permanente do Estructo (a mesma do TQS)")
    a = ap.parse_args(argv)
    from estructo.analitico import els_grelha as eg
    from estructo.fundacoes.blocos.processamento import tipos_dos_casos
    from estructo.lajes import hiperestatico as hp
    from estructo.tqs import rsx_grelha as rg
    from estructo.vigas import processamento as pr
    from tools.bench.deslocamentos_servico_cargas import _projeto
    proj, e = _projeto(a.tipos, a.pasta_tqs)
    pav = next(p for p in e.pavimentos if p.nome == a.pavimento)
    base = Path(a.tqs)
    g = rg.ler_grelha_tqs(base.with_suffix(".RSX"))
    topo = g.topologia
    k = next(i for i, t in enumerate(topo.casos) if a.combinacao in t)
    w_tqs = {i: -1000.0 * v[2] for i, v in enumerate(g.resultados.casos[k].nos, 1)}
    proc = pr.processar_pavimento(proj, e, pav.id, 1, servico=False) if a.proprio else pr.resolver_grelha(proj, e, pav.id)
    snap = proc.snapshot
    xy = {n.id: (round(n.x, 2), round(n.y, 2)) for n in snap.nos}
    nossos: dict = {}
    for n in snap.nos:
        nossos.setdefault(xy[n.id], n.id)
    aco = aco_das_barras(base.with_suffix(".GRE").read_bytes())
    por_pontas = {frozenset((tuple(round(c, 2) for c in topo.nos[b.no_i]), tuple(round(c, 2) for c in topo.nos[b.no_f]))): i
                  for i, b in topo.barras.items()}
    arm, sem = {}, 0
    pontas = {i: (topo.nos[b.no_i], topo.nos[b.no_f]) for i, b in topo.barras.items() if i in aco}
    onde = {n.id: (n.x, n.y) for n in snap.nos}
    if a.proprio:
        from estructo.vigas import servico as sv
        for vp in proc.vigas.values():
            if vp.ok and vp.armacao is not None:
                arm.update(sv.armaduras_da_grelha(snap, vp.viga_id, vp.armacao, vp.dimensionamento, ocorrencia=1))
            else:
                print(f"{vp.nome}: não dimensionada, taxa mínima")
        arm.update({**pr.armaduras_das_lajes(proc, proj, e, 1), **arm})
    else:
        for b in snap.barras:
            if b.tipo in eg.TIPOS:
                i = por_pontas.get(frozenset((xy[b.no_i], xy[b.no_j])))
                if i not in aco:
                    i = _mais_perto(pontas, onde[b.no_i], onde[b.no_j])
                if i in aco:
                    arm[b.id] = eg.ArmaduraBarra(aco[i][1] / 1e4, aco[i][0] / 1e4, 0.04, 0.04)
                else:
                    sem += 1
    qp = hp.qp_de_flecha(proc.combinacoes, proj, e)
    if a.parcelas:
        k = hp.fator_modulo_servico(proj, e)
        pares = (x.rsplit("=", 1) for x in a.parcelas.split(";"))
        qp = replace(qp, parcelas=tuple((caso, k * float(f)) for caso, f in pares))
    estagios = eg.resolver_incrementos_tqs(snap, qp, proj, e, arm) if a.metodo == "tqs" else eg.resolver_por_parcelas(
        snap, qp, proj, e, arm, eg.grupos_da_flecha(qp, tipos_dos_casos(snap)), 1)
    longo = pr.LongoPorParcelas(estagios, (1.5, 1.3, 0.0), "")
    res = eg.combinar_resultados([(c, r.resultado) for c, r in longo.coeficientes()])
    fis = sum(f < 0.999 for f in longo.final.fatores.values())
    print(f"{len(arm)} barras com aço, {sem} sem; {fis} fissuradas de {len(longo.final.fatores)}; {qp.parcelas}")
    linhas = []
    for i, p in topo.nos.items():
        n = nossos.get((round(p[0], 2), round(p[1], 2)))
        if n in res.deslocamentos:
            linhas.append((p, w_tqs[i], -1000.0 * res.deslocamentos[n][2], -1000.0 * longo.final.resultado.deslocamentos[n][2]))
    print(f"{len(linhas)} de {len(topo.nos)} nós; máximo TQS {max(x[1] for x in linhas):.3f} mm, Estructo "
          f"{max(x[2] for x in linhas):.3f} (imediata {max(x[3] for x in linhas):.3f})")
    print(f"TQS/Estructo {sum(x[1] * x[2] for x in linhas) / sum(x[2] ** 2 for x in linhas):.4f} (mínimos quadrados)")
    # o maior de cada painel (os vãos do modelo)
    paineis: dict = {}
    for p, t, w, _im in linhas:
        c = tuple(int(max(v - 0.01, 0.0) // a.vao) for v in p)
        m = paineis.setdefault(c, [0.0, 0.0])
        m[0], m[1] = max(m[0], t), max(m[1], w)
    for c, (t, w) in sorted(paineis.items()):
        print(f"  painel x {a.vao * c[0]:g}–{a.vao * (c[0] + 1):g} m, y {a.vao * c[1]:g}–{a.vao * (c[1] + 1):g} m: TQS {t:.2f} mm, Estructo {w:.2f} mm "
              f"({100 * (w / t - 1):+.1f} %)")


if __name__ == "__main__":
    main()
