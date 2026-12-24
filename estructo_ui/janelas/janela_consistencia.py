"""Janela flutuante da consistência da planta (pedido do Eng. Rodrigo de 13/12/2026, como no Modelador do TQS V26).

No TQS a Consistência da planta abre uma janela pequena por cima do desenho com a lista dos erros e os botões «<<»,
«>>» e «Sair»; sem erros, só a frase de que não há erros. Aqui a janela é a mesma ideia: não ocupa os painéis de baixo
nem trava a tela (não modal), fica por cima da janela principal, «<<» e «>>» andam pelas ocorrências e levam a planta a
cada uma (o mesmo dos dois cliques na lista), «Sair» (ou Esc) fecha. PRE.5a: a viga pré-moldada fora da cota no apoio
entra na lista com os botões que a corrigem (`corrigir`). A lista é cópia das ocorrências da janela
principal (`lista_ocorrencias`, a fonte continua lá); a barra de estado mostra só o «!» com as contagens.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget

SEM_ERROS = "Não há erros de consistência"
PAPEL_CORRECOES = Qt.ItemDataRole.UserRole + 1            # as `apoios_pre_moldados.Correcao` da ocorrência


def contagem(itens) -> tuple[int, int]:
    """(erros, avisos) das ocorrências: o erro impede o processamento (dica «Impede o processamento»)."""
    erros = sum("Impede o processamento" in (i.toolTip() or "") for i in itens)
    return erros, len(itens) - erros


def texto_do_indicador(erros: int, avisos: int) -> str:
    """O botão da barra de estado: só o «!» com as quantidades (pedido de 13/12/2026)."""
    return f"! {erros} | {avisos}"


class JanelaConsistencia(QDialog):
    """Lista das ocorrências com «<<», «>>» e «Sair»; `irPara(item)` leva a planta à ocorrência escolhida."""

    irPara = Signal(object)                  # QListWidgetItem desta lista (UserRole: pavimento e elementos)

    corrigir = Signal(object, bool)          # a correção escolhida e se vale para todos os apoios iguais

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaConsistencia")
        self.setWindowTitle("Consistência da planta")
        self.setModal(False)
        self.setWindowFlag(Qt.WindowType.Tool, True)             # por cima da principal, sem botão na barra do Windows
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.resize(560, 260)
        self._origem: list[QListWidgetItem] = []
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(8, 8, 8, 8)
        coluna.setSpacing(6)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoConsistencia")
        coluna.addWidget(self.resumo)
        self.lista = QListWidget()
        self.lista.setObjectName("listaConsistencia")
        self.lista.setWordWrap(True)
        self.lista.currentRowChanged.connect(self._ir)
        self.lista.itemDoubleClicked.connect(lambda *_: self._ir(self.lista.currentRow()))
        coluna.addWidget(self.lista, 1)
        self.faixa_correcoes = QWidget()
        self.faixa_correcoes.setObjectName("faixaCorrecoes")
        self._linha_correcoes = QHBoxLayout(self.faixa_correcoes)
        self._linha_correcoes.setContentsMargins(0, 0, 0, 0)
        self._linha_correcoes.setSpacing(6)
        self.em_todos = QCheckBox("Em todos os apoios")
        self.em_todos.setObjectName("corrigirEmTodos")
        self.em_todos.setToolTip("Aplica a mesma correção em cada apoio da lista que a aceita, com as medidas dele. "
                                 "Se dois pedem medidas diferentes da mesma peça, vale o primeiro. Um Ctrl+Z desfaz tudo.")
        self._linha_correcoes.addStretch(1)
        self._linha_correcoes.addWidget(self.em_todos)
        self.faixa_correcoes.hide()
        coluna.addWidget(self.faixa_correcoes)
        self.lista.currentRowChanged.connect(self._mostrar_correcoes)
        botoes = QHBoxLayout()
        self.botao_anterior = QPushButton("<<")
        self.botao_anterior.setObjectName("consistenciaAnterior")
        self.botao_anterior.setToolTip("Ocorrência anterior")
        self.botao_proximo = QPushButton(">>")
        self.botao_proximo.setObjectName("consistenciaProximo")
        self.botao_proximo.setToolTip("Próxima ocorrência")
        self.botao_sair = QPushButton("Sair")
        self.botao_sair.setObjectName("consistenciaSair")
        self.botao_anterior.clicked.connect(lambda: self.andar(-1))
        self.botao_proximo.clicked.connect(lambda: self.andar(+1))
        self.botao_sair.clicked.connect(self.close)
        for b in (self.botao_anterior, self.botao_proximo):
            b.setFixedWidth(48)
            botoes.addWidget(b)
        botoes.addStretch(1)
        botoes.addWidget(self.botao_sair)
        coluna.addLayout(botoes)

    def mostrar(self, itens, linha: int = 0) -> None:
        """Copia as ocorrências (erros primeiro, na ordem da lista) e abre a janela na primeira (ou em `linha`), sem
        pular a planta."""
        self._origem = sorted(list(itens), key=lambda i: "Impede o processamento" not in (i.toolTip() or ""))
        self.lista.blockSignals(True)
        self.lista.clear()
        for origem in self._origem:                # cópia: a lista principal se refaz a cada comando
            item = QListWidgetItem(origem.icon(), origem.text())
            item.setToolTip(origem.toolTip())
            for papel in (Qt.ItemDataRole.UserRole, PAPEL_CORRECOES):
                item.setData(papel, origem.data(papel))
            self.lista.addItem(item)
        if not self._origem:
            self.lista.addItem(SEM_ERROS)
        self.lista.setCurrentRow(min(max(linha, 0), len(self._origem) - 1))
        self.lista.blockSignals(False)
        self._mostrar_correcoes(self.lista.currentRow())
        erros, avisos = contagem(self._origem)
        self.resumo.setText(f"{erros} erro(s) que impedem o processamento, {avisos} aviso(s)" if self._origem
                            else SEM_ERROS)
        for b in (self.botao_anterior, self.botao_proximo):
            b.setEnabled(len(self._origem) > 1)
        self.show()
        self.raise_()
        self.activateWindow()

    def _mostrar_correcoes(self, linha: int) -> None:
        """Um botão por correção da ocorrência escolhida; a dica diz o que muda. Sem correção, a faixa some."""
        for b in self.faixa_correcoes.findChildren(QPushButton):
            self._linha_correcoes.removeWidget(b)
            b.hide()                         # o botão clicado ainda está no próprio sinal
            b.deleteLater()
        item = self.lista.item(linha) if 0 <= linha < len(self._origem) else None
        correcoes = (item.data(PAPEL_CORRECOES) if item is not None else None) or ()
        for k, c in enumerate(correcoes):
            repetido = sum(x.nome == c.nome for x in correcoes) > 1
            b = QPushButton(f"{c.nome} em {c.apoio}" if repetido else c.nome)
            b.setToolTip(c.detalhe[:1].upper() + c.detalhe[1:])
            b.setAutoDefault(False)
            b.clicked.connect(lambda _=False, c=c: self.corrigir.emit(c, self.em_todos.isChecked()))
            self._linha_correcoes.insertWidget(k, b)
        self.faixa_correcoes.setVisible(bool(correcoes))
        if item is not None:                 # a faixa muda a altura da lista: a linha escolhida continua à vista
            QTimer.singleShot(0, self, lambda: self.lista.scrollToItem(self.lista.currentItem()))

    def andar(self, passo: int) -> None:
        """«>>» e «<<»: a próxima ou a anterior, dando a volta no fim da lista."""
        if self._origem:
            self.lista.setCurrentRow((self.lista.currentRow() + passo) % len(self._origem))

    def _ir(self, linha: int) -> None:
        if 0 <= linha < len(self._origem):
            self.irPara.emit(self.lista.item(linha))
