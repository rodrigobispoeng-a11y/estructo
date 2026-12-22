"""Central de critérios em cartões (AB.2, pedido do Eng. Rodrigo em 06/12/2026, thread «APARÊNCIA E BOTÕES»).

«Nas abas de critérios, gosto de menus organizados, com chaves seletoras de fácil manipulação e uma tela mais
clean.» Cada assunto do catálogo (`DefinicaoCriterio.grupo`) vira um cartão e cada critério uma linha com o controle
do seu tipo:

- sim/não: chave liga/desliga (`Chave`);
- escolha de 2 a 4 opções: seletor segmentado (`Seletor`); mais opções: lista suspensa;
- lista com opções conhecidas (bitolas): uma pastilha por opção, várias ligadas ao mesmo tempo (`Pastilhas`);
- número: campo com a unidade da tela (`CampoNumerico`);
- texto e lista livre: campo de texto, conferido ao sair.

O controle edita o valor do PROJETO (sobrescrita de escopo «escritório» na tabela do critério); voltar ao padrão
apaga a sobrescrita. Valores por edifício e pavimento continuam na vista em tabela, como antes: a linha mostra
quantos há e o clique abre a tabela no critério. Nada do catálogo nem da gravação muda aqui.
"""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from estructo import criterios as cr
from estructo_ui.entrada import CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.textos_tela import rotulo_na_unidade

MAX_SEGMENTOS = 4            # escolha com até 4 opções vira seletor; acima, lista suspensa
LARGURA_CONTROLE = 300       # px: coluna dos controles, igual em todos os cartões (alinhamento)


class Chave(QAbstractButton):
    """Chave liga/desliga (sim/não)."""

    def __init__(self, ligada: bool = False, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setCheckable(True)
        self.setChecked(ligada)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(40, 22)

    def sizeHint(self) -> QSize:
        return QSize(40, 22)

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        fundo = CORES.petroleo if self.isChecked() else CORES.borda_forte
        if not self.isEnabled():
            fundo = CORES.texto_desabilitado
        p.setBrush(QColor(fundo))
        p.drawRoundedRect(QRectF(0, 0, 40, 22), 11, 11)
        p.setBrush(QColor("#FFFFFF"))
        x = 20 if self.isChecked() else 2
        p.drawEllipse(QRectF(x, 2, 18, 18))
        p.end()


class Seletor(QWidget):
    """Seletor segmentado: uma opção ligada entre 2 e 4."""
    escolhido = Signal(str)

    def __init__(self, opcoes: tuple[str, ...], atual: str, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("seletorSegmentado")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(0)
        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(True)
        self.botoes: dict[str, QToolButton] = {}
        for k, opcao in enumerate(opcoes):
            b = QToolButton()
            b.setText(str(opcao))
            b.setCheckable(True)
            b.setChecked(opcao == atual)
            b.setProperty("segmento", "inicio" if k == 0 else "fim" if k == len(opcoes) - 1 else "meio")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.grupo.addButton(b)
            linha.addWidget(b)
            self.botoes[opcao] = b
            b.clicked.connect(lambda _=False, o=opcao: self.escolhido.emit(o))
        linha.addStretch(1)

    def valor(self) -> str:
        return next((o for o, b in self.botoes.items() if b.isChecked()), "")


class Pastilhas(QWidget):
    """Lista com opções conhecidas (bitolas): cada opção é uma pastilha que liga e desliga."""
    mudou = Signal(tuple)

    def __init__(self, opcoes: tuple, atuais: tuple, formatar: Callable[[object], str],
                 pai: QWidget | None = None) -> None:
        super().__init__(pai)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(4)
        self.botoes: list[tuple[object, QToolButton]] = []
        for opcao in opcoes:
            b = QToolButton()
            b.setObjectName("pastilha")
            b.setText(formatar(opcao))
            b.setCheckable(True)
            b.setChecked(opcao in atuais)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.toggled.connect(self._ao_mudar)
            linha.addWidget(b)
            self.botoes.append((opcao, b))
        linha.addStretch(1)

    def valor(self) -> tuple:
        return tuple(o for o, b in self.botoes if b.isChecked())

    def _ao_mudar(self, _ligado: bool) -> None:
        if not self.valor():                       # lista vazia não vale: a última pastilha não desliga
            remetente = self.sender()
            remetente.blockSignals(True)
            remetente.setChecked(True)
            remetente.blockSignals(False)
            return
        self.mudou.emit(self.valor())


class RotuloQuebrado(QLabel):
    """QLabel com quebra de linha que guarda a altura de cada largura (JA.11, 20/12/2026). O QLabel refaz o
    `QTextLayout` do texto a cada `heightForWidth`, e o layout do painel pergunta a altura de todas as linhas a cada
    cartão que entra: com os ~680 critérios montados, inserir um cartão levava ~75 ms só nisso (2 ms sem a quebra).
    A altura é a mesma do QLabel; a memória se apaga quando o texto, a fonte ou o estilo mudam."""

    def __init__(self, texto: str = "", pai: QWidget | None = None) -> None:
        super().__init__(texto, pai)
        self.setWordWrap(True)
        self._alturas: dict[int, int] = {}

    def heightForWidth(self, largura: int) -> int:      # noqa: N802 (Qt)
        altura = self._alturas.get(largura)
        if altura is None:
            altura = self._alturas[largura] = super().heightForWidth(largura)
        return altura

    def setText(self, texto: str) -> None:              # noqa: N802 (Qt)
        self._alturas.clear()
        super().setText(texto)

    def changeEvent(self, evento) -> None:              # noqa: N802 (Qt)
        if evento.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange, QEvent.Type.ContentsRectChange):
            self._alturas.clear()
        super().changeEvent(evento)


def _cabe_no_seletor(widget: QWidget, opcoes) -> bool:
    """O seletor segmentado só serve quando os textos cabem inteiros na coluna dos controles."""
    fm = widget.fontMetrics()
    return sum(fm.horizontalAdvance(str(o)) + 28 for o in opcoes) <= LARGURA_CONTROLE


def _casas(d: cr.DefinicaoCriterio) -> int:
    """Casas do campo: contagens e razões inteiras (vão/n = 250, barras por face 4) sem decimais; os demais com três."""
    inteiros = all(isinstance(v, (int, float)) and float(v).is_integer() for v in (d.padrao, d.minimo, d.maximo))
    return 0 if inteiros and d.grandeza in ("adimensional", "") and (abs(d.padrao) >= 1 or d.maximo >= 10) else 3


class LinhaCriterio(QWidget):
    """Uma linha do cartão: nome e situação à esquerda, controle no meio, marca de alterado à direita."""

    def __init__(self, d: cr.DefinicaoCriterio, valor, padrao, outros: int,
                 ao_mudar: Callable[[str, object], None], ao_abrir_tabela: Callable[[str], None],
                 dica: str) -> None:
        super().__init__()
        self.d = d
        self.setObjectName(f"linhaCriterio_{d.chave}")
        self.setProperty("class", "linhaCriterio")
        self._ao_mudar = ao_mudar
        linha = QHBoxLayout(self)
        linha.setContentsMargins(14, 7, 10, 7)
        linha.setSpacing(12)
        textos = QVBoxLayout()
        textos.setSpacing(1)
        self.nome = RotuloQuebrado(rotulo_na_unidade(d.rotulo, d.grandeza).replace(" (1 sim, 0 não)", ""))
        self.nome.setToolTip(dica)
        textos.addWidget(self.nome)
        self.situacao = QLabel()
        self.situacao.setObjectName("situacaoCriterio")
        textos.addWidget(self.situacao)
        linha.addLayout(textos, 1)
        self.controle = self._controle(d, valor)
        caixa = QWidget()
        caixa.setFixedWidth(LARGURA_CONTROLE)
        dentro = QHBoxLayout(caixa)
        dentro.setContentsMargins(0, 0, 0, 0)
        dentro.addWidget(self.controle, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        dentro.addStretch(1)
        linha.addWidget(caixa, 0)
        self.outros = QToolButton()
        self.outros.setObjectName("outrosEscopos")
        self.outros.setText(f"+{outros}")
        self.outros.setToolTip(f"{outros} valor(es) por edifício ou pavimento: abrir na tabela")
        self.outros.clicked.connect(lambda: ao_abrir_tabela(d.chave))
        linha.addWidget(self.outros, 0)
        # JA.30 (20/12/2026, notebook): mostrar o botão ainda sem pai o abria como janela própria do sistema (no
        # Windows ~9 ms cada, mais o reparentar no addWidget); com pai, só marca visível. Critérios com valores por
        # edifício (os «Alterados» da obra importada) pagavam isso em toda linha
        self.outros.setVisible(outros > 0)
        self.marca = QToolButton()
        self.marca.setObjectName("marcaAlterado")
        self.marca.setFixedSize(22, 22)
        self.marca.clicked.connect(lambda: self._ao_mudar(d.chave, None))
        linha.addWidget(self.marca, 0)
        self.padrao = padrao
        self.atualizar_situacao(valor)

    # --- controles -----------------------------------------------------------------
    def _controle(self, d: cr.DefinicaoCriterio, valor) -> QWidget:
        if d.tipo == "sim/não":
            c = Chave(bool(valor))
            c.toggled.connect(lambda v: self._mudar(bool(v)))
            return c
        if d.tipo == "número" and "1 sim, 0 não" in d.rotulo:      # número que é chave no catálogo (pórtico)
            c = Chave(bool(valor))
            c.toggled.connect(lambda v: self._mudar(1.0 if v else 0.0))
            return c
        if d.tipo == "escolha" and 2 <= len(d.opcoes) <= MAX_SEGMENTOS and _cabe_no_seletor(self, d.opcoes):
            c = Seletor(tuple(d.opcoes), str(valor))
            c.escolhido.connect(self._mudar)
            return c
        if d.tipo == "escolha":
            c = QComboBox()
            c.addItems([str(o) for o in d.opcoes])
            c.setCurrentText(str(valor))
            c.setFixedWidth(LARGURA_CONTROLE - 8)
            c.activated.connect(lambda _i: self._mudar(c.currentText()))
            return c
        if d.tipo == "lista" and d.opcoes and len(d.opcoes) <= 10:
            c = Pastilhas(tuple(d.opcoes), tuple(valor) if isinstance(valor, (list, tuple)) else (),
                          lambda o: cr.formatar_valor(d, (o,)))
            c.mudou.connect(self._mudar)
            return c
        if d.tipo == "número":
            c = CampoNumerico(d.grandeza, float(valor), minimo=d.minimo, maximo=d.maximo, casas=_casas(d))
            c.setFixedWidth(170)
            c.valorAlterado.connect(lambda v: self._mudar(float(v)))
            return c
        c = QLineEdit(cr.formatar_valor(d, valor))
        c.setFixedWidth(LARGURA_CONTROLE - 8)
        c.setPlaceholderText({"lista": "separe com ;", "cor": "#RRGGBB"}.get(d.tipo, ""))

        def ler() -> None:
            try:
                novo = cr.ler_valor(d, c.text())
            except ValueError:
                c.setProperty("erro", True)
                c.style().polish(c)
                return
            c.setProperty("erro", False)
            c.style().polish(c)
            self._mudar(novo)
        c.editingFinished.connect(ler)
        return c

    def _mudar(self, valor) -> None:
        self._ao_mudar(self.d.chave, valor)
        self.atualizar_situacao(valor)

    def _texto(self, valor) -> str:
        """Valor no formato do controle: número na unidade do campo, chave como sim/não."""
        if isinstance(self.controle, Chave):
            return "sim" if valor else "não"
        if isinstance(self.controle, CampoNumerico):
            return f"{self.controle._exibido(valor)} {self.controle.unidade}".strip()
        return cr.formatar_valor(self.d, valor)

    def atualizar_situacao(self, valor) -> None:
        alterado = valor != self.padrao
        texto_padrao = self._texto(self.padrao)
        self.situacao.setText(f"Alterado · padrão {texto_padrao}" if alterado else f"Padrão {texto_padrao}")
        self.marca.setText("●" if alterado else "○")
        self.marca.setEnabled(alterado)
        self.marca.setProperty("alterado", alterado)
        self.marca.setToolTip("Voltar ao padrão" if alterado else "Igual ao padrão")
        if self.marca.property("alterado_antes") != alterado:      # só repolir quando muda (abrir 402 linhas)
            self.marca.setProperty("alterado_antes", alterado)
            self.marca.style().polish(self.marca)


LINHAS_IMEDIATAS = 20         # linhas montadas na hora; o resto entra aos poucos, sem travar a abertura
# JA.26 (20/12/2026): 20 linhas (~45 px cada) enchem a área de uma tela de 1080 px; antes 40, em cartões inteiros (48)
LINHAS_POR_VOLTA = 10         # JA.11/JA.13: linhas por volta da tela (o cartão grande entra em partes)


class PainelCartoes(QScrollArea):
    """Os critérios visíveis, em cartões por assunto. Os primeiros cartões nascem na hora e os demais aos poucos
    (vigia de fluidez: montar os 402 de uma vez levava 1,4 s); ler `linhas` termina a montagem.

    JA.11 (20/12/2026, OBRA-7): os que faltavam entravam um por volta da tela até o fim, e cada cartão novo refazia o
    layout do conteúdo inteiro: 30 cartões em ~4,3 s, com 32 blocos de 50–260 ms em que a tela não respondia. Agora
    só entra cartão enquanto o fim do que já existe está a menos de uma altura da área visível abaixo dela; rolar
    (ou aumentar a janela) monta os seguintes. Os que ninguém rola para ver não custam nada."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("painelCartoesCriterios")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self._linhas: dict[str, LinhaCriterio] = {}
        # (assunto, critérios do cartão, 1ª linha ainda por montar): JA.13 monta o cartão grande em partes
        self._pendentes: list[tuple[str, list[cr.DefinicaoCriterio], int]] = []
        self._cartao_aberto: QVBoxLayout | None = None
        self._geracao = 0
        self._coluna: QVBoxLayout | None = None
        # RR.11 (15/12/2026, OBRA-3): os cartões que faltam só começam depois da 1ª pintura. Antes, eles entravam
        # enquanto a janela esperava o sistema mostrá-la, e cada cartão a mais entrava também no 1º desenho
        # (critérios: 1,2–1,4 s até aparecer)
        self._pintado = False
        self._agendado = False
        self.viewport().installEventFilter(self)
        self.verticalScrollBar().valueChanged.connect(self._agendar)

    def eventFilter(self, obj, evento) -> bool:          # noqa: N802 (Qt)
        if not self._pintado and obj is self.viewport():
            if evento.type() == QEvent.Type.Paint:
                self._comecar()
            elif evento.type() == QEvent.Type.Show:      # plataforma que não pinta (offscreen): não fica parado
                QTimer.singleShot(300, self, self._comecar)
        return super().eventFilter(obj, evento)

    def _comecar(self) -> None:
        if self._pintado:
            return
        self._pintado = True
        self.viewport().removeEventFilter(self)          # JA.11: o filtro só serve até a 1ª pintura
        self._agendar()

    def resizeEvent(self, evento) -> None:              # noqa: N802 (Qt)
        super().resizeEvent(evento)
        self._agendar()

    def _agendar(self, *_a) -> None:
        """Pede o próximo cartão numa volta da tela, se faltar algum e a janela já tiver sido pintada."""
        if self._pendentes and self._pintado and not self._agendado:
            self._agendado = True
            QTimer.singleShot(0, self, lambda g=self._geracao: self._continuar(g))

    def _falta_abaixo(self) -> bool:
        """O fim dos cartões montados está a menos de uma altura da área visível abaixo da parte à mostra."""
        conteudo = self.widget()
        if conteudo is None:
            return True
        altura = self.viewport().height()
        fim_visivel = self.verticalScrollBar().value() + altura
        return conteudo.height() - fim_visivel < altura

    @property
    def linhas(self) -> dict[str, LinhaCriterio]:
        self.completar()
        return self._linhas

    def linha_montada(self, chave: str) -> LinhaCriterio | None:
        """A linha do critério, se o cartão dele já foi montado (sem montar os que faltam)."""
        return self._linhas.get(chave)

    def completar(self) -> None:
        while self._pendentes:
            self._montar_parte(len(self._pendentes[0][1]))

    def montar(self, definicoes: list[cr.DefinicaoCriterio], valor: Callable[[str], object],
               padrao: Callable[[str], object], outros: Callable[[str], int],
               ao_mudar: Callable[[str, object], None], ao_abrir_tabela: Callable[[str], None],
               dica: Callable[[cr.DefinicaoCriterio], str], vazio: str = "Nenhum critério neste filtro") -> None:
        self._geracao += 1
        self._funcoes = (valor, padrao, outros, ao_mudar, ao_abrir_tabela, dica)
        conteudo = QWidget()
        conteudo.setObjectName("conteudoCartoes")
        coluna = QVBoxLayout(conteudo)
        coluna.setContentsMargins(16, 12, 16, 16)
        coluna.setSpacing(14)
        self._linhas = {}
        por_assunto: dict[str, list[cr.DefinicaoCriterio]] = {}
        for d in definicoes:
            por_assunto.setdefault(d.grupo, []).append(d)
        self._pendentes = [(assunto, lista, 0) for assunto, lista in por_assunto.items()]
        self._cartao_aberto = None
        if not definicoes:
            aviso = QLabel(vazio or "Nenhum critério neste filtro")
            aviso.setObjectName("vazioCriterios")
            aviso.setAlignment(Qt.AlignmentFlag.AlignCenter)
            coluna.addWidget(aviso)
        coluna.addStretch(1)
        self._coluna = coluna
        antigo = self.takeWidget()
        if antigo is not None:
            antigo.deleteLater()
        feitas = 0
        while self._pendentes and feitas < LINHAS_IMEDIATAS:
            feitas += self._montar_parte(LINHAS_IMEDIATAS - feitas)
        self.setWidget(conteudo)
        self._agendado = False
        self._agendar()

    def _continuar(self, geracao: int) -> None:
        if geracao != self._geracao:
            return
        self._agendado = False
        if not self._pendentes or not self._falta_abaixo():
            return
        feitas = 0                    # vários cartões por volta: o layout do conteúdo é refeito uma vez só
        while self._pendentes and feitas < LINHAS_POR_VOLTA:
            feitas += self._montar_parte(LINHAS_POR_VOLTA - feitas)
        self._agendar()

    def _montar_parte(self, maximo: int) -> int:
        """Monta até `maximo` linhas do 1º cartão pendente (o cartão nasce na 1ª parte, com o título e a contagem
        inteira); o que sobrar dele fica à frente na fila. Devolve quantas linhas montou."""
        assunto, lista, inicio = self._pendentes.pop(0)
        valor, padrao, outros, ao_mudar, ao_abrir_tabela, dica = self._funcoes
        if inicio == 0:
            cartao = QFrame()
            cartao.setObjectName("cartaoCriterios")
            dentro = QVBoxLayout(cartao)
            dentro.setContentsMargins(0, 0, 0, 4)
            dentro.setSpacing(0)
            titulo = QLabel(f"{assunto}  <span style='font-weight:400'>· {len(lista)}</span>")
            titulo.setObjectName("tituloCartaoCriterios")
            dentro.addWidget(titulo)
            self._coluna.insertWidget(self._coluna.count() - 1, cartao)
            self._cartao_aberto = dentro
        dentro = self._cartao_aberto
        fim = min(len(lista), inicio + max(1, maximo))
        for k in range(inicio, fim):
            d = lista[k]
            if k:
                traco = QFrame()
                traco.setObjectName("divisaoCriterios")
                traco.setFixedHeight(1)
                dentro.addWidget(traco)
            linha = LinhaCriterio(d, valor(d.chave), padrao(d.chave), outros(d.chave), ao_mudar, ao_abrir_tabela,
                                  dica(d))
            dentro.addWidget(linha)
            self._linhas[d.chave] = linha
        if fim < len(lista):
            self._pendentes.insert(0, (assunto, lista, fim))
        return fim - inicio
