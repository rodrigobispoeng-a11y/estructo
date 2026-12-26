"""T.12a (pedido do Eng. Rodrigo em 26/11/2026): «TQS › Comparar resultados», vigas do TQS × do Estructo.

A janela escolhe a pasta do edifício do TQS e a planta (as que têm `VIGAS\\VGESFS.LST`), o pavimento do Estructo e
mostra, por viga: a tabela das grandezas (TQS, Estructo, diferença, situação pelas tolerâncias v1), as envoltórias de
Mk e Vk sobrepostas e o quadro das hipóteses dos dois programas. O cálculo da comparação é do domínio
(`estructo.tqs.comparar_vigas`); a janela só mostra. A pasta do TQS só é lida.
"""
from __future__ import annotations

import csv

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from estructo.tqs import comparar_vigas as cv
from estructo.tqs import comparar_cargas as cc
from estructo.tqs import comparar_fundacoes as cf
from estructo.tqs import resultados_pilares as rp

COLUNAS = ("Vão", "Grupo", "Grandeza", "Unid.", "TQS", "Estructo", "Δ", "Δ %", "Situação", "Critério")
COR_TQS = QColor("#e67e22")        # TQS: laranja, tracejado
COR_EST = QColor("#2e86de")        # Estructo: azul, contínuo
COR_FORA = QColor(231, 76, 60, 70)
COR_DENTRO = QColor(39, 174, 96, 50)
NOTA = ("O TQS é a referência de comparação, não gabarito. Situação pelas tolerâncias v1 aprovadas "
        "(docs/validacao/TOLERANCIAS.md); diferença que vem de hipótese diferente (aba Hipóteses) não é erro de um dos "
        "lados. Esforços do TQS: envoltória ELU1 ÷ 1,4; do Estructo: envoltória ELU ÷ 1,4.")
NOTA_PILARES = ("O TQS é a referência de comparação, não gabarito. Situação pelas tolerâncias v1 aprovadas "
                "(docs/validacao/TOLERANCIAS.md). N só das cargas verticais, característico: TQS caso 1 do pórtico "
                "(ESPACIAL\\CARPIL.LST) × Estructo PP + Permanente + Variável. Armadura e estribo do TQS-Pilar "
                "(PILAR\\SELEC.LST e LISPIL.LST). Lances de baixo para cima.")
NOTA_FUNDACOES = ("O TQS é a referência de comparação, não gabarito. Situação pelas tolerâncias v1 aprovadas "
                  "(docs/validacao/TOLERANCIAS.md). Blocos: geometria (FUNDAC\\BLOCO.LST) e carga característica do "
                  "pilar no bloco (ESPACIAL\\PORLID.TXT × combinações características do Estructo); armaduras "
                  "informativas (Blévot no TQS, treliça no Estructo).")
NOTA_EQUILIBRIO = ("Soma das reações por caso do pórtico (TOLERANCIAS v1, item 4: 0,1 %): TQS ESPACIAL\\FORnnnn.Lst × "
                   "pórtico do Estructo. Peso Próprio ↔ PP, Cargas permanentes ↔ Permanente, Cargas acidentais ↔ "
                   "Variável, Todas ↔ a soma dos três; vento e outros casos, informativos.")
VIGAS, PILARES, FUNDACOES, EQUILIBRIO = "Vigas", "Pilares", "Fundações", "Equilíbrio"


def _num(x, casas: int = 2) -> str:
    return "" if x is None else f"{x:.{casas}f}".replace(".", ",")


class GraficoEnvoltorias(QWidget):
    """Mk (em cima, positivo para baixo: traciona embaixo) e Vk (embaixo) dos vãos lado a lado; TQS tracejado."""

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("graficoEnvoltoriasTqs")
        self.setMinimumHeight(360)
        self.comparacao: cv.ComparacaoViga | None = None

    def definir(self, comparacao: cv.ComparacaoViga | None) -> None:
        self.comparacao = comparacao
        self.update()

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), self.palette().base())
        c = self.comparacao
        texto = self.palette().text().color()
        if c is None or not c.series:
            p.setPen(texto)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem envoltórias para desenhar")
            return
        r = QRectF(self.rect()).adjusted(70, 28, -16, -16)
        meio = r.top() + r.height() / 2
        quadros = (("Mk (kN·m)", QRectF(r.left(), r.top(), r.width(), r.height() / 2 - 14), True),
                   ("Vk (kN)", QRectF(r.left(), meio + 14, r.width(), r.height() / 2 - 14), False))
        n = len(c.series)
        larg = r.width() / n
        p.setFont(QFont(self.font().family(), 8))
        # legenda
        for k, (rot, cor, tra) in enumerate((("TQS", COR_TQS, True), ("Estructo", COR_EST, False))):
            x0 = r.right() - 220 + k * 110          # legenda no canto direito, fora dos rótulos dos vãos
            pen = QPen(cor, 2, Qt.PenStyle.DashLine if tra else Qt.PenStyle.SolidLine)
            p.setPen(pen)
            p.drawLine(QPointF(x0, 12), QPointF(x0 + 28, 12))
            p.setPen(texto)
            p.drawText(QPointF(x0 + 34, 16), rot)
        for titulo, q, momento in quadros:
            series = []
            for s in c.series:
                if momento:
                    series.append((s.m_min_tqs, s.m_max_tqs, s.m_min_est, s.m_max_est))
                else:
                    series.append((s.v_min_tqs, s.v_max_tqs, s.v_min_est, s.v_max_est))
            vals = [abs(v) for grupo in series for serie in grupo for v in serie] or [1.0]
            escala = (q.height() / 2 - 4) / max(max(vals), 1e-9)
            zero = q.center().y()
            sinal = 1.0 if momento else -1.0      # M positivo para baixo; V positivo para cima
            p.setPen(texto)
            p.drawText(QRectF(0, q.top(), 66, 16), Qt.AlignmentFlag.AlignRight, titulo)
            p.drawText(QRectF(0, q.top() + 14, 66, 14), Qt.AlignmentFlag.AlignRight, _num(max(vals), 1))
            p.setPen(QPen(QColor(128, 128, 128), 1))
            p.drawLine(QPointF(q.left(), zero), QPointF(q.right(), zero))
            for k, (grupo, s) in enumerate(zip(series, c.series)):
                x0 = q.left() + k * larg
                p.setPen(QPen(QColor(128, 128, 128), 1, Qt.PenStyle.DotLine))
                p.drawLine(QPointF(x0, q.top()), QPointF(x0, q.bottom()))
                p.setPen(texto)
                if momento:
                    p.drawText(QRectF(x0, q.top() - 16, larg, 14), Qt.AlignmentFlag.AlignCenter, f"vão {s.vao}")
                for j, serie in enumerate(grupo):
                    if not serie:
                        continue
                    caminho = QPainterPath()
                    for i, v in enumerate(serie):
                        pt = QPointF(x0 + larg * s.fracao[i], zero + sinal * v * escala)
                        caminho.moveTo(pt) if i == 0 else caminho.lineTo(pt)
                    tqs = j < 2
                    p.setPen(QPen(COR_TQS if tqs else COR_EST, 2,
                                  Qt.PenStyle.DashLine if tqs else Qt.PenStyle.SolidLine))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPath(caminho)
            p.setPen(QPen(QColor(128, 128, 128), 1, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(q.right(), q.top()), QPointF(q.right(), q.bottom()))
        p.end()


class JanelaCompararTQS(QDialog):
    """`comparar(pasta, planta, pavimento_id)` → (comparações, avisos) ou ValueError; `pavimentos`: [(id, nome)].
    `comparar_pilares(pasta)` → (comparações, avisos) ou ValueError (T.12c): com ele, a janela ganha a escolha
    Vigas / Pilares; os pilares são do edifício inteiro (sem planta nem pavimento)."""

    def __init__(self, comparar, pavimentos: list[tuple[str, str]], pasta_inicial: str = "",
                 pavimento_atual: str | None = None, pai=None, comparar_pilares=None, comparar_fundacoes=None,
                 comparar_equilibrio=None) -> None:
        super().__init__(pai)
        self.setWindowTitle("Comparar resultados com o TQS")
        self.setObjectName("janelaCompararTqs")
        self.setMinimumSize(1180, 720)
        self._comparar = comparar
        self._comparar_pilares = comparar_pilares
        self._comparar_fundacoes = comparar_fundacoes
        self._comparar_equilibrio = comparar_equilibrio
        self.comparacoes: list[cv.ComparacaoViga] = []
        self.avisos: list[str] = []
        caixa = QVBoxLayout(self)
        linha = QHBoxLayout()
        self.elemento = QComboBox()
        self.elemento.setObjectName("compararTqsElemento")
        self.elemento.addItem(VIGAS)
        if comparar_pilares is not None:
            self.elemento.addItem(PILARES)
        if comparar_fundacoes is not None:
            self.elemento.addItem(FUNDACOES)
        if comparar_equilibrio is not None:
            self.elemento.addItem(EQUILIBRIO)
        self.elemento.currentTextChanged.connect(self._trocar_elemento)
        linha.addWidget(self.elemento)
        self.pasta = QLineEdit(pasta_inicial)
        self.pasta.setObjectName("compararTqsPasta")
        self.pasta.setPlaceholderText(r"C:\TQS\<edifício>")
        self.pasta.editingFinished.connect(self._carregar_plantas)
        procurar = QPushButton("Procurar…")
        procurar.clicked.connect(self._procurar)
        self.planta = QComboBox()
        self.planta.setObjectName("compararTqsPlanta")
        self.planta.setMinimumContentsLength(14)
        self.pavimento = QComboBox()
        self.pavimento.setObjectName("compararTqsPavimento")
        self.pavimento.setMinimumContentsLength(14)
        for pid, nome in pavimentos:
            self.pavimento.addItem(nome, pid)
        if pavimento_atual is not None and self.pavimento.findData(pavimento_atual) >= 0:
            self.pavimento.setCurrentIndex(self.pavimento.findData(pavimento_atual))
        self.botao = QPushButton("Comparar")
        self.botao.setObjectName("compararTqsBotao")
        self.botao.clicked.connect(self.executar)
        linha.addWidget(QLabel("Edifício do TQS"))
        linha.addWidget(self.pasta, 1)
        linha.addWidget(procurar)
        self._rotulo_planta = QLabel("Planta do TQS")
        self._rotulo_pavimento = QLabel("Pavimento do Estructo")
        linha.addWidget(self._rotulo_planta)
        linha.addWidget(self.planta)
        linha.addWidget(self._rotulo_pavimento)
        linha.addWidget(self.pavimento)
        linha.addWidget(self.botao)
        caixa.addLayout(linha)

        divisor = QSplitter(Qt.Orientation.Horizontal)
        self.lista = QListWidget()
        self.lista.setObjectName("compararTqsVigas")
        self.lista.currentRowChanged.connect(self._mostrar_viga)
        divisor.addWidget(self.lista)
        direita = QWidget()
        cd = QVBoxLayout(direita)
        cd.setContentsMargins(0, 0, 0, 0)
        self.resumo = QLabel()
        self.resumo.setObjectName("compararTqsResumo")
        self.resumo.setWordWrap(True)
        cd.addWidget(self.resumo)
        self.so_fora = QCheckBox("Mostrar só o que está fora da tolerância")
        self.so_fora.setObjectName("compararTqsSoFora")
        self.so_fora.toggled.connect(lambda _: self._mostrar_viga(self.lista.currentRow()))
        cd.addWidget(self.so_fora)
        self.abas = QTabWidget()
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("compararTqsValores")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(len(COLUNAS) - 1, QHeaderView.ResizeMode.Stretch)
        self.grafico = GraficoEnvoltorias()
        self.hipoteses = QTableWidget(0, 3)
        self.hipoteses.setObjectName("compararTqsHipoteses")
        self.hipoteses.setHorizontalHeaderLabels(("Hipótese", "TQS", "Estructo"))
        self.hipoteses.verticalHeader().setVisible(False)
        self.hipoteses.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.hipoteses.setWordWrap(True)
        hc = self.hipoteses.horizontalHeader()
        hc.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hc.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hc.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.abas.addTab(self.tabela, "Valores")
        self.abas.addTab(self.grafico, "Envoltórias")
        self.abas.addTab(self.hipoteses, "Hipóteses")
        cd.addWidget(self.abas, 1)
        divisor.addWidget(direita)
        divisor.setStretchFactor(1, 4)
        divisor.setSizes([220, 960])
        caixa.addWidget(divisor, 1)
        self.nota = nota = QLabel(NOTA)
        nota.setWordWrap(True)
        nota.setObjectName("compararTqsNota")
        caixa.addWidget(nota)
        rodape = QHBoxLayout()
        self.exportar = QPushButton("Exportar CSV…")
        self.exportar.setObjectName("compararTqsExportar")
        self.exportar.setEnabled(False)
        self.exportar.clicked.connect(self._exportar)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.accept)
        rodape.addStretch(1)
        rodape.addWidget(self.exportar)
        rodape.addWidget(fechar)
        caixa.addLayout(rodape)
        for sinal in (self.pasta.textChanged, self.planta.currentTextChanged, self.pavimento.currentIndexChanged):
            sinal.connect(self._descartar)
        self._carregar_plantas()

    # --- elemento, pasta e planta -----------------------------------------------------------------------------------
    @property
    def pilares(self) -> bool:
        return self.elemento.currentText() == PILARES

    @property
    def fundacoes(self) -> bool:
        return self.elemento.currentText() == FUNDACOES

    @property
    def equilibrio(self) -> bool:
        return self.elemento.currentText() == EQUILIBRIO

    @property
    def edificio_inteiro(self) -> bool:
        """Pilares e fundações: o edifício inteiro, sem planta nem pavimento."""
        return self.elemento.currentText() != VIGAS

    def _trocar_elemento(self, _texto: str = "") -> None:
        p = self.edificio_inteiro
        for w in (self._rotulo_planta, self.planta, self._rotulo_pavimento, self.pavimento):
            w.setVisible(not p)
        self.abas.setTabEnabled(self.abas.indexOf(self.grafico), not p)
        self.tabela.setHorizontalHeaderLabels(("Lance" if self.pilares else "" if self.fundacoes else "Vão",)
                                              + COLUNAS[1:])
        self.nota.setText(NOTA_PILARES if self.pilares else NOTA_FUNDACOES if self.fundacoes
                          else NOTA_EQUILIBRIO if self.equilibrio else NOTA)
        self._descartar()
        self._carregar_plantas()

    def _descartar(self, *_) -> None:
        """A comparação da tela era de outra pasta, planta ou pavimento: sai, e o CSV não a grava com o nome novo."""
        self.comparacoes, self.avisos = [], []
        self.lista.clear()
        self._mostrar_viga(-1)
        self.resumo.setText("")
        self.exportar.setEnabled(False)

    def _procurar(self) -> None:
        pasta = QFileDialog.getExistingDirectory(self, "Pasta do edifício do TQS", self.pasta.text())
        if pasta:
            self.pasta.setText(pasta)
            self._carregar_plantas()

    def _carregar_plantas(self) -> None:
        if self.edificio_inteiro:
            pasta = self.pasta.text().strip()
            if self.pilares:
                tem = rp.tem_resultados_de_pilares(pasta) if pasta else False
                falta = "Nenhum PILAR\\SELEC.LST nesta pasta: processe os pilares no TQS."
            elif self.equilibrio:
                tem = cc.tem_resultados(pasta) if pasta else False
                falta = "Nenhum ESPACIAL\\FORnnnn.Lst nesta pasta: processe o pórtico espacial no TQS."
            else:
                tem = cf.tem_resultados_de_fundacoes(pasta) if pasta else False
                falta = "Nenhum FUNDAC\\BLOCO.LST nem ESPACIAL\\PORLID.TXT nesta pasta: processe as fundações no TQS."
            self.botao.setEnabled(tem)
            if pasta and not tem:
                self.resumo.setText(falta)
            return
        antes = self.planta.currentText()
        self.planta.blockSignals(True)              # sair do campo da pasta sem mudar nada não descarta a comparação
        self.planta.clear()
        plantas = cv.plantas_com_resultados(self.pasta.text().strip()) if self.pasta.text().strip() else []
        self.planta.addItems(plantas)
        alvo = antes or self.pavimento.currentText()
        k = next((i for i, n in enumerate(plantas) if n.lower() == alvo.lower()), -1)
        if k < 0:
            k = next((i for i, n in enumerate(plantas) if n.lower() == self.pavimento.currentText().lower()), 0)
        if plantas:
            self.planta.setCurrentIndex(k)
        self.planta.blockSignals(False)
        if self.planta.currentText() != antes:
            self._descartar()
        self.botao.setEnabled(bool(plantas))
        if self.pasta.text().strip() and not plantas:
            self.resumo.setText("Nenhuma planta com VIGAS\\VGESFS.LST nesta pasta: processe as vigas no TQS.")

    # --- comparação -------------------------------------------------------------------------------------------------
    def executar(self) -> bool:
        try:
            if self.pilares:
                self.comparacoes, self.avisos = self._comparar_pilares(self.pasta.text().strip())
            elif self.fundacoes:
                self.comparacoes, self.avisos = self._comparar_fundacoes(self.pasta.text().strip())
            elif self.equilibrio:
                self.comparacoes, self.avisos = self._comparar_equilibrio(self.pasta.text().strip())
            else:
                self.comparacoes, self.avisos = self._comparar(self.pasta.text().strip(), self.planta.currentText(),
                                                               self.pavimento.currentData())
        except (OSError, ValueError) as erro:
            self._descartar()
            self.resumo.setText(f"Não foi possível comparar: {erro}")
            return False
        self.lista.blockSignals(True)
        self.lista.clear()
        for c in self.comparacoes:
            if c.dentro + c.fora:
                item = QListWidgetItem(f"{c.nome}   {c.dentro} dentro · {c.fora} fora")
                item.setBackground(QBrush(COR_FORA if c.fora else COR_DENTRO))
            else:
                item = QListWidgetItem(f"{c.nome}   sem comparação")
            if c.avisos:
                item.setToolTip("\n".join(c.avisos))
            self.lista.addItem(item)
        self.lista.blockSignals(False)
        total_fora = sum(c.fora for c in self.comparacoes)
        total = sum(c.fora + c.dentro for c in self.comparacoes)
        self.exportar.setEnabled(bool(self.comparacoes))
        self._total = (total_fora, total)
        if self.comparacoes:
            self.lista.setCurrentRow(0)
        else:
            self._mostrar_viga(-1)
            self.resumo.setText("\n".join(("Nada para comparar.", *self.avisos)))
        return True

    def _mostrar_viga(self, linha: int) -> None:
        c = self.comparacoes[linha] if 0 <= linha < len(self.comparacoes) else None
        self.grafico.definir(c)
        self.tabela.setRowCount(0)
        self.hipoteses.setRowCount(0)
        if c is None:
            return
        fora, total = getattr(self, "_total", (0, 0))
        texto = (f"{c.nome}: {c.dentro} grandeza(s) dentro e {c.fora} fora da tolerância"
                 + (" · sentido da viga invertido em relação ao TQS" if c.invertida else "")
                 + f".  {'Edifício' if self.edificio_inteiro else 'Planta'}: {fora} de {total} fora.")
        if c.avisos:
            texto += "\n" + "\n".join(c.avisos)
        # avisos da planta (origem da envoltória do TQS, vigas só no Estructo...), os de viga já estão acima
        das_vigas = {a for x in self.comparacoes for a in x.avisos}
        planta = [a for a in self.avisos if a not in das_vigas]
        if planta:
            texto += "\n" + "\n".join(planta)
        self.resumo.setText(texto)
        linhas = [x for x in c.linhas if not self.so_fora.isChecked() or x.situacao == cv.FORA]
        self.tabela.setRowCount(len(linhas))
        for i, x in enumerate(linhas):
            tqs = x.texto_tqs if x.tqs is None else _num(x.tqs)
            est = x.texto_estructo if x.estructo is None else _num(x.estructo)
            if x.tqs is not None and x.texto_tqs:
                tqs += f"  {x.texto_tqs}"
            if x.estructo is not None and x.texto_estructo:
                est += f"  {x.texto_estructo}"
            pct = x.diferenca_pct
            valores = ("" if x.vao is None else str(x.vao), x.grupo, x.grandeza, x.unidade, tqs, est,
                       _num(x.diferenca), "" if pct is None else f"{pct:+.1f}".replace(".", ","), x.situacao,
                       x.criterio)
            for k, v in enumerate(valores):
                item = QTableWidgetItem(v)
                if 4 <= k <= 7:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if x.situacao == cv.FORA:
                    item.setBackground(QBrush(COR_FORA))
                elif x.situacao == cv.OK:
                    item.setBackground(QBrush(COR_DENTRO))
                self.tabela.setItem(i, k, item)
        self.hipoteses.setRowCount(len(c.hipoteses))
        for i, h in enumerate(c.hipoteses):
            for k, v in enumerate((h.item, h.tqs, h.estructo)):
                item = QTableWidgetItem(v)
                if not h.iguais and k > 0:
                    item.setBackground(QBrush(QColor(241, 196, 15, 70)))
                self.hipoteses.setItem(i, k, item)
        self.hipoteses.resizeRowsToContents()

    def _exportar(self) -> None:
        nome = self.elemento.currentText().lower() if self.edificio_inteiro else self.planta.currentText()
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar comparação", f"comparacao-tqs-{nome}.csv",
                                                 "CSV (*.csv)")
        if caminho:
            self.gravar_csv(caminho)

    def gravar_csv(self, caminho: str) -> None:
        with open(caminho, "w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f, delimiter=";").writerows(cv.linhas_csv(self.comparacoes,
                                                                 self.elemento.currentText() if self.edificio_inteiro
                                                                 else self.planta.currentText()))
