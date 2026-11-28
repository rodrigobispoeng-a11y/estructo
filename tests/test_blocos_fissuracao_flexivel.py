"""Q.6e3: abertura de fissuras do bloco flexível pelo modelo sólido (`fissuracao.verificar_flexivel`).
Oráculos: estádio II e 17.3.3.2 à mão; o momento do sólido limitado pela estática da parte isolada."""
from __future__ import annotations

import math

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import fissuracao as fs
from estructo.fundacoes.blocos.cargas import ELU, FREQUENTE, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def test_estadio2_a_mao():
    """b = 100, d = 45 cm, As = 5 cm², αe = 8, M = 100 kN·m:
    k = αe·As/b = 0,4; x = k·(−1 + √(1 + 2d/k)) = 0,4·(√226 − 1) = 5,6133 cm;
    I = 100·5,6133³/3 + 8·5·39,3867² = 5895,7 + 62052,5 = 67948,2 cm⁴;
    σs = 8·10000·39,3867/67948,2 = 46,373 kN/cm²."""
    x, i, s = fs.sigma_estadio2(100.0, 100.0, 45.0, 5.0, 8.0)
    assert x == pytest.approx(5.6133, abs=1e-4)
    assert i == pytest.approx(67948.2, abs=0.1)
    assert s == pytest.approx(46.373, abs=1e-3)


def test_alfa_e_c25_granito():
    """Ecs de 8.2.8 (C25, granito, αE = 1): Eci = 5600·√25 = 28000 MPa, αi = 0,8 + 0,2·25/80 = 0,8625,
    Ecs = 24150 MPa; αe = 210000/24150 = 8,6957."""
    assert fs.alfa_e(25.0) == pytest.approx(210000 / 24150, rel=1e-4)


def _bloco():
    """2,0 × 2,0 × 0,5 m, quatro estacas ø0,4 em (±0,6; ±0,6), pilar 0,4 × 0,4 no centro, C25, c = 5 cm."""
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)], 1))
    return Bloco("B", ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)), 0.5, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), cobrimento=0.05)


def _armacao(phi=10.0, s=15):
    return ar.ArmacaoBloco("B", (ar.Peca("malha x", phi, 13, s, (40, 190, 40), marca=1),
                                 ar.Peca("malha y", phi, 13, s, (40, 190, 40), marca=2)), (), False)


def test_fissuracao_do_flexivel_pelo_solido():
    """N = 800 kN frequente, sem peso próprio; por simetria cada estaca leva 200 kN. Fora do pilar (0,2 ≤ s ≤ 0,6) a
    parte isolada dá M(s) = 2·200·(0,6 − s): na face, 160 kN·m; a seção S1 (0,15·a dentro da face) e o centro do pilar
    ficam abaixo de 2·200·0,6 = 240 kN·m (carga do pilar distribuída). Então 160 ≤ M ≤ 240 kN·m (com 0,1 % para as
    molas horizontais fracas das estacas, `solido.KT_FRACA`).
    Na seção (b = 200 cm): ø10 C/15 → As = 0,7854·200/15 = 10,472 cm²; d = 50 − 5 − 0,5 = 44,5 cm; αe = 8,6957.
    σs(160) e σs(240) pelo estádio II limitam o σs da pior seção; e o wk confere com 17.3.3.2:
    Acri = mín(15; 15)·(5 + 0,5 + 7,5) = 195 cm², ρri = 0,7854/195, η1 = 2,25, fctm = 0,3·25^(2/3) = 2,565 MPa."""
    carga = Carregamento("F1", {"P1": Esforcos(N=800.0)}, com_peso_proprio=False)
    conf = fs.verificar_flexivel(_bloco(), _armacao(), [Combinacao("F1", FREQUENTE, (), carga, False)], wk_lim=0.3)
    assert not conf.avisos
    t = {f.linha[0]: f for f in conf.tirantes}
    assert set(t) == {"malha x", "malha y"}
    ae = 210000 / 24150
    as_t = math.pi / 4 * 200 / 15
    lo = fs.sigma_estadio2(160.0, 200.0, 44.5, as_t, ae)[2]
    hi = fs.sigma_estadio2(240.0, 200.0, 44.5, as_t, ae)[2]
    for f in t.values():
        assert lo * (1 - 1e-3) <= f.sigma_s <= hi * (1 + 1e-3)          # 0,1 %: as molas fracas do sólido
        assert f.acri == pytest.approx(195.0)
        base = 10 / (12.5 * 2.25) * f.sigma_s / 21000
        assert f.wk1 == pytest.approx(base * (4 / (0.785398 / 195) + 45), rel=1e-4)
        assert f.wk2 == pytest.approx(base * 3 * f.sigma_s / (0.3 * 25 ** (2 / 3) / 10), rel=1e-4)
    assert t["malha x"].sigma_s == pytest.approx(t["malha y"].sigma_s, rel=1e-3)       # simetria


def test_sem_frequente_ou_sem_malha():
    carga = Carregamento("U", {"P1": Esforcos(N=800.0)})
    assert "sem combinação frequente" in fs.verificar_flexivel(
        _bloco(), _armacao(), [Combinacao("U", ELU, (), carga, False)]).avisos[0]
    vazio = ar.ArmacaoBloco("B", (), (), False)
    conf = fs.verificar_flexivel(_bloco(), vazio, [Combinacao("F", FREQUENTE, (), carga, False)])
    assert not conf.tirantes and len(conf.avisos) == 2
