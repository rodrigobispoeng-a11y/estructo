"""J.10 (pendência do aceite do G05A): painel Tabelas ligado ao modelo e à seleção.

Teste de tela, sem cálculo novo (as linhas vêm de `estructo.tabelas_elementos`, testado à parte). Oráculo à mão: o tipo
tem um pilar 20 × 40 cm em (0; 0) e uma viga de 4 m; a edição, o Ctrl+Z e a troca de planta aparecem na tabela.
"""
import pytest

from PySide6.QtCore import Qt

from estructo.modelo import comandos as cm
from estructo.modelo.elementos import Laje, Pilar, Viga, sincronizar_lances
from tests.test_ocorrencia_painel import _planta, _projeto   # mesmo edifício do J.9
from estructo_ui.janela_principal import JanelaPrincipal


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(_projeto())
    e = j.projeto.edificios[0]
    tipo = e.pavimentos[1]
    p = Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=tipo.id)
    sincronizar_lances(e, p)
    assert j._executar_dominio(cm.criar(e, p, ""))
    assert j._executar_dominio(cm.criar(e, Viga("V1", b=0.14, h=0.40, pontos=[(0.0, 0.0), (4.0, 0.0)]), tipo.id))
    assert j._executar_dominio(cm.criar(e, Laje("L1", contorno=[(0, 0), (4, 0), (4, 3), (0, 3)]), tipo.id))
    _planta(j, tipo.id)
    j.painel_tabelas.show()
    return j


def test_painel_de_baixo_junto_dos_outros_e_recolhido_no_inicio(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    assert j.painel_tabelas in j.paineis_inferiores()
    assert not j.painel_tabelas.isVisible()
    j.alternar_ocorrencias()                       # o botão de ocorrências abre os de baixo, Tabelas junto
    assert j.painel_tabelas.isVisible()
    assert j.painel_tabelas in j.tabifiedDockWidgets(j.painel_comandos)


def test_linhas_da_planta_de_trabalho_com_unidades_da_tela(janela):
    t = janela.tabelas
    assert t.textos("pilares") == [["P1", "0,0", "0,0", "20,0", "40,0", "Retangular", "Térreo", "Tipo", ""]]
    assert t.textos("vigas") == [["V1", "14,0", "40,0", "0,0", "4,00", ""]]
    assert t.textos("lajes")[0][0] == "L1" and t.textos("lajes")[0][4] == "12,00"   # 4 × 3 m
    assert t.modelos["pilares"].headerData(3, Qt.Orientation.Horizontal) == "b (cm)"
    assert [t.tabText(i) for i in range(t.count())] == ["Pilares (1)", "Vigas (1)", "Lajes (1)"]
    _planta(janela, janela.projeto.edificios[0].pavimentos[2].id)         # Cobertura: nada lançado
    assert [t.tabText(i) for i in range(t.count())] == ["Pilares (0)", "Vigas (0)", "Lajes (0)"]


def test_edicao_e_ctrl_z_chegam_na_tabela(janela):
    e = janela.projeto.edificios[0]
    v = e.pavimentos[1].vigas[0]
    assert janela._executar_dominio(cm.alterar(e, v.id, h=0.55))
    assert janela.tabelas.textos("vigas")[0][2] == "55,0"
    janela.pilha_desfazer.undo()
    assert janela.tabelas.textos("vigas")[0][2] == "40,0"


def test_recolhida_so_se_refaz_ao_aparecer(janela):
    e = janela.projeto.edificios[0]
    v = e.pavimentos[1].vigas[0]
    janela.painel_tabelas.hide()
    assert janela._executar_dominio(cm.alterar(e, v.id, b=0.20))
    assert janela.tabelas.atrasada
    assert janela.tabelas.textos("vigas")[0][1] == "14,0"        # ainda a de antes: não refez escondida
    janela.painel_tabelas.show()
    assert not janela.tabelas.atrasada
    assert janela.tabelas.textos("vigas")[0][1] == "20,0"


def test_selecao_cruzada_com_a_arvore_e_o_painel(janela):
    e = janela.projeto.edificios[0]
    pilar = e.pilares[0]
    vista = janela.tabelas.vistas["pilares"]
    vista.selectRow(0)
    assert janela._selecao_3d == frozenset({pilar.id})
    assert janela.inspector.objetos and janela.inspector.objetos[0].pilar is pilar
    viga = e.pavimentos[1].vigas[0]
    janela._selecionar_do_3d(frozenset({viga.id}))          # seleção feita em outra vista marca a linha
    assert [i.row() for i in janela.tabelas.vistas["vigas"].selectionModel().selectedRows()] == [0]
    assert janela.tabelas.vistas["pilares"].selectionModel().selectedRows() == []


def test_conferencia_do_ensaio_acha_a_tabela_atrasada(janela):
    from tools.ensaio_g05a.aceite import _divergencias_das_tabelas
    e = janela.projeto.edificios[0]
    assert _divergencias_das_tabelas(janela, e) == []
    e.pavimentos[1].vigas[0].h = 0.90          # mudança fora dos comandos: a tabela não sabe
    assert _divergencias_das_tabelas(janela, e) == ["Tabelas (vigas): 1 linha(s) com valor diferente do modelo"]
    e.pavimentos[1].vigas.clear()
    assert _divergencias_das_tabelas(janela, e) == ["Tabelas (vigas): 0 faltando, 1 sobrando"]
