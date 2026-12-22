"""Fila J.15 (pedidos de 11/11/2026 01h45 em diante)."""
from __future__ import annotations

import math

import pytest
from PySide6.QtCore import Qt
from PySide6.QtCore import QPointF

from estructo.modelo import Obra, Projeto
from estructo.geometria.solidos import deslocamento_do_centroide, eixo_no_centroide
from tests.test_cortes_edicao import _janela
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _plano(pontos):
    return [c for p in pontos for c in p]


# ---- J.15a: eixo da viga no centroide da seção ----------------------------------------------------------------------
# Oráculo (cálculo manual): seção retangular b; o centroide fica no meio das faces. Linha lançada na "Face superior":
# faces a 0 e −b da linha (na normal à esquerda) → centro a −b/2. "Face inferior": faces a 0 e +b → +b/2.
# Excentricidade e desloca as duas faces igualmente → soma e.

def test_deslocamento_do_centroide_por_alinhamento():
    assert deslocamento_do_centroide(0.20, "Eixo") == 0.0
    assert deslocamento_do_centroide(0.20, "Face superior") == pytest.approx(-0.10)
    assert deslocamento_do_centroide(0.20, "Face inferior") == pytest.approx(0.10)
    assert deslocamento_do_centroide(0.20, "Eixo", 0.05) == pytest.approx(0.05)
    assert deslocamento_do_centroide(0.20, "Face inferior", -0.02) == pytest.approx(0.08)
    with pytest.raises(ValueError):
        deslocamento_do_centroide(0.20, "Meio")


def test_eixo_no_centroide_reto_e_em_l():
    # trecho reto de (0,0) a (5,0): normal à esquerda (0,1); Face superior, b = 0,20 → y = −0,10
    assert _plano(eixo_no_centroide([(0, 0), (5, 0)], 0.20, "Face superior")) == pytest.approx([0, -0.10, 5, -0.10])
    # alinhado pelo eixo: a mesma polilinha
    assert eixo_no_centroide([(0, 0), (5, 0), (5, 4)], 0.20, "Eixo") == ((0.0, 0.0), (5.0, 0.0), (5.0, 4.0))
    # em L: (0,0)→(5,0)→(5,4), Face inferior b = 0,20 → +0,10 na normal à esquerda.
    # 1º trecho: normal (0,1) → reta y = 0,10. 2º trecho: direção (0,1), normal (−1,0) → reta x = 4,90.
    # vértice: (4,90; 0,10); pontas: (0; 0,10) e (4,90; 4)
    pts = eixo_no_centroide([(0, 0), (5, 0), (5, 4)], 0.20, "Face inferior")
    assert _plano(pts) == pytest.approx([0, 0.10, 4.90, 0.10, 4.90, 4.0])


def test_eixo_desenhado_passa_no_centroide(qtbot):
    janela, planta, ed, _tipo = _janela(qtbot)
    vigas = [f for f in planta.figuras if f.tipo == "Viga" and f.camada == "ativo"]
    assert vigas
    for f in vigas:
        assert len(f.eixo_centroide) == len(f.eixo)
        linha = next(i for i in planta.cena.items() if i.data(1) == "eixo" and i.data(0) == f.elemento_id)
        caminho = linha.path()
        pts = [(caminho.elementAt(k).x, caminho.elementAt(k).y) for k in range(caminho.elementCount())]
        assert _plano(pts) == pytest.approx(_plano(f.eixo_centroide))


# ---- J.15c: título do pilar junto do vértice inferior direito -------------------------------------------------------

def test_titulo_do_pilar_junto_do_vertice(qtbot):
    janela, planta, ed, _tipo = _janela(qtbot)
    pilares = [f for f in planta.figuras if f.tipo == "Pilar" and f.camada == "ativo" and not f.titulo_movido]
    assert pilares
    for f in pilares:
        titulo = planta.rotulos[f.elemento_id]
        caixa = titulo.mapRectToScene(titulo.childrenBoundingRect() | titulo.boundingRect())
        x0, y0 = f.posicao_rotulo
        # afastamento de papel (mm) entre o ponto do rótulo e o canto do texto: menor que 1 mm
        mm_por_m = 1000.0 / planta.escala_vista
        assert abs(caixa.left() - x0) * mm_por_m < 1.0, f.nome


# ---- J.15b: símbolos de apoio do TQS, menores ------------------------------------------------------------------------

def test_simbolos_de_apoio_na_verificacao(qtbot):
    from estructo_ui.planta.vista import RAIO_APOIO
    janela, planta, ed, _tipo = _janela(qtbot)
    planta.definir_estado_plotagem("verificacao")
    marcas = [i for i in planta.cena.items() if i.data(1) == "apoio"]
    tipos = {m.data(2) for m in marcas}
    assert "pilar" in tipos and tipos <= {"pilar", "viga", "livre", "indefinido"}
    assert RAIO_APOIO < 6                                     # menor que o símbolo anterior (raio 6)
    for m in marcas:
        # 05/12/2026 (Rodrigo, «símbolo de apoio de vigas deve ser como no TQS»), legenda do Modelador do TQS (TQS Docs,
        # Modelador Estrutural › Vigas): todos com o círculo; pilar = triângulo cheio (hachura sólida, pedido das 22h50) com o vértice no centro e a
        # base abaixo do círculo; recebe viga = retângulo cheio mais comprido que o círculo
        filhos = m.childItems()
        if m.data(2) == "indefinido":                         # "*" sem círculo (Rodrigo manteve, 05/12 22h51)
            assert m.path().isEmpty() and len(filhos) == 1
            continue
        caixa = m.path().boundingRect()
        assert caixa.width() == pytest.approx(2 * RAIO_APOIO)
        if m.data(2) == "livre":                              # só o círculo
            assert filhos == []
            continue
        assert len(filhos) == 1
        dentro = filhos[0]
        hachura = dentro.brush().style() == Qt.BrushStyle.SolidPattern     # cheio, sem traços inclinados
        if m.data(2) == "pilar":
            caminho = dentro.path()
            pts = [caminho.elementAt(k) for k in range(3)]
            assert (pts[0].x, pts[0].y) == pytest.approx((0, 0))            # vértice no centro do círculo
            assert min(p.y for p in pts[1:]) > RAIO_APOIO                     # base abaixo do círculo (y para baixo)
            assert hachura
        elif m.data(2) == "viga":
            r = dentro.path().boundingRect()
            assert r.width() > 2 * RAIO_APOIO and r.height() < RAIO_APOIO * 1.2   # comprido, ao longo da que recebe
            assert hachura


# ---- J.15d → D-65 (11/11/2026 19h03): sem prioridade por tipo; o de cima no pixel, senão o mais perto ---------------

def test_clique_sem_prioridade_pega_o_mais_perto(qtbot):
    from PySide6.QtCore import QPoint, QPointF
    from estructo_ui.planta.vista import _ident_do_item
    janela, planta, ed, _tipo = _janela(qtbot)
    janela.show()
    figs = {f.elemento_id: f for f in planta.figuras if f.camada == "ativo"}
    planta.canvas.resize(900, 650)
    planta.enquadrar()
    # fora de tudo, perto de um canto de pilar: vence o elemento cuja borda está mais perto do clique (oráculo: a
    # distância do ponto do clique a cada borda, calculada aqui de forma independente pelos segmentos do contorno)
    import math

    def dist_seg(p, a, b):
        ax, ay, bx, by = *a, *b
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy or 1)))
        return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)

    def dist_fig(p, f):
        return min(dist_seg(p, a, b) for anel in f.contornos for a, b in zip(anel, anel[1:] + anel[:1]))

    testados = 0
    for pilar in (f for f in figs.values() if f.tipo == "Pilar"):
        for canto in pilar.contornos[0]:
            c = planta.canvas.mapFromScene(QPointF(*canto))
            for dx, dy in ((3, 3), (-3, 3), (3, -3), (-3, -3)):
                q = c + QPoint(dx, dy)
                if [i for i in planta.canvas.items(q) if _ident_do_item(i)]:
                    continue
                if any(i.data(1) == "rotulo" for i in planta.canvas.items(q.x() - 5, q.y() - 5, 11, 11)):
                    continue                                       # título por perto também é "perto do elemento"
                perto = {_ident_do_item(i) for i in planta.canvas.items(q.x() - 5, q.y() - 5, 11, 11)
                         if _ident_do_item(i)} & set(figs)
                if len(perto) < 2:
                    continue
                pm = planta.canvas.mapToScene(q)
                d = {i: dist_fig((pm.x(), pm.y()), figs[i]) for i in perto}
                ordem = sorted(d.values())
                if ordem[1] - ordem[0] < 1.5 / abs(planta.canvas.transform().m11()):
                    continue                                       # diferença abaixo de 1,5 px: não decide o teste
                r = planta.elemento_em(q)
                assert r == min(d, key=d.get)
                testados += 1
    assert testados
    # no meio de uma viga sobre a laje, a viga (é o item de cima, o mesmo do brilho)
    viga = next(f for f in figs.values() if f.tipo == "Viga" and len(f.eixo) == 2)
    meio = ((viga.eixo[0][0] + viga.eixo[1][0]) / 2, (viga.eixo[0][1] + viga.eixo[1][1]) / 2)
    assert planta.elemento_em(planta.canvas.mapFromScene(QPointF(*meio))) == viga.elemento_id


# ---- pedidos de 02h39 e 02h40: eixo da viga em traço longo-traço e título junto da face ------------------------------

def test_eixo_da_viga_em_traco_longo_traco(qtbot):
    from estructo.desenho import esquema_plotagem as ep
    janela, planta, ed, _tipo = _janela(qtbot)
    assert planta.parte("Viga", "eixo").estilo_linha == "Traço longo-traço"
    padrao = planta.caneta_parte("Viga", "eixo").dashPattern()
    assert len(padrao) == 4
    # proporção do padrão em mm de papel: 8 / 1,5 / 2 / 1,5 (traço longo, vão, traço curto, vão)
    assert [v / padrao[1] for v in padrao] == pytest.approx([8 / 1.5, 1.0, 2 / 1.5, 1.0])
    assert ep.PADROES_TRACO_MM["Traço longo-traço"] == (8.0, 1.5, 2.0, 1.5)


def test_titulo_da_viga_junto_da_face(qtbot):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QFontMetricsF
    janela, planta, ed, _tipo = _janela(qtbot)
    vigas = [f for f in planta.figuras if f.tipo == "Viga" and f.camada == "ativo" and not f.titulo_movido
             and abs(f.angulo_rotulo) < 1e-6]
    assert vigas
    mm_por_m = 1000.0 / planta.escala_vista
    for f in vigas:
        titulo = planta.rotulos[f.elemento_id]
        base = titulo.mapToScene(QPointF(0.0, QFontMetricsF(titulo.font()).ascent()))
        folga_mm = (base.y() - f.posicao_rotulo[1]) * mm_por_m      # y do modelo para cima: a base fica acima
        assert 0.0 < folga_mm < 0.8, (f.nome, folga_mm)


# ---- J.15l: brilho de pré-seleção ------------------------------------------------------------------------------------

def test_brilho_de_preselecao(qtbot):
    from PySide6.QtCore import QPointF
    from estructo_ui.planta.vista import FATOR_BRILHO_PILAR
    janela, planta, ed, _tipo = _janela(qtbot)
    janela.show()
    figs = [f for f in planta.figuras if f.camada == "ativo"]
    pilar = next(f for f in figs if f.tipo == "Pilar")
    anel = pilar.contornos[0]
    cx, cy = sum(p[0] for p in anel) / len(anel), sum(p[1] for p in anel) / len(anel)
    pos = planta.canvas.mapFromScene(QPointF(cx, cy))
    assert planta.elemento_em(pos) == pilar.elemento_id
    planta.mover_cursor(pos)
    assert planta.brilho.isVisible() and planta.brilho_id == pilar.elemento_id
    # retângulo menor no centro: a área é FATOR² da do pilar (oráculo: homotetia de razão k multiplica a área por k²)
    caixa_b, caixa_p = planta.brilho.path().boundingRect(), planta.itens[pilar.elemento_id][0].path().boundingRect()
    # IU.F88 (14/12/2026): com o pilar de poucos pixels, o quadrado tem ao menos LADO_MIN_BRILHO_PILAR_PX (até o pilar)
    from estructo_ui.planta.comum import LADO_MIN_BRILHO_PILAR_PX
    lado_px = min(caixa_p.width(), caixa_p.height()) * planta.escala()
    fator = min(1.0, max(FATOR_BRILHO_PILAR, LADO_MIN_BRILHO_PILAR_PX / lado_px))
    assert caixa_b.width() == pytest.approx(caixa_p.width() * fator, rel=1e-6)
    assert caixa_b.center().x() == pytest.approx(cx) and caixa_b.center().y() == pytest.approx(cy)
    # no meio da viga, a viga brilha inteira
    viga = next(f for f in figs if f.tipo == "Viga" and len(f.eixo) == 2)
    meio = ((viga.eixo[0][0] + viga.eixo[1][0]) / 2, (viga.eixo[0][1] + viga.eixo[1][1]) / 2)
    planta.mover_cursor(planta.canvas.mapFromScene(QPointF(*meio)))
    assert planta.brilho_id == viga.elemento_id
    # longe de tudo, o brilho some
    caixa = planta.cena.itemsBoundingRect()
    planta.mover_cursor(planta.canvas.mapFromScene(QPointF(caixa.right() + 50, caixa.bottom() + 50)))
    assert not planta.brilho.isVisible()
    # um texto (elemento de desenho) não brilha
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import DesenhoPlanta
    texto = DesenhoPlanta(tipo="Texto", texto="XXXX", pontos=[(caixa.right() + 5, caixa.top())], altura_texto=10.0)
    cm.aplicar(ed, cm.criar(ed, texto, planta.pavimento_ativo))
    planta.redesenhar()
    from estructo_ui.planta.vista import _ident_do_item
    item = next(i for i in planta.cena.items() if _ident_do_item(i) == texto.id)
    pos_t = planta.canvas.mapFromScene(item.sceneBoundingRect().center())
    assert planta.elemento_em(pos_t) == texto.id
    planta.mover_cursor(pos_t)
    assert not planta.brilho.isVisible()
    # o comando que começa sem mexer o mouse apaga o brilho; durante o comando, não há brilho
    planta.mover_cursor(pos)
    assert planta.brilho.isVisible()
    janela.iniciar_comando("modelagem.viga")
    assert not planta.brilho.isVisible()
    planta.mover_cursor(pos)
    assert not planta.brilho.isVisible()


# ---- J.15e: a ponta da viga encosta no apoio (sem vazio) -------------------------------------------------------------

def _viga(ident, eixo, b):
    from estructo.geometria.solidos import faixa_viga
    return (ident, tuple(eixo), tuple(faixa_viga(p, q, b) for p, q in zip(eixo, eixo[1:])), (-0.5, 0.0))


def _perto(contornos, alvo, tol=1e-4):
    return min(math.dist(p, alvo) for c in contornos for p in c) < tol


def test_viga_inclinada_encosta_na_face_do_pilar():
    from estructo import planta as pl
    # pilar 20×40 centrado na origem; viga b = 20 de (2; 1) até o meio da face direita (0,1; 0)
    pilar = ((-0.1, -0.2), (0.1, -0.2), (0.1, 0.2), (-0.1, 0.2))
    eixo = ((2.0, 1.0), (0.1, 0.0))
    # oráculo (cálculo manual): u = (−1,9; −1)/|·| (para fora, no fim); normal n = (−u_y, u_x)·(±1).
    L = math.hypot(1.9, 1.0)
    u = (-1.9 / L, -1.0 / L)
    n = (-u[1], u[0])
    canto = (0.1 + 0.1 * n[0], 0.0 + 0.1 * n[1])           # o canto de fora (x > 0,1), longe da face
    if canto[0] < 0.1:
        canto = (0.1 - 0.1 * n[0], 0.0 - 0.1 * n[1])
    t = (canto[0] - 0.1) / -u[0]                              # anda em u até x = 0,1
    alvo = (0.1, canto[1] + u[1] * t)
    assert -0.2 < alvo[1] < 0.2                                # cai na face do pilar
    saida = pl.acabamento_dos_encontros([_viga("V", eixo, 0.20)], [pilar])
    assert _perto(saida["V"], alvo)                            # o canto encosta na face: sem vazio
    assert not _perto(saida["V"], canto)                       # o canto antigo (com o vazio) sumiu


def test_viga_inclinada_em_t_encosta_na_viga_que_recebe():
    from estructo import planta as pl
    # recebe: horizontal, b = 12 (faces y = ±0,06); chega: de (3; 1) até (0; 0), b = 20
    recebe = _viga("A", ((-2.0, 0.0), (2.0, 0.0)), 0.12)
    chega = _viga("B", ((3.0, 1.0), (0.0, 0.0)), 0.20)
    L = math.hypot(3.0, 1.0)
    u = (-3.0 / L, -1.0 / L)
    n = (-u[1], u[0])
    canto = max(((0.1 * n[0], 0.1 * n[1]), (-0.1 * n[0], -0.1 * n[1])), key=lambda c: c[1])   # o de cima, y > 0,06
    assert canto[1] > 0.06
    t = (canto[1] - 0.06) / -u[1]
    alvo = (canto[0] + u[0] * t, 0.06)
    saida = pl.acabamento_dos_encontros([recebe, chega])
    assert _perto(saida["B"], alvo)
    assert not _perto(saida["B"], canto)


def test_viga_reta_no_pilar_nao_muda():
    from estructo import planta as pl
    pilar = ((-0.1, -0.2), (0.1, -0.2), (0.1, 0.2), (-0.1, 0.2))
    v = _viga("V", ((2.0, 0.0), (0.0, 0.0)), 0.15)
    saida = pl.acabamento_dos_encontros([v], [pilar])
    xs = sorted({round(p[0], 6) for c in saida["V"] for p in c})
    assert xs == [0.1, 2.0]                                    # para na face do pilar, reta



# ---- J.15f: x;y + Enter conta do ponto de referência (pedido de 11/11/2026 01h48) -----------------------------------
# Oráculo (soma manual): o ponto digitado é referência + (x; y), com x e y na unidade da tela (cm) → m (÷100).


def test_mover_com_coordenada_digitada_a_partir_da_referencia(janela_planta):  # noqa: F811
    """Mover flutuante: a referência é o ponto tomado no M (o cursor); 200;100 cm → o pilar anda (2; 1) m. Mover por
    dois pontos: ponto inicial (1; 1) clicado, 300;-100 → destino (4; 0), o pilar anda (3; −1). #x;y é absoluta:
    ponto inicial (1; 1), #500;100 → destino (5; 1), o pilar anda (4; 0)."""
    janela, planta, ed, tipo = janela_planta
    p0 = ed.pilares[0]
    x0, y0 = p0.x, p0.y
    janela._selecionar_do_3d(frozenset({p0.id}))
    planta.ponto_cursor, planta.cursor_na_planta = (x0 + 0.05, y0 + 0.05), True
    assert janela.executar_linha("m") and planta.mover_flutuante
    assert planta.digitar("200;100") and planta.comando is None
    assert (p0.x, p0.y) == pytest.approx((x0 + 2.0, y0 + 1.0))
    janela.pilha_desfazer.undo()
    assert janela.executar_linha("m") and janela.executar_linha("f")
    planta.ponto_escolhido((1.0, 1.0))
    assert planta.digitar("300;-100")
    assert (p0.x, p0.y) == pytest.approx((x0 + 3.0, y0 - 1.0))
    janela.pilha_desfazer.undo()
    assert janela.executar_linha("m") and janela.executar_linha("f")
    planta.ponto_escolhido((1.0, 1.0))
    assert planta.digitar("#500;100")
    assert (p0.x, p0.y) == pytest.approx((x0 + 4.0, y0))


def test_criacao_com_coordenada_digitada_a_partir_da_referencia(janela_planta):  # noqa: F811
    """Pilar: sem referência, 3000;4000 é absoluta → (30; 40) m. Com F e o clique em (30; 40), 200;-50 → (32; 39,5).
    Viga: o primeiro ponto (30; 44) clicado é a referência do segundo; 400;0 → (34; 44)."""
    janela, planta, ed, tipo = janela_planta
    n = len(ed.pilares)
    janela.iniciar_comando("modelagem.pilar")
    assert planta.digitar("3000;4000")
    assert (ed.pilares[-1].x, ed.pilares[-1].y) == pytest.approx((30.0, 40.0)) and len(ed.pilares) == n + 1
    assert planta.tecla_auxiliar("F")
    planta.ponto_escolhido((30.0, 40.0))                 # só marca a referência
    assert len(ed.pilares) == n + 1 and planta.referencia == (30.0, 40.0)
    assert planta.digitar("200;-50")
    assert (ed.pilares[-1].x, ed.pilares[-1].y) == pytest.approx((32.0, 39.5)) and len(ed.pilares) == n + 2
    planta.cancelar()
    janela.barra_opcoes.cancelar()
    nv = len(tipo.vigas)
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((30.0, 44.0))
    assert planta.digitar("400;0")
    planta.concluir_viga()
    assert len(tipo.vigas) == nv + 1
    assert [tuple(q) for q in tipo.vigas[-1].pontos] == [pytest.approx((30.0, 44.0)), pytest.approx((34.0, 44.0))]


def test_cerquilha_digitada_na_planta_vai_para_a_entrada(janela_planta, qtbot):  # noqa: F811
    """Revisão J.15f: "#" teclado com o foco na planta abre a entrada como os dígitos (senão "#500;100" virava
    "500;100", relativa)."""
    janela, planta, ed, tipo = janela_planta
    janela.iniciar_comando("modelagem.pilar")
    planta.canvas.setFocus()
    qtbot.keyClicks(planta.canvas, "#5")
    assert planta.entrada.text() == "#5"
    planta.entrada.clear()
    planta.cancelar()


# ---- J.15g1: cadeado da cota (pedido de 11/11/2026 01h56) ----------------------------------------------------------
# Oráculo (manual): corpo 1,6 × 1,2 mm; alça de raio 0,5 centrada (x = 0,8) com as pernas a 0,35 acima do corpo:
# topo da alça fechada em 1,2 + 0,35 + 0,5 = 2,05 mm; aberta, sobe 0,5 → 2,55 mm e o pé direito fica em 1,7 mm (solto).


def test_desenho_do_cadeado_fechado_e_aberto():
    from estructo.desenho import cotas as ct
    corpo, (alca,) = ct.cadeado(True)
    assert corpo == ((0.0, 0.0), (1.6, 0.0), (1.6, 1.2), (0.0, 1.2))
    assert max(y for _x, y in alca) == pytest.approx(2.05)
    assert alca[0] == pytest.approx((1.3, 1.2)) and alca[-1] == pytest.approx((0.3, 1.2))   # as duas pernas no corpo
    _corpo, (aberta,) = ct.cadeado(False)
    assert max(y for _x, y in aberta) == pytest.approx(2.55)
    assert aberta[0] == pytest.approx((1.3, 1.7)) and aberta[-1] == pytest.approx((0.3, 1.2))   # pé direito solto


def test_alternar_cadeado_solta_e_amarra_a_cota():
    """Cota do P1 amarrada (cadeado fechado). Soltar: âncoras saem e os pontos ficam onde a cota está agora (o P1
    andou 1 m: (0,9;−0,2) e (1,1;−0,2)). Amarrar de novo: os dois pontos caem nos cantos do P1 e voltam as âncoras.
    Cota solta longe de vértices: recusa."""
    from estructo.desenho import cotas as ct
    from estructo.modelo import DesenhoPlanta
    from estructo.modelo import comandos as cm
    from tests.test_cotas import _cota_do_p1
    ed, pav, p1, cota = _cota_do_p1()
    assert ct.cota_parametrica(cota)
    p1.x += 1.0
    dif = cm.alternar_cota_parametrica(ed, cota.id)
    cm.aplicar(ed, dif)
    assert cota.ancoras == [] and not ct.cota_parametrica(cota)
    assert cota.pontos[:2] == [pytest.approx((0.9, -0.2)), pytest.approx((1.1, -0.2))]
    assert cota.pontos[2] == pytest.approx((0.0, -0.7))
    cm.aplicar(ed, cm.alternar_cota_parametrica(ed, cota.id))
    assert all(a.startswith(p1.id + "|n4v") for a in cota.ancoras) and len(cota.ancoras) == 2
    cm.reverter(ed, dif)
    longe = DesenhoPlanta("Cota linear", "CT9", pontos=[(50.0, 50.0), (51.0, 50.0), (50.5, 49.0)])
    pav.desenhos.append(longe)
    with pytest.raises(cm.ComandoRecusado):
        cm.alternar_cota_parametrica(ed, longe.id)


def test_cadeado_na_planta_e_clique_alterna(qtbot):
    """Na planta: a cota amarrada mostra o cadeado fechado ao lado do texto, fora do modo fôrmas; o clique nele solta
    (Ctrl+Z volta); uma cota comum mostra o cadeado aberto."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(True)
    janela.registro.executar("desenho.cota_linear")
    for q in ((-0.1, -0.2), (0.1, -0.2), (0.0, -0.8)):
        planta.ponto_escolhido(q)
    cota = tipo.desenhos[-1]
    assert cota.ancoras
    cadeados = [i for i in planta.itens_desenho[cota.id] if i.data(5) == "cadeado"]
    assert len(cadeados) == 1 and "fechado" in cadeados[0].toolTip()
    texto = next(i for i in planta.itens_desenho[cota.id] if i.data(5) == "texto_cota")
    caixa = cadeados[0].mapRectToScene(cadeados[0].path().boundingRect())
    # ao lado, à direita: o texto termina em +meia largura e o cadeado começa 0,6 mm (0,03 m a 1:50) depois
    assert caixa.left() == pytest.approx(texto.mapRectToScene(texto.boundingRect()).right() + 0.03, abs=1e-6)
    assert caixa.width() == pytest.approx(0.08) and caixa.bottom() >= caixa.top()       # 1,6 mm a 1:50
    centro = planta.canvas.mapFromScene(caixa.center())
    assert planta.cadeado_em(centro) == cota.id
    planta.clique(centro)
    assert cota.ancoras == [] and planta.comando is None
    cadeados = [i for i in planta.itens_desenho[cota.id] if i.data(5) == "cadeado"]
    assert "aberto" in cadeados[0].toolTip()
    janela.pilha_desfazer.undo()
    assert cota.ancoras


# ---- J.15g2: grips da cota (pedido de 11/11/2026 01h56) ------------------------------------------------------------


def test_grips_da_cota_comum_e_parametrica():
    """Cota do P1 (20/40 em (0;0)) amarrada aos cantos (−0,1;−0,2) e (0,1;−0,2), linha em y = −0,7.
    - Posição da linha: o grip 2 vai a (0;−1,0); livre, as âncoras ficam.
    - Paramétrica, ponto medido solto em (0,5;−0,2): recusa. No canto de cima (0,1;0,2): a âncora 1 passa a ele.
    - Comum (soltada pelo cadeado): o ponto 1 vai a (0,5;−0,2), sem âncora.
    - Pontos medidos no mesmo lugar: recusa."""
    from estructo.modelo import comandos as cm
    from tests.test_cotas import _cota_do_p1
    ed, pav, p1, cota = _cota_do_p1()
    cm.aplicar(ed, cm.mover_vertice(ed, cota.id, 2, (0.0, -1.0)))
    assert cota.pontos[2] == (0.0, -1.0) and len([a for a in cota.ancoras if a]) == 2
    with pytest.raises(cm.ComandoRecusado):
        cm.mover_vertice(ed, cota.id, 1, (0.5, -0.2))
    antes = cota.ancoras[1]
    cm.aplicar(ed, cm.mover_vertice(ed, cota.id, 1, (0.1, 0.2)))
    assert cota.ancoras[1] != antes and cota.ancoras[1].startswith(p1.id + "|n4v")
    assert cota.pontos[1] == pytest.approx((0.1, 0.2))
    cm.aplicar(ed, cm.alternar_cota_parametrica(ed, cota.id))
    cm.aplicar(ed, cm.mover_vertice(ed, cota.id, 1, (0.5, -0.2)))
    assert cota.ancoras == [] and cota.pontos[1] == (0.5, -0.2)
    with pytest.raises(cm.ComandoRecusado):
        cm.mover_vertice(ed, cota.id, 1, tuple(cota.pontos[0]))


def test_grips_da_cota_na_planta(qtbot):
    """Na planta: a cota escolhida sozinha mostra 3 grips (os dois pontos medidos e a posição); arrastar o da posição
    para y = −1,0 move a linha (Ctrl+Z volta)."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(True)
    janela.registro.executar("desenho.cota_linear")
    for q in ((-0.1, -0.2), (0.1, -0.2), (0.0, -0.8)):
        planta.ponto_escolhido(q)
    cota = tipo.desenhos[-1]
    janela._selecionar_do_3d(frozenset({cota.id}))
    planta.redesenhar()
    assert [tuple(g.pos().toTuple()) for g in planta.grips_vertice] == [
        pytest.approx((-0.1, -0.2)), pytest.approx((0.1, -0.2)), pytest.approx((0.0, -0.8))]
    planta.resolver_ponto = lambda pos: ((0.0, -1.0), None)   # o ponto do arrasto (os snaps têm testes próprios)
    planta._arrasto_vertice = (cota.id, 2, [(-0.1, -0.2), (0.1, -0.2), (0.0, -0.8)])
    alvo = planta.canvas.mapFromScene(QPointF(0.0, -1.0))
    planta.arrastar_vertice(alvo)
    assert not planta.previa.path().isEmpty()
    planta.soltar_vertice(alvo)
    assert cota.pontos[2][1] == pytest.approx(-1.0, abs=0.05) and cota.ancoras
    janela.pilha_desfazer.undo()
    assert cota.pontos[2] == pytest.approx((0.0, -0.8))


def test_cadeado_da_cota_continua_troca_a_cadeia(qtbot):
    """Eng. Rodrigo (11/11/2026 00h04): o clique troca a cadeia inteira criada pela cota contínua. Cadeia de três elos
    a partir dos cantos de baixo do P1 (20/40 em (0;0)): (−0,1;−0,2)→(0,1;−0,2)→(2;−0,2)→(3;−0,2), linha em y = −0,8.
    Elos 1 e 2 têm vértice (cadeado fechado), o 3 não (aberto). Uma cota avulsa fica de fora.
    - Clique no cadeado do elo 2: os três ficam comuns, a avulsa segue amarrada; um Ctrl+Z desfaz tudo.
    - Clique de novo (todos abertos): amarra os elos 1 e 2; o 3 continua comum."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(True)
    n = len(tipo.desenhos)
    # 13/12/2026 (Eng. Rodrigo): a cota contínua segue a última cota feita; o 1º elo é a cota linear, e a contínua
    # pede só os próximos pontos (antes ela pedia os três do 1º elo)
    janela.registro.executar("desenho.cota_linear")
    for q in ((-0.1, -0.2), (0.1, -0.2), (0.0, -0.8)):
        planta.ponto_escolhido(q)
    janela.registro.executar("desenho.cota_continua")
    for q in ((2.0, -0.2), (3.0, -0.2)):
        planta.ponto_escolhido(q)
    elos = tipo.desenhos[n:]
    planta.cancelar()
    janela.registro.executar("desenho.cota_linear")
    for q in ((-0.1, 0.2), (0.1, 0.2), (0.0, 0.8)):
        planta.ponto_escolhido(q)
    avulsa = tipo.desenhos[-1]
    assert len(elos) == 3 and elos[0].cadeia and len({d.cadeia for d in elos}) == 1 and not avulsa.cadeia
    assert [bool(any(d.ancoras)) for d in elos] == [True, True, False]
    assert janela.alternar_cadeado_da_cota(elos[1].id)
    assert [d.ancoras for d in elos] == [[], [], []] and any(avulsa.ancoras)
    janela.pilha_desfazer.undo()
    assert [bool(any(d.ancoras)) for d in elos] == [True, True, False]
    janela.alternar_cadeado_da_cota(elos[1].id)
    assert janela.alternar_cadeado_da_cota(elos[2].id)
    assert [bool(any(d.ancoras)) for d in elos] == [True, True, False]


# ---- J.15g4: texto da cota pequena para fora (pedido de 11/11/2026 00h07) -------------------------------------------
# Oráculo (manual), 1:50 (1 mm de papel = 0,05 m), texto com maiúsculas de 2 mm (Arial: algarismo = 0,556 em,
# maiúscula = 0,716 em → 0,776, arredondado a 0,78 → 1,56 mm por algarismo):
# Afastamento do texto 1,0 mm (pedido do Eng. Rodrigo em 23/11/2026; antes 0,8 mm), oráculo refeito à mão:
# - cota de 5 cm: "5" tem 1,56 mm = 0,078 m > 0,05 m entre as linhas → fora. Recuo = símbolo 1,5 + afastamento 1,0 =
#   2,5 mm = 0,125 m; a linha vai de x = 0 a 0 − 0,125 − 0,078 = −0,203; o texto centrado em x = −0,125 − 0,039 =
#   −0,164, embaixo da linha: y = −0,5 − (1,0 + 2) × 0,05 = −0,65.
# - cota de 20 cm: "20" tem 3,12 mm = 0,156 m < 0,20 m → dentro, centrado em x = 0,1, acima: y = −0,5 + 0,05 = −0,45.


def test_texto_da_cota_pequena_vai_para_fora():
    from estructo.desenho import cotas as ct
    mm = lambda v: v * 0.05                                      # noqa: E731
    g = ct.geometria("Cota linear", [(0.0, 0.0), (0.05, 0.0), (0.02, -0.5)], ct.ParametrosCota(), mm, "horizontal")
    assert g.texto == "5" and g.texto_fora
    assert g.ponto_texto == pytest.approx((-0.164, -0.65))
    assert ((0.0, -0.5), pytest.approx((-0.203, -0.5))) in [(tuple(a), b) for a, b in g.linhas]
    g = ct.geometria("Cota linear", [(0.0, 0.0), (0.20, 0.0), (0.1, -0.5)], ct.ParametrosCota(), mm, "horizontal")
    assert g.texto == "20" and not g.texto_fora
    assert g.ponto_texto == pytest.approx((0.1, -0.45))
    assert len(g.linhas) == 3                                    # linha de cota e duas de chamada, sem prolongamento


def test_texto_proprio_e_varias_linhas_da_cota_pequena():
    """Revisão J.15g4: o critério usa o texto que aparece. "<> cm" na cota de 20 cm: "20 cm" = 0,78 × 2 + 0,39 + 0,9 ×
    2 = 3,75 × 2 mm = 7,5 mm = 0,375 m > 0,20 m → fora; a linha vai até 0 − 0,125 − 0,375 = −0,50 (afastamento 1,0 mm,
    23/11/2026). Duas linhas ("A\\n<>") na cota de 5 cm: o bloco fica embaixo: y = −0,5 − (1,0 + 2 × (1 + 1,6)) × 0,05 =
    −0,81."""
    from estructo.desenho import cotas as ct
    mm = lambda v: v * 0.05                                      # noqa: E731
    pts = [(0.0, 0.0), (0.20, 0.0), (0.1, -0.5)]
    g = ct.geometria("Cota linear", pts, ct.ParametrosCota(), mm, "horizontal", "<> cm")
    assert g.texto_fora and ((0.0, -0.5), pytest.approx((-0.50, -0.5))) in [(tuple(a), b) for a, b in g.linhas]
    assert not ct.geometria("Cota linear", pts, ct.ParametrosCota(), mm, "horizontal").texto_fora
    g = ct.geometria("Cota linear", [(0.0, 0.0), (0.05, 0.0), (0.02, -0.5)], ct.ParametrosCota(), mm, "horizontal",
                     "A\n<>")
    assert g.texto_fora and g.ponto_texto[1] == pytest.approx(-0.81)


# ---- J.15g3: alinhamento da cota pelo snap Sobre a linha (pedido de 11/11/2026 01h58) -------------------------------


def test_snap_sobre_a_linha():
    """Oráculo (projeção à mão): segmento (0;0)–(4;0), cursor (1,3;0,04), raio 0,1 → (1,3;0); cursor (5;0,04) está a
    1,0 da ponta → nada. Sem o tipo ligado, nada."""
    from estructo.geometria import snaps as sn
    refs = sn.referencias(segmentos=[((0.0, 0.0), (4.0, 0.0))])
    s = sn.resolver((1.3, 0.04), refs, 0.1, None, {sn.SOBRE_A_LINHA})
    assert s.tipo == sn.SOBRE_A_LINHA and s.ponto == pytest.approx((1.3, 0.0))
    assert sn.resolver((5.0, 0.04), refs, 0.1, None, {sn.SOBRE_A_LINHA}) is None
    assert sn.resolver((1.3, 0.04), refs, 0.1, None, set()) is None


def test_posicao_da_cota_alinha_pela_linha_da_cota_vizinha(qtbot):
    """Cota A do P1 com a linha em y = −0,8; cota B de (3;0) a (3,5;0): na posição final o cursor perto da linha da
    cota A (y = −0,8 + 0,01) cai sobre ela, e a cota B fica com a linha em y = −0,8 (alinhada). Fora da posição (no
    primeiro ponto), o snap Sobre a linha não vale."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(False)
    janela.registro.executar("desenho.cota_linear")
    for q in ((-0.1, -0.2), (0.1, -0.2), (0.0, -0.8)):
        planta.ponto_escolhido(q)
    planta.redesenhar()
    janela.registro.executar("desenho.cota_linear")
    assert not planta.na_posicao_da_cota()
    planta.ponto_escolhido((3.0, 0.0))
    planta.ponto_escolhido((3.5, 0.0))
    assert planta.na_posicao_da_cota()
    refs = planta._referencias_com_cotas(planta._referencias_do_cursor())
    linha_a = ((-0.1, -0.8), (0.1, -0.8))
    assert any(tuple(a) == pytest.approx(linha_a[0]) and tuple(b) == pytest.approx(linha_a[1])
               for a, b in refs.segmentos)
    from estructo.geometria import snaps as sn
    s = sn.resolver((0.05, -0.79), refs, 0.05, None, {sn.SOBRE_A_LINHA})
    assert s.tipo == sn.SOBRE_A_LINHA and s.ponto == pytest.approx((0.05, -0.8))
    planta.ponto_escolhido(s.ponto)
    b = tipo.desenhos[-1]
    g = planta.geometria_da_cota(b.tipo, b.pontos, b.orientacao)
    assert g.linhas[0][0][1] == pytest.approx(-0.8) and g.texto == "50"


# ---- J.15h: inverter o sentido da viga gira o título 180° (pedido de 11/11/2026 02h01) ------------------------------
# Oráculo (manual): eixo (0;0)→(10;0), faixa de 15 cm centrada (faces em y = ±0,075). Normal: texto a 0°, começa
# 0,15 depois da ponta da esquerda e fica acima da face de cima → (0,15; 0,075), âncora "inicio". Invertido: texto a
# 180° (lido do outro lado), começa 0,15 antes da ponta da direita, e o "acima" dele é −y → face de baixo: (9,85; −0,075).
# Vertical (0;0)→(0;5) com faixa de 20 cm: normal a 90° em (−0,10; 0,15); invertido a −90°, começa 0,15 abaixo da ponta
# de cima e o "acima" dele é +x: (0,10; 4,85).


def test_rotulo_da_viga_invertido():
    from estructo import planta as pl
    faixa = ((0.0, -0.075), (10.0, -0.075), (10.0, 0.075), (0.0, 0.075))
    pos, ang, anc = pl.rotulo_da_viga([(0, 0), (10, 0)], faixa)
    assert pos == pytest.approx((0.15, 0.075)) and ang == pytest.approx(0.0) and anc == "inicio"
    pos, ang, anc = pl.rotulo_da_viga([(0, 0), (10, 0)], faixa, invertido=True)
    assert pos == pytest.approx((9.85, -0.075)) and abs(ang) == pytest.approx(180.0) and anc == "inicio"
    vertical = ((-0.10, 0.0), (0.10, 0.0), (0.10, 5.0), (-0.10, 5.0))
    pos, ang, _anc = pl.rotulo_da_viga([(0, 0), (0, 5)], vertical, invertido=True)
    assert pos == pytest.approx((0.10, 4.85)) and ang == pytest.approx(-90.0)


def test_comando_inverter_o_sentido_da_viga(qtbot):
    """Vigas › Inverter o sentido com a V1 escolhida: o título gira 180° na planta; de novo, volta; Ctrl+Z desfaz."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    fig = lambda: next(f for f in planta.figuras if f.elemento_id == v1.id)    # noqa: E731
    antes = fig().angulo_rotulo
    assert not janela.inverter_vigas()                     # nada escolhido: recusa
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert janela.registro.implementado("vigas.inverter") and janela.inverter_vigas()
    assert v1.titulo_invertido and abs(fig().angulo_rotulo - antes) == pytest.approx(180.0)
    janela.pilha_desfazer.undo()
    assert not v1.titulo_invertido and fig().angulo_rotulo == pytest.approx(antes)


def test_dividir_viga_no_dominio():
    """J.15i, oráculo manual: V1 (0;0)→(14;0) cortada a 7 m do início → V1 (0;0)→(7;0) e a nova (7;0)→(14;0) com o
    próximo título livre (V9: o exemplo vai de V1 a V8). O furo a 10 m vai para a nova, a 10 − 7 = 3 m do corte;
    o furo a 2 m fica. O engaste do fim vai com a parte nova; a V5 apoiada na V1 passa a apoiar também na nova."""
    from estructo.modelo import FuroViga
    from estructo.modelo import comandos as cm
    from estructo.modelo.comandos import Historico
    from tests.test_cortes_edicao import edificio_exemplo
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    v5 = next(v for v in tipo.vigas if v.nome == "V5")
    v1.engaste_inicio = v1.engaste_fim = True
    v5.apoios = [v1.id]
    tipo.furos_viga += [FuroViga("F1", viga_id=v1.id, posicao=2.0), FuroViga("F2", viga_id=v1.id, posicao=10.0)]
    h = Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    h.executar(cm.dividir_viga(ed, v1.id, 7.0, "V9"))
    nova = next(v for v in tipo.vigas if v.nome == "V9")
    assert v1.pontos == [(0.0, 0.0), (7.0, 0.0)] and nova.pontos == [(7.0, 0.0), (14.0, 0.0)]
    assert nova.id != v1.id and (nova.b, nova.h) == (v1.b, v1.h)
    assert v1.engaste_inicio and not v1.engaste_fim and not nova.engaste_inicio and nova.engaste_fim
    f1, f2 = tipo.furos_viga
    assert (f1.viga_id, f1.posicao) == (v1.id, 2.0)
    assert f2.viga_id == nova.id and f2.posicao == pytest.approx(3.0)
    assert set(v5.apoios) == {v1.id, nova.id}
    h.desfazer()
    assert v1.pontos == [(0.0, 0.0), (14.0, 0.0)] and v1.engaste_fim and len(tipo.vigas) == 8
    assert (f2.viga_id, f2.posicao) == (v1.id, 10.0) and v5.apoios == [v1.id]


def test_dividir_viga_em_polilinha_e_fora_das_pontas():
    """V8 (4,5;10,5)→(4,5;12)→(9,5;12)→(9,5;10,5), 1,5 + 5 + 1,5 m: corte a 4 m cai no 2º trecho, em (7;12)."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.comandos import ComandoRecusado, Historico
    from tests.test_cortes_edicao import edificio_exemplo
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    v8 = next(v for v in tipo.vigas if v.nome == "V8")
    for s in (0.0, 8.0, -1.0):
        with pytest.raises(ComandoRecusado):
            cm.dividir_viga(ed, v8.id, s, "V9")
    Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])).executar(cm.dividir_viga(ed, v8.id, 4.0, "V9"))
    nova = tipo.vigas[-1]
    assert v8.pontos == [(4.5, 10.5), (4.5, 12.0), (7.0, 12.0)]
    assert nova.pontos == [(7.0, 12.0), (9.5, 12.0), (9.5, 10.5)]
    # corte num vértice: o vértice não se repete
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    v8 = next(v for v in tipo.vigas if v.nome == "V8")
    Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])).executar(cm.dividir_viga(ed, v8.id, 1.5, "V9"))
    assert v8.pontos == [(4.5, 10.5), (4.5, 12.0)] and tipo.vigas[-1].pontos == [(4.5, 12.0), (9.5, 12.0), (9.5, 10.5)]


def test_comando_dividir_viga_na_planta(qtbot):
    """Vigas › Dividir: clique na V1 em (7;0,03) corta ali; a nova é a V9; o encontro das duas fica indefinido (*);
    o comando volta ao Selecionar; Ctrl+Z junta de novo."""
    janela, planta, ed, tipo = _janela(qtbot)
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    assert janela.registro.implementado("vigas.dividir")
    janela.registro.executar("vigas.dividir")
    assert planta.comando == "dividir_viga"
    planta.ponto_escolhido((7.0, 0.03))
    assert planta.comando is None                          # volta ao Selecionar
    nova = next(v for v in tipo.vigas if v.nome == "V9")
    assert v1.pontos[-1] == pytest.approx((7.0, 0.0)) and nova.pontos[0] == pytest.approx((7.0, 0.0))
    fig = next(f for f in planta.figuras if f.elemento_id in (v1.id, nova.id) and f.marcas_apoio
               and any(t == "indefinido" and p == pytest.approx((7.0, 0.0)) for t, p in f.marcas_apoio))
    assert fig is not None
    janela.pilha_desfazer.undo()
    assert v1.pontos == [(0.0, 0.0), (14.0, 0.0)] and all(v.nome != "V9" for v in tipo.vigas)


def _exemplo_tipo():
    from tests.test_cortes_edicao import edificio_exemplo
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    return ed, tipo, {v.nome: v for v in tipo.vigas}


def test_unir_vigas_em_l_fica_a_de_menor_numero():
    """J.15j, oráculo manual: V4 (0;0)→(0;10,5) e V1 (0;0)→(14;0) se encontram no início das duas. Fica a V1 (número
    menor), com o sentido dela: a V4 entra invertida antes → (0;10,5)→(0;0)→(14;0), canto mantido. Furo da V4 a 2 m
    do (0;0) → 10,5 − 2 = 8,5 m no eixo unido, ponto (0;2); furo da V1 a 3 m → 10,5 + 3 = 13,5 m, ponto (3;0).
    Engaste do fim da V4 em (0;10,5) vira o do início; o do encontro sai. Quem apoiava na V4 passa para a V1."""
    from estructo.modelo import FuroViga
    from estructo.modelo import comandos as cm
    from estructo.modelo.comandos import Historico
    from estructo.modelo.elementos import ponto_na_viga
    ed, tipo, v = _exemplo_tipo()
    v1, v4, v2 = v["V1"], v["V4"], v["V2"]
    v4.engaste_inicio, v4.engaste_fim = False, True        # só a ponta livre (0;10,5) engastada
    v1.engaste_inicio, v1.engaste_fim = True, True          # o do encontro (0;0) sai
    v2.apoios = [v4.id]
    v2.excecoes = {f"{tipo.id}#2": {"apoios": [v4.id]}}       # revisor J.15j (obs. 3)
    laje = tipo.lajes[0]
    laje.vigas_contorno = [v1.id, v4.id]
    tipo.furos_viga += [FuroViga("F1", viga_id=v4.id, posicao=2.0), FuroViga("F2", viga_id=v1.id, posicao=3.0)]
    h = Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    h.executar(cm.unir_vigas(ed, v4.id, v1.id))
    assert all(x.id != v4.id for x in tipo.vigas)
    assert v1.pontos == [(0.0, 10.5), (0.0, 0.0), (14.0, 0.0)]
    assert v1.engaste_inicio and v1.engaste_fim
    f1, f2 = tipo.furos_viga
    assert f1.viga_id == f2.viga_id == v1.id
    assert (f1.posicao, f2.posicao) == pytest.approx((8.5, 13.5))
    assert ponto_na_viga(v1, f1.posicao)[0] == pytest.approx((0.0, 2.0))
    assert ponto_na_viga(v1, f2.posicao)[0] == pytest.approx((3.0, 0.0))
    assert v2.apoios == [v1.id] and v2.excecoes[f"{tipo.id}#2"]["apoios"] == [v1.id]
    assert laje.vigas_contorno == [v1.id]                  # sem repetir a V1
    h.desfazer()
    assert any(x.id == v4.id for x in tipo.vigas) and v1.pontos == [(0.0, 0.0), (14.0, 0.0)]
    assert (f1.viga_id, f1.posicao) == (v4.id, 2.0) and v2.apoios == [v4.id]
    assert laje.vigas_contorno == [v1.id, v4.id]


def test_unir_vigas_alinhadas_tira_o_vertice_do_meio_e_recusa_sem_encontro():
    """V1 dividida a 7 m (V1 e V9) e unida de novo: volta (0;0)→(14;0) sem o vértice (7;0); sai a V9 (maior número).
    V1 e V2 (paralelas, sem ponta comum) são recusadas."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.comandos import ComandoRecusado, Historico
    ed, tipo, v = _exemplo_tipo()
    h = Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    h.executar(cm.dividir_viga(ed, v["V1"].id, 7.0, "V9"))
    v9 = next(x for x in tipo.vigas if x.nome == "V9")
    h.executar(cm.unir_vigas(ed, v9.id, v["V1"].id))
    assert v["V1"].pontos == [(0.0, 0.0), (14.0, 0.0)] and all(x.nome != "V9" for x in tipo.vigas)
    with pytest.raises(ComandoRecusado):
        cm.unir_vigas(ed, v["V1"].id, v["V2"].id)
    with pytest.raises(ComandoRecusado):
        cm.unir_vigas(ed, v["V1"].id, v["V1"].id)


def test_comando_unir_vigas_na_planta(qtbot):
    """Vigas › Unir com V1 e V4 escolhidas: fica a V1 em L; uma só escolhida é recusada; Ctrl+Z separa."""
    janela, planta, ed, tipo = _janela(qtbot)
    v = {x.nome: x for x in tipo.vigas}
    assert janela.registro.implementado("vigas.unir")
    janela._selecionar_do_3d(frozenset({v["V1"].id}))
    assert not janela.unir_vigas()
    janela._selecionar_do_3d(frozenset({v["V1"].id, v["V4"].id}))
    assert janela.unir_vigas()
    assert all(x.nome != "V4" for x in tipo.vigas) and len(v["V1"].pontos) == 3
    assert any(f.elemento_id == v["V1"].id for f in planta.figuras)
    janela.pilha_desfazer.undo()
    assert any(x.nome == "V4" for x in tipo.vigas) and len(v["V1"].pontos) == 2


def test_dividir_e_unir_soltam_a_cota_amarrada_na_viga():
    """Revisor J.15i (B1), oráculo manual: cota alinhada amarrada ao eixo da V1 em n2e0 (0;0) e n2e1 (14;0) mede 14 m.
    Dividida a 7 m, a V1 continua com 2 pontos e a chave n2e1 cairia no corte (7;0): a cota fica solta onde estava,
    ainda (0;0)→(14;0). Unindo de novo, idem. A laje contornada pela V1 ganha a V9 no contorno."""
    from estructo.modelo import DesenhoPlanta
    from estructo.modelo import comandos as cm
    from estructo.modelo.comandos import Historico
    from estructo.desenho.cotas import mapa_de_ancoras, pontos_da_cota
    ed, tipo, v = _exemplo_tipo()
    v1 = v["V1"]
    cota = DesenhoPlanta("Cota alinhada", "CT1", pontos=[(0.0, 0.0), (14.0, 0.0), (7.0, -1.0)],
                         ancoras=[f"{v1.id}|n2e0", f"{v1.id}|n2e1"])
    tipo.desenhos.append(cota)
    tipo.lajes[0].vigas_contorno = [v1.id]
    medida = lambda: pontos_da_cota(cota, mapa_de_ancoras(ed, tipo))[0][:2]    # noqa: E731
    assert medida() == [(0.0, 0.0), (14.0, 0.0)]
    h = Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    h.executar(cm.dividir_viga(ed, v1.id, 7.0, "V9"))
    v9 = next(x for x in tipo.vigas if x.nome == "V9")
    assert cota.ancoras == [] and medida() == [(0.0, 0.0), (14.0, 0.0)]
    assert tipo.lajes[0].vigas_contorno == [v1.id, v9.id]
    h.desfazer()
    assert cota.ancoras == [f"{v1.id}|n2e0", f"{v1.id}|n2e1"] and tipo.lajes[0].vigas_contorno == [v1.id]
    h.executar(cm.dividir_viga(ed, v1.id, 7.0, "V9"))
    v9 = next(x for x in tipo.vigas if x.nome == "V9")
    cota.ancoras = [f"{v1.id}|n2e0", f"{v1.id}|n2e1"]          # amarrada de novo à V1 (0;0)→(7;0)
    h.executar(cm.unir_vigas(ed, v1.id, v9.id))
    assert cota.ancoras == [] and medida() == [(0.0, 0.0), (7.0, 0.0)]


def test_dividir_e_unir_recusam_excecao_de_eixo():
    """Revisor J.15i (obs. 2): exceção H.3 no eixo ou no engaste da ocorrência recusa dividir e unir."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.comandos import ComandoRecusado
    ed, tipo, v = _exemplo_tipo()
    v["V1"].excecoes = {f"{tipo.id}#2": {"engaste_fim": True}}
    with pytest.raises(ComandoRecusado):
        cm.dividir_viga(ed, v["V1"].id, 7.0, "V9")
    with pytest.raises(ComandoRecusado):
        cm.unir_vigas(ed, v["V1"].id, v["V4"].id)


def test_inverter_volta_o_titulo_movido_ao_automatico():
    """Revisor J.15h (obs. 5): o deslocamento do título não segue para a outra ponta; Ctrl+Z devolve."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.comandos import Historico
    ed, tipo, v = _exemplo_tipo()
    v["V1"].deslocamento_titulo = (1.0, 0.5)
    h = Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    h.executar(cm.inverter_vigas(ed, [v["V1"].id]))
    assert v["V1"].titulo_invertido and v["V1"].deslocamento_titulo is None
    h.desfazer()
    assert v["V1"].deslocamento_titulo == (1.0, 0.5)


def test_ajustar_face_no_dominio():
    """J.15k, oráculo manual. V1 (0;0)→(14;0), b = 15 cm pelo eixo: faces em y = −0,075 (direita do sentido) e
    +0,075. Clique em (2;−0,05) escolhe a de baixo; face de referência y = −0,10 (P2 20×50 girado: y de −0,10 a
    +0,10) → a viga anda −0,025: eixo em y = −0,025. Viga "Face superior" b = 0,20: faces em −0,20 e 0 do eixo; clique
    em cima (y = +0,01, a face 0) com referência y = 0,30 → anda +0,30. Face inclinada (não paralela) e face já
    alinhada recusam."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.comandos import ComandoRecusado, Historico
    ed, tipo, v = _exemplo_tipo()
    v1 = v["V1"]
    h = Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    h.executar(cm.ajustar_face(ed, v1.id, (2.0, -0.05), ((4.25, -0.10), (4.75, -0.10))))
    assert v1.pontos == [pytest.approx((0.0, -0.025)), pytest.approx((14.0, -0.025))]
    h.desfazer()
    assert v1.pontos == [(0.0, 0.0), (14.0, 0.0)]
    v1.alinhamento, v1.b = "Face superior", 0.20
    h.executar(cm.ajustar_face(ed, v1.id, (2.0, 0.01), ((0.0, 0.30), (1.0, 0.30))))
    assert v1.pontos == [pytest.approx((0.0, 0.30)), pytest.approx((14.0, 0.30))]
    with pytest.raises(ComandoRecusado):
        cm.ajustar_face(ed, v1.id, (2.0, 0.31), ((4.25, -0.10), (4.25, 0.10)))     # face vertical
    with pytest.raises(ComandoRecusado):
        cm.ajustar_face(ed, v1.id, (2.0, 0.31), ((0.0, 0.30), (1.0, 0.30)))        # já alinhada


def test_aresta_mais_proxima():
    from estructo.planta import aresta_mais_proxima
    quadrado = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    assert aresta_mais_proxima([quadrado], (0.5, 0.1)) == ((0.0, 0.0), (1.0, 0.0))
    assert aresta_mais_proxima([quadrado], (0.95, 0.5)) == ((1.0, 0.0), (1.0, 1.0))


def test_comando_ajustar_face_na_planta(qtbot):
    """Vigas › Ajustar face: clique na V1 perto da face de baixo e no P2 perto da face de baixo → V1 em y = −0,025;
    clique no P2 perto da face da esquerda (não paralela) recusa; Ctrl+Z volta."""
    janela, planta, ed, tipo = _janela(qtbot)
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    assert janela.registro.implementado("vigas.ajustar_face")
    janela.registro.executar("vigas.ajustar_face")
    assert planta.comando == "ajustar_face"
    planta.ponto_escolhido((2.0, -0.05))
    planta.ponto_escolhido((4.5, -0.09))
    assert planta.comando is None
    assert v1.pontos == [pytest.approx((0.0, -0.025)), pytest.approx((14.0, -0.025))]
    janela.pilha_desfazer.undo()
    assert v1.pontos == [(0.0, 0.0), (14.0, 0.0)]
    janela.registro.executar("vigas.ajustar_face")
    planta.ponto_escolhido((2.0, -0.05))
    planta.ponto_escolhido((4.26, 0.0))
    assert v1.pontos == [(0.0, 0.0), (14.0, 0.0)]


def test_grips_do_texto_no_dominio():
    """J.15m, oráculo manual. Texto em (1;1), 0°, altura 2,5 mm. Grip 0 → (2;3): a inserção vai para lá. Grip 1 →
    (1;2): ângulo atan2(1, 0) = 90°. Grip 2 com o canto antes em (1,5;1,2) e o ponto novo em (2;1,4): fator =
    ((1)(0,5) + (0,4)(0,2)) / (0,5² + 0,2²) = 0,58 / 0,29 = 2 → altura 5 mm. Digitado 2 → 2x; 0 recusa."""
    from estructo.modelo import DesenhoPlanta
    from estructo.modelo import comandos as cm
    ed, tipo, _v = _exemplo_tipo()
    t = DesenhoPlanta("Texto", "T1", pontos=[(1.0, 1.0)], texto="ABC", altura_texto=2.5)
    tipo.desenhos.append(t)
    d = cm.mover_vertice(ed, t.id, 0, (2.0, 3.0), tipo.id).alterados[0].depois
    assert d.pontos[0] == (2.0, 3.0) and d.altura_texto == 2.5
    d = cm.mover_vertice(ed, t.id, 1, (1.0, 2.0), tipo.id).alterados[0].depois
    assert d.angulo == pytest.approx(math.pi / 2) and d.pontos[0] == (1.0, 1.0)
    d = cm.mover_vertice(ed, t.id, 2, (2.0, 1.4), tipo.id, referencia=(1.5, 1.2)).alterados[0].depois
    assert d.altura_texto == pytest.approx(5.0)
    assert cm.multiplicar_texto(ed, t.id, 2.0).alterados[0].depois.altura_texto == pytest.approx(5.0)
    for ruim in (lambda: cm.multiplicar_texto(ed, t.id, 0.0),
                 lambda: cm.mover_vertice(ed, t.id, 2, (0.0, 0.0), tipo.id, referencia=(1.5, 1.2)),
                 lambda: cm.mover_vertice(ed, t.id, 1, (1.0, 1.0), tipo.id)):
        with pytest.raises(cm.ComandoRecusado):
            ruim()


def test_grips_do_texto_na_planta(qtbot):
    """J.15m: o texto escolhido mostra 3 grips (inserção, inferior direito na linha de base, superior direito). Arrastar
    o inferior direito para cima da inserção gira 90°; clicar o grip de escala sem arrastar e digitar 2x dobra a
    altura; Esc larga o grip escolhido; Ctrl+Z desfaz."""
    from estructo.modelo import DesenhoPlanta
    from estructo.modelo import comandos as cm
    janela, planta, ed, tipo = _janela(qtbot)
    t = DesenhoPlanta("Texto", "T1", pontos=[(1.0, 1.0)], texto="ABC", altura_texto=2.5)
    assert janela._executar_dominio(cm.criar(ed, t, tipo.id))
    planta.selecionar([t.id])
    planta._mostrar_grips_vertice()
    g = [(q.pos().x(), q.pos().y()) for q in planta.grips_vertice]
    assert len(g) == 3 and g[0] == pytest.approx((1.0, 1.0))
    assert g[1][0] > 1.0 and g[1][1] == pytest.approx(1.0)
    assert g[2][0] == pytest.approx(g[1][0]) and g[2][1] > 1.0
    alvo = [(1.0, 3.0)]
    real = planta.resolver_ponto
    planta.resolver_ponto = lambda pos, a=alvo: (a[0], None)
    assert planta.pegar_vertice(QPointF(planta.canvas.mapFromScene(QPointF(*g[1]))))
    planta.arrastar_vertice(QPointF(0, 0))
    planta.soltar_vertice(QPointF(0, 0))
    assert t.angulo == pytest.approx(math.pi / 2)
    janela.pilha_desfazer.undo()
    assert t.angulo == 0.0
    planta.selecionar([t.id])
    planta._mostrar_grips_vertice()
    alvo[0] = g[2]
    assert planta.pegar_vertice(QPointF(planta.canvas.mapFromScene(QPointF(*g[2]))))
    planta.soltar_vertice(QPointF(0, 0))                    # sem arrastar: o grip fica escolhido
    assert planta._grip_pendente is not None
    planta.cancelar()
    assert planta._grip_pendente is None and t.altura_texto == 2.5
    assert planta.pegar_vertice(QPointF(planta.canvas.mapFromScene(QPointF(*g[2]))))
    planta.soltar_vertice(QPointF(0, 0))
    planta.resolver_ponto = real
    assert planta.digitar("2x")
    assert t.altura_texto == pytest.approx(5.0) and planta._grip_pendente is None


def test_grips_da_linha_de_construcao(qtbot):
    """J.15n, oráculo manual. Linha de (1;1) a (3;1): o clique sobre ela mostra 3 grips, (1;1), (3;1) e o meio (2;1).
    Arrastar a ponta final a (3;2) → (1;1)-(3;2), com DIST = √(2² + 1²) = 223,6 cm e ANG = atan(1/2) = 26,6°.
    Clique-clique no meio, novo meio em (2;5,5) → a linha anda (0;4) inteira: (1;5)-(3;6). Esc larga a linha."""
    janela, planta, ed, tipo = _janela(qtbot)
    planta.linhas_temporarias = [((1.0, 1.0), (3.0, 1.0))]
    planta.redesenhar_linhas()
    px = lambda x, y: QPointF(planta.canvas.mapFromScene(QPointF(x, y)))    # noqa: E731
    planta.linha_em = lambda pos: 0                     # tela de teste minúscula: o clique cai na linha
    planta.clique(px(1.5, 1.0))
    assert planta.linha_escolhida == 0
    assert [(g.pos().x(), g.pos().y()) for g in planta.grips_vertice] == [(1.0, 1.0), (3.0, 1.0), (2.0, 1.0)]
    alvo = [(3.0, 2.0)]
    planta.resolver_ponto = lambda pos, a=alvo: (a[0], None)
    planta._arrasto_vertice = ("linha:0", 1, [(1.0, 1.0), (3.0, 1.0), (2.0, 1.0)])
    textos = []
    planta.cursorMudou.connect(textos.append)
    planta.arrastar_vertice(QPointF(0, 0))
    assert "DIST = 223,6" in textos[-1] and "ANG = 26,6°" in textos[-1]
    planta.soltar_vertice(QPointF(0, 0))
    assert planta.linhas_temporarias == [((1.0, 1.0), (3.0, 2.0))]
    planta._grip_pendente = ("linha:0", 2, [(1.0, 1.0), (3.0, 2.0), (2.0, 1.5)])
    alvo[0] = (2.0, 5.5)
    planta.clique(px(0, 0))
    assert planta.linhas_temporarias == [((1.0, 5.0), (3.0, 6.0))] and planta._grip_pendente is None
    planta.cancelar()
    assert planta.linha_escolhida is None and not planta.grips_vertice



def _grip_pendente_na_ponta_da_v1(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    v = {x.nome: x for x in tipo.vigas}
    planta.selecionar([v["V1"].id])
    planta._mostrar_grips_vertice()
    g = [(q.pos().x(), q.pos().y()) for q in planta.grips_vertice]
    planta.resolver_ponto = lambda pos: (g[0], None)
    assert planta.pegar_vertice(QPointF(planta.canvas.mapFromScene(QPointF(*g[0]))))
    planta.soltar_vertice(QPointF(0, 0))
    assert planta._grip_pendente is not None
    planta.resolver_ponto = lambda pos: ((5.0, 5.0), None)
    return janela, planta, v


def test_grip_pendente_cai_quando_a_selecao_muda(qtbot):
    """Revisão J.15n (B1): grip escolhido na ponta da V1, depois a V2 escolhida pela árvore/3D. O clique seguinte é
    um clique comum: a V1 continua (0;0)-(14;0)."""
    janela, planta, v = _grip_pendente_na_ponta_da_v1(qtbot)
    planta.selecionar([v["V2"].id])
    assert planta._grip_pendente is None
    planta.clique(QPointF(10, 10))
    assert [tuple(p) for p in v["V1"].pontos] == [(0.0, 0.0), (14.0, 0.0)]


def test_grip_pendente_cai_depois_de_um_comando_e_do_desfazer(qtbot):
    """Revisão J.15n (B1): um comando no meio (ou o modelo mudado por Ctrl+Z) larga o grip; a V1 não anda."""
    from estructo.modelo import comandos as cm
    janela, planta, v = _grip_pendente_na_ponta_da_v1(qtbot)
    janela.registro.executar("vigas.dividir")
    planta.cancelar()
    planta.cancelar()
    assert planta.comando is None and planta._grip_pendente is None
    janela, planta, v = _grip_pendente_na_ponta_da_v1(qtbot)
    assert janela._executar_dominio(cm.mover_vertice(planta.edificio, v["V1"].id, 1, (14.0, 0.5)))
    planta.clique(QPointF(10, 10))
    assert planta._grip_pendente is None
    assert [tuple(p) for p in v["V1"].pontos] == [(0.0, 0.0), (14.0, 0.5)]


def test_2x_so_vale_no_grip_de_escala_do_texto(qtbot):
    """Revisão J.15n, obs. 1: "2x" num grip de viga não vira 2 cm; a entrada é recusada e a V1 fica onde está."""
    janela, planta, v = _grip_pendente_na_ponta_da_v1(qtbot)
    assert not planta.digitar("2x")
    assert [tuple(p) for p in v["V1"].pontos] == [(0.0, 0.0), (14.0, 0.0)]

def test_viga_x_viga_no_dominio():
    """J.15o, oráculo manual (retas dos eixos). Canto em L: V1 começa em (0,3;0) e V4 em (0;−0,2); as retas y = 0 e
    x = 0 cruzam em (0;0); a ponta da V1 anda 0,30 m e a da V4 0,20 m (≤ 0,50): as duas vão a (0;0). Encontro em T: V5
    começa em (4,5;0,4); cruza a V1 em (4,5;0), dentro do trecho dela e longe das pontas (4,5 m e 9,5 m): só a V5 anda.
    Ponta a 0,70 m recusa com 50 cm e passa com 1 m. Paralelas recusam."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.comandos import ComandoRecusado, Historico
    ed, tipo, v = _exemplo_tipo()
    v1, v4, v5 = v["V1"], v["V4"], v["V5"]
    v1.pontos = [(0.3, 0.0), (14.0, 0.0)]
    v4.pontos = [(0.0, -0.2), (0.0, 10.5)]
    h = Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    h.executar(cm.viga_x_viga(ed, v1.id, (0.4, 0.0), v4.id, (0.0, 0.5)))
    assert v1.pontos == [(0.0, 0.0), (14.0, 0.0)] and v4.pontos == [(0.0, 0.0), (0.0, 10.5)]
    h.desfazer()
    assert v1.pontos == [(0.3, 0.0), (14.0, 0.0)] and v4.pontos == [(0.0, -0.2), (0.0, 10.5)]
    v5.pontos = [(4.5, 0.4), (4.5, 10.5)]
    h.executar(cm.viga_x_viga(ed, v5.id, (4.5, 0.5), v1.id, (4.0, 0.0)))
    assert v5.pontos == [(4.5, 0.0), (4.5, 10.5)] and v1.pontos == [(0.3, 0.0), (14.0, 0.0)]
    v5.pontos = [(4.5, 0.7), (4.5, 10.5)]
    with pytest.raises(ComandoRecusado):
        cm.viga_x_viga(ed, v5.id, (4.5, 0.8), v1.id, (4.0, 0.0))
    dif = cm.viga_x_viga(ed, v5.id, (4.5, 0.8), v1.id, (4.0, 0.0), distancia_maxima=1.0)
    assert dif.alterados[0].depois.pontos[0] == pytest.approx((4.5, 0.0))
    with pytest.raises(ComandoRecusado):
        cm.viga_x_viga(ed, v1.id, (0.4, 0.0), v["V2"].id, (1.0, 5.0))
    with pytest.raises(ComandoRecusado):                       # já no cruzamento
        cm.viga_x_viga(ed, v["V2"].id, (0.1, 5.0), v4.id, (0.0, 5.0))


def test_comando_viga_x_viga_na_planta(qtbot):
    """Vigas › Viga × viga com cliques; o critério de fôrmas do edifício (1 m) deixa a ponta a 0,70 m andar."""
    from estructo.modelo import Criterio
    janela, planta, ed, tipo = _janela(qtbot)
    v = {x.nome: x for x in tipo.vigas}
    v["V5"].pontos = [(4.5, 0.7), (4.5, 10.5)]
    planta.redesenhar()
    assert janela.registro.implementado("vigas.viga_viga")
    janela.registro.executar("vigas.viga_viga")
    planta.ponto_escolhido((4.5, 0.9))
    planta.ponto_escolhido((3.0, 0.02))
    assert v["V5"].pontos[0] == (4.5, 0.7) and planta.comando == "viga_viga"   # 0,70 m > 0,50 m: recusa, segue
    janela.projeto.criterios.append(Criterio("formas_viga_viga_distancia_maxima", 1.0, "edifício", ed.id))
    planta.ponto_escolhido((4.5, 0.9))
    planta.ponto_escolhido((3.0, 0.02))
    assert v["V5"].pontos[0] == pytest.approx((4.5, 0.0)) and planta.comando is None
    janela.pilha_desfazer.undo()
    assert v["V5"].pontos[0] == (4.5, 0.7)


def test_acelerador_aceita_o_elemento_que_brilha(qtbot):
    """J.15l2: sem nada escolhido, F4 (Mover) com o pilar brilhando sob o cursor escolhe o pilar e já começa o Mover;
    Delete com a viga brilhando apaga a viga (Ctrl+Z volta). Com o cursor longe de tudo, o F4 só avisa."""
    janela, planta, ed, tipo = _janela(qtbot)
    janela.show()
    figs = [f for f in planta.figuras if f.camada == "ativo"]
    pilar = next(f for f in figs if f.tipo == "Pilar")
    anel = pilar.contornos[0]
    cx, cy = sum(p[0] for p in anel) / len(anel), sum(p[1] for p in anel) / len(anel)
    caixa = planta.cena.itemsBoundingRect()
    planta.mover_cursor(planta.canvas.mapFromScene(QPointF(caixa.right() + 50, caixa.bottom() + 50)))
    assert not janela.mover_selecao() and not planta.selecao
    planta.mover_cursor(planta.canvas.mapFromScene(QPointF(cx, cy)))
    assert janela.mover_selecao()
    assert planta.selecao == frozenset({pilar.elemento_id}) and planta.comando == "mover"
    planta.cancelar()
    planta.cancelar()
    janela._selecionar_do_3d(frozenset())
    viga = next(f for f in figs if f.tipo == "Viga" and len(f.eixo) == 2)
    meio = ((viga.eixo[0][0] + viga.eixo[1][0]) / 2, (viga.eixo[0][1] + viga.eixo[1][1]) / 2)
    planta.mover_cursor(planta.canvas.mapFromScene(QPointF(*meio)))
    assert planta.brilho_id == viga.elemento_id
    n = len(tipo.vigas)
    assert janela.apagar_selecao() and len(tipo.vigas) == n - 1
    janela.pilha_desfazer.undo()
    assert len(tipo.vigas) == n


def test_brilho_da_parte_nos_comandos_de_viga(qtbot):
    """J.15l3, oráculo manual na V1 (0;0)→(14;0), b = 15 cm pelo eixo (faces em y = ±0,075):
    - Viga × viga, cursor em (0,2;0,02): a ponta inicial, de x = 0 a min(14/3; 0,5) = 0,5;
    - Dividir, cursor em (7;0,03): a linha do corte em x = 7, de y = −0,075 a +0,075;
    - Ajustar face, cursor em (2;−0,05): a face de baixo, y = −0,075, de x = 0 a 14; no 2º clique, cursor no P2 em
      (4,5;−0,09): a face de baixo do P2, y = −0,10."""
    janela, planta, ed, tipo = _janela(qtbot)

    def caixa(pol):
        xs, ys = [p[0] for p in pol], [p[1] for p in pol]
        return min(xs), max(xs), min(ys), max(ys)
    janela.iniciar_anotacao("viga_viga")
    x0, x1, y0, y1 = caixa(planta.partes_do_comando((0.2, 0.02)))
    assert (x0, x1, y0, y1) == pytest.approx((0.0, 0.5, -0.075, 0.075))
    planta.mover_cursor(QPointF(planta.canvas.mapFromScene(QPointF(0.2, 0.02))))
    assert planta.brilho.isVisible() and planta.brilho_id == ""
    planta.cancelar()
    janela.iniciar_anotacao("dividir_viga")
    x0, x1, y0, y1 = caixa(planta.partes_do_comando((7.0, 0.03)))
    assert (x0 + x1) / 2 == pytest.approx(7.0) and (y0, y1) == pytest.approx((-0.075, 0.075), abs=1e-3)
    planta.cancelar()
    janela.iniciar_anotacao("ajustar_face")
    x0, x1, y0, y1 = caixa(planta.partes_do_comando((2.0, -0.05)))
    assert (x0, x1, (y0 + y1) / 2) == pytest.approx((0.0, 14.0, -0.075), abs=1e-3)
    planta.cliques_forma = [(2.0, -0.05)]
    x0, x1, y0, y1 = caixa(planta.partes_do_comando((4.5, -0.09)))
    assert (y0 + y1) / 2 == pytest.approx(-0.10, abs=1e-3) and (x0, x1) == pytest.approx((4.25, 4.75), abs=1e-3)
    assert planta.partes_do_comando((50.0, 50.0)) is None


def test_ajustar_face_brilho_e_clique_com_a_mesma_regra(qtbot):
    """Revisão J.15l3: cursor em (2;−0,12), 4,5 cm fora da face de baixo da V1 (|−0,12| ≤ 0,075 + 0,10): a face de
    baixo brilha e o clique a aceita; com o P2 (face de baixo em y = −0,10) a V1 vai a y = −0,10 + 0,075 = −0,025."""
    janela, planta, ed, tipo = _janela(qtbot)
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    janela.iniciar_anotacao("ajustar_face")
    pol = planta.partes_do_comando((2.0, -0.12))
    assert pol is not None and sum(p[1] for p in pol) / len(pol) == pytest.approx(-0.075, abs=1e-3)
    planta.ponto_escolhido((2.0, -0.12))
    planta.ponto_escolhido((4.5, -0.09))
    assert v1.pontos == [pytest.approx((0.0, -0.025)), pytest.approx((14.0, -0.025))]
