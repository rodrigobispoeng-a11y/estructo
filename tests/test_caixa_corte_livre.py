"""Caixa de corte livre na vista 3D (pedido do Eng. Rodrigo de 28/11/2026: «caixas de cortes na vista 3D, de forma
livre»): desenhada por 2 cliques em planta e girável no manipulador.

Oráculo: geometria analítica à mão. Caixa girada 45° em torno de z, u = (√2/2, √2/2, 0), v = (−√2/2, √2/2, 0),
w = (0, 0, 1), com u ∈ [0, 2√2], v ∈ [−1, 1], w ∈ [0, 3]:
- o ponto (2, 2, 1) tem u = 2√2·... = (2 + 2)·√2/2 = 2√2 (na face) e v = 0: dentro;
- o ponto (2, 0, 1) tem u = √2, v = −√2 < −1: fora (numa caixa alinhada 0..2 × −1..1 ele estaria dentro);
- o canto 1 (u máx., v mín., w mín.) = 2√2·u − 1·v = (2 + √2/2, 2 − √2/2, 0).
"""
from __future__ import annotations

import math

import pytest

from estructo.cena3d import CaixaCorte, caixa_dos_cantos
from estructo.modelo import estado_vista as ev

R = math.sqrt(2) / 2
U, V, W = (R, R, 0.0), (-R, R, 0.0), (0.0, 0.0, 1.0)
GIRADA = CaixaCorte((0.0, -1.0, 0.0), (2 * math.sqrt(2), 1.0, 3.0), (U, V, W))


def _dentro(caixa, p):
    return all(pl.distancia(p) >= -1e-9 for pl in caixa.planos())


def test_caixa_girada_planos_e_cantos():
    assert GIRADA.livre and not CaixaCorte((0, 0, 0), (1, 1, 1)).livre
    assert _dentro(GIRADA, (2.0, 2.0, 1.0)) and not _dentro(GIRADA, (2.0, 0.0, 1.0))
    assert not _dentro(GIRADA, (1.0, 1.0, 3.5))
    c = GIRADA.cantos()
    assert len(c) == 8 and c[0] == pytest.approx((R, -R, 0.0))          # u = 0, v = −1: −1·v = (√2/2, −√2/2, 0)
    assert c[1] == pytest.approx((2 + R, 2 - R, 0.0)) and c[7][2] == pytest.approx(3.0)
    # alinhada: os cantos são os da caixa
    assert CaixaCorte((0, 0, 0), (2, 3, 4)).cantos()[7] == pytest.approx((2, 3, 4))
    with pytest.raises(ValueError):
        CaixaCorte((0, 0, 0), (1, 1, 1), ((1, 0, 0), (1, 0, 0), (0, 0, 1)))     # eixos não ortogonais


def test_caixa_dos_cantos_do_manipulador_volta_a_mesma_caixa():
    # ordem do vtkBoxRepresentation (conferida no VTK): 0 mín., 1 +u, 2 +u+v, 3 +v, 4..7 o mesmo em cima
    c = GIRADA.cantos()
    vtk = [c[0], c[1], c[3], c[2], c[4], c[5], c[7], c[6]]
    k = caixa_dos_cantos(vtk)
    assert sum(k.eixos, ()) == pytest.approx(U + V + W) and k.minimo == pytest.approx(GIRADA.minimo)
    assert k.maximo == pytest.approx(GIRADA.maximo)
    with pytest.raises(ValueError):
        caixa_dos_cantos(vtk[:7])


def test_estado_da_vista_guarda_os_eixos():
    dados = ev.corte_para_dados(GIRADA)
    assert dados["eixos"] == [pytest.approx(U), pytest.approx(V), pytest.approx(W)]
    assert ev.validar_corte(dados) == []
    volta = ev.corte_de_dados(ev.estado_do_arquivo({"corte": {**dados, "eixos": [list(e) for e in dados["eixos"]]}})
                              ["corte"])
    assert sum(volta.eixos, ()) == pytest.approx(U + V + W) and volta.maximo == pytest.approx(GIRADA.maximo)
    assert "eixos" not in ev.corte_para_dados(CaixaCorte((0, 0, 0), (1, 1, 1)))
    assert ev.validar_corte({**dados, "eixos": [[1, 0, 0], [1, 0, 0], [0, 0, 1]]})
    assert ev.validar_corte({**dados, "eixos": [[1, 0, 0]]})


def test_visiveis_com_caixa_girada():
    from estructo.cena3d import Cena3D
    from tests.test_cena3d import _edificio
    cena = Cena3D()
    cena.carregar(_edificio())
    # caixa girada 45° fina em volta da diagonal da laje L1 (0..5 × 0..4): pega a laje, o pilar P1 em (1, 2)
    # fica a |v| = |−1 + 2|·√2/2 ≈ 0,71 m da diagonal, fora da faixa |v| ≤ 0,3
    cena.cortar(CaixaCorte((0.0, -0.3, -1.0), (6.0, 0.3, 10.0), (U, V, W)))
    tipos = {p.tipo for p in cena.visiveis()}
    assert "Laje" in tipos and "Pilar" not in tipos
    # caixa alinhada: o filtro de antes, pela caixa envolvente (a faixa y 1,8..2,2 toca o pilar em 1,8..2,2)
    cena.cortar(CaixaCorte((0.0, 1.8, -1.0), (6.0, 2.2, 10.0)))
    assert "Pilar" in {p.tipo for p in cena.visiveis()}


def test_dois_cliques_criam_a_caixa_livre_e_o_giro_do_manipulador_corta(qtbot):
    pytest.importorskip("vtkmodules")
    from vtkmodules.vtkCommonTransforms import vtkTransform
    from vtkmodules.vtkRenderingUI import vtkGenericRenderWindowInteractor

    from estructo_ui.vista3d.renderer_vtk import (
        RendererVTK,  # noqa: F401  (fábrica do OpenGL)
    )
    from estructo_ui.vista3d.widget import Vista3D
    from tests.test_cena3d import _edificio
    vista = Vista3D()
    qtbot.addWidget(vista)
    vista.carregar(_edificio())
    vista.interator = vtkGenericRenderWindowInteractor()
    vista.interator.SetRenderWindow(vista.janela)
    assert vista.caixa_livre.objectName() == "vista3d_caixa_livre"
    vista.iniciar_caixa_livre()
    assert not vista.registrar_canto_caixa((4.0, 3.0, 0.0))               # 1º canto: ainda sem caixa
    assert vista.registrar_canto_caixa((1.0, 1.0, 0.0))                   # 2º: a caixa em planta 1..4 × 1..3
    c = vista.cena.corte
    assert c.livre and vista.caixa_corte.isChecked() and vista._pontos_caixa is None
    assert c.minimo[:2] == pytest.approx((1.0, 1.0)) and c.maximo[:2] == pytest.approx((4.0, 3.0))
    caixa = vista.cena.caixa()                                            # altura: o que aparece, com folga
    assert c.minimo[2] < caixa[2] and c.maximo[2] > caixa[5]
    w = vista._manipulador
    assert w.GetRotationEnabled()
    # cliques no mesmo ponto: lado mínimo de 0,5 m centrado
    vista.iniciar_caixa_livre()
    vista.registrar_canto_caixa((2.0, 2.0, 0.0))
    vista.registrar_canto_caixa((2.0, 2.0, 0.0))
    assert vista.cena.corte.minimo[:2] == pytest.approx((1.75, 1.75))
    # o giro de 45° no manipulador (em torno da origem) vira os eixos da caixa
    w = vista._manipulador
    rep = w.GetRepresentation()
    rep.PlaceWidget((0.0, 2 * math.sqrt(2), -1.0, 1.0, 0.0, 3.0))
    t = vtkTransform()
    t.RotateZ(45.0)
    rep.SetTransform(t)
    w.InvokeEvent("InteractionEvent")
    k = vista.cena.corte
    assert sum(k.eixos, ()) == pytest.approx(U + V + W, abs=1e-9)
    assert k.minimo == pytest.approx(GIRADA.minimo) and k.maximo == pytest.approx(GIRADA.maximo)
    # Esc no meio: cancela sem mexer no corte
    vista.iniciar_caixa_livre()
    vista.registrar_canto_caixa((0.0, 0.0, 0.0))
    vista.cancelar_caixa_livre()
    assert not vista.registrar_canto_caixa((3.0, 3.0, 0.0)) and vista.cena.corte == k
    vista.interator = None
    vista.fechar()
