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
