"""24/12/2026: a tecla modificadora de um teste não vaza para o seguinte (`conftest.mouse_solto_ao_fim`)."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView, QApplication, QTableWidget, QWidget

from conftest import soltar_mouse_e_teclas


@pytest.mark.parametrize("tecla", [Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.ControlModifier])
def test_modificadora_solta_ao_fim(qtbot, tecla):
    w = QWidget()
    qtbot.addWidget(w)
    w.show()
    QTest.keyClick(w, Qt.Key.Key_F8, tecla)
    assert QApplication.keyboardModifiers() == tecla             # é o que vazava
    soltar_mouse_e_teclas()
    assert QApplication.keyboardModifiers() == Qt.KeyboardModifier.NoModifier
    t = QTableWidget(1, 1)
    qtbot.addWidget(t)
    t.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    t.selectRow(0)
    assert [i.row() for i in t.selectionModel().selectedRows()] == [0]
