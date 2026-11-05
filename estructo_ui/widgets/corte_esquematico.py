"""Corte esquemático do edifício (C.9.2): componente isolado.

Recebe uma lista de `NivelCorte` (título, cota, altura, selecionado) e desenha com um *estilo de
desenho* trocável. O estilo atual, `EstiloCorteProvisorio`, é PROVISÓRIO: o Eng. Rodrigo
fornecerá depois o desenho-modelo padrão (que recebe os títulos dos pavimentos e as cotas); ele
entra como outro estilo, via `CorteEsquematico.definir_estilo`, sem mexer na janela.
O estilo provisório só desenha níveis, títulos e cotas (e o destaque da seleção); nada mais.

Escala vertical real (m → px); largura sem escala. Cores só dos tokens do tema.

C.9.4: a cota de cada nível é a cota ABSOLUTA (Z global do edifício, DUVIDAS D-08). Clicar sobre a
cota de um nível (coluna das cotas, à esquerda) ou, com o modo "Definir cota" ativo, em qualquer
ponto de um nível emite `cotaClicada(chave, repeticao)`; quem usa o componente (a janela) pede o
valor e chama o domínio. Um nível de altura zero (Fundação, C.9.3) é desenhado só como linha, na
mesma cota do pavimento de cima, e o título dos dois sai junto ("Fundação / Térreo").
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Protocol, Sequence

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QToolButton, QVBoxLayout, QWidget,
)

from estructo import unidades as u
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone

AVISO_PROVISORIO = "representação provisória (aguarda o desenho-modelo do Eng. Rodrigo)"
# Texto pedido pelo Eng. Rodrigo (05/11/2026, C.9.4); decisão em DUVIDAS D-08.
TEXTO_COTA_ABSOLUTA = ("Cota absoluta do nível osso da estrutura (N.O) = coordenada Z global do edifício "
                       "(será a elevação na exportação IFC)")
DICA_DEFINIR_COTA = ("Definir cota: clique num nível do corte (ou direto sobre a cota, à esquerda) e informe "
                     "a cota absoluta; as demais cotas acompanham, alturas mantidas.")


@dataclass(frozen=True)
class NivelCorte:
    """Um nível desenhado: uma ocorrência de pavimento (repetições já expandidas)."""
    chave: str            # devolvida no clique (ex.: id do pavimento)
    titulo: str
    cota: float           # m (unidade interna, ADR-0001)
    altura: float         # m, até o nível de cima (0 só na Fundação, C.9.3)
    selecionado: bool = False
    repeticao: int = 1    # ocorrência k (1..n) do pavimento repetido; devolvida em `cotaClicada`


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

        # níveis na mesma cota (Fundação de altura zero + pavimento de cima) saem num rótulo só
        grupos: list[list[NivelCorte]] = []
        for n in niveis:
            if grupos and abs(grupos[-1][0].cota - n.cota) < 1e-9:
                grupos[-1].append(n)
            else:
                grupos.append([n])

        # títulos sem sobreposição: selecionado e extremos primeiro
        altura_txt = fm.height()
        def prioridade(par):
            k, grupo = par
            extremo = k in (0, len(grupos) - 1)
            return (0 if any(n.selecionado for n in grupo) else 1) + (0 if extremo else 2)
        ocupados: list[tuple[float, float]] = []
        for _k, grupo in sorted(enumerate(grupos), key=prioridade):
            y = y_da_cota(grupo[0].cota)
            faixa = (y - altura_txt / 2, y + altura_txt / 2)
            if not all(faixa[1] <= a or faixa[0] >= b for a, b in ocupados):
                continue
            ocupados.append(faixa)
            selecionado = any(n.selecionado for n in grupo)
            pintor.setFont(fonte)
            pintor.setPen(QColor(CORES.texto_secundario))
            pintor.drawText(QRectF(area.left(), y - altura_txt / 2, x0 - area.left() - 8, altura_txt),
                            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, formatar(grupo[0].cota))
            pintor.setFont(negrito if selecionado else fonte)
            pintor.setPen(QColor(CORES.petroleo_escuro if selecionado else CORES.texto))
            pintor.drawText(QRectF(x1 + 8, y - altura_txt / 2, area.right() - x1 - 8, altura_txt),
                            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                            " / ".join(("▶ " if n.selecionado else "") + n.titulo for n in grupo))
        pintor.setFont(fonte)


class CorteEsquematico(QWidget):
    """Componente do corte: guarda os níveis, calcula a escala vertical e delega o desenho ao estilo.
    Clique numa faixa de nível emite `nivelClicado(chave)`; clique sobre a cota de um nível (coluna
    das cotas) ou, com `modo_definir_cota`, em qualquer ponto do nível emite
    `cotaClicada(chave, repeticao)`."""

    nivelClicado = Signal(str)
    cotaClicada = Signal(str, int)
    LARGURA_COLUNA_COTAS = 8 + EstiloCorteProvisorio.MARGEM_COTA   # área à esquerda onde as cotas são escritas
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
        self.modo_definir_cota = False
        self.setToolTip("Clique num nível para selecionar o pavimento; clique sobre a cota para defini-la.")

    # --- API -----------------------------------------------------------------------------
    def definir_niveis(self, niveis: Sequence[NivelCorte]) -> None:
        # altura zero vale (Fundação, C.9.3): desenhada só como linha, antes do nível da mesma cota
        validos = [n for n in niveis if math.isfinite(n.cota) and math.isfinite(n.altura) and n.altura >= 0]
        self._ignorados = len(niveis) - len(validos)
        self._niveis = sorted(validos, key=lambda n: (n.cota, n.altura > 0))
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

    def definir_modo_cota(self, ativo: bool) -> None:
        self.modo_definir_cota = ativo
        self.setCursor(Qt.CursorShape.CrossCursor if ativo else Qt.CursorShape.PointingHandCursor)

    # --- escala --------------------------------------------------------------------------
    def _faixa(self) -> tuple[float, float]:
        base = self._niveis[0].cota
        topo = max(n.cota + n.altura for n in self._niveis)
        return base, max(topo, base + 1e-6)

    def y_da_cota(self, cota: float) -> float:
        base, topo = self._faixa()
        util = max(self.height() - self.MARGEM_TOPO - self.MARGEM_BASE, 10)
        return self.height() - self.MARGEM_BASE - (cota - base) / (topo - base) * util

    def nivel_em(self, y: float) -> NivelCorte | None:
        """Nível cuja faixa (da sua cota até a do nível de cima) contém y."""
        for n in self._niveis:
            if n.altura > 0 and self.y_da_cota(n.cota + n.altura) <= y <= self.y_da_cota(n.cota):
                return n
        return None

    def chave_em(self, y: float) -> str | None:
        n = self.nivel_em(y)
        return n.chave if n is not None else None

    def nivel_da_cota_em(self, y: float, tolerancia: float | None = None) -> NivelCorte | None:
        """Nível cuja linha de cota está a até `tolerancia` px de y (padrão: meia linha de texto).
        Na mesma cota, prefere o nível de altura não nula (o pavimento de cima da Fundação)."""
        tol = tolerancia if tolerancia is not None else max(QFontMetrics(self.font()).height() / 2, 6)
        candidatos = [n for n in self._niveis if abs(self.y_da_cota(n.cota) - y) <= tol]
        if not candidatos:
            return None
        return min(candidatos, key=lambda n: (abs(self.y_da_cota(n.cota) - y), n.altura == 0))

    # --- eventos -------------------------------------------------------------------------
    def mousePressEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if self._niveis:
            x, y = evento.position().x(), evento.position().y()
            na_coluna_de_cotas = x <= self.LARGURA_COLUNA_COTAS
            alvo = self.nivel_da_cota_em(y) if (na_coluna_de_cotas or self.modo_definir_cota) else None
            if alvo is None and self.modo_definir_cota:
                alvo = self.nivel_em(y)          # no modo, a faixa do nível também vale (cota da base)
            if alvo is not None:
                self.cotaClicada.emit(alvo.chave, alvo.repeticao)
            else:
                chave = self.chave_em(y)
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
        # C.9.4: modo "Definir cota" (texto e ícone; estado ativo pelo botão pressionado e pelo texto)
        self.botao_definir_cota = QPushButton(icone("selecionar"), "Definir cota")
        self.botao_definir_cota.setObjectName("botaoDefinirCota")
        self.botao_definir_cota.setCheckable(True)
        self.botao_definir_cota.setToolTip(DICA_DEFINIR_COTA)
        barra.addWidget(self.botao_definir_cota)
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
        self.texto_cota_absoluta = QLabel(TEXTO_COTA_ABSOLUTA + ".")
        self.texto_cota_absoluta.setObjectName("textoCotaAbsoluta")
        self.texto_cota_absoluta.setWordWrap(True)
        caixa.addWidget(self.texto_cota_absoluta)
        self.instrucao_cota = QLabel("Modo Definir cota ativo: clique no nível cuja cota deseja definir.")
        self.instrucao_cota.setObjectName("instrucaoDefinirCota")
        self.instrucao_cota.setWordWrap(True)
        self.instrucao_cota.setStyleSheet(f"color:{CORES.petroleo_escuro}; font-weight:bold;")
        self.instrucao_cota.hide()
        caixa.addWidget(self.instrucao_cota)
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
        # resultado da última definição de cota (ícone + texto, nunca só cor)
        self.mensagem = QWidget()
        self.mensagem.setObjectName("mensagemCorte")
        linha_m = QHBoxLayout(self.mensagem)
        linha_m.setContentsMargins(0, 0, 0, 0)
        self.mensagem_icone = QLabel()
        self.mensagem_texto = QLabel()
        self.mensagem_texto.setWordWrap(True)
        linha_m.addWidget(self.mensagem_icone, 0, Qt.AlignmentFlag.AlignTop)
        linha_m.addWidget(self.mensagem_texto, 1)
        self.mensagem.hide()
        caixa.addWidget(self.mensagem)
        self.botao_definir_cota.toggled.connect(self._ao_alternar_modo)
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

    def _ao_alternar_modo(self, ativo: bool) -> None:
        self.corte.definir_modo_cota(ativo)
        self.instrucao_cota.setVisible(ativo)
        self.botao_definir_cota.setText("Definir cota (ativo)" if ativo else "Definir cota")

    def sair_do_modo_cota(self) -> None:
        self.botao_definir_cota.setChecked(False)

    def mostrar_mensagem(self, texto: str, tipo: str = "ok") -> None:
        """tipo "ok" (ícone ok, verde) ou "erro" (ícone erro, vermelho)."""
        self.mensagem_icone.setPixmap(icone("ok" if tipo == "ok" else "erro").pixmap(14, 14))
        self.mensagem_texto.setStyleSheet(f"color:{CORES.verde_ok if tipo == 'ok' else CORES.vermelho};")
        self.mensagem_texto.setText(texto)
        self.mensagem.show()

    def limpar_mensagem(self) -> None:
        self.mensagem_texto.clear()
        self.mensagem.hide()
