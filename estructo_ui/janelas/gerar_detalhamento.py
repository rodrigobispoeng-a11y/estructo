"""«Gerar detalhamento» (pedido do Eng. Rodrigo, 25/11/2026): a escolha livre do que vira folha (fôrmas e armaduras
por tipo de elemento) e de quais pavimentos. A montagem é `estructo.desenho.gerar_folhas`."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QVBoxLayout, QWidget,
)

from estructo.desenho.gerar_folhas import CATEGORIAS
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES


class JanelaGerarDetalhamento(QDialog):
    def __init__(self, edificio, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaGerarDetalhamento")
        self.setWindowTitle(f"Gerar detalhamento — {edificio.nome}")
        self.resize(560, 420)
        coluna = QVBoxLayout(self)
        aviso = QLabel("Escolha o que vai para as folhas. Os detalhes que ainda não estão em folha entram na folha do "
                       "mesmo tipo e pavimento ainda não emitida, ou numa folha nova com o nome e o formato da "
                       "Nomenclatura das folhas; o que não couber vai para as folhas de continuação. O desenho tirado "
                       "da folha de propósito (fora do projeto) não entra.")
        aviso.setWordWrap(True)
        aviso.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(aviso)
        linha = QHBoxLayout()
        caixa = QGroupBox("O que gerar")
        lista = QVBoxLayout(caixa)
        self.caixas: dict[str, QCheckBox] = {}
        for chave, rotulo in CATEGORIAS:
            c = QCheckBox(rotulo)
            c.setObjectName(f"gerar_{chave}")
            c.toggled.connect(lambda *_: self._atualizar())
            lista.addWidget(c)
            self.caixas[chave] = c
        lista.addStretch(1)
        linha.addWidget(caixa)
        caixa_pav = QGroupBox("Pavimentos")
        lp = QVBoxLayout(caixa_pav)
        self.lista_pavimentos = QListWidget()
        for p in sorted(edificio.pavimentos, key=lambda p: -p.cota):
            item = QListWidgetItem(p.nome)
            item.setData(Qt.ItemDataRole.UserRole, p.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.lista_pavimentos.addItem(item)
        self.lista_pavimentos.itemChanged.connect(lambda *_: self._atualizar())
        lp.addWidget(self.lista_pavimentos)
        nota = QLabel("Pilares, fundações e contenções são do edifício e saem sempre.")
        nota.setWordWrap(True)
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        lp.addWidget(nota)
        linha.addWidget(caixa_pav, 1)
        coluna.addLayout(linha, 1)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Gerar")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar()

    def marcar(self, categorias, pavimentos=None) -> None:
        """Escolhe as categorias (e os pavimentos, ids; None = todos). Testes e MCP."""
        for chave, c in self.caixas.items():
            c.setChecked(chave in categorias)
        for k in range(self.lista_pavimentos.count()):
            item = self.lista_pavimentos.item(k)
            ligado = pavimentos is None or item.data(Qt.ItemDataRole.UserRole) in pavimentos
            item.setCheckState(Qt.CheckState.Checked if ligado else Qt.CheckState.Unchecked)

    def categorias(self) -> set[str]:
        return {k for k, c in self.caixas.items() if c.isChecked()}

    def pavimentos(self) -> list[str]:
        return [self.lista_pavimentos.item(k).data(Qt.ItemDataRole.UserRole)
                for k in range(self.lista_pavimentos.count())
                if self.lista_pavimentos.item(k).checkState() == Qt.CheckState.Checked]

    def _atualizar(self) -> None:
        ok = bool(self.categorias())
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText("" if ok else "Escolha ao menos um item.")
