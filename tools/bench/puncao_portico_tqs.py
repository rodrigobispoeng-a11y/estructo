"""D-2739: esforços da punção da laje lisa pelo pórtico e pela grelha × TQS, e a malha × o .GRE do TQS.

Modelo `tools/obra_padrao_puncao_tqs.py` (no TQS: EST-OP-LAJES-PUN), Modelo VI. Sem argumentos, a tabela dos 36 pilares: F, Mx e
My característicos do pórtico, da grelha e do desenho da punção do TQS. Com a pasta do edifício no TQS (FOR0003M.GRE,
FOR0004M.GRE e FOR0005M.GRE, só leitura, fora do repositório), também as linhas da malha que só um dos dois tem.

Uso: python -m tools.bench.puncao_portico_tqs [pasta do EST-OP-LAJES-PUN, com uma subpasta por piso]
"""
from __future__ import annotations

import sys
from pathlib import Path

GRE = {"Piso 1": "FOR0003M.GRE", "Piso 2": "FOR0004M.GRE", "Cobertura": "FOR0005M.GRE"}


def tabela(proj, ed) -> None:
    from estructo.puncao import do_modelo as dm
    from estructo.puncao import do_portico as dp
    from estructo.vigas import processamento as vp
    from tests.test_puncao_laje_bordo_d2736 import TQS

    def linha(lista):
        e = max(lista, key=lambda x: x.f)
        return "%7.2f %6.2f %6.2f" % tuple(v / 1.4 / 9.80665 for v in (e.f, -e.m_dir_y, e.m_dir_x))
    print(f"{'':15s} {'pórtico (tf, tf·m)':22s} | {'grelha':21s} | TQS")
    for pav in ed.pavimentos:
        if not pav.lajes:
            continue
        proc, lidos = vp.resolver_grelha(proj, ed, pav.id), dp.da_planta(proj, ed, pav.id) or {}
        for p in dm.pilares_candidatos(ed, pav):
            poli, lance = dm.secao_do_pilar(ed, pav, p)
            centro = dm.pilar_calcpunc(p, poli, lance)[1]
            novo, _de = dm.esforcos_da_puncao(proj, ed, pav.id, proc, p, centro, do_portico=lidos)
            t = TQS.get((pav.nome, p.nome))
            print(f"{pav.nome:9s} {p.nome:4s}  {linha(novo)} | {linha(dm.esforcos_do_pilar(proc, p.id, centro))} | "
                  + ("%7.2f %6.2f %6.2f" % t[:3] if t else ""))


def _trechos(barras) -> dict:
    """{(direção, coordenada, plastificada): trechos unidos}, em m arredondados."""
    por: dict = {}
    for a, b, plastica in barras:
        k = 0 if abs(a[0] - b[0]) < 1e-6 else 1 if abs(a[1] - b[1]) < 1e-6 else None
        if k is not None:
            por.setdefault(("xy"[k], round(a[k], 2), plastica), []).append(sorted((round(a[1 - k], 3), round(b[1 - k], 3))))
    saida = {}
    for chave, v in por.items():
        unidos: list = []
        for p, q in sorted(v):
            if unidos and p <= unidos[-1][1] + 1e-3:
                unidos[-1][1] = max(unidos[-1][1], q)
            else:
                unidos.append([p, q])
        saida[chave] = {tuple(x) for x in unidos}
    return saida


def malha(proj, ed, pasta: Path) -> None:
    from estructo.tqs import rsx_grelha as rg
    from estructo.vigas import processamento as vp
    for pav in ed.pavimentos:
        if pav.nome not in GRE:
            continue
        g = rg.ler_gre((pasta / pav.nome / GRE[pav.nome]).read_bytes())
        tqs = _trechos((g.nos[b.no_i], g.nos[b.no_f], b.secao == 4) for b in g.barras.values() if b.secao in (3, 4))
        s = vp.grelha_carregada(proj, ed, pav.id)
        nosso = _trechos(((s.no(b.no_i).x, s.no(b.no_i).y), (s.no(b.no_j).x, s.no(b.no_j).y),
                          bool(b.modificadores) and min(m[1][1] for m in b.modificadores) < 0.1)
                         for b in s.barras if b.tipo == "grelha_laje")
        for k in sorted(set(tqs) | set(nosso)):
            t, e = tqs.get(k, set()), nosso.get(k, set())
            if t != e:
                print(pav.nome, k, "só no TQS", sorted(t - e), "só no Estructo", sorted(e - t))


def main(argv: list[str]) -> int:
    from tools.obra_padrao_puncao_tqs import projeto_puncao
    proj = projeto_puncao()
    ed = proj.edificios[0]
    tabela(proj, ed)
    if len(argv) > 1:
        malha(proj, ed, Path(argv[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
