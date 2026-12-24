"""GD.29 (24/12/2026): a fonte que falta no Windows (DejaVu Sans) custava a varredura dos apelidos de todas as fontes na
1ª folha da sessão. Pede-se direto a que o Qt já punha no lugar (Tahoma, vista no notebook por `QFontInfo`)."""
from __future__ import annotations

import pytest
from PySide6.QtGui import QFontDatabase

from estructo_ui.tema import qt as tema_qt


@pytest.fixture(autouse=True)
def _sem_memoria():
    tema_qt.familia_da_folha.cache_clear()
    yield
    tema_qt.familia_da_folha.cache_clear()


@pytest.mark.parametrize("plataforma, instaladas, esperada", [
    ("win32", {"Tahoma", "Segoe UI"}, "Tahoma"),
    ("win32", {"Tahoma", "DejaVu Sans"}, "DejaVu Sans"),
    ("win32", {"Segoe UI"}, "DejaVu Sans"),
    ("linux", {"Tahoma"}, "DejaVu Sans"),
])
def test_fonte_da_folha(monkeypatch, plataforma, instaladas, esperada):
    monkeypatch.setattr(tema_qt.sys, "platform", plataforma)
    monkeypatch.setattr(QFontDatabase, "hasFamily", staticmethod(lambda f: f in instaladas))
    assert tema_qt.familia_da_folha() == esperada
