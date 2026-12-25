"""D-3022: barras de punção desenhadas pelo TQS (ARC####.DWG) por pilar do EST-OP-LAJES-PUN: posição em relação ao centro, direção e passo.

Uso: python -m tools.bench.puncao_arranjo_tqs <ARC####.DWG> [pilar ...]"""
from __future__ import annotations

import math
import struct
import sys

CIRCULO, NIVEL_BARRAS = 3, 220


def barras(caminho: str) -> list[tuple[float, float]]:
    """Centros (cm) das barras de punção, na ordem do desenho (cada alinhamento, de fora para dentro)."""
    from estructo.tqs import dwg_r10 as r10
    d = r10.conteudo(caminho)
    niveis = {k: v[0] for k, v in r10.tabela_niveis(d).items()}
    return [struct.unpack_from("<2d", e.registro, 8) for e in r10.entidades_r10(d)
            if e.tipo == CIRCULO and niveis.get(e.nivel, e.nivel) == NIVEL_BARRAS]


def main(argv: list[str]) -> int:
    from tools.obra_padrao_puncao_tqs import PILARES
    centros = {f"P{k}": (x * 100.0, y * 100.0) for k, (x, y, _b, _h) in enumerate(PILARES, start=1)}
    por: dict = {}
    for c in barras(argv[1]):
        nome = min(centros, key=lambda n: math.dist(c, centros[n]))
        por.setdefault(nome, []).append((c[0] - centros[nome][0], c[1] - centros[nome][1]))
    for nome, pts in por.items():
        if argv[2:] and nome not in argv[2:]:
            continue
        print(nome, len(pts), "barras")
        for k in range(0, len(pts) - 2, 3):                     # o TQS desenha três linhas por alinhamento
            a, _m, b = pts[k:k + 3]
            print("   ", " ".join(f"({x:.1f}; {y:.1f})" for x, y in pts[k:k + 3]),
                  f"direção {math.degrees(math.atan2(a[1] - b[1], a[0] - b[0])):.0f}°, passo {math.dist(a, b) / 2.0:.2f} cm")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
