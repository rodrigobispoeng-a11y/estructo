"""P.12d0: componentes comuns das ferramentas isoladas de dimensionamento (bloco, pilar, sapata).

Proposta de interface de 14/11/2026 (design/propostas-ferramentas-isoladas/): uma lateral de entrada redimensionável
com seções recolhíveis, uma barra compacta de contexto acima das vistas, camadas num menu recolhível (sem uma segunda
lateral fixa) e uma faixa com o estado real do resultado. Só apresentação: nada aqui calcula nem muda o modelo.

- `SecaoRecolhivel`: título clicável com seta e conteúdo que abre e fecha; o valor dos campos ocultos não muda.
- `FaixaEstado`: "Sem resultado", "Atualizado", "Desatualizado", "Calculando" e "Falha", sempre com ícone e texto
  (estado nunca só por cor, Conceito A).
- `FaixaAviso`: aviso permanente em âmbar (ex.: resultado ainda não comparado com o TQS).
- `BarraContexto`: pares rótulo + controle numa linha, com separadores.
- `BotaoCamadas`: botão com um menu de caixas de marcar que fica aberto enquanto se marca.
- `CabecalhoFerramenta`: título, subtítulo (caráter isolado, convenções) e as ações à direita.
"""
from __future__ import annotations

from PySide6.QtCore import QLocale, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QToolButton,
    QVBoxLayout, QWidget, QWidgetAction)

from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

SEM_RESULTADO = "sem_resultado"
ATUALIZADO = "atualizado"
DESATUALIZADO = "desatualizado"
CALCULANDO = "calculando"
FALHA = "falha"

# estado → (símbolo, título, propriedade "aviso" do QFrame na folha de estilo)
ESTADOS = {
    SEM_RESULTADO: ("○", "Sem resultado", "info"),
    ATUALIZADO: ("✓", "Atualizado", "ok"),
    DESATUALIZADO: ("⚠", "Desatualizado", "ambar"),
    CALCULANDO: ("…", "Calculando", "info"),
    FALHA: ("✕", "Falha", "erro"),
}


class SecaoRecolhivel(QWidget):
    """Seção com título clicável (seta ▾/▸) e conteúdo recolhível. `layout_conteudo` recebe os campos."""

    alternada = Signal(bool)

    def __init__(self, titulo: str, aberta: bool = True, parent: QWidget | None = None, simbolo: str = "") -> None:
        super().__init__(parent)
        self.setObjectName("secaoRecolhivel")
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.botao = QToolButton()
        self.botao.setObjectName("tituloSecao")
        self.botao.setAccessibleName(titulo)
        self.botao.setCheckable(True)
        self.botao.setChecked(aberta)
        self.botao.setMinimumHeight(40)
        self.botao.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.botao.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao.toggled.connect(self._alternar)
        # chevron à direita, como na proposta (⌃ aberta, ⌄ fechada)
        lay = QHBoxLayout(self.botao)
        lay.setContentsMargins(14, 0, 12, 0)
        lay.setSpacing(10)
        if simbolo:
            sim = QLabel(simbolo)
            sim.setObjectName("simboloSecao")
            sim.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            lay.addWidget(sim)
        self.rotulo = QLabel(titulo)               # QToolButton não alinha o texto à esquerda: o título é um rótulo
        self.rotulo.setObjectName("rotuloSecao")
        self.rotulo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.rotulo)
        lay.addStretch(1)
        self.chevron = QLabel()
        self.chevron.setObjectName("chevronSecao")
        self.chevron.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.chevron)
        self.conteudo = QFrame()
        self.conteudo.setObjectName("conteudoSecao")
        self.layout_conteudo = QVBoxLayout(self.conteudo)
        self.layout_conteudo.setContentsMargins(14, 4, 12, 12)
        col.addWidget(self.botao)
        col.addWidget(self.conteudo)
        self._alternar(aberta)

    @property
    def titulo(self) -> str:
        return self.rotulo.text()

    def definir_titulo(self, titulo: str) -> None:
        self.rotulo.setText(titulo)
        self.botao.setAccessibleName(titulo)

    def aberta(self) -> bool:
        return self.botao.isChecked()

    def definir_aberta(self, aberta: bool) -> None:
        self.botao.setChecked(aberta)

    def _alternar(self, aberta: bool) -> None:
        self.chevron.setText("︿" if aberta else "﹀")
        self.conteudo.setVisible(aberta)
        self.alternada.emit(aberta)


class FaixaEstado(QFrame):
    """Faixa com o estado real do resultado (ícone + título + explicação)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("faixaEstado")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(8, 4, 8, 4)
        self.simbolo = QLabel()
        self.simbolo.setObjectName("simboloEstado")
        self.titulo = QLabel()
        self.titulo.setObjectName("tituloEstado")
        self.texto = QLabel()
        self.texto.setWordWrap(True)
        self.texto.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        linha.addWidget(self.simbolo)
        linha.addWidget(self.titulo)
        linha.addWidget(self.texto, 1)
        self.estado = ""
        self.definir(SEM_RESULTADO)

    def definir(self, estado: str, texto: str = "", nao_atende: bool = False) -> None:
        """`nao_atende`: resultado atual com verificação que não atende; o estado continua o dado (ex.: Atualizado),
        mas o símbolo vira ✕ em vermelho, para o «Atualizado» verde não ler como aprovado (estado nunca só por cor)."""
        simbolo, titulo, aviso = ESTADOS[estado]
        if nao_atende:
            simbolo, aviso = "✕", "erro"
        self.nao_atende = nao_atende
        self.estado = estado
        self.simbolo.setText(simbolo)
        self.titulo.setText(f"<b>{titulo}</b>")
        self.texto.setText(texto)
        self.setProperty("aviso", aviso)
        token = {"ok": "verde_ok", "ambar": "ambar", "erro": "vermelho"}.get(aviso, "petroleo")
        pintar(self.simbolo, lambda: f"color:{getattr(CORES, token)}; font-weight:700;")   # IU.9: segue o tema
        self.style().unpolish(self)
        self.style().polish(self)


class FaixaAviso(QFrame):
    """Aviso permanente em âmbar (ícone + texto)."""

    def __init__(self, texto: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("faixaAviso")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setProperty("aviso", "ambar")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(8, 4, 8, 4)
        simbolo = QLabel("⚠")
        pintar(simbolo, lambda: f"color:{CORES.ambar}; font-weight:700;")
        self.texto = QLabel(texto)
        self.texto.setWordWrap(True)
        linha.addWidget(simbolo)
        linha.addWidget(self.texto, 1)


class BarraContexto(QFrame):
    """Linha compacta acima das vistas: pares rótulo + controle, separados por um traço vertical."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("barraContexto")
        self.linha = QHBoxLayout(self)
        self.linha.setContentsMargins(8, 4, 8, 4)
        self.linha.setSpacing(6)
        self._itens = 0

    def adicionar(self, rotulo: str, controle: QWidget, esticar: int = 0) -> None:
        if self._itens:
            sep = QFrame()
            sep.setFrameShape(QFrame.Shape.VLine)
            sep.setObjectName("separadorContexto")
            self.linha.addWidget(sep)
        if rotulo:
            r = QLabel(rotulo)
            r.setBuddy(controle)
            self.linha.addWidget(r)
        self.linha.addWidget(controle, esticar)
        self._itens += 1

    def fim(self) -> None:
        self.linha.addStretch(1)


class BotaoCamadas(QToolButton):
    """Botão "Camadas ▾" com um menu de caixas de marcar (fica aberto enquanto se marca; recolhível por natureza)."""

    def __init__(self, texto: str = "Camadas", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("botaoCamadas")
        self.setText(texto)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu_camadas = QMenu(self)
        self.setMenu(self.menu_camadas)
        self.caixas: dict[str, QCheckBox] = {}

    def adicionar(self, chave: str, rotulo: str, marcada: bool = True) -> QCheckBox:
        caixa = QCheckBox(rotulo)
        caixa.setChecked(marcada)
        acao = QWidgetAction(self.menu_camadas)
        envoltorio = QWidget()
        lay = QHBoxLayout(envoltorio)
        lay.setContentsMargins(10, 3, 10, 3)
        lay.addWidget(caixa)
        acao.setDefaultWidget(envoltorio)
        self.menu_camadas.addAction(acao)
        self.caixas[chave] = caixa
        return caixa

    def adicionar_widget(self, w: QWidget) -> None:
        acao = QWidgetAction(self.menu_camadas)
        envoltorio = QWidget()
        lay = QHBoxLayout(envoltorio)
        lay.setContentsMargins(10, 3, 10, 3)
        lay.addWidget(w)
        acao.setDefaultWidget(envoltorio)
        self.menu_camadas.addAction(acao)

    def separador(self) -> None:
        self.menu_camadas.addSeparator()


class CabecalhoFerramenta(QFrame):
    """Faixa azul-marinho do topo, como na proposta: marca ESTRUCTO, "Estructo / <ferramenta>", subtítulo e as ações à
    direita (a principal por último). Fica dentro da janela; a barra de título continua a nativa."""

    def __init__(self, titulo: str, subtitulo: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("topoFerramenta")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(16, 10, 16, 10)
        linha.setSpacing(14)
        marca = QLabel("◈ ESTRUCTO")
        marca.setObjectName("marcaFerramenta")
        sep = QFrame()
        sep.setObjectName("separadorTopo")
        sep.setFixedWidth(1)
        linha.addWidget(marca)
        linha.addWidget(sep)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.titulo = QLabel(f"Estructo / {titulo}")
        self.titulo.setObjectName("tituloFerramenta")
        self.subtitulo = QLabel(subtitulo)
        self.subtitulo.setObjectName("subtituloFerramenta")
        self.subtitulo.setWordWrap(True)
        col.addWidget(self.titulo)
        col.addWidget(self.subtitulo)
        linha.addLayout(col, 1)
        self.subtitulo.setVisible(bool(subtitulo))   # JA.30: só com pai (sem pai, mostrar abre janela do sistema)
        self.acoes = QHBoxLayout()
        self.acoes.setSpacing(8)
        linha.addLayout(self.acoes)

    def definir_titulo(self, titulo: str) -> None:
        self.titulo.setText(f"Estructo / {titulo}")

    def adicionar_acao(self, botao: QWidget) -> QWidget:
        self.acoes.addWidget(botao)
        return botao


def campo_numero(minimo: float, maximo: float, valor: float, casas: int = 2, sufixo: str = "") -> QDoubleSpinBox:
    """Campo numérico das calculadoras: vírgula decimal (pt-BR, como na família), faixa, casas e sufixo de unidade."""
    s = QDoubleSpinBox()
    s.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setValue(valor)
    if sufixo:
        s.setSuffix(f" {sufixo}")
    return s


def secao_formulario(titulo: str, simbolo: str, linhas, aberta: bool = True) -> SecaoRecolhivel:
    """Seção recolhível com um formulário: `linhas` de (rótulo, widget); rótulo None ocupa a linha toda."""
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


def botao_principal(texto: str) -> QPushButton:
    b = QPushButton(texto)
    b.setProperty("papel", "principal")
    return b


def cartao(widget: QWidget, titulo: str = "") -> QFrame:
    """Envolve uma vista num cartão branco de cantos arredondados (planta, 3D, tabelas), com título opcional."""
    c = QFrame()
    c.setObjectName("cartaoFerramenta")
    c.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    lay = QVBoxLayout(c)
    lay.setContentsMargins(8, 8, 8, 8)
    lay.setSpacing(4)
    if titulo:
        t = QLabel(titulo)
        t.setObjectName("tituloCartao")
        lay.addWidget(t)
    lay.addWidget(widget, 1)
    return c


def estilo_ferramenta() -> str:
    """Folha de estilo das ferramentas isoladas (proposta de 14/11/2026), aplicada só na raiz de cada ferramenta: letra
    maior, campos mais altos, seções em cartões, abas grandes com a ativa em verde-petróleo, tabelas arejadas. Só
    tokens do tema."""
    from estructo_ui.tema import ESPACOS, TIPOGRAFIA
    c, t = CORES, TIPOGRAFIA
    r = ESPACOS.raio_px + 3
    from estructo_ui.tema import caminho_icone
    seta_cima = caminho_icone("seta_cima").as_posix()
    seta_baixo = caminho_icone("seta_baixo").as_posix()
    return f"""
QWidget {{ font-size: {t.tamanho_base_pt + 1}pt; }}
QFrame#topoFerramenta {{ background: {c.marinho}; border: none; }}
QFrame#topoFerramenta QLabel {{ color: {c.marinho_texto}; background: transparent; }}
QLabel#marcaFerramenta {{ font-size: {t.tamanho_titulo_pt + 4}pt; font-weight: 800; letter-spacing: 1px; }}
QFrame#separadorTopo {{ background: {c.marinho_borda}; }}
QLabel#tituloFerramenta {{ font-size: {t.tamanho_titulo_pt + 5}pt; font-weight: 700; }}
QLabel#subtituloFerramenta {{ color: {c.ambiente_texto}; }}
QFrame#topoFerramenta QPushButton {{ background: {c.marinho_realce}; color: {c.marinho_texto};
    border: 1px solid {c.marinho_borda}; border-radius: {r}px; padding: 8px 18px; }}
QFrame#topoFerramenta QPushButton:hover {{ border-color: {c.marinho_texto}; }}
QFrame#topoFerramenta QPushButton[papel="principal"] {{ background: {c.petroleo}; border: 1px solid {c.petroleo};
    color: {c.principal_texto}; font-size: {t.tamanho_titulo_pt + 3}pt; font-weight: 700; padding: 8px 26px; }}
QFrame#topoFerramenta QPushButton[papel="principal"]:hover {{ background: {c.petroleo_escuro}; }}
QFrame#topoFerramenta QPushButton:disabled {{ color: {c.ambiente_texto}; background: {c.marinho}; }}

QWidget#secaoRecolhivel {{ background: {c.fundo_vista}; border: 1px solid {c.borda}; border-radius: {r}px; }}
QToolButton#tituloSecao {{ background: {c.grupo_inspector}; border: none; border-bottom: 1px solid {c.borda};
    border-top-left-radius: {r}px; border-top-right-radius: {r}px; }}
QToolButton#tituloSecao:!checked {{ border-bottom: none; border-radius: {r}px; }}
QToolButton#tituloSecao:hover {{ background: {c.hover_botao}; }}
QLabel#rotuloSecao {{ font-size: {t.tamanho_titulo_pt + 2}pt; font-weight: 700; color: {c.texto}; background: transparent; }}
QLabel#simboloSecao {{ font-size: {t.tamanho_titulo_pt + 4}pt; color: {c.petroleo}; background: transparent; }}
QLabel#chevronSecao {{ font-size: {t.tamanho_titulo_pt + 2}pt; font-weight: 700; color: {c.texto}; background: transparent; }}
QFrame#conteudoSecao {{ background: transparent; border: none; }}
QFrame#conteudoSecao QLabel {{ background: transparent; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ min-height: 24px; padding: 2px 8px; border-radius: {r - 2}px; }}
QSpinBox, QDoubleSpinBox {{ padding-right: 22px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right; width: 20px;
    border: none; border-left: 1px solid {c.borda}; border-top-right-radius: {r - 2}px; background: transparent; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right;
    width: 20px; border: none; border-left: 1px solid {c.borda}; border-bottom-right-radius: {r - 2}px;
    background: transparent; }}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover, QSpinBox::down-button:hover,
QDoubleSpinBox::down-button:hover {{ background: {c.hover_botao}; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({seta_cima}); width: 10px; height: 10px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({seta_baixo}); width: 10px; height: 10px; }}
QPushButton[papel="forma"] {{ padding: 6px 16px; border: 1px solid {c.borda_forte}; border-radius: {r - 2}px;
    background: {c.fundo_vista}; }}
QPushButton[papel="forma"]:checked {{ background: {c.petroleo}; border-color: {c.petroleo}; color: {c.principal_texto};
    font-weight: 700; }}
QPushButton[papel="link"] {{ border: none; background: transparent; color: {c.petroleo}; text-decoration: underline;
    text-align: left; padding: 2px 4px; }}
QPushButton[papel="link"]:hover {{ color: {c.petroleo_escuro}; }}

QFrame#faixaAviso {{ border-radius: {r}px; }}
QFrame#faixaAviso QLabel {{ font-size: {t.tamanho_titulo_pt + 2}pt; font-weight: 700; background: transparent; }}
QFrame#faixaEstado {{ border-radius: {r}px; }}
QFrame#faixaEstado QLabel {{ font-size: {t.tamanho_titulo_pt}pt; background: transparent; }}
QLabel#tituloEstado {{ font-weight: 700; }}

QFrame#barraContexto {{ background: {c.fundo_vista}; border: 1px solid {c.borda}; border-radius: {r}px; }}
QFrame#barraContexto QLabel {{ background: transparent; }}
QToolButton#botaoCamadas {{ border: 1px solid {c.borda_forte}; border-radius: {r - 2}px; padding: 4px 12px; }}
QFrame#cartaoFerramenta {{ background: {c.fundo_vista}; border: 1px solid {c.borda}; border-radius: {r}px; }}
QLabel#tituloCartao {{ font-weight: 700; font-size: {t.tamanho_titulo_pt + 1}pt; background: transparent; }}

QTabWidget::pane {{ border: 1px solid {c.borda}; border-radius: {r}px; background: {c.fundo_vista}; top: -1px; }}
QTabBar::tab {{ background: {c.fundo_janela}; border: 1px solid {c.borda}; border-bottom: none;
    border-top-left-radius: {r}px; border-top-right-radius: {r}px; padding: 8px 26px; margin-right: 4px;
    font-size: {t.tamanho_titulo_pt + 1}pt; color: {c.texto}; }}
QTabBar::tab:selected {{ background: {c.fundo_vista}; color: {c.petroleo}; font-weight: 700;
    border-top: 3px solid {c.petroleo_aba}; }}
QTabBar::tab:hover:!selected {{ background: {c.hover_botao}; }}
QTableView {{ background: {c.fundo_vista}; gridline-color: {c.borda}; }}
QTableView::item {{ padding: 4px 8px; }}
QHeaderView::section {{ padding: 6px 8px; font-size: {t.tamanho_base_pt + 1}pt; }}
QFrame#cartaoResumo {{ border-radius: {r}px; }}
QFrame#faixaInfo {{ background: {c.hover_botao}; border: 1px solid {c.selecao_lista}; border-radius: {r}px; }}
QFrame#faixaInfo QLabel {{ background: transparent; font-size: {t.tamanho_titulo_pt + 1}pt; }}
QLabel#chipUnidades {{ border: 1px solid {c.petroleo}; border-radius: 12px; padding: 3px 12px; color: {c.petroleo_escuro};
    background: {c.hover_botao}; font-weight: 600; }}
QFrame#rodapeFerramenta {{ background: {c.fundo_painel}; border: none; border-top: 1px solid {c.borda}; }}
QFrame#rodapeFerramenta QLabel {{ background: transparent; color: {c.texto_secundario}; }}
QLabel#simboloCartao {{ font-size: {t.tamanho_titulo_pt + 9}pt; color: {c.petroleo}; font-weight: 700;
    background: transparent; }}
QLabel#tituloIndicador {{ font-size: {t.tamanho_titulo_pt}pt; background: transparent; }}
QLabel#valorCartao {{ font-size: {t.tamanho_titulo_pt + 7}pt; font-weight: 800; background: transparent; }}
QFrame#semBorda {{ border: none; background: transparent; }}
QFrame#cartaoEstribo {{ background: {c.hover_botao}; border: 1px solid {c.selecao_lista}; }}
QFrame#faixaSituacao {{ border-radius: {r}px; }}
QFrame#faixaSituacao QLabel {{ background: transparent; }}
QProgressBar#barraAproveitamento {{ border: none; border-radius: 7px; background: {c.borda}; }}
QProgressBar#barraAproveitamento::chunk {{ border-radius: 7px; background: {c.petroleo}; }}
QProgressBar#barraAproveitamento[estado="erro"]::chunk {{ background: {c.vermelho}; }}
QLabel#textoBarra {{ font-size: {t.tamanho_titulo_pt + 1}pt; background: transparent; }}
"""


def aplicar_estilo(raiz: QWidget, so_folha: bool = False) -> None:
    """A folha de estilo da ferramenta e as linhas das tabelas. JA.27: `so_folha=True` no começo do construtor (a folha
    na raiz ainda sem filhos: cada filho é polido uma vez, ao entrar; posta no fim, o Qt repole a árvore inteira) e
    `ajustar_tabelas` no fim."""
    raiz.setObjectName(raiz.objectName() or "ferramentaIsolada")
    pintar(raiz, estilo_ferramenta)
    if not so_folha:
        ajustar_tabelas(raiz)


def ajustar_tabelas(raiz: QWidget) -> None:
    for t in raiz.findChildren(QWidget):          # linhas mais altas nas tabelas, como na proposta
        from PySide6.QtWidgets import QTableWidget
        if isinstance(t, QTableWidget):
            t.verticalHeader().setDefaultSectionSize(32)


class FaixaInfo(QFrame):
    """Faixa informativa (ⓘ texto) com um selo opcional à direita, como "cm · tf · tf·m" na proposta do pilar."""

    def __init__(self, texto: str, selo: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("faixaInfo")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(12, 6, 12, 6)
        simbolo = QLabel("ⓘ")
        pintar(simbolo, lambda: f"color:{CORES.petroleo}; font-size:14pt;")
        self.texto = QLabel(texto)
        self.texto.setWordWrap(True)
        linha.addWidget(simbolo)
        linha.addWidget(self.texto, 1)
        self.selo = QLabel(selo)
        self.selo.setObjectName("chipUnidades")
        linha.addWidget(self.selo)
        self.selo.setVisible(bool(selo))             # JA.30: só com pai (sem pai, mostrar abre janela do sistema)


class Rodape(QFrame):
    """Rodapé da ferramenta: estado à esquerda, informações à direita."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("rodapeFerramenta")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.linha = QHBoxLayout(self)
        self.linha.setContentsMargins(12, 4, 12, 4)
        self.linha.setSpacing(12)

    def adicionar(self, w: QWidget, esticar: int = 0) -> QWidget:
        self.linha.addWidget(w, esticar)
        return w


class CartaoIndicador(QFrame):
    """Indicador de resultado, como na proposta: símbolo à esquerda, título pequeno e valor grande."""

    def __init__(self, titulo: str, simbolo: str = "") -> None:
        super().__init__()
        self.setObjectName("cartaoFerramenta")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(14, 8, 14, 8)
        linha.setSpacing(12)
        if simbolo:
            s = QLabel(simbolo)
            s.setObjectName("simboloCartao")
            linha.addWidget(s)
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel(titulo)
        t.setObjectName("tituloIndicador")
        self.valor = QLabel()
        self.valor.setObjectName("valorCartao")
        self.valor.setWordWrap(True)
        self.detalhe = QLabel()
        self.detalhe.setObjectName("textoSecundario")
        self.detalhe.setWordWrap(True)
        col.addWidget(t)
        col.addWidget(self.valor)
        col.addWidget(self.detalhe)
        linha.addLayout(col, 1)

    def definir(self, valor: str, detalhe: str = "", cor: str | None = None) -> None:
        self.valor.setText(valor)
        pintar(self.valor, lambda: f"color:{cor or CORES.petroleo_escuro};")
        self.detalhe.setText(detalhe)
        self.detalhe.setVisible(bool(detalhe))


TEXTO_DESATUALIZADO = "os dados mudaram depois do último cálculo; clique em Calcular (F5)"


def botao_calcular(funcao) -> QPushButton:
    """Botão «Calcular» (F5) do cabeçalho. 06/12/2026 (Eng. Rodrigo): «deixe todas [as calculadoras individuais] com
    botões de calcular, ao invés de fazer isso em tempo real»."""
    b = botao_principal("Calcular")
    b.setObjectName("botaoCalcular")
    b.setShortcut("F5")
    b.clicked.connect(lambda *_: funcao())
    return b


def marcar_desatualizado(faixa: "FaixaEstado") -> None:
    """Entrada mudou depois do último cálculo: o resultado mostrado fica como desatualizado até o Calcular."""
    if faixa.estado == ATUALIZADO:
        faixa.definir(DESATUALIZADO, TEXTO_DESATUALIZADO)
