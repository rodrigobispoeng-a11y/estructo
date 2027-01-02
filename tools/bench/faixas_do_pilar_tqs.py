"""U.11d3 (D-4532): confere a verificação das faixas do pilar-parede do Modelo VI com um edifício processado no TQS Pilar.

Com as forças das barras verticais do próprio TQS (ESPACIAL: FOR<nnnn>SE.POR/.RSX e Columns_Strips_Forces_ULS.LST) e a
armadura que ele adotou em cada lance (PILAR/PILAR.REP), monta as demandas de `pilar_parede.demandas_da_faixa_do_portico`
e diz se cada faixa passa, com o aproveitamento da pior (para N constante). O TQS aceitou todas: uma que não passa aqui é
diferença de critério. Serve para testar critério novo sem reprocessar edifício nenhum.

    python -I tools/bench/faixas_do_pilar_tqs.py <pasta do edifício> [--pilar 1 ...] [--fck 25] [--gama 1.4]

Só leitura. A saída tem dados da obra: fica no material privado, nunca no repositório. As combinações são as de ELU de um
edifício com PP, permanentes, acidentais e quatro ventos (casos 1 a 12: 2 a 4, 5 a 8 e, com VTN, 10 a 12).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
for p in (str(RAIZ), str(RAIZ / "tools" / "bench")):
    if p not in sys.path:
        sys.path.insert(0, p)

TF = 9.80665


def combinacoes(psi_acid=0.8, psi_vento=0.6) -> dict[str, dict[int, float]]:
    """{nome: {caso do .POR (a partir de 1): fator}}, sem γf; VTN = as parcelas verticais enrijecidas."""
    out = {}
    for nome, (pp, pe, ac) in (("", (2, 3, 4)), (" VTN", (10, 11, 12))):
        out[f"G+Q{nome}"] = {pp: 1.0, pe: 1.0, ac: 1.0}
        for v in range(5, 9):
            out[f"G+Q+{psi_vento}V{v - 4}{nome}"] = {pp: 1.0, pe: 1.0, ac: 1.0, v: psi_vento}
            out[f"G+{psi_acid}Q+V{v - 4}{nome}"] = {pp: 1.0, pe: 1.0, ac: psi_acid, v: 1.0}
    return out


def faixas_do_arquivo(texto: str) -> dict:
    """{pilar: (centro da seção, [(x, y) da faixa])} do Columns_Strips_Forces_ULS.LST (o primeiro piso de cada pilar)."""
    out, linhas = {}, texto.splitlines()
    for k, ln in enumerate(linhas):
        if "Column number" in ln:
            pilar = int(ln.split()[0])
            xc, yc = (float(linhas[k + d].split()[0]) for d in (3, 4))
            pts = {}
            for m in linhas[k + 6:]:
                c = [x.strip() for x in m.split("\t")]
                if len(c) < 5 or not c[2].isdigit():
                    break
                pts[int(c[2])] = (float(c[3]), float(c[4]))
            out.setdefault(pilar, ((xc, yc), [pts[i] for i in sorted(pts)]))
    return out


def medidas_das_barras(texto: str) -> dict:
    """{barra: (ponto de referência do eixo local, w, t)} das seções e barras do .POR."""
    secoes, barras, modo = {}, {}, ""
    for ln in texto.splitlines():
        p = ln.split()
        if ln[:1].strip():
            modo = p[0]
        elif modo == "SECOES" and len(p) >= 7:
            secoes[int(p[0])] = (float(p[5]), float(p[6]))
        elif modo == "BARRAS" and len(p) >= 13:
            barras[int(p[0])] = ((float(p[10]), float(p[11])), *secoes[int(p[4])])
    return barras


def conferir(pasta: Path, fck: float, gama: float, so=()):
    """[(pilar, lance, barras, φ mm, faixas que não passam, pior aproveitamento, faixa, combinação)]."""
    from comparar_pilar_rep import ler_rep, lista

    from estructo.concreto.secao.elu import aproveitamento_n_constante
    from estructo.concreto.secao.geometria import Barra
    from estructo.concreto.secao.materiais import Concreto
    from estructo.pilares import pilar_parede as pp
    from estructo.pilares.contrato import EsforcoLamina
    from estructo.tqs.portico_rsx import ler_por, ler_rsx

    e = pasta / "ESPACIAL"
    f_por = next(iter(sorted(e.glob("FOR*SE.POR"))))
    por = ler_por(f_por.read_bytes())
    casos = ler_rsx(f_por.with_suffix(".RSX"), len(por.barras))
    medidas = medidas_das_barras(f_por.read_text(encoding="latin-1"))
    faixas = faixas_do_arquivo(next(e.glob("Columns_Strips*")).read_text(encoding="latin-1"))
    colunas = {int(re.sub(r"\D", "", c["NAME"])): c for c in lista(ler_rep(pasta / "PILAR" / "PILAR.REP"), "COLUMN")}
    conc, k = Concreto(fck), TF * gama
    for pilar, ((xc, yc), pts) in sorted(faixas.items()):
        if so and pilar not in so:
            continue
        z = 0.0
        for span in sorted(lista(colunas[pilar], "SPAN"), key=lambda s: int(s["INDEX"])):
            h = None
            por_faixa = {}
            for i, (x, y) in enumerate(pts):
                # as cinco barras do lance: as verticais no centro da faixa, de baixo para cima, a partir da cota z
                bs = sorted((min(por.nos[a][2], por.nos[b][2]), max(por.nos[a][2], por.nos[b][2]), n) for n, (a, b) in por.barras.items()
                            if all(abs(por.nos[q][0] - x) < 3e-3 and abs(por.nos[q][1] - y) < 3e-3 for q in (a, b))
                            and abs(por.nos[a][2] - por.nos[b][2]) > 1e-3 and min(por.nos[a][2], por.nos[b][2]) > z - 1e-3)[:5]
                h = bs[-1][1] - z
                (rx, ry), w, t = medidas[bs[0][2]]
                lugar = (x - xc, y - yc, rx - x, ry - y, w, t)
                por_faixa[f"F{i + 1}"] = (lugar, bs)
            pontos = [v for q, v in span.items() if q.startswith("SECTIONPTO[")]
            barras = [v for q, v in span.items() if q.startswith("REINFORCEMENT_PTO[")]
            cx, cy = _centroide([(float(v["PTOX"]), float(v["PTOY"])) for v in pontos])
            xs = [[q[c] for (lg, _bs) in por_faixa.values() for q in _cantos(lg)] for c in (0, 1)]
            ps = [[float(v[c]) for v in pontos] for c in ("PTOX", "PTOY")]
            deitado = abs((max(xs[0]) - min(xs[0])) - (max(ps[0]) - min(ps[0]))) > 0.02        # o .REP traz o pilar sem o giro
            arm = []
            for v in barras:
                bx, by = float(v["ARMD_PTOX"]) - cx, float(v["ARMD_PTOY"]) - cy
                arm.append(Barra(*((-by, bx) if deitado else (bx, by)), 1000 * float(v["ARMD_PHI"])))
            demandas = []
            for nome, (lugar, bs) in por_faixa.items():
                for comb, fatores in combinacoes().items():
                    pontas = []
                    for est, (_a, _b, n) in (("topo", bs[-1]), ("base", bs[0])):
                        v = [sum(f * casos[c - 1][n - 1][q] for c, f in fatores.items()) for q in range(12)]
                        embaixo = por.nos[por.barras[n][0]][2] < por.nos[por.barras[n][1]][2]
                        # N, My (fora do plano) e Mz (no plano) da ponta; no nó final o sinal é o oposto (ação na barra)
                        ni, mf, mp = (v[0], v[4], v[5]) if embaixo == (est == "base") else (-v[6], -v[10], -v[11])
                        pontas.append(EsforcoLamina("", "", nome, est, 0.0, comb, N=ni * k, M_plano=-mp * k, M_fora=-mf * k))
                    demandas += [pp.DemandaFaixa(comb, f) for f in pp.demandas_da_faixa_do_portico(
                        nome, *pontas, tuple(round(a, 6) for a in lugar), None, conc.fcd, h, 1.0, nm1r=True, fluencia_phi=2.5, fck=fck)]
            secao = pp._secoes_das_faixas([], arm, conc, pp._lugares(demandas))
            usos = []
            for d in demandas:
                md = pp.md_tot_da_faixa(secao(d.faixa), d.faixa)
                u = 99.0 if md is None else max(aproveitamento_n_constante(secao(d.faixa), d.faixa.ni, m, d.faixa.m_plano)
                                                for m in ((md,) if d.faixa.com_sinal else (md, -md)))
                usos.append((u, d.faixa.lamina, f"{d.combinacao}; N = {d.faixa.ni:.0f} kN, M = {d.faixa.md_tot:.1f} e {d.faixa.m_plano:.1f} kN·m, "
                             f"{len(secao(d.faixa).barras)} barras, {'pontas' if d.faixa.com_sinal else 'meio'}"))
            pior = max(usos)
            yield (pilar, int(span["INDEX"]), len(arm), arm[0].bitola_mm, len({x[1] for x in usos if x[0] > 1.0}), *pior)
            z += h


def _cantos(lugar):
    x, y, dx, dy, w, t = lugar
    return [(x + a * w / 2 * dx - b * t / 2 * dy, y + a * w / 2 * dy + b * t / 2 * dx) for a in (-1, 1) for b in (-1, 1)]


def _centroide(p):
    a = [(x0 * y1 - x1 * y0) for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1])]
    s = sum(a) * 3.0
    return tuple(sum((q0[i] + q1[i]) * c for q0, q1, c in zip(p, p[1:] + p[:1], a)) / s for i in (0, 1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--pilar", type=int, action="append", default=[])
    ap.add_argument("--fck", type=float, default=25.0)
    ap.add_argument("--gama", type=float, default=1.4)
    a = ap.parse_args(argv)
    print(f"{'pilar':>5} {'lance':>5} {'barras':>6} {'φ':>5} {'não passam':>10} {'pior':>6}  faixa  combinação")
    for pilar, lance, n, phi, fora, uso, faixa, comb in conferir(a.pasta, a.fck, a.gama, a.pilar):
        print(f"{pilar:>5} {lance:>5} {n:>6} {phi:>5.1f} {fora:>10} {uso:>6.2f}  {faixa:<5}  {comb}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
