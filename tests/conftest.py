"""Configuração comum dos testes."""
import os

# Pedido do Eng. Rodrigo (09/11/2026): no Windows os testes não abrem janelas na tela. A plataforma
# "offscreen" do Qt desenha em memória; para ver as janelas, rode com QT_QPA_PLATFORM=windows.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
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
def dados_do_edificio_sem_bloquear(monkeypatch):
    """Criar projeto abre os Dados do edifício (07/11/2026); nos testes a janela não bloqueia.
    Testes que precisam da janela trocam `exec` por conta própria."""
    from estructo_ui.janelas.edificio import JanelaEdificio
    monkeypatch.setattr(JanelaEdificio, "exec", lambda self: 0)


@pytest.fixture(autouse=True)
def apresentacao_de_unidades_padrao():
    """A apresentação de unidades é global (a do projeto aberto): cada teste começa no TQS."""
    import estructo.unidades as u
    u.definir_apresentacao()
    yield
    u.definir_apresentacao()


@pytest.fixture(autouse=True)
def escolha_de_novo_edificio_sem_bloquear(monkeypatch):
    """Novo edifício começa por uma escolha (edifício ou template); nos testes, aceita o padrão."""
    from estructo_ui.janelas.novo_edificio import DialogoNovoEdificio
    monkeypatch.setattr(DialogoNovoEdificio, "exec", lambda self: 1)


@pytest.fixture(autouse=True)
def janela_de_insercao_sem_bloquear(monkeypatch):
    """Pilar, viga e laje abrem a janela de inserção (MOD-17); nos testes ela aceita os valores lembrados."""
    from estructo_ui.janelas.insercao import JanelaInsercao
    monkeypatch.setattr(JanelaInsercao, "exec", lambda self: 1)
