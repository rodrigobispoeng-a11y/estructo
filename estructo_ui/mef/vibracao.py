"""MF.9d: a aba Vibração da calculadora de elementos finitos: massa, frequências e a forma de cada modo, parada ou em movimento.
Não calcula: a janela chama `modal.calcular`."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QAbstractItemView, QCheckBox, QHeaderView, QSlider, QTableWidget, QTableWidgetItem

from estructo.mef import modal as md
from estructo.mef import modelo as mo
from estructo_ui.ferramenta_isolada import campo_numero, secao_formulario
from estructo_ui.mef.paineis import Pagina, nota, numero

PERIODO = 2.0                               # s de tela por ciclo, qualquer que seja o modo


def _direcoes(r: md.ResultadoModal) -> list[int]:
    return [k for k in range(3) if r.massa[k] > 0]


def tabelas(r: md.ResultadoModal, modo: str) -> list[tuple[str, tuple, list]]:
    """As frequências, com a participação das massas e a soma até cada modo, e a forma do modo escolhido."""
    ds = _direcoes(r)
    soma = r.participacao.cumsum(axis=0)
    linhas = [[c, numero(f, 3), numero(1 / f, 4) if f > 0 else "", *(numero(100 * r.participacao[k, d], 1) for d in ds),
               *(numero(100 * soma[k, d], 1) for d in ds)] for k, (c, f) in enumerate(zip(r.casos, r.frequencias))]
    u, gl = r.deslocamentos(modo), [k for k in range(6) if mo.ATIVOS[r.modelo.tipo][k]]
    return [("Modos de vibração", ("Modo", "Frequência (Hz)", "Período (s)", *(f"Massa em {'XYZ'[d]} (%)" for d in ds),
                                   *(f"Soma em {'XYZ'[d]} (%)" for d in ds)), linhas),
            (f"Forma do {modo.lower()}", ("Ponto", "X (m)", "Y (m)", "Z (m)", *(mo.GL[k] for k in gl)),
             [[str(p), *(numero(v, 2) for v in r.malha.nos[n]), *(numero(u[n, k], 4) for k in gl)]
              for p, n in sorted(r.malha.no_do_ponto.items())])]


class PaginaVibracao(Pagina):
    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.quantos = campo_numero(1, 200, 12, 0)
        self.sec_massa = secao_formulario("Massa: fator de cada caso", "●", ())
        self.form = self.sec_massa.layout_conteudo.itemAt(0).layout()
        self.fatores: dict[str, object] = {}
        self.lista = QTableWidget(0, 6)
        self.lista.setHorizontalHeaderLabels(("N.º", "f (Hz)", "T (s)", "X (%)", "Y (%)", "Z (%)"))
        self.lista.verticalHeader().setVisible(False)
        self.lista.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        for c in (3, 4, 5):
            self.lista.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeMode.Stretch)
        self.lista.horizontalHeader().setMinimumSectionSize(36)
        self.lista.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.lista.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.lista.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.lista.setMinimumHeight(300)
        self.ampliar = QSlider(Qt.Orientation.Horizontal)
        self.ampliar.setRange(1, 40)
        self.ampliar.setValue(10)
        self.animar, self.cores, self.malha, self.indeformada = (QCheckBox(t) for t in (
            "Animar", "Deslocamento em cores", "Malha", "Posição original"))
        for w in (self.cores, self.malha, self.indeformada):
            w.setChecked(True)
        self.coluna.addWidget(secao_formulario("Modos", "∿", (("Quantos modos", self.quantos), (None, self.lista))))
        self.coluna.addWidget(secao_formulario("Forma do modo", "◌", (
            ("Ampliação", self.ampliar), (None, self.animar), (None, self.cores), (None, self.malha), (None, self.indeformada))))
        self.coluna.addWidget(self.sec_massa)
        self.coluna.addWidget(nota("A massa vem das cargas verticais para baixo dos casos, com o fator de cada um. As colunas X, Y e Z são a parte da "
                                   "massa que cada modo põe em movimento. A forma tem só proporção: o tamanho do movimento depende da "
                                   "ação. O P-Δ não entra aqui."))
        self.fim()
        self._relogio = QTimer(self)
        self._relogio.setInterval(33)
        self._relogio.timeout.connect(janela.redesenhar_modo)
        self._inicio = 0.0
        self.quantos.valueChanged.connect(janela.quantos_modos_mudou)
        self.lista.itemSelectionChanged.connect(janela.redesenhar_modo)
        self.ampliar.valueChanged.connect(lambda *_: janela.redesenhar_modo())
        for w in (self.cores, self.malha, self.indeformada):
            w.toggled.connect(lambda *_: janela.redesenhar_modo())
        self.animar.toggled.connect(self._animar)

    def _animar(self, sim: bool) -> None:
        if sim and self.j.modal is None:
            self.animar.setChecked(False)
            self.j.avisar("Clique em Calcular (F5) primeiro.")
            return
        self._inicio = time.perf_counter()
        self._relogio.start() if sim else self._relogio.stop()
        self.j.redesenhar_modo()

    def modo(self) -> str:
        return self.j.modal.casos[max(self.lista.currentRow(), 0)]

    def amplitude(self, r: md.ResultadoModal, nome: str) -> float:
        """Fator da forma na tela: a deformada comum, vezes o seno do instante com a animação ligada."""
        from estructo_ui.mef import cena
        f = cena.fator_deformada(r, nome) * self.ampliar.value() / 10.0
        return f * math.sin(2 * math.pi * (time.perf_counter() - self._inicio) / PERIODO) if self.animar.isChecked() else f

    def _fator_mudou(self) -> None:
        novo = {c: w.value() for c, w in self.fatores.items() if w.value()}
        if not novo:
            self.atualizar()
            self.j.avisar("Ao menos um caso precisa entrar na massa.")
        elif novo != md.fatores_de_massa(self.j.modelo):
            self.j.editar(lambda m: setattr(m, "massa", novo), so_massa=True)

    def novo_resultado(self) -> None:
        r = self.j.modal
        self.lista.blockSignals(True)
        self.lista.setRowCount(0 if r is None else len(r.casos))
        if r is not None:
            for d in range(3):
                self.lista.setColumnHidden(3 + d, not r.massa[d] > 0)
            for k, f in enumerate(r.frequencias):
                for c, t in enumerate((str(k + 1), numero(f, 2), numero(1 / f, 3) if f > 0 else "",
                                       *(numero(100 * v, 1) for v in r.participacao[k]))):
                    it = QTableWidgetItem(t)
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.lista.setItem(k, c, it)
            self.lista.selectRow(0)
        self.lista.blockSignals(False)

    def atualizar(self) -> None:
        m = self.j.modelo
        nomes = [c.nome for c in m.casos]
        if list(self.fatores) != nomes:
            while self.form.rowCount():
                self.form.removeRow(0)
            self.fatores = {n: campo_numero(0.0, 10.0, 0.0, 2) for n in nomes}
            for n, w in self.fatores.items():
                w.editingFinished.connect(self._fator_mudou)
                self.form.addRow(n, w)
        fat = md.fatores_de_massa(m)
        for n, w in self.fatores.items():
            w.setValue(fat.get(n, 0.0))
