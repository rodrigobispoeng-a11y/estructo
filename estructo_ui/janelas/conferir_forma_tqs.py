"""T.4d: «TQS › Conferir a fôrma», a planta de fôrmas do edifício importado × a fôrma do TQS (`FOR<nnnn>.DXF`).

Em cima, a pasta do edifício do TQS. À esquerda, uma linha por planta com o que foi conferido (pilares, vigas, lajes,
sapatas, cotas) e quantas diferenças saíram; à direita, as diferenças da planta escolhida e as notas da conferência.
Dois cliques numa diferença levam a planta ao pavimento e selecionam o elemento (ou apontam o ponto da cota). O cálculo
é do domínio (`estructo.tqs.formas_dxf.conferir_edificio`); a janela só mostra e a pasta do TQS só é lida.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

COLUNAS_PLANTAS = ("Planta", "Fôrma do TQS", "Pilares", "Vigas", "Lajes", "Sapatas", "Cotas", "Diferenças")
CONTAGENS = ("pilares", "vigas", "lajes", "sapatas", "cotas")
COLUNAS_DIFERENCAS = ("Tipo", "Elemento", "Diferença")
COR_CONFERE = QColor(39, 174, 96)
COR_DIFERE = QColor(231, 76, 60)
# Tolerância de posição provisória: D-798 (o código da dúvida não vai para o texto da tela).
NOTA = ("A fôrma do Estructo é a do edifício importado (ocorrência 1 da planta), nas mesmas coordenadas do TQS. "
        "Tolerância de posição provisória de 1 mm. Cota: os dois pontos medidos pelo TQS precisam cair numa "
        "face, centro de pilar ou eixo do Estructo. Nada é gravado na pasta do TQS.")


def _item(texto: str, cor: QColor | None = None, alinhar_direita: bool = False) -> QTableWidgetItem:
    it = QTableWidgetItem(texto)
    if cor is not None:
        it.setForeground(cor)
    if alinhar_direita:
        it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return it


class JanelaConferirForma(QDialog):
    """`conferir(pasta)` devolve (plantas conferidas, avisos) e `ir_para(pav_id, diferenca)` mostra uma diferença."""

    def __init__(self, conferir, pasta_inicial: str = "", ir_para=None, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaConferirFormaTqs")
        self.setWindowTitle("Conferir a fôrma com a do TQS")
        self._conferir = conferir
        self._ir_para = ir_para
        self.plantas: list = []
        self.avisos: list[str] = []
        coluna = QVBoxLayout(self)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Pasta do edifício no TQS:"))
        self.pasta = QLineEdit(pasta_inicial)
        self.pasta.setObjectName("conferirFormaPasta")
        linha.addWidget(self.pasta, 1)
        procurar = QPushButton("Procurar…")
        procurar.clicked.connect(self._procurar)
        linha.addWidget(procurar)
        self.botao = QPushButton("Conferir")
        self.botao.setObjectName("conferirFormaBotao")
        self.botao.clicked.connect(self.executar)
        linha.addWidget(self.botao)
        coluna.addLayout(linha)
        self.resumo = QLabel("")
        self.resumo.setObjectName("conferirFormaResumo")
        coluna.addWidget(self.resumo)
        divisor = QSplitter(Qt.Orientation.Horizontal)
        self.tabela_plantas = QTableWidget(0, len(COLUNAS_PLANTAS))
        self.tabela_plantas.setObjectName("conferirFormaPlantas")
        self.tabela_plantas.setHorizontalHeaderLabels(COLUNAS_PLANTAS)
        self.tabela_plantas.verticalHeader().setVisible(False)
        self.tabela_plantas.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_plantas.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela_plantas.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabela_plantas.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela_plantas.itemSelectionChanged.connect(self._mostrar_planta)
        divisor.addWidget(self.tabela_plantas)
        direita = QWidget()
        cd = QVBoxLayout(direita)
        cd.setContentsMargins(0, 0, 0, 0)
        self.tabela = QTableWidget(0, len(COLUNAS_DIFERENCAS))
        self.tabela.setObjectName("conferirFormaDiferencas")
        self.tabela.setHorizontalHeaderLabels(COLUNAS_DIFERENCAS)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.setWordWrap(True)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tabela.cellDoubleClicked.connect(self._ir)
        cd.addWidget(self.tabela, 1)
        self.notas = QLabel("")
        self.notas.setObjectName("conferirFormaNotas")
        self.notas.setWordWrap(True)
        cd.addWidget(self.notas)
        divisor.addWidget(direita)
        divisor.setSizes([560, 640])
        coluna.addWidget(divisor, 1)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        coluna.addWidget(nota)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        copiar = QPushButton("Copiar relatório")
        copiar.setObjectName("conferirFormaCopiar")
        copiar.clicked.connect(self.copiar)
        botoes.addButton(copiar, QDialogButtonBox.ButtonRole.ActionRole)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self.resize(1240, 640)

    def _procurar(self) -> None:
        pasta = QFileDialog.getExistingDirectory(self, "Pasta do edifício no TQS", self.pasta.text())
        if pasta:
            self.pasta.setText(pasta)
            self.executar()

    def executar(self) -> bool:
        try:
            self.plantas, self.avisos = self._conferir(self.pasta.text().strip())
        except (OSError, ValueError) as erro:
            self.plantas, self.avisos = [], []
            self.resumo.setText(f"Não conferido: {erro}")
            self._preencher()
            return False
        self._preencher()
        return True

    def _preencher(self) -> None:
        t = self.tabela_plantas
        t.setRowCount(len(self.plantas))
        total = conferidas = 0
        for k, p in enumerate(self.plantas):
            c = p.conferencia
            t.setItem(k, 0, _item(p.planta))
            t.setItem(k, 1, _item(p.arquivo or "—"))
            for j, chave in enumerate(CONTAGENS, start=2):
                n = c.conferidos.get(chave, 0) if c is not None else 0
                t.setItem(k, j, _item(str(n) if c is not None and n else "—", alinhar_direita=True))
            if c is None:
                t.setItem(k, 7, _item("não conferida", QColor(128, 128, 128)))
                continue
            conferidas += 1
            n = len(c.diferencas)
            total += n
            t.setItem(k, 7, _item("confere" if n == 0 else f"{n}", COR_CONFERE if n == 0 else COR_DIFERE,
                                  alinhar_direita=n > 0))
        partes = [f"{conferidas} de {len(self.plantas)} planta(s) com fôrma do TQS conferidas",
                  "sem diferenças" if total == 0 else f"{total} diferença(s)"]
        if self.avisos:
            partes.append("; ".join(self.avisos))
        if self.plantas:
            self.resumo.setText("; ".join(partes))
        primeira = next((k for k, p in enumerate(self.plantas) if p.conferencia is not None and p.conferencia.diferencas),
                        next((k for k, p in enumerate(self.plantas) if p.conferencia is not None), 0))
        if self.plantas:
            t.selectRow(primeira)
        self._mostrar_planta()

    def planta_escolhida(self):
        linhas = self.tabela_plantas.selectionModel().selectedRows() if self.tabela_plantas.selectionModel() else []
        k = linhas[0].row() if linhas else -1
        return self.plantas[k] if 0 <= k < len(self.plantas) else None

    def _mostrar_planta(self) -> None:
        p = self.planta_escolhida()
        difs = p.conferencia.diferencas if p is not None and p.conferencia is not None else []
        self.tabela.setRowCount(len(difs))
        for k, d in enumerate(difs):
            self.tabela.setItem(k, 0, _item(d.tipo))
            self.tabela.setItem(k, 1, _item(d.elemento or "—"))
            self.tabela.setItem(k, 2, _item(d.mensagem))
        self.tabela.resizeRowsToContents()
        if p is None:
            self.notas.setText("")
        elif p.conferencia is None:
            self.notas.setText(p.erro)
        else:
            notas = list(p.conferencia.notas)
            if not difs:
                notas.insert(0, f"{p.planta}: a fôrma do Estructo confere com a {p.arquivo} do TQS.")
            self.notas.setText("\n".join(f"• {n}" for n in notas))

    def _ir(self, linha: int, _coluna: int) -> None:
        p = self.planta_escolhida()
        if p is None or p.conferencia is None or self._ir_para is None:
            return
        difs = p.conferencia.diferencas
        if 0 <= linha < len(difs):
            self._ir_para(p.pavimento_id, difs[linha])

    def texto(self) -> str:
        """O relatório inteiro (todas as plantas), separado por tabulação, para colar numa planilha."""
        linhas = ["\t".join(COLUNAS_PLANTAS)]
        for p in self.plantas:
            c = p.conferencia
            linhas.append("\t".join([p.planta, p.arquivo or "-"]
                                    + [str(c.conferidos.get(x, 0)) if c else "-" for x in CONTAGENS]
                                    + [str(len(c.diferencas)) if c else p.erro]))
        for p in self.plantas:
            if p.conferencia is None:
                continue
            for d in p.conferencia.diferencas:
                linhas.append("\t".join([p.planta, d.tipo, d.elemento or "-", d.mensagem]))
            for n in p.conferencia.notas:
                linhas.append("\t".join([p.planta, "nota", "-", n]))
        return "\n".join(linhas)

    def copiar(self) -> None:
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.texto())
