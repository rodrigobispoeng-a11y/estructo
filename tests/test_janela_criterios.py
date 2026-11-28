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
    assert len(j.visiveis()) == 249   # + 1 (P.6h8: folga da fase dos tirantes) + 3 (S.11c2: frações do deslocamento no FAVt, D-370) + 1 (S.11c: contraventamento do α1) + 2 (vento e estabilidade, fatia 1: ações horizontais e cota do S2, D-366/D-368) + 2 (D-653: embutimento e altura mínimos dos blocos) + 1 (bloco flexível, D-650) + 1 (nome dos níveis: iniciais, 26/11) + 7 (P.6h2: cortinas de estacas) + 3 (protensão: fretagem φ, γp e mínimo de grampos, D-536) + 2 (arranque do pilar sem fundação, D-581) + 3 (cubo de navegação das vistas 3D, D-580) + 2 (cobrimentos aceitos das lajes e da tela no 3D, D-553) + 1 (cobrimento de fábrica da vigota no 3D, D-553) + 1 (folgas do detalhe dos blocos, D-384) + 2 (vibrador das vigas, D-522) + 15 (protensão: parâmetros do cálculo do VigaCalc, 23/11) + 2 (protensão: ponta para protensão e massa da cordoalha, D-533) + 4 (nervurada: bitolas, barras por nervura, cubeta da armadura de mesa e tela, D-500) + 3 (bloco padrão do escritório e nervura da vigota, D-449) + 5 (punção: armadura, bitola, bitola do negativo, ρ e escala, D-490) + 2 (reforço das aberturas da treliçada: bitola mínima e além da face, D-447) + 1 (tela soldada da treliçada, D-448) + 2 (treliça e adicional da treliçada, D-445/D-446) + 1 (D-450: sobrecarga mínima dos muros) + 3 (D-471: combinação excepcional) + 5 (faixas de lajes %M1/%M2, Md das demais, economia e largura mínimas, D-444) + 1 (continuidade de lajes, D-443) + 1 (dobra do negativo na viga) + 1 (títulos de vigas e pilares nas lajes) + 2 (negativo submúltiplo da barra de usina, D-441) + 6 (fatia 1 de lajes: lajes_*, D-440) + 2 (tirante: γf e α0t, D-426) + 1 (grampos, D-425) + 1 (estribo do pilar-parede, fatia 6) + 1 (variação de seção, fatia 5 de pilares) + 1 (fim no topo, D-309) + 1 (traspasse do escritório, D-422) + 1 (mesma distribuição entre lances, D-419) + 1 (igualar pilares iguais, 19/11) + 1 (estribos no gabarito da viga, 18/11) + 2 (P.17: tolerância do retificar e espessura do radier) + 2 (Q.9g2, D-255: tipo e comprimento das estacas) + 1 (Q.9f1, D-253: bloco maior) + 3 (U.13e3f: junção do arranque, D-317) + 4 (modelo de detalhamento de pilares, DET-PILARES 15/11/2026) + 1 (D-356: estribos no traspasse) + 1 (U.13e3b: engarrafamento) + 3 (U.10b2n: uniformização entre lances) + 4 (P.9e: critérios de emissão do memorial) + 3 (P.6c8a: FS e e/B dos muros) + 1 (P.6i3d2: γ do reaterro das sapatas) + 1 (opacidade da superfície 3D, 14/11) + 1 (S.7c: repouso com o topo travado) + 1 (U.12g: mapa da superfície 3D) + 1 (U.10b2b: bitolas mistas) + 4 (S.7b3: muros_*) + 1 (Q.5k, D-247: tg θ alvo da altura) + 1 (K.10l, módulo da pisada) + 6 (K.10j, conforto das escadas) + 1 (P.6c7c, γsat dos muros) + 20 (P.14 a P.14f, faixa e fração junto das aberturas: enchimentos) + 1 (Q.5d2, D-210) + 2 (U.10c2: bitolas e passo dos estribos) + 4 (K.3d6b) + 1 (S.6) + 2 (S.5a) + 3 (S.4c) + 9 (U.10e: 7 opções do pilar, bitolas longitudinais e mapa de cores) + 16 (blocos, regra de 13/11) + 5 (S.4a: γg favorável, ψ0, ψ1, ψ2, estações por barra) + 1 (P.8a, bitolas) + 9 (S.3g) + 1 (D-261) + 8 + grelha_espacamento_macica (D-18) + 7 + 2 (K.2, K.2b) + 5 (K.3) + 2 (K.3b) + γ (K.4a) + 1 (K.2d) + 1 (J.15o) + 3 (K.3d2) + 1 (K.3d4) + 1 (K.3d7a) + 1 (K.3d8b) + 2 (K.3d8c) + 1 (K.3d6a)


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
    jp.ribbon.setCurrentIndex(2)   # Estabilidade
    jp.ribbon.lancadores[("Estabilidade", "Estabilidade")].click()
    assert abertas[-1] == ("Central de critérios — Estabilidade",
                           ["inercia_pilares", "inercia_vigas", "inercia_lajes", "gama_z_nos_fixos"])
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
