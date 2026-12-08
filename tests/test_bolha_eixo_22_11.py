"""Pedidos do Eng. Rodrigo de 21/11/2026 23h07 (Cuiabá): círculo do eixo com 80 cm em 1:50 (raio de 8 mm de papel:
8 × 50 / 1000 = 0,40 m) e hachura cinza-escuro, nível 251 do CAD, no modelador (05/12/2026: sem hachura no modelador e na verificação); 23h11: na plotagem (e no DXF, que
segue a plotagem) hachura cinza-clara, nível 9, com a letra e o contorno pretos."""
import pytest

from estructo.desenho import esquema_plotagem as ep
from estructo.estilo_planta import EstiloPlanta


def test_padroes():
    from estructo import planta as pl
    assert EstiloPlanta().eixo_raio_bolha_mm == 8.0
    assert pl.ALTURAS_TEXTO_MM["titulo"] == 3.2
    # 08/12/2026 (cartão do Eng. Rodrigo, «4 mm em todas, como a entrega»): substitui a letra do título de 21/11 23h27
    assert EstiloPlanta().eixo_texto_mm == 4.0
    for estado in ("modelador", "verificacao"):
        # 05/12/2026 21h59 Cuiabá (Eng. Rodrigo): no modelador e na verificação o círculo fica sem hachura sólida
        assert ep.padrao().propriedades("Eixo", "bolha", estado).hachura_nivel == 0
    assert ep.padrao().propriedades("Eixo", "bolha", "formas").hachura_nivel == 9


def test_bolha_hachurada_na_tela_e_no_dxf(qtbot):
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QGraphicsEllipseItem

    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import Eixo
    from estructo_ui.planta.exportar_dxf import exportar_planta_formas
    from estructo_ui.planta.vista import VistaPlanta
    from tests.test_bloco_q2b2 import _caso
    _proj, ed, fund = _caso([(5.0, 2.0)])
    eixo = Eixo("A", pontos=[(-1.0, 0.0), (15.0, 0.0)])
    cm.aplicar(ed, cm.criar(ed, eixo))
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    v.definir_escala(50)
    bolha = next(i for i in v.itens_desenho[eixo.id] if isinstance(i, QGraphicsEllipseItem))
    assert bolha.rect().width() == pytest.approx(0.80)
    assert bolha.brush().color().alpha() == 0                   # sem hachura no modelador (05/12/2026)
    doc, _rel = exportar_planta_formas(v)
    hachuras = [h for h in doc.modelspace().query("HATCH") if h.dxf.color == 9]
    assert len(hachuras) == 2                                    # uma bolha em cada ponta
    v.definir_estado_plotagem("formas")
    bolha = next(i for i in v.itens_desenho[eixo.id] if isinstance(i, QGraphicsEllipseItem))
    assert bolha.brush().color() == QColor("#C0C0C0") and bolha.pen().color() == QColor("#000000")
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    letra = next(i for i in v.itens_desenho[eixo.id] if isinstance(i, QGraphicsSimpleTextItem))
    assert letra.espessura_papel == (0.30, 4.0)    # traço do título; letra de 4 mm (cartão de 08/12/2026)
