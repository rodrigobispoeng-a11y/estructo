"""D.2B.3: aba contextual `Modificar | <tipo>` e barra de opções do comando ativo.

Oráculo: docs/interface/ACESSO-FERRAMENTAS.md 3.5 (aba aparece com seleção, some ao limpar, tipos
diferentes não têm aba própria) e 3.6 (barra só com comando ativo, unidades do projeto, Enter
aceita, Esc cancela).
"""
import pytest
from PySide6.QtCore import QItemSelectionModel, Qt

from estructo.modelo import Edificio, Material, Obra, Pavimento, Projeto, Secao
from estructo.unidades import KN_POR_TF
from estructo_ui.janela_principal import JanelaPrincipal

SEL = QItemSelectionModel.SelectionFlag


def _projeto(perfil="TQS") -> Projeto:
    from estructo.modelo import elementos as el
    e = Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                      Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)])
    # 22/11/2026: a lista de seções da barra vem do modelo; uma viga 20x60 no Tipo e um pilar 30x30
    e.pavimentos[1].vigas.append(el.Viga(nome="V1", b=0.20, h=0.60, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    p1 = el.Pilar("P1")
    p1.lances = [el.LancePilar(e.pavimentos[0].id, b=0.30, h=0.30)]
    e.pilares.append(p1)
    return Projeto(obra=Obra("X", autores=["A"]), perfil_unidades=perfil, edificios=[e],
                   materiais=[Material("C30", "concreto", 30.0)],
                   secoes=[Secao("V 20x60", "retangular", {"b": 0.20, "h": 0.60}),
                           Secao("P 30x30", "retangular", {"b": 0.30, "h": 0.30})])


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(_projeto())
    return j


def _selecionar(janela, *itens):
    modelo = janela.arvore.selectionModel()
    modelo.clearSelection()
    for item in itens:
        modelo.select(item.index(), SEL.Select)


def _pavimentos(janela):
    torre = janela.nos["Edifícios"].child(0)
    return torre, janela.pavimentos_do_edificio(torre)   # de cima para baixo


# --- aba contextual -------------------------------------------------------------------
def test_aba_contextual_aparece_com_selecao_e_some_ao_limpar(janela):
    janela.ribbon.setCurrentIndex(3)   # Modelo › Lajes
    _, (tipo, _terreo) = _pavimentos(janela)
    _selecionar(janela, tipo)
    assert janela.ribbon.nomes_das_abas()[-1] == "Modificar | Pavimento"
    # U.1 (28/11/2026): pavimento, edifício, material e seção mostram a aba à direita sem tirar a aba da etapa
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Lajes"
    janela.ribbon.setCurrentIndex(janela.ribbon.count() - 1)
    assert janela.barra_topo.ambiente.text() == "Modelo › Modificar | Pavimento"
    janela.arvore.selectionModel().clearSelection()
    assert "Modificar | Pavimento" not in janela.ribbon.nomes_das_abas()
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Lajes"   # volta aonde estava


def test_aba_contextual_por_tipo(janela):
    _selecionar(janela, janela.nos["Materiais"].child(0))
    assert janela.ribbon.nomes_das_abas()[-1] == "Modificar | Material"
    _selecionar(janela, janela.nos["Seções"].child(0), janela.nos["Seções"].child(1))
    assert janela.ribbon.nomes_das_abas()[-1] == "Modificar | Seção"
    torre, _ = _pavimentos(janela)
    _selecionar(janela, torre)
    assert janela.ribbon.nomes_das_abas()[-1] == "Modificar | Edifício"


def test_tipos_diferentes_ou_no_de_grupo_nao_tem_aba(janela):
    _selecionar(janela, janela.nos["Materiais"].child(0), janela.nos["Seções"].child(0))
    assert not any(n.startswith("Modificar") for n in janela.ribbon.nomes_das_abas())
    _selecionar(janela, janela.nos["Materiais"])
    assert not any(n.startswith("Modificar") for n in janela.ribbon.nomes_das_abas())


def test_aba_contextual_acompanha_troca_de_etapa(janela):
    _selecionar(janela, janela.nos["Materiais"].child(0))
    janela.trocar_etapa(7)
    assert janela.ribbon.nomes_das_abas()[-2:] == ["Ver", "Modificar | Material"]
    janela.arvore.selectionModel().clearSelection()
    assert janela.ribbon.nomes_das_abas()[-1] == "Ver"


def test_etapa_abre_nos_comandos_dela_com_o_edificio_selecionado(janela):
    """U.1 (28/11/2026): com o edifício selecionado (o normal depois de abrir o projeto), cada etapa abria em
    «Modificar | Edifício», que tem um botão só; agora abre na primeira aba da etapa e a contextual fica à direita."""
    torre, _ = _pavimentos(janela)
    _selecionar(janela, torre)
    from estructo_ui.ribbon import ETAPAS
    for etapa in ETAPAS:
        janela.trocar_etapa(etapa.numero)
        assert janela.ribbon.nomes_das_abas()[-1] == "Modificar | Edifício"
        assert janela.ribbon.currentIndex() == 0, etapa.nome
        assert not janela.ribbon.tabText(0).startswith("Modificar")


def test_elemento_selecionado_traz_a_aba_contextual_a_frente():
    """Pilar, viga, laje e os comandos de colocar continuam trazendo a aba à frente (como o Revit)."""
    from estructo_ui.ribbon import CONTEXTO_SEM_FRENTE, CONTEXTUAIS
    tipos = {c.tipo for c in CONTEXTUAIS}
    assert CONTEXTO_SEM_FRENTE <= tipos
    assert not {"pilar", "viga", "laje", "colocar_pilar"} & CONTEXTO_SEM_FRENTE


def test_tornar_pavimento_de_trabalho(janela):
    _, (tipo, terreo) = _pavimentos(janela)
    _selecionar(janela, terreo)
    janela.ribbon.botoes["pavimento.tornar_atual"].click()
    assert janela.pavimento_atual == janela.projeto.edificios[0].pavimentos[0].id
    assert janela.barra_topo.pavimento.currentText().startswith("Térreo")


def test_editar_pavimentos_pela_aba_contextual(janela, monkeypatch):
    chamadas = []
    monkeypatch.setattr(janela, "editar_edificio", lambda i=None: chamadas.append(i))
    _, (tipo, _) = _pavimentos(janela)
    _selecionar(janela, tipo)
    janela.ribbon.botoes["pavimento.editar"].click()
    assert chamadas == [janela.projeto.edificios[0].id]


# --- barra de opções ------------------------------------------------------------------
def test_barra_de_opcoes_so_com_comando_ativo(janela, qtbot):
    assert janela.barra_opcoes.isHidden()
    janela.ribbon.botoes["modelagem.viga"].click()
    barra = janela.barra_opcoes
    assert barra.isVisible() and barra.comando == "modelagem.viga"
    # J.2: captura no pilar (PLA-46); J.2g (MOD-17): b e h digitados, a seção do catálogo é opcional
    assert list(barra.campos) == ["secao", "b", "h", "dfs", "referencia", "carga", "captura"]
    secao = barra.campos["secao"]
    assert [secao.itemText(i) for i in range(secao.count())] == ["Pelas dimensões (b × h)", "V 20x60"]   # só as de viga do modelo
    # unidade de apresentação do projeto (perfil TQS): carga linear em tf/m, DFS em cm
    assert barra.campos["carga"].rotulo_unidade.text() == "tf/m"
    assert barra.campos["dfs"].rotulo_unidade.text() == "cm"


def test_enter_aceita_em_unidade_interna_e_guarda(janela, qtbot):
    janela.ribbon.botoes["modelagem.viga"].click()
    barra = janela.barra_opcoes
    barra.campos["carga"].editor.clear()
    qtbot.keyClicks(barra.campos["carga"].editor, "1,5")   # 1,5 tf/m
    with qtbot.waitSignal(barra.aceito) as sinal:
        qtbot.keyClick(barra.campos["carga"].editor, Qt.Key.Key_Return)
    comando, valores = sinal.args
    assert comando == "modelagem.viga"
    # oráculo: 1,5 tf/m × 9,80665 kN/tf = 14,709975 kN/m (ADR-0001)
    assert valores["carga"] == pytest.approx(1.5 * 9.80665)
    assert valores["secao"] == janela.projeto.secoes[0].id and valores["referencia"] == "eixo"
    assert "opções aceitas" in janela.lista_comandos.item(janela.lista_comandos.count() - 1).text()
    assert barra.ativo   # o comando continua para o próximo elemento, como no TQS
    # Esc cancela; ao voltar, os valores aceitos estão lá
    qtbot.keyClick(barra.campos["carga"].editor, Qt.Key.Key_Escape)
    assert not barra.ativo and barra.isHidden()
    janela.ribbon.botoes["modelagem.viga"].click()
    assert barra.campos["carga"].valor() == pytest.approx(1.5 * KN_POR_TF)


def test_campo_obrigatorio_recusa_enter(janela, qtbot):
    janela.ribbon.botoes["modelagem.laje"].click()
    barra = janela.barra_opcoes
    aceitos = []
    barra.aceito.connect(lambda *a: aceitos.append(a))
    barra.aceitar()
    assert aceitos == [] and "Corrija antes de continuar: h" in janela.statusBar().currentMessage()
    qtbot.keyClicks(barra.campos["h"].editor, "12")      # 12 cm
    barra.aceitar()
    assert aceitos and aceitos[0][1]["h"] == pytest.approx(0.12)


def test_esc_so_age_com_comando_ativo(janela, qtbot):
    assert not janela.atalho_cancelar.isEnabled()
    janela.ribbon.botoes["modelagem.pilar"].click()
    assert janela.atalho_cancelar.isEnabled()
    janela.barra_opcoes.cancelar()
    assert not janela.atalho_cancelar.isEnabled()
    assert "comando cancelado" in janela.statusBar().currentMessage()


def test_sem_projeto_nao_inicia(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.registro.executar("modelagem.viga")
    assert not j.barra_opcoes.ativo
    assert "Crie ou abra" in j.statusBar().currentMessage()


def test_perfil_si_mostra_kn(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(_projeto("SI"))
    j.registro.executar("modelagem.viga")
    assert j.barra_opcoes.campos["carga"].rotulo_unidade.text() == "kN/m"


def test_trocar_de_projeto_cancela_o_comando(janela):
    janela.registro.executar("modelagem.viga")
    assert janela.barra_opcoes.ativo
    janela.definir_projeto(_projeto("SI"))
    assert not janela.barra_opcoes.ativo and janela.barra_opcoes.isHidden()


def test_selecionar_elemento_ativa_a_aba_do_tipo(janela, qtbot):
    """PLA-43 (09/11/2026): selecionar pilar, viga ou laje (planta, 3D ou árvore) deixa ativa a aba do tipo."""
    from estructo_ui.janela_principal import ABA_DO_TIPO
    assert ABA_DO_TIPO == {"pilar": "Pilares", "viga": "Vigas", "laje": "Lajes"}
    janela.trocar_etapa(2)                                      # Modelo
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    janela.barra_opcoes.cancelar()                              # o pilar inserido fica selecionado
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Pilares"
    janela.mostrar_aba("Lajes")
    e = janela.projeto.edificios[0]
    janela._selecionar_do_3d({e.pilares[0].id})                 # clique no 3D ou na planta
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Pilares"
