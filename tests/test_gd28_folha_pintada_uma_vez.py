"""GD.28 (24/12/2026): a folha pintada uma vez ao abrir (`TelaInicialMixin._uma_pintura_ao_abrir`).

O Qt pedia a pintura da janela no meio da montagem da aba e outra depois de assentar os tamanhos e a cena.
Oráculo: a abertura de antes (sem o bloco), que tem de dar a mesma tela, pixel a pixel.
"""
from __future__ import annotations

import sys
from contextlib import nullcontext

import pytest
from PySide6.QtCore import QEvent, QObject

from estructo_ui.desenho2d.vista import CanvasDesenho2D
from tests.test_folha_p7a import _doc


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo.emissao import Folha
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_elementos_fisicos import _edificio
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.resize(1400, 800)
    j.show()
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    ed.folhas.append(Folha("Fundações", "Armação de fundações", "A1"))
    ed.documentos.append(_doc("S1"))
    j.definir_projeto(projeto)
    j.ed = ed
    assert j.abrir_folha(ed.id, ed.folhas[0].id).inserir_documento()
    _fechar(j)
    return j


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance()


def _fechar(j) -> None:
    for i in range(j.abas_centrais.count() - 1, 0, -1):
        j._remover_aba(i)
    _app().processEvents()


class _Pinturas(QObject):
    """Conta as pinturas da folha (um filtro de eventos: trocar o `paintEvent` da classe derruba o PySide)."""

    def __init__(self) -> None:
        super().__init__()
        self.vistos: list = []

    def eventFilter(self, alvo, evento) -> bool:  # noqa: N802 (nome do Qt)
        if evento.type() == QEvent.Type.Paint and isinstance(alvo.parent(), CanvasDesenho2D):
            self.vistos.append(alvo)
        return False


def _abrir(j):
    """(quantas vezes a folha foi pintada ao abrir, a tela dela, a aba)."""
    conta = _Pinturas()
    _app().installEventFilter(conta)
    try:
        aba = j.abrir_folha(j.ed.id, j.ed.folhas[0].id)
        _app().processEvents()
    finally:
        _app().removeEventFilter(conta)
    vezes = conta.vistos.count(aba.vista.canvas.viewport())
    return vezes, aba.vista.canvas.viewport().grab().toImage(), aba


def test_abre_com_uma_pintura_e_a_mesma_tela(janela, monkeypatch):
    _abrir(janela)                      # a 1ª folha da sessão ainda acerta a largura do painel Propriedades
    _fechar(janela)
    with monkeypatch.context() as m:
        m.setattr(janela, "_uma_pintura_ao_abrir", lambda _aba: nullcontext())
        antes, tela_antes, _ = _abrir(janela)
    _fechar(janela)
    vezes, tela, aba = _abrir(janela)
    assert vezes == 1
    if sys.platform.startswith("linux"):
        assert antes == 2                       # o defeito, sem a correção (no Windows a ordem dos eventos pode variar)
    assert tela == tela_antes and tela.size() == tela_antes.size()
    assert janela.abas_centrais.updatesEnabled() and aba.vista.canvas.viewport().updatesEnabled()


def test_erro_ao_montar_nao_deixa_a_janela_sem_pintar(janela, monkeypatch):
    def cai(*_):
        raise RuntimeError("montagem")
    monkeypatch.setattr(janela, "_abrir_folha", cai)
    with pytest.raises(RuntimeError):
        janela.abrir_folha(janela.ed.id, janela.ed.folhas[0].id)
    assert janela.abas_centrais.updatesEnabled()


def test_a_pintura_volta_na_proxima_volta_do_laco(janela):
    """GD.30: no Windows, religada na hora, a folha pintava antes e depois de o sistema devolver os tamanhos."""
    abas = janela.abas_centrais
    aba = janela.abrir_folha(janela.ed.id, janela.ed.folhas[0].id)
    assert not abas.updatesEnabled()
    _app().processEvents()
    assert abas.updatesEnabled() and aba.vista.canvas.viewport().updatesEnabled()


def test_duas_folhas_seguidas_e_fechar_antes_de_pintar(janela):
    from estructo.modelo.emissao import Folha
    janela.ed.folhas.append(Folha("Fundações", "Outra", "A1"))
    for f in janela.ed.folhas:
        janela.abrir_folha(janela.ed.id, f.id)
    assert janela.abas_centrais.count() == 3
    for i in (2, 1):
        janela._remover_aba(i)
    _app().processEvents()
    assert janela.abas_centrais.updatesEnabled()
