"""R.12: a legenda do mapa do aproveitamento sobre a planta e o 3D: o critério, as classes com a cor e a contagem, e a caixa que
liga ou desliga cada classe na vista."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from estructo import mapa_aproveitamento as ma
from estructo_ui.cartao_resultado import TEXTO_MODELO_MUDOU
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

MARGEM = 10
DICAS = {
    ma.APROVEITAMENTO: "A maior razão entre a solicitação e o limite de cada elemento: flexão composta no lance do pilar; cortante, "
                       "torção e flecha na viga; tensão no solo na sapata; carga na estaca no bloco; o perfil de aço fica verde se passa em "
                       "todas as verificações e vermelho se não passa. No 3D, cada lance de pilar conta um. Lajes e os outros "
                       "elementos não têm uma razão única e ficam em «Sem aproveitamento».",
    ma.SOLDAS: "As soldas lançadas no modelo, na cor da verificação de cada peça soldada. O 3D mostra os cordões; a planta, a pior solda de "
               "cada peça. Clique num cordão para escolher a peça que ele solda.",
    ma.LOTE: "O lote de cada peça de aço, o que a fábrica entrega junto. Os lotes são definidos em «Listas e lotes» ou nas Propriedades da peça.",
    ma.FASE: "A fase da montagem de cada peça de aço. As fases são definidas em «Listas e lotes» ou nas Propriedades da peça.",
    ma.SITUACAO: "A situação de cada elemento no último processamento, a mesma dos Relatórios.",
}


class LegendaMapa(QFrame):
    criterioEscolhido = Signal(str)
    classeLigada = Signal(str, bool)
    fecharPedido = Signal()

    def __init__(self, vista, area) -> None:
        """`area`: o widget do desenho, dentro de `vista`; a legenda fica no canto de cima à esquerda dele."""
        super().__init__(vista)
        self.setObjectName("legendaMapa")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        nativa = area.testAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        if nativa:
            self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)      # por cima da área do VTK, que é nativa
        raio = 0 if nativa else 8                    # na janela nativa o canto arredondado sai preto
        self.area = area
        pintar(self, lambda: f"QFrame#legendaMapa {{ background: {CORES.fundo_painel}; border: 1px solid "
                             f"{CORES.borda_forte}; border-radius: {raio}px; }}")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 8, 10, 10)
        coluna.setSpacing(6)
        topo = QHBoxLayout()
        self.criterio = QComboBox()
        self.criterio.setObjectName("legendaMapaCriterio")
        for chave, rotulo in ma.CRITERIOS:
            self.criterio.addItem(rotulo, chave)
        self.criterio.activated.connect(lambda _i: self.criterioEscolhido.emit(self.criterio.currentData()))
        topo.addWidget(self.criterio, 1)
        fechar = QToolButton()
        fechar.setObjectName("legendaMapaFechar")
        fechar.setText("×")
        fechar.setAutoRaise(True)
        fechar.setToolTip("Desligar as cores")
        fechar.clicked.connect(self.fecharPedido)
        topo.addWidget(fechar)
        coluna.addLayout(topo)
        corpo = QWidget(objectName="legendaMapaClasses")
        self.rolagem = QScrollArea(widgetResizable=True, frameShape=QFrame.Shape.NoFrame, horizontalScrollBarPolicy=Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rolagem.setStyleSheet("QScrollArea, QWidget#legendaMapaClasses { background: transparent; }")
        self.rolagem.setWidget(corpo)
        self.grade = QGridLayout(corpo)
        self.grade.setContentsMargins(0, 0, 0, 0)
        self.grade.setHorizontalSpacing(8)
        self.grade.setVerticalSpacing(4)
        self.grade.setColumnStretch(1, 1)
        coluna.addWidget(self.rolagem)
        self.mudou = QLabel(TEXTO_MODELO_MUDOU)
        self.mudou.setWordWrap(True)
        pintar(self.mudou, lambda: f"color:{CORES.ambar};")
        coluna.addWidget(self.mudou)
        self.linhas: dict[str, tuple[QLabel, QCheckBox, QLabel]] = {}
        self._classes = None
        area.installEventFilter(self)
        self.hide()

    def oferecer(self, criterios: tuple) -> None:
        """Os critérios da lista: o das soldas só aparece quando há soldas verificadas; os de lote e fase, quando há peças neles."""
        if tuple((self.criterio.itemData(k), self.criterio.itemText(k)) for k in range(self.criterio.count())) != criterios:
            self.criterio.clear()
            for chave, rotulo in criterios:
                self.criterio.addItem(rotulo, chave)

    def _montar(self, classes: tuple) -> None:
        for widgets in self.linhas.values():
            for w in widgets:
                self.grade.removeWidget(w)
                w.hide()
                w.deleteLater()
        self.linhas = {}
        for k, c in enumerate(classes):
            amostra, caixa, numero = QLabel(), QCheckBox(c.rotulo), QLabel()
            amostra.setFixedSize(14, 14)
            amostra.setStyleSheet(f"background:{c.cor}; border-radius:3px;")
            caixa.setToolTip("Mostrar as cores desta classe")
            caixa.toggled.connect(lambda ligada, chave=c.chave: self.classeLigada.emit(chave, ligada))
            numero.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            pintar(numero, lambda: f"color:{CORES.texto_secundario};")
            for coluna, w in enumerate((amostra, caixa, numero)):
                self.grade.addWidget(w, k, coluna)
                w.show()                             # senão a moldura se mede antes de o Qt mostrar as linhas novas
            self.linhas[c.chave] = (amostra, caixa, numero)
        self._classes = classes

    def mostrar(self, criterio: str, classes: tuple, contagem: dict[str, int], desligadas, modelo_mudou: bool) -> None:
        """`classes`: as `mapa_aproveitamento.Classe` das linhas."""
        if classes != self._classes:
            self._montar(classes)
        self.criterio.setCurrentIndex(self.criterio.findData(criterio))
        self.criterio.setToolTip(DICAS[criterio])
        for chave, (_amostra, caixa, numero) in self.linhas.items():
            caixa.blockSignals(True)
            caixa.setChecked(chave not in desligadas)
            caixa.blockSignals(False)
            numero.setText(str(contagem.get(chave, 0)))
        self.mudou.setVisible(modelo_mudou)
        self.show()
        self.posicionar()

    def posicionar(self) -> None:
        """Mais alta que a vista, a lista das classes rola."""
        self.grade.activate()
        lista = self.grade.sizeHint()
        self.rolagem.setFixedHeight(lista.height())
        self.layout().activate()
        resto = self.layout().sizeHint().height() - lista.height()
        altura = min(lista.height(), max(80, self.area.height() - 2 * MARGEM - resto))
        self.rolagem.setFixedHeight(altura)
        self.rolagem.setMinimumWidth(lista.width() + (self.rolagem.verticalScrollBar().sizeHint().width() + 4 if altura < lista.height() else 0))
        self.layout().activate()
        self.adjustSize()
        canto = self.area.mapTo(self.parentWidget(), self.area.rect().topLeft())
        self.move(canto.x() + MARGEM, canto.y() + MARGEM)
        self.raise_()

    def eventFilter(self, objeto, evento) -> bool:
        if objeto is self.area and evento.type() in (QEvent.Type.Resize, QEvent.Type.Move) and not self.isHidden():
            self.posicionar()
        return super().eventFilter(objeto, evento)
