"""PRE.14: calculadora do cálice de fundação do pilar pré-moldado (Calculadora › Vigas e ligações › Cálice, botão `calculadora.calice`;
NBR 9062:2017, 7.7).

À esquerda, a figura viva (3D cotado ou o corte com as armaduras) e os dados: esforços, pilar, cálice, bloco ou sapata, materiais e
critérios. À direita, as armaduras, as verificações e os avisos. A tela não calcula: monta a entrada de `concreto.calice` e converte
unidades.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QPushButton,
                               QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.concreto import calice as ca
from estructo_ui.entrada import CampoSegmentado
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, CartaoIndicador, FaixaEstado, FaixaInfo,
                                            aplicar_estilo, botao_principal, campo_numero, cartao, secao_formulario)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiCalice
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.tema.qt import icone_claro
from estructo_ui.textos_tela import nas_unidades_da_tela

VISTA_3D = (0.8, -1.0, 0.6)


class CalculadoraCalice(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de cálice de fundação")
        self.resize(1400, 880)
        self.resultado: ca.ResultadoCalice | None = None
        self.janela_3d = None
        self.u_forca = un.unidade_de_apresentacao("forca")
        self.u_momento = un.unidade_de_apresentacao("momento")
        d = ca.DadosCalice()
        carga = d.cargas[0]

        def esforco(valor: float, grandeza: str, dica: str, minimo: float = -1e6) -> QDoubleSpinBox:
            u = self.u_forca if grandeza == "forca" else self.u_momento
            c = campo_numero(minimo, 1e6, un.de_interna(valor, grandeza, u), 2, u)
            c.setToolTip(dica)
            return c

        def cm(valor: float, minimo: float, maximo: float, dica: str = "") -> QDoubleSpinBox:
            c = campo_numero(minimo, maximo, 100 * valor, 1, "cm")
            c.setToolTip(dica)
            return c
        self.nome = QLineEdit(d.nome)
        self.n = esforco(carga.n, "forca", "Maior normal de cálculo no topo do colarinho; compressão positiva")
        self.n_min = esforco(carga.n / 2, "forca", "Menor normal de cálculo, com os mesmos momentos: costuma mandar na armadura do colarinho")
        self.mx = esforco(carga.mx, "momento", "Momento de cálculo que inclina o pilar para x, no topo do colarinho")
        self.vx = esforco(carga.vx, "forca", "Cortante de cálculo na direção x")
        self.my = esforco(carga.my, "momento", "Momento de cálculo que inclina o pilar para y, no topo do colarinho")
        self.vy = esforco(carga.vy, "forca", "Cortante de cálculo na direção y")
        self.n_montagem = esforco(d.n_montagem, "forca", "De cálculo, com o pilar apoiado no fundo antes de o enchimento endurecer; "
                                                         "0 = sem conferir", 0.0)
        self.hx = cm(d.hx, 15, 300)
        self.hy = cm(d.hy, 15, 300)
        self.phi_pilar = QComboBox()
        self.phi_pilar.addItem("Sem conferir", 0.0)
        for phi in (10.0, 12.5, 16.0, 20.0, 25.0, 32.0):
            self.phi_pilar.addItem(f"ø{ca.texto(phi)}", phi)
        self.phi_pilar.setToolTip("Barra longitudinal do pilar: confere a ancoragem dentro do cálice")
        self.fck_pilar = campo_numero(20, 90, d.fck_pilar, 0, "MPa")
        self.lemb = cm(d.lemb, 10, 500, "Do topo do colarinho à base do pilar")
        self.interface = CampoSegmentado(tuple((i, i) for i in ca.INTERFACES), d.interface)
        self.interface.setToolTip("Faces do pilar e do furo: lisas, rugosas (3 mm a cada 3 cm) ou com chaves de cisalhamento (1 cm a cada 5 cm)")
        self.parede = cm(d.parede, 0, 200, "Automática: um terço do maior vão do furo, com o mínimo de 15 cm")
        self.parede.setSpecialValueText("Automática")
        self.folga = cm(d.folga, 3, 20, "Entre o pilar e o cálice, em volta e embaixo, para o enchimento")
        self.colarinho = cm(d.colarinho, 0, 400, "Acima do topo do bloco ou da sapata; 0 = cálice todo embutido")
        self.base = CampoSegmentado((("Sapata", False), ("Bloco sobre estacas", True)), False)
        self.lado_x = cm(d.lado_x, 30, 2000)
        self.lado_y = cm(d.lado_y, 30, 2000)
        self.altura = cm(d.altura, 20, 500)
        self.estacas_x = campo_numero(1, 20, 2, 0)
        self.estacas_y = campo_numero(1, 20, 2, 0)
        self.s_estacas = cm(1.0, 30, 1000, "Entre eixos de estacas vizinhas, nas duas direções")
        self.fck = campo_numero(20, 90, d.fck, 0, "MPa")
        self.cobrimento = cm(d.cobrimento, 1.5, 10)
        self.cobrimento_int = cm(d.cobrimento_int, 1.0, 10, "Na face do furo: pode ser 1 cm menor que o de fora")
        self.cobrimento_fundo = cm(d.cobrimento_fundo, 1.5, 30, "Com estacas, a altura da cabeça dentro do bloco quando for maior que o cobrimento")
        self.alfa = campo_numero(0, 1, d.alfa, 2)
        self.alfa.setToolTip("Parcela da normal que o colarinho leva por atrito: dá a suspensão e alivia o fundo; não vale com chaves")
        self.gama_n = campo_numero(1, 2, d.gama_n, 2)
        self.gama_n.setToolTip("Coeficiente de ajustamento da ligação (NBR 9062, 7.7.1.2)")
        self.somar = QCheckBox("Somar x e y nas barras de canto")
        self.somar.setToolTip("Desligado: cada direção em separado, e o canto leva a maior")

        self.secoes = {
            "Esforços": secao_formulario("Esforços de cálculo no topo do colarinho", "↧", (
                ("Nome", self.nome), ("Nd máxima", self.n), ("Nd mínima", self.n_min), ("Mdx", self.mx), ("Vdx", self.vx), ("Mdy", self.my),
                ("Vdy", self.vy), ("Nd na montagem", self.n_montagem))),
            "Pilar": secao_formulario("Pilar", "▯", (
                ("Lado em x", self.hx), ("Lado em y", self.hy), ("Embutimento", self.lemb), ("fck do pilar", self.fck_pilar),
                ("Barra do pilar", self.phi_pilar))),
            "Cálice": secao_formulario("Cálice", "⊔", (
                (None, self.interface), ("Parede", self.parede), ("Folga", self.folga), ("Altura do colarinho", self.colarinho))),
            "Base": secao_formulario("Bloco ou sapata", "▭", (
                (None, self.base), ("Lado em x", self.lado_x), ("Lado em y", self.lado_y), ("Altura", self.altura),
                ("Estacas em x", self.estacas_x), ("Estacas em y", self.estacas_y), ("Entre estacas", self.s_estacas), ("fck", self.fck),
                ("Cobrimento por fora", self.cobrimento), ("Cobrimento no furo", self.cobrimento_int),
                ("Cobrimento embaixo", self.cobrimento_fundo))),
            "Critérios": secao_formulario("Critérios", "⚙", (("α", self.alfa), ("γn", self.gama_n), (None, self.somar)), aberta=False)}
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
        self.croqui = CroquiCalice()
        quadro = QuadroEsquema(self.croqui, lambda: cenas.calice(self.croqui), "Corte")
        quadro.setMinimumHeight(370)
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

        self.ind_cima = CartaoIndicador("Laços no terço de cima", "☰")
        self.ind_resto = CartaoIndicador("Laços no resto", "☰")
        self.ind_canto = CartaoIndicador("Cada canto", "⫽⫽")
        self.ind_susp = CartaoIndicador("Suspensão por direção", "⊔")
        self.indicadores = (self.ind_cima, self.ind_resto, self.ind_canto, self.ind_susp)
        linha = QHBoxLayout()
        linha.setSpacing(10)
        for c in self.indicadores:
            linha.addWidget(c, 1)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.tabela = QTableWidget(0, 4)
        self.tabela.setObjectName("tabelaCalice")
        self.tabela.setHorizontalHeaderLabels(("Verificação", "Solicitante", "Limite", "Situação"))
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

        cabecalho = CabecalhoFerramenta("Calculadora de cálice de fundação")
        self.botao_3d = QPushButton("Ferros em 3D")
        self.botao_3d.setObjectName("botaoFerros3d")
        self.botao_3d.setIcon(icone_claro("vista3d"))
        self.botao_3d.setToolTip("Abre as armaduras do último cálculo no visualizador 3D, com o concreto translúcido, o pilar e os avisos de "
                                 "colisão")
        self.botao_3d.setProperty("papel", "secundario")
        self.botao_3d.setMinimumHeight(40)
        self.botao_3d.setIconSize(QSize(20, 20))
        self.botao_3d.clicked.connect(lambda *_: self.abrir_3d())
        cabecalho.adicionar_acao(self.botao_3d)
        cabecalho.adicionar_acao(self.calcular_bt)
        self.exportador = Exportador(self, "Calculadora de cálice de fundação", documentos=self.documentos_do_detalhe).no_cabecalho(cabecalho)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · colarinho e fundo do cálice (NBR 9062:2017); o bloco e a sapata se "
                               "calculam nas calculadoras deles", f"cm · {self.u_forca} · {self.u_momento}"))
        cc.addWidget(divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        self.phi_pilar.currentIndexChanged.connect(self._entrada_mudou)
        self.nome.textChanged.connect(self._entrada_mudou)
        self.somar.toggled.connect(self._entrada_mudou)
        for w in (self.interface, self.base):
            w.escolhaAlterada.connect(self._entrada_mudou)
        self._ligar_campos()
        if calcular_ao_abrir:
            self.calcular()
        else:
            self.croqui.definir(self.dados())
        aplicar_estilo(self)

    def _ligar_campos(self) -> None:
        for w in (self.estacas_x, self.estacas_y, self.s_estacas):
            w.setEnabled(bool(self.base.valor()))
        self.alfa.setEnabled(self.interface.valor() != ca.CHAVES)

    def _entrada_mudou(self, *_args) -> None:
        self._ligar_campos()
        self.croqui.definir(self.dados())
        if self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def _estacas(self) -> tuple[tuple[float, float], ...]:
        if not self.base.valor():
            return ()
        nx, ny, s = int(self.estacas_x.value()), int(self.estacas_y.value()), self.s_estacas.value() / 100
        return tuple(((i - (nx - 1) / 2) * s, (k - (ny - 1) / 2) * s) for k in range(ny) for i in range(nx))

    def dados(self) -> ca.DadosCalice:
        def f(w) -> float:
            return un.para_interna(w.value(), "forca", self.u_forca)

        def m(w) -> float:
            return un.para_interna(w.value(), "momento", self.u_momento)
        normais = (f(self.n), f(self.n_min))
        cargas = tuple(ca.Carga(n, m(self.mx), f(self.vx), m(self.my), f(self.vy), nome) for n, nome in zip(normais, ("Nd máxima", "Nd mínima"),
                                                                                                           strict=True))
        return ca.DadosCalice(
            self.nome.text().strip() or "P1", self.hx.value() / 100, self.hy.value() / 100, self.lemb.value() / 100, self.interface.valor(),
            self.parede.value() / 100, self.folga.value() / 100, self.colarinho.value() / 100, self.altura.value() / 100,
            self.lado_x.value() / 100, self.lado_y.value() / 100, 0.0, self._estacas(), self.fck.value(), self.fck_pilar.value(),
            self.phi_pilar.currentData(), self.cobrimento.value() / 100, self.cobrimento_int.value() / 100, self.cobrimento_fundo.value() / 100,
            f(self.n_montagem), self.alfa.value(), self.gama_n.value(), self.somar.isChecked(), cargas)

    def _valor(self, v: float, unidade: str) -> str:
        for interna, grandeza, u in (("kN", "forca", self.u_forca), ("kN·m", "momento", self.u_momento)):
            if unidade == interna:
                v, unidade = un.de_interna(v, grandeza, u), u
                break
        return f"{un.formatar_numero(v, 2)} {unidade}".strip()

    def calcular(self) -> bool:
        d = self.dados()
        try:
            r = ca.calcular(d)
        except ValueError as erro:
            self.resultado = None
            texto = nas_unidades_da_tela(str(erro))
            self.erro.setText(f"⚠ {texto}")
            self.estado.definir(FALHA, texto)
            for c in self.indicadores:
                c.definir("—")
            self.tabela.setRowCount(0)
            self.resumo.setText("")
            self.avisos.clear()
            self.croqui.definir(d)
            return False
        self.erro.setText("")
        self.resultado = r
        n, (cima, resto, canto, susp) = un.formatar_numero, r.descricao
        self.ind_cima.definir(cima, f"2 ramos por parede · calculado {n(r.as_h, 2)} cm² · adotado {n(r.as_h_ef, 2)} cm²")
        self.ind_resto.definir(resto, f"2 ramos por parede · necessário {n(r.as_h2, 2)} cm²/m")
        self.ind_canto.definir(canto, f"calculado {n(r.as_canto, 2)} cm² · adotado {n(r.as_canto_ef, 2)} cm²")
        self.ind_susp.definir(susp, f"calculado {n(r.as_susp, 2)} cm² · adotado {n(r.as_susp_ef, 2)} cm²" if r.n_susp else "")
        partes = []
        for q in (r.x, r.y):
            comportamento = f", parede como consolo {q.vertical.tipo}" if q.vertical.tipo else ""
            partes.append(f"Direção {q.nome}: força na parede {self._valor(q.forcas.h, 'kN')}{comportamento}.")
        self.resumo.setText(f"{d.nome}: parede de {n(100 * d.hc, 1)} cm, {n(100 * d.fundo, 1)} cm de concreto sob o furo. {' '.join(partes)} "
                            f"Grampos verticais nas paredes: {sum(r.n_parede) * 2} ø{ca.texto(r.phi_parede)}.")
        self.tabela.setRowCount(len(r.verificacoes))
        for i, v in enumerate(r.verificacoes):
            for j, texto in enumerate((v.nome, self._valor(v.solicitante, v.unidade), ("≥ " if v.minimo else "≤ ") + self._valor(v.limite, v.unidade),
                                       "Atende" if v.ok else "Não atende")):
                self.tabela.setItem(i, j, QTableWidgetItem(texto))
        self.croqui.definir(d, r)
        self.avisos.clear()
        self.avisos.addItems([nas_unidades_da_tela(a) for a in r.avisos] or ["Sem avisos."])
        self.estado.definir(ATUALIZADO, "todas as verificações atendem" if r.ok else "há verificação que não atende", nao_atende=not r.ok)
        return True

    def documentos_do_detalhe(self) -> list:
        """A fôrma, os cortes, a planta de armadura e a tabela de ferros."""
        from estructo.aplicacoes import calice_desenho
        return [calice_desenho.documento(self.resultado)] if self.resultado is not None else []

    def abrir_3d(self):
        """As armaduras do último cálculo em «Ferros em 3D», a mesma janela das vigas e dos pilares."""
        if self.resultado is None or self.estado.estado != ATUALIZADO:
            self.erro.setText("⚠ Clique em Calcular antes de abrir os ferros em 3D.")
            return None
        from estructo.colisao import calice_3d, realista
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        if self.janela_3d is not None:
            self.janela_3d.close()
        r = self.resultado
        barras, hospedeiros, contatos = calice_3d.barras_calice(r)
        barras = realista.da_peca(barras, hospedeiros, contatos)
        j = JanelaArmaduras3D(barras, hospedeiros, titulo=r.dados.nome, parent=self, contatos=contatos, pecas=calice_3d.pilar(r))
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
