"""TR.4 (VI.12, D-2741): aba «Temperatura» dos Dados do edifício."""
from __future__ import annotations

import copy

import pytest
from PySide6.QtGui import QUndoStack

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo_ui.janelas import edificio as je


@pytest.fixture
def janela(qtbot):
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 0.0, "Fundação"),
                                                     Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                     Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    p = Projeto(edificios=[e])
    j = je.JanelaEdificio(e, projeto=p)
    qtbot.addWidget(j)
    aba = next(i for i in range(j.abas.count()) if j.abas.tabText(i) == "Temperatura")
    j.abas.setCurrentIndex(aba)
    return p, e, j


def _por(j, nome, chave, texto):
    m = j.tabela_temperatura.modelo
    r = next(k for k, linha in enumerate(m.linhas) if linha["nome"] == nome)
    c = next(k for k, col in enumerate(m.colunas) if col.chave == chave)
    m.setData(m.index(r, c), texto)


def test_valores_vao_para_o_pavimento_e_desfazem(janela):
    p, e, j = janela
    assert not j.barra.botao_aplicar.isEnabled()
    for chave, texto in (("temp1_uniforme", "20"), ("temp1_faces", "10"), ("temp2_uniforme", "-15"), ("retracao", "15")):
        _por(j, "Tipo", chave, texto)
    assert j.barra.botao_aplicar.isEnabled()
    novo = j.edificio()
    tipo = next(x for x in novo.pavimentos if x.nome == "Tipo")
    assert (tipo.temperatura, tipo.temperatura_2, tipo.retracao) == ((20.0, 10.0), (-15.0, 0.0), 15.0)
    cob = next(x for x in novo.pavimentos if x.nome == "Cobertura")
    assert (cob.temperatura, cob.temperatura_2, cob.retracao) == (None, None, None)
    pilha = QUndoStack()
    pilha.push(je.SubstituirEdificio(p, e, novo))
    alvo = next(x for x in e.pavimentos if x.nome == "Tipo")
    assert alvo.temperatura == (20.0, 10.0)
    pilha.undo()
    assert alvo.temperatura is None and alvo.retracao is None


def test_abre_com_os_valores_e_apagar_tira_a_acao(qtbot, janela):
    p, e, _j = janela
    e.pavimentos[1].temperatura, e.pavimentos[1].retracao = (20.0, 0.0), 15.0
    j = je.JanelaEdificio(e, projeto=p)
    qtbot.addWidget(j)
    assert not j.edificio_alterado()
    _por(j, "Tipo", "temp1_uniforme", "")
    assert j.edificio_alterado() and j.edificio().pavimentos[1].temperatura is None
    assert j.edificio().pavimentos[1].retracao == 15.0


def test_valor_invalido_trava_o_ok(janela):
    _p, _e, j = janela
    for texto in ("abc", "150"):
        _por(j, "Tipo", "temp1_uniforme", texto)
        assert not j.barra.botao_aplicar.isEnabled() and "Temperatura" in j.barra.motivo.text()
    _por(j, "Tipo", "retracao", "-5")
    _por(j, "Tipo", "temp1_uniforme", "20")
    assert not j.barra.botao_aplicar.isEnabled()                       # a retração se informa em módulo
    _por(j, "Tipo", "retracao", "5")
    assert j.barra.botao_aplicar.isEnabled()


def test_acompanha_pavimento_novo(janela):
    _p, e, j = janela
    _por(j, "Tipo", "temp1_uniforme", "20")
    antes = copy.copy(j.tabela.modelo.linhas)
    j.tabela.selectRow(0)
    j.adicionar_pavimento()
    j.abas.setCurrentIndex(0)
    j.abas.setCurrentWidget(j.tabela_temperatura.parentWidget())
    assert j.tabela_temperatura.modelo.rowCount() == len(antes) + 1
    com = [x.id for x in j.edificio().pavimentos if x.temperatura == (20.0, 0.0)]      # o nome pode seguir a sequência
    assert com == [e.pavimentos[1].id]
