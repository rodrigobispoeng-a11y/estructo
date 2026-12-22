"""IU.F117 (15/12/2026, Eng. Rodrigo: modelador dentro da meta): as linhas de fundo param enquanto o engenheiro mexe.

Oráculo: o relógio. Depois de um aviso de entrada (clique, tecla, roda, movimento), a linha de fundo que chama
`ceder()` espera até a calma passar, mesmo com a tela parada; sem aviso, nada muda em relação ao M11. O filtro da
aplicação avisa a cada evento de mouse/teclado e sai com `desinstalar`.
"""
from __future__ import annotations

import threading
import time

import pytest

from estructo import prioridade


@pytest.fixture
def tela():
    prioridade.instalar()
    yield
    prioridade.desinstalar()


def _cede_numa_linha_de_fundo() -> float:
    esperou: list[float] = []

    def fundo():
        prioridade.baixa_prioridade()
        time.sleep(0.02)     # a tela já saiu do `start` (lá ela esperaria esta linha)
        esperou.append(prioridade.ceder())

    t = threading.Thread(target=fundo)
    t.start()
    fim = time.perf_counter() + 5
    while not esperou and time.perf_counter() < fim:
        time.sleep(0.005)    # não `join`: a tela parada numa espera do Python faz a linha de fundo seguir (M11)
    t.join(5)
    return esperou[0]


def test_sem_entrada_a_linha_de_fundo_nao_espera_com_a_tela_parada(tela):
    prioridade.tela_parada()
    assert not prioridade.tela_ocupada()
    assert _cede_numa_linha_de_fundo() < 0.01


def test_depois_da_entrada_a_linha_de_fundo_espera_a_calma(tela, monkeypatch):
    monkeypatch.setattr(prioridade, "CALMA_ENTRADA_S", 0.15)
    prioridade.tela_parada()
    prioridade.entrada_do_usuario()
    assert prioridade.tela_ocupada()
    esperou = _cede_numa_linha_de_fundo()
    assert 0.08 <= esperou < 0.5
    assert not prioridade.tela_ocupada()                      # passada a calma, a tela parada volta a ser parada


def test_entrada_sem_a_tela_instalada_nao_faz_esperar():
    prioridade.desinstalar()
    prioridade.entrada_do_usuario()
    assert not prioridade.tela_ocupada()
    assert _cede_numa_linha_de_fundo() == 0.0


def test_desinstalar_esquece_a_entrada(tela):
    prioridade.entrada_do_usuario()
    prioridade.desinstalar()
    prioridade.instalar()
    prioridade.tela_parada()
    assert not prioridade.tela_ocupada()


def test_filtro_da_aplicacao_avisa_as_entradas_e_sai_com_desinstalar(qapp, monkeypatch):
    from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QWidget
    from estructo_ui import prioridade_tela

    avisos: list[int] = []
    monkeypatch.setattr(prioridade, "entrada_do_usuario", lambda: avisos.append(1))
    prioridade_tela.desinstalar()
    assert prioridade_tela.instalar()
    w = QWidget()
    try:
        def clique():
            ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(1, 1), QPointF(1, 1), Qt.MouseButton.LeftButton,
                             Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            QCoreApplication.sendEvent(w, ev)

        clique()
        assert avisos
        n = len(avisos)
        QCoreApplication.sendEvent(w, QEvent(QEvent.Type.UpdateRequest))     # evento que não é entrada: sem aviso
        assert len(avisos) == n
        prioridade_tela.desinstalar()
        clique()
        assert len(avisos) == n
    finally:
        prioridade_tela.desinstalar()
        w.deleteLater()
