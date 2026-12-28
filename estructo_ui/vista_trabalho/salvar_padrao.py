"""Nome e código de um padrão de ligação ou de escada do usuário (MET.38c)."""
from __future__ import annotations

from copy import copy

from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout

from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.aplicacoes import padroes_de_ligacao as pl


class JanelaPadrao(QDialog):
    """`atual`: o padrão que se estava usando, que os valores novos podem substituir. O resultado fica em `padrao`."""

    def __init__(self, padrao: pl.Padrao, modelo: ct.Modelo, padroes, atual: pl.Padrao | None = None, pai=None) -> None:
        super().__init__(pai)
        self.padrao, self.atual, self.padroes = padrao, atual, padroes
        novo = not padrao.nome
        self.setWindowTitle("Salvar como padrão" if novo else "Mudar o padrão")
        self.setMinimumWidth(420)
        self.nome = QLineEdit(padrao.nome, placeholderText=f"Por exemplo: {modelo.nome}, padrão do escritório")
        self.codigo = QLineEdit(padrao.codigo, maxLength=12, toolTip="Único na biblioteca. É por ele que se acha o padrão na procura.")
        self.trocar = QCheckBox(f"Trocar os valores do padrão {atual.codigo} em vez de criar outro" if atual is not None else "")
        self.trocar.setVisible(atual is not None)
        self.trocar.toggled.connect(self._ao_trocar)
        self.aviso = QLabel(wordWrap=True)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.salvar = botoes.button(QDialogButtonBox.StandardButton.Save)
        self.salvar.setText("Salvar")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        campos = QFormLayout()
        campos.addRow("Nome", self.nome)
        campos.addRow("Código", self.codigo)
        campos.addRow("Categoria", QLabel(modelo.categoria))
        coluna = QVBoxLayout(self)
        if novo:
            coluna.addWidget(QLabel(f"Guarda os valores do painel. {'Os pontos se marcam' if modelo.por_pontos else 'As peças se escolhem' if modelo.da_estrutura else 'Os perfis se escolhem'} a cada uso, com os mesmos cliques.", wordWrap=True))
        coluna.addWidget(self.trocar)
        coluna.addLayout(campos)
        coluna.addWidget(self.aviso)
        coluna.addWidget(botoes)
        self._novos = padrao.nome, padrao.codigo
        for campo in (self.nome, self.codigo):
            campo.textChanged.connect(self._conferir)
        self._conferir()

    def _ao_trocar(self, trocar: bool) -> None:
        if trocar:
            self._novos = self.nome.text(), self.codigo.text()
        nome, codigo = (self.atual.nome, self.atual.codigo) if trocar else self._novos
        self.nome.setText(nome)
        self.codigo.setText(codigo)
        self._conferir()

    def _montado(self) -> pl.Padrao:
        p = copy(self.padrao)
        p.nome, p.codigo = self.nome.text().strip(), self.codigo.text().strip()
        if self.trocar.isChecked():
            p.id = self.atual.id
        return p

    def _conferir(self) -> None:
        try:
            pl.conferir(self.padroes.ler(), self._montado())
            motivo = ""
        except pl.PadraoInvalido as erro:
            motivo = str(erro)
        self.salvar.setEnabled(not motivo)
        self.aviso.setText(f"{motivo[:1].upper()}{motivo[1:]}." if motivo and self.nome.text().strip() else "")

    def accept(self) -> None:
        self.padrao = self._montado()
        super().accept()
