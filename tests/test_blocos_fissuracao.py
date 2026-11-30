"""Q.6e: abertura de fissuras nos tirantes do bloco (NBR 6118:2023, 17.3.3.2), com cálculo à mão no teste."""
from __future__ import annotations

import math

import pytest

from estructo import avisos as av
from estructo.fundacoes.blocos import fissuracao as fs
from estructo.fundacoes.blocos.cargas import ELU, FREQUENTE, Combinacao
from estructo.fundacoes.blocos.criterios import parametros
from tests.test_blocos_bielas import bloco_quatro, so_n


def test_abertura_a_mao():
    """T = 300 kN em 5 ø16 a 15 cm, c = 5 cm, fck 30, CA-50.
    - As = 5·π·1,6²/4 = 10,053 cm²; σs = 300/10,053 = 29,842 kN/cm² (298 MPa);
    - Acri = mín(15; 15·1,6 = 24)·(5 + 0,8 + 7,5·1,6) = 15·17,8 = 267 cm²; ρri = 2,0106/267 = 0,0075304;
    - fctm = 0,3·30^(2/3) = 2,8965 MPa; η1 = 2,25; Es = 21000 kN/cm²;
    - base = 16/(12,5·2,25)·29,842/21000 = 0,56889·0,0014211 = 0,00080844;
    - wk1 = base·(4/0,0075304 + 45) = 0,00080844·576,18 = 0,4658 mm;
    - wk2 = base·3·29,842/0,28965 = 0,00080844·309,08 = 0,2499 mm; wk = 0,2499 ≤ 0,3: atende."""
    r = fs.abertura(300.0, 5, 16.0, 15.0, 5.0, 30.0)
    a = math.pi * 1.6 ** 2 / 4
    sigma = 300 / (5 * a)
    assert r.sigma_s == pytest.approx(sigma, rel=1e-12) and sigma == pytest.approx(29.842, rel=1e-4)
    assert r.acri == pytest.approx(267.0, rel=1e-12)
    rho = a / 267.0
    assert r.rho_r == pytest.approx(rho, rel=1e-12)
    fctm = 0.3 * 30 ** (2 / 3)
    base = 16 / (12.5 * 2.25) * sigma / 21000
    assert r.wk1 == pytest.approx(base * (4 / rho + 45), rel=1e-9)
    assert r.wk2 == pytest.approx(base * 3 * sigma / (fctm / 10), rel=1e-9)
    assert r.wk1 == pytest.approx(0.4658, abs=2e-4) and r.wk2 == pytest.approx(0.2499, abs=2e-4)
    assert r.wk == r.wk2 and r.ok


def test_espacamento_largo_limita_a_15_fi_e_excesso_reprova():
    """s = 30 cm > 15φ = 24 cm: largura de 24 cm (Acri = 24·17,8 = 427,2 cm²). Com T = 600 kN em 5 ø16, σs = 59,68
    kN/cm²: wk2 = 4·0,2499 = 1,00 mm (wk2 ∝ σs²) > 0,3 mm, reprova."""
    r = fs.abertura(600.0, 5, 16.0, 30.0, 5.0, 30.0)
    assert r.acri == pytest.approx(24.0 * 17.8, rel=1e-12)
    assert r.wk2 == pytest.approx(4 * fs.abertura(300.0, 5, 16.0, 15.0, 5.0, 30.0).wk2, rel=1e-9)
    assert not r.ok


def test_tracao_frequente_da_trelica():
    """Combinação frequente com Nk,freq = 1500 kN no bloco de 4 estacas, com os critérios do teste de Blévot (β = 1,
    tg θ mínima 1, d' = c + φ/2 = 0,05 + 0,05 = 0,10 m com φ de 100 mm só para fixar d = 1,00 m): cada tirante de lado
    = N·(2e − ap)/(16·d) = 1500·(2·1,5 − 0,4)/16 = 243,75 kN. A combinação ELU não entra."""
    from dataclasses import replace
    crit = replace(parametros(), beta=1.0, tg_min=1.0, phi_d_linha=100.0, braco="β·d")   # Blévot, β·d (D-706)
    b = bloco_quatro()
    freq = Combinacao("FREQ1", FREQUENTE, (), so_n(1500), False)
    elu = Combinacao("ELU1", ELU, (), so_n(3000), False)
    t = fs.tracoes_frequentes(b, [freq, elu], crit)
    assert set(t) == {("x", -0.75), ("x", 0.75), ("y", -0.75), ("y", 0.75)}
    for f, nome in t.values():
        assert nome == "FREQ1"
        assert f == pytest.approx(1500 * (2 * 1.5 - 0.4) / 16 / 1.0, rel=1e-6)


@pytest.mark.parametrize("args", [(100.0, 0, 16.0, 15.0, 5.0, 30.0), (100.0, 3, 16.0, 15.0, 5.0, 30.0, 450.0)])
def test_entradas_invalidas(args):
    with pytest.raises(ValueError):
        fs.abertura(*args)


# ------------------------------------------------------------------- Q.6e na Central: com a armação adotada (BLO-21)
def _armacao_faixas(n, phi=16.0):
    from estructo.fundacoes.blocos.armacao import ArmacaoBloco, Peca
    pecas = [Peca(f"faixa {d}", phi, n, None, (50, 250, 50), posicao=p) for d in ("x", "y") for p in (-0.75, 0.75)]
    return ArmacaoBloco("B", tuple(pecas))


def _crit_blevot():
    from dataclasses import replace
    return replace(parametros(), beta=1.0, tg_min=1.0, phi_d_linha=100.0, braco="β·d")   # Blévot, β·d (D-706)


def test_armacao_adotada_a_mao():
    """Bloco de 4 estacas ø40 (cobrimento e embutimento 5 cm, C25), FREQ com 1500 kN: T = 243,75 kN em cada lado (Blévot,
    `test_tracao_frequente_da_trelica`), faixas de 5 ø16 sobre as estacas. Espaçamento = 1,2·40/(5 − 1) = 12 cm
    (< 15φ = 24 cm): Acri = 12·(5 + 0,8 + 12) = 213,6 cm².
    - As = 10,053 cm²; σs = 243,75/10,053 = 24,247 kN/cm²; ρri = 2,0106/213,6 = 0,0094131;
    - base = 16/(12,5·2,25)·24,247/21000 = 0,00065684;
    - fctm = 0,3·25^(2/3) = 2,5650 MPa;
    - wk1 = base·(4/0,0094131 + 45) = 0,3087 mm; wk2 = base·3·24,247/0,25650 = 0,1863 mm; wk = 0,186 ≤ 0,3."""
    freq = Combinacao("FREQ1", FREQUENTE, (), so_n(1500), False)
    conf = fs.verificar_armacao(bloco_quatro(), _armacao_faixas(5), [freq], _crit_blevot())
    assert len(conf.tirantes) == 4 and not conf.excedidas and not conf.avisos
    a = math.pi * 1.6 ** 2 / 4
    sigma = 243.75 / (5 * a)
    rho = a / (12.0 * (5 + 0.8 + 12))
    base = 16 / (12.5 * 2.25) * sigma / 21000
    for t in conf.tirantes:
        assert t.s == pytest.approx(12.0) and t.combinacao == "FREQ1"
        assert t.wk1 == pytest.approx(base * (4 / rho + 45), rel=1e-6)
        assert t.wk2 == pytest.approx(base * 3 * sigma / (0.3 * 25 ** (2 / 3) / 10), rel=1e-6)
        assert t.wk1 == pytest.approx(0.3087, abs=2e-4) and t.wk == pytest.approx(0.1863, abs=2e-4)


def test_armacao_adotada_reprova_e_vai_a_central():
    """3 ø16: σs = 243,75/6,032 = 40,41 kN/cm²; s = 1,2·40/2 = 24 cm = 15φ; wk2 ∝ σs² = 0,1863·(5/3)² = 0,517 mm
    > 0,3 mm: BLO-21 (erro, como o VIG-07 das vigas)."""
    from estructo.fundacoes.blocos import central
    freq = Combinacao("FREQ1", FREQUENTE, (), so_n(1500), False)
    conf = fs.verificar_armacao(bloco_quatro(), _armacao_faixas(3), [freq], _crit_blevot())
    assert len(conf.excedidas) == 4
    assert conf.excedidas[0].wk == pytest.approx(0.1863 * (5 / 3) ** 2, rel=2e-3)
    avs = central.com_fissuracao([], "B1", "b1", "fund", None, conf)
    assert [a.codigo for a in avs] == ["BLO-21"] and avs[0].gravidade == av.ERRO
    assert "0,517" in avs[0].mensagem and "limite 0,3" in avs[0].mensagem


def test_sem_frequente_ou_sem_faixa_vira_aviso():
    from estructo.fundacoes.blocos import central
    from estructo.fundacoes.blocos.armacao import ArmacaoBloco
    elu = Combinacao("ELU1", ELU, (), so_n(3000), False)
    conf = fs.verificar_armacao(bloco_quatro(), _armacao_faixas(5), [elu], _crit_blevot())
    assert not conf.tirantes and "sem combinação frequente" in conf.avisos[0]
    freq = Combinacao("FREQ1", FREQUENTE, (), so_n(1500), False)
    conf = fs.verificar_armacao(bloco_quatro(), ArmacaoBloco("B", ()), [freq], _crit_blevot())
    assert len(conf.avisos) == 4 and all("não verificada" in a for a in conf.avisos)
    assert [a.codigo for a in central.com_fissuracao([], "B1", "b1", "fund", None, conf)] == ["BLO-14"]


@pytest.mark.parametrize("caa, lim", [("I", 0.4), ("II", 0.3), ("III", 0.3), ("IV", 0.2), ("?", 0.2)])
def test_limite_pela_caa(caa, lim):
    assert fs.wk_limite(caa) == lim
