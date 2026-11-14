"""O desenho da vista na aba da folha (P.7c2): o mesmo DXF que entra na folha (`saida_folha.dxf_da_vista`, com
textos, cotas, ferros, hachuras e tabelas), desenhado pelo `ezdxf.addons.drawing` num grupo de itens do Qt. Como no
PDF, tudo em preto, menos as barras e a hachura do pilar, na cor delas. O grupo fica em mm do modelo; quem chama põe a
escala 1/N e a posição da vista."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QGraphicsItemGroup, QGraphicsScene

PRETO = QColor("#000000")
_CACHE: dict = {}          # (documento, revisão, critérios) → o DXF da vista (o desenho do Qt se refaz na cena)


def _fundo():
    from ezdxf.addons.drawing.pyqt import PyQtBackend

    from estructo.desenho import saida_folha as sf

    class Fundo(PyQtBackend):
        camada_ferro = "FERRO"

        def _colorida(self) -> bool:
            if not self.entity_stack:
                return False
            entidade, _ = self.entity_stack[-1]
            return sf.colorida(entidade, self.camada_ferro)

        def _get_pen(self, properties):
            caneta = super()._get_pen(properties)
            if not self._colorida():
                caneta.setColor(PRETO)
            return caneta

        def _get_fill_brush(self, color):
            pincel = super()._get_fill_brush(color)
            if not self._colorida() and pincel.style() != Qt.BrushStyle.NoBrush:
                pincel = QBrush(PRETO, pincel.style())
            return pincel
    return Fundo


def dxf_da_vista(doc, criterios=None):
    from estructo.desenho import saida_folha as sf
    chave = (doc.id, doc.revisao, len(doc.objetos), repr(criterios))
    if chave not in _CACHE:
        if len(_CACHE) > 200:
            _CACHE.clear()
        _CACHE[chave] = sf.dxf_da_vista(doc, criterios)
    return _CACHE[chave]


def grupo_do_documento(doc, criterios=None) -> QGraphicsItemGroup | None:
    """Os itens do desenho do documento (mm do modelo) num grupo fora de cena; None se não há o que desenhar."""
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import ColorPolicy, Configuration

    from estructo.modelo.pranchas import CriteriosPranchas
    dxf = dxf_da_vista(doc, criterios)
    temporaria = QGraphicsScene()
    fundo = _fundo()(temporaria)
    fundo.camada_ferro = (criterios or CriteriosPranchas()).camada_ferro
    Frontend(RenderContext(dxf), fundo, config=Configuration(color_policy=ColorPolicy.COLOR)).draw_layout(
        dxf.modelspace(), finalize=True)
    itens = [i for i in temporaria.items() if i.parentItem() is None]
    if not itens:
        return None
    grupo = QGraphicsItemGroup()
    for item in itens:
        temporaria.removeItem(item)
        grupo.addToGroup(item)
    return grupo
