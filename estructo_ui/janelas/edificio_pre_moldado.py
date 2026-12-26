"""Aba «Pré-moldados» dos Dados do edifício (PRE.3): concreto por peça e por fase, fabricação e cobrimentos.

Só existe no edifício de concreto pré-moldado. Em branco, o fck de saque e o de levantamento seguem os critérios, e o
cobrimento segue o mínimo da NBR 9062; o valor que vale aparece em cinza no campo.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QGroupBox, QLabel, QLineEdit, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.modelo import CLASSES_FCK
from estructo.modelo import pre_moldado as pm
from estructo.normas.pre_moldados_9062 import ELEMENTOS, FABRICACOES
from estructo.unidades import de_interna, formatar_numero
from estructo_ui.entrada import CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

TITULO = "Pré-moldados"


def _tabela(nome: str, cabecalhos: list[str], larguras: list[int]) -> QTableWidget:
    tabela = QTableWidget(len(ELEMENTOS), len(cabecalhos))
    tabela.setObjectName(nome)
    tabela.setHorizontalHeaderLabels(cabecalhos)
    tabela.verticalHeader().setVisible(False)
    tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tabela.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
    for k, largura in enumerate(larguras):
        tabela.setColumnWidth(k, largura)
    for r, elemento in enumerate(ELEMENTOS):
        tabela.setItem(r, 0, QTableWidgetItem(pm.PLURAL[elemento].capitalize()))
    return tabela


def _ajustar(tabela: QTableWidget) -> None:
    tabela.resizeRowsToContents()
    tabela.setFixedHeight(tabela.horizontalHeader().sizeHint().height() + 4
                          + sum(tabela.rowHeight(r) for r in range(tabela.rowCount())))
    tabela.setFixedWidth(sum(tabela.columnWidth(k) for k in range(tabela.columnCount())) + 4)


class AbaPreMoldados(QWidget):
    alterada = Signal()

    def __init__(self, dados: pm.PreMoldado, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("abaPreMoldados")
        self._carregando = False
        caixa = QVBoxLayout(self)
        grupo = QGroupBox("Concreto das peças")
        caixa.addWidget(grupo)
        coluna = QVBoxLayout(grupo)
        self.fck: dict[str, QComboBox] = {}
        self.fases: dict[tuple[str, str], CampoNumerico] = {}
        self.fabricacao: dict[str, QComboBox] = {}
        self.minimos: dict[str, QLabel] = {}
        self.cobrimentos: dict[str, CampoNumerico] = {}
        unidade = CampoNumerico("resistencia", None, casas=1, obrigatorio=False).unidade
        self.tabela_fck = _tabela("tabelaFckPreMoldados",
                                  ["Peça", "fck final", f"Saque e\ntransporte ({unidade})", f"Levantamento\n({unidade})",
                                   "Fabricação"], [90, 100, 130, 120, 140])
        coluna.addWidget(self.tabela_fck)
        for r, elemento in enumerate(ELEMENTOS):
            combo = self.fck[elemento] = QComboBox()
            combo.setObjectName(f"fckPreMoldado_{elemento}")
            for f in CLASSES_FCK:
                combo.addItem(f"C{f:g}", float(f))
            combo.currentIndexChanged.connect(self._mudou)
            self.tabela_fck.setCellWidget(r, 1, combo)
            for k, fase in enumerate(pm.FASES):
                campo = CampoNumerico("resistencia", None, minimo=0.0, minimo_inclusivo=False, casas=1, obrigatorio=False)
                campo.setObjectName(f"fckPreMoldado_{elemento}_{fase}")
                campo.rotulo_unidade.hide()                      # a unidade está no título da coluna
                campo.editor.textEdited.connect(self._mudou)
                self.fases[elemento, fase] = campo
                self.tabela_fck.setCellWidget(r, 2 + k, campo)
            fabricacao = self.fabricacao[elemento] = QComboBox()
            fabricacao.setObjectName(f"fabricacao_{elemento}")
            fabricacao.addItems(FABRICACOES)
            fabricacao.currentIndexChanged.connect(self._mudou)
            self.tabela_fck.setCellWidget(r, 4, fabricacao)
        _ajustar(self.tabela_fck)
        self.ac = QCheckBox("Relação água/cimento de até 0,45 (pré-fabricado)")
        self.ac.setObjectName("acAte045")
        self.ac.setToolTip("Com fck de 40 MPa ou mais, reduz mais 5 mm o cobrimento da peça pré-fabricada "
                           "(NBR 9062:2017, 9.2.1.1).")
        self.ac.toggled.connect(self._mudou)
        coluna.addWidget(self.ac)
        coluna.addWidget(self._nota("Saque e levantamento em branco: fração do fck final, nos critérios de Pré-moldados. "
                                    "Capa, ligações e fundações moldadas no local usam os concretos da aba Materiais."))

        grupo = QGroupBox("Cobrimentos das peças")
        caixa.addWidget(grupo)
        coluna = QVBoxLayout(grupo)
        self.tabela_cobrimentos = _tabela("tabelaCobrimentosPreMoldados", ["Peça", "Mínimo (mm)", "Adotado (mm)"],
                                          [90, 110, 130])
        coluna.addWidget(self.tabela_cobrimentos)
        for r, elemento in enumerate(ELEMENTOS):
            minimo = self.minimos[elemento] = QLabel("—")
            minimo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tabela_cobrimentos.setCellWidget(r, 1, minimo)
            campo = CampoNumerico("comprimento_armadura", None, minimo=0.0, minimo_inclusivo=False, casas=0,
                                  obrigatorio=False)
            campo.setObjectName(f"cobrimentoPreMoldado_{elemento}")
            campo.rotulo_unidade.hide()
            campo.editor.textEdited.connect(self._mudou)
            self.cobrimentos[elemento] = campo
            self.tabela_cobrimentos.setCellWidget(r, 2, campo)
        _ajustar(self.tabela_cobrimentos)
        form = QFormLayout()
        coluna.addLayout(form)
        self.justificativa = QLineEdit()
        self.justificativa.setObjectName("justificativaPreMoldado")
        self.justificativa.setPlaceholderText("obrigatória se algum adotado for preenchido")
        self.justificativa.textEdited.connect(self._mudou)
        form.addRow("Justificativa", self.justificativa)
        coluna.addWidget(self._nota("Mínimo pela classe de agressividade da aba Cobrimentos (NBR 9062:2017, 9.2.1.1), "
                                    "para peças de concreto armado."))
        caixa.addStretch(1)
        self.carregar(dados)

    @staticmethod
    def _nota(texto: str) -> QLabel:
        nota = QLabel(texto)
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        return nota

    def _mudou(self, *_) -> None:
        if not self._carregando:
            self.alterada.emit()

    def campos(self) -> list[CampoNumerico]:
        return [*self.fases.values(), *self.cobrimentos.values()]

    def valido(self) -> bool:
        return all(c.valido() for c in self.campos())

    def carregar(self, dados: pm.PreMoldado) -> None:
        self._carregando = True
        for elemento in ELEMENTOS:
            peca, combo = getattr(dados, elemento), self.fck[elemento]
            if combo.findData(float(peca.fck)) < 0:
                combo.addItem(f"{peca.fck:g} MPa", float(peca.fck))
            combo.setCurrentIndex(combo.findData(float(peca.fck)))
            for fase in pm.FASES:
                self.fases[elemento, fase].definir_valor(getattr(peca, f"fck_{fase}"))
            self.fabricacao[elemento].setCurrentText(peca.fabricacao)
            self.cobrimentos[elemento].definir_valor(dados.cobrimentos.get(elemento))
        self.ac.setChecked(dados.ac_ate_045)
        self._regioes, self._etapas = copy.deepcopy(dados.regioes), copy.deepcopy(dados.etapas)     # PRE.9: editadas na janela delas
        self.justificativa.setText(dados.justificativa_cobrimento)
        self._carregando = False

    def dados(self) -> pm.PreMoldado:
        """Campo com erro fica com o último valor válido (a janela já bloqueia o OK)."""
        def valor(campo: CampoNumerico) -> float | None:
            v = campo.valor()
            return v if campo.editor.text().strip() and isinstance(v, (int, float)) else None

        pecas = {e: pm.ConcretoPeca(float(self.fck[e].currentData()), valor(self.fases[e, pm.SAQUE]),
                                    valor(self.fases[e, pm.LEVANTAMENTO]), self.fabricacao[e].currentText())
                 for e in ELEMENTOS}
        cobrimentos = {e: v for e, c in self.cobrimentos.items() if (v := valor(c)) is not None}
        return pm.PreMoldado(**pecas, ac_ate_045=self.ac.isChecked(), cobrimentos=cobrimentos,
                             justificativa_cobrimento=self.justificativa.text().strip(),
                             regioes=self._regioes, etapas=self._etapas)

    def mostrar_automaticos(self, edificio, criterios) -> None:
        """Em cinza, o valor que vale em cada campo em branco; o mínimo de cobrimento com a origem na dica."""
        for (elemento, fase), campo in self.fases.items():
            auto = pm.fck_automatico(edificio, elemento, fase, criterios)
            campo.editor.setPlaceholderText(formatar_numero(de_interna(auto, "resistencia", campo.unidade), 1))
        for elemento, rotulo in self.minimos.items():
            try:
                minimo = pm.cobrimento_minimo_da_peca(edificio, elemento)
            except ValueError:
                rotulo.setText("—")
                continue
            rotulo.setText(f"{minimo.valor:g}")
            rotulo.setToolTip(minimo.origem)
            self.cobrimentos[elemento].editor.setPlaceholderText(f"{minimo.valor:g}")
