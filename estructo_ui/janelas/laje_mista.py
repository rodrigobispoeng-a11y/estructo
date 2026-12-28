"""Laje de steel deck (AS.9f): as verificações da fôrma na concretagem e da laje em serviço, e o catálogo do fabricante. A conta fica em
`estructo/aco/laje_mista.py` e os dados em `estructo/modelo/catalogo_steel_deck.py`; aqui só a tela."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from estructo.aco import carga_concentrada_deck as cc
from estructo.aco import laje_mista as lm
from estructo.aco import vibracao_piso as vp
from estructo.modelo import catalogo_steel_deck as ct
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import vigas_mistas as mistas
from estructo.unidades import formatar_numero as num
from estructo_ui.janelas.esquema_3d import cota
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

AREAS = ("Área", "Fôrma", "Laje", "Maior vão", "Escoras por vão", "Concretagem", "Em serviço", "Situação")
ITENS = ("Fase", "Verificação", "Solicitante", "Limite", "Aproveitamento", "Item")
VIGAS = ("Viga", "Perfil", "Pinos", "Distribuição", "Verificação que governa", "Situação")
TABELA = ("Altura da laje (mm)", "Vão (m)", "Sobrecarga (kN/m²)")
SEM_AREA = "Nenhuma laje de steel deck na horizontal neste edifício. Lance por Aço › Steel deck e painéis."
DICAS = {"m": "Do ensaio do fabricante (N.3.1.2). Zero deixa a verificação pela tabela de cargas.", "k": "Pode ser negativo.",
         "gama_sl": "O da norma do ensaio; 1,25 na EN 1994-1-1.", "reacao_externa": "De cálculo, pelo enrugamento da alma. Zero não verifica."}


def _cor(ok: bool, falta: bool = False) -> QColor:
    return QColor(CORES.vermelho if not ok else CORES.ambar if falta else CORES.verde_ok)


def _tabela(colunas, larga: int) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().hide()
    t.setAlternatingRowColors(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(larga, QHeaderView.ResizeMode.Stretch)
    return t


def _so_leitura(t: QTableWidget) -> QTableWidget:
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    return t


def _escrever(t: QTableWidget, linhas, a_direita=(), cor=None) -> None:
    t.setRowCount(len(linhas))
    for i, linha in enumerate(linhas):
        for k, texto in enumerate(linha):
            c = QTableWidgetItem(texto)
            if k in a_direita:
                c.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if cor is not None and (tom := cor(i, k)) is not None:
                c.setForeground(tom)
            t.setItem(i, k, c)


def _valores(x) -> tuple[str, str]:
    """O solicitante e o limite; na frequência, que tem mínimo, a do piso e o mínimo."""
    if x.unidade == "Hz":
        return f"{num(x.limite, 2)} Hz", f"≥ {num(x.solicitante, 2)} Hz"
    casas = 3 if x.unidade == "m/s²" else 2
    return f"{num(x.solicitante, casas)} {x.unidade}".strip(), f"{num(x.limite, casas)} {x.unidade}".strip()


class QuadroSecao(QWidget):
    """A fôrma e o concreto em escala, com as medidas."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(400, 170)
        self.produto, self.variante, self.altura = None, None, 0.0

    def mostrar(self, produto, variante, altura: float) -> None:
        self.produto, self.variante, self.altura = produto, variante, altura
        self.update()

    def paintEvent(self, _ev) -> None:  # noqa: N802
        if self.produto is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pontos = [(x, y) for x, y, _c in self.produto.secao(self.variante)]
        b, h = self.produto.util, max(self.altura, self.produto.altura)
        k = min((self.width() - 130) / b, (self.height() - 70) / h)
        x0, y0 = (self.width() - b * k) / 2, (self.height() + h * k) / 2 - 12

        def q(x, y):
            return QPointF(x0 + x * k, y0 - y * k)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(160, 168, 172, 130))
        p.drawPolygon(QPolygonF([q(*x) for x in pontos] + [q(b, h), q(0, h)]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(CORES.texto), 1.0))
        p.drawRect(QRectF(q(0, h), QPointF(q(b, h).x(), q(b, h).y() + 0.01)))
        p.setPen(QPen(QColor("#28604D"), 2.4))
        p.drawPolyline(QPolygonF([q(*x) for x in pontos]))
        mm = lambda v: num(v * 1000, 0)                       # noqa: E731
        p.setPen(QPen(QColor(CORES.texto), 1.0))
        cota(p, q(0, 0), q(b, 0), QPointF(0, 1), mm(b))
        cota(p, q(b, 0), q(b, h), QPointF(1, 0), mm(h))
        cota(p, q(0, self.produto.altura), q(0, 0), QPointF(-1, 0), mm(self.produto.altura))
        p.end()


class JanelaLajeMista(QDialog):
    """`gravar(catálogo)` guarda no edifício, com desfazer."""

    def __init__(self, projeto, edificio, gravar, pai=None, metalicas=None) -> None:
        super().__init__(pai)
        self.projeto, self.edificio, self.gravar = projeto, edificio, gravar
        self.metalicas = metalicas                              # AS.9g: a verificação dos perfis do último processamento
        self.setObjectName("janelaLajeMista")
        self.setWindowTitle(f"Laje de steel deck: {edificio.nome}")
        self.resize(1060, 760)
        coluna = QVBoxLayout(self)
        self.abas = QTabWidget()
        self.abas.addTab(self._montar_verificacao(), "Verificação")
        self.abas.addTab(self._montar_vigas(), "Vigas mistas")
        self.abas.addTab(self._montar_catalogo(), "Catálogo do fabricante")
        coluna.addWidget(self.abas, 1)
        botoes = QHBoxLayout()
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.accept)
        botoes.addStretch(1)
        botoes.addWidget(fechar)
        coluna.addLayout(botoes)
        self.recalcular()
        if self.resultados:
            self.forma.setCurrentText(self.resultados[0].produto)
            self.espessura.setCurrentText(self.resultados[0].espessura)
        self._ler_catalogo()

    # --- verificação ------------------------------------------------------------------------------------------------
    def _montar_verificacao(self) -> QWidget:
        aba = QWidget()
        coluna = QVBoxLayout(aba)
        self.resumo = QLabel(wordWrap=True)
        self.areas, self.itens = _so_leitura(_tabela(AREAS, 1)), _so_leitura(_tabela(ITENS, 1))
        self.areas.currentCellChanged.connect(lambda linha, *_: self._mostrar_area(linha))
        self.secao = QuadroSecao()
        self.recados = QLabel(wordWrap=True, textFormat=Qt.TextFormat.RichText, alignment=Qt.AlignmentFlag.AlignTop)
        lado = QHBoxLayout()
        lado.addWidget(self.secao)
        lado.addWidget(self.recados, 1)
        coluna.addWidget(self.resumo)
        coluna.addWidget(self.areas)
        coluna.addWidget(self.itens, 1)
        coluna.addLayout(lado)
        return aba

    def recalcular(self) -> None:
        self.resultados = lm.resultados(self.projeto, self.edificio)
        n = len(self.resultados)
        self.resumo.setText("NBR 8800:2024, Anexos I e N; a fôrma na concretagem pela NBR 14762:2010. "
                            f"{sum(r.situacao == 'Atende' for r in self.resultados)} de {n} áreas atendem." if n else SEM_AREA)

        def pior(r, obra: bool):
            return max((x for x in r.itens if (x.fase == lm.CONCRETAGEM) == obra), key=lambda x: x.aproveitamento, default=None)
        linhas, cores = [], {}
        for i, r in enumerate(self.resultados):
            duas = [pior(r, f) for f in (True, False)]
            linhas.append((r.nome, f"{r.produto}, {r.espessura}", f"{num(100 * r.altura, 1)} cm", f"{num(r.maior_vao, 2)} m", str(r.escoras),
                           *(x.quanto if x else "—" for x in duas), r.situacao))
            cores |= {(i, 5 + k): _cor(x.ok) for k, x in enumerate(duas) if x}
            cores[i, 7] = _cor(r.situacao != "Não atende", r.situacao != "Atende")
        antes = max(0, self.areas.currentRow())
        _escrever(self.areas, linhas, (2, 3, 4, 5, 6), lambda i, k: cores.get((i, k)))
        self.areas.resizeRowsToContents()
        self.areas.setFixedHeight(min(190, self.areas.horizontalHeader().sizeHint().height() + sum(map(self.areas.rowHeight, range(n))) + 6))
        if linhas:
            self.areas.setCurrentCell(min(antes, n - 1), 0)
        self._mostrar_area(self.areas.currentRow())

    def _mostrar_area(self, linha: int) -> None:
        r = self.resultados[linha] if 0 <= linha < len(self.resultados) else None
        xs = r.itens if r else ()
        _escrever(self.itens, [(x.fase, x.nome, *_valores(x), x.quanto, x.norma)
                               for x in xs], (2, 3, 4), lambda i, k: _cor(xs[i].ok) if k == 4 else None)
        self.secao.setVisible(r is not None)
        if r is None:
            self.recados.clear()
            return
        produto = pr.PRODUTOS[r.produto]
        self.secao.mostrar(produto, produto.variante(r.espessura), r.altura)
        self.recados.setText("".join(f"<p><span style='color:{CORES.ambar}'><b>Não verificado:</b></span> {t}.</p>" for t in r.sem_verificar)
                             + "".join(f"<p>{t}</p>" for t in r.notas)
                             + ("" if any(x.fase == cc.FASE for x in xs) else "<p>Sem carga concentrada: ela e a punção se pedem nas propriedades da área.</p>")
                             + ("" if any(x.fase == vp.FASE for x in xs) or any("vibração" in t for t in r.sem_verificar) else
                                "<p>Sem verificação da vibração: escolha o uso do piso nas propriedades da área.</p>"))

    # --- vigas mistas (AS.9g) ---------------------------------------------------------------------------------------
    def _montar_vigas(self) -> QWidget:
        aba = QWidget()
        coluna = QVBoxLayout(aba)
        self.vigas = _so_leitura(_tabela(VIGAS, 4))
        por: dict[str, list] = {}
        for t in mistas.trechos(self.edificio)[0]:
            if t.mista:
                por.setdefault(t.apoio.id, []).append(t)
        linhas, tons = [], []
        for ident, ts in por.items():
            t = next((t for t in ts if t.linhas), ts[0])
            dela = [p for p in self.metalicas.perfis if p.elemento_id == ident] if self.metalicas is not None else []
            pior = max((p for p in dela if p.verificacoes), key=lambda p: p.aproveitamento, default=None)
            governa = f"{pior.verificacoes[0].nome}, {num(100 * pior.aproveitamento, 0)} %" if pior else "—"
            falta = next((p.sem_laje for p in dela if p.sem_laje), "")
            bom = bool(dela) and all(p.ok for p in dela)
            situacao = "Não processada" if not dela else f"Só o perfil{'' if bom else ', não atende'}: {falta}" if falta else "Atende" if bom else "Não atende"
            linhas.append((t.apoio.nome, t.apoio.peca(self.edificio)[0].perfil, str(sum(x.quantos for x in ts)),
                           f"{t.linha} {'pino' if t.linha == 1 else 'pinos'} {t.pino.removeprefix('Pino com cabeça ')} a cada {num(100 * t.passo, 1)} cm", governa, situacao))
            tons.append(_cor(bom or not dela, not dela or bool(falta)))
        _escrever(self.vigas, linhas, (2,), lambda i, k: tons[i] if k == 5 else None)
        texto = ("Ligue «Vigas mistas com a laje» na macro do steel deck para lançar os pinos." if not linhas else
                 "NBR 8800:2024, Anexo L: interação parcial; com momento nas pontas, a laje conta só no trecho de momento positivo. " +
                 ("Resultado do último processamento global; a conta de cada viga está no relatório «Perfis de aço»." if self.metalicas is not None
                  else "Rode o Processamento global para verificar."))
        coluna.addWidget(QLabel(texto, wordWrap=True))
        coluna.addWidget(self.vigas, 1)
        return aba

    # --- catálogo ---------------------------------------------------------------------------------------------------
    def _montar_catalogo(self) -> QWidget:
        aba = QWidget()
        coluna = QVBoxLayout(aba)
        topo = QHBoxLayout()
        self.forma, self.espessura = QComboBox(), QComboBox()
        self.forma.addItems(pr.da_linha(pr.DECK))
        self.espessura.addItems(pr.espessuras(self.forma.currentText()))
        self.forma.currentTextChanged.connect(self._trocar_forma)
        self.espessura.currentTextChanged.connect(lambda _t: self._ler_catalogo())
        for rotulo, campo in (("Fôrma", self.forma), ("Espessura", self.espessura)):
            topo.addWidget(QLabel(rotulo))
            topo.addWidget(campo)
        topo.addStretch(1)
        coluna.addLayout(topo)
        explica = QLabel("Por metro de largura. O que ficar em zero sai «não verificado». O que você mudar fica gravado neste projeto.", wordWrap=True)
        coluna.addWidget(explica)
        meio = QHBoxLayout()
        grade = QGridLayout()
        self.campos: dict[str, QLineEdit] = {}
        for i, (nome, rotulo, unidade, _c) in enumerate(ct.CAMPOS):
            campo = QLineEdit(alignment=Qt.AlignmentFlag.AlignRight, toolTip=DICAS.get(nome, ""))
            campo.setMaximumWidth(140)
            campo.textEdited.connect(lambda _t: self._mudou())
            grade.addWidget(QLabel(rotulo, toolTip=DICAS.get(nome, "")), i, 0)
            grade.addWidget(campo, i, 1)
            grade.addWidget(QLabel(unidade), i, 2)
            self.campos[nome] = campo
        self.fonte = QLineEdit()
        self.fonte.textEdited.connect(lambda _t: self._mudou())
        grade.addWidget(QLabel("Fonte"), len(ct.CAMPOS), 0)
        grade.addWidget(self.fonte, len(ct.CAMPOS), 1, 1, 2)
        grade.setRowStretch(len(ct.CAMPOS) + 1, 1)
        meio.addLayout(grade, 1)
        direita = QVBoxLayout()
        direita.addWidget(QLabel("Tabela de cargas do fabricante (sobrecarga além do peso da laje, valor característico). Entre dois vãos vale o maior; "
                                 "entre duas alturas, a menor.", wordWrap=True))
        self.tabela = _tabela(TABELA, 2)
        self.tabela.cellChanged.connect(lambda *_: self._mudou())
        direita.addWidget(self.tabela, 1)
        linha = QHBoxLayout()
        for texto, acao, dica in (("Incluir linha", self._incluir, ""), ("Apagar linha", self._apagar, ""),
                                  ("Importar CSV…", lambda: self.importar(), "Colunas: " + "; ".join(ct.COLUNAS))):
            botao = QPushButton(texto, toolTip=dica, autoDefault=False)
            botao.clicked.connect(acao)
            linha.addWidget(botao)
        linha.addStretch(1)
        direita.addLayout(linha)
        meio.addLayout(direita, 1)
        coluna.addLayout(meio, 1)
        self.aviso = QLabel(wordWrap=True)
        pintar(self.aviso, lambda: f"color: {CORES.vermelho}")
        self.botao_fabrica = QPushButton("Voltar ao de fábrica", autoDefault=False)
        self.botao_fabrica.clicked.connect(lambda: self._guardar(None))
        self.botao_gravar = QPushButton("Aplicar", default=True)
        self.botao_gravar.clicked.connect(self.aplicar)
        pe = QHBoxLayout()
        pe.addWidget(self.aviso, 1)
        pe.addWidget(self.botao_fabrica)
        pe.addWidget(self.botao_gravar)
        coluna.addLayout(pe)
        self._calado = False
        return aba

    def _trocar_forma(self, nome: str) -> None:
        self.espessura.blockSignals(True)
        self.espessura.clear()
        self.espessura.addItems(pr.espessuras(nome))
        self.espessura.blockSignals(False)
        self._ler_catalogo()

    def _chapa(self) -> tuple[str, str]:
        return self.forma.currentText(), self.espessura.currentText()

    def _ler_catalogo(self) -> None:
        self.aviso.clear()
        try:
            d = ct.dados(self.edificio, *self._chapa())
        except ValueError as erro:
            d = ct.DE_FABRICA.get(self._chapa(), ct.DadosDeck())
            self.aviso.setText(f"Os dados gravados no projeto não valem ({erro}); aqui estão os de fábrica.")
        self._calado = True
        for nome, _r, _u, casas in ct.CAMPOS:
            v = getattr(d, nome)
            self.campos[nome].setText(num(v, casas) if v else "0")
        self.fonte.setText(d.fonte)
        self.fonte.setCursorPosition(0)
        self.fonte.setToolTip(d.fonte)
        _escrever(self.tabela, [(num(a * 1000, 0), num(v, 2), num(q, 2)) for a, v, q in d.tabela], (0, 1, 2))
        self._calado = False
        self.botao_gravar.setEnabled(False)
        self.botao_fabrica.setEnabled(ct.chave(*self._chapa()) in (self.edificio.catalogo_steel_deck or {}))

    def _mudou(self) -> None:
        if not self._calado:
            self.aviso.clear()
            self.botao_gravar.setEnabled(True)

    def _incluir(self) -> None:
        self.tabela.insertRow(self.tabela.rowCount())
        self._mudou()

    def _apagar(self) -> None:
        if self.tabela.currentRow() >= 0:
            self.tabela.removeRow(self.tabela.currentRow())
            self._mudou()

    def digitado(self) -> ct.DadosDeck:
        """`ValueError` com o motivo."""
        def numero(texto: str, onde: str) -> float:
            texto = texto.strip()
            try:
                return float(texto.replace(".", "").replace(",", ".") if "," in texto or texto.count(".") > 1 or _milhar(texto) else texto or 0)
            except ValueError:
                raise ValueError(f"{onde}: «{texto}» não é número") from None
        try:
            de_agora = ct.dados(self.edificio, *self._chapa())
        except ValueError:
            de_agora = ct.DE_FABRICA.get(self._chapa(), ct.DadosDeck())
        # o que não foi mexido volta igual, sem o arredondamento da tela
        valores = {nome: getattr(de_agora, nome) if self.campos[nome].text() == (num(getattr(de_agora, nome), casas) if getattr(de_agora, nome) else "0")
                   else numero(self.campos[nome].text(), rotulo) for nome, rotulo, _u, casas in ct.CAMPOS}
        linhas = [[self.tabela.item(i, k).text() if self.tabela.item(i, k) else "" for k in range(3)] for i in range(self.tabela.rowCount())]
        tabela = [[numero(t, TABELA[k]) for k, t in enumerate(x)] for x in linhas if any(t.strip() for t in x)]
        antigas = {(num(a * 1000, 0), num(v, 2), num(q, 2)): (a, v, q) for a, v, q in de_agora.tabela}
        textos = [tuple(x) for x in linhas if any(t.strip() for t in x)]
        return ct.dos_dicionarios({**valores, "fonte": self.fonte.text().strip(),
                                   "tabela": [antigas.get(t, (a / 1000, v, q)) for t, (a, v, q) in zip(textos, tabela)]})

    def aplicar(self) -> None:
        try:
            novo = self.digitado()
        except ValueError as erro:
            self.aviso.setText(f"{erro}.")
            return
        self._guardar(novo)

    def _guardar(self, novo) -> None:
        self.gravar(ct.com_mudanca(self.edificio, *self._chapa(), novo))
        self._ler_catalogo()
        self.recalcular()

    def importar(self, caminho: str | None = None) -> None:
        caminho = caminho or QFileDialog.getOpenFileName(self, "Tabela de cargas do fabricante", "", "CSV (*.csv)")[0]
        if not caminho:
            return
        try:
            with open(caminho, encoding="utf-8-sig") as arq:
                novo = ct.importar(self.edificio, arq.read())
        except (OSError, UnicodeDecodeError, ValueError) as erro:
            self.aviso.setText(f"O arquivo não foi importado: {erro}.")
            return
        self.gravar(novo)
        self._ler_catalogo()
        self.recalcular()


def _milhar(texto: str) -> bool:
    """«1.112» digitado como a tela mostra."""
    inteiro, ponto, resto = texto.partition(".")
    return bool(ponto) and len(resto) == 3 and resto.isdigit() and inteiro.isdigit() and inteiro != "0"
