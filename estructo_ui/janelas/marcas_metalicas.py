"""AS.2: a aba «Marcas» de «Peças e conjuntos» (numerar, o que mudou depois, a peça principal) e a comparação de duas peças."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo.aco import comparar_pecas as cp
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import numerar_pecas as np_
from estructo.modelo import comandos as cm
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

PAPEL = Qt.ItemDataRole.UserRole
COLUNAS = ("Marca", "Situação", "Peça", "Descrição", "Quant.", "O que mudou")
A_REVER = (nu.MUDOU, nu.SEM_MARCA, np_.FORA)


def _tabela(colunas) -> QTableWidget:
    t = QTableWidget(0, len(colunas), alternatingRowColors=True)
    t.setHorizontalHeaderLabels(colunas)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.verticalHeader().hide()
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    return t


class AbaDasMarcas(QWidget):
    """A janela que a contém guarda o projeto, o edifício e o executor, e recarrega depois de cada mudança."""

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.janela, self.linhas, self.f, self.pendentes = janela, [], None, 0
        coluna = QVBoxLayout(self)
        self.lembrete = QLabel(wordWrap=True)
        self.lembrete.setObjectName("marcasLembrete")
        coluna.addWidget(self.lembrete)
        self.tabela = _tabela(COLUNAS)
        self.tabela.setObjectName("marcasDasPecas")
        self.tabela.itemSelectionChanged.connect(self._escolheu)
        coluna.addWidget(self.tabela, 1)
        linha = QHBoxLayout()
        self.botao_numerar = QPushButton("Numerar", toolTip="Guarda no projeto as marcas desta lista e os nomes dos detalhes típicos (DET., BASE); daqui em diante, "
                                         "mudar uma peça não renumera as outras")
        self.botao_do_zero = QPushButton("Renumerar do zero…", toolTip="Esquece as marcas guardadas e recomeça cada função no número 1")
        self.botao_marca = QPushButton("Trocar marca…", toolTip="Escreve à mão a marca da linha escolhida")
        self.botao_comparar = QPushButton("Comparar", toolTip="Escolha duas linhas (Ctrl+clique) para ver o que uma peça tem de diferente da outra")
        self.botao_principal = QPushButton("Peça principal…", toolTip="Escolhe a peça que dá a função, a marca e a posição do desenho do conjunto soldado")
        for botao, funcao in ((self.botao_numerar, self.numerar), (self.botao_do_zero, self.renumerar), (self.botao_marca, self.pedir_marca), (self.botao_comparar, self.comparar),
                              (self.botao_principal, self.abrir_principal)):
            botao.clicked.connect(lambda _=False, f=funcao: f())
            linha.addWidget(botao)
        linha.addStretch(1)
        coluna.addLayout(linha)
        pintar(self, lambda: f"QPushButton:disabled {{ color:{CORES.texto_desabilitado}; }}")

    # -- a lista
    def preencher(self, f: fb.Fabricacao) -> None:
        self.f = f
        self.linhas = np_.linhas(self.janela.edificio, self.janela.projeto.criterios, f)
        numerada = f.numeracao.numerada
        mudadas = [x for x in self.linhas if x.situacao == nu.MUDOU]
        self.pendentes = sum(x.situacao in (nu.MUDOU, nu.SEM_MARCA) for x in self.linhas) if numerada else 0
        self.tabela.setSortingEnabled(False)
        self.tabela.setRowCount(len(self.linhas))
        cores = {nu.MUDOU: CORES.ambar, nu.SEM_MARCA: CORES.vermelho} if numerada else {}
        for r, x in enumerate(self.linhas):
            for c, texto in enumerate((x.marca, x.situacao, x.funcao, x.descricao, str(x.quantidade or ""), x.mudanca)):
                item = QTableWidgetItem(texto)
                item.setData(PAPEL, x)
                if c == 4:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if c == 5:
                    item.setToolTip(texto)
                if c == 1 and x.situacao in cores:
                    pintar_item(item, cores[x.situacao])
                self.tabela.setItem(r, c, item)
        do_modelo = bool(f.numeracao.linhas)
        do_arquivo = bool(self.linhas) and not do_modelo
        novas = self.pendentes - len(mudadas)
        if do_arquivo and not numerada:
            texto = "As marcas vêm do arquivo IFC. Numere para fixar também os nomes dos detalhes típicos."
        elif not self.linhas:
            texto = "Não há peças de aço do modelo para numerar."
        elif not numerada:
            texto = "As marcas ainda são provisórias: mudar uma peça pode renumerar as outras. Numere antes de emitir as pranchas."
        elif self.pendentes:
            partes = [f"{len(mudadas)} mudaram depois de numeradas" if len(mudadas) > 1 else "1 mudou depois de numerada"] if mudadas else []
            partes += [f"{novas} estão sem marca guardada" if novas > 1 else "1 está sem marca guardada"] if novas else []
            texto = "Marcas a rever: " + " e ".join(partes) + ". Confira e numere de novo; as outras não mudam."
        else:
            texto = "Todas as marcas estão guardadas e em dia com o modelo."
        self.lembrete.setText(texto)
        cor = "texto_secundario" if not self.linhas or (numerada and not self.pendentes) else "ambar"
        pintar(self.lembrete, lambda: f"color:{getattr(CORES, cor)};font-weight:600;")
        self.botao_numerar.setEnabled(bool(self.linhas))
        self.botao_do_zero.setEnabled(numerada)
        self._escolheu(avisar=False)

    def escolher(self, ids) -> None:
        """Marca as linhas das peças escolhidas no modelo."""
        ids = set(ids)
        if not ids:
            return
        modo = self.tabela.selectionMode()
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.tabela.blockSignals(True)
        self.tabela.clearSelection()
        for r, x in enumerate(self.linhas):
            if x.classe == np_.mf.PECA and ids & set(x.ids):
                self.tabela.selectRow(r)
        self.tabela.blockSignals(False)
        self.tabela.setSelectionMode(modo)
        self._escolheu(avisar=False)

    def escolhidas(self) -> list[np_.LinhaDaMarca]:
        return [self.linhas[i.row()] for i in sorted(self.tabela.selectionModel().selectedRows(), key=lambda i: i.row())]

    def _do_conjunto(self) -> list[tuple[str, str, bool]]:
        x = self.escolhidas()
        if len(x) != 1:
            return []
        return next((pecas for i in x[0].ids if len(pecas := np_.pecas_do_conjunto(self.janela.edificio, i)) > 1), [])

    def _escolheu(self, avisar: bool = True) -> None:
        x = self.escolhidas()
        self.botao_comparar.setEnabled(len(x) == 2 and all(i.ficha for i in x))
        self.botao_marca.setEnabled(len(x) == 1 and self.f.numeracao.numerada and x[0].situacao not in (np_.DO_ARQUIVO, np_.FORA))
        self.botao_principal.setEnabled(bool(self._do_conjunto()))
        if avisar and (ids := tuple(dict.fromkeys(i for y in x for i in y.ids))):
            self.janela.pecasEscolhidas.emit(ids)

    # -- os comandos
    def _executar(self, fazer) -> bool:
        try:
            feito = self.janela.executor(fazer())
        except cm.ComandoRecusado as recusa:
            self.lembrete.setText(str(recusa)[:1].upper() + str(recusa)[1:] + ".")
            return False
        if feito:
            self.janela.recarregar()
        return bool(feito)

    def numerar(self) -> bool:
        return self._executar(lambda: np_.numerar(self.janela.edificio, self.janela.projeto.criterios))

    def renumerar(self) -> bool:
        resposta = QMessageBox.question(self, "Renumerar do zero", "As marcas guardadas serão esquecidas e as pranchas, listas e arquivos já emitidos podem ficar "
                                        "com marcas diferentes das do modelo. Renumerar mesmo assim?",
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        return resposta == QMessageBox.StandardButton.Yes and self._executar(
            lambda: np_.numerar(self.janela.edificio, self.janela.projeto.criterios, do_zero=True))

    def pedir_marca(self) -> bool:
        x = self.escolhidas()
        if len(x) != 1:
            return False
        nova, ok = QInputDialog.getText(self, "Trocar marca", f"Nova marca de {x[0].marca} ({x[0].descricao}):", text=x[0].marca)
        return ok and self.trocar_marca(x[0], nova)

    def trocar_marca(self, x: np_.LinhaDaMarca, nova: str) -> bool:
        return self._executar(lambda: np_.trocar_marca(self.janela.edificio, x.classe, x.marca, nova, self.janela.projeto.criterios))

    def comparar(self):
        x = self.escolhidas()
        if len(x) != 2 or not all(i.ficha for i in x):
            return None
        dialogo = JanelaComparar(*x, self)
        dialogo.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialogo.show()
        return dialogo

    def menu_principal(self) -> QMenu:
        menu = QMenu(self)
        for ident, texto, principal in self._do_conjunto():
            acao = menu.addAction(texto)
            acao.setCheckable(True)
            acao.setChecked(principal)
            acao.triggered.connect(lambda _=False, i=ident: self.trocar_principal(i))
        return menu

    def abrir_principal(self) -> None:
        self.menu_principal().popup(self.botao_principal.mapToGlobal(self.botao_principal.rect().bottomLeft()))

    def trocar_principal(self, ident: str) -> bool:
        return self._executar(lambda: np_.trocar_principal(self.janela.edificio, ident, self.janela.projeto.criterios))


def pintar_item(item: QTableWidgetItem, cor: str) -> None:
    from PySide6.QtGui import QColor
    item.setForeground(QColor(cor))
    fonte = item.font()
    fonte.setBold(True)
    item.setFont(fonte)


class JanelaComparar(QDialog):
    def __init__(self, a: np_.LinhaDaMarca, b: np_.LinhaDaMarca, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCompararPecas")
        self.setWindowTitle(f"Comparar {a.marca} e {b.marca}")
        self.diferencas = cp.comparar(a.ficha, b.ficha)
        coluna = QVBoxLayout(self)
        resumo = QLabel(f"{len(self.diferencas)} diferença{'s' if len(self.diferencas) > 1 else ''} entre {a.marca} ({a.descricao}) e {b.marca} ({b.descricao})"
                        if self.diferencas else f"{a.marca} e {b.marca}: {cp.resumo([])}.", wordWrap=True)
        resumo.setStyleSheet("font-weight:600;")
        coluna.addWidget(resumo)
        self.tabela = _tabela(("Diferença", a.marca, b.marca))
        self.tabela.setRowCount(len(self.diferencas))
        for r, d in enumerate(self.diferencas):
            for c, texto in enumerate((d.o_que, d.a, d.b)):
                item = QTableWidgetItem(texto)
                item.setToolTip(texto)
                self.tabela.setItem(r, c, item)
        coluna.addWidget(self.tabela, 1)
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.close)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self.resize(820, min(560, 170 + 32 * max(2, len(self.diferencas))))
