"""Rigidez efetiva das barras do pórtico do TQS, caso a caso, tirada dos deslocamentos e esforços (FORnnnn.POR e .RSX).

VI.11f4i (25/12/2026, D-2996). Os multiplicadores do TQS (MULAXI, MULETR, pilar de compatibilização) entram no solver e não
aparecem na seção do .POR; aqui saem medidos:
- pilar (barra vertical): N·L/Δz ÷ E·b·h da seção;
- viga: ∫M dx ÷ Δθ ÷ E·I da seção, com as cargas da barra no .POR. Entre parênteses, a diferença de |M| no fim da barra (tf·m):
  perto de 0 a conta fecha; longe disso (momento aplicado, viga inclinada), o número não vale.

Uso: python tools/bench/rigidez_portico_tqs.py <pasta do edifício no TQS> <barra ou nome da viga/pilar do PORFOR.LST> ...
A saída tem dados da obra: só no material privado, nunca no repositório.
"""
from __future__ import annotations

import math
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

PONTOS = 400


def _ler_por(texto: str):
    """(E por material, seções, linhas das barras, {(barra, caso): cargas}) do .POR; as combinações ficam de fora."""
    materiais, secoes, barras, cargas, modo, caso = {}, {}, {}, {}, None, None
    for linha in texto.splitlines():
        if linha.startswith("COMBIN"):
            break
        f = linha.split()
        if re.match("[A-Z]{3,}", linha):
            modo = f[0]
            caso = int(f[1]) if modo == "CASO" else caso
        elif modo == "MATERIAIS" and len(f) > 3:
            materiais[f[0]] = float(f[3])
        elif modo == "SECOES" and len(f) > 8:
            secoes[f[0]] = f
        elif modo == "BARRAS" and len(f) > 6 and f[0].isdigit():
            barras[int(f[0])] = linha
        elif modo == "CARREG" and len(f) > 3 and f[0].isdigit():
            cargas.setdefault((int(f[0]), caso), []).append((f[1], [float(x) for x in f[2:]]))
    return materiais, secoes, barras, cargas


def _momento(x: float, mi: float, v: float, cargas, comprimento: float) -> float:
    m = -mi + v * x
    for tipo, c in cargas:
        if tipo == "FUZLL":
            a, b = (c[2], comprimento - c[3]) if len(c) > 3 else (0.0, comprimento)
            if x > a:
                m += c[0] * (min(x, b) - a) * (x - (a + min(x, b)) / 2)
        elif tipo == "FCZLL" and x > c[2]:
            m += c[0] * (x - c[2])
    return m


def fator_viga(p0, p1, offsets, ei, ci, cj, esforcos, cargas) -> tuple[float | None, float]:
    """(EI medido ÷ `ei`, |ΔM| no fim) da barra de viga entre as faces (`offsets` = 6 valores x, y, z do início e do fim)."""
    dx, dy = p1[0] + offsets[3] - p0[0] - offsets[0], p1[1] + offsets[4] - p0[1] - offsets[1]
    comprimento = math.hypot(dx, dy)
    ux, uy = dx / comprimento, dy / comprimento
    mi, vi, mj = esforcos[4], esforcos[2], esforcos[10]
    sentido = min((1.0, -1.0), key=lambda s: abs(abs(_momento(comprimento, mi, s * vi, [(t, [s * c[0], *c[1:]]) for t, c in cargas],
                                                                 comprimento)) - abs(mj)))
    cs = [(t, [sentido * c[0], *c[1:]]) for t, c in cargas]
    area = sum(_momento((k + 0.5) * comprimento / PONTOS, mi, sentido * vi, cs, comprimento) for k in range(PONTOS)) \
        * comprimento / PONTOS
    giro = (-cj[3] * uy + cj[4] * ux) - (-ci[3] * uy + ci[4] * ux)
    resto = abs(abs(_momento(comprimento, mi, sentido * vi, cs, comprimento)) - abs(mj))
    return (area / giro / ei if giro and ei else None), resto


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2:
        print(__doc__)
        return 2
    from estructo.tqs import portico_rsx as pr
    f_por, f_rsx, _bar = pr.arquivos(argv[0])
    dados, texto = f_rsx.read_bytes(), f_por.read_bytes()
    por = pr.ler_por(texto)
    materiais, secoes, linhas, cargas = _ler_por(texto.decode("cp850", "replace"))
    casos = pr.ler_rsx(f_rsx, len(por.barras))
    cab = struct.unpack_from("<15i", dados, 0)
    bloco, indice = sum(cab[11:14]), {n: i for i, n in enumerate(por.nos)}

    def deslocamento(caso, no):
        return struct.unpack_from("<6d", dados, 60 + (caso - 1) * bloco + indice[no] * cab[7])

    lista = (f_por.parent / "PORFOR.LST").read_bytes().decode("latin1") if (f_por.parent / "PORFOR.LST").exists() else ""
    for pedido in argv[1:]:
        if pedido.isdigit():
            barras = [int(pedido)]
        else:
            nome = re.escape(pedido)
            achados = re.findall(rf"^{nome} +(\d[\d ]*)$|^{nome} +Piso.*\n +Barra: *([\d ]+)$", lista.replace("\r", ""), re.M)
            barras = [int(b) for grupo in achados for b in " ".join(grupo).split()]
        for b in barras:
            i, j = por.barras[b]
            p0, p1, campos = por.nos[i], por.nos[j], linhas[b].split()
            s, e = secoes[campos[4]], materiais[campos[3]]
            saida = []
            for caso in sorted({c for _b, c in cargas}):
                ci, cj, es = deslocamento(caso, i), deslocamento(caso, j), casos[caso - 1][b - 1]
                if math.dist(p0[:2], p1[:2]) < 1e-6:
                    dz = (cj[2] - ci[2]) * (1 if p1[2] > p0[2] else -1)
                    fator, resto = (-es[0] * abs(p1[2] - p0[2]) / dz / (e * float(s[5]) * float(s[6])) if dz else None), 0.0
                else:
                    off = [float(x) for x in re.findall(r"-?\d*\.\d+", linhas[b][82:])[:6]]
                    fator, resto = fator_viga(p0, p1, off + [0.0] * (6 - len(off)), e * float(s[2]), ci, cj, es, cargas.get((b, caso), []))
                saida.append(f"{caso}: " + ("-" if fator is None else f"{abs(fator):.2f}") + f" ({resto:.2f})")
            print(f"{pedido} barra {b} seção {campos[4]}  " + "  ".join(saida))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
