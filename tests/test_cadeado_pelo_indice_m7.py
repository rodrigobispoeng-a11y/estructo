"""M7: o clique procura o cadeado das cotas só nos itens perto do pixel (índice da cena), não nos milhares do
pavimento. Oráculo: a varredura de todos os itens da cena (o código de antes, copiado aqui), pixel a pixel em volta
de cadeados vizinhos."""
import math

from PySide6.QtCore import QPoint


def cadeado_varrendo_tudo(planta, pos) -> str:
    cena = planta.canvas.mapToScene(QPoint(round(pos.x()), round(pos.y())))
    folga = 3.0 / max(planta.canvas.transform().m11(), 1e-12)
    melhor, dmin = "", None
    for item in planta.cena.items():
        if item.data(5) == "cadeado" and item.isVisible():
            caixa = item.mapRectToScene(item.path().boundingRect())
            if caixa.adjusted(-folga, -folga, folga, folga).contains(cena):
                d = math.dist((caixa.center().x(), caixa.center().y()), (cena.x(), cena.y()))
                if dmin is None or d < dmin:
                    melhor, dmin = item.data(2), d
    return melhor


def test_cadeado_pelo_indice_igual_a_varrer_a_cena(qtbot):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(True)
    for dy in (0.0, -0.15, -0.3):                       # três cotas empilhadas: cadeados vizinhos
        janela.registro.executar("desenho.cota_linear")
        for q in ((-0.1, -0.2 + dy), (0.1, -0.2 + dy), (0.0, -0.8 + dy)):
            planta.ponto_escolhido(q)
    cadeados = [i for i in planta.cena.items() if i.data(5) == "cadeado"]
    assert len(cadeados) == 3
    achados = set()
    for item in cadeados:
        c = planta.canvas.mapFromScene(item.mapRectToScene(item.path().boundingRect()).center())
        for dx in range(-14, 15, 2):
            for dy in range(-14, 15, 2):
                pos = QPoint(c.x() + dx, c.y() + dy)
                esperado = cadeado_varrendo_tudo(planta, pos)
                assert planta.cadeado_em(pos) == esperado, (dx, dy)
                achados.add(esperado)
    assert len(achados - {""}) == 3 and "" in achados     # pegou os três e também pixels fora de todos
