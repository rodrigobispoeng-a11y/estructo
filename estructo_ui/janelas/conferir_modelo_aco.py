"""AS.1: «Conferir modelo», a lista dos choques e erros do modelo de aço, com o lugar de cada um no 3D e a opção de ignorar.

Fica aberta ao lado do 3D da vista de trabalho. Não toca no modelo: entrega a diferença ao `executor` de quem a abriu.
"""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from estructo.aco import conferencia_modelo as cma
from estructo.modelo import comandos as cm
from estructo_ui.janelas import em_segundo_plano
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

PAPEL = Qt.ItemDataRole.UserRole
COLUNAS = ("Peças", "O que foi achado", "Lugares")
NOMES = 4                                            # peças escritas na linha; as outras ficam na dica


def _resumo(nomes) -> str:
    return ", ".join(nomes[:NOMES]) + (f" e mais {len(nomes) - NOMES}" if len(nomes) > NOMES else "")


class JanelaConferirModelo(QDialog):
    casoEscolhido = Signal(object)                   # `Caso`, ou None

    def __init__(self, edificio, executor: Callable, selecao: Callable, pai: QWidget | None = None) -> None:
        """`executor(diferença)`: True se o modelo mudou. `selecao()`: os ids escolhidos na tela."""
        super().__init__(pai)
        self.setObjectName("janelaConferirModelo")
        self.setWindowTitle(f"Conferir modelo: {edificio.nome}")
        self.resize(740, 440)
        self.edificio, self.executor, self.selecao = edificio, executor, selecao
        self.casos: list[cma.Caso] = []
        self.nao_fecham: tuple[str, ...] = ()
        coluna = QVBoxLayout(self)
        coluna.setSpacing(8)
        topo = QHBoxLayout()
        self.so_escolhidas = QCheckBox("Só as peças escolhidas", toolTip="Lista apenas os casos que envolvem as peças escolhidas no modelo")
        self.botao_conferir = QPushButton("Conferir de novo")
        self.botao_conferir.clicked.connect(lambda *_: self.conferir())
        self.com_ignorados = QCheckBox("Mostrar ignorados")
        self.com_ignorados.toggled.connect(lambda _l: self._listar())
        topo.addWidget(self.botao_conferir)
        topo.addWidget(self.so_escolhidas)
        topo.addStretch(1)
        topo.addWidget(self.com_ignorados)
        coluna.addLayout(topo)
        self.resumo = QLabel(wordWrap=True)
        self.resumo.setStyleSheet("font-weight:600;")
        coluna.addWidget(self.resumo)
        self.velho = QLabel("O modelo mudou depois desta lista. Clique em «Conferir de novo».", wordWrap=True)
        pintar(self.velho, lambda: f"color:{CORES.vermelho};")
        self.velho.hide()
        coluna.addWidget(self.velho)
        self.arvore = a = QTreeWidget(alternatingRowColors=True, uniformRowHeights=True)
        a.setObjectName("casosDaConferencia")
        a.setHeaderLabels(COLUNAS)
        a.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        a.currentItemChanged.connect(lambda item, _antes: self._mostrar(item))
        a.itemClicked.connect(lambda item, _c: self._mostrar(item))
        a.itemSelectionChanged.connect(self._botoes)
        cabeca = a.header()
        cabeca.setStretchLastSection(False)
        cabeca.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        cabeca.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        cabeca.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        a.setColumnWidth(0, 270)
        coluna.addWidget(a, 1)
        self.explica = QLabel(wordWrap=True)
        pintar(self.explica, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.explica)
        rodape = QHBoxLayout()
        self.botao_ignorar = QPushButton("Ignorar", toolTip="Aceita os casos escolhidos. Eles voltam à lista se as peças mudarem de posição entre si "
                                                              "ou se a medida piorar.")
        self.botao_ignorar.clicked.connect(lambda *_: self.ignorar())
        self.botao_voltar = QPushButton("Voltar a considerar", toolTip="Traz os casos ignorados de volta à lista")
        self.botao_voltar.clicked.connect(lambda *_: self.reconsiderar())
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        for b in (self.botao_conferir, self.botao_ignorar, self.botao_voltar, fechar):
            b.setAutoDefault(False)
        rodape.addWidget(self.botao_ignorar)
        rodape.addWidget(self.botao_voltar)
        rodape.addStretch(1)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self._listar()

    # --- conferir -----------------------------------------------------------------------------------------------------
    def conferir(self) -> bool:
        ids = None
        if self.so_escolhidas.isChecked():
            ids = set(self.selecao())
            if not ids:
                self.resumo.setText("Escolha as peças no modelo, ou desmarque «Só as peças escolhidas».")
                return False
        self.casos, self.nao_fecham = em_segundo_plano.executar(lambda: cma.conferir_tudo(self.edificio, ids), "Conferindo as peças de aço...", self, "Conferir modelo")
        self.velho.hide()
        self._listar()
        return True

    def modelo_mudou(self, diferenca) -> None:
        """Uma diferença do edifício, desta janela ou de outra tela, também de desfazer e refazer."""
        if all(x.tipo == "CasoIgnorado" for x in (*diferenca.criados, *diferenca.alterados, *diferenca.apagados)):
            self.casos = cma.marcar(self.edificio, self.casos)
            self._listar()
        else:
            self.velho.show()

    # --- lista --------------------------------------------------------------------------------------------------------
    def _listar(self) -> None:
        a, atual = self.arvore, self.arvore.currentItem()
        antes = atual.data(0, PAPEL) if atual is not None else None
        fechados = {a.topLevelItem(k).data(1, PAPEL): not a.topLevelItem(k).isExpanded() for k in range(a.topLevelItemCount())}
        a.blockSignals(True)
        a.clear()
        visiveis = [c for c in self.casos if self.com_ignorados.isChecked() or not c.ignorado]
        volta = None
        for tipo in cma.TIPOS:
            do_tipo = [c for c in visiveis if c.tipo == tipo]
            if not do_tipo:
                continue
            pai = QTreeWidgetItem([f"{tipo} ({len(do_tipo)})"])
            pai.setData(1, PAPEL, tipo)
            fonte = pai.font(0)
            fonte.setBold(True)
            pai.setFont(0, fonte)
            a.addTopLevelItem(pai)
            pai.setFirstColumnSpanned(True)
            for c in do_tipo:
                no = QTreeWidgetItem([_resumo(c.nomes), c.texto + (" (ignorado)" if c.ignorado else ""), str(c.lugares) if c.lugares > 1 else ""])
                no.setData(0, PAPEL, c)
                no.setToolTip(0, ", ".join(c.nomes))
                no.setTextAlignment(2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if c.ignorado:
                    for k in range(3):
                        no.setForeground(k, self.palette().placeholderText())
                pai.addChild(no)
                if antes is not None and (c.tipo, c.pecas) == (antes.tipo, antes.pecas):
                    volta = no
            pai.setExpanded(not fechados.get(tipo, tipo == cma.SEM_LIGACAO and len(visiveis) > len(do_tipo)))
        a.blockSignals(False)
        if volta is not None:
            a.setCurrentItem(volta)
        else:
            self.explica.setText("Clique num caso para ver o lugar no 3D.")
            self.casoEscolhido.emit(None)
        self._botoes()
        ignorados = sum(bool(c.ignorado) for c in self.casos)
        n = len(self.casos) - ignorados
        texto = "Nenhum caso achado." if not n else "1 caso para ver." if n == 1 else f"{n} casos para ver."
        self.resumo.setText(texto + (f" {ignorados} ignorado{'s' if ignorados > 1 else ''}." if ignorados else "")
                            + (f" Fora da conferência, por terem o sólido aberto: {_resumo(self.nao_fecham)}." if self.nao_fecham else ""))

    def _mostrar(self, item) -> None:
        if item is None:
            return
        caso = item.data(0, PAPEL)
        self.explica.setText(cma.EXPLICA[caso.tipo if caso is not None else item.data(1, PAPEL)])
        if caso is not None:
            self.casoEscolhido.emit(caso)

    def escolhidos(self) -> list[cma.Caso]:
        """Os casos das linhas escolhidas; a linha do grupo vale por todos dele."""
        saida: dict[int, cma.Caso] = {}
        for item in self.arvore.selectedItems():
            for no in (item, *(item.child(k) for k in range(item.childCount()))):
                if (c := no.data(0, PAPEL)) is not None:
                    saida[id(c)] = c
        return list(saida.values())

    def _botoes(self) -> None:
        casos = self.escolhidos()
        self.botao_ignorar.setEnabled(any(not c.ignorado for c in casos))
        self.botao_voltar.setEnabled(any(c.ignorado for c in casos))
        self.botao_voltar.setVisible(self.com_ignorados.isChecked())

    # --- aceitar ------------------------------------------------------------------------------------------------------
    def _executar(self, comando) -> bool:
        try:
            dif = comando(self.edificio, self.escolhidos())
        except cm.ComandoRecusado:
            return False
        if not self.executor(dif):
            return False
        self.modelo_mudou(dif)                       # quem abriu também avisa; repetir não muda nada
        return True

    def ignorar(self) -> bool:
        return self._executar(cma.ignorar)

    def reconsiderar(self) -> bool:
        return self._executar(cma.reconsiderar)
