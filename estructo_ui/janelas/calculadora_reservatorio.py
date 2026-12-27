"""RS.3: calculadora de reservatórios de concreto (Ferramentas › Calculadora › Reservatório, botão `calculadora.reservatorio`),
pedido do Eng. Rodrigo em 23/12/2026: enterrados, semienterrados, apoiados e suspensos, com modelos prontos de 1 a 4 células.

À esquerda, o modelo pronto e as medidas (`modelos_reservatorio.DadosReservatorio`), com a planta e o corte ao vivo; à
direita, a janela de cálculo da piscina lançada (`janelas.calculo_piscina.JanelaCalculoPiscina`: verificações, tensões no
solo, esforços, armaduras e memória) e a aba «Barras», em que o usuário troca a barra de cada face. A tela não calcula.

RS.4, vínculo com o edifício: «Lançar no modelador» leva o reservatório ao pavimento aberto; aberta a partir de um
reservatório lançado, a calculadora calcula com o edifício (vigas e pilares do suspenso, solo e critérios dele) e «Aplicar
no modelo» grava as medidas e as barras por comando de domínio.
"""
from __future__ import annotations

import math
from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea,
    QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import comandos_reservatorio as cr
from estructo.modelo import modelos_reservatorio as mr
from estructo.modelo.piscinas import SITUACOES
from estructo.piscinas import dimensionamento as dp
from estructo_ui.exportar_calculadora import ErroExportacao, Exportador
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, FaixaEstado, FaixaInfo, aplicar_estilo, botao_principal,
    campo_numero, secao_formulario)
from estructo_ui.janelas.calculo_piscina import JanelaCalculoPiscina
from estructo_ui.janelas.croqui_reservatorio import CroquiReservatorio

MAX_X, MAX_Y = 6, 3
PERSONALIZADO = "Personalizado"
DO_CALCULO = "do cálculo"
COLUNAS_BARRAS = ("Peça", "Direção", "Face", "As nec. (cm²/m)", "ø (mm)", "Espaçamento (cm)", "As (cm²/m)", "Situação")
NOTA = "Medidas à esquerda; barras na aba «Barras». Clique em Calcular (F5) depois de mudar."


class _Vaos(QWidget):
    """O número de células numa direção e a medida interna de cada uma."""

    def __init__(self, maximo: int, mudou: Callable[[], None], nome: str) -> None:
        super().__init__()
        self.setObjectName(nome)
        self.numero = QSpinBox()
        self.numero.setRange(1, maximo)
        self.numero.setMaximumWidth(64)
        self.campos = [campo_numero(0.40, 30.0, 3.0, 2, "m") for _ in range(maximo)]
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        topo = QHBoxLayout()
        topo.addWidget(self.numero)
        topo.addWidget(self.campos[0], 1)
        col.addLayout(topo)
        for c in self.campos[1:]:
            linha = QHBoxLayout()
            linha.addSpacing(70)
            linha.addWidget(c, 1)
            col.addLayout(linha)
        self._origem: list[tuple] = []                       # (valor mostrado, valor de entrada) de cada célula
        self._mostrar()
        self.numero.valueChanged.connect(self._mostrar)
        for w in (self.numero, *self.campos):
            w.valueChanged.connect(lambda *_: mudou())

    def _mostrar(self, *_args) -> None:
        for k, c in enumerate(self.campos):
            c.setVisible(k < self.numero.value())

    def valores(self) -> list[float]:
        """As medidas das células; a que ninguém mudou volta exata, sem o arredondamento do campo."""
        vistos = [c.value() for c in self.campos[:self.numero.value()]]
        originais = self._origem + [(None, None)] * (len(vistos) - len(self._origem))
        return [original if v == visto else round(v, 4) for v, (visto, original) in zip(vistos, originais)]

    def definir(self, valores) -> None:
        for c, v in zip(self.campos, valores):
            c.setValue(v)
        self._origem = [(c.value(), v) for c, v in zip(self.campos, valores)]     # o campo mostra 2 casas
        for c in self.campos[len(valores):]:
            c.setValue(valores[-1])
        self.numero.setValue(len(valores))


class CalculadoraReservatorio(QWidget):
    """`criterios`: os do projeto aberto ou () para os padrões. `vinculo`: (projeto, edifício, pavimento, piscina) do
    reservatório lançado, ou None. `lancar(dados, barras)` e `aplicar(dados, barras)`: ações no modelador, que devolvem se
    foram aceitas; sem elas os botões não aparecem."""

    def __init__(self, criterios=(), parent: QWidget | None = None, calcular_ao_abrir: bool = True, *, vinculo=None,
                 lancar: Callable | None = None, aplicar: Callable | None = None,
                 abrir_detalhe: Callable | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de reservatórios")
        self.setObjectName("calculadoraReservatorio")
        self.resize(1680, 980)
        self.criterios = list(criterios)
        self.vinculo, self._lancar, self._aplicar, self._abrir_detalhe = vinculo, lancar, aplicar, abrir_detalhe
        self.barras: dict[str, list[float]] = {}
        self.calculo: JanelaCalculoPiscina | None = None
        self._modelo = None                                  # (projeto, edifício, pavimento, piscina) do último cálculo
        self._documentos: list | None = None
        self._editor = None
        self._carregando = True
        self._origem: dict[str, tuple] = {}
        self.u_pressao = un.unidade_de_apresentacao("pressao")
        self.u_peso = un.unidade_de_apresentacao("peso_especifico")
        self._campos()
        self._montar()
        if vinculo is None:
            self.modelo_pronto.setCurrentText("Enterrado, 1 célula")
            self._carregar(mr.modelo("Enterrado, 1 célula"))
        else:
            _p, ed, pav, pis = vinculo
            self.barras = {k: list(v) for k, v in pis.barras_adotadas.items()}
            self._carregar(mr.dados_do_modelo(ed, pav, pis))
            self.nome.setEnabled(False)
        if calcular_ao_abrir:
            self.calcular()

    # --- montagem ----------------------------------------------------------------------------------------------------
    def _campos(self) -> None:
        d = mr.DadosReservatorio()
        m = lambda a, b, casas=2: campo_numero(a, b, a, casas, "m")                    # noqa: E731
        pressao = lambda mx=1e4: campo_numero(0.0, mx, 0.0, 2, self.u_pressao)          # noqa: E731
        self.modelo_pronto = QComboBox()
        self.modelo_pronto.setObjectName("modeloReservatorio")
        self.modelo_pronto.addItems([*mr.MODELOS, PERSONALIZADO])
        self.modelo_pronto.setMaxVisibleItems(24)
        self.nome = QLineEdit(d.nome)
        self.situacao = QComboBox()
        self.situacao.setObjectName("situacaoReservatorio")
        self.situacao.addItems(SITUACOES)
        self.enterrado = m(0.10, 15.0)
        self.enterrado.setToolTip("Da face inferior do fundo ao terreno")
        self.vaos_x = _Vaos(MAX_X, self._entrada_mudou, "vaosX")
        self.vaos_y = _Vaos(MAX_Y, self._entrada_mudou, "vaosY")
        self.altura = m(0.60, 15.0)
        self.altura.setToolTip("Da face inferior do fundo ao topo das paredes")
        self.parede, self.fundo = m(0.10, 1.5, 3), m(0.10, 2.0, 3)
        self.misula = m(0.0, 1.0)
        self.aba = m(0.0, 3.0)
        self.aba.setToolTip("Fundo além da face externa das paredes; o solo sobre ela ajuda contra a flutuação")
        self.folga = m(0.0, 3.0)
        self.folga.setToolTip("Da face inferior da tampa (ou do topo da parede, sem tampa) ao nível d'água")
        self.tampa = m(0.0, 1.0, 3)
        self.tampa.setSpecialValueText("Sem tampa")
        self.defasagem = m(0.0, 1.0, 3)
        self.defasagem.setToolTip("Topo da tampa abaixo do topo das paredes do contorno")
        self.abertura = m(0.0, 3.0)
        self.abertura.setSpecialValueText("Sem abertura")
        self.abertura_dist = m(0.0, 10.0)
        self.abertura_dist.setToolTip("Do canto interno da célula ao centro da abertura")
        self.sc_tampa, self.sc_fundo, self.sc_terreno = pressao(), pressao(), pressao()
        self.gama = campo_numero(0.1, 40.0, 1.0, 3, self.u_peso)
        self.phi = campo_numero(0.0, 50.0, 0.0, 1, "°")
        self.phi.setToolTip("Empuxo em repouso: K0 = 1 − sen φ'")
        self.com_lencol = QCheckBox("Lençol freático a")
        self.lencol = m(0.0, 30.0)
        self.lencol.setToolTip("Profundidade abaixo do terreno")
        self.com_lencol.toggled.connect(self.lencol.setEnabled)
        self.lencol.setEnabled(False)
        self.sigma = pressao()
        self.kv = campo_numero(100.0, 1e6, 10000.0, 0, "kN/m³")
        self.fck = campo_numero(20.0, 90.0, 30.0, 0, "MPa")
        self._numeros = {                                    # campo dos dados → (campo da tela, grandeza da unidade)
            "enterrado": (self.enterrado, None), "altura": (self.altura, None), "parede": (self.parede, None),
            "fundo": (self.fundo, None), "misula": (self.misula, None), "aba": (self.aba, None),
            "folga_agua": (self.folga, None), "tampa": (self.tampa, None), "defasagem_tampa": (self.defasagem, None),
            "abertura": (self.abertura, None), "abertura_dist": (self.abertura_dist, None),
            "sobrecarga_tampa": (self.sc_tampa, "pressao"), "sobrecarga_fundo": (self.sc_fundo, "pressao"),
            "sobrecarga_terreno": (self.sc_terreno, "pressao"), "gama": (self.gama, "peso_especifico"),
            "tensao_admissivel": (self.sigma, "pressao"), "kv": (self.kv, None), "fck": (self.fck, None)}

    def _montar(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(8)
        cab = self.cabecalho = CabecalhoFerramenta(self._titulo())
        self.editor_bt = QPushButton("Abrir no editor de armaduras")
        self.editor_bt.setObjectName("abrirEditorReservatorio")
        self.menu_editor = QMenu(self.editor_bt)
        self.menu_editor.aboutToShow.connect(self._encher_menu)
        self.editor_bt.setMenu(self.menu_editor)
        cab.adicionar_acao(self.editor_bt)
        self.modelo_bt = None
        if self._lancar is not None or self._aplicar is not None:
            self.modelo_bt = QPushButton("Aplicar no modelo" if self.vinculo is not None else "Lançar no modelador")
            self.modelo_bt.setObjectName("reservatorioNoModelo")
            self.modelo_bt.clicked.connect(lambda *_: self.gravar_no_modelo())
            cab.adicionar_acao(self.modelo_bt)
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setObjectName("calcularReservatorio")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.clicked.connect(lambda *_: self.calcular())
        cab.adicionar_acao(self.calcular_bt)
        self.exportador = Exportador(self, "Calculadora de reservatórios", documentos=self.documentos_do_detalhe,
                                     nome=lambda: self.nome.text().strip()).no_cabecalho(cab)
        raiz.addWidget(cab)
        self.estado = FaixaEstado()
        raiz.addWidget(self.estado)
        raiz.addWidget(FaixaInfo("Cascas nas paredes, no fundo e na tampa; fundo em apoio elástico, ou nas vigas e pilares "
                                 "se suspenso. NBR 6118, NBR 6122.", f"m, {self.u_pressao}, MPa"))
        divisor = QSplitter(Qt.Orientation.Horizontal)
        divisor.addWidget(self._lateral())
        dir_ = QWidget()
        self.lado = QVBoxLayout(dir_)
        self.lado.setContentsMargins(0, 0, 8, 8)
        self.erro = QLabel("")
        self.erro.setObjectName("erroReservatorio")
        self.erro.setWordWrap(True)
        self.erro.hide()
        self.lado.addWidget(self.erro)
        self.tabela = QTableWidget(0, len(COLUNAS_BARRAS))
        self.tabela.setObjectName("barrasReservatorio")
        self.tabela.setHorizontalHeaderLabels(COLUNAS_BARRAS)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.verticalHeader().setDefaultSectionSize(38)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        divisor.addWidget(dir_)
        divisor.setSizes([470, 1210])
        divisor.setStretchFactor(1, 1)
        raiz.addWidget(divisor, 1)
        aplicar_estilo(self)

    def _lateral(self) -> QWidget:
        lat = QWidget()
        col = QVBoxLayout(lat)
        col.setContentsMargins(8, 0, 0, 8)
        self.croqui = CroquiReservatorio()
        col.addWidget(self.croqui, 4)
        dentro = QWidget()
        f = QVBoxLayout(dentro)
        f.setContentsMargins(0, 0, 4, 0)
        lenc = QWidget()
        hl = QHBoxLayout(lenc)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(self.com_lencol)
        hl.addWidget(self.lencol, 1)
        self.sec_solo = secao_formulario("Solo", "≋", (
            ("γ do aterro", self.gama), ("φ'", self.phi), ("Sobrecarga no terreno", self.sc_terreno), (None, lenc),
            ("σadm", self.sigma), ("kv", self.kv)))
        self.sec_tampa = secao_formulario("Tampa e aberturas", "▤", (
            ("Espessura", self.tampa), ("Rebaixo da tampa", self.defasagem), ("Lado da abertura", self.abertura),
            ("Centro ao canto", self.abertura_dist)))
        for sec in (
            secao_formulario("Reservatório", "▭", (("Modelo pronto", self.modelo_pronto), ("Nome", self.nome),
                                                   ("Situação", self.situacao), ("Parte enterrada", self.enterrado))),
            secao_formulario("Células (medidas internas)", "⊞", (("Em x", self.vaos_x), ("Em y", self.vaos_y))),
            secao_formulario("Seção", "⊔", (("Altura total", self.altura), ("Paredes", self.parede), ("Fundo", self.fundo),
                                            ("Mísula", self.misula), ("Aba do fundo", self.aba),
                                            ("Folga da água", self.folga))),
            self.sec_tampa,
            secao_formulario("Cargas e concreto", "↓", (("Sobrecarga na tampa", self.sc_tampa),
                                                        ("Sobrecarga no fundo", self.sc_fundo), ("fck", self.fck))),
            self.sec_solo):
            f.addWidget(sec)
        f.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setWidget(dentro)
        col.addWidget(rolagem, 5)
        self.modelo_pronto.activated.connect(lambda *_: self.escolher_modelo(self.modelo_pronto.currentText()))
        self.situacao.currentIndexChanged.connect(self._entrada_mudou)
        self.com_lencol.toggled.connect(self._entrada_mudou)
        self.lencol.valueChanged.connect(self._entrada_mudou)
        self.phi.valueChanged.connect(self._entrada_mudou)
        for campo, _g in self._numeros.values():
            campo.valueChanged.connect(self._entrada_mudou)
        return lat

    # --- dados ---------------------------------------------------------------------------------------------------------
    def escolher_modelo(self, nome: str) -> None:
        """O modelo pronto nos campos; o nome do reservatório fica."""
        if nome in mr.MODELOS:
            d = mr.modelo(nome)
            d.nome = self.nome.text().strip() or d.nome
            self.barras = {}
            self._carregar(d)
            self._entrada_mudou(do_modelo=True)

    def _carregar(self, d: mr.DadosReservatorio) -> None:
        self._carregando = True
        self.nome.setText(d.nome)
        self.situacao.setCurrentText(d.situacao)
        self.vaos_x.definir(d.vaos_x)
        self.vaos_y.definir(d.vaos_y)
        for chave, (campo, grandeza) in self._numeros.items():
            v = getattr(d, chave)
            campo.setValue(un.de_interna(v, grandeza, {"pressao": self.u_pressao, "peso_especifico": self.u_peso}[grandeza])
                           if grandeza else v)
        self.phi.setValue(math.degrees(d.phi))
        # o campo mostra o valor arredondado na unidade da tela; enquanto ninguém mexe nele, vale o de origem
        self._origem = {c: (w.value(), getattr(d, c)) for c, (w, _g) in self._numeros.items()}
        self._origem["phi"] = (self.phi.value(), d.phi)
        self.com_lencol.setChecked(d.profundidade_lencol is not None)
        self.lencol.setValue(d.profundidade_lencol if d.profundidade_lencol is not None else 1.0)
        self._origem["profundidade_lencol"] = (self.lencol.value(), d.profundidade_lencol or 1.0)
        self._carregando = False
        achado = next((n for n, m in mr.MODELOS.items() if {**vars(m), "nome": ""} == {**vars(self.dados()), "nome": ""}),
                      PERSONALIZADO)
        self.modelo_pronto.setCurrentText(achado)
        self._atualizar_figura()

    def dados(self) -> mr.DadosReservatorio:
        unidade = {"pressao": self.u_pressao, "peso_especifico": self.u_peso}

        def valor(chave, tela, interno):
            visto, original = self._origem.get(chave, (None, None))
            return original if visto == tela else round(interno, 6)
        k = {c: valor(c, w.value(), un.para_interna(w.value(), g, unidade[g]) if g else w.value())
             for c, (w, g) in self._numeros.items()}
        return mr.DadosReservatorio(
            nome=self.nome.text().strip() or "RES1", situacao=self.situacao.currentText(), vaos_x=self.vaos_x.valores(),
            vaos_y=self.vaos_y.valores(), phi=valor("phi", self.phi.value(), math.radians(self.phi.value())),
            profundidade_lencol=valor("profundidade_lencol", self.lencol.value(), self.lencol.value())
            if self.com_lencol.isChecked() and
            self.situacao.currentText() != "Suspenso" else None, **k)

    def _entrada_mudou(self, *_args, do_modelo: bool = False) -> None:
        if self._carregando:
            return
        if not do_modelo:
            self.modelo_pronto.setCurrentText(PERSONALIZADO)
        self._atualizar_figura()
        self._desatualizar()

    def _desatualizar(self) -> None:
        if self.calculo is not None and self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def _atualizar_figura(self) -> None:
        d = self.dados()
        self.enterrado.setEnabled(d.situacao == "Semienterrado")
        self.sec_solo.setVisible(d.situacao != "Suspenso")
        for w in (self.defasagem, self.abertura, self.abertura_dist, self.sc_tampa):
            w.setEnabled(d.tampa > 0)
        erros = d.erros()
        self.croqui.definir(d if d.lamina > 0 else None, " ".join(erros))
        self.erro.setText("⚠ " + " ".join(erros) if erros else "")
        self.erro.setVisible(bool(erros))

    # --- cálculo ---------------------------------------------------------------------------------------------------------
    def _montar_modelo(self):
        """(projeto, edifício, pavimento, piscina) a calcular: provisório ou uma cópia rasa do edifício com as medidas."""
        d = self.dados()
        if d.erros():
            raise ValueError(" ".join(d.erros()))
        if self.vinculo is None:
            pav = Pavimento(nome="Reservatório", cota=0.0)
            ed = Edificio(pavimentos=[pav])
            cm.aplicar(ed, cr.lancar(ed, pav.id, d, (0.0, 0.0), self.barras))
            return Projeto(edificios=[ed], criterios=self.criterios), ed, pav, pav.piscinas[0]
        projeto, ed, pav, pis = self.vinculo
        dif = cr.atualizar(ed, pis.id, d, self.barras)
        return (projeto, ed, pav, pis) if dif.vazia else (projeto, *cr.previa(ed, dif))

    def calcular(self) -> bool:
        try:
            self._modelo = self._montar_modelo()
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            self.erro.show()
            self.estado.definir(FALHA, str(erro))
            return False
        aba = self.calculo.abas.tabText(self.calculo.abas.currentIndex()) if self.calculo is not None else ""
        self.tabela.setParent(None)                         # a aba «Barras» passa para a janela nova
        if self.calculo is not None:
            self.calculo.hide()
            self.calculo.setParent(None)
            self.calculo.deleteLater()
        self._documentos = None
        self.calculo = JanelaCalculoPiscina(*self._modelo, parent=self, nota=NOTA)
        self.calculo.recalcular_bt.hide()
        self.calculo.abas.insertTab(1, self.tabela, "Barras")
        abas = self.calculo.abas
        abas.setCurrentIndex(next((k for k in range(abas.count()) if abas.tabText(k) == aba and abas.isTabVisible(k)),
                                  2 if self.situacao.currentText() == "Suspenso" else 0))
        self.lado.addWidget(self.calculo, 1)
        c = self.calculo.calculo
        if c is None:
            self.estado.definir(FALHA, self.calculo.resumo.text())
            return False
        self._encher_barras()
        if c.atende:
            self.estado.definir(ATUALIZADO, "todas as verificações atendem")
        else:
            nao = ", ".join(v.item for v in c.verificacoes() if not v.atende)
            self.estado.definir(ATUALIZADO, f"não atende: {nao}", nao_atende=True)
        return True

    @property
    def resultado(self):
        return self.calculo.calculo if self.calculo is not None else None

    # --- barras adotadas ---------------------------------------------------------------------------------------------
    def _encher_barras(self) -> None:
        n = lambda v, k=2: f"{v:.{k}f}".replace(".", ",")                      # noqa: E731
        arm = self.resultado.dimensionamento.armaduras
        self.tabela.clearContents()
        self.tabela.setRowCount(len(arm))
        for i, a in enumerate(arm):
            chave = f"{a.superficie}|{a.direcao}|{a.rotulo}"
            fixa = self.barras.get(chave)
            vertical = "vertical" if not self._e_laje(a.superficie) else "em y"
            horizontal = "horizontal" if not self._e_laje(a.superficie) else "em x"
            textos = {0: a.superficie, 1: horizontal if a.direcao == "a" else vertical, 2: a.rotulo, 3: n(a.as_nec),
                      6: n(a.barra.area) if a.barra else "—",
                      7: ("Atende" if a.atende and a.barra else "Não atende") + (" (adotada)" if fixa else "")}
            for j, t in textos.items():
                cel = QTableWidgetItem(t)
                cel.setFlags(cel.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.tabela.setItem(i, j, cel)
            fi = QComboBox()
            fi.addItem(f"{a.barra.diametro:g} ({DO_CALCULO})".replace(".", ",") if a.barra and not fixa else DO_CALCULO, None)
            fi.setMinimumWidth(150)
            for b in dp.BITOLAS_RESERVATORIO:
                fi.addItem(f"{b:g}".replace(".", ","), b)
            esp = campo_numero(5.0, 30.0, 100 * (fixa[1] if fixa else a.barra.espacamento if a.barra else 0.15), 1)
            if fixa:
                fi.setCurrentIndex(max(0, fi.findData(fixa[0])))
            esp.setEnabled(bool(fixa))
            fi.currentIndexChanged.connect(lambda _k, c=chave, f=fi, e=esp: self._barra_mudou(c, f, e))
            esp.valueChanged.connect(lambda _v, c=chave, f=fi, e=esp: self._barra_mudou(c, f, e))
            self.tabela.setCellWidget(i, 4, fi)
            self.tabela.setCellWidget(i, 5, esp)

    def _e_laje(self, nome: str) -> bool:
        return not any(p.nome == nome for p in self.resultado.entrada.paredes)

    def _barra_mudou(self, chave: str, fi: QComboBox, esp: QDoubleSpinBox) -> None:
        phi = fi.currentData()
        esp.setEnabled(phi is not None)
        if phi is None:
            self.barras.pop(chave, None)
        else:
            self.barras[chave] = [float(phi), round(esp.value() / 100, 4)]
        self._desatualizar()

    # --- saídas ----------------------------------------------------------------------------------------------------------
    def documentos_do_detalhe(self) -> list:
        """Fôrma, folhas das paredes e plantas do fundo e da tampa do último cálculo, com o que o editor mudou."""
        from estructo.aplicacoes import reservatorio_desenho as rd
        if self.resultado is None:
            raise ErroExportacao("Sem resultado: clique em Calcular (F5).")
        if self._documentos is None:
            try:
                self._documentos = rd.documentos(self.resultado)
            except (ValueError, StopIteration) as erro:
                raise ErroExportacao(f"O detalhe do reservatório não sai: {erro}") from erro
        return self._documentos

    def _encher_menu(self) -> None:
        self.menu_editor.clear()
        try:
            if self.estado.estado != ATUALIZADO and not self.calcular():
                return
            docs = self.documentos_do_detalhe()
        except ErroExportacao as erro:
            self.menu_editor.addAction(str(erro)).setEnabled(False)
            return
        for k, doc in enumerate(docs):
            self.menu_editor.addAction(doc.nome).triggered.connect(lambda _c=False, i=k: self.abrir_editor(i))

    def abrir_editor(self, indice: int = 1):
        """A folha `indice` no editor de armaduras. Do reservatório lançado, abre a do projeto quando ela já foi gerada e
        o modelo não mudou; senão, a do cálculo da tela. A barra mudada no editor volta para a aba «Barras»."""
        from estructo.aplicacoes import reservatorio_desenho as rd
        from estructo.desenho import verificacao as vf
        from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
        docs = self.documentos_do_detalhe()
        doc = docs[indice]
        if self._abrir_detalhe is not None and self._sem_mudanca() and self._abrir_detalhe(doc.nome):
            return None
        projeto, ed, _pav, _pis = self._modelo
        if self.vinculo is not None:                         # nunca no projeto aberto: a edição daqui é só da tela
            import copy
            ed = copy.copy(ed)
        ed.documentos = docs
        janela = self._editor = JanelaDocumentoProjeto(doc, self, projeto=projeto, edificio=ed)
        if not janela.exec():
            return janela
        campos = janela.campos_alterados()
        if campos:
            novas = rd.barras_do_editor(doc, campos.get("objetos", []))
            cm.aplicar(ed, vf.alterar_detalhe(ed, doc.id, **campos))
            if novas:
                self.barras.update(novas)
                self.calcular()
        return janela

    def vincular(self, vinculo, aplicar: Callable, abrir_detalhe: Callable) -> None:
        """O reservatório acabou de ser lançado: a mesma janela passa a trabalhar com ele."""
        _p, ed, pav, pis = vinculo
        self.vinculo, self._aplicar, self._abrir_detalhe = vinculo, aplicar, abrir_detalhe
        self.barras = {k: list(v) for k, v in pis.barras_adotadas.items()}
        self._carregar(mr.dados_do_modelo(ed, pav, pis))
        self.nome.setEnabled(False)
        self.modelo_bt.setText("Aplicar no modelo")
        self.cabecalho.titulo.setText(self._titulo())
        self.estado.definir(DESATUALIZADO, f"{pis.nome} lançado em {pav.nome}; Calcular (F5) usa o edifício")

    def _titulo(self) -> str:
        return "Calculadora de reservatórios" if self.vinculo is None else \
            f"Reservatório {self.vinculo[3].nome} ({self.vinculo[2].nome})"

    def _sem_mudanca(self) -> bool:
        if self.vinculo is None:
            return False
        _p, ed, _pav, pis = self.vinculo
        return cr.atualizar(ed, pis.id, self.dados(), self.barras).vazia

    def gravar_no_modelo(self) -> bool:
        """«Lançar no modelador» ou «Aplicar no modelo», depois de calcular com os dados da tela."""
        if self.estado.estado != ATUALIZADO and not self.calcular():
            return False
        acao = self._aplicar if self.vinculo is not None else self._lancar
        return bool(acao is not None and acao(self.dados(), dict(self.barras)))
