"""IU.RM2: as ferramentas da vista de trabalho em abas e grupos, sem perder nenhuma nem passar da largura da janela."""
from __future__ import annotations

import pytest
from test_macros_de_ligacao_met28 import g  # noqa: F401

from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo_ui.vista_trabalho import fita as ft


@pytest.fixture
def v(qtbot, g):  # noqa: F811
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    v = JanelaVistaTrabalho(g.projeto, g.e, lambda _dif: True)
    qtbot.addWidget(v)
    return v


def aba(v) -> str:
    return v.fita.tabText(v.fita.currentIndex())


def test_toda_ferramenta_tem_lugar_escolhido(v):
    postos = [x.lstrip("*") for grupos in ft.ARRANJO.values() for ids in grupos.values() for x in ids]
    com_botao = set(v.acoes) - set(ft.SEM_BOTAO)            # AS.9z3: os vãos da cobertura e do piso saem do comando «Abertura»
    assert com_botao <= set(postos) and com_botao == set(v.fita.botoes)
    assert not [x for x in postos if postos.count(x) > 1 and x != "selecionar"]
    assert v.fita.nomes_das_abas() == list(ft.ARRANJO)


def test_ferramenta_sem_lugar_nao_some(v):
    v.acoes["nova"] = ft.acao_da_fita(v, "Nova", "chapa_metalica", "", lambda: None)
    *_, ultima = ft.abas(v.acoes)
    assert ultima.grupos[-1].nome == ft.OUTRAS and [i.id for i in ultima.grupos[-1].itens] == ["nova"]


def test_o_botao_usa_a_ferramenta_e_acompanha_a_marca(v):
    v.fita.botoes[cj.TESOURA].click()
    assert v.tipo_da_macro == cj.TESOURA and v.fita.botoes[cj.TESOURA].isChecked() and not v.fita.botoes["barra"].isChecked()
    v.fita.botoes[cj.TESOURA].click()                      # clicar de novo não a larga
    assert v.acoes[cj.TESOURA].isChecked() and v.fita.botoes[cj.TESOURA].isChecked()
    assert all(b.isChecked() == v.acoes["selecionar"].isChecked() for b in v.fita._copias["selecionar"])
    assert len(v.fita._copias["selecionar"]) == len(ft.ARRANJO)


def test_a_aba_segue_a_ferramenta_usada_por_outro_caminho(v):
    assert aba(v) == ft.ESTRUTURA
    v.usar(lgm.NO)
    assert aba(v) == ft.LIGACOES
    v.usar("selecionar")                                    # está em todas: fica onde estava
    assert aba(v) == ft.LIGACOES
    v.usar("chapa")
    assert aba(v) == ft.PECAS


def test_plano_e_3d_trocam_as_ferramentas(v):
    def a_vista(id_):
        return not v.fita.botoes[id_].isHidden()
    assert a_vista("plano2") and a_vista("plano3") and a_vista("plano_face") and not a_vista("no") and not a_vista("mover_no")
    v.abrir_3d()
    assert a_vista("plano2") and a_vista("plano3") and a_vista("plano_face") and a_vista("no") and a_vista("mover_no")


def test_a_biblioteca_abre_pela_ribbon(v):
    v.fita.botoes["categorias"].click()
    assert v.abas.currentWidget() is v.categorias


@pytest.mark.parametrize("familia", [None, "variável"])
def test_nada_passa_da_largura(qtbot, v, familia):
    from estructo.modelo import barras_de_aco as ba
    v.abrir_3d()
    if familia:
        v.campos["familia"].definir_valor(next(iter(ba.COM_MEDIDAS)))
        v._mostrar_medidas()
        assert not v.acao_medidas.isHidden()
    v.show()
    for largura in (v.minimumSizeHint().width(), 1536, 1920):
        v.resize(largura, 900)
        for k in range(v.fita.count()):
            v.fita.setCurrentIndex(k)
            qtbot.wait(20)
            pagina = v.fita.currentWidget()
            assert v.fita.width() <= v.width() and pagina.sizeHint().width() <= v.fita.width()
