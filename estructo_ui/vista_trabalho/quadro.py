"""O desenho da vista de trabalho (MET.20c): o plano em verdadeira grandeza, onde se lança, e a posição dele no edifício.

Só pinta e capta o mouse; o conteúdo e as capturas vêm de `aplicacoes.vista_de_trabalho`.
Mouse: esquerdo escolhe ou marca o ponto, botão do meio arrasta, a roda aproxima no cursor, o direito larga o traço.
"""
from __future__ import annotations

import math
from itertools import groupby

import numpy as np
from PySide6.QtCore import QLineF, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import QWidget

from estructo.aplicacoes import vista_de_trabalho as av
from estructo.aplicacoes.lancar_pecas import medidas
from estructo.geometria.guardados import Guardados
from estructo.modelo import nos_metalicos as nm
from estructo.unidades import formatar_numero
from estructo_ui.tema import CORES
from estructo_ui.vista_trabalho.pontas import ANDOU_PX, AlcasDoQuadro

RAIO_CAPTURA_PX, ESCOLHA_PX, MARGEM_PX = 14, 6, 60
PE_PX = 40
SELECIONAR, BARRA, PLANO_2, PLANO_3 = "selecionar", "barra", "plano2", "plano3"
PLANO_FACE = "plano_face"                # AS.9z: o plano de trabalho pela face de uma peça, no 3D
DE_PLANO = (PLANO_2, PLANO_3, PLANO_FACE)
NO_PLANO = 0.001                         # m: até aqui o ponto capturado já está no plano, e vale ele mesmo
TIRANTE = "tirante"                      # MET.39: lança como a `BARRA`, já com o perfil, a função e os extremos do tirante
LIGACAO = "ligacao"                                            # MET.28: escolhe as peças que a ligação une
MACRO, MACRO_NAS_BARRAS = "macro", "macro_barras"             # MET.20d: a macro por pontos e a que se apoia em barras escolhidas
CHAPA, CONTORNO, PARAFUSOS = "chapa", "chapa_contorno", "parafusos"      # MET.25
DE_PECAS = (CHAPA, CONTORNO, PARAFUSOS)                       # as que capturam cantos e faces das peças
AJUSTE, AJUSTE_1, AJUSTE_2, AJUSTE_3 = "ajuste", "ajuste_1_ponto", "ajuste_2_pontos", "ajuste_3_pontos"      # MET.34: escolhe peças ou marca pontos para as ferramentas de ajuste
COM_CORPO = (*DE_PECAS, AJUSTE_1, AJUSTE_2, AJUSTE_3)
PONTOS = {BARRA: 2, PLANO_2: 2, PLANO_3: 3, MACRO: 2, CHAPA: 2, AJUSTE_1: 1, AJUSTE_2: 2, AJUSTE_3: 3}      # a do contorno acaba quando ele fecha
ESCOLHEM = (SELECIONAR, MACRO_NAS_BARRAS, LIGACAO, AJUSTE)
PASSO_ORTO = math.radians(45.0)
_FORMAS = Guardados(1 << 14)                                  # MT.1: o contorno e as arestas de cada peça, prontos para o Qt


def _caneta(cor, largura: float = 1.0, estilo=Qt.PenStyle.SolidLine) -> QPen:
    p = QPen(QColor(cor), largura, estilo)
    p.setCosmetic(True)
    return p


def pintor(tela: QWidget, onde, tipo=QPainter) -> QPainter:
    p = tipo(onde)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    fonte = QFont(tela.font())
    fonte.setPixelSize(12)
    p.setFont(fonte)
    return p


def fundo_em_imagem(tela: QWidget, pintar, tipo=QPainter) -> QPixmap:
    """O que não acompanha o cursor, pintado uma vez por `pintar(p)` (MT.1)."""
    razao = tela.devicePixelRatioF()
    imagem = QPixmap(tela.size() * razao)
    imagem.setDevicePixelRatio(razao)
    imagem.fill(QColor(CORES.fundo_vista))
    p = pintor(tela, imagem, tipo)
    pintar(p)
    p.end()
    return imagem


def cores_do_tema() -> tuple:
    return tuple(getattr(CORES, c) for c in ("fundo_vista", "texto", "texto_secundario", "borda", "borda_forte", "petroleo", "ambar", "vermelho",
                                             "selecao_vista"))


def desenhar_scu(p, scu, na_tela, em_uso: bool) -> None:
    """MET.34: os três eixos na origem, com X e Y fechando o quadrado do plano. Fora de uso, só os eixos, mais finos."""
    o, um = na_tela(scu.origem), [na_tela(tuple(a + b for a, b in zip(scu.origem, d))) for d in (scu.u, scu.v, scu.normal)]
    maior = max(math.hypot(q.x() - o.x(), q.y() - o.y()) for q in um) or 1.0
    k = (54.0 if em_uso else 34.0) / maior                       # o eixo mais comprido na tela tem sempre o mesmo tamanho
    x, y, z = (o + (q - o) * k for q in um)
    if em_uso:
        fundo = QColor("#4472C4")
        fundo.setAlpha(46)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fundo)
        p.drawPolygon(QPolygonF([o, x, x + y - o, y]))
        p.setBrush(Qt.BrushStyle.NoBrush)
    for nome, fim, cor in (("X", x, "#C0504D"), ("Y", y, "#4E9A57"), ("Z", z, "#4472C4")):
        d = math.hypot(fim.x() - o.x(), fim.y() - o.y())
        if d < 5.0:                                              # de ponta para quem olha
            continue
        p.setPen(_caneta(cor, 2.6 if em_uso else 1.6))
        p.drawLine(o, fim)
        fora = fim + (fim - o) * (9.0 / d)
        p.drawText(QRectF(fora.x() - 8, fora.y() - 8, 16, 16), Qt.AlignmentFlag.AlignCenter, nome)


class Ocupados:
    """Os lugares da tela que já têm texto, em quadrados de `LADO` px."""
    LADO = 6
    ANTES, DEPOIS = 1000, 9000                                 # colunas fora da tela em que tudo o que está longe cai junto

    def __init__(self) -> None:
        self._linhas: dict[int, int] = {}                      # linha → colunas ocupadas, um bit cada (MT.1)

    @classmethod
    def _de(cls, r: QRectF) -> tuple[range, int]:
        x0, x1 = (min(max(int(v // cls.LADO), -cls.ANTES), cls.DEPOIS) + cls.ANTES for v in (r.left(), r.right()))
        return range(int(r.top() // cls.LADO), int(r.bottom() // cls.LADO) + 1), ((1 << (x1 - x0 + 1)) - 1) << x0

    def copia(self) -> "Ocupados":
        nova = Ocupados()
        nova._linhas = dict(self._linhas)
        return nova

    def append(self, r: QRectF) -> None:
        linhas, colunas = self._de(r)
        for y in linhas:
            self._linhas[y] = self._linhas.get(y, 0) | colunas

    def quadrados(self, meios: np.ndarray, d: float) -> None:
        """O mesmo que um `append` do quadrado de meio lado `d` em volta de cada ponto (n × 2)."""
        if not len(meios):
            return
        lo, hi = ((v // self.LADO).clip(-1e6, 1e6).astype(int) for v in (meios - d, meios + d))
        lo[:, 0], hi[:, 0] = (v[:, 0].clip(-self.ANTES, self.DEPOIS) + self.ANTES for v in (lo, hi))
        linhas = self._linhas
        for x0, y0, x1, y1 in {*map(tuple, np.concatenate([lo, hi], axis=1).tolist())}:
            colunas = ((1 << (x1 - x0 + 1)) - 1) << x0
            for y in range(y0, y1 + 1):
                linhas[y] = linhas.get(y, 0) | colunas

    def toca(self, r: QRectF) -> bool:
        linhas, colunas = self._de(r)
        return any(self._linhas.get(y, 0) & colunas for y in linhas)

    @classmethod
    def lugar(cls, rs) -> tuple[tuple[int, int], ...]:
        """As linhas e as colunas dos retângulos juntos, para `cabe` e `ocupar`."""
        linhas: dict[int, int] = {}
        for r in rs:
            ys, colunas = cls._de(r)
            for y in ys:
                linhas[y] = linhas.get(y, 0) | colunas
        return tuple(linhas.items())

    def cabe(self, lugar) -> bool:
        linhas = self._linhas
        for y, colunas in lugar:
            if linhas.get(y, 0) & colunas:
                return False
        return True

    def ocupar(self, lugar) -> None:
        for y, colunas in lugar:
            self._linhas[y] = self._linhas.get(y, 0) | colunas

    @staticmethod
    def girado(meio: QPointF, ang: float, largura: float, altura: float) -> list[QRectF]:
        """O texto de `largura` × `altura` girado de `ang` graus em torno do meio dele, em quadrados ao longo da linha."""
        n, ux, uy = max(1, math.ceil(largura / altura)), math.cos(math.radians(ang)), math.sin(math.radians(ang))
        passos = [((i + 0.5) / n - 0.5) * largura for i in range(n)]
        return [QRectF(meio.x() + s * ux - altura / 2, meio.y() + s * uy - altura / 2, altura, altura) for s in passos]


class DepoisDoQuadro:
    """MT.1: no clique, o quadro com a peça realçada sai antes do resto (a árvore, o painel e as outras telas)."""
    no_clique = False                            # dentro de um evento do mouse
    _depois = ()

    def clicando(self, emitir, *args) -> None:
        self.no_clique = True
        try:
            emitir(*args)
        finally:
            self.no_clique = False

    def depois_de_pintar(self, fazer) -> None:
        self._depois = (*self._depois, fazer)
        self.update()

    def _pintado(self) -> None:
        if self._depois:
            QTimer.singleShot(0, self, self._fazer_o_resto)

    def _fazer_o_resto(self) -> None:
        depois, self._depois = self._depois, ()
        for fazer in depois:
            fazer()


def desenhar_apoio(p, q: QPointF, vinculo: str, cor: QColor) -> None:
    """Os símbolos da estática: hachura no engaste, triângulo na articulação, losango no personalizado e anel no livre."""
    x, y = q.x(), q.y() + 3
    p.setPen(_caneta(cor, 1.5))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if vinculo == nm.LIVRE:
        p.drawEllipse(q, 7, 7)
        return
    if vinculo == nm.ARTICULADO:
        p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x - 8, y + 12), QPointF(x + 8, y + 12)]))
        y += 12
    elif vinculo == nm.OUTRO:
        p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x - 7, y + 7), QPointF(x, y + 14), QPointF(x + 7, y + 7)]))
        return
    p.drawLine(QPointF(x - 11, y), QPointF(x + 11, y))
    for i in range(-2, 4):
        p.drawLine(QPointF(x + 4 * i - 1, y), QPointF(x + 4 * i - 5, y + 5))


class QuadroVista(AlcasDoQuadro, QWidget, DepoisDoQuadro):
    menuPedido = Signal(str, QPoint)             # MET.30: botão direito numa peça, com nenhum ponto marcado: id e lugar na tela
    pecaClicada = Signal(str, bool)              # id ("" no vazio), somando à seleção
    pontosMarcados = Signal(str, object)         # ferramenta e os pontos do edifício (x, y, cota)
    cursorMudou = Signal(str)
    marcadosMudaram = Signal()                   # AS.11b: mais um ponto na ferramenta, ou nenhum
    pontaMovida = Signal(str, int, object, object)         # IU.TM3: id, ponta, de onde e para onde
    alcaPega, alcaSolta = Signal(), Signal()

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(420, 320)
        self.conteudo = av.Conteudo(av.VistaTrabalho("", (0.0, 0.0, 0.0)))
        self.selecao: frozenset[str] = frozenset()
        self.unifilar = False                                 # IU.EX3: as barras sem o corpo
        self.apoios: list[tuple[tuple, str]] = []             # (ponto no plano, vínculo), do unifilar
        self.mostrar_rotulos = True                           # MET.27: o nome e o perfil ao lado de cada peça
        self.em_conjunto = False                              # MET.26: a seleção é um conjunto inteiro, em vermelho
        self.ferramenta = SELECIONAR
        self.rotulo_do_traco = None              # (a, b) → texto ao lado do traço
        self.mostrar_fora = False
        self.cores: dict[str, str] = {}          # do layer de cada peça de aço
        self.sem_nome: set[str] = set()          # montantes e diagonais das macros: o nome só com a barra escolhida, senão cobrem o desenho
        self.vaos: list = []                     # AS.9z3: o contorno, no edifício, das aberturas que a vista mostra
        self.areas: list = []                    # AS.9z4: (contorno no edifício, nome, se está escolhida) das águas que se clicam
        self.previa: list = []                   # pontas, no edifício, das barras que a macro vai criar
        self.grade_de_parafusos = None           # pontos no plano → lugares e raio, com o grupo ainda no cursor
        self.pontos_do_grupo, self.grupo_em_circulo = 1, False      # AS.7d: quantos cliques a distribuição dos furos e parafusos pede
        self.previa_do_traco = None              # (a, b) → pontas, com o segundo ponto ainda no cursor
        self.marcados: list = []                 # pontos do edifício já marcados
        self.captura: av.Captura | None = None
        self.preso_no_plano = False                           # AS.9z: a captura fora do plano da vista vale pela projeção nele
        self._cursor: tuple[float, float] | None = None
        self._centro, self._escala, self._ajustar = (0.0, 0.0), 40.0, True
        self._arrasto = None
        self._fundo, self._estado_pintado, self._versao = None, None, 0
        self.scu, self.scu_em_uso = None, False  # MET.34: o sistema de coordenadas do usuário, com o ícone dele
        self.onde_clicou = QPointF()
        self._pegou_em = None                    # onde a alça foi pega, enquanto o botão não solta
        self._iniciar_alcas()
        from estructo_ui.vista_trabalho.alcas import Editor   # aqui: `alcas` usa as canetas deste módulo
        self.ordem: list[tuple[str, tuple]] = []              # MET.36: as peças clicadas para ligar e onde vai o número
        self.ultimo_clique = None
        self.editor = Editor(self, lambda q: self.na_tela(self.conteudo.vista.no_plano(q)[:2]))
        from estructo_ui.vista_trabalho.soldar import Simbolos
        self.simbolos = Simbolos(self)                        # MET.41

    # --- conteúdo -------------------------------------------------------------------------------------------------
    def definir_conteudo(self, conteudo, enquadrar: bool = False) -> None:
        self.conteudo, self.captura = conteudo, None
        self._versao += 1
        self._ajustar = self._ajustar or enquadrar
        self.update()

    def definir_ferramenta(self, nome: str) -> None:
        if nome != self.ferramenta:
            self.ferramenta, self.marcados = nome, []
        self.setCursor(Qt.CursorShape.ArrowCursor if nome in ESCOLHEM else Qt.CursorShape.CrossCursor)
        self.update()

    def largar_traco(self) -> bool:
        """Esc ou botão direito: tira o ponto já marcado. False quando não havia nenhum."""
        if self.largar_alca():
            self.captura = self._pegou_em = None
            return True
        havia, self.marcados = bool(self.marcados), []
        if havia:
            self.marcadosMudaram.emit()
        self.update()
        return havia

    # --- câmera ---------------------------------------------------------------------------------------------------
    def enquadrar(self) -> None:
        self._ajustar = True
        self.update()

    def _ajuste(self) -> None:
        if self._ajustar and self.width() > 0:
            x0, y0, x1, y1 = self.conteudo.caixa
            self._centro = ((x0 + x1) / 2, (y0 + y1) / 2)
            self._escala = min((self.width() - 2 * MARGEM_PX) / max(x1 - x0, 1.0), (self.height() - 2 * MARGEM_PX - PE_PX) / max(y1 - y0, 1.0))
            self._escala = min(400.0, max(self._escala, 0.5))
            self._centro = (self._centro[0], self._centro[1] - PE_PX / 2 / self._escala)      # o pé é dos eixos X, Y e Z
            self._ajustar = False

    def na_tela(self, p) -> QPointF:
        return QPointF(self.width() / 2 + (p[0] - self._centro[0]) * self._escala,
                       self.height() / 2 - (p[1] - self._centro[1]) * self._escala)

    def no_plano(self, pos) -> tuple[float, float]:
        return (self._centro[0] + (pos.x() - self.width() / 2) / self._escala,
                self._centro[1] - (pos.y() - self.height() / 2) / self._escala)

    # --- mouse ----------------------------------------------------------------------------------------------------
    def wheelEvent(self, ev) -> None:  # noqa: N802
        antes = self.no_plano(ev.position())
        self._escala = min(4000.0, max(0.5, self._escala * 1.2 ** (ev.angleDelta().y() / 120.0)))
        depois = self.no_plano(ev.position())
        self._centro = (self._centro[0] + antes[0] - depois[0], self._centro[1] + antes[1] - depois[1])
        self.update()

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        self.setFocus()
        if self.simbolos.apertar(ev) or self.editor.apertar(ev):
            return
        if ev.button() == Qt.MouseButton.MiddleButton:
            self._arrasto = ev.position()
        elif ev.button() == Qt.MouseButton.RightButton:
            if not self.largar_traco():              # com traço começado, o botão direito só o larga
                peca = av.peca_no_ponto(self.conteudo, self.no_plano(ev.position()), ESCOLHA_PX / self._escala)
                if peca is not None:
                    self.menuPedido.emit(peca.id, ev.globalPosition().toPoint())
        elif ev.button() == Qt.MouseButton.LeftButton:
            if self.alca is None and self.ferramenta == SELECIONAR and (k := self.alca_em(ev.position())) is not None:
                self.pegar_alca(k)
                self._pegou_em = ev.position()
                return
            self.apontar(ev.position(), ev.modifiers())
            if self.alca is not None:                              # o segundo clique
                self.soltar_alca(self._destino())
            elif self.ferramenta in ESCOLHEM:
                self.onde_clicou = ev.position()
                self.ultimo_clique = ev.position()
                peca = av.peca_no_ponto(self.conteudo, self._cursor, ESCOLHA_PX / self._escala)
                self.clicando(self.pecaClicada.emit, peca.id if peca else "", bool(ev.modifiers() & Qt.KeyboardModifier.ControlModifier))
            else:
                self.marcar(self._destino())

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        if self._arrasto is not None:
            d = ev.position() - self._arrasto
            self._arrasto = ev.position()
            self._centro = (self._centro[0] - d.x() / self._escala, self._centro[1] + d.y() / self._escala)
            self.update()
            return
        if self.simbolos.mover(ev) or self.editor.mover(ev):
            return
        self.apontar(ev.position(), ev.modifiers())

    def mouseReleaseEvent(self, ev) -> None:  # noqa: N802
        if self.editor.soltar(ev):
            return
        if ev.button() == Qt.MouseButton.MiddleButton:
            self._arrasto = None
        elif ev.button() == Qt.MouseButton.LeftButton and self._pegou_em is not None:
            d, self._pegou_em = ev.position() - self._pegou_em, None
            if self.alca is not None and math.hypot(d.x(), d.y()) >= ANDOU_PX:      # sem arrasto, a ponta fica presa até o segundo clique
                self.apontar(ev.position(), ev.modifiers())
                self.soltar_alca(self._destino())

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.MouseButton.MiddleButton:
            self.enquadrar()
        else:
            self.mousePressEvent(ev)

    def leaveEvent(self, _ev) -> None:  # noqa: N802
        self.editor.apontar_caixa(None)
        self._cursor = self.captura = None
        self.update()

    def apontar(self, pos, modificadores=Qt.KeyboardModifier.NoModifier) -> None:
        """O cursor: captura o ponto notável e, com Shift, trava o traço a cada 45°."""
        self._ajuste()
        p = self.no_plano(pos)
        raio, na_vista = RAIO_CAPTURA_PX / self._escala, self.conteudo.vista.no_plano
        fixo = na_vista(self.fixo_da_alca)[:2] if self.alca is not None else None
        if self.alca is not None:
            self.captura = av.capturar(self.outras or self.conteudo, p, raio, fixo, self.ultimo_ponto)
        else:
            self.captura = av.capturar(self.conteudo, p, raio, self.ultimo_ponto, no_corpo=self.ferramenta in COM_CORPO) \
                if self.ferramenta not in ESCOLHEM else None
        a = fixo or self.ultimo_ponto
        if a is not None and self.captura is None and modificadores & Qt.KeyboardModifier.ShiftModifier:
            r, ang = math.dist(a, p), round(math.atan2(p[1] - a[1], p[0] - a[0]) / PASSO_ORTO) * PASSO_ORTO
            p = (a[0] + r * math.cos(ang), a[1] + r * math.sin(ang))
        self._cursor = self.captura.ponto if self.captura else p
        self._escrever_na_mao()
        self.cursorMudou.emit(self._texto_do_cursor())
        self.update()

    @property
    def cursor_no_plano(self):
        return self._cursor

    @property
    def ultimo_ponto(self) -> tuple[float, float] | None:
        ultimo = self.origem_da_alca or (self.marcados[-1] if self.marcados else None)
        return self.conteudo.vista.no_plano(ultimo)[:2] if ultimo is not None else None

    def marcar(self, ponto) -> None:
        """Mais um ponto do edifício na ferramenta; com todos, avisa e recomeça."""
        if self.ferramenta in ESCOLHEM:
            return
        if self.ferramenta == CONTORNO and self.marcados:
            perto = RAIO_CAPTURA_PX / 2 / self._escala
            if len(self.marcados) >= 3 and math.dist(ponto, self.marcados[0]) < perto:
                self.fechar_contorno()
                return
            if math.dist(ponto, self.marcados[-1]) < 1e-6:       # o segundo clique do duplo
                return
        self.marcados.append(tuple(ponto))
        if len(self.marcados) >= (self.pontos_do_grupo if self.ferramenta == PARAFUSOS else PONTOS.get(self.ferramenta, math.inf)):
            self._entregar()
        self.marcadosMudaram.emit()
        self.update()

    def _ponto_na_tela(self, ponto) -> QPointF:
        return self.na_tela(self.conteudo.vista.no_plano(ponto)[:2])

    def _destino(self):
        if self._cursor is None:
            return None
        vista = self.conteudo.vista
        if self.captura and not (self.preso_no_plano and self.ferramenta not in DE_PLANO and abs(vista.no_plano(self.captura.espaco)[2]) > NO_PLANO):
            return self.captura.espaco
        return vista.no_espaco(*self._cursor)

    def _entregar(self) -> None:
        prontos, self.marcados = self.marcados, []
        self.pontosMarcados.emit(self.ferramenta, prontos)

    def fechar_contorno(self) -> bool:
        if self.ferramenta != CONTORNO or len(self.marcados) < 3:
            return False
        self._entregar()
        self.update()
        return True

    def keyPressEvent(self, ev) -> None:  # noqa: N802
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.fechar_contorno():
            return
        super().keyPressEvent(ev)

    def _texto_do_cursor(self) -> str:
        x, y, z = self._destino()
        texto = f"X {_m(x)}   Y {_m(y)}   Cota {_m(z)} m"
        if self.captura:
            texto += f"   {self.captura.tipo}{' ' + self.captura.nome if self.captura.nome else ''}"
        return texto

    # --- desenho --------------------------------------------------------------------------------------------------
    def paintEvent(self, _ev) -> None:  # noqa: N802
        self._ajuste()
        estado = self._estado_do_fundo()
        if estado != self._estado_pintado:                         # MT.1: o cursor andando só repinta o que está na mão
            self._fundo, self._estado_pintado = fundo_em_imagem(self, self._pintar_fundo, QPainter), estado
        p = pintor(self, self, QPainter)
        p.drawPixmap(0, 0, self._fundo)
        self._previa(p)
        self._traco(p)
        self._desenhar_alcas(p)
        if self.alca is not None and self.captura is not None:
            self._marca(p, self.na_tela(self.captura.ponto), self.captura.tipo)
        self.simbolos.pintar(p)
        self.editor.pintar(p)
        if self.ordem:
            from estructo_ui.vista_trabalho.ligar import pintar_ordem
            pintar_ordem(self, p, self.editor.na_tela)
        self._eixos_da_vista(p)
        if self.scu is not None:
            desenhar_scu(p, self.scu, self._ponto_na_tela, self.scu_em_uso)
        p.end()
        self._pintado()

    def _estado_do_fundo(self) -> tuple:
        """Tudo o que muda o desenho das referências e das peças."""
        return (self.size().toTuple(), self.devicePixelRatioF(), self.font().key(), cores_do_tema(), self._versao, self._centro, self._escala,
                self.selecao, self.em_conjunto, self.mostrar_rotulos, self.unifilar, tuple(self.apoios), self.mostrar_fora, self.cores, frozenset(self.sem_nome), self.editor.esconde)

    def _pintar_fundo(self, p) -> None:
        self._referencias(p)
        for q, vinculo in self.apoios:
            desenhar_apoio(p, self.na_tela(q), vinculo, QColor(CORES.texto))
        self._pecas(p)
        p.setPen(_caneta(CORES.texto_secundario, 1.4, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for vao in self.vaos:
            p.drawPolygon(QPolygonF([self.na_tela(self.conteudo.vista.no_plano(q)[:2]) for q in vao]))

    def _referencias(self, p) -> None:
        r = QRectF(self.rect())
        fundo = QColor(CORES.fundo_vista)
        for ref in self.conteudo.referencias:
            nivel = ref.tipo == "Nível"
            pontas = self._na_borda(ref)
            if pontas is None:
                continue
            a, b = pontas
            p.setPen(_caneta(CORES.borda_forte, 1.0, Qt.PenStyle.DashLine if nivel else Qt.PenStyle.DashDotLine))
            p.drawLine(a, b)
            if nivel:                                      # o nome à esquerda, sobre a linha
                esquerda = a if a.x() < b.x() else b
                texto = f"{ref.nome}"
                p.setPen(QColor(CORES.texto_secundario))
                p.drawText(QPointF(max(r.left(), esquerda.x()) + 8, esquerda.y() - 5), texto)
            else:                                          # a bolha do eixo em cima
                c = a if a.y() < b.y() else b
                raio = max(12.0, p.fontMetrics().horizontalAdvance(ref.nome) / 2 + 6)
                c = QPointF(min(max(c.x(), raio + 4), r.right() - raio - 4), min(max(c.y(), raio + 4), r.bottom() - raio - 4))
                p.setPen(_caneta(CORES.borda_forte, 1.2))
                p.setBrush(fundo)
                p.drawEllipse(c, raio, raio)
                p.setPen(QColor(CORES.texto))
                p.drawText(QRectF(c.x() - raio, c.y() - raio, 2 * raio, 2 * raio), Qt.AlignmentFlag.AlignCenter, ref.nome)

    def _na_borda(self, ref):
        """As pontas da reta no retângulo da tela."""
        x0, y1 = self.no_plano(QPointF(0, 0))
        x1, y0 = self.no_plano(QPointF(self.width(), self.height()))
        pts = []
        if abs(ref.b) > 1e-9:
            pts += [(x, (ref.c - ref.a * x) / ref.b) for x in (x0, x1)]
        if abs(ref.a) > 1e-9:
            pts += [((ref.c - ref.b * y) / ref.a, y) for y in (y0, y1)]
        folga = 1e-6 * (abs(x1 - x0) + abs(y1 - y0) + 1.0)
        dentro = [q for q in pts if x0 - folga <= q[0] <= x1 + folga and y0 - folga <= q[1] <= y1 + folga]
        if len(dentro) < 2:
            return None
        a, b = min(dentro), max(dentro)
        if math.dist(a, b) < folga * 10:
            a, b = min(dentro, key=lambda q: q[1]), max(dentro, key=lambda q: q[1])
        return (self.na_tela(a), self.na_tela(b)) if math.dist(a, b) > folga * 10 else None

    def _do_plano_para_a_tela(self) -> QTransform:
        """`na_tela` como transformação: o Qt leva as formas prontas, sem uma conta por ponto aqui. As canetas são cosméticas."""
        k = self._escala
        return QTransform(k, 0.0, 0.0, -k, self.width() / 2 - k * self._centro[0], self.height() / 2 + k * self._centro[1])

    @staticmethod
    def _formas(x) -> tuple[QPolygonF, list[QLineF]]:
        return _FORMAS((id(x.contorno), id(x.arestas)), lambda: (QPolygonF([QPointF(*q) for q in x.contorno]), [QLineF(*a, *b) for a, b in x.arestas]),
                       (x.contorno, x.arestas))

    def _pecas(self, p) -> None:
        do_widget = p.transform()
        no_plano = self._do_plano_para_a_tela() * do_widget
        p.setTransform(no_plano)
        if self.mostrar_fora:
            p.setPen(_caneta(CORES.borda, 1.0))
            fora = [x for x in self.conteudo.pecas if x.situacao == "fora"]
            p.drawLines([QLineF(*x.a, *x.b) for x in fora if not x.arco])
            for x in fora:
                if x.arco:
                    p.drawPolyline(QPolygonF([QPointF(*q) for q in x.arco]))
        nomes = []
        for x in sorted(self.conteudo.pecas, key=lambda x: (x.peca.tipo in av.DETALHES, x.peca.id in self.selecao, x.situacao == "cruza")):
            if x.situacao == "fora" or x.peca.id in self.editor.esconde:
                continue
            escolhida = x.peca.id in self.selecao
            cor = QColor((CORES.vermelho if self.em_conjunto else CORES.selecao_vista) if escolhida else self.cores.get(x.peca.id) or (
                CORES.petroleo if x.peca.tipo == "Barra" else CORES.ambar if x.peca.tipo in av.DETALHES else CORES.texto_secundario))
            so_a_linha = self.unifilar and x.peca.barra_de_aco
            if x.contorno and x.peca.tipo != av.PARAFUSOS and not so_a_linha:
                fundo = QColor(cor)
                fundo.setAlpha(70 if escolhida else 38)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(fundo))
                p.drawPolygon(self._formas(x)[0])
                p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(_caneta(cor, 1.8 if escolhida else 1.0))
            if x.arestas and not so_a_linha:
                p.drawLines(self._formas(x)[1])
            if x.peca.tipo in av.DETALHES:                 # MET.25: sem linha de cálculo; o nome só do que está escolhido
                if x.peca.id in self.selecao:
                    nomes.append((x, cor))
            elif x.situacao == "no plano":
                p.setPen(_caneta(cor, 2.4 if escolhida else 1.8) if so_a_linha else _caneta(cor, 1.2, Qt.PenStyle.DashLine))
                p.drawPolyline(QPolygonF([QPointF(*q) for q in x.linha]))
                nomes.append((x, cor))
            elif so_a_linha or not x.arestas:                            # corta o plano em diagonal: só a marca
                c = self.na_tela(x.a)
                p.setTransform(do_widget)
                for d in (4.0, -4.0):
                    p.drawLine(QPointF(c.x() - 4, c.y() - d), QPointF(c.x() + 4, c.y() + d))
                p.setTransform(no_plano)
        p.setTransform(do_widget)
        self._ocupados = Ocupados()
        for x, cor in sorted(nomes if self.mostrar_rotulos else (), key=lambda n: n[0].peca.id not in self.selecao):
            if x.peca.id not in self.sem_nome or self.selecao == {x.peca.id}:
                self._nome(p, x, cor)

    def _nome(self, p, x, cor) -> None:
        a, b = self.na_tela(x.a), self.na_tela(x.b)
        comprimento = math.hypot(b.x() - a.x(), b.y() - a.y())
        largo = p.fontMetrics().horizontalAdvance
        texto = f"{x.peca.nome}  {x.peca.perfil}" if x.peca.perfil else x.peca.nome
        if largo(texto) > comprimento - 24:
            texto = x.peca.nome
        if largo(texto) > comprimento - 8:
            return
        ang = math.degrees(math.atan2(b.y() - a.y(), b.x() - a.x()))
        ang = ang - 180 if ang > 90.5 else ang + 180 if ang < -89.5 else ang
        n = (math.sin(math.radians(ang)), -math.cos(math.radians(ang)))        # para cima do texto
        # as diagonais em X se cruzam no meio: o nome da barra fica no terço, onde os dois não se encontram
        k = 0.3 if x.peca.tipo == "Barra" else 0.5
        meio = (a.x() + k * (b.x() - a.x()), a.y() + k * (b.y() - a.y()))
        corpo = [self.na_tela(q) for q in x.contorno]
        if x.arco:                                         # AS.4c: no meio do arco, paralelo à corda, por fora do pedaço que fica junto do texto
            q = self.na_tela(self.conteudo.vista.no_plano(x.peca.em(0.5))[:2])
            meio = q.x(), q.y()
            corpo = [q for q in corpo if abs((q.y() - meio[1]) * n[0] - (q.x() - meio[0]) * n[1]) <= max(largo(texto) / 2, comprimento / 8)]
        saliencia = max(((q.x() - meio[0]) * n[0] + (q.y() - meio[1]) * n[1] for q in corpo), default=0.0)
        base, altura = QPointF(meio[0] + n[0] * (saliencia + 5), meio[1] + n[1] * (saliencia + 5)), p.fontMetrics().ascent()
        lugar = Ocupados.girado(base + QPointF(n[0], n[1]) * (altura / 2), ang, largo(texto), altura)
        if x.peca.id not in self.selecao and any(self._ocupados.toca(r) for r in lugar):
            return                                         # não escreve sobre outro nome; de mais perto ele aparece
        for r in lugar:
            self._ocupados.append(r)
        p.save()
        p.translate(base)
        p.rotate(ang)
        p.setPen(QColor(CORES.texto if x.peca.id not in self.selecao else CORES.vermelho if self.em_conjunto else CORES.petroleo))
        p.drawText(QPointF(-largo(texto) / 2, 0), texto)
        p.restore()

    def _previa(self, p) -> None:
        """As barras da macro: no plano em linha cheia, as que o furam num ponto, as outras em linha fina."""
        for contorno, nome, escolhida in self.areas:
            forma = QPolygonF([self.na_tela(self.conteudo.vista.no_plano(q)[:2]) for q in contorno])
            cor = QColor(CORES.ambar if escolhida else CORES.petroleo)
            p.setPen(_caneta(cor, 1.6 if escolhida else 1.0))
            cor.setAlpha(60 if escolhida else 22)
            p.setBrush(cor)
            p.drawPolygon(forma)
            p.setPen(QColor(CORES.texto))
            p.drawText(forma.boundingRect(), Qt.AlignmentFlag.AlignCenter, nome)
        barras = self.previa
        if self.ferramenta == MACRO and self.marcados and self._cursor is not None and self.previa_do_traco is not None:
            barras = self.previa_do_traco(self.marcados[0], self._destino())
        p.setBrush(QColor(CORES.ambar))
        for a, b in barras:
            (xa, ya, da), (xb, yb, db) = self.conteudo.vista.no_plano(a), self.conteudo.vista.no_plano(b)
            dentro = max(abs(da), abs(db)) <= av.PROFUNDIDADE
            p.setPen(_caneta(CORES.ambar, 2.0 if dentro else 0.8))
            if math.dist((xa, ya), (xb, yb)) > 0.02:
                p.drawLine(self.na_tela((xa, ya)), self.na_tela((xb, yb)))
            else:
                p.drawEllipse(self.na_tela((xa, ya)), 3, 3)
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _traco(self, p) -> None:
        if self.ferramenta in ESCOLHEM:
            return
        marcados = [self.na_tela(self.conteudo.vista.no_plano(q)[:2]) for q in self.marcados]
        if marcados and self._cursor is not None:
            alvo = self.na_tela(self._cursor)
            p.setPen(_caneta(CORES.ambar, 2.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if self.ferramenta == CHAPA:                   # MET.25
                p.drawRect(QRectF(marcados[0], alvo).normalized())
                a = self.ultimo_ponto
                self._etiqueta(p, QPointF(alvo.x() + 14, alvo.y() + 10), medidas(a, self._cursor))
            elif self.ferramenta == PARAFUSOS:             # AS.7d
                a = self.ultimo_ponto
                p.setPen(_caneta(CORES.ambar, 1.2, Qt.PenStyle.DashLine))
                raio = math.dist(a, self._cursor)
                if self.grupo_em_circulo:
                    p.drawEllipse(marcados[0], raio * self._escala, raio * self._escala)
                    p.drawLine(marcados[0], alvo)
                else:
                    p.drawRect(QRectF(marcados[0], alvo).normalized())
                self._etiqueta(p, QPointF(alvo.x() + 14, alvo.y() + 10), f"Raio {1000 * raio:.0f} mm" if self.grupo_em_circulo else medidas(a, self._cursor))
            elif self.ferramenta == CONTORNO or self.ferramenta == PLANO_3 and len(marcados) == 2:
                p.drawPolyline(QPolygonF([*marcados, alvo]))
                p.setPen(_caneta(CORES.ambar, 1.0, Qt.PenStyle.DashLine))
                p.drawLine(alvo, marcados[0])
            else:
                p.drawLine(marcados[-1], alvo)
            if self.rotulo_do_traco is not None and self.ferramenta == BARRA:
                b = self._destino()
                self._etiqueta(p, QPointF((marcados[-1].x() + alvo.x()) / 2 + 12, (marcados[-1].y() + alvo.y()) / 2 - 12),
                               self.rotulo_do_traco(self.marcados[-1], b))
        if self.ferramenta == PARAFUSOS and self._cursor is not None and self.grade_de_parafusos is not None:
            lugares, raio = self.grade_de_parafusos([*(self.conteudo.vista.no_plano(q)[:2] for q in self.marcados), self._cursor])
            p.setPen(_caneta(CORES.ambar, 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for q in map(self.na_tela, lugares):
                p.drawEllipse(q, max(3.0, raio * self._escala), max(3.0, raio * self._escala))
        p.setBrush(QColor(CORES.ambar))
        p.setPen(Qt.PenStyle.NoPen)
        for q in marcados:
            p.drawEllipse(q, 4, 4)
        if self.captura is not None:
            self._marca(p, self.na_tela(self.captura.ponto), self.captura.tipo)

    def _marca(self, p, c: QPointF, tipo: str) -> None:
        """As marcas do CAD: quadrado no extremo, triângulo no meio, X no cruzamento, losango sobre a linha."""
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_caneta(CORES.ambar, 2.0))
        d = 6.0
        if tipo in ("Extremo", "Canto"):
            p.drawRect(QRectF(c.x() - d, c.y() - d, 2 * d, 2 * d))
        elif tipo in ("Meio", "Divisão"):
            p.drawPolygon(QPolygonF([QPointF(c.x() - d, c.y() + d), QPointF(c.x() + d, c.y() + d), QPointF(c.x(), c.y() - d)]))
        elif tipo in ("Cruzamento", "Interseção"):
            p.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
            p.drawLine(QPointF(c.x() - d, c.y() + d), QPointF(c.x() + d, c.y() - d))
        elif tipo == "Perpendicular":
            p.drawPolyline([QPointF(c.x() - d, c.y() - d), QPointF(c.x() - d, c.y() + d), QPointF(c.x() + d, c.y() + d)])
            p.drawPolyline([QPointF(c.x() - d, c.y()), c, QPointF(c.x(), c.y() + d)])
        elif tipo == "Fura o plano":
            p.drawEllipse(c, d, d)
        else:
            p.drawPolygon(QPolygonF([QPointF(c.x() - d, c.y()), QPointF(c.x(), c.y() - d), QPointF(c.x() + d, c.y()), QPointF(c.x(), c.y() + d)]))

    def _etiqueta(self, p, onde: QPointF, texto: str) -> None:
        r = QRectF(p.fontMetrics().boundingRect(texto)).adjusted(-6, -3, 6, 3)
        r.moveTopLeft(onde)
        p.setPen(_caneta(CORES.ambar, 1.0))
        p.setBrush(QColor(CORES.fundo_painel))
        p.drawRoundedRect(r, 3, 3)
        p.setPen(QColor(CORES.texto))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)

    def _eixos_da_vista(self, p) -> None:
        """No canto, a direção dos eixos globais no plano: X vermelho, Y verde, Z azul."""
        c, v = QPointF(38, self.height() - 38), self.conteudo.vista
        for i, (nome, cor) in enumerate((("X", "#C0504D"), ("Y", "#4E9A57"), ("Z", "#4472C4"))):
            dx, dy = v.u[i], v.v[i]
            if math.hypot(dx, dy) < 0.15:
                continue
            fim = QPointF(c.x() + 26 * dx, c.y() - 26 * dy)
            p.setPen(_caneta(cor, 2.0))
            p.drawLine(c, fim)
            p.drawText(QRectF(fim.x() + 9 * dx - 8, fim.y() - 9 * dy - 8, 16, 16), Qt.AlignmentFlag.AlignCenter, nome)


class PosicaoNoEdificio(QWidget):
    """O edifício em linhas com o plano da vista. Arrastar gira; nas ferramentas de plano, o clique marca um nó."""
    noMarcado = Signal(object)

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setMouseTracking(True)
        self.setMinimumSize(220, 200)
        self.pecas: list = []
        self.vista = None
        self.marcando = False
        self.marcados: list = []
        self.previa: list = []
        self._giro, self._altura = math.radians(60.0), math.radians(25.0)
        self._arrasto = self._apontado = None
        self.setToolTip("Posição do plano no edifício. Arraste para girar.")

    def definir(self, pecas, vista) -> None:
        self.pecas, self.vista = pecas, vista
        self.update()

    def _transformacao(self):
        cg, sg, ca, sa = math.cos(self._giro), math.sin(self._giro), math.cos(self._altura), math.sin(self._altura)

        def projetar(p) -> tuple[float, float]:
            fundo = cg * p[0] + sg * p[1]                 # para longe de quem olha
            return sg * p[0] - cg * p[1], -(p[2] * ca + fundo * sa)
        cantos = [projetar(q) for x in self.pecas for q in x.linha] or [(0.0, 0.0), (1.0, 1.0)]
        xs, ys = zip(*cantos)
        k = min((self.width() - 44) / max(max(xs) - min(xs), 1e-3), (self.height() - 44) / max(max(ys) - min(ys), 1e-3))
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        meio_x, meio_y = self.width() / 2, self.height() / 2

        def na_tela(p) -> QPointF:
            x, y = projetar(p)
            return QPointF(meio_x + (x - cx) * k, meio_y + (y - cy) * k)
        return na_tela

    def nos(self) -> list:
        return list(dict.fromkeys(tuple(round(c, 4) for c in q) for x in self.pecas for q in (x.a, x.b)))

    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        t = self._transformacao()
        if self.vista is not None and self.pecas:
            cantos = self._plano_no_edificio()
            if len(cantos) >= 3:
                cor = QColor(CORES.petroleo)
                cor.setAlpha(45)
                p.setBrush(cor)
                p.setPen(_caneta(CORES.petroleo, 1.4))
                p.drawPolygon(QPolygonF([t(q) for q in cantos]))
        for barra, xs in groupby(self.pecas, key=lambda x: x.tipo == "Barra"):
            p.setPen(_caneta(CORES.petroleo if barra else CORES.texto_secundario, 1.2))
            xs = list(xs)
            p.drawLines([QLineF(t(x.a), t(x.b)) for x in xs if not x.arco])
            for x in xs:
                if x.arco:
                    p.drawPolyline(QPolygonF([t(q) for q in x.arco]))
        p.setPen(_caneta(CORES.ambar, 1.2))
        for a, b in self.previa:
            p.drawLine(t(a), t(b))
        if self.marcando:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(CORES.texto_secundario))
            for q in self.nos():
                p.drawEllipse(t(q), 2.5, 2.5)
        p.setPen(_caneta(CORES.ambar, 1.5))
        p.setBrush(QColor(CORES.ambar))
        for q in self.marcados:
            p.drawEllipse(t(q), 4, 4)
        if self.marcando and self._apontado is not None:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(t(self._apontado), 7, 7)
        p.end()

    def _plano_no_edificio(self) -> list:
        """O pedaço do plano dentro da caixa do edifício, com folga."""
        pts = [q for x in self.pecas for q in x.linha]
        menor, maior = ([f(c) for c in zip(*pts)] for f in (min, max))
        folga = 0.06 * max(b - a for a, b in zip(menor, maior)) + 0.3
        menor, maior = [c - folga for c in menor], [c + folga for c in maior]
        v, saida = self.vista, []
        vertices = [(x, y, z) for x in (menor[0], maior[0]) for y in (menor[1], maior[1]) for z in (menor[2], maior[2])]
        for i, a in enumerate(vertices):
            for b in vertices[i + 1:]:
                if sum(abs(p - q) > 1e-9 for p, q in zip(a, b)) != 1:
                    continue
                da, db = v.no_plano(a)[2], v.no_plano(b)[2]
                if da * db <= 0.0 and abs(da - db) > 1e-9:
                    k = da / (da - db)
                    saida.append(tuple(p + k * (q - p) for p, q in zip(a, b)))
        if len(saida) < 3:
            return []
        planos = [v.no_plano(q)[:2] for q in saida]
        cx, cy = (sum(c) / len(planos) for c in zip(*planos))
        return [q for _a, q in sorted(zip((math.atan2(y - cy, x - cx) for x, y in planos), saida))]

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        if self.marcando and self._apontado is not None and ev.button() == Qt.MouseButton.LeftButton:
            self.noMarcado.emit(self._apontado)
        else:
            self._arrasto = ev.position()

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        if self._arrasto is not None:
            d = ev.position() - self._arrasto
            self._arrasto = ev.position()
            self._giro -= d.x() * 0.01
            self._altura = min(math.radians(89), max(math.radians(-30), self._altura + d.y() * 0.01))
        elif self.marcando:
            t = self._transformacao()
            perto = min(((math.hypot(t(q).x() - ev.position().x(), t(q).y() - ev.position().y()), q) for q in self.nos()), default=None)
            self._apontado = perto[1] if perto is not None and perto[0] <= 12 else None
        self.update()

    def mouseReleaseEvent(self, _ev) -> None:  # noqa: N802
        self._arrasto = None


def _m(v: float) -> str:
    return formatar_numero(v + 0.0, 2)
