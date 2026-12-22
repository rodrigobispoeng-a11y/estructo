"""IU.F134 (19/12/2026, zoom com a planta toda à vista): na pintura da tela da vista 2D, o texto Romans de 1 px já
pintado uma vez vai direto à caneta e ao caminho guardados no item, sem as conferências por texto.

Oráculo: a mesma cena pintada com a pintura rápida desligada (cada texto pelas conferências, o caminho do IU.F133),
imagens iguais pixel a pixel, em várias escalas e rotações; e cada mudança do que a pintura lê (texto, fonte, cor,
espessura do papel, centrar as linhas) esquece o atalho: a tela fica igual à de um item novo com o mesmo estado. Fora
da pintura da tela (imagem sem suavização, impressão) o atalho nunca é usado.
"""
from __future__ import annotations

import pytest

TEXTOS = ["L12\nh=12", "V403 (19x60)", "P8 30x30\nNASCE", "0,5% ÁGUA → ø8 c/15", "abc 0123456789 .:;,!?()"]


def _texto(texto, cor="#000000", espessura=None, centrar=False):
    from PySide6.QtGui import QBrush, QColor, QFont
    from estructo.desenho.fonte_romans import NOME_NA_TELA
    from estructo_ui.desenho2d.texto_romans import TextoCad
    t = TextoCad(texto)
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


def _povoar(cena, centrar=False):
    itens = []
    k = 0
    for texto in TEXTOS:
        for cor in ("#000000", "#3A6EA5"):
            for giro in (0.0, 90.0, 33.0):
                t = _texto(texto, cor, None if k % 5 else (0.35, 2.5), centrar and k % 2 == 0)
                t.setPos(1.3 * (k % 6), 0.9 * (k // 6))
                t.setRotation(giro)
                cena.addItem(t)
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
        saida.append(_foto(vista))      # a 2ª já pelo atalho
    return saida


@pytest.mark.parametrize("centrar", [False, True])
def test_pintura_rapida_igual_as_conferencias(qtbot, monkeypatch, centrar):
    from estructo_ui.desenho2d import texto_romans as tr
    monkeypatch.setattr(tr, "TEXTO_RAPIDO", False)
    v1 = _vista(qtbot)
    _povoar(v1.canvas.scene(), centrar)
    antes = _fotos(v1, qtbot)
    assert all(t._rapida is None for t in v1.canvas.scene().items() if isinstance(t, tr.TextoCad))
    monkeypatch.setattr(tr, "TEXTO_RAPIDO", True)
    v2 = _vista(qtbot)
    itens = _povoar(v2.canvas.scene(), centrar)
    depois = _fotos(v2, qtbot)
    assert depois == antes
    rapidos = [t for t in itens if t._rapida is not None]
    assert rapidos and all(t.espessura_papel is None for t in rapidos)       # caneta larga: sempre pelas conferências
    assert len(set(antes)) > 2                                              # as fotos têm o desenho


def test_mudanca_esquece_o_atalho(qtbot, monkeypatch):
    from PySide6.QtGui import QBrush, QColor, QFont
    from estructo.desenho.fonte_romans import NOME_NA_TELA
    from estructo_ui.desenho2d import texto_romans as tr
    v = _vista(qtbot)
    t = _texto("L1")
    v.canvas.scene().addItem(t)
    v.enquadrar()
    _foto(v)
    assert t._rapida is not None
    fonte = QFont(NOME_NA_TELA)
    fonte.setPointSizeF(0.25)
    mudancas = [lambda: t.setText("L1234\nX"), lambda: t.setBrush(QBrush(QColor("#C03030"))), lambda: t.setFont(fonte),
                lambda: setattr(t, "centrar_linhas", True), lambda: setattr(t, "espessura_papel", (0.35, 2.5)),
                lambda: setattr(t, "espessura_papel", None)]
    for k, mudar in enumerate(mudancas):
        _foto(v)
        mudar()
        assert t._rapida is None, k
        _foto(v)
        rapida = _foto(v)                   # a 2ª pintura depois da mudança: pelo atalho refeito
        monkeypatch.setattr(tr, "TEXTO_RAPIDO", False)
        conferida = _foto(v)                # a mesma vista pelas conferências
        monkeypatch.setattr(tr, "TEXTO_RAPIDO", True)
        assert rapida == conferida, k


def test_fora_da_tela_sem_atalho(qtbot, monkeypatch):
    """Item com o atalho pronto, pintado fora da pintura da tela (imagem própria, com e sem suavização): passa pelas
    conferências (o tuple da pintura é lido a cada vez) e dá a imagem de um item novo."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QStyleOptionGraphicsItem
    from estructo_ui.desenho2d import texto_romans as tr
    v = _vista(qtbot)
    t = _texto("V403 (19x60)")
    v.canvas.scene().addItem(t)
    v.enquadrar()
    _foto(v)
    assert t._rapida is not None and not tr._TELA[0]       # desarmado fora da pintura da vista
    lidas = []
    original = tr.TextoCad._da_pintura
    monkeypatch.setattr(tr.TextoCad, "_da_pintura", lambda self: lidas.append(self) or original(self))

    def imagem(item, suave):
        img = QImage(400, 200, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.white)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, suave)
        p.translate(20.3, 100.7)
        p.scale(60.0, 60.0)
        item.paint(p, QStyleOptionGraphicsItem(), None)
        p.end()
        return bytes(img.constBits())

    for suave in (False, True):
        lidas.clear()
        assert imagem(t, suave) == imagem(_texto("V403 (19x60)"), suave)
        assert t in lidas, suave                            # pelas conferências, não pelo atalho


@pytest.mark.parametrize("suave", [True, False])
def test_vista_so_arma_suavizada_e_sem_opengl(qtbot, monkeypatch, suave):
    """A vista arma a pintura rápida só quando suaviza (a de documento pode desligar) e não pinta pela placa."""
    from PySide6.QtGui import QPainter
    from estructo_ui.desenho2d import vista as vista2d
    armados = []
    monkeypatch.setattr(vista2d, "armar_pintura_da_tela", lambda armar: armados.append(armar))
    v = _vista(qtbot)
    v.canvas.setRenderHint(QPainter.RenderHint.Antialiasing, suave)
    _foto(v)
    assert armados and armados[-1] is False                 # desarma no fim
    assert set(armados[0::2]) == {suave}                    # cada pintura arma conforme a suavização
