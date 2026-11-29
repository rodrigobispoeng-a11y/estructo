"""Fatia 1 da frente de cargas (22/11/2026): janela «Casos de carga» do edifício (D-460).

Os dois casos padrão (Permanente e Variável) aparecem travados no topo; abaixo, os casos do usuário com nome, natureza
e descrição. Caso em uso por alguma carga não se remove (a carga ficaria sem caso) nem muda de natureza. Fatia 4
(D-469): o caso do usuário é um caso próprio da análise e o variável escolhe o ψ0/ψ1/ψ2 (linha da NBR 6118:2023,
tabela 11.2, ou os critérios do projeto).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from estructo.cargas.psi import CATEGORIAS_PSI
from estructo.modelo.casos_carga import CODIGOS_PADRAO, CasoCarga, em_uso
from estructo.modelo.elementos import NATUREZAS_CARGA
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Nome", "Natureza", "Descrição", "Cargas", "ψ0 / ψ1 / ψ2")
NOTA = ("Cada caso do usuário é um caso próprio na análise e nas combinações. O caso variável usa o ψ da linha "
        "escolhida da NBR 6118:2023, tabela 11.2, ou o dos critérios do projeto.")
CRITERIOS = "Critérios do projeto"
CURTOS = {"RES": "residencial", "COM": "comercial, escritórios, público", "BIB": "bibliotecas, arquivos, garagens"}


def _chave(p) -> str:
    return ";".join(repr(float(v)) for v in p)


def _texto_psi(p) -> str:
    return " / ".join(f"{v:.1f}".replace(".", ",") for v in p)


class JanelaCasosCarga(QDialog):
    def __init__(self, edificio, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCasosCarga")
        self.setWindowTitle("Casos de carga")
        self.resize(900, 380)
        self.edificio = edificio
        self._ids: list[str] = []
        coluna = QVBoxLayout(self)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaCasosCarga")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().hide()
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tabela.setColumnWidth(4, 300)
        coluna.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar")
        self.botao_remover = QPushButton("Remover")
        botoes.addWidget(self.botao_adicionar)
        botoes.addWidget(self.botao_remover)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        for natureza in NATUREZAS_CARGA:
            self._linha(CasoCarga(natureza, natureza, "caso padrão", ""), travada=True)
        for c in getattr(edificio, "casos_carga", []) or []:
            self._linha(c)
        self.botao_adicionar.clicked.connect(lambda: self.adicionar())
        self.botao_remover.clicked.connect(self.remover)
        self.tabela.itemChanged.connect(lambda *_: self._conferir())
        self.tabela.itemSelectionChanged.connect(self._conferir)
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        self._conferir()

    def _linha(self, caso: CasoCarga, travada: bool = False) -> None:
        t = self.tabela
        r = t.rowCount()
        t.blockSignals(True)
        t.insertRow(r)
        uso = em_uso(self.edificio, caso.id) if caso.id else 0
        nome = QTableWidgetItem(caso.nome)
        natureza = QComboBox()
        natureza.addItems([f"{n} ({CODIGOS_PADRAO[n]})" for n in NATUREZAS_CARGA])
        natureza.setCurrentIndex(max(NATUREZAS_CARGA.index(caso.natureza) if caso.natureza in NATUREZAS_CARGA else 0, 0))
        natureza.setEnabled(not travada and uso == 0)
        if uso:
            natureza.setToolTip("Em uso: a natureza das cargas é a do caso")
        descricao = QTableWidgetItem(caso.descricao)
        usos = QTableWidgetItem(str(uso) if caso.id else "")
        usos.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        for item in (usos, *((nome, descricao) if travada else ())):
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        t.setItem(r, 0, nome)
        t.setCellWidget(r, 1, natureza)
        t.setItem(r, 2, descricao)
        t.setItem(r, 3, usos)
        psi = QComboBox()                                # D-469: ψ do caso variável
        psi.addItem(CRITERIOS, "")                         # dado = (ψ0, ψ1, ψ2) em texto (o Qt não guarda tupla)
        for cat in CATEGORIAS_PSI:
            psi.addItem(f"{_texto_psi(cat.psi)}  {CURTOS.get(cat.codigo, cat.rotulo)}", _chave(cat.psi))
        if caso.psi is not None and psi.findData(_chave(caso.psi)) < 0:
            psi.addItem(_texto_psi(caso.psi), _chave(caso.psi))
        psi.setCurrentIndex(max(psi.findData(_chave(caso.psi)) if caso.psi is not None else 0, 0))
        psi.setToolTip("NBR 6118:2023, tabela 11.2")
        psi.setPlaceholderText("—")
        t.setCellWidget(r, 4, psi)
        self._ids.append(caso.id)
        natureza.currentIndexChanged.connect(lambda *_a, n=natureza, c=psi, tr=travada: self._psi_ativo(n, c, tr))
        self._psi_ativo(natureza, psi, travada)
        t.blockSignals(False)

    @staticmethod
    def _psi_ativo(natureza: QComboBox, psi: QComboBox, travada: bool) -> None:
        variavel = NATUREZAS_CARGA[natureza.currentIndex()] == NATUREZAS_CARGA[1]
        psi.setEnabled(variavel and not travada)
        if not variavel:
            psi.setCurrentIndex(-1)                      # o permanente não tem ψ: mostra «—»
        elif psi.currentIndex() < 0:
            psi.setCurrentIndex(0)

    def adicionar(self, nome: str = "", natureza: str = "Permanente", descricao: str = "") -> None:
        n = len(self._ids) - len(NATUREZAS_CARGA) + 1
        nomes = {self.tabela.item(r, 0).text().strip().casefold() for r in range(self.tabela.rowCount())}
        while not nome and f"caso {n}" in nomes:
            n += 1
        self._linha(CasoCarga(nome or f"Caso {n}", natureza, descricao))
        self.tabela.selectRow(self.tabela.rowCount() - 1)
        self._conferir()

    def remover(self) -> None:
        for r in sorted({i.row() for i in self.tabela.selectionModel().selectedRows()}, reverse=True):
            if self._removivel(r):
                self.tabela.blockSignals(True)
                self.tabela.removeRow(r)
                del self._ids[r]
                self.tabela.blockSignals(False)
        self._conferir()

    def _removivel(self, r: int) -> bool:
        return r >= len(NATUREZAS_CARGA) and em_uso(self.edificio, self._ids[r]) == 0

    def casos(self) -> list[CasoCarga]:
        """Os casos do usuário (sem os padrões), com os ids de antes."""
        saida = []
        for r in range(len(NATUREZAS_CARGA), self.tabela.rowCount()):
            combo = self.tabela.cellWidget(r, 1)
            if combo is None or self.tabela.item(r, 0) is None:      # linha ainda sendo montada
                continue
            natureza = NATUREZAS_CARGA[combo.currentIndex()]
            psi = self.tabela.cellWidget(r, 4)
            p = (psi.currentData() or "") if psi is not None and natureza == NATUREZAS_CARGA[1] else ""
            saida.append(CasoCarga(self.tabela.item(r, 0).text().strip(), natureza,
                                   self.tabela.item(r, 2).text().strip(), self._ids[r],
                                   tuple(float(v) for v in p.split(";")) if p else None))
        return saida

    def _problema(self) -> str:
        from estructo.modelo.casos_carga import RESERVADOS
        nomes = [n.casefold() for n in RESERVADOS]
        for c in self.casos():
            if not c.nome:
                return "Caso sem nome"
            if c.nome.casefold() in nomes:
                return f"Nome repetido: {c.nome}"
            nomes.append(c.nome.casefold())
        return ""

    def _conferir(self) -> None:
        problema = self._problema()
        self.barra.botao_aplicar.setEnabled(not problema)
        self.barra.motivo.setText(problema)
        linhas = {i.row() for i in self.tabela.selectionModel().selectedRows()}
        self.botao_remover.setEnabled(bool(linhas) and all(self._removivel(r) for r in linhas))

    def _aceitar(self) -> None:
        if not self._problema():
            self.accept()
