"""U.11d3: o aço dos pilares-parede armados por faixa, antes e depois, contra o TQS Pilar.

O «As nec.» da ASFOCS é o da seção inteira (ou o mínimo), e não mostra o que as faixas pedem; quem mostra é o «As Efet»: em cada
bitola, a menor armadura do catálogo do TQS que passa em todas as faixas. Este roteiro lê os dois e dimensiona os mesmos esforços com
o critério `pilares_faixas_do_portico` desligado (antes) e ligado (depois), sem refazer o pórtico. Cada
lance vai sozinho, sem a uniformização entre lances (`uniformizar_lances`), que leva o aço do lance mais exigido aos outros.

    python tools/bench/aco_das_faixas_tqs.py <esforcos.pkl> <pasta PILAR do TQS> [--processos 4] [--csv saida.csv]
        [--pilares P1,P2] [--lances 1,2] [--barra-unica]

`esforcos.pkl`: pickle de (projeto, edificio, esforcos) tirado na entrada de `pilares.dimensionamento.processar_esforcos`. Só leitura
na pasta do TQS. Com `--barra-unica` (U.11d4, D-4635), os esforços das faixas saem da entrada e ficam os da seção inteira, como no
Modelo IV: o «depois» converte N, Mx, My e T nas faixas e pode ser comparado com o do pórtico em faixas. `--pilares` e `--lances` (de baixo para cima) limitam a medida: o lance de um núcleo em L ou U leva minutos. A saída tem dados da obra: fica no material privado, nunca no repositório.
"""
from __future__ import annotations

import argparse
import csv
import pickle
import re
import sys
import time
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

CAMPOS = ("pilar", "lance", "as_antes", "as_depois", "tqs_menor_efetivo", "tqs_na_bitola_antes", "tqs_na_bitola_depois", "tqs_necessario",
          "bitola_antes", "bitola_depois", "erro_antes", "erro_depois")


def ler_asfocs(pasta: Path) -> dict:
    """{(pilar, lance): {φ mm: (As efetivo, As necessário)}} em cm², das ASFOCS.LST da pasta e das subpastas."""
    out: dict = {}
    for f in sorted({*pasta.rglob("ASFOCS.LST"), *pasta.rglob("ASFOCS.lst")}):
        pilar = lance = None
        for ln in f.read_text(encoding="latin-1").splitlines():
            if m := re.match(r"\s*Pilar:\s*(\S+)", ln):
                pilar = m[1]
            elif m := re.match(r"\s*(?:\d+\s+)?(\d+)\s+(?:[\d.]+\s*x\s*[\d.]+|'[^']*')", ln):
                lance = int(m[1])
            elif pilar and lance and (m := re.match(r"\s+(\d+\.\d)\s+(\d+\.\d)\s+(\d+\.\d)\b", ln)):
                out.setdefault((pilar, lance), {})[float(m[1])] = (float(m[2]), float(m[3]))
    return out


def lances_do_tqs(tqs: dict, pilar: str, n: int) -> list[int]:
    """O número no TQS de cada um dos `n` lances do pilar, de baixo para cima: o TQS conta os pisos do edifício, não os do pilar.
    Com a mesma quantidade, na ordem; senão (lance que o TQS não dimensionou), pelo topo."""
    la = sorted(lc for p, lc in tqs if p == pilar)
    return la if len(la) == n else [(la[-1] if la else n) - n + 1 + i for i in range(n)]


def medir(projeto, edificio, esforcos, processos: int, pilares=(), lances=(), barra_unica=False):
    """{(nome do pilar, lance de baixo para cima): [(As cm², φ mm, erro) antes, o mesmo depois]}, os segundos de cada um e
    {nome do pilar: quantos lances}."""
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares.opcoes import opcoes_dos_criterios
    em_faixas = {e.pilar for e in esforcos if any(x.faixa for x in e.laminas or ())}
    es = [e for e in esforcos if e.pilar in em_faixas]
    if barra_unica:
        es = [replace(e, laminas=None) for e in es]
    nomes = {p.id: p.nome for p in edificio.pilares}
    cotas: dict = {}
    for e in es:
        if e.estacao == "base":
            cotas.setdefault(e.pilar, {}).setdefault(e.lance, e.cota)
    ordem = {(p, lc): i + 1 for p, d in cotas.items() for i, lc in enumerate(sorted(d, key=d.get))}
    es = [e for e in es if (not pilares or nomes[e.pilar] in pilares) and (not lances or ordem[e.pilar, e.lance] in lances)]
    out, tempos = {}, []
    for ligado in (False, True):
        def opcoes(pilar, planta, ligado=ligado):
            return replace(opcoes_dos_criterios(getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id, pavimento=planta,
                                                elemento=pilar.id), faixas_do_portico=ligado, uniformizar_lances=False)
        t0 = time.perf_counter()
        r = dm.dimensionar_pilares(edificio, es, opcoes=opcoes, processos=processos)
        tempos.append(time.perf_counter() - t0)
        for (p, lc), x in r.items():
            erro = str(x) if isinstance(x, Exception) else ""
            arr = None if erro else x.escolha.arranjo
            out.setdefault((nomes[p], ordem[p, lc]), []).append((None, None, erro) if arr is None else (arr.area * 1e4, arr.bitola_max_mm, ""))
    return out, tempos, {nomes[p]: len(d) for p, d in cotas.items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("esforcos", type=Path)
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--processos", type=int, default=4)
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--barra-unica", action="store_true")
    ap.add_argument("--pilares", type=lambda t: t.split(","), default=())
    ap.add_argument("--lances", type=lambda t: [int(x) for x in t.split(",")], default=())
    a = ap.parse_args(argv)
    with open(a.esforcos, "rb") as f:
        projeto, edificio, esforcos = pickle.load(f)           # arquivo gerado por quem roda
    tqs = ler_asfocs(a.pasta)
    medidos, tempos, quantos = medir(projeto, edificio, esforcos, a.processos, a.pilares, a.lances, a.barra_unica)
    linhas, numeros = [], {p: lances_do_tqs(tqs, p, n) for p, n in quantos.items()}
    for (p, lc), ((a0, b0, e0), (a1, b1, e1)) in sorted(medidos.items()):
        t = tqs.get((p, numeros[p][lc - 1]), {})
        linhas.append(dict(zip(CAMPOS, (p, lc, a0, a1, min((x[0] for x in t.values()), default=None), t.get(b0, (None,))[0], t.get(b1, (None,))[0],
                                        min((x[1] for x in t.values()), default=None), b0, b1, e0, e1), strict=True)))
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, CAMPOS, delimiter=";")
            w.writeheader()
            w.writerows(linhas)
    for nome, chave, ref in (("antes", "as_antes", "tqs_na_bitola_antes"), ("depois", "as_depois", "tqs_na_bitola_depois")):
        pares = [(x[chave], x[ref]) for x in linhas if x[chave] and x[ref]]
        r = [e / t for e, t in pares]
        print(f"{nome}: {len(pares)} lances na mesma bitola; ±10 %: {sum(abs(q - 1) <= 0.10 for q in r)}; abaixo de 0,9: {sum(q < 0.9 for q in r)}; "
              f"acima de 1,1: {sum(q > 1.1 for q in r)}; Σ Estructo {sum(e for e, _ in pares):.0f} × Σ TQS {sum(t for _, t in pares):.0f} cm²; "
              f"sem armadura: {sum(x[chave] is None for x in linhas)}")
    print(f"tempos: {tempos[0]:.0f} s antes, {tempos[1]:.0f} s depois")
    for x in linhas:
        if x["as_antes"] != x["as_depois"]:
            print(" ".join(f"{k}={v:.1f}" if isinstance(v, float) else f"{k}={v}" for k, v in x.items() if v not in (None, "")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
