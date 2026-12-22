"""Plano de corte pela face no visualizador 3D do programa (pedido do Eng. Rodrigo de 22/12/2026)."""
from __future__ import annotations

import math

import pytest

from estructo.cena3d import PlanoCorte, RegiaoCorte
from estructo.geometria.secao_corte import alinhar_ao_eixo, distancia_ao_longo
from tests.test_vista3d_widget import _edificio
from estructo_ui.vista3d.widget import Vista3D


@pytest.fixture
def vista(qtbot):
    v = Vista3D()
    qtbot.addWidget(v)
    v.resize(900, 650)
    v.carregar(_edificio())
    v.desenhar_agora()
    yield v
    v.fechar()


def _pixel_de_cima(v):
    """Um pixel sobre a face de cima de uma peça (normal +Z), procurado numa grade."""
    larg, alt = v.renderer.ren.GetSize()
    for x in range(20, larg - 20, 12):
        for y in range(20, alt - 20, 12):
            achado = v.renderer.ponto_na_superficie(x, y)
            if achado is not None and achado[1][2] > 0.99:
                return x, y, achado[0]
    raise AssertionError("nenhuma face de cima na vista")


def test_normal_da_face_vai_ao_eixo_ate_10_graus():
    """Oráculo à mão: 9° de X ainda é X; 11° fica inclinada; o sentido se mantém."""
    g = math.radians
    assert alinhar_ao_eixo((-math.cos(g(9)), math.sin(g(9)), 0.0)) == (-1.0, 0.0, 0.0)
    assert alinhar_ao_eixo((math.cos(g(11)), math.sin(g(11)), 0.0)) == pytest.approx((math.cos(g(11)), math.sin(g(11)), 0))
    assert alinhar_ao_eixo((0.0, 0.0, 3.0)) == (0.0, 0.0, 1.0)


def test_distancia_ao_longo_da_normal():
    """Raio na direção −X que passa em z = 5, com o plano em (0; 0; 2) e normal Z: anda 3 m. De frente, None."""
    assert distancia_ao_longo((0, 0, 2), (0, 0, 1), (10, 0, 5), (-1, 0, 0)) == pytest.approx(3.0)
    assert distancia_ao_longo((0, 0, 2), (0, 0, 1), (0, 0, 9), (0, 0, -1)) is None


def test_cria_na_face_arrasta_conclui_acende_e_apaga(vista):
    x, y, ponto = _pixel_de_cima(vista)
    vista.definir_corte_pela_face(True)
    assert vista.acao_corte_face.isChecked()
    vista.clicar(x, y)
    assert not vista.corte_pela_face and vista.plano_aceso == 0        # um clique, um plano, já aceso
    corte = vista.cena.corte
    assert isinstance(corte, PlanoCorte) and corte.normal == (0.0, 0.0, -1.0)   # sai o que está acima da face
    assert corte.ponto == pytest.approx((ponto[0], ponto[1], ponto[2] + 0.002), abs=1e-6)
    # arrasto pela tesoura: 1,00 m para cima na projeção da tela
    px, py = vista.pixel_do_ponto(corte.ponto)
    qx, qy = vista.pixel_do_ponto((corte.ponto[0], corte.ponto[1], corte.ponto[2] + 1.0))
    assert vista.pegar_plano(px, py) and vista.puxar_plano(qx, qy)
    vista.soltar_plano()
    novo = vista.cena.corte
    assert novo.ponto == pytest.approx((corte.ponto[0], corte.ponto[1], corte.ponto[2] + 1.0), abs=0.01)
    assert vista.plano_aceso == 0
    assert vista.inverter_plano() and vista.cena.corte.normal == (0.0, 0.0, 1.0)
    vista._esc_do_plano()
    assert vista.plano_concluido and vista.barra_plano.isHidden()
    px, py = vista.pixel_do_ponto(novo.ponto)
    assert not vista.pegar_plano(px + 200, py)                         # fora da tesoura a câmera é que anda
    assert vista.pegar_plano(px, py)
    vista.soltar_plano()                                               # clique sem arrastar: acende
    assert vista.plano_aceso == 0 and not vista.barra_plano.isHidden()
    assert vista.excluir_plano() and vista.cena.corte is None and vista.planos_da_vista == []


def test_varios_planos_e_vista_salva(vista):
    x, y, _p = _pixel_de_cima(vista)
    vista.planos["X"].setChecked(True)
    vista.planos_da_vista[0] = PlanoCorte((-50.0, 0.0, 0.0), (1.0, 0.0, 0.0))    # fora do modelo: não tapa a face
    vista.definir_planos(vista.planos_da_vista)
    vista.definir_corte_pela_face(True)
    vista.clicar(x, y)
    assert len(vista.planos_da_vista) == 2 and vista.plano_aceso == 1
    assert isinstance(vista.cena.corte, RegiaoCorte) and vista.corte.text() == "Corte: 2 planos"
    estado = vista.estado_3d()
    planos = list(vista.planos_da_vista)
    vista.definir_planos([])
    assert vista.cena.corte is None
    vista.aplicar_estado_3d(estado)
    assert vista.planos_da_vista == planos and vista.plano_concluido and not vista.corte_planta.isChecked()
    vista.acender_plano(0)
    assert vista.excluir_plano() and vista.planos_da_vista == planos[1:]


def test_trocar_de_pavimento_nao_mexe_no_plano_da_face(vista):
    x, y, _p = _pixel_de_cima(vista)
    vista.definir_corte_pela_face(True)
    vista.clicar(x, y)
    corte = vista.cena.corte
    vista.definir_pavimento(vista.cena.edificio.pavimentos[-1].id)
    assert vista.cena.corte == corte
