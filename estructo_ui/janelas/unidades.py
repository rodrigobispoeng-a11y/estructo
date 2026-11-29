"""Unidades do projeto (D.2G, pedido do Eng. Rodrigo em 07/11/2026).

Como as Unidades de projeto do TQS: categorias à esquerda, grandezas da categoria à direita com
a unidade e o número de casas decimais. Base TQS (força em tf) ou SI (kN) preenche tudo de uma vez;
depois cada grandeza pode ser trocada. O domínio continua nas unidades internas (ADR-0001): só a
apresentação muda.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

import estructo.unidades as u
from estructo.modelo import Projeto
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

ROTULO_PERFIL = {"TQS": "Técnico (força em tf)", "SI": "SI (força em kN)"}


class SubstituirUnidades(QUndoCommand):
    def __init__(self, projeto: Projeto, perfil: str, unidades: dict[str, str], casas: dict[str, int]) -> None:
        super().__init__("Alterar unidades do projeto")
        self.projeto = projeto
        self.antes = (projeto.perfil_unidades, copy.deepcopy(projeto.unidades), copy.deepcopy(projeto.casas_decimais))
        self.depois = (perfil, dict(unidades), dict(casas))

    def _aplicar(self, estado) -> None:
        self.projeto.perfil_unidades, self.projeto.unidades, self.projeto.casas_decimais = (
            estado[0], dict(estado[1]), dict(estado[2]))
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaUnidades(QDialog):
    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaUnidades")
        self.setWindowTitle("Unidades do projeto")
        self.resize(900, 520)
        self.projeto = projeto
        tabela = u.tabela_de_unidades(projeto.perfil_unidades, projeto.unidades)
        self.escolhas: dict[str, str] = dict(tabela)
        self.casas: dict[str, int] = {g: projeto.casas_decimais.get(g, c) for g, c in u.CASAS_PADRAO.items()}
        self._inicial = (projeto.perfil_unidades, dict(self.escolhas), dict(self.casas))
        coluna = QVBoxLayout(self)

        topo = QHBoxLayout()
        topo.addWidget(QLabel("Base"))
        self.perfil = QComboBox()
        self.perfil.setObjectName("perfilUnidades")
        for chave, rotulo in ROTULO_PERFIL.items():
            self.perfil.addItem(rotulo, chave)
        self.perfil.setCurrentIndex(max(self.perfil.findData(projeto.perfil_unidades), 0))
        topo.addWidget(self.perfil)
        self.botao_base = QPushButton("Aplicar a base a todas")
        topo.addWidget(self.botao_base)
        topo.addSpacing(16)
        topo.addWidget(QLabel("Exemplo"))
        self.exemplo = QLineEdit("1,234567")
        self.exemplo.setObjectName("exemploUnidades")
        self.exemplo.setMaximumWidth(110)
        topo.addWidget(self.exemplo)
        self.resultado_exemplo = QLabel()
        self.resultado_exemplo.setObjectName("resultadoExemplo")
        topo.addWidget(self.resultado_exemplo)
        topo.addStretch(1)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Buscar grandeza…")
        self.busca.setMaximumWidth(220)
        topo.addWidget(self.busca)
        coluna.addLayout(topo)

        meio = QHBoxLayout()
        self.categorias = QListWidget()
        self.categorias.setObjectName("categoriasUnidades")
        self.categorias.setMaximumWidth(200)
        self.categorias.addItem("Todas")
        for nome, _ in u.CATEGORIAS_UNIDADES:
            self.categorias.addItem(nome)
        meio.addWidget(self.categorias)
        self.tabela = QTableWidget(0, 4)
        self.tabela.setObjectName("grandezasUnidades")
        self.tabela.setHorizontalHeaderLabels(["Grandeza", "Categoria", "Unidade", "Casas decimais"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setStretchLastSection(False)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        meio.addWidget(self.tabela, 1)
        coluna.addLayout(meio, 1)

        nota = QLabel("Os valores ficam guardados nas unidades internas (kN, m, MPa); aqui muda só como "
                      "aparecem nas janelas, tabelas e na barra de estado deste projeto.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)

        self.combos: dict[str, QComboBox] = {}
        self.spins: dict[str, QSpinBox] = {}
        self.categorias.currentRowChanged.connect(lambda *_: self._mostrar())
        self.busca.textChanged.connect(lambda *_: self._mostrar())
        self.botao_base.clicked.connect(self.aplicar_base)
        self.perfil.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.exemplo.textChanged.connect(lambda *_: self._atualizar_exemplo())
        self.tabela.currentCellChanged.connect(lambda *_: self._atualizar_exemplo())
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self.categorias.setCurrentRow(0)
        self._atualizar()

    # --- dados -------------------------------------------------------------------------
    def linhas(self) -> list[tuple[str, str, str]]:
        """(categoria, grandeza, descrição) da categoria escolhida, filtradas pela busca."""
        linha = self.categorias.currentRow()
        escolhida = None if linha <= 0 else u.CATEGORIAS_UNIDADES[linha - 1][0]
        filtro = self.busca.text().strip().casefold()
        saida = []
        for categoria, itens in u.CATEGORIAS_UNIDADES:
            if escolhida and categoria != escolhida:
                continue
            for g, descricao, _ in itens:
                if filtro and filtro not in descricao.casefold() and filtro not in categoria.casefold():
                    continue
                saida.append((categoria, g, descricao))
        return saida

    def resultado(self) -> tuple[str, dict[str, str], dict[str, int]]:
        """Perfil, unidades que diferem do perfil e casas que diferem do padrão."""
        perfil = self.perfil.currentData()
        base = u.PERFIS[perfil]
        unidades = {g: un for g, un in self.escolhas.items() if base.get(g) != un}
        casas = {g: c for g, c in self.casas.items() if c != u.CASAS_PADRAO[g]}
        return perfil, unidades, casas

    def aplicar_base(self) -> None:
        self.escolhas = dict(u.PERFIS[self.perfil.currentData()])
        self._mostrar()

    def definir_unidade(self, grandeza: str, unidade: str) -> None:
        self.escolhas[grandeza] = unidade
        if grandeza in self.combos:
            self.combos[grandeza].setCurrentText(unidade)
        self._atualizar()

    def definir_casas(self, grandeza: str, casas: int) -> None:
        self.casas[grandeza] = casas
        if grandeza in self.spins:
            self.spins[grandeza].setValue(casas)
        self._atualizar()

    # --- tela --------------------------------------------------------------------------
    def _mostrar(self) -> None:
        linhas = self.linhas()
        self.tabela.setRowCount(len(linhas))
        self.combos, self.spins = {}, {}
        for r, (categoria, g, descricao) in enumerate(linhas):
            self.tabela.setItem(r, 0, QTableWidgetItem(descricao))
            self.tabela.setItem(r, 1, QTableWidgetItem(categoria))
            combo = QComboBox()
            unidades = [x for x in u.GRANDEZAS[g].fatores if x] or [""]
            combo.addItems(unidades)
            combo.setCurrentText(self.escolhas.get(g, unidades[0]))
            combo.setEnabled(len(unidades) > 1)
            combo.currentTextChanged.connect(lambda texto, g=g: self.definir_unidade(g, texto))
            self.combos[g] = combo
            self.tabela.setCellWidget(r, 2, combo)
            spin = QSpinBox()
            spin.setRange(0, u.MAX_CASAS)
            spin.setValue(self.casas[g])
            spin.setAlignment(Qt.AlignmentFlag.AlignRight)
            spin.valueChanged.connect(lambda valor, g=g: self.definir_casas(g, valor))
            self.spins[g] = spin
            self.tabela.setCellWidget(r, 3, spin)
        self.tabela.resizeColumnsToContents()
        self.tabela.setColumnWidth(0, max(self.tabela.columnWidth(0), 260))
        if linhas:
            self.tabela.setCurrentCell(0, 0)
        self._atualizar()

    def _atualizar(self) -> None:
        estado = (self.perfil.currentData(), dict(self.escolhas), dict(self.casas))
        alterado = estado != self._inicial
        self.barra.botao_aplicar.setEnabled(alterado)
        self.barra.motivo.setText("" if alterado else "Nada alterado")
        self._atualizar_exemplo()

    def texto_exemplo(self, grandeza: str) -> str:
        try:
            valor = u.ler_numero(self.exemplo.text())
        except ValueError:
            return "número inválido"
        unidade = self.escolhas.get(grandeza, "")
        return f"{u.formatar_numero(valor, self.casas[grandeza])} {unidade}".strip()

    def _atualizar_exemplo(self) -> None:
        r = self.tabela.currentRow()
        linhas = self.linhas()
        if 0 <= r < len(linhas):
            self.resultado_exemplo.setText(f"→ {self.texto_exemplo(linhas[r][1])}")
        else:
            self.resultado_exemplo.setText("")
