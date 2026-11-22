"""Pedidos do Eng. Rodrigo de 21/11/2026 23h07 (Cuiabá): círculo do eixo com 80 cm em 1:50 (raio de 8 mm de papel:
8 × 50 / 1000 = 0,40 m) e hachura cinza-escuro, nível 251 do CAD (na tela pelo esquema, no DXF como HATCH cor 251)."""
import pytest

from estructo.desenho import esquema_plotagem as ep
from estructo.estilo_planta import EstiloPlanta


def test_padroes():
    assert EstiloPlanta().eixo_raio_bolha_mm == 8.0
    for estado in ("modelador", "verificacao", "formas"):
        assert ep.padrao().propriedades("Eixo", "bolha", estado).hachura_nivel == 251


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
    assert bolha.brush().color() == QColor(ep.cor_aci(251, v.fundo_e_escuro()))
    doc, _rel = exportar_planta_formas(v)
    hachuras = [h for h in doc.modelspace().query("HATCH") if h.dxf.color == 251]
    assert len(hachuras) == 2                                    # uma bolha em cada ponta
