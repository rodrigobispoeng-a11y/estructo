"""AS.9z: o plano de trabalho pela face de uma peça ou por pontos marcados no 3D, aberto em 2D, com os pontos presos nele (pedido do Eng. Rodrigo de
29/12/2026: «os desenhos ficam contidos naquele plano e não saem para uma coordenada Z no espaço»).

Oráculos: geometria analítica à mão, no próprio teste.
"""
from __future__ import annotations

import math

import pytest
from test_ajuste_na_tela_met34 import clicar, j  # noqa: F401
from test_chapas_na_tela_as7 import k  # noqa: F401
from test_macros_de_ligacao_met28 import g  # noqa: F401
from test_recorte_no_encontro_met34 import W310

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import vistas_trabalho as vt
from estructo_ui.vista_trabalho import quadro as qd


def _face(origem, u, v):
    return vt.VistaTrabalho("", origem, u, v)


# --- o plano da face ------------------------------------------------------------------------------------------------------
def test_face_deitada_vira_planta_na_cota_dela():
    # vista de cima ou de baixo, X fica para a direita e Y para cima
    for u, v in (((0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)), ((0.0, 1.0, 0.0), (1.0, 0.0, 0.0))):
        p = vt.pela_face(_face((22.0, 5.0, 10.005), u, v), "Face de C1")
        assert p.u == (1.0, 0.0, 0.0) and p.v == (0.0, 1.0, 0.0) and p.origem == (22.0, 5.0, 10.005) and p.nome == "Face de C1" and p.grupo == vt.SALVA


def test_face_de_pe_tem_a_cota_na_vertical():
    # face no plano x = 3, com a normal em +x: a horizontal é y, e a origem desce à cota zero
    p = vt.pela_face(_face((3.0, 1.0, 4.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)))
    assert p.normal == pytest.approx((1.0, 0.0, 0.0)) and p.u == pytest.approx((0.0, 1.0, 0.0)) and p.v == (0.0, 0.0, 1.0)
    assert p.no_plano((3.0, 6.0, 7.5)) == pytest.approx((5.0, 7.5, 0.0))


def test_face_inclinada_sobe_pela_vertical_da_vista():
    # a água que sobe 3 em 4: normal (0; −0,6; 0,8), subida (0; 0,8; 0,6), nível em x
    p = vt.pela_face(_face((0.0, 0.0, 7.0), (0.0, 0.8, 0.6), (-1.0, 0.0, 0.0)))
    assert p.normal == pytest.approx((0.0, -0.6, 0.8)) and p.u == pytest.approx((1.0, 0.0, 0.0)) and p.v == pytest.approx((0.0, 0.8, 0.6))
    assert p.no_plano((2.0, 4.0, 10.0)) == pytest.approx((2.0, 5.0, 0.0))


# --- na tela --------------------------------------------------------------------------------------------------------------
def olhar(k, giro, altura, alvo, escala=900.0):  # noqa: F811
    k.abrir_3d()
    c = k.quadro_3d._camera()  # noqa: SLF001
    c.giro, c.altura, c.alvo, c.escala = math.radians(giro), math.radians(altura), alvo, escala


def test_clicar_na_face_abre_o_plano_em_2d(k):  # noqa: F811
    antes = len(k.edificio.vistas_trabalho)
    k.usar(qd.PLANO_FACE)                                            # do plano, leva ao 3D
    assert k.em_3d and k.quadro.ferramenta == qd.PLANO_FACE and "Clique na face" in k.rotulo_instrucao.text()
    olhar(k, 90.0, 90.0, (22.3, 5.2, 10.0))
    k.usar(qd.PLANO_FACE)
    clicar(k, (22.3, 5.2, 10.0))                                     # a chapa C1, de 8 mm e no meio da espessura: a face está em 10,004
    assert not k.em_3d and len(k.edificio.vistas_trabalho) == antes + 1
    assert k.vista.em_planta and k.vista.origem[2] == pytest.approx(10.004) and k.vista.nome == "Face de C1"
    assert k.quadro.preso_no_plano and k.caixa_no_plano.isChecked() and k.quadro.ferramenta == qd.BARRA


def test_no_vazio_nao_ha_plano(k):  # noqa: F811
    olhar(k, 90.0, 90.0, (22.3, 5.2, 10.0))
    k.usar(qd.PLANO_FACE)
    clicar(k, (22.3, 5.52, 10.0))
    assert k.em_3d and not k.edificio.vistas_trabalho


def test_plano_por_tres_pontos_marcados_no_3d(k):  # noqa: F811
    olhar(k, 60.0, 22.0, (0.0, 0.0, 5.0), 50.0)
    k.usar(qd.PLANO_3)
    assert k.em_3d and "2D" in k.rotulo_instrucao.text()
    for p in ((0.0, 0.0, 7.0), (12.0, 0.0, 7.0), (0.0, 4.0, 10.0)):
        k.quadro_3d.marcar(p)
    assert not k.em_3d and k.vista.v == pytest.approx((0.0, 0.8, 0.6))


def test_o_que_se_marca_fica_no_plano(k):  # noqa: F811
    """Uma barra a 15 mm do plano: a captura vai à ponta dela; preso, vale a projeção."""
    k._criar_vista(vt.por_dois_pontos((40.0, 0.0, 0.0), (50.0, 0.0, 0.0)))  # noqa: SLF001
    b = bm.BarraMetalica("Z1", inicio=(41.0, 0.015, 3.0), fim=(47.0, 0.015, 3.0), perfil=W310)
    k.edificio.barras_metalicas.append(b)
    k.recarregar()
    k.usar(qd.BARRA)
    assert b.inicio[1] == 0.015

    def destino(ligado):
        k.caixa_no_plano.setChecked(ligado)
        k.quadro.grab()
        k.quadro.apontar(k.quadro.na_tela((1.0, 3.0)))
        assert k.quadro.captura is not None and k.quadro.captura.tipo == "Extremo"
        return k.quadro._destino()  # noqa: SLF001
    assert destino(False) == pytest.approx((41.0, 0.015, 3.0))
    assert destino(True) == pytest.approx((41.0, 0.0, 3.0), abs=1e-9)


def test_nas_vistas_prontas_vale_o_no_da_peca(k):  # noqa: F811
    k.abrir_vista(next(v for v in k.vistas if v.grupo != vt.SALVA))
    assert not k.caixa_no_plano.isChecked() and not k.quadro.preso_no_plano


def test_a_caixa_e_de_cada_vista(k):  # noqa: F811
    pronta = next(v for v in k.vistas if v.grupo != vt.SALVA)
    k._criar_vista(vt.por_dois_pontos((40.0, 0.0, 0.0), (50.0, 0.0, 0.0)))  # noqa: SLF001
    criada = k.vista
    k.caixa_no_plano.setChecked(False)
    k.abrir_3d()
    k.abrir_vista(criada)
    assert not k.quadro.preso_no_plano                               # a escolha fica com a vista
    k.caixa_no_plano.setChecked(True)
    k.abrir_vista(pronta)
    assert not k.quadro.preso_no_plano
    k.abrir_vista(criada)
    assert k.quadro.preso_no_plano
    k.apagar_vista()                                                 # cai numa pronta
    assert k.vista.grupo != vt.SALVA and not k.quadro.preso_no_plano


def test_coordenada_digitada_nao_escolhe_face(k):  # noqa: F811
    olhar(k, 90.0, 90.0, (22.3, 5.2, 10.0))
    k.usar(qd.PLANO_FACE)
    for apontar in (False, True):
        if apontar:                                                  # aponta a face e sai dela
            k.quadro_3d.apontar(k.quadro_3d._t((22.3, 5.2, 10.0)))  # noqa: SLF001
            k.quadro_3d.apontar(k.quadro_3d._t((22.3, 5.52, 10.0)))  # noqa: SLF001
            assert k.quadro_3d.face is not None
        k.coordenada.setText("1;2;3")
        k._ponto_digitado()  # noqa: SLF001
        assert k.em_3d and not k.edificio.vistas_trabalho and "clicando nela" in k.statusBar().currentMessage()


def test_o_mesmo_plano_nao_se_repete(k):  # noqa: F811
    for _ in range(2):
        olhar(k, 90.0, 90.0, (22.3, 5.2, 10.0))
        k.usar(qd.PLANO_FACE)
        clicar(k, (22.3, 5.2, 10.0))
    assert [v.nome for v in k.edificio.vistas_trabalho] == ["Face de C1"] and k.vista.nome == "Face de C1" and not k.em_3d


def test_dois_pontos_no_3d_e_pontos_em_linha(k):  # noqa: F811
    olhar(k, 60.0, 22.0, (0.0, 0.0, 5.0), 50.0)
    k.usar(qd.PLANO_3)
    for x in (0.0, 3.0, 6.0):
        k.quadro_3d.marcar((x, 0.0, 7.0))
    assert k.em_3d and not k.edificio.vistas_trabalho and "mesma reta" in k.statusBar().currentMessage()
    k.usar(qd.PLANO_2)
    for p in ((3.0, 1.0, 7.0), (3.0, 9.0, 2.0)):
        k.quadro_3d.marcar(p)
    assert not k.em_3d and k.vista.origem == (3.0, 1.0, 0.0) and k.vista.v == (0.0, 0.0, 1.0)
