"""Uma obra real contra a mesma obra remontada limpa no TQS: de onde vem cada diferença do placar (VI.11f4, 24/12/2026).

Entradas: os CSV do `linhas_validar_obra.py` de até três edifícios do TQS com o mesmo modelo:
- original: a obra como o escritório a deixou (edições, critérios da obra e versão do TQS da época);
- criterios: remontada pela ponte e processada do zero com os critérios da obra;
- fabrica: idem com os critérios de fábrica do TQS.
Cada linha do placar do original é procurada nos outros pelo elemento, vão, grupo, grandeza e ordem. Mostra o placar do Estructo em cada
um, o TQS contra o próprio TQS e a origem das linhas fora da meta no original:
- «só no original»: o Estructo fica na meta no edifício limpo com os critérios da obra;
- «Estructo»: fica fora também nele.
Uso: python tools/bench/comparar_placares_limpo.py original.csv criterios.csv [fabrica.csv] [--fora saida.csv]
         [--nomes PAR1=V901,P309=P317]
`--nomes`: o que mudou de nome na remontagem (original=limpo), como as vigas-cortina e os apoios fictícios.
Os CSV têm dados da obra: só no material privado.
"""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter, defaultdict

METAS = {"Reações": 0.05, "Esforços": 0.05, "Aço necessário": 0.10}
PISO = 0.05          # D-1881: o valor pequeno se compara com 5 % do maior da grandeza na obra


def ler(caminho: str, nomes: dict[str, str] | None = None) -> dict[tuple, dict]:
    nomes = nomes or {}
    vistos: Counter = Counter()
    saida = {}
    with open(caminho, encoding="utf-8", newline="") as fh:
        for linha in csv.DictReader(fh, delimiter=";"):
            base = tuple(re.sub(r"\w+", lambda m: nomes.get(m[0], m[0]), linha[c].strip())
                         for c in ("area", "elemento", "vao", "grupo", "grandeza"))
            saida[(*base, vistos[base])] = linha
            vistos[base] += 1
    return saida


def no_placar(linha: dict) -> bool:
    return linha["placar"] in METAS and linha["dif_relativa"] != ""


def na_meta(linha: dict) -> bool:
    return float(linha["dif_relativa"]) <= METAS[linha["placar"]]


def tqs_contra_tqs(a: dict, b: dict) -> dict[tuple, float]:
    """Diferença relativa do TQS de `b` contra o TQS de `a`, pela regra do placar."""
    maiores: dict[tuple, float] = defaultdict(float)
    for k, li in a.items():
        if no_placar(li):
            maiores[(k[0], k[3], k[4])] = max(maiores[(k[0], k[3], k[4])], abs(float(li["tqs"])))
    saida = {}
    for k, li in a.items():
        if no_placar(li) and k in b and b[k]["tqs"] != "":
            t, u = float(li["tqs"]), float(b[k]["tqs"])
            escala = max(abs(t), PISO * maiores[(k[0], k[3], k[4])])
            saida[k] = abs(u - t) / escala if escala else 0.0
    return saida


def _pct(n: int, total: int) -> str:
    return f"{n} de {total} ({100 * n / total:.0f} %)" if total else "0 de 0"


def resumo(edificios: dict[str, dict[tuple, dict]]) -> list[str]:
    linhas = ["## Estructo × TQS, dentro da meta", "", "| Edifício | " + " | ".join(METAS) + " |",
              "|---|" + "---:|" * len(METAS)]
    for nome, ed in edificios.items():
        celulas = []
        for g in METAS:
            ls = [li for li in ed.values() if no_placar(li) and li["placar"] == g]
            celulas.append(_pct(sum(map(na_meta, ls)), len(ls)))
        linhas.append(f"| {nome} | " + " | ".join(celulas) + " |")
    nomes = list(edificios)
    linhas += ["", "## TQS × TQS, dentro da mesma meta", "", "| Par | " + " | ".join(METAS) + " |",
               "|---|" + "---:|" * len(METAS)]
    for a, b in zip(nomes, nomes[1:]):
        dif = tqs_contra_tqs(edificios[a], edificios[b])
        celulas = []
        for g in METAS:
            ds = [d for k, d in dif.items() if edificios[a][k]["placar"] == g]
            celulas.append(_pct(sum(d <= METAS[g] for d in ds), len(ds)))
        linhas.append(f"| {a} × {b} | " + " | ".join(celulas) + " |")
    return linhas


def origem(original: dict, limpo: dict) -> list[tuple[tuple, str]]:
    """(chave, origem) das linhas do original fora da meta."""
    tqs = tqs_contra_tqs(original, limpo)
    saida = []
    for k, li in original.items():
        if not no_placar(li) or na_meta(li):
            continue
        outro = limpo.get(k)
        if outro is None or not no_placar(outro):
            causa = "sem par no limpo"
        elif na_meta(outro):
            causa = "só no original" if tqs.get(k, 0.0) > METAS[li["placar"]] else "só no original, TQS igual"
        else:
            causa = "Estructo" if tqs.get(k, 0.0) <= METAS[li["placar"]] else "Estructo, e o TQS também mudou"
        saida.append((k, causa))
    return saida


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    fora = argv.pop(argv.index("--fora") + 1) if "--fora" in argv else None
    pares = argv.pop(argv.index("--nomes") + 1) if "--nomes" in argv else ""
    nomes = dict(reversed(p.split("=")) for p in pares.split(",") if p)
    argv = [a for a in argv if a not in ("--fora", "--nomes")]
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    edificios = dict(zip(("original", "limpo, critérios da obra", "limpo, critérios de fábrica"),
                         [ler(a, nomes if i else None) for i, a in enumerate(argv)]))
    print("\n".join(resumo(edificios)))
    original, limpo = list(edificios.values())[:2]
    causas = origem(original, limpo)
    tipos = sorted({c for _, c in causas})
    print("\n## Origem das linhas do original fora da meta\n\n| Grandeza | " + " | ".join(tipos) + " |")
    print("|---|" + "---:|" * len(tipos))
    for g in METAS:
        n = Counter(c for k, c in causas if original[k]["placar"] == g)
        print(f"| {g} | " + " | ".join(str(n[t]) for t in tipos) + " |")
    if fora:
        with open(fora, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["placar", "area", "elemento", "vao", "grandeza", "tqs_original", "estructo_original", "tqs_limpo",
                        "estructo_limpo", "dif_original", "dif_limpo", "origem"])
            for k, causa in causas:
                li, ou = original[k], limpo.get(k, {})
                w.writerow([li["placar"], k[0], k[1], k[2], k[4], li["tqs"], li["estructo"], ou.get("tqs", ""),
                            ou.get("estructo", ""), li["dif_relativa"], ou.get("dif_relativa", ""), causa])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
