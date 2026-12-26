"""MET.32: «Posição do perfil», como a posição da peça no Tekla: os nove lugares em volta da linha, o giro, os deslocamentos, as pontas e o
encosto noutra peça. Fica aberta e acompanha a seleção; cada mudança entra na hora, com um Ctrl+Z.

A janela não toca no modelo: entrega a diferença ao `executor` de quem abriu.
"""
from __future__ import annotations

import math
from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import posicao_perfis as pp
from estructo_ui.entrada import VALOR_MISTO, CampoEscolha, CampoNumerico
from estructo_ui.janelas.croqui_calculadora import Croqui
from estructo_ui.janelas.croqui_perfil_metalico import ACO_CLARO, contornos
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

DICA = "Selecione perfis de aço na vista"
RAIO_DO_CLIQUE = 26.0            # px


class FiguraDaPosicao(Croqui):
    """O perfil visto de frente e os nove lugares em volta da linha; o clique num deles põe o perfil ali."""
    escolhida = Signal(str, str)

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("figuraDaPosicao")
        self.setMinimumSize(250, 250)
        self.setMouseTracking(True)
        self.margem = self.margem_direita = 24.0
        self.margem_baixo = 24.0
        self.aviso = DICA
        self.peca = None                         # (contorno, vazio, meias medidas)
        self.atual: tuple = (None, None)
        self.so_cantos = False
        self.sob_o_cursor = None

    def definir(self, tipo: str, x, atual: tuple, so_cantos: bool) -> None:
        self.atual, self.so_cantos = atual, so_cantos
        perfil = x.perfil if tipo != "Pilar" else next((lc.perfil for lc in reversed(x.lances) if lc.perfil), "")
        fora, dentro = contornos(perfil)
        pontos, meias, _centro = pp.secao_no_quadro(tipo, x, fora)
        self.peca = pontos, pp.secao_no_quadro(tipo, x, dentro)[0] if dentro else [], meias
        self.update()

    def limpar(self) -> None:
        self.peca = None
        self.update()

    def lugares(self) -> list[tuple[str, str]]:
        return [(p, a) for p in bm.NO_PLANO for a in bm.NA_ALTURA if not self.so_cantos or (p == bm.MEIO) == (a == bm.MEIO)]

    def caixa(self) -> QRectF | None:
        if self.peca is None:
            return None
        pontos, _vazio, (u, v) = self.peca
        xs, ys = [-2 * u, 2 * u, *(p[0] for p in pontos)], [-2 * v, 2 * v, *(p[1] for p in pontos)]
        return QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    def alvo(self, plano: str, altura: str) -> QPointF:
        _p, _q, (u, v) = self.peca
        return self.tela({bm.DIREITA: u, bm.ESQUERDA: -u}.get(plano, 0.0), {bm.ACIMA: v, bm.ABAIXO: -v}.get(altura, 0.0))

    def desenhar(self, p: QPainter) -> None:
        pontos, vazio, (u, v) = self.peca
        p.setPen(QPen(self.cor("borda"), 1, Qt.PenStyle.DashLine))
        for k in (-2, 0, 2):
            p.drawLine(self.tela(k * u, -2 * v), self.tela(k * u, 2 * v))
            p.drawLine(self.tela(-2 * u, k * v), self.tela(2 * u, k * v))
        caminho = QPainterPath()
        for c in (pontos, vazio):
            if c:
                caminho.addPolygon(QPolygonF([self.tela(*q) for q in c]))
                caminho.closeSubpath()
        p.setPen(QPen(self.cor("texto"), 1.3))
        p.setBrush(QBrush(QColor(ACO_CLARO)))
        p.drawPath(caminho)
        for lugar in self.lugares():
            onde, aqui = self.alvo(*lugar), lugar == self.atual
            p.setPen(QPen(self.cor("petroleo"), 1.5))
            p.setBrush(QBrush(self.cor("petroleo") if aqui or lugar == self.sob_o_cursor else self.cor("fundo_campo")))
            p.drawEllipse(onde, 6 if aqui else 4.5, 6 if aqui else 4.5)
        zero = self.tela(0.0, 0.0)               # a linha lançada, vista de ponta
        p.setPen(QPen(self.cor("vermelho"), 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(zero - QPointF(13, 0), zero + QPointF(13, 0))
        p.drawLine(zero - QPointF(0, 13), zero + QPointF(0, 13))

    def _em(self, onde: QPointF):
        if self.peca is None or not self.isEnabled():
            return None
        d, lugar = min((math.hypot(a.x() - onde.x(), a.y() - onde.y()), q) for q in self.lugares() for a in (self.alvo(*q),))
        return lugar if d <= RAIO_DO_CLIQUE else None

    def mouseMoveEvent(self, ev) -> None:
        lugar = self._em(ev.position())
        if lugar != self.sob_o_cursor:
            self.sob_o_cursor = lugar
            self.setCursor(Qt.CursorShape.PointingHandCursor if lugar else Qt.CursorShape.ArrowCursor)
            self.setToolTip(texto_do_lugar(*lugar) if lugar else "")
            self.update()

    def mousePressEvent(self, ev) -> None:
        if ev.button() == Qt.MouseButton.LeftButton and (lugar := self._em(ev.position())) is not None:
            self.escolhida.emit(*lugar)


def texto_do_lugar(plano, altura) -> str:
    if plano is None or altura is None:
        return "Posições diferentes"
    partes = [t for t in ({bm.DIREITA: "à direita", bm.ESQUERDA: "à esquerda"}.get(plano), {bm.ACIMA: "acima", bm.ABAIXO: "abaixo"}.get(altura)) if t]
    return f"Perfil {' e '.join(partes)} da linha" if partes else "Perfil no meio da linha"


class JanelaPosicao(QDialog):
    def __init__(self, edificio, ids, executor: Callable, selecionar: Callable | None = None, pai: QWidget | None = None) -> None:
        """`executor(diferença)`: True se o modelo mudou. `selecionar(ids)`: devolve a seleção depois de escolhido o apoio."""
        super().__init__(pai)
        self.setObjectName("janelaPosicao")
        self.setWindowTitle("Posição do perfil")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.edificio, self.executor, self.selecionar = edificio, executor, selecionar or (lambda _ids: None)
        self.ids: frozenset[str] = frozenset()
        self.esperando = False                   # o próximo clique numa peça é o apoio
        coluna = QVBoxLayout(self)
        coluna.setSpacing(10)
        self.titulo = QLabel()
        self.titulo.setStyleSheet("font-weight:600;")
        coluna.addWidget(self.titulo)
        meio = QHBoxLayout()
        meio.setSpacing(16)
        coluna.addLayout(meio, 1)

        esquerda = QVBoxLayout()
        self.figura = FiguraDaPosicao()
        self.figura.escolhida.connect(lambda p, a: self.aplicar(pos_plano=p, pos_altura=a))
        esquerda.addWidget(self.figura, 1)
        self.lugar, self.vista = QLabel(), QLabel(wordWrap=True)
        self.lugar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vista.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pintar(self.vista, lambda: f"color:{CORES.texto_secundario};")
        esquerda.addWidget(self.lugar)
        esquerda.addWidget(self.vista)
        meio.addLayout(esquerda, 1)

        direita = QVBoxLayout()
        meio.addLayout(direita, 1)
        self.campos = {c: CampoNumerico("comprimento_armadura", 0.0, minimo=-1000 * bm.DESLOCAMENTO_MAXIMO, maximo=1000 * bm.DESLOCAMENTO_MAXIMO, casas=1)
                       for c in ("desloc_lateral", "desloc_altura", "ponta_inicio", "ponta_fim")}
        self.campos[pp.GIRO] = CampoNumerico("angulo", 0.0, casas=1)
        for c, campo in self.campos.items():
            campo.editor.editingFinished.connect(lambda c=c: self._do_campo(c))
        self.giros = []
        self.giro = giro = QHBoxLayout()
        giro.addWidget(self.campos[pp.GIRO], 1)
        for texto, graus, dica in (("+90°", 90, "Gira 90° no sentido anti-horário"), ("−90°", -90, "Gira 90° no sentido horário"),
                                   ("180°", 180, "Vira o perfil de cabeça para baixo")):
            b = QPushButton(texto, toolTip=dica, autoDefault=False)
            b.setFixedWidth(62)
            b.clicked.connect(lambda _=False, g=graus: self.aplicar(girar=math.radians(g)))
            giro.addWidget(b)
            self.giros.append(b)
        self.formulario = fg = QFormLayout()
        fg.addRow("Giro", giro)
        fg.addRow("Para a direita", self.campos["desloc_lateral"])
        fg.addRow("Para cima", self.campos["desloc_altura"])
        fg.addRow("Passar do início", self.campos["ponta_inicio"])
        fg.addRow("Passar do fim", self.campos["ponta_fim"])
        for c in ("ponta_inicio", "ponta_fim"):
            self.campos[c].setToolTip("Quanto o perfil passa da ponta da linha. Negativo, para antes dela")
        direita.addLayout(fg)

        self.grupo_empurrar = QGroupBox("Empurrar")
        grade = QGridLayout(self.grupo_empurrar)
        self.passo = CampoNumerico("comprimento_armadura", 10.0, minimo=0.0, minimo_inclusivo=False, maximo=1000.0, casas=1)
        self.setas = {}
        for nome, seta, linha, col, lateral, altura in (("cima", "↑", 0, 1, 0, 1), ("esquerda", "←", 1, 0, -1, 0), ("direita", "→", 1, 2, 1, 0),
                                                        ("baixo", "↓", 1, 1, 0, -1)):
            b = QPushButton(seta, toolTip=f"Empurra o perfil para {'a ' if col != 1 else ''}{nome}", autoDefault=False)
            b.setFixedSize(40, 30)
            b.clicked.connect(lambda _=False, x=lateral, y=altura: self.empurrar(x, y))
            grade.addWidget(b, linha, col)
            self.setas[nome] = b
        grade.addWidget(QLabel("Passo"), 0, 3, Qt.AlignmentFlag.AlignRight)
        grade.addWidget(self.passo, 0, 4)
        grade.setColumnStretch(4, 1)
        direita.addWidget(self.grupo_empurrar)

        self.grupo_encostar = QGroupBox("Encostar noutra peça")
        fe = QFormLayout(self.grupo_encostar)
        self.lado = CampoEscolha([(x, x) for x in pp.LADOS], pp.EM_CIMA)
        self.folga = CampoNumerico("comprimento_armadura", 0.0, minimo=-500.0, maximo=500.0, casas=1)
        self.botao_apoio = QPushButton("Escolher a peça de apoio", checkable=True)
        self.botao_apoio.toggled.connect(self._esperar)
        fe.addRow("Lado do apoio", self.lado)
        fe.addRow("Folga", self.folga)
        fe.addRow(self.botao_apoio)
        direita.addWidget(self.grupo_encostar)
        direita.addStretch(1)

        self.aviso = QLabel(wordWrap=True)
        self.aviso.setObjectName("posicaoAviso")
        coluna.addWidget(self.aviso)
        rodape = QHBoxLayout()
        self.botao_restaurar = QPushButton("Voltar ao padrão", toolTip="Barra e pilar no meio da linha, viga com a face de cima no nível, sem deslocamento")
        self.botao_restaurar.clicked.connect(lambda *_: self.restaurar())
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.close)
        for b in (self.botao_restaurar, fechar, self.botao_apoio):
            b.setAutoDefault(False)              # o Enter num campo só aplica o campo
        rodape.addWidget(self.botao_restaurar)
        rodape.addStretch(1)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self.definir_selecao(ids)
        self.resize(640, 480)

    # --- a seleção ----------------------------------------------------------------------------------------------------
    def definir_selecao(self, ids) -> None:
        ids = frozenset(ids)
        if self.esperando:
            novas = [x.id for _t, x in pp.pecas(self.edificio, ids - self.ids)]
            if len(novas) == 1:
                self._encostar_em(novas[0])
            return
        if ids != self.ids:
            self._avisar("")
        self.ids = ids
        self.recarregar()

    def recarregar(self) -> None:
        """Os campos pelo modelo de agora."""
        pecas = pp.pecas(self.edificio, self.ids)
        lido = self.lido = pp.ler(self.edificio, self.ids)
        tipos = {t for t, _x in pecas}
        if not pecas:
            self.titulo.setText(DICA)
        elif len(pecas) == 1:
            t, x = pecas[0]
            self.titulo.setText(f"{x.nome} · {x.perfil if t != 'Pilar' else next((lc.perfil for lc in reversed(x.lances) if lc.perfil), '')}")
        else:
            self.titulo.setText(f"{len(pecas)} peças")
        for c, campo in self.campos.items():
            campo.setEnabled(c in lido)
            self.formulario.setRowVisible(self.giro if c == pp.GIRO else campo, c in lido or not lido)        # some o que a peça não tem
            v = lido.get(c, 0.0)
            campo.definir_valor(VALOR_MISTO if v is None else v if c == pp.GIRO else 1000.0 * v)
            campo.marcar_como_original()
        for b in self.giros:
            b.setEnabled(pp.GIRO in lido)
        for b in self.setas.values():
            b.setEnabled("desloc_lateral" in lido)
        self.grupo_empurrar.setVisible("desloc_lateral" in lido or not lido)
        self.grupo_encostar.setVisible("BarraMetalica" in tipos or not lido)
        self.grupo_encostar.setEnabled("BarraMetalica" in tipos and bool(lido))
        self.figura.setEnabled(bool(lido))
        self.botao_restaurar.setEnabled(bool(lido))
        self.lugar.setText(texto_do_lugar(lido["pos_plano"], lido["pos_altura"]) if lido else "")
        self.vista.setText("" if not pecas else "Em planta, com X para a direita e Y para cima" if all(map(_de_prumo, pecas))
                           else "Visto do início para o fim da linha, que é a cruz vermelha")
        if pecas:
            primeira = next(((t, x) for t, x in pecas if pp.campos_de(self.edificio, t, x)), pecas[0])
            self.figura.definir(*primeira, (lido.get("pos_plano"), lido.get("pos_altura")), "Pilar" in tipos)
        else:
            self.figura.limpar()
        if pecas and not lido:
            self._avisar("A macro define a posição destas barras; mude a macro ou solte as barras dela.")

    def _avisar(self, texto: str, erro: bool = True) -> None:
        self.aviso.setText(texto)
        pintar(self.aviso, lambda: f"color:{CORES.vermelho if erro else CORES.texto_secundario};")

    # --- os comandos ---------------------------------------------------------------------------------------------------
    def _executar(self, fazer: Callable) -> bool:
        try:
            dif = fazer()
            if not dif.alterados:
                self.recarregar()
                return False
            ok = self.executor(dif)
        except cm.ComandoRecusado as recusa:
            self._avisar(f"{str(recusa)[:1].upper()}{str(recusa)[1:]}.")
            ok = False
        else:
            self._avisar("" if ok else "Não aplicado: o modelo recusou.")
        recado = self.aviso.text()
        self.recarregar()
        if recado:
            self._avisar(recado)
        return ok

    def aplicar(self, **pedido) -> bool:
        return self._executar(lambda: pp.posicionar(self.edificio, self.ids, **pedido))

    def _do_campo(self, chave: str) -> None:
        campo = self.campos[chave]
        if campo.valido() and campo.alterado():
            v = campo.valor()
            self.aplicar(**{chave: v if chave == pp.GIRO else round(v / 1000.0, 9)})

    def empurrar(self, lateral: int, altura: int) -> bool:
        if not self.passo.valido():
            return False
        passo = self.passo.valor() / 1000.0
        return self.aplicar(lateral=lateral * passo, altura=altura * passo)

    def restaurar(self) -> bool:
        def fazer():
            saida = []
            for tipo, x in pp.pecas(self.edificio, self.ids):
                pode = pp.campos_de(self.edificio, tipo, x)
                valores = {**bm.POSICAO, **({"pos_altura": bm.ABAIXO} if tipo == "Viga" else {})}
                if usa := {c: v for c, v in valores.items() if c in pode}:
                    saida += pp.posicionar(self.edificio, [x.id], **usa).alterados
            return cm.Diferenca("Posição padrão dos perfis", self.edificio.id, alterados=tuple(saida))
        return self._executar(fazer)

    def _esperar(self, ligado: bool) -> None:
        self.esperando = ligado
        self.botao_apoio.setText("Clique na peça de apoio…" if ligado else "Escolher a peça de apoio")
        self._avisar("Clique na vista na peça em que as barras vão encostar." if ligado else "", erro=False)

    def _encostar_em(self, apoio: str) -> None:
        ids = self.ids
        self.botao_apoio.setChecked(False)
        if self.folga.valido():
            self._executar(lambda: pp.encostar(self.edificio, ids, apoio, self.lado.valor(), self.folga.valor() / 1000.0))
        QTimer.singleShot(0, self, lambda: self.selecionar(ids))                  # depois do clique, a seleção volta às barras


def _de_prumo(peca) -> bool:
    tipo, x = peca
    return tipo == "Pilar" or tipo == "BarraMetalica" and math.dist(x.inicio[:2], x.fim[:2]) < 1e-9
