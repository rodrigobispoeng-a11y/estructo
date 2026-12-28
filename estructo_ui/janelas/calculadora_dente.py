"""PRE.12: calculadora do dente Gerber e do apoio sem recorte da viga pré-moldada (Calculadora › Vigas e ligações › Dente Gerber, botão
`calculadora.dente`; NBR 9062:2017, 7.3 a 7.5).

À esquerda, a figura viva (3D cotado ou a elevação com as armaduras) e os dados: viga, ponta, reação, materiais e critérios. À direita, as
armaduras, as verificações e os avisos. A tela não calcula: monta a entrada de `concreto.dente_gerber` e converte unidades.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QPushButton,
                               QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.concreto import dente_gerber as dg
from estructo_ui.entrada import CampoSegmentado
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, CartaoIndicador, FaixaEstado, FaixaInfo,
                                            aplicar_estilo, botao_principal, campo_numero, cartao, secao_formulario)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiDente
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.tema.qt import icone_claro
from estructo_ui.textos_tela import nas_unidades_da_tela

VISTA_3D = (-0.8, -1.0, 0.5)


class CalculadoraDente(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de dente Gerber")
        self.resize(1400, 880)
        self.resultado: dg.ResultadoDente | None = None
        self.janela_3d = None
        self.u_forca = un.unidade_de_apresentacao("forca")
        d = dg.DadosDente()

        def cm(valor: float, minimo: float, maximo: float, dica: str = "") -> QDoubleSpinBox:
            c = campo_numero(minimo, maximo, 100 * valor, 1, "cm")
            c.setToolTip(dica)
            return c

        def bitolas(lista, valor: float, dica: str = "") -> QComboBox:
            c = QComboBox()
            for phi in lista:
                c.addItem(f"ø{dg.texto(phi)}", phi)
            c.setCurrentIndex(c.findData(valor))
            c.setToolTip(dica)
            return c
        self.nome = QLineEdit(d.nome)
        self.tipo = CampoSegmentado((("Dente Gerber", True), ("Apoio sem recorte", False)), True)
        self.comprimento = cm(d.dente[0], 5, 100, "Da ponta da viga à face do rebaixo")
        self.altura_dente = cm(d.dente[1], 10, 300, "Do topo da viga ao fundo do dente")
        self.b = cm(d.b, 12, 200, "Largura da viga na ponta")
        self.h = cm(d.h, 20, 400)
        self.n_barras = campo_numero(1, 20, d.barras[0], 0)
        self.n_barras.setToolTip("Barras de baixo da viga que chegam à ponta: ancoram parte da força do cortante")
        self.phi_barras = bitolas(dg.BITOLAS_BARRAS, d.barras[1])
        self.estribo = bitolas((5.0, 6.3, 8.0, 10.0, 12.5), d.estribo_mm, "Estribo da viga, por fora dos laços")
        self.asw = campo_numero(0, 200, d.asw, 2, "cm²/m")
        self.asw.setToolTip("Estribos que o cortante da viga pede junto do apoio, somados os ramos")
        self.al_d = campo_numero(0.5, 1.0, d.al_d, 2)
        self.al_d.setToolTip("Decalagem aℓ da viga dividida pela altura útil: 1 é o maior valor")
        self.reacao = campo_numero(0, 1e6, un.de_interna(d.reacao, "forca", self.u_forca), 2, self.u_forca)
        self.reacao.setToolTip("Reação de cálculo da viga no apoio, sem o γn")
        self.fracao_h = campo_numero(0, 1, d.fracao_h, 3)
        self.fracao_h.setToolTip("Força horizontal dividida pela reação: 0,16 na almofada de elastômero, 0,5 na argamassa e 0,8 na junta seca "
                                 "(NBR 9062, 7.3.9)")
        self.fck = campo_numero(20, 90, d.fck, 0, "MPa")
        self.cobrimento = cm(d.cobrimento, 1.5, 10)
        self.gama_n = campo_numero(1, 2, d.gama_n, 2)
        self.gama_n.setToolTip("Coeficiente de ajustamento da ligação (NBR 9062, 7.3.1)")
        self.s_dente = cm(d.s_dente, 3, 15, "Entre os estribos do dente ou do apoio")
        self.pela_norma = QCheckBox("Pontas pela NBR 9062")
        self.pela_norma.setToolTip("Ligado: o tirante considera a distância da carga e a ponta sem recorte segue o 7.5. Desligado: a regra usual "
                                   "de projeto, com menos tirante e com suspensão também sem recorte")

        self.secoes = {
            "Ponta": secao_formulario("Ponta da viga", "⌐", (
                ("Nome", self.nome), (None, self.tipo), ("Comprimento do dente", self.comprimento), ("Altura do dente", self.altura_dente))),
            "Esforços": secao_formulario("Esforços de cálculo", "↥", (("Reação Vd", self.reacao), ("Hd / Vd", self.fracao_h))),
            "Viga": secao_formulario("Viga", "▭", (
                ("Largura", self.b), ("Altura", self.h), ("Barras de baixo", self.n_barras), ("Bitola delas", self.phi_barras),
                ("Estribo", self.estribo), ("Estribos do cortante", self.asw), ("aℓ / d", self.al_d))),
            "Materiais": secao_formulario("Materiais", "◫", (("fck", self.fck), ("Cobrimento", self.cobrimento))),
            "Critérios": secao_formulario("Critérios", "⚙", ((None, self.pela_norma), ("γn", self.gama_n), ("Estribos do dente a cada", self.s_dente)))}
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
        self.croqui = CroquiDente()
        quadro = QuadroEsquema(self.croqui, lambda: cenas.dente(self.croqui), "Elevação")
        quadro.setMinimumHeight(350)
        col.addWidget(cartao(quadro, "Esquema"))
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setMinimumWidth(430)

        self.indicadores = {k: CartaoIndicador(nome, "☰" if k in ("tirante", "costura", "adicionais") else "▯") for k, nome in dg.PECAS.items()}
        linha = QHBoxLayout()
        linha.setSpacing(10)
        for k in ("tirante", "costura", "estribos", "suspensao", "adicionais"):
            linha.addWidget(self.indicadores[k], 1)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.tabela = QTableWidget(0, 4)
        self.tabela.setObjectName("tabelaDente")
        self.tabela.setHorizontalHeaderLabels(("Verificação", "Valor", "Limite", "Situação"))
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addLayout(linha)
        ld.addWidget(self.resumo)
        ld.addWidget(self.tabela, 3)
        ld.addWidget(QLabel("Avisos"))
        ld.addWidget(self.avisos, 1)
        divisor = QSplitter()
        divisor.addWidget(rolagem)
        divisor.addWidget(direita)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([450, 950])

        cabecalho = CabecalhoFerramenta("Calculadora de dente Gerber")
        self.botao_3d = QPushButton("Ferros em 3D")
        self.botao_3d.setObjectName("botaoFerros3d")
        self.botao_3d.setIcon(icone_claro("vista3d"))
        self.botao_3d.setToolTip("Abre as armaduras do último cálculo no visualizador 3D, com o concreto translúcido, as barras da viga e os avisos "
                                 "de colisão")
        self.botao_3d.setProperty("papel", "secundario")
        self.botao_3d.setMinimumHeight(40)
        self.botao_3d.setIconSize(QSize(20, 20))
        self.botao_3d.clicked.connect(lambda *_: self.abrir_3d())
        cabecalho.adicionar_acao(self.botao_3d)
        cabecalho.adicionar_acao(self.calcular_bt)
        self.exportador = Exportador(self, "Calculadora de dente Gerber", documentos=self.documentos_do_detalhe).no_cabecalho(cabecalho)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · só a ponta da viga pré-moldada (NBR 9062:2017); a flexão e o cortante "
                               "da viga se calculam na calculadora dela", f"cm · {self.u_forca}"))
        cc.addWidget(divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for w in (self.phi_barras, self.estribo):
            w.currentIndexChanged.connect(self._entrada_mudou)
        self.nome.textChanged.connect(self._entrada_mudou)
        self.pela_norma.toggled.connect(self._entrada_mudou)
        self.tipo.escolhaAlterada.connect(self._entrada_mudou)
        self._ligar_campos()
        if calcular_ao_abrir:
            self.calcular()
        else:
            self.croqui.definir(self.dados())
        aplicar_estilo(self)

    def _ligar_campos(self) -> None:
        com_dente = bool(self.tipo.valor())
        for w in (self.comprimento, self.altura_dente, self.al_d):
            w.setEnabled(com_dente)
        self.asw.setEnabled(not com_dente)

    def _entrada_mudou(self, *_args) -> None:
        self._ligar_campos()
        self.croqui.definir(self.dados())
        if self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def dados(self) -> dg.DadosDente:
        dente = (self.comprimento.value() / 100, self.altura_dente.value() / 100) if self.tipo.valor() else None
        return dg.DadosDente(
            self.nome.text().strip() or "V1", self.b.value() / 100, self.h.value() / 100, dente,
            un.para_interna(self.reacao.value(), "forca", self.u_forca), self.fracao_h.value(), self.fck.value(), self.cobrimento.value() / 100,
            self.estribo.currentData(), (int(self.n_barras.value()), self.phi_barras.currentData()), self.al_d.value(), self.asw.value(),
            self.gama_n.value(), self.s_dente.value() / 100, self.pela_norma.isChecked())

    def calcular(self) -> bool:
        d = self.dados()
        try:
            r = dg.calcular(d)
        except ValueError as erro:
            self.resultado = None
            texto = nas_unidades_da_tela(str(erro))
            self.erro.setText(f"⚠ {texto}")
            self.estado.definir(FALHA, texto)
            for c in self.indicadores.values():
                c.definir("—")
            self.tabela.setRowCount(0)
            self.resumo.setText("")
            self.avisos.clear()
            self.croqui.definir(d)
            return False
        self.erro.setText("")
        self.resultado = r
        n = un.formatar_numero
        for k, cartao_ in self.indicadores.items():
            x = r.pecas.get(k)
            if x is None:
                cartao_.definir("—", "não se aplica" if k != "suspensao" else "a norma não pede sem recorte")
            else:
                cartao_.definir(dg.descricao(x), f"calculado {n(r.ponta.necessarias[k], 2)} cm² · adotado {n(x.area, 2)} cm²")

        def forca(v: float) -> str:
            return f"{n(un.de_interna(v, 'forca', self.u_forca), 2)} {self.u_forca}"
        partes = [f"{d.nome}: com γn, reação de {forca(r.ponta.vd)} e força horizontal de {forca(r.ponta.hd)}."]
        if d.dente:
            partes.append(f"Altura útil do dente {n(100 * r.ponta.d, 1)} cm; distância da carga {n(100 * r.ponta.a, 1)} cm.")
        self.resumo.setText(" ".join(partes))
        self.tabela.setRowCount(len(r.verificacoes))
        for i, v in enumerate(r.verificacoes):
            linha = (v.nome, f"{n(v.solicitante, 2)} {v.unidade}".strip(), f"{'≥' if v.minimo else '≤'} {n(v.limite, 2)} {v.unidade}".strip(),
                     "Atende" if v.ok else "Não atende")
            for j, texto in enumerate(linha):
                self.tabela.setItem(i, j, QTableWidgetItem(texto))
        self.croqui.definir(d, r)
        self.avisos.clear()
        self.avisos.addItems([nas_unidades_da_tela(a) for a in r.avisos] or ["Sem avisos."])
        self.estado.definir(ATUALIZADO, "todas as verificações atendem" if r.ok else "há verificação que não atende", nao_atende=not r.ok)
        return True

    def documentos_do_detalhe(self) -> list:
        """A fôrma, as armaduras da ponta e a tabela de ferros."""
        from estructo.aplicacoes import dente_desenho
        return [dente_desenho.documento(self.resultado)] if self.resultado is not None else []

    def abrir_3d(self):
        """As armaduras do último cálculo em «Ferros em 3D», a mesma janela das vigas e dos pilares."""
        if self.resultado is None or self.estado.estado != ATUALIZADO:
            self.erro.setText("⚠ Clique em Calcular antes de abrir os ferros em 3D.")
            return None
        from estructo.colisao import dente_3d
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        if self.janela_3d is not None:
            self.janela_3d.close()
        r = self.resultado
        barras, hospedeiros, contatos = dente_3d.barras_dente(r)
        j = JanelaArmaduras3D(barras, hospedeiros, titulo=r.dados.nome, parent=self, contatos=contatos, pecas=dente_3d.barras_de_baixo(r))
        j.motivo_sem_aceitar = "As barras vêm do cálculo: corrija nos dados da calculadora"
        j.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        j.destroyed.connect(lambda *_, j=j: self._fechou_3d(j))
        self.janela_3d = j
        j.show()
        j.vista.orientar(VISTA_3D)
        j.raise_()
        j.activateWindow()
        return j

    def _fechou_3d(self, j) -> None:
        if self.janela_3d is j:
            self.janela_3d = None
