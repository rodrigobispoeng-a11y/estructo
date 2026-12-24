"""Armadura de baixo do TQS nos apoios internos com momento positivo (D-2704, 24/12/2026).

Lê o `VIGAS.REP` das plantas (só leitura; formato em docs/inventario/TQS-VIGAS-REP-FAIXESTR.md) e, para cada apoio entre dois
vãos com M+ na envoltória, lista: M+ nas duas pontas (tf·m), n e φ do positivo de cada vão, a área deles e, junto de cada
face, a As existente que o TQS conta (já com a ancoragem) e a necessária (`DIAG_ANCPOS`: Y e YAS, cm²).

Uso: python tools/bench/positivo_no_apoio_tqs.py <pasta do edifício do TQS> [outra pasta ...]
"""
from __future__ import annotations

import gzip
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

M_MINIMO = 0.05                               # tf·m: abaixo disso não conta como momento positivo


def _nome(tag: str) -> str:
    return tag.split("}")[-1]


def _no(data) -> dict:
    """Um `<data>` do repositório vira dict: escalar em texto, `TreeNode` em outro dict."""
    saida = {}
    for par in data:
        if _nome(par.tag) != "KeyValueOfstringanyType":
            continue
        chave = valor = None
        for c in par:
            if _nome(c.tag) == "Key":
                chave = c.text
            else:
                filho = next((x for x in c if _nome(x.tag) == "data"), None)
                valor = _no(filho) if filho is not None else c.text
        saida[chave] = valor
    return saida


def ler(caminho: Path) -> dict:
    raiz = ET.fromstring(gzip.open(caminho).read())
    data = raiz[0]
    while not any(_nome(x.tag) == "KeyValueOfstringanyType" for x in data):
        data = data[0]
    return _no(data)


def lista(no: dict, nome: str) -> list[dict]:
    """`NOME[1]`, `NOME[2]`… na ordem do índice."""
    itens = [(int(m[1]), v) for k, v in no.items() if (m := re.fullmatch(re.escape(nome) + r"\[(\d+)\]", k or ""))]
    return [v for _i, v in sorted(itens, key=lambda t: t[0])]


def _f(no: dict, chave: str) -> float:
    return float(no.get(chave) or 0.0)


def apoios_com_positivo(rep: dict):
    for viga in lista(rep, "BEAM"):
        vaos = lista(viga, "SPAN")
        for k, (a, b) in enumerate(zip(vaos, vaos[1:]), start=1):
            sa, sb, da, db = lista(a, "SECTION"), lista(b, "SECTION"), lista(a, "DIAG_ANCPOS"), lista(b, "DIAG_ANCPOS")
            if not (sa and sb and da and db):
                continue
            m = [_f(sa[-1], "MOMENT_MAX") / 1000, _f(sb[0], "MOMENT_MAX") / 1000]
            if max(m) <= M_MINIMO:
                continue
            barras = [(int(_f(v, "N_AS_MIDDLE")), 1000 * _f(v, "FI_AS_MIDDLE")) for v in (a, b)]
            yield viga.get("NAME"), k, m, barras, [(_f(d, "Y"), _f(d, "YAS")) for d in (da[-1], db[0])]


def main(argv: list[str]) -> int:
    total = inteiros = 0
    for pasta in argv[1:]:
        for rep in sorted(Path(pasta).glob("*/VIGAS/VIGAS.REP")):
            for nome, k, m, barras, faces in apoios_com_positivo(ler(rep)):
                texto = []
                for mi, (n, phi), (tem, pede) in zip(m, barras, faces):
                    area = n * 3.14159265 * phi * phi / 400
                    if mi > M_MINIMO:
                        total += 1
                        inteiros += tem >= 0.99 * area
                    texto.append(f"M+ {mi:6.1f}  {n} ø{phi:g} = {area:5.2f} cm², na face {tem:5.2f} (pede {pede:5.2f})")
                print(f"{rep.parent.parent.name:12s} {nome:6s} vãos {k}/{k + 1}: " + " | ".join(texto))
    print(f"lados com M+ na face: {total}; com a As inteira do vão na face: {inteiros}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
