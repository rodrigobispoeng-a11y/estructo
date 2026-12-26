"""Item 8.12: fissuração ELS-W da seção circular da estaca da cortina permanente (NBR 6118:2026,
17.3.3.2, Tab. 13.4, Tab. 17.2; D-74, D-94).

Oráculos independentes — contas À MÃO escritas aqui (só aritmética; nenhum número de livro de
memória) e conferência por integração numérica independente em fatias (código do próprio teste,
sem usar o módulo).

FÓRMULAS (NBR 6118:2026, 17.3.3.2): estádio II, concreto sem tração, linear, αe = 15;
wk = menor de Ø/(12,5η1)·(σs/Es)·(3σs/fctm) e Ø/(12,5η1)·(σs/Es)·(4/ρr + 45); ρr = A_barra/Acri.
CA-50: η1 = 2,25 (Tab. 8.2); Es = 210 000 MPa; C30: fctm = 0,3·30^(2/3) = 2,896468 MPa.

DEDUÇÃO DE I_O (segmento de altura h, semiângulo α = arccos((R − h)/R), em relação ao diâmetro
paralelo à corda): I_O = ∫_{R cos α}^{R} v²·2√(R² − v²) dv; com v = R·cos t (t de 0 a α),
dv = −R sen t dt, largura 2R sen t → I_O = 2R⁴∫₀^α cos²t·sen²t dt = (R⁴/2)∫₀^α sen²2t dt
= (R⁴/4)·(α − sen 4α/4). Conferência: α = π → πR⁴/4 (círculo); α = π/2 → πR⁴/8 (semicírculo).

CASO À MÃO — D = 0,60 m (R = 0,30), c = 0,075, espiral Ø6,3, 8 Ø16, C30, CA-50, M = 60 kN·m.
  r_s = 0,30 − 0,075 − 0,0063 − 0,008 = 0,2107 m; A_barra = π·0,016²/4 = 2,010619e-4 m²;
  αe·A_barra = 3,015929e-3 m².
  Barras em θ0 = 0 (uma na borda comprimida, uma no eixo do lado tracionado):
  y = R − r_s·cos θ → 0,0893; 0,151013 (×2); 0,3000 (×2); 0,448987 (×2); 0,5107.
  Σ(x − y_i) = 8·(x − R) (Σcos θ_i = 0), Σ(y_i − x)² = 8·(R − x)² + 8·r_s²/2 (Σcos² θ_i = n/2).
  Linha neutra (momento estático nulo da seção fissurada homogeneizada) — x = 0,152737 m:
    cos α = (0,30 − 0,152737)/0,30 = 0,490877; α = 1,057700 rad; sen α = 0,871229;
    α − sen α·cos α = 1,057700 − 0,427666 = 0,630034; A_seg = 0,09·0,630034 = 0,0567030 m²;
    v̄ = 2·0,30·0,871229³/(3·0,630034) = 0,209924 m → y_seg = 0,300 − 0,209924 = 0,0900756 m;
    concreto: A_seg·(x − y_seg) = 0,0567030·0,0626612 = +3,55308e-3 m³;
    aço: 3,015929e-3·8·(0,152737 − 0,30) = 3,015929e-3·(−1,178105) = −3,55308e-3 m³;
    soma = 0 ✓ (x confirmado).
  Inércia fissurada:
    sen 4α = −0,886260; I_O = 0,30⁴/4·(1,057700 + 0,221565) = 2,025e-3·1,279265 = 2,590512e-3 m⁴;
    v_LN = R − x = 0,147263; I_seg,LN = I_O − 2·v_LN·A_seg·v̄ + v_LN²·A_seg
      = 2,590512e-3 − 3,505902e-3 + 1,229739e-3 = 3,14349e-4 m⁴;
    I_aço = 3,015929e-3·(8·0,147263² + 4·0,2107²) = 3,015929e-3·(0,173493 + 0,177578)
      = 1,058800e-3 m⁴;  I_II = 1,373150e-3 m⁴.
  σs (barra mais tracionada, y_máx = R + r_s = 0,5107): σs = 15·60·(0,5107 − 0,152737)/1,373150e-3
    = 15·60·0,357963/1,373150e-3 = 234 619 kPa = 234,62 MPa.
  Acri (setor de coroa, D-94): arco = 2π·0,2107/8 = 0,165483 m < 15Ø = 0,24 → w = 0,165483;
    r_out = mín(0,2107 + 0,12; 0,30) = 0,30; r_in = 0,2107 − 0,12 = 0,0907;
    Acri = w·(r_out² − r_in²)/(2·r_s) = 0,165483·(0,09 − 0,00822649)/0,4214 = 0,0321124 m²;
    ρr = 2,010619e-4/0,0321124 = 0,0062612.
  wk: Ø/(12,5η1)·σs/Es = 16/28,125·234,62/210 000 = 0,568889·1,117238e-3 = 6,35581e-4;
    wk_fct = 6,35581e-4·3·234,62/2,896468 = 6,35581e-4·243,008 = 0,154450 mm;
    wk_rho = 6,35581e-4·(4/0,0062612 + 45) = 6,35581e-4·683,856 = 0,434646 mm;
    wk = 0,1544 mm ≤ 0,3 (CAA II) → atende.
  Tab. 17.2: σs = 234,62 → linha 240 MPa: Ømáx 20 mm, smáx 20 cm; Ø16 e arco 16,55 cm → atende.

CAA DIFERENTE — mesmo caso com M = 75 kN·m (σs ∝ M; wk_fct ∝ σs², wk_rho ∝ σs):
  σs = 234,62·1,25 = 293,27 MPa; wk_fct = 0,154450·1,5625 = 0,241328; wk_rho = 0,434646·1,25 =
  0,543308 → wk = 0,2413 mm: CAA I (0,4) atende, II e III (0,3) atendem, IV (0,2) NÃO atende.
  Tab. 17.2: linha 320 MPa → Ømáx 12,5 < 16 → não atende (informativa).

ACRI LIMITADA POR 15Ø — D = 1,00, c = 0,075, espiral Ø10, 6 Ø10:
  r_s = 0,50 − 0,075 − 0,010 − 0,005 = 0,41; arco = 2π·0,41/6 = 0,42935 > 15Ø = 0,15 → w = 0,15;
  r_out = mín(0,41 + 0,075; 0,50) = 0,485; r_in = 0,335;
  Acri = 0,15·(0,485² − 0,335²)/(2·0,41) = 0,15·0,123/0,82 = 0,0225 m².
"""
import copy
import math

import pytest

from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as F

REL = 1e-4
BASE = dict(D=.60, n=8, phi=16., cobrimento=.075, phi_espiral=6.3, fck=30., fyk=500.)


def _ap(v, ref, rel=REL):
    return v == pytest.approx(ref, rel=rel)


def _ver(M, caa='II', **kw):
    b = dict(BASE, **kw)
    return F.verificar_fissuracao(M, b['D'], b['n'], b['phi'], b['cobrimento'], b['phi_espiral'],
                                  b['fck'], b['fyk'], caa)


# --------------------------------------------------------------------- integração independente
def _brentq(f, a, b, tol=1e-13):
    fa = f(a)
    for _ in range(300):
        m = (a + b) / 2.
        fm = f(m)
        if (fm > 0) == (fa > 0):
            a, fa = m, fm
        else:
            b = m
        if b - a < tol:
            break
    return (a + b) / 2.


def _fatias(M, D, ys, A_barra, ae=15., N=4000):
    """Estádio II por fatias horizontais (ponto médio): largura b(y) = 2√(R² − (R − y)²)."""
    R = D / 2.

    def conc(x, pot):
        h = x / N
        tot = 0.
        for j in range(N):
            y = (j + .5) * h
            tot += 2. * math.sqrt(max(R * R - (R - y) ** 2, 0.)) * h * (x - y) ** pot
        return tot

    x = _brentq(lambda x: conc(x, 1) + ae * A_barra * sum(x - y for y in ys), 1e-6, D - 1e-6)
    I = conc(x, 2) + ae * A_barra * sum((y - x) ** 2 for y in ys)
    return x, I, ae * M * (max(ys) - x) / I


def test_inercia_do_segmento_formula_fechada():
    R = .3
    s = F.segmento_inercia(R, R)                     # semicírculo
    assert _ap(s['I_O'], math.pi * R ** 4 / 8, 1e-12)
    assert _ap(F.segmento_inercia(R, 2 * R)['I_O'], math.pi * R ** 4 / 4, 1e-12)
    # fatias em v (independente): ∫ v²·2√(R² − v²) dv de R − h a R
    for h in (.05, .1527, .41):
        N = 20000
        v0 = R - h
        dv = h / N
        num = sum((v0 + (j + .5) * dv) ** 2 * 2 * math.sqrt(R * R - (v0 + (j + .5) * dv) ** 2)
                  * dv for j in range(N))
        assert _ap(F.segmento_inercia(R, h)['I_O'], num, 1e-5)


def test_estadio_ii_caso_a_mao():
    rs = .2107
    e = F.estadio_ii_circular(60., .60, 8, 16., rs)
    assert _ap(e['x'], .152737)
    assert _ap(e['A_c'], .0567030)
    assert _ap(e['I_concreto'], 3.14349e-4)
    assert _ap(e['I_aco'], 1.058800e-3)
    assert _ap(e['I'], 1.373150e-3)
    assert _ap(e['y_max'], .5107, 1e-9)
    assert _ap(e['sigma_s'], 234619., 2e-5)
    assert abs(e['residuo']) < 1e-10


@pytest.mark.parametrize('D,n,phi,rs,M', [(.60, 8, 16., .2107, 60.), (.80, 7, 20., .3087, 150.),
                                          (.40, 12, 12.5, .1124, 25.)])
def test_estadio_ii_por_fatias_independente(D, n, phi, rs, M):
    Ab = math.pi * (phi / 1000) ** 2 / 4
    for t0 in (0., math.pi / n):
        ys = [D / 2 - rs * math.cos(t0 + 2 * math.pi * i / n) for i in range(n)]
        x, I, sig = _fatias(M, D, ys, Ab)
        e = F.estadio_ii_circular(M, D, n, phi, rs, theta0=t0)
        assert _ap(e['x'], x, 2e-5) and _ap(e['I'], I, 2e-5) and _ap(e['sigma_s'], sig, 2e-5)


@pytest.mark.parametrize('n', [6, 7, 8, 9, 12])
def test_orientacao_nao_muda_x_nem_I_e_pior_tem_barra_no_eixo(n):
    """Com n >= 3 barras igualmente espaçadas, Σcos θ = 0 e Σcos² θ = n/2: x e I_II independem de
    θ0; o pior σs tem uma barra no eixo do lado tracionado (y_máx = R + r_s)."""
    D, phi, rs, M = .60, 16., .2107, 60.
    a = F.estadio_ii_circular(M, D, n, phi, rs, theta0=0.)
    b = F.estadio_ii_circular(M, D, n, phi, rs, theta0=math.pi / n)
    c = F.estadio_ii_circular(M, D, n, phi, rs, theta0=.37 * math.pi / n)
    assert _ap(a['x'], b['x'], 1e-9) and _ap(a['I'], c['I'], 1e-9)
    p = F.estadio_ii_circular(M, D, n, phi, rs)
    assert _ap(p['y_max'], D / 2 + rs, 1e-9)
    assert p['sigma_s'] >= max(a['sigma_s'], b['sigma_s'], c['sigma_s']) - 1e-6


def test_sigma_s_linear_em_M_e_M_negativo_usa_modulo():
    e1 = F.estadio_ii_circular(60., .60, 8, 16., .2107)
    e2 = F.estadio_ii_circular(-120., .60, 8, 16., .2107)
    assert _ap(e2['sigma_s'], 2 * e1['sigma_s'], 1e-9) and _ap(e2['x'], e1['x'], 1e-9)


def test_area_critica_caso_a_mao():
    a = F.area_critica_circular(16., .60, 8, .2107)
    assert _ap(a['w'], .165483) and _ap(a['r_out'], .30, 1e-12) and _ap(a['r_in'], .0907, 1e-9)
    assert _ap(a['Acri'], .0321124)
    b = F.area_critica_circular(10., 1.00, 6, .41)
    assert _ap(b['w'], .15, 1e-12) and _ap(b['Acri'], .0225, 1e-9)


def test_wk_caso_a_mao_caa_ii():
    r = _ver(60.)
    assert _ap(r['sigma_s'], 234619., 2e-5)
    assert _ap(r['rho_r'], .0062612)
    assert _ap(r['wk_fct'], .154450, 2e-4) and _ap(r['wk_rho'], .434646, 2e-4)
    assert _ap(r['wk'], .154450, 2e-4) and r['wk_limite'] == .3
    assert r['estado'] == EST.ATENDE
    t = r['tabela_17_2']
    assert t['sigma_tab'] == 240. and t['phi_max'] == 20. and t['s_max'] == .20 and t['atende']
    ck = r['checks'][0]
    assert ck['elemento'] == 'estaca' and ck['verificacao'] == 'Fissuração (ELS-W)'
    assert ck['estado'] == EST.ATENDE and _ap(ck['valor'], r['wk'], 1e-12) and ck['limite'] == .3
    assert ck['fonte'] and any('Tab. 17.2' in m for m in ck['memoria'])
    # reaproveita a fórmula do muro
    w = DM.abertura_fissuras(16., r['sigma_s'] / 1000, r['rho_r'], 2.25, DM.fctm(30.))
    assert _ap(w['wk'], r['wk'], 1e-12)


@pytest.mark.parametrize('caa,ok', [('I', True), ('II', True), ('III', True), ('IV', False)])
def test_caa_diferente(caa, ok):
    r = _ver(75., caa)
    assert _ap(r['sigma_s'], 293274., 5e-5)
    assert _ap(r['wk'], .241328, 2e-4)
    assert r['wk_limite'] == DM.WK_LIMITE[caa]
    assert r['estado'] == (EST.ATENDE if ok else EST.NAO_ATENDE)
    t = r['tabela_17_2']
    assert t['sigma_tab'] == 320. and t['phi_max'] == 12.5 and not t['atende']


def test_momento_nulo_sem_fissura():
    r = _ver(0.)
    assert r['wk'] == 0. and r['estado'] == EST.ATENDE


def test_caa_invalida():
    with pytest.raises(ValueError):
        _ver(60., 'V')


# --------------------------------------------------------------------- trecho
def _projeto(provisoria=False, q=None, caa=None):
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['cortina'].update(tipo='JUSTAPOSTA', s=0.60, provisoria=provisoria)
    if q is not None:
        s['soil']['q'] = q
    if caa is not None:
        s['materials']['exposure_class'] = caa
        s['materials']['fck'] = max(s['materials']['fck'], 40.)   # CAA IV: >= C40 (Tab. 7.1)
        s['materials']['cover_free'] = max(s['materials']['cover_free'], .05)   # Tab. 7.2
    return P.validate(p)


def test_provisoria_nao_aplicavel():
    s = _projeto(provisoria=True)['segments'][0]
    r = F.fissuracao_trecho(s)
    assert r['estado'] == EST.NAO_APLICAVEL
    ck = r['checks'][0]
    assert ck['estado'] == EST.NAO_APLICAVEL and 'provisória' in ck['detalhe'].lower()
    assert ck['verificacao'] == 'Fissuração (ELS-W)' and ck['elemento'] == 'estaca'
    assert EST.pior_estado([ck['estado'], EST.ATENDE]) == EST.ATENDE
    assert F.fissuracao_projeto(_projeto(provisoria=True), 0)['estado'] == EST.NAO_APLICAVEL


def test_momento_de_servico_frequente_com_psi1():
    """M_ser da combinação frequente (q → ψ1·q; empuxo e água γ = 1). Item 8.40b2 (D-160, revê a D-152): M_ser
    = equilíbrio-limite com Fp = 1 sobre as pressões da frequente. Refeito aqui com as funções públicas; fica entre o
    caso com q = 0 e o com q pleno (pressões crescem com q) e abaixo do Mk(A) com q pleno (o antigo M_ser de rara).
    O pé fixo no pé da ficha de PROJETO (`esforcos.equilibrio_pe_fixo`, oráculos próprios no 8.34/8.36) só informa."""
    s = _projeto()['segments'][0]
    psi1, q = s['criteria']['psi1'], s['soil']['q']
    assert q > 0
    sv = F.momento_servico_trecho(s)
    assert sv['origem'] == F.ORIGEM_LIMITE
    s_f = copy.deepcopy(s)
    s_f['soil']['q'] = psi1 * q
    f = FI.ficha_trecho(s)                                    # ficha de projeto (o pé que existe)
    f_s = FI.ficha_trecho(s_f)
    pc = ES._pressoes_para(s_f, f_s, z_ate=f.z_pe)
    pf = ES.equilibrio_pe_fixo(pc, f.z_pe, 1.)
    c = ES.caso('x', pf.liquida, z_fim=pf.z_pe)
    assert _ap(sv['M_pe_fixo'], c.Mk, 1e-9)
    assert _ap(sv['M_ser'], ES.caso_equilibrio('x', f_s.eq_sem_fator).Mk, 1e-9)
    assert _ap(sv['q_freq'], psi1 * q, 1e-12)
    mk = {}
    for qq in (0., q):
        s_q = copy.deepcopy(s)
        s_q['soil']['q'] = qq
        mk[qq] = ES.caso_equilibrio('x', FI.ficha_trecho(s_q).eq_sem_fator).Mk
    assert mk[0.] < sv['M_ser'] < mk[q]
    assert sv['M_ser'] < ES.esforcos_trecho(s, origem='A').estaca['Mk']


def test_q_nulo_reaproveita_esforcos_do_8_7():
    """q = 0: mesmas cargas — os esforços do 8.7 são reaproveitados e M_ser = o equilíbrio-limite com passivo
    pleno deles (item 8.40b2, D-160), qualquer que seja a origem de Mk/Vk do ELU."""
    s = _projeto(q=0.)['segments'][0]
    esf = ES.esforcos_trecho(s, origem='A')
    sv = F.momento_servico_trecho(s, esf=esf)
    assert sv['esf'] is esf and _ap(sv['M_ser'], esf.caso('pleno').Mk, 1e-12)
    # com o padrão B do ELU o M de serviço é o mesmo (= o Mk da opção B: q = 0, mesmo pé)
    esf_b = ES.esforcos_trecho(s)
    assert esf_b.origem == 'B'
    assert _ap(F.momento_servico_trecho(s, esf=esf_b)['M_ser'], sv['M_ser'], 1e-12)
    assert _ap(sv['M_ser'], esf_b.estaca['Mk'], 1e-12)


def test_trecho_permanente_usa_armadura_e_caa_do_trecho():
    s = _projeto()['segments'][0]
    r = F.fissuracao_trecho(s)
    a, m = s['cortina']['armadura'], s['materials']
    ref = F.verificar_fissuracao(r['servico']['M_ser'], s['cortina']['D'], a['n'], a['diameter'],
                                 a['cobrimento'], a['espiral']['diameter'], m['fck'], m['fyk'],
                                 m['exposure_class'])
    assert _ap(r['wk'], ref['wk'], 1e-12) and r['estado'] == ref['estado']
    assert r['checks'][0]['memoria'][0].startswith('Combinação frequente')
    s4 = _projeto(caa='IV')['segments'][0]
    r4 = F.fissuracao_trecho(s4)
    a4, m4 = s4['cortina']['armadura'], s4['materials']
    ref4 = F.verificar_fissuracao(r4['servico']['M_ser'], s4['cortina']['D'], a4['n'],
                                  a4['diameter'], a4['cobrimento'], a4['espiral']['diameter'],
                                  m4['fck'], m4['fyk'], 'IV')
    assert r4['wk_limite'] == .2 and _ap(r4['wk'], ref4['wk'], 1e-12)


def test_trecho_reaproveita_servico_dado_e_projeto():
    p = _projeto()
    s = p['segments'][0]
    sv = F.momento_servico_trecho(s)
    r = F.fissuracao_trecho(s, servico=sv)
    assert r['servico'] is sv
    rp = F.fissuracao_projeto(p, 0)
    assert rp['estado'] in (EST.ATENDE, EST.NAO_ATENDE) and rp['M_ser'] > 0


def test_trecho_sem_esforcos_nao_verificado():
    import types
    s = _projeto()['segments'][0]
    esf = types.SimpleNamespace(estado=EST.NAO_VERIFICADO, estaca=None, mensagem='sem ficha.')
    sv = F._servico(esf, .7, 10.)
    r = F.fissuracao_trecho(s, servico=sv)
    assert r['estado'] == EST.NAO_VERIFICADO and r['checks'][0]['estado'] == EST.NAO_VERIFICADO


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
