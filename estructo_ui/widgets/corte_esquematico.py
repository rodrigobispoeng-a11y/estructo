"""Corte esquemático do edifício (C.9.2): componente isolado.

Recebe uma lista de `NivelCorte` (título, cota, altura, selecionado) e desenha com um *estilo de
desenho* trocável. O estilo atual, `EstiloCorteProvisorio`, é PROVISÓRIO: o Eng. Rodrigo
fornecerá depois o desenho-modelo padrão (que recebe os títulos dos pavimentos e as cotas); ele
entra como outro estilo, via `CorteEsquematico.definir_estilo`, sem mexer na janela.
O estilo provisório só desenha níveis, títulos e cotas (e o destaque da seleção); nada mais.

Escala vertical real (m → px); largura sem escala. Cores só dos tokens do tema.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Protocol, Sequence

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QFrame, QGroupBox, QHBoxLayout, QLabel, QScrollArea, QToolButton, QVBoxLayout, QWidget

from estructo import unidades as u
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone

AVISO_PROVISORIO = "representação provisória (aguarda o desenho-modelo do Eng. Rodrigo)"


@dataclass(frozen=True)
class NivelCorte:
    """Um nível desenhado: uma ocorrência de pavimento (repetições já expandidas)."""
    chave: str            # devolvida no clique (ex.: id do pavimento)
    titulo: str
    cota: float           # m (unidade interna, ADR-0001)
    altura: float         # m, até o nível de cima
    selecionado: bool = False


def formatar_cota(valor: float) -> str:
    """Cota na unidade de apresentação (conversão de borda)."""
    un = u.unidade_de_apresentacao("comprimento")
    return f"{u.formatar_numero(u.de_interna(valor, 'comprimento', un), 3 if un == 'm' else 1)} {un}"


@dataclass(frozen=True)
class Geometria:
    """Mapeamento cota → y que o componente passa ao estilo (o estilo não calcula escala)."""
    area: QRectF
    y_da_cota: Callable[[float], float]


class EstiloCorte(Protocol):
    nome: str

    def desenhar(self, pintor: QPainter, geometria: Geometria, niveis: Sequence[NivelCorte],
                 formatar: Callable[[float], str]) -> None: ...


class EstiloCorteProvisorio:
    """PROVISÓRIO até o desenho-modelo do Eng. Rodrigo: linha de nível, cota à esquerda, título
    à direita; seleção com faixa de cor, contorno e título em negrito com "▶" (não só cor)."""

    nome = "provisório"
    MARGEM_COTA = 86.0

    def desenhar(self, pintor: QPainter, geometria: Geometria, niveis: Sequence[NivelCorte],
                 formatar: Callable[[float], str]) -> None:
        area, y_da_cota = geometria.area, geometria.y_da_cota
        fonte = QFont(pintor.font())
        negrito = QFont(fonte)
        negrito.setBold(True)
        fm = QFontMetrics(fonte)
        x0 = area.left() + self.MARGEM_COTA
        x1 = x0 + max(min(area.width() * 0.32, 170.0), 60.0)

        selecionados = [n for n in niveis if n.selecionado]
        if selecionados:
            ya = y_da_cota(max(n.cota + n.altura for n in selecionados))
            yb = y_da_cota(min(n.cota for n in selecionados))
            faixa = QRectF(x0, ya, x1 - x0, yb - ya)
            pintor.fillRect(faixa, QColor(CORES.selecao_lista))
            pintor.setPen(QPen(QColor(CORES.petroleo), 2))
            pintor.drawRect(faixa)

        pintor.setPen(QPen(QColor(CORES.texto), 2))
        for n in niveis:
            y = y_da_cota(n.cota)
            pintor.drawLine(x0, y, x1, y)

        # títulos sem sobreposição: selecionado e extremos primeiro
        altura_txt = fm.height()
        def prioridade(par):
            k, n = par
            extremo = k in (0, len(niveis) - 1)
            return (0 if n.selecionado else 1) + (0 if extremo else 2)
        ocupados: list[tuple[float, float]] = []
        for _k, n in sorted(enumerate(niveis), key=prioridade):
            y = y_da_cota(n.cota)
            faixa = (y - altura_txt / 2, y + altura_txt / 2)
            if not all(faixa[1] <= a or faixa[0] >= b for a, b in ocupados):
                continue
            ocupados.append(faixa)
            pintor.setFont(fonte)
            pintor.setPen(QColor(CORES.texto_secundario))
            pintor.drawText(QRectF(area.left(), y - altura_txt / 2, x0 - area.left() - 8, altura_txt),
                            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, formatar(n.cota))
            pintor.setFont(negrito if n.selecionado else fonte)
            pintor.setPen(QColor(CORES.petroleo_escuro if n.selecionado else CORES.texto))
            pintor.drawText(QRectF(x1 + 8, y - altura_txt / 2, area.right() - x1 - 8, altura_txt),
                            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                            ("▶ " if n.selecionado else "") + n.titulo)
        pintor.setFont(fonte)


class CorteEsquematico(QWidget):
    """Componente do corte: guarda os níveis, calcula a escala vertical e delega o desenho ao estilo.
    Clique numa faixa de nível emite `nivelClicado(chave)`."""

    nivelClicado = Signal(str)
    MARGEM_TOPO, MARGEM_BASE = 18, 26
    ALTURA_MINIMA = 320

    def __init__(self, estilo: EstiloCorte | None = None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("corteEsquematico")
        self.setMinimumSize(300, self.ALTURA_MINIMA)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.estilo: EstiloCorte = estilo or EstiloCorteProvisorio()
        self._niveis: list[NivelCorte] = []
        self._ignorados = 0

    # --- API -----------------------------------------------------------------------------
    def definir_niveis(self, niveis: Sequence[NivelCorte]) -> None:
        validos = [n for n in niveis if math.isfinite(n.cota) and math.isfinite(n.altura) and n.altura > 0]
        self._ignorados = len(niveis) - len(validos)
        self._niveis = sorted(validos, key=lambda n: n.cota)
        self.update()

    def definir_estilo(self, estilo: EstiloCorte) -> None:
        self.estilo = estilo
        self.update()

    def niveis(self) -> list[NivelCorte]:
        return list(self._niveis)

    def selecionados(self) -> list[NivelCorte]:
        return [n for n in self._niveis if n.selecionado]

    def ignorados(self) -> int:
        return self._ignorados

    # --- escala --------------------------------------------------------------------------
    def _faixa(self) -> tuple[float, float]:
        base = self._niveis[0].cota
        topo = max(n.cota + n.altura for n in self._niveis)
        return base, max(topo, base + 1e-6)

    def y_da_cota(self, cota: float) -> float:
        base, topo = self._faixa()
        util = max(self.height() - self.MARGEM_TOPO - self.MARGEM_BASE, 10)
        return self.height() - self.MARGEM_BASE - (cota - base) / (topo - base) * util

    def chave_em(self, y: float) -> str | None:
        for n in self._niveis:
            if self.y_da_cota(n.cota + n.altura) <= y <= self.y_da_cota(n.cota):
                return n.chave
        return None

    # --- eventos -------------------------------------------------------------------------
    def mousePressEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if self._niveis:
            chave = self.chave_em(evento.position().y())
            if chave is not None:
                self.nivelClicado.emit(chave)
        super().mousePressEvent(evento)

    def paintEvent(self, _evento) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        p.setFont(self.font())
        if not self._niveis:
            p.setPen(QColor(CORES.texto_secundario))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem pavimentos válidos para desenhar")
        else:
            area = QRectF(8, 0, self.width() - 16, self.height())
            self.estilo.desenhar(p, Geometria(area, self.y_da_cota), self._niveis, formatar_cota)
            if self._ignorados:
                fm = QFontMetrics(self.font())
                p.setPen(QColor(CORES.texto_secundario))
                p.drawText(QRectF(8, self.height() - fm.height() - 4, self.width() - 16, fm.height()),
                           Qt.AlignmentFlag.AlignLeft,
                           f"{self._ignorados} pavimento(s) com dado inválido não desenhado(s)")
        p.end()


class PainelCorte(QGroupBox):
    """Painel com o corte, zoom (ajustar, aproximar, afastar) e a marca de representação provisória.
    Aproximar aumenta a altura do desenho dentro de uma área com rolagem."""

    ZOOM_MAXIMO, PASSO_ZOOM = 8.0, 1.25

    def __init__(self, estilo: EstiloCorte | None = None, pai: QWidget | None = None) -> None:
        super().__init__("Corte esquemático", pai)
        self.setObjectName("painelCorte")
        caixa = QVBoxLayout(self)
        barra = QHBoxLayout()
        self.botoes_zoom: dict[str, QToolButton] = {}
        for chave, nome_icone, dica in (("ajustar", "enquadrar", "Ajustar à janela"),
                                        ("aproximar", "zoom_mais", "Aproximar"),
                                        ("afastar", "zoom_menos", "Afastar")):
            botao = QToolButton()
            botao.setObjectName(f"zoom_{chave}")
            botao.setIcon(icone(nome_icone))
            botao.setToolTip(dica)
            botao.setAutoRaise(True)
            self.botoes_zoom[chave] = botao
            barra.addWidget(botao)
        self.rotulo_zoom = QLabel()
        self.rotulo_zoom.setStyleSheet(f"color:{CORES.texto_secundario};")
        barra.addWidget(self.rotulo_zoom)
        barra.addStretch(1)
        caixa.addLayout(barra)
        self.corte = CorteEsquematico(estilo)
        self.rolagem = QScrollArea()
        self.rolagem.setObjectName("rolagemCorte")
        self.rolagem.setWidgetResizable(True)
        self.rolagem.setFrameShape(QFrame.Shape.NoFrame)
        self.rolagem.setWidget(self.corte)
        caixa.addWidget(self.rolagem, 1)
        self.nota = QLabel(f"Escala vertical; largura sem escala. {AVISO_PROVISORIO[0].upper()}{AVISO_PROVISORIO[1:]}.")
        self.nota.setObjectName("notaCorteProvisorio")
        self.nota.setWordWrap(True)
        self.nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        caixa.addWidget(self.nota)
        self.zoom = 1.0
        self.botoes_zoom["ajustar"].clicked.connect(lambda: self.definir_zoom(1.0))
        self.botoes_zoom["aproximar"].clicked.connect(lambda: self.definir_zoom(self.zoom * self.PASSO_ZOOM))
        self.botoes_zoom["afastar"].clicked.connect(lambda: self.definir_zoom(self.zoom / self.PASSO_ZOOM))
        self.definir_zoom(1.0)

    def definir_zoom(self, fator: float) -> None:
        self.zoom = min(max(fator, 1.0), self.ZOOM_MAXIMO)
        base = max(self.rolagem.viewport().height(), CorteEsquematico.ALTURA_MINIMA)
        self.corte.setMinimumHeight(CorteEsquematico.ALTURA_MINIMA if self.zoom == 1.0 else int(base * self.zoom))
        self.rotulo_zoom.setText(f"zoom {u.formatar_numero(self.zoom * 100, 0)} %")
        self.botoes_zoom["afastar"].setEnabled(self.zoom > 1.0)
        self.botoes_zoom["aproximar"].setEnabled(self.zoom < self.ZOOM_MAXIMO)
