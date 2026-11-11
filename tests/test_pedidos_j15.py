"""Fila J.15 (pedidos de 11/11/2026 01h45 em diante)."""
from __future__ import annotations

import math

import pytest

from estructo.geometria.solidos import deslocamento_do_centroide, eixo_no_centroide
from tests.test_cortes_edicao import _janela


def _plano(pontos):
    return [c for p in pontos for c in p]


# ---- J.15a: eixo da viga no centroide da seção ----------------------------------------------------------------------
# Oráculo (cálculo manual): seção retangular b; o centroide fica no meio das faces. Linha lançada na "Face superior":
# faces a 0 e −b da linha (na normal à esquerda) → centro a −b/2. "Face inferior": faces a 0 e +b → +b/2.
# Excentricidade e desloca as duas faces igualmente → soma e.

def test_deslocamento_do_centroide_por_alinhamento():
    assert deslocamento_do_centroide(0.20, "Eixo") == 0.0
    assert deslocamento_do_centroide(0.20, "Face superior") == pytest.approx(-0.10)
    assert deslocamento_do_centroide(0.20, "Face inferior") == pytest.approx(0.10)
    assert deslocamento_do_centroide(0.20, "Eixo", 0.05) == pytest.approx(0.05)
    assert deslocamento_do_centroide(0.20, "Face inferior", -0.02) == pytest.approx(0.08)
    with pytest.raises(ValueError):
        deslocamento_do_centroide(0.20, "Meio")


def test_eixo_no_centroide_reto_e_em_l():
    # trecho reto de (0,0) a (5,0): normal à esquerda (0,1); Face superior, b = 0,20 → y = −0,10
    assert _plano(eixo_no_centroide([(0, 0), (5, 0)], 0.20, "Face superior")) == pytest.approx([0, -0.10, 5, -0.10])
    # alinhado pelo eixo: a mesma polilinha
    assert eixo_no_centroide([(0, 0), (5, 0), (5, 4)], 0.20, "Eixo") == ((0.0, 0.0), (5.0, 0.0), (5.0, 4.0))
    # em L: (0,0)→(5,0)→(5,4), Face inferior b = 0,20 → +0,10 na normal à esquerda.
    # 1º trecho: normal (0,1) → reta y = 0,10. 2º trecho: direção (0,1), normal (−1,0) → reta x = 4,90.
    # vértice: (4,90; 0,10); pontas: (0; 0,10) e (4,90; 4)
    pts = eixo_no_centroide([(0, 0), (5, 0), (5, 4)], 0.20, "Face inferior")
    assert _plano(pts) == pytest.approx([0, 0.10, 4.90, 0.10, 4.90, 4.0])


def test_eixo_desenhado_passa_no_centroide(qtbot):
    janela, planta, ed, _tipo = _janela(qtbot)
    vigas = [f for f in planta.figuras if f.tipo == "Viga" and f.camada == "ativo"]
    assert vigas
    for f in vigas:
        assert len(f.eixo_centroide) == len(f.eixo)
        linha = next(i for i in planta.cena.items() if i.data(1) == "eixo" and i.data(0) == f.elemento_id)
        caminho = linha.path()
        pts = [(caminho.elementAt(k).x, caminho.elementAt(k).y) for k in range(caminho.elementCount())]
        assert _plano(pts) == pytest.approx(_plano(f.eixo_centroide))


# ---- J.15c: título do pilar junto do vértice inferior direito -------------------------------------------------------

def test_titulo_do_pilar_junto_do_vertice(qtbot):
    janela, planta, ed, _tipo = _janela(qtbot)
    pilares = [f for f in planta.figuras if f.tipo == "Pilar" and f.camada == "ativo" and not f.titulo_movido]
    assert pilares
    for f in pilares:
        titulo = planta.rotulos[f.elemento_id]
        caixa = titulo.mapRectToScene(titulo.childrenBoundingRect() | titulo.boundingRect())
        x0, y0 = f.posicao_rotulo
        # afastamento de papel (mm) entre o ponto do rótulo e o canto do texto: menor que 1 mm
        mm_por_m = 1000.0 / planta.escala_vista
        assert abs(caixa.left() - x0) * mm_por_m < 1.0, f.nome


# ---- J.15b: símbolos de apoio do TQS, menores ------------------------------------------------------------------------

def test_simbolos_de_apoio_na_verificacao(qtbot):
    from estructo_ui.planta.vista import RAIO_APOIO
    janela, planta, ed, _tipo = _janela(qtbot)
    planta.definir_estado_plotagem("verificacao")
    marcas = [i for i in planta.cena.items() if i.data(1) == "apoio"]
    tipos = {m.data(2) for m in marcas}
    assert "pilar" in tipos and tipos <= {"pilar", "viga", "livre", "indefinido"}
    assert RAIO_APOIO < 6                                     # menor que o símbolo anterior (raio 6)
    for m in marcas:
        filhos = m.childItems()
        if m.data(2) == "indefinido":                         # "*" sem círculo
            assert m.path().isEmpty() and len(filhos) == 1
            continue
        caixa = m.path().boundingRect()
        assert caixa.width() == pytest.approx(2 * RAIO_APOIO)
        if m.data(2) == "livre":                              # só o círculo
            assert filhos == []
        elif m.data(2) == "pilar":                            # triângulo inscrito: os 3 vértices no círculo
            caminho = filhos[0].path()
            pts = [caminho.elementAt(k) for k in range(3)]
            assert [math.hypot(p.x, p.y) for p in pts] == pytest.approx([RAIO_APOIO] * 3)
