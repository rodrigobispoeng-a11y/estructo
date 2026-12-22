"""IU.F44 (11/12/2026): enquanto `em_segundo_plano.executar` roda (Ctrl+S, «Refazer pelo cálculo», alojamento...), a
janela modal de andamento só aparece depois de 400 ms; antes disso um clique ou atalho editava o modelo enquanto a
outra linha o lia, e o Ctrl+S marcava como salvo o que não tinha gravado. Agora nenhuma entrada do usuário chega à tela
desde o primeiro instante, e os pedidos da IA esperam. Teste de tela, sem cálculo; oráculos: os eventos que o widget
recebeu, contados à mão, o arquivo gravado e o estado «alterado» da janela."""
from __future__ import annotations

import threading

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication, QWidget

from estructo_ui.janelas import em_segundo_plano


class _Alvo(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.recebidos: list[str] = []

    def mousePressEvent(self, e):  # noqa: N802
        self.recebidos.append("aperta")

    def mouseReleaseEvent(self, e):  # noqa: N802
        self.recebidos.append("solta")

    def keyPressEvent(self, e):  # noqa: N802
        self.recebidos.append(f"tecla {e.key()}")


def _mouse(tipo, botao=Qt.MouseButton.LeftButton):
    return QMouseEvent(tipo, QPointF(5, 5), QPointF(5, 5), botao, botao, Qt.KeyboardModifier.NoModifier)


def test_entrada_barrada_durante_o_calculo_e_volta_depois(qtbot):
    alvo = _Alvo()
    qtbot.addWidget(alvo)
    alvo.show()
    pronto = threading.Event()
    durante = []

    def calculo():
        pronto.wait(5)
        return 7

    def no_meio():
        app = QApplication.instance()
        app.sendEvent(alvo, _mouse(QEvent.Type.MouseButtonPress))
        app.sendEvent(alvo, _mouse(QEvent.Type.MouseButtonRelease))
        app.sendEvent(alvo, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier))
        durante.extend(alvo.recebidos)
        pronto.set()
    from PySide6.QtCore import QTimer
    QTimer.singleShot(50, no_meio)                  # bem antes dos 400 ms da janela de andamento
    assert em_segundo_plano.executar(calculo, "Calculando…", alvo) == 7
    assert durante == []
    QApplication.instance().sendEvent(alvo, _mouse(QEvent.Type.MouseButtonPress))
    QApplication.instance().sendEvent(alvo, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Delete,
                                                      Qt.KeyboardModifier.NoModifier))
    assert alvo.recebidos == ["aperta", f"tecla {int(Qt.Key.Key_Delete.value)}"]


def test_solta_o_botao_que_ja_estava_apertado(qtbot, monkeypatch):
    from estructo_ui.janelas.em_segundo_plano import _SemEntrada
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.MouseButton.LeftButton))
    filtro = _SemEntrada()
    assert not filtro.eventFilter(None, _mouse(QEvent.Type.MouseButtonRelease))          # o arrasto termina
    assert filtro.eventFilter(None, _mouse(QEvent.Type.MouseButtonRelease))              # só uma vez
    assert filtro.eventFilter(None, _mouse(QEvent.Type.MouseButtonRelease, Qt.MouseButton.RightButton))
    assert not filtro.eventFilter(None, QEvent(QEvent.Type.Paint))                        # a tela redesenha


def test_ia_espera_o_calculo(qtbot, monkeypatch):
    from estructo_ui import mcp_sessao
    monkeypatch.setattr(mcp_sessao, "_botoes_do_mouse", lambda: Qt.MouseButton.NoButton)
    assert mcp_sessao.interface_ocupada() == ""
    monkeypatch.setattr(em_segundo_plano, "em_curso", 1)
    assert "gravação" in mcp_sessao.interface_ocupada()


def test_ctrl_s_nao_aceita_edicao_no_meio_e_fica_salvo(qtbot, tmp_path, monkeypatch):
    """O clique (inserir pilar pela tecla) que chegava no meio do Ctrl+S não entra: o arquivo tem o modelo inteiro e a
    janela fica salva, sem alteração esquecida."""
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                                     Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    caminho = tmp_path / ("Obra" + arquivo.EXTENSAO)
    arquivo.salvar(Projeto(obra=Obra("Obra", autores=["A"]), edificios=[e]), caminho)
    j.definir_projeto(arquivo.abrir(caminho), caminho)
    j.pavimento_atual = j.projeto.edificios[0].pavimentos[1].id
    j.inserir_pilar()
    original = arquivo.salvar
    alvo = _Alvo()
    qtbot.addWidget(alvo)
    chegou = []

    def salvar_com_clique(*a, **k):
        # um clique do usuário entra na fila da tela enquanto o texto é lido
        QApplication.postEvent(alvo, _mouse(QEvent.Type.MouseButtonPress))
        threading.Event().wait(0.1)
        return original(*a, **k)
    monkeypatch.setattr(arquivo, "salvar", salvar_com_clique)
    assert j.salvar_projeto()
    chegou.extend(alvo.recebidos)
    assert chegou == [] and not j.ha_alteracoes()
    assert len(arquivo.abrir(caminho).edificios[0].pilares) == 1
    j.close()
