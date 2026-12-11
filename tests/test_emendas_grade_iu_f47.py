"""IU.F47 (11/12/2026): `marcar_emendas` acha os lados do vizinho pela grade de células e só olha os furos cuja caixa
tem o ponto. As marcas têm de ser as da varredura completa de antes (`_emendas_antes`, a conta original escrita no
teste do IU.F27), numa laje de muitas cubetas com lado inclinado longo (lista «sempre» da grade) e furos encostados."""
from __future__ import annotations

from estructo.geometria import encontros
from estructo.geometria.solidos import Prisma
from test_abrir_obra_grande_iuf27 import _emendas_antes


def _laje(n: int, inclinada: bool):
    lx = 0.8 * n
    contorno = [(0.0, 0.0), (lx, 0.0), (lx, lx), (0.0, lx)] if not inclinada else \
        [(0.0, 0.0), (lx, 0.0), (lx, lx * 0.4), (lx * 0.4, lx), (0.0, lx)]
    furos = []
    for i in range(n):
        for j in range(n):
            x0, y0 = 0.1 + 0.8 * i, 0.1 + 0.8 * j
            if inclinada and x0 + y0 + 1.2 > lx * 1.4 - 0.2:
                continue
            furos.append(((x0, y0), (x0 + 0.6, y0), (x0 + 0.6, y0 + 0.6), (x0, y0 + 0.6)))
    return tuple(contorno), tuple(furos)


def test_emendas_iguais_a_varredura_completa():
    saida = {}
    for nome, inclinada in (("A", False), ("B", True)):
        contorno, furos = _laje(12, inclinada)
        assert len(furos) >= 8                      # passa pelas caixas dos furos
        saida[nome] = [Prisma(f"{nome}1", nome, "Laje", "pav", 1, contorno, furos, 2.8, 2.9),
                       Prisma(f"{nome}2", nome, "Laje", "pav", 1, contorno, furos[:-5], 2.9, 3.0),
                       Prisma(f"{nome}3", nome, "Laje", "pav", 1, contorno, (), 3.0, 3.1)]
    antes = _emendas_antes(saida)
    encontros.marcar_emendas(saida, [p for lista in saida.values() for p in lista])
    novo = {p.id: frozenset(getattr(p, "emendas", frozenset())) for lista in saida.values() for p in lista}
    assert sum(len(m) for m in antes.values()) > 500
    assert novo == antes
    # oráculo à mão, laje A: o trecho do meio (A2) tem 4 lados de contorno e 139 cubetas × 4 lados; embaixo (A1, as
    # 144 cubetas) cada lado coincide e o sólido está do mesmo lado: 4 + 139 × 4 = 560 marcas «z0»; em cima (A3, sem
    # furos) só os 4 lados do contorno marcam «z1»
    a2 = novo["A2"]
    assert sum(1 for m in a2 if m[2] == "z0") == 4 + 139 * 4
    assert sum(1 for m in a2 if m[2] == "z1") == 4
