"""Pedidos do Eng. Rodrigo (21/11/2026): eixos pelos pilares existentes, com configuração prévia (distância máxima
150 cm para criar um eixo novo) e cotagem entre eixos e acumulada. Oráculos à mão."""
import math

import pytest

from estructo.desenho import cotas_eixos as ce
from estructo.geometria import malha_eixos as me
from estructo.modelo import Eixo


def test_pilar_a_ate_150_cm_fica_no_mesmo_eixo():
    """Centros x = 0; 0; 1,2; 5,0; 5,0; 6,8 (y = 0, 4, 0, 0, 4, 4). Distância máxima 1,5 m: {0; 0; 1,2} → eixo em 0
    (dois pilares em 0); {5; 5} → 5; 6,8 − 5 = 1,8 > 1,5 → eixo novo em 6,8. Em y: 0 e 4. Origem (0; 0);
    espaçamentos X = 5,0 e 1,8; Y = 4,0."""
    pts = [(0.0, 0.0), (0.0, 4.0), (1.2, 0.0), (5.0, 0.0), (5.0, 4.0), (6.8, 4.0)]
    origem, ex, ey = me.malha_pelos_pontos(pts, 1.5)
    assert origem == pytest.approx((0.0, 0.0))
    assert ex == pytest.approx([5.0, 1.8]) and ey == pytest.approx([4.0])


def test_eixo_no_alinhamento_com_mais_pilares():
    """x = 0,3 (um pilar) e 0,5 (dois): grupo {0,3; 0,5; 0,5} → eixo em 0,5."""
    origem, ex, _ = me.malha_pelos_pontos([(0.3, 0.0), (0.5, 3.0), (0.5, 6.0)], 1.5)
    assert origem[0] == pytest.approx(0.5) and ex == []


def test_sistema_girado_90_graus():
    """Ângulo 90°: u = y, v = −x. Pilares (0;0), (0;5), (−4;0): u ∈ {0; 5}, v ∈ {0; 4}. Origem local (0; 0) volta a
    (0; 0); espaçamentos X = 5, Y = 4."""
    origem, ex, ey = me.malha_pelos_pontos([(0.0, 0.0), (0.0, 5.0), (-4.0, 0.0)], 1.5, math.pi / 2)
    assert origem == pytest.approx((0.0, 0.0)) and ex == pytest.approx([5.0]) and ey == pytest.approx([4.0])


def test_sem_pilares_recusa():
    with pytest.raises(ValueError):
        me.malha_pelos_pontos([])


def _eixos():
    """Verticais 1, 2, 3 em x = 0; 5; 9,5, de y = −1 a 7; horizontais A, B em y = 0; 6, de x = −1 a 10,5."""
    v = [Eixo(n, pontos=[(x, -1.0), (x, 7.0)], orientacao="Vertical") for n, x in (("1", 0.0), ("2", 5.0), ("3", 9.5))]
    h = [Eixo(n, pontos=[(-1.0, y), (10.5, y)], orientacao="Horizontal") for n, y in (("A", 0.0), ("B", 6.0))]
    return v + h


def test_cotas_entre_eixos_e_acumuladas():
    """1:50 (0,05 m/mm), afastamento e passo de 6 mm = 0,30 m. Verticais: cadeia 1–2 e 2–3 em y = −1 + 0,30 = −0,70;
    acumulada 1–3 (9,5 m) em −0,40 (a 1–2 já está na cadeia). Horizontais: cadeia A–B em x = −0,70; sem acumulada."""
    cotas = ce.cotas_dos_eixos(_eixos(), metros_por_mm=0.05)
    hor = [c for c in cotas if c.orientacao == "horizontal"]
    assert [(c.pontos[0][0], c.pontos[1][0], c.acumulada) for c in hor] == [(0.0, 5.0, False), (5.0, 9.5, False),
                                                                           (0.0, 9.5, True)]
    assert [c.pontos[2][1] for c in hor] == pytest.approx([-0.70, -0.70, -0.40])
    ver = [c for c in cotas if c.orientacao == "vertical"]
    assert len(ver) == 1 and ver[0].pontos[2][0] == pytest.approx(-0.70) and not ver[0].acumulada
    assert all(a.endswith("|n2x0") for c in cotas for a in c.ancoras)


def test_so_acumulada():
    """Sem a cadeia: 1–2 (5 m) em −0,70 e 1–3 (9,5 m) em −0,40."""
    hor = [c for c in ce.cotas_dos_eixos(_eixos(), cadeia=False, metros_por_mm=0.05) if c.orientacao == "horizontal"]
    assert [(c.pontos[1][0], round(c.pontos[2][1], 6)) for c in hor] == [(5.0, -0.70), (9.5, -0.40)]


def test_comando_cria_eixos_e_cotas_e_um_ctrl_z_desfaz(qtbot):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    ed.eixos = []
    n_des = len(tipo.desenhos)
    janela.perguntar_eixos_pelos_pilares = lambda n: {"primeiro_x": "1", "primeiro_y": "A", "distancia_maxima": 1.5,
                                                      "extensao": 1.0, "angulo": 0.0, "cadeia": True,
                                                      "acumulada": True, "todo_edificio": False}
    assert janela.registro.executar("desenho.eixos_pilares") is not False
    assert len(ed.eixos) >= 2 and len({x.grupo for x in ed.eixos}) == 2
    cotas = [d for d in tipo.desenhos[n_des:] if d.tipo == "Cota linear"]
    assert cotas and all(d.ancoras for d in cotas)
    janela.pilha_desfazer.undo()
    assert ed.eixos == [] and len(tipo.desenhos) == n_des


def test_janela_padrao_150_cm(qtbot):
    from estructo_ui.janelas.eixos_pilares import JanelaEixosPelosPilares
    j = JanelaEixosPelosPilares(12)
    qtbot.addWidget(j)
    p = j.pedido()
    assert p["distancia_maxima"] == pytest.approx(1.5) and p["cadeia"] and p["acumulada"] and not p["todo_edificio"]
