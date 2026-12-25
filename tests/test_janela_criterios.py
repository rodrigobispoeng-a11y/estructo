"""C.7: janela de critérios (valor efetivo, origem, sobrescritas por escopo, invalidação, norma)."""
from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo_ui.janelas.criterios import JanelaCriterios


def _projeto(*criterios):
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e], criterios=list(criterios))


def _janela(qtbot, projeto):
    j = JanelaCriterios(projeto)
    qtbot.addWidget(j)
    j.show()
    return j


def _linha(j, chave):
    from estructo import criterios as cr
    r = [d.chave for d in cr.CATALOGO].index(chave)
    return [j.lista.item(r, k).text() for k in range(j.lista.columnCount())]


def test_lista_mostra_padrao_faixa_item_e_origem(qtbot):
    j = _janela(qtbot, _projeto())
    critico, efetivo, padrao, faixa, item, n, origem = _linha(j, "gama_c")
    assert (efetivo, padrao, faixa, n) == ("1,400", "1,400", "1,000 a 2,000", "—")
    assert "12.1" in item and origem.startswith("padrão, NBR 6118:2023 12.4.1")   # D-04 resolvida
    assert _linha(j, "flecha_denominador")[1] == "250"
    assert not j.aviso_norma.isVisible()
    assert not j.barra.botao_aplicar.isEnabled()


def test_sobrescrita_do_escritorio_muda_efetivo_e_mostra_invalidados(qtbot):
    j = _janela(qtbot, _projeto())
    j.adicionar()
    m = j.tabelas["gama_c"].modelo
    m.setData(m.index(0, 2), "1,5")
    efetivo, origem = _linha(j, "gama_c")[1], _linha(j, "gama_c")[6]
    assert efetivo == "1,500" and origem.startswith("escritório, por Eng. Rodrigo em ")
    assert "dimensionamento de vigas" in j.invalidados.text()
    assert j.barra.botao_aplicar.isEnabled()
    c = j.criterios()[0]
    assert (c.chave, c.valor, c.escopo, c.alvo, c.autor) == ("gama_c", 1.5, "escritório", "", "Eng. Rodrigo")


def test_sobrescrita_por_pavimento_usa_id_e_aparece_na_origem(qtbot):
    projeto = _projeto()
    j = _janela(qtbot, projeto)
    # linha pela posição no catálogo (item 8: o catálogo é a soma dos arquivos por categoria, em catalogo.ARQUIVOS)
    j.lista.selectRow([d.chave for d in cr.CATALOGO].index("inercia_vigas"))
    assert j.chave_atual() == "inercia_vigas"
    j.adicionar()
    m = j.tabelas["inercia_vigas"].modelo
    m.setData(m.index(0, 0), "pavimento")
    m.setData(m.index(0, 1), "Torre A › Tipo")
    m.setData(m.index(0, 2), "0,5")
    c = j.criterios()[0]
    assert c.alvo == projeto.edificios[0].pavimentos[0].id
    assert "há valores por edifício/pavimento" in _linha(j, "inercia_vigas")[6]
    assert j.barra.botao_aplicar.isEnabled()


def test_valor_fora_da_faixa_bloqueia(qtbot):
    j = _janela(qtbot, _projeto())
    j.adicionar()
    m = j.tabelas["gama_c"].modelo
    m.setData(m.index(0, 2), "3")
    assert not j.barra.botao_aplicar.isEnabled()


def test_escopo_sem_alvo_e_pendencia(qtbot):
    j = _janela(qtbot, _projeto())
    j.adicionar()
    m = j.tabelas["gama_c"].modelo
    m.setData(m.index(0, 0), "edifício")
    assert "edifício não encontrado" in j.pendencias.text()
    assert not j.barra.botao_aplicar.isEnabled()


def test_trocar_para_2014_avisa_e_invalida_tudo(qtbot):
    j = _janela(qtbot, _projeto())
    j.norma.setCurrentIndex(1)
    j.norma.activated.emit(1)
    assert j.aviso_norma.isVisible()
    assert "D-04" not in _linha(j, "gama_c")[6]
    assert "verificação de flechas" in j.invalidados.text()
    assert j.barra.botao_aplicar.isEnabled()


def test_sobrescrita_existente_sem_mudanca_mantem_autor_e_data(qtbot):
    original = Criterio("gama_s", 1.2, "escritório", autor="Fulano", data="01/01/2026")
    j = _janela(qtbot, _projeto(original))
    c = j.criterios()[0]
    assert (c.id, c.autor, c.data) == (original.id, "Fulano", "01/01/2026")
    assert not j.barra.botao_aplicar.isEnabled()


def test_janela_principal_aplica_e_desfaz(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    projeto = _projeto()
    jp.definir_projeto(projeto)

    def aceitar(self):
        self.adicionar()
        return 1

    monkeypatch.setattr(JanelaCriterios, "exec", aceitar)
    jp.registro.executar("projeto.criterios")
    assert [c.chave for c in projeto.criterios] == ["gama_c"]
    assert jp.nos["Critérios"].text() == "Critérios (1 sobrescrita)"
    assert jp.nos["Critérios"].child(0).text() == "Durabilidade e incêndio"
    assert not jp.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    jp.pilha_configuracoes.undo()
    assert projeto.criterios == []


def test_revisao_alvo_mantem_id_e_ocultos_ficam(qtbot):
    # revisão C.6–C.8: dois edifícios com o mesmo nome não trocam o alvo; sobrescritas que a
    # tela não mostra (elemento, chave desconhecida) voltam intactas e não contam como alteração
    e1, e2 = Edificio("Torre"), Edificio("Torre")
    projeto = Projeto(obra=Obra("X"), edificios=[e1, e2], criterios=[
        Criterio("gama_s", 1.2, "edifício", e2.id), Criterio("gama_c", 1.5, "elemento", "V1"),
        Criterio("zzz", 1.0, "escritório")])
    j = _janela(qtbot, projeto)
    novos = j.criterios()
    assert [(c.chave, c.alvo) for c in novos] == [("gama_s", e2.id), ("gama_c", "V1"), ("zzz", "")]
    assert j.chaves_alteradas() == set()
    assert not j.barra.botao_aplicar.isEnabled()


def test_nome_de_edificio_repetido_e_erro():
    from estructo.modelo import ERRO, validar
    projeto = Projeto(obra=Obra("X"), edificios=[Edificio("Torre"), Edificio("Torre")])
    assert "edificios[1].nome" in {p.caminho for p in validar(projeto) if p.severidade == ERRO}


# --- D.2B.4: Central filtrada pelo ⚙ e "Alterados do padrão" ---------------------------
def test_filtro_por_assunto_esconde_o_resto_sem_perder(qtbot):
    projeto = _projeto(Criterio("flecha_denominador", 300.0))
    j = JanelaCriterios(projeto, assunto="Estabilidade", chaves=("gama_z_nos_fixos", "inexistente"))
    qtbot.addWidget(j)
    assert j.windowTitle() == "Central de critérios — Estabilidade"
    assert j.visiveis() == ["gama_z_nos_fixos"]
    assert j.chave_atual() == "gama_z_nos_fixos"
    assert [c.chave for c in j.criterios()] == ["flecha_denominador"]   # escondido não some
    j.filtro.setCurrentIndex(j.filtro.findData("todos"))
    # «Todos» mostra o catálogo inteiro, na ordem. Antes era a contagem escrita à mão (== N, com a soma de cada PR no
    # comentário), e dois PRs que criavam critério no mesmo lote sempre derrubavam o CI (28/11/2026).
    assert j.visiveis() == [d.chave for d in cr.CATALOGO]


def test_filtro_alterados_do_padrao(qtbot):
    j = JanelaCriterios(_projeto(Criterio("gama_s", 1.2)), so_alterados=True)
    qtbot.addWidget(j)
    assert j.visiveis() == ["gama_s"]
    j.filtro.setCurrentIndex(j.filtro.findData("todos"))
    j.lista.selectRow(0)
    j.adicionar()          # nova sobrescrita de γc entra no filtro
    j.filtro.setCurrentIndex(j.filtro.findData("alterados"))
    assert j.visiveis() == ["gama_c", "gama_s"]
    vazio = JanelaCriterios(_projeto(), so_alterados=True)
    qtbot.addWidget(vazio)
    assert vazio.visiveis() == [] and not vazio.grupo_sobrescritas.isEnabled()


def test_invalidados_dizem_as_etapas(qtbot):
    j = _janela(qtbot, _projeto())
    j.lista.selectRow(2)   # γf
    j.adicionar()
    assert "(etapas: Cargas, Análise, Dimensionamento)" in j.invalidados.text()
    assert "etapas: Cargas, Análise, Dimensionamento" in j.grupo_sobrescritas.title()


def test_lancador_do_grupo_abre_a_central_filtrada(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.ribbon import ETAPAS
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(_projeto())
    abertas = []

    def registrar(self):
        abertas.append((self.windowTitle(), self.visiveis()))
        return 0
    monkeypatch.setattr(JanelaCriterios, "exec", registrar)
    # todo grupo que declara critérios tem ⚙, e só ele
    com_criterios = {(a.nome, g.nome) for e in ETAPAS for a in e.abas for g in a.grupos if g.criterios}
    assert set(jp.ribbon.lancadores) == com_criterios
    jp.trocar_etapa(4)
    jp.ribbon.setCurrentIndex(0)   # Análise › Estabilidade
    jp.ribbon.lancadores[("Análise", "Estabilidade")].click()
    # os do pórtico não linear vêm depois (NLFG.2)
    assert abertas[-1] == ("Central de critérios — Estabilidade", [
        "inercia_pilares", "inercia_vigas", "inercia_lajes", "gama_z_nos_fixos", "nlfg_compr_viga", "nlfg_compr_pilar",
        "nlfg_curva_obliqua", "nlfg_momento_por_gama_f3", "nlfg_voltas_rigidez", "nlfg_multiplicador_vigas",
        "nlfg_multiplicador_pilares", "nlfg_fluencia", "nlfg_desaprumo_x", "nlfg_desaprumo_y", "nlfg_momento_minimo"])
    jp.registro.executar("projeto.criterios_alterados")
    assert abertas[-1] == ("Central de critérios", [])


def test_revisao_filtro_volta_a_mostrar_sobrescritas(qtbot):
    j = JanelaCriterios(_projeto(), so_alterados=True)
    qtbot.addWidget(j)
    assert "Nenhum critério alterado" in j.grupo_sobrescritas.title()
    j.filtro.setCurrentIndex(j.filtro.findData("todos"))
    assert j.grupo_sobrescritas.isEnabled() and j.grupo_sobrescritas.title().startswith("Sobrescritas de")
    j.filtro.setCurrentIndex(j.filtro.findData("alterados"))
    j.filtro.setCurrentIndex(j.filtro.findData("todos"))
    j.lista.selectRow(1)
    j.adicionar()
    j.filtro.setCurrentIndex(j.filtro.findData("alterados"))
    assert j.visiveis() == ["gama_s"]
    j.remover()   # remove a única sobrescrita: sai do filtro na hora
    assert j.visiveis() == []


def test_iu4_valor_visivel_e_nomes_da_arvore_inteiros(qtbot):
    """IU.4 (28/11/2026): o nome mais longo do critério não empurra o «Valor efetivo» para fora da janela; o nome
    inteiro fica na dica; a árvore abre na largura dos nomes; as sobrescritas não tomam metade da janela."""
    from estructo_ui.janelas.criterios import ALTURA_MAX_SOBRESCRITAS, LARGURA_MAX_CRITERIO
    j = _janela(qtbot, _projeto())
    assert j.lista.columnWidth(0) <= LARGURA_MAX_CRITERIO
    fim_do_valor = j.lista.columnViewportPosition(1) + j.lista.columnWidth(1)
    assert 0 <= j.lista.columnViewportPosition(1) and fim_do_valor <= j.lista.viewport().width()
    r = [d.chave for d in cr.CATALOGO].index("gama_c")
    assert cr.CATALOGO[r].rotulo in j.lista.item(r, 0).toolTip()
    metricas = j.arvore.fontMetrics()
    for i in range(j.arvore.topLevelItem(0).childCount()):
        grupo = j.arvore.topLevelItem(0).child(i)
        assert j.arvore.minimumWidth() >= metricas.horizontalAdvance(grupo.text(0)) + j.arvore.indentation()
    assert j.pilha.maximumHeight() == ALTURA_MAX_SOBRESCRITAS
