"""EM.6 (11/12/2026): na aba da folha, cada bloco da planta (as cubetas da laje nervurada) é desenhado uma vez e as
demais inserções iguais copiam os itens do Qt deslocados, em vez de o ezdxf explodir cada INSERT.

Oráculo: o próprio `ezdxf.addons.drawing.Frontend`, sem atalho, explodindo cada inserção. O desenho de um DXF com
blocos (contorno com arco, hachura cheia, texto, cor BYBLOCK; inserções com giro, cor e atributo diferentes) tem de
sair com os mesmos itens (tipo, caneta, pincel e geometria até 1e-6 mm) e a mesma imagem, pixel a pixel.

Tracejado (a cubeta interna da OBRA-7) e hachura com padrão: o ezdxf corta os traços nas coordenadas já transformadas,
e o arredondamento muda com a posição: em algumas inserções sobra um traço de comprimento nulo (um ponto de 1 px) ou a
ponta de um traço anda décimos de mm. A cópia repete o desenho da primeira inserção. Medido na OBRA-7 (14 plantas de
fôrmas): 2 itens tracejados do Térreo com a ponta 0,15 mm diferente (0,003 mm no papel a 1:50), imagens iguais pixel a
pixel; a prancha (DXF e PDF) não passa por aqui. O teste do tracejado confere os mesmos traços até 0,5 mm, fora os
pontos isolados.
"""
from __future__ import annotations

import pytest


def _dxf(tracejado: bool = False):
    import ezdxf
    doc = ezdxf.new("R2018", setup=True)
    doc.linetypes.add("TRACO5", pattern=[10.0, 5.0, -5.0], description="5 cheio, 5 vazio")
    bloco = doc.blocks.new("CUBETA")
    bloco.add_lwpolyline([(0, 0, 0), (400, 0, 0.4), (400, 400, 0), (0, 400, 0)], format="xyb", close=True,
                         dxfattribs={"layer": "CONTORNO"})
    bloco.add_lwpolyline([(50, 50), (350, 50), (350, 350), (50, 350)], close=True,
                         dxfattribs={"layer": "INTERNO", "color": 0,                                 # BYBLOCK
                                     "linetype": "TRACO5" if tracejado else "CONTINUOUS"})
    hachura = bloco.add_hatch(color=0)
    if tracejado:
        hachura.set_pattern_fill("ANSI31", scale=10)
    hachura.paths.add_polyline_path([(100, 100), (300, 100), (300, 300), (100, 300)])
    bloco.add_text("C", height=40, dxfattribs={"insert": (180, 180)})
    bloco.add_line((0, 0), (400, 400), dxfattribs={"color": 0})
    msp = doc.modelspace()
    for i in range(6):
        for j in range(4):
            msp.add_blockref("CUBETA", (i * 530.0 + 0.123, j * 610.0 - 7.7), dxfattribs={"rotation": -88.15})
    msp.add_blockref("CUBETA", (-900, 0), dxfattribs={"rotation": 30.0})
    msp.add_blockref("CUBETA", (-900, 900), dxfattribs={"rotation": -88.15, "color": 1})
    msp.add_blockref("CUBETA", (-900, 1800), dxfattribs={"rotation": -88.15, "color": 1})
    com_atributo = msp.add_blockref("CUBETA", (-900, 2700), dxfattribs={"rotation": -88.15})
    com_atributo.add_attrib("TAG", "X1", (-900, 2700))
    msp.add_line((-1000, -1000), (3000, 3000), dxfattribs={"linetype": "TRACO5"})
    return doc


class _Doc:
    id, revisao, objetos, aplicacao = "d", 0, (), {}


def _grupo(monkeypatch, sem_atalho: bool, tracejado: bool = False):
    from ezdxf.addons.drawing import Frontend

    from estructo_ui.folha import desenho_vista as dv
    doc = _dxf(tracejado)
    monkeypatch.setattr(dv, "dxf_da_vista", lambda *a, **k: doc)
    if sem_atalho:
        monkeypatch.setattr(dv, "_frontend_de_blocos", lambda: Frontend)
    return dv.grupo_do_documento(_Doc())


def _assinatura(item):
    from PySide6.QtWidgets import (
        QGraphicsLineItem,
        QGraphicsPathItem,
        QGraphicsPolygonItem,
    )
    if isinstance(item, QGraphicsPathItem):
        forma = [(e.x, e.y, e.type.value) for e in (item.path().elementAt(k) for k in range(item.path().elementCount()))]
    elif isinstance(item, QGraphicsPolygonItem):
        forma = [(p.x(), p.y()) for p in item.polygon()]
    elif isinstance(item, QGraphicsLineItem):
        ln = item.line()
        forma = [(ln.x1(), ln.y1()), (ln.x2(), ln.y2())]
    else:
        forma = [(item.boundingRect().x(), item.boundingRect().y())]
    pincel = item.brush() if hasattr(item, "brush") else None
    return (type(item).__name__, item.pen().color().name(), item.pen().widthF(), item.pen().isCosmetic(),
            None if pincel is None else (pincel.style(), pincel.color().name())), forma


def _imagem(grupo):
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QGraphicsScene
    cena = QGraphicsScene()
    cena.addItem(grupo)
    caixa = grupo.sceneBoundingRect()
    imagem = QImage(1600, int(1600 * caixa.height() / caixa.width()), QImage.Format.Format_ARGB32)
    imagem.fill(QColor("white"))
    pintor = QPainter(imagem)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    cena.render(pintor, QRectF(0, 0, imagem.width(), imagem.height()), caixa)
    pintor.end()
    cena.removeItem(grupo)
    return imagem


def test_blocos_desenhados_uma_vez_saem_iguais_ao_ezdxf(qapp, monkeypatch):
    oraculo = _grupo(monkeypatch, sem_atalho=True)
    monkeypatch.undo()
    atalho = _grupo(monkeypatch, sem_atalho=False)
    a, b = oraculo.childItems(), atalho.childItems()
    assert len(a) == len(b) > 28 * 3
    for x, y in zip(a, b):
        (tx, fx), (ty, fy) = _assinatura(x), _assinatura(y)
        assert tx == ty
        assert len(fx) == len(fy)
        for p, q in zip(fx, fy):
            assert p[:2] == pytest.approx(q[:2], abs=1e-6)
            assert p[2:] == q[2:]
    assert _imagem(oraculo) == _imagem(atalho)


def test_tracejado_copiado_tem_os_mesmos_traços(qapp, monkeypatch):
    oraculo = _grupo(monkeypatch, sem_atalho=True, tracejado=True)
    monkeypatch.undo()
    atalho = _grupo(monkeypatch, sem_atalho=False, tracejado=True)
    a = [i for i in oraculo.childItems() if type(i).__name__ != "_Point"]
    b = [i for i in atalho.childItems() if type(i).__name__ != "_Point"]
    assert len(a) == len(b) > 28 * 3
    for x, y in zip(a, b):
        assert _assinatura(x)[0] == _assinatura(y)[0]
        rx, ry = x.boundingRect(), y.boundingRect()
        assert (rx.x(), rx.y(), rx.width(), rx.height()) == pytest.approx((ry.x(), ry.y(), ry.width(), ry.height()),
                                                                          abs=0.5)


def test_inserções_iguais_não_exploram_o_bloco_de_novo(qapp, monkeypatch):
    """Das 24 inserções iguais (mesmo giro, mesmas propriedades), só a primeira passa pelo `virtual_entities`."""
    from ezdxf.entities import Insert
    chamadas = []
    original = Insert.virtual_entities

    def contar(self, *a, **k):
        chamadas.append((self.dxf.rotation, self.dxf.color, len(self.attribs)))
        return original(self, *a, **k)
    monkeypatch.setattr(Insert, "virtual_entities", contar)
    _grupo(monkeypatch, sem_atalho=False)
    # 1 do grupo de 24, 1 com giro de 30°, 1 das duas vermelhas, 1 com atributo (sempre pelo ezdxf)
    assert len(chamadas) == 4
