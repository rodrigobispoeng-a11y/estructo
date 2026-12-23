"""P.12e4: calculadora de molas de fundação (Ferramentas › Calculadora › Fundações, botão `calculadora.molas`).

À esquerda, a fundação (sapata ou bloco sobre 1 a 4 estacas) e a sondagem; à direita, o esquema vivo, as cinco molas
pelos dois modelos lado a lado e os valores intermediários. A tela não calcula: monta a entrada de `fundacoes.molas` e
converte unidades na borda (mola de translação em força/comprimento, de rotação em momento/rad)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.fundacoes import molas as mo
from estructo.fundacoes.estacas import calculadora as ce
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo_ui.entrada import CampoSegmentado
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO,
    FALHA,
    CabecalhoFerramenta,
    FaixaEstado,
    FaixaInfo,
    aplicar_estilo,
    botao_calcular,
    campo_numero,
    cartao,
    marcar_desatualizado,
    secao_formulario,
)
from estructo_ui.janelas.croqui_molas import CroquiMolas

LINHAS = (("Vertical, Kz", "kz", True), ("Horizontal em x, Khx", "kh_x", True), ("Horizontal em y, Khy", "kh_y", True),
          ("Giro em torno de x, Krx", "kr_x", False), ("Giro em torno de y, Kry", "kr_y", False))


def _tabela(colunas, nome: str, esticar: int = 0) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setObjectName(nome)
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(32)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(esticar, QHeaderView.ResizeMode.Stretch)
    return t


class CalculadoraMolas(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        aplicar_estilo(self, so_folha=True)
        self.setWindowTitle("Calculadora de molas de fundação")
        self.resize(1400, 900)
        self.resultado: mo.ResultadoMolas | None = None
        self.u_forca = un.unidade_de_apresentacao("forca")
        self.u_mola = un.unidade_de_apresentacao("forca_por_comprimento")
        self.u_momento = un.unidade_de_apresentacao("momento")
        d = mo.DadosMolas()

        self.nome = QLineEdit(d.nome)
        self.tipo = CampoSegmentado((("Sapata", mo.SAPATA), ("Bloco sobre estacas", mo.BLOCO)), d.tipo)
        self.cota_apoio = campo_numero(0.0, 60.0, d.cota_apoio, 2, "m")
        self.cota_apoio.setToolTip("Da superfície do terreno à base da sapata, ou à cota de arrasamento das estacas")
        self.b = campo_numero(0.10, 50.0, d.b, 2, "m")
        self.l = campo_numero(0.10, 50.0, d.l, 2, "m")
        self.n_estacas = CampoSegmentado(tuple((str(n), n) for n in (1, 2, 3, 4)), d.n_estacas)
        self.espacamento = campo_numero(0.10, 20.0, d.espacamento, 2, "m")
        self.tipo_estaca = QComboBox()
        for chave, nome in pm.NOME_TIPO.items():
            self.tipo_estaca.addItem(nome, chave)
        self.tipo_estaca.setCurrentIndex(self.tipo_estaca.findData(d.tipo_estaca))
        self.diametro = campo_numero(0.10, 3.0, d.diametro, 2, "m")
        self.ponta = campo_numero(0.5, 80.0, d.ponta, 2, "m")
        self.ponta.setToolTip("Profundidade da ponta a partir da superfície do terreno")

        self.camadas = _tabela(("Topo (m)", "Base (m)", "Solo"), "tabelaCamadasMolas", 2)
        self.camadas.verticalHeader().setDefaultSectionSize(42)       # a caixa do solo cabe na linha
        self.camadas.setMinimumHeight(135)
        self.spt = _tabela(("Profundidade (m)", "NSPT"), "tabelaSptMolas")
        self.spt.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.spt.setMinimumHeight(230)
        for c in d.camadas:
            self._linha_camada(c)
        for z, n in d.spt:
            self._linha_spt(z, n)

        nota = QLabel("Cada leitura representa o trecho acima dela.")
        nota.setObjectName("textoSecundario")
        self.secoes = {
            "Fundação": secao_formulario("Fundação", "▭", (("Nome", self.nome), ("Tipo", self.tipo),
                                                          ("Profundidade de apoio", self.cota_apoio))),
            "Sapata": secao_formulario("Sapata", "▭", (("Lado em x", self.b), ("Lado em y", self.l))),
            "Bloco": secao_formulario("Estacas", "⬡", (("Quantidade", self.n_estacas), ("Entre eixos", self.espacamento),
                                                      ("Tipo", self.tipo_estaca), ("Diâmetro ou lado", self.diametro),
                                                      ("Profundidade da ponta", self.ponta))),
            "Sondagem": secao_formulario("Sondagem", "≋", (
                (None, self.camadas), (None, self._botoes(lambda: self._linha_camada(None), self.camadas)),
                (None, self.spt), (None, self._botoes(lambda: self._linha_spt(None, None), self.spt)), (None, nota)))}
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setMinimumWidth(455)

        self.estado = FaixaEstado()
        self.croqui = CroquiMolas()
        self.tabela = _tabela(("Mola", "Modelo 1", "Modelo 2"), "tabelaMolas")
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setMinimumHeight(215)
        self.modelos = QLabel()
        self.modelos.setWordWrap(True)
        self.modelos.setObjectName("textoSecundario")
        self.memoria = _tabela(("Valor intermediário", ""), "tabelaMemoriaMolas")
        self.memoria.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.memoria.horizontalHeader().setVisible(False)
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        self.avisos.setMaximumHeight(110)
        molas = QWidget()
        lm = QVBoxLayout(molas)
        lm.setContentsMargins(0, 0, 0, 0)
        lm.addWidget(self.tabela, 1)
        lm.addWidget(self.modelos)
        linha = QHBoxLayout()
        linha.addWidget(cartao(molas, "Molas na base da fundação"), 1)
        linha.addWidget(cartao(self.memoria, "Memória"), 1)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addWidget(cartao(self.croqui), 5)
        ld.addLayout(linha, 4)
        ld.addWidget(self.avisos)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([460, 940])

        cabecalho = CabecalhoFerramenta("Calculadora de molas de fundação")
        self.calcular_bt = cabecalho.adicionar_acao(botao_calcular(self.calcular))
        self.exportador = Exportador(self, "Calculadora de molas de fundação",
                                     nome=lambda: self.nome.text().strip()).no_cabecalho(cabecalho)
        self.exportador.botao_dxf.hide()                        # molas não têm detalhe de armadura
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · molas para cargas de serviço, com o solo da "
                               "sondagem", f"m · {self.u_mola} · {self.u_momento}/rad"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)

        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for w in (self.tipo, self.n_estacas):
            w.escolhaAlterada.connect(self._entrada_mudou)
        self.tipo_estaca.currentIndexChanged.connect(self._entrada_mudou)
        self.nome.textChanged.connect(self._entrada_mudou)
        for t in (self.camadas, self.spt):
            t.itemChanged.connect(self._entrada_mudou)
        self._entrada_mudou()
        if calcular_ao_abrir:
            self.calcular()

    # ------------------------------------------------------------------------------------------------- entrada
    def _botoes(self, mais, tabela: QTableWidget) -> QWidget:
        w = QWidget()
        lb = QHBoxLayout(w)
        lb.setContentsMargins(0, 0, 0, 0)
        for texto, f in (("+ linha", mais), ("− linha", lambda: self._tirar(tabela))):
            b = QPushButton(texto)
            b.clicked.connect(f)
            lb.addWidget(b)
        lb.addStretch(1)
        return w

    def _linha_camada(self, c) -> None:
        i = self.camadas.rowCount()
        if c is None:
            base = self._valor(self.camadas, i - 1, 1) if i else 0.0
            c = ce.CamadaSolo(base, base + 3.0)
        solo = QComboBox()
        solo.addItems(ce.SOLOS)
        solo.setCurrentText(c.solo)
        self.camadas.insertRow(i)
        self.camadas.setCellWidget(i, 2, solo)
        solo.currentIndexChanged.connect(self._entrada_mudou)
        self.camadas.setItem(i, 0, QTableWidgetItem(un.formatar_numero(c.topo, 2)))
        self.camadas.setItem(i, 1, QTableWidgetItem(un.formatar_numero(c.base, 2)))

    def _linha_spt(self, z, n) -> None:
        i = self.spt.rowCount()
        if z is None:
            z = (self._valor(self.spt, i - 1, 0) if i else 0.0) + 1.0
            n = self._valor(self.spt, i - 1, 1) if i else 10.0
        self.spt.insertRow(i)
        self.spt.setItem(i, 0, QTableWidgetItem(un.formatar_numero(z, 2)))
        self.spt.setItem(i, 1, QTableWidgetItem(un.formatar_numero(n, 0)))

    def _tirar(self, tabela: QTableWidget) -> None:
        if tabela.rowCount() > 1:
            tabela.removeRow(tabela.rowCount() - 1)
            self._entrada_mudou()

    @staticmethod
    def _valor(tabela: QTableWidget, i: int, j: int) -> float:
        item = tabela.item(i, j)
        try:
            return un.ler_numero((item.text() if item else "").strip())
        except ValueError as erro:
            raise ValueError(f"linha {i + 1}, coluna «{tabela.horizontalHeaderItem(j).text()}»: {erro}") from erro

    def _entrada_mudou(self, *_args) -> None:
        if not hasattr(self, "croqui"):                         # as tabelas ainda estão sendo montadas
            return
        bloco = self.tipo.valor() == mo.BLOCO
        self.secoes["Sapata"].setVisible(not bloco)
        self.secoes["Bloco"].setVisible(bloco)
        self.espacamento.setEnabled(self.n_estacas.valor() > 1)
        try:
            self.croqui.definir(self.dados())
        except ValueError:                                      # célula vazia ou em edição: fica a figura anterior
            pass
        marcar_desatualizado(self.estado)

    def dados(self) -> mo.DadosMolas:
        v = self._valor
        return mo.DadosMolas(
            nome=self.nome.text().strip() or "F1", tipo=self.tipo.valor(), cota_apoio=self.cota_apoio.value(),
            b=self.b.value(), l=self.l.value(), n_estacas=self.n_estacas.valor(), espacamento=self.espacamento.value(),
            tipo_estaca=self.tipo_estaca.currentData(), diametro=self.diametro.value(), ponta=self.ponta.value(),
            camadas=[ce.CamadaSolo(v(self.camadas, i, 0), v(self.camadas, i, 1), self.camadas.cellWidget(i, 2).currentText())
                     for i in range(self.camadas.rowCount())],
            spt=[(v(self.spt, i, 0), v(self.spt, i, 1)) for i in range(self.spt.rowCount())])

    # ------------------------------------------------------------------------------------------------- cálculo
    def _mola(self, valor: float, translacao: bool = True) -> str:
        if translacao:
            return f"{un.formatar_numero(un.de_interna(valor, 'forca_por_comprimento', self.u_mola), 0)} {self.u_mola}"
        return f"{un.formatar_numero(un.de_interna(valor, 'momento', self.u_momento), 0)} {self.u_momento}/rad"

    def calcular(self) -> bool:
        try:
            r = mo.calcular(self.dados())
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            self.resultado = None
            for t in (self.tabela, self.memoria):
                t.setRowCount(0)
            self.modelos.clear()
            self.avisos.clear()
            return False
        self.erro.setText("")
        self.resultado = r
        self.tabela.setRowCount(len(LINHAS))
        for i, (nome, campo, translacao) in enumerate(LINHAS):
            self._celulas(self.tabela, i, (nome, *(self._mola(getattr(m, campo), translacao) for m in r.molas)))
        self.modelos.setText("<br>".join(f"Modelo {i}: {m.modelo}." for i, m in enumerate(r.molas, 1)))
        self.memoria.setRowCount(len(r.memoria))
        for i, (nome, valor, grandeza) in enumerate(r.memoria):
            if grandeza == mo.MOLA:
                valor = self._mola(valor)
            elif grandeza == mo.FORCA:
                valor = f"{un.formatar_numero(un.de_interna(valor, 'forca', self.u_forca), 1)} {self.u_forca}"
            self._celulas(self.memoria, i, (nome, valor))
        self.avisos.clear()
        self.avisos.addItems(r.avisos or ["Sem avisos."])
        self.estado.definir(ATUALIZADO, f"Kz de {self._mola(min(m.kz for m in r.molas))} a "
                                        f"{self._mola(max(m.kz for m in r.molas))}, conforme o modelo")
        return True

    @staticmethod
    def _celulas(t: QTableWidget, i: int, textos) -> None:
        for j, texto in enumerate(textos):
            item = QTableWidgetItem(texto)
            if j:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            t.setItem(i, j, item)
