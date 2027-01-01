"""V.8a: os diagramas da viga junto do detalhe de armação, no mesmo x da elevação (Eng. Rodrigo, 18/11/2026).

O painel é o da tela «Diagramas da viga» (`PainelDiagramas`), sem o esquema da viga (a elevação está logo acima) e com o x tirado da
vista do editor: o zoom e o movimento do desenho levam os diagramas junto. O primeiro diagrama é o As adotado, lido do desenho, sobre
o As que a envoltória decalada pede (V.8b, `conferencia_viga.ao_longo`); ele muda a cada edição e sai em vermelho onde falta."""
from __future__ import annotations

import math

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from estructo.vigas import diagramas as dg
from estructo_ui.janelas.diagramas_viga import (
    MARGEM_DIR, MARGEM_ESQ, ROTULO, PainelDiagramas, _fmt, _tom, unidade)
from estructo_ui.tema import CORES

AS = "As"
ALTURA_MINIMA = 118          # px de cada diagrama
ALTURA_REACOES = 40
NOME_FACE = {"superior": "em cima", "inferior": "embaixo"}


def dados_do_detalhe(doc) -> dg.DiagramasViga:
    """A viga do detalhe sem os esforços (o modelo não foi processado): só o eixo e os apoios, para o diagrama do As."""
    ap = doc.aplicacao or {}
    comprimento = float(ap.get("comprimento_elevacao") or 0.0)
    apoios = [dg.Apoio("", "pilar" if a.get("pilar") else "viga", float(a["s0"]), float(a["s1"])) for a in ap.get("apoios_elevacao") or ()]
    return dg.DiagramasViga(ap.get("viga_id") or "", doc.nome, comprimento, 0.0, 0.0, apoios, [],
                            {k: dg.Grandeza(k) for k in dg.ORDEM})


class PainelDoDetalhe(PainelDiagramas):
    def __init__(self, vista, parent=None) -> None:
        self.vista = vista
        self.as_ao_longo: dict = {}                      # {face: [(s, adotada, pedida)]}, cm², onde há momento
        self.as_adotada: dict = {}                       # {face: [(s, adotada)]}, a viga inteira
        self._ultimo_valor: float | None = None
        self._envoltorias: dict = {}                     # dos esforços de agora, guardadas entre as pinturas
        self._origem: tuple[float, float] | None = None  # a da pintura em curso
        super().__init__(dados_do_detalhe(vista.doc), parent)
        self.setObjectName("painelDiagramasDoDetalhe")
        self.enquadrar_sempre = True
        self.envoltoria = True
        self._lugar = None
        self._puxando: float | None = None
        vista.canvas.viewport().installEventFilter(self)

    # --- o que mostrar ------------------------------------------------------------------------------------------------
    def por(self, dados: dg.DiagramasViga) -> None:
        self.d = dados
        self._envoltorias = {}
        nomes = [n for n, _t in dados.combinacoes]
        self.selecionadas = [n for n in self.selecionadas if n in nomes] or nomes[:1]
        if self.comb_w not in nomes:
            self.comb_w = next((n for n, t in dados.combinacoes if t == "ELS-QP"), nomes[0] if nomes else "")
        self.update()

    def reler_armadura(self) -> None:
        from estructo.aplicacoes import conferencia_viga as cv
        ap = self.vista.doc.aplicacao if isinstance(self.vista.doc.aplicacao, dict) else {}
        ex = ap.get("exigido") or {}
        self.as_ao_longo = cv.ao_longo(self.vista.doc, ex) if ex.get("envoltoria") else {}
        self.as_adotada = cv.adotada_ao_longo(self.vista.doc, ex) if self.as_ao_longo else {}
        self.update()

    def ordem(self) -> tuple[str, ...]:
        com_as = (AS,) if self.as_ao_longo else ()
        return com_as + (dg.ORDEM if self.d.combinacoes else ())

    def curvas(self, chave: str) -> list:
        return [] if chave == AS else super().curvas(chave)

    def limite(self, chave: str) -> float:
        if chave != AS:
            return super().limite(chave)
        valores = [v for pts in self.as_ao_longo.values() for p in pts for v in p[1:]] + [a for pts in self.as_adotada.values() for _s, a in pts]
        return self.escala_fixa.get(AS) or max(valores, default=0.0) or 1.0

    # --- geometria: o x da elevação -----------------------------------------------------------------------------------
    def _origem_e_escala(self) -> tuple[float, float]:
        """(x do ponto s = 0 no painel, px por metro) pela vista do editor."""
        if self._origem is not None:
            return self._origem
        vp = self.vista.canvas.viewport()
        desvio = self.mapFromGlobal(vp.mapToGlobal(QPoint(0, 0))).x()
        escala, (cx, _cy) = self.vista.estado_da_vista()
        inclinacao = float((self.vista.doc.aplicacao or {}).get("inclinacao") or 0.0)
        return desvio + vp.rect().center().x() - cx * escala, escala * math.cos(inclinacao)

    def _x(self, s: float) -> float:
        x0, escala = self._origem_e_escala()
        return x0 + s * escala

    def _s(self, x: float) -> float:
        x0, escala = self._origem_e_escala()
        return min(max((x - x0) / escala, 0.0), self.d.comprimento)

    def _topo(self) -> float:
        return ALTURA_REACOES if self.mostrar_reacoes else 4.0

    def paineis(self) -> list[tuple[str, QRectF]]:
        ks = [k for k in self.ordem() if k in self.visiveis]
        if not ks:
            return []
        topo = self._topo()
        alt = (self._lh() - topo - 4) / len(ks)
        return [(k, QRectF(0, topo + i * alt, self._lw(), alt)) for i, k in enumerate(ks)]

    def altura_pedida(self) -> int:
        return int(self._topo() + 4 + ALTURA_MINIMA * max(len(self.paineis()), 1))

    def enquadrar(self) -> None:
        self.base = (float(QWidget.width(self)), float(QWidget.height(self)))
        self.zoom, self.desloc = 1.0, QPointF(0.0, 0.0)

    # --- a vista anda, o painel anda junto ----------------------------------------------------------------------------
    def eventFilter(self, alvo, evento) -> bool:  # noqa: N802 (nome do Qt)
        if evento.type() == QEvent.Type.Paint and self.isVisible():
            lugar = self._origem_e_escala()
            if lugar != self._lugar:
                self._lugar = lugar
                self.update()
        return super().eventFilter(alvo, evento)

    def wheelEvent(self, evento) -> None:  # noqa: N802
        passos = evento.angleDelta().y() / 120.0
        if passos:
            vp = self.vista.canvas.viewport()
            x = vp.mapFromGlobal(self.mapToGlobal(evento.position().toPoint())).x()
            self.vista.zoom_em(QPointF(x, vp.rect().center().y()), 1.2 ** passos)
        evento.accept()

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._puxando = evento.position().x()

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        if self._puxando is not None:
            self.vista.arrastar(evento.position().x() - self._puxando, 0.0)
            self._puxando = evento.position().x()
        self.mouse = evento.position()
        self.update()

    def mouseReleaseEvent(self, _evento) -> None:  # noqa: N802
        self._puxando = None

    def mouseDoubleClickEvent(self, _evento) -> None:  # noqa: N802
        self.alinhar_a_viga()

    def alinhar_a_viga(self) -> None:
        """A viga inteira entre a coluna dos rótulos e a das legendas, na vista e no painel."""
        largura = QWidget.width(self) - MARGEM_ESQ - MARGEM_DIR - 12
        if largura < 50 or self.d.comprimento <= 0:
            return
        x0, escala = self._origem_e_escala()
        vp = self.vista.canvas.viewport()
        self.vista.zoom_em(QPointF(vp.rect().center()), min(largura / self.d.comprimento / escala, 1.0))
        x0, escala = self._origem_e_escala()
        livre = largura - self.d.comprimento * escala
        self.vista.arrastar(MARGEM_ESQ + 6 + livre / 2 - x0, 0.0)

    def _envoltoria(self, chave: str) -> tuple:
        if chave not in self._envoltorias:
            self._envoltorias[chave] = super()._envoltoria(chave)
        return self._envoltorias[chave]

    def _pintar(self) -> None:
        self._origem = self._origem_e_escala()           # a vista não anda durante a pintura
        try:
            super()._pintar()
        finally:
            self._origem = None

    # --- desenho ------------------------------------------------------------------------------------------------------
    def _viga(self, p: QPainter) -> None:
        """No lugar do esquema: as faces dos apoios, para ligar o olho à elevação; as reações, se pedidas."""
        p.setPen(QPen(_tom("face"), 1))
        for a in self.d.apoios:
            for s in (a.s0, a.s1):
                x = self._x(min(max(s, 0.0), self.d.comprimento))
                p.drawLine(QPointF(x, 0), QPointF(x, self._lh()))
        if self.mostrar_reacoes:
            self._reacoes(p, 0.0)

    def _diagrama(self, p: QPainter, chave: str, r: QRectF) -> None:
        if chave == AS:
            self._cobertura(p, r)
        else:
            self._ultimo_valor = None
            super()._diagrama(p, chave, r)
        self._coluna_dos_rotulos(p, chave, r)

    def _texto_no_ponto(self, p: QPainter, r: QRectF, q: QPointF, texto: str) -> None:
        """Os valores de 1/12 que cabem: no balanço curto eles sairiam um sobre o outro."""
        if not self._a_vista(q.x()):
            return
        if self._ultimo_valor is None or not 0.0 <= q.x() - self._ultimo_valor < ENTRE_VALORES:
            self._ultimo_valor = q.x()
            super()._texto_no_ponto(p, r, q, texto)

    def _a_vista(self, x: float) -> bool:
        return MARGEM_ESQ <= x <= self._lw() - 40

    def _rotulo(self, p: QPainter, chave: str, r: QRectF, e, *resto) -> None:
        if self._a_vista(self._x(e.s)):                  # o extremo fora da vista não fica preso na borda
            super()._rotulo(p, chave, r, e, *resto)

    def _y_as(self, r: QRectF, cm2: float, face: str) -> float:
        """Embaixo para baixo, em cima para cima, como o momento que traciona cada face."""
        topo, base = r.top() + 30, r.bottom() - 10
        meia = (base - topo) / 2
        return (topo + base) / 2 + (1 if face == "inferior" else -1) * cm2 / self._limite(AS) * meia

    def _cobertura(self, p: QPainter, r: QRectF) -> None:
        y0 = self._y_as(r, 0.0, "inferior")
        p.setFont(QFont(self.font().family(), 9))
        p.setPen(QPen(QColor(CORES.texto), 1))
        p.drawText(QPointF(self._x(0.0), r.top() + 18), "adotada (área) × pedida pela envoltória decalada (linha)")
        for face, pts in self.as_adotada.items():
            cor = QColor(CORES.verde_ok)
            cor.setAlphaF(0.22)
            p.setPen(QPen(QColor(CORES.verde_ok), 1))
            p.setBrush(cor)
            p.drawPolygon(QPolygonF([QPointF(self._x(pts[0][0]), y0), *(QPointF(self._x(s), self._y_as(r, a, face)) for s, a in pts),
                                     QPointF(self._x(pts[-1][0]), y0)]))
        for face, pts in self.as_ao_longo.items():
            for trecho in _trechos(pts):
                xs = [self._x(s) for s, _a, _r in trecho]
                adotada = [QPointF(x, self._y_as(r, a, face)) for x, (_s, a, _r) in zip(xs, trecho)]
                pedida = [QPointF(x, self._y_as(r, q, face)) for x, (_s, _a, q) in zip(xs, trecho)]
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(CORES.texto), 1.6))
                p.drawPolyline(QPolygonF([QPointF(xs[0], y0), *pedida, QPointF(xs[-1], y0)]))
                vermelho = QColor(CORES.vermelho)
                vermelho.setAlphaF(0.55)
                falta = [_falta(q) for q in trecho]
                for k in range(len(trecho) - 1):
                    if falta[k] or falta[k + 1]:
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(vermelho)
                        p.drawPolygon(QPolygonF([adotada[k], adotada[k + 1], pedida[k + 1], pedida[k]]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(CORES.texto_secundario), 1))
        p.drawLine(QPointF(self._x(0.0), y0), QPointF(self._x(self.d.comprimento), y0))

    def _coluna_dos_rotulos(self, p: QPainter, chave: str, r: QRectF) -> None:
        """Com o desenho ampliado, o diagrama passa por baixo da coluna do nome e da escala, que fica legível."""
        if chave != AS and self._x(0.0) >= MARGEM_ESQ - 2:
            return
        p.fillRect(QRectF(0, r.top(), MARGEM_ESQ - 4, r.height()), QColor(CORES.fundo_vista))
        p.setPen(QPen(QColor(CORES.texto), 1))
        p.setFont(QFont(self.font().family(), 12))
        p.drawText(QRectF(6, r.center().y() - 20, 50, 20), Qt.AlignmentFlag.AlignLeft, AS if chave == AS else ROTULO[chave])
        p.drawText(QRectF(6, r.center().y(), 60, 20), Qt.AlignmentFlag.AlignLeft, "(cm²)" if chave == AS else f"({unidade(chave)})")
        p.setFont(QFont(self.font().family(), 8))
        p.setPen(QPen(QColor(CORES.texto_secundario), 1))
        lim = self._limite(chave)
        if chave == AS:
            marcas = [(self._y_as(r, lim, "superior"), lim), (self._y_as(r, 0.0, "inferior"), 0.0), (self._y_as(r, lim, "inferior"), lim)]
        else:
            marcas = [(self._y(chave, r, f * lim), f * lim) for f in ((0.0, 1.0) if chave == "w" else (-1.0, 0.0, 1.0))]
        for y, v in marcas:
            p.drawText(QRectF(60, y - 8, MARGEM_ESQ - 66, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, _fmt(v))

    def linhas_ponteiro(self) -> list[str]:
        linhas = super().linhas_ponteiro()
        alvo = next((k for k, r in self.paineis() if self.mouse is not None and r.contains(self.mouse)), None)
        if alvo == AS:
            s = self._s(self.mouse.x())
            for face in ("superior", "inferior"):
                pts = self.as_ao_longo.get(face) or ()
                perto = min(pts, key=lambda q: abs(q[0] - s), default=None)
                if perto is not None and abs(perto[0] - s) <= PASSO_MAXIMO / 2:
                    linhas.append(f"{NOME_FACE[face]}: adotada {_fmt(perto[1])} cm², pedida {_fmt(perto[2])} cm²"
                                  + (" ✗" if _falta(perto) else ""))
        return linhas


ENTRE_VALORES = 28.0         # px
PASSO_MAXIMO = 0.25          # m: estações mais afastadas que isto são de trechos diferentes (sem momento entre elas)


def _falta(p) -> bool:
    from estructo.aplicacoes.conferencia_viga import falta_ao_longo
    return falta_ao_longo(p)


def _trechos(pts) -> list[list]:
    saida: list[list] = []
    for p in pts:
        if saida and p[0] - saida[-1][-1][0] <= PASSO_MAXIMO:
            saida[-1].append(p)
        else:
            saida.append([p])
    return saida


class DiagramasDoDetalhe(QFrame):
    """O painel com as opções numa linha: os diagramas ligados, a combinação, a envoltória, as reações, os valores, as linhas
    auxiliares e a escala fixa. `esforcos(viga_id)` → (DiagramasViga ou None, aviso)."""

    def __init__(self, vista, esforcos=None, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("diagramasDoDetalhe")
        self.vista, self.esforcos = vista, esforcos
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 2, 0, 0)
        coluna.setSpacing(2)
        linha = QHBoxLayout()
        self.painel = PainelDoDetalhe(vista)
        self.painel.visiveis = [AS, "M", "V"]
        self.marcas: dict[str, QCheckBox] = {}
        for k in (AS, *dg.ORDEM):
            m = self.marcas[k] = QCheckBox(AS if k == AS else ROTULO[k])
            m.setObjectName(f"diagrama{k}")
            m.setToolTip("As adotada × pedida ao longo da viga" if k == AS else dg.GRANDEZAS[k][0])
            m.setChecked(k in self.painel.visiveis)
            m.toggled.connect(self._ligar)
            linha.addWidget(m)
        linha.addSpacing(12)
        self.combinacao = QComboBox()
        self.combinacao.setObjectName("combinacaoDoDetalhe")
        self.combinacao.setToolTip("Combinação desenhada em linha")
        self.combinacao.setMinimumWidth(170)
        self.combinacao.setMaximumWidth(260)
        self.combinacao.currentIndexChanged.connect(self._trocar_combinacao)
        linha.addWidget(self.combinacao)
        self.opcoes: dict[str, QCheckBox] = {}
        for atributo, texto in (("envoltoria", "Envoltória"), ("mostrar_reacoes", "Reações"), ("intermediarios", "Valores (1/12)"),
                                ("linhas_auxiliares", "Auxiliares (1/24)")):
            c = self.opcoes[atributo] = QCheckBox(texto)
            c.setChecked(getattr(self.painel, atributo))
            c.toggled.connect(lambda v, a=atributo: self._opcao(a, v))
            linha.addWidget(c)
        self.escala = QCheckBox("Escala fixa")
        self.escala.setObjectName("escalaFixaDoDetalhe")
        self.escala.setToolTip("Mantém a escala vertical de agora ao editar a armadura ou trocar de combinação")
        self.escala.toggled.connect(self._fixar_escala)
        linha.addWidget(self.escala)
        linha.addStretch(1)
        coluna.addLayout(linha)
        self.aviso = QLabel("")
        self.aviso.setObjectName("avisoDiagramasDoDetalhe")
        self.aviso.setWordWrap(True)
        coluna.addWidget(self.aviso)
        self.rolagem = QScrollArea()
        self.rolagem.setFrameShape(QFrame.Shape.NoFrame)
        self.rolagem.setWidgetResizable(True)
        self.rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rolagem.setWidget(self.painel)
        coluna.addWidget(self.rolagem, 1)
        self._viga: str | None = None
        self._dos_esforcos = ""
        vista.documentoMudou.connect(self._documento_mudou)

    def _documento_mudou(self) -> None:
        if not self.isHidden():
            self.atualizar()

    def atualizar(self) -> None:
        """Relê a armadura do desenho; os esforços, só quando a viga do detalhe é outra."""
        self.painel.reler_armadura()
        viga = (self.vista.doc.aplicacao or {}).get("viga_id")
        if viga != self._viga:
            self._viga = viga
            dados, aviso = self.esforcos(viga) if self.esforcos is not None else (None, "")
            self.painel.por(dados if dados is not None else dados_do_detalhe(self.vista.doc))
            self._dos_esforcos = aviso
            self.combinacao.blockSignals(True)
            self.combinacao.clear()
            for n, t in self.painel.d.combinacoes:
                self.combinacao.addItem(f"{n}  [{t}]", n)
            if self.painel.selecionadas:
                self.combinacao.setCurrentIndex(self.combinacao.findData(self.painel.selecionadas[0]))
            self.combinacao.blockSignals(False)
            self._fixar_escala(self.escala.isChecked())
        aviso = " ".join(t for t in (self._sem_armadura(), self._dos_esforcos) if t)
        self.aviso.setText(aviso)
        self.aviso.setVisible(bool(aviso))
        tem = self.painel.ordem()
        for k, m in self.marcas.items():
            m.setVisible(k in tem)
        for w in (self.combinacao, self.escala, *self.opcoes.values()):
            w.setVisible(bool(self.painel.d.combinacoes))
        self._altura()

    def _sem_armadura(self) -> str:
        """Por que não há o diagrama do As neste detalhe."""
        if self.painel.as_ao_longo:
            return ""
        if (self.vista.doc.aplicacao or {}).get("inclinacao"):
            return "Viga inclinada: a armadura desenhada não é conferida com a pedida."
        if not (self.vista.doc.aplicacao or {}).get("exigido"):
            return ("Este detalhe não guarda a armadura pedida pelo cálculo, e não há com o que comparar a desenhada (armadura importada "
                    "ou detalhe antigo).")
        return "Este detalhe não tem a armadura pedida ao longo da viga: gere o detalhamento de novo para conferir."

    def _altura(self) -> None:
        self.painel.setMinimumHeight(self.painel.altura_pedida())
        self.painel.update()

    def _ligar(self, _v=None) -> None:
        self.painel.visiveis = [k for k, m in self.marcas.items() if m.isChecked()]
        self._altura()

    def _opcao(self, atributo: str, valor: bool) -> None:
        setattr(self.painel, atributo, valor)
        self._altura()

    def _trocar_combinacao(self, _i: int) -> None:
        nome = self.combinacao.currentData()
        if nome:
            self.painel.selecionadas = [nome]
            self.painel.comb_w = nome
            self.painel.update()

    def _fixar_escala(self, fixa: bool) -> None:
        self.painel.escala_fixa = dict.fromkeys((AS, *dg.ORDEM))
        if fixa:
            self.painel.escala_fixa = {k: self.painel.limite(k) for k in self.painel.ordem()}
        self.painel.update()
