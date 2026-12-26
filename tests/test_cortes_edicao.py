"""J.1h: cortes da planta escolhidos pelo clique, na cor da seleção, apagados com Delete (Ctrl+Z desfaz)."""
from __future__ import annotations

import math

import pytest
from PySide6.QtCore import QPointF, Qt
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
    planta.snaps_ligados = planta.snaps_ligados - {"Ortogonal"}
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
    # só o corte: Mover e Copiar não começam; no menu só Apagar, Ir para o Corte (18h25), Mostrar no 3D
    # Layers (IU.LM1: o corte tem o layer «Cortes») e Grupos (MET.22g: o corte também entra em grupo)
    assert not janela.mover_selecao() and not janela.copiar_selecao()
    menu = janela.menu_da_planta(planta, corte.id)
    ligados = {a.text().split("\t")[0] for a in menu.actions() if a.isEnabled() and a.text()}
    assert ligados == {"Apagar", "Grupos", "Ir para o Corte", "Layers", "Mostrar no 3D"}
    # viga e corte juntos: o Mover leva a viga e deixa o corte
    viga = tipo.vigas[0]
    janela._selecionar_do_3d(frozenset({corte.id, viga.id}))
    x0 = viga.pontos[0][0]
    assert janela._ids_do_modelo() == [viga.id]
    assert janela._mover(planta, (0.0, 0.0), (0.05, 0.0))          # 5 cm: a viga continua no pilar (C-04)
    assert ed.cortes[0].a == (5.0, -2.0)
    assert viga.pontos[0][0] == pytest.approx(x0 + 0.05)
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


# --- J.1q: corte da planta mostrado no 3D --------------------------------------------------------------------------
def test_mostrar_corte_no_3d_pelo_menu(qtbot):
    """O botão direito no corte escolhido oferece Mostrar no 3D; a vista 3D ao lado da planta liga a região do corte
    (plano, laterais e fundo da caixa de escopo), fica ortogonal de frente para o plano, e o menu Corte do 3D mostra a
    letra; desmarcar tira o corte. Plano ou caixa de corte do 3D trocam o corte da planta."""
    from estructo.cena3d import RegiaoCorte
    janela, planta, ed, tipo = _janela(qtbot)
    janela.definir_arranjo("Planta e 3D")
    editor = janela.abas_centrais.currentWidget()
    planta, vista = editor.plantas["Planta"], editor.vistas3d["3D"]
    planta.acoes_corte["completo"].trigger()
    for p in ((-1.0, 2.0), (12.0, 2.0), (3.0, 4.0)):       # profundidade 2 para y positivo (esquerda de a → b)
        planta.ponto_escolhido(p)
    planta.cancelar()
    planta.cancelar()
    corte = tipo.cortes[0]
    janela._ao_clicar_no_3d(corte.id, False)
    menu = janela.menu_da_planta(planta, corte.id)
    (acao,) = [a for a in menu.actions() if a.objectName() == "mostrarCorte3d"]
    assert acao.isEnabled()
    acao.trigger()
    assert isinstance(vista.cena.corte, RegiaoCorte) and len(vista.cena.corte.planos()) == 4
    assert vista.cena.camera.ortogonal and vista.cena.camera.posicao[1] < 2.0
    assert vista.corte_planta.isChecked() and vista.corte.text() == f"Corte: {corte.titulo}"
    assert janela.janelas_3d == []                     # usou a vista 3D do modelador
    vista.corte_planta.setChecked(False)
    assert vista.cena.corte is None and vista.corte.text() == "Corte"
    janela.mostrar_corte_no_3d(corte.id, planta)
    vista.plano_corte.setChecked(True)                   # o plano do 3D troca o corte da planta
    assert not vista.corte_planta.isChecked() and not isinstance(vista.cena.corte, RegiaoCorte)
    editor.fechar_vistas3d()
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_mostrar_corte_no_3d_sem_vista_abre_janela(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)              # arranjo "Só planta"
    planta.botao_corte.setChecked(True)
    planta.ponto_escolhido((2.0, -1.0))
    planta.ponto_escolhido((2.0, 3.0))
    corte = tipo.cortes[0]
    vista = janela.mostrar_corte_no_3d(corte.id, planta)
    (propria,) = janela.janelas_3d
    assert vista is propria.vista and len(vista.cena.corte.planos()) == 3     # corte local: sem fundo
    assert janela.mostrar_corte_no_3d("nada") is None
    propria.close()
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_simbolo_de_corte_triangulo_na_ponta_e_textos_girados(qtbot):
    """Correções de 09/11/2026 20h54: o triângulo do símbolo fica na ponta de fora da linha e a letra entre a linha e o
    triângulo; 20h53: os textos do corte giram com ele. Corte do edifício vertical de (5; −2) a (5; 12): a leitura é
    de baixo para cima (90°). Medidas em mm de papel (figura do Eng. Rodrigo de 21/11/2026 23h12): triângulo da
    ponta (0) a 2,86 mm dela, hachurado; letra centrada a 8,11 − 3,1 = 5,01 mm da ponta."""
    from estructo import planta as pl
    janela, planta, ed, tipo = _janela(qtbot)
    planta.acoes_corte["edificio"].trigger()
    for p in ((5.0, -2.0), (5.0, 12.0), (3.0, 4.0)):
        planta.ponto_escolhido(p)
    planta.cancelar()
    planta.cancelar()
    corte = ed.cortes[0]
    mm = lambda v: pl.altura_no_modelo(v, planta.escala_vista)     # noqa: E731
    tris = [i for i in planta.cena.items() if i.data(1) == "seta_corte" and i.data(2) == corte.id
            and i.data(7) == "triangulo"]
    assert len(tris) == 2
    for tri in tris:
        ys = [tri.path().elementAt(k).y for k in range(3)]
        ponta = -2.0 if min(ys) < 5 else 12.0
        dist = sorted(abs(y - ponta) for y in ys)
        assert dist[0] == pytest.approx(0.0, abs=1e-6) and dist[-1] == pytest.approx(mm(2.86), abs=1e-6)
        assert tri.path().elementCount() > 4 + 2 * 5                # contorno e as linhas da hachura
    letras = [i for i in planta.cena.items() if i.data(1) == "titulo_corte" and i.data(2) == corte.id]
    assert len(letras) == 2 and all(t.data(3) == pytest.approx(90.0) for t in letras)
    assert sorted(min(abs(t.pos().y() + 2.0), abs(t.pos().y() - 12.0)) for t in letras) == pytest.approx(
        [mm(5.01)] * 2, abs=1e-6)
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_caixa_de_escopo_nao_rouba_o_clique_de_dentro(qtbot):
    """22/11/2026 (Eng. Rodrigo): dentro da caixa de escopo o clique vai aos elementos; a caixa só pega no traço."""
    from estructo_ui.planta.vista import ITENS_DO_CORTE
    janela, planta, ed, tipo = _janela(qtbot)
    planta.resize(900, 650)
    planta.enquadrar()
    planta.acoes_corte["edificio"].trigger()
    for p in ((5.0, -2.0), (5.0, 12.0), (3.0, 4.0)):     # caixa de x = 3 a 5, y = −2 a 12
        planta.ponto_escolhido(p)
    planta.cancelar()
    planta.cancelar()
    dentro = planta.canvas.mapFromScene(QPointF(4.0, 5.0))
    assert not [i for i in planta.canvas.items(dentro.x(), dentro.y()) if i.data(1) == "escopo_corte"]
    traco = planta.canvas.mapFromScene(QPointF(3.0, 5.0))       # o lado de trás da caixa
    perto = planta.canvas.items(traco.x() - 2, traco.y() - 2, 5, 5)
    assert any(i.data(1) in ITENS_DO_CORTE for i in perto)


def test_na_plotagem_so_o_simbolo_e_a_letra_do_corte(qtbot):
    """22/11/2026 (Eng. Rodrigo): no modo de plotagem o corte mostra só o símbolo e a letra; a linha tracejada que
    cruza a planta e a caixa de escopo ficam só na edição."""
    janela, planta, ed, tipo = _janela(qtbot)
    planta.acoes_corte["edificio"].trigger()
    for p in ((5.0, -2.0), (5.0, 12.0), (3.0, 4.0)):
        planta.ponto_escolhido(p)
    planta.cancelar()
    planta.cancelar()
    tipos = lambda: {i.data(1) for i in planta.cena.items()}      # noqa: E731
    assert {"linha_corte", "escopo_corte", "seta_corte", "titulo_corte"} <= tipos()
    planta.definir_estado_plotagem("formas")
    assert "linha_corte" not in tipos() and "escopo_corte" not in tipos()
    assert {"seta_corte", "titulo_corte"} <= tipos()
    planta.definir_estado_plotagem("modelador")
    assert {"linha_corte", "escopo_corte"} <= tipos()



@pytest.mark.parametrize("ortho, pontas, alca, cursor, esperado", [
    (True, ((5.0, -2.0), (5.0, 12.0)), "b", (5.7, 14.0), (5.0, 14.0)),    # vertical esticado: x fica
    (True, ((5.0, -2.0), (5.0, 12.0)), "a", (4.6, 1.0), (5.0, 1.0)),      # vertical encurtado pela outra ponta
    (True, ((-2.0, 3.0), (12.0, 3.0)), "b", (9.0, 2.4), (9.0, 3.0)),      # horizontal encurtado: y fica
    (True, ((1.0, 1.0), (4.0, 5.0)), "b", (6.0, 7.5), (1.0, 7.5)),        # inclinado: 90° a partir da ponta fixa
    (False, ((5.0, -2.0), (5.0, 12.0)), "b", (5.7, 14.0), (5.7, 14.0)),   # ortogonal desligado: alça livre
])
def test_grip_da_ponta_do_corte_segue_o_ortogonal(qtbot, ortho, pontas, alca, cursor, esperado):
    """Pedido de 23/11/2026: com o ortogonal ligado, esticar ou encurtar um corte horizontal ou vertical mantém o
    alinhamento (e a ponta de um corte inclinado trava em 0°/90°); desligado, a alça move livremente."""
    janela, planta, ed, tipo = _janela(qtbot)
    planta.botao_corte.setChecked(True)
    planta.ponto_escolhido(pontas[0])
    planta.ponto_escolhido(pontas[1])
    corte = tipo.cortes[0]
    planta.snaps_ligados = (planta.snaps_ligados | {"Ortogonal"}) if ortho else (planta.snaps_ligados - {"Ortogonal"})
    planta._arrasto_corte = (corte, alca)
    planta.resolver_ponto = lambda pos: (cursor, None)
    planta.soltar_grip_corte(_pixel(planta, *cursor))
    novo = tipo.cortes[0]
    assert getattr(novo, alca) == pytest.approx(esperado)
    outra = "b" if alca == "a" else "a"
    assert getattr(novo, outra) == pytest.approx(getattr(corte, outra))
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_secao_rebatida_sem_linha_no_encontro_e_borda_de_1px(qtbot):
    """Pedido de 23/11/2026 10h23: a seção rebatida (laje + viga) é uma peça só, sem a linha no encontro da laje com a
    viga; as partes são preenchidas sem borda e o contorno da união tem 1 px."""
    from estructo import corte_rebatido as cr
    janela, planta, ed, tipo = _janela(qtbot)
    planta.botao_corte.setChecked(True)
    planta.ponto_escolhido((2.0, -1.0))                  # corte local atravessando a viga V1 (y = 0) e a laje
    planta.ponto_escolhido((2.0, 3.0))
    corte = tipo.cortes[0]
    partes = [i for i in planta.cena.items() if i.data(1) == "corte" and i.data(2) == corte.id]
    assert len(partes) >= 2                               # viga e laje cortadas
    assert all(i.pen().style() == Qt.PenStyle.NoPen for i in partes)
    (borda,) = [i for i in planta.cena.items() if i.data(1) == "borda_corte" and i.data(2) == corte.id]
    assert borda.pen().widthF() == pytest.approx(1.0) and borda.pen().isCosmetic()
    # as partes que se tocam viram um contorno só: tantos anéis quanto peças desconectadas
    secoes = cr.secoes_do_pavimento(ed, tipo.id, corte.a, corte.b, "local")
    assert len(borda.path().toSubpathPolygons()) < len(secoes)
    # 10h23: preenchimento em cinza médio (ACI 252), mais claro que a laje (ACI 250); na plotagem, ACI 254
    from estructo.desenho.esquema_plotagem import cor_aci
    assert all(i.brush().color().name().upper() == cor_aci(252, planta.fundo_e_escuro()).upper() for i in partes)
    assert planta.esquema().propriedades("Corte", "secao", "formas").hachura_nivel == 254
    # 10/12/2026 (Eng. Rodrigo, OBRA-3 R02 folha 023: «elimine essa linha de fechamento dos cortes (lado de
    # continuidade da laje)»; substitui o contorno que seguia a interrupção, de 23/11 10h24): partes retangulares e a
    # borda aberta na ponta cortada da laje (nenhum trecho da borda sobre a ponta)
    interrompidas = [x for x in secoes if x.interrompida_inicio or x.interrompida_fim]
    assert interrompidas
    assert sum(len(i.path().toSubpathPolygons()[0]) - 1 for i in partes) == 4 * len(secoes)
    sinal = cr.sinal_de_leitura(corte.a, corte.b)
    cota = ed.instancias_de(tipo.id)[0].cota
    for x in interrompidas:
        u = x.u1 if x.interrompida_fim else x.u0
        pts = [(q.x(), q.y()) for poli in borda.path().toSubpathPolygons() for q in poli]
        ponta = (cr.rebater(corte.a, corte.b, u, x.z0, cota, sinal), cr.rebater(corte.a, corte.b, u, x.z1, cota, sinal))
        # nenhum segmento da borda liga as duas quinas da ponta
        assert not any(math.dist(p, ponta[0]) < 1e-6 and math.dist(q, ponta[1]) < 1e-6
                       or math.dist(p, ponta[1]) < 1e-6 and math.dist(q, ponta[0]) < 1e-6
                       for p, q in zip(pts, pts[1:]))
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
