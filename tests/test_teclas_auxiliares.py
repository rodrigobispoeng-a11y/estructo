"""Pedidos de 09/11/2026 22h27 e 22h32: teclas auxiliares no comando (M ponto médio; A ou F ponto de referência) e a
leitura DIST, DX, DY, ANG junto ao ponteiro com a linha tracejada do ponto de referência ao cursor. Oráculos à mão."""
from __future__ import annotations

import math

import pytest
from PySide6.QtCore import Qt

from tests.apoios_de_teste import pilares_em
from tests.test_cortes_edicao import _janela


def test_leitura_relativa_a_mao():
    from estructo_ui.planta.vista import VistaPlanta
    dist, dx, dy, ang = VistaPlanta.leitura_relativa((1.0, 1.0), (4.0, 5.0))      # 3-4-5
    assert (dist, dx, dy) == pytest.approx((5.0, 3.0, 4.0))
    assert ang == pytest.approx(math.degrees(math.atan(4 / 3)))                     # 53,13°
    assert VistaPlanta.leitura_relativa((0.0, 0.0), (0.0, -2.0))[3] == pytest.approx(270.0)


def test_m_ponto_medio_na_viga(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    pilares_em(ed, (20.0, 20.0))                                  # apoio da viga (C-04, 10/11/2026)
    n = len(tipo.vigas)
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((20.0, 20.0))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_M)
    planta.ponto_escolhido((22.0, 24.0))
    planta.ponto_escolhido((26.0, 24.0))                 # meio de (22; 24) e (26; 24) = (24; 24)
    assert planta.concluir_viga()
    assert len(tipo.vigas) == n + 1 and tipo.vigas[-1].pontos == [(20.0, 20.0), (24.0, 24.0)]
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_f_referencia_e_distancia_digitada_no_mover(qtbot):
    """Mover P1 (0; 0): ponto base (0; 0); F, referência em (10; 0); cursor para +x; 2 m digitados: destino (12; 0),
    o pilar anda 12 m. A leitura mostra DIST/DX/DY/ANG da referência ao cursor."""
    janela, planta, ed, tipo = _janela(qtbot)
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    janela._selecionar_do_3d(frozenset({p1.id}))
    janela.mover_selecao()
    qtbot.keyClick(planta.canvas, Qt.Key.Key_F)          # 11/11/2026: F no Mover flutuante pede os dois pontos
    assert not planta.mover_flutuante
    planta.ponto_escolhido((0.0, 0.0))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_F)          # depois do ponto inicial, F é a referência
    planta.ponto_escolhido((10.0, 0.0))
    assert planta.ponto_de_referencia() == (10.0, 0.0)
    planta.ponto_cursor = (13.0, 0.0)
    planta._atualizar_marcador()
    texto = planta.leitura_texto.text()                  # 23h07: em centímetros, discreto
    assert planta.leitura.isVisible() and "DIST 300,0 cm" in texto and "ANG 0,0°" in texto and "DX 300,0" in texto
    # pedido de 11/11/2026: do tamanho do painel de propriedades e sem quadro (sem contorno nem fundo)
    from estructo_ui.tema import TIPOGRAFIA
    assert planta.leitura_texto.font().pointSizeF() == TIPOGRAFIA.tamanho_base_pt
    assert planta.leitura.pen().style() == Qt.PenStyle.NoPen and planta.leitura.brush().style() == Qt.BrushStyle.NoBrush
    linhas = texto.split("\n")                     # empilhado, de cima para baixo (pedido de 23h08)
    assert [l.split()[0] for l in linhas] == ["DIST", "DX", "DY", "ANG"]
    assert linhas[1] == "DX 300,0 cm" and linhas[2] == "DY 0,0 cm"
    assert planta.leitura_texto.font().family() == "Arial" and not planta.leitura_texto.font().bold()
    assert planta.elastico.isVisible()
    assert planta.digitar("200")                       # cm na tela (10/11/2026): 2 m
    assert (p1.x, p1.y) == pytest.approx((12.0, 0.0))
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_referencia_na_viga_e_troca_de_comando(qtbot):
    """Revisor (J.3d): na viga, a distância digitada conta da referência (F em (30; 0) + 2 m na direção +x =
    (32; 0)); a referência vale um ponto só; trocar de comando larga a tecla auxiliar pendente."""
    janela, planta, ed, tipo = _janela(qtbot)
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((20.0, 20.0))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_F)
    planta.ponto_escolhido((30.0, 20.0))
    assert planta.pontos_viga == [(20.0, 20.0)]          # o clique da referência não vira vértice
    planta.ponto_cursor = (35.0, 20.0)
    assert planta.digitar("200")                       # cm na tela (10/11/2026): 2 m
    assert planta.pontos_viga == [(20.0, 20.0), (32.0, 20.0)] and planta.referencia is None
    qtbot.keyClick(planta.canvas, Qt.Key.Key_A)
    assert planta.auxiliar == "referencia"
    janela.iniciar_comando("modelagem.pilar")
    assert planta.auxiliar is None and planta.referencia is None
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
