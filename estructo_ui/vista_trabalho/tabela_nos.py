"""A tabela de nós da estrutura 3D: ver, mudar, acrescentar e colar coordenadas de uma planilha. As mudanças entram num comando só ao aplicar."""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QKeySequence
from PySide6.QtWidgets import QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout

from estructo.modelo import nos_metalicos as nm
from estructo.unidades import formatar_numero
from estructo_ui.entrada import CampoEscolha

NOME, X, Z, VINCULO = 0, 1, 3, 4
COLUNAS = ("Nó", "X (m)", "Y (m)", "Z (m)", "Vínculo externo")
SOBRA = 1                                       # linhas em branco no fim
ERRADO = QColor(214, 64, 52, 70)
PAPEL_ERA = Qt.ItemDataRole.UserRole


class _Vinculo(QStyledItemDelegate):
    """A lista de vínculos na célula. O personalizado só aparece no nó que já o tem: os movimentos dele se escolhem no painel."""

    def createEditor(self, pai, _opcao, indice):  # noqa: N802
        atual = indice.data() or nm.AUTOMATICO
        campo = CampoEscolha([(v, v) for v in nm.VINCULOS if v != nm.OUTRO or atual == nm.OUTRO], atual)
        campo.setParent(pai)
        return campo

    def setEditorData(self, campo, indice) -> None:  # noqa: N802
        campo.definir_valor(indice.data() or nm.AUTOMATICO)

    def setModelData(self, campo, modelo, indice) -> None:  # noqa: N802
        modelo.setData(indice, campo.valor())


class Tabela(QTableWidget):
    def __init__(self) -> None:
        super().__init__(0, len(COLUNAS))
        self.setHorizontalHeaderLabels(COLUNAS)
        self.verticalHeader().hide()
        self.setAlternatingRowColors(True)
        self.setItemDelegateForColumn(VINCULO, _Vinculo(self))
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._calada = False
        self.itemChanged.connect(self._ao_mudar)

    # --- conteúdo -----------------------------------------------------------------------------------------------------
    def mostrar(self, nos) -> None:
        self._calada = True
        self.setRowCount(0)
        for n in nos:
            self._por([n.nome, *(formatar_numero(c + 0.0, 3) for c in n.ponto), n.guardado.vinculo if n.guardado else nm.AUTOMATICO], n.ponto)
        self._calada = False
        self._sobrar()

    def _por(self, textos, era=None) -> None:
        linha = self.rowCount()
        self.insertRow(linha)
        for k, texto in enumerate(textos):
            item = QTableWidgetItem(texto)
            if k in range(X, Z + 1):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if k == NOME and era is not None:
                item.setData(PAPEL_ERA, tuple(era))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.setItem(linha, k, item)

    def _sobrar(self) -> None:
        """Deixa sempre uma linha em branco no fim, onde se escreve ou cola o nó novo."""
        calada, self._calada = self._calada, True
        while sum(self._vazia(i) for i in range(max(0, self.rowCount() - SOBRA), self.rowCount())) < SOBRA:
            self._por(["", "", "", "", ""])
        self._calada = calada

    def texto(self, linha: int, coluna: int) -> str:
        item = self.item(linha, coluna)
        return item.text().strip() if item is not None else ""

    def era(self, linha: int):
        dado = self.item(linha, NOME).data(PAPEL_ERA)
        return tuple(dado) if dado is not None else None

    def _vazia(self, linha: int) -> bool:
        return self.era(linha) is None and not any(self.texto(linha, k) for k in range(X, Z + 1))

    def linhas(self) -> list[nm.LinhaDaTabela] | None:
        """As linhas preenchidas; None com coordenada que não é número."""
        saida = []
        for i in range(self.rowCount()):
            if self._vazia(i):
                continue
            ponto = tuple(nm.numero(self.texto(i, k)) for k in range(X, Z + 1))
            if None in ponto:
                return None
            era = self.era(i)
            if era is not None:                            # a coordenada mostrada com 3 casas não move o nó que não se mexeu
                ponto = tuple(a if formatar_numero(a + 0.0, 3) == self.texto(i, X + k) else b for k, (a, b) in enumerate(zip(era, ponto)))
            saida.append(nm.LinhaDaTabela(ponto, self.texto(i, VINCULO) or nm.AUTOMATICO, self.texto(i, NOME), era))
        return saida

    def _ao_mudar(self, _item) -> None:
        if not self._calada:
            self._conferir()

    def _conferir(self) -> None:
        self._calada = True
        for i in range(self.rowCount()):
            vazia = self._vazia(i)
            for k in range(X, Z + 1):
                if (item := self.item(i, k)) is not None:
                    errado = not vazia and nm.numero(item.text()) is None
                    item.setData(Qt.ItemDataRole.BackgroundRole, ERRADO if errado else None)
                    item.setToolTip("Escreva a coordenada em metros" if errado else "")
        self._calada = False
        self._sobrar()

    # --- copiar e colar -----------------------------------------------------------------------------------------------
    def keyPressEvent(self, ev) -> None:  # noqa: N802
        if ev.matches(QKeySequence.StandardKey.Paste):
            self.colar(QGuiApplication.clipboard().text())
        elif ev.matches(QKeySequence.StandardKey.Copy):
            QGuiApplication.clipboard().setText(self.copiado())
        elif ev.key() == Qt.Key.Key_Delete:
            self._apagar_novas()
        else:
            super().keyPressEvent(ev)

    def copiado(self) -> str:
        celulas = sorted((i.row(), i.column()) for i in self.selectedIndexes())
        linhas, colunas = sorted({r for r, _c in celulas}), sorted({c for _r, c in celulas})
        return "\n".join("\t".join(self.texto(r, c) if (r, c) in set(celulas) else "" for c in colunas) for r in linhas)

    def colar(self, texto: str) -> int:
        """Põe o bloco a partir da célula atual e devolve quantas linhas entraram. Bloco que começa pelo nome cai na coluna do nó; só de números, em X,
        ou na coordenada atual quando há menos de três. O cabeçalho da planilha fica de fora."""
        bloco = nm.ler_colado(texto)
        while bloco and not any(nm.numero(c) is not None for c in bloco[0]):
            bloco.pop(0)
        if not bloco:
            return 0
        largura = max(len(x) for x in bloco)
        linha, coluna = max(0, self.currentRow()), self.currentColumn()
        if self.currentRow() < 0:
            linha = self.rowCount() - 1
        if largura >= 3:
            coluna = NOME if largura >= 4 and all(nm.numero(c) is not None for c in bloco[0][1:4]) else X
        elif not X <= coluna <= Z:
            coluna = X
        self._calada = True
        for i, celulas in enumerate(bloco, linha):
            while i >= self.rowCount():
                self._por(["", "", "", "", ""])
            for k, texto_da_celula in enumerate(celulas, coluna):
                if k > VINCULO or k == NOME and self.era(i) is not None:
                    continue
                if k == VINCULO:
                    texto_da_celula = next((v for v in nm.VINCULOS if v.casefold() == texto_da_celula.casefold() and v != nm.OUTRO), None)
                    if texto_da_celula is None:
                        continue
                self.item(i, k).setText(texto_da_celula)
        self._calada = False
        self._conferir()
        self.itemChanged.emit(self.item(linha, X))
        return len(bloco)

    def _apagar_novas(self) -> None:
        """Delete limpa as linhas novas; o nó da estrutura se apaga no desenho, com as barras dele."""
        for i in sorted({x.row() for x in self.selectedIndexes()}, reverse=True):
            if self.era(i) is None:
                self.removeRow(i)
        self._sobrar()
        self._conferir()
        self.itemChanged.emit(self.item(self.rowCount() - 1, X))


class DialogoTabelaNos(QDialog):
    """`executar(diferença, texto)` aplica no modelo e devolve se foi aceito; `recusa()` diz por que não."""

    def __init__(self, edificio, executar, recusa, pai=None) -> None:
        super().__init__(pai)
        self.edificio, self._executar, self._recusa = edificio, executar, recusa
        self.setWindowTitle("Tabela de nós")
        self.resize(640, 620)
        coluna = QVBoxLayout(self)
        coluna.addWidget(QLabel("Cole as coordenadas de uma planilha com Ctrl+V: X, Y e Z, com ou sem o nome na frente. Na última linha entram nós novos. "
                                "Mudar a coordenada de um nó leva as barras ligadas a ele.", wordWrap=True))
        self.tabela = Tabela()
        coluna.addWidget(self.tabela, 1)
        self.aviso = QLabel("", wordWrap=True)
        coluna.addWidget(self.aviso)
        botoes = QHBoxLayout()
        colar = QPushButton("Colar", toolTip="Ctrl+V")
        colar.setAutoDefault(False)
        colar.clicked.connect(lambda: self.tabela.colar(QGuiApplication.clipboard().text()) or self.aviso.setText("Não há coordenadas na área de transferência."))
        self.botao_aplicar = QPushButton("Aplicar", enabled=False)
        self.botao_aplicar.setAutoDefault(False)
        self.botao_aplicar.clicked.connect(self.aplicar)
        fechar = QPushButton("Fechar")
        fechar.setAutoDefault(False)
        fechar.clicked.connect(self.reject)
        botoes.addWidget(colar)
        botoes.addStretch(1)
        botoes.addWidget(self.botao_aplicar)
        botoes.addWidget(fechar)
        coluna.addLayout(botoes)
        self.tabela.itemChanged.connect(lambda _i: self._resumir())
        self.mostrar()

    def mostrar(self) -> None:
        self.tabela.mostrar(nm.nos(self.edificio))
        self.tabela.setCurrentCell(self.tabela.rowCount() - 1, X)
        self._resumir()

    def _resumir(self) -> None:
        if self.tabela._calada:  # noqa: SLF001
            return
        linhas = self.tabela.linhas()
        if linhas is None:
            self.aviso.setText("Há coordenada que não é número.")
            self.botao_aplicar.setEnabled(False)
            return
        novos = sum(x.era is None for x in linhas)
        movidos = sum(x.era is not None and math.dist(x.era, x.ponto) >= 1e-6 for x in linhas)
        vinculos = {n.ponto: n.guardado.vinculo if n.guardado else nm.AUTOMATICO for n in nm.nos(self.edificio)}
        trocados = sum(x.era is not None and x.vinculo != vinculos.get(x.era) for x in linhas)
        partes = [f"{n} {um if n == 1 else varios}" for n, um, varios in ((novos, "nó novo", "nós novos"), (movidos, "nó muda de lugar", "nós mudam de lugar"),
                                                                       (trocados, "vínculo trocado", "vínculos trocados")) if n]
        self.aviso.setText(", ".join(partes) + "." if partes else f"{len(linhas)} nós.")
        self.botao_aplicar.setEnabled(bool(partes))

    def aplicar(self) -> bool:
        from estructo.modelo.comandos import ComandoRecusado
        linhas = self.tabela.linhas()
        if linhas is None:
            return False
        try:
            dif, repetidos = nm.da_tabela(self.edificio, linhas)
        except ComandoRecusado as recusa:
            self.aviso.setText(f"Não feito: {recusa}.")
            return False
        if not self._executar(dif):
            self.aviso.setText(self._recusa() or "Não feito: o modelo recusou.")
            return False
        self.mostrar()
        if repetidos:
            self.aviso.setText(f"Aplicado. {repetidos} {'ponto já era nó' if repetidos == 1 else 'pontos já eram nós'} e não se repetiu.".replace(
                "eram nós e não se repetiu", "eram nós e não se repetiram"))
        else:
            self.aviso.setText("Aplicado.")
        return True
