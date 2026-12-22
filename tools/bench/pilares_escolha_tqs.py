"""VI.11d2i (22/12/2026): por que as barras e os estribos dos pilares diferem dos do TQS (item 15, D-2444).

Uso (na pasta do repositório):
    python -m tools.bench.pilares_escolha_tqs PASTA_TQS saida.json [--processos 2]      (processa e grava)
    python -m tools.bench.pilares_escolha_tqs --ler saida.json [--linhas]               (só resume)
Importa a pasta do TQS como o `tools/validar_obra.py`, processa só os pilares e grava, por lance, os dois arranjos, o
As de cada um, o As necessário (do TQS, do Estructo no arranjo próprio e no do TQS) e os dois estribos, com o que
governou o do Estructo. O resumo separa a escolha do arranjo (área maior, igual ou menor) do estribo que só acompanha
a bitola longitudinal. As em cm².
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def coletar(pasta: str, processos: int) -> list[dict]:
    from estructo import execucao_global as eg
    from estructo.tqs import comparar_pilares as cp
    from tools.bench.pilares_lance_cargas import _modelo
    proj, e = _modelo(0, pasta)
    r = eg.executar(proj, e, ("pilares",), processos=processos)
    print("# erros:", r.erros)
    selec, lispil, carpil, _ = cp.ler_pilares(pasta)
    est = cp.lances_do_estructo(r.pilares, cotas_pisos=cp.cotas_dos_pisos(e))
    comps, _ = cp.comparar_edificio(selec, lispil, carpil, est)
    trans = {}
    for p in r.pilares.pilares.values():
        for k, la in enumerate(sorted(p.lances, key=lambda x: x.cota_base), start=1):
            t = la.resultado.transversal if la.erro is None and la.resultado is not None else None
            trans[(p.nome, k)] = (t.governa, [list(x) for x in t.recusadas]) if t is not None else ("", [])
    out = []
    for c in comps:
        piso = {(la.piso if la.piso is not None else la.numero): la for la in est.get(c.nome, [])}
        for vao in sorted({ln.vao for ln in c.linhas if ln.vao is not None}):
            de = {ln.grandeza: ln for ln in c.linhas if ln.vao == vao}
            arm, estr = de.get("Armadura longitudinal"), de.get("Estribo")
            la = piso.get(vao)
            if arm is None or la is None:
                continue
            nec = next((ln for g, ln in de.items() if g.startswith("As nec.") and ln.situacao != "informativo"
                        and "no arranjo do Estructo" not in g), None)
            as_ = de.get("As adotada")
            out.append({"pilar": c.nome, "lance": vao, "b": la.b_cm, "h": la.h_cm,
                        "arm_tqs": arm.texto_tqs, "arm_est": arm.texto_estructo, "sit_arm": arm.situacao,
                        "as_tqs": as_.tqs if as_ else None, "as_est": la.as_cm2, "nec_est": la.as_nec_cm2,
                        "nec_tqs": nec.tqs if nec else None, "nec_est_no_tqs": nec.estructo if nec else None,
                        "estr_tqs": estr.texto_tqs if estr else "", "estr_est": estr.texto_estructo if estr else "",
                        "sit_estr": estr.situacao if estr else "", "governa": trans.get((c.nome, la.numero), ("",))[0]})
    return out


def _bitola(arm: str) -> str:
    return arm.split("ø")[-1].strip() if "ø" in arm else ""


def _area(arm: str) -> float:
    """cm² do texto do arranjo («6 ø12,5»); 0 sem barras. O As da LISPIL é o do lance dimensionado sozinho; o da SELEC,
    com a prumada (barras que descem), é o do texto."""
    if "ø" not in arm:
        return 0.0
    n, bit = arm.split("ø")
    return int(n) * math.pi * (float(bit.replace(",", ".")) / 10) ** 2 / 4


def resumir(ls: list[dict], linhas: bool = False) -> None:
    motivo, estribo, governa = Counter(), Counter(), Counter()
    soma_t = soma_e = 0.0
    for x in ls:
        t, e = _area(x["arm_tqs"]), _area(x["arm_est"])
        if t and e:
            soma_t, soma_e = soma_t + t, soma_e + e
        if x["sit_arm"] == "fora":
            d = (e - t) / t if t and e else 0.0
            motivo["Estructo com menos aço" if d < -0.01 else "Estructo com mais aço" if d > 0.01 else
                   "mesma área"] += 1
        if x["sit_estr"] == "fora":
            igual = _bitola(x["arm_tqs"]) == _bitola(x["arm_est"])
            estribo["mesma bitola longitudinal" if igual else "acompanha a bitola longitudinal"] += 1
            if igual:
                governa[(x["estr_tqs"], x["estr_est"], x["governa"].split(" (")[0])] += 1
    print(f"lances {len(ls)}; armadura fora {sum(motivo.values())} {dict(motivo)}; estribo fora "
          f"{sum(estribo.values())} {dict(estribo)}")
    print(f"soma do As adotado: TQS {soma_t:.1f} × Estructo {soma_e:.1f} cm²")
    for k, n in governa.most_common(20):
        print("  estribo, mesma bitola longitudinal:", n, k)
    if linhas:
        for x in ls:
            print(json.dumps(x, ensure_ascii=False))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta", nargs="?")
    ap.add_argument("saida", nargs="?")
    ap.add_argument("--ler", default="")
    ap.add_argument("--linhas", action="store_true")
    ap.add_argument("--processos", type=int, default=2)
    a = ap.parse_args(argv)
    if a.ler:
        with open(a.ler, encoding="utf-8") as f:
            ls = json.load(f)
    else:
        ls = coletar(a.pasta, a.processos)
        with open(a.saida, "w", encoding="utf-8") as f:
            json.dump(ls, f, ensure_ascii=False)
    resumir(ls, a.linhas)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
