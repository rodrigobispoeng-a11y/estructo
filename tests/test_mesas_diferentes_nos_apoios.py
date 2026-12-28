"""Os apoios das terças, das escadas e do guarda-corpo em perfil I de mesas diferentes ou T (BP.2c): a mesa certa entra na conta, e o que não tem conta sai no aviso."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.aco import apoio_marinheiro as ap
from estructo.aco import chapa_entre_mesas as em
from estructo.aco import marinheiro as am
from estructo.aco import mesa_do_suporte as ms
from estructo.aco import suporte_terca as st
from estructo.aco import torcao_barras as tb
from estructo.aco.secoes import secao
from tests.test_escada_marinheiro_apoio_as10c import A572, GAMAS, _galpao, _no_pilar
from tests.test_i_mono_e_t_bp2c import MONO, WT, biblioteca  # noqa: F401

pytestmark = pytest.mark.usefixtures("biblioteca")


def test_a_chapa_do_suporte_assenta_na_mesa_que_esta_em_cima():
    """250 × 16 em cima; de cabeça para baixo, a de 150 × 12,5."""
    for giro, b, t in ((0.0, 0.250, 0.016), (math.pi, 0.150, 0.0125)):
        a = ms.do_perfil(MONO, giro, 345.0)
        assert (a.largura, a.espessura, a.alma) == pytest.approx((b, t, 0.008))
        assert st.mesa_do_apoio(MONO, giro) == pytest.approx(b)
    assert em.do_perfil(MONO) is None


def test_torcao_de_mesas_diferentes_nao_tem_conta():
    assert not tb.tem_conta(secao(MONO)) and not tb.tem_conta(secao(WT))


def test_escada_marinheiro_avisa_em_vez_de_calcular():
    _p, e = _galpao(2)
    x = am.resolvida(e, _no_pilar(e), GAMAS)
    x.apoios[1] = replace(x.apoios[1], nome=MONO)
    avisos = []
    f = ap.conferencias(x, 1, lambda _n: A572, avisos.append, (3.0, 485.0))
    assert f({}) == ([], []) and len(avisos) == 1 and "mesas diferentes" in avisos[0]
