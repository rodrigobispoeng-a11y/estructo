"""Janela «Ocorrências do processamento global» (pedido do Eng. Rodrigo, 22/11/2026, 20h23 Cuiabá).

Abre sozinha ao fim do processamento global com a lista de `estructo.relatorio_global.ocorrencias`: erros, elementos
sem dimensionamento e avisos, por etapa, local e elemento. O filtro começa em «Erros e sem dimensionamento» (os
avisos de conferência ficam a um clique). Não é modal: fica aberta ao lado da planta enquanto o engenheiro corrige.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import relatorio_global as rg

FILTROS = (("Erros e sem dimensionamento", (rg.ERRO, rg.SEM_DIMENSIONAMENTO)), ("Só erros", (rg.ERRO,)),
           ("Sem dimensionamento", (rg.SEM_DIMENSIONAMENTO,)), ("Avisos", (rg.AVISO,)),
           ("Todas", rg.ORDEM_GRAVIDADE))
SIMBOLO = {rg.ERRO: "✗", rg.SEM_DIMENSIONAMENTO: "!", rg.AVISO: "·"}


class JanelaRelatorioGlobal(QDialog):
    def __init__(self, ocorrencias: list, pai: QWidget | None = None, titulo: str = "Processamento global",
                 duracao: float | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaRelatorioGlobal")
        self.setWindowTitle(f"Ocorrências — {titulo}")
        self.setModal(False)
        self.resize(980, 560)
        self.ocorrencias = list(ocorrencias)
        n = rg.contagem(self.ocorrencias)
        coluna = QVBoxLayout(self)
        tempo = "" if duracao is None else f" em {int(duracao // 60)} min {int(duracao % 60):02d} s"
        if n[rg.ERRO] or n[rg.SEM_DIMENSIONAMENTO]:
            texto = (f"Processamento concluído{tempo} com {n[rg.ERRO]} erro(s), {n[rg.SEM_DIMENSIONAMENTO]} "
                     f"elemento(s) sem dimensionamento e {n[rg.AVISO]} aviso(s).")
        else:
            texto = f"Processamento concluído{tempo} sem erros e sem elementos por dimensionar ({n[rg.AVISO]} aviso(s))."
        self.resumo = QLabel(texto)
        self.resumo.setObjectName("resumoRelatorio")
        self.resumo.setWordWrap(True)
        coluna.addWidget(self.resumo)

        linha = QHBoxLayout()
        linha.addWidget(QLabel("Mostrar"))
        self.filtro = QComboBox()
        self.filtro.setObjectName("filtroRelatorio")
        for rotulo, _g in FILTROS:
            self.filtro.addItem(rotulo)
        self.filtro.currentIndexChanged.connect(self._preencher)
        linha.addWidget(self.filtro)
        linha.addStretch(1)
        coluna.addLayout(linha)

        self.lista = QTreeWidget()
        self.lista.setObjectName("listaRelatorio")
        self.lista.setHeaderLabels(("", "Gravidade", "Etapa", "Local", "Elemento", "Ocorrência"))
        self.lista.setRootIsDecorated(False)
        self.lista.setAlternatingRowColors(True)
        coluna.addWidget(self.lista, 1)

        rodape = QHBoxLayout()
        rodape.addStretch(1)
        self.botao_fechar = QPushButton("Fechar")
        self.botao_fechar.clicked.connect(self.accept)
        rodape.addWidget(self.botao_fechar)
        coluna.addLayout(rodape)
        if not (n[rg.ERRO] or n[rg.SEM_DIMENSIONAMENTO]):
            self.filtro.setCurrentIndex(len(FILTROS) - 1)
        self._preencher()

    def _preencher(self, *_a) -> None:
        mostrar = FILTROS[self.filtro.currentIndex()][1]
        self.lista.clear()
        for o in self.ocorrencias:
            if o.gravidade not in mostrar:
                continue
            item = QTreeWidgetItem((SIMBOLO[o.gravidade], o.gravidade, o.etapa, o.local, o.elemento, o.mensagem))
            item.setToolTip(5, o.mensagem)
            self.lista.addTopLevelItem(item)
        for k in range(5):
            self.lista.resizeColumnToContents(k)

    def linhas(self) -> list[tuple[str, ...]]:
        return [tuple(self.lista.topLevelItem(k).text(c) for c in range(1, 6))
                for k in range(self.lista.topLevelItemCount())]
