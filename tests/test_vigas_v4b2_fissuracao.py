"""V.4b2a: abertura de fissuras da viga com o momento frequente e a armadura do V.6.

Oráculo à mão, escrito no próprio teste (17.3.3.2, seção retangular com uma camada de barras):
- Ecs = αi·αE·5600·√fck (8.2.8), αi = 0,8 + 0,2·fck/80, granito αE = 1; αe = Es/Ecs com Es = 210 GPa (8.3.5);
- estádio II: bw·x²/2 = αe·As·(d − x), I2 = bw·x³/3 + αe·As·(d − x)², σs = αe·M·(d − x)/I2;
- Mr = 1,5·0,7·fctm·bw·h²/6, fctm = 0,3·fck^(2/3) (17.3.1 e 8.2.5);
- wk1 = φ/(12,5·η1)·σs/Es·(4/ρr + 45), wk2 = φ/(12,5·η1)·σs/Es·3σs/fctm, η1 = 2,25 (CA-50, 9.3.2.1),
  ρr = As/(bw·mín(d′ + 7,5φ; h − x)); wk = mín(wk1; wk2) e wk,lim da Tabela 13.4 (CAA II: 0,3 mm; IV: 0,2 mm).
Os momentos frequentes são os da estática à mão (biapoiada qℓ²/8; contínua de dois vãos com RA = 3qL/8) na seção
verificada; o número de barras é o que a armação do V.6 põe ali (testada em `test_vigas_v6_armacao.py`).
"""
from __future__ import annotations

import dataclasses
import math
from types import SimpleNamespace

import pytest

from estructo import avisos as av
from estructo.vigas import armacao as am
from estructo.vigas import central
from estructo.vigas import dimensionamento as dm
from estructo.vigas import fissuracao as fs
from estructo.vigas.esforcos import DIGITADO, ELS_FREQ, ELU, DiagramaViga, EsforcoViga

from tests.test_vigas_v6_armacao import A1, _biapoiada, _dois_vaos, _par, _viga

# D-2250/D-2251: oráculos à mão pela norma (wk = a menor; mínimo da T sobre Ac)
pytestmark = pytest.mark.usefixtures("vigas_norma_antes_d2250")


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    """Os oráculos deste arquivo foram feitos à mão sem a abertura do vibrador (antes da D-540, 23/11/2026): o arranjo
    aqui segue sem ela; a abertura tem os testes próprios em test_arranjo_vibrador.py."""
    from estructo.vigas import armacao as _am
    monkeypatch.setattr(_am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


FCK, BW, H = 25.0, 20.0, 50.0                              # MPa, cm, cm
D_LIN = 2.5 + 0.5 + 1.25 / 2                               # cm: c + φt + φ/2
D = H - D_LIN


def _freq(diag: DiagramaViga, nome: str = "FREQ1") -> DiagramaViga:
    return dataclasses.replace(diag, nome=nome, tipo=ELS_FREQ)


def _oraculo(m_kncm: float, n: int) -> tuple[float, float, float]:
    """(σs kN/cm², wk mm, Mr kN·m) de n φ12,5 numa camada a d, à mão."""
    ecs = (0.8 + 0.2 * FCK / 80) * 5600 * math.sqrt(FCK)         # MPa
    ae = 210_000 / ecs
    as_ = n * A1
    x = (-ae * as_ + math.sqrt((ae * as_) ** 2 + 2 * BW * ae * as_ * D)) / BW
    assert BW * x ** 2 / 2 == pytest.approx(ae * as_ * (D - x))
    i2 = BW * x ** 3 / 3 + ae * as_ * (D - x) ** 2
    sigma = ae * m_kncm * (D - x) / i2
    fctm = 0.3 * FCK ** (2 / 3)                                 # MPa
    rho = as_ / (BW * min(D_LIN + 7.5 * 1.25, H - x))
    base = 12.5 / (12.5 * 2.25) * sigma / 21_000
    wk = min(base * (4 / rho + 45), base * 3 * sigma / (fctm / 10))
    mr = 1.5 * 0.7 * fctm / 10 * BW * H ** 2 / 6 / 100
    return sigma, wk, mr


def _biapoiada_com(q_freq: float, q: float = 24.0, L: float = 5.0):
    viga = _viga([0.0, L])
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(q, L), _freq(_biapoiada(q_freq, L))))
    res = dm.dimensionar_viga(viga, esf, _par())
    return res, am.armar_viga(res), esf


def test_biapoiada_meio_do_vao_pelo_oraculo():
    """q = 24 kN/m (ELU) e 14 kN/m (frequente), L = 5 m: Mfreq = 14·5²/8 = 43,75 kN·m no meio, com as 4 φ12,5 do V.6
    numa camada. Mr = 22,4 kN·m: fissura."""
    res, arm, esf = _biapoiada_com(14.0)
    r = fs.verificar_fissuracao(res, arm, esf)
    [vao] = [s for s in r.secoes if s.rotulo == "Vão 1" and s.face == am.INFERIOR]
    assert vao.s == pytest.approx(2.5) and vao.m_freq == pytest.approx(43.75)
    assert vao.n == 4 == am._n_barras(arm.barras, am.INFERIOR, 2.5)
    sigma, wk, mr = _oraculo(4375.0, 4)
    f = vao.resultado
    assert f.mr / 100 == pytest.approx(mr, rel=1e-9) and f.fissurada
    assert f.sigma_s == pytest.approx(sigma, rel=1e-6)
    assert vao.wk == pytest.approx(wk, rel=1e-6)
    assert f.wk_lim == 0.3 and vao.ok == (wk <= 0.3) and r.ok == vao.ok
    assert not [a for a in r.avisos if "Abertura" in a]


def test_abaixo_de_mr_nao_fissura():
    """q frequente de 5 kN/m: Mfreq = 15,6 kN·m < Mr = 22,4 kN·m: wk = 0 em toda a viga."""
    res, arm, esf = _biapoiada_com(5.0)
    r = fs.verificar_fissuracao(res, arm, esf)
    _, _, mr = _oraculo(1.0, 4)
    assert 5.0 * 25 / 8 < mr
    assert r.secoes and all(s.wk == 0.0 and s.ok and not s.resultado.fissurada for s in r.secoes)
    assert r.ok and r.avisos == []


def test_acima_do_limite_vira_aviso_e_erro_na_central():
    """Mesma viga com CAA IV (wk,lim = 0,2 mm) e q frequente de 27 kN/m, acima do ELU de propósito (o caso só
    exercita o limite): Mfreq = 84,375 kN·m; o oráculo dá wk > 0,2."""
    res, arm, esf = _biapoiada_com(27.0)
    sigma, wk, _ = _oraculo(8437.5, 4)
    assert wk > 0.2                                           # pré-condição do caso
    r = fs.verificar_fissuracao(res, arm, esf, fs.ParametrosServico(caa="IV"))
    [vao] = r.excedidas
    assert vao.rotulo == "Vão 1" and vao.wk == pytest.approx(wk, rel=1e-6) and vao.resultado.wk_lim == 0.2
    assert not r.ok and any("acima de wk,lim = 0,2 mm" in a and "CAA IV" in a for a in r.avisos)

    ed = SimpleNamespace(pavimentos=[])
    lista = central.avisos_de_vigas(None, ed, [central.ResultadoVigaEdificio("T1", "V1", res, fissuracao=r)])
    [erro] = [a for a in lista if a.codigo == "VIG-07"]
    assert erro.gravidade == av.ERRO and "Vão 1" in erro.mensagem and "limite 0,2 mm" in erro.mensagem
    assert not any("Abertura de fissuras de" in a.mensagem for a in lista if a.codigo == "VIG-06")


def test_continua_negativo_no_centro_do_apoio_sem_trecho_rigido():
    """Dois vãos de 5 m entre centros, pilares de 20 cm, q frequente de 14 kN/m, diagrama sem trecho rígido: o
    negativo de P2 é o pico do centro, M = −q·L²/8 = −43,75 kN·m (D-288 e `momento_no_apoio`: faces e centro, o
    menor), maior em módulo que o da face (RA·u − q·u²/2 com u = 4,9 m: −39,445 kN·m)."""
    q, qf, L = 24.0, 14.0, 5.0
    viga = _viga([0.0, L, 2 * L])
    esf = EsforcoViga("V1", DIGITADO, (_dois_vaos(q, L), _freq(_dois_vaos(qf, L))))
    res = dm.dimensionar_viga(viga, esf, _par())
    arm = am.armar_viga(res)
    r = fs.verificar_fissuracao(res, arm, esf)
    [ap] = [s for s in r.secoes if s.rotulo == "Apoio P2"]
    m_centro = -qf * L ** 2 / 8
    m_face = 3 * qf * L / 8 * 4.9 - qf * 4.9 ** 2 / 2
    assert abs(m_centro) > abs(m_face)
    assert ap.face == am.SUPERIOR and ap.s == pytest.approx(L)
    assert ap.m_freq == pytest.approx(m_centro, rel=1e-9)
    n = am._n_barras(arm.barras, am.SUPERIOR, L)
    assert ap.n == n and 2 <= n <= 4                          # uma camada: o oráculo vale
    sigma, wk, _ = _oraculo(-m_centro * 100, n)
    assert ap.resultado.sigma_s == pytest.approx(sigma, rel=1e-6)
    assert ap.wk == pytest.approx(wk, rel=1e-6)
    # os dois vãos aparecem com o positivo; sobre os apoios extremos, o pequeno positivo da face não fissura
    pos = {s.rotulo: s for s in r.secoes if s.face == am.INFERIOR}
    assert set(pos) == {"Vão 1", "Vão 2", "Apoio P1 (positivo)", "Apoio P3 (positivo)"}
    assert pos["Apoio P1 (positivo)"].wk == pos["Apoio P3 (positivo)"].wk == 0.0


def test_secao_logo_depois_do_corte_entra_na_varredura():
    """Diagrama frequente só com as pontas (reta de 0 a 0): as seções verificadas vêm das pontas das barras do V.6
    e dos apoios; a pior do vão tem o n de barras do ponto, não o do meio."""
    res, arm, _ = _biapoiada_com(14.0)
    xs = (0.0, 2.5, 5.0)
    freq = DiagramaViga("FREQ1", ELS_FREQ, xs, (0.0, 43.75, 0.0))
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0), freq))
    r = fs.verificar_fissuracao(res, arm, esf)
    cort = [b for b in arm.barras if b.face == am.INFERIOR and "cortado" in b.descricao]
    assert cort
    pontos = {round(s, 6) for s in fs._pontos(esf, res, arm)}
    for b in cort:
        assert round(b.s0 - fs.PASSO_CORTE, 6) in pontos and round(b.s1 + fs.PASSO_CORTE, 6) in pontos
    [vao] = [s for s in r.secoes if s.rotulo == "Vão 1"]
    assert vao.n == am._n_barras(arm.barras, am.INFERIOR, vao.s)


def test_sem_combinacao_frequente():
    viga = _viga([0.0, 5.0])
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),))
    res = dm.dimensionar_viga(viga, esf, _par())
    r = fs.verificar_fissuracao(res, am.armar_viga(res), esf)
    assert r.secoes == [] and "ELS-FREQ" in r.avisos[0]


def test_momento_sem_barra_principal_vira_aviso():
    """Frequente com o sinal trocado (−40 kN·m no meio, acima de Mr) numa biapoiada só com porta-estribos em cima:
    não há barra principal na face tracionada; um aviso por trecho."""
    L = 5.0
    viga = _viga([0.0, L])
    elu = _biapoiada(24.0, L)
    inv = DiagramaViga("FREQ1", ELS_FREQ, elu.x, tuple(-m * 40 / 75 for m in elu.m))
    esf = EsforcoViga("V1", DIGITADO, (elu, inv))
    res = dm.dimensionar_viga(viga, esf, _par())
    r = fs.verificar_fissuracao(res, am.armar_viga(res), esf)
    sem = [a for a in r.avisos if a.startswith("Menos de 2 barras principais (0) na face superior")]
    assert len(sem) == 1 and "Vão 1 (negativo)" in sem[0]
    assert not [s for s in r.secoes if s.face == am.SUPERIOR]
