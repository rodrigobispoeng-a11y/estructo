"""Q.7: campo de tensões do bloco sólido (dados em `blocos.campo`) e a janela do bloco flexível (VTK fora da tela).

Oráculos:
1. Tensões principais de um tensor conhecido: σ = diag(−3, 1, 2) MPa girado de 30° em torno de z conserva os
   autovalores (−3, 1, 2): σ3 mostrado = 3 (compressão em módulo), σ1 = 2. von Mises de tração simples σx = 5 → 5.
2. Ordem dos vértices do hexaedro no VTK (0,1,2,3 no fundo no sentido anti-horário, 4..7 no topo): no elemento da
   origem, os vértices 0..3 têm z = 0 e o 2 é o oposto do 0 em x e y.
"""
import math

import numpy as np
import pytest

from estructo.fundacoes.blocos import campo as cp
from estructo.fundacoes.blocos import solido as so
from tests.test_blocos_solido import _bloco4
from estructo.fundacoes.blocos.contrato import Carregamento, Esforcos


def test_principais_e_von_mises():
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    T = R @ np.diag([-3.0, 1.0, 2.0]) @ R.T
    voigt = np.array([[T[0, 0], T[1, 1], T[2, 2], T[0, 1], T[1, 2], T[0, 2]]]) * 1000
    assert cp.valores(voigt, "σ3")[0] == pytest.approx(3.0)
    assert cp.valores(voigt, "σ1")[0] == pytest.approx(2.0)
    assert cp.valores(np.array([[5000.0, 0, 0, 0, 0, 0]]), "von Mises")[0] == pytest.approx(5.0)


@pytest.fixture(scope="module")
def resultado():
    return so.calcular(_bloco4(), Carregamento("c", {"P1": Esforcos(N=2000.0)}), passo=0.15)


def test_campo_montado(resultado):
    c = cp.montar(resultado)
    assert c.hexaedros.shape == (len(resultado.malha.elementos), 8)
    h0 = c.hexaedros[np.argmin(c.centros.sum(axis=1))]
    p = c.pontos[h0]
    assert np.allclose(p[:4, 2], 0.0) and np.all(p[4:, 2] > 0)
    assert p[2, 0] > p[0, 0] and p[2, 1] > p[0, 1]
    i, v = c.extremo("σ3")
    assert v == pytest.approx(c.valores("σ3").max()) and v > 0
    assert c.pontos[i, 2] > 0.4                          # compressão máxima no topo, junto ao pilar


def test_janela_bloco_flexivel_desenha(qtbot):
    from estructo_ui.blocos.campo_tensoes import JanelaBlocoFlexivel
    j = JanelaBlocoFlexivel(_bloco4(), Carregamento("c", {"P1": Esforcos(N=2000.0)}), passo=0.15)
    qtbot.addWidget(j)
    j.calcular()
    assert j.tab_reacoes.rowCount() == 5
    j.escolher("σ1", principais="σ1", corte=("x", 0.2), malha=True, deformada=5, apagar=2)
    assert j.secao.secao is not None and j.secao.secao.eixo == "x"
    img = j.vista.imagem(640, 480)
    assert img.width() == 640 and not img.isNull()
    cores = {img.pixel(x, y) for x in range(0, 640, 20) for y in range(0, 480, 20)}
    assert len(cores) > 20                               # desenhou o sólido colorido, não só o fundo
    assert j.tab_dim.rowCount() > 0


def test_deformada_sem_corpo_rigido():
    """Translação + giro pequeno puros somem; a flexão (u = x² em z) fica e não é zerada."""
    from estructo_ui.blocos.campo_tensoes import _sem_corpo_rigido
    rng = np.random.default_rng(1)
    p = rng.uniform(-1, 1, (200, 3))
    th = np.array([1e-3, -2e-3, 5e-4])
    u = np.array([0.01, -0.02, -0.003]) + np.cross(th, p)
    assert np.abs(_sem_corpo_rigido(p, u)).max() < 1e-12
    f = np.zeros_like(p)
    f[:, 2] = p[:, 0] ** 2
    assert np.abs(_sem_corpo_rigido(p, f)).max() > 0.1


def test_isolinhas_de_um_plano():
    """V = x numa grade 0..1: a curva V = 0,25 é a reta x = 0,25 (todos os segmentos com x = 0,25)."""
    xs = np.linspace(0, 1, 11)
    ys = np.linspace(0, 1, 6)
    V = np.tile(xs, (len(ys), 1))
    mp = cp.MapaPlanta("w", 0.0, xs, ys, V)
    segs = cp.isolinhas(mp, [0.25])[0.25]
    assert len(segs) == len(ys) - 1
    assert all(abs(a[0] - 0.25) < 1e-12 and abs(b[0] - 0.25) < 1e-12 for a, b in segs)


def test_mapa_e_distorcao_entre_pilares():
    """Bloco de 2 pilares do VF-04 com cargas diferentes (1500 e 1000 kN): β = |w1 − w2|/L, L = 3,60 m, e o mapa
    de w no fundo tem o maior recalque perto do pilar mais carregado."""
    import tests.test_blocos_flexivel as tf
    r = so.calcular(tf._b6(), Carregamento("c", {"P1": Esforcos(N=1500.0), "P2": Esforcos(N=1000.0)}))
    w = cp.recalque_pilares(r)
    assert w["P1"] > w["P2"] > 0
    d = cp.distorcoes(r)[0]
    assert d.distancia == pytest.approx(3.6)
    assert d.beta == pytest.approx((w["P1"] - w["P2"]) / 1000 / 3.6)
    mp = cp.mapa_planta(r, "w", "fundo")
    j, i = np.unravel_index(np.nanargmax(mp.valores), mp.valores.shape)
    assert mp.xs[i] < 0


def test_planta_desenha(qtbot):
    from estructo_ui.blocos.campo_tensoes import JanelaBlocoFlexivel
    j = JanelaBlocoFlexivel(_bloco4(), Carregamento("c", {"P1": Esforcos(N=2000.0)}), passo=0.15)
    qtbot.addWidget(j)
    j.calcular()
    j.vistas.setCurrentIndex(1)
    j.resize(1200, 800)
    img = j.planta.grab().toImage()
    assert len({img.pixel(x, y) for x in range(0, img.width(), 15) for y in range(0, img.height(), 15)}) > 8
