"""Janela flutuante da consistência da planta (pedido do Eng. Rodrigo de 13/12/2026, como no Modelador do TQS V26).

No TQS a Consistência da planta abre uma janela pequena por cima do desenho com a lista dos erros e os botões «<<»,
«>>» e «Sair»; sem erros, só a frase de que não há erros. Aqui a janela é a mesma ideia: não ocupa os painéis de baixo
nem trava a tela (não modal), fica por cima da janela principal, «<<» e «>>» andam pelas ocorrências e levam a planta a
cada uma (o mesmo dos dois cliques na lista), «Sair» (ou Esc) fecha. A lista é cópia das ocorrências da janela
principal (`lista_ocorrencias`, a fonte continua lá); a barra de estado mostra só o «!» com as contagens.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

SEM_ERROS = "Não há erros de consistência"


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

    def mostrar(self, itens) -> None:
        """Copia as ocorrências (erros primeiro, na ordem da lista) e abre a janela na primeira, sem pular a planta."""
        self._origem = sorted(list(itens), key=lambda i: "Impede o processamento" not in (i.toolTip() or ""))
        self.lista.blockSignals(True)
        self.lista.clear()
        for origem in self._origem:                # cópia: a lista principal se refaz a cada comando
            item = QListWidgetItem(origem.icon(), origem.text())
            item.setToolTip(origem.toolTip())
            item.setData(Qt.ItemDataRole.UserRole, origem.data(Qt.ItemDataRole.UserRole))
            self.lista.addItem(item)
        if not self._origem:
            self.lista.addItem(SEM_ERROS)
        self.lista.setCurrentRow(0 if self._origem else -1)
        self.lista.blockSignals(False)
        erros, avisos = contagem(self._origem)
        self.resumo.setText(f"{erros} erro(s) que impedem o processamento, {avisos} aviso(s)" if self._origem
                            else SEM_ERROS)
        for b in (self.botao_anterior, self.botao_proximo):
            b.setEnabled(len(self._origem) > 1)
        self.show()
        self.raise_()
        self.activateWindow()

    def andar(self, passo: int) -> None:
        """«>>» e «<<»: a próxima ou a anterior, dando a volta no fim da lista."""
        if self._origem:
            self.lista.setCurrentRow((self.lista.currentRow() + passo) % len(self._origem))

    def _ir(self, linha: int) -> None:
        if 0 <= linha < len(self._origem):
            self.irPara.emit(self.lista.item(linha))
