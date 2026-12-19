"""Imagem guardada da planta e camada transitória (M1a, 12/12/2026; RANKING-DESEMPENHO-2026-12-12, A.1).

Antes, qualquer mudança na tela (a caixa de seleção crescendo, a prévia da viga, os contornos do Mover, um texto que
mudou de cor) repintava a planta inteira: 6 a 8 mil itens, 37 a 52 ms por quadro na OBRA-7. Como a «GDI acelerada»
do TQS (V16), o quadro agora tem duas partes:

- a **imagem guardada**: a cena da planta, guardada numa imagem do tamanho da tela. Só o pedaço da cena que mudou
  volta a ser pintado (o `QGraphicsView` em `MinimalViewportUpdate` pede só a região alterada);
- a **camada transitória** (`self.camada`): uma cena à parte, só com o que acompanha o mouse e cobre área grande
  (prévia, caixa de seleção, elástico, contornos do Mover). Ela é pintada por cima da imagem a cada quadro; mexer
  nela não repinta a planta.

Quando a cena da planta é pintada de novo:
- inteira: tamanho da tela, densidade de pixels (DPI), zoom ou centro, a cena trocada ou o fundo (cor, grade, eixos)
  mudou (`chave_do_fundo` da vista);
- na região que o Qt pediu, se a cena teve qualquer mudança desde o último quadro (todo item mudado passa por uma
  chamada adiada da cena, que o filtro de eventos vê) ou se alguém além da camada pediu a repintura (um
  `viewport().update()` qualquer). Só quando o pedido veio todo da camada a imagem fica como está. Na dúvida,
  repinta: nenhum pedaço velho fica.

A cena é pintada pelo mesmo `paintEvent` do `QGraphicsView` (só na região a refazer) e a imagem guardada copia os
pixels que ele pôs na tela da janela (`QBackingStore`): os pixels são os mesmos de antes, e o Qt continua sabendo
onde cada item foi pintado (sem isso ele deixa de pedir a repintura dos itens que mudam). Numa plataforma sem a tela
em imagem a imagem guardada desliga sozinha e a camada é pintada por cima do quadro de sempre. O teste
`tests/test_imagem_guardada_m1a.py` compara a tela com um quadro pintado do zero.

Com a planta pela placa de vídeo (M1c, ADR-0018, `desenho2d/placa.py`) a imagem guardada sai: a placa redesenha
o quadro inteiro (cena guardada na placa) e a camada transitória é pintada por cima pelo Qt no mesmo quadro.

Itens que ignoram a escala (marcador do snap, leitura do cursor, texto da prévia) também vão na camada, mas a cena
sem vista não avisa a mudança deles: são das classes `ItemCaminhoCamada`, `ItemRetanguloCamada` e
`ItemTextoCamada`, que avisam a camada a cada `set...` (a região de antes e a de depois, em pixels). Os grips e o
brilho (por baixo das linhas, pela ordem Z) continuam na cena da planta: são pequenos e mudam pouco.
"""
from __future__ import annotations

import os

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QImage, QPainter, QPaintEvent, QRegion
from PySide6.QtWidgets import (QGraphicsPathItem, QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem,
                               QGraphicsView)

# margem (pixels) do pedido de repintura de um item da camada: a suavização (antialiasing) passa da caixa do item
MARGEM_PX = 2
# pan: a imagem anda junto e só as faixas descobertas são pintadas; parado o arrasto por tanto tempo (ms), a tela é
# repintada inteira uma vez (o tracejado de uma linha que passa da borda recomeça na borda: anda meio traço no pan)
REFRESCO_PAN_MS = 250
# IU.F132: pintar a região a refazer retângulo por retângulo quando eles cobrem até esta fração da caixa que os envolve
# (as faixas do pan) e são no máximo MAX_PEDACOS; ESTRUCTO_PINTAR_EM_PEDACOS=0 volta à região inteira de uma vez
PINTAR_EM_PEDACOS = os.environ.get("ESTRUCTO_PINTAR_EM_PEDACOS", "1") != "0"
FRACAO_PEDACOS = 0.5
MAX_PEDACOS = 4
# IU.F135 (protótipo, desligado: muda a tela durante a roda; espera o ok do Eng. Rodrigo): com a roda girando, cada
# quadro é a última imagem guardada ampliada ou reduzida para o zoom novo (~2–4 ms em vez de repintar a cena, 25–30
# ms com a planta toda à vista); parada a roda por ZOOM_PELA_IMAGEM_MS, a cena é repintada inteira, nítida. É o que
# fazem os programas de CAD (a borda descoberta ao afastar fica com o fundo até a repintura).
# ESTRUCTO_ZOOM_PELA_IMAGEM=1 liga.
ZOOM_PELA_IMAGEM = os.environ.get("ESTRUCTO_ZOOM_PELA_IMAGEM", "0") == "1"
ZOOM_PELA_IMAGEM_MS = 140
# a imagem ampliada com interpolação (bilinear) em vez de pixels repetidos
SUAVE_PELA_IMAGEM = os.environ.get("ESTRUCTO_ZOOM_IMAGEM_SUAVE", "1") != "0"
# folga (pixels) em volta da tela na busca dos itens da camada a pintar (leitura do cursor perto da borda)
FOLGA_CAMADA_PX = 400


class _VigiaDaCena(QObject):
    """Vê as chamadas adiadas da cena da planta (`_q_processDirtyItems`, `_q_emitUpdated`, `_q_polishItems`): toda
    mudança de item passa por uma delas antes de pedir a repintura."""

    def __init__(self, canvas: "ImagemGuardada") -> None:
        super().__init__(canvas)
        self._canvas = canvas

    def eventFilter(self, objeto, evento) -> bool:  # noqa: N802 (nome do Qt)
        if evento.type() == QEvent.Type.MetaCall:
            self._canvas._cena_mudou = True
        return False


def _copiar(pintor: QPainter, regiao: QRegion, imagem: QImage, dx: float, dy: float, dpr: float) -> None:
    """Copia de `imagem` (pixels do aparelho, a partir de dx, dy) os retângulos de `regiao` (pixels da tela)."""
    for r in regiao:
        pintor.drawImage(QRectF(r), imagem, QRectF(dx + r.x() * dpr, dy + r.y() * dpr, r.width() * dpr, r.height() * dpr))


def _pedacos_da_pintura(regiao: QRegion) -> list[QRegion]:
    """IU.F132: a região a refazer em pedaços pintados um por vez. O `QGraphicsView` junta os itens da CAIXA que envolve
    a região pedida: as duas faixas do pan (em L) pediam os itens da tela inteira (LAZER da OBRA-7: ~16 ms por passo).
    Cada retângulo que fica bem menor que a caixa vai sozinho; o resto (retângulos que quase enchem a caixa, ou muitos
    pedaços pequenos de uma mudança só) vai junto, como antes. Os pixels são os mesmos: cada pixel é pintado pelos
    mesmos itens, na mesma ordem, com o recorte do pedaço dele."""
    if not PINTAR_EM_PEDACOS or regiao.rectCount() < 2 or regiao.rectCount() > MAX_PEDACOS:
        return [regiao]
    caixa = regiao.boundingRect()
    area_caixa = caixa.width() * caixa.height()
    area = sum(r.width() * r.height() for r in regiao)
    if area > FRACAO_PEDACOS * area_caixa:
        return [regiao]
    return [QRegion(r) for r in regiao]


# --- itens da camada que ignoram a escala: avisam a mudança (a cena sem vista não avisa) -------------------------------
_METODOS_QUE_MUDAM = ("setPos", "setX", "setY", "moveBy", "setVisible", "show", "hide", "setPen", "setBrush",
                      "setZValue", "setTransform", "setRotation", "setScale", "setOpacity", "setFlag", "setFlags",
                      "setPath", "setRect", "setText", "setFont", "setParentItem")


def _com_aviso(classe):
    """Classe do item que, a cada método de `_METODOS_QUE_MUDAM`, avisa a camada da região de antes e de depois."""
    def embrulhar(nome):
        original = getattr(classe, nome)

        def metodo(self, *args, **kwargs):
            cena = self.scene()
            if not isinstance(cena, CamadaTransitoria):
                return original(self, *args, **kwargs)
            antes = cena.retangulo_na_tela(self)
            resultado = original(self, *args, **kwargs)
            cena.avisar(antes, self)
            return resultado
        metodo.__name__ = nome
        return metodo
    atributos = {nome: embrulhar(nome) for nome in _METODOS_QUE_MUDAM if hasattr(classe, nome)}
    return type(classe.__name__ + "Camada", (classe,), atributos)


ItemCaminhoCamada = _com_aviso(QGraphicsPathItem)
ItemRetanguloCamada = _com_aviso(QGraphicsRectItem)
ItemTextoCamada = _com_aviso(QGraphicsSimpleTextItem)


class CamadaTransitoria(QGraphicsScene):
    """A cena da camada transitória: sem vista própria; a canvas pinta por cima da imagem guardada."""

    def __init__(self, canvas: "ImagemGuardada") -> None:
        super().__init__(canvas)
        self.canvas = canvas

    def retangulo_na_tela(self, item) -> QRect:
        """Caixa do item (e dos filhos) em pixels da tela; vazia se escondido."""
        if not item.isVisible():
            return QRect()
        caixa = item.boundingRect() | item.childrenBoundingRect()
        return item.deviceTransform(self.canvas.viewportTransform()).mapRect(caixa).toAlignedRect()

    def avisar(self, antes: QRect, item) -> None:
        depois = self.retangulo_na_tela(item)
        regiao = QRegion()
        for r in (antes, depois):
            if not r.isEmpty():
                regiao += r.adjusted(-MARGEM_PX, -MARGEM_PX, MARGEM_PX, MARGEM_PX)
        self.canvas._pedir_camada(regiao)


class ImagemGuardada:
    """Mistura para um `QGraphicsView`: imagem guardada da cena + camada transitória (`self.camada`).

    A classe que usa chama `_iniciar_imagem_guardada()` no `__init__` e, se o fundo depende do estado da vista
    (cor, grade), dá `chave_do_fundo()` na dona (`self.dona`)."""

    imagem_ligada = True

    def _iniciar_imagem_guardada(self) -> None:
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.MinimalViewportUpdate)
        self.camada = CamadaTransitoria(self)
        self.camada.changed.connect(self._camada_mudou)
        self._imagem: QImage | None = None
        self._chave = None
        self._valida = QRegion()               # parte da imagem guardada que vale para a chave atual
        self._cena_mudou = True
        self._pedidos_camada = QRegion()
        self._vigia = _VigiaDaCena(self)
        self._cena_vigiada = None
        self._refresco = QTimer(self)
        self._refresco.setSingleShot(True)
        self._refresco.setInterval(REFRESCO_PAN_MS)
        self._refresco.timeout.connect(self.descartar_imagem)
        # IU.F135: a roda girando (zoom pela imagem guardada) e a repintura nítida quando ela para
        self._roda_girando = False
        self._roda_parou = QTimer(self)
        self._roda_parou.setSingleShot(True)
        self._roda_parou.setInterval(ZOOM_PELA_IMAGEM_MS)
        self._roda_parou.timeout.connect(self._fim_da_roda)
        # medidas (testes e medição): quadros com a cena repintada inteira, em parte, ou só a camada sobre a imagem
        self.quadros = {"total": 0, "inteira": 0, "parcial": 0, "so_camada": 0, "pela_imagem": 0}

    # --- cena da planta --------------------------------------------------------------------------------------------
    def setScene(self, cena) -> None:  # noqa: N802 (nome do Qt)
        anterior = self._cena_vigiada
        if anterior is not None:
            anterior.removeEventFilter(self._vigia)
        super().setScene(cena)
        self._cena_vigiada = cena
        if cena is not None:
            cena.installEventFilter(self._vigia)
        self.descartar_imagem()

    def descartar_imagem(self) -> None:
        """A próxima pintura refaz a imagem inteira."""
        self._chave = None
        self.viewport().update()

    # --- camada transitória ----------------------------------------------------------------------------------------
    def _camada_mudou(self, retangulos) -> None:
        """Itens da camada que seguem a escala: a cena sem vista avisa a região deles, antes e depois."""
        regiao = QRegion()
        for r in retangulos:
            if not r.isEmpty():
                regiao += self.mapFromScene(r).boundingRect().adjusted(-MARGEM_PX, -MARGEM_PX, MARGEM_PX, MARGEM_PX)
        self._pedir_camada(regiao)

    def _pedir_camada(self, regiao: QRegion) -> None:
        regiao = regiao.intersected(self.viewport().rect())
        if regiao.isEmpty():
            return
        self._pedidos_camada += regiao
        self.viewport().update(regiao)

    def _pintar_camada(self, pintor: QPainter, regiao: QRegion) -> None:
        camada = self.camada
        if not camada.items():
            return
        # a tela toda (com folga) como origem: os itens que ignoram a escala são achados pelo ponto de inserção, que
        # pode estar fora da região pedida; o recorte (clip) limita a pintura à região
        fonte = self.mapToScene(self.viewport().rect().adjusted(-FOLGA_CAMADA_PX, -FOLGA_CAMADA_PX,
                                                                 FOLGA_CAMADA_PX, FOLGA_CAMADA_PX)).boundingRect()
        pintor.save()
        pintor.setClipRegion(regiao)
        pintor.setRenderHints(self.renderHints())
        pintor.setWorldTransform(self.viewportTransform())
        camada.render(pintor, fonte, fonte, Qt.AspectRatioMode.IgnoreAspectRatio)
        pintor.restore()

    def _pintar_camada_direto(self, regiao: QRegion) -> None:
        """Sem a imagem guardada: a camada por cima do quadro que o Qt acabou de pintar."""
        if not self.camada.items():
            return
        pintor = QPainter(self.viewport())
        self._pintar_camada(pintor, regiao)
        pintor.end()

    # --- zoom pela imagem (IU.F135) ----------------------------------------------------------------------------------
    def wheelEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if ZOOM_PELA_IMAGEM and self.imagem_ligada and self._imagem is not None and self._chave is not None:
            self._roda_girando = True
            self._roda_parou.start()
        super().wheelEvent(evento)

    def _fim_da_roda(self) -> None:
        if self._roda_girando:
            self._roda_girando = False
            self.descartar_imagem()

    def _so_escala(self, chave) -> bool:
        """A vista só mudou de zoom (sem giro nem espelho novo; mesma tela, cena e fundo)."""
        antes = self._chave
        return (antes is not None and chave[:3] == antes[:3] and chave[9:] == antes[9:] and chave[4] == antes[4] == 0
                and chave[5] == antes[5] == 0 and antes[3] != 0 and antes[6] != 0
                and chave[3] / antes[3] > 0 and chave[6] / antes[6] > 0)

    def _pintar_pela_imagem(self, chave, vp, dpr: float) -> None:
        """A imagem guardada (da chave dela) levada ao zoom de agora: x' = dx' + (x − dx)·s, s = escala nova/antiga;
        a borda que ela não cobre fica com o fundo. A camada vai por cima."""
        antes = self._chave
        s = chave[3] / antes[3]
        destino = QRectF(chave[7] - antes[7] * s, chave[8] - antes[8] * s, vp.width() * s, vp.height() * s)
        pintor = QPainter(vp)
        dona = getattr(self, "dona", None)
        fundo = dona.fundo_pintado() if dona is not None and hasattr(dona, "fundo_pintado") else self.backgroundBrush()
        pintor.fillRect(vp.rect(), fundo)
        pintor.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, SUAVE_PELA_IMAGEM)
        pintor.drawImage(destino, self._imagem)
        self._pintar_camada(pintor, QRegion(vp.rect()))
        pintor.end()
        self.quadros["pela_imagem"] += 1

    # --- pintura ---------------------------------------------------------------------------------------------------
    def _chave_atual(self, vp) -> tuple:
        t = self.viewportTransform()
        dona = getattr(self, "dona", None)
        fundo = dona.chave_do_fundo() if dona is not None and hasattr(dona, "chave_do_fundo") else None
        return (vp.width(), vp.height(), vp.devicePixelRatioF(), t.m11(), t.m12(), t.m21(), t.m22(), t.dx(), t.dy(),
                id(self.scene()), fundo)

    def _so_deslocou(self, chave) -> bool:
        """A vista só andou (arrasto do meio) um número inteiro de pixels: a imagem anda junto."""
        antes = self._chave
        if antes is None or chave[:7] != antes[:7] or chave[9:] != antes[9:]:
            return False
        dx, dy = chave[7] - antes[7], chave[8] - antes[8]
        dpr = chave[2]
        return (abs(dx - round(dx)) < 1e-6 and abs(dy - round(dy)) < 1e-6
                and abs(dx * dpr - round(dx * dpr)) < 1e-6 and abs(dy * dpr - round(dy * dpr)) < 1e-6)

    def _deslocar_imagem(self, dx: int, dy: int, dpr: float) -> None:
        """Pan: a imagem guardada anda (dx, dy) pixels; só as faixas descobertas ficam a pintar."""
        nova = QImage(self._imagem.size(), self._imagem.format())
        nova.setDevicePixelRatio(dpr)
        pintor = QPainter(nova)
        pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        pintor.drawImage(QPoint(dx, dy), self._imagem)
        pintor.end()
        self._imagem = nova
        self._valida = self._valida.translated(dx, dy).intersected(self.viewport().rect())
        self._refresco.start()

    @staticmethod
    def _tela_da_janela(vp):
        """A imagem da janela onde o Qt acabou de pintar e o canto do viewport nela (pixels do aparelho), ou None se
        a plataforma não a dá em imagem."""
        loja = vp.backingStore()
        tela = loja.paintDevice() if loja is not None else None
        if not isinstance(tela, QImage) or tela.isNull():
            return None
        dpr = tela.devicePixelRatioF()
        canto = vp.mapTo(vp.window(), QPoint(0, 0))
        return tela, round(canto.x() * dpr), round(canto.y() * dpr), dpr

    def depois_de_pintar(self, chamada) -> None:
        """IU.F105: `chamada` roda logo depois do próximo quadro chegar à tela (o redesenho em duas etapas)."""
        pendentes = getattr(self, "_depois_de_pintar", None)
        if pendentes is None:
            pendentes = self._depois_de_pintar = []
        if chamada not in pendentes:
            pendentes.append(chamada)
        # garante um quadro sem pedir a tela inteira. IU.F115 (15/12/2026): o pixel é o do mouse (o do clique, dentro do
        # que o clique mudou), não o canto (0, 0): o QGraphicsView junta os itens da caixa que envolve a região pedida,
        # e o canto somado ao elemento do clique fazia o quadro pintar ~2× mais itens (seleção no TÉRREO da OBRA-7:
        # pintura 12 → 27 ms)
        x, y = getattr(self, "pixel_do_mouse", None) or (0, 0)
        vp = self.viewport()
        if not (0 <= x < vp.width() and 0 <= y < vp.height()):
            x, y = 0, 0
        vp.update(QRect(x, y, 1, 1))

    def _pintar_em_pedacos(self, pedacos: list[QRegion], dpr: float) -> None:
        """IU.F132: a cena pintada pedaço por pedaço pelo `paintEvent` do Qt. O `QGraphicsView` não recorta a pintura
        à região do evento (conta com o recorte do sistema, que é a região inteira): cada pedaço leva o recorte do
        sistema só dele (pixels do aparelho, na janela), e o de antes volta no fim."""
        vp = self.viewport()
        loja = vp.backingStore()
        tela = loja.paintDevice() if loja is not None else None
        motor = tela.paintEngine() if isinstance(tela, QImage) else None
        if motor is None:
            super().paintEvent(QPaintEvent(sum(pedacos, QRegion())))
            return
        original = motor.systemClip()
        canto = vp.mapTo(vp.window(), QPoint(0, 0))
        try:
            for pedaco in pedacos:
                r = pedaco.boundingRect()
                no_aparelho = QRegion(QRect(round((r.x() + canto.x()) * dpr), round((r.y() + canto.y()) * dpr),
                                            round(r.width() * dpr), round(r.height() * dpr)))
                motor.setSystemClip(no_aparelho.intersected(original) if not original.isEmpty() else no_aparelho)
                super().paintEvent(QPaintEvent(pedaco))
        finally:
            motor.setSystemClip(original)

    def paintEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        try:
            self._pintar_quadro(evento)
        finally:
            pendentes = getattr(self, "_depois_de_pintar", None)
            if pendentes:
                self._depois_de_pintar = []
                for chamada in pendentes:
                    QTimer.singleShot(0, chamada)

    def _pintar_quadro(self, evento) -> None:
        if getattr(self, "_pintor_placa", None) is not None:
            # M1c (ADR-0018): com a planta pela placa de vídeo, a placa redesenha o quadro inteiro em poucos ms e
            # pinta a camada por cima no mesmo quadro (`PintorPlaca.pintar`); a imagem guardada fica de fora
            super().paintEvent(evento)
            return
        if not self.imagem_ligada:
            super().paintEvent(evento)
            self._pintar_camada_direto(evento.region())
            return
        vp = self.viewport()
        regiao = evento.region()
        chave = self._chave_atual(vp)
        dpr = vp.devicePixelRatioF()
        self.quadros["total"] += 1
        if (self._roda_girando and self._imagem is not None and chave != self._chave and self._so_escala(chave)
                and self._valida.boundingRect().contains(vp.rect())):
            self._pintar_pela_imagem(chave, vp, dpr)   # IU.F135: a roda girando; nítida quando ela parar
            return
        if self._imagem is not None and chave != self._chave and self._so_deslocou(chave):
            self._deslocar_imagem(round(chave[7] - self._chave[7]), round(chave[8] - self._chave[8]), dpr)
            self._chave = chave
        if self._imagem is None or chave != self._chave:
            tamanho = vp.size() * dpr
            if self._imagem is None or self._imagem.size() != tamanho or self._imagem.devicePixelRatioF() != dpr:
                self._imagem = QImage(tamanho, QImage.Format.Format_ARGB32_Premultiplied)
                self._imagem.setDevicePixelRatio(dpr)
            self._valida = QRegion()
            self._chave = chave
        # a cena é repintada onde a imagem não vale; e em tudo o que o Qt pediu, se a cena mudou ou se alguém além da
        # camada pediu (na dúvida, repinta: nenhum pedaço velho fica)
        refazer = regiao.subtracted(self._valida)
        if self._cena_mudou or not regiao.subtracted(self._pedidos_camada).isEmpty():
            refazer = regiao
        self._cena_mudou = False
        self._pedidos_camada = QRegion()
        if refazer.isEmpty():
            self.quadros["so_camada"] += 1
        else:
            self.quadros["inteira" if refazer.boundingRect().contains(vp.rect()) else "parcial"] += 1
            # o caminho de sempre do Qt pinta a cena na tela e mantém as contas dele (onde cada item foi pintado)
            pedacos = _pedacos_da_pintura(refazer)
            if len(pedacos) == 1:
                super().paintEvent(QPaintEvent(refazer))
            else:
                self._pintar_em_pedacos(pedacos, dpr)
            tela = self._tela_da_janela(vp)
            if tela is None or abs(tela[3] - dpr) > 1e-6:
                self.imagem_ligada = False        # plataforma sem a tela em imagem: volta ao quadro de sempre
                self._imagem = None
                self._pintar_camada_direto(regiao)
                return
            imagem, dx, dy, _ = tela
            pintor = QPainter(self._imagem)
            pintor.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            _copiar(pintor, refazer, imagem, dx, dy, dpr)
            pintor.end()
            self._valida += refazer
        pintor = QPainter(vp)
        resto = regiao.subtracted(refazer)
        if not resto.isEmpty():                 # onde só a camada mudou, a planta volta da imagem guardada
            _copiar(pintor, resto, self._imagem, 0.0, 0.0, dpr)
        self._pintar_camada(pintor, regiao)
        pintor.end()
