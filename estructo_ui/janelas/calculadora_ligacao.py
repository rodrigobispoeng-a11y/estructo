"""PRE.6c: calculadora da ligação viga-pilar pré-moldada (NBR 9062:2017, 5.1.2.6 a 5.1.2.10; ADR-0022).

Dá a rigidez da ligação no momento negativo, αR, a classe, o momento limite e o fator f do pórtico (o do TQS PREO). Abre pela aba
Calculadora, isolada, ou por Modelo › Vigas › Ligações › Ligação pré-moldada, com a ponta da viga: aí a geometria vem do modelo e
«Aplicar na viga» grava o fator. A tela não calcula: monta a entrada de `concreto.ligacao_viga_pilar` e converte unidades.
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QPushButton, QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.concreto import ligacao_viga_pilar as lvp
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (ATUALIZADO, FALHA, CabecalhoFerramenta, CartaoIndicador, FaixaEstado, FaixaInfo,
                                            aplicar_estilo, botao_calcular, campo_numero, cartao, marcar_desatualizado,
                                            secao_formulario)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiLigacao
from estructo_ui.janelas.esquema_3d import QuadroEsquema

TITULO = "Calculadora da ligação viga-pilar"
CARGA_DO_EXEMPLO = 40.0                  # kN/m, só na calculadora isolada
DO_MODELO = "Vem do modelo: mude na viga, no pilar ou no consolo"
NOTA = ("f é o fator da ponta da viga no pórtico, o mesmo do TQS: K/(K + 3·E·I/L). αR é o da NBR 9062, com a rigidez reduzida da "
        "viga e o vão entre os centros de giro. São a mesma ligação em duas medidas, e os números são diferentes.")


def _tabela(colunas, nome: str) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setObjectName(nome)
    t.setHorizontalHeaderLabels(colunas)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(28)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    return t


class CalculadoraLigacao(QWidget):
    """`ponta`: a `modelo.ligacao_calculada.PontaDaViga` escolhida no modelo; `ao_aplicar(ponta, dados) -> bool` grava o fator."""

    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True, ponta=None, ao_aplicar=None) -> None:
        super().__init__(parent)
        aplicar_estilo(self, so_folha=True)
        self.setWindowTitle(TITULO)
        self.resize(1400, 900)
        self.resultado: lvp.ResultadoLigacao | None = None
        self.ponta, self.ao_aplicar = ponta, ao_aplicar
        self.u_momento = un.unidade_de_apresentacao("momento")
        self.u_carga = un.unidade_de_apresentacao("forca_por_comprimento")
        self.u_inercia = un.unidade_de_apresentacao("inercia")
        d = ponta.dados if ponta is not None else replace(lvp.DadosLigacao(), qd=CARGA_DO_EXEMPLO)

        self.nome = QLineEdit(d.nome)
        self.tipologia = QComboBox()
        for k, t in lvp.TIPOLOGIAS.items():
            self.tipologia.addItem(f"{k}. {t.nome}", k)
        self.tipologia.setCurrentIndex(self.tipologia.findData(d.tipologia))
        self.tipologia.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.tipologia.setToolTip("As ligações de rigidez conhecida da NBR 9062, 5.1.2.10: como a armadura de cima atravessa o pilar "
                                  "e como a viga se apoia no consolo")
        self.luva = QCheckBox("Barras com luva rosqueada (senão, bainha)")
        self.luva.setChecked(d.luva)
        self.n_dentro = campo_numero(1, 40, d.n_dentro, 0)
        self.phi_dentro = campo_numero(5, 40, d.phi_dentro, 1, "mm")
        self.n_fora = campo_numero(0, 40, d.n_fora, 0)
        self.n_fora.setToolTip("Barras de continuidade na capa, ao lado do pilar. Pelo menos metade da armadura atravessa o pilar")
        self.phi_fora = campo_numero(5, 40, d.phi_fora, 1, "mm")
        self.d_linha = campo_numero(1, 30, 100 * d.d_linha, 1, "cm")
        self.d_linha.setToolTip("Da face de cima da viga (com a capa) ao centro das barras")
        self.fyk = campo_numero(250, 600, d.fyk, 0, "MPa")
        self.b = campo_numero(5, 500, 100 * d.b, 1, "cm")
        self.h = campo_numero(10, 500, 100 * d.h, 1, "cm")
        self.h.setToolTip("Altura da viga com a capa")
        self.inercia = campo_numero(0, 1e12, un.de_interna(d.inercia, "inercia", self.u_inercia), 0, self.u_inercia)
        self.inercia.setSpecialValueText("b·h³/12")
        self.inercia.setToolTip("Inércia da seção bruta com a capa. Zero: a do retângulo b × h")
        self.fck = campo_numero(20, 90, d.fck, 0, "MPa")
        self.vao = campo_numero(0.5, 60, d.vao, 2, "m")
        self.vao.setToolTip("De eixo a eixo dos pilares")
        self.lef = campo_numero(0.5, 60, d.lef, 2, "m")
        self.lef.setToolTip("Entre os centros de giro das duas pontas, onde a viga assenta nos consolos")
        self.la = campo_numero(0, 200, 100 * d.la, 1, "cm")
        self.la.setToolTip("Da face do pilar ao centro de giro, no consolo")
        self.qd = campo_numero(0, 1e4, un.de_interna(d.qd, "forca_por_comprimento", self.u_carga), 2, self.u_carga)
        self.qd.setToolTip("Carga de cálculo que chega depois da solidarização: o peso da viga, da laje e da capa não entra. Dá "
                           "MSd,rig = qd·Lef²/12, usado quando o momento abaixo é zero")
        self.msd = campo_numero(0, 1e6, un.de_interna(d.msd_rig, "momento", self.u_momento), 2, self.u_momento)
        self.msd.setSpecialValueText("Pela carga")
        self.msd.setToolTip("Momento negativo de cálculo no apoio com engaste perfeito, para comparar com o momento limite. Inclua o "
                            "vento quando ele aumentar o negativo")

        do_modelo = (self.b, self.h, self.inercia, self.fck, self.vao, self.lef, self.la)
        self.secoes = {
            "Ligação": secao_formulario("Ligação", "⊢", (("Nome", self.nome), ("Tipologia", self.tipologia), (None, self.luva))),
            "Armadura": secao_formulario("Armadura negativa", "⫽⫽", (
                ("Barras pelo pilar", self.n_dentro), ("Bitola", self.phi_dentro), ("Barras ao lado do pilar", self.n_fora),
                ("Bitola", self.phi_fora), ("Face de cima ao centro", self.d_linha), ("fyk", self.fyk))),
            "Viga": secao_formulario("Viga", "▭", (
                ("Largura", self.b), ("Altura com a capa", self.h), ("Inércia", self.inercia), ("fck", self.fck),
                ("Vão entre eixos", self.vao), ("Vão entre centros de giro Lef", self.lef), ("Face ao centro de giro La", self.la))),
            "Momento": secao_formulario("Momento de engaste perfeito", "↶", (("Carga qd", self.qd), ("MSd,rig", self.msd)))}
        if ponta is not None:
            self.nome.setEnabled(False)
            for w in do_modelo:
                w.setEnabled(False)
                w.setToolTip(f"{w.toolTip()}. {DO_MODELO}".lstrip(". "))
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        self.croqui = CroquiLigacao()
        quadro = QuadroEsquema(self.croqui, lambda: cenas.ligacao(self.croqui), "Vista")
        quadro.setMinimumHeight(330)
        col.addWidget(cartao(quadro, "Esquema"))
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
        self.ind_f = CartaoIndicador("Fator f no pórtico", "⊢")
        self.ind_alfa = CartaoIndicador("αR (NBR 9062)", "∠")
        self.ind_m = CartaoIndicador("Momento limite", "↶")
        indicadores = QHBoxLayout()
        indicadores.setSpacing(10)
        for c in (self.ind_f, self.ind_alfa, self.ind_m):
            indicadores.addWidget(c, 1)
        self.tabela = _tabela(("Verificação", "Valor", "Limite", "Situação"), "tabelaLigacao")
        self.memoria = _tabela(("Valor", "Conta", "Resultado"), "tabelaMemoriaLigacao")
        self.memoria.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.memoria.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        self.avisos.setMaximumHeight(68)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addLayout(indicadores)
        ld.addWidget(nota)
        ld.addWidget(cartao(self.tabela, "Verificações"), 2)
        ld.addWidget(cartao(self.memoria, "Memória"), 5)
        ld.addWidget(self.avisos)
        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(direita)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([470, 930])

        cabecalho = CabecalhoFerramenta(TITULO)
        self.aplicar_bt = QPushButton("Aplicar na viga")
        self.aplicar_bt.setObjectName("botaoAplicarLigacao")
        self.aplicar_bt.setProperty("papel", "secundario")
        self.aplicar_bt.setMinimumHeight(40)
        self.aplicar_bt.setToolTip("Grava o fator f nesta ponta da viga, com os dados desta conta. Ctrl+Z desfaz. Processe de novo depois")
        self.aplicar_bt.clicked.connect(lambda *_: self.aplicar())
        self.aplicar_bt.setVisible(ponta is not None)
        cabecalho.adicionar_acao(self.aplicar_bt)
        self.calcular_bt = cabecalho.adicionar_acao(botao_calcular(self.calcular))
        self.exportador = Exportador(self, TITULO, nome=lambda: self.nome.text().strip()).no_cabecalho(cabecalho)
        self.exportador.botao_dxf.hide()                        # a ligação não tem detalhe próprio: as barras são as da viga
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        self.faixa_origem = FaixaInfo(self._origem(None if ponta is None else ponta.fator), f"cm · mm · {self.u_momento}")
        cc.addWidget(self.faixa_origem)
        cc.addWidget(divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)

        self._base = d
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        self.tipologia.currentIndexChanged.connect(self._entrada_mudou)
        self.luva.toggled.connect(self._entrada_mudou)
        self.nome.textChanged.connect(self._entrada_mudou)
        self._entrada_mudou()
        if calcular_ao_abrir:
            self.calcular()

    def _entrada_mudou(self, *_args) -> None:
        self.luva.setVisible(self.tipologia.currentData() == 6)
        self.phi_fora.setEnabled(self.n_fora.value() > 0)
        self.aplicar_bt.setEnabled(False)
        self.croqui.definir(self.dados())
        marcar_desatualizado(self.estado)

    def dados(self) -> lvp.DadosLigacao:
        do_modelo = {} if self.ponta is not None else {          # do modelo, os números inteiros, sem o arredondamento dos campos
            "b": self.b.value() / 100, "h": self.h.value() / 100, "fck": self.fck.value(), "vao": self.vao.value(),
            "lef": self.lef.value(), "la": self.la.value() / 100,
            "inercia": un.para_interna(self.inercia.value(), "inercia", self.u_inercia)}
        return replace(
            self._base, nome=self.nome.text().strip() or "V1", tipologia=self.tipologia.currentData(), luva=self.luva.isChecked(),
            n_dentro=int(self.n_dentro.value()), phi_dentro=self.phi_dentro.value(), n_fora=int(self.n_fora.value()),
            phi_fora=self.phi_fora.value(), d_linha=self.d_linha.value() / 100, fyk=self.fyk.value(),
            msd_rig=un.para_interna(self.msd.value(), "momento", self.u_momento),
            qd=un.para_interna(self.qd.value(), "forca_por_comprimento", self.u_carga), **do_modelo)

    @staticmethod
    def _n(v: float, casas: int = 2) -> str:
        return un.formatar_numero(v, casas)

    def _momento(self, v: float, casas: int = 2) -> str:
        return f"{self._n(un.de_interna(v, 'momento', self.u_momento), casas)} {self.u_momento}"

    def calcular(self) -> bool:
        try:
            r = lvp.calcular(self.dados())
        except ValueError as erro:
            self.resultado = None
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            for c in (self.ind_f, self.ind_alfa, self.ind_m):
                c.definir("—")
            for t in (self.tabela, self.memoria):
                t.setRowCount(0)
            self.avisos.clear()
            self.aplicar_bt.setEnabled(False)
            return False
        self.erro.setText("")
        self.resultado = r
        self.ind_f.definir(self._n(r.fator), "articulada" if r.fator <= 0 else "0 articulado · 1 engastado")
        self.ind_alfa.definir(self._n(r.alfa_r), f"ligação {r.classe}")
        self.ind_m.definir("—" if r.classe == lvp.ARTICULADA else self._momento(r.limite_momento),
                           "0,85·My,lim" if r.classe == lvp.RIGIDA else "My,lim" if r.classe == lvp.SEMIRRIGIDA else "")
        self._linhas(self.tabela, self._verificacoes(r))
        self._linhas(self.memoria, self._memoria(r))
        self.avisos.clear()
        laje = ("Inércia sem a mesa da laje: processe o pavimento e abra a ligação de novo, senão o fator sai maior que o real.",) \
            if self.ponta is not None and self.ponta.sem_a_laje else ()
        self.avisos.addItems((*laje, *r.avisos) or ("Sem avisos.",))
        self.estado.definir(ATUALIZADO, f"ligação {r.classe}, f = {self._n(r.fator)}" + (
            "" if r.ok else ": falta o momento de engaste para verificar" if not r.verificada else ": o momento de engaste passa do limite" if not r.momento_ok else
            ": menos da metade da armadura atravessa o pilar"),
            nao_atende=not r.ok)
        self.aplicar_bt.setEnabled(self.ponta is not None)
        return True

    def _verificacoes(self, r: lvp.ResultadoLigacao) -> list[tuple]:
        def situacao(ok: bool) -> str:
            return "Atende" if ok else "Não atende"
        linhas = []
        if r.classe != lvp.ARTICULADA:
            nome = "Momento de engaste perfeito MSd,rig (5.1.2.8)" if r.classe == lvp.RIGIDA else \
                "Momento de engaste perfeito MSd,rig (5.1.2.9)"
            linhas.append((nome, self._momento(r.momento) if r.verificada else "—", f"≤ {self._momento(r.limite_momento)}",
                           situacao(r.momento_ok) if r.verificada else "Sem o momento"))
        linhas.append(("Armadura que atravessa o pilar (5.1.2.9 h)", f"{self._n(100 * r.parte_dentro, 0)} %", "≥ 50 %",
                       situacao(r.armadura_ok)))
        return linhas

    def _memoria(self, r: lvp.ResultadoLigacao) -> list[tuple]:
        d, n, t = r.dados, self._n, lvp.TIPOLOGIAS[r.dados.tipologia]
        barras = f"{d.n_dentro} ø{d.phi_dentro:g}".replace(".", ",") + (f" + {d.n_fora} ø{d.phi_fora:g}".replace(".", ",") if d.n_fora else "")
        rigidez = f"{self.u_momento.removesuffix('m')}m²"
        conta_led = f"{n(t.n_luva if d.luva else t.n_bainha, 0)}·φ" + (" + La" if t.com_la else "")
        rigida = t.k <= 0
        momento = "dado" if d.msd_rig else "qd·Lef²/12" if d.qd else "não informado"
        return [("As", barras, f"{n(r.area)} cm²"),
                ("φ", "média pela área das barras", f"{n(r.phi_eq, 1)} mm"),
                ("d", "h − d′", f"{n(100 * r.d, 1)} cm"),
                ("Led", "—" if rigida else conta_led, "—" if rigida else f"{n(100 * r.led, 1)} cm"),
                ("Rsec", "a de αR = 0,85" if rigida else f"{n(t.k)}·As·Es·d²/Led", f"{self._momento(r.rsec, 0)}/rad"),
                ("(E·I)sec", "0,5·Eci·I", self._momento(r.ei_sec, 0).replace(self.u_momento, rigidez)),
                ("αR", "tabelado" if rigida else "1/[1 + 3·(E·I)sec/(Rsec·Lef)]", n(r.alfa_r, 3)),
                ("(E·I)barra", "Ecs·I", self._momento(r.ei_barra, 0).replace(self.u_momento, rigidez)),
                ("f", "αR < 0,15" if r.classe == lvp.ARTICULADA else "1/[1 + 3·(E·I)barra/(Rsec·L)]", n(r.fator, 3)),
                ("My,lim", "0,9·As·fyk·d", self._momento(r.my_lim)),
                ("MSd,rig", momento, self._momento(r.momento) if r.momento else "—")]

    @staticmethod
    def _linhas(t: QTableWidget, linhas) -> None:
        t.setRowCount(len(linhas))
        for i, linha in enumerate(linhas):
            for j, texto in enumerate(linha):
                item = QTableWidgetItem(texto)
                if j and j == len(linha) - 1 and t.objectName() == "tabelaMemoriaLigacao":
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                t.setItem(i, j, item)

    def _origem(self, fator: float | None) -> str:
        p = self.ponta
        origem = "Cálculo isolado · não vinculado ao modelo" if p is None else \
            f"{p.viga}, {'início' if p.lado == 'inicio' else 'fim'} da peça no {p.pilar} · fator em uso: {self._n(fator)}"
        return f"{origem} · rigidez da ligação ao momento negativo (NBR 9062:2017)"

    def aplicar(self) -> bool:
        if self.ponta is None or self.ao_aplicar is None or self.resultado is None or self.estado.estado != ATUALIZADO:
            return False
        if not self.ao_aplicar(self.ponta, lvp.para_dicionario(self.resultado.dados)):
            self.erro.setText("⚠ O fator não foi gravado: a viga mudou no modelo. Feche esta janela e abra a ligação de novo.")
            return False
        self.aplicar_bt.setEnabled(False)
        self.faixa_origem.texto.setText(self._origem(self.resultado.fator))
        self.estado.definir(ATUALIZADO, f"f = {self._n(self.resultado.fator)} gravado na {self.ponta.viga}; processe de novo para a "
                                        "análise usar", nao_atende=not self.resultado.ok)
        return True
