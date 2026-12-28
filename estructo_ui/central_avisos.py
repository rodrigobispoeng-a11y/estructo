"""P.13b (regra do Eng. Rodrigo de 13/11/2026 14h22 Cuiabá): painel da Central de avisos e erros.

Lista única dos avisos de todas as frentes (`estructo.avisos.Central`), em ordem de gravidade, com filtros por
gravidade, origem e planta e um resumo das contagens. Dois cliques (ou Enter) numa linha com elemento emitem
`irPara(pavimento_id, elemento_id)`: a janela leva a planta ao pavimento e seleciona o elemento. Os marcadores na
planta vêm de `avisos.marcadores_da_central`.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QHeaderView, QLabel, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from estructo import avisos as av
from estructo_ui.tema.qt import icone
from estructo_ui.textos_tela import nas_unidades_da_tela, sem_codigos

TODOS = "__todos__"
COLUNAS = ("Gravidade", "Código", "Mensagem", "Origem", "Planta")
ROTULO_GRAVIDADE = {av.ERRO_GRAVE: "Erro grave", av.ERRO: "Erro", av.AVISO: "Aviso"}
ICONE_GRAVIDADE = {av.ERRO_GRAVE: "erro", av.ERRO: "erro", av.AVISO: "aviso"}


class PainelCentral(QWidget):
    """Central de avisos e erros: filtros em cima, a lista e o resumo embaixo."""

    irPara = Signal(str, str)          # pavimento_id ("" = sem planta), elemento_id

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("painelCentralAvisos")
        self.central = av.Central()
        self.plantas: dict[str, str] = {}
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(4, 4, 4, 4)
        coluna.setSpacing(4)
        filtros = QHBoxLayout()
        self.filtro_gravidade, self.filtro_origem, self.filtro_planta = QComboBox(), QComboBox(), QComboBox()
        for rotulo, combo in (("Gravidade", self.filtro_gravidade), ("Origem", self.filtro_origem),
                              ("Planta", self.filtro_planta)):
            filtros.addWidget(QLabel(rotulo))
            filtros.addWidget(combo)
            combo.currentIndexChanged.connect(self._preencher)
        filtros.addStretch(1)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoCentral")
        filtros.addWidget(self.resumo)
        coluna.addLayout(filtros)
        # P.13c: depois de um comando a lista pode não valer mais (refaz pelo botão ou pelo Processar)
        self.aviso_desatualizada = QLabel("Lista desatualizada: o modelo mudou depois dela. Use Central de avisos ou "
                                          "Processar para refazer.")
        self.aviso_desatualizada.setObjectName("centralDesatualizada")
        self.aviso_desatualizada.setWordWrap(True)
        self.aviso_desatualizada.hide()
        coluna.addWidget(self.aviso_desatualizada)
        self.lista = QTreeWidget()
        self.lista.setObjectName("listaCentral")
        self.lista.setRootIsDecorated(False)
        self.lista.setUniformRowHeights(True)
        self.lista.setHeaderLabels(list(COLUNAS))
        self.lista.header().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.lista.header().setStretchLastSection(False)
        self.lista.itemActivated.connect(self._ativar)
        self.lista.itemDoubleClicked.connect(self._ativar)
        coluna.addWidget(self.lista, 1)
        self._preencher_filtros()

    # --- dados ---------------------------------------------------------------------------------------------------
    def mostrar(self, central: av.Central, plantas: dict[str, str] | None = None) -> None:
        """Troca a Central mostrada; `plantas` dá o nome de cada pavimento (id → nome). Os filtros escolhidos ficam,
        quando a opção ainda existe."""
        self.central = central
        self.plantas = dict(plantas or {})
        self.marcar_desatualizada(False)
        self._preencher_filtros()
        self._preencher()

    def marcar_desatualizada(self, sim: bool = True) -> None:
        self._desatualizada = bool(sim)
        self.aviso_desatualizada.setVisible(self._desatualizada)

    def desatualizada(self) -> bool:
        return getattr(self, "_desatualizada", False)

    def _preencher_filtros(self) -> None:
        escolhas = [c.currentData() for c in (self.filtro_gravidade, self.filtro_origem, self.filtro_planta)]
        todos = self.central.avisos()
        origens = sorted({a.origem for a in todos})
        plantas = sorted({a.pavimento_id for a in todos if a.pavimento_id}, key=lambda p: self.plantas.get(p, p))
        opcoes = ([(ROTULO_GRAVIDADE[g], g) for g in av.GRAVIDADES], [(o.capitalize(), o) for o in origens],
                  [(self.plantas.get(p, p), p) for p in plantas])
        for combo, lista, escolha in zip((self.filtro_gravidade, self.filtro_origem, self.filtro_planta), opcoes,
                                         escolhas):
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("Todas", TODOS)
            for rotulo, dado in lista:
                combo.addItem(rotulo, dado)
            i = combo.findData(escolha) if escolha is not None else -1
            combo.setCurrentIndex(max(i, 0))
            combo.blockSignals(False)

    def _filtro(self, combo) -> str | None:
        dado = combo.currentData()
        return None if dado in (None, TODOS) else dado

    def visiveis(self) -> list[av.Aviso]:
        return self.central.avisos(self._filtro(self.filtro_gravidade), self._filtro(self.filtro_origem),
                                   pavimento_id=self._filtro(self.filtro_planta))

    def _preencher(self) -> None:
        self.lista.clear()
        for a in self.visiveis():
            mensagem = nas_unidades_da_tela(sem_codigos(a.mensagem))          # IU.8: o código da dúvida fica na memória, não na lista
            item = QTreeWidgetItem([ROTULO_GRAVIDADE[a.gravidade], a.codigo, mensagem, a.origem.capitalize(),
                                    self.plantas.get(a.pavimento_id, a.pavimento_id or "")])
            item.setIcon(0, icone(ICONE_GRAVIDADE[a.gravidade]))
            item.setToolTip(2, mensagem + ("\nDois cliques: vai ao elemento" if a.elemento_id else ""))
            item.setData(0, Qt.ItemDataRole.UserRole, a.chave)
            item.setData(1, Qt.ItemDataRole.UserRole, (a.pavimento_id or "", a.elemento_id or ""))
            self.lista.addTopLevelItem(item)
        for i in (0, 1, 3, 4):
            self.lista.resizeColumnToContents(i)
        n = self.central.contagem()
        self.resumo.setText(f"{n[av.ERRO_GRAVE]} erro(s) grave(s) · {n[av.ERRO]} erro(s) · {n[av.AVISO]} aviso(s)")

    def _ativar(self, item, _coluna: int = 0) -> None:
        pav_id, elemento_id = item.data(1, Qt.ItemDataRole.UserRole) or ("", "")
        if elemento_id:
            self.irPara.emit(pav_id, elemento_id)
