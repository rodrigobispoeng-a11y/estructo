"""AUD (24/12/2026): a abertura de fissuras e a grelha não linear das flechas com a bitola de cada barra.

Com a bitola por seção (D-1030, o padrão do programa), o serviço contava as barras principais e tomava todas com a
`phi_long` do dimensionamento (16 mm): 4 ø12,5 entravam como 4 ø16. A armação importada do TQS, sem o MRd das barras,
entrava na grelha com As = 0.

Oráculo à mão: As = Σ qtd·π·φ²/4 das barras que estão no meio do vão; numa camada, c = cobrimento + φt + φ/2; wk pela
17.3.3.2 com a φ da barra (`_oraculo` de test_vigas_v4b2_fissuracao, com a altura útil da ø12,5).
"""
from __future__ import annotations

import dataclasses
import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import fissuracao as fs
from estructo.vigas import servico as sv
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v4b2_fissuracao import _freq, _oraculo
from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

pytestmark = pytest.mark.usefixtures("vigas_norma_antes_d2250")

L, Q, Q_FREQ = 5.0, 24.0, 14.0                 # m, kN/m (ELU) e kN/m (frequente)
A125 = math.pi * 1.25 ** 2 / 4                 # cm²


@pytest.fixture
def armada(monkeypatch):
    """A biapoiada 20 × 50 com φ_long = 16 mm no dimensionamento e só a ø12,5 na escolha da bitola por seção."""
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(Q, L), _freq(_biapoiada(Q_FREQ, L))))
    res = dm.dimensionar_viga(_viga([0.0, L]), esf, dataclasses.replace(_par(), phi_long=16.0))
    arm = am.armar_viga(res, am.ParametrosArmacao(bitolas_flexao=(12.5,)))
    n = sum(b.qtd for b in arm.barras if b.face == am.INFERIOR and b.s0 <= L / 2 <= b.s1)
    assert n == 4 and {b.phi for b in arm.barras if b.face == am.INFERIOR} == {12.5}
    return res, arm, esf


def test_fissuracao_com_a_bitola_da_barra(armada):
    res, arm, esf = armada
    r = fs.verificar_fissuracao(res, arm, esf)
    [vao] = [s for s in r.secoes if s.rotulo == "Vão 1" and s.face == am.INFERIOR]
    sigma, wk, _mr = _oraculo(Q_FREQ * L ** 2 / 8 * 100, 4)
    assert (vao.n, vao.phi) == (4, 12.5)
    assert vao.resultado.sigma_s == pytest.approx(sigma, rel=1e-6)
    assert vao.wk == pytest.approx(wk, rel=1e-6)


def test_grelha_com_a_bitola_da_barra(armada):
    res, arm, _esf = armada
    a = sv.armadura_no_trecho(arm, res, 2.0, 3.0)
    assert a.as_inf * 1e4 == pytest.approx(4 * A125, rel=1e-9)          # 4,91 cm²; com ø16 daria 8,04
    assert a.c_inf * 100 == pytest.approx(2.5 + 0.5 + 1.25 / 2, rel=1e-9)
    assert a.as_sup == 0.0                                              # só porta-estribos em cima


def test_grelha_com_a_armadura_do_tqs(armada):
    """2 ø12,5 + 2 ø10 do desenho do TQS (sem MRd nas barras): As = 2·1,227 + 2·0,785 cm², c da camada da ø12,5."""
    res, arm, _esf = armada

    def barra(face, qtd, phi, papel=am.PRINCIPAL):
        return am.BarraViga(face, qtd, phi, 0.0, L, 0.0, 0.0, "TQS", papel=papel)
    tqs = dataclasses.replace(arm, barras=[barra(am.INFERIOR, 2, 12.5), barra(am.INFERIOR, 2, 10.0),
                                           barra(am.SUPERIOR, 2, 8.0), barra(am.PELE, 2, 8.0, am.PELE)],
                              estribos=[dataclasses.replace(e, phi=5.0) for e in arm.estribos], origem="TQS", marcas={})
    a = sv.armadura_no_trecho(tqs, res, 2.0, 3.0)
    assert a.as_inf * 1e4 == pytest.approx(2 * A125 + 2 * math.pi / 4, rel=1e-9)
    assert a.c_inf * 100 == pytest.approx(2.5 + 0.5 + 1.25 / 2, rel=1e-9)
    assert a.as_sup * 1e4 == pytest.approx(2 * math.pi * 0.8 ** 2 / 4, rel=1e-9)
