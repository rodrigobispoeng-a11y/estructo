"""Pedidos de 11/11/2026 18h25–18h30: grupos no Mover (eixos e cadeia de cotas), atalhos do Medir, Ir para o Corte,
caixa de seleção nos desenhos, brilho do título, grips do texto do furo, escala do título e caixa flutuante do texto."""
from __future__ import annotations

import math

import pytest
from PySide6.QtCore import QPointF, QRectF, Qt

from estructo.desenho.cotas import ancora_no_ponto, mapa_de_ancoras
from estructo.modelo import CortePlanta, DesenhoPlanta, Eixo, FuroViga
from estructo.modelo import comandos as cm
from tests.test_cortes_edicao import _janela
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


# ---- Mover: eixos criados juntos (18h25) -----------------------------------------------------------------------------
# Oráculo (manual): mover (1; 0,5) soma 1 em x e 0,5 em y a todas as pontas dos eixos do grupo; o eixo de outro grupo
# e o eixo solto ficam onde estão.

def _eixos(ed):
    a = Eixo("A", pontos=[(0.0, -2.0), (0.0, 12.0)], grupo="g1")
    b = Eixo("B", pontos=[(4.5, -2.0), (4.5, 12.0)], grupo="g1")
    um = Eixo("1", pontos=[(-2.0, 0.0), (16.0, 0.0)], grupo="g2")
    solto = Eixo("X", pontos=[(-2.0, 7.0), (16.0, 7.0)])
    ed.eixos += [a, b, um, solto]
    return a, b, um, solto


def test_mover_um_eixo_move_os_eixos_do_mesmo_grupo():
    ed = edificio_exemplo()
    a, b, um, solto = _eixos(ed)
    dif = cm.mover(ed, [a.id], 1.0, 0.5)
    cm.aplicar(ed, dif)
    assert a.pontos == [(1.0, -1.5), (1.0, 12.5)] and b.pontos == [(5.5, -1.5), (5.5, 12.5)]
    assert um.pontos == [(-2.0, 0.0), (16.0, 0.0)] and solto.pontos == [(-2.0, 7.0), (16.0, 7.0)]
    cm.aplicar(ed, cm.mover(ed, [solto.id], 0.0, 1.0))           # sem grupo: só ele
    assert solto.pontos == [(-2.0, 8.0), (16.0, 8.0)] and b.pontos == [(5.5, -1.5), (5.5, 12.5)]


def test_copia_do_grupo_forma_grupo_novo():
    ed = edificio_exemplo()
    a, b, _um, _solto = _eixos(ed)
    dif = cm.copiar(ed, [a.id, b.id], 20.0, 0.0)
    novos = [e.objeto for e in dif.criados]
    assert len({x.grupo for x in novos}) == 1 and novos[0].grupo not in ("", "g1")


def test_malha_de_eixos_grava_um_grupo_por_direcao(qtbot, monkeypatch):
    janela, _planta, ed, _tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "abrir_malha_eixos", lambda origem: {
        "origem": (0.0, 0.0), "espacos_x": [5.0, 5.0], "espacos_y": [4.0], "angulo": 0.0, "extensao": 1.0,
        "primeiro_x": "1", "primeiro_y": "A"})
    assert janela.malha_de_eixos()
    numeros = [x for x in ed.eixos if x.nome in ("1", "2", "3")]
    letras = [x for x in ed.eixos if x.nome in ("A", "B")]
    assert len(numeros) == 3 and len(letras) == 2
    assert len({x.grupo for x in numeros}) == 1 and len({x.grupo for x in letras}) == 1
    assert numeros[0].grupo != letras[0].grupo and numeros[0].grupo


# ---- Mover: cota em cadeia com o cadeado travado (18h25) -------------------------------------------------------------
# P1 20/40 em (0;0) no Tipo: cantos de baixo (−0,1;−0,2) e (0,1;−0,2). Cadeia de dois elos, linha em y = −0,8:
# elo 1 de (−0,1;−0,2) a (0,1;−0,2), amarrado aos cantos; elo 2 de (0,1;−0,2) a (2;−0,2), comum.
# Oráculo (manual): mover o elo 2 por (0; −0,5) leva a linha dos dois a y = −1,3 e os pontos medidos ficam.

def _cadeia(ed, travada=True):
    tipo = _pav(ed, "Tipo")
    mapa = mapa_de_ancoras(ed, tipo)
    ancoras = [ancora_no_ponto(mapa, (-0.1, -0.2)), ancora_no_ponto(mapa, (0.1, -0.2))] if travada else []
    if travada:
        assert all(ancoras)
    e1 = DesenhoPlanta("Cota linear", pontos=[(-0.1, -0.2), (0.1, -0.2), (0.0, -0.8)], orientacao="horizontal",
                       cadeia="c1", ancoras=ancoras)
    e2 = DesenhoPlanta("Cota linear", pontos=[(0.1, -0.2), (2.0, -0.2), (1.0, -0.8)], orientacao="horizontal",
                       cadeia="c1")
    tipo.desenhos += [e1, e2]
    return tipo, e1, e2


def test_mover_cota_da_cadeia_travada_move_a_linha_da_cadeia():
    ed = edificio_exemplo()
    _tipo, e1, e2 = _cadeia(ed)
    cm.aplicar(ed, cm.mover(ed, [e2.id], 0.0, -0.5))
    assert e1.pontos[:2] == [(-0.1, -0.2), (0.1, -0.2)] and e2.pontos[:2] == [(0.1, -0.2), (2.0, -0.2)]
    assert e1.pontos[2] == pytest.approx((0.0, -1.3)) and e2.pontos[2] == pytest.approx((1.0, -1.3))


def test_cadeia_destravada_move_so_a_cota_escolhida():
    ed = edificio_exemplo()
    _tipo, e1, e2 = _cadeia(ed, travada=False)
    cm.aplicar(ed, cm.mover(ed, [e2.id], 0.0, -0.5))
    assert e1.pontos == [(-0.1, -0.2), (0.1, -0.2), (0.0, -0.8)]
    assert e2.pontos == [pytest.approx((0.1, -0.7)), pytest.approx((2.0, -0.7)), pytest.approx((1.0, -1.3))]


def test_grip_da_linha_da_cadeia_travada_leva_os_elos():
    ed = edificio_exemplo()
    tipo, e1, e2 = _cadeia(ed)
    cm.aplicar(ed, cm.mover_vertice(ed, e1.id, 2, (0.0, -1.0), tipo.id))   # a linha desce 0,2
    assert e1.pontos[2] == pytest.approx((0.0, -1.0)) and e2.pontos[2] == pytest.approx((1.0, -1.0))
    assert e2.pontos[:2] == [(0.1, -0.2), (2.0, -0.2)]


# ---- Medir: D + Enter e Shift+F9 (18h25) -----------------------------------------------------------------------------

def test_medir_pela_letra_d_e_pelo_shift_f9(qtbot):
    from estructo_ui.comandos import ABREVIATURAS, ATALHOS_PADRAO
    assert ABREVIATURAS["D"] == "ferramentas.medir" and ATALHOS_PADRAO["ferramentas.medir"] == "Shift+F9"
    janela, planta, _ed, _tipo = _janela(qtbot)
    assert janela.registro.atalho("ferramentas.medir") == "Shift+F9"
    assert janela.executar_linha("d")
    assert planta.botao_medir.isChecked()


# ---- Ir para o Corte (18h25) ----------------------------------------------------------------------------------------

def test_ir_para_o_corte_abre_a_elevacao_do_corte(qtbot):
    janela, planta, ed, _tipo = _janela(qtbot)
    corte = CortePlanta("A", a=(7.0, -1.5), b=(7.0, 13.5), tipo="edificio", profundidade=3.0)
    ed.cortes.append(corte)
    planta.redesenhar()
    janela._selecao_3d = frozenset({corte.id})
    menu = janela.menu_da_planta(planta, corte.id)
    acao = next(a for a in menu.actions() if a.objectName() == "irParaCorte")
    assert acao.isEnabled() and acao.text() == "Ir para o Corte"
    nova = janela.ir_para_o_corte(corte.id)
    qtbot.addWidget(nova)
    assert nova is not None and nova in janela.janelas_3d
    assert "Corte A" in nova.windowTitle()
    assert nova.vista.corte_planta.isChecked() and nova.vista.ortogonal.isChecked()
    sem = CortePlanta("B", a=(1.0, 1.0), b=(1.0, 1.0), tipo="edificio")
    ed.cortes.append(sem)
    assert janela.ir_para_o_corte(sem.id) is None


# ---- Caixa de seleção pega os desenhos (18h26) -----------------------------------------------------------------------

def test_caixa_de_selecao_pega_desenhos_e_eixos(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    texto = DesenhoPlanta("Texto", pontos=[(30.0, 30.0)], texto="ABC")
    tipo.desenhos.append(texto)
    eixo = Eixo("Z", pontos=[(40.0, 20.0), (40.0, 50.0)])
    ed.eixos.append(eixo)
    planta.redesenhar()
    # janela (esquerda → direita): só o que fica todo dentro
    caixa = QRectF(QPointF(29.0, 29.0), QPointF(35.0, 33.0)).normalized()
    pegos = planta.elementos_na_caixa(caixa, True)
    assert texto.id in pegos and eixo.id not in pegos
    # cruzamento: a caixa corta o eixo no meio (as pontas ficam fora)
    corta = QRectF(QPointF(39.0, 30.0), QPointF(41.0, 31.0)).normalized()
    assert eixo.id in planta.elementos_na_caixa(corta, False)
    assert eixo.id not in planta.elementos_na_caixa(corta, True)
    # a caixa ao lado do eixo, sem tocar nele, não pega
    assert eixo.id not in planta.elementos_na_caixa(QRectF(41.0, 30.0, 1.0, 1.0), False)


def test_caixa_de_cruzamento_nao_pega_linha_inclinada_pelo_triangulo():
    from PySide6.QtGui import QPainterPath
    from estructo_ui.planta.vista import _caminho_cruza
    # linha de (0;0) a (10;10): a caixa (6..8 × 1..3) fica abaixo dela (y < x), no triângulo que o Qt fecharia
    caminho = QPainterPath()
    caminho.moveTo(0, 0)
    caminho.lineTo(10, 10)
    assert not _caminho_cruza(caminho, QRectF(6.0, 1.0, 2.0, 2.0))
    assert _caminho_cruza(caminho, QRectF(4.0, 4.5, 2.0, 1.0))      # cruza a linha em x = 4,5..5,5


# ---- Brilho do título: retângulo pontilhado (18h27) ------------------------------------------------------------------

def test_brilho_do_titulo_e_um_retangulo_pontilhado(qtbot):
    janela, planta, ed, _tipo = _janela(qtbot)
    janela.show()
    pilar = next(f for f in planta.figuras if f.tipo == "Pilar" and f.camada == "ativo")
    titulo = planta.rotulos[pilar.elemento_id]
    centro = titulo.mapToScene(titulo.boundingRect().center())
    pos = planta.canvas.mapFromScene(centro)
    planta.mover_cursor(QPointF(pos))
    assert planta.brilho.isVisible() and planta.brilho_id == "titulo:" + pilar.elemento_id
    assert planta.brilho.pen().style() == Qt.PenStyle.CustomDashLine  # IU.F88: tracejado do TQS
    assert planta.brilho.brush().style() == Qt.BrushStyle.NoBrush
    # o retângulo envolve as letras do título; IU.F88 (Rodrigo, 14/12/2026): sem a dimensão embaixo
    caixa = planta.brilho.path().boundingRect()
    assert caixa.contains(titulo.mapRectToScene(titulo.caixa_das_letras()))
    dim = planta.rotulos_dim.get(pilar.elemento_id, (None,))[0]
    assert dim is None or not caixa.contains(dim.sceneBoundingRect().center())
    # no pilar, volta o brilho cheio
    anel = pilar.contornos[0]
    cx, cy = sum(p[0] for p in anel) / len(anel), sum(p[1] for p in anel) / len(anel)
    planta.mover_cursor(QPointF(planta.canvas.mapFromScene(QPointF(cx, cy))))
    assert planta.brilho_id == pilar.elemento_id and planta.brilho.pen().style() == Qt.PenStyle.NoPen


# ---- Grips do texto do furo (18h27) ----------------------------------------------------------------------------------
# Oráculo (manual): ponto automático (2; −0,3). Grip 0 em (2,5; −0,1) → deslocamento (0,5; 0,2). Depois o grip 1 em
# (2,5; 1,1), com a inserção em (2,5; −0,1): ângulo atan2(1,2; 0) = 90°.

def test_grips_do_texto_do_furo_no_dominio():
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    furo = FuroViga("F1", viga_id=tipo.vigas[0].id, posicao=2.0)
    tipo.furos_viga.append(furo)
    cm.aplicar(ed, cm.mover_vertice(ed, furo.id, 0, (2.5, -0.1), tipo.id, referencia=(2.0, -0.3)))
    assert furo.deslocamento_texto == pytest.approx((0.5, 0.2))
    cm.aplicar(ed, cm.mover_vertice(ed, furo.id, 1, (2.5, 1.1), tipo.id, referencia=(2.0, -0.3)))
    assert furo.angulo_texto == pytest.approx(math.pi / 2)
    with pytest.raises(cm.ComandoRecusado):
        cm.mover_vertice(ed, furo.id, 0, (0.0, 0.0), tipo.id)          # sem o ponto automático


def test_grips_do_texto_do_furo_na_planta(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    furo = FuroViga("F1", viga_id=tipo.vigas[0].id, posicao=2.0)
    tipo.furos_viga.append(furo)
    planta.redesenhar()
    planta.selecionar({furo.id})
    alvo = planta.vertices_do_grip()
    assert alvo is not None and alvo[0] == furo.id and len(alvo[1]) == 2
    ins, fim = alvo[1]
    assert ins == pytest.approx(planta.pontos_auto_furo[furo.id], abs=1e-6)
    assert fim[1] == pytest.approx(ins[1], abs=1e-6) and fim[0] > ins[0]         # na horizontal, à direita
    # mover pelo grip 0 até (ins + (0,4; 0,3)) e girar 90°: a primeira linha começa no ponto novo e sobe
    destino = (ins[0] + 0.4, ins[1] + 0.3)
    planta._aplicar_grip(furo.id, 0, alvo[1], destino)
    assert furo.deslocamento_texto == pytest.approx((0.4, 0.3))
    alvo = planta.vertices_do_grip()
    assert alvo[1][0] == pytest.approx(destino, abs=1e-6)
    planta._aplicar_grip(furo.id, 1, alvo[1], (destino[0], destino[1] + 1.0))
    assert furo.angulo_texto == pytest.approx(math.pi / 2)
    ins2, fim2 = planta.vertices_do_grip()[1]
    assert fim2[0] == pytest.approx(ins2[0], abs=1e-6) and fim2[1] > ins2[1]
    janela.pilha_desfazer.undo()
    assert furo.angulo_texto == 0.0


# ---- Título da planta: a escala é a metade do título (18h30) ---------------------------------------------------------
# Oráculo: Padrão 8 mm e 4 mm (pedido de 10/11/2026 04h59) → razão 2; título de 2,5 mm → escala de 1,25 mm.

def test_escala_do_titulo_e_metade_do_titulo(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    for altura in (8.0, 2.5):
        d = DesenhoPlanta("Título", pontos=[(5.0, -4.0)], texto="PLANTA", altura_texto=altura)
        tipo.desenhos.append(d)
        planta.redesenhar()
        itens = planta.itens_desenho[d.id]
        titulo = next(i for i in itens if i.data(5) == "titulo_planta")
        escala = next(i for i in itens if i.data(5) == "escala_planta")
        # mesma fonte nos dois: a altura impressa segue o fator de escala do item (m22, negativo pelo y invertido)
        assert titulo.font().pointSizeF() == escala.font().pointSizeF()
        assert titulo.transform().m22() == pytest.approx(2 * escala.transform().m22())
        tipo.desenhos.remove(d)


def test_titulo_do_modelo_de_exemplo_tem_8_mm():
    from estructo.modelo.elementos import ALTURA_TITULO_MM
    from tools.exemplo_3d import completar_modelo_de_teste
    e = completar_modelo_de_teste(edificio_exemplo())
    titulos = [d for p in e.pavimentos for d in p.desenhos if d.tipo == "Título"]
    assert titulos and all(d.altura_texto == ALTURA_TITULO_MM for d in titulos)
    assert {x.grupo for x in e.eixos} == {"eixos-letras", "eixos-numeros"}


# ---- Caixa flutuante do texto (18h30) --------------------------------------------------------------------------------

def test_dois_cliques_no_texto_abrem_a_caixa_flutuante(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    texto = DesenhoPlanta("Texto", pontos=[(3.0, 3.0)], texto="ABC")
    tipo.desenhos.append(texto)
    planta.redesenhar()
    janela._dois_cliques_no_elemento(texto.id)
    caixa = janela._caixa_texto
    qtbot.addWidget(caixa)
    assert caixa.isVisible() and caixa.texto.toPlainText() == "ABC"
    caixa.texto.setPlainText("NOVO TEXTO")
    caixa.altura.setValue(5.0)
    caixa.negrito.setChecked(True)
    caixa._definir_cor("#FF0000")
    caixa.angulo.setValue(90.0)
    assert set(caixa.campos()) == {"texto", "altura_texto", "negrito", "cor", "angulo"}
    caixa.aplicar()
    novo = next(d for d in tipo.desenhos if d.id == texto.id)
    assert (novo.texto, novo.altura_texto, novo.negrito, novo.cor) == ("NOVO TEXTO", 5.0, True, "#FF0000")
    assert novo.angulo == pytest.approx(math.pi / 2)
    assert caixa.campos() == {}                       # o próximo Aplicar compara com o gravado
    janela.pilha_desfazer.undo()
    antigo = next(d for d in tipo.desenhos if d.id == texto.id)
    assert antigo.texto == "ABC" and antigo.altura_texto == 2.5
    # num pilar, os dois cliques continuam abrindo as propriedades
    caixa.close()
    janela._caixa_texto = None
    pilar = ed.pilares[0]
    janela._dois_cliques_no_elemento(pilar.id)
    assert janela._caixa_texto is None


# ---- Segundo lote (18h36–18h45) --------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture)


def test_coordenada_digitada_leva_o_elemento_solto(janela_planta):  # noqa: F811
    """18h36: no lançamento do pilar, "3000;4000" (cm, sem referência: absoluta) leva a prévia a (30; 40) m enquanto
    se digita; mexer o mouse não a tira de lá; o Enter cria o pilar no ponto. Apagar o texto devolve a prévia ao
    cursor."""
    janela, planta, ed, _tipo = janela_planta
    janela.iniciar_comando("modelagem.pilar")
    planta.entrada.setText("3000;4000")
    assert planta.ponto_cursor == pytest.approx((30.0, 40.0))
    planta.mover_cursor(QPointF(10, 10))
    assert planta.ponto_cursor == pytest.approx((30.0, 40.0))
    planta.entrada.setText("3000;")                      # incompleto: a prévia volta ao mouse no próximo movimento
    planta.mover_cursor(QPointF(10, 10))
    assert planta.ponto_cursor != pytest.approx((30.0, 40.0))
    n = len(ed.pilares)
    planta.entrada.setText("3000;4000")
    assert planta.digitar(planta.entrada.text())
    assert len(ed.pilares) == n + 1 and (ed.pilares[-1].x, ed.pilares[-1].y) == pytest.approx((30.0, 40.0))


def test_botao_vista_3d_em_janela_separada(janela_planta):  # noqa: F811
    janela, _planta, _ed, _tipo = janela_planta
    antes = len(janela.janelas_3d)
    janela.registro.executar("ver.vista3d_janela")
    assert len(janela.janelas_3d) == antes + 1
    janela.janelas_3d[-1].close()


def test_viga_entre_dois_pilares(janela_planta):  # noqa: F811
    """18h38–18h39: dois pilares escolhidos + Enter → viga reta de (x; y) a (x; y) dos pilares, com a seção da barra.
    Três pilares: erro, nenhuma viga, e o comando continua esperando."""
    janela, planta, ed, tipo = janela_planta
    janela.iniciar_comando("modelagem.viga")
    janela.barra_opcoes.campos["b"].definir_valor(0.19)
    janela.barra_opcoes.campos["h"].definir_valor(0.55)
    assert janela.iniciar_viga_entre_pilares()
    assert "dois pilares" in janela.nome_comando.text().lower() or "dois pilares" in janela.dica_comando.text().lower()
    a = ed.pilares[0]
    # na diagonal (os pilares vizinhos já têm viga entre eles: a nova seria C-02, mesmo alinhamento)
    b = next(p for p in ed.pilares if abs(p.x - a.x) > 1e-6 and abs(p.y - a.y) > 1e-6)
    c = next(p for p in ed.pilares if p not in (a, b))
    nv = len(tipo.vigas)
    janela._selecionar_do_3d(frozenset({a.id, b.id, c.id}))
    assert not janela.concluir_viga_entre_pilares()
    assert len(tipo.vigas) == nv and "apenas dois pilares" in janela.statusBar().currentMessage().lower()
    janela._selecionar_do_3d(frozenset({a.id, b.id}))
    planta.repetirPedido.emit()                            # o Enter na planta
    assert len(tipo.vigas) == nv + 1
    viga = tipo.vigas[-1]
    assert {tuple(q) for q in viga.pontos} == {(a.x, a.y), (b.x, b.y)}
    assert (viga.b, viga.h) == pytest.approx((0.19, 0.55))
    assert janela._viga_entre_pilares is None
    janela.pilha_desfazer.undo()
    assert len(tipo.vigas) == nv


def test_shift_soma_a_selecao(janela_planta, qtbot):  # noqa: F811
    janela, planta, ed, _tipo = janela_planta
    janela.show()
    qtbot.waitExposed(janela)
    planta.enquadrar()
    a, b = ed.pilares[:2]
    pa = planta.canvas.mapFromScene(QPointF(a.x, a.y))
    pb = planta.canvas.mapFromScene(QPointF(b.x, b.y))
    assert planta.elemento_em(QPointF(pa)) == a.id
    qtbot.mouseClick(planta.canvas.viewport(), Qt.MouseButton.LeftButton, pos=pa)
    qtbot.mouseClick(planta.canvas.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, pos=pb)
    assert {a.id, b.id} <= set(janela._selecao_3d)


def test_propriedades_flutuam_no_centro_e_voltam_no_ok(janela_planta):  # noqa: F811
    janela, planta, ed, _tipo = janela_planta
    janela.show()
    pilar = ed.pilares[0]
    janela._selecionar_do_3d(frozenset({pilar.id}))
    janela._dois_cliques_no_elemento(pilar.id)
    painel = janela.painel_propriedades
    assert painel.isFloating() and janela.inspector.barra.botao_aplicar.text() == "OK"
    centro, meio = painel.frameGeometry().center(), janela.frameGeometry().center()
    assert abs(centro.x() - meio.x()) <= 40 and abs(centro.y() - meio.y()) <= 40
    janela.inspector.barra.aplicar.emit()
    assert not painel.isFloating() and janela.inspector.barra.botao_aplicar.text() == "Aplicar"
    menu = janela.menu_da_planta(planta, pilar.id)
    next(a for a in menu.actions() if a.text() == "Propriedades").trigger()
    assert painel.isFloating()
    janela.inspector.barra.cancelar.emit()
    assert not painel.isFloating()


def test_secao_repetida_sem_perguntar_e_dados_reabrem_a_janela(janela_planta, monkeypatch):  # noqa: F811
    """18h44: a janela de inserção só abre na primeira vez (sem seção do tipo); o lançamento seguinte repete a última
    seção. Os botões Dados do pilar, da viga e da laje abrem a janela de novo."""
    janela, planta, ed, tipo = janela_planta
    janela._secoes_da_barra = lambda _p: []          # 22/11/2026: edifício ainda sem seção de viga (lista do modelo)
    aberturas = []

    def abrir(janela_insercao):
        aberturas.append(janela_insercao)
        janela_insercao.campos["b"].definir_valor(0.14)
        janela_insercao.campos["h"].definir_valor(0.40)
        return True
    monkeypatch.setattr(janela, "abrir_janela_insercao", abrir)
    janela.iniciar_comando("modelagem.viga")
    assert len(aberturas) == 1
    planta.ponto_escolhido((30.0, 44.0))
    planta.ponto_escolhido((34.0, 44.0))
    planta.concluir_viga()
    assert (tipo.vigas[-1].b, tipo.vigas[-1].h) == pytest.approx((0.14, 0.40))
    planta.cancelar()
    janela.barra_opcoes.cancelar()
    janela._secoes_da_barra = lambda _p: []          # nem pela lista: vale a última seção lembrada
    janela.iniciar_comando("modelagem.viga")                # repetição: sem janela, com a última seção
    assert len(aberturas) == 1
    assert janela.barra_opcoes.campos["b"].valor() == pytest.approx(0.14)
    janela.barra_opcoes.cancelar()
    janela.registro.executar("vigas.dados")
    assert len(aberturas) == 2 and janela.barra_opcoes.comando == "modelagem.viga"


# ---- Revisão J.16 (regressões) ---------------------------------------------------------------------------------------

def test_mover_tudo_leva_a_cadeia_travada_inteira():
    """Oráculo (manual): mover todos os pilares e os dois elos por (1; 0) soma 1 em x a todos os pontos do elo 2
    (sem âncora): (1,1; −0,2), (3,0; −0,2), (2,0; −0,8). A cota não se solta do pilar."""
    ed = edificio_exemplo()
    _tipo, e1, e2 = _cadeia(ed)
    cm.aplicar(ed, cm.mover(ed, [p.id for p in ed.pilares] + [e1.id, e2.id], 1.0, 0.0))
    assert e2.pontos == [pytest.approx((1.1, -0.2)), pytest.approx((3.0, -0.2)), pytest.approx((2.0, -0.8))]


def test_caixa_do_texto_ok_sem_mexer_nao_grava(qtbot):
    janela, planta, _ed, tipo = _janela(qtbot)
    t = DesenhoPlanta("Texto", pontos=[(3.0, 3.0)], texto="ABC", angulo=0.4636476, altura_texto=2.3456)
    tipo.desenhos.append(t)
    planta.redesenhar()
    janela._dois_cliques_no_elemento(t.id)
    caixa = janela._caixa_texto
    qtbot.addWidget(caixa)
    assert caixa.campos() == {}
    caixa.altura.setValue(3.0)
    assert caixa.campos() == {"altura_texto": 3.0}


def test_esc_larga_a_coordenada_digitada(janela_planta):  # noqa: F811
    janela, planta, _ed, _tipo = janela_planta
    janela.iniciar_comando("modelagem.pilar")
    planta.entrada.setText("3000;4000")
    for _ in range(4):
        planta.cancelar()
    janela.barra_opcoes.cancelar()
    planta.mover_cursor(QPointF(10, 10))
    assert planta.ponto_cursor != pytest.approx((30.0, 40.0))
    assert planta._ponto_digitado is None


def test_shift_nao_restaura_o_titulo(janela_planta, monkeypatch):  # noqa: F811
    """O Shift só soma à seleção; desfazer o deslocamento do título no grip continua só com o Ctrl."""
    _janela_, planta, _ed, _tipo = janela_planta
    chamadas = []
    monkeypatch.setattr(planta, "pegar_grip", lambda pos, restaurar=False: chamadas.append(restaurar) or True)
    planta.clique(QPointF(5, 5), True, False)             # Shift
    planta.clique(QPointF(5, 5), True, True)              # Ctrl
    assert chamadas == [False, True]


def test_previa_do_mover_mostra_o_grupo_de_eixos(janela_planta):  # noqa: F811
    janela, planta, ed, _tipo = janela_planta
    a, b, _um, _solto = _eixos(ed)
    planta.redesenhar()
    planta.selecao = {a.id}
    assert planta._ids_do_mover() == {a.id, b.id}
