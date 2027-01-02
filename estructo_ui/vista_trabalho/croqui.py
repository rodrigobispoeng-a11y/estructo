"""A janela da treliça por croqui (MET.44b, pedido do Eng. Rodrigo): desenha e ajusta a treliça já criada, barra a barra, no plano dela.

Trabalha numa cópia: o modelo só muda em «Aplicar», com um comando só. Aqui dentro, Ctrl+Z e Ctrl+Y valem para o croqui.
"""
from __future__ import annotations

import math
from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea, QSpinBox,
                               QToolBar, QVBoxLayout, QWidget)

from estructo.aplicacoes import vista_de_trabalho as av
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import croqui_trelica as cq
from estructo.modelo import vistas_trabalho as vt
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar
from estructo_ui.vista_trabalho import quadro_croqui as qc

INSTRUCAO = {
    qc.SELECIONAR: "Arraste os quadrados para mudar a forma, um montante para os lados ou um nó ao longo do banzo. Clique ou janela escolhe, Delete apaga.",
    qc.BARRA: "Pergunta o tipo da barra. O montante sai de um clique no banzo; o banzo e a diagonal, de dois pontos.",
    qc.DIVIDIR: "Marque dois pontos do banzo: o trecho entre eles se divide em espaços iguais. Onde já houver montante ou diagonal, não divide.",
    qc.APAGAR: "Clique numa barra para apagá-la. Num nó, saem os montantes e as diagonais dele; se for ponto de controle, os dois trechos do banzo viram um.",
    qc.INVERTER: "Clique nas diagonais, ou abra uma janela sobre elas, e tecle Enter: elas viram para o outro lado no mesmo painel. Esc sai.",
    qc.A_ESPELHAR: "Clique nas barras a espelhar, ou abra uma janela sobre elas, e tecle Enter. Depois, marque o ponto do espelho.",
    qc.ESPELHAR: "Marque o ponto do espelho: as barras escolhidas se copiam do outro lado dele. Esc sai.",
    qc.PONTO: "Clique num banzo para criar um ponto de controle, ou num ponto já criado para tirá-lo.",
    qc.DISTANCIA: "Marque dois pontos para medir a distância e a inclinação entre eles.",
    qc.ANGULO: "Marque o vértice e depois um ponto de cada lado do ângulo.",
    qc.COTA: "Marque os dois pontos e depois o lugar da linha de cota. Para cima ou para baixo mede na horizontal; para o lado, na vertical.",
    qc.COTA_ANGULAR: "Marque o vértice, um ponto de cada lado e depois o lugar do arco.",
}
FERRAMENTAS = ((qc.SELECIONAR, "Selecionar", "selecionar"), (qc.BARRA, "Barra", "barra_metalica"), (qc.PONTO, "Ponto de controle", "recorte_ponta"),
               (qc.INVERTER, "Inverter diagonal", "inverter"), (qc.ESPELHAR, "Espelhar", "espelhar"),
               (qc.APAGAR, "Apagar", "apagar"), None,
               (qc.DISTANCIA, "Distância", "distancia"), (qc.ANGULO, "Ângulo", "angulo_insercao"), (qc.COTA, "Cota", "cota_linear"),
               (qc.COTA_ANGULAR, "Cota de ângulo", "cota_angular"))


def referencias(edificio, conjunto) -> list[tuple]:
    """(nome, a, b) das peças do edifício que estão no plano da treliça, menos as dela, nas coordenadas do croqui."""
    a, b = conjunto.pontos
    vista = vt.por_dois_pontos(a, b)
    if math.dist(a[:2], b[:2]) < 0.5:
        return []
    minhas, saida = set(conjunto.barras.values()), []
    vao = math.dist(a[:2], b[:2])
    for x in av.pecas(edificio):
        p, q = vista.no_plano(x.a), vista.no_plano(x.b)
        if x.id in minhas or max(abs(p[2]), abs(q[2])) > av.PROFUNDIDADE or math.dist(p[:2], q[:2]) < 0.05 or max(p[0], q[0]) < -2.0 or min(p[0], q[0]) > vao + 2.0:
            continue
        saida.append((x.nome, p[:2], q[:2]))
    return saida


class JanelaCroqui(QDialog):
    """`croqui` e `valores` são o resultado, depois de `exec` aceito."""

    def __init__(self, edificio, conjunto: cj.ConjuntoMetalico, pai=None) -> None:
        super().__init__(pai)
        self.setWindowTitle(f"Croqui da treliça: {conjunto.nome}")
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint)
        self.resize(1280, 760)
        self.edificio, self.conjunto = edificio, conjunto
        self.croqui, self.valores = cq.da_macro(conjunto), dict(conjunto.parametros)
        self._antes: list = []
        self._depois: list = []
        self._calado = False
        self._do_arrasto: cq.Croqui | None = None
        a, b = conjunto.pontos
        self.vista = vt.por_dois_pontos((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))
        self.quadro = qc.QuadroCroqui()
        self.quadro.referencias, self.quadro.cotas_do_apoio = referencias(edificio, conjunto), (a[2], b[2])
        self.quadro.escolheu.connect(self._escolheu)
        self.quadro.escolheuVarias.connect(self._escolheu_varias)
        self.quadro.apagou.connect(lambda k, no: self._fazer((lambda c: cq.apagar(c, [k])) if k else (lambda c: cq.apagar_no(c, no))))
        self.quadro.dividido, self.quadro.espelhado = self._dividido, self._espelhadas
        self.quadro.pontosMarcados.connect(self._pontos)
        self.quadro.arrastou.connect(self._arrastou)
        self.quadro.cadeado.connect(lambda k: self._fazer(lambda c: cq.travar(c, [k], not c.barras[k].travada)))
        self.quadro.cotaEscolhida.connect(self._escolher_cota)
        self.acoes: dict[str, QAction] = {}
        self.instrucao, self.cursor = QLabel(wordWrap=True), QLabel()
        self.aviso = QLabel(wordWrap=True)
        pintar(self.aviso, lambda: f"color: {CORES.vermelho}")
        self.quadro.cursorMudou.connect(self.cursor.setText)
        self.coordenada = QLineEdit(placeholderText="x;z ou @dx;dz ou L ou L<ângulo", maximumWidth=230,
                                    toolTip="Em metros, a partir do apoio 1: x;z. A partir do último ponto: @dx;dz, L<graus ou só o comprimento, na direção do cursor.")
        self.coordenada.returnPressed.connect(self._digitado)
        pe = QHBoxLayout()
        pe.addWidget(self.instrucao, 1)
        pe.addWidget(QLabel("Coordenada (m)"))
        pe.addWidget(self.coordenada)
        desenho = QVBoxLayout()
        desenho.addWidget(self._barra_de_ferramentas())
        desenho.addWidget(self.quadro, 1)
        desenho.addLayout(pe)
        desenho.addWidget(self.cursor)
        linha = QHBoxLayout(self)
        linha.addLayout(desenho, 1)
        linha.addWidget(self._lado())
        for tecla, fazer in ((QKeySequence.StandardKey.Undo, self.desfazer), (QKeySequence.StandardKey.Redo, self.refazer), (QKeySequence("Ctrl+Y"), self.refazer),
                             (QKeySequence(Qt.Key.Key_Delete), self.apagar)):
            QShortcut(tecla, self, activated=fazer)
        self.usar(qc.SELECIONAR)
        self._mostrar()

    # --- montagem -------------------------------------------------------------------------------------------------
    def _barra_de_ferramentas(self) -> QToolBar:
        fita = self.fita = QToolBar()
        self.tipos = QMenu(self)
        self.tipos.setToolTipsVisible(True)
        for tipo in (qc.BANZO, cq.DIAGONAL, cq.MONTANTE):
            amostra = QPixmap(22, 12)
            amostra.fill(qc.cor_da(tipo))
            self.tipos.addAction(QIcon(amostra), tipo, lambda t=tipo: self.desenhar_barra(t))
        # fechada sem escolher, a ferramenta continua a que era
        self.tipos.aboutToHide.connect(lambda: self.acoes[self.quadro.ferramenta].setChecked(True))
        fita.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        grupo = QActionGroup(self)
        for x in FERRAMENTAS:
            if x is None:
                fita.addSeparator()
                continue
            nome, texto, desenho = x
            acao = QAction(icone(desenho), texto, self, checkable=True, toolTip=INSTRUCAO[nome])
            acao.triggered.connect(lambda _=False, n=nome: self.perguntar_o_tipo() if n == qc.BARRA else self.usar(n, com_a_escolha=True))
            grupo.addAction(acao)
            fita.addAction(acao)
            self.acoes[nome] = acao
        self.acoes[qc.A_ESPELHAR] = self.acoes[qc.ESPELHAR]
        self.acoes[qc.DIVIDIR] = QAction("Dividir", self, checkable=True)          # o botão fica ao lado, com a quantidade de espaços
        grupo.addAction(self.acoes[qc.DIVIDIR])
        fita.addSeparator()
        for nome, texto, desenho, dica, fazer in (("desfazer", "Desfazer", "desfazer", "Ctrl+Z", self.desfazer), ("refazer", "Refazer", "refazer", "Ctrl+Y", self.refazer),
                                                  ("enquadrar", "Enquadrar", "enquadrar", "Mostra a treliça inteira", self.quadro.enquadrar)):
            acao = QAction(icone(desenho), texto, self, toolTip=f"{texto} ({dica})" if "Ctrl" in dica else dica)
            acao.triggered.connect(lambda _=False, f=fazer: f())
            fita.addAction(acao)
            fita.widgetForAction(acao).setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            self.acoes[nome] = acao
        return fita

    def _grupo(self, titulo: str) -> tuple[QGroupBox, QGridLayout]:
        caixa = QGroupBox(titulo)
        grade = QGridLayout(caixa)
        grade.setColumnStretch(1, 1)
        return caixa, grade

    def _lado(self) -> QWidget:
        corpo = QWidget()
        coluna = QVBoxLayout(corpo)
        coluna.setContentsMargins(0, 0, 6, 0)
        # começar por um modelo
        caixa, grade = self._grupo("Começar por um modelo")
        self._modelos = dict(cq.modelos(self.conjunto))
        nome = f"{self.valores.get('contorno')}: {self.valores.get('trelicado')}"
        self.modelo = CampoEscolha([(n, n) for n in self._modelos], nome if nome in self._modelos else next(iter(self._modelos)))
        usar = QPushButton("Usar", toolTip="Troca o desenho pelo modelo, com as alturas e o painel da treliça. Ctrl+Z volta.")
        usar.clicked.connect(self.usar_modelo)
        grade.addWidget(self.modelo, 0, 0, 1, 2)
        grade.addWidget(usar, 0, 2)
        coluna.addWidget(caixa)
        # a forma
        caixa, grade = self._grupo("Alturas, entre os eixos dos banzos")
        self.altura_apoio = CampoNumerico("comprimento", 0.0, unidade="m", minimo=0.0, maximo=50.0, casas=3)
        self.altura_cumeeira = CampoNumerico("comprimento", 0.0, unidade="m", minimo=0.0, maximo=50.0, casas=3)
        for i, (texto, campo, fazer, dica) in enumerate((
                ("No apoio", self.altura_apoio, cq.mudar_altura_no_apoio, "O banzo que não está nos apoios sobe ou desce inteiro. Os montantes e as diagonais acompanham."),
                ("Na cumeeira", self.altura_cumeeira, cq.mudar_altura_na_cumeeira, "Só a cumeeira sobe ou desce, e a inclinação das águas muda."))):
            campo.setToolTip(dica)
            campo.valorAlterado.connect(lambda v, f=fazer: self._do_campo(lambda c: f(c, v)))
            grade.addWidget(QLabel(texto), i, 0)
            grade.addWidget(campo, i, 1)
        coluna.addWidget(caixa)
        # espaços iguais
        caixa, grade = self._grupo("Dividir em espaços iguais")
        self.espacos = QSpinBox(minimum=1, maximum=60, value=max(2, sum(k[:1] == "M" for k in self.croqui.barras) - 1))
        self.sentido = CampoEscolha([(s, s) for s in cq.SENTIDOS], cq.PARA_O_MEIO)
        self.com_montantes = QCheckBox("Montantes em cada divisão", checked=True)
        self.botao_dividir = QPushButton("Dividir entre dois pontos", checkable=True, toolTip=INSTRUCAO[qc.DIVIDIR])
        self.botao_dividir.clicked.connect(lambda ligado: self.usar(qc.DIVIDIR if ligado else qc.SELECIONAR))
        pintar(self.botao_dividir, lambda: f"QPushButton:checked {{ background: {CORES.petroleo}; color: white; }}")
        self.acoes[qc.DIVIDIR].toggled.connect(self.botao_dividir.setChecked)
        for i, (texto, campo) in enumerate((("Espaços", self.espacos), ("Diagonais", self.sentido))):
            grade.addWidget(QLabel(texto), i, 0)
            grade.addWidget(campo, i, 1)
        grade.addWidget(self.com_montantes, 2, 0, 1, 2)
        grade.addWidget(self.botao_dividir, 3, 0, 1, 2)
        coluna.addWidget(caixa)
        # a barra escolhida
        self.caixa_barra, grade = self._grupo("Barra escolhida")
        self.funcao = CampoEscolha([(f, f) for f in cq.FUNCOES], cq.DIAGONAL)
        self.funcao.escolhaAlterada.connect(self._trocar_funcao)
        self.comprimento = QLabel()
        self.porcento = CampoNumerico("adimensional", 0.0, unidade="%", casas=2, minimo=-20.0, maximo=20.0)
        self.graus = CampoNumerico("angulo", 0.0, unidade="°", casas=2, minimo=-math.radians(87.0), maximo=math.radians(87.0))
        dica = "Da esquerda para a direita, positiva quando sobe. Gira no apoio e leva a cumeeira; a água vizinha acompanha."
        for campo in (self.porcento, self.graus):
            campo.setToolTip(dica)
        self.porcento.valorAlterado.connect(lambda v: self._inclinar(v))
        self.graus.valorAlterado.connect(lambda v: self._inclinar(math.tan(v)))
        self.travada = QCheckBox("Travada", toolTip="Com o cadeado fechado a barra não sai do lugar: só as pontas se ajustam quando a forma da treliça muda.")
        self.travada.setIcon(icone("cadeado_fechado"))
        self.travada.clicked.connect(lambda v: self._fazer(lambda c: cq.travar(c, self.quadro.selecao, v)))
        self.botao_apagar = QPushButton(icone("apagar"), "Apagar", toolTip="Delete")
        self.botao_apagar.clicked.connect(self.apagar)
        self._rotulos_da_inclinacao = [QLabel("Inclinação"), QLabel("Em graus")]
        for i, (texto, campo) in enumerate(((QLabel("Tipo"), self.funcao), (QLabel("Comprimento"), self.comprimento),
                                            (self._rotulos_da_inclinacao[0], self.porcento), (self._rotulos_da_inclinacao[1], self.graus))):
            grade.addWidget(texto, i, 0)
            grade.addWidget(campo, i, 1)
        grade.addWidget(self.travada, 4, 0)
        grade.addWidget(self.botao_apagar, 4, 1)
        coluna.addWidget(self.caixa_barra)
        # atenções
        self.caixa_atencao, grade = self._grupo("Atenção")
        self.atencao = QLabel(wordWrap=True)
        grade.addWidget(self.atencao, 0, 0, 1, 2)
        coluna.addWidget(self.caixa_atencao)
        coluna.addStretch(1)
        rolagem = QScrollArea(widgetResizable=True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setWidget(corpo)
        nomes = QCheckBox("Nomes das barras", checked=True)
        nomes.toggled.connect(self._mostrar_nomes)
        self.botao_aplicar = QPushButton("Aplicar à treliça", default=False, autoDefault=False)
        self.botao_aplicar.clicked.connect(self.accept)
        cancelar = QPushButton("Cancelar", autoDefault=False)
        cancelar.clicked.connect(self.reject)
        botoes = QHBoxLayout()
        botoes.addWidget(self.botao_aplicar, 1)
        botoes.addWidget(cancelar)
        lado = QWidget()
        corpo.ensurePolished()
        lado.setFixedWidth(max(380, corpo.sizeHint().width() + rolagem.verticalScrollBar().sizeHint().width() + 8))
        tudo = QVBoxLayout(lado)
        tudo.setContentsMargins(0, 0, 0, 0)
        tudo.addWidget(rolagem, 1)
        tudo.addWidget(nomes)
        tudo.addWidget(self.aviso)
        tudo.addLayout(botoes)
        for botao in lado.findChildren(QPushButton):
            botao.setAutoDefault(False)
        return lado

    # --- mudar o croqui -------------------------------------------------------------------------------------------
    def _fazer(self, mudar, selecao=None) -> bool:
        """Uma mudança, com o motivo à vista quando não dá."""
        try:
            novo = mudar(self.croqui)
        except cj.ConjuntoInvalido as erro:
            self._dizer(str(erro))
            self._mostrar()
            return False
        self._guardar()
        self.croqui = novo
        if selecao is not None:
            self.quadro.selecao = frozenset(selecao)
        self._dizer("")
        self._mostrar()
        return True

    def _do_campo(self, mudar) -> None:
        if not self._calado:
            self._fazer(mudar)

    def _guardar(self) -> None:
        self._antes.append((self.croqui, self.valores))
        self._depois.clear()

    def _dizer(self, motivo: str) -> None:
        self.aviso.setText(f"{motivo[:1].upper()}{motivo[1:]}." if motivo else "")

    def _voltar(self, de: list, para: list) -> None:
        if de:
            para.append((self.croqui, self.valores))
            self.croqui, self.valores = de.pop()
            self._dizer("")
            self._mostrar()

    def desfazer(self) -> None:
        self._voltar(self._antes, self._depois)

    def refazer(self) -> None:
        self._voltar(self._depois, self._antes)

    def usar_modelo(self) -> None:
        valores = self._modelos[self.modelo.valor()]
        try:
            novo = cq.do_modelo(self.conjunto, valores)
        except cj.ConjuntoInvalido as erro:
            self._dizer(str(erro))
            return
        self._guardar()
        self.croqui, self.valores = novo.com(cotas=()), {**self.valores, **valores}
        self.quadro.selecao = frozenset()
        self._dizer("")
        self.quadro.enquadrar()
        self._mostrar()

    def perguntar_o_tipo(self) -> None:
        """A cada clique em «Barra»: banzo, diagonal ou montante."""
        prontos = cq.tem_os_banzos(self.croqui)
        for acao in self.tipos.actions():
            acao.setEnabled(prontos or acao.text() == qc.BANZO)
            acao.setToolTip("" if acao.isEnabled() else "Desenhe antes os dois banzos.")
        botao = self.fita.widgetForAction(self.acoes[qc.BARRA])
        self.tipos.popup(botao.mapToGlobal(botao.rect().bottomLeft()))

    def desenhar_barra(self, tipo: str) -> None:
        self.quadro.funcao = tipo
        self.usar(qc.BARRA)
        self.instrucao.setText("Montante: clique num ponto do banzo, e ele vai até o outro. Esc termina." if tipo == cq.MONTANTE else
                               f"{tipo}: marque as duas pontas. Encaixa nos nós e nas barras. Shift trava na horizontal ou na vertical. Esc termina.")

    def _como_dividir(self) -> tuple:
        return self.espacos.value(), self.sentido.valor(), self.com_montantes.isChecked()

    def _dividido(self, p, q) -> cq.Croqui | None:
        try:
            return cq.dividir_entre(self.croqui, p, q, *self._como_dividir())
        except cj.ConjuntoInvalido:
            return None

    def _espelhadas(self, p) -> dict:
        try:
            novo, copias = cq.espelhar(self.croqui, self.quadro.selecao, p)
        except cj.ConjuntoInvalido:
            return {}
        return {k: novo.barras[k] for k in copias}

    def _invertidas(self, c: cq.Croqui) -> dict:
        """As diagonais escolhidas já viradas, para a prévia."""
        try:
            return {k: b for k, b in cq.inverter(c, self.quadro.selecao).barras.items() if k in self.quadro.selecao}
        except cj.ConjuntoInvalido:
            return {}

    def _inclinar(self, tangente: float) -> None:
        if not self._calado and len(self.quadro.selecao) == 1:
            [k] = self.quadro.selecao
            self._fazer(lambda c: cq.inclinar(c, k, tangente))

    def _trocar_funcao(self, f: str) -> None:
        if self._calado or not self.quadro.selecao:
            return
        novas: list[str] = []

        def trocar(c):
            c, chaves = cq.trocar_funcao(c, sorted(self.quadro.selecao), f)
            novas.extend(chaves)
            return c
        if self._fazer(trocar):
            self.quadro.selecao = frozenset(novas)
            self._mostrar()

    def apagar(self) -> None:
        if self.quadro.cota_escolhida >= 0:
            i, self.quadro.cota_escolhida = self.quadro.cota_escolhida, -1
            self._fazer(lambda c: c.com(cotas=[x for j, x in enumerate(c.cotas) if j != i]))
        elif self.quadro.selecao:
            sai = self.quadro.selecao
            self._fazer(lambda c: cq.apagar(c, sai), ())

    # --- do desenho -----------------------------------------------------------------------------------------------
    def usar(self, ferramenta: str, com_a_escolha: bool = False) -> None:
        if ferramenta == qc.APAGAR and com_a_escolha and (self.quadro.selecao or self.quadro.cota_escolhida >= 0):          # apaga o que já está escolhido
            self.apagar()
            ferramenta = qc.SELECIONAR
        if ferramenta == qc.ESPELHAR and not self.quadro.selecao:
            ferramenta = qc.A_ESPELHAR
        if ferramenta == qc.INVERTER:                         # as diagonais já escolhidas entram; o resto sai da escolha
            self.quadro.selecao = frozenset(k for k in self.quadro.selecao if k[:1] == "D")
        self.acoes[ferramenta].setChecked(True)
        self.quadro.definir_ferramenta(ferramenta)
        self._mostrar()
        self.instrucao.setText(INSTRUCAO[ferramenta])
        self._dizer("")

    def _escolheu(self, chave: str, somando: bool) -> None:
        s = self.quadro.selecao
        self.quadro.selecao = (s ^ {chave} if chave else s) if somando else frozenset({chave} if chave else ())
        self.quadro.cota_escolhida = -1
        self._mostrar()

    def _escolheu_varias(self, chaves, somando: bool) -> None:
        self.quadro.selecao = frozenset(chaves) | (self.quadro.selecao if somando else frozenset())
        self.quadro.cota_escolhida = -1
        self._mostrar()

    def _escolher_cota(self, i: int) -> None:
        self.quadro.selecao, self.quadro.cota_escolhida = frozenset(), i
        self._mostrar()

    def _pontos(self, ferramenta: str, pontos) -> None:
        if ferramenta == qc.BARRA:
            tipo = self.quadro.funcao
            if tipo == cq.MONTANTE:
                self._fazer(lambda c: cq.criar_montante(c, *pontos)[0])
            else:
                self._fazer(lambda c: cq.desenhar(c, cq.qual_banzo(c, *pontos) if tipo == qc.BANZO else tipo, *pontos)[0])
        elif ferramenta == qc.ESPELHAR:
            copias = []

            def espelhar(c):
                novo, copias[:] = cq.espelhar(c, self.quadro.selecao, pontos[0])
                return novo
            if self._fazer(espelhar):
                self.quadro.selecao = frozenset(copias)
                self.usar(qc.SELECIONAR)
                self._mostrar()
        elif ferramenta == qc.DIVIDIR:
            self._fazer(lambda c: cq.dividir_entre(c, *pontos, *self._como_dividir()))
        elif ferramenta == qc.PONTO:
            [p] = pontos
            quinas = cq.pontos_de_controle(self.croqui)
            self._fazer(lambda c: (cq.tirar_ponto if any(cq.mesmo(p, q) for q in quinas) else cq.criar_ponto)(c, p))
        elif ferramenta == qc.COTA:
            self._fazer(lambda c: c.com(cotas=[*c.cotas, cq.Cota(cq.LINEAR, tuple(pontos[:2]), pontos[2])]))
        elif ferramenta == qc.COTA_ANGULAR:
            v, a, b, lugar = pontos
            self._fazer(lambda c: c.com(cotas=[*c.cotas, cq.Cota(cq.ANGULAR, (a, v, b), lugar)]))
        elif ferramenta == qc.DISTANCIA:
            a, b = pontos
            inclinacao = f"   {100 * (b[1] - a[1]) / (b[0] - a[0]):.2f} %".replace(".", ",") if abs(b[0] - a[0]) > cq.TOL else ""
            self.cursor.setText(f"Distância {self.quadro.texto_da_distancia(a, b)}{inclinacao}   dX {qc.metros(b[0] - a[0])}   dZ {qc.metros(b[1] - a[1])}")

    def _arrastou(self, chave: str, de, para, acabou: bool) -> None:
        """Enquanto o botão não solta, o desenho acompanha; onde não dá, fica no último lugar que serviu."""
        try:
            novo = cq.mover_montante(self.croqui, chave, para[0] - de[0]) if chave else cq.mover_no(self.croqui, de, para)
            self._do_arrasto, motivo = novo, ""
        except cj.ConjuntoInvalido as erro:
            novo, motivo = self._do_arrasto or self.croqui, str(erro)
        if acabou:
            novo, self._do_arrasto = self._do_arrasto, None
            if novo is not None and novo != self.croqui:
                self._guardar()
                self.croqui = novo
            self._mostrar()
        else:
            self._mostrar(novo)
        self._dizer(motivo)

    def _digitado(self) -> None:
        if self.quadro.ferramenta in qc.SEM_PONTO:
            self._dizer("escolha antes a ferramenta que marca pontos")
            return
        anterior = self.quadro.marcados[-1] if self.quadro.marcados else None
        try:
            ponto = av.ponto_digitado(self.coordenada.text(), self.vista, anterior, self.quadro.cursor_no_plano)
        except ValueError as erro:
            self._dizer(str(erro))
            return
        self.coordenada.clear()
        self._dizer("")
        self.quadro.marcar(ponto)

    def _mostrar_nomes(self, sim: bool) -> None:
        self.quadro.nomes = sim
        self.quadro.update()

    def keyPressEvent(self, ev) -> None:  # noqa: N802
        if ev.key() == Qt.Key.Key_Escape:                     # larga o traço, depois a ferramenta e a escolha; nunca fecha a janela com o desenho
            if not self.quadro.largar():
                if self.quadro.ferramenta != qc.SELECIONAR:
                    self.usar(qc.SELECIONAR)
                else:
                    self._escolheu("", False)
            self._do_arrasto = None
            self._mostrar()
            return
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.quadro.ferramenta in (qc.INVERTER, qc.A_ESPELHAR):
            if self.quadro.ferramenta == qc.INVERTER:
                self._fazer(lambda c: cq.inverter(c, self.quadro.selecao), ())
            elif self.quadro.selecao:
                self.usar(qc.ESPELHAR)
            else:
                self._dizer("escolha antes as barras a espelhar")
            return
        super().keyPressEvent(ev)

    # --- mostrar --------------------------------------------------------------------------------------------------
    def _mostrar(self, no_arrasto: cq.Croqui | None = None) -> None:
        c, q = no_arrasto or self.croqui, self.quadro
        q.croqui, q.atencoes, q.selecao = c, cq.atencoes(c), q.selecao & set(c.barras)
        q.invertido = self._invertidas(c) if q.ferramenta == qc.INVERTER else {}
        q.cota_escolhida = q.cota_escolhida if q.cota_escolhida < len(c.cotas) else -1
        self._calado = True
        no_apoio, topo = cq.altura_no_apoio(c), cq.cumeeira(c)
        na_cumeeira = None if topo is None else cq.altura_no(c, topo[0])
        for campo, v in ((self.altura_apoio, no_apoio), (self.altura_cumeeira, na_cumeeira)):
            campo.setEnabled(v is not None)
            campo.definir_valor(0.0 if v is None else v)
        self.caixa_barra.setVisible(bool(q.selecao))
        if q.selecao:
            escolhidas = sorted(q.selecao)
            b = c.barras[escolhidas[0]]
            uma = len(escolhidas) == 1
            self.caixa_barra.setTitle(f"Barra {escolhidas[0]}" if uma else f"{len(escolhidas)} barras escolhidas")
            self.funcao.definir_valor(cq.funcao(escolhidas[0]))
            if len({cq.funcao(k) for k in escolhidas}) > 1:               # de tipos diferentes: o campo fica vazio
                self.funcao.setCurrentIndex(-1)
            self.comprimento.setText(f"{qc.metros(sum(c.barras[k].comprimento for k in escolhidas))} m{'' if uma else ' no total'}")
            inclinada = uma and cq.inclinacao(b) is not None and not b.flecha
            for campo in (self.porcento, self.graus, *self._rotulos_da_inclinacao):
                campo.setVisible(inclinada)
            if inclinada:
                self.porcento.definir_valor(cq.inclinacao(b))
                self.graus.definir_valor(math.radians(cq.graus(b)))
                for campo in (self.porcento, self.graus):
                    campo.setEnabled(cq.do_banzo(escolhidas[0]))
            self.travada.setChecked(all(c.barras[k].travada for k in escolhidas))
        self._calado = False
        self.caixa_atencao.setVisible(bool(q.atencoes))
        textos = list(dict.fromkeys(a.texto for a in q.atencoes))
        self.atencao.setText("\n".join([*textos[:6], *([f"E mais {len(textos) - 6}."] if len(textos) > 6 else [])]))
        self.acoes["desfazer"].setEnabled(bool(self._antes))
        self.acoes["refazer"].setEnabled(bool(self._depois))
        self.botao_aplicar.setEnabled(bool(c.barras))
        q.update()

    def resultado(self) -> cj.ConjuntoMetalico:
        return replace(self.conjunto, croqui=cq.para_dados(self.croqui), parametros=self.valores)

    def accept(self) -> None:
        """Só fecha se a macro aceita o desenho; senão, diz o motivo aqui mesmo."""
        try:
            cj.gerar(self.resultado(), self.edificio.barras_metalicas, **cj.entorno(self.edificio))
        except cj.ConjuntoInvalido as erro:
            self._dizer(str(erro))
            return
        super().accept()
