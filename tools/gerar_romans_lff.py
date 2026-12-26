"""Gera estructo/desenho/fontes/romans.lff (formato LibreCAD, lido pelo ezdxf) da Roman Simplex de Hershey
(rowmans.jhf), a mesma origem do romans.shx. Pedido do Eng. Rodrigo de 16/11/2026: todos os textos em Romans, na tela,
no DXF e no PDF. Unidades do LFF: altura das maiúsculas 9.

Uso: python tools/gerar_romans_lff.py
"""
from __future__ import annotations

import math
import unicodedata
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1] / "estructo" / "desenho" / "fontes"
CAP_H, BASE_H = -12.0, 9.0                 # linhas do rowmans (y para baixo)
K = 9.0 / (BASE_H - CAP_H)                 # 21 unidades Hershey → 9
X_LFF = 6.0                                # altura das minúsculas no LFF (14 unidades Hershey)


def ler_jhf(texto: str) -> dict[int, tuple[list[list[tuple[float, float]]], float]]:
    """Código ASCII → (polilinhas em y para cima, com o x a partir do lado esquerdo do glifo; avanço)."""
    linhas = [l for l in texto.splitlines() if l and not l.startswith("#")]
    glifos = {}
    for codigo, linha in zip(range(32, 127), linhas):
        corpo = linha[8:]
        esq, dir_ = ord(corpo[0]) - ord("R"), ord(corpo[1]) - ord("R")
        polis, atual = [], []
        for i in range(2, len(corpo) - 1, 2):
            par = corpo[i:i + 2]
            if par == " R":
                if atual:
                    polis.append(atual)
                atual = []
                continue
            x, y = ord(par[0]) - ord("R"), ord(par[1]) - ord("R")
            atual.append(((x - esq) * K, (BASE_H - y) * K))
        if atual:
            polis.append(atual)
        glifos[codigo] = (polis, (dir_ - esq) * K)
    return glifos


def _caixa(polis):
    xs = [p[0] for pl in polis for p in pl] or [0.0]
    ys = [p[1] for pl in polis for p in pl] or [0.0]
    return min(xs), min(ys), max(xs), max(ys)


def _circulo(cx, cy, r, n=12):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]


def _marca(nome, cx, yb):
    if nome == "acute":
        return [[(cx - 0.6, yb), (cx + 0.9, yb + 1.4)]]
    if nome == "grave":
        return [[(cx + 0.6, yb), (cx - 0.9, yb + 1.4)]]
    if nome == "circumflex":
        return [[(cx - 1.1, yb), (cx, yb + 1.3), (cx + 1.1, yb)]]
    if nome == "tilde":
        return [[(cx - 1.4, yb + 0.2), (cx - 0.7, yb + 0.9), (cx + 0.7, yb + 0.2), (cx + 1.4, yb + 0.9)]]
    if nome == "diaeresis":
        return [[(cx - 0.9, yb), (cx - 0.9, yb + 0.4)], [(cx + 0.9, yb), (cx + 0.9, yb + 0.4)]]
    if nome == "ring":
        return [_circulo(cx, yb + 0.7, 0.7)]
    if nome == "cedilla":
        return [[(cx, 0.0), (cx - 0.2, -0.9), (cx + 0.6, -1.3), (cx + 0.3, -2.1), (cx - 0.7, -2.1)]]
    raise KeyError(nome)


MARCAS = {"́": "acute", "̀": "grave", "̂": "circumflex", "̃": "tilde", "̈": "diaeresis",
          "̊": "ring", "̧": "cedilla"}


def compor(glifos) -> dict[int, tuple[list, float]]:
    saida = dict(glifos)
    for codigo in range(0xA0, 0x180):
        c = chr(codigo)
        nfd = unicodedata.normalize("NFD", c)
        if len(nfd) < 2 or ord(nfd[0]) not in glifos or any(m not in MARCAS for m in nfd[1:]):
            continue
        base, avanco = glifos[ord(nfd[0])]
        maiuscula = nfd[0].isupper()
        if nfd[0] in "ij":               # sem o pingo sob o acento
            base = [pl for pl in base if min(p[1] for p in pl) < X_LFF + 0.3]
        x0, _y0, x1, _y1 = _caixa(base)
        cx = (x0 + x1) / 2
        polis = [list(pl) for pl in base]
        for m in nfd[1:]:
            yb = (9.0 + 1.0) if maiuscula else (X_LFF + 1.0)
            polis += _marca(MARCAS[m], cx, yb)
        saida[codigo] = (polis, avanco)
    o, ob = glifos[ord("O")], glifos[ord("o")]
    for codigo, (polis, avanco), topo in ((0xD8, o, 9.0), (0xF8, ob, X_LFF)):
        x0, _y0, x1, _y1 = _caixa(polis)
        saida[codigo] = ([*polis, [(x0 - 0.3, -0.5), (x1 + 0.3, topo + 0.5)]], avanco)
    largura = glifos[ord("o")][1]
    meio = largura / 2
    saida[0xB0] = ([_circulo(meio, 7.9, 1.1)], largura)                       # °
    saida[0xBA] = ([_circulo(meio, 7.9, 1.1), [(meio - 1.2, 5.9), (meio + 1.2, 5.9)]], largura)   # º
    saida[0xAA] = ([_circulo(meio, 7.9, 1.1), [(meio + 1.1, 9.0), (meio + 1.1, 6.8)],
                    [(meio - 1.2, 5.9), (meio + 1.2, 5.9)]], largura)          # ª
    saida[0xD7] = ([[(meio - 2.0, 2.5), (meio + 2.0, 6.5)], [(meio - 2.0, 6.5), (meio + 2.0, 2.5)]], largura)  # ×
    mais = glifos[ord("+")]
    x0, _y0, x1, _y1 = _caixa(mais[0])
    saida[0xB1] = ([*mais[0], [(x0, 0.5), (x1, 0.5)]], mais[1])                 # ±
    for codigo, digito in ((0xB2, "2"), (0xB3, "3")):                          # ² ³: o algarismo a 55 %, alto
        polis, avanco = glifos[ord(digito)]
        saida[codigo] = ([[(x * 0.55, 4.5 + y * 0.55) for x, y in pl] for pl in polis], avanco * 0.55)
    return saida


def para_lff(glifos) -> str:
    """O avanço do ezdxf é o x máximo do glifo + LetterSpacing; o glifo já começa no lado esquerdo do Hershey, e o
    LetterSpacing 1,5 faz as vezes do lado direito (cerca de 3,5 unidades Hershey)."""
    espaco = glifos[32][1]
    linhas = ["# Format:            LibreCAD Font 1", "# Name:              Romans Estructo",
              "# Encoding:          UTF-8", "# LetterSpacing:     1.5", f"# WordSpacing:       {espaco:.4f}",
              "# Author:            A. V. Hershey (Roman Simplex); composição do Estructo",
              "# License:           Hershey Fonts (uso livre com o aviso) e MIT; ver LEIAME-HERSHEY.txt", ""]
    for codigo in sorted(glifos):
        if codigo == 32:
            continue
        polis, avanco = glifos[codigo]
        linhas.append(f"[{codigo:04X}] {chr(codigo)}")
        for pl in polis:
            linhas.append(";".join(f"{x:.4f},{y:.4f}" for x, y in pl))
        linhas.append("")
    return "\n".join(linhas)


def main() -> None:
    glifos = compor(ler_jhf((PASTA / "rowmans.jhf").read_text(encoding="ascii")))
    (PASTA / "romans.lff").write_text(para_lff(glifos), encoding="utf-8")
    print(len(glifos), "glifos")


if __name__ == "__main__":
    main()
