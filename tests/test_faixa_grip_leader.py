"""Pedido do Eng. Rodrigo (23/11/2026) no editor de armaduras: «o grip da cota move a leader também; a cota da faixa de
estribos só se desloca no alinhamento em que ela está distribuída».

Oráculo feito à mão (escala 1:50 do documento padrão, 1 mm de papel = 0,05 m):
- faixa horizontal de (0; 2) a (4; 2), forma do estribo embaixo; o grip da ponta direita (índice n + 1) arrastado para
  (5; 2,7) vai para (5; 2): a projeção no alinhamento da faixa (y = 2 fica);
- o traço de chamada da ponta direita, vertical de (4; 1,8) a (4; 2,2), passa pela ponta: anda 1,0 em x,
  (5; 1,8)–(5; 2,2); o da ponta esquerda, em x = 0, fica; uma linha vertical que não passa pela ponta (x = 4,5) fica;
- o texto da faixa centrado no meio (2; 2,15) passa a centrado em (2,5; 2,15)."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro
from estructo.modelo.elementos import DesenhoPlanta


def _doc():
    from estructo.desenho.fonte_romans import largura_do_texto
    estribo = Ferro(pontos=[(0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4)], fechada=True, bitola=5, aco="60A", uso="estribo",
                    marca=8, tipo="estribo", faixa=[(0.0, 2.0), (4.0, 2.0), 0.2, 21])
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, ferro=estribo, id="E")])
    doc.escala = 50
    w = largura_do_texto("N8 C/20", 2.5) * doc.escala / 1000.0
    doc.objetos += [
        dd.ObjetoDesenho(1, primitiva=Primitiva("Linha", [(4.0, 1.8), (4.0, 2.2)]), id="LD"),
        dd.ObjetoDesenho(1, primitiva=Primitiva("Linha", [(0.0, 1.8), (0.0, 2.2)]), id="LE"),
        dd.ObjetoDesenho(1, primitiva=Primitiva("Linha", [(4.5, 1.8), (4.5, 2.2)]), id="LX"),
        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(2.0 - w / 2, 2.15)], texto="N8 C/20",
                                                   altura_texto=2.5), id="T")]
    return doc, w


def test_grip_da_faixa_no_alinhamento_leva_a_chamada_e_o_texto():
    doc, w = _doc()
    n = len(doc.objetos[0].ferro.pontos)
    cd.aplicar(doc, cd.mover_vertice(doc, "E", n + 1, (5.0, 2.7), alinhado=True))
    o = {x.id: x for x in doc.objetos}
    fx = o["E"].ferro.faixa
    assert [*fx[0], *fx[1]] == pytest.approx([0.0, 2.0, 5.0, 2.0])
    assert [v for p in o["LD"].primitiva.pontos for v in p] == pytest.approx([5.0, 1.8, 5.0, 2.2])
    assert [v for p in o["LE"].primitiva.pontos for v in p] == pytest.approx([0.0, 1.8, 0.0, 2.2])
    assert [v for p in o["LX"].primitiva.pontos for v in p] == pytest.approx([4.5, 1.8, 4.5, 2.2])
    assert o["T"].anotacao.pontos[0][0] + w / 2 == pytest.approx(2.5)
    assert o["T"].anotacao.pontos[0][1] == pytest.approx(2.15)


def test_vista_mostra_a_chamada_da_faixa_no_arrasto(qtbot):
    from PySide6.QtCore import QPointF
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc, _w = _doc()
    vista = VistaDocumento(doc)
    qtbot.addWidget(vista)
    vista.grips_alinhados = True
    n = len(doc.objetos[0].ferro.pontos)
    vista._arrasto_vertice = ("E", n + 1, QPointF(0, 0))
    vista.ponto_do_cursor = lambda pos: ((5.0, 2.7), None)
    vista._mostrar_arrasto(QPointF(100, 100))
    assert len(vista._itens_previa) == 3                  # o estribo, o traço da ponta e o texto
    vista._limpar_previa()


def test_ferro_esticado_sobre_outro_vai_para_a_fila_de_fora():
    """Pedido de 23/11/2026: «arrastar um ferro sobre o alinhamento de outros deve rearranjar a posição dele na
    vertical». Oráculo à mão, escala 1:50: fila = 9 mm de papel = 0,45 m. Negativos (acima do topo y = 0): N1 de 0 a 2
    e N3 de 3 a 6 em y = 1,0; N5 de 3 a 6 em y = 1,45 (a fila de fora já ocupada). N1 esticado até 4 cruza N3 e vai
    para y = 1,45; ali cruza N5 e vai para y = 1,90. O texto de N1 centrado em (1; 0,8) vai para (2; 1,7).
    Positivo (abaixo do topo): P1 de 0 a 2 e P2 de 3 a 6 em y = −1; P1 esticado até 4 desce para −1,45."""
    from estructo.desenho.fonte_romans import largura_do_texto
    doc = dd.DocumentoDesenho(objetos=[
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 1.0), (2.0, 1.0)], marca=1), id="N1"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(3.0, 1.0), (6.0, 1.0)], marca=3), id="N3"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(3.0, 1.45), (6.0, 1.45)], marca=5), id="N5"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, -1.0), (2.0, -1.0)], marca=6), id="P1"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(3.0, -1.0), (6.0, -1.0)], marca=7), id="P2")])
    doc.aplicacao = {"elevacao_topo": 0.0}
    doc.escala = 50
    w = largura_do_texto("2 N1 ø 10", 2.5) * doc.escala / 1000.0
    doc.objetos.append(dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(1.0 - w / 2, 0.8)],
                                                                  texto="2 N1 ø 10", altura_texto=2.5), id="T"))
    cd.aplicar(doc, cd.mover_vertice(doc, "N1", 1, (4.0, 1.0), alinhado=True))
    o = {x.id: x for x in doc.objetos}
    assert [v for p in o["N1"].ferro.pontos for v in p] == pytest.approx([0.0, 1.9, 4.0, 1.9])
    assert (o["T"].anotacao.pontos[0][0] + w / 2, o["T"].anotacao.pontos[0][1]) == pytest.approx((2.0, 1.7))
    cd.aplicar(doc, cd.mover_vertice(doc, "P1", 1, (4.0, -1.0), alinhado=True))
    o = {x.id: x for x in doc.objetos}
    assert [v for p in o["P1"].ferro.pontos for v in p] == pytest.approx([0.0, -1.45, 4.0, -1.45])
    cd.aplicar(doc, cd.mover_vertice(doc, "N3", 1, (7.0, 1.0), alinhado=True))     # fila livre: fica
    o = {x.id: x for x in doc.objetos}
    assert [v for p in o["N3"].ferro.pontos for v in p] == pytest.approx([3.0, 1.0, 7.0, 1.0])
