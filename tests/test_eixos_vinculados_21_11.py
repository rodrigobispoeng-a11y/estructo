"""Pedido do Eng. Rodrigo (21/11/2026): eixos da mesma malha estão vinculados; arrastar a ponta de um desloca a ponta
do mesmo lado dos demais pelo mesmo vetor. Eixo inserido sozinho (sem grupo) anda sozinho. Oráculos à mão."""
import pytest

from estructo.modelo import Eixo
from estructo.modelo import comandos as cm
from tools.exemplo_3d import edificio_exemplo


def _edificio():
    ed = edificio_exemplo()
    # malha vertical: eixos 1, 2, 3 de y=0 a y=10 (o 2 desenhado ao contrário: de cima para baixo); o 4 é avulso
    ed.eixos = [Eixo("1", pontos=[(0.0, 0.0), (0.0, 10.0)], orientacao="Vertical", grupo="g"),
                Eixo("2", pontos=[(5.0, 10.0), (5.0, 0.0)], orientacao="Vertical", grupo="g"),
                Eixo("3", pontos=[(10.0, 0.0), (10.0, 10.0)], orientacao="Vertical", grupo="g"),
                Eixo("4", pontos=[(15.0, 0.0), (15.0, 10.0)], orientacao="Vertical")]
    return ed


def test_ponta_de_cima_do_eixo_3_sobe_2_m_e_leva_a_malha():
    """Ponta de cima do 3 de (10;10) a (10.3;12): só anda em y, Δ = (0;+2). As pontas de cima do 1 e do 2 vão a y=12;
    as de baixo ficam em 0; o 4 (avulso) não muda."""
    ed = _edificio()
    e1, e2, e3, e4 = ed.eixos
    dif = cm.mover_vertice(ed, e3.id, 1, (10.3, 12.0))
    cm.aplicar(ed, dif)
    assert e3.pontos == [(10.0, 0.0), (10.0, 12.0)]
    assert e1.pontos == [(0.0, 0.0), (0.0, 12.0)]
    assert e2.pontos == [(5.0, 12.0), (5.0, 0.0)]
    assert e4.pontos == [(15.0, 0.0), (15.0, 10.0)]


def test_ponta_de_baixo_desce_e_desfazer_volta():
    ed = _edificio()
    e1, e2, e3, _e4 = ed.eixos
    dif = cm.mover_vertice(ed, e1.id, 0, (0.0, -1.5))
    cm.aplicar(ed, dif)
    assert e1.pontos[0] == pytest.approx((0.0, -1.5))
    assert e2.pontos[1] == pytest.approx((5.0, -1.5)) and e3.pontos[0] == pytest.approx((10.0, -1.5))
    cm.aplicar(ed, dif.inversa())
    assert e2.pontos == [(5.0, 10.0), (5.0, 0.0)] and e3.pontos == [(10.0, 0.0), (10.0, 10.0)]


def test_eixo_avulso_anda_sozinho():
    ed = _edificio()
    e1, _e2, _e3, e4 = ed.eixos
    cm.aplicar(ed, cm.mover_vertice(ed, e4.id, 1, (15.0, 14.0)))
    assert e4.pontos == [(15.0, 0.0), (15.0, 14.0)] and e1.pontos == [(0.0, 0.0), (0.0, 10.0)]
