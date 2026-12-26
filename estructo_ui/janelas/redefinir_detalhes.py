"""Redefinir os detalhes já inseridos (P.2c): depois de salvar um detalhe no editor, a lista dos inseridos no projeto,
por pavimento, com o que muda; o usuário marca quais recebem o conteúdo novo (todos marcados de início, só os que
mudam). O comando é `estructo.modelo.comandos.redefinir_detalhes`, com desfazer."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem, QVBoxLayout

from estructo.modelo import comandos as cm


class JanelaRedefinirDetalhes(QDialog):
    """`inseridos`: lista de (nome do pavimento, desenho "Detalhe"). `escolhidos()` dá os IDs marcados."""

    def __init__(self, detalhe, inseridos, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Redefinir {detalhe.nome}")
        self.setObjectName("janelaRedefinirDetalhes")
        self.resize(520, 380)
        coluna = QVBoxLayout(self)
        mudam = [d for _p, d in inseridos if cm.diferenca_do_inserido(d, detalhe)]
        coluna.addWidget(QLabel(f"{detalhe.nome} está inserido {len(inseridos)} vez(es) no projeto; {len(mudam)} "
                                f"mudam com o conteúdo salvo. Marque os que devem receber o desenho novo (ponto de "
                                f"inserção e ângulo ficam como estão; Ctrl+Z volta)."))
        coluna.itemAt(0).widget().setWordWrap(True)
        self.lista = QListWidget()
        self.lista.setObjectName("listaInseridos")
        for nome_pav, d in inseridos:
            muda = cm.diferenca_do_inserido(d, detalhe)
            x, y = d.pontos[0]
            estado = "muda" if muda else "já igual"
            item = QListWidgetItem(f"{d.nome} em {nome_pav} — ({x:.2f}; {y:.2f}) m — {estado}")
            item.setData(Qt.ItemDataRole.UserRole, d.id)
            if muda:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked)
            else:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            self.lista.addItem(item)
        coluna.addWidget(self.lista, 1)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Redefinir os marcados")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Deixar como estão")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def escolhidos(self) -> list[str]:
        return [self.lista.item(k).data(Qt.ItemDataRole.UserRole) for k in range(self.lista.count())
                if self.lista.item(k).checkState() == Qt.CheckState.Checked]
