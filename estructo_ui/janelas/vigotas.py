"""CT.1 (22/12/2026): catálogo de vigotas das lajes: as treliças das vigotas de concreto (as que o dimensionamento pode
escolher aparecem marcadas) e as vigotas metálicas de laje mista. Só consulta: a lista usada no dimensionamento é o
critério `lajes_trelicas`."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
                               QTabWidget, QVBoxLayout, QWidget)

from estructo.unidades import formatar_numero

COLUNAS_TRELICAS = ("Treliça", "Altura (cm)", "Base (cm)", "ø superior (mm)", "ø diagonal (mm)", "ø inferior (mm)",
                    "Peso (kgf/m)", "Passo (cm)", "No dimensionamento")
COLUNAS_METALICAS = ("Vigota", "Altura (cm)", "Largura (cm)", "bw (cm)", "Esp. nominal (mm)", "Esp. de cálculo (mm)",
                     "Área (cm²)", "Ix (cm⁴)", "Iy (cm⁴)", "Peso (kgf/m)", "VPRD")


def _tabela(nome: str, colunas, linhas) -> QTableWidget:
    t = QTableWidget(len(linhas), len(colunas))
    t.setObjectName(nome)
    t.setHorizontalHeaderLabels(colunas)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    t.verticalHeader().hide()
    for r, linha in enumerate(linhas):
        for c, texto in enumerate(linha):
            celula = QTableWidgetItem(texto)
            if c:
                celula.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            t.setItem(r, c, celula)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    return t


class JanelaVigotas(QDialog):
    def __init__(self, catalogo, no_dimensionamento=(), pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaVigotas")
        self.setWindowTitle("Vigotas e treliças")
        self.resize(1120, 640)
        n = formatar_numero
        usadas = set(no_dimensionamento)
        coluna = QVBoxLayout(self)
        abas = QTabWidget()
        coluna.addWidget(abas, 1)

        self.trelicas = _tabela("tabelaTrelicas", COLUNAS_TRELICAS, [
            (t.nome, n(t.altura * 100, 0), n(t.base * 100, 0), n(t.phi_superior, 1), n(t.phi_diagonal, 1),
             n(t.phi_inferior, 1), n(t.massa, 3), n(t.passo * 100, 0), "sim" if t.nome in usadas else "não")
            for t in catalogo.trelicas])
        abas.addTab(self._aba(self.trelicas, "Treliças das vigotas de concreto"
                              + (f" ({catalogo.trelicas[0].fabricante})" if catalogo.trelicas else "")
                              + ". O dimensionamento escolhe entre as marcadas com «sim»; a lista se muda em Critérios › "
                              "Lajes, «catálogo de treliças»."), "Treliças")
        self.metalicas = _tabela("tabelaVigotasMetalicas", COLUNAS_METALICAS, [
            (f"{v.fabricante} {v.nome}", n(v.altura, 1), n(v.largura, 1), n(v.alma, 1), n(v.espessura_nominal * 10, 2),
             n(v.espessura_calculo * 10, 2), n(v.area, 3), n(v.inercia_x, 3), n(v.inercia_y, 3), n(v.massa, 2),
             n(v.vprd, 3)) for v in catalogo.metalicas])
        abas.addTab(self._aba(self.metalicas, "Vigotas metálicas para laje mista, só para consulta: a laje mista ainda "
                              "não é dimensionada."), "Vigotas metálicas")
        self.aviso = QLabel("; ".join(catalogo.avisos))
        self.aviso.setObjectName("avisoVigotas")
        self.aviso.setWordWrap(True)
        self.aviso.setVisible(bool(catalogo.avisos))
        coluna.addWidget(self.aviso)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    @staticmethod
    def _aba(tabela: QTableWidget, texto: str) -> QWidget:
        w = QWidget()
        caixa = QVBoxLayout(w)
        rotulo = QLabel(texto)
        rotulo.setWordWrap(True)
        caixa.addWidget(rotulo)
        caixa.addWidget(tabela, 1)
        return w
