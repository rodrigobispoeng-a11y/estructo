"""Pedidos do Eng. Rodrigo (23/11/2026) no editor de armaduras: «inclusive o texto é selecionável como um bloco inteiro»;
«crie a pré seleção igual ao modelador»; «brilho de seleção para os ferros e caixa pontilhada de seleção para textos».

Oráculo feito à mão, escala 1:50 (1 mm de papel = 0,05 m), altura dos textos 2,5 mm = 0,125 m:
- «2» em x = 1,00 e «N1» logo depois, com vão de 2 mm (0,10 m) na mesma base y = 1,00: mesma linha (vão ≤ 5 mm);
- «C=154» na base y = 0,85, a 0,15 m (≤ 1,6 × 0,125 = 0,20 m) e se sobrepondo em x: linha empilhada, mesmo bloco;
- «N9» na mesma base, mas a 30 mm (1,50 m) de distância: outro bloco; «X» em y = 0,40 (0,60 m abaixo): outro bloco."""
from __future__ import annotations

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo.elementos import DesenhoPlanta


def _texto(ident, x, y, t):
    return dd.ObjetoDesenho(229, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(x, y)], texto=t, altura_texto=2.5),
                            id=ident)


def _doc():
    mm = 0.05
    x2 = 1.0 + largura_do_texto("2", 2.5) * mm + 2 * mm
    doc = dd.DocumentoDesenho(objetos=[
        dd.ObjetoDesenho(229, ferro=Ferro(pontos=[(0.0, 0.5), (4.0, 0.5)], marca=1), id="F"),
        _texto("A", 1.0, 1.0, "2"), _texto("B", x2, 1.0, "N1"), _texto("C", 1.0, 0.85, "C=154"),
        _texto("D", x2 + 1.5 + largura_do_texto("N1", 2.5) * mm, 1.0, "N9"), _texto("E", 1.0, 0.40, "X")])
    doc.escala = 50
    doc.niveis.append(dd.NivelDesenho(229, "Textos de armação"))
    return doc


def test_texto_do_ferro_e_um_bloco():
    doc = _doc()
    assert sorted(cd.bloco_do_texto(doc, "B")) == ["A", "B", "C"]
    assert cd.bloco_do_texto(doc, "D") == ["D"]
    assert cd.bloco_do_texto(doc, "E") == ["E"]
    assert cd.bloco_do_texto(doc, "F") == ["F"]                 # o ferro não é texto


def test_pre_selecao_e_marca_da_selecao(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor
    from estructo_ui.desenho2d.documento_vista import COR_SELECAO, VistaDocumento
    doc = _doc()
    vista = VistaDocumento()
    qtbot.addWidget(vista)
    vista.so_armaduras = True
    vista.abrir(doc)
    vista.pre_selecionar("F")                                 # ferro sob o cursor: traço largo por trás
    assert len(vista.marcas_pre) == 1
    assert vista.marcas_pre[0].pen().widthF() == vista.LARGURA_BRILHO_PX
    vista.pre_selecionar("A")                                 # texto: um quadro pontilhado no bloco inteiro
    assert vista.pre_selecionado == ("A", "B", "C")
    quadro = vista.marcas_pre[0]
    assert quadro.pen().style() == Qt.PenStyle.DotLine
    r = quadro.path().boundingRect()
    for k in "ABC":
        assert r.contains(vista.itens[k].mapRectToScene(vista.itens[k].boundingRect()
                                                         | vista.itens[k].childrenBoundingRect()))
    vista.selecionar(["B"])                                   # o clique leva o bloco; a pré-seleção some
    assert sorted(vista.selecionados) == ["A", "B", "C"]
    assert vista.marcas_pre == []
    assert len(vista.marcas_selecao) == 1 and vista.marcas_selecao[0].pen().style() == Qt.PenStyle.DotLine
    vista.selecionar(["F"])                                   # ferro selecionado: brilho, e guarda a cor do nível
    assert len(vista.marcas_selecao) == 1
    assert vista.marcas_selecao[0].pen().widthF() == vista.LARGURA_BRILHO_PX
    assert vista.itens["F"].pen().color() != QColor(COR_SELECAO)
    vista.pre_selecionar("F")                                 # já selecionado: sem pré-seleção
    assert vista.marcas_pre == []
    vista.selecionar([])
    assert vista.marcas_selecao == []


def test_linhas_nitidas_sem_suavizacao(qtbot):
    """Pedido de 23/11/2026 12h40 («linhas muito nítidas, como no TQS»): o editor e a prévia desenham o traço sem
    suavização; os textos seguem suavizados."""
    from PySide6.QtGui import QPainter
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    vista = VistaDocumento(_doc())
    qtbot.addWidget(vista)
    dicas = vista.canvas.renderHints()
    assert not dicas & QPainter.RenderHint.Antialiasing and dicas & QPainter.RenderHint.TextAntialiasing
    vista.suavizar_linhas(True)
    assert vista.canvas.renderHints() & QPainter.RenderHint.Antialiasing
