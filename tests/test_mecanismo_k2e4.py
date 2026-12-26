"""K.2e4: localização do mecanismo (rótulas, liberações, falta de vínculo) quando o solver recusa. Oráculos à mão pela
cinemática de corpo rígido de cada caso (que GL se movem sem deformar nenhuma barra)."""
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from test_solver_nucleo import PRESO, L, _el
from test_solver_snapshot import _com_carga_lateral, _pilar_isolado

UX, UY, UZ, RX, RY, RZ = range(6)


def _gls(p, metodo="auto"):
    with pytest.raises(nu.Mecanismo) as erro:
        nu.resolver(p, metodo=metodo)
    return set(erro.value.gls)


def test_rotula_de_torcao_no_no_do_meio():
    """Duas barras colineares engastadas nas pontas, RX liberado dos dois lados do nó do meio: o giro RX do nó 1 não
    tem rigidez nenhuma (diagonal nula). Só ele."""
    lib = (False, False, False, True, False, False)
    p = nu.Problema([(0, 0, 0), (L, 0, 0), (2 * L, 0, 0)], [_el(0, 1, lib_j=lib), _el(1, 2, lib_i=lib)],
                    restricoes={0: PRESO, 2: PRESO}, cargas={1: (0, 0, -10.0, 0, 0, 0)})
    assert _gls(p) == {6 * 1 + RX}


@pytest.mark.parametrize("metodo", ["banda", "superlu"])
def test_rotula_escondida_pela_rotacao(metodo):
    """Barras ao longo de d = (1, 2, 2)/3, RY e RZ liberados dos dois lados do nó do meio: giram sem rigidez as rotações
    do nó 1 perpendiculares a d (um plano: dois modos), que têm componentes em RX, RY e RZ. Nenhuma translação."""
    d = np.array([1.0, 2.0, 2.0]) / 3.0
    lib = (False, False, False, False, True, True)
    p = nu.Problema([(0, 0, 0), tuple(L * d), tuple(2 * L * d)], [_el(0, 1, lib_j=lib), _el(1, 2, lib_i=lib)],
                    restricoes={0: PRESO, 2: PRESO}, cargas={1: (0, 0, -10.0, 0, 0, 0)})
    gls = _gls(p, metodo)
    assert gls <= {6 + RX, 6 + RY, 6 + RZ} and len(gls) >= 2


def test_barra_presa_so_em_translacao():
    """Barra em x, nó 0 só com as translações presas, nó 1 livre: a barra gira em torno do nó 0 (em y, em z e em torno
    do próprio eixo). O modo em torno de y move UZ do nó 1 (−θ·L) e os RY dos dois nós; em z, UY do nó 1 e os RZ; o
    giro em torno do eixo, os RX. UX do nó 1 não participa (alongaria a barra)."""
    p = nu.Problema([(0, 0, 0), (L, 0, 0)], [_el(0, 1)], restricoes={0: (True, True, True, False, False, False)},
                    cargas={1: (0, 0, -1.0, 0, 0, 0)})
    gls = _gls(p)
    assert {6 + UZ, 6 + UY, RX, 6 + RX} <= gls
    assert 6 + UX not in gls and not gls & {UX, UY, UZ}


def test_sem_mecanismo_resolve_igual():
    lib = (False, False, False, True, False, False)
    p = nu.Problema([(0, 0, 0), (L, 0, 0), (2 * L, 0, 0)], [_el(0, 1, lib_j=lib), _el(1, 2)],
                    restricoes={0: PRESO, 2: PRESO}, cargas={1: (0, 0, -10.0, 0, 0, 0)})
    assert nu.resolver(p).deslocamentos[1][UZ] < 0.0


def test_snapshot_diz_o_no_e_o_gl():
    """Pilar sem vínculo nenhum: os 6 movimentos de corpo rígido. A mensagem do snapshot nomeia os nós do pilar (base e
    topo) e os GL; `locais` traz o elemento de origem."""
    s = _com_carga_lateral(replace(_pilar_isolado(), vinculos=()), (1.0, 0.0, 0.0))
    with pytest.raises(ss.MecanismoLocalizado) as erro:
        ss.resolver_snapshot(s, "Lateral")
    nos = {n for n, _gl, _els in erro.value.locais}
    assert nos == {n.id for n in s.nos}
    assert {gl for _n, gl, _els in erro.value.locais} >= {"UX", "UY", "UZ"}
    assert "GL sem rigidez: nó" in str(erro.value)
    pilar = s.barras[0].origem[0].elemento_id
    assert all(pilar in els for _n, _gl, els in erro.value.locais)
    assert isinstance(erro.value, nu.Mecanismo)                # quem já trata o Mecanismo continua tratando
