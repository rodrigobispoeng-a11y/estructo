"""P.17f: dados do furo de sondagem (NSPT e camadas do boletim) e o perfil do solo entre sondagens.

`JanelaDadosSondagem` abre pelo botão «Dados do furo…» do painel da sondagem: duas tabelas (NSPT por metro e camadas),
o NA e o furo seco; «Ler laudo em PDF…» usa o leitor do FundaCalc (porte no SapataCalc, `sondagem.ler_laudo`) e põe o
furo lido nas tabelas para conferir antes do OK. A janela só monta os campos: quem aplica é o painel, pelo comando de
domínio `alterar` (uma ação só no Ctrl+Z).

`JanelaPerfilSolo` desenha o perfil de `sondagens.perfil`: cada furo uma coluna com as camadas (cor pelo tipo), o NSPT
ao lado e o NA; as fronteiras ligadas entre furos vizinhos (interpretação, D-457). Só leitura.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QGraphicsScene, QGraphicsView, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from estructo.modelo import sondagens as sg
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.janelas.grafico_furo import GraficoFuro
from estructo_ui.tema import CORES

SEM_TIPO = "(não classificado)"


def _numero(texto: str) -> float | None:
    texto = (texto or "").strip().replace(",", ".")
    if not texto:
        return None
    return float(texto)


def _txt(v) -> str:
    return "" if v is None else f"{v:g}".replace(".", ",")


class JanelaDadosSondagem(QDialog):
    """`campos()` devolve {nspt, camadas, nivel_agua, seco, fonte} (cópias; a sondagem não muda aqui)."""

    def __init__(self, sondagem: sg.Sondagem, pai: QWidget | None = None, ler_arquivo=None,
                 cota_planta: float = 0.0) -> None:
        super().__init__(pai)
        self.setObjectName("janelaDadosSondagem")
        self.setWindowTitle(f"Dados do furo — {sondagem.nome}")
        self.resize(1280, 860)
        self.sondagem = sondagem
        self.cota_planta = float(cota_planta)
        self._ler_arquivo = ler_arquivo                # os testes trocam o diálogo de arquivo
        self._inicial = self._dos(sondagem)
        coluna = QVBoxLayout(self)
        meio = QHBoxLayout()
        graf = QVBoxLayout()
        dica = QLabel("Arraste os pontos da curva para mudar o NSPT; clique na faixa da curva para criar a leitura do "
                      "metro e use o botão direito para apagar. Arraste as fronteiras das camadas e o NA na coluna do "
                      "solo.")
        dica.setWordWrap(True)
        dica.setStyleSheet(f"color:{CORES.texto_secundario};")
        graf.addWidget(dica)
        self.grafico = GraficoFuro(self)
        self.grafico.nsptDefinido.connect(self.definir_nspt)
        self.grafico.nsptRemovido.connect(self.remover_nspt)
        self.grafico.fronteiraMovida.connect(self.mover_fronteira)
        self.grafico.naMovido.connect(self.mover_na)
        graf.addWidget(self.grafico, 1)
        meio.addLayout(graf, 4)
        dir_ = QVBoxLayout()
        dir_.addWidget(QLabel("NSPT por metro (profundidade z em m, N nos 30 cm finais; vazio = sem leitura)"))
        self.tabela_nspt = QTableWidget(0, 2)
        self.tabela_nspt.setObjectName("tabelaNspt")
        self.tabela_nspt.setHorizontalHeaderLabels(("z (m)", "NSPT"))
        self.tabela_nspt.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        dir_.addWidget(self.tabela_nspt, 1)
        b1 = QHBoxLayout()
        for texto, func in (("Adicionar metro", self.adicionar_leitura), ("Remover", self._remover_leitura)):
            b = QPushButton(texto)
            b.clicked.connect(lambda *_, f=func: f())
            b1.addWidget(b)
        dir_.addLayout(b1)
        dir_.addWidget(QLabel("Camadas (topo e base em m de profundidade, contíguas, de cima para baixo)"))
        self.tabela_camadas = QTableWidget(0, 4)
        self.tabela_camadas.setObjectName("tabelaCamadasSolo")
        self.tabela_camadas.setHorizontalHeaderLabels(("Topo (m)", "Base (m)", "Descrição", "Tipo"))
        self.tabela_camadas.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        dir_.addWidget(self.tabela_camadas, 1)
        b2 = QHBoxLayout()
        for texto, func in (("Adicionar camada", self.adicionar_camada), ("Remover", self._remover_camada)):
            b = QPushButton(texto)
            b.clicked.connect(lambda *_, f=func: f())
            b2.addWidget(b)
        dir_.addLayout(b2)
        meio.addLayout(dir_, 5)
        coluna.addLayout(meio, 1)
        linha_na = QHBoxLayout()
        linha_na.addWidget(QLabel("NA (profundidade, m):"))
        self.na = QLineEdit()
        self.na.setObjectName("nivelAguaSondagem")
        self.na.setPlaceholderText("não encontrado")
        linha_na.addWidget(self.na)
        self.seco = QCheckBox("Furo seco (o boletim declara)")
        linha_na.addWidget(self.seco)
        linha_na.addWidget(QLabel("Fonte:"))
        self.fonte = QLineEdit()
        linha_na.addWidget(self.fonte, 2)
        self.botao_laudo = QPushButton("Ler laudo em PDF…")
        self.botao_laudo.setObjectName("lerLaudo")
        self.botao_laudo.clicked.connect(lambda *_: self.ler_laudo())
        linha_na.addWidget(self.botao_laudo)
        coluna.addLayout(linha_na)
        self.erros = QLabel()
        self.erros.setObjectName("errosSondagem")
        self.erros.setStyleSheet(f"color:{CORES.vermelho};")
        self.erros.setWordWrap(True)
        coluna.addWidget(self.erros)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self._ok)
        self.barra.cancelar.connect(self.reject)
        self._preencher(self._inicial)
        for t in (self.tabela_nspt, self.tabela_camadas):
            t.itemChanged.connect(lambda *_: self._atualizar())
        self.na.textChanged.connect(lambda *_: self._atualizar())
        self.seco.toggled.connect(lambda *_: self._atualizar())
        self._atualizar()

    # --- API ---------------------------------------------------------------------------
    @staticmethod
    def _dos(s: sg.Sondagem) -> dict:
        return {"nspt": [tuple(x) for x in s.nspt], "camadas": copy.deepcopy(list(s.camadas)),
                "nivel_agua": s.nivel_agua, "seco": s.seco, "fonte": s.fonte}

    def campos(self) -> dict:
        nspt = []
        for i in range(self.tabela_nspt.rowCount()):
            z = _numero(self._texto(self.tabela_nspt, i, 0))
            nspt.append((z, _numero(self._texto(self.tabela_nspt, i, 1))))
        camadas = []
        for i in range(self.tabela_camadas.rowCount()):
            tipo = self.tabela_camadas.cellWidget(i, 3).currentText()
            camadas.append(sg.CamadaSolo(_numero(self._texto(self.tabela_camadas, i, 0)),
                                         _numero(self._texto(self.tabela_camadas, i, 1)),
                                         self._texto(self.tabela_camadas, i, 2).strip(),
                                         None if tipo == SEM_TIPO else tipo))
        return {"nspt": nspt, "camadas": camadas, "nivel_agua": _numero(self.na.text()),
                "seco": self.seco.isChecked(), "fonte": self.fonte.text().strip()}

    def alterado(self) -> bool:
        try:
            return self.campos() != self._inicial
        except ValueError:
            return True

    def adicionar_leitura(self, z: float | None = None, n: float | None = None) -> None:
        if z is None:
            ultimo = _numero(self._texto(self.tabela_nspt, self.tabela_nspt.rowCount() - 1, 0)) \
                if self.tabela_nspt.rowCount() else 0.0
            z = (ultimo or 0.0) + 1.0
        i = self.tabela_nspt.rowCount()
        antes = self.tabela_nspt.blockSignals(True)     # a linha só vale montada
        self.tabela_nspt.insertRow(i)
        self.tabela_nspt.setItem(i, 0, QTableWidgetItem(_txt(z)))
        self.tabela_nspt.setItem(i, 1, QTableWidgetItem(_txt(n)))
        self.tabela_nspt.blockSignals(antes)
        if not antes and hasattr(self, "barra"):
            self._atualizar()

    def adicionar_camada(self, c: sg.CamadaSolo | None = None) -> None:
        if c is None:
            topo = _numero(self._texto(self.tabela_camadas, self.tabela_camadas.rowCount() - 1, 1)) \
                if self.tabela_camadas.rowCount() else 0.0
            c = sg.CamadaSolo(topo or 0.0, (topo or 0.0) + 1.0)
        i = self.tabela_camadas.rowCount()
        antes = self.tabela_camadas.blockSignals(True)  # a linha só vale montada
        self.tabela_camadas.insertRow(i)
        tipo = QComboBox()
        tipo.addItems([SEM_TIPO, *sg.TIPOS_CAMADA])
        tipo.setCurrentText(c.tipo or SEM_TIPO)
        tipo.currentTextChanged.connect(lambda *_: self._atualizar())
        self.tabela_camadas.setCellWidget(i, 3, tipo)
        for col, v in ((0, _txt(c.topo)), (1, _txt(c.base)), (2, c.descricao)):
            self.tabela_camadas.setItem(i, col, QTableWidgetItem(v))
        self.tabela_camadas.blockSignals(antes)
        if not antes and hasattr(self, "barra"):
            self._atualizar()

    # --- entrada gráfica (o gráfico pede; as tabelas guardam) ----------------------------------------------------
    def _linhas_nspt(self) -> list[tuple[float | None, str]]:
        return [(_numero(self._texto(self.tabela_nspt, i, 0)), self._texto(self.tabela_nspt, i, 1))
                for i in range(self.tabela_nspt.rowCount())]

    def definir_nspt(self, z: float, n: float | None) -> None:
        """N do metro z (cria a leitura na ordem das profundidades se ainda não existe)."""
        t = self.tabela_nspt
        try:
            linhas = self._linhas_nspt()
        except ValueError:
            return
        i = next((k for k, (zz, _n) in enumerate(linhas) if zz is not None and abs(zz - z) < 1e-6), None)
        antes = t.blockSignals(True)
        if i is None:
            i = next((k for k, (zz, _n) in enumerate(linhas) if zz is not None and zz > z), len(linhas))
            t.insertRow(i)
            t.setItem(i, 0, QTableWidgetItem(_txt(z)))
            t.setItem(i, 1, QTableWidgetItem(""))
        t.item(i, 1).setText(_txt(n))
        t.blockSignals(antes)
        t.setCurrentCell(i, 1)
        self._atualizar()

    def remover_nspt(self, z: float) -> None:
        try:
            linhas = self._linhas_nspt()
        except ValueError:
            return
        i = next((k for k, (zz, _n) in enumerate(linhas) if zz is not None and abs(zz - z) < 1e-6), None)
        if i is not None:
            self.tabela_nspt.removeRow(i)
            self._atualizar()

    def mover_fronteira(self, k: int, prof: float) -> None:
        """Fronteira k (1 = base da 1ª camada e topo da 2ª…; a última é a base da última camada), entre os vizinhos
        com 0,05 m de folga."""
        t = self.tabela_camadas
        try:
            topos = [_numero(self._texto(t, i, 0)) for i in range(t.rowCount())]
            bases = [_numero(self._texto(t, i, 1)) for i in range(t.rowCount())]
        except ValueError:
            return
        if not 1 <= k <= t.rowCount() or topos[k - 1] is None:
            return
        minimo = topos[k - 1] + 0.05
        maximo = bases[k] - 0.05 if k < t.rowCount() and bases[k] is not None else 1e9
        prof = round(min(max(prof, minimo), maximo), 2)
        antes = t.blockSignals(True)
        t.item(k - 1, 1).setText(_txt(prof))
        if k < t.rowCount():
            t.item(k, 0).setText(_txt(prof))
        t.blockSignals(antes)
        self._atualizar()

    def mover_na(self, prof: float) -> None:
        self.seco.setChecked(False)
        self.na.setText(_txt(round(max(prof, 0.0), 2)))

    def ler_laudo(self, caminho: str | None = None) -> bool:
        """O primeiro furo lido do PDF vai para as tabelas (a conferir antes do OK)."""
        from estructo.fundacoes.sapatas.sapatacalc import sondagem as leitor
        if caminho is None:
            caminho = (self._ler_arquivo or (lambda: QFileDialog.getOpenFileName(
                self, "Laudo de sondagem SPT", "", "PDF (*.pdf)")[0]))()
        if not caminho:
            return False
        try:
            with open(caminho, "rb") as f:
                furos = leitor.ler_laudo(f.read())
        except Exception as erro:                       # noqa: BLE001 (PDF ilegível: a mensagem vai à tela)
            self.erros.setText(f"Não foi possível ler o laudo: {erro}")
            return False
        if not furos:
            self.erros.setText("Nenhum furo encontrado no laudo.")
            return False
        dados = sg.do_laudo(furos[0], self.sondagem.nome)
        self._preencher(dados)
        self._atualizar()
        return True

    # --- interno -----------------------------------------------------------------------
    @staticmethod
    def _texto(t: QTableWidget, i: int, j: int) -> str:
        item = t.item(i, j) if i >= 0 else None
        return item.text() if item is not None else ""

    def _preencher(self, d: dict) -> None:
        for t in (self.tabela_nspt, self.tabela_camadas):
            t.blockSignals(True)
            t.setRowCount(0)
        for z, n in d["nspt"]:
            self.adicionar_leitura(z, n)
        for c in d["camadas"]:
            self.adicionar_camada(c)
        for t in (self.tabela_nspt, self.tabela_camadas):
            t.blockSignals(False)
        self.na.setText(_txt(d["nivel_agua"]))
        self.seco.setChecked(bool(d["seco"]))
        self.fonte.setText(d.get("fonte", ""))

    def _remover_leitura(self) -> None:
        i = self.tabela_nspt.currentRow() if self.tabela_nspt.currentRow() >= 0 else self.tabela_nspt.rowCount() - 1
        if i >= 0:
            self.tabela_nspt.removeRow(i)
            self._atualizar()

    def _remover_camada(self) -> None:
        t = self.tabela_camadas
        i = t.currentRow() if t.currentRow() >= 0 else t.rowCount() - 1
        if i >= 0:
            t.removeRow(i)
            self._atualizar()

    def _erros(self) -> list[str]:
        try:
            campos = self.campos()
        except ValueError:
            return ["Números com vírgula ou ponto (ex.: 1,45)."]
        if any(z is None for z, _n in campos["nspt"]) or any(c.topo is None or c.base is None
                                                             for c in campos["camadas"]):
            return ["Preencha a profundidade de cada leitura e o topo e a base de cada camada."]
        teste = copy.deepcopy(self.sondagem)
        for k, v in campos.items():
            setattr(teste, k, v)
        return [p.mensagem for p in sg.validar_sondagem(teste, "sondagem")]

    def _atualizar(self) -> None:
        erros = self._erros()
        self.erros.setText("\n".join(erros))
        self.barra.botao_aplicar.setEnabled(not erros)
        self.barra.motivo.setText("" if erros or self.alterado() else "Nada alterado")
        try:
            campos = self.campos()
        except ValueError:
            campos = None
        self.grafico.desenhar(campos, sg.cota_da_boca(self.sondagem, self.cota_planta))

    def _ok(self) -> None:
        if not self._erros():
            self.accept()


# ------------------------------------------------------------------------------------------------- perfil do solo

# cor de cada família de solo no perfil (só tela; tons neutros e claros, o texto em cima continua legível)
CORES_SOLO = {"Areia": "#E8D9A8", "Silte": "#D9C7B0", "Argila": "#C7B3A0", "Rocha": "#B0B0B0"}
ESCALA_PERFIL = 40.0          # px por m na horizontal e na vertical (desenho sem distorção)
LARGURA_COLUNA = 0.8          # m de desenho por coluna de furo


def _cor_do_tipo(tipo: str | None) -> str:
    for chave, cor in CORES_SOLO.items():
        if tipo and tipo.startswith(chave):
            return cor
    return "#EEEEEE"


class JanelaPerfilSolo(QDialog):
    """O perfil do solo das sondagens escolhidas (só leitura). `cena` guarda os itens (os testes leem)."""

    def __init__(self, dados_perfil: dict, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaPerfilSolo")
        self.setWindowTitle("Perfil do solo")
        self.resize(1100, 700)
        self.dados = dados_perfil
        coluna = QVBoxLayout(self)
        nota = QLabel("Fronteiras ligadas furo a furo na ordem das camadas: interpretação a conferir pelo engenheiro "
                      "(D-457). Distâncias ao longo da linha do primeiro ao último furo.")
        nota.setWordWrap(True)
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.cena = QGraphicsScene(self)
        self.vista = QGraphicsView(self.cena)
        self.vista.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.vista.setBackgroundBrush(QBrush(QColor("#FFFFFF")))
        coluna.addWidget(self.vista, 1)
        self._desenhar()

    def resizeEvent(self, evento) -> None:              # o perfil inteiro à vista quando a janela muda
        super().resizeEvent(evento)
        self.vista.fitInView(self.cena.itemsBoundingRect().adjusted(-40, -40, 40, 40),
                             Qt.AspectRatioMode.KeepAspectRatio)

    def _desenhar(self) -> None:
        k = ESCALA_PERFIL
        colunas = self.dados["colunas"]
        caneta = QPen(QColor("#000000"), 1.0)
        fonte = QFont("Romans")
        fonte.setPointSizeF(8)

        def ponto(dist, cota):
            return dist * k, -cota * k
        meia = LARGURA_COLUNA / 2
        for i, c in enumerate(colunas):
            for topo, base, descricao, tipo in c.camadas:
                x0, y0 = ponto(c.distancia - meia, topo)
                x1, y1 = ponto(c.distancia + meia, base)
                ret = self.cena.addRect(x0, y0, x1 - x0, y1 - y0, caneta, QBrush(QColor(_cor_do_tipo(tipo))))
                ret.setData(0, "camada")
                ret.setToolTip(f"{descricao or tipo or ''}")
            x, y = ponto(c.distancia, c.cota_boca)
            nome = self.cena.addSimpleText(f"{c.nome}  {c.cota_boca:.2f}".replace(".", ","), fonte)
            nome.setPos(x - meia * k, y - 22)
            nome.setData(0, "nome")
            for cota, n in c.nspt:
                if n is None:
                    continue
                tx = self.cena.addSimpleText(f"{n:g}", fonte)
                xp, yp = ponto(c.distancia + meia, cota)
                tx.setPos(xp + 3, yp - 7)
                tx.setData(0, "nspt")
            if c.cota_na is not None:
                xa, ya = ponto(c.distancia - meia - 0.3, c.cota_na)
                xb, _ = ponto(c.distancia + meia + 0.3, c.cota_na)
                linha = self.cena.addLine(xa, ya, xb, ya, QPen(QColor("#1F5BB5"), 1.5))
                linha.setData(0, "na")
        tracejada = QPen(QColor("#555555"), 1.0, Qt.PenStyle.DashLine)
        meia_k = meia
        for (i, c1), (j, c2) in self.dados["ligacoes"]:
            xa, ya = ponto(colunas[i].distancia + meia_k, c1)
            xb, yb = ponto(colunas[j].distancia - meia_k, c2)
            self.cena.addLine(xa, ya, xb, yb, tracejada).setData(0, "ligacao")
        for (i, c1), (j, c2) in self.dados.get("ligacoes_na", ()):
            xa, ya = ponto(colunas[i].distancia + meia_k, c1)
            xb, yb = ponto(colunas[j].distancia - meia_k, c2)
            self.cena.addLine(xa, ya, xb, yb, QPen(QColor("#1F5BB5"), 1.0, Qt.PenStyle.DashLine)).setData(0, "na")
        self.vista.fitInView(self.cena.itemsBoundingRect().adjusted(-40, -40, 40, 40),
                             Qt.AspectRatioMode.KeepAspectRatio)
