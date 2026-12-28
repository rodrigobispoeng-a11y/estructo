"""O desenho da vista na aba da folha (P.7c2): o mesmo DXF que entra na folha (`saida_folha.dxf_da_vista`, com
textos, cotas, ferros, hachuras e tabelas), desenhado pelo `ezdxf.addons.drawing` num grupo de itens do Qt. Como no
PDF, tudo em preto, menos as barras e a hachura do pilar, na cor delas. O grupo fica em mm do modelo; quem chama põe a
escala 1/N e a posição da vista."""
from __future__ import annotations

import threading

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsItemGroup, QGraphicsPathItem, QGraphicsScene

PRETO = QColor("#000000")
FUNDO_CAD = "#000000"      # pedido de 16/11/2026: o fundo da tela dos editores de desenho, como no CAD
_CACHE: dict = {}          # (documento, revisão, critérios) → o DXF da vista (o desenho do Qt se refaz na cena)


def _pincel_sem_atualizar() -> None:
    """GD.12 (14/12/2026): o ezdxf pinta a hachura dos caminhos e polígonos com o pincel no padrão da tela
    (`_set_cosmetic_brush`) gravando o pincel novo NO ITEM a cada pintura (`item.setBrush`); se a transformação mudou
    (mover um detalhe, zoom, arrasto, abrir), o item se dá por alterado e a folha inteira se pinta de novo logo depois
    (2 pinturas por comando, 20–40 ms cada na OBRA-3). Aqui o mesmo pincel vai só ao pintor, como o `paint` do Qt faz
    (caneta, pincel, desenho, contorno da seleção): o mesmo desenho, sem a 2ª pintura."""
    from ezdxf.addons.drawing import pyqt as eq
    from PySide6.QtWidgets import QGraphicsPolygonItem, QStyle
    if getattr(eq, "_estructo_pincel", False):
        return
    selecionado = QStyle.StateFlag.State_Selected
    # sem padrão (nenhum ou cheio) a transformação do pincel não muda nada no desenho: o `paint` do Qt direto
    sem_padrao = (Qt.BrushStyle.NoBrush, Qt.BrushStyle.SolidPattern)

    def pincel(item, painter):
        b = QBrush(item.brush())
        b.setTransform(painter.transform().inverted()[0].scale(1, -1))
        return b

    def caminho(self, painter, option, widget=None):
        if self.brush().style() in sem_padrao:
            return QGraphicsPathItem.paint(self, painter, option, widget)
        if option.state & selecionado:          # o contorno da seleção fica com o Qt (o caminho de antes)
            eq._set_cosmetic_brush(self, painter)
            return QGraphicsPathItem.paint(self, painter, option, widget)
        painter.setPen(self.pen())
        painter.setBrush(pincel(self, painter))
        painter.drawPath(self.path())

    def poligono(self, painter, option, widget=None):
        if self.brush().style() in sem_padrao:
            return QGraphicsPolygonItem.paint(self, painter, option, widget)
        if option.state & selecionado:
            eq._set_cosmetic_brush(self, painter)
            return QGraphicsPolygonItem.paint(self, painter, option, widget)
        painter.setPen(self.pen())
        painter.setBrush(pincel(self, painter))
        painter.drawPolygon(self.polygon(), self.fillRule())

    eq._CosmeticPath.paint = caminho
    eq._CosmeticPolygon.paint = poligono
    eq._estructo_pincel = True


def _gravador():
    """EM.9: o fundo do Qt do ezdxf que, criado sem cena, grava os itens em `itens` (o molde, na ordem de
    empilhamento) em vez de pô-los numa cena temporária; também não pendura a entidade do DXF em cada item (o
    `set_item_data` do ezdxf segurava o DXF inteiro vivo enquanto o desenho estivesse na tela). Com cena, o de antes."""
    from ezdxf.addons.drawing.pyqt import PyQtBackend, _PyQtBackend
    _pincel_sem_atualizar()

    class Gravador(PyQtBackend):
        def __init__(self, cena=None):
            _PyQtBackend.__init__(self, cena)
            self.itens = [] if cena is None else None

        def _add_item(self, item, entity_handle):
            if self.itens is None:
                super()._add_item(item, entity_handle)
            else:
                self.itens.append(item)

        def set_background(self, color):
            if self.itens is None:
                super().set_background(color)

        def clear(self):
            if self.itens is None:
                super().clear()
            else:
                self.itens.clear()

        def finalize(self):
            if self.itens is None:
                super().finalize()

        def draw_image(self, image_data, properties):
            if threading.current_thread() is not threading.main_thread():
                raise SoNaTela("imagem (QPixmap) só na linha da tela")
            super().draw_image(image_data, properties)
    return Gravador


class SoNaTela(RuntimeError):
    """O desenho tem o que só a linha da tela pode fazer (EM.9: a linha de fundo deixa esse documento para a aba)."""


ITENS_POR_CEDER = 8           # IU.F89: de quantos em quantos itens a linha de fundo olha se a tela está ocupada
ITENS_POR_CEDER_COPIA = 16    # GD.16: idem, na cópia pronta (copiar um item é mais curto que desenhá-lo)


def _ceder_se_fundo() -> None:
    from estructo.prioridade import ceder, esperar_a_conta_pedida
    esperar_a_conta_pedida()
    ceder()                     # na linha da tela (ou sem `baixa_prioridade`) não faz nada


def _fundo(traco: QColor | None = PRETO, regra=None, escala: float = 1.0):
    """O backend do Qt. `traco` None: as cores do DXF (ACI das camadas), como no CAD (pedido de 16/11/2026).
    `regra` (`saida_folha.regra_da_impressao`): a cor e a pena de cada traço como saem no PDF, a pena em mm de papel
    (× `escala`, porque o grupo fica em mm do modelo e a vista o reduz a 1/N): a tela do editor de folhas igual ao PDF
    (Eng. Rodrigo, 13/12/2026)."""
    from estructo.desenho import saida_folha as sf

    class Fundo(_gravador()):
        camada_ferro = "FERRO"
        gravando: list | None = None             # EM.6: os itens do primeiro desenho de um bloco

        _preenchendo = False

        def enter_entity(self, entity, properties):
            super().enter_entity(entity, properties)
            if regra is not None:
                regra.enter_entity(entity, properties)
                self._propriedades = properties

        _itens_sem_ceder = 0

        def _add_item(self, item, entity_handle):
            # IU.F89 (14/12/2026, Eng. Rodrigo: «abrir os parâmetros de visualização trava a tela por alguns segundos»):
            # na linha de fundo (EM.9), cede a vez à tela também dentro dos blocos (INSERT). O filtro `_cede` só passa
            # pelas entidades do espaço do modelo, e a planta de fôrmas é quase toda bloco: um só bloco segurava o
            # interpretador por segundos enquanto a tela esperava (OBRA-7: OK dos parâmetros 0,8 → 6 s)
            self._itens_sem_ceder += 1
            if self._itens_sem_ceder >= ITENS_POR_CEDER:
                self._itens_sem_ceder = 0
                _ceder_se_fundo()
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


def dxf_pronto(doc, criterios=None, edificio=None) -> bool:
    """GD.13: o DXF da vista já está guardado (`dxf_da_vista` não vai contar nada)."""
    try:
        return chave_do_documento(doc, criterios, edificio) in _CACHE
    except Exception:  # noqa: BLE001
        return False


def dxf_da_vista(doc, criterios=None, edificio=None):
    from estructo.desenho import saida_folha as sf
    chave = chave_do_documento(doc, criterios, edificio)
    if chave not in _CACHE:
        if len(_CACHE) > 200:
            _CACHE.clear()
        _CACHE[chave] = sf.dxf_da_vista(doc, criterios, edificio=edificio, dpi=DPI_TELA_PERSPECTIVA)
    return _CACHE[chave]


def _clone(item):
    """EM.9: uma cópia do item do molde (mesma geometria, caneta, pincel e transformação), para a cena de uma aba;
    None se o tipo não se copia (o desenho segue o caminho antigo)."""
    from ezdxf.addons.drawing.pyqt import _Point
    from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsPixmapItem, QGraphicsPolygonItem
    tipo = type(item)
    if isinstance(item, QGraphicsLineItem):
        novo = tipo(item.line())
    elif isinstance(item, QGraphicsPathItem):
        novo = tipo(item.path())
        novo.setBrush(item.brush())
    elif isinstance(item, QGraphicsPolygonItem):
        novo = tipo(item.polygon())
        novo.setBrush(item.brush())
    elif tipo is _Point:
        novo = _Point(item.location.x(), item.location.y(), item.brush())
        novo.radius = item.radius
    elif tipo is QGraphicsPixmapItem:
        novo = QGraphicsPixmapItem(item.pixmap())
        novo.setTransformationMode(item.transformationMode())
        novo.setTransform(item.transform())
        return novo
    else:
        return None
    novo.setPen(item.pen())
    if not item.transform().isIdentity():
        novo.setTransform(item.transform())
    return novo


def _chave_da_caneta(c) -> tuple:
    return c.color().rgba(), c.widthF(), c.style()


def _chave_do_pincel(b) -> tuple:
    return b.color().rgba(), b.style()


class _Iguais:
    """GD.27 (24/12/2026): uma caneta (ou pincel) só para todos os traços iguais do desenho: na OBRA-7, 333 mil traços
    com 29 canetas e 11 pincéis diferentes. A chave só separa; quem decide é o `==` do Qt."""

    def __init__(self, chave) -> None:
        self._chave, self._achados = chave, {}

    def __call__(self, obj):
        lista = self._achados.setdefault(self._chave(obj), [])
        for igual in lista:
            if igual == obj:
                return igual
        lista.append(obj)
        return obj


class Molde:
    """EM.9 (13/12/2026, Eng. Rodrigo: «abrir uma planta no editor leva alguns segundos»): o desenho de um documento
    já convertido do DXF para o Qt, guardado fora de cena. Cada aba recebe cópias (`grupo`), sem ler o DXF de novo nem
    passar pelo ezdxf: o mesmo desenho, item a item, na mesma ordem."""
    __slots__ = ("itens", "peso", "_receita", "_caixa", "_prontos", "vazio", "reserva")

    def __init__(self, itens: list) -> None:
        self.itens = itens
        self.vazio = not itens
        self._receita = self._caixa = None
        self._prontos: list = []        # GD.16: as cópias prontas, até `reserva` (GD.27: o carimbo e a tarja, duas)
        self.reserva = 1
        # memória estimada (bytes): por item, a receita e a cópia pronta (`aprontar`; a geometria é dividida); por ponto,
        # os caminhos (os textos viram contornos de letras). GD.27, medido na OBRA-7: 333 mil itens e 6,3 mi de pontos,
        # 0,57 GB (a conta dá 0,55); antes de soltar os itens do molde e dividir canetas e pincéis eram 1,08 GB
        self.peso = 1200 * len(itens) + 28 * sum(i.path().elementCount() for i in itens if hasattr(i, "path"))

    def _montar_receita(self, itens) -> list:
        """GD.13 (14/12/2026): o que cada cópia precisa (modo, geometria, pincel, caneta, transformação), lido uma vez
        do molde; o resto (o ponto e a imagem) pelo `_clone` de sempre. Os objetos do Qt guardados aqui dividem os
        dados com os do molde (cópia implícita), sem memória a mais.
        GD.17 (15/12/2026): modo "c" (caminho) ou "p" (polígono), do Qt (`_copias` com `nativos`); a linha vira o
        caminho de um segmento e o caminho ou polígono do ezdxf sem padrão de hachura vira o do Qt (o `paint` deles
        nesse caso é o do Qt, `_pincel_sem_atualizar`). Só a hachura com padrão segue com a classe do ezdxf."""
        from ezdxf.addons.drawing.pyqt import _CosmeticPath, _CosmeticPolygon
        from PySide6.QtGui import QBrush, QPainterPath
        from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsPolygonItem
        sem_padrao = (Qt.BrushStyle.NoBrush, Qt.BrushStyle.SolidPattern)
        sem_pincel, caneta, pincel = QBrush(), _Iguais(_chave_da_caneta), _Iguais(_chave_do_pincel)
        receita = []
        for k, item in enumerate(itens):
            if k % ITENS_POR_CEDER_COPIA == 0:
                _ceder_se_fundo()
            tipo = type(item)
            tr = None if item.transform().isIdentity() else item.transform()
            if isinstance(item, QGraphicsLineItem):
                linha = item.line()
                caminho = QPainterPath(linha.p1())
                caminho.lineTo(linha.p2())
                receita.append(("c", caminho, sem_pincel, caneta(item.pen()), tr, None))
            elif tipo is QGraphicsPathItem or (tipo is _CosmeticPath and item.brush().style() in sem_padrao):
                receita.append(("c", item.path(), pincel(item.brush()), caneta(item.pen()), tr, None))
            elif tipo is QGraphicsPolygonItem or (tipo is _CosmeticPolygon and item.brush().style() in sem_padrao):
                receita.append(("p", item.polygon(), pincel(item.brush()), caneta(item.pen()), tr, None))
            elif isinstance(item, (QGraphicsPathItem, QGraphicsPolygonItem)):
                geo = item.path() if isinstance(item, QGraphicsPathItem) else item.polygon()
                receita.append((tipo, geo, pincel(item.brush()), caneta(item.pen()), tr, None))
            else:
                receita.append((None, None, None, None, None, item))
        return receita

    def preparar(self) -> None:
        """GD.14 (14/12/2026): a receita e a caixa do grupo contadas antes (o preparo das folhas, na linha de fundo,
        chama ao guardar o molde); a aba só copia. A caixa é a união das caixas de cada item levadas pela transformação
        dele, a mesma conta do `childrenBoundingRect` do grupo com as cópias (mesmas posições e transformações)."""
        itens = self.itens                  # lidos antes da receita: outra linha pode soltá-los aqui no meio
        if self._receita is None:
            receita = self._montar_receita(itens)
            caixa = QRectF()
            for k, item in enumerate(itens):
                if k % ITENS_POR_CEDER_COPIA == 0:
                    _ceder_se_fundo()
                caixa |= item.mapRectToParent(item.boundingRect())
            self._caixa = caixa
            self._receita = receita         # por último: com ela, a caixa já vale
            self.itens = ()                 # GD.27: a receita basta para as cópias

    def aprontar(self, ceder=None) -> bool:
        """GD.16 (14/12/2026): uma cópia feita antes de a aba pedir (na linha de fundo), já com a caixa de cada item
        contada. O Qt conta a caixa de um traço com espessura contornando o caminho inteiro com a caneta
        (`QPainterPathStroker`) na 1ª vez que alguém pede, e guarda no item: cada cópia nova contava de novo na 1ª
        pintura da aba (planta de fôrmas da OBRA-3, 10–14 mil itens: 120–170 ms). A cópia pronta é a mesma de `grupo`
        (mesmos itens, ordem, canetas, pincéis); a aba só a leva. `ceder` (a linha de fundo) entre um bloco e outro.
        True se fez uma cópia agora."""
        if self.vazio or len(self._prontos) >= self.reserva:
            return False
        grupo = self._copias(ceder, nativos=True)
        for k, filho in enumerate(grupo.childItems()):
            filho.boundingRect()
            if ceder is not None and k % ITENS_POR_CEDER_COPIA == 0:
                ceder()
        with _TRAVA_MOLDES:
            if len(self._prontos) >= self.reserva:
                return False
            self._prontos.append(grupo)
        return True

    def tem_pronto(self) -> bool:
        return bool(self._prontos)

    def grupo(self) -> QGraphicsItemGroup | None:
        """As cópias nascem filhas do grupo (`tipo(geometria, grupo)`), na mesma ordem; a caixa do grupo é a união das
        caixas delas, a mesma que o `addToGroup` de cada uma daria (GD.13: 2/3 do tempo de antes). GD.16: a cópia
        pronta (`aprontar`), se houver; a linha de fundo é avisada para fazer outra (`_AO_LEVAR_PRONTO`) para a próxima
        aba."""
        if self.vazio:
            return None
        with _TRAVA_MOLDES:
            pronto = self._prontos.pop() if self._prontos else None
        aviso = _AO_LEVAR_PRONTO
        if aviso is not None:           # sem cópia pronta (molde feito pela aba, ou a de antes já levada): também
            aviso(self)
        return pronto if pronto is not None else self._copias()

    def _copias(self, ceder=None, nativos: bool = False) -> QGraphicsItemGroup:
        """As cópias, filhas do grupo, na ordem do molde. `nativos` (GD.17, a cópia pronta da linha de fundo): os
        caminhos e polígonos criados pelo próprio Qt (`_rascunho`), que pintam mais depressa mas custam ~2,5 vezes
        mais para criar; na linha da tela (sem cópia pronta) pelas classes do Python, como antes. O desenho é o mesmo."""
        from PySide6.QtWidgets import QGraphicsPolygonItem
        self.preparar()
        grupo = _Grupo()
        cena = _rascunho() if nativos else None
        for k, (tipo, geo, pincel, caneta, tr, outro) in enumerate(self._receita):
            if ceder is not None and k % ITENS_POR_CEDER_COPIA == 0:
                ceder()
            if tipo is None:
                _clone(outro).setParentItem(grupo)
                continue
            if cena is not None and (tipo == "c" or tipo == "p"):
                novo = cena.addPath(geo, caneta, pincel) if tipo == "c" else cena.addPolygon(geo, caneta, pincel)
                if tr is not None:
                    novo.setTransform(tr)
                novo.setParentItem(grupo)            # sai da cena de rascunho
                continue
            classe = QGraphicsPathItem if tipo == "c" else QGraphicsPolygonItem if tipo == "p" else tipo
            novo = classe(geo, grupo)
            novo.setBrush(pincel)
            novo.setPen(caneta)
            if tr is not None:
                novo.setTransform(tr)
        grupo.fechar(self._caixa)
        return grupo


def _rascunho() -> QGraphicsScene:
    """GD.17 (15/12/2026): a cena (sem índice) em que o próprio Qt cria os itens da cópia pronta (`addPath`/
    `addPolygon`), não as classes do Python. O item criado pelo Python é um embrulho do PySide: em cada pintura o Qt
    pergunta ao Python, item a item, se ele mudou `boundingRect`, `paint`, `shape`... (planta de fôrmas da OBRA-3,
    13 mil itens: ~10 % da pintura). Mesma classe do Qt, mesma caneta e pincel: o mesmo desenho. Uma cena nova a cada
    cópia: na linha de fundo não há laço de eventos para o Qt arrumar a cena, e uma só ficaria mais lenta a cada item."""
    cena = QGraphicsScene()
    cena.setItemIndexMethod(QGraphicsScene.ItemIndexMethod.NoIndex)
    return cena


class _Grupo(QGraphicsItemGroup):
    """O grupo com as cópias já filhas: a caixa (a união das caixas dos filhos no grupo) contada uma vez no fim."""

    def __init__(self) -> None:
        super().__init__()
        self._caixa = QRectF()

    def fechar(self, caixa: QRectF | None = None) -> None:
        self.prepareGeometryChange()
        self._caixa = QRectF(caixa) if caixa is not None else self.childrenBoundingRect()

    def boundingRect(self) -> QRectF:  # noqa: N802 (nome do Qt)
        return self._caixa


def _cede(_entidade) -> bool:
    """Filtro do ezdxf que não tira nada: na linha de fundo (EM.9), cede a vez à tela entre uma entidade e outra."""
    from estructo.prioridade import ceder
    ceder()
    return True


def _molde(dxf, fundo, config, frontend=None) -> Molde | None:
    """O desenho do DXF gravado pelo `fundo` (um `_gravador` sem cena) no molde; None se algum item não se copia
    (quem chama desenha como antes)."""
    from ezdxf.addons.drawing import Frontend, RenderContext

    from estructo.prioridade import de_baixa_prioridade
    filtro = _cede if de_baixa_prioridade() else None
    (frontend or Frontend)(RenderContext(dxf), fundo, config=config).draw_layout(dxf.modelspace(), finalize=True,
                                                                                 filter_func=filtro)
    itens = fundo.itens
    if any(_clone(i) is None for i in {type(i): i for i in itens}.values()):
        return None
    return Molde(itens)


def _regra(dxf, criterios, traco, estilo):
    """13/12/2026: com `estilo` (N da escala 1:N da vista, cinzas das plantas e cortes), a regra de cor e pena do PDF
    e a Romans dos textos; sem ele, None (o desenho de antes)."""
    if estilo is None or traco is None:
        return None
    from estructo.desenho import saida_folha as sf
    from estructo.desenho.fonte_romans import registrar_no_ezdxf
    registrar_no_ezdxf()    # os textos na Romans, como no PDF (Eng. Rodrigo, 13/12/2026: «sim, mesma fonte»)
    return sf.regra_da_impressao(dxf, criterios, estilo[1])


def _padroes_no_papel(dxf, escala) -> list:
    """Os padrões das linhas como no PDF da folha (`saida_folha.desenhar_no_canvas`), no desenho em mm do modelo da
    vista 1:N: lá o bloco entra em 1/N com $LTSCALE 1 e os padrões de papel do escritório (ESTILO_TQS, CHAMADA_,
    tracejada) voltam o ltscale a 1; aqui o mesmo traço no papel pede $LTSCALE = N e esses ltscale em 1. Sem isto a
    tela usava o $LTSCALE 500 da planta: o eixo traço-ponto saía com traços 10× maiores, como linha cheia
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


def _voltar(trocados) -> None:
    for e, chave, valor in trocados:
        if chave == "$LTSCALE":
            e.header["$LTSCALE"] = valor
        else:
            e.dxf.ltscale = valor


def _molde_do_dxf(dxf, criterios=None, traco: QColor | None = PRETO, estilo=None) -> Molde | None:
    """O DXF da vista no molde, com o fundo das folhas (`_fundo`: traço, ferros e hachura do pilar). `estilo`
    (escala, cinzas): cores, penas, padrões de linha e fonte como no PDF (13/12/2026)."""
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration

    from estructo.modelo.pranchas import CriteriosPranchas
    regra = _regra(dxf, criterios, traco, estilo)
    fundo = _fundo(traco, regra, float(estilo[0]) if regra is not None else 1.0)()
    fundo.camada_ferro = (criterios or CriteriosPranchas()).camada_ferro
    fundo.cor_pilar = (criterios or CriteriosPranchas()).cor_hachura_pilar_pdf
    config = Configuration(color_policy=ColorPolicy.COLOR) if traco is not None else \
        Configuration(color_policy=ColorPolicy.COLOR, background_policy=BackgroundPolicy.BLACK)
    trocados = _padroes_no_papel(dxf, estilo[0]) if regra is not None else []
    try:
        return _molde(dxf, fundo, config, _frontend_de_blocos())
    finally:
        _voltar(trocados)


_AO_LEVAR_PRONTO = None      # GD.16: chamado com o molde cuja cópia pronta uma aba levou (`preparo_folhas`)
_MOLDES: dict = {}            # EM.9: chave do documento → Molde (os usados há mais tempo saem acima do orçamento)
ORCAMENTO_BYTES = 900 * 2**20  # memória dos moldes (`Molde.peso`); as 90 folhas da OBRA-7 (14 pavimentos) cabem. GD.27:
                               # era 600, com a memória de verdade no dobro da conta; hoje ela é a da conta
FRACAO_PREPARO = 0.8          # a linha de fundo para de preparar nesta fração (o resto fica para as abas)
_peso_guardado = 0
_TRAVA_MOLDES = threading.Lock()   # a tela e a linha de fundo (`preparo_folhas`) mexem nos moldes


def _guardar(chave, molde) -> None:
    global _peso_guardado
    saidos = []
    with _TRAVA_MOLDES:
        velho = _MOLDES.pop(chave, None)
        if velho is not None:
            _peso_guardado -= velho.peso
            saidos.append(velho)
        _MOLDES[chave] = molde
        _peso_guardado += molde.peso
        while _peso_guardado > ORCAMENTO_BYTES and len(_MOLDES) > 1:
            saiu = _MOLDES.pop(next(iter(_MOLDES)))
            _peso_guardado -= saiu.peso
            saidos.append(saiu)
    del saidos                          # os itens saem fora da trava


def guardado(molde) -> bool:
    """GD.16: o molde ainda está na memória (não saiu pelo orçamento nem por `esquecer_moldes`)."""
    with _TRAVA_MOLDES:
        return any(m is molde for m in _MOLDES.values()) or \
            any(g[1] is molde for g in list(_MOLDES_FIXOS.values()))


def cabe_mais() -> bool:
    """A linha de fundo ainda pode preparar (sem tirar da memória o que as abas usaram)."""
    return _peso_guardado < FRACAO_PREPARO * ORCAMENTO_BYTES


def _molde_guardado(chave) -> Molde | None:
    with _TRAVA_MOLDES:
        molde = _MOLDES.pop(chave, None)
        if molde is not None:
            _MOLDES[chave] = molde              # o mais usado por último fica no fim (sai por último)
        return molde


def esquecer_moldes() -> None:
    global _peso_guardado
    with _TRAVA_MOLDES:
        velhos = list(_MOLDES.values())
        _MOLDES.clear()
        _MOLDES_FIXOS.clear()
        _peso_guardado = 0
    del velhos


def chave_do_molde(doc, criterios=None, edificio=None, traco: QColor | None = PRETO, estilo=None) -> tuple:
    return (chave_do_documento(doc, criterios, edificio), None if traco is None else traco.name(), estilo)


def molde_do_documento(doc, criterios=None, traco: QColor | None = PRETO, edificio=None,
                       estilo=None) -> Molde | None:
    """O molde do documento, guardado pela chave dele (com o edifício: o da folha). None sem desenho."""
    chave = None
    if edificio is not None:
        try:
            chave = chave_do_molde(doc, criterios, edificio, traco, estilo)
        except Exception:  # noqa: BLE001 (sem chave, desenha de novo)
            chave = None
        molde = _molde_guardado(chave) if chave is not None else None
        if molde is not None:
            return molde
    dxf = dxf_da_vista(doc, criterios) if edificio is None else dxf_da_vista(doc, criterios, edificio)
    molde = _molde_do_dxf(dxf, criterios, traco, estilo)
    if molde is not None and chave is not None:
        _guardar(chave, molde)
    return molde


def preparar_molde(doc, criterios, edificio, traco: QColor | None = PRETO, estilo=None) -> bool:
    """EM.9, linha de fundo (`preparo_folhas`): o molde do documento da folha feito antes de a aba pedir, pela mesma
    conta da aba (`sf.dxf_da_vista` com a resolução da tela e `_molde_do_dxf`). Guarda só se a chave do documento não
    mudou durante a conta. True se guardou um molde novo."""
    from estructo.desenho import saida_folha as sf
    chave = chave_do_molde(doc, criterios, edificio, traco, estilo)
    if _molde_guardado(chave) is not None:
        return False
    dxf = sf.dxf_da_vista(doc, criterios, edificio=edificio, dpi=DPI_TELA_PERSPECTIVA)
    molde = _molde_do_dxf(dxf, criterios, traco, estilo)
    if molde is None or chave_do_molde(doc, criterios, edificio, traco, estilo) != chave:
        return False
    molde.preparar()                    # GD.14: a receita e a caixa aqui, fora da linha da tela
    molde.aprontar(_ceder_se_fundo)     # GD.16: e a 1ª cópia, com as caixas dos itens contadas
    _guardar(chave, molde)
    return True


def grupo_do_documento(doc, criterios=None, traco: QColor | None = PRETO,
                       edificio=None, escala: float | None = None,
                       cinzas: bool = False) -> QGraphicsItemGroup | None:
    """Os itens do desenho do documento (mm do modelo) num grupo fora de cena; None se não há o que desenhar.
    `traco` None: as cores das camadas sobre fundo preto (a cor 7 sai branca), só para a tela dos editores.
    `escala` (1:N da vista na folha): cores, penas, padrões de linha e fonte como no PDF
    (`saida_folha.regra_da_impressao`, com `cinzas` das plantas e cortes), a pena em mm de papel (13/12/2026).
    EM.9: cópias do molde guardado (`molde_do_documento`); a primeira vez desenha o DXF pelo ezdxf."""
    estilo = (float(escala), bool(cinzas)) if escala is not None else None
    molde = molde_do_documento(doc, criterios, traco, edificio, estilo)
    if molde is not None:
        return molde.grupo()
    return _grupo_pelo_ezdxf(doc, criterios, traco, edificio, estilo)


def _grupo_pelo_ezdxf(doc, criterios=None, traco: QColor | None = PRETO,
                      edificio=None, estilo=None) -> QGraphicsItemGroup | None:
    """O caminho de antes do EM.9 (cena temporária do Qt): só para desenho com item que o molde não copia."""
    from ezdxf.addons.drawing import RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration

    from estructo.modelo.pranchas import CriteriosPranchas
    dxf = dxf_da_vista(doc, criterios) if edificio is None else dxf_da_vista(doc, criterios, edificio)
    temporaria = QGraphicsScene()
    regra = _regra(dxf, criterios, traco, estilo)
    fundo = _fundo(traco, regra, float(estilo[0]) if regra is not None else 1.0)(temporaria)
    fundo.camada_ferro = (criterios or CriteriosPranchas()).camada_ferro
    fundo.cor_pilar = (criterios or CriteriosPranchas()).cor_hachura_pilar_pdf
    config = Configuration(color_policy=ColorPolicy.COLOR) if traco is not None else \
        Configuration(color_policy=ColorPolicy.COLOR, background_policy=BackgroundPolicy.BLACK)
    trocados = _padroes_no_papel(dxf, estilo[0]) if regra is not None else []
    try:
        _frontend_de_blocos()(RenderContext(dxf), fundo, config=config).draw_layout(dxf.modelspace(), finalize=True)
    finally:
        _voltar(trocados)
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


def grupo_do_dxf(dxf) -> QGraphicsItemGroup | None:
    """O DXF (mm de papel) num grupo da cena, nas cores dele sobre o papel branco (07/12/2026: o carimbo do template
    do escritório)."""
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
    from ezdxf.addons.drawing.pyqt import PyQtBackend
    _pincel_sem_atualizar()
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


_MOLDES_FIXOS: dict = {}      # EM.9: o carimbo do template e a tarja, iguais em todas as folhas


def _grupo_fixo(nome: str, chave, fazer_dxf, config, so_molde: bool = False) -> QGraphicsItemGroup | None:
    """Cópias do molde de um desenho que não muda de folha para folha (refeito quando a `chave` muda). `so_molde`: a
    linha de fundo só prepara o molde (devolve None)."""
    guardado = _MOLDES_FIXOS.get(nome)
    if guardado is None or guardado[0] != chave:
        dxf = fazer_dxf()
        if dxf is None:
            return None
        guardado = (chave, _molde(dxf, _gravador()(), config), dxf)
        if guardado[1] is not None:
            guardado[1].reserva = 2     # GD.27: vão em toda folha; duas folhas abertas em seguida sem copiar na hora
        _MOLDES_FIXOS[nome] = guardado
    if so_molde:
        from estructo.prioridade import de_baixa_prioridade
        # GD.16: a 1ª cópia também (o carimbo e a tarja vão em toda folha), só na linha de fundo (a aba pede o molde a
        # cada redesenho: na linha da tela a cópia pronta sairia no tempo do comando)
        if guardado[1] is not None and de_baixa_prioridade():
            while guardado[1].aprontar(_ceder_se_fundo):
                pass
        return None
    _, molde, dxf = guardado
    if molde is None:                   # item que o molde não copia: o desenho do ezdxf, como antes
        return grupo_do_dxf(dxf)
    return molde.grupo()


def grupo_do_carimbo(so_molde: bool = False) -> QGraphicsItemGroup | None:
    """O carimbo do template do escritório (`template_escritorio.carimbo`) num grupo, como o `grupo_do_dxf` dele.
    EM.9 (13/12/2026): montar o carimbo (recorte, degradê do logotipo, textos no quadro, QR) levava ~0,3 s e o
    desenho dele ~0,08 s em toda folha aberta; agora uma vez, até o template ou o link da localização mudar."""
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration

    from estructo.desenho import template_escritorio as te
    te.desenho()
    chave = (te._CACHE.get("chave"), te.link_da_localizacao())
    return _grupo_fixo("carimbo", chave, te.carimbo,
                       Configuration(color_policy=ColorPolicy.COLOR, background_policy=BackgroundPolicy.WHITE), so_molde)


def grupo_da_tarja(so_molde: bool = False) -> QGraphicsItemGroup | None:
    """A tarja «projeto não liberado» (25/11/2026) nas cores do desenho, em mm do desenho (canto na origem).
    EM.9: o desenho guardado (molde), refeito só quando o arquivo da tarja muda."""
    from ezdxf.addons.drawing.config import ColorPolicy, Configuration

    from estructo.desenho import tarja_liberacao as tl
    tl.desenho()
    return _grupo_fixo("tarja", tl._CACHE.get("chave"), tl.desenho, Configuration(color_policy=ColorPolicy.COLOR),
                       so_molde)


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
