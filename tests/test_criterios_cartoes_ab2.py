"""AB.2 (06/12/2026, pedido do Eng. Rodrigo: «menus organizados, com chaves seletoras de fácil manipulação e uma tela
mais clean»): Central de critérios em cartões. O controle de cada linha grava o valor do projeto (sobrescrita de
escopo escritório); voltar ao padrão apaga a sobrescrita; a tabela de antes continua na vista «Tabela»."""
from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo_ui.janelas.criterios import CARTOES, TABELA, JanelaCriterios
from estructo_ui.janelas.criterios_cartoes import Chave, Pastilhas, Seletor


def _janela(qtbot, *criterios):
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    p = Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e], criterios=list(criterios))
    j = JanelaCriterios(p)
    qtbot.addWidget(j)
    j.show()
    return j


def _sobrescritas(j, chave):
    return [(c.escopo, c.valor) for c in j.criterios() if c.chave == chave]


def test_abre_em_cartoes_e_troca_para_a_tabela(qtbot):
    j = _janela(qtbot)
    assert j.vista_atual() == CARTOES
    j.mostrar_categoria("Vigas")
    assert set(j.cartoes.linhas) == set(cr.da_categoria("Vigas"))
    j.mostrar_vista(TABELA)
    assert j.vista_atual() == TABELA and j.lista.isVisible()


def test_chave_sim_nao_grava_e_volta_ao_padrao(qtbot):
    j = _janela(qtbot)
    j.mostrar_categoria("Vigas")
    linha = j.cartoes.linhas["vigas_estribos_no_gabarito"]
    assert isinstance(linha.controle, Chave) and not linha.controle.isChecked()
    linha.controle.click()
    assert _sobrescritas(j, "vigas_estribos_no_gabarito") == [("escritório", True)]
    assert linha.marca.isEnabled() and "padrão não" in linha.situacao.text()
    assert j.barra.botao_aplicar.isEnabled()
    linha.marca.click()                                    # ● volta ao padrão
    assert _sobrescritas(j, "vigas_estribos_no_gabarito") == []
    assert not j.cartoes.linhas["vigas_estribos_no_gabarito"].controle.isChecked()


def test_numero_que_e_chave_no_catalogo(qtbot):
    j = _janela(qtbot)
    j.busca.setText("1 sim, 0 não")
    linha = next(iter(j.cartoes.linhas.values()))
    assert isinstance(linha.controle, Chave)
    padrao = j.padrao_de(linha.d.chave)
    linha.controle.click()
    assert _sobrescritas(j, linha.d.chave) == [("escritório", 0.0 if padrao else 1.0)]


def test_seletor_e_pastilhas(qtbot):
    j = _janela(qtbot)
    j.mostrar_categoria("Vigas")
    escolha = j.cartoes.linhas["vigas_escolha_bitola_flexao"].controle if "vigas_escolha_bitola_flexao" in \
        j.cartoes.linhas else next(lc.controle for lc in j.cartoes.linhas.values() if isinstance(lc.controle, Seletor))
    outra = next(o for o, b in escolha.botoes.items() if not b.isChecked())
    escolha.botoes[outra].click()
    chave = next(k for k, lc in j.cartoes.linhas.items() if lc.controle is escolha)
    assert _sobrescritas(j, chave) == [("escritório", outra)]
    pastilhas = j.cartoes.linhas["vigas_bitolas_flexao"].controle
    assert isinstance(pastilhas, Pastilhas)
    oito = next(b for o, b in pastilhas.botoes if o == 8.0)
    oito.click()                                      # o ø8 está no padrão desde a CAL.6 (D-1825): sai da lista
    assert _sobrescritas(j, "vigas_bitolas_flexao") == [("escritório", (10.0, 12.5, 16.0, 20.0, 25.0))]


def test_numero_e_valor_existente(qtbot):
    j = _janela(qtbot, Criterio("gama_c", 1.5, "escritório"), Criterio("gama_c", 1.6, "edifício",
                                                                          alvo="x"))
    j.mostrar_categoria("Gerais")
    linha = j.cartoes.linhas["gama_c"]
    assert linha.controle.valor() == 1.5 and linha.outros.isVisibleTo(j) and linha.outros.text() == "+1"
    linha.controle.definir_valor(1.45)
    linha.controle.valorAlterado.emit(1.45)
    assert ("escritório", 1.45) in _sobrescritas(j, "gama_c") and ("edifício", 1.6) in _sobrescritas(j, "gama_c")
    linha.outros.click()                                   # +1: abre a tabela no critério
    assert j.vista_atual() == TABELA and j.chave_atual() == "gama_c"


def test_busca_filtra_cartoes_e_tabela(qtbot):
    j = _janela(qtbot)
    j.busca.setText("bitolas das barras de flexão")
    assert list(j.cartoes.linhas) == ["vigas_bitolas_flexao"]
    assert j.visiveis() == ["vigas_bitolas_flexao"]
