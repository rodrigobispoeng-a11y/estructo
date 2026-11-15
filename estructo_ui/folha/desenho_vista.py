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


def _fundo(traco: QColor = PRETO):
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
                caneta.setColor(traco)
            return caneta

        cor_pilar = "#EBF2F2"

        def _get_fill_brush(self, color):
            pincel = super()._get_fill_brush(color)
            if self.entity_stack and pincel.style() != Qt.BrushStyle.NoBrush and \
                    sf.cor_da_hachura(self.entity_stack[-1][0]) is not None:
                return QBrush(QColor(self.cor_pilar), pincel.style())       # a hachura do pilar (pedido de 15/11)
            if not self._colorida() and pincel.style() != Qt.BrushStyle.NoBrush:
                pincel = QBrush(traco, pincel.style())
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


def grupo_do_documento(doc, criterios=None, traco: QColor = PRETO) -> QGraphicsItemGroup | None:
    """Os itens do desenho do documento (mm do modelo) num grupo fora de cena; None se não há o que desenhar."""
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import ColorPolicy, Configuration

    from estructo.modelo.pranchas import CriteriosPranchas
    dxf = dxf_da_vista(doc, criterios)
    temporaria = QGraphicsScene()
    fundo = _fundo(traco)(temporaria)
    fundo.camada_ferro = (criterios or CriteriosPranchas()).camada_ferro
    fundo.cor_pilar = (criterios or CriteriosPranchas()).cor_hachura_pilar_pdf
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


_PREVIAS: dict = {}


def previa_do_documento(doc, largura: int, altura: int, escuro: bool = False, criterios=None):
    """A prévia do detalhe na vista principal (pedido de 14/11/2026: o detalhe ocupa quase toda a área): o mesmo
    desenho da folha (textos, cotas, ferros, tabelas), ajustado ao retângulo com margem de 2 %. No fundo escuro o traço
    sai claro. None se não há o que desenhar."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPainter, QPixmap

    from estructo_ui.tema import CORES
    largura, altura = max(int(largura), 16), max(int(altura), 16)
    chave = (doc.id, doc.revisao, len(doc.objetos), getattr(doc, "verificacao", ""), largura, altura, escuro)
    if chave in _PREVIAS:
        return _PREVIAS[chave]
    traco = QColor(CORES.texto_vista_escuro) if escuro else PRETO
    grupo = grupo_do_documento(doc, criterios, traco)
    if grupo is None:
        return None
    from PySide6.QtGui import QTransform
    grupo.setTransform(QTransform.fromScale(1.0, -1.0))   # o DXF tem y para cima; a tela, para baixo
    cena = QGraphicsScene()
    cena.addItem(grupo)
    caixa = grupo.sceneBoundingRect()
    imagem = QPixmap(largura * 2, altura * 2)
    imagem.setDevicePixelRatio(2)
    imagem.fill(QColor(CORES.fundo_vista_escuro if escuro else CORES.fundo_vista))
    pintor = QPainter(imagem)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    margem = 0.02 * min(largura, altura)
    k = min((largura - 2 * margem) / max(caixa.width(), 1e-9), (altura - 2 * margem) / max(caixa.height(), 1e-9))
    w, h = caixa.width() * k, caixa.height() * k
    destino = QRectF((largura - w) / 2, (altura - h) / 2, w, h)        # centrado
    cena.render(pintor, destino, caixa, Qt.AspectRatioMode.KeepAspectRatio)
    pintor.end()
    if len(_PREVIAS) > 40:
        _PREVIAS.clear()
    _PREVIAS[chave] = imagem
    return imagem
