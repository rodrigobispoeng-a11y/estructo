"""VI.11d3c (22/12/2026): esforços de cálculo de lances escolhidos dos pilares do modelo-padrão de cargas especiais,
para conferir com a LISPIL do TQS (FNd, Mxd, Myd do caso que pediu a armadura) por combinação.

Uso (na pasta do repositório):
    python -m tools.bench.pilares_lance_cargas [--tipos 16] [--pasta-tqs PASTA] P10:9,10 P7:2,3 ...
    python -m tools.bench.pilares_lance_cargas --pasta-tqs PASTA --placar      (D-2453: só os pilares no placar)
Sem `--pasta-tqs` gera o modelo de `tools/obra_padrao_cargas_tqs.py`; com ela, importa a pasta do TQS como o
`tools/validar_obra.py` (mesmos critérios). Lance n = o n-ésimo de baixo para cima (o L.n do TQS).
Imprime, por lance: a seção governante (combinação, estação, N, Mx, My, aproveitamento), o As nec. e, por combinação
com vento, os N/Mx/My de topo e base (com o γz aplicado). kN e kN·m.
"""
from __future__ import annotations

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _modelo(tipos: int, pasta: str):
    from estructo.modelo import Obra, Projeto
    if pasta:
        from tools import validar_obra as vo
        from estructo.tqs import edificio_pasta as ep
        fck_v, fck_p = vo._fck_do_tqs(pasta)
        lido = ep.ler_pasta(pasta)
        e, _ = ep.importar(lido, fck_v or 25.0, semente_ids="VI.10:diag", fck_vigas_por_planta=True)
        if fck_p:
            e.fck_pilares = fck_p
        return Projeto(obra=Obra("diag"), edificios=[e], criterios=ep.criterios_do_tqs(lido, e)), e
    from tools import obra_padrao_cargas_tqs as oc
    e = oc.obra_cargas(tipos)
    return Projeto(obra=Obra("diag"), edificios=[e]), e


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("alvos", nargs="*", help="P10:9,10")
    ap.add_argument("--placar", action="store_true", help="compara os pilares com a pasta do TQS (aço necessário)")
    ap.add_argument("--tipos", type=int, default=16)
    ap.add_argument("--pasta-tqs", default="")
    ap.add_argument("--processos", type=int, default=1)
    a = ap.parse_args(argv)
    alvos = {}
    for s in a.alvos:
        p, ls = s.split(":")
        alvos[p] = {int(x) for x in ls.split(",")}
    from estructo import execucao_global as eg
    from estructo.pilares.as_necessario import as_necessario
    proj, e = _modelo(a.tipos, a.pasta_tqs)
    t = time.perf_counter()
    r = eg.executar(proj, e, ("pilares",), processos=a.processos)
    print(f"# processado em {time.perf_counter() - t:.0f} s; erros: {r.erros}")
    print("# critérios:", ", ".join(f"{c.chave}={c.valor}" for c in proj.criterios))
    combs = {}
    if r.pilares.portico is not None:
        for c in r.pilares.portico[2]:
            combs[c.nome] = c
    if a.placar and a.pasta_tqs:
        _placar(a.pasta_tqs, e, r)
    for p in r.pilares.ordenados():
        if p.nome not in alvos:
            continue
        for k, la in enumerate(sorted(p.lances, key=lambda x: x.cota_base), start=1):
            if k not in alvos[p.nome]:
                continue
            print(f"\n## {p.nome} L{k} ({la.nivel}) {la.b * 100:.0f}×{la.h * 100:.0f}")
            if la.erro is not None:
                print("  erro:", la.erro)
                continue
            res = la.resultado
            g = res.escolha.resultado.governante()
            s = g.secao
            arr = res.escolha.arranjo
            print(f"  arranjo {arr.n_barras} ø{arr.bitola_mm:g} As {arr.area * 1e4:.2f}; As nec "
                  f"{as_necessario(res.escolha).as_nec * 1e4:.2f} cm²")
            print(f"  governante: {s.combinacao} [{s.estacao}] N {s.n:.1f} Mx {s.mx:.1f} My {s.my:.1f} "
                  f"apr {g.aproveitamento:.3f} ({s.porque})")
            c = combs.get(s.combinacao.replace(" (VTN)", ""))
            if c is not None:
                print("  parcelas:", ", ".join(f"{caso} {f:.3f}" for caso, f in c.parcelas), "|", c.regra)
            for d in getattr(s, "direcoes", ())[:2]:
                print("   direção:", {k2: (round(v, 2) if isinstance(v, float) else v)
                                      for k2, v in vars(d).items() if not k2.startswith("_")})
            por = {}
            for ef in la.esforcos:
                por.setdefault(ef.combinacao, []).append(ef)
            for comb, efs in sorted(por.items()):
                if "VTN" in comb or "favor" in comb:
                    continue
                txt = "; ".join(f"{ef.estacao} N {ef.N:.1f} Mx {ef.Mx:.1f} My {ef.My:.1f}" for ef in efs)
                gz = efs[0].gama_z
                print(f"  {comb} (γz {gz if gz is None else round(gz, 4)}): {txt}")
    return 0


def _placar(pasta, e, r) -> None:
    """Pilares × TQS como no `tools/validar_obra.py` (sem a folga do caso 1 × soma): o placar do aço necessário e as
    linhas fora, com a linha informativa do arranjo do próprio Estructo ao lado (D-2453)."""
    from estructo.tqs import comparar_pilares as cp
    from estructo.tqs import placar as pl
    selec, lispil, carpil, _ = cp.ler_pilares(pasta)
    est = cp.lances_do_estructo(r.pilares, cotas_pisos=cp.cotas_dos_pisos(e))
    comps, _ = cp.comparar_edificio(selec, lispil, carpil, est)
    placar, fora = pl.calcular({"Pilares": comps})
    for g in placar:
        if g.n:
            print(f"# placar {g.grandeza}: {g.dentro_meta}/{g.n} (faixas {g.faixas})")
    info = {(c.nome, ln.vao): ln.estructo for c in comps for ln in c.linhas
            if ln.grupo == "Aço necessário" and ln.situacao not in ("dentro", "fora")}
    for f in sorted(fora, key=lambda x: -x.diferenca):
        proprio = info.get((f.elemento, f.vao)) if f.linha.startswith("Aço necessário") else None
        print(f"  fora {f.elemento} L{f.vao} {f.linha}: TQS {f.tqs:.2f} × {f.estructo:.2f} "
              + (f"(arranjo do Estructo {proprio:.2f}) " if proprio is not None else "")
              + f"{100 * f.diferenca:.1f} % (sem a folga do caso 1 × soma, D-2353)")


if __name__ == "__main__":
    raise SystemExit(main())
