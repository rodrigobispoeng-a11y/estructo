"""Isocurvas do resultado nas lajes da grelha (TQS V26, captura 04).

Oráculo independente, cálculo à mão: malha em L de três quadrados de 1 m (barras de laje nas arestas), com o valor
v = 10·x nas pontas. Os nós ficam com v = 10·x (média de pontas iguais), Delaunay dá 6 triângulos com duas arestas
sobre barras (dois por quadrado) e o triângulo da reentrância fica de fora. A isocurva v = 5 é a reta x = 0,5.
"""
from __future__ import annotations

import pytest

from estructo.analitico import visualizador_esforcos as ve


def _barra(i, a, b, f=lambda x: 10.0 * x):
    pts = tuple(ve.PontoDiagrama(t, p, f(p[0]), (0.0, 0.0, 1.0)) for t, p in ((0.0, a), (1.0, b)))
    return ve.Diagrama3D(f"B{i}", "laje", "L1", pts)


def _cena_em_l(f=lambda x: 10.0 * x):
    # quadrados [0,1]x[0,1], [1,2]x[0,1] e [0,1]x[1,2]
    pts = [(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (0, 2), (1, 2)]
    lig = [((0, 0), (1, 0)), ((1, 0), (2, 0)), ((0, 1), (1, 1)), ((1, 1), (2, 1)), ((0, 2), (1, 2)),
           ((0, 0), (0, 1)), ((0, 1), (0, 2)), ((1, 0), (1, 1)), ((1, 1), (1, 2)), ((2, 0), (2, 1))]
    assert all(a in pts and b in pts for a, b in lig)
    c = ve.Cena3D("ELU1", "My")
    for i, (a, b) in enumerate(lig):
        c.diagramas[f"B{i}"] = _barra(i, (*map(float, a), 3.0), (*map(float, b), 3.0), f)
    c.maximo, c.minimo = 20.0, 0.0
    return c


def test_campo_das_lajes_em_l():
    nos, tri = ve.campo_das_lajes(_cena_em_l())
    assert len(nos) == 8
    assert all(v == pytest.approx(10.0 * x) and z == 3.0 for x, _y, z, v in nos)
    assert len(tri) == 6
    # nenhum triângulo na reentrância (o quadrado [1,2]x[1,2] não existe): todos os centroides fora dela
    for t in tri:
        cx = sum(nos[i][0] for i in t) / 3
        cy = sum(nos[i][1] for i in t) / 3
        assert not (cx > 1.0 and cy > 1.0)


def test_media_das_pontas_no_no():
    c = _cena_em_l()
    # uma barra a mais no nó (0,0) com valor 4 nas pontas: média (0·2 + 4) / 3 no nó (0,0)
    c.diagramas["X"] = _barra(99, (0.0, 0.0, 3.0), (0.0, 0.0, 3.0), lambda x: 4.0)
    nos, _tri = ve.campo_das_lajes(c)
    v00 = next(v for x, y, _z, v in nos if x == 0.0 and y == 0.0)
    assert v00 == pytest.approx(8.0 / 4.0)       # pontas: B0 (0), B5 (0) e as duas pontas da X (4 + 4)


def test_sem_lajes_sem_campo():
    c = ve.Cena3D("ELU1", "My")
    c.diagramas["P"] = ve.Diagrama3D("P", "pilar", "P1", (ve.PontoDiagrama(0.0, (0, 0, 0), 1.0, (1, 0, 0)),
                                                         ve.PontoDiagrama(3.0, (0, 0, 3), 1.0, (1, 0, 0))))
    assert ve.campo_das_lajes(c) == ([], [])


def test_isocurva_reta_no_lugar_exato():
    from estructo_ui.janelas.visualizador_esforcos import atores_isocurvas
    a = atores_isocurvas(_cena_em_l(), valores=(5.0,), conversor=lambda v, _g: (v, "u"))
    assert a is not None and a.n_linhas > 0
    out = a.GetMapper().GetInput()
    xs = {round(out.GetPoint(i)[0], 9) for i in range(out.GetNumberOfPoints())}
    assert xs == {0.5}


def test_botao_isocurvas_na_grelha_do_exemplo(qtbot):
    """Grelha do edifício-exemplo: «Isocurvas» desenha as curvas sobre as lajes nas divisas da legenda; todo ponto
    das curvas cai dentro da caixa dos nós de laje (nada fora da malha); desligado, somem."""
    from estructo.analitico import vista as va
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    chave = next(k for _r, k in va.modelos_do_edificio(ed) if k and va.chave_da_grelha(k)[0] == pav.id)
    j = VisualizadorEsforcos(proj, ed, chave, "My", em_segundo_plano=False)
    qtbot.addWidget(j)
    assert "isocurvas" not in j._atores and not j.acao_isocurvas.isChecked()
    j.acao_isocurvas.setChecked(True)
    a = j._atores["isocurvas"][0]
    assert a.n_linhas > 0
    nos, _t = ve.campo_das_lajes(j.cena)
    x0, x1 = min(n[0] for n in nos), max(n[0] for n in nos)
    y0, y1 = min(n[1] for n in nos), max(n[1] for n in nos)
    bx0, bx1, by0, by1, _z0, _z1 = a.GetBounds()
    assert x0 - 1e-6 <= bx0 and bx1 <= x1 + 1e-6 and y0 - 1e-6 <= by0 and by1 <= y1 + 1e-6
    j.acao_isocurvas.setChecked(False)
    assert "isocurvas" not in j._atores
