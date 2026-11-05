"""Configuração comum dos testes."""
import pytest
from PySide6.QtCore import QSettings


@pytest.fixture(autouse=True)
def configuracoes_isoladas(tmp_path, monkeypatch):
    """Nenhum teste grava no layout real do usuário (registro do Windows)."""
    arquivo = str(tmp_path / "usuario.ini")
    monkeypatch.setattr("estructo_ui.janela_principal.configuracoes_do_usuario",
                        lambda: QSettings(arquivo, QSettings.Format.IniFormat))


@pytest.fixture(autouse=True)
def sem_dialogos_bloqueantes(monkeypatch):
    """Ao fechar janelas no fim dos testes, alterações não salvas são descartadas sem perguntar."""
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))


@pytest.fixture(autouse=True)
def pastas_isoladas(tmp_path, monkeypatch):
    """D.1: pastas padrão (Documentos e recuperação) dentro do tmp_path, nunca as reais do usuário."""
    documentos = tmp_path / "documentos"
    documentos.mkdir()
    monkeypatch.setattr("estructo_ui.preferencias.pasta_documentos", lambda: str(documentos))
    monkeypatch.setattr("estructo_ui.preferencias.pasta_recuperacao_padrao", lambda: str(tmp_path / "recuperacao"))


@pytest.fixture(autouse=True)
def sem_dialogos_de_arquivo(monkeypatch):
    """Diálogo de arquivo nunca abre de verdade: responde como se o usuário cancelasse. O teste que
    precisa de um caminho troca a função por outra (monkeypatch), como em test_novo_projeto."""
    from PySide6.QtWidgets import QFileDialog
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: ("", "")))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: ("", "")))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: ""))
