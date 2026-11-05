"""C.7: janela de critérios (valor efetivo, origem, sobrescritas por escopo, invalidação, norma)."""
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
    # C.10.2: a tabela mostra a seção de um tipo de elemento; vai à seção do critério e lê a linha
    from estructo import criterios as cr
    d = cr.POR_CHAVE[chave]
    if j.tipo_atual() != d.tipo_elemento:
        j.mostrar_tipo(d.tipo_elemento)
    r = j.linhas_visiveis.index(d)
    return [j.lista.item(r, k).text() for k in range(j.lista.columnCount())]


def test_lista_mostra_padrao_faixa_item_e_origem(qtbot):
    j = _janela(qtbot, _projeto())
    codigo, critico, efetivo, padrao, faixa, unidade, item, n, origem = _linha(j, "gama_c")
    assert codigo == "CR1"
    assert (efetivo, padrao, faixa, unidade, n) == ("1,400", "1,400", "1,000 a 2,000", "adim.", "—")
    assert "12.1" in item and origem.startswith("padrão, NBR 6118:2014 12.4.1")
    assert "DUVIDAS D-04" in origem
    assert _linha(j, "flecha_denominador")[2] == "250"
    assert not j.aviso_norma.isVisible()
    assert not j.barra.botao_aplicar.isEnabled()


def test_sobrescrita_do_escritorio_muda_efetivo_e_mostra_invalidados(qtbot):
    j = _janela(qtbot, _projeto())
    j.adicionar()
    m = j.tabelas["gama_c"].modelo
    m.setData(m.index(0, 2), "1,5")
    efetivo, origem = _linha(j, "gama_c")[2], _linha(j, "gama_c")[8]
    assert efetivo == "1,500" and origem.startswith("escritório, por Eng. Rodrigo em ")
    assert "dimensionamento de vigas" in j.invalidados.text()
    assert j.barra.botao_aplicar.isEnabled()
    c = j.criterios()[0]
    assert (c.chave, c.valor, c.escopo, c.alvo, c.autor) == ("gama_c", 1.5, "escritório", "", "Eng. Rodrigo")


def test_sobrescrita_por_pavimento_usa_id_e_aparece_na_origem(qtbot):
    projeto = _projeto()
    j = _janela(qtbot, projeto)
    j.mostrar_tipo("Vigas")
    j.lista.selectRow(0)   # inercia_vigas (CR5), primeira da seção Vigas
    assert j.chave_atual() == "inercia_vigas"
    j.adicionar()
    m = j.tabelas["inercia_vigas"].modelo
    m.setData(m.index(0, 0), "pavimento")
    m.setData(m.index(0, 1), "Torre A › Tipo")
    m.setData(m.index(0, 2), "0,5")
    c = j.criterios()[0]
    assert c.alvo == projeto.edificios[0].pavimentos[0].id
    assert _linha(j, "inercia_vigas")[7] == "1 (há valores por edifício/pavimento)"
    assert "há valores" not in _linha(j, "inercia_vigas")[8]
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
    assert "D-04" not in _linha(j, "gama_c")[8]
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
    jp.pilha_desfazer.undo()
    assert projeto.criterios == []


def test_lista_tem_coluna_unidade_do_catalogo(qtbot):
    # Revisão C.7 (ROADMAP C.7, PLANEJAMENTO 7.2): cada critério mostra a unidade de apresentação.
    from estructo import criterios as cr
    from estructo.unidades import unidade_de_apresentacao
    from estructo_ui.janelas.criterios import COLUNAS_LISTA
    j = _janela(qtbot, _projeto())
    k = COLUNAS_LISTA.index("Unidade")
    assert j.lista.horizontalHeaderItem(k).text() == "Unidade"
    for d in cr.CATALOGO:
        esperado = unidade_de_apresentacao(d.grandeza, j.projeto.perfil_unidades) or "adim."
        assert _linha(j, d.chave)[k] == esperado
    assert _linha(j, "flecha_denominador")[k] == "adim."


def test_aviso_de_valores_locais_cabe_na_coluna(qtbot):
    # Revisão C.7: o aviso "(há valores por edifício/pavimento)" não pode sair cortado.
    projeto = _projeto(Criterio("inercia_vigas", 0.35, "pavimento", "x"))
    projeto.criterios[0].alvo = projeto.edificios[0].pavimentos[0].id
    j = _janela(qtbot, projeto)
    from estructo import criterios as cr
    from estructo_ui.janelas.criterios import COL_SOBRESCRITAS
    j.mostrar_tipo("Vigas")
    r = j.linhas_visiveis.index(cr.POR_CHAVE["inercia_vigas"])
    item = j.lista.item(r, COL_SOBRESCRITAS)
    assert item.text() == "1 (há valores por edifício/pavimento)"
    largura_texto = j.lista.fontMetrics().horizontalAdvance(item.text())
    assert j.lista.columnWidth(COL_SOBRESCRITAS) >= largura_texto
