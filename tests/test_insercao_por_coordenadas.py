"""Pedido do Eng. Rodrigo (20/12/2026): no lançamento de pilar e viga, digitar as coordenadas ANTES do 1º ponto
(o pilar preso ao cursor vai para «0,0»), ou clicar o 1º ponto da viga e digitar o ponto final. Teclas reais na
planta (o 1º dígito passa o foco à entrada de coordenadas; Enter confirma). Unidade da tela: cm."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _digitar_na_planta(qtbot, planta, texto):
    qtbot.keyClick(planta.canvas, texto[0])          # o 1º caractere cai na planta e passa à entrada
    qtbot.keyClicks(planta.entrada, texto[1:])
    qtbot.keyClick(planta.entrada, Qt.Key.Key_Return)


def test_pilar_na_coordenada_digitada_antes_do_clique(janela_planta, qtbot):
    janela, planta, ed, tipo = janela_planta
    n = len(ed.pilares)
    janela.iniciar_comando("modelagem.pilar")
    assert planta.comando == "pilar"
    planta.canvas.setFocus()
    qtbot.keyClick(planta.canvas, "2")                       # P1 do exemplo já está em 0,0: ponto livre
    assert planta.entrada.text() == "2"
    qtbot.keyClicks(planta.entrada, "000,-1000")
    assert planta.ponto_cursor == pytest.approx((20.0, -10.0))  # a prévia já foi para a coordenada
    # a entrada da barra pode estar escondida no «»: o texto digitado aparece junto à prévia, sobre a planta
    assert planta.eco_entrada.text() == "2000,-1000" and not planta.eco_entrada.isHidden()
    qtbot.keyClick(planta.entrada, Qt.Key.Key_Return)
    assert len(ed.pilares) == n + 1 and planta.eco_entrada.isHidden()   # Enter: a entrada limpa, o quadro some
    p = ed.pilares[-1]
    assert (p.x, p.y) == pytest.approx((20.0, -10.0))
    assert planta.comando == "pilar"                           # o comando continua para o próximo pilar
    _digitar_na_planta(qtbot, planta, "2500,-1000")
    assert (ed.pilares[-1].x, ed.pilares[-1].y) == pytest.approx((25.0, -10.0))


def test_viga_com_os_dois_pontos_digitados(janela_planta, qtbot):
    janela, planta, ed, tipo = janela_planta
    n = len(tipo.vigas)
    janela.iniciar_comando("modelagem.viga")
    assert planta.comando == "viga"
    planta.canvas.setFocus()
    _digitar_na_planta(qtbot, planta, "#0;-1000")
    _digitar_na_planta(qtbot, planta, "@600;0")
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    assert len(tipo.vigas) == n + 1
    assert [c for q in tipo.vigas[-1].pontos for c in q] == pytest.approx([0.0, -10.0, 6.0, -10.0])


def test_viga_clicada_no_inicio_e_digitada_no_fim(janela_planta, qtbot):
    janela, planta, ed, tipo = janela_planta
    n = len(tipo.vigas)
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((1.0, -12.0))                       # 1º ponto clicado
    planta.canvas.setFocus()
    _digitar_na_planta(qtbot, planta, "#700;-1200")              # ponto final absoluto
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    assert len(tipo.vigas) == n + 1
    assert [c for q in tipo.vigas[-1].pontos for c in q] == pytest.approx([1.0, -12.0, 7.0, -12.0])


def test_viga_digitada_sem_cerquilha_conta_do_primeiro_ponto(janela_planta, qtbot):
    """Como no TQS (J.15f): sem ponto base, «x,y» é absoluta; depois do 1º ponto, «x,y» conta dele."""
    janela, planta, ed, tipo = janela_planta
    n = len(tipo.vigas)
    janela.iniciar_comando("modelagem.viga")
    planta.canvas.setFocus()
    _digitar_na_planta(qtbot, planta, "0,-1000")
    _digitar_na_planta(qtbot, planta, "600,0")
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    assert len(tipo.vigas) == n + 1
    assert [c for q in tipo.vigas[-1].pontos for c in q] == pytest.approx([0.0, -10.0, 6.0, -10.0])


def test_pilar_sobre_outro_avisa(janela_planta, qtbot):
    janela, planta, ed, tipo = janela_planta
    """Coordenada ocupada (o P1 do exemplo está em 0,0): nada é lançado e a barra de estado diz por quê."""
    n = len(ed.pilares)
    janela.iniciar_comando("modelagem.pilar")
    planta.canvas.setFocus()
    _digitar_na_planta(qtbot, planta, "0,0")
    assert len(ed.pilares) == n and "C-01" in janela.statusBar().currentMessage()
