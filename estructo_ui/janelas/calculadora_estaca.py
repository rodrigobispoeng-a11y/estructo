"""P.12c-estaca: calculadora de estaca isolada (Ferramentas › Calculadora › Estaca, botão `calculadora.estaca`).

À esquerda, a estaca (tipo, diâmetro, topo, ponta, fck, armadura, carga de projeto) e a sondagem (camadas e SPT); à
direita, a capacidade pelos métodos do FundaCalc (Aoki-Velloso, Décourt-Quaresma e Teixeira: Rp, Rl, R, Padm), a carga
estrutural, a carga admissível adotada, o que governa e os avisos do app. A aba «Curva» (P.12c-estaca3) traz a carga
admissível de cada método × profundidade da ponta até o fim da sondagem, com a ponta adotada, a carga de projeto e a
ponta mínima que a atende. A tela não calcula: monta a entrada
(`fundacoes.estacas.calculadora`) e converte unidades na borda (forças na unidade do projeto).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QPushButton,
    QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.estacas import calculadora as ce
from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo_ui.textos_tela import nas_unidades_da_tela
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, FaixaEstado, FaixaInfo, aplicar_estilo, botao_principal,
    campo_numero, cartao, secao_formulario)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiEstaca
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.exportar_calculadora import Exportador

_numero = campo_numero


class CalculadoraEstaca(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de estaca")
        self.resize(1600, 950)
        self.resultado: calc.Resultado | None = None
        self.curva: ce.CurvaCapacidade | None = None
        self.u_forca = un.unidade_de_apresentacao("forca")
        d = ce.DadosEstacaIsolada()

        self.nome = QLineEdit(d.nome)
        self.tipo = QComboBox()
        for chave, nome in pm.NOME_TIPO.items():
            self.tipo.addItem(nome, chave)
        self.diametro = _numero(0.10, 3.0, d.diametro, 3, "m")
        self.topo = _numero(0.0, 60.0, d.topo, 2, "m")
        self.ponta = _numero(0.5, 80.0, d.ponta, 2, "m")
        self.com_fck = QCheckBox("fck próprio (senão, o mínimo do tipo)")
        self.fck = _numero(10.0, 90.0, 30.0, 0, "MPa")
        self.armadura = _numero(0.0, 500.0, 0.0, 2, "cm²")
        self.com_carga = QCheckBox("Carga de projeto (compressão)")
        self.carga = _numero(0.0, 1e5, un.de_interna(150.0, "forca", self.u_forca), 2, self.u_forca)
        self.com_na = QCheckBox("Nível d'água")
        self.na = _numero(0.0, 80.0, 2.0, 2, "m")
        for caixa, campo in ((self.com_fck, self.fck), (self.com_carga, self.carga), (self.com_na, self.na)):
            campo.setEnabled(False)
            caixa.toggled.connect(campo.setEnabled)

        self.camadas = QTableWidget(0, 3)
        self.camadas.setHorizontalHeaderLabels(("Topo (m)", "Base (m)", "Solo"))
        self.camadas.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.camadas.verticalHeader().setVisible(False)
        self.camadas.setMinimumHeight(130)
        for c in d.camadas:
            self._linha_camada(c)
        self.spt = QTableWidget(0, 2)
        self.spt.setHorizontalHeaderLabels(("Profundidade (m)", "NSPT"))
        self.spt.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.spt.verticalHeader().setVisible(False)
        self.spt.setMinimumHeight(220)
        for z, n in d.spt:
            self._linha_spt(z, n)

        def botoes(mais, menos):
            w = QWidget()
            lb = QHBoxLayout(w)
            lb.setContentsMargins(0, 0, 0, 0)
            for texto, f in (("+ linha", mais), ("− linha", menos)):
                b = QPushButton(texto)
                b.clicked.connect(f)
                lb.addWidget(b)
            lb.addStretch(1)
            return w

        secao = secao_formulario

        self.secoes = {
            "Estaca": secao("Estaca", "⬡", (
                ("Nome", self.nome), ("Tipo", self.tipo), ("Diâmetro (lado)", self.diametro),
                ("Topo (arrasamento)", self.topo), ("Ponta (profundidade)", self.ponta), (None, self.com_fck),
                ("fck", self.fck), ("Armadura longitudinal", self.armadura), (None, self.com_carga),
                ("Carga", self.carga))),
            "Sondagem": secao("Sondagem", "≋", (
                (None, QLabel("Camadas")), (None, self.camadas),
                (None, botoes(lambda: self._linha_camada(None), lambda: self._tirar(self.camadas))),
                (None, QLabel("SPT (N de cada metro, o trecho acima da leitura)")), (None, self.spt),
                (None, botoes(lambda: self._linha_spt(None, 10.0), lambda: self._tirar(self.spt))),
                (None, self.com_na), ("Profundidade do NA", self.na)))}
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.clicked.connect(self.calcular)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        self.estado = FaixaEstado()

        # JA.14 (20/12/2026, notebook): a janela é montada de fora para dentro (janela → corpo → divisor → rolagem →
        # entrada) antes de encher. De dentro para fora, cada nível pendurava a árvore inteira já cheia no de cima e o
        # Qt refazia fonte, paleta e estilo de todos os filhos a cada vez
        cabecalho = CabecalhoFerramenta("Calculadora de estaca")
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(self, "Calculadora de estaca", documentos=lambda: [self.documento] if self.documento is not None else []).no_cabecalho(cabecalho)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        corpo = QWidget()
        raiz.addWidget(corpo, 1)
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.setSpacing(10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · motor do FundaCalc (Aoki-Velloso, "
                               "Décourt-Quaresma, Teixeira, NBR 6122:2022)", f"m · {self.u_forca}"))
        self.divisor = QSplitter()
        cc.addWidget(self.divisor, 1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setMinimumWidth(440)
        direita = QWidget()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([520, 1080])
        self.divisor.setHandleWidth(10)
        entrada = QWidget()
        rolagem.setWidget(entrada)
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        # AB.3 (06/12/2026): perfil da sondagem com a estaca no alto, vivo com os campos e as tabelas
        self.croqui = CroquiEstaca()
        col.addWidget(cartao(QuadroEsquema(self.croqui, lambda: cenas.estaca(self.croqui), "Perfil e NSPT"), "Esquema"))
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
        col.addStretch(1)
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.tabela = QTableWidget(0, 6)
        self.tabela.setObjectName("tabelaMetodosEstaca")
        self.tabela.setHorizontalHeaderLabels(("Método", "Rp", "Rl", "R", "Padm", "Critério"))
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        capacidade = QWidget()
        lc = QVBoxLayout(capacidade)
        lc.addWidget(self.resumo)
        lc.addWidget(self.tabela, 2)
        lc.addWidget(QLabel("Avisos do FundaCalc"))
        lc.addWidget(self.avisos, 1)
        # P.12c-estaca2: armadura mínima e verificações do FundaCalc; detalhe = o DXF do FundaCalc, como no modelo
        self.armadura_info = QLabel()
        self.armadura_info.setWordWrap(True)
        self.verificacoes = QTableWidget(0, 5)
        self.verificacoes.setObjectName("tabelaArmaduraEstaca")
        self.verificacoes.setHorizontalHeaderLabels(("Verificação", "Calculado", "Limite", "Situação", "Referência"))
        self.verificacoes.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.verificacoes.verticalHeader().setVisible(False)
        self.verificacoes.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.verificacoes.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        aba_arm = QWidget()
        la = QVBoxLayout(aba_arm)
        la.addWidget(self.armadura_info)
        la.addWidget(self.verificacoes, 1)
        self.aba_detalhe = QWidget()
        self._lugar_detalhe = QVBoxLayout(self.aba_detalhe)
        self._lugar_detalhe.setContentsMargins(0, 0, 0, 0)
        self.vista = None
        self.armacao = None
        self.documento = None
        self.abas = QTabWidget()
        self.abas.addTab(capacidade, "Capacidade")
        self.abas.addTab(self._painel_curva(), "Curva")
        self.abas.addTab(aba_arm, "Armadura")
        self.abas.addTab(self.aba_detalhe, "Detalhe")
        ld.addWidget(self.abas, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for w in entrada.findChildren(QCheckBox):
            w.toggled.connect(self._entrada_mudou)
        self.tipo.currentIndexChanged.connect(self._entrada_mudou)
        for t in (self.camadas, self.spt):
            t.itemChanged.connect(self._entrada_mudou)
        self._atualizar_croqui()
        if calcular_ao_abrir:                       # JA.6: o programa abre a janela e calcula logo depois
            self.calcular()
        aplicar_estilo(self)

    # ------------------------------------------------------------------------------------------------- entrada
    def _linha_camada(self, c) -> None:
        i = self.camadas.rowCount()
        if c is None:
            base = self._valor(self.camadas, i - 1, 1) if i else 0.0
            c = ce.CamadaSolo(base, base + 3.0)
        self.camadas.insertRow(i)
        self.camadas.setItem(i, 0, QTableWidgetItem(un.formatar_numero(c.topo, 2)))
        self.camadas.setItem(i, 1, QTableWidgetItem(un.formatar_numero(c.base, 2)))
        solo = QComboBox()
        solo.addItems(ce.SOLOS)
        solo.setCurrentText(c.solo)
        solo.currentIndexChanged.connect(self._entrada_mudou)
        self.camadas.setCellWidget(i, 2, solo)

    def _linha_spt(self, z, n) -> None:
        i = self.spt.rowCount()
        if z is None:
            z = (self._valor(self.spt, i - 1, 0) if i else 0.0) + 1.0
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

    def _atualizar_croqui(self) -> None:
        try:
            self.croqui.definir(self.dados())
        except (ValueError, TypeError, AttributeError):      # célula em edição ou vazia: mantém a figura anterior
            pass

    def _entrada_mudou(self, *_args) -> None:
        if hasattr(self, "croqui"):
            self._atualizar_croqui()
        if self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def dados(self) -> ce.DadosEstacaIsolada:
        camadas = [ce.CamadaSolo(self._valor(self.camadas, i, 0), self._valor(self.camadas, i, 1),
                                 self.camadas.cellWidget(i, 2).currentText()) for i in range(self.camadas.rowCount())]
        spt = [(self._valor(self.spt, i, 0), self._valor(self.spt, i, 1)) for i in range(self.spt.rowCount())]
        return ce.DadosEstacaIsolada(
            nome=self.nome.text().strip() or "E1", tipo=self.tipo.currentData(), diametro=self.diametro.value(),
            ponta=self.ponta.value(), topo=self.topo.value(),
            fck=self.fck.value() if self.com_fck.isChecked() else None, armadura=self.armadura.value() / 1e4,
            carga_projeto=(un.para_interna(self.carga.value(), "forca", self.u_forca) if self.com_carga.isChecked()
                           else None),
            nivel_agua=self.na.value() if self.com_na.isChecked() else None, camadas=camadas, spt=spt)

    # ------------------------------------------------------------------------------------------------- cálculo
    def _f(self, v) -> str:
        if v is None:
            return "—"
        casas = un.casas_de_apresentacao("forca", 2)
        return f"{un.formatar_numero(un.de_interna(v, 'forca', self.u_forca), casas)} {self.u_forca}"

    def calcular(self) -> bool:
        # IU.F23 (06/12/2026): capacidade, armadura e detalhe (~1,5 s) fora da linha da interface, com a janela de
        # andamento; a tela só se monta depois, com o mesmo resultado
        from estructo_ui.janelas import em_segundo_plano
        try:
            dados = self.dados()
            nome = self.nome.text().strip() or "E1"
            r, armado = em_segundo_plano.executar(lambda: _calcular_e_armar(dados, nome), "Calculando a estaca…",
                                                  self, titulo="Calculadora de estaca")
        except ValueError as erro:                 # inclui calc.ErroEntrada
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            self._limpar(str(erro))
            return False
        self.erro.setText("")
        self.resultado = r
        metodos = [("Aoki-Velloso", r.aoki), ("Décourt-Quaresma", r.decourt)]
        if r.teixeira is not None:
            metodos.append(("Teixeira", r.teixeira))
        self.tabela.setRowCount(len(metodos) + 1)
        for i, (nome, m) in enumerate(metodos):
            for j, texto in enumerate((nome, self._f(m.Rp), self._f(m.Rl), self._f(m.R), self._f(m.padm),
                                       m.criterio)):
                self.tabela.setItem(i, j, QTableWidgetItem(str(texto)))
        e = r.estrutural
        for j, texto in enumerate(("Estrutural (NBR 6122/6118)", "—", "—", "—", self._f(e.padm),
                                   f"fck {un.formatar_numero(e.fck, 0)} MPa, γc {un.formatar_numero(e.gama_c, 2)}, "
                                   f"σ = {un.formatar_numero(e.sigma, 2)} MPa ≤ {un.formatar_numero(e.sigma_lim, 1)}"
                                   + (" (precisa armar)" if e.precisa_armar else ""))):
            self.tabela.setItem(len(metodos), j, QTableWidgetItem(texto))
        g = r.geometria
        taxa = "" if r.taxa is None else f"; carga de projeto / Padm = {un.formatar_numero(r.taxa, 3)}"
        self.resumo.setText(
            f"<b>{self.nome.text() or 'E1'}</b>: {pm.NOME_TIPO[r.estaca.tipo]}, Ø {un.formatar_numero(g.d * 100, 0)} "
            f"cm, comprimento {un.formatar_numero(g.comprimento, 2)} m (ponta a "
            f"{un.formatar_numero(r.ponta_calculo, 2)} m). <b>Carga admissível adotada: {self._f(r.padm_final)}</b> "
            f"(governa: {r.governante}; geotécnica {self._f(r.padm_geotecnica)}){taxa}.")
        self.avisos.clear()
        for a in r.avisos:
            self.avisos.addItem(nas_unidades_da_tela(a))
        if self.avisos.count() == 0:
            self.avisos.addItem("Sem avisos.")
        texto = ("NÃO ATENDE: a carga de projeto passa da carga admissível" if r.atende is False else
                  f"Padm = {self._f(r.padm_final)}" + (" (atende à carga de projeto)" if r.atende else ""))
        self._armar(r, armado)
        self._mostrar_curva(dados)
        self.estado.definir(ATUALIZADO, texto, nao_atende=r.atende is False)
        return True

    def _limpar(self, motivo: str) -> None:
        """Sem cálculo, a tela não mostra a capacidade, a curva nem o detalhe de outros dados."""
        self.resultado = self.curva = None
        self.resumo.setText("")
        self.tabela.setRowCount(0)
        self.avisos.clear()
        self.grafico_curva.clear()
        self.tabela_curva.setRowCount(0)
        self.texto_curva.setText("")
        self._armar(None, (None, None, motivo))

    def _armar(self, r, armado=None) -> None:
        """Armadura mínima do FundaCalc com a carga de projeto (sem ela, a Padm) e o detalhe; `armado`: o
        (armação, documento, erro) já calculado fora da linha da interface."""
        from estructo_ui.desenho2d.documento_vista import VistaDocumento
        if self.vista is not None:
            self.vista.setParent(None)
            self.vista.deleteLater()
            self.vista = None
        self.verificacoes.setRowCount(0)
        self.armacao = self.documento = None
        if armado is None:
            armado = _armar(r, self.nome.text().strip() or "E1")
        ra, documento, erro = armado
        if erro is not None:
            self.armadura_info.setText(f"Armadura indisponível: {erro}")
            aviso = QLabel(f"Detalhe indisponível: {erro}")
            aviso.setWordWrap(True)
            self.vista = aviso
            self._lugar_detalhe.addWidget(aviso)
            return
        self.documento = documento
        self.armacao = ra
        a = ra.armadura
        self.armadura_info.setText(
            f"Fz = {self._f(ra.fz)} ({'carga de projeto' if ra.fz_informada else 'Padm, sem carga de projeto'}); "
            f"<b>{a.n_barras} Ø {un.formatar_numero(a.phi_l_mm, 1)}</b> (As = {un.formatar_numero(ra.as_cm2, 2)} cm², "
            f"taxa {un.formatar_numero(ra.taxa, 2)} %), estribo Ø {un.formatar_numero(a.phi_t_mm, 1)} c/ "
            f"{un.formatar_numero(a.s_cm, 0)} cm, comprimento armado {un.formatar_numero(ra.comp_adotado, 2)} m "
            f"({ra.comp_motivo}).")
        self.verificacoes.setRowCount(len(ra.verificacoes))
        for i, v in enumerate(ra.verificacoes):
            for j, t in enumerate((v.item, v.calculado, v.limite, "Atende" if v.ok else "Não atende", v.referencia)):
                self.verificacoes.setItem(i, j, QTableWidgetItem(str(t)))
        self.vista = VistaDocumento(self.documento)
        self._lugar_detalhe.addWidget(self.vista)
        self.vista.enquadrar()

    # ------------------------------------------------------------------------------------------------- curva
    def _painel_curva(self) -> QWidget:
        """P.12c-estaca3: gráfico (pyqtgraph) com a profundidade para baixo, como no FundaCalc, e a tabela dos pontos."""
        import pyqtgraph as pg

        from estructo_ui.pilares import curvas  # noqa: F401 (tema do pyqtgraph)
        w = QWidget()
        col = QVBoxLayout(w)
        self.texto_curva = QLabel()
        self.texto_curva.setObjectName("textoCurvaEstaca")
        self.texto_curva.setWordWrap(True)
        self.texto_curva.setTextFormat(Qt.TextFormat.RichText)
        col.addWidget(self.texto_curva)
        self.grafico_curva = pg.PlotWidget()
        self.grafico_curva.setObjectName("graficoCurvaEstaca")
        self.grafico_curva.showGrid(x=True, y=True, alpha=0.18)
        self.grafico_curva.setMenuEnabled(False)
        self.grafico_curva.getPlotItem().hideButtons()
        self.grafico_curva.invertY(True)
        self.grafico_curva.setLabel("left", "Profundidade da ponta (m)")
        self.grafico_curva.setLabel("bottom", f"Carga admissível ({self.u_forca})")
        self.tabela_curva = QTableWidget(0, 7)
        self.tabela_curva.setObjectName("tabelaCurvaEstaca")
        self.tabela_curva.setHorizontalHeaderLabels(
            ("Ponta (m)", "L (m)", "Aoki", "Décourt", "Teixeira", "Estrutural", "Adotada"))
        for j, dica in enumerate(("", "comprimento a partir do topo", "Aoki-Velloso", "Décourt-Quaresma", "Teixeira",
                                  "carga estrutural (NBR 6122/6118)", "carga admissível adotada")):
            if dica:
                self.tabela_curva.horizontalHeaderItem(j).setToolTip(dica)
        self.tabela_curva.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_curva.verticalHeader().setVisible(False)
        self.tabela_curva.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabela_curva.horizontalHeader().setMinimumSectionSize(58)
        divisor = QSplitter()
        divisor.addWidget(self.grafico_curva)
        divisor.addWidget(self.tabela_curva)
        divisor.setStretchFactor(0, 3)
        divisor.setStretchFactor(1, 2)
        divisor.setSizes([500, 580])
        col.addWidget(divisor, 1)
        nota = QLabel("Cada ponto é o cálculo do FundaCalc com a ponta naquela cota do SPT (a partir de 1 m de fuste). "
                      "Trecho cinza: comprimento abaixo do mínimo do tipo, só para representar a estaca inteira. "
                      "Sem SPT abaixo da ponta, Décourt-Quaresma e Teixeira usam as leituras disponíveis.")
        nota.setWordWrap(True)
        nota.setObjectName("notaCurvaEstaca")
        col.addWidget(nota)
        return w

    def _mostrar_curva(self, dados: ce.DadosEstacaIsolada) -> None:
        import pyqtgraph as pg
        from PySide6.QtGui import QBrush, QColor

        from estructo_ui.tema import CORES
        g = self.grafico_curva
        g.clear()
        self.tabela_curva.setRowCount(0)
        self.curva = None
        try:
            c = ce.curva(dados)
        except ValueError as erro:
            self.texto_curva.setText(f"<span style='color:{CORES.vermelho}'>Curva indisponível: {erro}</span>")
            return
        self.curva = c
        if g.plotItem.legend is None:
            g.addLegend(offset=(10, -10))          # embaixo à esquerda: a curva desce para a direita
        else:
            g.plotItem.legend.clear()

        def k(v):
            return un.de_interna(v, "forca", self.u_forca)

        z = [p.ponta for p in c.pontos]
        series = [("Aoki-Velloso", [p.aoki for p in c.pontos], "#2F6DB5", Qt.PenStyle.SolidLine, 1.8),
                  ("Décourt-Quaresma", [p.decourt for p in c.pontos], "#B4865C", Qt.PenStyle.SolidLine, 1.8)]
        if all(p.teixeira is not None for p in c.pontos):
            series.append(("Teixeira", [p.teixeira for p in c.pontos], CORES.verde_ok, Qt.PenStyle.SolidLine, 1.8))
        series += [("Estrutural", [p.estrutural for p in c.pontos], CORES.texto_secundario, Qt.PenStyle.DashLine, 1.4),
                   ("Adotada", [p.admissivel for p in c.pontos], CORES.petroleo, Qt.PenStyle.SolidLine, 3.2)]
        zmin_ok = c.topo + c.comprimento_minimo
        if any(c.curto(p) for p in c.pontos):
            faixa = pg.LinearRegionItem((c.topo, zmin_ok), orientation="horizontal", movable=False,
                                        brush=QBrush(QColor(0, 0, 0, 18)), pen=pg.mkPen(None))
            faixa.setZValue(-20)
            g.addItem(faixa)
        for nome, v, cor, estilo, largura in series:
            g.plot([k(x) for x in v], z, name=nome, pen=pg.mkPen(cor, width=largura, style=estilo),
                   symbol="o", symbolSize=5 if nome != "Adotada" else 7, symbolBrush=cor, symbolPen=pg.mkPen(cor))
        vermelho = pg.mkPen(CORES.vermelho, width=2.0, style=Qt.PenStyle.DashLine)
        g.addItem(pg.InfiniteLine(c.ponta_adotada, angle=0, pen=vermelho,
                                  label=f"ponta adotada {un.formatar_numero(c.ponta_adotada, 2)} m",
                                  labelOpts={"position": 0.92, "color": CORES.vermelho, "anchors": [(1, 1), (1, 1)]}))
        if c.carga_projeto is not None:
            g.addItem(pg.InfiniteLine(k(c.carga_projeto), angle=90,
                                      pen=pg.mkPen(CORES.ambar, width=2.0, style=Qt.PenStyle.DashLine),
                                      label="carga de projeto",
                                      labelOpts={"position": 0.06, "color": CORES.ambar, "anchors": [(1, 0), (1, 0)]}))
            if c.ponta_minima is not None:
                p = next(p for p in c.pontos if p.ponta == c.ponta_minima)
                g.plot([k(p.admissivel)], [p.ponta], pen=None, symbol="star", symbolSize=16,
                       symbolBrush=CORES.ambar, symbolPen=pg.mkPen(CORES.texto))
        g.setYRange(c.topo, c.fim_sondagem, padding=0.03)
        g.setXRange(0, max(k(max(p.aoki, p.decourt, p.teixeira or 0.0, p.estrutural, c.carga_projeto or 0.0))
                           for p in c.pontos), padding=0.05)

        self.tabela_curva.setRowCount(len(c.pontos))
        cinza = QColor(CORES.texto_desabilitado)
        casas = un.casas_de_apresentacao("forca", 2)
        for i, p in enumerate(c.pontos):
            textos = (un.formatar_numero(p.ponta, 2), un.formatar_numero(p.ponta - c.topo, 2),
                      *("—" if v is None else un.formatar_numero(k(v), casas)
                        for v in (p.aoki, p.decourt, p.teixeira, p.estrutural, p.admissivel)))
            for j, t in enumerate(textos):
                item = QTableWidgetItem(t)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if c.curto(p):
                    item.setForeground(cinza)
                if abs(p.ponta - c.ponta_adotada) < 1e-6 or p.ponta == c.ponta_minima:
                    f = item.font()
                    f.setBold(True)
                    item.setFont(f)
                self.tabela_curva.setItem(i, j, item)
        txt = (f"Curva de {un.formatar_numero(c.pontos[0].ponta, 2)} a {un.formatar_numero(c.pontos[-1].ponta, 2)} m "
               + (" (fim da sondagem)" if abs(c.pontos[-1].ponta - c.fim_sondagem) < 1e-6 else
                  f" (a sondagem vai a {un.formatar_numero(c.fim_sondagem, 2)} m; abaixo o FundaCalc recusa a ponta)")
               + f"; comprimento mínimo do tipo {un.formatar_numero(c.comprimento_minimo, 2)} m.")
        if c.carga_projeto is not None:
            if c.ponta_minima is None:
                txt += (f" <b><span style='color:{CORES.vermelho}'>Nenhuma ponta até o fim da sondagem atende à carga "
                        f"de projeto de {self._f(c.carga_projeto)}.</span></b>")
            else:
                txt += (f" <b>Carga de projeto {self._f(c.carga_projeto)}: ponta mínima a "
                        f"{un.formatar_numero(c.ponta_minima, 2)} m</b> (L = "
                        f"{un.formatar_numero(c.ponta_minima - c.topo, 2)} m).")
        self.texto_curva.setText(txt)


def _armar(r, nome: str):
    """(armação, documento, erro): armadura mínima com a carga de projeto (sem ela, a Padm) e o detalhe."""
    try:
        ra = ce.armar(r, r.estaca.carga_projeto)
        return ra, ce.documento(r, ra, nome), None
    except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
        return None, None, erro


def _calcular_e_armar(dados, nome: str):
    """Parte de domínio do Calcular (sem Qt), para rodar fora da linha da interface."""
    r = ce.calcular(dados)
    return r, _armar(r, nome)
