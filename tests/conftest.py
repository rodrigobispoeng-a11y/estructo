"""Configuração comum dos testes."""
import pytest
from PySide6.QtCore import QSettings


@pytest.fixture(autouse=True)
def configuracoes_isoladas(tmp_path, monkeypatch):
    """Nenhum teste grava no layout real do usuário (registro do Windows)."""
    arquivo = str(tmp_path / "usuario.ini")
    monkeypatch.setattr("estructo_ui.janela_principal.configuracoes_do_usuario",
                        lambda: QSettings(arquivo, QSettings.Format.IniFormat))
