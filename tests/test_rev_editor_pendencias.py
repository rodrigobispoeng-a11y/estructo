"""REV (26/12/2026), editor de armaduras: o clique e o número que esperavam por um comando não passam para o seguinte."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QKeyEvent

from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import Ferro
from estructo_ui.desenho2d.documento_vista import VistaDocumento


def _doc():
    ferros = [dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, y), (2.0, y)], marca=k), id=f"F{k}")
              for k, y in ((1, 0.0), (2, 0.5))]
    return dd.DocumentoDesenho(tipo="armadura_viga", nome="D", escala=50, objetos=ferros,
                               niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(221, "Textos")])


@pytest.fixture
def v(qtbot):
    w = VistaDocumento(_doc())
    qtbot.addWidget(w)
    w.resize(800, 600)
    w.show()
    w.enquadrar()
    return w


def _pix(v, p):
    return QPointF(v.canvas.mapFromScene(QPointF(*p)))


def _tecla(v, texto):
    v.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_5, Qt.KeyboardModifier.NoModifier, texto))


def _prender(v):
    """Clique sem arrasto na ponta esquerda do F1: ela anda com o cursor até o segundo clique."""
    v.selecionar(["F1"])
    p = _pix(v, (0.0, 0.0))
    v.clique_esquerdo(p)
    v.soltar_esquerdo(p)
    assert v._grip_preso


def _pontos(v, ident="F1"):
    return next(o for o in v.doc.objetos if o.id == ident).ferro.pontos


@pytest.mark.parametrize("ligar", [
    lambda v: v.iniciar_ferramenta("Linha"),
    lambda v: v.escolher_antes("Clique no ferro", lambda: None, so_ferro=True),
    lambda v: v.ativar_selecionar(),
    lambda v: v.abrir(_doc()),
])
def test_ponta_presa_ao_cursor_e_largada_pelo_comando_seguinte(v, ligar):
    """O clique dado para o comando novo mudava a ponta do ferro que tinha ficado presa."""
    _prender(v)
    ligar(v)
    assert not v._grip_preso
    p = _pix(v, (0.6, 0.25))
    v.clique_esquerdo(p)
    v.soltar_esquerdo(p)
    assert _pontos(v) == [(0.0, 0.0), (2.0, 0.0)]


def test_desfazer_larga_a_ponta_presa(v):
    v.selecionar(["F2"])
    from estructo.desenho import comandos_documento as cd
    assert v.comando(cd.apagar_e_renumerar)
    _prender(v)
    assert v.desfazer() and not v._grip_preso


def test_numero_comecado_nao_passa_para_o_comando_seguinte(v):
    """«12», clique no ponto e o comando de novo com «5» aplicava 125."""
    v.selecionar(["F1"])
    assert v.iniciar_ferramenta("Mover ponta")
    v.clicar_ponto((0.0, 0.0))
    assert v.ferramenta is not None and v.ferramenta.pontos
    _tecla(v, "1")
    _tecla(v, "2")
    assert v._valor_na_ferramenta == "12"
    v.clicar_ponto((-0.3, 0.0))
    assert v._valor_na_ferramenta == ""
    v.iniciar_ferramenta("Mover ponta")
    v._valor_na_ferramenta = "12"
    v.ativar_selecionar()
    assert v._valor_na_ferramenta == ""


class _Editor:
    """O bastante da janela do editor para a edição das faixas."""

    def __new__(cls, vista):
        from PySide6.QtWidgets import QLabel

        from estructo_ui.folha.edicao_laje import EdicaoLaje

        class E(EdicaoLaje):
            def __init__(self):
                self.vista, self.mensagem = vista, QLabel()
                self.ribbon = type("R", (), {"botoes": {}})()
                self.cliques = []

            def puncao_no_ponto(self, ponto):
                self.cliques.append(ponto)
        e = E()
        e._iniciar_laje()
        return e


@pytest.mark.parametrize("largar", [
    lambda v: (v.iniciar_ferramenta("Linha"), v.ativar_selecionar()),
    lambda v: v.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)),
    lambda v: v.abrir(_doc()),
])
def test_puncao_e_faixas_nao_esperam_depois_de_outro_comando(v, largar):
    """O clique depois de Esc ou de outra ferramenta ainda abria a punção, ou cortava a faixa."""
    e = _Editor(v)
    e.ferramenta_puncao()
    assert e._faixa_modo == "puncao_pilar"
    largar(v)
    v.clique_esquerdo(_pix(v, (0.6, 0.25)))
    assert e.cliques == [] and e._faixa_modo == ""
    e.ferramenta_puncao()
    v.clique_esquerdo(_pix(v, (0.6, 0.25)))
    assert len(e.cliques) == 1


# --- a janela do detalhe e as propriedades ----------------------------------------------------------------------------
def _janela(qtbot, doc):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    j = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(j)
    return j


@pytest.mark.parametrize("pedir, nome", [
    (lambda j: j.igualar_similares(), "igualar_pedido"),
    (lambda j: j.salvar_e_verificar(), "verificar_pedido"),
    (lambda j: j.arquivo_salvar(), "reabrir_pedido"),
    (lambda j: j.arquivo_novo(), "novo_pedido"),
])
def test_gravacao_recusada_esquece_o_pedido(qtbot, monkeypatch, pedir, nome):
    """Com a armadura abaixo da calculada e «Não» na pergunta, o pedido ficava armado: o OK seguinte igualava, verificava
    ou abria um desenho novo sem ninguém pedir."""
    from estructo.aplicacoes import conferencia_armadura as conf
    from estructo.desenho import comandos_documento as cd
    j = _janela(qtbot, _doc())
    j.vista.selecionar(["F2"])
    assert j.vista.comando(cd.apagar_e_renumerar) and j.alterado()
    monkeypatch.setattr(conf, "avisos", lambda _c: ["V1: falta aço"])
    j.confirmar = lambda _t: False
    j.perguntar_novo = lambda: {"nome": "X"}
    j.perguntar_salvar_mudancas = lambda: "sim"
    pedir(j)
    assert not getattr(j, nome) and j.alterado() and "Não foi gravado" in j.mensagem.text()


def test_objetos_de_niveis_diferentes_deixam_o_nivel_em_branco(qtbot):
    """Mostrava o primeiro nível da lista, e escolher justamente ele não fazia nada."""
    doc = _doc()
    doc.objetos[1].nivel = 221
    j = _janela(qtbot, doc)
    j.vista.selecionar(["F1", "F2"])
    combo = j.propriedades.campos["nivel"]
    assert combo.currentData() is None
    combo.setCurrentIndex(combo.findData(220))
    assert {o.nivel for o in j.vista.doc.objetos} == {220}


def test_sair_do_campo_sem_mexer_nao_grava(qtbot):
    doc = _doc()
    doc.objetos[0].ferro.espacamento_chamada = 0.1333
    j = _janela(qtbot, doc)
    j.vista.selecionar(["F1"])
    campo = j.propriedades.campos["espacamento_chamada"]
    campo.editingFinished.emit()
    assert not j.alterado()
    campo.setValue(15.0)
    campo.editingFinished.emit()
    assert next(o for o in j.vista.doc.objetos if o.id == "F1").ferro.espacamento_chamada == pytest.approx(0.15)


# --- a aba da folha ---------------------------------------------------------------------------------------------------
def test_inserir_na_folha_escolhe_so_o_desenho_novo_e_descartar_nao_desfaz_acao_alheia(qtbot, tmp_path):
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    from tests.test_folha_navegacao_25_11 import _janela_com_folha
    j, ed = _janela_com_folha(qtbot, tmp_path)
    assert j._executar_dominio(cm.alterar(ed, ed.documentos[0].id, nome="Antes")) and ed.documentos[0].nome == "Antes"
    aba = j.abrir_folha(ed.id, ed.folhas[0].id)
    for doc in ed.documentos:
        aba.documentos.setCurrentIndex(aba.documentos.findData(doc.id))
        assert aba.inserir_documento()
        assert aba.vista.selecionadas == [aba.vista.selecionada] == [ed.vistas_folha[-1].id]
    # Ctrl+Z na última e outra ação, de fora da folha, no lugar dela: «Descartar» não pode desfazer a de fora
    pilha = j.pilha_desfazer
    pilha.undo()
    assert j._executar_dominio(cm.alterar(ed, ed.documentos[0].id, nome="Fora da folha"))
    assert aba.alteracoes_feitas() == 1
    assert aba.descartar_alteracoes() == 0 and ed.documentos[0].nome == "Fora da folha" and len(ed.vistas_folha) == 1
    # a vista que volta ao mesmo lugar não é ação da folha: a do topo é a de fora
    v = ed.vistas_folha[0]
    assert aba.vista.executar(fl.alterar_vista(ed, v.id, escala=v.escala))
    assert aba.descartar_alteracoes() == 0 and ed.documentos[0].nome == "Fora da folha"


def test_estribo_da_viga_nao_se_duplica_nem_se_junta_como_barra(qtbot):
    """«Duplicar» num estribo virava pedido de uma barra longitudinal embaixo, com o comprimento do estribo."""
    from estructo_ui.janela_principal import JanelaPrincipal
    from test_editor_nao_fecha_25_11 import _de_cima, _editor
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    _ed, _v, _d, e = _editor(j, qtbot)
    pedidos = []
    e.pedir_ao_modelo = lambda: pedidos.append(e.juntar_pedido)
    estribo = next(o for o in e.vista.doc.objetos if o.ferro is not None and o.ferro.uso == "estribo")
    barra = _de_cima(e.vista.doc)[0]
    assert not e.duplicar_ferro(estribo.id) and not e.ferros_juntados("juntar", [barra.id, estribo.id])
    assert pedidos == [] and "longitudinais" in e.mensagem.text()
    e.duplicar_na_camada = False
    xs = [p[0] for p in barra.ferro.pontos]
    assert e.duplicar_ferro(barra.id)
    assert pedidos[0]["face"] == "superior" and pedidos[0]["a"] == pytest.approx([min(xs), max(xs), barra.ferro.bitola], abs=1e-4)
