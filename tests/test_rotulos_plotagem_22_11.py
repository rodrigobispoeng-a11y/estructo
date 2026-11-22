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
    """Pedido de 21/11/2026 23h10 (figura do Eng. Rodrigo). r = 1: círculo de 32 lados, cruz até ±1,35 e, por
    quadrante, retas y = x + c com c = k·√2/6, k = 1..5 (c < √2). Para k = 3 (c = √2/2): t de −c/1 ... à mão,
    t0 = max(−c, (−c − √(2 − c²))/2) = max(−0,7071; (−0,7071 − 1,2247)/2 = −0,9659) = −0,7071 e
    t1 = min(0, (−0,7071 + 1,2247)/2 = 0,2588) = 0 → de (−0,7071; 0) a (0; 0,7071)."""
    import math
    arestas = pl.simbolo_da_estaca(0.0, 0.0, 1.0)
    assert len(arestas) == 32 + 2 + 2 * 5
    assert ((-1.35, 0.0), (1.35, 0.0)) in arestas and ((0.0, -1.35), (0.0, 1.35)) in arestas
    hach = arestas[34:]
    (a, b), = [t for t in hach if t[0][0] < 0 and t[1][1] > 0 and abs(t[1][1] - math.sqrt(2) / 2) < 1e-9]
    assert a == pytest.approx((-math.sqrt(2) / 2, 0.0)) and b == pytest.approx((0.0, math.sqrt(2) / 2))
    assert all(math.hypot(*p) <= 1.0 + 1e-9 for t in hach for p in t)       # dentro do círculo
    assert any(p[0] > 0 and p[1] < 0 for t in hach for p in t)              # e no quadrante de baixo à direita


def test_variantes_por_diametro():
    """Diâmetros diferentes no edifício: o menor usa a variante 0 (a figura), o seguinte a 1 (os outros quadrantes),
    depois a 2 (os quatro) e a 3 (sem hachura)."""
    assert pl.variante_da_estaca(0.40, (0.30, 0.40, 0.50)) == 1
    assert pl.variante_da_estaca(0.30, (0.30, 0.40)) == 0
    assert len(pl.simbolo_da_estaca(0, 0, 1.0, 1)) == 44 and len(pl.simbolo_da_estaca(0, 0, 1.0, 2)) == 54
    assert len(pl.simbolo_da_estaca(0, 0, 1.0, 3)) == 34
    v1 = pl.simbolo_da_estaca(0, 0, 1.0, 1)[34:]
    assert all(p[0] * p[1] >= -1e-9 for t in v1 for p in t)                 # cima-dir e baixo-esq (x·y ≥ 0)
    ed, fund, b = _bloco()
    assert pl.diametros_das_estacas(ed) == (0.5,)


def test_variante_na_figura_com_dois_blocos():
    """Dois blocos com Ø 50 e Ø 40 no edifício: o de Ø 40 (menor) com a variante 0, o de Ø 50 com a 1 (o primeiro
    traço da hachura do de Ø 50 começa à direita do centro, no quadrante de cima à direita)."""
    import dataclasses
    ed, fund, b = _bloco()
    b2 = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.5, nome="B2")
    b2.estacas = [dataclasses.replace(e, diametro=0.40) for e in b2.estacas]
    fund.blocos.append(b2)
    figs = {f.titulo: f for f in pl.figuras_da_planta(ed, fund.id) if f.tipo == "Bloco"}
    for nome, bloco, direita in (("B1", b, True), ("B2", b2, False)):
        (_e, (cx, _cy)) = bl.estacas_na_planta(bloco)[0]
        (a, _b) = figs[nome].arestas[34]
        assert (a[0] > cx) == direita
