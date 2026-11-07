"""Corte esquemático do edifício na janela Edifício e pavimentos (pedido do Eng. Rodrigo, 07/11/2026).

Como o corte esquemático do TQS: um andar por ocorrência (com repetições), nome e número de
cada um, níveis à direita, o pavimento em edição hachurado em cinza claro, o terreno e a fundação
desenhada conforme o tipo do edifício (blocos sobre estacas ou sapatas). É um esquema de dados,
não um desenho do modelo: não mostra resultado de engenharia.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from estructo.modelo import TIPOS_FUNDACAO, Edificio
from estructo.unidades import formatar_numero
from estructo_ui.tema import CORES

MARGEM = 8.0
LARGURA_COTAS = 64.0      # coluna dos níveis, à direita
ALTURA_TITULO = 18.0
FRACAO_FUNDACAO = 0.16    # parte de baixo reservada ao terreno e à fundação


@dataclass(frozen=True)
class Andar:
    nome: str
    numero: int              # 0 = o mais baixo, como no corte do TQS
    pavimento_id: str
    cota: float
    altura: float
    retangulo: QRectF
    destacado: bool


@dataclass(frozen=True)
class PecaFundacao:
    tipo: str                # "bloco", "estaca" ou "sapata"
    retangulo: QRectF


@dataclass(frozen=True)
class Geometria:
    andares: list[Andar]
    pecas: list[PecaFundacao]
    terreno: QRectF
    y_terreno: float
    x0: float
    x1: float


def geometria(edificio: Edificio, largura: float, altura: float, pavimento_em_edicao: str | None) -> Geometria:
    """Posições (em pixels) de cada andar e de cada peça de fundação numa área largura × altura."""
    instancias = edificio.instancias()
    x0, x1 = MARGEM + 4, max(largura - LARGURA_COTAS - MARGEM, MARGEM + 40)
    topo_px = MARGEM + ALTURA_TITULO
    base_px = altura - MARGEM - max(altura * FRACAO_FUNDACAO, 30.0)
    if not instancias:
        terreno = QRectF(x0 - 4, base_px, x1 - x0 + 8, altura - MARGEM - base_px)
        return Geometria([], [], terreno, base_px, x0, x1)
    baixo = instancias[0].cota
    alto = max(i.cota + i.altura for i in instancias)
    escala = (base_px - topo_px) / max(alto - baixo, 1e-9)
    andares = []
    for numero, inst in enumerate(instancias):
        y_piso = base_px - (inst.cota - baixo) * escala
        y_teto = base_px - (inst.cota + inst.altura - baixo) * escala
        andares.append(Andar(inst.nome, numero, inst.pavimento_id, inst.cota, inst.altura,
                             QRectF(x0, y_teto, x1 - x0, y_piso - y_teto),
                             inst.pavimento_id == pavimento_em_edicao))
    # terreno na cota 0,00 quando ela está dentro do edifício; senão, no piso mais baixo
    y_terreno = base_px - (0.0 - baixo) * escala if baixo <= 0.0 <= alto else base_px
    terreno = QRectF(x0 - 4, y_terreno, x1 - x0 + 8, altura - MARGEM - y_terreno)
    pecas = _fundacao(edificio.fundacao, x0, x1, base_px, altura - MARGEM)
    return Geometria(andares, pecas, terreno, y_terreno, x0, x1)


def _fundacao(tipo: str, x0: float, x1: float, y_base: float, y_fundo: float) -> list[PecaFundacao]:
    """Uma peça sob cada pilar de extremidade e sob o central (esquema, sem dimensão real)."""
    folga = y_fundo - y_base
    pecas = []
    for x in (x0 + 6, (x0 + x1) / 2, x1 - 6):
        if tipo == TIPOS_FUNDACAO[1]:     # sapatas: base larga e baixa, com o colarinho
            largura, alt = 34.0, max(folga * 0.25, 6.0)
            pecas.append(PecaFundacao("sapata", QRectF(x - largura / 2, y_base + folga * 0.35, largura, alt)))
        else:                             # blocos sobre estacas
            largura, alt = 26.0, max(folga * 0.22, 6.0)
            bloco = QRectF(x - largura / 2, y_base + 2, largura, alt)
            pecas.append(PecaFundacao("bloco", bloco))
            for dx in (-7.0, 7.0):
                pecas.append(PecaFundacao("estaca", QRectF(x + dx - 2, bloco.bottom(), 4, y_fundo - bloco.bottom())))
    return pecas


class CorteEsquematico(QWidget):
    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("corteEsquematico")
        self.setMinimumSize(200, 220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.edificio: Edificio | None = None
        self.pavimento_em_edicao: str | None = None

    def mostrar(self, edificio: Edificio, pavimento_em_edicao: str | None) -> None:
        self.edificio, self.pavimento_em_edicao = edificio, pavimento_em_edicao
        self.update()

    def geometria(self) -> Geometria | None:
        if self.edificio is None:
            return None
        return geometria(self.edificio, self.width(), self.height(), self.pavimento_em_edicao)

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        fonte = QFont(self.font())
        fonte.setPointSizeF(max(fonte.pointSizeF() - 1.5, 6.5))
        p.setFont(fonte)
        linha = QPen(QColor(CORES.texto), 1.0)
        p.setPen(linha)
        p.drawText(QRectF(0, MARGEM - 2, self.width(), ALTURA_TITULO), Qt.AlignmentFlag.AlignHCenter,
                   "Corte esquemático")
        g = self.geometria()
        if g is None:
            p.end()
            return
        # terreno (hachura de solo) e fundação
        p.fillRect(g.terreno, QBrush(QColor(CORES.borda_forte), Qt.BrushStyle.BDiagPattern))
        p.drawLine(QPointF(g.terreno.left(), g.y_terreno), QPointF(g.terreno.right(), g.y_terreno))
        for peca in g.pecas:
            p.fillRect(peca.retangulo, QColor(CORES.fundo_vista))
            p.drawRect(peca.retangulo)
        if g.pecas and g.andares:
            # pilares descendo do piso mais baixo até a fundação
            y_piso = g.andares[0].retangulo.bottom()
            for peca in g.pecas:
                if peca.tipo in ("bloco", "sapata"):
                    x = peca.retangulo.center().x()
                    p.drawLine(QPointF(x - 2, y_piso), QPointF(x - 2, peca.retangulo.top()))
                    p.drawLine(QPointF(x + 2, y_piso), QPointF(x + 2, peca.retangulo.top()))
        # andares, de baixo para cima; rótulos sem sobreposição (o pavimento em edição sempre aparece)
        altura_texto = p.fontMetrics().height()
        hachura = QColor(CORES.hachura_corte)
        for a in g.andares:
            r = a.retangulo
            p.fillRect(r, QColor(CORES.fundo_vista))
            if a.destacado:
                p.fillRect(r, QColor(CORES.hachura_corte_fundo))
                p.fillRect(r, QBrush(hachura, Qt.BrushStyle.BDiagPattern))
            p.setPen(linha)
            p.drawRect(r)
            if r.height() >= 8:      # janelas laterais, como no corte do TQS
                larg = r.width() * 0.2
                for x in (r.left() + 4, r.right() - 4 - larg):
                    p.drawRect(QRectF(x, r.top() + 3, larg, r.height() - 6))
        ordem = sorted(g.andares, key=lambda a: (not a.destacado, a.numero))   # destacados primeiro
        ocupados: list[float] = []
        for a in ordem:
            r = a.retangulo
            y = r.bottom()
            if any(abs(y - o) < altura_texto for o in ocupados):
                continue
            ocupados.append(y)
            texto = QRectF(r.left() + r.width() * 0.2 + 10, y - altura_texto, r.width() * 0.6 - 20, altura_texto)
            p.drawText(texto, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, a.nome.upper())
            p.drawText(texto, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(a.numero))
            p.drawLine(QPointF(g.x1 + 4, y), QPointF(g.x1 + 14, y))
            sinal = "+" if a.cota >= 0 else ""
            p.drawText(QRectF(g.x1 + 16, y - altura_texto / 2, LARGURA_COTAS - 16, altura_texto),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       f"{sinal}{formatar_numero(a.cota, 2)}")
        if g.andares:   # nível do topo
            topo = g.andares[-1]
            y = topo.retangulo.top()
            p.drawLine(QPointF(g.x1 + 4, y), QPointF(g.x1 + 14, y))
            if not any(abs(y - o) < altura_texto for o in ocupados):
                p.drawText(QRectF(g.x1 + 16, y - altura_texto / 2, LARGURA_COTAS - 16, altura_texto),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           f"+{formatar_numero(topo.cota + topo.altura, 2)}")
            p.drawLine(QPointF(g.x1 + 9, y), QPointF(g.x1 + 9, g.andares[0].retangulo.bottom()))
        p.end()
