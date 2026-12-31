"""Janelas dos comandos de Ver (thread «Interface e funções», 15/11/2026): o resultado das consultas (Área e CG,
Inércia por pontos) e a Visibilidade e filtros da vista de trabalho."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QGroupBox, QHeaderView, QLabel,
                               QLineEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

# 11/12/2026 (Eng. Rodrigo, resumo da importação do TQS com 157 avisos «muito grande na tela»): a janela cresce com as
# linhas só até uma fração da tela; o resto rola. Texto longo quebra em linhas (sem «…»), e com muitas linhas aparece
# um filtro.
FRACAO_ALTURA_TELA = 0.7
LARGURA_PADRAO, LARGURA_MAXIMA = 520, 900
LINHAS_PARA_FILTRO = 15

from estructo.vistas import ELEMENTOS_VISIVEIS

# textos do modelo de vista que a planta obedece (`VistaPlanta._texto_no_modelo`)
TEXTOS_VISIVEIS = (("nomes", "Títulos dos elementos (P1, V3, L2)"), ("secoes", "Seções junto do título"),
                   ("cotas", "Cotas"), ("notas", "Notas do padrão de títulos"),
                   ("hachuras", "Hachura de desnível e de variação de seção"))


class JanelaResultadoConsulta(QDialog):
    """Tabela só de leitura (grandeza, valor) com o botão Copiar (texto separado por tabulação)."""

    def __init__(self, titulo: str, linhas: list[tuple[str, str]], nota: str = "", pai=None,
                 confirmar: str = "", marcar: dict[int, str] | None = None, sem_marcas: bool = True,
                 colunas: tuple[str, str] = ("Grandeza", "Valor")) -> None:
        """`confirmar`: o rótulo do botão que aceita a lista (TK.2); sem ele, a janela só mostra. `marcar`: as linhas com caixa de
        marcar, desmarcadas, e o que cada uma devolve em `marcados` (TK.2b); `sem_marcas`: aceita a lista sem nenhuma marcada."""
        super().__init__(pai)
        self.setObjectName("janelaResultadoConsulta")
        self.setWindowTitle(titulo)
        self.linhas = list(linhas)
        self.marcar = dict(marcar or {})
        coluna = QVBoxLayout(self)
        self.filtro = QLineEdit()
        self.filtro.setObjectName("filtroConsulta")
        self.filtro.setPlaceholderText("Filtrar (ex.: sapata, Terreo, empuxo)")
        self.filtro.setClearButtonEnabled(True)
        self.filtro.textChanged.connect(self._filtrar)
        self.filtro.setVisible(len(self.linhas) > LINHAS_PARA_FILTRO)
        coluna.addWidget(self.filtro)
        self.tabela = QTableWidget(len(self.linhas), 2)
        self.tabela.setHorizontalHeaderLabels(list(colunas))
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setWordWrap(True)
        self.tabela.setTextElideMode(Qt.TextElideMode.ElideNone)
        for k, (rotulo, valor) in enumerate(self.linhas):
            self.tabela.setItem(k, 0, QTableWidgetItem(rotulo))
            item = QTableWidgetItem(valor)
            item.setToolTip(valor)
            if k in self.marcar:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
            self.tabela.setItem(k, 1, item)
        cabecalho = self.tabela.horizontalHeader()
        cabecalho.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        cabecalho.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabela.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        coluna.addWidget(self.tabela)
        if nota:
            rotulo = QLabel(nota)
            rotulo.setWordWrap(True)
            coluna.addWidget(rotulo)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.button(QDialogButtonBox.StandardButton.Close).setText("Cancelar" if confirmar else "Fechar")
        if confirmar:
            aceitar = QPushButton(confirmar)
            aceitar.setObjectName("confirmarConsulta")
            aceitar.setDefault(True)
            botoes.addButton(aceitar, QDialogButtonBox.ButtonRole.AcceptRole)
            botoes.accepted.connect(self.accept)
            if self.marcar:
                def liberar(*_):
                    aceitar.setEnabled(sem_marcas or bool(self.marcados()))
                self.tabela.itemChanged.connect(liberar)
                liberar()
        copiar = QPushButton("Copiar")
        copiar.clicked.connect(self.copiar)
        botoes.addButton(copiar, QDialogButtonBox.ButtonRole.ActionRole)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        longo = max((len(b) for _a, b in self.linhas), default=0) > 60
        largura = LARGURA_MAXIMA if longo else LARGURA_PADRAO
        altura = 120 + 30 * len(self.linhas)
        tela = (pai.screen() if pai is not None else None) or QApplication.primaryScreen()
        if tela is not None:
            disponivel = tela.availableGeometry()
            altura = min(altura, int(FRACAO_ALTURA_TELA * disponivel.height()))
            largura = min(largura, int(0.9 * disponivel.width()))
        self.resize(largura, altura)

    def marcados(self) -> set[str]:
        return {i for k, i in self.marcar.items() if self.tabela.item(k, 1).checkState() == Qt.CheckState.Checked}

    def _filtrar(self, texto: str) -> None:
        alvo = texto.strip().casefold()
        for k, (rotulo, valor) in enumerate(self.linhas):
            self.tabela.setRowHidden(k, bool(alvo) and alvo not in f"{rotulo} {valor}".casefold())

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
