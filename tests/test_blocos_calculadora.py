"""P.12c: arranjos padrão (FundaCalc) e calculadora de bloco isolado. Oráculos de geometria à mão; a tela não calcula,
só monta a entrada do visualizador do Q.8a."""
from __future__ import annotations

import math
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from estructo.fundacoes.blocos import arranjos as ar
from estructo.geometria.poligonos import distancia_ponto_segmento


def _plano(pts):
    return [c for p in pts for c in p]


def _dist_contorno(p, poli):
    return min(distancia_ponto_segmento(p, poli[k], poli[(k + 1) % len(poli)]) for k in range(len(poli)))


def test_quatro_estacas_a_3d():
    # D = 0,4 m, e = 3·D = 1,2 m: eixos a ±0,6; contorno a D/2 + 0,15 = 0,35 m dos eixos → ±0,95 m
    a = ar.CATALOGO[4][0]
    assert a.coordenadas(0.4) == [(-0.6, 0.6), (0.6, 0.6), (-0.6, -0.6), (0.6, -0.6)]
    poli = ar.contorno(a.coordenadas(0.4), 0.4)
    assert _plano(sorted(poli)) == pytest.approx(_plano(sorted([(-0.95, -0.95), (0.95, -0.95), (0.95, 0.95),
                                                                 (-0.95, 0.95)])))


def test_tres_estacas_em_triangulo():
    # filas 1-2 a e·√3/2 = 1,03923 m (e = 1,2): centro no baricentro → topo (0; 0,69282), base (±0,6; −0,34641);
    # contorno com lados paralelos ao triângulo e cantos pela bissetriz: cada eixo a 0,35 m do contorno
    a = ar.CATALOGO[3][0]
    pts = a.coordenadas(0.4)
    h = 1.2 * math.sqrt(3) / 2
    assert _plano(pts) == pytest.approx(_plano([(0.0, 2 * h / 3), (-0.6, -h / 3), (0.6, -h / 3)]), abs=1e-8)
    poli = ar.contorno(pts, 0.4)
    assert len(poli) == 6
    assert all(_dist_contorno(p, poli) == pytest.approx(0.35) for p in pts)


def test_cinco_estacas_quinconcio_e_bloco_padrao():
    # quinconcio 2-1-2: colunas a e/√2 = 0,848528 m, as de 2 estacas em y = ±e/√2, a do meio no centro
    a = ar.CATALOGO[5][0]
    s = 1.2 / math.sqrt(2)
    assert _plano(sorted(a.coordenadas(0.4))) == pytest.approx(
        _plano(sorted([(-s, s), (s, s), (0, 0), (-s, -s), (s, -s)])), abs=1e-8)
    b = ar.bloco_padrao(a, 0.4, 1.0, 0.5, 0.4, adm_compressao=800.0)
    assert len(b.estacas) == 5 and b.pilares[0].x == 0 and b.estacas[0].adm_compressao == 800.0
    assert all(_dist_contorno((e.x, e.y), b.contorno) >= 0.35 - 1e-9 for e in b.estacas)


def test_calculadora_abre_o_visualizador():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    c = CalculadoraBloco()
    app.processEvents()
    assert c.visualizador is not None and len(c.visualizador.bloco.estacas) == 4
    nomes = [x.nome for x in c.visualizador.combinacoes]
    assert any(n.startswith("ELU") for n in nomes) and any(n.startswith("CAR") for n in nomes)
    c.n.setCurrentIndex(list(ar.CATALOGO).index(3))
    c.tabela.item(2, 0).setText("x")                      # número inválido: não troca o visualizador
    antigo = c.visualizador
    c.calcular()
    assert c.visualizador is antigo and "inválido" in c.erro.text()
    c.tabela.item(2, 0).setText("0")
    c.calcular()
    assert c.visualizador is not antigo and len(c.visualizador.bloco.estacas) == 3


def test_botao_da_calculadora_liberado(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.bloco")
    j.registro.executar("calculadora.bloco")
    assert j._calculadora_bloco.visualizador is not None
    j._calculadora_bloco.close()
