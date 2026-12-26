"""B.6: inspector genérico a partir de descrição declarativa; seleção árvore ↔ inspector."""
import pytest
from PySide6.QtCore import QItemSelectionModel, Qt

from estructo.propriedades import (
    CALCULADO, ESCOLHA, NUMERO, TEXTO, VALOR_MISTO, DescricaoObjeto, Propriedade, valores_comuns,
)
from estructo_ui.entrada import MISTO, CampoNumerico
from estructo_ui.inspector import Inspector
from estructo_ui.janela_principal import JanelaPrincipal

# Descrição de teste (uma viga fictícia): só para exercitar o inspector, sem cálculo.
VIGA = DescricaoObjeto("Viga", "viga", (
    Propriedade("nome", "Nome"),
    Propriedade("b", "Largura (b)", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=0),
    Propriedade("h", "Altura (h)", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                minimo_inclusivo=False, casas=0),
    Propriedade("secao", "Seção", "Seção", CALCULADO,
                calcular=lambda o: f"{o['b'] * 100:.0f} × {o['h'] * 100:.0f} cm"),
    Propriedade("material", "Material", "Material", ESCOLHA, opcoes=(("C25", "C25"), ("C30", "C30"))),
))


def test_descricao_invalida_falha_alto():
    with pytest.raises(ValueError):
        Propriedade("x", "X", tipo=NUMERO)
    with pytest.raises(ValueError):
        Propriedade("x", "X", tipo=ESCOLHA)
    with pytest.raises(ValueError):
        Propriedade("x", "X", tipo=CALCULADO)
    with pytest.raises(ValueError):
        Propriedade("x", "X", tipo="data")


def test_grupos_na_ordem_da_descricao():
    assert VIGA.grupos() == ["Geral", "Seção", "Material"]


def test_valores_comuns_e_mistos():
    a = {"nome": "V1", "b": 0.2, "h": 0.6, "material": "C30"}
    b = {"nome": "V2", "b": 0.2, "h": 0.5, "material": "C30"}
    v = valores_comuns(VIGA, [a, b])
    assert v["b"] == 0.2 and v["material"] == "C30"
    assert v["nome"] is VALOR_MISTO and v["h"] is VALOR_MISTO and v["secao"] is VALOR_MISTO


@pytest.fixture
def inspector(qtbot):
    i = Inspector()
    qtbot.addWidget(i)
    i.show()
    return i


def test_monta_campos_pela_descricao(inspector):
    inspector.mostrar(VIGA, [{"nome": "V12", "b": 0.2, "h": 0.6, "material": "C30"}], "V12")
    assert inspector.titulo.text() == "V12"
    assert list(inspector.grupos) == ["Geral", "Seção", "Material"]
    assert isinstance(inspector.campos["b"], CampoNumerico)
    assert inspector.campos["b"].editor.text() == "20"
    assert inspector.campos["b"].rotulo_unidade.text() == "cm"
    assert inspector.campos["secao"].text() == "20 × 60 cm"
    assert not inspector.barra.botao_aplicar.isEnabled()


def test_aplicar_emite_so_o_alterado_em_unidade_interna(inspector, qtbot):
    inspector.mostrar(VIGA, [{"nome": "V12", "b": 0.2, "h": 0.6, "material": "C30"}], "V12")
    campo = inspector.campos["h"]
    campo.editor.clear()
    qtbot.keyClicks(campo.editor, "70")
    assert inspector.barra.botao_aplicar.isEnabled()
    with qtbot.waitSignal(inspector.aplicado) as sinal:
        inspector.barra.botao_aplicar.click()
    assert sinal.args[0] == pytest.approx({"h": 0.70})


def test_selecao_multipla_mostra_varios(inspector):
    inspector.mostrar(VIGA, [{"nome": "V1", "b": 0.2, "h": 0.6, "material": "C30"},
                             {"nome": "V2", "b": 0.2, "h": 0.5, "material": "C30"}], "")
    assert inspector.titulo.text() == "2 × Viga"
    assert inspector.campos["h"].editor.placeholderText() == MISTO
    assert inspector.campos["secao"].text() == MISTO
    assert inspector.campos["b"].editor.text() == "20"


def test_grupo_recolhe(inspector):
    inspector.mostrar(VIGA, [{"nome": "V1", "b": 0.2, "h": 0.6, "material": "C30"}], "V1")
    grupo = inspector.grupos["Seção"]
    grupo.botao.setChecked(False)
    assert not grupo.corpo.isVisible()


def test_texto_obrigatorio(inspector, qtbot):
    inspector.mostrar(VIGA, [{"nome": "V1", "b": 0.2, "h": 0.6, "material": "C30"}], "V1")
    nome = inspector.campos["nome"]
    nome.clear()
    qtbot.keyClicks(nome, "x")
    qtbot.keyClick(nome, Qt.Key.Key_Backspace)
    assert not nome.valido()
    assert not inspector.barra.botao_aplicar.isEnabled()


def _selecionar(janela, item):
    janela.arvore.selectionModel().select(item.index(), QItemSelectionModel.SelectionFlag.ClearAndSelect)


def test_arvore_e_inspector_sincronizados(qtbot):
    from estructo.modelo import Obra, Projeto
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    assert j.inspector.titulo.text() == "Nada selecionado"
    _selecionar(j, j.item_projeto)
    assert j.inspector.descricao is None                           # sem projeto: só orientação
    j.definir_projeto(Projeto(obra=Obra("Obra A")))
    _selecionar(j, j.item_projeto)
    assert j.inspector.descricao.tipo == "Projeto"
    nome = j.inspector.campos["obra"]
    nome.setText("Edifício Teste")   # keyClicks do QtTest só aceita ASCII
    nome.textEdited.emit("Edifício Teste")
    j.inspector.barra.botao_aplicar.click()
    assert j.projeto.obra.nome == "Edifício Teste"
    assert j.item_projeto.text() == "Edifício Teste"           # inspector → árvore
    assert "Edifício Teste *" in j.barra_topo.titulo.text()     # alterado, não salvo
    perfil = j.inspector.campos["perfil_unidades"]
    perfil.setCurrentIndex(perfil.findData("SI"))
    perfil.activated.emit(perfil.currentIndex())
    j.inspector.barra.botao_aplicar.click()
    assert j.unidades.text().startswith("Unidades: kN")
    assert j.projeto.revisao == 2
    assert not j.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    j.pilha_configuracoes.undo()                                     # desfaz por comando
    assert j.unidades.text().startswith("Unidades: tf")
    assert not j.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    j.pilha_configuracoes.undo()
    assert j.item_projeto.text() == "Obra A"
    _selecionar(j, j.item_projeto.child(2))
    assert j.inspector.titulo.text() == "Materiais" and j.inspector.descricao is None


def test_enter_aplica_e_campo_vazio_obrigatorio_impede(inspector, qtbot):
    """Pedido de 10/11/2026: alterar a dimensão + Enter aplica; com campo obrigatório vazio, o Enter não aplica."""
    inspector.mostrar(VIGA, [{"nome": "V12", "b": 0.2, "h": 0.6, "material": "C30"}], "V12")
    campo = inspector.campos["b"]
    campo.editor.clear()
    qtbot.keyClicks(campo.editor, "25")
    with qtbot.waitSignal(inspector.aplicado) as sinal:
        qtbot.keyClick(campo.editor, Qt.Key.Key_Return)
    assert sinal.args[0] == pytest.approx({"b": 0.25})
    emitidos = []
    inspector.aplicado.connect(emitidos.append)
    h = inspector.campos["h"]
    h.editor.clear()
    qtbot.keyClicks(h.editor, "x")                     # inválido (o vazio obrigatório também é)
    qtbot.keyClick(h.editor, Qt.Key.Key_Return)
    assert emitidos == []


def test_unidade_nao_encolhe_no_painel_estreito(inspector):
    """O "cm" ao lado da Dimensão b aparecia cortado ("m") com o painel estreito (10/11/2026)."""
    inspector.mostrar(VIGA, [{"nome": "V12", "b": 0.2, "h": 0.6, "material": "C30"}], "V12")
    inspector.resize(180, 400)
    rot = inspector.campos["b"].rotulo_unidade
    assert rot.minimumWidth() >= rot.fontMetrics().horizontalAdvance("cm")
