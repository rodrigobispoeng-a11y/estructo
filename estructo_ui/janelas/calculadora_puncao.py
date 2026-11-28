"""P.12b4: calculadora de punção isolada (Ferramentas › Calculadora › Punção, botão `calculadora.puncao`).

À esquerda, o pilar (retangular ou circular, posição no seletor do CalcPunc), a laje, a armadura de punção e os
carregamentos característicos (`puncao.calculadora.DadosPuncaoIsolada`); à direita, em abas, o resumo das verificações
(C, C′, C″, armadura e colapso progressivo), a memória de cálculo do próprio CalcPunc (`relatorio_texto.relatorio`) e o
detalhe, o mesmo desenho do detalhe de punção do modelo (`aplicacoes.puncao_desenho.documento`). A tela não calcula:
monta a entrada e converte unidades na borda (forças e momentos na unidade do projeto).
"""
from __future__ import annotations

from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
    QPlainTextEdit, QPushButton, QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout,
    QWidget)

from estructo import unidades as un
from estructo.puncao import calculadora as cp
from estructo.puncao.calcpunc import parametros as pm
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, FaixaEstado, FaixaInfo, SecaoRecolhivel, aplicar_estilo,
    botao_principal)

ESCALA = 15                                     # a escala padrão do detalhe de punção do modelo (P.6d2)


def _numero(minimo, maximo, valor, casas=2, sufixo="") -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))     # vírgula decimal, como na família
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setValue(valor)
    if sufixo:
        s.setSuffix(f" {sufixo}")
    return s


def _mpa(v: float) -> str:
    return f"{un.formatar_numero(v, 3)} MPa"


def linhas_resumo(pp) -> list[tuple[str, str, str, str]]:
    """(verificação, solicitante, resistente, situação) do resultado do CalcPunc."""
    r = pp.resultado
    ok = lambda b: "Atende" if b else "Não atende"           # noqa: E731
    saida = [("Contorno C (face do pilar): τSd ≤ τRd2", _mpa(r.c.tau_sd), _mpa(r.c.tau_rd), ok(r.c.ok)),
             (f"Contorno C′ (2d): τSd ≤ {r.c1.nome_rd or 'τRd1'}", _mpa(r.c1.tau_sd), _mpa(r.c1.tau_rd),
              ok(r.c1.ok) if not r.precisa_armadura else "Pede armadura de punção")]
    a = r.armadura
    if r.precisa_armadura and a is not None:
        nome = pm.NOME_ARMADURA.get(a.tipo, a.tipo)
        saida.append((f"Armadura em C′: τSd ≤ τRd3 ({nome} Ø {un.formatar_numero(a.phi, 1)}, {a.n} por contorno, "
                      f"Asw = {un.formatar_numero(a.asw, 2)} cm²)", _mpa(r.c1.tau_sd), _mpa(a.tau_rd3), ok(a.ok)))
        for c in a.contornos[-1:]:
            saida.append((f"Contorno C″ além da última linha ({a.n_linhas} linhas, so = "
                          f"{un.formatar_numero(a.so, 1)} cm, sr = {un.formatar_numero(a.sr, 1)} cm)",
                          _mpa(c.tau_sd), _mpa(c.tau_rd), ok(c.ok)))
    col = r.colapso
    if col is not None:
        estado = ("Dispensado" if col.dispensada else ok(col.ok) if col.verificado else
                  "A verificar (informe a armadura positiva)")
        saida.append(("Colapso progressivo (19.5.4): As,ccp", f"{un.formatar_numero(col.as_nec, 2)} cm² necessários",
                      "—" if col.as_det is None else f"{un.formatar_numero(col.as_det, 2)} cm²", estado))
    return saida


class CalculadoraPuncao(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de punção")
        self.resize(1600, 950)
        self.resultado = None
        self.documento = None
        self.u_forca = un.unidade_de_apresentacao("forca")
        self.u_momento = un.unidade_de_apresentacao("momento")
        d = cp.DadosPuncaoIsolada()

        self.nome = QLineEdit(d.nome)
        self.circular = QCheckBox("Pilar circular (só interno)")
        self.b = _numero(0.10, 5.0, d.b, 3, "m")
        self.h = _numero(0.10, 5.0, d.h, 3, "m")
        self.diametro = _numero(0.10, 5.0, 0.40, 3, "m")
        self.diametro.setEnabled(False)
        self.circular.toggled.connect(self._forma)
        self.em_l = QCheckBox("Pilar em L (b e h totais)")
        self.tx = _numero(0.05, 5.0, 0.20, 3, "m")
        self.tx.setToolTip("Aba vertical do L, medida em x")
        self.ty = _numero(0.05, 5.0, 0.20, 3, "m")
        self.ty.setToolTip("Aba horizontal do L, medida em y")
        self.orientacao = QComboBox()
        self.orientacao.addItems(("NE", "NO", "SO", "SE"))
        self.orientacao.setToolTip("Quadrante da reentrância do L")
        for w in (self.tx, self.ty, self.orientacao):
            w.setEnabled(False)
            self.em_l.toggled.connect(w.setEnabled)
        self.furos = QTableWidget(0, 4)
        self.furos.setObjectName("tabelaFurosPuncao")
        self.furos.setHorizontalHeaderLabels(("xc (m)", "yc (m)", "Largura x (m)", "Altura y (m)"))
        self.furos.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.furos.verticalHeader().setVisible(False)
        self.furos.setMinimumHeight(110)
        mais_f, menos_f = QPushButton("+ abertura"), QPushButton("− abertura")
        mais_f.clicked.connect(self._linha_furo)
        menos_f.clicked.connect(self._tirar_furo)
        botoes_f = QWidget()
        lf = QHBoxLayout(botoes_f)
        lf.setContentsMargins(0, 0, 0, 0)
        lf.addWidget(mais_f)
        lf.addWidget(menos_f)
        lf.addStretch(1)
        nota_furos = QLabel("Centro da abertura em relação ao centroide do pilar (sistema do CalcPunc).")
        nota_furos.setWordWrap(True)
        nota_furos.setObjectName("textoSecundario")
        self.posicao = QComboBox()
        for chave in cp.POSICOES:
            self.posicao.addItem(pm.NOME_POSICAO[chave], chave)
        self.h_laje = _numero(0.08, 1.0, d.h_laje, 3, "m")
        self.cobrimento = _numero(0.01, 0.10, d.cobrimento, 3, "m")
        self.fck = _numero(20.0, 90.0, d.fck, 0, "MPa")
        self.rho_x = _numero(0.01, 5.0, d.rho_x, 3, "%")
        self.rho_y = _numero(0.01, 5.0, d.rho_y, 3, "%")
        self.phi_flexao = QComboBox()
        for phi in pm.BITOLAS_MM:
            self.phi_flexao.addItem(f"Ø {un.formatar_numero(phi, 1)} mm", phi)
        self.phi_flexao.setCurrentIndex(pm.BITOLAS_MM.index(d.phi_flexao))
        self.d_informado = QCheckBox("Informar dx e dy (senão, pela regra do CalcPunc)")
        self.dx = _numero(0.02, 1.0, 0.16, 3, "m")
        self.dy = _numero(0.02, 1.0, 0.15, 3, "m")
        for w in (self.dx, self.dy):
            w.setEnabled(False)
            self.d_informado.toggled.connect(w.setEnabled)
        self.com_positiva = QCheckBox("Armadura positiva (colapso progressivo, 19.5.4)")
        self.pos_phi = QComboBox()
        for phi in pm.BITOLAS_MM:
            self.pos_phi.addItem(f"Ø {un.formatar_numero(phi, 1)} mm", phi)
        self.pos_phi.setCurrentIndex(pm.BITOLAS_MM.index(10.0))
        self.pos_s = _numero(0.05, 0.50, 0.15, 3, "m")
        for w in (self.pos_phi, self.pos_s):
            w.setEnabled(False)
            self.com_positiva.toggled.connect(w.setEnabled)
        self.armadura = QComboBox()
        self.armadura.addItems(cp.ARMADURAS)
        self.phi = QComboBox()
        for phi in pm.BITOLAS_MM:
            self.phi.addItem(f"Ø {un.formatar_numero(phi, 1)} mm", phi)
        self.phi.setCurrentIndex(pm.BITOLAS_MM.index(d.phi))
        self.fyk = _numero(250.0, 600.0, d.fyk, 0, "MPa")
        self.gama_f = _numero(1.0, 2.0, d.gama_f, 2)
        self.gama_f.setToolTip("γf das ações (NBR 8681); 1,0 quando os esforços já são de cálculo")
        self.cargas = QTableWidget(0, 4)
        self.cargas.setObjectName("tabelaCargasPuncao")
        self.cargas.setHorizontalHeaderLabels(
            ("Nome", f"F ({self.u_forca})", f"F·ex ({self.u_momento})", f"F·ey ({self.u_momento})"))
        self.cargas.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.cargas.verticalHeader().setVisible(False)
        self.cargas.setMinimumHeight(150)
        for c in d.carregamentos:
            self._linha_carga(c)
        mais, menos = QPushButton("+ carregamento"), QPushButton("− carregamento")
        mais.clicked.connect(lambda: self._linha_carga(cp.CarregamentoPuncao(f"C{self.cargas.rowCount() + 1}")))
        menos.clicked.connect(self._tirar_carga)
        botoes = QWidget()
        lb = QHBoxLayout(botoes)
        lb.setContentsMargins(0, 0, 0, 0)
        lb.addWidget(mais)
        lb.addWidget(menos)
        lb.addStretch(1)

        def secao(titulo, simbolo, linhas, aberta=True):
            sec = SecaoRecolhivel(titulo, aberta, simbolo=simbolo)
            f = QFormLayout()
            f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            f.setVerticalSpacing(8)
            for rot, w in linhas:
                if rot is None:
                    f.addRow(w)
                else:
                    f.addRow(rot, w)
            sec.layout_conteudo.addLayout(f)
            return sec

        nota_cargas = QLabel("Esforços CARACTERÍSTICOS no pilar, como no CalcPunc (γf acima). F·ex desloca a reação "
                             "ao longo de x; F·ey, ao longo de y. Na borda e no canto, positivo para dentro da laje.")
        nota_cargas.setWordWrap(True)
        nota_cargas.setObjectName("textoSecundario")
        self.secoes = {
            "Pilar": secao("Pilar", "⬡", (("Nome", self.nome), (None, self.circular), ("b (ao longo de x)", self.b),
                                          ("h (ao longo de y)", self.h), ("Diâmetro", self.diametro),
                                          (None, self.em_l), ("Aba tx", self.tx), ("Aba ty", self.ty),
                                          ("Reentrância", self.orientacao), ("Posição", self.posicao))),
            "Laje": secao("Laje", "▭", (("Espessura h", self.h_laje), ("Cobrimento", self.cobrimento),
                                        ("fck", self.fck), ("ρx (flexão)", self.rho_x), ("ρy (flexão)", self.rho_y),
                                        ("Ø do negativo", self.phi_flexao), (None, self.d_informado),
                                        ("dx", self.dx), ("dy", self.dy), (None, self.com_positiva),
                                        ("Ø positiva (x e y)", self.pos_phi), ("Espaçamento", self.pos_s))),
            "Aberturas na laje": secao("Aberturas na laje", "▢", ((None, self.furos), (None, botoes_f),
                                                                  (None, nota_furos))),
            "Armadura de punção": secao("Armadura de punção", "▦", (("Tipo", self.armadura), ("Bitola", self.phi),
                                                                    ("fyk", self.fyk))),
            "Esforços": secao("Esforços", "↧", (("γf", self.gama_f), (None, self.cargas), (None, botoes),
                                                (None, nota_cargas)))}
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.clicked.connect(self.calcular)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        self.estado = FaixaEstado()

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
        rolagem.setMinimumWidth(440)

        self.tabela = QTableWidget(0, 4)
        self.tabela.setObjectName("tabelaResumoPuncao")
        self.tabela.setHorizontalHeaderLabels(("Verificação", "Solicitante", "Resistente", "Situação"))
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.mensagens = QListWidget()
        self.mensagens.setWordWrap(True)
        resumo = QWidget()
        rc = QVBoxLayout(resumo)
        self.cabecalho_resumo = QLabel()
        self.cabecalho_resumo.setWordWrap(True)
        rc.addWidget(self.cabecalho_resumo)
        rc.addWidget(self.tabela, 3)
        rc.addWidget(QLabel("Erros, alertas e notas do CalcPunc"))
        rc.addWidget(self.mensagens, 1)
        self.memoria = QPlainTextEdit()
        self.memoria.setReadOnly(True)
        self.memoria.setFont(QFont("Consolas", 10))
        self.vista = None
        self.aba_desenho = QWidget()
        self._lugar_desenho = QVBoxLayout(self.aba_desenho)
        self._lugar_desenho.setContentsMargins(0, 0, 0, 0)
        self.abas = QTabWidget()
        self.abas.addTab(resumo, "Resumo")
        self.abas.addTab(self.memoria, "Memória")
        self.abas.addTab(self.aba_desenho, "Detalhe")

        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addWidget(self.abas, 1)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([520, 1080])
        self.divisor.setHandleWidth(10)

        cabecalho = CabecalhoFerramenta("Calculadora de punção")
        cabecalho.adicionar_acao(self.calcular_bt)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.setSpacing(10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · motor do PunçãoCalc (NBR 6118, 19.5), o "
                               "mesmo da punção do modelo", f"m · {self.u_forca} · {self.u_momento}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for w in entrada.findChildren(QCheckBox):
            w.toggled.connect(self._entrada_mudou)
        for w in entrada.findChildren(QComboBox):
            w.currentIndexChanged.connect(self._entrada_mudou)
        self.cargas.itemChanged.connect(self._entrada_mudou)
        self.furos.itemChanged.connect(self._entrada_mudou)
        self.nome.textEdited.connect(self._entrada_mudou)
        self.calcular()
        aplicar_estilo(self)

    # ------------------------------------------------------------------------------------------------- entrada
    def _linha_furo(self) -> None:
        i = self.furos.rowCount()
        self.furos.insertRow(i)
        for j, v in enumerate((0.60, 0.0, 0.20, 0.20)):
            self.furos.setItem(i, j, QTableWidgetItem(un.formatar_numero(v, 2)))
        self._entrada_mudou()

    def _tirar_furo(self) -> None:
        if self.furos.rowCount():
            self.furos.removeRow(self.furos.rowCount() - 1)
            self._entrada_mudou()

    def _aberturas(self) -> list[tuple[float, float, float, float]]:
        saida = []
        for i in range(self.furos.rowCount()):
            try:
                saida.append(tuple(un.ler_numero((self.furos.item(i, j).text() if self.furos.item(i, j) else "")
                                                 .strip()) for j in range(4)))
            except ValueError as erro:
                raise ValueError(f"abertura da linha {i + 1}: {erro}") from erro
        return saida

    def _forma(self, circular: bool) -> None:
        self.em_l.setEnabled(not circular)
        if circular:
            self.em_l.setChecked(False)
        self.diametro.setEnabled(circular)
        self.b.setEnabled(not circular)
        self.h.setEnabled(not circular)
        if circular:
            self.posicao.setCurrentIndex(0)
        self.posicao.setEnabled(not circular)

    def _linha_carga(self, c: cp.CarregamentoPuncao) -> None:
        i = self.cargas.rowCount()
        self.cargas.insertRow(i)
        valores = (c.nome, un.de_interna(c.f, "forca", self.u_forca),
                   un.de_interna(c.m_dir_x, "momento", self.u_momento),
                   un.de_interna(c.m_dir_y, "momento", self.u_momento))
        for j, v in enumerate(valores):
            texto = v if j == 0 else un.formatar_numero(v, 2)
            self.cargas.setItem(i, j, QTableWidgetItem(texto))

    def _tirar_carga(self) -> None:
        if self.cargas.rowCount() > 1:
            self.cargas.removeRow(self.cargas.rowCount() - 1)
            self._entrada_mudou()

    def _entrada_mudou(self, *_args) -> None:
        if self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def _carregamentos(self) -> list[cp.CarregamentoPuncao]:
        saida = []
        for i in range(self.cargas.rowCount()):
            texto = [(self.cargas.item(i, j).text() if self.cargas.item(i, j) else "").strip() for j in range(4)]
            try:
                f, mx, my = (un.ler_numero(t or "0") for t in texto[1:])
            except ValueError as erro:
                raise ValueError(f"carregamento da linha {i + 1}: {erro}") from erro
            saida.append(cp.CarregamentoPuncao(texto[0] or f"C{i + 1}", un.para_interna(f, "forca", self.u_forca),
                                               un.para_interna(mx, "momento", self.u_momento),
                                               un.para_interna(my, "momento", self.u_momento)))
        return saida

    def dados(self) -> cp.DadosPuncaoIsolada:
        circ = self.circular.isChecked()
        return cp.DadosPuncaoIsolada(
            nome=self.nome.text().strip() or "P1", b=self.b.value(), h=self.h.value(),
            diametro=self.diametro.value() if circ else None, posicao=self.posicao.currentData(),
            tx=self.tx.value() if self.em_l.isChecked() else None,
            ty=self.ty.value() if self.em_l.isChecked() else None, orientacao=self.orientacao.currentText(),
            furos=self._aberturas(),
            h_laje=self.h_laje.value(), cobrimento=self.cobrimento.value(), fck=self.fck.value(),
            rho_x=self.rho_x.value(), rho_y=self.rho_y.value(), phi_flexao=self.phi_flexao.currentData(),
            dx=self.dx.value() if self.d_informado.isChecked() else None,
            dy=self.dy.value() if self.d_informado.isChecked() else None,
            pos_phi=self.pos_phi.currentData() if self.com_positiva.isChecked() else None,
            pos_s=self.pos_s.value() if self.com_positiva.isChecked() else None,
            armadura=self.armadura.currentText(), phi=self.phi.currentData(), gama_f=self.gama_f.value(),
            fyk=self.fyk.value(), carregamentos=self._carregamentos())

    # ------------------------------------------------------------------------------------------------- cálculo
    def calcular(self) -> bool:
        from estructo.puncao.calcpunc import relatorio_texto as rt
        try:
            pp = cp.calcular(self.dados())
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            return False
        self.erro.setText("")
        self.resultado = pp
        r = pp.resultado
        dx, dy = pp.entrada.laje.dx, pp.entrada.laje.d_y
        self.cabecalho_resumo.setText(
            f"{pp.nome}: {pm.NOME_POSICAO[pp.posicao].lower()}; laje h = {un.formatar_numero(pp.entrada.laje.h, 1)} cm, "
            f"dx = {un.formatar_numero(dx, 2)} cm, dy = {un.formatar_numero(dy, 2)} cm, d = "
            f"{un.formatar_numero(r.d, 2)} cm; ρ = {un.formatar_numero(100 * r.rho, 3)} %; τRd1 = {_mpa(r.tau_rd1)}, "
            f"τRd2 = {_mpa(r.tau_rd2)}.")
        linhas = linhas_resumo(pp)
        self.tabela.setRowCount(len(linhas))
        from estructo_ui import tema
        ruim = tema.tokens()["vermelho"]
        for i, linha in enumerate(linhas):
            for j, texto in enumerate(linha):
                item = QTableWidgetItem(texto)
                if j == 3 and texto == "Não atende":
                    from PySide6.QtGui import QColor
                    item.setForeground(QColor(ruim))
                self.tabela.setItem(i, j, item)
        self.mensagens.clear()
        for prefixo, lista in (("Erro", r.erros), ("Alerta", r.alertas), ("Nota", r.notas)):
            for m in lista:
                self.mensagens.addItem(f"{prefixo}: {m}")
        if self.mensagens.count() == 0:
            self.mensagens.addItem("Sem erros nem alertas.")
        try:
            self.memoria.setPlainText(rt.relatorio(r))
        except (ValueError, KeyError, ZeroDivisionError, StopIteration) as erro:
            self.memoria.setPlainText(f"Memória indisponível: {erro}")
        self._desenhar(pp)
        texto = ("punção atendida" if pp.ok else
                 "não atende: " + ("; ".join(pp.erros) or "τSd > τRd em algum contorno"))
        self.estado.definir(ATUALIZADO, texto)
        return True

    def _desenhar(self, pp) -> None:
        from estructo.aplicacoes import puncao_desenho as pd
        from estructo_ui.desenho2d.documento_vista import VistaDocumento
        if self.vista is not None:
            self.vista.setParent(None)
            self.vista.deleteLater()
            self.vista = None
        try:
            self.documento = pd.documento(pp, ESCALA)
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            self.documento = None
            aviso = QLabel(f"Detalhe indisponível: {erro}")
            aviso.setWordWrap(True)
            self.vista = aviso
            self._lugar_desenho.addWidget(aviso)
            return
        self.vista = VistaDocumento(self.documento)
        self._lugar_desenho.addWidget(self.vista)
        self.vista.enquadrar()
