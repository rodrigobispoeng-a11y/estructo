"""J.1h: cortes da planta escolhidos pelo clique, na cor da seleção, apagados com Delete (Ctrl+Z desfaz)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor

from estructo_ui.tema import CORES
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


def _janela(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    return janela, planta, ed, tipo


def _pixel(planta, x, y):
    return QPointF(planta.canvas.mapFromScene(QPointF(x, y)))


def test_corte_escolhido_pelo_clique_e_apagado(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    planta.acoes_corte["edificio"].trigger()
    for p in ((5.0, -2.0), (5.0, 12.0), (3.0, 4.0)):
        planta.ponto_escolhido(p)
    planta.cancelar()
    planta.cancelar()
    corte = ed.cortes[0]
    # clique sobre a linha de corte, fora de qualquer elemento (abaixo do edifício): escolhe o corte
    assert planta.elemento_em(_pixel(planta, 5.0, -1.5)) == corte.id
    janela._ao_clicar_no_3d(corte.id, False)
    assert corte.id in janela._selecao_3d and corte.id in planta.selecao
    (linha,) = [i for i in planta.cena.items() if i.data(1) == "linha_corte" and i.data(2) == corte.id]
    assert linha.pen().color() == QColor(CORES.selecao_vista)
    letras = [i for i in planta.cena.items() if i.data(1) == "titulo_corte" and i.data(2) == corte.id]
    assert letras and all(t.brush().color() == QColor(CORES.selecao_vista) for t in letras)
    assert janela.apagar_selecao()
    assert ed.cortes == [] and not janela._selecao_3d
    assert not [i for i in planta.cena.items() if i.data(2) == corte.id]
    janela.pilha_desfazer.undo()
    assert [c.id for c in ed.cortes] == [corte.id]
    janela._ao_clicar_no_3d("", False)                   # fora da seleção volta à cor do corte
    (linha,) = [i for i in planta.cena.items() if i.data(1) == "linha_corte" and i.data(2) == corte.id]
    assert linha.pen().color() != QColor(CORES.selecao_vista)
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_apagar_cortes_do_pavimento_e_do_edificio_numa_acao(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    planta.botao_corte.setChecked(True)
    planta.ponto_escolhido((2.0, -1.0))
    planta.ponto_escolhido((2.0, 3.0))
    planta.acoes_corte["edificio"].trigger()
    for p in ((5.0, -2.0), (5.0, 12.0), (3.0, 4.0)):
        planta.ponto_escolhido(p)
    planta.cancelar()
    planta.cancelar()
    ids = {tipo.cortes[0].id, ed.cortes[0].id}
    janela._selecionar_do_3d(frozenset(ids))
    assert janela.apagar_selecao()
    assert tipo.cortes == [] and ed.cortes == []
    janela.pilha_desfazer.undo()                         # uma ação só desfaz os dois
    assert len(tipo.cortes) == 1 and len(ed.cortes) == 1
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_grips_do_corte_editam_pontas_e_profundidade(qtbot):
    """J.1h: o corte escolhido mostra grips nas pontas e no meio do lado de trás da caixa de escopo; arrastar a ponta
    move o alinhamento, arrastar a profundidade muda a caixa (e, passando para o outro lado, a vista vira)."""
    janela, planta, ed, tipo = _janela(qtbot)
    planta.acoes_corte["edificio"].trigger()
    for p in ((5.0, -2.0), (5.0, 12.0), (3.0, 4.0)):     # vista para −x, 2 m
        planta.ponto_escolhido(p)
    planta.cancelar()
    planta.cancelar()
    corte = ed.cortes[0]
    janela._ao_clicar_no_3d(corte.id, False)
    grips = {g.data(2): (g.pos().x(), g.pos().y()) for g in planta.grips_corte}
    assert grips["a"] == (5.0, -2.0) and grips["b"] == (5.0, 12.0)
    assert grips["profundidade"][0] == pytest.approx(3.0) and grips["profundidade"][1] == pytest.approx(5.0)
    planta.ortogonal = False
    # arrasto da ponta b até (5; 10): pela geometria, sem depender do snap
    planta._arrasto_corte = (corte, "b")
    alvo = [(5.0, 10.0)]                                 # o ponto do modelo que o cursor dá (sem o arredondamento do pixel)
    planta.resolver_ponto = lambda pos: (alvo[0], None)
    planta.soltar_grip_corte(_pixel(planta, 5.0, 10.0))
    novo = ed.cortes[0]
    assert novo.b == pytest.approx((5.0, 10.0)) and novo.a == (5.0, -2.0) and novo.profundidade == pytest.approx(2.0)
    assert novo.id == corte.id and novo.id in planta.selecao
    # profundidade: o grip arrastado até x = 1 dá 4 m; até x = 8, a vista vira para +x com 3 m (pontas trocadas)
    assert planta.pegar_grip_corte(_pixel(planta, *dict((g.data(2), (g.pos().x(), g.pos().y()))
                                                         for g in planta.grips_corte)["profundidade"]))
    alvo[0] = (1.0, 4.0)
    planta.soltar_grip_corte(_pixel(planta, 1.0, 4.0))
    assert ed.cortes[0].profundidade == pytest.approx(4.0)
    planta._arrasto_corte = (ed.cortes[0], "profundidade")
    alvo[0] = (8.0, 4.0)
    planta.soltar_grip_corte(_pixel(planta, 8.0, 4.0))
    c = ed.cortes[0]
    assert (c.a, c.b) == (pytest.approx((5.0, 10.0)), pytest.approx((5.0, -2.0))) and c.profundidade == pytest.approx(3.0)
    janela.pilha_desfazer.undo()
    janela.pilha_desfazer.undo()
    janela.pilha_desfazer.undo()
    assert (ed.cortes[0].a, ed.cortes[0].b, ed.cortes[0].profundidade) == ((5.0, -2.0), (5.0, 12.0), pytest.approx(2.0))
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()



def test_corte_segue_escolhido_no_redesenho_e_fica_fora_do_mover(qtbot):
    """Revisão J.1h: o redesenho mantém o corte escolhido (e os grips); Mover e Copiar levam só os elementos."""
    janela, planta, ed, tipo = _janela(qtbot)
    planta.acoes_corte["edificio"].trigger()
    for p in ((5.0, -2.0), (5.0, 12.0), (3.0, 4.0)):
        planta.ponto_escolhido(p)
    planta.cancelar()
    planta.cancelar()
    corte = ed.cortes[0]
    janela._ao_clicar_no_3d(corte.id, False)
    planta.redesenhar()
    assert corte.id in planta.selecao and len(planta.grips_corte) == 3
    # só o corte: Mover e Copiar não começam; no menu só Apagar
    assert not janela.mover_selecao() and not janela.copiar_selecao()
    menu = janela.menu_da_planta(planta, corte.id)
    ligados = {a.text().split("\t")[0] for a in menu.actions() if a.isEnabled() and a.text()}
    assert ligados == {"Apagar"}
    # viga e corte juntos: o Mover leva a viga e deixa o corte
    viga = tipo.vigas[0]
    janela._selecionar_do_3d(frozenset({corte.id, viga.id}))
    x0 = viga.pontos[0][0]
    assert janela._ids_do_modelo() == [viga.id]
    assert janela._mover(planta, (0.0, 0.0), (0.5, 0.0))
    assert ed.cortes[0].a == (5.0, -2.0)
    assert viga.pontos[0][0] == pytest.approx(x0 + 0.5)
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_corte_completo_mostra_vista_alem_do_plano_e_nivel(qtbot):
    """J.1p: no corte do pavimento inteiro com profundidade, os elementos além do plano aparecem em vista (pilares
    com o símbolo de interrupção) e a cota do nível da laje cortada fica numa linha tracejada com o triângulo."""
    janela, planta, ed, tipo = _janela(qtbot)
    planta.acoes_corte["completo"].trigger()
    for p in ((15.0, 1.0), (-1.0, 1.0), (5.0, -0.5)):    # vista para −y, 1,5 m: a fila de pilares e a V1 em y = 0
        planta.ponto_escolhido(p)
    corte = tipo.cortes[0]
    vistos = [i for i in planta.cena.items() if i.data(1) == "vista_corte" and i.data(2) == corte.id]
    from estructo import corte_rebatido as cr
    esperado = cr.vista_alem_do_plano(ed, tipo.id, corte.a, corte.b, corte.profundidade)
    assert len(vistos) == 4 * len(esperado) and {x.tipo for x in esperado} == {"Pilar", "Viga", "Laje"}
    textos = [i.text() for i in planta.cena.items() if i.data(1) == "nivel_corte" and hasattr(i, "text")]
    assert textos == [planta._texto_nivel_corte(3.0)] and textos[0].startswith("N: +3,00")
    # o corte (com a vista) fica fora da planta e dentro da caixa dos cortes
    fora = planta.caixa_cortes.adjusted(-1e-6, -1e-6, 1e-6, 1e-6)
    cantos = [q for i in vistos for q in (i.path().boundingRect().topLeft(), i.path().boundingRect().bottomRight())]
    assert all(fora.contains(q) for q in cantos)          # (as linhas verticais têm caixa de largura zero)
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
