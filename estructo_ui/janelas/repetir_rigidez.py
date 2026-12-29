"""MET.43b (D-4491): o que cada repetição de esforços e ligações deu, com o aviso de que a rigidez parou de mudar ou não.

Não calcula: pede ao `ligacoes_tela.ControleLigacoes`.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSpinBox,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from estructo import unidades as un
from estructo.aplicacoes import rigidez_ate_estabilizar as rep
from estructo.aplicacoes import rigidez_no_portico as rp
from estructo.aplicacoes.ligacoes_do_projeto import SEM_ESFORCO, SEM_GIRO
from estructo.modelo.ligacao_calculada import FOLGA_DO_FATOR
from estructo_ui.ferramenta_isolada import CabecalhoFerramenta, aplicar_estilo, botao_principal
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Repetição", "Ponta no pórtico", "Ponta pelo cálculo", "Rigidez calculada", "Maior momento", "Uso")
LEGENDA = (f"0 % é a rótula e 100 %, o engaste. A repetição para quando as duas pontas diferem até {100 * FOLGA_DO_FATOR:.0f} %. Cada linha mostra o nó em que elas mais "
           "se afastam.")


def da_ponta(fator: float | None) -> str:
    return "semirrígida" if fator is None else "engastada" if fator >= 1.0 else "rotulada" if fator <= 0.0 else f"semirrígida, {100 * fator:.0f} %"


def _rigidez(p: rep.Passo) -> str:
    if not p.classe:
        return "não se mede" if p.motivo != rp.SEM_MOMENTO else "sem momento" if p.momento < SEM_ESFORCO else "momento pequeno"
    return "não gira" if p.sj >= SEM_GIRO else f"{un.formatar_grandeza(p.sj, 'momento', 0, com_unidade=True)}/rad"


class JanelaRepetirRigidez(QDialog):
    def __init__(self, controle, ids, r: rep.Repeticao, no_modelo: bool, pai=None) -> None:
        super().__init__(pai)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setObjectName("janelaRepetirRigidez")
        self.setWindowTitle("Repetir até a rigidez estabilizar")
        self.setModal(True)
        self.resize(980, 560)
        aplicar_estilo(self, so_folha=True)
        self.controle, self.ids = controle, ids
        self.estado = QLabel(wordWrap=True, objectName="estadoDaRepeticao")
        self.detalhes = QLabel(wordWrap=True)
        self.tabela = t = QTreeWidget(alternatingRowColors=True, uniformRowHeights=True)
        t.setHeaderLabels(COLUNAS)
        t.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        t.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        legenda = QLabel(LEGENDA, wordWrap=True)
        pintar(legenda, lambda: f"color:{CORES.texto_secundario};")
        self.limite = QSpinBox(minimum=1, maximum=30, value=rep.LIMITE)
        self.limite.setToolTip("Depois deste número de repetições o programa para, mesmo que a rigidez ainda mude")
        self.repetir_bt = QPushButton("Repetir de novo")
        self.repetir_bt.setToolTip("Começa outra vez, do modelo como está agora")
        self.repetir_bt.clicked.connect(self.repetir)
        self.usar_bt = QPushButton("Usar a última repetição")
        self.usar_bt.setToolTip("Leva ao modelo a rigidez, os esforços e os resultados da última repetição, mesmo sem ter estabilizado. Os avisos continuam")
        self.usar_bt.clicked.connect(self.usar)
        self.fechar_bt = botao_principal("Fechar")
        self.fechar_bt.clicked.connect(self.close)
        pe = QHBoxLayout()
        for w in (QLabel("Limite de repetições"), self.limite, self.repetir_bt):
            pe.addWidget(w)
        pe.addStretch(1)
        pe.addWidget(self.usar_bt)
        pe.addWidget(self.fechar_bt)
        coluna = QVBoxLayout()
        coluna.setContentsMargins(12, 10, 12, 10)
        coluna.setSpacing(8)
        for w in (self.estado, self.detalhes):
            coluna.addWidget(w)
        coluna.addWidget(t, 1)
        coluna.addWidget(legenda)
        coluna.addLayout(pe)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(CabecalhoFerramenta("Repetir até a rigidez estabilizar", "Esforços do pórtico e cálculo das ligações, até a rigidez das pontas parar de mudar"))
        raiz.addLayout(coluna, 1)
        self.mostrar(r, no_modelo)

    def mostrar(self, r: rep.Repeticao, no_modelo: bool) -> None:
        """`no_modelo`: se a última repetição já está nele."""
        self.r = r
        cor = "verde_ok" if r.estavel else "ambar"
        pintar(self.estado, lambda: f"color:{getattr(CORES, cor)}; font-weight:700; font-size:12pt;")
        self.estado.setText(f"{'✓' if r.estavel else '⚠'} {rep.titulo(r)}")
        onde = "" if no_modelo and r.estavel else "A última repetição foi levada ao modelo." if no_modelo else "O modelo não mudou." if r.diferenca is not None else ""
        self.detalhes.setText("\n".join(q for q in (*rep.explicacao(r), onde) if q))
        self.detalhes.setVisible(bool(self.detalhes.text()))
        self.usar_bt.setVisible(not no_modelo and r.diferenca is not None)
        t = self.tabela
        t.clear()
        por_ligacao: dict[str, list[rep.Passo]] = {}
        for p in r.passos:
            por_ligacao.setdefault(p.ligacao, []).append(p)
        for passos in por_ligacao.values():
            pai = QTreeWidgetItem([passos[-1].nome])
            fonte = pai.font(0)
            fonte.setBold(True)
            pai.setFont(0, fonte)
            t.addTopLevelItem(pai)
            for p in passos:
                item = QTreeWidgetItem([f"{p.vez}ª, {p.onde}", da_ponta(p.usado), da_ponta(p.fator) if p.classe else "", _rigidez(p),
                                        un.formatar_grandeza(p.momento, "momento", 2, com_unidade=True), f"{100 * p.uso:.0f} %"])
                if p.classe:
                    item.setForeground(2, QBrush(QColor(CORES.ambar if p.diverge else CORES.verde_ok)))
                if not p.ok:
                    item.setForeground(5, QBrush(QColor(CORES.vermelho)))
                pai.addChild(item)
            pai.setExpanded(True)
        for c in range(len(COLUNAS) - 1):
            t.resizeColumnToContents(c)
        t.header().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)

    def repetir(self) -> None:
        feita = self.controle.calcular_repeticao(self.ids, self.limite.value(), self)
        if feita is not None:
            self.mostrar(*feita)

    def usar(self) -> None:
        if self.controle.executar(self.r.diferenca):
            self.mostrar(self.r, no_modelo=True)
