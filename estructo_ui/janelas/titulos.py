"""Padrão de títulos dos elementos (pedido do Eng. Rodrigo, 07/11/2026).

Uma linha por tipo de elemento: prefixo, sufixo, nota e onde a nota aparece (planta de fôrmas,
detalhamento ou os dois), com o exemplo do título ao lado. Abre pelo botão ao lado do Nome no
painel Propriedades (já na linha do tipo do elemento) ou por Modelo › Elementos.
"""
from __future__ import annotations

import copy

from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import QComboBox, QDialog, QLabel, QLineEdit, QSpinBox, QTableWidget, QVBoxLayout, QWidget

from estructo.modelo import Projeto
from estructo.modelo.titulos import LOCAIS_NOTA, TIPOS_TITULO, PadraoTitulo, padrao_do_tipo
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Elemento", "Prefixo", "Primeiro nº", "Dígitos", "Sufixo", "Exemplo", "Nota", "Nota aparece em")


class SubstituirPadroesTitulo(QUndoCommand):
    def __init__(self, projeto: Projeto, padroes: list[PadraoTitulo]) -> None:
        super().__init__("Alterar padrão de títulos")
        self.projeto = projeto
        self.antes, self.depois = copy.deepcopy(projeto.padroes_titulo), copy.deepcopy(padroes)

    def _aplicar(self, padroes) -> None:
        self.projeto.padroes_titulo = copy.deepcopy(padroes)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaPadroesTitulo(QDialog):
    def __init__(self, projeto: Projeto, tipo: str | None = None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaPadroesTitulo")
        self.setWindowTitle("Padrão de títulos dos elementos")
        self.resize(1020, 300)
        coluna = QVBoxLayout(self)
        self.tabela = QTableWidget(len(TIPOS_TITULO), len(COLUNAS))
        self.tabela.setObjectName("tabelaPadroesTitulo")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        self.campos: dict[str, dict[str, QWidget]] = {}
        self._inicial = [copy.deepcopy(padrao_do_tipo(projeto.padroes_titulo, t)) for t in TIPOS_TITULO]
        for linha, padrao in enumerate(self._inicial):
            self.tabela.setCellWidget(linha, 0, QLabel(f"  {padrao.tipo}"))
            campos = {"prefixo": QLineEdit(padrao.prefixo), "inicio": QSpinBox(), "digitos": QSpinBox(),
                      "sufixo": QLineEdit(padrao.sufixo),
                      "exemplo": QLabel(), "nota": QLineEdit(padrao.nota), "nota_em": QComboBox()}
            campos["digitos"].setRange(1, 4)
            campos["digitos"].setValue(padrao.digitos)
            campos["digitos"].valueChanged.connect(lambda *_: self._atualizar())
            campos["inicio"].setRange(1, 99999)          # J.26: V101, V201, PC526…
            campos["inicio"].setValue(padrao.inicio)
            campos["inicio"].setToolTip("Primeiro número da numeração (1, 101, 201…); renumerar e o próximo título "
                                        "seguem a partir dele")
            campos["inicio"].valueChanged.connect(lambda *_: self._atualizar())
            campos["nota"].setPlaceholderText("ex.: fck 40 MPa")
            campos["nota_em"].addItems(LOCAIS_NOTA)
            campos["nota_em"].setCurrentText(padrao.nota_em)
            for col, chave in enumerate(("prefixo", "inicio", "digitos", "sufixo", "exemplo", "nota", "nota_em"),
                                     start=1):
                campos[chave].setObjectName(f"{chave}_{padrao.tipo}")
                self.tabela.setCellWidget(linha, col, campos[chave])
            for chave in ("prefixo", "sufixo", "nota"):
                campos[chave].textChanged.connect(lambda *_: self._atualizar())
            campos["nota_em"].currentIndexChanged.connect(lambda *_: self._atualizar())
            self.campos[padrao.tipo] = campos
        for col, largura in enumerate((90, 70, 80, 60, 70, 130, 230)):
            self.tabela.setColumnWidth(col, largura)
        if tipo in TIPOS_TITULO:
            self.tabela.selectRow(TIPOS_TITULO.index(tipo))
            self.campos[tipo]["prefixo"].setFocus()
        coluna.addWidget(self.tabela, 1)
        nota = QLabel("O título é prefixo + número (com o mínimo de dígitos, 2 → P01) + sufixo. A numeração começa no primeiro "
                      "número (101 → V101, V102…); o botão de próximo título usa o menor número livre a partir dele. "
                      "A nota acompanha o título na planta de fôrmas, no detalhamento ou nos dois.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.erros = QLabel()
        self.erros.setObjectName("errosPadroesTitulo")
        pintar(self.erros, lambda: f"color:{CORES.vermelho};")
        self.erros.setWordWrap(True)
        coluna.addWidget(self.erros)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar()

    def padroes(self) -> list[PadraoTitulo]:
        return [PadraoTitulo(t, c["prefixo"].text().strip(), c["sufixo"].text().strip(), c["nota"].text().strip(),
                             c["nota_em"].currentText(), c["digitos"].value(), c["inicio"].value())
                for t, c in self.campos.items()]

    def _atualizar(self) -> None:
        padroes = self.padroes()
        erros = [e for p in padroes for e in p.validar()]
        for p in padroes:
            self.campos[p.tipo]["exemplo"].setText(f"  {p.titulo(p.inicio)}, {p.titulo(p.inicio + 1)}…"
                                                   if p.prefixo else "  —")
        self.erros.setText("\n".join(erros))
        alterado = padroes != self._inicial
        self.barra.botao_aplicar.setEnabled(alterado and not erros)
        self.barra.motivo.setText(f"Corrija {len(erros)} campo(s)" if erros else ("" if alterado else "Nada alterado"))
