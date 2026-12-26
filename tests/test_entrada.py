"""B.5: componentes de entrada (pytest-qt)."""
import pytest
from PySide6.QtCore import Qt

from estructo_ui.entrada import (
    MISTO, NAO_DEFINIDO, VALOR_MISTO, BarraAplicarCancelar, CampoEscolha, CampoNumerico, Coluna, TabelaEditavel,
)


def _campo(qtbot, *a, **k):
    c = CampoNumerico(*a, **k)
    qtbot.addWidget(c)
    c.show()
    return c


def test_mostra_em_tf_e_guarda_em_kn(qtbot):
    # 98,0665 kN = 10 tf
    c = _campo(qtbot, "forca", 98.0665)
    assert c.rotulo_unidade.text() == "tf"
    assert c.editor.text() == "10,00"
    qtbot.keyClicks(c.editor, "")
    c.editor.clear()
    qtbot.keyClicks(c.editor, "2,5")
    assert c.valor() == pytest.approx(2.5 * 9.80665)


def test_secao_em_cm_guardada_em_m(qtbot):
    c = _campo(qtbot, "dimensao_secao", 0.20, casas=1)
    assert (c.editor.text(), c.rotulo_unidade.text()) == ("20,0", "cm")
    c.editor.clear()
    qtbot.keyClicks(c.editor, "60")
    assert c.valor() == pytest.approx(0.60)


def test_troca_de_unidade_mantem_valor_interno(qtbot):
    c = _campo(qtbot, "forca", 9.80665)
    c.definir_unidade("kN")
    assert c.editor.text() == "9,81"
    assert c.valor() == pytest.approx(9.80665)


def test_invalido_mostra_icone_e_texto(qtbot):
    c = _campo(qtbot, "dimensao_secao", 0.2, minimo=0.0, minimo_inclusivo=False)
    c.editor.clear()
    qtbot.keyClicks(c.editor, "-5")
    assert not c.valido()
    assert c.editor.property("estado") == "invalido"
    assert c.mensagem.isVisible()
    assert c.mensagem.simbolo.pixmap() is not None and not c.mensagem.simbolo.pixmap().isNull()
    assert "deve ser > 0,00 cm" in c.mensagem.texto.text()
    assert c.valor() == pytest.approx(0.2)  # valor inválido não entra
    c.editor.clear()
    qtbot.keyClicks(c.editor, "abc")
    assert "digite um número" in c.mensagem.texto.text()
    c.editor.clear()
    qtbot.keyClicks(c.editor, "25")
    assert c.valido() and not c.mensagem.isVisible()


def test_maximo_e_validacao_extra(qtbot):
    c = _campo(qtbot, "resistencia", 30.0, maximo=90.0,
               validar=lambda v: None if v >= 20 else "fck mínimo 20 MPa (NBR 6118, tabela 7.1).")
    c.editor.clear()
    qtbot.keyClicks(c.editor, "100")
    assert "≤ 90,00 MPa" in c.mensagem.texto.text()
    c.editor.clear()
    qtbot.keyClicks(c.editor, "15")
    assert "fck mínimo" in c.mensagem.texto.text()


def test_obrigatorio_vazio(qtbot):
    c = _campo(qtbot, "comprimento", 3.0)
    c.editor.clear()
    qtbot.keyClicks(c.editor, "1")
    qtbot.keyClick(c.editor, Qt.Key.Key_Backspace)
    assert not c.valido()
    assert c.mensagem.texto.text() == "Campo obrigatório."


def test_valor_misto(qtbot):
    c = _campo(qtbot, "dimensao_secao", VALOR_MISTO)
    assert c.editor.text() == "" and c.editor.placeholderText() == MISTO
    assert c.valido() and not c.alterado()
    qtbot.keyClicks(c.editor, "30")
    assert c.valor() == pytest.approx(0.30)
    assert c.alterado()


def test_escolha_com_misto(qtbot):
    e = CampoEscolha([("C25", "C25"), ("C30", "C30")], VALOR_MISTO)
    qtbot.addWidget(e)
    assert e.currentText() == MISTO and e.valor() is VALOR_MISTO and not e.alterado()
    e.setCurrentIndex(e.findData("C30"))
    e.activated.emit(e.currentIndex())
    assert e.valor() == "C30" and e.findText(MISTO) < 0 and e.alterado()
    with pytest.raises(ValueError):
        e.definir_valor("C99", estrito=True)
    e.definir_valor("C99")
    assert e.currentText() == "(C99 fora das opções)" and e.valor() is VALOR_MISTO
    e.definir_valor(None)
    assert e.currentText() == NAO_DEFINIDO and not e.alterado()
    e.definir_valor("C25")
    assert e.count() == 2


def test_aplicar_so_com_tudo_valido_e_alterado(qtbot):
    b = _campo(qtbot, "dimensao_secao", 0.2, minimo=0.0, minimo_inclusivo=False)
    h = _campo(qtbot, "dimensao_secao", 0.6, minimo=0.0, minimo_inclusivo=False)
    barra = BarraAplicarCancelar([b, h])
    qtbot.addWidget(barra)
    assert not barra.botao_aplicar.isEnabled() and barra.motivo.text() == "Nada alterado"
    b.editor.clear()
    qtbot.keyClicks(b.editor, "25")
    assert barra.botao_aplicar.isEnabled()
    h.editor.clear()
    qtbot.keyClicks(h.editor, "0")
    assert not barra.botao_aplicar.isEnabled()
    assert "1 campo(s) inválido(s)" in barra.motivo.text()
    with qtbot.waitSignal(barra.cancelar):
        barra.botao_cancelar.click()


COLUNAS = [
    Coluna("nome", "Pavimento"),
    Coluna("cota", "Cota", grandeza="comprimento"),
    Coluna("altura", "Altura", grandeza="comprimento", minimo=0.5, maximo=10.0),
    Coluna("tipo", "Tipo", opcoes=("Tipo", "Térreo", "Cobertura")),
]


def test_tabela_mostra_unidade_no_cabecalho_e_converte(qtbot):
    t = TabelaEditavel(COLUNAS, [{"nome": "Térreo", "cota": 0.0, "altura": 3.0, "tipo": "Térreo"}])
    qtbot.addWidget(t)
    m = t.modelo
    assert m.headerData(1, Qt.Orientation.Horizontal) == "Cota (m)"
    assert m.data(m.index(0, 2)) == "3,00"
    assert m.setData(m.index(0, 2), "2,8")
    assert m.linhas[0]["altura"] == pytest.approx(2.8)
    assert t.valido() and t.alterado()


def test_tabela_celula_invalida_com_icone_e_dica(qtbot):
    t = TabelaEditavel(COLUNAS, [{"nome": "Tipo 1", "cota": 3.0, "altura": 3.0, "tipo": "Tipo"}])
    qtbot.addWidget(t)
    m = t.modelo
    m.setData(m.index(0, 2), "0,1")
    assert not t.valido()
    assert "mínimo 0,50 m" in m.data(m.index(0, 2), Qt.ItemDataRole.ToolTipRole)
    assert m.data(m.index(0, 2), Qt.ItemDataRole.DecorationRole) is not None
    m.setData(m.index(0, 1), "x")
    assert m.data(m.index(0, 1)) == "x"  # texto inválido fica para corrigir
    m.setData(m.index(0, 3), "Garagem")
    assert len(m.erros) == 3
    m.setData(m.index(0, 2), "3")
    m.setData(m.index(0, 1), "3")
    m.setData(m.index(0, 3), "Cobertura")
    assert t.valido()


def test_tabela_adicionar_e_remover_linha_reindexa_erros(qtbot):
    t = TabelaEditavel(COLUNAS, [{"nome": "A"}, {"nome": "B"}])
    m = t.modelo
    m.setData(m.index(1, 1), "x")
    m.remover_linha(0)
    assert m.rowCount() == 1 and (0, 1) in m.erros
    m.adicionar_linha({"nome": "C"})
    assert m.rowCount() == 2


def test_redigitar_o_valor_exibido_nao_e_alteracao(qtbot):
    # 10 kN aparece como 1,02 tf; digitar 1,02 de novo não pode mudar o valor guardado
    c = _campo(qtbot, "forca", 10.0)
    assert c.editor.text() == "1,02"
    c.editor.clear()
    qtbot.keyClicks(c.editor, "1,02")
    assert not c.alterado()
    c.editor.clear()
    qtbot.keyClicks(c.editor, "1,03")
    assert c.alterado()


def test_numero_ambiguo_no_campo(qtbot):
    c = _campo(qtbot, "comprimento", 3.0)
    c.editor.clear()
    qtbot.keyClicks(c.editor, "1.500")
    assert not c.valido()
    assert "ambíguo" in c.mensagem.texto.text()


def test_misto_apagado_volta_a_misto(qtbot):
    c = _campo(qtbot, "dimensao_secao", VALOR_MISTO)
    qtbot.keyClicks(c.editor, "3")
    qtbot.keyClick(c.editor, Qt.Key.Key_Backspace)
    assert c.valido() and c.valor() is VALOR_MISTO and c.editor.placeholderText() == MISTO


def test_tabela_celula_vazia_e_redigitar(qtbot):
    t = TabelaEditavel(COLUNAS, [{"nome": "A", "cota": 10.0 / 3, "altura": 3.0}])
    m = t.modelo
    m.setData(m.index(0, 1), m.data(m.index(0, 1)))   # redigita "3,33"
    assert not t.alterado()
    m.setData(m.index(0, 1), "")
    assert t.valido() and m.linhas[0]["cota"] is None
    obrig = TabelaEditavel([Coluna("x", "X", grandeza="comprimento", obrigatorio=True)], [{"x": 1.0}])
    obrig.modelo.setData(obrig.modelo.index(0, 0), "")
    assert not obrig.valido()
