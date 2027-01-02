"""Ajuda dos comandos (F1), pedido do Eng. Rodrigo, 27/11/2026 («ícones de ajuda, explicações»; lote 3 da D-640).

Uma janela com todos os comandos do programa: busca pelo nome, pelo caminho ou pelas palavras-chave; à esquerda a
lista com o ícone, à direita o nome, o atalho, onde o comando mora (etapa › aba › grupo), o que ele faz e se já
funciona. O F1 abre a janela no comando sob o mouse (botão do ribbon) ou no último comando usado."""
from __future__ import annotations

from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
)

from estructo_ui.comandos import normalizar
from estructo_ui.dicas_comandos import dica
from estructo_ui.ferramentas_metalicas import motivo
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone


class JanelaAjudaComandos(QDialog):
    ver_manual = Signal(str)                     # MA.1: o comando a mostrar no manual

    def __init__(self, registro, pai=None, *, extras: dict[str, str] | None = None, inicial: str = "") -> None:
        super().__init__(pai)
        self.setObjectName("janelaAjudaComandos")
        self.setWindowTitle("Ajuda dos comandos")
        self.resize(820, 520)
        self.registro = registro
        self.extras = extras or {}
        self.comandos = sorted((c for c in registro.todos() if not c.id.startswith("etapa.")),
                               key=lambda c: (c.caminho or "~", c.rotulo))
        lay = QVBoxLayout(self)
        self.busca = QLineEdit()
        self.busca.setObjectName("buscaAjuda")
        self.busca.setPlaceholderText("Buscar comando: nome, etapa, aba ou palavra-chave")
        self.busca.setClearButtonEnabled(True)
        self.busca.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        lay.addWidget(self.busca)
        divisor = QSplitter(Qt.Orientation.Horizontal)
        self.lista = QListWidget()
        self.lista.setObjectName("listaAjuda")
        self.texto = QTextBrowser()
        self.texto.setObjectName("textoAjuda")
        self.texto.setOpenLinks(False)
        divisor.addWidget(self.lista)
        divisor.addWidget(self.texto)
        divisor.setSizes([300, 520])
        lay.addWidget(divisor, 1)
        rodape = QHBoxLayout()
        self.botao_manual = QPushButton("Ver no manual")
        self.botao_manual.setObjectName("ajudaVerManual")
        self.botao_manual.clicked.connect(self._ver_no_manual)
        rodape.addWidget(self.botao_manual)
        rodape.addStretch(1)
        self.botao_executar = QPushButton("Executar o comando")
        self.botao_executar.setProperty("papel", "principal")
        self.botao_executar.clicked.connect(self._executar)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        rodape.addWidget(self.botao_executar)
        rodape.addWidget(fechar)
        lay.addLayout(rodape)
        self.busca.textChanged.connect(self._filtrar)
        self.lista.currentItemChanged.connect(lambda atual, _antes: self._mostrar(atual))
        self.lista.itemDoubleClicked.connect(lambda _i: self._executar())
        self._filtrar("")
        if inicial:
            self.mostrar_comando(inicial)

    # ------------------------------------------------------------------ lista
    def _filtrar(self, texto: str) -> None:
        alvo = normalizar(texto.strip())
        atual = self.lista.currentItem().data(Qt.ItemDataRole.UserRole) if self.lista.currentItem() else ""
        self.lista.clear()
        for c in self.comandos:
            campos = normalizar(" ".join((c.rotulo, c.caminho, *c.palavras)))
            if alvo and alvo not in campos:
                continue
            item = QListWidgetItem(self._icone(c.icone), c.rotulo)
            item.setData(Qt.ItemDataRole.UserRole, c.id)
            item.setToolTip(c.caminho)
            if not self.registro.implementado(c.id):
                item.setForeground(Qt.GlobalColor.gray)
            self.lista.addItem(item)
        if self.lista.count():
            self.mostrar_comando(atual) if atual and self._linha(atual) >= 0 else self.lista.setCurrentRow(0)
        else:
            self.texto.setHtml(f"<p style='color:{CORES.texto_secundario}'>Nenhum comando com «{escape(texto)}».</p>")

    @staticmethod
    def _icone(nome: str):
        try:
            return icone(nome)
        except FileNotFoundError:
            return icone("info")

    def _linha(self, id_: str) -> int:
        for i in range(self.lista.count()):
            if self.lista.item(i).data(Qt.ItemDataRole.UserRole) == id_:
                return i
        return -1

    def mostrar_comando(self, id_: str) -> bool:
        linha = self._linha(id_)
        if linha < 0 and self.busca.text():
            self.busca.clear()
            linha = self._linha(id_)
        if linha < 0:
            return False
        self.lista.setCurrentRow(linha)
        return True

    # ------------------------------------------------------------------ detalhe
    def comando_atual(self) -> str:
        item = self.lista.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else ""

    def _mostrar(self, item) -> None:
        if item is None:
            return
        c = self.registro.obter(item.data(Qt.ItemDataRole.UserRole))
        pronto = self.registro.implementado(c.id)
        fora = c.id in self.registro.fora_do_tipo                # D-4610: o tipo de estrutura do edifício de trabalho
        atalho = self.registro.atalho(c.id)
        cinza = CORES.texto_secundario
        partes = [f"<h3 style='margin-bottom:2px'>{escape(c.rotulo)}</h3>"]
        if c.caminho:
            partes.append(f"<p style='color:{cinza}; margin-top:0'>{escape(c.caminho)}</p>")
        partes.append(f"<p>{escape(dica(c, self.extras))}</p>")
        linhas = [("Atalho", atalho or "—"),
                  ("Situação", "em construção" if not pronto else motivo(c.id) if fora else "pronto para uso")]
        if c.palavras:
            linhas.append(("Também encontrado por", ", ".join(c.palavras)))
        partes.append("<table cellspacing='0' cellpadding='3'>" + "".join(
            f"<tr><td style='color:{cinza}'>{escape(r)}</td><td>{escape(v)}</td></tr>" for r, v in linhas)
            + "</table>")
        self.texto.setHtml("".join(partes))
        self.botao_executar.setEnabled(pronto and not fora)

    def _ver_no_manual(self) -> None:
        if id_ := self.comando_atual():
            self.accept()
            self.ver_manual.emit(id_)

    def _ver_no_manual(self) -> None:
        if id_ := self.comando_atual():
            self.accept()
            self.ver_manual.emit(id_)

    def _executar(self) -> None:
        id_ = self.comando_atual()
        if id_ and self.registro.implementado(id_) and id_ not in self.registro.fora_do_tipo:
            self.accept()
            self.registro.executar(id_)
