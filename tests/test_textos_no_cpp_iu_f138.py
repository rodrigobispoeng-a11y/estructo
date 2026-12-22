"""IU.F138 (19/12/2026, zoom com a planta toda à vista): depois da 1ª pintura da tela da planta, cada texto Romans de
1 px é pintado por um filho do C++ (`TracosDoTexto`) e o texto fica sem conteúdo para o Qt.

Oráculo: a mesma cena pintada com os textos pelo Python (ESTRUCTO_TEXTO_CPP desligado, o caminho do IU.F134, que o
teste dele prova igual às conferências), imagens iguais pixel a pixel em várias escalas e rotações, com textos filhos
de textos (o filho do C++ fica no lugar exato da pintura do pai: depois dos filhos de trás, antes dos da frente) e
caminhos de outra cor cruzando os textos (a ordem da mistura conta). Cada mudança do que a pintura lê deixa a tela
igual à de um item novo com o mesmo estado. Quem percorre o desenho (seleção, cópia do Mover, DXF, placa) não vê o filho.
"""
from __future__ import annotations

import pytest

TEXTOS = ["L12\nh=12", "V403 (19x60)", "P8 30x30\nNASCE", "0,5% ÁGUA → ø8 c/15", "abc 0123456789 .:;,!?()"]


def _texto(texto, cor="#000000", espessura=None, centrar=False, pai=None):
    from PySide6.QtGui import QBrush, QColor, QFont
    from estructo.desenho.fonte_romans import NOME_NA_TELA
    from estructo_ui.desenho2d.texto_romans import TextoCad
    t = TextoCad(texto, pai)
    fonte = QFont(NOME_NA_TELA)
    fonte.setPointSizeF(0.4)
    t.setFont(fonte)
    t.setBrush(QBrush(QColor(cor)))
    t.espessura_papel = espessura
    if centrar:
        t.centrar_linhas = True
    return t


def _vista(qtbot):
    from estructo_ui.planta import VistaPlanta
    v = VistaPlanta(None)
    qtbot.addWidget(v)
    v.resize(700, 500)
    v.show()
    v.grade_ligada = False
    cena = v.canvas.scene()
    for item in list(cena.items()):
        cena.removeItem(item)
    if hasattr(v.canvas, "imagem_ligada"):
        v.canvas.imagem_ligada = False
    return v


def _povoar(cena):
    """Textos soltos, girados, de caneta larga, com filhos (um atrás do pai, um na frente) e linhas grossas de outra
    cor por cima e por baixo de cada texto."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QPainterPath, QPen
    from PySide6.QtWidgets import QGraphicsItem, QGraphicsPathItem
    itens = []
    k = 0
    for texto in TEXTOS:
        for cor in ("#000000", "#3A6EA5"):
            for giro in (0.0, 90.0, 33.0):
                x, y = 1.3 * (k % 6), 0.9 * (k // 6)
                baixo = QGraphicsPathItem()
                c = QPainterPath(QPointF(x - 0.2, y + 0.1))
                c.lineTo(x + 1.2, y + 0.3)
                baixo.setPath(c)
                baixo.setPen(QPen(QColor(200, 60, 60, 160), 0.06))
                cena.addItem(baixo)
                t = _texto(texto, cor, None if k % 5 else (0.35, 2.5))
                t.setPos(x, y)
                t.setRotation(giro)
                cena.addItem(t)
                if k % 3 == 0:                      # filho na frente (a seção do título)
                    f = _texto("25/80", "#2E8B57", pai=t)
                    f.setPos(0.1, 0.25)
                if k % 4 == 0:                      # filho atrás do pai, cruzando as letras
                    atras = QGraphicsPathItem(t)
                    c = QPainterPath(QPointF(0.0, 0.1))
                    c.lineTo(0.8, 0.2)
                    atras.setPath(c)
                    atras.setPen(QPen(QColor(30, 160, 200, 180), 0.04))
                    atras.setFlag(QGraphicsItem.GraphicsItemFlag.ItemStacksBehindParent, True)
                cima = QGraphicsPathItem()
                c = QPainterPath(QPointF(x, y + 0.25))
                c.lineTo(x + 0.9, y)
                cima.setPath(c)
                cima.setPen(QPen(QColor(90, 90, 220, 140), 0.05))
                cena.addItem(cima)
                itens.append(t)
                k += 1
    return itens


def _foto(vista):
    img = vista.canvas.viewport().grab().toImage()     # a imagem viva até a cópia (a temporária morre antes)
    return bytes(img.constBits())


def _fotos(vista, qtbot):
    from PySide6.QtCore import QPointF
    saida = []
    vista.enquadrar()
    c = QPointF(vista.canvas.viewport().rect().center())
    for fator in (1.0, 1.37, 2.9, 0.41):
        vista.zoom_em(c, fator)
        qtbot.wait(5)
        saida.append(_foto(vista))
        vista._textos_ao_cpp()          # os textos pintados passam ao C++ (o zoom seguinte faz o mesmo)
        saida.append(_foto(vista))
    return saida


def _no_cpp(t) -> bool:
    from PySide6.QtWidgets import QGraphicsItem
    filho = t._item_dos_tracos
    return (filho is not None and filho.isVisible()
            and bool(t.flags() & QGraphicsItem.GraphicsItemFlag.ItemHasNoContents))


def _textos(cena):
    from estructo_ui.desenho2d.texto_romans import TextoCad
    return [t for t in cena.items() if isinstance(t, TextoCad)]


def test_textos_no_cpp_iguais_ao_python(qtbot, monkeypatch):
    from estructo_ui.desenho2d import texto_romans as tr
    monkeypatch.setattr(tr, "TEXTO_CPP", False)
    v1 = _vista(qtbot)
    _povoar(v1.canvas.scene())
    antes = _fotos(v1, qtbot)
    assert not any(t._item_dos_tracos for t in _textos(v1.canvas.scene()))
    monkeypatch.setattr(tr, "TEXTO_CPP", True)
    v2 = _vista(qtbot)
    _povoar(v2.canvas.scene())
    depois = _fotos(v2, qtbot)
    assert depois == antes
    textos = _textos(v2.canvas.scene())
    no_cpp = [t for t in textos if _no_cpp(t)]
    assert len(no_cpp) >= len(textos) // 2                                  # os de 1 px passaram ao C++
    assert all(t.espessura_papel is None for t in no_cpp)                  # caneta larga: sempre pelo Python
    assert any(t.parentItem() is not None for t in no_cpp)                 # os filhos (seção) também
    assert len(set(antes)) > 2                                              # as fotos têm o desenho


def test_mudanca_refaz_o_filho(qtbot):
    """Cada mudança do que a pintura lê: a tela igual à de um texto novo com o mesmo estado (que se pinta pelo
    Python na 1ª pintura)."""
    from PySide6.QtGui import QBrush, QColor, QFont
    from estructo.desenho.fonte_romans import NOME_NA_TELA
    v = _vista(qtbot)
    t = _texto("L1")
    v.canvas.scene().addItem(t)
    v.enquadrar()
    _foto(v)
    v.enquadrar()                       # o zoom seguinte passa ao C++ os textos pintados
    assert _no_cpp(t)
    fonte = QFont(NOME_NA_TELA)
    fonte.setPointSizeF(0.25)
    mudancas = [lambda x: x.setText("L1234\nX"), lambda x: x.setBrush(QBrush(QColor("#C03030"))),
                lambda x: x.setFont(fonte), lambda x: setattr(x, "centrar_linhas", True),
                lambda x: setattr(x, "espessura_papel", (0.35, 2.5)), lambda x: setattr(x, "espessura_papel", None)]
    for k, mudar in enumerate(mudancas):
        mudar(t)
        assert _no_cpp(t) == (k != 4), k        # caneta larga: a pintura volta ao texto
        qtbot.wait(5)
        tela = _foto(v)
        qtbot.wait(5)
        assert _foto(v) == tela, k
        # no lugar dele, um texto novo com o mesmo estado, pintado pelo Python (a 1ª pintura)
        novo = _texto("L1")
        for m in mudancas[:k + 1]:
            m(novo)
        t.setVisible(False)
        v.canvas.scene().addItem(novo)
        assert not _no_cpp(novo)
        assert _foto(v) == tela, k
        v.canvas.scene().removeItem(novo)
        t.setVisible(True)


def test_quem_percorre_o_desenho_nao_ve_o_filho(qtbot):
    from PySide6.QtCore import QRectF
    from estructo_ui.desenho2d import selecao
    from estructo_ui.desenho2d.placa_tracos import NADA, PLACA, tipo_do_item
    from estructo_ui.desenho2d.texto_romans import TracosDoTexto, eh_tracos_do_texto, filhos_desenhados
    from estructo_ui.planta.adiado import CopiaDosItens
    v = _vista(qtbot)
    t = _texto("V403 (19x60)")
    secao = _texto("19x60", pai=t)
    secao.setPos(0.0, 0.3)
    v.canvas.scene().addItem(t)
    v.enquadrar()
    _foto(v)
    v.enquadrar()                       # o zoom seguinte passa ao C++ os textos pintados
    assert _no_cpp(t) and _no_cpp(secao)
    filho = t._item_dos_tracos
    assert eh_tracos_do_texto(filho) and isinstance(filho, TracosDoTexto)
    assert filhos_desenhados(t) == [secao]
    assert selecao.descendentes(t) == [secao]
    assert len(CopiaDosItens([t])) == 2                         # o texto e a seção, sem os filhos do C++
    caixa = t.sceneBoundingRect()
    no_meio = v.canvas.scene().items(caixa.center())
    assert t in no_meio and not any(eh_tracos_do_texto(i) for i in no_meio)
    assert not any(eh_tracos_do_texto(i) for i in v.canvas.scene().items(QRectF(caixa)))
    assert tipo_do_item(filho) == NADA and tipo_do_item(t) == PLACA      # a placa pinta o texto, não o filho


@pytest.mark.parametrize("ligado", [True, False])
def test_so_a_planta_passa_ao_cpp(qtbot, monkeypatch, ligado):
    """O editor de desenho (documento) não passa textos ao C++; a planta só com o interruptor ligado."""
    from estructo_ui.desenho2d import texto_romans as tr
    monkeypatch.setattr(tr, "TEXTO_CPP", ligado)
    v = _vista(qtbot)
    t = _texto("L7")
    v.canvas.scene().addItem(t)
    v.enquadrar()
    _foto(v)
    v.enquadrar()                       # o zoom seguinte passa ao C++ os textos pintados
    assert _no_cpp(t) == ligado
    from estructo_ui.desenho2d.vista import CanvasDesenho2D
    assert CanvasDesenho2D.textos_no_cpp is False and type(v.canvas).textos_no_cpp is True


def test_passagem_vai_na_pintura_do_zoom(qtbot):
    """A passagem ao C++ é feita no zoom, antes da pintura inteira que ele pede: a mudança da cena entra nela, sem
    outra pintura dos textos (mesmos pixels, tempo à toa); até `LIMITE_POR_QUADRO` por zoom."""
    from PySide6.QtCore import QEvent, QObject, QPointF
    from estructo_ui.desenho2d import texto_romans as tr
    v = _vista(qtbot)
    if hasattr(v.canvas, "imagem_ligada"):
        v.canvas.imagem_ligada = True
    textos = _povoar(v.canvas.scene())
    v.enquadrar()
    qtbot.wait(20)

    class Contar(QObject):
        n = 0

        def eventFilter(self, _o, e):  # noqa: N802
            if e.type() == QEvent.Type.Paint:
                Contar.n += 1
            return False

    filtro = Contar()
    v.canvas.viewport().installEventFilter(filtro)
    c = QPointF(v.canvas.viewport().rect().center())
    limite = tr.LIMITE_POR_QUADRO
    try:
        tr.LIMITE_POR_QUADRO = 10
        for k in range(8):
            antes = sum(map(_no_cpp, textos))
            Contar.n = 0
            v.zoom_em(c, 1.05)
            qtbot.wait(30)
            assert Contar.n == 1, k
            assert sum(map(_no_cpp, textos)) - antes <= 10
    finally:
        tr.LIMITE_POR_QUADRO = limite
        v.canvas.viewport().removeEventFilter(filtro)
    assert sum(map(_no_cpp, textos)) >= 20
