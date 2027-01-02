"""O desenho do croqui da treliça (MET.44b): o plano dela em verdadeira grandeza, com as barras em linha, cada uma na cor do layer da função.

Só pinta e capta o mouse; quem muda o croqui é a janela (`croqui.py`), por sinais, e a geometria é de `modelo.croqui_trelica`.
Mouse: esquerdo escolhe, marca ou arrasta; botão do meio arrasta a vista, a roda aproxima no cursor, o direito larga o traço.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo.modelo import croqui_trelica as cq
from estructo.modelo import layers_modelo as lm
from estructo.modelo import nos_metalicos as nm
from estructo.unidades import formatar_numero
from estructo_ui.tema import CORES
from estructo_ui.vista_trabalho.pontas import ANDOU_PX
from estructo_ui.vista_trabalho.quadro import _caneta, desenhar_apoio, pintor

SELECIONAR, BARRA, PONTO, DISTANCIA, ANGULO, COTA, COTA_ANGULAR = "selecionar", "barra", "ponto", "distancia", "angulo", "cota", "cota_angular"
DIVIDIR, APAGAR, INVERTER = "dividir", "apagar", "inverter"
ESPELHAR, A_ESPELHAR = "espelhar", "a_espelhar"       # o ponto do espelho, e antes dele as barras
SEM_PONTO = SELECIONAR, APAGAR, INVERTER, A_ESPELHAR            # as ferramentas que pegam barras, e não pontos
PONTOS = {BARRA: 2, DIVIDIR: 2, ESPELHAR: 1, PONTO: 1, DISTANCIA: 2, ANGULO: 3, COTA: 3, COTA_ANGULAR: 4}
RAIO_PX, ESCOLHA_PX, MARGEM_PX, ORTO_PX = 12.0, 7.0, 70, 10.0
BANZO = "Banzo"                              # na escolha do tipo da barra; superior ou inferior, o lugar dela diz (`cq.qual_banzo`)
COR = {BANZO: "#1565C0", cq.SUPERIOR: "#1565C0", cq.INFERIOR: "#1E9BE0", cq.MONTANTE: "#2E7D32", cq.DIAGONAL: "#D8431F"}


def cor_da(funcao: str) -> QColor:
    return QColor(COR[funcao])


def metros(v: float) -> str:
    return formatar_numero(round(v, 3) + 0.0, 3)


class QuadroCroqui(QWidget):
    escolheu = Signal(str, bool)                 # chave ("" no vazio), somando à seleção
    pontosMarcados = Signal(str, object)         # ferramenta e pontos do plano
    arrastou = Signal(str, object, object, bool)          # chave do montante ou "" no nó; de onde e para onde; acabou
    cadeado = Signal(str)
    escolheuVarias = Signal(object, bool)        # as chaves dentro da janela, somando à seleção
    apagou = Signal(str, object)                 # a barra, ou "" e o nó
    cotaEscolhida = Signal(int)
    cursorMudou = Signal(str)

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(520, 340)
        self.croqui = cq.Croqui(1.0)
        self.selecao: frozenset[str] = frozenset()
        self.atencoes: list[cq.Atencao] = []
        self.referencias: list[tuple] = []           # (nome, a, b) do que já está no edifício, neste plano
        self.cotas_do_apoio = (0.0, 0.0)             # as cotas do edifício, para escrever nos apoios
        self.pe_engastado = False                    # do pilar
        self.ferramenta, self.funcao = SELECIONAR, cq.DIAGONAL
        self.nomes = True
        self.cota_escolhida = -1
        self.marcados: list = []
        self.medida: tuple | None = None             # (ferramenta, pontos) da última medição, que fica até a próxima
        self.captura: cq.Captura | None = None
        self._cursor: tuple[float, float] | None = None
        self._eixo = ""
        self._pegou: tuple | None = None             # (chave do montante ou "", ponto, onde na tela)
        self._arrastando = False
        self._janela: tuple | None = None            # os dois cantos, na tela, da seleção por janela
        self.invertido: dict = {}                    # as diagonais escolhidas, como ficam depois do Enter
        self.espelhado = None                        # ponto → as cópias, para a prévia
        self.dividido = None                         # (ponto, ponto) → o croqui dividido entre eles, para a prévia; None onde não dá
        self._centro, self._escala, self._ajustar = (0.0, 0.0), 40.0, True
        self._mao = None

    # --- câmera ---------------------------------------------------------------------------------------------------
    def enquadrar(self) -> None:
        self._ajustar = True
        self.update()

    def _ajuste(self) -> None:
        if not self._ajustar or self.width() <= 0:
            return
        pontos = [*self.croqui.apoios, *(p for b in self.croqui.barras.values() for p in (*b.pontas, cq.ponto_em(b, 0.5))), *(x.lugar for x in self.croqui.cotas)]
        (x0, x1), (z0, z1) = ((min(v), max(v)) for v in zip(*pontos))
        self._centro = (x0 + x1) / 2, (z0 + z1) / 2
        (x0, x1), (z0, z1) = self.de_pe(((x0, x1), (z0, z1)))
        self._escala = max(2.0, min((self.width() - 2 * MARGEM_PX) / max(x1 - x0, 0.5), (self.height() - 2 * MARGEM_PX) / max(z1 - z0, 0.5)))
        self._ajustar = False

    def de_pe(self, par) -> tuple:
        """O par (x, z) do croqui como se vê na tela: no pilar, que o croqui guarda deitado, os eixos se trocam. Serve nos dois sentidos."""
        return (par[1], par[0]) if self.croqui.pilar else tuple(par)

    def na_tela(self, p) -> QPointF:
        dx, dz = self.de_pe((p[0] - self._centro[0], p[1] - self._centro[1]))
        return QPointF(self.width() / 2 + dx * self._escala, self.height() / 2 - dz * self._escala)

    def no_plano(self, q) -> tuple[float, float]:
        dx, dz = self.de_pe(((q.x() - self.width() / 2) / self._escala, (self.height() / 2 - q.y()) / self._escala))
        return self._centro[0] + dx, self._centro[1] + dz

    def resizeEvent(self, ev) -> None:  # noqa: N802
        super().resizeEvent(ev)
        self._ajustar = True

    # --- o que está debaixo do cursor -----------------------------------------------------------------------------
    def barra_em(self, q) -> str:
        p, raio = self.no_plano(q), ESCOLHA_PX / self._escala
        perto = [(math.dist(cq.mais_perto(b, p), p), cq.do_banzo(k), k) for k, b in self.croqui.barras.items()]
        perto = [x for x in perto if x[0] <= raio]
        return min(perto)[2] if perto else ""

    def _no_em(self, q):
        """O nó debaixo do cursor, com preferência pelos pontos de controle."""
        for pontos, raio in ((cq.pontos_de_controle(self.croqui), 9.0), (cq.nos(self.croqui), 6.0)):
            perto = [(math.hypot(*((t := self.na_tela(p) - q).x(), t.y())), p) for p in pontos]
            if perto and min(perto)[0] <= raio:
                return min(perto)[1]
        return None

    def lugar_do_cadeado(self, chave: str) -> QRectF:
        b = self.croqui.barras[chave]
        p = self.na_tela(cq.ponto_em(b, 0.44 if self.croqui.pilar and cq.do_banzo(chave) else 0.36))
        return QRectF(p.x() - 8, p.y() - 9, 16, 18)

    def _cadeados(self) -> list[str]:
        return [k for k, b in self.croqui.barras.items() if b.travada or k in self.selecao]

    def _lugar_do_texto(self, cota: cq.Cota) -> QPointF:
        if cota.tipo == cq.LINEAR:
            a, b, _v = cq.linha_da_cota(cota)
            return (self.na_tela(a) + self.na_tela(b)) / 2
        return self.na_tela(cota.lugar)

    def _cota_em(self, q) -> int:
        for i, x in enumerate(self.croqui.cotas):
            d = self._lugar_do_texto(x) - q
            if abs(d.x()) <= 26 and abs(d.y()) <= 14:
                return i
        return -1

    # --- mouse ----------------------------------------------------------------------------------------------------
    def wheelEvent(self, ev) -> None:  # noqa: N802
        antes = self.no_plano(ev.position())
        self._escala = min(4000.0, max(2.0, self._escala * 1.2 ** (ev.angleDelta().y() / 120.0)))
        depois = self.no_plano(ev.position())
        self._centro = self._centro[0] + antes[0] - depois[0], self._centro[1] + antes[1] - depois[1]
        self.update()

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        self.setFocus()
        q = ev.position()
        if ev.button() == Qt.MouseButton.MiddleButton:
            self._mao = q
        elif ev.button() == Qt.MouseButton.RightButton:
            self.largar()
        elif ev.button() == Qt.MouseButton.LeftButton:
            if self.ferramenta == SELECIONAR:
                self._apertar(q, bool(ev.modifiers() & Qt.KeyboardModifier.ControlModifier))
            elif self.ferramenta == APAGAR:
                chave, no = self._alvo(q)
                if chave or no is not None:
                    self.apagou.emit(chave, no)
            elif self.ferramenta in (INVERTER, A_ESPELHAR):
                chave = self.barra_em(q)
                if chave and (chave.startswith("D") or self.ferramenta == A_ESPELHAR):
                    self.escolheu.emit(chave, True)
                else:
                    self._janela = q, q
            else:
                self.apontar(q, ev.modifiers())
                self.marcar(self._cursor)

    def _alvo(self, q) -> tuple:
        """(barra, nó) que «Apagar» tira aqui: o nó tem preferência."""
        no = self._no_em(q)
        return ("", no) if no is not None else (self.barra_em(q), None)

    def _apertar(self, q, somando: bool) -> None:
        trava = next((k for k in self._cadeados() if self.lugar_do_cadeado(k).contains(q)), None)
        if trava is not None:
            self.cadeado.emit(trava)
            return
        no = self._no_em(q)
        chave = self.barra_em(q)
        if no is not None:
            self._pegou = "", no, q
        elif chave.startswith("M"):
            self._pegou = chave, self.no_plano(q), q
        if no is None:
            i = self._cota_em(q) if not chave else -1
            if i >= 0:
                self.cotaEscolhida.emit(i)
            else:
                self.escolheu.emit(chave, somando)
                if not chave:
                    self._janela = q, q

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        q = ev.position()
        if self._mao is not None:
            d, self._mao = q - self._mao, q
            dx, dz = self.de_pe((d.x() / self._escala, -d.y() / self._escala))
            self._centro = self._centro[0] - dx, self._centro[1] - dz
            self.update()
            return
        if self._janela is not None:
            self._janela = self._janela[0], q
            self.update()
            return
        if self._pegou is not None:
            d = q - self._pegou[2]
            if self._arrastando or math.hypot(d.x(), d.y()) >= ANDOU_PX:
                self._arrastando = True
                self._arrastar(q, ev.modifiers(), False)
            return
        self.apontar(q, ev.modifiers())

    def mouseReleaseEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.MouseButton.MiddleButton:
            self._mao = None
        elif ev.button() == Qt.MouseButton.LeftButton and self._janela is not None:
            r, self._janela = QRectF(*self._janela).normalized(), None
            dentro = [k for k, b in self.croqui.barras.items() if all(r.contains(self.na_tela(x)) for x in b.pontas)]
            invertendo = self.ferramenta == INVERTER
            if dentro := [k for k in dentro if not invertendo or k.startswith("D")]:
                self.escolheuVarias.emit(dentro, self.ferramenta != SELECIONAR or bool(ev.modifiers() & Qt.KeyboardModifier.ControlModifier))
            self.update()
        elif ev.button() == Qt.MouseButton.LeftButton and self._pegou is not None:
            if self._arrastando:
                self._arrastar(ev.position(), ev.modifiers(), True)
            self._pegou, self._arrastando, self._eixo = None, False, ""
            self.update()

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.MouseButton.MiddleButton:
            self.enquadrar()
        else:
            self.mousePressEvent(ev)

    def leaveEvent(self, _ev) -> None:  # noqa: N802
        if self._pegou is None:
            self._cursor = self.captura = None
            self.update()

    def _arrastar(self, q, modificadores, acabou: bool) -> None:
        chave, de, _onde = self._pegou
        para = self.no_plano(q)
        folga = ORTO_PX / self._escala
        if chave:
            self._eixo, para = "x", (para[0], de[1])
        else:
            para, self._eixo = cq.no_eixo(de, para, folga, bool(modificadores & Qt.KeyboardModifier.ShiftModifier))
            if self._eixo != "z":                             # no prumo ou no nível de outro nó ou apoio, a referência
                para = (next((n[0] for n in self._outros(de) if abs(n[0] - para[0]) <= folga), para[0]), para[1])
            if self._eixo != "x":
                para = (para[0], next((n[1] for n in self._outros(de) if abs(n[1] - para[1]) <= folga), para[1]))
        self._cursor, self.captura = para, None
        (x, z), (dx, dz) = self.de_pe(para), self.de_pe((para[0] - de[0], para[1] - de[1]))
        self.cursorMudou.emit(f"X {metros(x)}   Z {metros(z)} m   dX {metros(dx)}   dZ {metros(dz)}")
        self.arrastou.emit(chave, de, para, acabou)
        self.update()

    def _outros(self, de) -> list:
        return [n for n in (*cq.pontos_de_controle(self.croqui), *self.croqui.apoios) if not cq.mesmo(n, de)]

    def apontar(self, q, modificadores=Qt.KeyboardModifier.NoModifier) -> None:
        self._ajuste()
        p = self.no_plano(q)
        origem = self.marcados[-1] if self.marcados else None
        if self.ferramenta in SEM_PONTO or self._pondo_a_linha():
            self.captura, self._eixo = None, ""
        else:
            self.captura, self._eixo = cq.capturar(self.croqui, p, RAIO_PX / self._escala, origem), ""
            if self.captura is not None:
                p = self.captura.ponto
            elif origem is not None:
                p, self._eixo = cq.no_eixo(origem, p, ORTO_PX / self._escala, bool(modificadores & Qt.KeyboardModifier.ShiftModifier))
        self._cursor = p
        if self.ferramenta == SELECIONAR:
            pega = self._no_em(q) is not None or any(self.lugar_do_cadeado(k).contains(q) for k in self._cadeados())
            self.setCursor(Qt.CursorShape.PointingHandCursor if pega or self.barra_em(q) else Qt.CursorShape.ArrowCursor)
        x, z = self.de_pe(p)
        self.cursorMudou.emit(f"X {metros(x)}   Z {metros(z)} m" + (f"   {cq.dito(self.croqui, self.captura.tipo)}" if self.captura else ""))
        self.update()

    @property
    def quantos(self) -> int:
        """Os pontos que a ferramenta pede: o montante sai de um clique só no banzo."""
        return 1 if self._de_um_clique else PONTOS[self.ferramenta]

    @property
    def _de_um_clique(self) -> bool:
        return self.ferramenta == BARRA and self.funcao == cq.MONTANTE

    def _pondo_a_linha(self) -> bool:
        """O último ponto da cota é onde passa a linha dela: não se prende em nada."""
        return self.ferramenta in (COTA, COTA_ANGULAR) and len(self.marcados) == PONTOS[self.ferramenta] - 1

    @property
    def cursor_no_plano(self):
        return self._cursor

    def definir_ferramenta(self, nome: str) -> None:
        self.ferramenta, self.marcados, self.captura, self.medida = nome, [], None, None
        self._pegou, self._arrastando, self._eixo, self._janela = None, False, "", None
        self.setCursor(Qt.CursorShape.ArrowCursor if nome == SELECIONAR else Qt.CursorShape.CrossCursor)
        self.update()

    def marcar(self, ponto) -> None:
        if self.ferramenta in SEM_PONTO or ponto is None or self.marcados and cq.mesmo(ponto, self.marcados[-1]) and not self._pondo_a_linha():
            return
        self.medida = None
        self.marcados.append(tuple(ponto))
        if len(self.marcados) >= self.quantos:
            prontos, self.marcados = self.marcados, []
            if self.ferramenta in (DISTANCIA, ANGULO):
                self.medida = self.ferramenta, prontos
            self.pontosMarcados.emit(self.ferramenta, prontos)
        self.update()

    def largar(self) -> bool:
        """Esc ou botão direito: tira o que está marcado ou medido. False quando não havia nada."""
        havia = bool(self.marcados or self.medida or self._pegou)
        self.marcados, self.medida, self._pegou, self._arrastando = [], None, None, False
        self.update()
        return havia

    # --- desenho --------------------------------------------------------------------------------------------------
    def paintEvent(self, _ev) -> None:  # noqa: N802
        self._ajuste()
        p = pintor(self, self, QPainter)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        self._referencias(p)
        self._apoios(p)
        for k, b in sorted(self.croqui.barras.items(), key=lambda x: (x[0] in self.selecao, cq.do_banzo(x[0]))):
            self._barra(p, k, b)
        self._nos(p)
        for i, x in enumerate(self.croqui.cotas):
            self._cota(p, x, QColor(CORES.selecao_vista if i == self.cota_escolhida else lm.POR_CHAVE["cotas"].cor))
        for x in self.cotas_de_altura():
            self._cota(p, x, QColor(CORES.texto))
        for a in self.atencoes:
            self._atencao(p, self.na_tela(a.ponto))
        for k in self._cadeados():
            self._cadeado(p, k)
        self._na_mao(p)
        p.end()

    def _referencias(self, p) -> None:
        eixo = self.na_tela((0.0, 0.0)).x()
        for nome, a, b in self.referencias:
            a, b = self.na_tela(a), self.na_tela(b)
            p.setPen(_caneta(CORES.borda_forte, 5.0))
            p.drawLine(a, b)
            p.setPen(QColor(CORES.texto_secundario))
            if self.croqui.pilar:                             # só as vigas e os banzos que chegam nele, na ponta de fora
                longe = max(a, b, key=lambda q: abs(q.x() - eixo))
                if abs(a.y() - b.y()) < 0.3 * abs(a.x() - b.x()):
                    largura = QFontMetricsF(p.font()).horizontalAdvance(nome)
                    p.drawText(longe + QPointF(0.0 if longe.x() < eixo else -largura, 16), nome)
                continue
            deitada = abs(a.x() - b.x()) >= abs(a.y() - b.y())
            p.drawText(a + QPointF(8, -8) if deitada else QPointF(a.x() + 10, min(max(a.y(), b.y()), self.height() - 12.0)), nome)

    def _apoios(self, p) -> None:
        if self.croqui.pilar:
            pes = [self.na_tela(q) for q in self.croqui.apoios]
            for q in pes:
                desenhar_apoio(p, q, nm.ENGASTADO if self.pe_engastado else nm.ARTICULADO, QColor(CORES.texto))
            if pes:
                self._texto(p, QPointF(sum(q.x() for q in pes) / len(pes), pes[0].y() + 33), f"Base   {formatar_numero(self.cotas_do_apoio[0] + 0.0, 2)}", QColor(CORES.texto))
            return
        for i, (q, cota) in enumerate(zip(map(self.na_tela, self.croqui.apoios), self.cotas_do_apoio), 1):
            desenhar_apoio(p, q, nm.ARTICULADO, QColor(CORES.texto))
            self._texto(p, QPointF(q.x(), q.y() + 33), f"Apoio {i}   {formatar_numero(cota + 0.0, 2)}", QColor(CORES.texto))

    def _barra(self, p, chave: str, b: cq.Barra) -> None:
        escolhida = chave in self.selecao
        p.setBrush(Qt.BrushStyle.NoBrush)
        pontos = [cq.ponto_em(b, i / 32) for i in range(33)] if b.flecha else b.pontas
        linha = QPolygonF([self.na_tela(q) for q in pontos])
        if escolhida:
            p.setPen(_caneta(CORES.selecao_vista, 7.0))
            p.drawPolyline(linha)
        p.setPen(_caneta(cor_da(cq.funcao(chave)), 3.0 if cq.do_banzo(chave) else 2.0))
        p.drawPolyline(linha)
        if self.nomes:
            self._nome(p, chave, b)

    def _nome(self, p, chave: str, b: cq.Barra) -> None:
        a, c = (self.na_tela(q) for q in sorted(b.pontas))
        d = math.hypot(c.x() - a.x(), c.y() - a.y())
        if d < 34:
            return
        meio = self.na_tela(cq.ponto_em(b, 0.62 if b.a <= b.b else 0.38))
        ang = math.degrees(math.atan2(c.y() - a.y(), c.x() - a.x()))
        p.save()
        p.translate(meio)
        p.rotate(ang - 180 if ang >= 89.5 else ang + 180 if ang < -90.5 else ang)
        p.setPen(cor_da(cq.funcao(chave)) if CORES.fundo_vista.upper() > "#888888" else QColor(CORES.texto))
        embaixo = chave.startswith("BS" if self.croqui.pilar else "BI")          # por fora: no pilar, a letra de pé tem o «embaixo» à direita
        p.drawText(QRectF(-30, 5 if embaixo else -20, 60, 15), Qt.AlignmentFlag.AlignCenter, cq.no_pilar(chave) if self.croqui.pilar else chave)
        p.restore()

    def _nos(self, p) -> None:
        p.setPen(_caneta(CORES.fundo_vista, 1.0))
        p.setBrush(QColor(CORES.texto))
        for n in cq.nos(self.croqui):
            p.drawEllipse(self.na_tela(n), 3.5, 3.5)
        p.setPen(_caneta(CORES.petroleo, 2.0))
        p.setBrush(QColor(CORES.fundo_vista))
        for n in cq.pontos_de_controle(self.croqui):          # os quadrados se arrastam e levam a forma
            q = self.na_tela(n)
            p.drawRect(QRectF(q.x() - 5, q.y() - 5, 10, 10))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _atencao(self, p, q: QPointF) -> None:
        c = q + QPointF(0, -20)
        p.setPen(_caneta(CORES.fundo_vista, 1.5))
        p.setBrush(QColor(CORES.ambar))
        p.drawPolygon(QPolygonF([c + QPointF(0, -10), c + QPointF(11, 9), c + QPointF(-11, 9)]))
        p.setPen(_caneta("#FFFFFF", 2.2))
        p.drawLine(c + QPointF(0, -3), c + QPointF(0, 3))
        p.drawPoint(c + QPointF(0, 6.3))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _cadeado(self, p, chave: str) -> None:
        r, travada = self.lugar_do_cadeado(chave), self.croqui.barras[chave].travada
        cor = QColor(CORES.petroleo if travada else CORES.texto_secundario)
        corpo = QRectF(r.center().x() - 6, r.center().y() - 1, 12, 9)
        p.setPen(_caneta(CORES.fundo_vista, 5.0))
        p.setBrush(QColor(CORES.fundo_vista))
        p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 2, 2)
        arco = QPainterPath()
        x0, x1, y = corpo.left() + 2.5, corpo.right() - 2.5, corpo.top()
        arco.moveTo(x0, y)
        arco.lineTo(x0, y - 2)
        arco.arcTo(QRectF(x0, y - 6.5, x1 - x0, 8), 180, -180)
        if travada:
            arco.lineTo(x1, y)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_caneta(cor, 1.8))
        p.drawPath(arco)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(cor)
        p.drawRoundedRect(corpo, 1.5, 1.5)
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _texto(self, p, centro: QPointF, texto: str, cor: QColor, moldura: bool = False) -> None:
        m = QFontMetricsF(p.font())
        r = QRectF(0, 0, m.horizontalAdvance(texto) + 8, m.height() + 2)
        r.moveCenter(centro)
        fundo = QColor(CORES.fundo_painel if moldura else CORES.fundo_vista)
        p.setPen(_caneta(CORES.ambar, 1.0) if moldura else Qt.PenStyle.NoPen)
        p.setBrush(fundo)
        p.drawRoundedRect(r, 3, 3)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(cor)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)

    def _cota(self, p, x: cq.Cota, cor: QColor) -> None:
        p.setPen(_caneta(cor, 1.0))
        if x.tipo == cq.ANGULAR:
            self._arco(p, x.pontos, x.lugar, cor)
            return
        a, b, valor = cq.linha_da_cota(x)
        for de, ate in zip(x.pontos, (a, b)):
            p.drawLine(self.na_tela(de), self.na_tela(ate))
        qa, qb = self.na_tela(a), self.na_tela(b)
        p.drawLine(qa, qb)
        p.setPen(_caneta(cor, 2.0))
        for q in (qa, qb):
            p.drawLine(q + QPointF(-4, 4), q + QPointF(4, -4))
        self._texto(p, (qa + qb) / 2, formatar_numero(valor, 3), cor)

    def cotas_de_altura(self) -> list[cq.Cota]:
        """A altura dos montantes das pontas, por fora da treliça, e a do central, ao lado dele. No pilar, a altura dele e a largura na base e no topo.
        Acompanham o desenho, também durante o arrasto."""
        if self.croqui.pilar:
            return self._cotas_do_pilar()
        saida, chaves = [], cq.montantes_cotados(self.croqui)
        for i, k in enumerate(chaves):
            a, b = sorted(self.croqui.barras[k].pontas, key=lambda q: q[1])
            lado = -44.0 if i == 0 and a[0] < self.croqui.vao / 2 else 44.0 if i == len(chaves) - 1 else 30.0
            saida.append(cq.Cota(cq.LINEAR, (a, b), (a[0] + lado / self._escala, (a[1] + b[1]) / 2)))
        return saida

    def _cotas_do_pilar(self) -> list[cq.Cota]:
        c, px, saida = self.croqui, 1 / self._escala, []
        banzos = [[q for k, b in c.barras.items() if k.startswith(letra) for q in b.pontas] for letra in ("BI", "BS")]
        for ponta, lugar in ((min, -58 * px), (max, 34 * px)):
            if all(banzos):
                a, b = (ponta(x) for x in banzos)
                if abs(a[1] - b[1]) > cq.TOL:
                    saida.append(cq.Cota(cq.LINEAR, (a, b), (ponta(a[0], b[0]) + lugar, (a[1] + b[1]) / 2)))
        if banzos[0]:
            de, ate = min(banzos[0]), max(banzos[0])
            saida.append(cq.Cota(cq.LINEAR, (de, ate), ((de[0] + ate[0]) / 2, min(q[1] for q in banzos[0]) - 64 * px)))
        return saida

    def _arco(self, p, pontos, lugar, cor: QColor) -> None:
        a, v, b = (self.na_tela(q) for q in pontos)
        raio = max(14.0, math.hypot(*((d := self.na_tela(lugar) - v).x(), d.y())))
        de, ate = (math.degrees(math.atan2(-(q.y() - v.y()), q.x() - v.x())) for q in (a, b))
        gira = (ate - de + 180.0) % 360.0 - 180.0
        p.setPen(_caneta(cor, 1.0, Qt.PenStyle.DashLine))
        p.drawLine(v, a)
        p.drawLine(v, b)
        p.setPen(_caneta(cor, 1.4))
        p.drawArc(QRectF(v.x() - raio, v.y() - raio, 2 * raio, 2 * raio), round(16 * de), round(16 * gira))
        meio = math.radians(de + gira / 2)
        self._texto(p, v + QPointF(raio * math.cos(meio), -raio * math.sin(meio)), f"{formatar_numero(cq.angulo(*pontos), 1)}°", cor)

    def _na_mao(self, p) -> None:
        ambar = QColor(CORES.ambar)
        if self._arrastando and self._pegou is not None:
            de = self.na_tela(self._pegou[1])
            p.setPen(_caneta(CORES.ambar, 1.0, Qt.PenStyle.DashLine))          # a referência: a horizontal e a vertical de onde o ponto saiu
            if not self._pegou[0] or not self.croqui.pilar:          # o montante só corre ao longo da treliça
                p.drawLine(QPointF(0, de.y()), QPointF(self.width(), de.y()))
            if not self._pegou[0] or self.croqui.pilar:
                p.drawLine(QPointF(de.x(), 0), QPointF(de.x(), self.height()))
            if self._cursor is not None:
                q, (x, z) = self.na_tela(self._cursor), self.de_pe([self._cursor[i] - self._pegou[1][i] for i in (0, 1)])
                texto = "   ".join(f"{n} {metros(v)}" for n, v in (("dX", x), ("dZ", z)) if abs(v) > 5e-4) or "0,000"
                self._texto(p, q + QPointF(58, -24), texto, QColor(CORES.texto), True)
            return
        if self.ferramenta == INVERTER:
            for k, b in self.invertido.items():
                p.setPen(_caneta(cor_da(cq.funcao(k)), 2.0, Qt.PenStyle.DashLine))
                p.drawLine(*map(self.na_tela, b.pontas))
        if self._janela is not None:
            p.setPen(_caneta(CORES.petroleo, 1.2, Qt.PenStyle.DashLine))
            p.drawRect(QRectF(*self._janela).normalized())
            return
        if self.medida is not None:
            self._medida(p, *self.medida)
        if self._cursor is None or self.ferramenta == SELECIONAR:
            return
        alvo = self.na_tela(self._cursor)
        if self.ferramenta == APAGAR:
            chave, no = self._alvo(alvo)
            p.setPen(_caneta(CORES.vermelho, 5.0))
            if no is not None:
                p.drawEllipse(self.na_tela(no), 9, 9)
            elif chave:
                b = self.croqui.barras[chave]
                p.drawPolyline(QPolygonF([self.na_tela(cq.ponto_em(b, i / 32)) for i in range(33)]))
            return
        if self.ferramenta in (INVERTER, A_ESPELHAR):
            return
        pontos = [*self.marcados, self._cursor]
        p.setPen(_caneta(CORES.ambar, 2.0))
        if self._de_um_clique:
            if (pontas := cq.montante_em(self.croqui, self._cursor)) is not None:          # a prévia
                p.setPen(_caneta(cor_da(self.funcao), 2.4, Qt.PenStyle.DashLine))
                p.drawLine(*map(self.na_tela, pontas))
                try:
                    novo = cq.criar_montante(self.croqui, self._cursor)[0]
                except cq.CroquiInvalido:
                    novo = self.croqui
                p.setPen(_caneta(cor_da(cq.DIAGONAL), 2.0, Qt.PenStyle.DashLine))          # a diagonal do painel, partida em duas
                for k, b in novo.barras.items():
                    if k[:1] == "D" and b != self.croqui.barras.get(k):
                        p.drawLine(*map(self.na_tela, b.pontas))
                self._texto(p, alvo + QPointF(70, 26), f"{metros(math.dist(*pontas))} m", QColor(CORES.texto), True)
        elif self.ferramenta == ESPELHAR:
            p.setPen(_caneta(CORES.petroleo, 1.4, Qt.PenStyle.DashDotLine))
            if self.croqui.pilar:
                p.drawLine(QPointF(0.0, alvo.y()), QPointF(float(self.width()), alvo.y()))
            else:
                p.drawLine(QPointF(alvo.x(), 0.0), QPointF(alvo.x(), float(self.height())))
            for k, b in self.espelhado(self._cursor).items() if self.espelhado else ():
                p.setPen(_caneta(cor_da(cq.funcao(k)), 2.0, Qt.PenStyle.DashLine))
                p.drawPolyline(QPolygonF([self.na_tela(cq.ponto_em(b, i / 32)) for i in range(33)]))
        elif self.ferramenta == DIVIDIR and self.marcados:
            p.drawLine(self.na_tela(self.marcados[0]), alvo)
            novo = self.dividido(*pontos) if self.dividido else None
            for k, b in novo.barras.items() if novo is not None else ():
                if k not in self.croqui.barras:
                    p.setPen(_caneta(cor_da(cq.funcao(k)), 2.0, Qt.PenStyle.DashLine))
                    p.drawLine(*map(self.na_tela, b.pontas))
        elif self.ferramenta == BARRA and self.marcados:
            p.setPen(_caneta(cor_da(self.funcao), 2.4, Qt.PenStyle.DashLine))
            p.drawLine(self.na_tela(self.marcados[0]), alvo)
            self._texto(p, alvo + QPointF(70, 26), self.texto_da_distancia(*pontos), QColor(CORES.texto), True)
        elif self.ferramenta == DISTANCIA and self.marcados:
            self._medida(p, DISTANCIA, pontos)
        elif self.ferramenta == COTA and self.marcados:
            if len(self.marcados) == 1:
                p.drawLine(self.na_tela(self.marcados[0]), alvo)
            else:
                self._cota(p, cq.Cota(cq.LINEAR, tuple(self.marcados), self._cursor), ambar)
        elif self.ferramenta in (ANGULO, COTA_ANGULAR) and self.marcados:
            vertice = self.na_tela(self.marcados[0])
            if len(self.marcados) == 1:
                p.drawLine(vertice, alvo)
            elif len(self.marcados) == 2:
                self._medida(p, ANGULO, pontos)
            else:
                self._arco(p, (self.marcados[1], self.marcados[0], self.marcados[2]), self._cursor, ambar)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ambar)
        for q in self.marcados:
            p.drawEllipse(self.na_tela(q), 4, 4)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if self.captura is not None:
            p.setPen(_caneta(CORES.ambar, 2.0))
            if self.captura.tipo in (cq.NO, cq.APOIO):
                p.drawRect(QRectF(alvo.x() - 7, alvo.y() - 7, 14, 14))
            else:
                p.drawPolygon(QPolygonF([alvo + QPointF(-7, 0), alvo + QPointF(0, -7), alvo + QPointF(7, 0), alvo + QPointF(0, 7)]))
            p.drawText(alvo + QPointF(12, -10), cq.dito(self.croqui, self.captura.tipo))

    def texto_da_distancia(self, a, b) -> str:
        a, b = self.de_pe(a), self.de_pe(b)
        d = math.dist(a, b)
        if d <= cq.TOL:
            return "0,000 m"
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        return f"{metros(d)} m   {formatar_numero(ang + 0.0, 1)}°"

    def _medida(self, p, ferramenta: str, pontos) -> None:
        p.setPen(_caneta(CORES.ambar, 2.0))
        if ferramenta == DISTANCIA:
            a, b = (self.na_tela(q) for q in pontos)
            p.drawLine(a, b)
            self._texto(p, (a + b) / 2 + QPointF(0, -16), self.texto_da_distancia(*pontos), QColor(CORES.texto), True)
            return
        vertice, a, b = pontos
        self._arco(p, (a, vertice, b), (vertice[0] + 46.0 / self._escala, vertice[1]), QColor(CORES.ambar))
