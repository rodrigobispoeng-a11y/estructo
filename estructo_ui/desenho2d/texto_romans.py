"""Texto da tela na fonte Romans de traço único (pedido do Eng. Rodrigo de 16/11/2026: os textos dos desenhos em
Romans, como nos exemplos do escritório). É um QGraphicsSimpleTextItem: quem monta o desenho continua usando
`setFont`, `setBrush`, `text()` e `boundingRect()`; com a família «Romans» o item se desenha com os traços de
`estructo.desenho.fonte_romans`, e com outra família, como o Qt desenharia."""
from __future__ import annotations

import os

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QPainter, QPaintEngine, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsItem, QGraphicsPathItem, QGraphicsSimpleTextItem

from estructo.desenho.fonte_romans import NOME_NA_TELA, largura_do_texto, tracos_do_texto


# IU.F120 (15/12/2026, cortar o travamento depois dos comandos): os traços e as medidas de cada texto ficam guardados
# também fora do item, pelo texto, pela fonte (`QFont.key`) e pelo centrar. Item novo com o mesmo texto (a planta
# refeita depois de um comando, a miniatura do Início fora da tela) não refaz os traços: a 1ª pintura da miniatura do
# LAZER da OBRA-7 fazia os ~800 textos de novo (~80 ms de um passo só). Mesmos pontos, na mesma ordem.
_TRACOS: dict = {}
_MEDIDAS: dict = {}
_LIMITE_GUARDA = 20000
# IU.F133: com a caneta de 1 px, os traços de um texto pintados num caminho só (ESTRUCTO_TRACOS_NUM_CAMINHO=0: um a um)
TRACOS_NUM_CAMINHO = os.environ.get("ESTRUCTO_TRACOS_NUM_CAMINHO", "1") != "0"


# IU.F134 (19/12/2026, zoom com a planta toda à vista): na pintura da tela de uma vista 2D (`CanvasDesenho2D.paintEvent`
# arma quando a vista suaviza e pinta pelo motor raster), o texto já pintado uma vez por esse caminho vai direto à
# caneta e ao caminho guardados no item (`_rapida`). Na planta toda do LAZER da OBRA-7 são ~790 textos e as
# conferências por texto (o tuple da pintura, a dica de suavização, o tipo do motor) custavam ~4 ms de ~28. A mesma
# caneta, o mesmo caminho, a mesma chamada: os mesmos pixels. O PySide entrega um objeto novo do pintor a cada item:
# a conferência fica na vista, uma vez por pintura.
# ESTRUCTO_TEXTO_RAPIDO=0 desliga (cada texto passa pelas conferências, como antes; A/B e testes)
TEXTO_RAPIDO = os.environ.get("ESTRUCTO_TEXTO_RAPIDO", "1") != "0"
# [pintura rápida armada, textos passam ao C++ (IU.F138)]
_TELA: list = [False, False]

# IU.F138 (19/12/2026, zoom com a planta toda à vista, meta 16,7 ms): mesmo com a pintura rápida do IU.F134, cada texto
# da planta custava duas idas ao Python por pintura (a caixa e o `paint`, com os invólucros do pintor e da opção): ~5 ms
# dos ~28 da planta toda do LAZER da OBRA-7 (790 textos). Depois da 1ª pintura da tela da planta, o texto passa a ser
# pintado por um item filho do C++ (`TracosDoTexto`, um QGraphicsPathItem com a mesma caneta e o mesmo caminho da
# pintura rápida) e o texto fica com `ItemHasNoContents` (o Qt não o pinta nem pede a caixa dele na pintura; o clique,
# a caixa de seleção e o índice da cena seguem no texto). O filho fica atrás do pai (`ItemStacksBehindParent`) e depois
# dos outros filhos de trás: é pintado no lugar exato em que o texto se pintava, antes dos filhos da frente (seção,
# nível). A mesma caneta, o mesmo caminho, a mesma chamada: os mesmos pixels (`tools/bench/igual_pintura.py`). Quem
# muda o que a pintura lê (texto, fonte, pincel, espessura, centrar) refaz o filho na hora ou devolve a pintura ao texto.
# Quem percorre os filhos de um texto pula o filho (`eh_tracos_do_texto`, `filhos_desenhados`): ele não é parte do desenho.
# ESTRUCTO_TEXTO_CPP=0 desliga (o texto se pinta pelo Python, como no IU.F134).
TEXTO_CPP = os.environ.get("ESTRUCTO_TEXTO_CPP", "1") != "0"
PAPEL_TRACOS = "tracos_do_texto"
_SEM_CONTEUDO = QGraphicsItem.GraphicsItemFlag.ItemHasNoContents
_ATRAS_DO_PAI = QGraphicsItem.GraphicsItemFlag.ItemStacksBehindParent
_Z_TRACOS = 1e300                         # depois dos outros filhos de trás do texto, se houver
_PRONTOS: dict = {}                       # id → texto pintado pela pintura rápida na tela da planta, ainda pelo Python
LIMITE_POR_QUADRO = 400                   # textos passados ao C++ por zoom (o 1º zoom não paga a planta toda)


def armar_pintura_da_tela(armar: bool) -> None:
    """A vista começa (True: suaviza e pinta pelo motor raster) ou termina (False) uma pintura da tela."""
    _TELA[0] = armar and TEXTO_RAPIDO


def armar_textos_ao_cpp(armar: bool) -> None:
    """IU.F138: na pintura da tela da planta (True), os textos pintados pela pintura rápida ficam em `_PRONTOS` para
    `passar_prontos_ao_cpp`; False no fim da pintura."""
    _TELA[1] = armar and TEXTO_CPP


def ha_prontos() -> bool:
    return bool(_PRONTOS)


def passar_prontos_ao_cpp(cena=None, limite: int | None = None) -> None:
    """IU.F138: os textos que as pinturas da tela da planta pintaram pela pintura rápida passam a ser pintados pelo
    filho do C++ (os de `cena`, quando dada; os de outra cena ficam para o zoom dela), até `limite` (padrão
    `LIMITE_POR_QUADRO`). Fora da pintura (mudar a cena durante ela mexeria nas listas que o Qt percorre)."""
    import shiboken6
    limite = LIMITE_POR_QUADRO if limite is None else limite
    feitos, resto = 0, {}
    for chave, texto in _PRONTOS.items():
        if not shiboken6.isValid(texto):
            continue
        dono = texto.scene()
        if dono is None or texto._rapida is None or texto._item_dos_tracos is not None and texto._em_cpp():
            continue
        if (cena is not None and dono is not cena) or feitos >= limite:
            resto[chave] = texto
            continue
        texto._por_tracos(texto._rapida)
        feitos += 1
    _PRONTOS.clear()
    _PRONTOS.update(resto)


def eh_tracos_do_texto(item) -> bool:
    """O filho que pinta o texto (IU.F138): não é parte do desenho (DXF, cópia do Mover, caixa, seleção)."""
    return isinstance(item, TracosDoTexto)


def filhos_desenhados(item) -> list:
    """Os filhos do item sem o que pinta o texto (IU.F138)."""
    return [f for f in item.childItems() if not isinstance(f, TracosDoTexto)]


class TracosDoTexto(QGraphicsPathItem):
    """IU.F138: pinta o texto pai (caneta e caminho da pintura rápida). Sem forma: o clique e a caixa de seleção pegam o
    texto, como antes. `shape` só é pedida nas consultas, nunca na pintura."""

    def shape(self) -> QPainterPath:  # noqa: D102 (nome do Qt)
        return QPainterPath()


def _guardar(guarda: dict, chave, valor):
    if len(guarda) >= _LIMITE_GUARDA:
        guarda.clear()
    guarda[chave] = valor
    return valor


class TextoCad(QGraphicsSimpleTextItem):

    def _romans(self) -> bool:
        return self.font().family() == NOME_NA_TELA

    def _medidas(self) -> tuple[float, float, float]:
        """(altura das maiúsculas, linha de base, altura da linha) em unidades do item, da fonte do item."""
        fonte = self.font()
        chave = fonte.key()
        medidas = _MEDIDAS.get(chave)
        if medidas is None:
            fm = QFontMetricsF(fonte)
            medidas = _guardar(_MEDIDAS, chave, (fm.capHeight(), fm.ascent(), fm.height()))
        return medidas

    def linha_de_base(self) -> float:
        """y da linha de base da última linha, em unidades do item (Romans: onde os traços se apoiam; outras fontes:
        a altura da caixa, como antes)."""
        if not self._romans():
            return super().boundingRect().height()
        _cap, base, alt = self._medidas()
        return base + (len(self.text().split("\n") or [""]) - 1) * alt

    def caixa_das_letras(self) -> QRectF:
        """IU.F88 (14/12/2026): a caixa justa das letras (Romans: da altura das maiúsculas até a linha de base de cada
        linha), para a caixa tracejada do título enquadrar o que se vê; outras fontes: a caixa do item."""
        if not self._romans():
            return self.boundingRect()
        cap, base, _alt = self._medidas()
        largura = self.boundingRect().width()
        return QRectF(0.0, base - cap, largura, self.linha_de_base() - base + cap)

    _caixa_guardada: tuple | None = None
    # IU.F128 (16/12/2026, cortar os tempos do modelador): a caixa pronta, sem conferir o texto e a fonte a cada pedido;
    # `setText`/`setFont` (só chamados pelo Python) a esquecem. O Qt pede a caixa de cada texto várias vezes por pintura
    # (~1.200 pedidos na pintura da 2ª etapa do LAZER da OBRA-7, ~4.400 na tela inteira) e cada conferência lia o texto e
    # a fonte do item (~3 µs). A mesma caixa.
    _caixa_pronta: QRectF | None = None

    def boundingRect(self) -> QRectF:
        pronta = self._caixa_pronta
        if pronta is not None:
            return QRectF(pronta)
        caixa = self._caixa_conferida()
        self._caixa_pronta = QRectF(caixa)
        return caixa

    def _caixa_conferida(self) -> QRectF:
        # MS.4 (11/12/2026, modelador sem travar): o Qt pede a caixa várias vezes por item (índice da cena, pintura,
        # tirar da cena); a conta da largura pelos traços (~60 µs) fica guardada no item pelo texto e pela fonte
        texto, fonte = self.text(), self.font()
        guardada = self._caixa_guardada
        if guardada is not None and guardada[0] == texto and guardada[1] == fonte:
            return QRectF(guardada[2])
        if fonte.family() != NOME_NA_TELA:
            caixa = super().boundingRect()
        else:
            cap, _base, alt = self._medidas()
            linhas = texto.split("\n") or [""]
            caixa = QRectF(0.0, 0.0, max(largura_do_texto(l, cap) for l in linhas), alt * len(linhas))
        self._caixa_guardada = (texto, QFont(fonte), QRectF(caixa))
        return caixa

    def shape(self) -> QPainterPath:
        if not self._romans():
            return super().shape()
        p = QPainterPath()
        p.addRect(self.boundingRect())
        return p

    # IU.F91 (14/12/2026, cortar os tempos do modelador): o que a pintura lê fica guardado no item até o texto ou a
    # fonte mudarem (`setText`/`setFont`, só chamados pelo Python): a pintura depois de um comando passa por ~600
    # textos da OBRA-7 e cada um refazia a fonte, as medidas, a conferência dos traços e a caneta. Mesmos traços, mesma
    # caneta, na mesma ordem.
    _pintura: tuple | None = None
    _caneta_guardada: tuple | None = None

    def setText(self, texto) -> None:  # noqa: N802 (nome do Qt)
        self._pintura = None
        self._rapida = None
        self._caixa_pronta = None
        super().setText(texto)
        if self._item_dos_tracos is not None:
            self._refazer_tracos()

    def setFont(self, fonte) -> None:  # noqa: N802 (nome do Qt)
        self._pintura = None
        self._rapida = None
        self._caixa_pronta = None
        super().setFont(fonte)
        if self._item_dos_tracos is not None:
            self._refazer_tracos()

    def setBrush(self, pincel) -> None:  # noqa: N802 (nome do Qt)
        self._rapida = None
        self._caneta_pronta = None              # IU.F128: a cor da caneta dos traços é a do pincel
        super().setBrush(pincel)
        if self._item_dos_tracos is not None:
            self._refazer_tracos()

    # IU.F138: o filho do C++ que pinta o texto (None: o texto se pinta pelo Python)
    _item_dos_tracos: TracosDoTexto | None = None

    def _rapida_agora(self) -> tuple | None:
        """(caneta, caminho) da pintura rápida da tela (a do ramo do IU.F133 em `paint`), sem o pintor; None se o
        texto não se pinta assim (outra fonte, caneta larga, traço a traço)."""
        if self.espessura_papel is not None or not TRACOS_NUM_CAMINHO:
            return None
        p = self._da_pintura()
        if not p[1]:
            return None
        pronta = self._caneta_pronta
        if pronta is None or pronta[0] is not p or pronta[1] is not self.espessura_papel:
            pronta = self._caneta_pronta = (p, self.espessura_papel, self._caneta_dos_tracos(p[2]))
        caminho = self._caminho_pronto
        if caminho is None or caminho[0] is not p:
            c = QPainterPath()
            for poligono in p[3]:
                c.addPolygon(poligono)
            caminho = self._caminho_pronto = (p, c)
        return pronta[2], caminho[1]

    def _por_tracos(self, rapida: tuple) -> None:
        """IU.F138: o filho do C++ pinta o texto com (caneta, caminho)."""
        item = self._item_dos_tracos
        if item is None:
            # o filho nasce pronto, antes de entrar na cena (cada mudança depois avisaria a cena)
            item = TracosDoTexto(rapida[1])
            item.setPen(rapida[0])
            item.setFlag(_ATRAS_DO_PAI, True)
            item.setZValue(_Z_TRACOS)
            item.setData(1, PAPEL_TRACOS)
            item.setParentItem(self)
            self._item_dos_tracos = item
        else:
            if item.pen() != rapida[0]:
                item.setPen(rapida[0])
            if item.path() != rapida[1]:
                item.setPath(rapida[1])
            if not item.isVisible():
                item.setVisible(True)
        self._rapida = rapida
        if not self.flags() & _SEM_CONTEUDO:
            self.setFlag(_SEM_CONTEUDO, True)

    def _em_cpp(self) -> bool:
        return bool(self.flags() & _SEM_CONTEUDO) and self._item_dos_tracos.isVisible()

    def _refazer_tracos(self) -> None:
        """Mudou o que a pintura lê: o filho é refeito na hora; se o texto não se pinta mais pela pintura rápida, a
        pintura volta a ele (o filho fica escondido)."""
        rapida = self._rapida_agora()
        if rapida is not None:
            self._por_tracos(rapida)
            return
        self._rapida = None
        self._item_dos_tracos.setVisible(False)
        self.setFlag(_SEM_CONTEUDO, False)

    def _da_pintura(self) -> tuple:
        centrar = self._centrar_linhas
        p = self._pintura
        if p is None or p[0] != centrar:
            if not self._romans():
                p = (centrar, False)
            else:
                cap, base, alt = self._medidas()
                p = (centrar, True, cap, self._tracos(cap, base, alt))
            self._pintura = p
        return p

    # IU.F128: a caneta pronta para estes traços (o tuple da pintura) e esta espessura; o pincel novo (`setBrush`) a
    # esquece. A pintura não lê mais a cor do pincel a cada vez. A mesma caneta.
    _caneta_pronta: tuple | None = None
    # IU.F133: o caminho com todos os traços (para a caneta de 1 px), pelo tuple da pintura
    _caminho_pronto: tuple | None = None

    # IU.F134: (caneta, caminho) da pintura rápida; esquecida quando muda o que a pintura lê (texto, fonte, pincel,
    # espessura do papel, centrar as linhas)
    _rapida: tuple | None = None
    _espessura_papel: tuple[float, float] | None = None
    _centrar_linhas: bool = False

    @property
    def espessura_papel(self) -> tuple[float, float] | None:
        """Traço impresso (pedido de 21/11/2026 23h, plotagem): (espessura, altura das letras) em mm de papel; None =
        1 px."""
        return self._espessura_papel

    @espessura_papel.setter
    def espessura_papel(self, valor) -> None:
        self._rapida = None
        self._espessura_papel = valor
        if self._item_dos_tracos is not None:
            self._refazer_tracos()

    @property
    def centrar_linhas(self) -> bool:
        return self._centrar_linhas

    @centrar_linhas.setter
    def centrar_linhas(self, valor) -> None:
        self._rapida = None
        self._pintura = None
        self._centrar_linhas = valor
        if self._item_dos_tracos is not None:
            self._refazer_tracos()

    def paint(self, painter, option, widget=None) -> None:
        rapida = self._rapida
        if rapida is not None and _TELA[0]:
            painter.setPen(rapida[0])
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(rapida[1])
            if _TELA[1]:                        # IU.F138: pintado por outra vista; na planta, passa ao C++
                _PRONTOS[id(self)] = self
            return
        p = self._da_pintura()
        if not p[1]:
            super().paint(painter, option, widget)
            return
        pronta = self._caneta_pronta
        if pronta is None or pronta[0] is not p or pronta[1] is not self.espessura_papel:
            pronta = self._caneta_pronta = (p, self.espessura_papel, self._caneta_dos_tracos(p[2]))
        painter.setPen(pronta[2])
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if (self.espessura_papel is None and TRACOS_NUM_CAMINHO
                and painter.testRenderHint(QPainter.RenderHint.Antialiasing)
                and painter.paintEngine().type() == QPaintEngine.Type.Raster):
            # IU.F133: caneta de 1 px (cosmética, a de quase todos os textos da planta): os traços num caminho só,
            # uma chamada por texto em vez de uma por traço (o PySide escolhia a variante do `drawPolyline` a cada
            # traço). O traço cosmético suavizado pinta cada segmento à parte na tela (motor raster): os pixels são
            # os mesmos. Com caneta larga (o contorno do caminho junta os traços que se cruzam), sem suavização ou
            # na impressão e no PDF (vetor), fica traço a traço como antes
            caminho = self._caminho_pronto
            if caminho is None or caminho[0] is not p:
                c = QPainterPath()
                for poligono in p[3]:
                    c.addPolygon(poligono)
                caminho = self._caminho_pronto = (p, c)
            painter.drawPath(caminho[1])
            if _TELA[0]:                        # IU.F134: na próxima pintura da tela, direto
                self._rapida = (pronta[2], caminho[1])
                if _TELA[1]:                    # IU.F138: e, na planta, pelo filho do C++
                    _PRONTOS[id(self)] = self
            return
        for poligono in p[3]:
            painter.drawPolyline(poligono)

    def _caneta_dos_tracos(self, cap: float) -> QPen:
        chave = (self.brush().color().rgba(), self.espessura_papel, cap)
        guardada = self._caneta_guardada
        if guardada is not None and guardada[0] == chave:
            caneta = guardada[1]
        else:
            if self.espessura_papel is not None:          # a espessura segue a altura das letras, como no papel
                esp, alt_mm = self.espessura_papel
                caneta = QPen(self.brush().color(), cap * esp / alt_mm)
            else:
                caneta = QPen(self.brush().color(), 0)
                caneta.setCosmetic(True)
            caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
            caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            self._caneta_guardada = (chave, caneta)
        return caneta

    _tracos_guardados: tuple | None = None

    def _tracos(self, cap: float, base: float, alt: float) -> list:
        """Os traços do texto em polígonos do item. MS.4 (11/12/2026, modelador sem travar): guardados no item pelo
        texto, pela fonte e pelo centrar; a prévia do lançamento repinta a planta a cada movimento do mouse e os
        ~800 textos da OBRA-7 refaziam os traços (e cada ponto) toda vez. Os mesmos pontos, na mesma ordem."""
        centrar = getattr(self, "centrar_linhas", False)
        texto, fonte = self.text(), self.font()
        guardado = self._tracos_guardados
        if guardado is not None and guardado[0] == texto and guardado[1] == fonte and guardado[2] == centrar:
            return guardado[3]
        chave = (texto, fonte.key(), centrar, cap, base, alt)
        saida = _TRACOS.get(chave)
        if saida is None:
            saida = _guardar(_TRACOS, chave, self._tracos_do_texto(texto, centrar, cap, base, alt))
        self._tracos_guardados = (texto, QFont(fonte), centrar, saida)
        return saida

    @staticmethod
    def _tracos_do_texto(texto: str, centrar: bool, cap: float, base: float, alt: float) -> list:
        linhas = texto.split("\n")
        largura = max(largura_do_texto(l, cap) for l in linhas) if centrar else 0.0
        saida = []
        for i, linha in enumerate(linhas):
            y0 = base + i * alt
            polis, larg = tracos_do_texto(linha, cap)
            dx = (largura - larg) / 2 if largura else 0.0      # tag do ferro: linhas centradas (23/11/2026)
            for pl in polis:
                if len(pl) < 2:
                    continue
                saida.append(QPolygonF([QPointF(dx + x, y0 - y) for x, y in pl]))
        return saida
