"""Faz uma obra passar na extração de fôrmas do TQS: planta a planta, tira as peças que a param (VI.11j, 26/12/2026).

Para a obra real remontada do zero como referência de comparação: o pouco que o TQS não aceita sai da ida, e a lista do que saiu
fica gravada. Monta a obra inteira num EST- descartável, vê em que planta o TQS para, procura o grupo de peças dela que, retirado,
a faz passar, devolve as metades do grupo que cabem de volta e segue para a planta seguinte.

    python conserta_formas.py ida.json ida-consertada.json --prefixo EST-CON-6 [--enchtre ARQUIVO] [--balanco-min CM]

Grava a ida consertada e, ao lado, `<saida>.retirados.json`.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

GRUPOS = (("aberturas", ""), ("cargas", "vigas"), ("cargas", ""), ("escadas", ""), ("cargas", "lajes"), ("rpus", ""),
          ("niveis_auxiliares", ""), ("fundacoes", ""), ("lajes", ""), ("pilares", ""), ("vigas", ""))


def itens(dados: dict, planta: str, grupo: tuple[str, str]) -> list[tuple]:
    """As peças de um grupo da planta: (grupo, dona, posição) nas cargas das vigas e lajes, (grupo, "", nome ou posição) no resto."""
    p = next(x for x in dados["plantas"] if x["nome"] == planta)
    campo, dona = grupo
    if campo == "pilares":
        return [(grupo, "", x["nome"]) for x in dados["pilares"] if x.get("nasce") == planta]
    if dona:
        return [(grupo, x["nome"], i) for x in p.get(dona, ())
                for i in (x[campo] if isinstance(x.get(campo), dict) else range(len(x.get(campo) or ())))]
    return [(grupo, "", i) for i in range(len(p.get(campo) or ()))]


def sem(dados: dict, planta: str, fora: list[tuple]) -> dict:
    """Cópia da ida sem as peças."""
    d = copy.deepcopy(dados)
    p = next(x for x in d["plantas"] if x["nome"] == planta)
    fora = set(fora)
    for (campo, dona), _d, _i in {(g, "", 0) for g, _d, _i in fora}:
        if campo == "pilares":
            nomes = {i for g, _d, i in fora if g[0] == "pilares"}
            d["pilares"] = [x for x in d["pilares"] if x["nome"] not in nomes]
        elif dona:
            for x in p.get(dona, ()):
                if isinstance(x.get(campo), dict):              # as cargas da laje vão por caso
                    x[campo] = {i: c for i, c in x[campo].items() if ((campo, dona), x["nome"], i) not in fora}
                    continue
                x[campo] = [c for i, c in enumerate(x.get(campo) or ()) if ((campo, dona), x["nome"], i) not in fora]
        else:
            p[campo] = [c for i, c in enumerate(p[campo]) if ((campo, dona), "", i) not in fora]
    return d


def culpados(pecas: list, passa_sem) -> list:
    """As peças que não podem voltar: com o grupo inteiro fora a planta passa; devolve as metades que cabem."""
    fora = list(pecas)

    def volta(parte: list) -> None:
        nonlocal fora
        resto = [x for x in fora if x not in parte]
        if passa_sem(resto):
            fora = resto
        elif len(parte) > 1:
            meio = len(parte) // 2
            volta(parte[:meio])
            volta(parte[meio:])

    meio = max(1, len(pecas) // 2)
    volta(list(pecas[:meio]))
    if pecas[meio:]:
        volta(list(pecas[meio:]))
    return fora


def descrever(dados: dict, planta: str, item: tuple) -> dict:
    (campo, dona), nome, i = item
    p = next(x for x in dados["plantas"] if x["nome"] == planta)
    if campo == "pilares":
        peca = next(x for x in dados["pilares"] if x["nome"] == i)
    else:
        peca = (next(x for x in p[dona] if x["nome"] == nome) if dona else p)[campo][i]
    return {"planta": planta, "grupo": f"{campo} das {dona}" if dona else campo, "dona": nome, "peca": peca}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ida", type=Path)
    ap.add_argument("saida", type=Path)
    ap.add_argument("--prefixo", required=True)
    ap.add_argument("--enchtre", type=Path)
    ap.add_argument("--balanco-min", type=float, metavar="CM", help="o mesmo do montar_no_tqs.py (D-1522)")
    a = ap.parse_args(argv)
    if not a.prefixo.startswith("EST-"):
        ap.error("o prefixo tem de começar com EST-")
    saida = a.saida.resolve()
    dados = json.loads(a.ida.read_text(encoding="utf-8"))
    from sonda_formas import Sonda
    s = Sonda(a.prefixo, "", a.enchtre.resolve() if a.enchtre else None, a.balanco_min, minimos=True)
    if (Path(s.m.Montador(s.B, s.M, log=lambda *x: None).raiz()) / f"{a.prefixo}-1").exists():
        ap.error(f"já existe {a.prefixo}-1: use outro prefixo")
    s.m.sem_numero_de_fundacao(dados)
    ordem = [p["nome"] for p in dados["plantas"]]
    retirados: list[dict] = []

    def altura(d: dict) -> int:
        """Posição da planta em que o TQS para (−1: passa inteira). O TQS vai de cima para baixo."""
        onde = s.onde_para(d)
        nome = re.split(r"\s*\(prj", onde)[0].strip()
        return ordem.index(nome) if nome in ordem else (-1 if not onde else len(ordem))

    saida.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    while True:
        k = altura(dados)
        if k < 0:
            print("PASSOU INTEIRA", flush=True)
            return 0
        if k == len(ordem):
            print("parou fora de uma planta", flush=True)
            return 2
        planta = ordem[k]
        print(f"== para em {planta}", flush=True)
        for grupo in GRUPOS:
            pecas = itens(dados, planta, grupo)
            if not pecas:
                continue

            def passa_sem(fora, planta=planta, k=k):
                try:
                    return altura(sem(dados, planta, fora)) < k
                except Exception as e:  # a variante que nem monta não serve
                    print(f"    não montou: {e!r}"[:200], flush=True)
                    return False
            ok = passa_sem(pecas)
            print(f"  sem {' das '.join(x for x in grupo if x)} ({len(pecas)}): {'passa' if ok else 'para'}", flush=True)
            if ok:
                ruins = culpados(pecas, passa_sem)
                for x in ruins:
                    retirados.append(descrever(dados, planta, x))
                    print("  RETIRADO", json.dumps(retirados[-1], ensure_ascii=False)[:300], flush=True)
                dados = sem(dados, planta, ruins)
                saida.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
                saida.with_suffix(".retirados.json").write_text(json.dumps(retirados, ensure_ascii=False, indent=1), encoding="utf-8")
                break
        else:
            print(f"  nenhum grupo sozinho resolve em {planta}", flush=True)
            return 3


if __name__ == "__main__":
    raise SystemExit(main())
