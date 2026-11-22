"""Pedido do Eng. Rodrigo (21/11/2026 22h54): no modo de plotagem as cubetas têm os cantos arredondados, na linha
externa e na interna. Oráculo do arredondamento à mão: quadrado (0;0)-(1;1) com raio 0,1 começa em (0; 0,1) (recuo
de 0,1 a partir do vértice 0 rumo ao vértice anterior (0;1)) e tem 4 curvas."""
import pytest
from PySide6.QtGui import QPainterPath

from tests.test_enchimentos_lajes import ITEM
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _curvas(caminho: QPainterPath) -> int:
    return sum(1 for k in range(caminho.elementCount())
               if caminho.elementAt(k).type == QPainterPath.ElementType.CurveToElement)


def test_poligono_arredondado():
    from estructo_ui.planta.vista import _poligono_arredondado
    c = _poligono_arredondado([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)], 0.1)
    e = c.elementAt(0)
    assert (e.x, e.y) == pytest.approx((0.0, 0.1))
    assert _curvas(c) == 4
    r = c.boundingRect()
    assert (r.left(), r.top(), r.right(), r.bottom()) == pytest.approx((0.0, 0.0, 1.0, 1.0))


def test_cubetas_arredondadas_so_na_plotagem(janela_planta):
    from PySide6.QtCore import QPointF

    from estructo_ui import enchimentos_planta as ench
    janela, planta, _ed, tipo = janela_planta
    from estructo.geometria import poligonos as pg
    laje = max(tipo.lajes, key=lambda x: pg.area(x.contorno) if len(x.contorno) >= 3 else 0)
    janela._enchimento = (ITEM, 0.05, 0.0)
    janela._selecionar_do_3d(frozenset({laje.id}))
    assert ench.iniciar_distribuir(janela) and planta.botao_direito(QPointF(10, 10))
    ident = next(f.elemento_id for f in planta.figuras if f.tipo == "Cubeta")
    externa = lambda: planta.itens[ident][0].path()                                         # noqa: E731
    interna = lambda: next(i for i in planta.itens[ident][0].childItems() if i.data(1) == "linhas_cubeta").path()  # noqa
    assert _curvas(externa()) == 0 and _curvas(interna()) == 0
    planta.definir_estado_plotagem("formas")
    assert _curvas(externa()) == 4 and _curvas(interna()) == 4
    planta.definir_estado_plotagem("modelador")
    assert _curvas(externa()) == 0
