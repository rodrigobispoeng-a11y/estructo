"""R.11: o cartão do resultado no alto do painel Propriedades (situação, aproveitamento, armadura e o atalho para a página dos
Relatórios) do elemento selecionado, depois do processamento."""
from __future__ import annotations

from html import escape

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

SIMBOLO = {rgp.ATENDE: "✓", rgp.COM_AVISOS: "⚠", rgp.NAO_ATENDE: "✗", rgp.SEM_DIMENSIONAMENTO: "!"}
MOTIVO_MAX = 120                 # caracteres do motivo no cartão; o texto inteiro fica na dica
TEXTO_MODELO_MUDOU = "O modelo mudou depois deste processamento."


def cor_da_situacao(situacao: str) -> str:
    return {rgp.ATENDE: CORES.verde_ok, rgp.COM_AVISOS: CORES.ambar, rgp.NAO_ATENDE: CORES.vermelho}.get(
        situacao, CORES.texto_secundario)


class BarraUso(QWidget):
    """A barra do aproveitamento, na mesma escala de cores das páginas dos Relatórios."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(56, 8)
        self.fracao, self.cor = 0.0, None

    def definir(self, fracao: float, cor: str | None = None) -> None:
        self.fracao, self.cor = fracao, cor
        self.update()

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(CORES.borda))
        cheio = self.width() * max(0.0, min(1.0, self.fracao))
        p.fillRect(QRectF(0, 0, max(1.0, cheio), self.height()), QColor(self.cor or rr.cor_da_fracao(self.fracao)))


class CartaoResultado(QFrame):
    abrirRelatorio = Signal(str)         # o endereço da página
    abrirPerfis = Signal(str)            # MET.21g: o elemento de aço

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("cartaoResultado")
        pintar(self, lambda: f"QFrame#cartaoResultado {{ background: {CORES.fundo_painel}; border: 1px solid "
                             f"{CORES.borda}; border-radius: 6px; }}")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 6, 6, 8)
        coluna.setSpacing(4)
        topo = QHBoxLayout()
        self.situacao = QLabel()
        topo.addWidget(self.situacao, 1)
        self.botao = QToolButton()
        self.botao.setText("Ver relatório")
        self.botao.setAutoRaise(True)
        self.botao.setCursor(Qt.CursorShape.PointingHandCursor)
        pintar(self.botao, lambda: f"QToolButton {{ color:{CORES.petroleo_aba}; border:none; padding:2px 4px; }}"
                                   "QToolButton:hover { text-decoration: underline; }")
        self.botao.setToolTip("Abrir a página deste elemento nos Relatórios")
        self.botao.clicked.connect(lambda: self.resultado and self.abrirRelatorio.emit(self.resultado.endereco))
        topo.addWidget(self.botao)
        coluna.addLayout(topo)
        self.grade = QGridLayout()
        self.grade.setHorizontalSpacing(8)
        self.grade.setVerticalSpacing(3)
        self.grade.setColumnStretch(1, 1)
        coluna.addLayout(self.grade)
        self.motivo = QLabel()
        self.motivo.setWordWrap(True)
        self.motivo.setTextFormat(Qt.TextFormat.PlainText)
        coluna.addWidget(self.motivo)
        self.mudou = QLabel(TEXTO_MODELO_MUDOU)
        self.mudou.setWordWrap(True)
        pintar(self.mudou, lambda: f"color:{CORES.ambar};")
        coluna.addWidget(self.mudou)
        self._linhas: list[tuple[QLabel, QLabel, BarraUso]] = []      # reaproveitadas de uma seleção para a outra
        self.resultado, self._modelo_mudou = None, False
        self.hide()

    def _linha(self, k: int):
        while len(self._linhas) <= k:
            n = len(self._linhas)
            rotulo, valor, barra = QLabel(), QLabel(), BarraUso()
            pintar(rotulo, lambda: f"color:{CORES.texto_secundario};")
            rotulo.linkActivated.connect(lambda _e: self.resultado and self.abrirPerfis.emit(self.resultado.elemento_id))
            valor.setWordWrap(True)
            self.grade.addWidget(rotulo, n, 0)
            self.grade.addWidget(valor, n, 1)
            self.grade.addWidget(barra, n, 2)
            self._linhas.append((rotulo, valor, barra))
        return self._linhas[k]

    def repetir(self, outro: CartaoResultado) -> None:
        self.mostrar(outro.resultado, outro._modelo_mudou)

    def mostrar(self, resultado, modelo_mudou: bool = False) -> None:
        """`resultado`: `estructo.resultado_do_elemento.ResultadoElemento`, ou None (o cartão some)."""
        self.resultado, self._modelo_mudou = resultado, modelo_mudou
        if resultado is None:
            self.hide()
            return
        self.situacao.setText(f"<span style='color:{cor_da_situacao(resultado.situacao)}; font-weight:600'>"
                              f"{SIMBOLO[resultado.situacao]} {escape(rr.ROTULO_SITUACAO[resultado.situacao])}</span>")
        for k, x in enumerate(resultado.linhas):
            rotulo, valor, barra = self._linha(k)
            rotulo.setText(f"<a href='perfis' style='color:{CORES.petroleo_aba}'>{escape(x.rotulo)}</a>" if x.acao else x.rotulo)
            rotulo.setToolTip("Ver todos os perfis da mesma família com o aproveitamento e trocar" if x.acao else "")
            valor.setText(x.valor.replace(" %", "\u00a0%"))          # o número não se separa do %
            if x.fracao is not None:
                barra.definir(x.fracao, x.cor)
            rotulo.show()
            valor.show()
            barra.setVisible(x.fracao is not None)
            self.grade.addWidget(valor, k, 1, 1, 1 if x.fracao is not None else 2)     # sem barra, a linha inteira
        for linha in self._linhas[len(resultado.linhas):]:
            for w in linha:
                w.hide()
        t = resultado.motivo
        curto = t if len(t) <= MOTIVO_MAX else t[:MOTIVO_MAX].rsplit(" ", 1)[0] + "…"
        self.motivo.setText(curto + (f" (+{resultado.outros_motivos})" if resultado.outros_motivos else ""))
        self.motivo.setToolTip(t if curto != t else "")
        self.motivo.setVisible(bool(t))
        self.mudou.setVisible(modelo_mudou)
        self.show()
