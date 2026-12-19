"""Itens da cena do Qt em traços e triângulos para a placa de vídeo (M1c, ADR-0018, protótipo de 12/12/2026).

Converte os itens de uma `QGraphicsScene` em dois blocos de números que a placa desenha sem voltar ao Python:

- traços: um registro por segmento de reta, com as duas pontas em coordenadas da cena, cor, espessura (pixel da tela
  na caneta cosmética, unidade da cena na outra), distância desde o começo do trecho (para o tracejado), padrão do
  tracejado e a ordem do item (profundidade);
- preenchimentos: triângulos com cor, padrão do pincel e a ordem do item.

O caminho de cada item sai do Qt serializado (`QDataStream`) e é lido de uma vez pelo numpy: o laço em Python fica
só em pegar caneta, pincel, transformação e caminho de cada item (~10 µs por item). As curvas (círculos, arcos) viram
`PASSOS_CURVA` segmentos por trecho de Bézier. O preenchimento segue a regra par-ímpar do `QPainterPath` (a padrão
do Qt) e é triangulado pelo GEOS (`shapely.constrained_delaunay_triangles`, já dependência do projeto).

Só o que a placa sabe desenhar igual ao Qt entra aqui; o resto (texto que não é Romans, imagem, item que ignora a
transformação, pincel com gradiente, item com efeito ou recorte) fica com o Qt, pintado por cima (`tipo_do_item`).
Este módulo não usa OpenGL: dá para testar sem placa.
"""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QByteArray, QDataStream, QIODevice, QLineF, QPointF, Qt
from PySide6.QtGui import QPainterPath, QPolygonF
from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem,
                               QGraphicsPolygonItem, QGraphicsRectItem)

from estructo_ui.desenho2d.texto_romans import eh_tracos_do_texto

PASSOS_CURVA = 12            # segmentos por trecho de Bézier (um quarto de círculo): 7,5° por segmento

# registro de um traço (segmento) e de um vértice de preenchimento, como vão para a placa
TRACO = np.dtype([("p0", "<f4", 2), ("p1", "<f4", 2), ("cor", "u1", 4), ("par", "<f4", 4), ("tr0", "<f4", 4),
                  ("tr1", "<f4", 4), ("qm", "<f4", 4)])
# par = (espessura, sinais: 1 cosmética + 2 ponta estendida, distância no início, profundidade)
# tr0/tr1 = tracejado (até 8 comprimentos em espessuras da caneta, em 1/64 como o Qt; zeros = linha cheia)
# qm = (IU.F77) para o tracejado da caneta fina como o QCosmeticStroker: soma, no subcaminho, dos segmentos anteriores
# medidos no eixo maior (max(|dx|, |dy|), na cena), sinais (1 primeiro e 2 último segmento de subcaminho aberto: as
# pontas; 4 segmento depois do primeiro de subcaminho aberto: a ponta do começo já passou), 0, 0
VERTICE = np.dtype([("p", "<f4", 2), ("z", "<f4"), ("padrao", "<f4"), ("cor", "u1", 4)])

_ELEMENTO = np.dtype([("t", "<i4"), ("x", "<f8"), ("y", "<f8")])

# padrões do pincel do Qt que a placa repete (o mesmo nome; o desenho de 8 pixels de período fica no sombreador)
PADROES = {
    Qt.BrushStyle.SolidPattern: 0.0,
    Qt.BrushStyle.HorPattern: 1.0,
    Qt.BrushStyle.VerPattern: 2.0,
    Qt.BrushStyle.CrossPattern: 3.0,
    Qt.BrushStyle.BDiagPattern: 4.0,
    Qt.BrushStyle.FDiagPattern: 5.0,
    Qt.BrushStyle.DiagCrossPattern: 6.0,
}
# padrões pontilhados (Dense1..7): a placa pinta cheio com a cor mais clara, na fração de tinta do padrão do Qt
DENSOS = {
    Qt.BrushStyle.Dense1Pattern: 0.94, Qt.BrushStyle.Dense2Pattern: 0.88, Qt.BrushStyle.Dense3Pattern: 0.63,
    Qt.BrushStyle.Dense4Pattern: 0.5, Qt.BrushStyle.Dense5Pattern: 0.37, Qt.BrushStyle.Dense6Pattern: 0.12,
    Qt.BrushStyle.Dense7Pattern: 0.06,
}
TRACEJADOS = {
    Qt.PenStyle.DashLine: (4.0, 2.0),
    Qt.PenStyle.DotLine: (1.0, 2.0),
    Qt.PenStyle.DashDotLine: (4.0, 2.0, 1.0, 2.0),
    Qt.PenStyle.DashDotDotLine: (4.0, 2.0, 1.0, 2.0, 1.0, 2.0),
}

# o que nunca vai para a placa (marcas do comando em andamento, de vida curta): fica com o Qt, por cima
DADOS_TRANSITORIOS = frozenset({"brilho", "previa", "previa_faixa", "grip", "caixa_selecao", "linha_erro", "leitura",
                                "previa_ia", "previa_ia_apagados", "marcador_snap", "realce_trecho"})
Z_TRANSITORIO = 9.0          # Z_MARCADOR − 1 da planta: marcadores, grips e prévias ficam com o Qt

PLACA, QT, NADA = "placa", "qt", "nada"


def _texto_romans(item) -> bool:
    romans = getattr(item, "_romans", None)
    return romans is not None and hasattr(item, "_tracos") and romans()


_F = QGraphicsItem.GraphicsItemFlag
_SEM_CONTEUDO = _F.ItemHasNoContents.value
_FICA_COM_QT = (_F.ItemIgnoresTransformations | _F.ItemClipsToShape).value
_RECORTA_FILHOS = _F.ItemClipsChildrenToShape.value
_FORMAS = (QGraphicsPathItem, QGraphicsRectItem, QGraphicsPolygonItem, QGraphicsLineItem)
_PINCEIS = frozenset([Qt.BrushStyle.NoBrush, *PADROES, *DENSOS])


def tipo_do_item(item) -> str:
    """PLACA (a placa desenha), QT (o Qt pinta por cima, como hoje) ou NADA (escondido ou sem desenho).
    Os sinais do item são lidos como inteiros: as operações dos enums do PySide custavam ~25 µs por item."""
    if not item.isVisible() or eh_tracos_do_texto(item):
        return NADA                          # IU.F138: o filho que pinta o texto na tela do Qt; a placa pinta o texto
    f = item.flags().value
    if f & _SEM_CONTEUDO and getattr(item, "_item_dos_tracos", None) is None:
        return NADA
    if (f & _FICA_COM_QT or item.zValue() >= Z_TRANSITORIO or item.data(1) in DADOS_TRANSITORIOS
            or item.graphicsEffect() is not None):
        return QT
    pai = item.parentItem()
    while pai is not None:                   # recorte pelo pai: o Qt
        if pai.flags().value & _RECORTA_FILHOS:
            return QT
        pai = pai.parentItem()
    if isinstance(item, _FORMAS):
        return PLACA if item.brush().style() in _PINCEIS else QT
    if _texto_romans(item):
        return PLACA
    if isinstance(item, QGraphicsEllipseItem):
        cheio = item.spanAngle() in (5760, -5760)
        return PLACA if cheio and item.brush().style() in _PINCEIS else QT
    if type(item).__name__ == "QGraphicsItemGroup":
        return NADA
    return QT


def caminho_do_item(item) -> tuple[QPainterPath, bool]:
    """O caminho que o item traça, nas coordenadas do item, e se o traço fecha (polígono)."""
    if isinstance(item, QGraphicsPathItem):
        return item.path(), False
    if isinstance(item, QGraphicsRectItem):
        c = QPainterPath()
        c.addRect(item.rect())
        return c, True
    if isinstance(item, QGraphicsEllipseItem):
        c = QPainterPath()
        c.addEllipse(item.rect())
        return c, True
    if isinstance(item, QGraphicsPolygonItem):
        c = QPainterPath()
        c.addPolygon(item.polygon())
        c.closeSubpath()
        c.setFillRule(item.fillRule())
        return c, True
    if isinstance(item, QGraphicsLineItem):
        linha: QLineF = item.line()
        c = QPainterPath(linha.p1())
        c.lineTo(linha.p2())
        return c, False
    return QPainterPath(), False


def caminho_do_texto(item) -> QPainterPath:
    """Os traços Romans do `TextoCad`, como caminho aberto (guardado no item pelos mesmos dados dos traços)."""
    cap, base, alt = item._medidas()
    tracos = item._tracos(cap, base, alt)
    guardado = getattr(item, "_caminho_placa", None)
    if guardado is not None and guardado[0] is tracos:
        return guardado[1]
    c = QPainterPath()
    for poligono in tracos:
        c.addPolygon(QPolygonF(poligono))
    item._caminho_placa = (tracos, c)
    return c


def caneta_do_texto(item) -> tuple:
    """(cor, espessura, cosmética) do traço do `TextoCad`, como o `paint` dele."""
    cap, _base, _alt = item._medidas()
    cor = item.brush().color()
    if item.espessura_papel is not None:
        esp, alt_mm = item.espessura_papel
        return cor, cap * esp / alt_mm, False
    return cor, 1.0, True


class _Lote:
    """Itens juntados para uma leitura só pelo numpy. Cada caminho é serializado no seu próprio `QByteArray`
    (escrever todos num fluxo só faz o buffer crescer aos pedaços: 750 ms contra 23 ms no pavimento da OBRA-7)."""

    _ESCRITA = QIODevice.OpenModeFlag.WriteOnly
    _LITTLE = QDataStream.ByteOrder.LittleEndian

    def __init__(self) -> None:
        self.pedacos: list[bytes] = []
        self.matrizes: list[tuple] = []
        self.tracos: list[tuple] = []        # por item: None ou (cor rgba, espessura, sinais, tracejado, fechado)
        self.preenchimentos: list[tuple] = []  # por item: None ou (cor rgba, padrão, regra par-ímpar)
        self.donos: list = []

    @property
    def fins(self) -> list:
        return self.pedacos

    def desfazer_ultimo(self) -> None:
        for lista in (self.pedacos, self.matrizes, self.tracos, self.preenchimentos, self.donos):
            lista.pop()

    def juntar(self, dono, caminho: QPainterPath, matriz, traco, preenchimento) -> None:
        dados = QByteArray()
        fluxo = QDataStream(dados, self._ESCRITA)
        fluxo.setByteOrder(self._LITTLE)
        fluxo << caminho
        self.pedacos.append(dados.data())
        self.matrizes.append(matriz)
        self.tracos.append(traco)
        self.preenchimentos.append(preenchimento)
        self.donos.append(dono)


def _rgba(cor, opacidade: float = 1.0) -> tuple[int, int, int, int]:
    return cor.red(), cor.green(), cor.blue(), int(round(cor.alpha() * opacidade))


def _tracejado(caneta) -> tuple[float, ...]:
    estilo = caneta.style()
    if estilo == Qt.PenStyle.SolidLine:
        return ()
    if estilo == Qt.PenStyle.CustomDashLine:
        return tuple(float(v) for v in caneta.dashPattern())[:8]
    return TRACEJADOS.get(estilo, ())


# posição, na assinatura, do que só muda o traço (cor, espessura, tracejado): a caneta da forma, a cor do texto Romans
_CANETA_DA_FORMA = 4
_COR_DO_TEXTO = 6


def _so_o_traco(antes: tuple, agora: tuple, posicao: int) -> bool:
    return (len(antes) == len(agora) and antes[:posicao] == agora[:posicao]
            and antes[posicao + 1:] == agora[posicao + 1:])


def _desenha(caneta) -> bool:
    return caneta.style() != Qt.PenStyle.NoPen and caneta.color().alpha() > 0


def ler_item(lote: _Lote, item, dono, antes: tuple | None = None, so_traco: dict | None = None) -> tuple[str, tuple]:
    """Lê o item uma vez só: devolve (tipo, assinatura) e, se for da placa, põe o caminho no lote.

    A assinatura junta o que, se mudar, muda o desenho do item (tipo, Z, opacidade, transformação, caneta, pincel,
    caminho ou texto): a `CenaNaPlaca` compara a de antes com a de agora nos itens das regiões que mudaram.
    IU.F73 (13/12/2026): com `so_traco`, o item que só mudou a caneta (seleção, tracejado refeito pelo zoom) não vai
    para o lote: `so_traco[dono]` recebe o traço novo (cor, espessura, sinais, tracejado, fechado), e a `CenaNaPlaca`
    troca esses campos nos registros que já tem, sem ler o caminho de novo."""
    tipo = tipo_do_item(item)
    t = item.sceneTransform()
    matriz = (t.m11(), t.m12(), t.m21(), t.m22(), t.m31(), t.m32())
    opacidade = item.effectiveOpacity()
    base = (tipo, item.zValue(), opacidade, matriz)
    if tipo != PLACA:
        return tipo, base
    escala_item = math.sqrt(abs(matriz[0] * matriz[3] - matriz[1] * matriz[2])) or 1.0
    if _texto_romans(item):
        cor, esp, cosm = caneta_do_texto(item)
        assinatura = base + (item.text(), item.font().toString(), cor.rgba(), item.espessura_papel,
                             getattr(item, "centrar_linhas", False))
        if assinatura == antes:
            return tipo, assinatura
        traco = (_rgba(cor, opacidade), esp if cosm else esp * escala_item, 1.0 if cosm else 0.0, (), False)
        if so_traco is not None and antes is not None and _so_o_traco(antes, assinatura, _COR_DO_TEXTO):
            so_traco[dono] = traco
            return tipo, assinatura
        lote.juntar(dono, caminho_do_texto(item), matriz, traco, None)
        return tipo, assinatura
    caminho, fechado = caminho_do_item(item)
    caneta = item.pen()
    pincel = item.brush()
    estilo = pincel.style()
    cor_pincel = pincel.color()
    assinatura = base + (caneta, estilo, cor_pincel.rgba(), caminho)
    if assinatura == antes:
        return tipo, assinatura
    traco = None
    if _desenha(caneta):
        larg = caneta.widthF()
        cosm = caneta.isCosmetic() or larg == 0.0
        esp = (larg or 1.0) if cosm else larg * escala_item
        pontas = caneta.capStyle() != Qt.PenCapStyle.FlatCap
        traco = (_rgba(caneta.color(), opacidade), esp, (1.0 if cosm else 0.0) + (2.0 if pontas else 0.0),
                 _tracejado(caneta), fechado)
    if (traco is not None and so_traco is not None and antes is not None
            and _so_o_traco(antes, assinatura, _CANETA_DA_FORMA) and _desenha(antes[_CANETA_DA_FORMA])):
        so_traco[dono] = traco                  # os registros do traço já existem: só os campos da caneta mudam
        return tipo, assinatura
    preenchimento = None
    if estilo != Qt.BrushStyle.NoBrush and cor_pincel.alpha() > 0:
        if estilo in DENSOS:
            preenchimento = (_rgba(cor_pincel, opacidade * DENSOS[estilo]), 0.0)
        else:
            preenchimento = (_rgba(cor_pincel, opacidade), PADROES[estilo])
        preenchimento = preenchimento + (caminho.fillRule() == Qt.FillRule.OddEvenFill,)
    if traco is not None or preenchimento is not None:
        lote.juntar(dono, caminho, matriz, traco, preenchimento)
    return tipo, assinatura


def _ler_elementos(lote: _Lote):
    """(tipo, x, y, índice do item) de todos os elementos dos caminhos, já na cena."""
    tamanhos = np.fromiter((len(p) for p in lote.pedacos), dtype=np.int64, count=len(lote.pedacos))
    bruto = np.frombuffer(b"".join(lote.pedacos), dtype=np.uint8)
    fins = np.cumsum(tamanhos)
    inicios = fins - tamanhos
    n = np.where(tamanhos > 4, (tamanhos - 12) // 20, 0)
    total = int(n.sum())
    if total == 0:
        return np.zeros(0, np.int32), np.zeros((0, 2)), np.zeros(0, np.int64)
    dono = np.repeat(np.arange(len(n)), n)
    dentro = np.arange(total) - np.repeat(np.cumsum(n) - n, n)
    pos = np.repeat(inicios + 4, n) + 20 * dentro
    linhas = bruto[pos[:, None] + np.arange(20)].copy().view(_ELEMENTO).reshape(-1)
    m = np.asarray(lote.matrizes, dtype=np.float64)[dono]
    x, y = linhas["x"], linhas["y"]
    xy = np.column_stack((m[:, 0] * x + m[:, 2] * y + m[:, 4], m[:, 1] * x + m[:, 3] * y + m[:, 5]))
    return linhas["t"], xy, dono


def _achatar(tipos, xy, dono):
    """Troca cada Bézier cúbica (CurveTo + 2 CurveToData) por PASSOS_CURVA pontos. Devolve pontos, dono e trecho."""
    curva = np.flatnonzero(tipos == 2)
    if len(curva) == 0:
        trecho = np.cumsum(tipos == 0) - 1
        return xy, dono, trecho
    conta = np.where(tipos == 3, 0, 1)
    conta[curva] = PASSOS_CURVA
    saida = np.repeat(np.arange(len(tipos)), conta)
    pontos = xy[saida].copy()
    trecho = (np.cumsum(tipos == 0) - 1)[saida]
    donos = dono[saida]
    # para cada curva: P0 = ponto anterior, P1 = c1 (CurveTo), P2 = c2, P3 = fim
    inicio_saida = np.cumsum(conta) - conta
    s = np.arange(1, PASSOS_CURVA + 1) / PASSOS_CURVA
    b0, b1, b2, b3 = (1 - s) ** 3, 3 * s * (1 - s) ** 2, 3 * s ** 2 * (1 - s), s ** 3
    p0, p1, p2, p3 = xy[curva - 1], xy[curva], xy[curva + 1], xy[curva + 2]
    amostras = (b0[None, :, None] * p0[:, None] + b1[None, :, None] * p1[:, None]
                + b2[None, :, None] * p2[:, None] + b3[None, :, None] * p3[:, None])
    destino = inicio_saida[curva][:, None] + np.arange(PASSOS_CURVA)
    pontos[destino.reshape(-1)] = amostras.reshape(-1, 2)
    return pontos, donos, trecho


def campos_do_traco(tracos: list) -> tuple:
    """(cor, espessura, sinais, tracejado 8) em arrays, um por traço (None vira zeros), como `_segmentos` os grava."""
    cores = np.array([t[0] if t is not None else (0, 0, 0, 0) for t in tracos], dtype=np.uint8).reshape(-1, 4)
    esp = np.array([t[1] if t is not None else 0.0 for t in tracos], dtype=np.float32)
    sinais = np.array([t[2] if t is not None else 0.0 for t in tracos], dtype=np.float32)
    tracejado = np.zeros((len(tracos), 8), np.float32)
    for k, t in enumerate(tracos):
        if t is not None and t[3]:
            # IU.F77: o Qt guarda o padrão em 1/64 (qcosmeticstroker.cpp: qBound(1, int(v * 64), 65536))
            tracejado[k, :len(t[3])] = [max(1, min(65536, int(v * 64))) / 64 for v in t[3]]
    return cores, esp, sinais, tracejado


def _segmentos(pontos, donos, trecho, lote: _Lote, ordem_z):
    com_traco = np.array([t is not None for t in lote.tracos], dtype=bool)
    mesmo = (trecho[1:] == trecho[:-1]) & (donos[1:] == donos[:-1])
    i = np.flatnonzero(mesmo & com_traco[donos[:-1]])
    # polígonos (retângulo, elipse, polígono) fecham o último trecho; o QPainterPath fechado já traz a volta
    extras = []
    fechados = [k for k, t in enumerate(lote.tracos) if t is not None and t[4]]
    if fechados:
        f = np.zeros(len(lote.tracos), bool)
        f[fechados] = True
        ultimo = np.flatnonzero(np.r_[~mesmo, True] & f[donos])
        primeiro = np.flatnonzero(np.r_[True, ~mesmo] & f[donos])
        a, b = pontos[ultimo], pontos[primeiro]
        abre = np.any(np.abs(a - b) > 1e-12, axis=1)
        extras = (ultimo[abre], primeiro[abre])
    p0 = pontos[i]
    p1 = pontos[i + 1]
    d = donos[i]
    tr = trecho[i]
    if len(extras) and len(extras[0]):
        p0 = np.vstack((p0, pontos[extras[0]]))
        p1 = np.vstack((p1, pontos[extras[1]]))
        d = np.concatenate((d, donos[extras[0]]))
        tr = np.concatenate((tr, trecho[extras[0]]))
        ordem = np.lexsort((np.arange(len(d)), tr))
        p0, p1, d, tr = p0[ordem], p1[ordem], d[ordem], tr[ordem]
    reg = np.zeros(len(d), TRACO)
    if len(d) == 0:
        return reg, d
    reg["p0"] = p0
    reg["p1"] = p1
    comp = np.hypot(*(p1 - p0).T)
    acum = np.cumsum(comp) - comp
    novo = np.r_[True, tr[1:] != tr[:-1]]
    base = np.maximum.accumulate(np.where(novo, acum, 0.0))
    dist = acum - base
    # IU.F77: o mesmo no eixo maior, e as pontas dos subcaminhos abertos (o QCosmeticStroker conta assim)
    maior = np.abs(p1 - p0).max(axis=1)
    acum_m = np.cumsum(maior) - maior
    base_m = np.maximum.accumulate(np.where(novo, acum_m, 0.0))
    grupo = np.cumsum(novo) - 1
    ultimo = np.r_[tr[1:] != tr[:-1], True]
    ini = p0[np.flatnonzero(novo)][grupo]
    fim = p1[np.flatnonzero(ultimo)][grupo]
    fechado_item = np.array([t is not None and bool(t[4]) for t in lote.tracos], dtype=bool)[d]
    aberto = ~(np.all(ini == fim, axis=1) | fechado_item)
    reg["qm"][:, 0] = acum_m - base_m
    reg["qm"][:, 1] = aberto * (novo * 1.0 + ultimo * 2.0 + (~novo) * 4.0)
    cores, esp, sinais, tracejado = campos_do_traco(lote.tracos)
    reg["cor"] = cores[d]
    reg["par"][:, 0] = esp[d]
    reg["par"][:, 1] = sinais[d]
    reg["par"][:, 2] = dist
    reg["par"][:, 3] = ordem_z[d]
    reg["tr0"] = tracejado[d, :4]
    reg["tr1"] = tracejado[d, 4:]
    return reg, d


def _triangulos(pontos, donos, trecho, lote: _Lote, ordem_z):
    import shapely

    com = [k for k, p in enumerate(lote.preenchimentos) if p is not None]
    if not com:
        return np.zeros(0, VERTICE), np.zeros(0, np.int64)
    marca = np.zeros(len(lote.preenchimentos), bool)
    marca[com] = True
    sel = marca[donos]
    if not sel.any():
        return np.zeros(0, VERTICE), np.zeros(0, np.int64)
    p, d, tr = pontos[sel], donos[sel], trecho[sel]
    cortes = np.flatnonzero(np.r_[True, tr[1:] != tr[:-1], True])
    aneis_por_item: dict[int, list] = {}
    for a, b in zip(cortes[:-1], cortes[1:]):
        if b - a >= 3:
            aneis_por_item.setdefault(int(d[a]), []).append(p[a:b])
    simples_k, simples_g, compostos = [], [], []
    for k, aneis in aneis_por_item.items():
        if len(aneis) == 1:
            simples_k.append(k)
            simples_g.append(aneis[0])
        else:
            compostos.append((k, aneis))
    geoms, quem = [], []
    if simples_g:
        polis = shapely.polygons([shapely.linearrings(a) for a in simples_g])
        geoms.extend(polis)
        quem.extend(simples_k)
    for k, aneis in compostos:
        polis = shapely.polygons([shapely.linearrings(a) for a in aneis])
        polis = shapely.make_valid(polis)
        if lote.preenchimentos[k][2]:
            g = polis[0]
            for outro in polis[1:]:
                g = shapely.symmetric_difference(g, outro)
        else:
            g = shapely.union_all(polis)
        geoms.append(g)
        quem.append(k)
    geoms = np.asarray(geoms, dtype=object)
    invalidos = ~shapely.is_valid(geoms)
    if invalidos.any():
        geoms[invalidos] = shapely.make_valid(geoms[invalidos])
    tri = shapely.constrained_delaunay_triangles(geoms)
    coords, indice = shapely.get_coordinates(tri, return_index=True)
    if len(coords) == 0:
        return np.zeros(0, VERTICE), np.zeros(0, np.int64)
    # cada triângulo tem 4 coordenadas (anel fechado): fica com as 3 primeiras
    coords = coords.reshape(-1, 4, 2)[:, :3].reshape(-1, 2)
    item_do_vert = np.asarray(quem)[indice.reshape(-1, 4)[:, :3].reshape(-1)]
    reg = np.zeros(len(coords), VERTICE)
    reg["p"] = coords
    reg["z"] = ordem_z[item_do_vert]
    reg["padrao"] = np.array([lote.preenchimentos[k][1] if lote.preenchimentos[k] else 0.0
                              for k in range(len(lote.preenchimentos))], np.float32)[item_do_vert]
    cores = np.array([q[0] if q is not None else (0, 0, 0, 0) for q in lote.preenchimentos], dtype=np.uint8)
    reg["cor"] = cores[item_do_vert]
    return reg, item_do_vert


def montar(lote: _Lote, origem: tuple[float, float] = (0.0, 0.0), medidas: dict | None = None):
    """(traços, dono de cada traço, vértices dos preenchimentos, dono de cada vértice), donos = índice no lote.

    As coordenadas vão para a placa em float32 RELATIVAS à `origem` (perto do desenho): com a obra longe da origem
    (coordenadas de topografia) o float32 perderia a precisão; relativo ao centro, 100 m dão ~10 µm."""
    if not lote.fins:
        return np.zeros(0, TRACO), np.zeros(0, np.int64), np.zeros(0, VERTICE), np.zeros(0, np.int64)
    import time
    t0 = time.perf_counter()
    tipos, xy, dono = _ler_elementos(lote)
    xy = xy - np.asarray(origem, dtype=np.float64)
    pontos, donos, trecho = _achatar(tipos, xy, dono)
    ordem_z = np.zeros(len(lote.fins), dtype=np.float32)        # a profundidade é posta pela CenaNaPlaca
    t1 = time.perf_counter()
    tracos, d_tr = _segmentos(pontos, donos, trecho, lote, ordem_z)
    t2 = time.perf_counter()
    vertices, d_v = _triangulos(pontos, donos, trecho, lote, ordem_z)
    t3 = time.perf_counter()
    if medidas is not None:
        medidas.update(ler_caminhos_ms=(t1 - t0) * 1000, segmentos_ms=(t2 - t1) * 1000, triangulos_ms=(t3 - t2) * 1000)
    return tracos, d_tr, vertices, d_v


def novo_lote() -> _Lote:
    return _Lote()


__all__ = ["TRACO", "VERTICE", "PLACA", "QT", "NADA", "tipo_do_item", "ler_item", "montar", "novo_lote",
           "caminho_do_item", "caminho_do_texto", "QPointF"]
