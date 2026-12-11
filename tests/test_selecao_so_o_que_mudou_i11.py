"""I11 (fluidez, 11/12/2026): selecionar pinta só os itens dos ids que entraram ou saíram da seleção. Oráculo: depois
de cada troca de seleção, o estilo de TODOS os itens da cena (caneta, pincel, cor do texto) é o mesmo que a pintura
inteira de antes daria."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractGraphicsShapeItem,
    QGraphicsLineItem,
    QGraphicsTextItem,
)

from tests.test_cena3d import _edificio


def _estilos(v) -> list:
    saida = []
    for item in v.cena.items():
        linha = [type(item).__name__]
        if isinstance(item, (QAbstractGraphicsShapeItem, QGraphicsLineItem)):
            c = item.pen()
            linha += [c.color().rgba(), c.widthF(), int(c.style().value), tuple(c.dashPattern()), c.isCosmetic()]
        if isinstance(item, QAbstractGraphicsShapeItem):
            b = item.brush()
            linha += [b.color().rgba(), int(b.style().value)]
        if isinstance(item, QGraphicsTextItem):
            linha.append(item.defaultTextColor().rgba())
        saida.append(tuple(linha))
    return saida


def test_selecao_pinta_igual_a_pintura_inteira(qtbot):
    from estructo_ui.planta.vista import VistaPlanta
    ed = _edificio()
    v = VistaPlanta()
    qtbot.addWidget(v)
    for pav in ed.pavimentos[:2]:
        v.carregar(ed, pav.id)
        ids = sorted({f.elemento_id for f in v.figuras if f.camada == "ativo"})
        assert ids
        pintados = []
        original = v._estilo_selecao

        def espia(somente=None):
            curto = somente is not None and v._estilo_pintado == v._assinatura_do_estilo()
            pintados.append(curto)
            original(somente=somente)
        v._estilo_selecao = espia
        for escolha in ([ids[0]], ids, ids[1:], [], [ids[-1]], ids[:1]):
            v.selecionar(escolha)
            depois = _estilos(v)
            v._estilo_selecao = original
            original()                                   # a pintura inteira, como antes
            assert _estilos(v) == depois
            v._estilo_selecao = espia
        assert any(pintados)                             # o caminho curto foi usado
        v._estilo_selecao = original


def test_zoom_diferente_pinta_tudo(qtbot):
    from estructo_ui.planta.vista import VistaPlanta
    ed = _edificio()
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, ed.pavimentos[1].id)
    v.selecionar([])                                     # depois do enquadrar (zoom novo): pintura inteira
    assert v._estilo_pintado == v._assinatura_do_estilo()
    v._escala = v._escala * 2                             # o tracejado na tela é em pixels: assinatura outra
    assert v._estilo_pintado != v._assinatura_do_estilo()
