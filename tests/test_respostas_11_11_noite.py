"""J.17: respostas do Eng. Rodrigo às pendências (11/11/2026 19h00–19h17): borda do pilar sobre a hachura, traços a 45° do
pilar que nasce (em test_planta), viga mais larga que o pilar, prioridade de clique eliminada (em test_pedidos_j15)."""
from __future__ import annotations

import pytest

from estructo import planta as pl
from tests.test_cortes_edicao import _janela


def test_viga_mais_larga_que_o_pilar_mantem_a_face_da_ponta():
    """Oráculo (manual): faixa de x −2 a 0, y de −0,2 a 0,2 (b = 40 cm), ponta (0; 0) para +x. Pilar de x 0,1 a 0,3 e
    y −0,25 a 0,1: o canto (0; −0,2) encontraria o pilar em x = 0,1, mas o (0; 0,2) passa ao lado. A face da ponta fica
    em x = 0 (os quatro vértices não mudam)."""
    faixa = ((-2.0, -0.2), (0.0, -0.2), (0.0, 0.2), (-2.0, 0.2))
    pilar = ((0.1, -0.25), (0.3, -0.25), (0.3, 0.1), (0.1, 0.1))
    assert pl.encostar_no_apoio(faixa, (0.0, 0.0), (1.0, 0.0), pilar) == faixa
    # pilar mais largo que a viga (y −0,3 a 0,3): os dois cantos avançam 0,1 até a face x = 0,1
    largo = ((0.1, -0.3), (0.3, -0.3), (0.3, 0.3), (0.1, 0.3))
    assert pl.encostar_no_apoio(faixa, (0.0, 0.0), (1.0, 0.0), largo) == (
        (-2.0, -0.2), (0.1, -0.2), (0.1, 0.2), (-2.0, 0.2))


def test_borda_do_pilar_por_cima_da_hachura(qtbot):
    """19h00: no pilar que continua, a hachura inclinada fica por baixo da linha de borda (a borda é traçada de novo
    por cima, com a mesma caneta do contorno)."""
    _j, planta, _ed, _tipo = _janela(qtbot)
    continua = [f for f in planta.figuras if f.camada == "ativo" and f.tipo == "Pilar" and f.preenchimento == "hachura"]
    assert continua
    item = next(i for i in planta.cena.items() if i.data(0) == continua[0].elemento_id and i.childItems()
                and any(c.data(1) == "detalhe" for c in i.childItems()))
    filhos = [c.data(1) for c in item.childItems()]
    assert filhos.index("borda_por_cima") > filhos.index("detalhe")
    borda = item.childItems()[filhos.index("borda_por_cima")]
    assert borda.pen().color() == item.pen().color() and borda.pen().widthF() == item.pen().widthF()


def test_cota_perdida_volta_a_ter_ancora_no_vertice_novo():
    """D-63 (19h00): a cota amarrada ao P1 fica perdida quando o P1 é apagado; arrastar cada ponto medido para um
    vértice de outro pilar amarra de novo (oráculo: a chave da âncora é a do vértice escolhido e a cota deixa de
    estar perdida)."""
    from estructo.desenho.cotas import ancora_no_ponto, mapa_de_ancoras, pontos_da_cota
    from estructo.modelo import comandos as cm
    from tests.test_pedidos_11_11_noite import _cadeia
    from tests.test_vista_planta import _pav
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    tipo, e1, _e2 = _cadeia(ed)
    p1 = e1.ancoras[0].split("|", 1)[0]
    cm.aplicar(ed, cm.apagar(ed, [p1]))
    tipo = _pav(ed, "Tipo")
    assert pontos_da_cota(e1, mapa_de_ancoras(ed, tipo))[1]          # perdida
    mapa = mapa_de_ancoras(ed, tipo)
    p2 = next(p for p in ed.pilares if abs(p.x - 4.5) < 1e-9 and abs(p.y) < 1e-9)
    cantos = [tuple(q) for k, q in mapa.items() if k.startswith(p2.id + "|") and "e" not in k.split("|")[1]
              and "f" not in k.split("|")[1]]
    novos = cantos[:2]
    assert len(novos) == 2 and novos[0] != novos[1]
    for k, q in enumerate(novos):
        cm.aplicar(ed, cm.mover_vertice(ed, e1.id, k, q, tipo.id))
    mapa = mapa_de_ancoras(ed, tipo)
    assert e1.ancoras[:2] == [ancora_no_ponto(mapa, novos[0]), ancora_no_ponto(mapa, novos[1])]
    assert all(a.startswith(p2.id + "|") for a in e1.ancoras[:2])
    pontos, perdida = pontos_da_cota(e1, mapa)
    assert not perdida and [tuple(p) for p in pontos[:2]] == novos


def test_predefinidos_com_titulo_editavel_gravado_no_programa(qtbot):
    """D-72 (19h00): o título do Predefinido se edita e fica gravado no programa; vazio volta ao nome de fábrica."""
    from estructo_ui.janelas.parametros_planta import JanelaParametrosPlanta
    janela, planta, _ed, _tipo = _janela(qtbot)
    dialogo = JanelaParametrosPlanta(planta.parametros_efetivos(), planta.esquema(), janela.grupos_parametros_planta(),
                                     janela, titulos=janela.titulos_parametros_planta())
    qtbot.addWidget(dialogo)
    dialogo.tituloMudou.connect(janela.gravar_titulo_parametros_planta)
    dialogo.renomear_grupo("Predefinido 1", "Só estrutura")
    assert dialogo.botoes["Predefinido 1"].text() == "Só estrutura"
    assert janela.titulos_parametros_planta() == {"Predefinido 1": "Só estrutura"}
    outro = JanelaParametrosPlanta(planta.parametros_efetivos(), planta.esquema(), {}, janela,
                                   titulos=janela.titulos_parametros_planta())
    qtbot.addWidget(outro)
    assert outro.botoes["Predefinido 1"].text() == "Só estrutura" and outro.botoes["Predefinido 2"].text() == "Predefinido 2"
    outro.tituloMudou.connect(janela.gravar_titulo_parametros_planta)
    outro.renomear_grupo("Predefinido 1", "  ")
    assert janela.titulos_parametros_planta() == {} and outro.botoes["Predefinido 1"].text() == "Predefinido 1"


def test_gravar_padrao_vai_para_o_programa_e_redefinir_volta_o_de_instalacao(qtbot):
    """D-72 (19h00): "Gravar padrão" grava nas configurações do programa (fora do projeto); "Redefinir padrão do
    aplicativo", nos critérios, apaga as preferências gravadas, mantendo os recentes e a janela."""
    from estructo_ui.janelas.criterios import JanelaCriterios
    janela, _planta, _ed, _tipo = _janela(qtbot)
    janela.gravar_grupo_parametros_planta("padrao", {"item_x": True})
    janela.gravar_titulo_parametros_planta("Predefinido 2", "Fôrma limpa")
    janela.configuracoes.setValue("templates/recentes", ["a.estrt"])
    assert "padrao" in janela.grupos_parametros_planta()
    criterios = JanelaCriterios(janela.projeto, janela)
    qtbot.addWidget(criterios)
    chamadas = []
    criterios.redefinirPadraoApp.connect(lambda: chamadas.append(janela.redefinir_padrao_do_aplicativo(False)))
    criterios.botao_redefinir_app.click()
    assert chamadas == [True]
    assert janela.grupos_parametros_planta() == {} and janela.titulos_parametros_planta() == {}
    assert janela.configuracoes.value("templates/recentes")


# ---- arrasto e grips (regra de 19h08; pedidos de 19h34 e 19h38) -----------------------------------------------------

def _v1(tipo):
    return next(v for v in tipo.vigas if v.nome == "V1")


def test_arrastar_o_selecionado_com_o_botao_esquerdo_e_o_mover(qtbot):
    """19h08: botão esquerdo pressionado sobre o selecionado e arrasto = Mover (um Ctrl+Z). Oráculo: descer na V1 em
    (7; 0) e soltar em (7; 2) com o ortogonal desligado leva os dois pontos da V1 2 m para +y."""
    from tests.test_cortes_edicao import _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    janela.show()
    qtbot.waitExposed(janela)
    planta.definir_snaps(set())
    v1 = _v1(tipo)
    janela._ao_clicar_no_3d(v1.id, False)
    planta.enquadrar()
    inicio, fim = _pixel(planta, 7.0, 0.0), _pixel(planta, 7.0, 2.0)
    assert planta.elemento_em(inicio) == v1.id
    planta.clique(inicio)
    planta.resolver_ponto = lambda pos: ((7.0, 0.0), None)    # o ponto onde o botão desceu (sem erro de pixel)
    planta.arrastar_caixa(fim)
    assert planta.comando == "mover" and not planta.caixa_selecao.isVisible()
    planta.resolver_ponto = lambda pos: ((7.0, 2.0), None)
    planta.soltar_caixa(fim)
    planta.soltar_arrasto_da_selecao(fim)
    assert planta.comando is None
    assert _v1(tipo).pontos == [(0.0, 2.0), (14.0, 2.0)]
    janela.pilha_desfazer.undo()
    assert _v1(tipo).pontos == [(0.0, 0.0), (14.0, 0.0)]


def test_grip_sob_o_mouse_brilha(qtbot):
    from tests.test_cortes_edicao import _pixel
    janela, planta, _ed, tipo = _janela(qtbot)
    janela._ao_clicar_no_3d(_v1(tipo).id, False)
    g = next(g for g in planta.grips_vertice if (g.pos().x(), g.pos().y()) == (14.0, 0.0))
    planta.mover_cursor(_pixel(planta, 14.0, 0.0))
    assert planta._grip_brilhando is g and g.scale() == 1.5
    planta.mover_cursor(_pixel(planta, 7.0, 3.0))
    assert planta._grip_brilhando is None and g.scale() == 1.0


def test_grip_com_ortogonal_distancia_digitada_e_referencia_f(qtbot):
    """19h34: o grip anda com o ortogonal a partir dele; o número digitado é o deslocamento na direção do mouse.
    19h38: F pede a referência e o x;y digitado conta dela. Oráculos (manuais): ponta (14; 0), mouse em (16; 0,3) com o
    ortogonal → (16; 0); "100" (cm) com o mouse para +x → (15; 0); referência (14; 3) e "100;-300" (cm) → (15; 0)."""
    from tests.test_cortes_edicao import _pixel
    janela, planta, _ed, tipo = _janela(qtbot)
    janela._ao_clicar_no_3d(_v1(tipo).id, False)
    planta.definir_snaps({"Ortogonal"})
    assert planta.pegar_vertice(_pixel(planta, 14.0, 0.0))
    assert planta.ponto_de_referencia() == (14.0, 0.0)
    ponto, _snap = planta.resolver_ponto(_pixel(planta, 16.0, 0.3))
    assert ponto[1] == pytest.approx(0.0, abs=1e-9) and ponto[0] == pytest.approx(16.0, abs=0.2)
    resolver = planta.resolver_ponto
    planta.resolver_ponto = lambda pos: ((14.0, 0.0), None)    # soltar no próprio grip (sem erro de pixel)
    planta.soltar_vertice(_pixel(planta, 14.0, 0.0))          # sem arrasto: o grip fica escolhido (clique-clique)
    planta.resolver_ponto = resolver
    assert planta._grip_pendente is not None
    planta.mover_cursor(_pixel(planta, 18.0, 0.0))
    assert planta.digitar("100")
    assert _v1(tipo).pontos == [(0.0, 0.0), pytest.approx((15.0, 0.0))]
    janela.pilha_desfazer.undo()
    # F: referência em (14; 3); "100;-300" (cm): (14 + 1; 3 − 3) = (15; 0)
    janela._ao_clicar_no_3d(_v1(tipo).id, False)
    assert planta.pegar_vertice(_pixel(planta, 14.0, 0.0))
    assert planta.referencia_no_grip()
    planta.soltar_vertice(_pixel(planta, 14.0, 0.0))          # o arrasto virou clique-clique: soltar não aplica
    assert _v1(tipo).pontos == [(0.0, 0.0), (14.0, 0.0)]
    planta.definir_snaps(set())
    planta.clique(_pixel(planta, 14.0, 3.0))
    assert planta.referencia == pytest.approx((14.0, 3.0), abs=0.3)          # o clique (sem snap) virou referência
    planta.referencia = (14.0, 3.0)
    assert planta.digitar("100;-300")
    assert _v1(tipo).pontos == [(0.0, 0.0), pytest.approx((15.0, 0.0))]
    assert planta.referencia is None and planta.auxiliar is None


def test_arrastar_sobre_corte_escolhido_abre_a_caixa(qtbot):
    """Revisão do J.17: com só um corte escolhido, o botão pressionado sobre a linha dele e arrastado abre a caixa de
    seleção (o Mover não vale para corte) em vez de dar erro."""
    from PySide6.QtCore import QPointF
    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    planta.acoes_corte["edificio"].trigger()
    for p in ((5.0, -2.0), (5.0, 12.0), (3.0, 4.0)):
        planta.ponto_escolhido(p)
    planta.cancelar()
    planta.cancelar()
    corte = ed.cortes[0]
    janela._ao_clicar_no_3d(corte.id, False)
    a = _pixel(planta, 5.0, -1.0)
    assert planta.elemento_em(a) == corte.id
    planta._caixa = (QPointF(a), False, corte.id)
    planta.arrastar_caixa(a + QPointF(40, 40))
    assert planta.comando is None and planta.caixa_selecao.isVisible() and planta._caixa is not None
