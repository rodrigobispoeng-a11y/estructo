"""Revisão do 3D linha a linha (26/12/2026): o que muda no programa chega às janelas já abertas (tema, projeto e modelo).

Oráculo: a cor do tema, o edifício do projeto aberto e as barras que ficaram à mostra."""
from __future__ import annotations

from dataclasses import replace

import pytest
import shiboken6
from test_fatia_viga_grelha import caso

from estructo.modelo import arquivo

EXEMPLO = "exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO


@pytest.fixture
def jp(qtbot):
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema import tema_atual
    from estructo_ui.tema.qt import aplicar_tema
    antes = tema_atual()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    yield j
    for janela in list(j.janelas_3d):
        janela.close()
    aplicar_tema(QApplication.instance(), antes)


def _fundo(janela) -> tuple:
    return janela.vista.renderer.ren.GetBackground()


def _rgb(cor: str) -> tuple:
    return tuple(int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5))


def test_o_tema_e_a_preferencia_chegam_as_janelas_3d_abertas(jp):
    from estructo_ui.tema import CORES
    jp.definir_projeto(arquivo.abrir(EXEMPLO))
    jp.trocar_tema("claro")
    j3 = jp.abrir_vista3d_em_janela()
    ja = jp.abrir_modelo_analitico()
    escuro_da_analitica = ja.vista.renderer.escuro
    jp._fundo_das_janelas_3d(True)
    escuro_no_claro = CORES.fundo_vista_escuro
    assert _fundo(j3) == pytest.approx(_rgb(escuro_no_claro)) and ja.vista.renderer.escuro == escuro_da_analitica
    jp.trocar_tema("escuro")
    assert CORES.fundo_vista_escuro != escuro_no_claro
    assert _fundo(j3) == pytest.approx(_rgb(CORES.fundo_vista_escuro)) and j3.vista.renderer.escuro
    j3.definir_detalhe_bim(True)
    do_estilo = _fundo(j3)
    jp.trocar_tema("claro")
    jp._fundo_das_janelas_3d(False)
    assert _fundo(j3) == do_estilo                       # o estilo continua com o fundo dele
    j3.definir_detalhe_bim(False)
    assert not j3.vista.renderer.escuro                  # e, ao sair, vale a preferência nova


def test_diagramas_e_grelha_fecham_com_o_projeto_deles(jp, qtbot):
    from estructo_ui.janelas import diagramas_viga as dvu
    proj, ed, ter, v = caso(q=20.0, peso_proprio=True)
    jp.definir_projeto(proj)
    jp._edificio_de_trabalho = lambda: ed
    jp.pavimento_atual = ter.id
    grelha = jp.abrir_visualizador_grelha("M")
    jp.abrir_diagramas_viga(v.id)
    viga = next(w for w in jp.janelas_grelha if isinstance(w, dvu.JanelaDiagramasViga))
    jp._recarregar_3d()
    assert grelha.isVisible() and viga.isVisible()       # o edifício continua no projeto
    jp.definir_projeto(arquivo.abrir(EXEMPLO))
    qtbot.waitUntil(lambda: not any(shiboken6.isValid(w) and w.isVisible() for w in (grelha, viga)), timeout=3000)


def _analitico(qtbot):
    from estructo_ui.vista3d.analitico import JanelaModeloAnalitico
    proj = arquivo.abrir(EXEMPLO)
    ed = proj.edificios[0]
    j = JanelaModeloAnalitico(proj, ed, next(p.id for p in ed.pavimentos if p.nome == "Tipo"))
    qtbot.addWidget(j)
    return j


def test_trocar_o_modelo_analitico_solta_o_escolhido_e_mantem_o_caso(qtbot):
    from estructo.analitico import vista as va
    j = _analitico(qtbot)
    casos = [j.caso.itemData(i) for i in range(1, j.caso.count())]
    assert len(casos) >= 2 and j.caso.currentData() == casos[0]
    j._barra_clicada(j.snapshot.barras[0].origem[0].elemento_id, "")
    j.caso.setCurrentIndex(j.caso.findData(casos[1]))
    outro = next(i for i in range(j.modelo.count()) if i != j.modelo.currentIndex()
                 and casos[1] in va.montar([va.gerar_modelo(j.projeto, j.edificio, j.modelo.itemData(i) or "")]).casos)
    j.modelo.setCurrentIndex(outro)
    assert j.caso.currentData() == j.vista.opcoes.caso == casos[1]
    assert j.selecionado == "" and j.rotulo_selecao.text().startswith("Clique numa barra")
    j.caso.setCurrentIndex(0)                            # «Nenhum» também é uma escolha
    j.atualizar_modelo()
    assert j.caso.currentData() is None


def test_ocultar_o_elemento_tira_os_nos_so_dele(qtbot):
    from estructo_ui.vista3d.analitico import atores
    j = _analitico(qtbot)
    cena = j.vista.cena_analitica
    op = replace(j.vista.opcoes, camadas={"nos"}, ocultos=set())

    def nos():
        saida = atores(cena, op).get("nos")
        return saida[0].GetMapper().GetInput().GetNumberOfPoints() if saida else 0
    assert nos() == len(j.snapshot.nos)
    s = j.snapshot
    elemento = next(b.origem[0].elemento_id for b in s.barras if b.origem)
    op.ocultos = {elemento}

    def chegam(no):
        return ({b.origem[0].elemento_id for b in s.barras if b.origem and no in (b.no_i, b.no_j)}
                | {v.origem[0].elemento_id for v in s.vinculos if v.origem and v.no == no}
                | {c.origem[0].elemento_id for c in s.cascas if c.origem and no in c.nos})
    so_dele = sum(chegam(n.id) == {elemento} for n in s.nos)
    assert so_dele and nos() == len(s.nos) - so_dele
    op.ocultos = {e for n in s.nos for e in chegam(n.id)}
    assert nos() == sum(not chegam(n.id) for n in s.nos)
