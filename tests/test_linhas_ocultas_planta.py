"""Linhas ocultas dos vizinhos na planta (pedido do Eng. Rodrigo, 10/11/2026: "linhas fantasmas de geometria oculta
ainda surgem quando o zoom está longe").

A aresta do pavimento de baixo (ou de cima) escondida pelo pavimento ativo sai da geometria, em vez de só ficar atrás
do preenchimento (com o zoom longe a caneta de 1 pixel passava da borda e a linha aparecia).

Oráculos à mão (folga de 0,005 m):
- laje ativa [0; 4] × [0; 4]; viga de baixo [−0,1; 4,1] × [1,9; 2,1]: sobra só o que passa da laje + folga, à esquerda
  x de −0,1 a −0,005 nas faces y = 1,9 e y = 2,1 (2 × 0,095) e a ponta x = −0,1 (0,2) → 0,39 m; à direita o mesmo →
  0,78 m no total;
- com um furo [1; 2] × [1,5; 2,5] na laje: dentro do furo − folga, x de 1,005 a 1,995 nas duas faces → + 2 × 0,99 =
  1,98 m; total 2,76 m.
"""
from __future__ import annotations

import math

import pytest

from estructo import planta as pl


def _comprimento(linhas) -> float:
    return sum(math.dist(a, b) for linha in linhas for a, b in zip(linha, linha[1:]))


def _quadro(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _figuras(furo=None):
    laje = pl.Figura("L", "Laje", "L1", (_quadro(0, 0, 4, 4),), (furo,) if furo else ())
    viga = pl.Figura("V", "Viga", "V1", (_quadro(-0.1, 1.9, 4.1, 2.1),), camada="abaixo")
    return [laje, viga]


def test_aresta_do_vizinho_sob_a_laje_some():
    linhas = pl.linhas_visiveis_dos_vizinhos(_figuras())[("V", "abaixo")]
    assert _comprimento(linhas) == pytest.approx(0.78, abs=1e-5)
    assert all(x <= -0.005 + 1e-6 or x >= 4.005 - 1e-6 for linha in linhas for x, _ in linha)


def test_pelo_furo_da_laje_o_vizinho_aparece():
    linhas = pl.linhas_visiveis_dos_vizinhos(_figuras(_quadro(1, 1.5, 2, 2.5)))[("V", "abaixo")]
    assert _comprimento(linhas) == pytest.approx(2.76, abs=1e-5)


def test_lajes_escondidas_no_filtro_nao_cobrem():
    linhas = pl.linhas_visiveis_dos_vizinhos(_figuras(), tipos_visiveis={"Viga", "Pilar"})[("V", "abaixo")]
    assert _comprimento(linhas) == pytest.approx(2 * 4.2 + 2 * 0.2, abs=1e-5)     # o perímetro inteiro


def test_aresta_coincidente_com_a_borda_some():
    """Vizinho com a face exatamente na borda da laje ativa (y = 0, de x = 1 a 3) fica escondido pela folga."""
    figs = [pl.Figura("L", "Laje", "L1", (_quadro(0, 0, 4, 4),)),
            pl.Figura("V", "Viga", "V1", (_quadro(1, 0, 3, 1),), camada="abaixo")]
    assert pl.linhas_visiveis_dos_vizinhos(figs)[("V", "abaixo")] == []


def test_planta_do_exemplo_sem_linha_de_baixo_dentro_das_lajes(qtbot):
    """Exemplo, pavimento Tipo, vizinho Abaixo: o que sobra do de baixo fica todo fora das lajes, vigas e pilares do
    Tipo (são as faces das vigas de 20 cm de baixo que passam das de 15 cm do Tipo, no contorno do prédio)."""
    from estructo.geometria import poligonos as pg
    from estructo_ui.planta import VistaPlanta
    from tests.test_vista_planta import _pav
    from tools.exemplo_3d import edificio_exemplo
    v = VistaPlanta()
    qtbot.addWidget(v)
    ed = edificio_exemplo()
    v.carregar(ed, _pav(ed, "Tipo").id)
    assert len([i for i in v.cena.items() if i.data(1) == "abaixo"]) == 14
    cheios = [c for f in v.figuras if f.camada == "ativo" and f.tipo in ("Laje", "Viga", "Pilar") for c in f.contornos]
    for i in v.cena.items():
        if i.data(1) != "abaixo":
            continue
        caminho = i.path()
        for k in range(caminho.elementCount() - 1):
            a, b = caminho.elementAt(k), caminho.elementAt(k + 1)
            if b.isMoveTo():
                continue
            meio = ((a.x + b.x) / 2, (a.y + b.y) / 2)
            assert all(pg.ponto_no_poligono(meio, c) == pg.FORA for c in cheios)
