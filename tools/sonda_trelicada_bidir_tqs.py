"""CT.3 (D-2541): sonda no TQS do bloco de EPS bidirecional da treliçada (coluna 5 = 4,5 no ENCHTRE.DAT).

Pacote de ida (`montar_no_tqs.py`) do modelo pequeno de lajes (`tools/obra_padrao_lajes_tqs.py --uni`: Fundação, Piso 1 e
Cobertura) com as seis lajes do Piso 1 trocadas por treliçadas h 12 + 4 com vigotas em x a cada 49 cm e a MESMA seção
(bloco 36/40, alma de 9 cm); de uma laje para outra só muda o enchimento e a forma de lançar os blocos:

- L1: «EPS Unidirecional» H12/40/120, peças de 120 cm encostadas (referência; coluna 5 = 0);
- L2: «EPS Bidirecional» H12/40/49, direção y zerada, peças de 49 cm encostadas;
- L3: idem, peças de 40 cm a cada 49 (vão de 9 cm entre elas);
- L4: como a L2, com a direção y preenchida (nervura 9, vazio 40);
- L5: como a L3, com a direção y preenchida;
- L6: como a L2, com «nervura transversal a cada 1 bloco, largura 9» na linha TRELICADA.

Se a coluna 5 entra no cálculo do TQS, a L2 tem de sair diferente da L1. As medidas são dados de entrada da sonda, não um
projeto. Uso: python -m tools.sonda_trelicada_bidir_tqs ida.json [--so L1 L2 …] (as outras lajes repetem a L1).
"""
from __future__ import annotations

import json
import sys

from estructo.tqs import ida
from tools import obra_padrao_lajes_tqs as lajes

NOME = "OP TRE BIDIR"                         # no TQS: EST-OP-TRE-BIDIR
UNI, BIDIR = ("EPS Unidirecional", "H12/40/120"), ("EPS Bidirecional", "H12/40/49")
CAPA, ALTURA, LARGURA, NERVURA, PASSO = 4.0, 12.0, 40.0, 9.0, 49.0           # cm
PESO = 0.018                                  # tf/m³, o do catálogo
SEM_Y, COM_Y = (0.0, 0.0, 0.0), (NERVURA, LARGURA, 0.0)
LINHA, LINHA_9 = (1, 0.0, 3.0, 13.0, 3.0, 0), (1, 9.0, 3.0, 13.0, 3.0, 0)
# laje: (enchimento, medida da peça ao longo da vigota, passo das peças, direção y, linha TRELICADA)
VARIANTES = {"L1": (UNI, 120.0, 120.0, SEM_Y, LINHA), "L2": (BIDIR, 49.0, 49.0, SEM_Y, LINHA),
             "L3": (BIDIR, 40.0, 49.0, SEM_Y, LINHA), "L4": (BIDIR, 49.0, 49.0, COM_Y, LINHA),
             "L5": (BIDIR, 40.0, 49.0, COM_Y, LINHA), "L6": (BIDIR, 49.0, 49.0, SEM_Y, LINHA_9)}
FACE = 7.5                                    # meia largura das vigas
FOLGA_PILAR = 30.0                            # as peças que cairiam nos pilares ficam de fora (iguais nas seis lajes)


def _pecas(caixa, peca: float, passo: float) -> list[dict]:
    """Peças inteiras centradas no vão livre da laje, fora dos cantos com pilar."""
    x0, y0, x1, y1 = caixa[0] + FACE, caixa[1] + FACE, caixa[2] - FACE, caixa[3] - FACE
    ny = int((y1 - y0 - 2 * FOLGA_PILAR + NERVURA) // PASSO)
    nx = int((x1 - x0 + passo - peca) // passo)
    y = (y0 + y1) / 2 - (ny - 1) * PASSO / 2
    x = (x0 + x1) / 2 - (nx - 1) * passo / 2
    return [{"centro": [round(x + i * passo, 4), round(y + j * PASSO, 4)], "dx": peca, "dy": LARGURA}
            for j in range(ny) for i in range(nx)]


def pacote(so: list[str] | None = None) -> dict:
    proj = lajes.projeto_lajes(uni=True)
    proj.edificios[0].nome = NOME
    d = ida.pacote(proj.edificios[0], proj)
    for laje in next(p for p in d["plantas"] if p["nome"] == "Piso 1")["lajes"]:
        cat, peca, passo, y, linha = VARIANTES[laje["nome"] if not so or laje["nome"] in so else "L1"]
        xs, ys = [q[0] for q in laje["contorno"]], [q[1] for q in laje["contorno"]]
        laje["tipo"], laje["espessura"] = "Treliçada", CAPA + ALTURA
        laje["nervura"] = {"trelicada": True, "capa": CAPA, "altura": ALTURA, "angulo": 0.0, "enchimento": PESO,
                           "intereixo": PASSO, "catalogo_tqs": list(cat), "x": [NERVURA, LARGURA, 0.0], "y": list(y),
                           "forma": cat[1], "capiteis": [], "linha_trelicada": list(linha),
                           "vazios": _pecas((min(xs), min(ys), max(xs), max(ys)), peca, passo)}
    return d


def main(argv: list[str]) -> int:
    so = argv[argv.index("--so") + 1:] if "--so" in argv else None
    d = pacote(so)
    with open(argv[1], "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print(f"Gravado: {argv[1]}; avisos: {d['avisos']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
