"""IU.F131 (16/12/2026, zoom e pan a 60 FPS): as cubetas de cada laje pintadas juntas.

Na repintura da planta o Qt percorre item por item: no LAZER da OBRA-7 são 3.284 cubetas, cada uma com o item da figura e
o da face tracejada (~6.500 itens), e o custo era o percurso, não o traço (repintura inteira fora da tela, CPU: ~44 →
~28 ms). Agora, numa laje em que todas as cubetas têm a mesma caneta e o mesmo pincel (sem seleção, sem cor própria), um
item só por laje (`CubetasJuntas`) pinta o contorno de todas num caminho e as faces tracejadas noutro. As cubetas continuam
na cena, com os dados, o estilo e a forma do clique de sempre: o item da figura fica com `ItemHasNoContents` (o Qt não
o pinta, mas o clique, a caixa de seleção e o brilho seguem nele) e a face tracejada fica escondida.

Os mesmos pixels: o caminho único da laje desenha os mesmos segmentos com a mesma caneta (a caneta cosmética do Qt
traça cada segmento à parte e o tracejado recomeça em cada `moveTo`, como no item de cada cubeta); a ordem entre o
contorno de uma cubeta e a face da vizinha muda, mas as duas têm a mesma cor opaca, e a mistura de uma cor sobre ela
mesma não depende da ordem. Por isso só junta quando a cor da face é a do contorno; o pincel tem de ser transparente
(o das cubetas na tela). Com o zoom tão longe que cubetas vizinhas dividem pixel, a mistura arredondada pode mudar um
tom com a ordem: com `PIXELS_SEM_TOQUE` > 0 (2,2 dá pixels idênticos) o item pinta aí cada cubeta e a face dela, na
ordem da planta. Padrão desde o IU.F131b (Eng. Rodrigo, 16/12/2026): 0, junta em qualquer zoom e aceita até 2 tons (de
255) numa fração pequena dos pixels onde as nervuras ficam a menos de 2 px, em troca da repintura na janela real. O item da laje fica na pilha no lugar das cubetas dela (antes da primeira), debaixo dos vazios
e das cargas, que vêm depois das figuras com o mesmo Z. Prova: `tools/bench/cubetas_juntas.py` (resumo dos pixels da
planta de cada pavimento × a main).

Fora daqui, nada lê os itens juntos: o desenho anota cada cubeta desenhada (`cubeta_desenhada`), a cena anota a que sai
(`CenaPlanta.removeItem`/`clear`) e quem muda caneta, pincel, visibilidade ou posição de uma cubeta marca a laje
(`marcar_itens`); `em_dia` refaz só as lajes marcadas (no fim do estilo da seleção e nos comandos com a tela parada).
Na plotagem (fôrmas, DXF), nada se junta: a planta é a de sempre.
"""
from __future__ import annotations

import math
import os

import numpy as np
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QGraphicsItem
from PySide6.QtWidgets import QGraphicsPathItem

# ESTRUCTO_CUBETAS_JUNTAS=0 desliga (cada cubeta se pinta sozinha, como antes; serve para o A/B e para os testes)
JUNTAR = os.environ.get("ESTRUCTO_CUBETAS_JUNTAS", "1") != "0"
SEM_CONTEUDO = QGraphicsItem.GraphicsItemFlag.ItemHasNoContents
PAPEL_FACE = "linhas_cubeta"            # a face tracejada da cubeta (`DesenhoPlantaMixin._desenhar_figura`)
PAPEL_JUNTAS = "cubetas_juntas"


def laje_da_cubeta(ident: str) -> str:
    """A laje da cubeta (`<laje>#cubeta:<k>` ou `<laje>#justaposta:<k>`)."""
    return ident.split("#", 1)[0]


# px: cubetas mais afastadas que isto na tela não dividem pixel. A caneta cosmética de 1 px com AA toca os pixels com o
# centro a menos de 1 px da linha (no eixo menor, ≤ 1 px na perpendicular; na ponta, meia largura de cabeça + AA):
# duas linhas a 2 px ou mais não tocam o mesmo pixel; 2,2 deixa folga para o arredondamento
PIXELS_PADRAO = 0.0                                  # IU.F131b: junta em qualquer zoom (2,2: pixels idênticos)
PIXELS_SEM_TOQUE = float(os.environ.get("ESTRUCTO_CUBETAS_PIXELS", PIXELS_PADRAO))


TETO_FOLGA = 0.5             # m: folga maior que isto conta como isto (só decide o zoom muito longe)


def menor_folga(caixas: np.ndarray, teto: float = TETO_FOLGA) -> float:
    """Menor distância (m) entre as caixas (x0, y0, x1, y1) de cubetas diferentes, até `teto` (acima dele, `teto`). As
    faces ficam dentro da caixa da cubeta, e a caixa contém a figura: a folga real é maior ou igual a esta.

    Pelas caixas em ordem de x0: cada uma só com as seguintes que começam antes do fim dela mais o teto (as outras têm
    folga maior que o teto só em x); os pares em vetor (~70 por cubeta numa grade; 1.400 cubetas em ~2 ms)."""
    n = len(caixas)
    if n < 2:
        return teto
    ordem = np.argsort(caixas[:, 0], kind="stable")
    c = caixas[ordem]
    x0, y0, x1, y1 = c[:, 0], c[:, 1], c[:, 2], c[:, 3]
    fim = np.searchsorted(x0, x1 + teto, side="right")
    proprio = np.arange(n)
    quantos = np.maximum(fim - proprio - 1, 0)
    total = int(quantos.sum())
    if total == 0:
        return teto
    i = np.repeat(proprio, quantos)
    j = np.arange(total) - np.repeat(np.cumsum(quantos) - quantos, quantos) + i + 1
    dx = np.maximum(0.0, np.maximum(x0[i], x0[j]) - np.minimum(x1[i], x1[j]))
    dy = np.maximum(0.0, np.maximum(y0[i], y0[j]) - np.minimum(y1[i], y1[j]))
    return float(min(teto, np.hypot(dx, dy).min()))


CUBETAS_POR_BLOCO = 32        # o item da laje pinta só os blocos (~32 cubetas vizinhas) que a pintura expõe


def _blocos(partes: list, caixas: list) -> list:
    """As cubetas agrupadas em blocos vizinhos (uma grade sobre os centros, ~`CUBETAS_POR_BLOCO` por célula):
    (caixa do bloco, contorno, faces) de cada um. Uma região pequena da tela (o elemento do comando, a seleção) pinta só
    os blocos dela, e não a laje inteira recortada."""
    n = len(partes)
    centros = [r.center() for r in caixas]
    if n <= CUBETAS_POR_BLOCO:
        chaves = [0] * n
    else:
        xs = [c.x() for c in centros]
        ys = [c.y() for c in centros]
        x0, y0 = min(xs), min(ys)
        largura, altura = max(xs) - x0, max(ys) - y0
        pedidos = math.ceil(n / CUBETAS_POR_BLOCO)
        if altura <= 0:
            nx, ny = pedidos, 1
        elif largura <= 0:
            nx, ny = 1, pedidos
        else:
            nx = min(pedidos, max(1, round(math.sqrt(pedidos * largura / altura))))
            ny = max(1, math.ceil(pedidos / nx))
        fx = nx / largura if largura > 0 else 0.0
        fy = ny / altura if altura > 0 else 0.0
        chaves = [(min(ny - 1, int((y - y0) * fy)), min(nx - 1, int((x - x0) * fx))) for x, y in zip(xs, ys)]
    por_bloco: dict = {}
    for k, chave in enumerate(chaves):
        por_bloco.setdefault(chave, []).append(k)
    blocos = []
    for indices in por_bloco.values():
        contorno = QPainterPath()
        faces = QPainterPath()
        caixa = QRectF()
        for k in indices:
            c, f = partes[k]
            contorno.addPath(c)
            if f is not None:
                faces.addPath(f)
            caixa = caixa.united(caixas[k])
        blocos.append((caixa, contorno, faces, indices))
    return blocos


class CubetasJuntas(QGraphicsItem):
    """As cubetas de uma laje num item só: em cada bloco de cubetas vizinhas, o contorno de todas num caminho e as faces
    tracejadas noutro. Fora do clique (forma vazia: quem escolhe são as cubetas); a caixa é a união das caixas das
    cubetas e das faces, a mesma região que a pintura item a item cobria; pinta só os blocos que cruzam a parte exposta.

    Com o zoom tão longe que duas cubetas podem dividir pixel (folga menor que `PIXELS_SEM_TOQUE`), a ordem das
    misturas conta no último tom: pinta cada cubeta e a face dela, na ordem da planta, como os itens de cada uma."""

    def __init__(self, partes: list, caixas: list, caneta: QPen, caneta_face: QPen | None, folga: float) -> None:
        super().__init__()
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemUsesExtendedStyleOption, True)    # a parte exposta
        self._partes = partes                    # (contorno, face ou None) de cada cubeta, na ordem da planta
        self._caneta = caneta
        self._caneta_face = caneta_face
        self._folga = folga
        self._blocos = _blocos(partes, caixas)
        caixa = QRectF()
        for r in caixas:
            caixa = caixa.united(r)
        self._caixa = caixa
        self._com_faces = caneta_face is not None

    def canetas(self, caneta: QPen, caneta_face: QPen | None) -> None:
        self._caneta = caneta
        self._caneta_face = caneta_face
        self.update()

    def boundingRect(self) -> QRectF:  # noqa: N802 (nome do Qt)
        return self._caixa

    def shape(self) -> QPainterPath:  # noqa: D102 (nome do Qt)
        return QPainterPath()

    def paint(self, pintor, opcao, _widget=None) -> None:  # noqa: D102
        t = pintor.worldTransform()
        pintor.setBrush(Qt.BrushStyle.NoBrush)   # o pincel das cubetas é transparente (`_juntavel`)
        caneta, face = self._caneta, self._caneta_face
        if math.hypot(t.m11(), t.m12()) * self._folga >= PIXELS_SEM_TOQUE:
            exposta = opcao.exposedRect
            for caixa, contorno, faces, _indices in self._blocos:
                if not caixa.intersects(exposta):
                    continue
                pintor.setPen(caneta)
                pintor.drawPath(contorno)
                if self._com_faces:
                    pintor.setPen(face)
                    pintor.drawPath(faces)
            return
        exposta = opcao.exposedRect
        indices = sorted(k for caixa, _c, _f, ks in self._blocos if caixa.intersects(exposta) for k in ks)
        partes = self._partes
        for k in indices:                        # na ordem da planta
            c, f = partes[k]
            pintor.setPen(caneta)
            pintor.drawPath(c)
            if f is not None:
                pintor.setPen(face)
                pintor.drawPath(f)


class _Grupo:
    __slots__ = ("item", "membros", "caneta", "pincel", "caneta_face")

    def __init__(self, item, membros, caneta, pincel, caneta_face) -> None:
        self.item = item
        self.membros = membros
        self.caneta = caneta
        self.pincel = pincel
        self.caneta_face = caneta_face


class EstadoCubetas:
    """O que a cena sabe das cubetas: as de cada laje (id → item), as lajes a refazer e os grupos juntos."""

    def __init__(self) -> None:
        self.membros: dict[str, dict[str, QGraphicsItem]] = {}
        self.sujas: set[str] = set()
        self.grupos: dict[str, _Grupo] = {}
        self.folgas: dict[str, tuple] = {}       # laje → (ids das cubetas, menor folga em m), guardada
        self.longe: set[str] = set()             # juntáveis, mas soltas pelo zoom (cubetas vizinhas dividiriam pixel)

    def tirado(self, item) -> None:
        """`CenaPlanta.removeItem`: a cubeta (ou o item junto) que sai da cena."""
        papel = item.data(1)
        if papel == PAPEL_JUNTAS:
            laje = item.data(3)
            grupo = self.grupos.get(laje)
            if grupo is not None and grupo.item is item:
                del self.grupos[laje]
                _soltar(grupo.membros)
                self.sujas.add(laje)
            return
        if papel != "ativo" or item.data(2) != "Cubeta":
            return
        ident = item.data(0)
        laje = laje_da_cubeta(ident)
        membros = self.membros.get(laje)
        if membros is not None and membros.get(ident) is item:
            del membros[ident]
            if not membros:
                del self.membros[laje]
        self.folgas.pop(laje, None)             # a folga guardada era destas cubetas (o id do item pode voltar)
        self.sujas.add(laje)


def estado(cena) -> EstadoCubetas | None:
    return getattr(cena, "cubetas", None)


def cubeta_desenhada(cena, ident: str, item) -> None:
    """A cubeta `ident` desenhada agora na cena (o item da figura, já com a face tracejada como filho)."""
    est = cena.cubetas
    if est is None:
        est = cena.cubetas = EstadoCubetas()
    laje = laje_da_cubeta(ident)
    est.membros.setdefault(laje, {})[ident] = item
    est.sujas.add(laje)


def marcar_itens(cena, itens) -> bool:
    """Itens da planta que mudaram fora do estilo (escondidos, deslocados): as lajes das cubetas entre eles se refazem.
    True se alguma laje foi marcada."""
    est = estado(cena)
    if est is None:
        return False
    marcou = False
    for item in itens:
        if item.data(2) == "Cubeta" and item.data(1) == "ativo":
            est.sujas.add(laje_da_cubeta(item.data(0)))
            marcou = True
    return marcou


def marcar_laje(cena, ident: str) -> None:
    est = estado(cena)
    if est is not None:
        est.sujas.add(laje_da_cubeta(ident))


def oculta_pela_junta(item) -> bool:
    """A face tracejada escondida porque a laje está junta (pintada pelo item da laje): para quem copia os itens."""
    pai = item.parentItem()
    return (item.data(1) == PAPEL_FACE and pai is not None and pai.isVisible()
            and bool(pai.flags() & SEM_CONTEUDO))


def _soltar(membros) -> None:
    """As cubetas voltam a se pintar sozinhas."""
    for item in membros:
        if item.scene() is None:
            continue
        item.setFlag(SEM_CONTEUDO, False)
        for filho in item.childItems():
            if filho.data(1) == PAPEL_FACE:
                filho.setVisible(True)


def _fina(caneta: QPen) -> bool:
    """Caneta cosmética de até 1 px (espessura da parte no esquema): a conta da folga sem toque é para ela."""
    return caneta.isCosmetic() and caneta.widthF() <= 1.0


def _juntavel(itens) -> tuple | None:
    """(caneta, pincel, caneta da face) se as cubetas da laje se pintam iguais juntas; senão None."""
    primeiro = itens[0]
    caneta = primeiro.pen()
    pincel = primeiro.brush()
    if pincel.style() != Qt.BrushStyle.NoBrush and pincel.color().alpha() != 0:
        return None                             # pincel que pinta: a ordem entre as cubetas contaria
    caneta_face = None
    cor = caneta.color()
    if cor.alpha() != 255 or caneta.brush().style() != Qt.BrushStyle.SolidPattern:
        return None                             # só a cor opaca se mistura igual em qualquer ordem
    if not _fina(caneta):
        return None                             # a folga de `PIXELS_SEM_TOQUE` vale para a linha de 1 px
    for item in itens:
        if (item.pen() != caneta or item.brush() != pincel or not item.isVisible() or not item.pos().isNull()
                or not item.transform().isIdentity() or item.opacity() != 1.0):
            return None
        filhos = item.childItems()
        if len(filhos) > 1:
            return None
        for filho in filhos:
            if filho.data(1) != PAPEL_FACE or not isinstance(filho, QGraphicsPathItem) \
                    or not filho.pos().isNull() or not filho.transform().isIdentity() or filho.opacity() != 1.0:
                return None
            face = filho.pen()
            if caneta_face is None:
                if face.color() != cor or face.brush().style() != Qt.BrushStyle.SolidPattern or not _fina(face):
                    return None
                caneta_face = face
            elif face != caneta_face:
                return None
            if not filho.isVisible() and not item.flags() & SEM_CONTEUDO:
                return None                     # escondida por outro motivo
    return caneta, pincel, caneta_face


def _folga(est: EstadoCubetas, laje: str, itens: list) -> float:
    chave = tuple(map(id, itens))
    guardada = est.folgas.get(laje)
    if guardada is not None and guardada[0] == chave:
        return guardada[1]
    contornos = np.empty((len(itens), 4))
    for k, item in enumerate(itens):
        r = item.path().controlPointRect()
        contornos[k] = (r.left(), r.top(), r.right(), r.bottom())
    folga = menor_folga(contornos)
    est.folgas[laje] = (chave, folga)
    return folga


def _juntar(cena, laje: str, itens: list, achado: tuple, folga: float) -> _Grupo:
    caneta, pincel, caneta_face = achado
    partes = []
    caixas = []                                  # a caixa do Qt de cada cubeta com a da face (a da pintura)
    for item in itens:
        caminho = item.path()
        caixa = item.boundingRect()
        face = None
        for filho in item.childItems():         # no máximo uma (`_juntavel`)
            face = filho.path()
            caixa = caixa.united(filho.boundingRect())
        partes.append((caminho, face))
        caixas.append(caixa)
    junto = CubetasJuntas(partes, caixas, caneta, caneta_face, folga)
    junto.setZValue(itens[0].zValue())
    junto.setData(1, PAPEL_JUNTAS)
    junto.setData(3, laje)
    gravados, cena.gravados = cena.gravados, None   # não é de figura nenhuma: o redesenho por partes não o leva
    try:
        cena.addItem(junto)
    finally:
        cena.gravados = gravados
    junto.stackBefore(itens[0])
    for item in itens:
        item.setFlag(SEM_CONTEUDO, True)
        for filho in item.childItems():
            filho.setVisible(False)
    return _Grupo(junto, tuple(itens), caneta, pincel, caneta_face)


def _mesmas(grupo: _Grupo, itens: list) -> bool:
    membros = grupo.membros
    return len(membros) == len(itens) and all(a is b for a, b in zip(membros, itens))


def _canetas_em_dia(grupo: _Grupo, itens: list) -> bool:
    """As mesmas cubetas, que ainda se pintam iguais juntas: o item da laje fica, com as canetas de agora (o estilo
    passou por elas: zoom, esquema, seleção que entrou e saiu). False: o grupo se desfaz."""
    achado = _juntavel(itens)
    if achado is None:
        return False
    caneta, pincel, caneta_face = achado
    if (caneta_face is None) != (grupo.caneta_face is None):
        return False
    if caneta != grupo.caneta or pincel != grupo.pincel or caneta_face != grupo.caneta_face:
        grupo.caneta, grupo.pincel, grupo.caneta_face = caneta, pincel, caneta_face
        grupo.item.canetas(caneta, caneta_face)
    return True


def em_dia(cena, juntar: bool = True, indice: dict | None = None, escala: float | None = None) -> None:
    """Refaz as lajes marcadas. `indice`: id → posições na lista de figuras (a ordem da planta, a da pilha da cena).
    `escala` (px/m da vista): a laje em que cubetas vizinhas dividiriam pixel nesse zoom fica solta (cada cubeta se
    pinta sozinha, como antes). `juntar` False (plotagem): solta tudo."""
    est = estado(cena)
    if est is None:
        return
    if not juntar:
        for laje in list(est.grupos):
            _tirar_grupo(cena, est, laje)
        est.sujas.clear()
        est.longe.clear()
        return
    if not est.sujas:
        return
    sujas, est.sujas = est.sujas, set()
    fim = (1 << 62,)
    for laje in sujas:
        est.longe.discard(laje)
        membros = est.membros.get(laje)
        if not membros:
            itens = []
            est.folgas.pop(laje, None)
        elif indice is not None:
            itens = [membros[k] for k in sorted(membros, key=lambda k: (indice.get(k) or fim)[0])]
        else:
            itens = list(membros.values())
        grupo = est.grupos.get(laje)
        if (grupo is not None and itens and _mesmas(grupo, itens) and _perto(grupo.item._folga, escala)
                and _canetas_em_dia(grupo, itens)):
            continue
        if grupo is not None:
            _tirar_grupo(cena, est, laje)
        if len(itens) < 2:
            continue
        achado = _juntavel(itens)
        if achado is None:
            continue
        folga = _folga(est, laje, itens)
        if not _perto(folga, escala):
            est.longe.add(laje)
            continue
        est.grupos[laje] = _juntar(cena, laje, itens, achado, folga)
    est.sujas.clear()        # o que `_tirar_grupo` marcou já foi refeito


def _perto(folga: float, escala: float | None) -> bool:
    """Nesse zoom, cubetas vizinhas não dividem pixel (o item da laje pinta pelos caminhos juntos)."""
    return escala is None or folga * escala >= PIXELS_SEM_TOQUE


def na_escala(cena, escala: float) -> bool:
    """O zoom mudou: marca as lajes juntas que passam a dividir pixel e as soltas pelo zoom que deixam de dividir.
    True se alguma foi marcada (falta o `em_dia`)."""
    est = estado(cena)
    if est is None:
        return False
    for laje, grupo in est.grupos.items():
        if not _perto(grupo.item._folga, escala):
            est.sujas.add(laje)
    for laje in est.longe:
        guardada = est.folgas.get(laje)
        if guardada is not None and _perto(guardada[1], escala):
            est.sujas.add(laje)
    return bool(est.sujas)


def _tirar_grupo(cena, est: EstadoCubetas, laje: str) -> None:
    grupo = est.grupos.pop(laje)
    _soltar(grupo.membros)
    if grupo.item.scene() is cena:
        cena.removeItem(grupo.item)

