"""Pedidos do Eng. Rodrigo de 21/11/2026 23h (Cuiabá):

- bloco em planta: título, dimensão em planta, HF (altura), NE (número de estacas) e Ø (diâmetro da estaca);
- na plotagem, traço dos títulos 0,3 mm e das dimensões 0,2 mm (tela e DXF);
- o DXF fiel à plotagem: cubetas com os cantos arredondados também no arquivo.

Oráculo do bloco (Q.2b2, à mão): 4 estacas D = 0,50 com eixos a ±0,75 e contorno a ±1,15 → 230/230, NE=4 Ø=50."""
import pytest

from estructo import planta as pl
from estructo.fundacoes.blocos import arranjos as ar
from estructo.modelo import blocos as bl

from tests.test_bloco_q2b2 import _caso


def _bloco():
    _proj, ed, fund = _caso([(5.0, 2.0)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.5, nome="B1")
    fund.blocos.append(b)
    return ed, fund, b


def test_rotulo_do_bloco():
    ed, fund, b = _bloco()
    (f,) = [x for x in pl.figuras_da_planta(ed, fund.id) if x.tipo == "Bloco"]
    assert f.titulo == "B1" and f.dimensao == "230/230"
    assert f.dimensao_superior == f"HF={round(b.altura * 100)}\nNE=4 Ø=50"
    assert f.posicao_rotulo == pytest.approx((6.15, 3.15))        # canto superior direito, por fora


def test_traco_dos_textos_na_plotagem(qtbot):
    from estructo_ui.planta.vista import ESPESSURA_DIMENSAO_MM, ESPESSURA_TITULO_MM, VistaPlanta
    assert (ESPESSURA_TITULO_MM, ESPESSURA_DIMENSAO_MM) == (0.30, 0.20)
    ed, fund, b = _bloco()
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    assert v.rotulos[b.id].espessura_papel is None                 # tela: 1 px, como antes
    v.definir_estado_plotagem("formas")
    titulo = v.rotulos[b.id]
    assert titulo.espessura_papel == (0.30, pl.ALTURAS_TEXTO_MM["titulo"])
    dim, sup = v.rotulos_dim[b.id]
    assert dim.espessura_papel == sup.espessura_papel == (0.20, pl.ALTURA_TEXTO_MM)


def test_dxf_com_traco_dos_textos_e_linhas_do_bloco(qtbot):
    from estructo_ui.planta.exportar_dxf import exportar_planta_formas
    from estructo_ui.planta.vista import VistaPlanta
    ed, fund, b = _bloco()
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    doc, _rel = exportar_planta_formas(v)
    textos = {e.dxf.text: e.dxf.lineweight for e in doc.modelspace().query("TEXT")}
    assert textos["B1"] == 30 and textos["230/230"] == 20
    assert textos["NE=4 Ø=50"] == 20 and f"HF={round(b.altura * 100)}" in textos    # uma linha por TEXT


def test_dxf_cubeta_com_cantos_arredondados(janela_planta):
    from PySide6.QtCore import QPointF

    from estructo.geometria import poligonos as pg
    from estructo_ui import enchimentos_planta as ench
    from estructo_ui.planta.exportar_dxf import exportar_planta_formas
    from tests.test_enchimentos_lajes import ITEM
    janela, planta, _ed, tipo = janela_planta
    laje = max(tipo.lajes, key=lambda x: pg.area(x.contorno) if len(x.contorno) >= 3 else 0)
    janela._enchimento = (ITEM, 0.05, 0.0)
    janela._selecionar_do_3d(frozenset({laje.id}))
    assert ench.iniciar_distribuir(janela) and planta.botao_direito(QPointF(10, 10))
    doc, _rel = exportar_planta_formas(planta)
    (bloco,) = [b for b in doc.blocks if b.name.startswith("CUBETA")][:1]
    for pol in bloco.query("LWPOLYLINE"):
        assert len(pol) > 4 * 4                                      # cada canto em vários segmentos, não chanfro


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture)


def test_simbolo_da_estaca():
    """Figuras do Eng. Rodrigo de 21/11/2026 23h26. r = 1, variante 0 (metade de cima): leque de 180/7,5 + 1 = 25
    raios do centro ao arco (as duas bordas incluídas), cruz por fora até 1,35 e, no eixo de baixo (fora do setor),
    traço-ponto de 0,1 a 0,95. Nada passa de 1,35 do centro."""
    import math
    arestas = pl.simbolo_da_estaca(0.0, 0.0, 1.0, 0)
    raios = [t for t in arestas if t[0] == (0.0, 0.0)]
    assert len(raios) == 25 and all(math.hypot(*t[1]) == pytest.approx(1.0) and t[1][1] >= -1e-9 for t in raios)
    for d in ((1.35, 0.0), (-1.35, 0.0), (0.0, 1.35), (0.0, -1.35)):
        assert any(b == pytest.approx(d) for _a, b in arestas)
    assert any(a == pytest.approx((0.0, -0.10)) and b == pytest.approx((0.0, -0.45)) for a, b in arestas)
    assert not any(a == pytest.approx((0.0, 0.10)) for a, _b in arestas)        # no setor o eixo é o raio cheio
    assert max(math.hypot(*p) for t in arestas for p in t) == pytest.approx(1.35)
    # arco tracejado embaixo: há folgas (nenhum segmento do arco cruza 180° + 10° = 190°, primeira folga)
    arco = [t for t in arestas if all(abs(math.hypot(*p) - 1.0) < 1e-9 for p in t)]
    angulo = lambda p: math.degrees(math.atan2(p[1], p[0])) % 360      # noqa: E731
    assert not any(min(angulo(a), angulo(b)) < 185.0 < max(angulo(a), angulo(b)) for a, b in arco)


def test_variantes_por_diametro():
    """Diâmetros diferentes no edifício: do menor ao maior, metade de cima, de baixo, da esquerda, da direita e os
    quatro quadrantes; depois recomeça."""
    import math
    assert pl.variante_da_estaca(0.40, (0.30, 0.40, 0.50)) == 1
    assert pl.variante_da_estaca(0.30, (0.30, 0.40)) == 0
    assert pl.variante_da_estaca(0.90, tuple(0.1 * k for k in range(1, 10))) == 0          # a nona recomeça
    for v, quadrante in ((4, (1, 1)), (5, (-1, 1)), (6, (-1, -1)), (7, (1, -1))):
        raios = [t[1] for t in pl.simbolo_da_estaca(0, 0, 1.0, v) if t[0] == (0.0, 0.0)]
        assert len(raios) == 13
        assert all(p[0] * quadrante[0] >= -1e-9 and p[1] * quadrante[1] >= -1e-9 for p in raios)
    ed, fund, b = _bloco()
    assert pl.diametros_das_estacas(ed) == (0.5,)


def test_variante_na_figura_com_dois_blocos():
    """Dois blocos com Ø 50 e Ø 40 no edifício: o de Ø 40 (menor) com a metade de cima hachurada, o de Ø 50 com a de
    baixo."""
    import dataclasses
    ed, fund, b = _bloco()
    b2 = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.5, nome="B2")
    b2.estacas = [dataclasses.replace(e, diametro=0.40) for e in b2.estacas]
    fund.blocos.append(b2)
    figs = {f.titulo: f for f in pl.figuras_da_planta(ed, fund.id) if f.tipo == "Bloco"}
    for nome, bloco, sinal in (("B1", b, -1), ("B2", b2, 1)):
        centros = {(round(cx, 9), round(cy, 9)) for _e, (cx, cy) in bl.estacas_na_planta(bloco)}
        raios = [(t[0], t[1]) for t in figs[nome].arestas if (round(t[0][0], 9), round(t[0][1], 9)) in centros]
        assert raios and all((q[1] - c[1]) * sinal >= -1e-9 for c, q in raios)


def test_rotulo_do_pilar_abaixo_do_da_fundacao_na_plotagem(qtbot):
    """Pedido de 21/11/2026 23h29: na plotagem, o título e a dimensão do P1 (nasce no B1) vão para logo abaixo do
    rótulo do bloco, alinhados à esquerda com ele; fora da plotagem ficam junto do vértice do pilar, como antes."""
    from estructo_ui.planta.vista import VistaPlanta
    ed, fund, b = _bloco()
    assert pl.fundacao_de_cada_pilar(pl.figuras_da_planta(ed, fund.id)) == {"P1": b.id}
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    antes = v.rotulos["P1"].sceneBoundingRect().left()
    v.definir_estado_plotagem("formas")
    pil, blo = v.rotulos["P1"].sceneBoundingRect(), v.rotulos[b.id]
    caixa_bloco = blo.sceneBoundingRect().united(blo.mapRectToScene(blo.childrenBoundingRect()))
    assert pil.left() == pytest.approx(caixa_bloco.left(), abs=1e-6) and pil.left() != pytest.approx(antes)
    assert pil.center().y() < caixa_bloco.top() + 1e-6 + pil.height()        # embaixo (y do modelo para cima)
