"""P.12e1c na tela: lançar o consolo com um clique na face, editar no painel e na janela, famílias e apagar.

Oráculo à mão (mesmo pórtico do teste do modelo): a face direita do P1 fica em x = 0,20; o consolo de 40 vai até x = 0,60.
"""
import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QGraphicsSimpleTextItem, QPushButton

from estructo.modelo import FamiliaConsolo
from estructo.modelo import comandos as cmd
from estructo_ui.janelas.consolo import JanelaConsolo, JanelaFamilias
from tests.test_apoio_viga_pre5a import vao
from tests.test_peca_pre_moldada_tela_pre4 import _janela_com


def _na_cobertura(j, e):
    j.definir_arranjo("Só planta")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(e.pavimentos[1].id))
    return j.abas_centrais.currentWidget().plantas["Planta"]


def _lancar(j, e, planta, ponto, rebaixo=0.61):
    def responder(consolo, edificio, pavimento):
        d = JanelaConsolo(consolo, edificio, pavimento, j)
        d.rebaixo.setValue(rebaixo * 100)
        assert d.barra.botao_aplicar.isEnabled(), d.barra.motivo.text()
        return d.consolo(), d.familia()
    j.perguntar_consolo = responder
    j.registro.executar("vigas.consolo")
    planta.ponto_escolhido(ponto)


def test_lancar_escolher_editar_e_apagar(qtbot):
    p, e, _v = vao(0.0)
    j = _janela_com(qtbot, p)
    planta = _na_cobertura(j, e)
    pav = e.pavimentos[1]
    _lancar(j, e, planta, (4.0, 3.0))                              # longe de tudo: nada
    assert not pav.consolos
    planta.ponto_escolhido((0.21, 0.01))
    c, = pav.consolos
    f, = e.familias_consolo
    assert (c.nome, f.nome, c.familia_id, c.rebaixo) == ("C1", "CS1", f.id, 0.61)
    textos = [i.text() for i in planta.itens_desenho[c.id] if isinstance(i, QGraphicsSimpleTextItem)]
    assert textos == ["C1"]                                         # só o nome (Eng. Rodrigo, 26/12/2026)
    caixa = planta.itens_desenho[c.id][0].path().boundingRect()
    assert (caixa.left(), caixa.right(), caixa.height()) == pytest.approx((0.2, 0.6, 0.4))
    # o segundo repete a família e o nível
    _lancar(j, e, planta, (7.79, 0.0))
    assert len(e.familias_consolo) == 1 and pav.consolos[1].familia_id == f.id
    # painel
    j._selecionar_do_3d(frozenset({c.id}))
    assert j.inspector.objetos[0].get("dono") == "P1"
    # famílias: mudar o comprimento muda os dois na planta
    d = JanelaFamilias(e, j)
    assert d.tabela.item(0, d.tabela.columnCount() - 1).text() == "2"
    d.tabela.selectRow(0)
    assert not d.botao_apagar.isEnabled()
    d.tabela.item(0, 2).setText("50")
    assert j._executar_dominio(d.diferenca())
    assert planta.itens_desenho[c.id][0].path().boundingRect().right() == pytest.approx(0.7)
    # mover o pilar leva o consolo na planta
    assert j._executar_dominio(cmd.mover(e, [e.pilares[0].id], 0.0, 1.0))
    assert planta.itens_desenho[c.id][0].path().boundingRect().center().y() == pytest.approx(1.0)
    j._selecionar_do_3d(frozenset({c.id}))
    assert j.apagar_selecao()
    assert [x.nome for x in pav.consolos] == ["C2"]


def test_janela_avisa_a_familia_compartilhada_e_o_nome_repetido(qtbot):
    p, e, _v = vao(0.0)
    j = _janela_com(qtbot, p)
    planta = _na_cobertura(j, e)
    _lancar(j, e, planta, (0.21, 0.0))
    _lancar(j, e, planta, (7.79, 0.0))
    d = JanelaConsolo(e.pavimentos[1].consolos[1], e, e.pavimentos[1], j)
    qtbot.addWidget(d)
    assert "vale também" not in d.previa.text()
    d.campos["b"].setValue(30.0)
    assert "vale também para 1 consolo" in d.previa.text()
    d.nome.setText("C1")
    assert not d.barra.botao_aplicar.isEnabled() and "Já existe" in d.barra.motivo.text()


def test_tabela_de_familias_cria_e_apaga(qtbot):
    p, e, _v = vao(0.0)
    j = _janela_com(qtbot, p)
    assert j._executar_dominio(cmd.criar(e, FamiliaConsolo("CS1")))
    d = JanelaFamilias(e, j)
    qtbot.addWidget(d)
    d.nova()
    d.tabela.item(1, 1).setText("x")
    assert not d.barra.botao_aplicar.isEnabled()
    d.tabela.item(1, 1).setText("35,5")
    d.tabela.selectRow(0)
    d.apagar()
    assert j._executar_dominio(d.diferenca())
    assert [(f.nome, f.b) for f in e.familias_consolo] == [("CS2", 0.355)]


def test_criar_consolo_pela_consistencia(qtbot):
    """PRE.5b: o botão cria os consolos dos dois pilares, a planta os desenha e o desfazer os tira."""
    from estructo.modelo import apoios_pre_moldados as ap
    p, e, _v = vao(0.0)
    j = _janela_com(qtbot, p)
    j.mostrar_janela_consistencia()
    jc = j.janela_consistencia
    jc.lista.setCurrentRow(next(i for i in range(jc.lista.count()) if "V1" in jc.lista.item(i).text()))
    jc.em_todos.setChecked(True)
    next(b for b in jc.faixa_correcoes.findChildren(QPushButton) if b.text() == ap.CONSOLO).click()
    assert len(e.pavimentos[1].consolos) == 2 and not ap.pendencias(e)
    j.pilha_desfazer.undo()
    assert not e.pavimentos[1].consolos and not e.familias_consolo
    jc.close()
