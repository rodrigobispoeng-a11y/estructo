"""Pedido de 10/11/2026: a seta da linha de chamada é vazada e a linha fica sob a primeira linha do título."""
import pytest
from PySide6.QtCore import QPointF, Qt

from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def test_seta_vazada_e_linha_sob_o_titulo(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    pilar = ed.pilares[0]                                    # P1 em (0; 0)
    janela._executar_dominio(__import__("estructo.modelo.comandos", fromlist=["alterar"]).alterar(
        ed, pilar.id, deslocamento_titulo=(-1.5, -1.0)))     # título longe, fora do edifício
    (linha,) = [i for i in planta.cena.items() if i.data(1) == "chamada" and i.data(2) == pilar.id]
    (seta,) = linha.childItems()
    assert seta.brush().style() == Qt.BrushStyle.NoBrush
    titulo = planta.rotulos[pilar.id]
    r = titulo.boundingRect()                               # só a primeira linha (o nome; a seção é filha)
    a = titulo.mapToScene(QPointF(r.left(), r.bottom()))
    b = titulo.mapToScene(QPointF(r.right(), r.bottom()))
    assert a.y() == pytest.approx(b.y())                    # título do pilar na horizontal: sublinhado horizontal
    caminho = linha.path()
    pontos = [(caminho.elementAt(k).x, caminho.elementAt(k).y) for k in range(caminho.elementCount())]
    assert pytest.approx((a.x(), a.y())) in pontos and pytest.approx((b.x(), b.y())) in pontos
    # a chamada sai da ponta do sublinhado mais perto do pilar: a da direita (o pilar fica à direita e acima)
    assert pontos[0] == pytest.approx((b.x(), b.y()))
