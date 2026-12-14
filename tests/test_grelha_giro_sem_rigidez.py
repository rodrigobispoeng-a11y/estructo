"""Nó da grelha com só barras colineares sem torção (linha da malha do capitel da nervurada como o TQS, seção sem
torção, partida num nó sem barra transversal; OBRA-7, 07-TIPO-01, 14/12/2026): o giro em torno das barras não tem
rigidez e o solver acusava mecanismo. O gerador prende esse giro (`_Gerador.giros_sem_rigidez`).

Oráculo à mão: viga de 2 barras iguais (L = 2 m cada), apoios simples nas pontas, carga P = 10 kN no nó do meio,
EI = 1·10⁴ kN·m²: flecha P·(2L)³/(48·EI) = 10·64/(48·10⁴) = 1,3333·10⁻³ m (biapoiada, carga no meio).
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo.analitico import grelha as gr
from estructo.analitico.solver import nucleo as nu

LIVRE = (False,) * 6


def _barra(i, j, fj):
    return NS(no_i=i, no_j=j, modificadores=(("grelha", (1.0, 1.0, 1.0, fj)),), liberacoes_i=LIVRE,
              liberacoes_j=LIVRE)


def _gerador(fj_meio=0.0, eixo="y", transversal=False):
    xyz = {"A": (0.0, 0.0, 0.0), "B": (0.0, 2.0, 0.0), "C": (0.0, 4.0, 0.0), "D": (1.0, 2.0, 0.0)}
    if eixo == "x":
        xyz = {k: (y, x, z) for k, (x, y, z) in xyz.items()}
    barras = [_barra("A", "B", fj_meio), _barra("B", "C", 0.0)]
    if transversal:
        barras.append(_barra("B", "D", 0.0))
    return NS(barras=barras, vinculos={}, nos={k: {"xyz": v} for k, v in xyz.items()})


def test_prende_o_giro_em_torno_das_barras_sem_torcao():
    soltos = gr._Gerador.giros_sem_rigidez(_gerador())
    assert soltos["B"] == (False, False, True, True, False, False)              # barras em Y: RY preso
    soltos = gr._Gerador.giros_sem_rigidez(_gerador(eixo="x"))
    assert soltos["B"] == (False, False, True, False, True, False)              # barras em X: RX preso


def test_com_torcao_ou_barra_transversal_nada_muda():
    assert "B" not in gr._Gerador.giros_sem_rigidez(_gerador(fj_meio=0.15))
    assert "B" not in gr._Gerador.giros_sem_rigidez(_gerador(transversal=True))


def test_viga_de_duas_barras_sem_torcao_resolve_com_o_giro_preso():
    EI, E = 1.0e4, 3.0e7
    nos = [(0.0, 0.0, 0.0), (0.0, 2.0, 0.0), (0.0, 4.0, 0.0)]
    els = [nu.Elemento(k, k + 1, e=E, g=1.2e7, a=0.1, iy=EI / E, iz=1.0, jt=0.0, v_ref=(0.0, 0.0, 1.0))
           for k in range(2)]
    preso = (False, False, True, True, False, False)                             # o que o gerador dá ao nó B
    ativos = {0: gr.GL_GRELHA, 1: preso, 2: gr.GL_GRELHA}
    rest = {0: (False, False, True, False, False, False), 1: (False,) * 6, 2: (False, False, True, False, False, False)}
    # pontas: o giro em torno de Y (torção) também sem rigidez; preso nas pontas pelo apoio de torção
    rest[0] = (False, False, True, False, True, False)
    rest[2] = (False, False, True, False, True, False)
    r = nu.resolver(nu.Problema(nos, els, rest, {1: (0.0, 0.0, -10.0, 0.0, 0.0, 0.0)}, {}, ativos))
    assert r.deslocamentos[1][2] == pytest.approx(-10.0 * 4.0 ** 3 / (48.0 * EI), rel=1e-6)
