"""C.6: durabilidade (regiões, CAA, cobrimento) e incêndio (TRRF declarado, verificação ausente)."""
from estructo.modelo import AVISO, ERRO, Incendio, Material, Obra, Projeto, RegiaoDurabilidade, validar
from estructo.modelo import arquivo_provisorio
from estructo_ui.janelas.durabilidade import JanelaDurabilidade


def _janela(qtbot, projeto):
    j = JanelaDurabilidade(projeto)
    qtbot.addWidget(j)
    j.show()
    return j


def _digitar(campo, texto):
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)


def test_projeto_novo_tem_regiao_caa_ii_e_avisa_trrf():
    projeto = Projeto(obra=Obra("X"))
    assert [(r.nome, r.caa) for r in projeto.regioes] == [("Superestrutura", "II")]
    avisos = [p.caminho for p in validar(projeto) if p.severidade == AVISO]
    assert "incendio.trrf" in avisos


def test_cobrimento_alterado_exige_justificativa():
    r = RegiaoDurabilidade("Fundação", "III", cobrimentos_usuario={"viga/pilar": 45.0})
    erros = [p.caminho for p in validar(Projeto(regioes=[r])) if p.severidade == ERRO]
    assert "regioes[0].justificativa" in erros
    r.justificativa = "projeto do cliente pede 45 mm"
    assert not [p for p in validar(Projeto(regioes=[r])) if p.caminho.startswith("regioes")]


def test_concreto_abaixo_da_classe_minima_da_caa_avisa():
    # tabela 7.1, concreto armado: CAA III exige C30 (ver test_durabilidade_6118)
    projeto = Projeto(materiais=[Material("C25", "concreto", 25.0)], regioes=[RegiaoDurabilidade("R", "III")])
    assert any(p.severidade == AVISO and "C30" in p.mensagem for p in validar(projeto))


def test_arquivo_guarda_regioes_e_incendio(tmp_path):
    projeto = Projeto(obra=Obra("X"), regioes=[RegiaoDurabilidade("R", "IV", True, {"laje": 50.0}, "maresia")],
                      incendio=Incendio(90, "NBR 14432 tabela A.1"))
    caminho = tmp_path / ("p" + arquivo_provisorio.EXTENSAO)
    arquivo_provisorio.salvar(projeto, caminho)
    lido = arquivo_provisorio.abrir(caminho)
    assert lido.regioes == projeto.regioes and lido.incendio == projeto.incendio


def test_janela_mostra_cobrimento_da_norma_com_origem(qtbot):
    j = _janela(qtbot, Projeto(obra=Obra("X"), norma="NBR 6118:2014 (só validação)"))
    # CAA II, concreto armado: laje 25 mm, viga/pilar 30 mm (tabela 7.2; oráculo em test_durabilidade_6118)
    assert j.rotulos_norma["laje"].text() == "25 mm"
    assert j.rotulos_norma["viga/pilar"].text() == "30 mm"
    assert "7.2" in j.rotulos_origem["laje"].text()
    assert not j.barra.botao_aplicar.isEnabled()


def test_controle_rigoroso_reduz_na_janela(qtbot):
    j = _janela(qtbot, Projeto(obra=Obra("X")))
    m = j.tabela.modelo
    m.setData(m.index(0, 2), "sim")
    assert j.rotulos_norma["viga/pilar"].text() == "25 mm"
    assert j.barra.botao_aplicar.isEnabled()


def test_cobrimento_do_usuario_sem_justificativa_bloqueia(qtbot):
    j = _janela(qtbot, Projeto(obra=Obra("X")))
    _digitar(j.campos_usuario["viga/pilar"], "40")
    assert j.regioes()[0].cobrimentos_usuario == {"viga/pilar": 40.0}
    assert "falta justificativa" in j.rotulos_origem["viga/pilar"].text()
    assert "sem justificativa" in j.pendencias.text()
    assert not j.barra.botao_aplicar.isEnabled()
    m = j.tabela.modelo
    m.setData(m.index(0, 3), "exigência do contratante")
    assert j.barra.botao_aplicar.isEnabled()


def test_janela_principal_aplica_e_desfaz(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    projeto = Projeto(obra=Obra("X"))
    jp.definir_projeto(projeto)

    def aceitar(self):
        self.trrf.setCurrentIndex(self.trrf.findData(60))
        self.origem_trrf.setText("NBR 14432")
        self._atualizar()
        return 1

    monkeypatch.setattr(JanelaDurabilidade, "exec", aceitar)
    jp.registro.executar("projeto.incendio")
    assert projeto.incendio.trrf == 60
    jp.pilha_desfazer.undo()
    assert projeto.incendio.trrf == 0


def test_janela_mostra_cobrimento_armado_e_protendido(qtbot):
    # Revisão C.6: projeto protendido não pode ver só o cobrimento do armado.
    # Tabela 7.2 (oráculo em test_durabilidade_6118), CAA II: laje CA 25 / CP 30; viga/pilar CA 30 / CP 35.
    j = _janela(qtbot, Projeto(obra=Obra("X"), norma="NBR 6118:2014 (só validação)"))
    assert (j.rotulos_norma["laje"].text(), j.rotulos_protendido["laje"].text()) == ("25 mm", "30 mm")
    assert (j.rotulos_norma["viga/pilar"].text(), j.rotulos_protendido["viga/pilar"].text()) == ("30 mm", "35 mm")
    # hipótese conservadora do protendido em contato com o solo aparece na origem
    assert "protendido" in j.rotulos_origem["em contato com o solo"].text()
    assert "Concreto armado" in j.rotulos_origem["laje"].toolTip()
    # controle rigoroso (7.4.7.4, Δc = 5 mm) reduz as duas colunas
    m = j.tabela.modelo
    m.setData(m.index(0, 2), "sim")
    assert (j.rotulos_norma["laje"].text(), j.rotulos_protendido["laje"].text()) == ("20 mm", "25 mm")


def test_trrf_fora_da_lista_e_preservado(qtbot):
    # Revisão C.6: TRRF de 45 min (fora da lista padrão) não pode virar "não informado" nem 0 ao OK.
    projeto = Projeto(obra=Obra("X"), incendio=Incendio(45, "IT do Corpo de Bombeiros"))
    j = _janela(qtbot, projeto)
    assert j.trrf.currentData() == 45
    assert "valor do projeto" in j.trrf.currentText()
    assert j.incendio() == projeto.incendio
    assert j.incendio().trrf == 45
