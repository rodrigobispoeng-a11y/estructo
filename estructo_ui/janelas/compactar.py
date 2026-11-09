"""Seletor do conteúdo do modelo compactado (pedido FER-02 de 09/11/2026)."""
from __future__ import annotations

from PySide6.QtWidgets import QButtonGroup, QDialog, QDialogButtonBox, QLabel, QRadioButton, QVBoxLayout

# (chave em estructo.modelo.arquivo.CONTEUDOS_COMPACTAR, rótulo, o que vai junto)
OPCOES = (
    ("backup", "Backup",
     "Só os itens essenciais ao processamento: modelo, cargas, critérios e configurações. "
     "Arquivo pequeno; os resultados se refazem processando de novo."),
    ("envio", "Envio para conferência",
     "O modelo com as listagens e os desenhos, sem os resultados do processamento."),
    ("completo", "Completo",
     "O modelo com os resultados do processamento, as listagens e os desenhos."),
)
PADRAO = "backup"


class DialogoCompactar(QDialog):
    def __init__(self, pai=None, inicial: str = PADRAO) -> None:
        super().__init__(pai)
        self.setWindowTitle("Compactar modelo")
        self.setObjectName("dialogoCompactar")
        self.setMinimumWidth(480)
        caixa = QVBoxLayout(self)
        caixa.setSizeConstraint(QVBoxLayout.SizeConstraint.SetMinimumSize)   # texto quebrado não corta
        caixa.addWidget(QLabel("O que vai no modelo compactado?"))
        self.grupo = QButtonGroup(self)
        self.opcoes: dict[str, QRadioButton] = {}
        if inicial not in {c for c, _r, _d in OPCOES}:
            inicial = PADRAO                     # escolha lembrada que não existe mais
        for chave, rotulo, descricao in OPCOES:
            botao = QRadioButton(rotulo)
            botao.setObjectName(f"compactar_{chave}")
            botao.setChecked(chave == inicial)
            self.grupo.addButton(botao)
            self.opcoes[chave] = botao
            texto = QLabel(descricao)
            texto.setWordWrap(True)
            texto.setIndent(22)
            texto.setMinimumWidth(440)
            caixa.addWidget(botao)
            caixa.addWidget(texto)
        caixa.addWidget(QLabel("Listagens e desenhos entram quando o Estructo passar a gerá-los."))
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Compactar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        caixa.addWidget(botoes)

    def conteudo(self) -> str:
        return next(chave for chave, botao in self.opcoes.items() if botao.isChecked())
