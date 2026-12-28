"""A tabela das cargas da estrutura metálica (MET.35): nós, barras e planos, com a soma por caso."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout

from estructo.aplicacoes import cargas_em_3d as c3d
from estructo.unidades import em_apresentacao, formatar_numero, unidade_de_apresentacao
from estructo_ui.entrada import CampoEscolha
from estructo_ui.tema.qt import icone

TODAS = ""


class TabelaDeCargas(QDialog):
    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.janela = janela
        self.setWindowTitle(f"Tabela de cargas: {janela.edificio.nome}")
        self.resize(900, 460)
        coluna = QVBoxLayout(self)
        topo = QHBoxLayout()
        topo.addWidget(QLabel("Caso"))
        self.caso = CampoEscolha([("Todos", TODAS)], TODAS)
        self.caso.escolhaAlterada.connect(lambda _v: self.recarregar())
        topo.addWidget(self.caso)
        topo.addStretch(1)
        coluna.addLayout(topo)
        self.tabela = QTableWidget(0, 7)
        self.tabela.setHorizontalHeaderLabels(["Onde", "Tipo", "Caso", "Valor", "Direção", "Trecho", f"Vertical ↓ ({unidade_de_apresentacao('forca')})"])
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.setAlternatingRowColors(True)
        self.tabela.verticalHeader().hide()
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tabela.itemDoubleClicked.connect(lambda _i: self.editar())
        self.tabela.itemSelectionChanged.connect(self._mudar_botoes)
        coluna.addWidget(self.tabela, 1)
        self.soma = QLabel(wordWrap=True)
        coluna.addWidget(self.soma)
        botoes = QHBoxLayout()
        self.botao_editar = QPushButton("Editar no 3D", toolTip="Abre a carga no painel da vista 3D (duplo clique na linha)")
        self.botao_editar.clicked.connect(self.editar)
        self.botao_apagar = QPushButton(icone("apagar"), "Apagar", toolTip="Apaga as cargas das linhas escolhidas")
        self.botao_apagar.clicked.connect(self.apagar)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.close)
        for b in (self.botao_editar, self.botao_apagar):
            botoes.addWidget(b)
        botoes.addStretch(1)
        botoes.addWidget(fechar)
        coluna.addLayout(botoes)
        self.linhas: list[c3d.Linha] = []
        self.recarregar()

    def recarregar(self) -> None:
        edificio, atual = self.janela.edificio, self.caso.valor()
        casos = c3d.casos_da_vista(edificio)
        self.caso.trocar_opcoes([("Todos", TODAS), *casos], atual if any(v == atual for _n, v in casos) else TODAS)
        todas = c3d.linhas(edificio)
        self.linhas = [x for x in todas if not self.caso.valor() or x.chave == self.caso.valor()]
        self.tabela.setRowCount(len(self.linhas))
        for i, x in enumerate(self.linhas):
            for j, texto in enumerate((x.onde, x.tipo, x.caso, x.valor, x.direcao, x.trecho, _kn(x.vertical))):
                item = QTableWidgetItem(texto)
                if j == 6:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(i, j, item)
        somas: dict[str, float] = {}
        for x in self.linhas:
            somas[x.caso] = somas.get(x.caso, 0.0) + x.vertical
        unidade = unidade_de_apresentacao("forca")
        self.soma.setText("Soma vertical: " + "; ".join(f"{n} {_kn(v)} {unidade}" for n, v in somas.items()) + "." if somas else
                          "Nenhuma carga lançada. Use Carga em nó, Carga em barra ou Carga em plano.")
        self._mudar_botoes()

    def _escolhidas(self) -> list[c3d.Linha]:
        return [self.linhas[i] for i in sorted({q.row() for q in self.tabela.selectedIndexes()})]

    def _mudar_botoes(self) -> None:
        n = len(self._escolhidas())
        so_peso = all(x.indice == c3d.PESO_PROPRIO for x in self._escolhidas())               # muda com o perfil, não aqui
        self.botao_editar.setEnabled(n == 1 and not so_peso)
        self.botao_apagar.setEnabled(not so_peso)

    def editar(self) -> None:
        escolhidas = self._escolhidas()
        if len(escolhidas) == 1 and escolhidas[0].indice != c3d.PESO_PROPRIO:
            x = escolhidas[0]
            self.janela.editar_carga(x.de, x.id, x.indice)
            self.janela.activateWindow()

    def apagar(self) -> None:
        """Numa ação só do desfazer."""
        escolhidas = [x for x in self._escolhidas() if x.indice != c3d.PESO_PROPRIO]
        pronto = "Carga apagada." if len(escolhidas) == 1 else f"{len(escolhidas)} cargas apagadas."
        if escolhidas and self.janela._fazer(lambda: c3d.tirar(self.janela.edificio, [(x.de, x.id, x.indice) for x in escolhidas]), pronto):  # noqa: SLF001
            self.recarregar()


def _kn(v: float) -> str:
    return formatar_numero(em_apresentacao(v, "forca") + 0.0, 2)
