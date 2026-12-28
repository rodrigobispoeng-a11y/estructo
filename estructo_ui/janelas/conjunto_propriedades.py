"""IU.TM1: salvar as propriedades do painel com um nome, escolhendo quais entram no conjunto."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)


class JanelaSalvarConjunto(QDialog):
    def __init__(self, inspector, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaSalvarConjunto")
        self.setWindowTitle("Salvar conjunto de propriedades")
        self.resize(460, 560)
        tipo = inspector.tipo_dos_conjuntos()
        self._valores: dict[str, Any] = inspector.valores_do_painel()
        self._existentes = {c.nome.casefold() for c in inspector.conjuntos if c.tipo == tipo}
        coluna = QVBoxLayout(self)
        texto = QLabel(f"Tipo: <b>{tipo}</b>. O conjunto fica disponível em todos os projetos. O nome e a posição da peça "
                       "não entram, nem os campos com valores diferentes na seleção.")
        texto.setWordWrap(True)
        coluna.addWidget(texto)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Nome"))
        self.campo_nome = QComboBox()
        self.campo_nome.setEditable(True)
        self.campo_nome.addItems([c.nome for c in inspector.conjuntos if c.tipo == tipo])
        self.campo_nome.setCurrentIndex(-1)
        self.campo_nome.setEditText(inspector.lista_conjuntos.currentText())
        self.campo_nome.editTextChanged.connect(lambda *_: self._atualizar())
        linha.addWidget(self.campo_nome, 1)
        coluna.addLayout(linha)
        self.lista = QTreeWidget()
        self.lista.setObjectName("propriedadesDoConjunto")
        self.lista.setHeaderLabels(["Propriedade", "Valor"])
        self.lista.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.itens: dict[str, QTreeWidgetItem] = {}
        for grupo in inspector.descricao.grupos():
            props = [p for p in inspector.descricao.do_grupo(grupo) if p.chave in self._valores]
            if not props:
                continue
            no = QTreeWidgetItem(self.lista, [grupo])
            no.setFlags(no.flags() | Qt.ItemFlag.ItemIsAutoTristate | Qt.ItemFlag.ItemIsUserCheckable)
            for p in props:
                item = QTreeWidgetItem(no, [p.rotulo, inspector.texto_do_campo(p.chave)])
                item.setCheckState(0, Qt.CheckState.Checked)
                self.itens[p.chave] = item
            no.setExpanded(True)
        self.lista.itemChanged.connect(lambda *_: self._atualizar())
        coluna.addWidget(self.lista, 1)
        alteradas = set(inspector.alteracoes()) & set(self.itens)
        atalhos = QHBoxLayout()
        for rotulo, chaves in (("Todas", set(self.itens)), ("Nenhuma", set()), ("Só as alteradas", alteradas)):
            b = QPushButton(rotulo)
            b.setAutoDefault(False)
            b.setEnabled(rotulo != "Só as alteradas" or bool(alteradas))
            b.clicked.connect(lambda *_a, c=chaves: self.marcar(c))
            atalhos.addWidget(b)
        atalhos.addStretch(1)
        coluna.addLayout(atalhos)
        rodape = QHBoxLayout()
        self.motivo = QLabel()
        rodape.addWidget(self.motivo, 1)
        cancelar, self.botao_salvar = QPushButton("Cancelar"), QPushButton("Salvar")
        cancelar.setAutoDefault(False)
        cancelar.clicked.connect(self.reject)
        self.botao_salvar.setProperty("papel", "principal")
        self.botao_salvar.setDefault(True)
        self.botao_salvar.clicked.connect(self.accept)
        rodape.addWidget(cancelar)
        rodape.addWidget(self.botao_salvar)
        coluna.addLayout(rodape)
        self._atualizar()
        self.campo_nome.setFocus()

    def marcar(self, chaves) -> None:
        for chave, item in self.itens.items():
            item.setCheckState(0, Qt.CheckState.Checked if chave in chaves else Qt.CheckState.Unchecked)

    def nome(self) -> str:
        return self.campo_nome.currentText().strip()

    def valores(self) -> dict[str, Any]:
        return {c: self._valores[c] for c, item in self.itens.items() if item.checkState(0) == Qt.CheckState.Checked}

    def _atualizar(self) -> None:
        nome, n = self.nome(), len(self.valores())
        self.botao_salvar.setEnabled(bool(nome) and n > 0)
        existe = nome.casefold() in self._existentes
        self.botao_salvar.setText("Substituir" if existe else "Salvar")
        self.motivo.setText("Dê um nome ao conjunto" if not nome else "Marque ao menos uma propriedade" if not n else
                            f"{n} propriedade(s)")
