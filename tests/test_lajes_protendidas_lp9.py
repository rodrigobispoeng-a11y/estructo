"""LP.9 (D-1271): força dos cabos das lajes protendidas como o TQS (EST-LAJE-PROT), com oráculo à mão.

- P0 por cordoalha = critério «lajes_prot_p0_cordoalha» (15 tf = 15 × 9,80665 = 147,09975 kN, prática do escritório e
  do TQS: Perdas-0003.LST com P0 = 450 tf para 15 feixes de 2 cordoalhas), limitado a σpi = 0,80·fptk da armadura
  pós-tracionada não aderente (NBR 6118:2023, 9.6.1.2.1 c): CP190 RB 12,7 com Ap = 1,002 cm² (tabela de cordoalhas dos
  critérios de lajes protendidas do TQS, D-1276) → 0,80·1900·1,002/10 = 152,304 kN. Feixe de 2: 294,1995 kN.
- Pinf da elevação = (1 − perda estimada) × a maior força em t = 0 ao longo do cabo (o «Pinf» do painel do EAGLPRO e o
  vetor Pinf = 0,85 × P0 do RPU-0003.DAT, conferido ponto a ponto nas 3 RPUs do EST-LAJE-PROT).

Cabo RETO de 12 m (sem curvatura, só k), 1 cordoalha, ativa no início, k = 0,0035/m, δ = 10 mm, Ep = 210 000 MPa:
- atrito: P(x) = 147,09975·e^(−0,0035x); P(12) = 141,04951 kN;
- acomodação: δ·Ep·Ap = 0,010·210·10⁶·1,002·10⁻⁴ = 210,42 kN·m; até w = 12 m a área entre o atrito e o espelho é
  2·[147,09975·(1 − e^(−0,042))/0,0035 − 12·141,04951] = 72,0947 kN·m < 210,42: a força cai por igual de
  (210,42 − 72,0947)/12 = 11,52711 kN além do espelho; P(t=0)(x) = 2·P(12) − P(x) − 11,52711, crescente em x: o
  máximo é na ponta passiva, P(12) − 11,52711 = 129,52240 kN;
- Pinf = 0,85 · 129,52240 = 110,09404 kN.
"""
from __future__ import annotations

import pytest

from estructo.lajes import elevacao_rpu as el
from estructo.modelo import protensao_lajes as pl


def test_p0_por_cordoalha_pelo_criterio_e_limite_da_norma():
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (12.0, 0.0)], largura=1.0, cordoalhas_por_cabo=2)
    assert el.P0_CORDOALHA_KN == pytest.approx(147.09975)
    assert el.forca_por_cabo(r)[0] == pytest.approx(294.1995)
    assert el.forca_por_cabo(r, p_cordoalha=200.0)[0] == pytest.approx(2 * 152.304)          # 0,80·fptk


def test_pinf_da_elevacao_e_085_da_maior_forca_em_t0():
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (12.0, 0.0)], largura=1.0, numero_cabos=1,
                                   cordoalhas_por_cabo=1, perfil=[(0.0, 10.0, 0.0), (1200.0, 10.0, 0.0)])
    s = [0.1 * i for i in range(121)]
    m = [0.0] * len(s)
    ev = el.elevacao(r, 0.20, s, m, m, perdas=(0.08, 0.0035, 10.0, 210_000.0))
    assert ev.p0 == pytest.approx(147.09975)
    assert ev.pinf == pytest.approx(110.09404, rel=1e-4)
    pr = el.perdas_da_rpu(ev, r, 0.08, 0.0035, 10.0, 210_000.0)
    assert max(pr.p_t0) == pytest.approx(129.52240, rel=1e-4)
    assert pr.p_t0[0] == pytest.approx(2 * 141.04951 - 147.09975 - 11.52711, rel=1e-4)
    assert pr.p_inf == pytest.approx([0.85 * p for p in pr.p_t0])                          # ponto a ponto
    # no ato (LP.4c): o «Pt=0» = Pinf/(1 − perda) = a maior força em t = 0
    assert el.forca_no_ato(ev, r) == pytest.approx(129.52240, rel=1e-4)


# --- VI.10d5a (D-1510): tensões com a força do cabo no ponto, como o TQS ------------------------------------------
# Oráculo: o mesmo cabo reto de 12 m acima (ativa no início, 1 cordoalha, k = 0,0035/m, δ = 10 mm, Ep = 210 000 MPa,
# perda estimada 15 %), laje de 20 cm, largura 1 m, cabo no CG (e = 0):
# - P(t=0)(0) = 2·141,04951 − 147,09975 − 11,52711 = 123,47216 kN; P(t=0)(12) = 129,52240 kN (contas acima);
# - P∞(0) = 0,85·123,47216 = 104,95134 kN; P∞(12) = 0,85·129,52240 = 110,09404 kN;
# - ato: γp·P(t=0) com γp = 1,1 (NBR 6118:2023, 17.2.4.3.2): 135,81938 kN em 0 e 142,47464 kN em 12;
# - σinf = −P/A + M/W, A = 0,20 m², W = 0,2²/6 m³. Com M = 3,58 kN·m/m: M/W = 0,537 MPa;
#   em x = 0: −104,95134/0,20/1000 + 0,537 = +0,01224 MPa (tração: passa do limite 0 da quase permanente);
#   em x = 12: −110,09404/0,20/1000 + 0,537 = −0,01347 MPa (comprimida).
# Antes (D-1271, item 3) a elevação usava a maior força em toda a RPU e não acusava tração em ponto nenhum.
def _cabo_reto_12m():
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (12.0, 0.0)], largura=1.0, numero_cabos=1,
                                   cordoalhas_por_cabo=1, perfil=[(0.0, 10.0, 0.0), (1200.0, 10.0, 0.0)])
    s = [1.0 * i for i in range(13)]
    m = [0.0] * len(s)
    ev = el.elevacao(r, 0.20, s, m, m, perdas=(0.08, 0.0035, 10.0, 210_000.0))
    return r, ev, s


CRIT_D1510 = {"mu": 0.08, "k": 0.0035, "acomodacao": 10.0, "ep": 210_000.0}


def test_forca_das_tensoes_e_a_do_ponto():
    from estructo.lajes import detalhar_rpus as dt
    r, ev, s = _cabo_reto_12m()
    qp = dt.forcas_da_combinacao(ev, r, "quase permanente", CRIT_D1510)
    ato = dt.forcas_da_combinacao(ev, r, el.FINALIDADE_ATO, CRIT_D1510)
    assert len(qp) == len(ev.estacoes) == len(ato)
    assert qp[0] == pytest.approx(104.95134, rel=1e-4) and qp[-1] == pytest.approx(110.09404, rel=1e-4)
    assert ato[0] == pytest.approx(135.81938, rel=1e-4) and ato[-1] == pytest.approx(142.47464, rel=1e-4)


def test_tracao_perto_da_ancoragem_com_a_forca_do_ponto():
    from estructo.lajes import detalhar_rpus as dt
    from estructo.lajes import esforcos_rpu as er
    r, ev, s = _cabo_reto_12m()
    m = [3.58] * len(s)
    env = er.EnvoltoriaRpu("r", 1.0, ["QP1"], [float(x) for x in s], [(float(x), 0.0) for x in s],
                           [[v] for v in m], [[v] for v in m], [[v] for v in m], [(1.0, 0.0)] * len(s))
    exc = dt.tensoes_excedidas(ev, env, ["quase permanente"], 30.0, CRIT_D1510, rpu=r)
    assert len(exc) == 1 and exc[0].fibra == "inferior" and exc[0].s0 == 0.0
    assert exc[0].tensao == pytest.approx(0.01224, abs=2e-4)
    assert exc[0].s1 < 12.0                                              # na passiva (x = 12) segue comprimida
