"""D.2K: pilar e viga no painel Propriedades (MOD-02). Teste de tela, sem cálculo."""
import pytest

from estructo.modelo import Edificio, Material, Obra, Pavimento, Projeto, Secao
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas import elementos as jel


def _projeto() -> Projeto:
    e = Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
        Pavimento("Cobertura", 26.04, 3.0, "Cobertura")])
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[e], materiais=[Material("C30", "concreto", 30.0)],
                   secoes=[Secao("P 30x30", "retangular", {"b": 0.30, "h": 0.30})])


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(_projeto())
    return j


def _digitar(qtbot, campo, texto):
    campo.editor.clear()
    qtbot.keyClicks(campo.editor, texto)


def _escolher(campo, dado):
    campo.setCurrentIndex(campo.findData(dado))
    campo.activated.emit(campo.currentIndex())


def test_novo_pilar_nasce_embaixo_e_morre_abaixo_da_cobertura():
    p = _projeto()
    e = p.edificios[0]
    pilar = jel.novo_pilar(e)
    assert pilar.nome == "P1"
    # D-590: chega à Cobertura; os lances ficam nas plantas a que chegam (Tipo e Cobertura)
    assert pilar.morre_pavimento_id == e.pavimentos[2].id
    assert [lc.pavimento_id for lc in pilar.lances] == [e.pavimentos[1].id, e.pavimentos[2].id]
    e.pilares.append(pilar)
    assert jel.novo_pilar(e).nome == "P2"


def test_enter_no_comando_pilar_cria_pelos_dados_e_abre_no_painel(janela):
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    e = janela.projeto.edificios[0]
    assert [p.nome for p in e.pilares] == ["P1"]
    # 22/11/2026: sem pilar no edifício, a lista da barra vem vazia e vale a seção padrão do pilar (20 × 40)
    assert (e.pilares[0].lances[0].b, e.pilares[0].lances[0].h) == (0.20, 0.40)
    assert "P1 inserido pelos dados" in janela.lista_comandos.item(janela.lista_comandos.count() - 1).text()
    pasta = janela.nos["Edifícios"].child(0).child(1)                              # Pilares
    assert pasta.text() == "Pilares" and pasta.child(0).text() == "P1"
    assert janela.inspector.titulo.text() == "P1"
    assert list(janela.inspector.grupos) == ["Identificação", "Seção", "Plantas", "Modelo", "Grelha", "Pórtico", "Detalhamento"]
    # D.2R: enquanto o comando corre fica "Modificar | Colocar pilar"; ao encerrar, a aba do pilar selecionado
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Modificar | Colocar pilar"
    janela.barra_opcoes.cancelar()
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Pilares"   # PLA-43: aba do tipo (antes, a contextual)
    assert janela.ribbon.nomes_das_abas()[-1] == "Modificar | Pilar"
    janela.pilha_desfazer.undo()
    assert e.pilares == []


def test_secao_da_planta_de_trabalho_com_escopo(janela, qtbot):
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    janela.barra_opcoes.cancelar()
    e = janela.projeto.edificios[0]
    pilar = e.pilares[0]
    combo = janela.barra_topo.pavimento
    combo.setCurrentIndex(combo.findData(e.pavimentos[1].id))                       # Tipo
    insp = janela.inspector
    assert insp.campos["planta_secao"].text() == "de Térreo a Tipo"               # D-590: o lance que chega ao tipo
    _escolher(insp.campos["escopo"], "atual")
    _digitar(qtbot, insp.campos["b"], "40")                                         # 40 cm só no tipo
    insp.barra.botao_aplicar.click()
    assert [(lc.b, lc.h) for lc in pilar.lances] == [(0.40, 0.40), (0.20, 0.40)]   # D-590: o 1º lance chega ao tipo
    assert insp.titulo.text() == "P1"                                                # seleção mantida
    _digitar(qtbot, insp.campos["h"], "50")                                          # padrão: todas iguais
    insp.barra.botao_aplicar.click()
    assert [(lc.b, lc.h) for lc in pilar.lances] == [(0.40, 0.50), (0.20, 0.40)]   # 2º lance no padrão 20 × 40 (22/11/2026)
    _escolher(insp.campos["morre_pavimento_id"], e.pavimentos[1].id)                 # D-590: morre no tipo
    insp.barra.botao_aplicar.click()
    assert [lc.pavimento_id for lc in pilar.lances] == [e.pavimentos[1].id]
    assert insp.campos["plantas"].text() == "1 planta"
    janela.pilha_desfazer.undo()                                                     # desfaz o morre
    assert pilar.morre_pavimento_id == e.pavimentos[2].id
    assert [(lc.b, lc.h) for lc in pilar.lances] == [(0.40, 0.50), (0.20, 0.40)]   # seções de volta


def test_viga_na_planta_de_trabalho(janela, qtbot):
    e = janela.projeto.edificios[0]
    combo = janela.barra_topo.pavimento
    combo.setCurrentIndex(combo.findData(e.pavimentos[1].id))
    janela.registro.executar("modelagem.viga")
    janela.barra_opcoes.campos["dfs"].editor.clear()
    janela.barra_opcoes.aceitar()
    viga = e.pavimentos[1].vigas[0]
    assert viga.nome == "V1" and viga.alinhamento == "Eixo"
    insp = janela.inspector
    assert insp.titulo.text() == "V1" and "Interseções" in insp.grupos
    _escolher(insp.campos["mesa"], "Fixa")
    _digitar(qtbot, insp.campos["mesa_largura"], "80")
    _escolher(insp.campos["transicao"], "Sempre")
    insp.barra.botao_aplicar.click()
    assert (viga.mesa, viga.mesa_largura, viga.transicao) == ("Fixa", pytest.approx(0.80), "Sempre")
    tipo = janela.pavimentos_do_edificio(janela.nos["Edifícios"].child(0))[1]       # Tipo (×8)
    assert tipo.child(0).text() == "Vigas" and tipo.child(0).child(0).text() == "V1"


def test_desfazer_secao_com_escopo_todas_nao_mexe_em_outras_plantas(janela, qtbot):
    """Revisão D.2K: [0,20; 0,20; 0,30] → b = 0,30 na primeira planta (todas iguais) → desfazer."""
    e = janela.projeto.edificios[0]
    e.pavimentos.append(Pavimento("Ático", 29.04, 3.0, "Outro"))   # D-590: 3 lances (Tipo, Cobertura e Ático)
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    janela.barra_opcoes.cancelar()
    pilar = e.pilares[0]
    pilar.morre_pavimento_id = e.pavimentos[3].id
    from estructo.modelo.elementos import sincronizar_lances
    sincronizar_lances(e, pilar)
    for lc, b in zip(pilar.lances, (0.20, 0.20, 0.30)):
        lc.b = b
    combo = janela.barra_topo.pavimento
    combo.setCurrentIndex(combo.findData(e.pavimentos[1].id))       # o Tipo: o lance que chega a ele
    _digitar(qtbot, janela.inspector.campos["b"], "30")
    janela.inspector.barra.botao_aplicar.click()
    assert [lc.b for lc in pilar.lances] == [0.30, 0.30, 0.30]
    janela.pilha_desfazer.undo()
    assert [lc.b for lc in pilar.lances] == [0.20, 0.20, 0.30]


def test_editar_o_edificio_preserva_pilares_e_vigas(janela, qtbot):
    from estructo_ui.janelas.edificio import JanelaEdificio
    e = janela.projeto.edificios[0]
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    janela.barra_opcoes.cancelar()
    e.pavimentos[1].vigas.append(jel.nova_viga(e.pavimentos[1]))
    pilares, vigas = list(e.pilares), list(e.pavimentos[1].vigas)
    j = JanelaEdificio(e, projeto=janela.projeto)
    qtbot.addWidget(j)
    novo = j.edificio()
    assert [p.id for p in novo.pilares] == [p.id for p in pilares]
    assert [v.id for v in next(p for p in novo.pavimentos if p.id == e.pavimentos[1].id).vigas] == [v.id for v in vigas]


def test_desfazer_depois_de_editar_o_edificio(janela, qtbot):
    """Revisão D.2K (2ª rodada), revista no MOD-21: OK nos dados do edifício e Ctrl+Z desfaz só a inserção."""
    from estructo_ui.janelas.edificio import JanelaEdificio, SubstituirEdificio
    e = janela.projeto.edificios[0]
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    janela.barra_opcoes.cancelar()
    pilar = e.pilares[0]
    j = JanelaEdificio(e, projeto=janela.projeto)
    qtbot.addWidget(j)
    janela._configurar(SubstituirEdificio(janela.projeto, e, j.edificio()))
    assert e.pilares[0] is pilar                     # o objeto continua o mesmo
    # a janela acrescentou a Fundação: plantas mudaram, o histórico do modelo recomeça (MOD-21)
    assert not janela.pilha_desfazer.canUndo()
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    janela.barra_opcoes.cancelar()
    j = JanelaEdificio(e, projeto=janela.projeto)
    qtbot.addWidget(j)
    janela._configurar(SubstituirEdificio(janela.projeto, e, j.edificio()))   # OK sem mudar nada
    janela.pilha_desfazer.undo()                     # MOD-21: Ctrl+Z desfaz a inserção, não os dados do edifício
    assert not janela.pilha_desfazer.canUndo()
    assert e.pilares == [pilar]


def test_desnivel_do_topo_com_icone_de_ajuda_e_ilustracao(janela):
    """Pedido de 07/11/2026: "desnível do topo" (positivo para baixo) com ajuda ao passar o mouse."""
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QLabel
    from estructo_ui.inspector import figura_ajuda
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    insp = janela.inspector
    assert "desnivel_topo" in insp.campos and "rebaixo_topo" not in insp.campos
    ajuda = insp.findChild(QLabel, "ajuda_desnivel_topo")
    assert ajuda is not None
    dica = ajuda.toolTip()
    assert "Positivo" in dica and "−XX cm" in dica and "+XX cm" in dica and "desnivel.svg" in dica
    assert not QImage(str(figura_ajuda("desnivel"))).isNull()
    assert insp.findChild(QLabel, "ajuda_b") is None          # só onde há texto de ajuda


def test_botao_proximo_titulo_disponivel(janela):
    """Pedido de 07/11/2026: botão ao lado do Nome busca o menor título livre."""
    from PySide6.QtWidgets import QToolButton
    for _ in range(3):
        janela.registro.executar("modelagem.pilar")
        janela.barra_opcoes.aceitar()
    janela.barra_opcoes.cancelar()
    e = janela.projeto.edificios[0]
    e.pilares[1].nome = "P7"                                   # P2 fica livre
    janela._selecionar_dado(("pilar", e.id, e.pilares[2].id))  # P3
    insp = janela.inspector
    insp.findChild(QToolButton, "acao_nome_proximo_titulo").click()
    assert insp.campos["nome"].text() == "P2" and insp.barra.botao_aplicar.isEnabled()
    insp.barra.botao_aplicar.click()
    assert e.pilares[2].nome == "P2"
    janela.pilha_desfazer.undo()
    assert e.pilares[2].nome == "P3"


def test_padrao_de_titulos_vale_para_novos_elementos(janela, qtbot, monkeypatch):
    from PySide6.QtWidgets import QDialog, QToolButton
    from estructo_ui.janelas.titulos import JanelaPadroesTitulo
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    janela.barra_opcoes.cancelar()
    abertas = []

    def executar(self):
        abertas.append(self)
        self.campos["Pilar"]["prefixo"].setText("PC")
        self.campos["Pilar"]["sufixo"].setText("-A")
        self.campos["Pilar"]["nota"].setText("fck 40 MPa")
        self.campos["Pilar"]["nota_em"].setCurrentText("Detalhamento")
        assert self.campos["Pilar"]["exemplo"].text().strip().startswith("PC1-A")
        assert self.barra.botao_aplicar.isEnabled()
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(JanelaPadroesTitulo, "exec", executar)
    janela.inspector.findChild(QToolButton, "acao_nome_padrao_titulo").click()
    assert abertas and abertas[0].tabela.currentRow() == 0          # abriu na linha do Pilar
    padrao = janela.projeto.padroes_titulo[0]
    assert (padrao.prefixo, padrao.sufixo, padrao.nota_para("Detalhamento")) == ("PC", "-A", "fck 40 MPa")
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    assert janela.projeto.edificios[0].pilares[-1].nome == "PC1-A"
    janela.barra_opcoes.cancelar()
    janela.pilha_desfazer.undo()                                       # Ctrl+Z desfaz só a inserção
    assert janela.pilha_desfazer.count() == 2                          # MOD-21: os dois pilares; o padrão não entra
    assert janela.projeto.padroes_titulo[0].prefixo == "PC"
    janela.pilha_configuracoes.undo()                                  # o comando interno ainda inverte
    assert janela.projeto.padroes_titulo[0].prefixo == "P"


def test_padrao_invalido_nao_libera_ok(qtbot):
    from estructo.modelo import Projeto
    from estructo_ui.janelas.titulos import JanelaPadroesTitulo
    j = JanelaPadroesTitulo(Projeto(), "Viga")
    qtbot.addWidget(j)
    assert not j.barra.botao_aplicar.isEnabled()                       # nada alterado
    j.campos["Viga"]["prefixo"].setText("V1")
    assert not j.barra.botao_aplicar.isEnabled() and "algarismo" in j.erros.text()


def test_proximo_titulo_de_viga_conta_so_a_propria_planta(janela):
    from PySide6.QtWidgets import QToolButton
    e = janela.projeto.edificios[0]
    e.pavimentos[0].vigas.append(jel.nova_viga(e.pavimentos[0]))         # V1 no térreo
    combo = janela.barra_topo.pavimento
    combo.setCurrentIndex(combo.findData(e.pavimentos[1].id))
    janela.registro.executar("modelagem.viga")
    janela.barra_opcoes.campos["dfs"].editor.clear()
    janela.barra_opcoes.aceitar()
    janela.barra_opcoes.cancelar()
    viga = e.pavimentos[1].vigas[0]
    viga.nome = "V5"
    janela._selecionar_dado(("viga", e.id, e.pavimentos[1].id, viga.id))
    janela.inspector.findChild(QToolButton, "acao_nome_proximo_titulo").click()
    assert janela.inspector.campos["nome"].text() == "V1"                  # V1 do térreo não conta
