"""VT.2 (D-1680): abertura de fissuras da viga do edifício com a mesa colaborante (seção T).

Oráculo à mão, escrito no próprio teste (NBR 6118:2023, 17.3.1 e 17.3.3.2), para a T com a mesa comprimida:
- Ecs = αi·αE·5600·√fck (8.2.8), granito αE = 1; αe = Es/Ecs, Es = 210 GPa (8.3.5);
- estádio II da T: com x ≤ hf vale a retangular de largura bf, bf·x²/2 = αe·As·(d − x); com x > hf,
  bf·hf·(x − hf/2) + bw·(x − hf)²/2 = αe·As·(d − x) (Bastos, «Fundamentos do concreto armado», UNESP, flexão em T;
  Carvalho e Figueiredo Filho, «Cálculo e detalhamento...», 4ª ed., cap. 4); I2 pelos retângulos com Steiner;
- σs = αe·M·(d − x)/I2;
- Mr = α·fctk,inf·Ic/yt, α = 1,2 na T com a mesa comprimida (17.3.1), fctk,inf = 0,7·fctm, fctm = 0,3·fck^(2/3),
  Ic e yt (da fibra de baixo) da T bruta;
- wk = mín(wk1; wk2), ρr = As/(bw·mín(d′ + 7,5φ; h − x)), η1 = 2,25.
No negativo (mesa tracionada) a seção é a retangular da alma (hipótese conservadora da D-1680): Mr = 1,5·fctk,inf·bw·h²/6.
"""
from __future__ import annotations

import dataclasses
import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import fissuracao as fs
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v4b2_fissuracao import D, D_LIN, FCK, H, _freq
from tests.test_vigas_v6_armacao import A1, _biapoiada, _dois_vaos, _par, _viga

# D-2250/D-2251: oráculos à mão pela norma (wk = a menor; mínimo da T sobre Ac)
pytestmark = pytest.mark.usefixtures("vigas_norma_antes_d2250")


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    """Mesmo arranjo dos oráculos de test_vigas_v4b2_fissuracao.py (sem a abertura do vibrador, D-540)."""
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


BW, BF, HF = 20.0, 60.0, 10.0                              # cm: abas de 20 cm de cada lado, laje de 10 cm


def _fctm() -> float:
    return 0.3 * FCK ** (2 / 3)


def _ae() -> float:
    return 210_000 / ((0.8 + 0.2 * FCK / 80) * 5600 * math.sqrt(FCK))


def _mr_t() -> float:
    """kN·m: Mr da T bruta com a mesa comprimida (α = 1,2), yt da fibra de baixo."""
    a_alma, a_abas = BW * H, (BF - BW) * HF
    yc = (a_alma * H / 2 + a_abas * HF / 2) / (a_alma + a_abas)          # do topo
    ic = BW * H ** 3 / 12 + a_alma * (H / 2 - yc) ** 2 + (BF - BW) * HF ** 3 / 12 + a_abas * (HF / 2 - yc) ** 2
    return 1.2 * 0.7 * _fctm() / 10 * ic / (H - yc) / 100


def _oraculo_t(m_kncm: float, n: int) -> tuple[float, float, float]:
    """(x cm, σs kN/cm², wk mm) de n φ12,5 numa camada a d, na T com a mesa comprimida."""
    ae, as_ = _ae(), n * A1
    # x ≤ hf: bf·x²/2 + αe·As·x − αe·As·d = 0
    x = (-ae * as_ + math.sqrt((ae * as_) ** 2 + 2 * BF * ae * as_ * D)) / BF
    if x <= HF:
        i2 = BF * x ** 3 / 3 + ae * as_ * (D - x) ** 2
    else:                                   # bw/2·x² + [(bf − bw)·hf + αe·As]·x − [(bf − bw)·hf²/2 + αe·As·d] = 0
        a, b, c = BW / 2, (BF - BW) * HF + ae * as_, -((BF - BW) * HF ** 2 / 2 + ae * as_ * D)
        x = (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)
        i2 = (BW * x ** 3 / 3 + (BF - BW) * HF ** 3 / 12 + (BF - BW) * HF * (x - HF / 2) ** 2
              + ae * as_ * (D - x) ** 2)
    sigma = ae * m_kncm * (D - x) / i2
    rho = as_ / (BW * min(D_LIN + 7.5 * 1.25, H - x))
    base = 12.5 / (12.5 * 2.25) * sigma / 21_000
    return x, sigma, min(base * (4 / rho + 45), base * 3 * sigma / (_fctm() / 10))


def _com_mesa(viga, *trechos):
    """Mesa da grelha por trecho: (s0, s1, aba de cada lado em m, hf em m)."""
    return dataclasses.replace(viga, mesas=tuple((s0, s1, b, hf, b, hf) for s0, s1, b, hf in trechos))


def _biapoiada_t(q_freq: float, q: float = 24.0, L: float = 5.0):
    viga = _com_mesa(_viga([0.0, L]), (-0.1, L + 0.1, (BF - BW) / 200, HF / 100))
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(q, L), _freq(_biapoiada(q_freq, L))))
    res = dm.dimensionar_viga(viga, esf, _par())
    return res, am.armar_viga(res), esf


def test_t_positivo_pelo_oraculo():
    """Biapoiada de 5 m, q frequente 14 kN/m: Mfreq = 43,75 kN·m no meio, T 20/60 × 50 com hf = 10 cm."""
    res, arm, esf = _biapoiada_t(14.0)
    r = fs.verificar_fissuracao(res, arm, esf)
    [vao] = [s for s in r.secoes if s.rotulo == "Vão 1" and s.face == am.INFERIOR]
    assert vao.s == pytest.approx(2.5) and vao.m_freq == pytest.approx(43.75)
    n = am._n_barras(arm.barras, am.INFERIOR, 2.5)
    assert vao.n == n and n >= 2
    x, sigma, wk = _oraculo_t(4375.0, n)
    f = vao.resultado
    assert f.alpha == 1.2 and f.mr / 100 == pytest.approx(_mr_t(), rel=1e-9) and f.fissurada
    assert f.e2.x == pytest.approx(x, rel=1e-6)
    assert f.sigma_s == pytest.approx(sigma, rel=1e-6)
    assert vao.wk == pytest.approx(wk, rel=1e-6)


def test_t_da_menos_abertura_que_a_retangular_com_a_mesma_armadura():
    """Mesma armação, sem mesa: a linha neutra desce e σs cresce (17.3.3.2)."""
    res, arm, esf = _biapoiada_t(14.0)
    ret = dataclasses.replace(res, entrada=dataclasses.replace(res.entrada, mesas=()))
    r_t = fs.verificar_fissuracao(res, arm, esf)
    r_r = fs.verificar_fissuracao(ret, arm, esf)
    [t] = [s for s in r_t.secoes if s.rotulo == "Vão 1" and s.face == am.INFERIOR]
    [q] = [s for s in r_r.secoes if s.rotulo == "Vão 1" and s.face == am.INFERIOR]
    assert t.resultado.sigma_s < q.resultado.sigma_s and t.wk < q.wk and q.resultado.alpha == 1.5


def test_negativo_fica_retangular():
    """Contínua de dois vãos de 5 m com mesa: o negativo de P2 (mesa tracionada) usa a retangular da alma
    (D-1680): Mr = 1,5·0,7·fctm·bw·h²/6."""
    q, qf, L = 24.0, 14.0, 5.0
    viga = _com_mesa(_viga([0.0, L, 2 * L]), (-0.1, 2 * L + 0.1, (BF - BW) / 200, HF / 100))
    esf = EsforcoViga("V1", DIGITADO, (_dois_vaos(q, L), _freq(_dois_vaos(qf, L))))
    res = dm.dimensionar_viga(viga, esf, _par())
    r = fs.verificar_fissuracao(res, am.armar_viga(res), esf)
    [ap] = [s for s in r.secoes if s.rotulo == "Apoio P2" and s.face == am.SUPERIOR]
    mr_ret = 1.5 * 0.7 * _fctm() / 10 * BW * H ** 2 / 6 / 100
    assert ap.resultado.alpha == 1.5 and ap.resultado.mr / 100 == pytest.approx(mr_ret, rel=1e-9)
    [v1] = [s for s in r.secoes if s.rotulo == "Vão 1" and s.face == am.INFERIOR]
    assert v1.resultado.alpha == 1.2 and v1.resultado.mr / 100 == pytest.approx(_mr_t(), rel=1e-9)


def test_mesa_sobre_o_apoio_e_a_menor_dos_vizinhos():
    """Vão 1 com abas de 0,30 m, vão 2 com 0,15 m (hf 0,10): sobre P2 vale a do vão 2 (menos mesa, Mr menor); um
    vizinho sem mesa deixa o apoio retangular."""
    viga = _com_mesa(_viga([0.0, 5.0, 10.0]), (-0.1, 5.0, 0.15, 0.10), (5.0, 10.1, 0.075, 0.10))
    p2 = viga.apoios[1]
    assert fs.mesa_fissuracao(viga, p2.centro) == pytest.approx((0.15, 0.10, 0.075))
    assert fs.mesa_fissuracao(viga, 2.5) == pytest.approx((0.30, 0.10, 0.15))
    sem = _com_mesa(_viga([0.0, 5.0, 10.0]), (-0.1, 5.0, 0.15, 0.10), (5.0, 10.1, 0.0, 0.0))
    assert fs.mesa_fissuracao(sem, sem.apoios[1].centro) is None
    s = fs.secao_fissuracao(viga, 2.5, BW, H, True)
    assert (s.bw, s.bf, s.hf) == pytest.approx((20.0, 50.0, 10.0))
    assert fs.secao_fissuracao(viga, 2.5, BW, H, False).bf == BW
