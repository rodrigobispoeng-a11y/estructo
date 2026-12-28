"""Ponte entre os tokens do tema e o Qt: ícones e aplicação da folha de estilo."""
from __future__ import annotations

import re
import sys
from functools import lru_cache

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QIconEngine, QImage, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QApplication

from estructo_ui.tema import CORES, TEMAS, TIPOGRAFIA, caminho_icone, definir_tamanho_texto, definir_tema, folha_de_estilo, tema_atual


TRACO_PADRAO = "#1E2633"     # cor do traço dos SVG (o texto do tema claro)


TRACO_PEQUENO = "1.8"

# AB.1 (06/12/2026, pedido do Eng. Rodrigo: «aparência mais moderna e bonita»): ícones em dois tons. As formas
# fechadas no traço do tema ganham um preenchimento claro (token `icone_preenchimento`); o que já tem cor própria
# (vermelho, âmbar, petróleo) ou preenchimento fica como está. Os ícones de estado mantêm o desenho original.
SEM_DOIS_TONS = frozenset({"aviso", "erro", "ok", "info", "tema", "cor", "cor_marcacao", "sel_info", "marcadores"})
_FORMA = re.compile(r"<(path|rect|circle|polygon|ellipse)\b[^>]*>")
_COR_TRACO = re.compile(r'stroke="([^"]*)"')        # D-640, lote 6: no tamanho de 16 px o traço de 1,5 (grade 24) vira 1 px cinza claro


def dois_tons(texto: str, preenchimento: str) -> str:
    """Põe `preenchimento` nas formas fechadas (path com «z», rect, circle, polygon, ellipse) desenhadas no traço
    padrão e sem `fill` próprio. Os SVG continuam de traço só; o preenchimento nasce aqui, na cor do tema."""
    raiz = _COR_TRACO.search(texto[:texto.find(">")])
    if raiz is not None and raiz.group(1) != TRACO_PADRAO:
        return texto

    def trocar(m: re.Match) -> str:
        forma = m.group(0)
        if "fill=" in forma:
            return forma
        cor = _COR_TRACO.search(forma)
        if cor is not None and cor.group(1) != TRACO_PADRAO:
            return forma
        if m.group(1) == "path":
            d = re.search(r'\bd="([^"]*)"', forma)
            if d is None or not re.search(r"[zZ]", d.group(1)):
                return forma
        return forma.replace(f"<{m.group(1)}", f'<{m.group(1)} fill="{preenchimento}"', 1)
    return _FORMA.sub(trocar, texto)


@lru_cache(maxsize=None)
def _renderizador(nome: str, tema: str, pequeno: bool = False):
    from PySide6.QtCore import QByteArray
    from PySide6.QtSvg import QSvgRenderer
    texto = caminho_icone(nome).read_text(encoding="utf-8")
    if nome not in SEM_DOIS_TONS:
        texto = dois_tons(texto, TEMAS[tema].icone_preenchimento)
    if pequeno:
        texto = texto.replace('stroke-width="1.5"', f'stroke-width="{TRACO_PEQUENO}"')
    if tema != "claro":
        texto = texto.replace(f'stroke="{TRACO_PADRAO}"', f'stroke="{TEMAS[tema].texto}"')
        texto = texto.replace(f'fill="{TRACO_PADRAO}"', f'fill="{TEMAS[tema].texto}"')
    return QSvgRenderer(QByteArray(texto.encode("utf-8")))


class _MotorIcone(QIconEngine):
    """Desenha o SVG no tema da hora da pintura: trocar o tema (VIS-02) troca os ícones já
    mostrados no próximo repaint, sem recriar botões nem a árvore."""

    def __init__(self, nome: str) -> None:
        super().__init__()
        self.nome = nome

    def paint(self, pintor: QPainter, retangulo, modo, estado) -> None:  # noqa: N802 (Qt)
        pintor.save()
        if modo == QIcon.Mode.Disabled:
            pintor.setOpacity(0.4)
        r = QRectF(retangulo)
        fisico = min(r.width(), r.height()) * pintor.device().devicePixelRatioF() if pintor.device() else r.width()
        _renderizador(self.nome, tema_atual(), fisico <= 20).render(pintor, r)
        pintor.restore()

    def pixmap(self, tamanho, modo, estado) -> QPixmap:  # noqa: N802 (Qt)
        return QPixmap.fromImage(_imagem_do_icone(self.nome, tema_atual(), tamanho.width(), tamanho.height(), modo == QIcon.Mode.Disabled))

    def _imagem(self, tamanho, modo, estado=QIcon.State.Off) -> QPixmap:
        imagem = QPixmap(tamanho)
        imagem.fill(Qt.GlobalColor.transparent)
        pintor = QPainter(imagem)
        self.paint(pintor, QRect(QPoint(0, 0), tamanho), modo, estado)
        pintor.end()
        return imagem

    def clone(self) -> "_MotorIcone":
        return _MotorIcone(self.nome)


@lru_cache(maxsize=2048)
def _imagem_do_icone(nome: str, tema: str, largura: int, altura: int, apagado: bool) -> QImage:
    """MT.2: a janela inteira repintada pede uns 70 ícones; cada SVG se desenha uma vez por tema e tamanho."""
    return _MotorIcone(nome)._imagem(QSize(largura, altura), QIcon.Mode.Disabled if apagado else QIcon.Mode.Normal).toImage()  # noqa: SLF001


@lru_cache(maxsize=None)
def icone(nome: str) -> QIcon:
    """Ícone que acompanha o tema: no escuro, o traço escuro dos SVG sai na cor do texto."""
    caminho_icone(nome)                       # nome inexistente falha alto, como antes
    return QIcon(_MotorIcone(nome))


def paleta_clara() -> QPalette:
    """Paleta a partir dos tokens. A QSS não cobre tudo (páginas do QWizard, fundos internos de
    diálogos): sem ela, o Fusion usa a paleta do sistema, que no Windows em modo escuro deixa
    fundo escuro com o texto escuro da QSS."""
    c = CORES
    paleta = QPalette()
    R = QPalette.ColorRole
    for papel, cor in ((R.Window, c.fundo_janela), (R.WindowText, c.texto), (R.Base, c.fundo_campo),
                       (R.AlternateBase, c.fundo_painel), (R.Text, c.texto), (R.Button, c.fundo_janela),
                       (R.ButtonText, c.texto), (R.ToolTipBase, c.fundo_vista), (R.ToolTipText, c.texto),
                       (R.PlaceholderText, c.texto_desabilitado), (R.Highlight, c.selecao_lista),
                       (R.HighlightedText, c.selecao_lista_texto), (R.Link, c.petroleo),
                       (R.BrightText, c.marinho_texto), (R.Light, c.fundo_vista), (R.Midlight, c.borda),
                       (R.Mid, c.borda_forte), (R.Dark, c.texto_secundario), (R.Shadow, c.texto)):
        paleta.setColor(papel, QColor(cor))
    for papel in (R.WindowText, R.Text, R.ButtonText):
        paleta.setColor(QPalette.ColorGroup.Disabled, papel, QColor(c.texto_desabilitado))
    return paleta


def aplicar_tema(app: QApplication, tema: str | None = None, tamanho_texto: str | None = None) -> None:
    """Aplica o tema escolhido no Estructo (claro por padrão, escuro pela aba Ver, VIS-02). A escolha é
    do Estructo, não do Windows: com o Windows em modo escuro, o tema claro continua claro. `tamanho_texto`
    (IU.3): Pequeno, Médio ou Grande, das Configurações."""
    if tema is not None:
        definir_tema(tema)
    if tamanho_texto is not None:
        definir_tamanho_texto(tamanho_texto)
    escuro = tema_atual() == "escuro"
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark if escuro else Qt.ColorScheme.Light)
    app.setStyle("Fusion")  # base neutra e igual em todas as máquinas; a QSS faz o resto
    app.setPalette(paleta_clara())
    app.setFont(QFont(TIPOGRAFIA.familia, TIPOGRAFIA.tamanho_base_pt))
    app.setStyleSheet(folha_de_estilo())
    repintar_widgets()


# --- IU.9 (29/11/2026): trocar o tema com o programa aberto recolore tudo ---------------------------------------------
# Antes, cada tela gravava a cor do tema na criação (`setStyleSheet(f"color:{CORES.x}")`) e só a próxima abertura
# trocava. Agora a folha de estilo própria de cada widget nasce de uma função, guardada no widget e refeita a cada
# troca de tema ou de tamanho do texto.
_ATRIBUTO_ESTILO = "_estructo_estilo_tema"


def pintar(widget, estilo) -> None:
    """Aplica a folha de estilo própria do widget e a guarda para as trocas de tema. `estilo` é uma função sem
    argumentos que devolve o texto da folha (lida nos tokens do tema atual), ou o próprio texto, quando ele não
    depende do tema."""
    texto = estilo() if callable(estilo) else estilo
    widget.setStyleSheet(texto)
    setattr(widget, _ATRIBUTO_ESTILO, (estilo, texto) if callable(estilo) else None)


def repintar_widgets() -> int:
    """Refaz a folha de estilo de todo widget aberto que guardou a sua com `pintar`, chama `aplicar_tema_widget()`
    nos que desenham por conta própria e repinta o resto. Devolve quantos widgets refizeram a folha."""
    app = QApplication.instance()
    if app is None:
        return 0
    refeitos = 0
    for widget in app.allWidgets():
        guardado = getattr(widget, _ATRIBUTO_ESTILO, None)
        if guardado is not None:
            estilo, aplicado = guardado
            # se a tela trocou a folha por conta própria depois (ex.: tirou o vermelho do aviso), vale a dela
            if widget.styleSheet() == aplicado:
                texto = estilo()
                widget.setStyleSheet(texto)
                setattr(widget, _ATRIBUTO_ESTILO, (estilo, texto))
                refeitos += 1
            else:
                setattr(widget, _ATRIBUTO_ESTILO, None)
        gancho = getattr(widget, "aplicar_tema_widget", None)
        if callable(gancho):
            gancho()
        widget.update()
    return refeitos


@lru_cache(maxsize=None)
def icone_claro(nome: str, cor: str = "#FFFFFF") -> QIcon:
    """Ícone redesenhado numa cor clara, para fundos escuros (barra azul-marinho)."""
    from PySide6.QtCore import QByteArray, Qt
    from PySide6.QtGui import QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer

    texto = caminho_icone(nome).read_text(encoding="utf-8")
    texto = texto.replace('stroke="#1E2633"', f'stroke="{cor}"')
    renderizador = QSvgRenderer(QByteArray(texto.encode("utf-8")))
    imagem = QPixmap(96, 96)  # 2× para telas de alta densidade
    imagem.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(imagem)
    renderizador.render(pintor)
    pintor.end()
    imagem.setDevicePixelRatio(2.0)
    return QIcon(imagem)


# --- fontes de desenho (pedido de 11/11/2026 21h22: as GOST como padrão) --------------------------------------------
_FONTES_REGISTRADAS: dict[str, list[str]] = {}


@lru_cache(maxsize=1)
def familia_da_folha() -> str:
    """A fonte dos textos da folha na tela (carimbo, relação, marca d'água). No Windows a DejaVu Sans não vem instalada e
    o Qt põe a Tahoma no lugar, mas só depois de varrer os apelidos de todas as fontes: ~0,3 s na 1ª folha da sessão
    (GD.29). Pedir direto a Tahoma dá a mesma letra sem a varredura."""
    from PySide6.QtGui import QFontDatabase
    if sys.platform == "win32" and not QFontDatabase.hasFamily("DejaVu Sans") and QFontDatabase.hasFamily("Tahoma"):
        return "Tahoma"
    return "DejaVu Sans"


def registrar_fontes(pasta_do_usuario: str = "") -> list[str]:
    """Registra no Qt as fontes de desenho que vão com o Estructo (OpenGost Type A e B, SIL OFL 1.1, em
    tema/fontes/) e as TrueType/OpenType da pasta de fontes do usuário (Configurações), sem instalar nada no Windows.
    Pode ser chamada de novo: cada arquivo entra uma vez. Devolve as famílias registradas."""
    from pathlib import Path
    from PySide6.QtGui import QFontDatabase
    pastas = [Path(__file__).parent / "fontes"]
    if pasta_do_usuario:
        pastas.append(Path(pasta_do_usuario))
    familias: list[str] = []
    for pasta in pastas:
        if not pasta.is_dir():
            continue
        for arquivo in sorted(pasta.iterdir()):
            if arquivo.suffix.lower() not in (".ttf", ".otf"):
                continue
            chave = str(arquivo.resolve())
            if chave not in _FONTES_REGISTRADAS:
                ident = QFontDatabase.addApplicationFont(chave)
                _FONTES_REGISTRADAS[chave] = list(QFontDatabase.applicationFontFamilies(ident)) if ident >= 0 else []
            familias += _FONTES_REGISTRADAS[chave]
    return list(dict.fromkeys(familias))
