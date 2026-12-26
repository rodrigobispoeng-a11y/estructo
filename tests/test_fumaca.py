"""Testes de fumaça do esqueleto (item A.1)."""

import ast
from pathlib import Path

import estructo
from estructo_ui.janela_principal import JanelaPrincipal

RAIZ = Path(__file__).resolve().parents[1]


def test_versao_definida():
    assert estructo.__version__


def test_janela_abre_com_titulo(qtbot):
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    assert janela.windowTitle().startswith("ESTRUCTO")
    assert janela.isVisible()


def test_dominio_nao_importa_qt():
    """O pacote estructo/ é domínio puro (CLAUDE.md): nenhum import de PySide6/Qt."""
    for arquivo in (RAIZ / "estructo").rglob("*.py"):
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        for no in ast.walk(arvore):
            nomes = []
            if isinstance(no, ast.Import):
                nomes = [a.name for a in no.names]
            elif isinstance(no, ast.ImportFrom) and no.module:
                nomes = [no.module]
            for nome in nomes:
                assert not nome.startswith(("PySide6", "PyQt", "shiboken")), f"{arquivo}: {nome}"
