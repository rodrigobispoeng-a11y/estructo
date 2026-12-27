"""Revisão das telas (26/12/2026): a janela aberta e fechada no OK sem editar devolve a mesma carga. Oráculo: a própria
carga de entrada (nada foi digitado, nada pode mudar)."""
from __future__ import annotations

import copy

import pytest

from estructo.cargas import alvenarias as alv
from estructo.cargas import reservatorios as rs
from estructo.modelo import cargas_internas as ci
from estructo.modelo import elementos as el
from estructo_ui.entrada import CampoNumerico
from tests.test_cargas_editaveis_23_11 import _com_cargas, _fechar
from tests.test_cortes_edicao import _janela

REGIAO = [(1.0, 0.5), (3.0, 0.5), (3.0, 1.5), (1.0, 1.5)]


def _da_laje(qtbot, cargas):
    from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
    laje = el.Laje("L1", contorno=[(0, 0), (4, 0), (4, 2.5), (0, 2.5)], cargas=copy.deepcopy(cargas))
    j = JanelaCargasElemento(laje, "Laje", "TQS")
    qtbot.addWidget(j)
    return j


def test_cargas_da_laje_guardam_a_regiao(qtbot):
    """Antes, o OK espalhava pela laje inteira a carga lançada só num polígono."""
    cargas = [el.CargaAplicada("Permanente", 1.0, "piso"), el.CargaAplicada("Variável", 5.0, "equipamento", regiao=list(REGIAO))]
    j = _da_laje(qtbot, cargas)
    assert j.cargas() == cargas
    assert "região" in j.tabela.item(1, 3).toolTip() and not j.tabela.item(0, 3).toolTip()
    j.tabela.selectRow(0)
    j.remover()                                                 # a região acompanha a linha dela
    assert j.cargas() == cargas[1:]
    j.adicionar("Permanente", 2.0)
    assert [c.regiao for c in j.cargas()] == [REGIAO, None]


def test_cobertura_so_com_sobrecarga_nao_ganha_telhado(qtbot):
    from estructo_ui.janelas.cobertura import JanelaCobertura
    carga = el.CargaCobertura(pontos=el.retangulo_cobertura((0, 0), (4, 2.5)), permanente=0.0, variavel=0.25)
    j = JanelaCobertura(carga, None, "TQS")
    qtbot.addWidget(j)
    c = j.carga()
    assert (c.composicao, c.permanente, c.variavel) == ("", 0.0, 0.25)


def test_carga_por_area_guarda_o_valor_exato(qtbot):
    """1,5 kN/m² = 0,15296 tf/m², mostrado como 0,153."""
    from estructo_ui.janelas.carga_area import JanelaCargaArea
    atual = el.CargaAplicada("Variável", 1.5, "uso")
    j = JanelaCargaArea(None, "TQS", None, "t", "", atual, True)
    qtbot.addWidget(j)
    assert j.valor.text() == "0,153" and j.carga()[1] == 1.5
    j.valor.setText("0,2")
    assert j.carga()[1] == pytest.approx(0.2 * 9.80665, rel=1e-12)


def test_carga_linear_guarda_o_valor_e_a_origem(qtbot):
    from estructo_ui.janelas.carga_linear import JanelaCargaLinear

    def abrir(atual, editando=True):
        j = JanelaCargaLinear(None, "TQS", None, "t", "", atual, editando)
        qtbot.addWidget(j)
        return j
    origem = {"tabela": "codigo", "codigo": "X", "descricao": "guarda-corpo"}
    atual = el.CargaLinearLaje([(0, 0), (1, 0)], "Variável", 1.5, "guarda-corpo", origem)
    j = abrir(atual)
    assert j.carga()[:4] == ("Variável", 1.5, "guarda-corpo", origem)
    j.valor.setText("0,2")                                      # outro valor: já não é a carga da biblioteca
    assert j.carga()[1] == pytest.approx(0.2 * 9.80665, rel=1e-12) and j.carga()[3] is None
    assert abrir(atual, editando=False).carga()[3] is None      # lançamento novo com o último valor
    # parede: a altura com mais de duas casas fica
    codigo = alv.paredes_disponiveis()[0].codigo
    q = alv.carga_linear(codigo, 2.675)
    parede = el.CargaLinearLaje([(0, 0), (1, 0)], "Permanente", q, alv.descricao(codigo, 2.675), alv.origem(codigo, 2.675))
    dados = abrir(parede).carga()
    assert (dados[1], dados[3]) == (q, parede.origem)


def test_reservatorio_digitado_guarda_as_medidas(qtbot):
    from estructo_ui.janelas.reservatorio import JanelaReservatorio
    carga = el.CargaReservatorio(modelo="", capacidade=1234.5, diametro=1.525, altura=0.875)
    j = JanelaReservatorio(carga, None, "TQS")
    qtbot.addWidget(j)
    c = j.carga()
    assert (c.capacidade, c.diametro, c.altura) == (1234.5, 1.525, 0.875)
    j.diametro.setText("1,60")
    assert (j.carga().diametro, j.carga().altura) == (1.6, 0.875)
    j.modelo.setCurrentIndex(j.modelo.findData("FTL5000"))
    r = rs.POR_CODIGO["FTL5000"]
    j.modelo.setCurrentIndex(j.modelo.findData(""))
    assert (j.carga().capacidade, j.carga().diametro) == (r.capacidade, r.diametro_base)


def test_editar_so_a_descricao_da_area_mantem_a_origem(qtbot, monkeypatch):
    """O caminho inteiro: dois cliques, a janela real, só a descrição muda."""
    from PySide6.QtWidgets import QDialog
    from estructo_ui.janelas.carga_area import JanelaCargaArea
    janela, _planta, ed, tipo = _janela(qtbot)
    laje, _viga = _com_cargas(janela, ed, tipo)
    origem = {"tabela": "codigo", "codigo": "P1", "descricao": "piso"}
    laje.cargas[0].valor, laje.cargas[0].origem = 1.5, dict(origem)

    def ok(self):
        self.descricao.setText("piso da sala")
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(JanelaCargaArea, "exec", ok)
    assert janela.editar_carga_interna(ci.ids_da_laje(laje)[0])
    c = laje.cargas[0]
    assert (c.valor, c.origem, c.descricao) == (1.5, origem, "piso da sala")
    _fechar(janela)


def test_pilares_poligonal_e_retangular_juntos_nao_abrem_alterados(qtbot):
    """b e h ficam travados e vazios; vazio não é alteração."""
    from estructo_ui.inspector import Inspector
    from estructo_ui.janelas.elementos import AtributosPilar, descricao_pilar
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    a, b = ed.pilares[:2]
    pav = a.lances[0].pavimento_id
    a.lances[0].poligono = [(0, 0), (0.3, 0), (0, 0.3)]
    objetos = [AtributosPilar(ed, a, pav), AtributosPilar(ed, b, pav)]
    painel = Inspector()
    qtbot.addWidget(painel)
    painel.mostrar(descricao_pilar(ed, objetos), objetos, "2")
    assert isinstance(painel.campos["b"], CampoNumerico) and painel.alteracoes() == {}
