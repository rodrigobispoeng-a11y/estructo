"""Tabelas de conversão de camadas para exportação CAD (D.2): uma por tipo de desenho."""
from __future__ import annotations

import copy

from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)
from PySide6.QtCore import Qt

from estructo.desenho import camadas as cm
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Nível TQS", "Camada no CAD", "Cor (ACI)", "Campo 3")
# Cores padrão 1 a 9 do AutoCAD; as demais aparecem só pelo número.
ACI_BASICAS = {1: "#FF0000", 2: "#FFFF00", 3: "#00FF00", 4: "#00FFFF", 5: "#0000FF", 6: "#FF00FF",
               7: "#000000", 8: "#808080", 9: "#C0C0C0"}
TITULOS = {"formas": "Formas", "armaduras": "Armaduras"}
NOTAS = {
    "formas": "Usada na exportação de plantas de formas.",
    "armaduras": "Vale para a prancha de plotagem de armaduras (níveis 1 a 14), não para o desenho de "
                 "cada elemento (níveis 200 a 255). Ver docs/desenho/PADRAO-DESENHO-ARMACAO.md, seção 3.",
}


class Aba(QWidget):
    def __init__(self, tipo: str, janela: "JanelaCamadas") -> None:
        super().__init__()
        self.tipo = tipo
        coluna = QVBoxLayout(self)
        nota = QLabel(NOTAS[tipo] + " O campo 3 é guardado como veio; o significado ainda não foi "
                      "confirmado.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.resumo = QLabel()
        self.resumo.setObjectName(f"resumo_{tipo}")
        coluna.addWidget(self.resumo)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName(f"tabela_{tipo}")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().hide()
        self.tabela.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        self.botao_importar = QPushButton(f"Importar LAYERST de {TITULOS[tipo].lower()}…")
        self.botao_remover = QPushButton("Remover tabela")
        botoes.addWidget(self.botao_importar)
        botoes.addWidget(self.botao_remover)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        self.botao_importar.clicked.connect(lambda: janela.importar(tipo))
        self.botao_remover.clicked.connect(lambda: janela.remover(tipo))

    def mostrar(self, tabela: cm.TabelaCamadas | None) -> None:
        self.botao_remover.setEnabled(tabela is not None)
        if tabela is None:
            self.tabela.setRowCount(0)
            self.resumo.setText("Nenhuma tabela importada: a exportação usa os nomes de camada do TQS.")
            return
        destinos = tabela.por_destino()
        self.resumo.setText(f"{len(tabela.regras)} regras, {len(destinos)} camadas de destino. Origem: "
                            f"{tabela.origem or '(sem origem)'}")
        self.tabela.setRowCount(len(tabela.regras))
        for r, regra in enumerate(sorted(tabela.regras, key=lambda x: x.nivel)):
            itens = [QTableWidgetItem(str(regra.nivel)), QTableWidgetItem(regra.nome),
                     QTableWidgetItem(str(regra.cor)), QTableWidgetItem(str(regra.campo3))]
            for k in (0, 2, 3):
                itens[k].setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if regra.cor in ACI_BASICAS:
                amostra = QPixmap(12, 12)
                amostra.fill(QColor(ACI_BASICAS[regra.cor]))
                itens[2].setIcon(amostra)
            if len(destinos[regra.nome]) > 1:
                itens[1].setToolTip(f"Recebe os níveis {', '.join(map(str, destinos[regra.nome]))}")
            for k, item in enumerate(itens):
                self.tabela.setItem(r, k, item)


class JanelaCamadas(QDialog):
    def __init__(self, tabelas: dict[str, cm.TabelaCamadas], pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCamadas")
        self.setWindowTitle("Camadas para exportação CAD")
        self.resize(720, 560)
        self.originais = copy.deepcopy(tabelas)
        self.tabelas = copy.deepcopy(tabelas)
        coluna = QVBoxLayout(self)
        topo = QLabel("Conversão das camadas do TQS para as camadas finais do CAD, pelo LAYERST.DAT do "
                      "escritório. Uma tabela por tipo de desenho; os níveis se repetem com significados "
                      "diferentes entre elas.")
        topo.setWordWrap(True)
        coluna.addWidget(topo)
        self.abas_tipo = QTabWidget()
        self.abas: dict[str, Aba] = {}
        for tipo in cm.TIPOS_DESENHO:
            aba = Aba(tipo, self)
            self.abas[tipo] = aba
            self.abas_tipo.addTab(aba, TITULOS[tipo])
        coluna.addWidget(self.abas_tipo, 1)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar()

    def importar(self, tipo: str, caminho: str | None = None) -> bool:
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(self, f"Importar LAYERST de {TITULOS[tipo].lower()}", "",
                                                     "Tabela de camadas TQS (*.DAT *.dat);;Todos (*)")
            if not caminho:
                return False
        try:
            self.tabelas[tipo] = cm.ler_arquivo(caminho, tipo)
        except (OSError, cm.ArquivoCamadasInvalido) as erro:
            QMessageBox.critical(self, "Arquivo de camadas inválido", f"{caminho}\n\n{erro}")
            return False
        self._atualizar()
        return True

    def remover(self, tipo: str) -> None:
        self.tabelas.pop(tipo, None)
        self._atualizar()

    def alterado(self) -> bool:
        def chave(tabelas):
            return {t: (tab.para_texto(), tab.origem) for t, tab in tabelas.items()}
        return chave(self.tabelas) != chave(self.originais)

    def _atualizar(self) -> None:
        for tipo, aba in self.abas.items():
            aba.mostrar(self.tabelas.get(tipo))
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado)
        self.barra.motivo.setText("" if alterado else "Nada alterado")
