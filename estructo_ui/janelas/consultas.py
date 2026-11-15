"""Janelas dos comandos de Ver (thread «Interface e funções», 15/11/2026): o resultado das consultas (Área e CG,
Inércia por pontos) e a Visibilidade e filtros da vista de trabalho."""
from __future__ import annotations

from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QGroupBox, QHeaderView, QLabel,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from estructo.vistas import ELEMENTOS_VISIVEIS

# textos do modelo de vista que a planta obedece (`VistaPlanta._texto_no_modelo`)
TEXTOS_VISIVEIS = (("nomes", "Títulos dos elementos (P1, V3, L2)"), ("secoes", "Seções junto do título"),
                   ("cotas", "Cotas"), ("notas", "Notas do padrão de títulos"),
                   ("hachuras", "Hachura de desnível e de variação de seção"))


class JanelaResultadoConsulta(QDialog):
    """Tabela só de leitura (grandeza, valor) com o botão Copiar (texto separado por tabulação)."""

    def __init__(self, titulo: str, linhas: list[tuple[str, str]], nota: str = "", pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaResultadoConsulta")
        self.setWindowTitle(titulo)
        self.linhas = list(linhas)
        coluna = QVBoxLayout(self)
        self.tabela = QTableWidget(len(self.linhas), 2)
        self.tabela.setHorizontalHeaderLabels(["Grandeza", "Valor"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for k, (rotulo, valor) in enumerate(self.linhas):
            self.tabela.setItem(k, 0, QTableWidgetItem(rotulo))
            self.tabela.setItem(k, 1, QTableWidgetItem(valor))
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        coluna.addWidget(self.tabela)
        if nota:
            rotulo = QLabel(nota)
            rotulo.setWordWrap(True)
            coluna.addWidget(rotulo)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        copiar = QPushButton("Copiar")
        copiar.clicked.connect(self.copiar)
        botoes.addButton(copiar, QDialogButtonBox.ButtonRole.ActionRole)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self.resize(520, 120 + 30 * len(self.linhas))

    def texto(self) -> str:
        return "\n".join(f"{a}\t{b}" for a, b in self.linhas)

    def copiar(self) -> None:
        QApplication.clipboard().setText(self.texto())


class JanelaVisibilidade(QDialog):
    """Visibilidade e filtros da vista de trabalho: categorias de elementos e textos (como o «Visibilidade/Gráficos»
    do Revit). Vale só para esta sessão e para as vistas abertas; o modelo de vista gravado no projeto não muda."""

    def __init__(self, elementos, textos: dict[str, bool], pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaVisibilidade")
        self.setWindowTitle("Visibilidade e filtros")
        coluna = QVBoxLayout(self)
        grupo = QGroupBox("Elementos")
        lista = QVBoxLayout(grupo)
        self.caixas_elementos: dict[str, QCheckBox] = {}
        for nome in ELEMENTOS_VISIVEIS:
            caixa = QCheckBox(nome)
            caixa.setChecked(nome in elementos)
            lista.addWidget(caixa)
            self.caixas_elementos[nome] = caixa
        coluna.addWidget(grupo)
        grupo = QGroupBox("Textos e hachuras (planta)")
        lista = QVBoxLayout(grupo)
        self.caixas_textos: dict[str, QCheckBox] = {}
        for chave, rotulo in TEXTOS_VISIVEIS:
            caixa = QCheckBox(rotulo)
            caixa.setChecked(bool(textos.get(chave, True)))
            lista.addWidget(caixa)
            self.caixas_textos[chave] = caixa
        coluna.addWidget(grupo)
        nota = QLabel("Vale para as vistas abertas nesta sessão. Para gravar no projeto, use Ver › Modelos de vista.")
        nota.setWordWrap(True)
        coluna.addWidget(nota)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def escolha(self) -> tuple[list[str], dict[str, bool]]:
        return ([n for n, c in self.caixas_elementos.items() if c.isChecked()],
                {k: c.isChecked() for k, c in self.caixas_textos.items()})
