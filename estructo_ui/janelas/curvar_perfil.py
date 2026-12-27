"""AS.4c: «Curvar perfil», a flecha ou o raio das barras escolhidas e o lado da curva. Fica aberta e acompanha a seleção; cada mudança entra na hora,
com um Ctrl+Z.

A janela não toca no modelo: entrega a diferença ao `executor` de quem abriu.
"""
from __future__ import annotations

import math
from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from estructo.modelo import arcos
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import curvar_perfis as cp
from estructo.unidades import em_apresentacao, formatar_numero, unidade_de_apresentacao
from estructo_ui.entrada import VALOR_MISTO, CampoEscolha, CampoNumerico
from estructo_ui.janelas.croqui_calculadora import Croqui
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

DICA = "Selecione barras de aço na vista"
LADOS = ((bm.ACIMA, "Para cima"), (bm.ABAIXO, "Para baixo"), (bm.DIREITA, "Para a direita"), (bm.ESQUERDA, "Para a esquerda"))


def _m(v: float) -> str:
    return f"{formatar_numero(em_apresentacao(v, 'comprimento'), 3)} {unidade_de_apresentacao('comprimento')}"


class FiguraDaCurva(Croqui):
    """A barra vista de frente para o arco: a corda, a flecha, o raio e o desenvolvimento."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("figuraDaCurva")
        self.setMinimumSize(300, 220)
        self.margem = self.margem_direita = 34.0
        self.aviso = DICA
        self.barra: bm.BarraMetalica | None = None

    def definir(self, barra) -> None:
        self.barra = barra
        self.update()

    def _medidas(self) -> tuple[float, float, float]:
        """(corda, flecha para cima na figura, altura do perfil no plano do arco)."""
        b = self.barra
        _direita, _cima, quartos = bm.quadro_da_posicao(b.inicio, b.fim, b.angulo)
        no_plano, na_altura = bm.meias_medidas(b.perfil, quartos)
        return b.comprimento, -b.flecha if b.curva_para == bm.ABAIXO else b.flecha, 2 * (na_altura if b.curva_para in (bm.ACIMA, bm.ABAIXO) else no_plano)

    def caixa(self) -> QRectF | None:
        if self.barra is None:
            return None
        corda, f, h = self._medidas()
        alto = max(abs(f) + h, 0.30 * corda)
        return QRectF(0.0, min(0.0, f) - h / 2, corda, alto)

    def desenhar(self, p: QPainter) -> None:
        corda, f, h = self._medidas()
        a, b = (0.0, 0.0), (corda, 0.0)
        p.setPen(QPen(self.cor("borda"), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(self.tela(*a), self.tela(*b))
        if not f:
            self._perfil(p, [(0.0, -h / 2), (corda, -h / 2)], [(0.0, h / 2), (corda, h / 2)])
            self.cota(p, a, b, _m(corda), -(h / 2 * self.esc + 18.0))
            return
        s = math.copysign(1.0, f)
        arco = arcos.pela_flecha((0.0, 0.0, 0.0), (corda, 0.0, 0.0), (0.0, 0.0, s), abs(f))
        angulos = [arco.a0 + arco.abertura * k / 48 for k in range(49)]

        def na(raio: float) -> list[tuple[float, float]]:
            return [(corda / 2 + raio * math.sin(x), arco.centro[2] + s * raio * math.cos(x)) for x in angulos]
        self._perfil(p, na(arco.raio - h / 2), na(arco.raio + h / 2))
        p.setPen(QPen(self.cor("vermelho"), 1.4))
        p.drawPolyline(QPolygonF([self.tela(*q) for q in na(arco.raio)]))
        meio = self.tela(corda / 2, 0.0), self.tela(corda / 2, f)
        p.setPen(QPen(self.cor("texto_secundario"), 1))
        p.drawLine(*meio)
        for q in meio:
            p.drawLine(q + QPointF(-4, 4), q + QPointF(4, -4))
        self.rotulo(p, (meio[0] + meio[1]) / 2 + QPointF(7, 0), f"flecha {_m(abs(f))}")
        self.cota(p, a, b, _m(corda), -18.0 * s)

    def _perfil(self, p: QPainter, de_dentro, de_fora) -> None:
        p.setPen(QPen(self.cor("petroleo"), 1.5))
        p.setBrush(self.cor("fundo_painel") if "fundo_painel" in self.t else self.cor("fundo_campo"))
        p.drawPolygon(QPolygonF([self.tela(*q) for q in (*de_dentro, *reversed(de_fora))]))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def rodape(self) -> list[tuple[str, str]]:
        b = self.barra
        if b is None or not b.flecha:
            return []
        return [(f"Raio {_m(bm.arco(b).raio)} na linha · desenvolvimento do perfil {_m(bm.comprimento_montado(b))}", "texto")]


class JanelaCurvar(QDialog):
    def __init__(self, edificio, ids, executor: Callable, pai: QWidget | None = None) -> None:
        """`executor(diferença)`: True se o modelo mudou."""
        super().__init__(pai)
        self.setObjectName("janelaCurvar")
        self.setWindowTitle("Curvar perfil")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.edificio, self.executor = edificio, executor
        self.ids: frozenset[str] = frozenset()
        coluna = QVBoxLayout(self)
        coluna.setSpacing(10)
        self.titulo = QLabel()
        self.titulo.setStyleSheet("font-weight:600;")
        coluna.addWidget(self.titulo)
        meio = QHBoxLayout()
        meio.setSpacing(16)
        coluna.addLayout(meio, 1)
        self.figura = FiguraDaCurva()
        meio.addWidget(self.figura, 3)
        direita = QVBoxLayout()
        meio.addLayout(direita, 2)
        self.flecha = CampoNumerico("comprimento", 0.0, minimo=0.0, casas=3)
        self.raio = CampoNumerico("comprimento", None, minimo=0.0, minimo_inclusivo=False, casas=3, obrigatorio=False)
        self.lado = CampoEscolha([(texto, lado) for lado, texto in LADOS], bm.ACIMA)
        self.flecha.setToolTip("Quanto o meio da barra sai da reta entre as pontas. Zero deixa a barra reta")
        self.raio.setToolTip("Do arco da linha lançada, pelo menos a metade da distância entre as pontas")
        self.lado.setToolTip("Para quem olha do início para o fim da barra. Na barra de prumo, em planta")
        self.flecha.editor.editingFinished.connect(self._pela_flecha)
        self.raio.editor.editingFinished.connect(self._pelo_raio)
        self.lado.escolhaAlterada.connect(self._pelo_lado)
        formulario = QFormLayout()
        formulario.addRow("Flecha", self.flecha)
        formulario.addRow("ou raio", self.raio)
        formulario.addRow("Curva", self.lado)
        direita.addLayout(formulario)
        self.nota = QLabel("As pontas da barra ficam no lugar. O cálculo, o peso e a prancha usam o comprimento desenvolvido.", wordWrap=True)
        pintar(self.nota, lambda: f"color:{CORES.texto_secundario};")
        direita.addWidget(self.nota)
        direita.addStretch(1)
        self.aviso = QLabel(wordWrap=True)
        self.aviso.setObjectName("curvarAviso")
        pintar(self.aviso, lambda: f"color:{CORES.vermelho};")
        coluna.addWidget(self.aviso)
        rodape = QHBoxLayout()
        self.botao_endireitar = QPushButton("Endireitar", toolTip="A barra volta a ser reta entre as mesmas pontas")
        self.botao_endireitar.clicked.connect(lambda *_: self.aplicar(flecha=0.0))
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.close)
        for b in (self.botao_endireitar, fechar):
            b.setAutoDefault(False)              # o Enter num campo só aplica o campo
        rodape.addWidget(self.botao_endireitar)
        rodape.addStretch(1)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self.definir_selecao(ids)
        self.resize(700, 380)

    def definir_selecao(self, ids) -> None:
        ids = frozenset(ids)
        if ids != self.ids:
            self.aviso.setText("")
        self.ids = ids
        self.recarregar()

    def recarregar(self) -> None:
        """Os campos pelo modelo de agora."""
        barras = cp.barras(self.edificio, self.ids)

        def comum(valores):
            """O valor que todas têm; misto quando diferem."""
            v = list(valores)
            return v[0] if all(x == v[0] or None not in (x, v[0]) and not isinstance(x, str) and abs(x - v[0]) < 1e-9 for x in v) else VALOR_MISTO
        self.titulo.setText(DICA if not barras else f"{barras[0].nome} · {barras[0].perfil}" if len(barras) == 1 else f"{len(barras)} barras")
        for campo in (self.flecha, self.raio, self.lado):
            campo.setEnabled(bool(barras))
        self.flecha.definir_valor(comum(b.flecha for b in barras) if barras else 0.0)
        self.raio.definir_valor(comum(bm.arco(b).raio if b.flecha else None for b in barras) if barras else None)
        if barras and any(b.flecha for b in barras):         # na reta fica o lado que se escolheu para a próxima
            self.lado.definir_valor(comum(b.curva_para for b in barras))
        for campo in (self.flecha, self.raio):
            campo.marcar_como_original()
        self.botao_endireitar.setEnabled(any(b.flecha for b in barras))
        self.figura.definir(barras[0] if barras else None)

    # --- os comandos ---------------------------------------------------------------------------------------------------
    def aplicar(self, **pedido) -> bool:
        try:
            dif = cp.curvar(self.edificio, self.ids, **pedido)
            ok = bool(dif.alterados) and self.executor(dif)
            self.aviso.setText("" if ok or not dif.alterados else "Não aplicado: o modelo recusou.")
        except cm.ComandoRecusado as recusa:
            self.aviso.setText(f"{str(recusa)[:1].upper()}{str(recusa)[1:]}.")
            ok = False
        self.recarregar()
        return ok

    def _lado(self) -> dict:
        v = self.lado.valor()
        return {"curva_para": v} if v in bm.LADOS_DA_CURVA else {}

    def _pela_flecha(self) -> None:
        if self.flecha.valido() and self.flecha.alterado():
            self.aplicar(flecha=round(self.flecha.valor(), 9), **self._lado())

    def _pelo_raio(self) -> None:
        if self.raio.valido() and self.raio.alterado():
            v = self.raio.valor()
            self.aplicar(**({"flecha": 0.0} if v is None else {"raio": v}), **self._lado())

    def _pelo_lado(self, _valor=None) -> None:
        if any(b.flecha for b in cp.barras(self.edificio, self.ids)) and (lado := self._lado()):
            self.aplicar(**lado)
