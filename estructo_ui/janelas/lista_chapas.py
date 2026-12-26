"""Lista das telhas e dos painéis de fechamento (AS.9a): quantidade, medidas, corte e massa de cada chapa, os arremates e os avisos."""
from __future__ import annotations

import csv

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from estructo.modelo import fechamentos as fc
from estructo.unidades import formatar_numero as num

COLUNAS = ("Marca", "Produto", "Quant.", "Largura (m)", "Comprimento (m)", "Corte", "Área (m²)", "Massa (kg)")


class ListaChapas(QDialog):
    def __init__(self, edificio, pai=None) -> None:
        super().__init__(pai)
        self.edificio = edificio
        self.setWindowTitle(f"Telhas e painéis: {edificio.nome}")
        self.resize(940, 620)
        self.itens, self.arremates, self.avisos = fc.lista(edificio)
        coluna = QVBoxLayout(self)
        self.resumo = QLabel(self._resumo(), wordWrap=True)
        self.tabela = QTableWidget(len(self.itens), len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().hide()
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setAlternatingRowColors(True)
        for i, linha in enumerate(self.linhas()):
            for k, texto in enumerate(linha):
                celula = QTableWidgetItem(texto)
                if k in (2, 3, 4, 6, 7):
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(i, k, celula)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.rotulo_arremates = QLabel(self._arremates(), wordWrap=True)
        coluna.addWidget(self.resumo)
        coluna.addWidget(self.tabela, 1)
        coluna.addWidget(self.rotulo_arremates)
        if self.avisos:
            coluna.addWidget(QLabel("\n".join(self.avisos), wordWrap=True, objectName="avisos_das_chapas"))
        botoes = QHBoxLayout()
        self.botao_csv = QPushButton("Exportar CSV…", enabled=bool(self.itens))
        self.botao_csv.clicked.connect(lambda: self.exportar())
        fechar = QPushButton("Fechar", default=True)
        fechar.clicked.connect(self.accept)
        botoes.addStretch(1)
        botoes.addWidget(self.botao_csv)
        botoes.addWidget(fechar)
        coluna.addLayout(botoes)

    def linhas(self) -> list[tuple[str, ...]]:
        return [(i.marca, i.produto, str(i.quantidade), num(i.largura, 3 if i.corte == fc.CONECTOR else 2),
                 num(i.comprimento, 3 if i.corte == fc.CONECTOR else 2), i.corte, num(i.area, 2) if i.area else "—", num(i.massa, 1)) for i in self.itens]

    def _resumo(self) -> str:
        if not self.itens:
            return "Nenhuma telha ou painel neste edifício. Lance por Aço › Telhas da cobertura, Telhas da parede ou Steel deck e painéis."
        chapas = [i for i in self.itens if i.corte not in (fc.ARREMATE, fc.CONECTOR)]
        pinos = [i for i in self.itens if i.corte == fc.CONECTOR]
        resto = sum(i.massa for i in self.itens if i.corte == fc.ARREMATE)
        return (f"{sum(i.quantidade for i in chapas)} chapas, {num(sum(i.area for i in chapas), 1)} m² com os recobrimentos, "
                f"{num(sum(i.massa for i in chapas), 0)} kg." + (f" Arremates: {num(resto, 0)} kg." if resto else "")
                + (f" Pinos: {sum(i.quantidade for i in pinos)}, {num(sum(i.massa for i in pinos), 0)} kg." if pinos else ""))

    def _arremates(self) -> str:
        return "\n".join(f"{nome}: " + ", ".join(f"{a.lower()} {num(m, 2)} m" for a, m in ms.items() if m > 0.005) + "." for nome, ms in self.arremates.items())

    def exportar(self, caminho: str | None = None) -> str | None:
        caminho = caminho or QFileDialog.getSaveFileName(self, "Exportar lista de chapas", "telhas-e-paineis.csv", "CSV (*.csv)")[0]
        if not caminho:
            return None
        try:
            with open(caminho, "w", newline="", encoding="utf-8-sig") as arq:
                w = csv.writer(arq, delimiter=";")
                w.writerows([COLUNAS, *self.linhas(), [], ("Macro", "Arremate", "Comprimento (m)")])
                w.writerows((nome, a, num(m, 2)) for nome, ms in self.arremates.items() for a, m in ms.items())
        except OSError as erro:
            QMessageBox.warning(self, "Lista de chapas", f"Não foi possível gravar: {erro}")
            return None
        return caminho
