"""IU.F21 (06/12/2026): o filtro do Esc entra na aplicação só quando a tecla chega por uma janela do sistema (QWindow) e
sai depois; o Esc continua fechando a janela solta e o resto dos eventos não passa por Python."""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

import estructo_ui.teclas_globais as tg
from estructo_ui.janela_principal import JanelaPrincipal


class _Contador(QObject):
    def __init__(self):
        super().__init__()
        self.n = 0

    def eventFilter(self, objeto, evento):  # noqa: N802
        self.n += 1
        return False


def test_esc_pela_janela_do_sistema_arma_fecha_e_desarma(qtbot, monkeypatch):
    monkeypatch.setattr(tg, "ARMAR_SEMPRE", False)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    armador = j.filtro_esc.armador
    assert not armador.armado
    chamadas = []
    original = tg.FiltroEsc.eventFilter
    monkeypatch.setattr(tg.FiltroEsc, "eventFilter", lambda s, o, e: chamadas.append(e.type()) or original(s, o, e))
    solta = QWidget(j, Qt.WindowType.Window)
    qtbot.addWidget(solta)
    solta.show()
    solta.activateWindow()
    qtbot.waitUntil(lambda: QApplication.focusWindow() is solta.windowHandle())
    solta.update()
    QApplication.processEvents()
    assert chamadas == []                                    # desarmado: os eventos comuns não passam pelo filtro
    armador.vigiar(solta.windowHandle())
    QTest.keyClick(solta.windowHandle(), Qt.Key.Key_Escape)  # a tecla de verdade: QWindow → widget
    assert QEvent.Type.KeyPress in chamadas
    assert not solta.isVisible() and j.isVisible()
    qtbot.waitUntil(lambda: not armador.armado)               # sai no ciclo seguinte


def test_modo_antigo_nos_testes():
    assert tg.ARMAR_SEMPRE                                    # conftest: filtro sempre na aplicação
