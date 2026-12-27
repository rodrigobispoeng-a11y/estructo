"""As cargas sobre a estrutura metálica na vista 3D (MET.35, pedido do Eng. Rodrigo de 26/12/2026): em nó, em barra e em plano, como no CYPE 3D.

Com a ferramenta na mão, o painel guarda o caso e o valor, e cada clique (ou janela) lança a carga; «Editar carga» abre a que já existe.
O modelo só muda pelos comandos de `modelo.cargas_3d` e `modelo.nos_metalicos`.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QToolBar, QToolButton, QVBoxLayout,
                               QWidget)

from estructo.analitico import cargas_em_planos as cp
from estructo.aplicacoes import cargas_em_3d as c3d
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_3d as c3
from estructo.modelo import nos_metalicos as nm
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.janela_principal_util import MenuQueFicaAberto
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone
from estructo_ui.vista_trabalho import cargas_desenho as cd
from estructo_ui.vista_trabalho import estrutura3d as m3
from estructo_ui.vista_trabalho import quadro as qd
from estructo_ui.vista_trabalho.quadro3d import CARGA_BARRA, CARGA_NO, CARGA_PLANO, DE_CARGA, EDITAR_CARGA

TITULOS = {CARGA_NO: "Carga em nó", CARGA_BARRA: "Carga em barra", CARGA_PLANO: "Carga em plano", EDITAR_CARGA: "Editar carga"}
DESENHOS = {CARGA_NO: "carga_no", CARGA_BARRA: "carga_barra", CARGA_PLANO: "carga_plano", EDITAR_CARGA: "carga_editar"}
INSTRUCAO = {CARGA_NO: "Clique nos nós que recebem a carga do painel, ou arraste uma janela sobre eles. Esc sai.",
             CARGA_BARRA: "Clique nas barras, vigas e pilares que recebem a carga do painel, ou arraste uma janela. Esc sai.",
             CARGA_PLANO: "Marque os cantos do plano. Clique de novo no primeiro, ou Enter, fecha. Esc larga o traço.",
             EDITAR_CARGA: "Clique numa carga, ou na peça ou no nó que a recebe. Delete apaga a escolhida."}
AO_FIM, AO_MEIO = "até o fim", "no meio"


def _caixa(cor: QColor, marca: str) -> QIcon:
    """A caixa de marcar na cor do caso. `marca`: "sim", "nao" ou "parte". O menu do tema troca a marca pelo ícone quando a ação tem os dois."""
    figura = QPixmap(32, 32)
    figura.setDevicePixelRatio(2.0)
    figura.fill(Qt.GlobalColor.transparent)
    p = QPainter(figura)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(cor, 1.6))
    p.setBrush(Qt.BrushStyle.NoBrush if marca == "nao" else cor)
    p.drawRoundedRect(QRectF(1.5, 1.5, 13, 13), 2.5, 2.5)
    p.setPen(QPen(QColor("white"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if marca == "sim":
        p.drawPolyline(QPolygonF([QPointF(4.4, 8.2), QPointF(7.0, 10.8), QPointF(11.6, 5.4)]))
    elif marca == "parte":
        p.drawLine(QPointF(4.8, 8.0), QPointF(11.2, 8.0))
    p.end()
    return QIcon(figura)


class FiltroDeCasos(QToolButton):
    """Os casos de carga à vista no 3D, um por caixa, com «Todas as cargas» em cima (pedido do Eng. Rodrigo de 26/12/2026). O menu fica aberto
    enquanto se marca, e a cor ao lado do nome é a do desenho. Guarda os desligados: o caso criado depois já nasce à vista."""

    mudou = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.casos: list[tuple[str, str, QColor]] = []
        self.ocultos: frozenset[str] = frozenset()
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setIcon(icone("filtro_cargas"))
        self.setToolTip("Marque os casos de carga que aparecem no 3D. Só o desenho muda: o cálculo leva todos.")
        self.setMenu(MenuQueFicaAberto(self))
        self.acoes: dict[str, QAction] = {}

    def definir(self, casos) -> None:
        """`casos`: [(nome, chave, cor)]. O menu só é refeito quando a lista muda, para não fechar na mão de quem marca."""
        if casos != self.casos:
            self.casos, menu = list(casos), self.menu()
            menu.clear()
            self.todas = menu.addAction("Todas as cargas")
            self.todas.setCheckable(True)
            self.todas.triggered.connect(self._todas)
            menu.addSeparator()
            self.acoes = {}
            for nome, chave, _cor in self.casos:
                acao = self.acoes[chave] = menu.addAction(nome)
                acao.setCheckable(True)
                acao.triggered.connect(lambda ligada, c=chave: self.mostrar(c, ligada))
            self.ocultos &= frozenset(self.acoes)
        self._escrever()

    def _todas(self, ligada: bool) -> None:
        self._trocar(frozenset() if ligada else frozenset(self.acoes))

    def mostrar(self, chave: str, ligada: bool = True) -> None:
        self._trocar(self.ocultos - {chave} if ligada else self.ocultos | {chave})

    def _trocar(self, ocultos: frozenset) -> None:
        mudou, self.ocultos = ocultos != self.ocultos, ocultos
        self._escrever()
        if mudou:
            self.mudou.emit()

    def _escrever(self) -> None:
        if not self.casos:
            return
        self.todas.setChecked(not self.ocultos)
        self.todas.setIcon(_caixa(QColor(CORES.petroleo), "sim" if not self.ocultos else "nao" if len(self.ocultos) == len(self.casos) else "parte"))
        for _nome, chave, cor in self.casos:
            self.acoes[chave].setChecked(chave not in self.ocultos)
            self.acoes[chave].setIcon(_caixa(cor, "nao" if chave in self.ocultos else "sim"))
        ligados = [nome for nome, chave, _cor in self.casos if chave not in self.ocultos]
        self.setText("Cargas à vista: " + ("todas" if not self.ocultos else "nenhuma" if not ligados else ligados[0] if len(ligados) == 1 else
                                           f"{len(ligados)} de {len(self.casos)} casos"))


class DesenhoDaCarga(QWidget):
    """A peça deitada com a carga por cima, na proporção das medidas."""

    def __init__(self) -> None:
        super().__init__()
        self.carga = c3.CargaNaBarra()
        self.setFixedHeight(74)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(300, 74)

    def definir(self, carga) -> None:
        self.carga = carga
        self.update()

    def paintEvent(self, _ev) -> None:  # noqa: N802
        p, c = QPainter(self), self.carga
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        a, b, y = 22.0, self.width() - 22.0, self.height() - 16.0
        cor = cd.cor_do_caso(c3d.chave_do_caso(c), ())
        fim = max(c.inicio, c.fim or 0.0, c.pico or 0.0)
        n = fim * (1.0 if c.fim is None and fim == 0 else 1.25) or 6.0        # sem peça à mão, uma do tamanho que mostra a posição

        def x(s: float) -> float:
            return a + (b - a) * min(1.0, s / n)
        if not c3.defeito(c) and c.tipo not in c3.PONTUAIS:
            maior = max(abs(c.valor), abs(c.valor_fim) if c.tipo == c3.TRAPEZOIDAL else 0.0) or 1.0
            for s0, w0, s1, w1 in c3.trechos(c if not c.nula else c3.CargaNaBarra(c.tipo, 1.0, 1.0, c.inicio, c.fim, c.pico), n):
                h0, h1 = (min(38.0, 38.0 * abs(w) / maior) for w in (w0, w1))
                p.setPen(qd._caneta(cor, 1.3))  # noqa: SLF001
                fundo = QColor(cor)
                fundo.setAlpha(28)
                p.setBrush(fundo)
                p.drawPolygon(QPolygonF([QPointF(x(s0), y - 3), QPointF(x(s0), y - 3 - h0), QPointF(x(s1), y - 3 - h1), QPointF(x(s1), y - 3)]))
                k = max(1, round((x(s1) - x(s0)) / 22.0))
                for i in range(k + 1):
                    h = h0 + (h1 - h0) * i / k
                    if h > 5:
                        q = x(s0) + (x(s1) - x(s0)) * i / k
                        p.drawLine(QPointF(q, y - 3 - h), QPointF(q, y - 3))
                        p.drawPolyline(QPolygonF([QPointF(q - 2.5, y - 8), QPointF(q, y - 3), QPointF(q + 2.5, y - 8)]))
        elif c.tipo == c3.CONCENTRADA:
            p.setPen(qd._caneta(cor, 2.0))  # noqa: SLF001
            p.drawLine(QPointF(x(c.inicio), y - 44), QPointF(x(c.inicio), y - 3))
            p.drawPolyline(QPolygonF([QPointF(x(c.inicio) - 4, y - 11), QPointF(x(c.inicio), y - 3), QPointF(x(c.inicio) + 4, y - 11)]))
        elif c.tipo == c3.MOMENTO:
            p.setPen(qd._caneta(cor, 2.0))  # noqa: SLF001
            p.setBrush(Qt.BrushStyle.NoBrush)
            q = x(c.inicio)
            p.drawArc(QRectF(q - 15, y - 15, 30, 30), 0, 260 * 16)
            p.drawPolyline(QPolygonF([QPointF(q + 10, y - 5), QPointF(q + 15, y), QPointF(q + 20, y - 5)]))
        p.setPen(qd._caneta(CORES.texto, 3.0))  # noqa: SLF001
        p.drawLine(QPointF(a, y), QPointF(b, y))
        p.setPen(qd._caneta(CORES.texto_secundario, 1.0))  # noqa: SLF001
        for q, texto in ((a, "I"), (b, "F")):
            p.drawText(QRectF(q - 9 + (-10 if texto == "I" else 10), y - 8, 18, 16), Qt.AlignmentFlag.AlignCenter, texto)
        p.end()


class _Cartao(QFrame):
    """Uma carga. `com_lixeira`: na edição, em que há várias."""
    mudou = Signal()
    sair = Signal(object)

    def __init__(self, casos, carga, com_lixeira: bool) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.grade = QGridLayout(self)
        self.grade.setContentsMargins(6, 6, 6, 6)
        self.grade.setColumnStretch(1, 1)
        self.original = carga
        self.caso = CampoEscolha(casos, c3d.chave_do_caso(carga))
        self.caso.escolhaAlterada.connect(lambda _v: self._mudar())
        self._linhas: dict[str, tuple[QWidget, QWidget]] = {}
        self.por("caso", "Caso", self.caso)
        if com_lixeira:
            tirar = QToolButton(icon=icone("apagar"), toolTip="Tira esta carga")
            tirar.clicked.connect(lambda: self.sair.emit(self))
            self.grade.addWidget(tirar, 0, 2)

    def por(self, chave: str, texto: str, campo: QWidget, dica: str = "") -> QWidget:
        k = self.grade.rowCount()
        rotulo = QLabel(texto)
        self.grade.addWidget(rotulo, k if self._linhas else 0, 0)
        self.grade.addWidget(campo, k if self._linhas else 0, 1, 1, 2 if self._linhas else 1)
        if dica:
            rotulo.setToolTip(dica)
            campo.setToolTip(dica)
        self._linhas[chave] = rotulo, campo
        return campo

    def numero(self, chave: str, texto: str, grandeza: str, valor, dica: str = "", vazio: str = "", **k) -> CampoNumerico:
        campo = CampoNumerico(grandeza, valor, casas=c3d.casas(grandeza), obrigatorio=not vazio, **k)
        if vazio and valor is None:
            campo.editor.setPlaceholderText(vazio)
        campo.valorAlterado.connect(lambda _v: self._mudar())
        campo.validadeAlterada.connect(lambda _v: self._mudar())
        return self.por(chave, texto, campo, dica)

    def escolha(self, chave: str, texto: str, opcoes, valor, dica: str = "") -> CampoEscolha:
        campo = CampoEscolha(opcoes, valor)
        campo.escolhaAlterada.connect(lambda _v: self._mudar())
        return self.por(chave, texto, campo, dica)

    def marca(self, chave: str, texto: str, valor: bool, dica: str) -> QCheckBox:
        campo = QCheckBox(texto, checked=valor)
        campo.toggled.connect(lambda _v: self._mudar())
        self.por(chave, "", campo, dica)
        return campo

    def mostrar(self, chave: str, visivel: bool) -> None:
        for w in self._linhas[chave]:
            w.setVisible(visivel)

    def _mudar(self) -> None:
        self.mudou.emit()

    def do_caso(self) -> dict:
        natureza, _barra, caso = self.caso.valor().partition("|")
        return {"natureza": natureza, "caso": caso}


class CartaoDaBarra(_Cartao):
    def __init__(self, casos, carga, com_lixeira: bool = False) -> None:
        super().__init__(casos, carga, com_lixeira)
        distancia = "Desde o começo da peça (I): o 1º ponto da viga e da barra, a base do pilar"
        self.tipo = self.escolha("tipo", "Tipo", [(t, t) for t in c3.TIPOS], carga.tipo)
        self.desenho = DesenhoDaCarga()
        self.grade.addWidget(self.desenho, self.grade.rowCount(), 0, 1, 3)
        self.direcao = self.escolha("direcao", "Direção", [(d, d) for d in c3.DIRECOES], carga.direcao)
        self.valor = self.numero("valor", "Valor", "forca_por_comprimento", carga.valor if carga.tipo not in c3.PONTUAIS else 0.0)
        self.forca = self.numero("forca", "Valor", "forca", carga.valor if carga.tipo == c3.CONCENTRADA else 0.0)
        self.momento = self.numero("momento", "Valor", "momento", carga.valor if carga.tipo == c3.MOMENTO else 0.0)
        self.valor_fim = self.numero("valor_fim", "Valor no fim", "forca_por_comprimento", carga.valor_fim)
        self.inicio = self.numero("inicio", "Início", "comprimento", carga.inicio, distancia, minimo=0.0)
        self.ponto = self.numero("ponto", "Distância", "comprimento", carga.inicio, distancia, minimo=0.0)
        self.fim = self.numero("fim", "Fim", "comprimento", carga.fim, distancia + ". Vazio: até o fim da peça", AO_FIM, minimo=0.0)
        self.pico = self.numero("pico", "Pico", "comprimento", carga.pico, distancia + ". Vazio: no meio do trecho", AO_MEIO, minimo=0.0)
        self.projetada = self.marca("projetada", "Por metro projetado", carga.projetada,
                                    "A carga vale por metro da projeção da peça, como a neve no telhado; sem isto, por metro de peça")
        self._mudar()

    @property
    def _do_valor(self) -> CampoNumerico:
        return {c3.CONCENTRADA: self.forca, c3.MOMENTO: self.momento}.get(self.tipo.valor(), self.valor)

    def _mudar(self) -> None:
        if not hasattr(self, "projetada"):
            return
        tipo, direcao = self.tipo.valor(), self.direcao.valor()
        pontual = tipo in c3.PONTUAIS
        for chave, visivel in (("valor", not pontual), ("forca", tipo == c3.CONCENTRADA), ("momento", tipo == c3.MOMENTO),
                               ("valor_fim", tipo == c3.TRAPEZOIDAL), ("inicio", not pontual and tipo != c3.UNIFORME), ("ponto", pontual),
                               ("fim", not pontual and tipo != c3.UNIFORME), ("pico", tipo == c3.TRIANGULAR),
                               ("projetada", not pontual and direcao in c3.GLOBAIS)):
            self.mostrar(chave, visivel)
        self._linhas["valor"][0].setText("Valor no início" if tipo == c3.TRAPEZOIDAL else "Valor no pico" if tipo == c3.TRIANGULAR else "Valor")
        self._linhas["direcao"][0].setText("Em volta de" if tipo == c3.MOMENTO else "Direção")
        positivo = {c3.VERTICAL: "para baixo", c3.NA_ALTURA: "para baixo da seção", c3.NO_EIXO: "do começo para o fim da peça"}.get(direcao, "no sentido do eixo")
        for campo in (self.valor, self.forca, self.valor_fim):
            campo.setToolTip(f"Positivo {positivo}")
        self.momento.setToolTip("Positivo pela regra da mão direita em volta do eixo escolhido")
        for campo, texto in ((self.fim, AO_FIM), (self.pico, AO_MEIO)):
            if campo.valor() is None:
                campo.editor.setPlaceholderText(texto)
        self.desenho.definir(self.carga())
        self.mudou.emit()

    def carga(self) -> c3.CargaNaBarra:
        tipo, direcao = self.tipo.valor(), self.direcao.valor()
        c = c3.CargaNaBarra(tipo, self._do_valor.valor() or 0.0, direcao=direcao, giro=self.original.giro if direcao == self.original.direcao else 0.0,
                            **self.do_caso())
        if tipo in c3.PONTUAIS:
            c.inicio = self.ponto.valor() or 0.0
            return c
        c.projetada = self.projetada.isChecked() and direcao in c3.GLOBAIS
        if tipo != c3.UNIFORME:
            c.inicio, c.fim = self.inicio.valor() or 0.0, self.fim.valor()
        if tipo == c3.TRIANGULAR:
            c.pico = self.pico.valor()
        if tipo == c3.TRAPEZOIDAL:
            c.valor_fim = self.valor_fim.valor() or 0.0
        return c

    def valida(self) -> bool:
        campos = [self._do_valor]
        if self.tipo.valor() in c3.PONTUAIS:
            campos.append(self.ponto)
        elif self.tipo.valor() != c3.UNIFORME:
            campos += [self.inicio, self.fim, self.pico, self.valor_fim]
        return all(c.valido() for c in campos)


class CartaoDoPlano(_Cartao):
    """`carga`: a do edifício, na edição; ou a dos últimos valores, sem pontos, no lançamento."""

    def __init__(self, casos, carga, funcoes=()) -> None:
        super().__init__(casos, carga, False)
        self.valor = self.numero("valor", "Valor", "pressao", carga.valor, "Por m² do plano. Positivo para baixo, ou para dentro da ordem dos pontos na parede")
        self.direcao = self.escolha("direcao", "Direção", [(d, d) for d in c3.DIRECOES_DO_PLANO], carga.direcao)
        self.projetada = self.marca("projetada", "Por m² projetado", carga.projetada,
                                    "A carga vale por m² da projeção do plano, como a neve no telhado; sem isto, por m² do plano")
        lados = max(len(carga.pontos), 3 if carga.pontos else 2)
        self.reparticao = self.escolha("reparticao", "Repartição", [("Automática", c3.AUTOMATICA), *((f"Paralela ao lado {k + 1}", k) for k in range(lados))],
                                       carga.reparticao, "Para que lado as faixas da carga vencem os vãos. Automática: de uma à outra das peças que mais "
                                                         "correm no plano, como a telha entre as terças")
        nomes = [("Todas do plano", ""), ("Vigas", "Viga"), ("Pilares", "Pilar"), *((f, f) for f in funcoes)]
        if carga.recebem and all(v != carga.recebem for _n, v in nomes):
            nomes.append((carga.recebem, carga.recebem))
        self.recebem = self.escolha("recebem", "Recebem", nomes, carga.recebem, "As peças que recebem a carga. Contraventamentos, tirantes, correntes e "
                                                                              "mãos-francesas só recebem quando escolhidos aqui")
        self._mudar()

    def _mudar(self) -> None:
        if hasattr(self, "recebem"):
            self.mostrar("projetada", self.direcao.valor() != c3.NORMAL)
            self.mudou.emit()

    def campos(self) -> dict:
        direcao = self.direcao.valor()
        return {"valor": self.valor.valor() or 0.0, "direcao": direcao, "giro": self.original.giro if direcao == self.original.direcao else 0.0,
                "projetada": self.projetada.isChecked() and direcao != c3.NORMAL, "reparticao": self.reparticao.valor(),
                "recebem": self.recebem.valor(), **self.do_caso()}

    def valida(self) -> bool:
        return self.valor.valido()


class PainelCargas(QFrame):
    """O painel do lado direito: a carga que o próximo clique lança, ou as da peça escolhida. Não toca no modelo."""
    lancar = Signal()
    aplicar = Signal()
    apagar = Signal()
    fechar = Signal()
    escolherFora = Signal(bool)              # MET.35c: os cliques passam a tirar e pôr peças na carga em plano
    aoAutomatico = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumWidth(340)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 8, 10, 8)
        topo = QHBoxLayout()
        self.titulo, self.como, self.aviso = QLabel(), QLabel(wordWrap=True), QLabel(wordWrap=True)
        self.titulo.setStyleSheet("font-weight: 600; font-size: 14px")
        fechar = QPushButton("Fechar", flat=True, toolTip="Volta a selecionar (Esc)")
        fechar.clicked.connect(self.fechar)
        topo.addWidget(self.titulo, 1)
        self.mais = QToolButton(text="+ Carga", toolTip="Mais uma carga nesta peça")
        self.mais.clicked.connect(lambda: self._por(CartaoDaBarra(self.casos, c3.CargaNaBarra(), True)))
        topo.addWidget(self.mais)
        topo.addWidget(fechar)
        coluna.addLayout(topo)
        coluna.addWidget(self.como)
        corpo = QWidget()
        self.lista = QVBoxLayout(corpo)
        self.lista.setContentsMargins(0, 0, 4, 0)
        self.lista.addStretch(1)
        rolagem = QScrollArea(widgetResizable=True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setWidget(corpo)
        coluna.addWidget(rolagem, 1)
        self.do_painel = QWidget()
        fora = QVBoxLayout(self.do_painel)
        fora.setContentsMargins(0, 0, 0, 0)
        self.quem_recebe = QLabel(wordWrap=True)
        self.botao_fora = QPushButton("Escolher barras que não recebem", checkable=True,
                                      toolTip="Clique nas peças do plano, ou arraste uma janela, para tirá-las desta carga. As tracejadas não recebem; "
                                              "clique nelas para que voltem a receber.")
        self.botao_fora.toggled.connect(self.escolherFora)
        self.botao_fora.toggled.connect(lambda ligado: self.botao_fora.setText("Concluir a escolha" if ligado else "Escolher barras que não recebem"))
        self.botao_automatico = QPushButton("Voltar ao automático", flat=True, toolTip="Desfaz a escolha peça a peça: vale só o campo «Recebem»")
        self.botao_automatico.clicked.connect(self.aoAutomatico)
        for w in (self.quem_recebe, self.botao_fora, self.botao_automatico):
            fora.addWidget(w)
        self.do_painel.hide()
        coluna.addWidget(self.do_painel)
        coluna.addWidget(self.aviso)
        self.botao = QPushButton("Aplicar", default=True)
        self.botao.clicked.connect(lambda: (self.aplicar if self.editando else self.lancar).emit())
        self.botao_apagar = QPushButton("Apagar a carga")
        self.botao_apagar.clicked.connect(self.apagar)
        botoes = QHBoxLayout()
        botoes.addWidget(self.botao_apagar)
        botoes.addWidget(self.botao, 1)
        coluna.addLayout(botoes)
        self.casos, self.cartoes, self.editando, self._calado = [], [], False, False
        self.guardadas = {CARGA_NO: nm.CargaNoNo(), CARGA_BARRA: c3.CargaNaBarra(), CARGA_PLANO: c3.CargaDePlano()}

    def _limpar(self) -> None:
        for c in self.cartoes:
            self.lista.removeWidget(c)
            c.hide()
            c.deleteLater()
        self.cartoes = []

    def _por(self, cartao) -> None:
        cartao.mudou.connect(self._ao_mudar)
        cartao.sair.connect(self._tirar)
        self.cartoes.append(cartao)
        self.lista.insertWidget(len(self.cartoes) - 1, cartao)
        self._ao_mudar()

    def _tirar(self, cartao) -> None:
        self.cartoes.remove(cartao)
        self.lista.removeWidget(cartao)
        cartao.hide()
        cartao.deleteLater()
        self._ao_mudar()

    def valido(self) -> bool:
        return all(c.valida() for c in self.cartoes)

    def _ao_mudar(self) -> None:
        if not self._calado:
            self.botao.setEnabled(self.valido())

    def _comecar(self, titulo: str, como: str, casos, editando: bool) -> None:
        self._calado, self.casos, self.editando = True, casos, editando
        self._limpar()
        self.titulo.setText(titulo)
        self.como.setText(como)
        self.como.show()
        self.aviso.setText("")
        self.mais.hide()
        self.botao_apagar.hide()
        self.do_painel.hide()

    # --- lançar -------------------------------------------------------------------------------------------------------
    def para_lancar(self, ferramenta: str, casos, funcoes=()) -> None:
        self._comecar(TITULOS[ferramenta], INSTRUCAO[ferramenta], casos, False)
        carga = self.guardadas[ferramenta]
        if ferramenta == CARGA_NO:
            cartao = m3._Carga(casos, carga)  # noqa: SLF001
            cartao.sem_lixeira()
        elif ferramenta == CARGA_BARRA:
            cartao = CartaoDaBarra(casos, carga)
        else:
            cartao = CartaoDoPlano(casos, carga, funcoes)
        self._por(cartao)
        self._calado = False
        self.escolhidas(0)

    def escolhidas(self, quantas: int, o_que: str = "") -> None:
        """O botão que lança no que já estava escolhido."""
        self.botao.setVisible(bool(quantas))
        self.botao.setText(f"Lançar em {quantas} {o_que}")
        self._ao_mudar()

    def guardar(self, ferramenta: str) -> None:
        if self.editando or not self.cartoes or ferramenta not in self.guardadas:
            return
        cartao = self.cartoes[0]
        self.guardadas[ferramenta] = c3.CargaDePlano(**cartao.campos()) if ferramenta == CARGA_PLANO else cartao.carga()

    # --- editar -------------------------------------------------------------------------------------------------------
    def nada_escolhido(self) -> None:
        self._comecar(TITULOS[EDITAR_CARGA], INSTRUCAO[EDITAR_CARGA], self.casos, True)
        self._calado = False
        self.botao.hide()

    def da_peca(self, peca, casos) -> None:
        cargas = peca.cargas_3d
        outras = " e ".join(f"{c3d.rotulo(c)} ({c.natureza.lower()})" for _k, c in c3d.das_propriedades(peca))
        self._comecar(f"Cargas em {peca.nome}", f"Mais {outras}, que se muda nas propriedades da barra." if outras else
                      "" if cargas else "Nenhuma carga lançada nesta peça. O peso próprio entra sozinho.", casos, True)
        self.como.setVisible(bool(self.como.text()))
        for c in cargas:
            self._por(CartaoDaBarra(casos, c, True))
        self.mais.show()
        self.botao.setText("Aplicar")
        self.botao.show()
        self._calado = False
        self.botao.setEnabled(False)

    def do_plano(self, carga, casos, funcoes, resumo: str, quem_recebe: str = "") -> None:
        self._comecar(f"Carga em plano {carga.nome}", resumo, casos, True)
        self._por(CartaoDoPlano(casos, carga, funcoes))
        self.quem_recebe.setText(quem_recebe)
        self.botao_automatico.setVisible(bool(carga.nao_recebem or carga.recebem_tambem))
        self.do_painel.show()
        self.botao_apagar.show()
        self.botao.setText("Aplicar")
        self.botao.show()
        self._calado = False
        self.botao.setEnabled(False)


class ModoCargas:
    """A parte da janela da vista de trabalho que lança e edita as cargas. Usa dela: edificio, executor, selecao, quadro_3d, `usar` e os avisos."""

    def _barra_das_cargas(self, grupo) -> QToolBar:
        barra = QToolBar("Cargas")
        barra.setMovable(False)
        barra.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        for nome in DE_CARGA:
            acao = grupo.addAction(QAction(icone(DESENHOS[nome]), TITULOS[nome], self, checkable=True, toolTip=INSTRUCAO[nome]))
            acao.triggered.connect(lambda _=False, n=nome: self.usar(n))
            barra.addAction(acao)
            self.acoes[nome] = acao
        tabela = QAction(icone("carga_tabela"), "Tabela de cargas", self, toolTip="Todas as cargas lançadas em nós, barras e planos, com a soma por caso.")
        tabela.triggered.connect(lambda _=False: self.abrir_tabela_de_cargas())
        barra.addAction(tabela)
        self.acoes["tabela_de_cargas"] = tabela
        self.filtro_de_casos = FiltroDeCasos()
        self.filtro_de_casos.mudou.connect(self._desenhar_cargas)
        barra.addSeparator()
        barra.addWidget(self.filtro_de_casos)
        return barra

    def _montar_cargas(self) -> None:
        self.painel_cargas = PainelCargas()
        self.painel_cargas.fechar.connect(lambda: self.usar(qd.SELECIONAR))
        self.painel_cargas.lancar.connect(self._lancar_nas_escolhidas)
        self.painel_cargas.aplicar.connect(self.aplicar_carga)
        self.painel_cargas.apagar.connect(self.apagar_carga)
        self.painel_cargas.escolherFora.connect(self._escolher_fora)
        self.painel_cargas.aoAutomatico.connect(self.receber_no_automatico)
        self.painel_cargas.hide()
        self.carga_escolhida: tuple | None = None          # (c3d.BARRA ou c3d.PLANO, id, índice)
        self.tabela_de_cargas = None
        self.quadro_3d.cargaClicada.connect(self._carga_clicada)
        self.quadro_3d.pontoRecusado.connect(self.avisar)

    @property
    def ferramenta_de_carga(self) -> str:
        return self.quadro_3d.ferramenta if self.em_3d and self.quadro_3d.ferramenta in DE_CARGA else ""

    # --- a ferramenta -------------------------------------------------------------------------------------------------
    def _usar_carga(self, ferramenta: str) -> None:
        if not self.em_3d:
            self.acoes[ferramenta].setChecked(True)
            self.abrir_3d()
            return
        self.macro, self.tipo_da_macro = None, ""
        for painel in (self.painel, self.painel_pecas):
            painel.hide()
        self.quadro_3d.definir_ferramenta(ferramenta)
        self.quadro_3d.marcados = []
        self.carga_escolhida = None
        self.painel_cargas.botao_fora.setChecked(False)
        self.acoes[ferramenta].setChecked(True)
        self.rotulo_instrucao.setText(INSTRUCAO[ferramenta])
        self.painel_cargas.casos = c3d.casos(self.edificio)
        if ferramenta == EDITAR_CARGA:
            self.painel_cargas.nada_escolhido()
        else:
            self.painel_cargas.para_lancar(ferramenta, c3d.casos(self.edificio), self._funcoes())
        self.painel_cargas.show()
        if ferramenta == EDITAR_CARGA and len(self.selecao) == 1:
            self._editar_peca(next(iter(self.selecao)))
        self._contar_escolhidas()
        self._previa_da_copia()
        self._mostrar_ou_nao_propriedades()
        self._desenhar_cargas()

    def _largar_carga(self) -> None:
        self.painel_cargas.guardar(self.quadro_3d.ferramenta)
        self.painel_cargas.hide()
        self.painel_cargas.botao_fora.setChecked(False)
        if self.carga_escolhida is not None:
            self.carga_escolhida = None
            self._desenhar_cargas()
        self.quadro_3d.tracejadas = frozenset()

    def _funcoes(self) -> list[str]:
        return [f for f in bm.FUNCOES if any(b.funcao == f for b in self.edificio.barras_metalicas)]

    def _contar_escolhidas(self) -> None:
        if self.ferramenta_de_carga == CARGA_NO:
            self.painel_cargas.escolhidas(len(self.quadro_3d.nos_escolhidos), "nó" if len(self.quadro_3d.nos_escolhidos) == 1 else "nós")
        elif self.ferramenta_de_carga == CARGA_BARRA:
            n = len(self._que_recebem(self.selecao))
            self.painel_cargas.escolhidas(n, "peça" if n == 1 else "peças")

    def _que_recebem(self, ids) -> list[str]:
        pecas = c3.objetos(self.edificio)
        return sorted(i for i in ids if i in pecas)

    # --- o desenho ----------------------------------------------------------------------------------------------------
    def _desenhar_cargas(self) -> None:
        """O que o quadro 3D pinta, pelo modelo, pelo caso mostrado e pela carga escolhida."""
        if not self.em_3d:
            return
        do_usuario = [f"{c.natureza}|{c.id}" for c in self.edificio.casos_carga]
        self.filtro_de_casos.definir([(nome, chave, cd.cor_do_caso(chave, do_usuario)) for nome, chave in c3d.casos_da_vista(self.edificio)])
        ocultos, q = self.filtro_de_casos.ocultos, self.quadro_3d
        caminhos = c3.caminhos(self.edificio, [x.peca for x in q.conteudo.pecas])
        q.figuras_de_carga = c3d.figuras(self.edificio, caminhos, ocultos)
        q.casos_ocultos, q.casos_do_usuario = ocultos, do_usuario
        q.carga_escolhida = self.carga_escolhida[:2] if self.carga_escolhida else None
        q.tracejadas = self._fora_dos_planos(caminhos)
        if self.carga_escolhida and self.carga_escolhida[0] == c3d.PLANO:           # o que cada peça recebe dela
            c = self._plano(self.carga_escolhida[1])
            if c is not None and not c3.defeito_do_plano(c):
                q.figuras_de_carga += c3d.do_plano_nas_pecas(c, caminhos)
        q.update()
        if self.tabela_de_cargas is not None:
            self.tabela_de_cargas.recarregar()

    def _fora_dos_planos(self, caminhos) -> frozenset[str]:
        """MET.35c: as peças que ficam de fora da carga em plano escolhida; sem nenhuma escolhida, as que não recebem nenhum dos planos à vista."""
        if self.ferramenta_de_carga not in (CARGA_PLANO, EDITAR_CARGA) or self.carga_escolhida and self.carga_escolhida[0] != c3d.PLANO:
            return frozenset()
        planos = [self._plano(self.carga_escolhida[1])] if self.carga_escolhida else \
            [c for c in self.edificio.cargas_de_plano if c3d.chave_do_caso(c) not in self.filtro_de_casos.ocultos]
        partes = [cp.no_painel(c, caminhos) for c in planos if c is not None and not c3.defeito_do_plano(c)]
        return frozenset().union(*(fora for _r, fora in partes)) - frozenset().union(*(recebem for recebem, _f in partes))

    def _plano(self, ident: str):
        return next((c for c in self.edificio.cargas_de_plano if c.id == ident), None)

    # --- lançar -------------------------------------------------------------------------------------------------------
    def _lancar_nas_escolhidas(self) -> None:
        if self.ferramenta_de_carga == CARGA_NO:
            self.lancar_em_nos(list(self.quadro_3d.nos_escolhidos))
        elif self.ferramenta_de_carga == CARGA_BARRA:
            self.lancar_em_pecas(self.selecao)

    def _pronto_para_lancar(self) -> bool:
        if not self.painel_cargas.valido():
            self.avisar("Corrija os valores marcados no painel da carga.")
            return False
        return True

    def lancar_em_nos(self, pontos) -> bool:
        if not self._pronto_para_lancar():
            return False
        carga = self.painel_cargas.cartoes[0].carga()
        n = len(pontos)
        self.filtro_de_casos.mostrar(c3d.chave_do_caso(carga))              # a que se lança aparece, mesmo com o caso desligado
        return self._fazer(lambda: c3.nos_nos(self.edificio, pontos, carga), "Carga lançada no nó." if n == 1 else f"Carga lançada em {n} nós.")

    def lancar_em_pecas(self, ids) -> bool:
        if not self._pronto_para_lancar():
            return False
        ids, carga = self._que_recebem(ids), self.painel_cargas.cartoes[0].carga()
        if not ids:
            self.avisar("Escolha barras, vigas ou pilares: as chapas e os parafusos não recebem carga.")
            return False
        self.filtro_de_casos.mostrar(c3d.chave_do_caso(carga))
        nomes = c3.objetos(self.edificio)
        onde = nomes[ids[0]].nome if len(ids) == 1 else f"{len(ids)} peças"
        return self._fazer(lambda: c3.acrescentar(self.edificio, ids, [carga]), f"{c3d.rotulo(carga)} em {onde}.")

    def lancar_em_plano(self, pontos) -> bool:
        if not self._pronto_para_lancar():
            return False
        campos = self.painel_cargas.cartoes[0].campos()
        campos["reparticao"] = self._lado_depois_de_orientar(pontos, campos["reparticao"])
        nome = c3.proximo_nome(self.edificio)
        self.filtro_de_casos.mostrar(f"{campos['natureza']}|{campos['caso']}")
        if not self._fazer(lambda: c3.lancar_no_plano(self.edificio, pontos, **campos), f"{nome} lançada."):
            return False
        c = next(c for c in self.edificio.cargas_de_plano if c.nome == nome)
        recebem = cp.pecas_que_recebem(c, c3.caminhos(self.edificio))
        self.avisar(f"{nome}: {c3d.rotulo(c)} em {len(recebem)} peça{'s' if len(recebem) > 1 else ''}. Para tirar alguma, clique na carga com "
                    "«Editar carga»." if recebem else
                    f"{nome} está sem peça que a receba: passe o plano pelas barras, ou lance as barras dele.")
        return True

    @staticmethod
    def _lado_depois_de_orientar(pontos, lado: int) -> int:
        """O lado escolhido segue o que foi marcado, mesmo quando a ordem dos pontos se inverte (a perpendicular aponta para baixo)."""
        n = len(pontos)
        if lado == c3.AUTOMATICA or c3.orientado(pontos)[0] == tuple(float(c) for c in pontos[0]):
            return lado
        return (n - 2 - lado) % n

    # --- o que a janela 3D avisa ----------------------------------------------------------------------------------------
    def _peca_clicada_3d(self, ident: str, somando: bool) -> None:
        if self.ferramenta_de_carga == CARGA_BARRA:
            if ident:
                self.lancar_em_pecas([ident])
        elif self.escolhendo_fora:
            if ident:
                self.trocar_quem_recebe([ident])
        elif self.ferramenta_de_carga == EDITAR_CARGA:
            self._editar_peca(ident)
        elif self.ferramenta_de_carga != CARGA_NO:
            super()._peca_clicada_3d(ident, somando)

    def _nos_escolhidos(self, pontos, somando: bool) -> None:
        if self.ferramenta_de_carga == CARGA_NO:
            if pontos:
                self.lancar_em_nos(pontos)
        elif self.ferramenta_de_carga == EDITAR_CARGA:       # o painel do nó já edita as cargas dele
            self.usar(qd.SELECIONAR)
            super()._nos_escolhidos(pontos, False)
        else:
            super()._nos_escolhidos(pontos, somando)

    def _janela_escolheu(self, ids, pontos, somando: bool) -> None:
        if self.ferramenta_de_carga == CARGA_NO:
            self._nos_escolhidos(pontos, somando)
        elif self.ferramenta_de_carga == CARGA_BARRA:
            if ids:
                self.lancar_em_pecas(ids)
        elif self.escolhendo_fora:
            if ids:
                self.trocar_quem_recebe(ids)
        elif self.ferramenta_de_carga != EDITAR_CARGA:
            super()._janela_escolheu(ids, pontos, somando)

    def _pontos_marcados_3d(self, ferramenta: str, pontos) -> None:
        if ferramenta == CARGA_PLANO:
            self.lancar_em_plano(pontos)
        else:
            super()._pontos_marcados_3d(ferramenta, pontos)

    # --- editar -------------------------------------------------------------------------------------------------------
    @property
    def escolhendo_fora(self) -> bool:
        """Os cliques tiram e põem peças na carga em plano que está no painel."""
        return self.quadro_3d.so_pecas and self.carga_escolhida is not None and self.carga_escolhida[0] == c3d.PLANO

    def _escolher_fora(self, ligado: bool) -> None:
        self.quadro_3d.so_pecas = ligado
        if self.ferramenta_de_carga == EDITAR_CARGA:
            self.rotulo_instrucao.setText("Clique nas peças que não recebem a carga, ou arraste uma janela. Clique numa tracejada para ela voltar. Esc termina."
                                          if ligado else INSTRUCAO[EDITAR_CARGA])

    def trocar_quem_recebe(self, ids) -> bool:
        """Leva junto o que estiver mudado no painel, que se relê depois do comando."""
        if not self.escolhendo_fora or not self._pronto_para_lancar():
            return False
        ident, campos = self.carga_escolhida[1], self.painel_cargas.cartoes[0].campos()
        return self._fazer(lambda: c3.trocar_quem_recebe(self.edificio, ident, ids, **campos), "Peças da carga atualizadas.")

    def receber_no_automatico(self) -> bool:
        if self.carga_escolhida is None or not self._pronto_para_lancar():
            return False
        ident, campos = self.carga_escolhida[1], self.painel_cargas.cartoes[0].campos()
        return self._fazer(lambda: c3.alterar_plano(self.edificio, ident, **campos, nao_recebem=[], recebem_tambem=[]), "A carga voltou ao automático.")

    def _largar_escolha_de_fora(self) -> bool:
        """O primeiro Esc termina a escolha e fica na carga."""
        estava = self.escolhendo_fora
        self.painel_cargas.botao_fora.setChecked(False)
        return estava

    def _quem_recebe(self, c) -> str:
        caminhos = c3.caminhos(self.edificio)
        recebem, fora = cp.pecas_que_recebem(c, caminhos), cp.no_painel(c, caminhos)[1]
        texto = f"{len(recebem)} peça{'s recebem' if len(recebem) != 1 else ' recebe'} a carga."
        if fora:
            nomes = sorted((x.nome for i, x in c3.objetos(self.edificio).items() if i in fora), key=c3d.ordem_do_nome)
            texto += f" Não recebe{'m' if len(nomes) > 1 else ''}, em tracejado: {', '.join(nomes[:6])}" + (f" e mais {len(nomes) - 6}." if len(nomes) > 6 else ".")
        return texto

    def _carga_clicada(self, de: str, ident: str, indice: int) -> None:
        if self.escolhendo_fora and self.carga_escolhida[1] != ident:
            self.painel_cargas.botao_fora.setChecked(False)
        if de == c3d.PLANO:
            self._editar_plano(ident)
        else:
            self._editar_peca(ident, indice)

    def editar_carga(self, de: str, ident: str, indice: int = 0) -> None:
        """Da tabela: a carga no painel, com a ferramenta de editar."""
        if de == c3d.NO:
            n = next((n for n in self.edificio.nos_metalicos if n.id == ident), None)
            if n is not None:
                if not self.em_3d:
                    self.abrir_3d()
                self.usar(qd.SELECIONAR)
                super()._nos_escolhidos([n.ponto], False)
            return
        if self.ferramenta_de_carga != EDITAR_CARGA:
            self.usar(EDITAR_CARGA)
        for x in c3d.linhas(self.edificio, []):
            if (x.de, x.id, x.indice) == (de, ident, indice):
                self.filtro_de_casos.mostrar(x.chave)
        self._carga_clicada(de, ident, indice)

    def _editar_peca(self, ident: str, indice: int = 0) -> None:
        peca = c3.objetos(self.edificio).get(ident)
        self.carga_escolhida = (c3d.BARRA, ident, indice) if peca is not None else None
        if peca is None:
            self.painel_cargas.nada_escolhido()
        else:
            self.painel_cargas.da_peca(peca, c3d.casos(self.edificio))
        if self.selecao != ({ident} if peca is not None else set()):          # o painel de propriedades acompanha
            self.definir_selecao([ident] if peca is not None else ())
            self.elementoClicado.emit(ident if peca is not None else "", False)
        self._desenhar_cargas()

    def _editar_plano(self, ident: str) -> None:
        c = self._plano(ident)
        self.carga_escolhida = (c3d.PLANO, ident, 0) if c is not None else None
        if c is None:
            self.painel_cargas.nada_escolhido()
        else:
            linha = next(x for x in c3d.linhas(self.edificio, []) if x.id == ident)
            self.painel_cargas.do_plano(c, c3d.casos(self.edificio), self._funcoes(), f"{linha.trecho}. As faixas do desenho são o que cada peça recebe.",
                                        self._quem_recebe(c) if not c3.defeito_do_plano(c) else "")
        self.definir_selecao(())
        self._desenhar_cargas()

    def aplicar_carga(self) -> bool:
        if self.carga_escolhida is None or not self._pronto_para_lancar():
            return False
        de, ident, _k = self.carga_escolhida
        cartoes = self.painel_cargas.cartoes
        if de == c3d.PLANO:
            return self._fazer(lambda: c3.alterar_plano(self.edificio, ident, **cartoes[0].campos()), "Carga atualizada.")
        return self._fazer(lambda: c3.definir(self.edificio, [ident], [c.carga() for c in cartoes]), "Cargas da peça atualizadas.")

    def apagar_carga(self) -> bool:
        """A escolhida: a de plano inteira, ou a da peça em que se clicou."""
        if self.carga_escolhida is None:
            self.avisar("Clique antes na carga que vai apagar.")
            return False
        de, ident, k = self.carga_escolhida
        if de == c3d.BARRA and k >= len(c3.objetos(self.edificio)[ident].cargas_3d):
            self.avisar("Clique antes na carga que vai apagar.")
            return False
        return self._fazer(lambda: c3d.tirar(self.edificio, [(de, ident, k)]), "Carga apagada.")

    def _reler_carga(self) -> None:
        """O modelo mudou, aqui ou noutra tela: o painel de edição volta a mostrar o que está nele."""
        self._desenhar_cargas()
        if self.ferramenta_de_carga == EDITAR_CARGA and self.carga_escolhida is not None:
            de, ident, k = self.carga_escolhida
            self._carga_clicada(de, ident, k)

    def abrir_tabela_de_cargas(self):
        from estructo_ui.vista_trabalho.tabela_de_cargas import TabelaDeCargas
        if self.tabela_de_cargas is None:
            self.tabela_de_cargas = TabelaDeCargas(self)
            self.tabela_de_cargas.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            self.tabela_de_cargas.destroyed.connect(lambda *_: setattr(self, "tabela_de_cargas", None))
        self.tabela_de_cargas.show()
        self.tabela_de_cargas.raise_()
        return self.tabela_de_cargas


