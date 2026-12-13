"""O desenho da vista na aba da folha (P.7c2): o mesmo DXF que entra na folha (`saida_folha.dxf_da_vista`, com
textos, cotas, ferros, hachuras e tabelas), desenhado pelo `ezdxf.addons.drawing` num grupo de itens do Qt. Como no
PDF, tudo em preto, menos as barras e a hachura do pilar, na cor delas. O grupo fica em mm do modelo; quem chama põe a
escala 1/N e a posição da vista."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsItemGroup, QGraphicsPathItem, QGraphicsScene

PRETO = QColor("#000000")
FUNDO_CAD = "#000000"      # pedido de 16/11/2026: o fundo da tela dos editores de desenho, como no CAD
_CACHE: dict = {}          # (documento, revisão, critérios) → o DXF da vista (o desenho do Qt se refaz na cena)


def _fundo(traco: QColor | None = PRETO, regra=None, escala: float = 1.0):
    """O backend do Qt. `traco` None: as cores do DXF (ACI das camadas), como no CAD (pedido de 16/11/2026).
    `regra` (`saida_folha.regra_da_impressao`): a cor e a pena de cada traço como saem no PDF, a pena em mm de papel
    (× `escala`, porque o grupo fica em mm do modelo e a vista o reduz a 1/N): a tela do editor de folhas igual ao PDF
    (Eng. Rodrigo, 13/12/2026)."""
    from ezdxf.addons.drawing.pyqt import PyQtBackend

    from estructo.desenho import saida_folha as sf

    class Fundo(PyQtBackend):
        camada_ferro = "FERRO"
        gravando: list | None = None             # EM.6: os itens do primeiro desenho de um bloco

        _preenchendo = False

        def enter_entity(self, entity, properties):
            super().enter_entity(entity, properties)
            if regra is not None:
                regra.enter_entity(entity, properties)
                self._propriedades = properties

        def _add_item(self, item, entity_handle):
            if self._preenchendo and regra is not None:     # como o PDF: o preenchimento sem contorno
                item.setPen(QPen(Qt.PenStyle.NoPen))
            if self.gravando is not None:
                self.gravando.append(item)
            super()._add_item(item, entity_handle)

        def _colorida(self) -> bool:
            if not self.entity_stack:
                return False
            entidade, _ = self.entity_stack[-1]
            return sf.colorida(entidade, self.camada_ferro)

        def draw_solid_lines(self, lines, properties):
            if self.entity_stack and self.entity_stack[-1][0].dxftype() == "IMAGE":
                return                           # G.10: sem a borda da imagem da perspectiva
            # 04/12/2026 (zoom e arraste lentos na folha de fôrmas): o fundo do ezdxf punha um item do Qt por
            # segmento; uma linha tracejada ou pontilhada virava milhares de itens (293 mil numa folha, 2 s por
            # passo de zoom). Os segmentos da mesma chamada (mesma entidade, mesma caneta) vão num caminho só, com o
            # mesmo traço; o ponto isolado (segmento de comprimento zero) continua como o ezdxf desenha
            caminho, n = QPainterPath(), 0
            for s, e in lines:
                if s.isclose(e):
                    self.draw_point(s, properties)
                    continue
                caminho.moveTo(s.x, s.y)
                caminho.lineTo(e.x, e.y)
                n += 1
            if n:
                item = QGraphicsPathItem(caminho)
                item.setPen(self._get_pen(properties))
                self._add_item(item, properties.handle)

        def draw_filled_paths(self, paths, properties):
            self._preenchendo = True
            try:
                super().draw_filled_paths(paths, properties)
            finally:
                self._preenchendo = False

        def draw_filled_polygon(self, points, properties):
            self._preenchendo = True
            try:
                super().draw_filled_polygon(points, properties)
            finally:
                self._preenchendo = False

        def _get_pen(self, properties):
            if regra is not None:
                cor, largura = regra.cor_e_largura(properties)
                caneta = QPen(QColor(cor), largura * escala)
                caneta.setCapStyle(Qt.PenCapStyle.RoundCap)       # o PDF: setLineCap(1), setLineJoin(1)
                caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                return caneta
            caneta = super()._get_pen(properties)
            if traco is None:                    # tela do CAD: traço fino de 1 px em qualquer zoom, como no CAD
                caneta.setCosmetic(True)
                caneta.setWidthF(0.0)
            elif not self._colorida():
                caneta.setColor(traco)
            return caneta

        cor_pilar = "#EBF2F2"

        def _get_fill_brush(self, color):
            pincel = super()._get_fill_brush(color)
            if regra is not None and getattr(self, "_propriedades", None) is not None:
                # o PDF preenche na cor do traço (`_caneta`)
                return QBrush(QColor(regra.cor_e_largura(self._propriedades)[0]), pincel.style())
            if self.entity_stack and pincel.style() != Qt.BrushStyle.NoBrush and \
                    sf.cor_da_hachura(self.entity_stack[-1][0]) is not None:
                return QBrush(QColor(self.cor_pilar), pincel.style())       # a hachura do pilar (pedido de 15/11)
            if traco is not None and not self._colorida() and pincel.style() != Qt.BrushStyle.NoBrush:
                pincel = QBrush(traco, pincel.style())
            return pincel
    return Fundo


DPI_TELA_PERSPECTIVA = 120     # G.10: a imagem da perspectiva na tela (a emissão usa a resolução do estilo)


def _copiavel(item) -> bool:
    from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsPolygonItem
    return isinstance(item, (QGraphicsPathItem, QGraphicsPolygonItem, QGraphicsLineItem))


def _copia(item, dx: float, dy: float):
    """O item do Qt (`_copiavel`) deslocado de (dx, dy), com a mesma caneta e o mesmo pincel."""
    from PySide6.QtWidgets import QGraphicsLineItem
    tipo = type(item)
    if isinstance(item, QGraphicsLineItem):
        novo = tipo(item.line().translated(dx, dy))
        novo.setPen(item.pen())
        return novo
    novo = tipo(item.path().translated(dx, dy)) if isinstance(item, QGraphicsPathItem) else \
        tipo(item.polygon().translated(dx, dy))
    novo.setPen(item.pen())
    novo.setBrush(item.brush())
    return novo


def _frontend_de_blocos():
    """EM.6 (11/12/2026, planta de fôrmas da OBRA-7 com 3.445 cubetas): o frontend do ezdxf explode cada INSERT
    (`virtual_entities` + transformação de cada vértice) e desenha de novo. Aqui o bloco é desenhado uma vez para cada
    combinação de nome, giro, escalas e propriedades herdadas (BYBLOCK); as demais inserções iguais copiam os itens do
    Qt deslocados. Só a translação muda entre elas: tracejado e hachura do ezdxf não dependem da posição absoluta.
    Inserção com recorte (XCLIP), atributos, matriz (MINSERT) ou item que não se copia segue o caminho do ezdxf."""
    from ezdxf.addons.drawing import Frontend
    from ezdxf.entities import Insert

    class FrontendDeBlocos(Frontend):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._blocos: dict = {}

        def draw_composite_entity(self, entity, properties) -> None:
            fundo = self.pipeline.backend if hasattr(self.pipeline, "backend") else None
            if (not isinstance(entity, Insert) or entity.is_virtual or entity.mcount > 1 or entity.attribs
                    or entity.has_extension_dict or fundo is None or not hasattr(fundo, "gravando")
                    or fundo.gravando is not None):
                super().draw_composite_entity(entity, properties)
                return
            d = entity.dxf
            chave = (d.name, d.rotation, d.xscale, d.yscale, d.zscale, tuple(d.extrusion),
                     tuple(sorted((k, repr(v)) for k, v in vars(properties).items())))
            base = self._blocos.get(chave)
            if base is None:
                fundo.gravando = []
                try:
                    super().draw_composite_entity(entity, properties)
                finally:
                    itens, fundo.gravando = fundo.gravando, None
                self._blocos[chave] = (d.insert, itens) if all(map(_copiavel, itens)) else False
                return
            if base is False:
                super().draw_composite_entity(entity, properties)
                return
            p0, itens = base
            dx, dy = d.insert.x - p0.x, d.insert.y - p0.y
            for item in itens:
                fundo._add_item(_copia(item, dx, dy), d.handle)
    return FrontendDeBlocos


def chave_do_documento(doc, criterios=None, edificio=None) -> tuple:
    """O que muda o desenho do documento na folha (o mesmo critério do cache do DXF)."""
    from estructo.desenho import chamada_detalhe as ch
    return (doc.id, doc.revisao, len(doc.objetos), repr(criterios), id(edificio),
            hash((doc.aplicacao or {}).get("dxf", "")),        # 27/11/2026: a planta refeita troca o DXF guardado
            ch.assinatura(doc, edificio))                      # 04/12/2026: o original do ampliado e as chamadas


def dxf_da_vista(doc, criterios=None, edificio=None):
    from estructo.desenho import saida_folha as sf
    chave = chave_do_documento(doc, criterios, edificio)
    if chave not in _CACHE:
        if len(_CACHE) > 200:
            _CACHE.clear()
        _CACHE[chave] = sf.dxf_da_vista(doc, criterios, edificio=edificio, dpi=DPI_TELA_PERSPECTIVA)
    return _CACHE[chave]


def grupo_do_documento(doc, criterios=None, traco: QColor | None = PRETO,
                       edificio=None, escala: float | None = None,
                       cinzas: bool = False) -> QGraphicsItemGroup | None:
    """Os itens do desenho do documento (mm do modelo) num grupo fora de cena; None se não há o que desenhar.
    `traco` None: as cores das camadas sobre fundo preto (a cor 7 sai branca), só para a tela dos editores.
    `escala` (1:N da vista na folha): cores e penas como no PDF (`saida_folha.regra_da_impressao`, com `cinzas` das
    plantas e cortes), a pena em mm de papel (13/12/2026)."""
    from ezdxf.addons.drawing import RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration

    from estructo.modelo.pranchas import CriteriosPranchas
    dxf = dxf_da_vista(doc, criterios) if edificio is None else dxf_da_vista(doc, criterios, edificio)
    temporaria = QGraphicsScene()
    regra = None
    if escala is not None and traco is not None:
        from estructo.desenho import saida_folha as sf
        from estructo.desenho.fonte_romans import registrar_no_ezdxf
        registrar_no_ezdxf()    # os textos na Romans, como no PDF (Eng. Rodrigo, 13/12/2026: «sim, mesma fonte»)
        regra = sf.regra_da_impressao(dxf, criterios, cinzas)
    fundo = _fundo(traco, regra, float(escala or 1.0))(temporaria)
    fundo.camada_ferro = (criterios or CriteriosPranchas()).camada_ferro
    fundo.cor_pilar = (criterios or CriteriosPranchas()).cor_hachura_pilar_pdf
    config = Configuration(color_policy=ColorPolicy.COLOR) if traco is not None else \
        Configuration(color_policy=ColorPolicy.COLOR, background_policy=BackgroundPolicy.BLACK)
    trocados = _padroes_no_papel(dxf, escala) if regra is not None else []
    try:
        _frontend_de_blocos()(RenderContext(dxf), fundo, config=config).draw_layout(dxf.modelspace(), finalize=True)
    finally:
        for e, chave, valor in trocados:
            if chave == "$LTSCALE":
                e.header["$LTSCALE"] = valor
            else:
                e.dxf.ltscale = valor
    # pedido de 25/11/2026 (seção transversal sem os ferros em corte): `items()` vem de cima para baixo; o grupo
    # empilha na ordem em que recebe, então a lista vai de baixo para cima, para a hachura cheia (a primeira do DXF)
    # ficar embaixo das barras e do estribo, como no DXF e no PDF
    itens = [i for i in temporaria.items(Qt.SortOrder.AscendingOrder) if i.parentItem() is None]
    if not itens:
        return None
    grupo = QGraphicsItemGroup()
    for item in itens:
        temporaria.removeItem(item)
        grupo.addToGroup(item)
    return grupo


def _padroes_no_papel(dxf, escala) -> list:
    """Os padrões das linhas como no PDF da folha (`saida_folha.desenhar_no_canvas`), no desenho em mm do modelo da
    vista 1:N: lá o bloco entra em 1/N com $LTSCALE 1 e os padrões de papel do escritório (ESTILO_TQS, CHAMADA_,
    tracejada) voltam o ltscale a 1; aqui o mesmo traço no papel pede $LTSCALE = N e esses ltscale em 1. Sem isto a
    tela usava o $LTSCALE 500 da planta: o eixo traço-ponto saía com traços de 10 cm de papel, como linha cheia
    (Eng. Rodrigo, 13/12/2026, planta de locação). Devolve o que mudou, para voltar depois (o DXF fica no cache)."""
    from estructo.desenho import saida_folha as sf
    trocados = [(dxf, "$LTSCALE", dxf.header.get("$LTSCALE", 1.0))]
    dxf.header["$LTSCALE"] = float(escala)
    for bloco in dxf.blocks:
        for e in bloco:
            if (e.dxf.get("linetype", "").upper().startswith(("ESTILO_TQS", "CHAMADA_"))
                    or e.dxf.get("linetype", "") == sf.LINHA_TRACEJADA) and e.dxf.get("ltscale", 1.0) != 1.0:
                trocados.append((e, "ltscale", e.dxf.ltscale))
                e.dxf.ltscale = 1.0
    return trocados


def grupo_do_dxf(dxf) -> QGraphicsItemGroup | None:
    """O DXF (mm de papel) num grupo da cena, nas cores dele sobre o papel branco (07/12/2026: o carimbo do template
    do escritório)."""
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.addons.drawing.pyqt import PyQtBackend
    if dxf is None:
        return None
    temporaria = QGraphicsScene()
    Frontend(RenderContext(dxf), PyQtBackend(temporaria),
             config=Configuration(color_policy=ColorPolicy.COLOR, background_policy=BackgroundPolicy.WHITE)
             ).draw_layout(dxf.modelspace(), finalize=True)
    itens = [i for i in temporaria.items(Qt.SortOrder.AscendingOrder) if i.parentItem() is None]
    if not itens:
        return None
    grupo = QGraphicsItemGroup()
    for item in itens:
        temporaria.removeItem(item)
        grupo.addToGroup(item)
    return grupo


def grupo_da_tarja() -> QGraphicsItemGroup | None:
    """A tarja «projeto não liberado» (25/11/2026) nas cores do desenho, em mm do desenho (canto na origem)."""
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import ColorPolicy, Configuration
    from ezdxf.addons.drawing.pyqt import PyQtBackend

    from estructo.desenho import tarja_liberacao as tl
    dxf = tl.desenho()
    temporaria = QGraphicsScene()
    Frontend(RenderContext(dxf), PyQtBackend(temporaria), config=Configuration(color_policy=ColorPolicy.COLOR)
             ).draw_layout(dxf.modelspace(), finalize=True)
    itens = [i for i in temporaria.items(Qt.SortOrder.AscendingOrder) if i.parentItem() is None]
    if not itens:
        return None
    grupo = QGraphicsItemGroup()
    for item in itens:
        temporaria.removeItem(item)
        grupo.addToGroup(item)
    return grupo


_PREVIAS: dict = {}
_CENAS: dict = {}       # 16/11/2026: o desenho do detalhe (DXF → cena) feito uma vez; mudar o tamanho só repinta


def previa_do_documento(doc, largura: int, altura: int, escuro: bool = False, criterios=None):
    """A prévia do detalhe na vista principal (pedido de 14/11/2026: o detalhe ocupa quase toda a área): o mesmo
    desenho da folha (textos, cotas, ferros, tabelas), ajustado ao retângulo com margem de 2 %. None se não há o que
    desenhar. Pedido de 16/11/2026: na tela, o esquema do CAD, fundo preto com as cores das camadas (o PDF continua
    monocromático); antes o traço saía preto e sumia no tema escuro. `escuro` fica pela assinatura de quem chama."""
    largura, altura = max(int(largura), 16), max(int(altura), 16)
    chave = (doc.id, doc.revisao, len(doc.objetos), getattr(doc, "verificacao", ""), largura, altura, "nitida")
    if chave in _PREVIAS:
        return _PREVIAS[chave]
    chave_cena = chave[:4] + (id(criterios),)
    if chave_cena not in _CENAS:
        # pedido de 16/11/2026: a prévia é a mesma tela do editor (as cores de tela das referências do escritório)
        from estructo_ui.desenho2d.documento_vista import VistaDocumento
        vista = VistaDocumento(doc)
        vista.criterios = criterios
        caixa = vista.cena.itemsBoundingRect()
        if caixa.isEmpty():
            vista.deleteLater()
            return None
        if len(_CENAS) > 12:
            _CENAS.clear()
        _CENAS[chave_cena] = (vista, caixa)
    vista, caixa = _CENAS[chave_cena]
    imagem = imagem_da_cena(vista.cena, caixa, largura, altura)
    if len(_PREVIAS) > 40:
        _PREVIAS.clear()
    _PREVIAS[chave] = imagem
    return imagem


def imagem_da_cena(cena, caixa, largura: int, altura: int):
    """A cena do editor (y para cima) desenhada no retângulo `largura` × `altura`, centrada, margem de 2 %, fundo do
    CAD: a imagem da prévia (`previa_do_documento`; DT.4, 08/12/2026: também a prévia da janela Detalhes típicos)."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QGuiApplication, QPainter, QPixmap

    largura, altura = max(int(largura), 16), max(int(altura), 16)
    # nitidez como a do TQS (Eng. Rodrigo, 23/11/2026 12h40): a imagem na densidade real da tela (antes 2x fixo, que a
    # tela de 125 %/150 % reduzia e borrava) e o traço sem suavização, um pixel cheio na cor da camada
    tela = QGuiApplication.primaryScreen()
    dpr = max(1.0, float(tela.devicePixelRatio()) if tela is not None else 1.0)
    imagem = QPixmap(round(largura * dpr), round(altura * dpr))
    imagem.setDevicePixelRatio(dpr)
    imagem.fill(QColor(FUNDO_CAD))
    pintor = QPainter(imagem)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    pintor.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    margem = 0.02 * min(largura, altura)
    k = min((largura - 2 * margem) / max(caixa.width(), 1e-9), (altura - 2 * margem) / max(caixa.height(), 1e-9))
    w, h = caixa.width() * k, caixa.height() * k
    destino = QRectF((largura - w) / 2, (altura - h) / 2, w, h)        # centrado
    pintor.translate(0.0, altura)               # a cena do editor tem y para cima, como a vista dele
    pintor.scale(1.0, -1.0)
    cena.render(pintor, destino, caixa, Qt.AspectRatioMode.KeepAspectRatio)
    pintor.end()
    return imagem
