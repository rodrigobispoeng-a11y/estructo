"""IU.F3 (pedido do Eng. Rodrigo, 04/12/2026 18h22 Cuiabá: «a interface deve ser extremamente fluida»): a vigia grava
no registro quando a linha da interface fica parada além do limite, com a pilha de onde ela estava presa.

Oráculo: com limite de 0,3 s, uma função `_comando_lento` que segura a linha da interface por 0,9 s gera exatamente um
travamento de 0,9 ± 0,25 s cuja pilha mais vista passa por `_comando_lento`; esperar 0,1 s (abaixo do limite) e
deixar a interface livre não gera nenhum.
"""
from __future__ import annotations

import time

from PySide6.QtWidgets import QApplication

from estructo_ui import vigia_travamento as vt


def _comando_lento(segundos: float) -> None:
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:          # trabalho em Python na linha da interface
        sum(range(1000))


def _livre(qtbot, segundos: float) -> None:
    qtbot.wait(int(segundos * 1000))


def test_travamento_vai_para_o_registro_com_a_pilha(qtbot):
    gravados = []
    vigia = vt.VigiaTravamento(lambda titulo, texto: gravados.append((titulo, texto)), limite=0.3).iniciar()
    try:
        _livre(qtbot, 0.3)
        _comando_lento(0.1)                 # abaixo do limite: nada
        _livre(qtbot, 0.3)
        assert vigia.travamentos == []
        _comando_lento(0.9)
        qtbot.waitUntil(lambda: len(vigia.travamentos) == 1, timeout=3000)
        _livre(qtbot, 0.3)
    finally:
        vigia.parar()
    assert len(vigia.travamentos) == 1
    t = vigia.travamentos[0]
    assert abs(t.duracao - 0.9) <= 0.25
    assert "_comando_lento" in t.funcoes and "_comando_lento" in t.pilha_inicial
    assert gravados[0][0] == "Interface travada" and "sem responder" in gravados[0][1]


def test_instalar_respeita_a_variavel_de_desligar(qtbot, monkeypatch):
    app = QApplication.instance()
    monkeypatch.setenv(vt.DESLIGAR, "1")
    assert vt.instalar(app) is None
    monkeypatch.delenv(vt.DESLIGAR)
    vigia = vt.instalar(app)
    try:
        assert vigia is not None and vigia.relogio_qt.isActive()
    finally:
        vigia.parar()
