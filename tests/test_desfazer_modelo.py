"""MOD-21 (pedido de 09/11/2026): Ctrl+Z e Ctrl+Y só no contexto do modelador.

Teste de tela, sem cálculo. O cenário é o do pedido: pilar, pilar e uma viga ligando os dois; uma
seção nova cadastrada no meio não entra no desfazer, e o Ctrl+Z desfaz só a última ação do modelo.
"""
import copy

import pytest

from estructo.modelo import Edificio, Material, Obra, Pavimento, Projeto, Secao
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.edificio import SubstituirEdificio
from estructo_ui.janelas.materiais import SubstituirMateriais
from estructo_ui.janelas.secoes import SubstituirSecoes


def _projeto() -> Projeto:
    e = Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo")])
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[e], materiais=[Material("C30", "concreto", 30.0)],
                   secoes=[Secao("P 30x30", "retangular", {"b": 0.30, "h": 0.30})])


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(_projeto())
    e = j.projeto.edificios[0]
    j.pavimento_atual = e.pavimentos[1].id
    return j


def _pilar_pilar_viga(j):
    e = j.projeto.edificios[0]
    assert j.inserir_pilar() is not None
    assert j.inserir_pilar() is not None
    assert j.inserir_viga() is not None
    return e


def test_ctrl_z_desfaz_so_a_ultima_acao_do_modelo(janela):
    e = _pilar_pilar_viga(janela)
    secoes = [*janela.projeto.secoes, Secao("V 14x40", "retangular", {"b": 0.14, "h": 0.40})]
    janela._configurar(SubstituirSecoes(janela.projeto, secoes))
    janela._configurar(SubstituirMateriais(janela.projeto, [*janela.projeto.materiais,
                                                            Material("C40", "concreto", 40.0)]))
    assert janela.pilha_desfazer.count() == 3                       # só pilar, pilar, viga
    janela.registro.executar("editar.desfazer")                     # Ctrl+Z
    assert e.pavimentos[1].vigas == [] and len(e.pilares) == 2      # saiu só a viga
    assert [s.nome for s in janela.projeto.secoes] == ["P 30x30", "V 14x40"]   # a seção ficou
    assert [m.nome for m in janela.projeto.materiais] == ["C30", "C40"]       # o concreto ficou
    janela.registro.executar("editar.refazer")                      # Ctrl+Y volta a viga
    assert len(e.pavimentos[1].vigas) == 1
    assert [s.nome for s in janela.projeto.secoes] == ["P 30x30", "V 14x40"]


def test_configuracao_marca_o_projeto_como_alterado_e_salvar_limpa(janela, tmp_path):
    assert not janela.ha_alteracoes()
    janela._configurar(SubstituirSecoes(janela.projeto, [*janela.projeto.secoes,
                                                         Secao("V 14x40", "retangular", {"b": 0.14, "h": 0.40})]))
    assert janela.ha_alteracoes() and not janela.pilha_desfazer.canUndo()
    assert "*" in janela.barra_topo.titulo.text()
    janela.caminho_projeto = tmp_path / "t.estr"
    assert janela.salvar_projeto()
    assert not janela.ha_alteracoes()


def test_apagar_planta_na_configuracao_recomeca_o_historico_do_modelo(janela):
    """Hipótese conservadora: a ação guardada não tem mais onde voltar; o histórico recomeça e o
    projeto continua marcado como alterado."""
    e = _pilar_pilar_viga(janela)
    novo = copy.deepcopy(e)
    novo.pavimentos = [p for p in novo.pavimentos if p.id != e.pavimentos[1].id]
    janela._configurar(SubstituirEdificio(janela.projeto, e, novo))
    assert len(e.pavimentos) == 1
    assert not janela.pilha_desfazer.canUndo()
    assert janela.ha_alteracoes()
    janela.registro.executar("editar.desfazer")                     # nada a desfazer, sem erro
    assert len(e.pavimentos) == 1


def test_planta_nova_na_configuracao_recomeca_o_historico_e_nao_deixa_o_pilar_incoerente(janela):
    """Revisão MOD-21: pilar com nasce/morre, planta nova entre as duas nos dados do edifício,
    Ctrl+Z. Desfazer a ação antiga devolveria lances sem a planta nova (erro de validação);
    o histórico do modelo recomeça e o modelo continua sem erro."""
    from estructo.modelo import ERRO, validar
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import sincronizar_lances
    e = janela.projeto.edificios[0]
    janela.inserir_pilar()
    p = e.pilares[0]
    assert janela._executar_dominio(cm.alterar(e, p.id, nasce_pavimento_id=e.pavimentos[0].id,
                                               morre_pavimento_id=e.pavimentos[1].id))
    assert janela._executar_dominio(cm.alterar(e, p.id, nome="P9"))
    novo = copy.deepcopy(e)
    novo.pavimentos[0].pe_direito = 0.0          # pé-direito até o de baixo (26/11/2026): o mais baixo tem zero
    novo.pavimentos.insert(1, Pavimento("Mezanino", 1.5, 1.5, "Tipo"))
    for pilar in novo.pilares:
        sincronizar_lances(novo, pilar)
    janela._configurar(SubstituirEdificio(janela.projeto, e, novo))
    assert not janela.pilha_desfazer.canUndo() and janela.ha_alteracoes()
    janela.registro.executar("editar.desfazer")
    assert p.nome == "P9"
    assert not [x for x in validar(janela.projeto) if x.severidade == ERRO]


def test_secao_nova_nao_recomeca_o_historico(janela):
    _pilar_pilar_viga(janela)
    janela._configurar(SubstituirSecoes(janela.projeto, [*janela.projeto.secoes,
                                                         Secao("P 20x50", "retangular", {"b": 0.20, "h": 0.50})]))
    assert janela.pilha_desfazer.count() == 3


def _replicar(janela, e, repeticoes):
    novo = copy.deepcopy(e)
    tipo = next(p for p in novo.pavimentos if p.id == e.pavimentos[1].id)
    tipo.repeticoes = repeticoes
    janela._configurar(SubstituirEdificio(janela.projeto, e, novo))


def test_replicar_o_tipo_mantem_o_historico_do_modelo_e_desfazer_tudo_volta_ao_vazio(janela):
    """J.8 (pendência do aceite do G05A): aumentar as repetições do tipo não mexe nas plantas nem nos lances (o tipo
    é uma planta só, com o mesmo ID); as ações guardadas continuam válidas e o Ctrl+Z do modelo desfaz tudo."""
    from estructo.modelo import ERRO, validar
    e = _pilar_pilar_viga(janela)
    _replicar(janela, e, 10)
    assert e.pavimentos[1].repeticoes == 10
    assert janela.pilha_desfazer.count() == 3                       # o histórico do modelo ficou
    while janela.pilha_desfazer.canUndo():
        janela.registro.executar("editar.desfazer")
    assert e.pilares == [] and e.pavimentos[1].vigas == []          # edifício vazio, ainda com 10 repetições
    assert e.pavimentos[1].repeticoes == 10
    assert not [x for x in validar(janela.projeto) if x.severidade == ERRO]
    while janela.pilha_desfazer.canRedo():
        janela.registro.executar("editar.refazer")
    assert len(e.pilares) == 2 and len(e.pavimentos[1].vigas) == 1
    assert not [x for x in validar(janela.projeto) if x.severidade == ERRO]


def test_reduzir_as_repeticoes_recomeca_o_historico(janela):
    """Hipótese conservadora (J.8): com menos repetições, uma exceção guardada numa ocorrência que deixou de existir
    não teria onde voltar; o histórico do modelo recomeça, como antes."""
    e = _pilar_pilar_viga(janela)
    _replicar(janela, e, 10)
    _replicar(janela, e, 4)
    assert not janela.pilha_desfazer.canUndo() and janela.ha_alteracoes()


def _ir(janela, pav):
    """Troca o pavimento de trabalho como o usuário: pelo seletor da barra superior."""
    combo = janela.barra_topo.pavimento
    combo.setCurrentIndex(combo.findData(pav.id))
    assert janela.pavimento_atual == pav.id


def test_j22_desfazer_so_no_pavimento_ativo(janela):
    """J.22 (pedido de 11/11/2026 22h31): na Cobertura (aqui o Térreo) cria uma viga; no Tipo, um pilar e outra viga.
    Ctrl+Z no Tipo desfaz a viga e o pilar dele; a viga do Térreo fica até voltar ao Térreo."""
    e = janela.projeto.edificios[0]
    terreo, tipo = e.pavimentos
    _ir(janela, terreo)
    v_terreo = janela.inserir_viga()
    _ir(janela, tipo)
    janela.inserir_pilar()
    janela.inserir_viga()
    assert janela.ha_alteracoes() and janela.pilha_desfazer.count() == 2
    janela.registro.executar("editar.desfazer")
    assert tipo.vigas == [] and len(e.pilares) == 1 and terreo.vigas == [v_terreo]
    janela.registro.executar("editar.desfazer")
    assert e.pilares == [] and terreo.vigas == [v_terreo]
    assert not janela.desfazer_modelo()                              # nada mais no Tipo
    _ir(janela, terreo)
    assert janela.barra_topo.botoes["editar.desfazer"].isEnabled()
    janela.registro.executar("editar.desfazer")
    assert terreo.vigas == []
    janela.registro.executar("editar.refazer")
    assert terreo.vigas == [v_terreo]


def test_j22_recusa_fora_de_ordem_avisa_na_barra(janela):
    """O pilar criado no Tipo é alterado depois no Térreo: no Tipo, desfazer o pilar recusa e a barra diz onde."""
    from estructo.modelo import comandos as cm
    e = janela.projeto.edificios[0]
    terreo, tipo = e.pavimentos
    _ir(janela, tipo)
    p = janela.inserir_pilar()
    _ir(janela, terreo)
    assert janela._executar_dominio(cm.alterar(e, p.id, nome="P99"))
    _ir(janela, tipo)
    assert not janela.desfazer_modelo()
    assert len(e.pilares) == 1 and "desfaça lá primeiro" in janela.statusBar().currentMessage()
    _ir(janela, terreo)
    assert janela.desfazer_modelo() and e.pilares[0].nome != "P99"
    _ir(janela, tipo)
    assert janela.desfazer_modelo() and e.pilares == []
