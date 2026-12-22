"""Testes do motor de dimensionamento de vigas protendidas (protensao_calculo.py).

Oráculos independentes: resultados clássicos de livro (Lin & Burns, "Design of Prestressed
Concrete Structures", cap. 10: hiperestático de cabo reto em viga contínua; Naaman, "Prestressed
Concrete Analysis and Design", cap. 4: perdas por atrito e encunhamento), tabelas da NBR 6118 e
contas feitas à mão no próprio teste.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.protensao.vigacalc import esforcos as ef
from estructo.vigas import flexao as fx
from estructo.protensao.vigacalc import protensao_calculo as pc


def _hiper(nos, ext, xs, m1, molas=(0.0, 0.0)):
    _, rv, rm = pc._fe(nos, ext, molas, xs, m1, 1.0e4)
    return pc._momento_reacoes(xs, rv, rm)


def test_cabo_reto_em_dois_vaos_iguais():
    """Lin & Burns: cabo reto com excentricidade e em dois vãos iguais apoiados: o hiperestático
    no apoio central vale 1,5·P·e (reação X = 3Pe/L), e o momento final 0,5·P·e."""
    L, P, e = 8.0, 1000.0, 0.15
    xs = np.linspace(0, 2 * L, 161)
    m1 = np.full(len(xs), -P * e)
    mh = _hiper([0, L, 2 * L], (ef.SIMPLES, ef.SIMPLES), xs, m1)
    i = int(np.argmin(abs(xs - L)))
    assert mh[i] == pytest.approx(1.5 * P * e, rel=1e-6)
    assert mh[int(np.argmin(abs(xs - L / 2)))] == pytest.approx(0.75 * P * e, rel=1e-6)
    assert (m1 + mh)[i] == pytest.approx(0.5 * P * e, rel=1e-6)


def test_cabo_reto_biengastado_anula_o_isostatico():
    """Viga biengastada: o engaste impede toda a curvatura livre constante, então Mhip = +P·e e
    o momento total da protensão é nulo (cálculo manual: θ livre nas pontas é restituído)."""
    L, P, e = 6.0, 800.0, 0.10
    xs = np.linspace(0, L, 61)
    mh = _hiper([0, L], (ef.ENGASTE, ef.ENGASTE), xs, np.full(len(xs), -P * e))
    assert np.allclose(mh[1:], P * e, rtol=1e-6)


def test_cabo_concordante_sem_hiperestatico():
    """Traçado proporcional ao momento de uma carga na própria viga contínua é concordante
    (Lin & Burns, teorema da linearidade): o hiperestático é nulo."""
    L = 7.0
    xs = np.linspace(0, 2 * L, 281)
    # momento de carga uniforme w = 1 em dois vãos iguais: R_ext = 3wL/8
    s = np.where(xs <= L, xs, 2 * L - xs)
    mw = 3 * L / 8 * s - s * s / 2
    m1 = -500.0 * mw / max(mw) * 0.2          # e(x) ∝ M(x)
    mh = _hiper([0, L, 2 * L], (ef.SIMPLES, ef.SIMPLES), xs, m1)
    assert np.max(abs(mh)) < 1e-3 * np.max(abs(m1))


def test_tabela_8_2_e_8_4():
    phi, ecs = pc.fluencia_retracao(75.0, 20.0, 5.0)
    assert (phi, ecs) == (pytest.approx(2.8), pytest.approx(-0.36e-3))
    phi, ecs = pc.fluencia_retracao(75.0, 40.0, 30.0)     # meio entre 20 e 60 cm
    assert phi == pytest.approx((2.2 + 2.0) / 2)
    assert ecs == pytest.approx((-0.33 - 0.31) / 2 / 1000)
    assert pc.psi1000(0.7) == pytest.approx(0.025)
    assert pc.psi1000(0.75) == pytest.approx(0.030)


def test_sigma_pi_engraxada():
    par = pc.Parametros()
    assert par.sigma_pi == pytest.approx(min(0.8 * 1900, 0.88 * 1710))   # 1504,8 MPa
    assert par.pi == pytest.approx(1504.8 * 0.987 / 10)


def test_encunhamento_com_perda_linear():
    """Naaman: com perda por atrito linear p (kN/m), o alcance é w = √(δ·Ep·Ap/p) e a perda na
    ancoragem 2·p·w."""
    s = np.linspace(0, 30, 3001)
    p0, p = 150.0, 0.5
    curva = p0 - p * s
    area = 6e-3 * 200_000 * 0.987 / 10              # δ·Ep·Ap em kN·m
    nova, w = pc._encunhamento(s, curva, area)
    w_ref = math.sqrt(area / p)
    assert w == pytest.approx(w_ref, rel=1e-3)
    assert nova[0] == pytest.approx(p0 - 2 * p * w_ref, rel=1e-3)
    assert nova[-1] == pytest.approx(curva[-1])


def test_atrito_em_parabola():
    """P(x) = Pi·e^−(μΣα + kx) (9.6.3.3.2.2); numa parábola de flecha f, Σα ≈ 8f/L do início
    ao fim (as inclinações nas pontas são ±4f/L)."""
    L, f = 10.0, 0.30
    x = np.linspace(0, L, 2001)
    y = 4 * f * x * (L - x) / L ** 2 * 100.0        # cm
    alfa = pc._alfa_acumulado(x, y)
    assert alfa[-1] == pytest.approx(2 * math.atan(4 * f / L), rel=1e-3)


def _viga_biapoiada(L=8.0, g=2.0, q=0.8):
    return ef.Modelo([ef.Tramo(L, g, q)], (ef.SIMPLES, ef.SIMPLES))


def test_tensoes_no_meio_do_vao_conferidas_a_mao():
    """Viga isostática 20/60, ℓ = 8 m, g = 2 tf/m, q = 0,8 tf/m, 6 cordoalhas impostas: no meio do
    vão o hiperestático é nulo e σ = −P/A − P·e·yb/I + M·yb/I (cálculo manual com os números do
    próprio motor para P∞ e o traçado)."""
    sec = fx.secao(20.0, 60.0)
    par = pc.Parametros(n_fixo=6, beta=0.8)
    r = pc.dimensionar(_viga_biapoiada(), sec, 35.0, par)
    assert r.n == 6
    i = int(np.argmin(abs(r.x - 4.0)))
    assert np.max(abs(r.m_hip)) < 1e-6 * 1000
    P = 6 * r.perdas.p_inf[i]
    A, I, yb = 1200.0, 20 * 60 ** 3 / 12, 30.0
    e = yb - r.y[i]
    m = (2.0 * 64 / 8 + 0.3 * 0.8 * 64 / 8) * 10                       # kN·m, quase permanente
    s_inf = (-P / A - P * e * yb / I + m * 100 * yb / I) * 10
    assert r.tensoes["qp"][0][i] == pytest.approx(s_inf, rel=1e-3)


def test_carga_balanceada():
    """Com o traçado de flecha máxima no tramo único, w_bal = 8·P·f/ℓ² (Lin) e o número de
    cordoalhas automático é o menor que passa nas verificações, nunca menor que o que balanceia
    β·g."""
    sec = fx.secao(20.0, 60.0)
    par = pc.Parametros(beta=0.8)
    r = pc.dimensionar(_viga_biapoiada(), sec, 35.0, par)
    _k, w, g = r.balanceamento[0]
    f = r.tracado.flecha(0) / 100
    assert w == pytest.approx(8 * float(np.mean(r.n * r.perdas.p_inf)) * f / 64)
    assert g == pytest.approx(20.0)
    assert w >= 0.8 * g * (r.n - 1) / r.n
    assert r.ok_servico
    # uma cordoalha a menos não passa no serviço ou não balanceia β·g
    menos = pc.dimensionar(_viga_biapoiada(), sec, 35.0, pc.Parametros(n_fixo=r.n - 1))
    assert not menos.ok_servico or w * (r.n - 1) / r.n < 0.8 * g


def test_continua_traçado_e_hiperestatico():
    """Dois tramos de 8 m: ponto alto sobre o apoio interno (h − a_sup), ponto baixo perto de
    0,4ℓ nos extremos (máximo do momento positivo) e hiperestático positivo no apoio."""
    m = ef.Modelo([ef.Tramo(8.0, 2.0, 0.8), ef.Tramo(8.0, 2.0, 0.8)], (ef.SIMPLES, ef.SIMPLES))
    r = pc.dimensionar(m, fx.secao(20.0, 60.0), 35.0, pc.Parametros())
    assert r.tracado.y_nos[1] == pytest.approx(56.0)
    assert 0.3 * 8 < r.tracado.x_baixo[0] < 0.45 * 8
    i = int(np.argmin(abs(r.x - 8.0)))
    assert r.m_hip[i] > 0
    assert r.y[i] == pytest.approx(56.0, abs=0.01)
    perfil = r.perfil_cm(20.0)
    assert perfil[0] == (0.0, pytest.approx(r.sp.yb))
    assert perfil[-1][0] == pytest.approx(1600.0)


def test_delta_sigma_p_nao_aderente():
    """17.2.2: ℓ/dp ≤ 35 → Δσp = 70 + fck/(100ρp) ≤ 420 MPa."""
    sec = fx.secao(20.0, 60.0)
    r = pc.dimensionar(_viga_biapoiada(), sec, 35.0, pc.Parametros(n_fixo=6))
    dp = 60.0 - min(r.y)
    rho = 6 * 0.987 / (20 * dp)
    assert r.delta_sigma_p == pytest.approx(min(70 + 35 / (100 * rho), 420.0))


def test_elu_sem_passiva_quando_a_ativa_basta():
    """Momento pequeno: só a ativa resiste e a armadura passiva do ELU é nula; conferência do
    MRd da ativa à mão: Np = Ap·σpd, bloco 0,85·fcd·b·0,8x."""
    sec = fx.secao(20.0, 60.0)
    par = pc.Parametros()
    sp = pc.SecaoProt(sec)
    np_ = 4 * 0.987 * 1300 / 10
    fcd = 35 / 1.4 / 10
    y = np_ / (0.85 * fcd * 20)
    mrd = np_ * (56 - y / 2) / 100                                     # kN·m (dp = 56)
    a, ok = pc._elu(sp, 35.0, par, 0.95 * mrd, 4.0, 4 * 0.987, 1300.0 - 0.0, 0.0)
    assert a == 0.0 and ok
    a, _ = pc._elu(sp, 35.0, par, 1.3 * mrd, 4.0, 4 * 0.987, 1300.0, 0.0)
    assert a > 0


# ---------------------------------------------------------------- edição manual do traçado


def _tr_biapoiado(edicoes=()):
    """Biapoiada de 8 m, ancoragens a 30 cm, ponto baixo 6 cm no meio (parábola)."""
    return pc.Tracado([0.0, 8.0], [30.0, 30.0], [4.0], [6.0], ["anc", "anc"], 0.1, edicoes)


def _incl(tr, x, d=1e-5):
    return (tr.y(x + d) - tr.y(x - d)) / (2 * d)


def test_elevacao_em_um_ponto():
    """Rodrigo, 03/11/2026: elevação imposta num ponto. O cabo passa no valor dado, com a mesma
    inclinação que tinha ali (sem quebra), e não muda fora das referências vizinhas (os apoios).
    Parábola original em x = 2: y = 6 + 24·(2/4)² = 12 cm (conta à mão)."""
    base = _tr_biapoiado()
    assert base.y(2.0) == pytest.approx(12.0)
    tr = _tr_biapoiado((("ponto", 2.0, 20.0),))
    assert tr.y(2.0) == pytest.approx(20.0)
    assert _incl(tr, 2.0) == pytest.approx(_incl(base, 2.0), rel=1e-4)
    assert tr.y(0.0) == pytest.approx(30.0) and tr.y(8.0) == pytest.approx(30.0)
    # entre os apoios, a correção é 8·w(x), w = 3s² − 2s³: em x = 1 (s = 0,5), w = 0,5
    assert tr.y(1.0) == pytest.approx(base.y(1.0) + 8.0 * 0.5)


def test_elevacao_em_um_trecho():
    """Trecho de 3 a 5 m na elevação 10: reto e horizontal ali; concordância suave até os
    apoios (y contínuo, inclinação contínua nas pontas do trecho)."""
    tr = _tr_biapoiado((("trecho", 3.0, 5.0, 10.0),))
    for x in (3.0, 3.5, 4.0, 4.7, 5.0):
        assert tr.y(x) == pytest.approx(10.0)
    assert _incl(tr, 3.0 - 1e-3) == pytest.approx(0.0, abs=0.05)
    assert _incl(tr, 5.0 + 1e-3) == pytest.approx(0.0, abs=0.05)
    assert tr.y(0.0) == pytest.approx(30.0)
    # meio da concordância (x = 1,5, w = 0,5): média do automático e do trecho
    assert tr.y(1.5) == pytest.approx((_tr_biapoiado().y(1.5) + 10.0) / 2)


def test_simetria_em_relacao_a_um_ponto():
    """Simetria em x = 4 com o lado esquerdo valendo: y(4 + d) = y(4 − d) para todo d."""
    tr = _tr_biapoiado((("ponto", 2.0, 20.0), ("simetria", 4.0, "esq")))
    for d in (0.3, 1.0, 2.0, 3.5):
        assert tr.y(4.0 + d) == pytest.approx(tr.y(4.0 - d))
    assert tr.y(6.0) == pytest.approx(20.0)


def test_cabo_reto_no_centroide_so_comprime():
    """Trecho editado de ponta a ponta no centroide (y = 30 cm em 20/60): excentricidade nula,
    sem momento isostático nem hiperestático; no meio do vão σ = −P/A ± M·y/I (conta à mão)."""
    sec = fx.secao(20.0, 60.0)
    r = pc.dimensionar(_viga_biapoiada(), sec, 35.0, pc.Parametros(n_fixo=6),
                       edicoes=(("trecho", 0.0, 8.0, 30.0),))
    assert np.allclose(r.y, 30.0)
    assert np.max(abs(r.m_hip)) < 1e-6
    i = int(np.argmin(abs(r.x - 4.0)))
    P = 6 * r.perdas.p_inf[i]
    A, I, yb = 1200.0, 20 * 60 ** 3 / 12, 30.0
    m = (2.0 * 64 / 8 + 0.3 * 0.8 * 64 / 8) * 10
    assert r.tensoes["qp"][0][i] == pytest.approx((-P / A + m * 100 * yb / I) * 10, rel=1e-3)


def test_edicoes_presas_na_viga():
    par = pc.Parametros()
    ed = pc.edicoes_validas((("ponto", -1, 99), ("trecho", 9, 2, 0), ("simetria", 4, "x")),
                            8.0, 60.0, par)
    assert ed == (("ponto", 0.0, 60.0 - par.a_sup), ("trecho", 2.0, 8.0, par.a_inf))


# ---------------------------------------------------------------- auditoria de 05/11/2026


def test_fctm_do_ato_abaixo_de_20_mpa():
    """8.2.5: fct,m = 0,3·fck^(2/3). Com fckj = 15 MPa: 15^(2/3) = 6,0822, fctm = 1,8247 MPa e
    o limite do ato 1,2·fctm,j = 2,1896 MPa (antes o app usava o fctm de 20 MPa, 2,2104 →
    2,6525 MPa)."""
    assert pc.fctm(15.0) == pytest.approx(0.3 * 15.0 ** (2 / 3), rel=1e-12)
    par = pc.Parametros(fckj=15.0)
    li, _ls, lc, _ = pc._limites(par, pc.SecaoProt(fx.secao(20.0, 60.0)), 35.0, "ato")
    assert li == pytest.approx(2.1896, rel=1e-4)
    assert lc == pytest.approx(-0.7 * 15.0)


def test_armadura_do_ato_conta_a_mao():
    """17.2.4.3.2: força = resultante das trações do estádio I. Retângulo 20 × 60, +2 MPa no
    fundo e −10 MPa no topo: zona tracionada a = 60·2/12 = 10 cm, F = ½·2·10·20 = 200 MPa·cm²
    = 20 kN; com σs = 250 MPa (25 kN/cm²): As = 0,80 cm² embaixo e nada em cima."""
    sp = pc.SecaoProt(fx.secao(20.0, 60.0))
    ai, as_ = pc.armadura_ato(sp, np.array([2.0, -1.0]), np.array([-10.0, -3.0]), 250.0)
    assert ai[0] == pytest.approx(0.80, rel=2e-3)
    assert as_[0] == 0.0 and ai[1] == 0.0


def test_gama_g_favoravel_no_elu():
    """11.7.1 / Tabela 11.1: γg = 1,0 quando a carga permanente é favorável. Md mínimo no vão
    (Mg > 0) = 1,0·Mg + 1,4·Mq,mín + γp·Mhip; Md máximo sobre o apoio (Mg < 0) = 1,0·Mg + ..."""
    m = ef.Modelo([ef.Tramo(8.0, 1.0, 3.0), ef.Tramo(8.0, 1.0, 3.0)], (ef.SIMPLES, ef.SIMPLES))
    r = pc.dimensionar(m, fx.secao(20.0, 60.0), 35.0, pc.Parametros(n_fixo=4))
    mg = np.interp(r.x, r.cg.x, r.cg.mg)
    mqn = np.interp(r.x, r.cg.x, r.cg.mq_min)
    mqp = np.interp(r.x, r.cg.x, r.cg.mq_max)
    mh = r.m_hip
    i = int(np.argmin(abs(r.x - 3.0)))                 # vão: Mg > 0
    assert mg[i] > 0
    esperado = 1.0 * mg[i] + 1.4 * mqn[i] + (1.2 if mh[i] < 0 else 0.9) * mh[i]
    assert r.md[1][i] == pytest.approx(esperado, rel=1e-9)
    j = int(np.argmin(abs(r.x - 8.0)))                 # apoio: Mg < 0
    esperado = 1.0 * mg[j] + 1.4 * mqp[j] + (1.2 if mh[j] > 0 else 0.9) * mh[j]
    assert r.md[0][j] == pytest.approx(esperado, rel=1e-9)


def test_cortante_com_protensao():
    """17.4.2.2: Vc0 = 0,6·fctd·bw·d, fctd = 0,7·0,3·fck^(2/3)/1,4; com flexo-compressão
    Vc0 ≤ Vc ≤ 2·Vc0; VRd2 = 0,27·(1 − fck/250)·fcd·bw·d; aℓ entre 0,5d e d. A componente do
    cabo (parábola descendo do apoio) reduz o VSd junto ao apoio."""
    m = _viga_biapoiada()
    r = pc.dimensionar(m, fx.secao(20.0, 60.0), 35.0, pc.Parametros(n_fixo=6))
    c = r.cortante
    d = 60.0 - 5.0
    fctd = 0.7 * 0.3 * 35 ** (2 / 3) / 1.4 / 10
    vc0 = 0.6 * fctd * 20 * d
    assert np.min(c.vc) >= vc0 - 1e-9 and np.max(c.vc) <= 2 * vc0 + 1e-9
    # no meio do vão: Vc = Vc0·(1 + M0/MSd,máx), M0 = 0,9·P∞(e + Winf/A) (γp = 0,9)
    k = int(np.argmin(abs(r.x - 4.0)))
    P = r.p_total()[k]
    e = (r.sp.yb - r.y[k]) / 100
    m0 = 0.9 * P * (e + r.sp.inercia / r.sp.yb / r.sp.area / 100)   # isostática: Mhip = 0
    assert c.vc[k] == pytest.approx(vc0 * min(1 + m0 / np.max(r.md[0]), 2.0), rel=1e-6)
    assert c.vrd2 == pytest.approx(0.27 * (1 - 35 / 250) * 3.5 / 1.4 * 20 * d, rel=1e-9)
    assert all(0.5 * d - 1e-9 <= a <= d + 1e-9 for a in c.al)
    i = 1                                              # junto ao apoio esquerdo
    vg, vq = r.cg.vg[0], r.cg.vq_max[0]
    assert c.vsd[i] < 1.4 * (vg + vq)
    assert np.all(c.asw >= c.asw_min - 1e-12)


def test_edicao_nao_muda_o_cabo_fora_do_trecho():
    """A edição de um ponto no tramo 1 não mexe no tramo 3 (as flechas ajustadas do automático
    ficam); antes a primeira edição devolvia todos os tramos à flecha máxima."""
    m = ef.Modelo([ef.Tramo(9.0, 2.5, 1.0), ef.Tramo(11.0, 2.5, 1.0), ef.Tramo(8.0, 2.5, 1.0)],
                  (ef.SIMPLES, ef.SIMPLES))
    sec = fx.secao(25.0, 70.0)
    r0 = pc.dimensionar(m, sec, 35.0)
    r1 = pc.dimensionar(m, sec, 35.0, edicoes=(("ponto", 4.0, 30.0),),
                        tracado_base=r0.tracado)
    assert r1.tracado.y(4.0) == pytest.approx(30.0)
    for x in (21.0, 24.0, 26.5):
        assert r1.tracado.y(x) == pytest.approx(r0.tracado.y(x), abs=1e-9)


def test_trecho_reto_nas_ancoragens():
    """D69: cabo reto e horizontal nos primeiros e últimos r metros e, depois, contracurva sem
    quebra (inclinação nula no fim do reto e no ponto baixo); r = 0 volta à parábola."""
    tr = pc.Tracado([0.0, 8.0], [30.0, 30.0], [4.0], [6.0], ["anc", "anc"], 0.1, (),
                    (0.4, 0.4))
    for x in (0.0, 0.2, 0.4, 7.6, 7.8, 8.0):
        assert tr.y(x) == pytest.approx(30.0)
    assert _incl(tr, 0.4 + 1e-4) == pytest.approx(0.0, abs=1e-2)
    assert tr.y(4.0) == pytest.approx(6.0) and _incl(tr, 4.0) == pytest.approx(0.0, abs=1e-6)
    # contracurva com a inflexão a λ·ℓ = 0,1·8 = 0,8 m do fim do reto, sobre a reta entre a
    # ancoragem (30) e o ponto baixo (6) a 3,6 m: y = 30 − 24·0,8/3,6 = 24,667 cm
    assert tr.y(0.4 + 0.8) == pytest.approx(30.0 - 24.0 * 0.8 / 3.6)
    m = _viga_biapoiada()
    r = pc.dimensionar(m, fx.secao(20.0, 60.0), 35.0,
                       pc.Parametros(reto_ancoragem=(0.4, 0.4)))
    assert r.tracado.reto == (0.4, 0.4)
    assert r.y[1] == pytest.approx(r.y[0]) and r.y[-2] == pytest.approx(r.y[-1])


def test_estimativa_acima_do_n_max_fica_no_n_max_com_aviso_bot3():
    """BOT.3 (OBRA-7): quando a carga balanceada pede mais cordoalhas que o n_max, o dimensionamento fica no n_max e
    avisa que nenhum número passou (antes o laço não rodava e o resultado era None). Viga 20/60 de 8 m com g = 2 tf/m:
    balancear 0,8·g pede mais de uma cordoalha (ver test_carga_balanceada), então n_max = 1 força o caso."""
    sec = fx.secao(20.0, 60.0)
    r = pc.dimensionar(_viga_biapoiada(), sec, 35.0, pc.Parametros(beta=0.8, n_max=1))
    assert r is not None and r.n == 1
    assert r.elu_feito
    assert any("Nenhum número de cordoalhas até 1" in a for a in r.avisos)
