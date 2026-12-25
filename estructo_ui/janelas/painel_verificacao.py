"""R.15: o painel «Resultado do processamento» no alto da calculadora aberta por um elemento do modelo: a situação dele e uma
linha por seção, lance, armadura ou combinação (`estructo.verificacao_do_elemento.Verificacao`). Escolher uma linha leva
os dados dela à calculadora (`escolhida`)."""
from __future__ import annotations

from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame, QHeaderView, QLabel, QScrollArea, QSizePolicy, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo_ui.textos_tela import nas_unidades_da_tela, sem_codigos
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

LINHAS_VISIVEIS = 5
LARGURA_JANELA = 1520
ALTURA_JANELA = 900           # px: com o painel, a janela ainda cabe numa tela de 1080 linhas
TEXTO_MODELO_MUDOU = "O modelo mudou depois deste processamento: processe de novo para atualizar os resultados."


class PainelVerificacao(QFrame):
    escolhida = Signal(int)

    def __init__(self, verificacao, dica: str = "", modelo_mudou: bool = False, com_tabela: bool = True,
                 linhas_visiveis: int = LINHAS_VISIVEIS, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("cartaoFerramenta")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.verificacao = v = verificacao
        self.linhas_visiveis = linhas_visiveis
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 8, 10, 8)
        coluna.setSpacing(6)
        self.titulo = QLabel()
        self.titulo.setObjectName("tituloVerificacao")
        situacao = "" if v.ok is None else (f" &nbsp;<span style='color:{CORES.verde_ok if v.ok else CORES.vermelho}'><b>"
                                            f"{'✓ Atende' if v.ok else '✕ Não atende'}</b></span>")
        self.titulo.setText(f"<b>Resultado do processamento</b> &nbsp;{escape(v.titulo)}{situacao}")
        coluna.addWidget(self.titulo)
        self.mudou = QLabel(TEXTO_MODELO_MUDOU)
        self.mudou.setWordWrap(True)
        pintar(self.mudou, lambda: f"color:{CORES.ambar}; font-weight:600;")
        self.mudou.setVisible(modelo_mudou)
        coluna.addWidget(self.mudou)
        self.motivos = QLabel("\n".join(nas_unidades_da_tela(sem_codigos(m)) for m in v.motivos))
        self.motivos.setWordWrap(True)
        self.motivos.setTextFormat(Qt.TextFormat.PlainText)
        pintar(self.motivos, lambda: f"color:{CORES.vermelho};")
        self.motivos.setVisible(bool(v.motivos) and v.ok is False)
        coluna.addWidget(self.motivos)
        self.tabela = t = QTableWidget(len(v.linhas), len(v.colunas))
        t.setObjectName("tabelaVerificacaoDoElemento")
        t.setHorizontalHeaderLabels(v.colunas)
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        t.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        t.setAlternatingRowColors(True)
        situacao = v.colunas.index("Situação") if "Situação" in v.colunas else -1
        for i, linha in enumerate(v.linhas):
            for j, texto in enumerate(linha.valores):
                item = QTableWidgetItem(nas_unidades_da_tela(sem_codigos(texto)) if j == situacao else texto)
                if j == situacao and linha.ok is not None:
                    item.setForeground(QColor(CORES.verde_ok if linha.ok else CORES.vermelho))
                elif j and texto[:1] in "-0123456789" and "ø" not in texto:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                t.setItem(i, j, item)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(situacao >= 0)
        t.setVisible(com_tabela and bool(v.linhas))
        coluna.addWidget(t)
        self.dica = QLabel(dica)
        self.dica.setWordWrap(True)
        self.dica.setObjectName("textoSecundario")
        self.dica.setVisible(bool(dica))
        coluna.addWidget(self.dica)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        t.currentCellChanged.connect(lambda i, _j, antes, _k: i >= 0 and i != antes and self.escolhida.emit(i))
        self.ajustar_altura()

    def ajustar_altura(self) -> None:
        """A tabela mostra até `linhas_visiveis` linhas; as outras rolam."""
        t = self.tabela
        n = min(t.rowCount(), self.linhas_visiveis)
        altura = sum(t.rowHeight(i) for i in range(n)) + max(t.horizontalHeader().sizeHint().height(), 26) + 2 * t.frameWidth()
        t.setFixedHeight(altura + (t.horizontalScrollBar().sizeHint().height() if t.horizontalScrollBar().maximum() else 0) + 2)

    def showEvent(self, evento) -> None:                                             # noqa: N802 (Qt)
        super().showEvent(evento)
        self.ajustar_altura()                    # com a folha de estilo da janela aplicada

    def escolher(self, i: int) -> None:
        """Marca a linha `i` (emite `escolhida` se ela mudou)."""
        if 0 <= i < self.tabela.rowCount():
            self.tabela.setCurrentCell(i, 0)


def por_painel(janela: QWidget, corpo: QVBoxLayout, painel: PainelVerificacao, faixa: QWidget | None = None,
               divisor: QSplitter | None = None, cabecalho=None) -> None:
    """Põe o painel no alto do `corpo` da calculadora: a `faixa` de aviso do cálculo isolado sai (a dica do painel diz o que
    vale), o resultado do `divisor` ganha rolagem e a janela abre numa altura que cabe na tela."""
    janela.painel_verificacao = painel
    janela.setWindowTitle(f"{painel.verificacao.titulo} · verificação")
    if cabecalho is not None:
        cabecalho.definir_titulo(f"Verificação · {painel.verificacao.titulo}")
    corpo.insertWidget(0, painel)
    if faixa is not None:
        faixa.hide()
    if divisor is not None:
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setWidget(divisor.widget(1))             # sai do divisor ao trocar de pai
        divisor.addWidget(rolagem)
        divisor.setStretchFactor(1, 1)
        esquerda = max(420, divisor.widget(0).widget().minimumSizeHint().width() + 24)      # a entrada inteira e a barra dela
        divisor.setSizes([esquerda, LARGURA_JANELA - esquerda])
    janela.setMinimumHeight(0)
    tela = janela.screen().availableGeometry()
    janela.resize(min(LARGURA_JANELA, tela.width()), min(ALTURA_JANELA, tela.height() - 40))
