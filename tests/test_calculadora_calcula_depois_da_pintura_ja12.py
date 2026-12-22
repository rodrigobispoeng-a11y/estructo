"""JA.12 (20/12/2026, notebook): o 1º Calcular das calculadoras (JA.6) espera a 1ª pintura da janela. O temporizador
de 0 ms podia vencer a pintura (no Windows ela chega depois) e o cálculo entrava antes de a janela aparecer. Oráculos:
- a pintura da janela dispara o Calcular, uma vez só (pinturas seguintes não calculam de novo);
- sem pintura (plataforma que não pinta), o Calcular roda mesmo assim, 300 ms depois de mostrada."""
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QDialog

from estructo_ui.principal.processamento import _mostrar_e_calcular


class _Calc(QDialog):
    def __init__(self):
        super().__init__()
        self.contas = 0

    def calcular(self):
        self.contas += 1


def test_pintura_dispara_o_calcular_uma_vez(qtbot):
    j = _Calc()
    qtbot.addWidget(j)
    _mostrar_e_calcular(j)
    assert j.contas == 0                                   # nada antes da volta da tela
    QApplication.sendEvent(j, QEvent(QEvent.Type.Paint))   # a 1ª pintura
    qtbot.waitUntil(lambda: j.contas == 1, timeout=250)    # antes da reserva de 300 ms
    QApplication.sendEvent(j, QEvent(QEvent.Type.Paint))
    qtbot.wait(400)
    assert j.contas == 1


def test_sem_pintura_calcula_depois_de_300_ms(qtbot):
    j = _Calc()
    qtbot.addWidget(j)
    j.setUpdatesEnabled(False)                             # nenhuma pintura chega
    _mostrar_e_calcular(j)
    qtbot.wait(100)
    assert j.contas == 0
    qtbot.waitUntil(lambda: j.contas == 1, timeout=2000)
    qtbot.wait(400)
    assert j.contas == 1
