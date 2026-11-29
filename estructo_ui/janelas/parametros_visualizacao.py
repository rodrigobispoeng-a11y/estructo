"""Parâmetros de visualização (D.2M, MOD-06): modelos de vista do projeto, como os do Revit.

À esquerda, a lista de modelos (modelagem, fôrmas, verificação e os que o usuário criar);
à direita, o que o modelo mostra: fundo, nível de detalhe, elementos visíveis e textos. Cada
janela do modelador escolhe o seu modelo na barra da própria janela.
"""
from __future__ import annotations

import copy

from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QPushButton, QVBoxLayout, QWidget,
)

from estructo.modelo import Projeto
from estructo.vistas import DETALHES, ELEMENTOS_VISIVEIS, FUNDOS, ModeloVista, validar_modelos
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

TEXTOS = (("nomes", "Títulos dos elementos"), ("secoes", "Seções junto do título"), ("cotas", "Cotas"),
          ("notas", "Notas do padrão de títulos"),
          ("hachuras", "Hachura em vigas com desnível e pilares com variação de seção"))


class SubstituirModelosVista(QUndoCommand):
    def __init__(self, projeto: Projeto, modelos: list[ModeloVista]) -> None:
        super().__init__("Alterar parâmetros de visualização")
        self.projeto = projeto
        self.antes, self.depois = copy.deepcopy(projeto.modelos_vista), copy.deepcopy(modelos)

    def _aplicar(self, modelos) -> None:
        self.projeto.modelos_vista = copy.deepcopy(modelos)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaParametrosVisualizacao(QDialog):
    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaParametrosVisualizacao")
        self.setWindowTitle("Modelos de vista")
        self.resize(720, 440)
        self._inicial = copy.deepcopy(projeto.modelos_vista)
        self.modelos = copy.deepcopy(projeto.modelos_vista)
        self._carregando = False
        coluna = QVBoxLayout(self)
        meio = QHBoxLayout()
        esquerda = QVBoxLayout()
        esquerda.addWidget(QLabel("Modelos de vista"))
        self.lista = QListWidget()
        self.lista.setObjectName("listaModelosVista")
        esquerda.addWidget(self.lista, 1)
        botoes = QHBoxLayout()
        self.botao_duplicar = QPushButton("Duplicar")
        self.botao_excluir = QPushButton("Excluir")
        botoes.addWidget(self.botao_duplicar)
        botoes.addWidget(self.botao_excluir)
        esquerda.addLayout(botoes)
        meio.addLayout(esquerda, 1)

        direita = QVBoxLayout()
        formulario = QFormLayout()
        self.nome = QLineEdit()
        self.nome.setObjectName("nomeModeloVista")
        self.fundo = QComboBox()
        self.fundo.addItems(FUNDOS)
        self.detalhe = QComboBox()
        self.detalhe.addItems(DETALHES)
        formulario.addRow("Nome", self.nome)
        formulario.addRow("Fundo", self.fundo)
        formulario.addRow("Nível de detalhe", self.detalhe)
        direita.addLayout(formulario)
        caixa_elementos = QGroupBox("Elementos visíveis")
        grade = QGridLayout(caixa_elementos)
        self.elementos: dict[str, QCheckBox] = {}
        for i, nome in enumerate(ELEMENTOS_VISIVEIS):
            self.elementos[nome] = QCheckBox(nome)
            grade.addWidget(self.elementos[nome], i // 2, i % 2)
        direita.addWidget(caixa_elementos)
        caixa_textos = QGroupBox("Textos e hachuras")
        textos = QVBoxLayout(caixa_textos)
        self.textos: dict[str, QCheckBox] = {}
        for chave, rotulo in TEXTOS:
            self.textos[chave] = QCheckBox(rotulo)
            textos.addWidget(self.textos[chave])
        direita.addWidget(caixa_textos)
        direita.addStretch(1)
        meio.addLayout(direita, 2)
        coluna.addLayout(meio, 1)
        self.erros = QLabel()
        self.erros.setObjectName("errosModelosVista")
        self.erros.setWordWrap(True)
        pintar(self.erros, lambda: f"color:{CORES.vermelho};")
        coluna.addWidget(self.erros)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)

        for m in self.modelos:
            self.lista.addItem(m.nome)
        self.lista.currentRowChanged.connect(self._carregar)
        self.nome.textEdited.connect(lambda *_: self._guardar())
        for w in (self.fundo, self.detalhe):
            w.currentIndexChanged.connect(lambda *_: self._guardar())
        for w in list(self.elementos.values()) + list(self.textos.values()):
            w.toggled.connect(lambda *_: self._guardar())
        self.botao_duplicar.clicked.connect(self.duplicar)
        self.botao_excluir.clicked.connect(self.excluir)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self.lista.setCurrentRow(0)
        self._atualizar()

    def atual(self) -> ModeloVista | None:
        linha = self.lista.currentRow()
        return self.modelos[linha] if 0 <= linha < len(self.modelos) else None

    def _carregar(self, _linha: int = 0) -> None:
        m = self.atual()
        if m is None:
            return
        self._carregando = True
        self.nome.setText(m.nome)
        self.fundo.setCurrentText(m.fundo)
        self.detalhe.setCurrentText(m.detalhe)
        for nome, caixa in self.elementos.items():
            caixa.setChecked(nome in m.elementos)
        for chave, caixa in self.textos.items():
            caixa.setChecked(getattr(m, chave))
        self._carregando = False

    def _guardar(self) -> None:
        m = self.atual()
        if self._carregando or m is None:
            return
        m.nome = self.nome.text().strip()
        m.fundo, m.detalhe = self.fundo.currentText(), self.detalhe.currentText()
        m.elementos = [n for n in ELEMENTOS_VISIVEIS if self.elementos[n].isChecked()]
        for chave, caixa in self.textos.items():
            setattr(m, chave, caixa.isChecked())
        self.lista.currentItem().setText(m.nome or "(sem nome)")
        self._atualizar()

    def duplicar(self) -> None:
        m = self.atual()
        if m is None:
            return
        nomes = {x.nome for x in self.modelos}
        n = 2
        while f"{m.nome} ({n})" in nomes:
            n += 1
        copia = copy.deepcopy(m)
        copia.nome = f"{m.nome} ({n})"
        self.modelos.append(copia)
        self.lista.addItem(copia.nome)
        self.lista.setCurrentRow(len(self.modelos) - 1)
        self._atualizar()

    def excluir(self) -> None:
        linha = self.lista.currentRow()
        if len(self.modelos) <= 1 or linha < 0:
            return                       # o projeto precisa de pelo menos um modelo
        del self.modelos[linha]
        self.lista.takeItem(linha)
        self._atualizar()

    def _atualizar(self) -> None:
        erros = validar_modelos(self.modelos)
        self.erros.setText("\n".join(erros))
        self.botao_excluir.setEnabled(len(self.modelos) > 1)
        alterado = self.modelos != self._inicial
        self.barra.botao_aplicar.setEnabled(alterado and not erros)
        self.barra.motivo.setText(f"Corrija {len(erros)} campo(s)" if erros else ("" if alterado else "Nada alterado"))
