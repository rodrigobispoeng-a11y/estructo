"""Mesa colaborante de cada vão (bw + abas) do Estructo contra a «bf,s» do RELDTFPS do TQS (VI.11d2s6, 23/12/2026).

Uso: python tools/bench/mesas_vao_reldtfps.py <vigas.pkl do diag_vigas_obra> <pasta TQS> [--todas]
Sem `--todas`, só os vãos com diferença acima de 1 cm. Só lê a pasta do TQS.
"""
from __future__ import annotations

import os
import pickle
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def mesas_do_tqs(texto: str) -> dict[str, list[tuple[float, float]]]:
    """{viga: [(L, bf,s) de cada vão, em cm]}; fora as linhas fictícias das pontas (L = 0)."""
    saida = {}
    for bloco in re.split(r"\n\s+VIGA =", texto)[1:]:
        nome = re.match(r"\s*\d+ - (\S+)", bloco)[1]
        tabela = bloco.split("Geometria dos v", 1)[-1].split("Geometria dos Apoios")[0]
        linhas = re.findall(r"^\s+\d+\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s+([\d.]+)", tabela, re.M)
        saida[nome] = [(float(L), float(bf)) for L, bf in linhas if float(L) > 0.0]
    return saida


def main(argv: list[str]) -> int:
    with open(argv[0], "rb") as fh:
        vigas = pickle.load(fh)
    n = fora = 0
    for arq in sorted(Path(argv[1]).glob("*/VIGAS/RELDTFPS.LST")):
        planta = arq.parent.parent.name
        for nome, vaos in mesas_do_tqs(arq.read_text(encoding="cp850")).items():
            vp = vigas.get(planta.strip().upper(), {}).get(nome)
            if vp is None or vp.dimensionamento is None:
                continue
            ent = vp.dimensionamento.entrada
            for v, (L, bf) in zip([v for v in ent.vaos if not v.balanco], vaos):
                mesa = ent.mesa_vao(v) if ent.mesas else None
                nosso = (ent.secao_vao(v)[0] + (mesa[0] if mesa else 0.0)) * 100.0
                n += 1
                difere = bf > 0.0 and abs(nosso - bf) > 1.0
                fora += difere
                if difere or "--todas" in argv:
                    print(f"{planta:12} {nome:4} vão {v.indice}  L {L:6.1f}  TQS {bf:6.1f}  Estructo {nosso:6.1f}")
    print(f"{n} vãos, {fora} com diferença acima de 1 cm")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
