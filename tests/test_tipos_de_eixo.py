"""Pedido do Eng. Rodrigo de 11/11/2026 09h04: três tipos de eixo (horizontal, vertical e inclinado). O grip das pontas
dos eixos horizontal e vertical anda só na direção do eixo; o do inclinado é livre."""
import pytest

from estructo.modelo import Eixo
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from tests.test_cortes_edicao import _janela


def test_orientacao_gravada_e_pelos_pontos():
    """Oráculo manual: (0;0)-(5;0) é horizontal, (2;0)-(2;7) é vertical, (0;0)-(3;4) é inclinado. Gravado "Horizontal"
    com pontos inclinados (o eixo foi girado) vale o que os pontos dizem; "Inclinado" gravado vale sempre."""
    assert el.orientacao_do_eixo(Eixo("1", pontos=[(0.0, 0.0), (5.0, 0.0)])) == "Horizontal"
    assert el.orientacao_do_eixo(Eixo("1", pontos=[(2.0, 0.0), (2.0, 7.0)])) == "Vertical"
    assert el.orientacao_do_eixo(Eixo("1", pontos=[(0.0, 0.0), (3.0, 4.0)])) == "Inclinado"
    assert el.orientacao_do_eixo(Eixo("1", pontos=[(0.0, 0.0), (3.0, 4.0)], orientacao="Horizontal")) == "Inclinado"
    assert el.orientacao_do_eixo(Eixo("1", pontos=[(0.0, 0.0), (5.0, 0.0)], orientacao="Inclinado")) == "Inclinado"


def test_grip_do_eixo_restrito_pela_orientacao():
    """Ponta 1 levada a (8;3): no horizontal (0;0)-(5;0) vai a (8;0); no vertical (2;0)-(2;7), a ponta 1 levada a (8;9)
    vai a (2;9); no inclinado (0;0)-(3;4), a (8;3) mesmo."""
    h = Eixo("1", pontos=[(0.0, 0.0), (5.0, 0.0)], orientacao="Horizontal")
    v = Eixo("2", pontos=[(2.0, 0.0), (2.0, 7.0)], orientacao="Vertical")
    i = Eixo("3", pontos=[(0.0, 0.0), (3.0, 4.0)], orientacao="Inclinado")
    assert cm.ponto_do_grip_do_eixo(h, 1, (8.0, 3.0)) == (8.0, 0.0)
    assert cm.ponto_do_grip_do_eixo(v, 1, (8.0, 9.0)) == (2.0, 9.0)
    assert cm.ponto_do_grip_do_eixo(i, 1, (8.0, 3.0)) == (8.0, 3.0)


def test_eixo_horizontal_na_planta_e_grip_pelo_comando(qtbot):
    """Eixo horizontal por dois cliques, (1;20) e (6;21,3): o fim fica em (6;20). O grip da ponta levado a (9;25) pelo
    comando de domínio fica em (9;20); Ctrl+Z volta a (6;20). Eixo vertical: (30;1) e (31;8) → (30;8)."""
    janela, planta, ed, tipo = _janela(qtbot)
    n = len(ed.eixos)
    janela.iniciar_anotacao("eixo_horizontal")
    planta.ponto_escolhido((1.0, 20.0))
    planta.ponto_escolhido((6.0, 21.3))
    assert len(ed.eixos) == n + 1
    novo = ed.eixos[-1]
    assert novo.orientacao == "Horizontal" and novo.pontos == [(1.0, 20.0), (6.0, 20.0)]
    assert planta.comando is None                                    # concluído: volta ao Selecionar
    assert janela._executar_dominio(cm.mover_vertice(ed, novo.id, 1, (9.0, 25.0)))
    assert novo.pontos[1] == pytest.approx((9.0, 20.0))
    janela.pilha_desfazer.undo()
    assert novo.pontos[1] == pytest.approx((6.0, 20.0))
    janela.iniciar_anotacao("eixo_vertical")
    planta.ponto_escolhido((30.0, 1.0))
    planta.ponto_escolhido((31.0, 8.0))
    assert ed.eixos[-1].orientacao == "Vertical" and ed.eixos[-1].pontos == [(30.0, 1.0), (30.0, 8.0)]
    assert planta._restringir_grip(ed.eixos[-1].id, 0, (35.0, -2.0)) == (30.0, -2.0)   # a prévia do grip também


def test_botoes_dos_tres_eixos(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    for acao in ("desenho.eixo_horizontal", "desenho.eixo_vertical", "desenho.eixo"):
        assert janela.registro.implementado(acao)
