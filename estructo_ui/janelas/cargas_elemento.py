"""K.4c: cargas lançadas numa laje (por área) ou numa viga (linear). Sem cálculo aqui: a tela edita a lista de
`CargaAplicada` e a janela principal grava pelo comando de domínio `alterar` (desfaz com Ctrl+Z).

Uma linha por carga: natureza (permanente ou variável), valor na unidade do perfil, descrição. A carga escolhida na
biblioteca NBR 6120 (D.2C) entra com a origem gravada e fica travada (valor e natureza são os da tabela); para outro
valor, remova e digite.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from estructo.cargas import somatorios as som
from estructo.modelo import elementos as el
from estructo.unidades import de_interna, formatar_numero, ler_numero, para_interna, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES

COLUNAS = ("Natureza", "Valor", "Unidade", "Descrição")
GRANDEZA = {"Laje": "pressao", "Viga": "forca_por_comprimento"}
AVISO_TQS = "Não comparado com o TQS: os somatórios se conferem no K.7."


class JanelaCargasElemento(QDialog):
    def __init__(self, elemento, tipo: str, perfil: str = "TQS", biblioteca=None, pai: QWidget | None = None, *,
                 pasta: str = "") -> None:
        super().__init__(pai)
        self.setObjectName("janelaCargasElemento")
        self.setWindowTitle(f"Cargas: {elemento.nome}")
        self.resize(760, 420)
        self.tipo = tipo
        self.grandeza = GRANDEZA[tipo]
        self.perfil = perfil
        self.unidade = unidade_de_apresentacao(self.grandeza, perfil)
        self.biblioteca = biblioteca
        self.pasta = pasta
        self._origens: list[dict | None] = []
        self._exibidos: list[tuple[str, float]] = []      # (texto mostrado, valor interno): sem edição, vale o exato
        coluna = QVBoxLayout(self)
        onde = ("Carga por área na laje (contorno até o eixo das vigas, menos furos e aberturas)" if tipo == "Laje"
                else "Carga linear ao longo do eixo da viga")
        explica = QLabel(f"{onde}. O peso próprio sai da geometria e não entra aqui.")
        explica.setWordWrap(True)
        coluna.addWidget(explica)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaCargasElemento")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().hide()
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar")
        self.botao_biblioteca = QPushButton("Da biblioteca…")
        self.botao_remover = QPushButton("Remover")
        for b in (self.botao_adicionar, self.botao_biblioteca, self.botao_remover):
            botoes.addWidget(b)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        todas = getattr(elemento, "excecoes", None)
        excecoes = sum(1 for campos in (todas.values() if isinstance(todas, dict) else ())
                       if isinstance(campos, dict) and "cargas" in campos)
        if excecoes:                  # D-60: a janela edita o elemento base; a exceção da ocorrência continua valendo
            aviso = QLabel(f"{excecoes} ocorrência(s) desta planta têm cargas próprias (exceção) e não mudam aqui.")
            aviso.setObjectName("avisoExcecao")
            aviso.setWordWrap(True)
            coluna.addWidget(aviso)
        self.nota = QLabel(AVISO_TQS)
        self.nota.setObjectName("avisoTqs")
        self.nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.nota)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.botao_adicionar.clicked.connect(lambda: self.adicionar())
        self.botao_biblioteca.clicked.connect(lambda: self.escolher_da_biblioteca())
        self.botao_remover.clicked.connect(self.remover)
        self.tabela.itemChanged.connect(lambda *_: self._conferir())
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        for c in elemento.cargas:
            self._linha(c)
        self._conferir()

    # --- linhas ------------------------------------------------------------------------------------
    def _linha(self, carga: el.CargaAplicada) -> None:
        r = self.tabela.rowCount()
        self.tabela.blockSignals(True)
        self.tabela.insertRow(r)
        travada = carga.origem is not None
        natureza = QComboBox()
        natureza.addItems(el.NATUREZAS_CARGA)
        natureza.setCurrentText(carga.natureza)
        natureza.setEnabled(not travada)
        natureza.currentTextChanged.connect(lambda *_: self._conferir())
        self.tabela.setCellWidget(r, 0, natureza)
        valor = QTableWidgetItem(formatar_numero(de_interna(carga.valor, self.grandeza, self.unidade), 3))
        valor.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        unidade = QTableWidgetItem(self.unidade)
        unidade.setFlags(unidade.flags() & ~Qt.ItemFlag.ItemIsEditable)
        descricao = QTableWidgetItem(som.descricao_da_carga(carga) if travada else carga.descricao)
        if travada:
            for item in (valor, descricao):
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setToolTip("Da biblioteca: " + som.descricao_da_carga(carga))
        for k, item in ((1, valor), (2, unidade), (3, descricao)):
            self.tabela.setItem(r, k, item)
        self._origens.append(carga.origem)
        self._exibidos.append((valor.text(), carga.valor))
        self.tabela.blockSignals(False)

    def adicionar(self, natureza: str = "Permanente", valor: float = 0.0, descricao: str = "") -> None:
        self._linha(el.CargaAplicada(natureza, valor, descricao))
        self.tabela.selectRow(self.tabela.rowCount() - 1)
        self._conferir()

    def adicionar_da_biblioteca(self, item, arquivo: str) -> bool:
        if item.grandeza != self.grandeza:
            recebe = "a laje recebe carga por área" if self.tipo == "Laje" else "a viga recebe carga linear"
            QMessageBox.warning(self, "Carga da biblioteca", f"{item.descricao}: é carga {item.aplicacao.lower()}; "
                                f"{recebe}.")
            return False
        try:
            carga = som.carga_da_biblioteca(item, arquivo)
        except ValueError as erro:
            QMessageBox.warning(self, "Carga da biblioteca", str(erro))
            return False
        self._linha(carga)
        self._conferir()
        return True

    def escolher_da_biblioteca(self) -> bool:
        from estructo_ui.janelas.tabela_cargas import JanelaTabelaCargas
        janela = JanelaTabelaCargas(self.biblioteca, self.perfil, self, escolher=True, pasta=self.pasta)
        if janela.exec() != QDialog.DialogCode.Accepted or janela.carga_escolhida() is None:
            return False
        b = janela.biblioteca
        return self.adicionar_da_biblioteca(janela.carga_escolhida(), b.arquivo if b else "")

    def remover(self) -> None:
        linhas = sorted({i.row() for i in self.tabela.selectionModel().selectedRows()}, reverse=True)
        for r in linhas:
            self.tabela.removeRow(r)
            del self._origens[r]
            del self._exibidos[r]
        self._conferir()

    # --- leitura -----------------------------------------------------------------------------------
    def cargas(self) -> list[el.CargaAplicada]:
        """A lista na unidade interna (kN/m² ou kN/m); ValueError com a linha se algum valor não é número."""
        saida = []
        for r in range(self.tabela.rowCount()):
            natureza = self.tabela.cellWidget(r, 0).currentText()
            texto = self.tabela.item(r, 1).text()
            mostrado, exato = self._exibidos[r]
            try:
                # o texto arredonda na unidade do perfil: sem edição, a carga guarda o valor exato que tinha
                valor = exato if texto == mostrado else para_interna(ler_numero(texto), self.grandeza, self.unidade)
            except ValueError as erro:
                raise ValueError(f"linha {r + 1}: {erro}") from None
            origem = self._origens[r]
            descricao = self.tabela.item(r, 3).text().strip()
            if origem is not None:
                descricao = origem.get("descricao", descricao)
            saida.append(el.CargaAplicada(natureza, valor, descricao, origem))
        return saida

    def _conferir(self) -> None:
        try:
            cargas = self.cargas()
        except ValueError as erro:
            self.barra.botao_aplicar.setEnabled(False)
            self.barra.motivo.setText(f"Valor inválido na {erro}")
            return
        negativas = [c for c in cargas if c.valor < 0]
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.motivo.setText("Carga negativa (para cima) aceita com aviso na validação" if negativas else "")
        self.botao_remover.setEnabled(self.tabela.rowCount() > 0)

    def _aceitar(self) -> None:
        try:
            self.cargas()
        except ValueError:
            return
        self.accept()
