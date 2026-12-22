"""VT.2b (D-1790): abertura de fissuras da viga com a armadura importada do TQS.

A armação importada (`tqs.armadura_vigas.armacao_importada`, `origem = "TQS"`) não marca o MRd das barras
(`mrd_barra = 0`); antes desta fatia a fissuração contava só as barras com MRd e essas vigas ficavam sem a
verificação («Menos de 2 barras principais (0)»). Agora entram todas as barras longitudinais da face tracionada que
passam no ponto (a pele não), cada uma com a bitola dela.

Oráculo à mão, escrito no próprio teste (17.3.3.2, como em test_vigas_v4b2_fissuracao.py):
- Ecs = αi·αE·5600·√fck (8.2.8), αe = Es/Ecs, Es = 210 GPa (8.3.5);
- estádio II com As no centroide d: bw·x²/2 = αe·As·(d − x), I2 = bw·x³/3 + αe·As·(d − x)²;
- σs = αe·M·(d1 − x)/I2 na camada mais afastada da linha neutra (d1);
- wk1 = φ/(12,5·η1)·σs/Es·(4/ρr + 45), wk2 = φ/(12,5·η1)·σs/Es·3σs/fctm, η1 = 2,25, ρr = As/(bw·mín(a + 7,5φ; h − x)),
  a = profundidade, a partir da face tracionada, da camada mais interna;
- arranjo pelo 18.3.2.2: ah,min = máx(2 cm; φ; 1,2·dmáx), av,min = máx(2 cm; φ; 0,5·dmáx), brita 19 mm; camada 1 a
  c + φt + φ/2 da face, camada 2 a mais φ + av,min.
Bitolas diferentes (HIPÓTESE CONSERVADORA da D-1790): o arranjo com a maior bitola, as barras mais grossas nas
posições mais internas (menor d) e a maior bitola no wk.
O momento frequente é o da biapoiada de 5 m com 14 kN/m: M = 14·5²/8 = 43,75 kN·m no meio do vão.
"""
from __future__ import annotations

import dataclasses
import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import fissuracao as fs

from tests.test_vigas_v4b2_fissuracao import BW, FCK, H, _biapoiada_com, _oraculo

# D-2250/D-2251: oráculos à mão pela norma (wk = a menor; mínimo da T sobre Ac)
pytestmark = pytest.mark.usefixtures("vigas_norma_antes_d2250")


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    """Oráculos à mão sem a abertura do vibrador (D-540), como em test_vigas_v4b2_fissuracao.py."""
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


C, PHI_T = 2.5, 0.5                                          # cm
M_MEIO = 4375.0                                              # kN·cm


def _a(phi_mm: float) -> float:
    return math.pi * (phi_mm / 10.0) ** 2 / 4.0


def _barra(face, qtd, phi, s0=0.0, s1=5.0, papel=am.PRINCIPAL):
    return am.BarraViga(face, qtd, phi, s0, s1, 0.0, 0.0, "importado do TQS", papel=papel)


def _do_tqs(arm, inferiores, superiores=((2, 8.0),)):
    """A armação do V.6 trocada pelas barras «do TQS» (sem MRd), como a `armacao_importada` deixa."""
    barras = [_barra(am.INFERIOR, q, p) for q, p in inferiores] + [_barra(am.SUPERIOR, q, p) for q, p in superiores]
    assert all(b.mrd_barra == 0 for b in barras)
    return dataclasses.replace(arm, barras=barras, origem="TQS")


def _estadio2(as_, d, d1, a_int, phi, m):
    """(σs kN/cm², wk mm) à mão, retangular bw × H."""
    ecs = (0.8 + 0.2 * FCK / 80) * 5600 * math.sqrt(FCK)
    ae = 210_000 / ecs
    x = (-ae * as_ + math.sqrt((ae * as_) ** 2 + 2 * BW * ae * as_ * d)) / BW
    i2 = BW * x ** 3 / 3 + ae * as_ * (d - x) ** 2
    sigma = ae * m * (d1 - x) / i2
    fctm = 0.3 * FCK ** (2 / 3)
    rho = as_ / (BW * min(a_int + 7.5 * phi / 10, H - x))
    base = phi / (12.5 * 2.25) * sigma / 21_000
    return sigma, min(base * (4 / rho + 45), base * 3 * sigma / (fctm / 10))


def _meio(r):
    [vao] = [s for s in r.secoes if s.rotulo == "Vão 1" and s.face == am.INFERIOR]
    assert vao.m_freq == pytest.approx(M_MEIO / 100)
    return vao


def test_importada_sem_mrd_passa_a_ser_verificada():
    """4 ø12,5 do TQS embaixo (sem MRd): o mesmo resultado das 4 ø12,5 da armação do Estructo (oráculo do V.4b2a), e
    nenhum aviso de «Menos de 2 barras principais»."""
    res, arm, esf = _biapoiada_com(14.0)
    tqs = _do_tqs(arm, [(4, 12.5)])
    r = fs.verificar_fissuracao(res, tqs, esf)
    vao = _meio(r)
    sigma, wk, _mr = _oraculo(M_MEIO, 4)
    assert vao.n == 4 and vao.phi == 12.5
    assert vao.resultado.sigma_s == pytest.approx(sigma, rel=1e-6)
    assert vao.resultado.wk == pytest.approx(wk, rel=1e-6)
    assert not any("Menos de 2 barras" in a for a in r.avisos)


def test_antes_a_importada_ficava_sem_verificar():
    """A mesma armação sem a marca de origem (como a fissuração a via antes): 0 barras com MRd, nada verificado."""
    res, arm, esf = _biapoiada_com(14.0)
    sem_origem = dataclasses.replace(_do_tqs(arm, [(4, 12.5)]), origem="")
    r = fs.verificar_fissuracao(res, sem_origem, esf)
    assert all(s.resultado is None for s in r.secoes if s.face == am.INFERIOR)
    assert any("Menos de 2 barras principais (0)" in a for a in r.avisos)


def test_bitolas_diferentes_numa_camada():
    """2 ø12,5 + 2 ø10 (TQS mistura bitolas na face): 4 barras numa camada pelo arranjo de ø12,5
    (14 cm livres ≥ 4·1,25 + 3·2,28), a = 2,5 + 0,5 + 0,625 = 3,625 cm, As = 2·1,227 + 2·0,785 cm², φ = 12,5 no wk."""
    res, arm, esf = _biapoiada_com(14.0)
    r = fs.verificar_fissuracao(res, _do_tqs(arm, [(2, 12.5), (2, 10.0)]), esf)
    vao = _meio(r)
    a1 = C + PHI_T + 1.25 / 2
    as_ = 2 * _a(12.5) + 2 * _a(10.0)
    sigma, wk = _estadio2(as_, H - a1, H - a1, a1, 12.5, M_MEIO)
    assert vao.n == 4 and vao.phi == 12.5
    assert vao.resultado.sigma_s == pytest.approx(sigma, rel=1e-6)
    assert vao.resultado.wk == pytest.approx(wk, rel=1e-6)


def test_bitolas_diferentes_em_duas_camadas_grossas_por_dentro():
    """3 ø16 + 3 ø10 em bw = 20: com ø16, ah,min = 2,28 cm, cabem ⌊(14 + 2,28)/(1,6 + 2,28)⌋ = 4 por camada → 4 + 2.
    Camada 1 a a1 = 2,5 + 0,5 + 0,8 = 3,8 cm, camada 2 a a2 = 3,8 + 1,6 + 2,0 = 7,4 cm (av,min = 2 cm).
    Hipótese conservadora: as 2 posições de dentro com ø16, a camada 1 com 1 ø16 + 3 ø10;
    d = H − (2·A16·a2 + (A16 + 3·A10)·a1)/As, d1 = H − a1, Acr com a2."""
    res, arm, esf = _biapoiada_com(14.0)
    r = fs.verificar_fissuracao(res, _do_tqs(arm, [(3, 10.0), (3, 16.0)]), esf)
    vao = _meio(r)
    a1, a2 = 3.8, 7.4
    as_ = 3 * _a(16.0) + 3 * _a(10.0)
    d = H - (2 * _a(16.0) * a2 + (_a(16.0) + 3 * _a(10.0)) * a1) / as_
    sigma, wk = _estadio2(as_, d, H - a1, a2, 16.0, M_MEIO)
    assert vao.n == 6 and vao.phi == 16.0
    assert vao.resultado.sigma_s == pytest.approx(sigma, rel=1e-6)
    assert vao.resultado.wk == pytest.approx(wk, rel=1e-6)
    # a favor da segurança: os ø16 por fora (2 ø10 dentro, 3 ø16 + 1 ø10 na camada 1) dariam d maior
    assert d < H - (2 * _a(10.0) * a2 + (3 * _a(16.0) + _a(10.0)) * a1) / as_


def test_barras_da_face_no_ponto_sem_pele_e_so_as_que_passam():
    """Entram as barras longitudinais da face que passam no ponto (o TQS não separa porta-estribo de negativo); a pele
    e a barra que termina antes do ponto ficam de fora; da maior para a menor bitola."""
    res, arm, esf = _biapoiada_com(14.0)
    tqs = _do_tqs(arm, [(2, 10.0), (2, 12.5)])
    tqs = dataclasses.replace(tqs, barras=tqs.barras + [_barra(am.INFERIOR, 2, 16.0, 0.0, 1.0),
                                                        _barra(am.PELE, 2, 8.0, papel=am.PELE)])
    assert fs.bitolas_tracionadas(tqs, am.INFERIOR, 2.5, 12.5) == (12.5, 12.5, 10.0, 10.0)
    assert fs.bitolas_tracionadas(tqs, am.INFERIOR, 0.5, 12.5) == (16.0, 16.0, 12.5, 12.5, 10.0, 10.0)
    assert fs.bitolas_tracionadas(tqs, am.SUPERIOR, 2.5, 12.5) == (8.0, 8.0)


def test_armacao_do_estructo_nao_muda():
    """Sem origem TQS, as barras com MRd e a bitola do V.5, como antes (o oráculo do V.4b2a continua valendo)."""
    res, arm, esf = _biapoiada_com(14.0)
    assert fs.bitolas_tracionadas(arm, am.INFERIOR, 2.5, 12.5) == (12.5,) * am._n_barras(arm.barras, am.INFERIOR, 2.5)
    vao = _meio(fs.verificar_fissuracao(res, arm, esf))
    sigma, wk, _ = _oraculo(M_MEIO, vao.n)
    assert vao.resultado.wk == pytest.approx(wk, rel=1e-6)


def test_ponta_da_barra_do_tqs_antes_do_cobrimento_sem_aviso():
    """VT.2c (D-1791): a barra do TQS termina 1 a 3 cm antes do cobrimento do Estructo na ponta da viga (OBRA-2 V17:
    barras de −0,039 m com a viga de −0,07 m e c = 2 cm). Entre a ponta da barra e o cobrimento não há o que
    verificar; a 5 cm, a falta de barra continua avisada."""
    res, arm, esf = _biapoiada_com(14.0)
    ini, fim = res.entrada.s_inicio + C / 100, res.entrada.s_fim - C / 100
    tqs = _do_tqs(arm, [])
    perto = dataclasses.replace(tqs, barras=[_barra(am.INFERIOR, 2, 12.5, ini + 0.02, fim - 0.02)])
    r = fs.verificar_fissuracao(res, perto, esf)
    assert not any("Menos de 2 barras" in a and "inferior" in a for a in r.avisos)
    assert fs._alem_da_ponta(perto, am.INFERIOR, ini) and not fs._alem_da_ponta(perto, am.INFERIOR, 2.5)
    longe = dataclasses.replace(tqs, barras=[_barra(am.INFERIOR, 2, 12.5, 0.6, fim - 0.02)])
    assert not fs._alem_da_ponta(longe, am.INFERIOR, 0.3)
