"""MET.14l2g: calculadora das travessas de perfis duplos (Calculadora › Aço › Travessas, `calculadora.travessas`).

À esquerda a barra, as travessas, a ligação delas e os esforços; à direita a elevação e o corte do detalhe, as verificações com a conta aberta e o que cada chapa leva.
O cálculo é de `aco.travessas` (D-4277) e o desenho, de `aplicacoes.travessas_desenho`; a tela só monta a entrada e converte unidades."""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.aco import cantoneira_dupla as cd
from estructo.aco import ligacoes as lig
from estructo.aco import travessas as tr
from estructo.aco.materiais import acos
from estructo.aco.secoes import secao
from estructo.aplicacoes import travessas_desenho as td
from estructo.modelo import perfis_metalicos as pf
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
from estructo_ui.janelas.calculadora_perfil_metalico import _pct, _preencher, _tabela
from estructo_ui.janelas.croqui_travessas import CroquiTravessas

AFASTADOS, ENCOSTADOS = "afastados", "encostados"
TIPOS = ((AFASTADOS, "Dois perfis afastados, com travessas nas mesas"), (ENCOSTADOS, "Dois perfis encostados numa chapa"))
FORMAS = {AFASTADOS: ("U", "I"), ENCOSTADOS: ("2L", "2UC")}
DE_PARTIDA = {AFASTADOS: 'U 8" × 17,10', ENCOSTADOS: '2L 3" × 5/16" (6,3 mm)'}
EXEMPLO = {AFASTADOS: (6.0, (300.0, 5.0, 5.0)), ENCOSTADOS: (3.0, (100.0, 0.0, 2.0))}                 # comprimento (m) e N, M, V (kN, m) de partida
DIAMETROS = (12.7, 15.9, 19.05, 22.2, 25.4)
NOTAS = {
    AFASTADOS: ("Travessas (D-4277): a força de flambagem e o cortante saem da barra composta torta de L/500 (EN 1993-1-1, 6.4), porque a NBR 8800 (5.3.6.4) remete a análise ou a procedimento aceito. "
                "O momento no plano da alma dos perfis não entra: confira-o à parte."),
    ENCOSTADOS: ("Chapas espaçadoras (D-4277): aqui só se confere a ligação de cada chapa, com a força da barra torta de L/500. A resistência da barra está na calculadora «Perfil metálico», "
                 "e as pontas são outra ligação.")}
SINAIS = "Valores de cálculo, na barra inteira. N de compressão é positivo. M e V no plano das travessas."
SINAIS_DA_CHAPA = "Valores de cálculo, na barra inteira. N de compressão é positivo. V no plano que separa os dois perfis."


def _nomes(tipo: str) -> list[str]:
    """Os do catálogo que a conta aceita: nem U dobrado, nem I de mesas diferentes."""
    r = []
    for nome, p in pf.catalogo().items():
        if p.forma not in FORMAS[tipo] or p.forma == "U" and p.familia != pf.U_LAMINADO:
            continue
        if p.forma == "I" and len(set(pf.mesas_do_i(p))) > 1:
            continue
        r.append(nome)
    return r


def _mm(v: float) -> str:
    return un.formatar_numero(v, 0 if abs(v - round(v)) < 0.05 else 1).replace(".", "")


class CalculadoraTravessas(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de travessas de perfis duplos")
        self.resize(1550, 980)
        aplicar_estilo(self, so_folha=True)
        self.resultado: tr.Resultado | tr.DasEspacadoras | None = None
        self._preenchendo, self._forma = False, ""
        self._contas: list[tuple[str, str, lig.Conferencia]] = []
        self.u_f, self.u_m = (un.unidade_de_apresentacao(g) for g in ("forca", "momento"))

        entrada = self._montar_entrada()
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setMinimumWidth(480)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(self._montar_resultados())
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([490, 1060])

        cabecalho = CabecalhoFerramenta("Calculadora de travessas de perfis duplos")
        self.sugerir_bt = QPushButton("Sugerir medidas")
        self.sugerir_bt.setMinimumHeight(40)
        self.sugerir_bt.setToolTip("Espaçamento, chapa e ligação de partida para o perfil, a largura e o comprimento da tela")
        self.sugerir_bt.clicked.connect(lambda *_: self.sugerir())
        cabecalho.adicionar_acao(self.sugerir_bt)
        self.calcular_bt = cabecalho.adicionar_acao(botao_calcular(self.calcular))
        self.exportador = Exportador(self, "Calculadora de travessas", documentos=self.documentos_do_detalhe, nome=lambda: self.nome.text().strip()).no_cabecalho(cabecalho)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · barras compostas (NBR 8800:2024, 5.3.6, com a EN 1993-1-1, 6.4)", f"m · mm · {self.u_f} · {self.u_m}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)

        self._ligar(entrada)
        self._trocar_tipo()
        if calcular_ao_abrir:
            self.calcular()

    # --- montagem ----------------------------------------------------------------------------------------------------
    def _montar_entrada(self) -> QWidget:
        self.nome = QLineEdit("TR1")
        self.tipo = QComboBox()
        for dado, rotulo in TIPOS:
            self.tipo.addItem(rotulo, dado)
        self.perfil = QComboBox()
        self.perfil.setMaxVisibleItems(18)
        self.aco, self.aco_chapa = QComboBox(), QComboBox()
        for a in acos():
            for w in (self.aco, self.aco_chapa):
                w.addItem(f"{a.nome} (fy {a.fy:g})", a)
        self.aco_chapa.setCurrentIndex(next(i for i, a in enumerate(acos()) if a.nome == "ASTM A36"))
        self.posicao = QComboBox()
        self.posicao.addItem("Almas por fora, mesas viradas para dentro", True)
        self.posicao.addItem("Costas com costas, mesas para fora", False)
        self.largura = campo_numero(50.0, 3000.0, 250.0, 1, "mm")
        self.largura.setToolTip("De fora a fora dos dois perfis")
        self.comprimento = campo_numero(0.5, 40.0, 6.0, 3, "m")
        self.k = campo_numero(0.1, 3.0, 1.0, 2)
        self.k.setToolTip("Coeficiente de flambagem no plano das travessas")
        self.outro_plano = campo_numero(0.0, 40.0, 0.0, 3, "m")
        self.outro_plano.setSpecialValueText("o comprimento da barra")
        self.outro_plano.setToolTip("Comprimento de flambagem no plano da alma dos perfis, entre travamentos")

        self.vaos = QSpinBox()
        self.vaos.setRange(3, 200)
        self.vaos.setToolTip("Trechos iguais entre chapas. A norma pede pelo menos duas chapas além das pontas, ou seja, três trechos")
        self.passo = QLabel()
        self.passo.setObjectName("textoSecundario")
        self.altura = campo_numero(20.0, 2000.0, 100.0, 1, "mm")
        self.altura.setToolTip("Medida da travessa ao longo da barra")
        self.t = campo_numero(3.0, 76.0, 8.0, 2, "mm")
        self.sobrepoe = campo_numero(5.0, 1000.0, 50.0, 2, "mm")
        self.sobrepoe.setToolTip("Quanto a travessa cobre de cada mesa, a partir da borda do lado do vão")

        self.presa = QComboBox()
        self.presa.addItem("Soldada", tr.SOLDADA)
        self.presa.addItem("Parafusada", tr.PARAFUSADA)
        self.perna = campo_numero(3.0, 25.0, 5.0, 1, "mm")
        self.eletrodo = QComboBox()
        for nome, fw in lig.eletrodos().items():
            self.eletrodo.addItem(f"{nome} ({un.formatar_numero(fw, 0)} MPa)", nome)
        self.eletrodo.setCurrentIndex(self.eletrodo.findData("E70"))
        self.d, self.classe = QComboBox(), QComboBox()
        for d in DIAMETROS:
            self.d.addItem(f"{td.lmd.bitola(d)} ({un.formatar_numero(d, 1)} mm)", d)
        self.protendido = QComboBox()
        self.protendido.addItem("Com protensão", True)
        self.protendido.addItem("Aperto normal", False)
        self._listar_classes()
        self.colunas = QLineEdit()
        self.colunas.setToolTip("Da borda da mesa do lado do vão a cada coluna de parafusos, em mm, separadas por ponto e vírgula")
        self.filas = QSpinBox()
        self.filas.setRange(2, 12)
        self.entre_filas = campo_numero(10.0, 1000.0, 70.0, 1, "mm")

        self.casos = QTableWidget(0, 4)
        self.casos.setObjectName("tabelaCasosTravessas")
        self.casos.setHorizontalHeaderLabels(("Caso", f"N ({self.u_f})", f"M ({self.u_m})", f"V ({self.u_f})"))
        self.casos.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.casos.verticalHeader().setVisible(False)
        self.casos.verticalHeader().setDefaultSectionSize(34)
        self.casos.setFixedHeight(190)
        self._por_caso("ELU 1", EXEMPLO[AFASTADOS][1])
        mais, menos = QPushButton("Novo caso"), QPushButton("Excluir caso")
        mais.clicked.connect(lambda *_: self._por_caso(self._nome_livre(), (0.0, 0.0, 0.0)))
        menos.clicked.connect(lambda *_: self.casos.removeRow(self.casos.currentRow() if self.casos.currentRow() >= 0 else self.casos.rowCount() - 1))
        self.novo_caso, self.excluir_caso = mais, menos
        botoes = QWidget()
        lb = QHBoxLayout(botoes)
        lb.setContentsMargins(0, 0, 0, 0)
        lb.addWidget(mais)
        lb.addWidget(menos)
        lb.addStretch(1)
        self.sinais = QLabel()
        self.sinais.setWordWrap(True)
        self.sinais.setObjectName("textoSecundario")

        self.secoes = {
            "Barra": secao_formulario("Barra", "▭", (("Nome", self.nome), ("Tipo", self.tipo), ("Perfil", self.perfil), ("Aço", self.aco), ("Posição", self.posicao), ("Largura total", self.largura),
                                                     ("Comprimento", self.comprimento), ("K nas travessas", self.k), ("Outro plano", self.outro_plano))),
            "Chapas": secao_formulario("Travessas", "▥", (("Trechos", self.vaos), ("", self.passo), ("Altura", self.altura), ("Espessura", self.t), ("Sobre a mesa", self.sobrepoe), ("Aço", self.aco_chapa))),
            "Ligação": secao_formulario("Ligação", "⌗", (("Presa", self.presa), ("Perna", self.perna), ("Eletrodo", self.eletrodo), ("Parafuso", self.d), ("Classe", self.classe),
                                                         ("Aperto", self.protendido), ("Colunas", self.colunas), ("Filas", self.filas), ("Entre filas", self.entre_filas))),
            "Esforços": secao_formulario("Esforços", "↧", ((None, self.casos), (None, botoes), (None, self.sinais)))}
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        for s in self.secoes.values():
            col.addWidget(s)
        col.addWidget(self.erro)
        col.addStretch(1)
        return entrada

    def _montar_resultados(self) -> QWidget:
        self.estado = FaixaEstado()
        self.croqui = CroquiTravessas()
        self.forcas = _tabela("tabelaForcasTravessas", ("Caso", "M da barra", "V da barra", "N no perfil", "M no perfil", "Cada travessa"))
        self.verificacoes = _tabela("tabelaVerificacoesTravessas", ("Verificação", "Caso", "Solicitante", "Resistente", "Uso", "Situação"))
        self.conta = _tabela("tabelaContaTravessas", ("Grandeza", "Valor", "Norma"))
        self.verificacoes.itemSelectionChanged.connect(self._abrir_conta)
        self.nota = QLabel()
        self.nota.setWordWrap(True)
        self.nota.setObjectName("textoSecundario")
        embaixo = QHBoxLayout()
        embaixo.addWidget(cartao(self.verificacoes, "Verificações"), 3)
        embaixo.addWidget(cartao(self.conta, "Conta da linha escolhida"), 2)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addWidget(cartao(self.croqui), 4)
        ld.addWidget(self.nota)
        ld.addWidget(self.forcas)
        ld.addLayout(embaixo, 4)
        return direita

    def _ligar(self, entrada: QWidget) -> None:
        for w in entrada.findChildren(QDoubleSpinBox) + [self.vaos, self.filas]:
            w.valueChanged.connect(self._entrada_mudou)
        for w in (self.aco, self.aco_chapa, self.eletrodo, self.d, self.classe):
            w.currentIndexChanged.connect(self._entrada_mudou)
        for w in (self.nome, self.colunas):
            w.textChanged.connect(self._entrada_mudou)
        self.casos.itemChanged.connect(self._entrada_mudou)
        self.casos.model().rowsRemoved.connect(self._entrada_mudou)
        self.casos.model().rowsInserted.connect(self._entrada_mudou)
        self.tipo.currentIndexChanged.connect(self._trocar_tipo)
        self.perfil.currentIndexChanged.connect(self._trocar_perfil)
        self.posicao.currentIndexChanged.connect(lambda *_: self.sugerir())
        self.presa.currentIndexChanged.connect(lambda *_: self.sugerir())
        self.protendido.currentIndexChanged.connect(self._trocar_aperto)

    def _listar_classes(self) -> None:
        """Com protensão, só as que têm força mínima de protensão."""
        antes = self.classe.currentText() or "ASTM A325"
        self.classe.blockSignals(True)
        self.classe.clear()
        self.classe.addItems([c.nome for c in lig.classes() if not self.protendido.currentData() or lig.protensao_de(c)])
        self.classe.setCurrentIndex(max(self.classe.findText(antes), 0))
        self.classe.blockSignals(False)

    # --- o que aparece -----------------------------------------------------------------------------------------------
    def _trocar_tipo(self, *_args) -> None:
        tipo, self._preenchendo = self.tipo.currentData(), True
        self.perfil.blockSignals(True)
        self.perfil.clear()
        self.perfil.addItems(_nomes(tipo))
        self.perfil.setCurrentText(DE_PARTIDA[tipo])
        self.perfil.blockSignals(False)
        outro = ENCOSTADOS if tipo == AFASTADOS else AFASTADOS
        if self.comprimento.value() == EXEMPLO[outro][0] and self._linhas_dos_casos() == [["ELU 1", *self._na_tela(EXEMPLO[outro][1])]]:        # o que se digitou fica
            self.comprimento.setValue(EXEMPLO[tipo][0])
            self.casos.setRowCount(0)
            self._por_caso("ELU 1", EXEMPLO[tipo][1])
        if tipo == AFASTADOS:                               # lá o parafuso é sempre protendido
            self.protendido.setCurrentIndex(0)
        self._preenchendo = False
        self._trocar_perfil()

    def _trocar_perfil(self, *_args) -> None:
        """O aço só muda quando a forma muda: cantoneira e U de A36, I de A572."""
        if self._preenchendo:
            return
        if (forma := self._secao().forma) != self._forma:
            self._forma = forma
            self.aco.setCurrentIndex(next(i for i in range(self.aco.count()) if self.aco.itemData(i).nome == ("ASTM A572 Gr. 50" if forma == "I" else "ASTM A36")))
        self.sugerir(largura=True)

    def _trocar_aperto(self, *_args) -> None:
        self._listar_classes()
        self._entrada_mudou()

    def _mostrar_campos(self) -> None:
        afastados, solda = self.tipo.currentData() == AFASTADOS, self.presa.currentData() == tr.SOLDADA
        formas = {"Barra": {self.posicao: afastados and self._secao().forma == "U", self.largura: afastados, self.k: afastados, self.outro_plano: afastados},
                  "Chapas": {self.altura: afastados, self.t: afastados, self.sobrepoe: afastados, self.aco_chapa: afastados},
                  "Ligação": {self.perna: solda, self.eletrodo: solda, self.d: not solda, self.classe: not solda, self.protendido: not solda and not afastados, self.colunas: not solda and afastados,
                              self.filas: not solda and afastados, self.entre_filas: not solda and afastados}}
        for nome, campos in formas.items():
            form: QFormLayout = self.secoes[nome].layout_conteudo.itemAt(0).layout()
            for w, sim in campos.items():
                form.setRowVisible(w, sim)
        self.secoes["Chapas"].rotulo.setText("Travessas" if afastados else "Chapas")
        self.casos.setColumnHidden(2, not afastados)
        self.sinais.setText(SINAIS if afastados else SINAIS_DA_CHAPA)
        self.nota.setText(NOTAS[self.tipo.currentData()])
        for i in (1, 2, 3, 4):
            self.forcas.setColumnHidden(i, not afastados)
        self.forcas.setHorizontalHeaderItem(5, QTableWidgetItem("Cada travessa" if afastados else "Força em cada chapa"))
        self.passo.setText(f"uma a cada {_mm(1000 * self.comprimento.value() / self.vaos.value())} mm, de eixo a eixo")

    # --- dados -------------------------------------------------------------------------------------------------------
    def _secao(self):
        return secao(self.perfil.currentText())

    def _por_caso(self, nome: str, valores) -> None:
        i = self.casos.rowCount()
        self.casos.insertRow(i)
        for j, texto in enumerate([nome, *self._na_tela(valores)]):
            self.casos.setItem(i, j, QTableWidgetItem(texto))

    def _na_tela(self, valores) -> list[str]:
        """N, M e V escritos nas unidades da tela."""
        return [un.formatar_numero(un.de_interna(v, g, u), 2) for v, g, u in zip(valores, ("forca", "momento", "forca"), (self.u_f, self.u_m, self.u_f))]

    def _linhas_dos_casos(self) -> list[list[str]]:
        return [[o.text().strip() if (o := self.casos.item(i, j)) is not None else "" for j in range(4)] for i in range(self.casos.rowCount())]

    def _casos(self) -> dict[str, tr.Forcas]:
        r = {}
        for i, linha in enumerate(self._linhas_dos_casos()):
            nome = linha[0] or f"Caso {i + 1}"
            if nome in r:
                raise ValueError(f"há dois casos com o nome «{nome}»")
            v = []
            for j, g, u in ((1, "forca", self.u_f), (2, "momento", self.u_m), (3, "forca", self.u_f)):
                x = un.ler_numero(linha[j]) if linha[j] else 0.0
                v.append(un.para_interna(x, g, u))
            r[nome] = tr.Forcas(*v) if self.tipo.currentData() == AFASTADOS else tr.Forcas(v[0], 0.0, v[2])
        return r

    def _nome_livre(self) -> str:
        usados = {self.casos.item(i, 0).text().strip() for i in range(self.casos.rowCount()) if self.casos.item(i, 0)}
        return next(nome for k in range(1, len(usados) + 2) if (nome := f"ELU {k}") not in usados)

    def _furos(self) -> tuple[tuple[float, float], ...]:
        xs = [un.ler_numero(x) for x in self.colunas.text().split(";") if x.strip()]
        if not xs:
            raise ValueError("informe a distância da borda da mesa a cada coluna de parafusos")
        if len(set(xs)) < len(xs):
            raise ValueError("há duas colunas de parafusos à mesma distância da borda da mesa")
        n, e = self.filas.value(), self.entre_filas.value()
        return tuple((x, e * (i - (n - 1) / 2)) for x in xs for i in range(n))

    def dados(self) -> tr.Travessas | tr.Espacadoras:
        s, L = self._secao(), self.comprimento.value()
        passo, solda = L / self.vaos.value(), self.presa.currentData() == tr.SOLDADA
        if self.tipo.currentData() == ENCOSTADOS:
            return tr.Espacadoras(s, self.aco.currentData(), L, passo, 0.0 if solda else self.d.currentData(), self.classe.currentText(), self.protendido.currentData(), self.perna.value(),
                                  self.eletrodo.currentData(), self._casos())
        return tr.Travessas(s, self.aco.currentData(), self.largura.value(), L, passo, self.altura.value(), self.t.value(), self.sobrepoe.value(), self._por_fora(), self.aco_chapa.currentData(),
                            self.presa.currentData(), self.perna.value(), lig.fw_do_eletrodo(self.eletrodo.currentData()), () if solda else self._furos(), self.d.currentData(), self.classe.currentText(),
                            self.k.value(), self.outro_plano.value() or None, self._casos())

    def _por_fora(self) -> bool:
        return self._secao().forma != "U" or self.posicao.currentData()

    def _largura_usual(self, s) -> float:
        """mm, de 50 em 50: perto da que dá o mesmo raio de giração nos dois planos, com pelo menos 100 mm de vão."""
        cg = s.b / 2 if s.forma == "I" else s.xg if self._por_fora() else s.b - s.xg
        return 50.0 * math.ceil(max(2200 * s.rx + 2000 * cg, 2000 * s.b + 100) / 50 - 1e-9)

    def sugerir(self, largura: bool = False) -> None:
        """As medidas de partida de `aco.travessas.sugerir`; com `largura`, também a de fora a fora."""
        if self._preenchendo:
            return
        self._preenchendo, falha = True, ""
        try:
            s, L = self._secao(), self.comprimento.value()
            if self.tipo.currentData() == ENCOSTADOS:
                self.vaos.setValue(max(3, math.ceil(L / (40 * s.rmin_componente) - 1e-9)))
                self._por_diametro(cd.parafuso_padrao(1000 * s.h))
                self.perna.setValue(max(3.0, min(5.0, math.floor(lig.perna_maxima_na_borda(1000 * min(s.tf, s.tw))))))
            else:
                if largura:
                    self.largura.setValue(self._largura_usual(s))
                t = tr.sugerir(s, self.aco.currentData(), self.largura.value(), L, self.presa.currentData(), self._por_fora(), {})
                self.vaos.setValue(round(L / t.passo))
                self.altura.setValue(t.altura)
                self.t.setValue(t.t)
                self.sobrepoe.setValue(t.sobrepoe)
                if t.presa == tr.SOLDADA:
                    self.perna.setValue(t.perna)
                else:
                    self._por_diametro(t.d)
                    ys = sorted({y for _, y in t.furos})
                    self.colunas.setText("; ".join(_mm(x) for x in sorted({x for x, _ in t.furos})))
                    self.filas.setValue(len(ys))
                    self.entre_filas.setValue(ys[1] - ys[0])
        except ValueError as e:
            falha = str(e)
        self._preenchendo = False
        self._entrada_mudou()
        self._sem_sugestao = falha
        if falha:
            self.erro.setText(f"⚠ {falha}")

    def _por_diametro(self, d: float) -> None:
        self.d.setCurrentIndex(min(range(self.d.count()), key=lambda i: abs(self.d.itemData(i) - d)))

    def _entrada_mudou(self, *_args) -> None:
        if self._preenchendo:
            return
        self._sem_sugestao = ""
        self._mostrar_campos()
        marcar_desatualizado(self.estado)
        try:
            self.croqui.definir(self._documento(self.dados(), completo=False))
            self.erro.setText("")
        except ValueError as e:
            self.croqui.definir(None)
            self.erro.setText(f"⚠ {e}")

    # --- cálculo -----------------------------------------------------------------------------------------------------
    def calcular(self) -> bool:
        try:
            p = self.dados()
            r = tr.verificar_espacadoras(p) if isinstance(p, tr.Espacadoras) else tr.verificar(p)
        except ValueError as e:
            motivo = self._sem_sugestao or str(e)           # com medidas que nem a sugestão achou, vale o motivo dela
            self.erro.setText(f"⚠ {motivo}")
            self.estado.definir(FALHA, motivo)
            self.resultado, self._contas = None, []
            for t in (self.verificacoes, self.forcas, self.conta):
                t.setRowCount(0)
            return False
        self.erro.setText("")
        self.resultado, self._calculado = r, p
        self._contas = self._que_governam(r.verificacoes)
        if isinstance(r, tr.DasEspacadoras):
            _preencher(self.forcas, [(nome, "", "", "", "", self._valor(f, "kN")) for nome, f in r.forcas])
        else:
            _preencher(self.forcas, [(c.nome, self._valor(c.m, "kN·m"), self._valor(c.v, "kN"), self._valor(c.banzo, "kN"), self._valor(c.m_banzo, "kN·m"), self._valor(c.travessa, "kN")) for c in r.casos])
        self.forcas.setFixedHeight(36 + 32 * min(max(self.forcas.rowCount(), 1), 4))
        _preencher(self.verificacoes, [(c.titulo, caso or "—", self._valor(c.sd, c.unidade), self._valor(c.rd, c.unidade), _pct(c.aproveitamento), "✓" if c.ok else "✕ não atende")
                                       for _onde, caso, c in self._contas])
        for i, (_onde, _caso, c) in enumerate(self._contas):
            self.verificacoes.item(i, 0).setToolTip(c.titulo)
        self.verificacoes.selectRow(0)
        self._abrir_conta()                                 # a linha escolhida pode ser a mesma de antes, com outra conta
        forca = [x for x in self._contas if not x[2].disposicao]
        _onde, _caso, pior = max(forca or self._contas, key=lambda x: x[2].aproveitamento)
        falham = [c for _, _, c in self._contas if not c.ok]
        texto = f"atende; governa {pior.titulo[:1].lower() + pior.titulo[1:]} com {_pct(pior.aproveitamento)}" if r.ok else f"não atende: {falham[0].titulo[:1].lower() + falham[0].titulo[1:]}"
        self.estado.definir(ATUALIZADO, texto, nao_atende=not r.ok)
        return True

    @staticmethod
    def _que_governam(verificacoes) -> list[tuple[str, str, lig.Conferencia]]:
        """De cada conta, o caso que governa; as que não passam primeiro."""
        pior: dict[tuple[str, str], tuple] = {}
        for x in verificacoes:
            k = x[0], x[2].titulo
            if k not in pior or x[2].aproveitamento > pior[k][2].aproveitamento:
                pior[k] = x
        return sorted(pior.values(), key=lambda x: x[2].ok)

    def _valor(self, v: float, unidade: str) -> str:
        if not math.isfinite(v):
            return "—"
        if unidade in ("kN", "kN·m"):
            g, u = ("forca", self.u_f) if unidade == "kN" else ("momento", self.u_m)
            return f"{un.formatar_numero(un.de_interna(v, g, u), 2)} {u}"
        if unidade == "kN/m":
            return f"{un.formatar_numero(un.de_interna(v, 'forca', self.u_f), 2)} {self.u_f}/m"
        return f"{un.formatar_numero(v, 1 if unidade in ('mm', 'MPa') else 2)} {unidade}".strip()

    def _abrir_conta(self) -> None:
        i = self.verificacoes.currentRow()
        if not 0 <= i < len(self._contas):
            self.conta.setRowCount(0)
            return
        _onde, _caso, c = self._contas[i]
        linhas = [(c.titulo, self._valor(c.sd, c.unidade), c.item), *((q.simbolo, self._valor(q.valor, q.unidade), q.item) for q in c.passos), ("Resistente ou limite", self._valor(c.rd, c.unidade), "")]
        _preencher(self.conta, linhas)

    # --- detalhe -----------------------------------------------------------------------------------------------------
    def _documento(self, p, completo: bool = True):
        nome = self.nome.text().strip() or "TR1"
        return td.documento_espacadoras(p, nome, completo) if isinstance(p, tr.Espacadoras) else td.documento(p, nome, completo)

    def documentos_do_detalhe(self) -> list:
        return [self._documento(self._calculado)] if self.resultado is not None else []
