"""Item 8.11: cortante na seção circular da estaca e espiral (NBR 6118:2026, 17.4 e 18.4.3; D-73, D-93).

Oráculos independentes — contas À MÃO escritas aqui (só aritmética; nenhum número de livro de
memória). Fórmulas (NBR 6118:2026):
- 17.4.2.2 (modelo de cálculo I, θ = 45°): VRd2 = 0,27·αv2·fcd·bw·d, αv2 = 1 − fck/250;
  VRd3 = Vc + Vsw; flexão simples (N = 0): Vc = Vc0 = 0,6·fctd·bw·d, fctd = 0,7·fctm/γc (8.2.5);
  Vsw = (Asw/s)·0,9·d·fywd·(sen α + cos α), α = 90°, fywd ≤ 435 MPa;
- 17.4.1.1.1: ρsw = Asw/(bw·s·sen α) ≥ 0,2·fctm/fywk;
- 18.3.3.2: s ≤ 0,6·d ≤ 300 mm se VSd ≤ 0,67·VRd2; s ≤ 0,3·d ≤ 200 mm se VSd > 0,67·VRd2;
  Ø_t ≥ 5 mm e ≤ bw/10;
- 18.4.3 (pilares): Ø_t ≥ 5 mm e ≥ Ø/4; s ≤ 200 mm, ≤ menor dimensão da seção, ≤ 24·Ø (CA-25) ou
  12·Ø (CA-50) — Ø da barra longitudinal.

Hipóteses da seção circular (D-73, D-93):
- leitura (a), Feltham, "Shear in reinforced concrete piles and circular columns", The Structural
  Engineer, v. 82, n. 11, 2004: bw = D, d = 0,45·D + 0,64·r_s (r_s = raio do círculo dos centros das
  barras longitudinais);
- leitura (b), quadrado de mesma área: a = D·√π/2 (a² = π·D²/4), bw = a, d = a − (c + Ø_t + Ø/2)
  (mesmo cobrimento até o centro da barra que na seção circular);
- adota-se, para VRd2 e para VRd3, a MENOR das duas leituras (cada uma com o seu bw e d);
- espiral: Asw,ef = 2·A_barra·(π/4)·cos β, β = ângulo da hélice com o plano da seção,
  tan β = s/(2π·r_esp), r_esp = D/2 − c − Ø_t/2. O π/4: dedução à mão (ver abaixo); sem ganho de
  confinamento (D-73);
- mínimo com bw = D (o maior bw das duas leituras) e Asw,ef; 0,6·d e 0,3·d com o MENOR d.

DEDUÇÃO DO π/4 (eficiência do estribo circular): fissura a 45° atravessa a seção numa altura
2·r_esp; ao longo do eixo ela corta os anéis distribuídos uniformemente na altura (espaçamento s
projetado), cada anel em 2 pontos. No ponto de altura y = r_esp·cos φ a força do anel (tangente)
tem componente na direção de V igual a Asw1·fyw·sen φ. Soma: (2/s)·∫ Asw1·fyw·sen φ dy, y de −r a r
= (2·Asw1·fyw/s)·r·∫₀^π sen²φ dφ = (2·Asw1·fyw/s)·r·π/2 = (π/4)·[2·Asw1·fyw·(2r)/s], isto é, π/4 do
estribo retangular de 2 ramos com o mesmo braço 2r. (Resultado coincidente com o publicado por
Turmo, Ramos e Aparicio, Engineering Structures 31, 2009 — referência a conferir; a conta acima é
o oráculo.)

CASO BASE — D = 0,60 m, c = 0,075 m, 8 Ø16, espiral Ø6,3 c/15, C30, CA-50, γc = 1,4, γs = 1,15.
  fctm = 0,3·30^(2/3) = 0,3·9,65489 = 2,89647 MPa; fctd = 0,7·2,89647/1,4 = 1,44823 MPa;
  fcd = 30/1,4 = 21,4286 MPa; αv2 = 1 − 30/250 = 0,88; fywd = 500/1,15 = 434,783 MPa (≤ 435).
  r_s = 0,30 − 0,075 − 0,0063 − 0,008 = 0,2107 m; r_esp = 0,30 − 0,075 − 0,00315 = 0,22185 m.
  (a) bw = 0,60; d = 0,45·0,60 + 0,64·0,2107 = 0,27 + 0,134848 = 0,404848 m; bw·d = 0,242909 m².
  (b) a = 0,60·0,886227 = 0,531736 m; d = 0,531736 − 0,0893 = 0,442436 m; bw·d = 0,235259 m².
  VRd2 = 0,27·0,88·21 428,57 = 5 091,43 kPa × bw·d: (a) 1 236,75 kN; (b) 1 197,81 kN → 1 197,81.
  Vc = 0,6·1 448,23 = 868,94 kPa × bw·d: (a) 211,07 kN; (b) 204,43 kN.
  Espiral: A = π·0,0063²/4 = 3,11725e-5 m²; tan β = 0,15/(2π·0,22185) = 0,15/1,393920 = 0,107610;
    cos β = 1/√1,011580 = 0,994260; Asw,ef = 2·3,11725e-5·0,785398·0,994260 = 4,86845e-5 m²;
    Asw,ef/s = 3,24563e-4 m²/m (3,2456 cm²/m).
  Vsw = 3,24563e-4·0,9·d·434 782,6: (a) d 0,404848 → 51,417 kN; (b) d 0,442436 → 56,191 kN.
  VRd3: (a) 262,49 kN; (b) 260,62 kN → adotado 260,62 (leitura b).
  ρsw,min = 0,2·2,89647/500 = 0,00115859 → Asw/s,mín = 0,00115859·0,60 = 6,9515 cm²/m >
    3,2456 → MÍNIMO NÃO ATENDE (a espiral Ø6,3 c/15 é insuficiente para a NBR 6118 com bw = D).
  Passo máximo: 18.4.3 → mín(200; 600; 12·16 = 192) = 192 mm; 18.3.3.2 (VSd = 200 ≤ 0,67·1 197,81
    = 802,53) → 0,6·0,404848 = 242,9 mm ≤ 300 → passo máx = 192 mm ≥ 150 ✓.
  Ø_t: 6,3 ≥ 5 e ≥ 16/4 = 4 ✓; ≤ bw/10 = 53,2 mm (bw da leitura b, o menor) ✓.

SUGESTÃO (VSd = 200 < Vc: governa o mínimo 6,9515 cm²/m); candidatos Ø_t 5/6,3/8/10/12,5 mm,
  passo de 5 a 20 cm em 2,5 cm, passo ≤ 192 mm; critério: menor consumo 2·A/s (empate: maior
  passo). Asw,ef/s = 2·A·(π/4)·cos β/s (r_esp = 0,225 − Ø_t/2):
  Ø5:  c/5 6,165 ✗ (< 6,9515);  Ø6,3: c/5 9,787 ✓ (2A/s 12,469), c/7,5 6,519 ✗;
  Ø8:  c/10 7,875 ✓ (10,053), c/12,5 6,291 ✗;  Ø10: c/17,5 6,994 ✓ (8,976);
  Ø12,5: c/17,5 10,927 ✓ (14,025).  → menor consumo: Ø10 c/17,5 (8,976 cm²/m).
  Conferência de Ø10 c/17,5: r_s = 0,30 − 0,075 − 0,010 − 0,008 = 0,207; r_esp = 0,22;
  tan β = 0,175/(2π·0,22) = 0,126601; cos β = 0,992081; A = 7,85398e-5;
  Asw,ef = 2·7,85398e-5·0,785398·0,992081 = 1,223931e-4 → /0,175 = 6,99389 cm²/m ≥ 6,9515 ✓.
  (a) d = 0,27 + 0,64·0,207 = 0,40248; bw·d = 0,241488; Vc = 209,84; Vsw = 6,99389e-4·0,9·0,40248·
      434 782,6 = 110,15 → VRd3 = 319,99; VRd2 = 5 091,43·0,241488 = 1 229,52.
  (b) d = 0,531736 − 0,093 = 0,438736; bw·d = 0,233293; Vc = 202,72; Vsw = 120,07 → VRd3 = 322,79;
      VRd2 = 1 187,79.  → VRd3 = 319,99 (leitura a governa aqui); VRd2 = 1 187,79 (b).
"""
import math
import types

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as V
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES

REL = 1e-4
BASE = dict(D=.60, phi=16., cobrimento=.075, phi_espiral=6.3, passo=.15, fck=30., fyk=500.,
            gamma_c=1.4, gamma_s=1.15)


def _ap(v, ref, rel=REL):
    return v == pytest.approx(ref, rel=rel)


def _ver(VSd, **kw):
    a = dict(BASE)
    a.update(kw)
    return V.verificar_cortante(VSd, **a)


def _ck(r, nome):
    return next(c for c in r['checks'] if c['verificacao'] == nome)


# --------------------------------------------------------------------- leituras bw/d
def test_leituras_bw_d_caso_base():
    g = V.leituras(.60, .2107, .075, 6.3, 16.)
    a, b = g['feltham'], g['quadrado']
    assert _ap(a['bw'], .60) and _ap(a['d'], .404848)
    assert _ap(b['bw'], .531736, 2e-6) and _ap(b['d'], .442436, 2e-6)
    # mesma área: a² = π·D²/4
    assert _ap(b['bw'] ** 2, math.pi * .36 / 4, 1e-12)


def test_espiral_efetiva_pi_sobre_4_e_cosseno_da_helice():
    e = V.espiral_efetiva(6.3, .15, .22185)
    assert _ap(e['A_barra'], 3.11725e-5) and _ap(e['tan_beta'], .107610)
    assert _ap(e['cos_beta'], .994260, 2e-6) and _ap(e['Asw_ef'], 4.86845e-5)
    assert _ap(e['Asw_s'], 3.24563e-4)


def test_pi_sobre_4_por_soma_discreta_dos_aneis():
    """Conferência numérica da dedução (independente da fórmula): fissura a 45° cortando anéis
    horizontais (β = 0) de raio r a cada s; soma das componentes na direção de V dividida pela
    do estribo de 2 ramos com braço 2r → π/4."""
    r, s, n = 1., 1e-4, 20000
    soma = 0.
    for i in range(n):
        y = -r + (i + .5) * (2 * r / n)
        phi = math.acos(y / r)
        soma += 2 * math.sin(phi)            # 2 pontos por anel
    vsw_anel = soma * (2 * r / n) / s       # × espaçamento projetado / s
    vsw_ret = 2 * (2 * r) / s
    assert vsw_anel / vsw_ret == pytest.approx(math.pi / 4, rel=1e-6)


# --------------------------------------------------------------------- resistências
def test_caso_base_resistencias_e_menor_leitura():
    r = _ver(200.)
    la, lb = r['leituras']['feltham'], r['leituras']['quadrado']
    assert _ap(la['VRd2'], 1236.75) and _ap(lb['VRd2'], 1197.81)
    assert _ap(la['Vc'], 211.07) and _ap(lb['Vc'], 204.43)
    assert _ap(la['Vsw'], 51.417) and _ap(lb['Vsw'], 56.191)
    assert _ap(la['VRd3'], 262.49) and _ap(lb['VRd3'], 260.62)
    assert _ap(r['VRd2'], 1197.81) and r['governa_VRd2'] == 'quadrado'
    assert _ap(r['VRd3'], 260.62) and r['governa_VRd3'] == 'quadrado'
    assert _ap(r['alpha_v2'], .88, 1e-12) and _ap(r['fywd'], 434782.6)


def test_caso_base_checks():
    r = _ver(200.)
    assert _ck(r, 'Cortante — biela (VRd2)')['estado'] == EST.ATENDE
    assert _ck(r, 'Cortante — tração diagonal (VRd3)')['estado'] == EST.ATENDE
    m = _ck(r, 'Cortante — armadura transversal mínima')
    assert m['estado'] == EST.NAO_ATENDE
    assert _ap(m['valor'], 3.24563e-4) and _ap(m['limite'], 6.9515e-4)
    assert _ck(r, 'Espiral — diâmetro')['estado'] == EST.ATENDE
    p = _ck(r, 'Espiral — passo máximo')
    assert p['estado'] == EST.ATENDE and _ap(p['limite'], .192, 1e-12)
    assert _ap(p['s_max_pilar'], .192, 1e-12) and _ap(p['s_max_cortante'], .6 * .404848)
    assert r['estado'] == EST.NAO_ATENDE


def test_vrd3_governa_a_menor_leitura():
    """VSd = 261 kN: a leitura (a) daria 262,49 ≥ 261, mas a (b) 260,62 < 261 → Não atende."""
    r = _ver(261.)
    assert _ck(r, 'Cortante — tração diagonal (VRd3)')['estado'] == EST.NAO_ATENDE
    assert _ck(_ver(260.), 'Cortante — tração diagonal (VRd3)')['estado'] == EST.ATENDE


def test_biela_e_passo_com_vsd_alto():
    """VSd = 1 300 > VRd2 = 1 197,81 → biela não atende; VSd > 0,67·VRd2 = 802,53 → s ≤ 0,3·d =
    0,3·0,404848 = 0,121454 ≤ 0,20 → passo 0,15 não atende; sem sugestão (a espiral não resolve a
    biela)."""
    r = _ver(1300.)
    assert _ck(r, 'Cortante — biela (VRd2)')['estado'] == EST.NAO_ATENDE
    p = _ck(r, 'Espiral — passo máximo')
    assert p['estado'] == EST.NAO_ATENDE and _ap(p['s_max_cortante'], .121454)
    assert _ap(p['limite'], .121454)
    assert r['sugestao'] is None
    # limiar 0,67·VRd2
    assert _ap(_ck(_ver(802.), 'Espiral — passo máximo')['s_max_cortante'], .242909)
    assert _ap(_ck(_ver(803.), 'Espiral — passo máximo')['s_max_cortante'], .121454)


def test_vsd_negativo_usa_modulo():
    assert _ap(_ver(-200.)['VSd'], 200.)


# --------------------------------------------------------------------- espiral (18.4.3)
def test_passo_maximo_pilar():
    assert _ap(V.passo_max_pilar(.60, 16., 500.), .192, 1e-12)     # 12·16 mm
    assert _ap(V.passo_max_pilar(.60, 20., 500.), .20, 1e-12)      # 12·20 = 240 > 200
    assert _ap(V.passo_max_pilar(.60, 10., 250.), .20, 1e-12)      # CA-25: 24·10 = 240 > 200
    assert _ap(V.passo_max_pilar(.15, 10., 250.), .15, 1e-12)      # menor dimensão D = 150
    assert _ap(V.passo_max_pilar(.60, 10., 600.), .12, 1e-12)      # CA-60: 12·Ø (conservador)


def test_passo_maximo_cortante():
    assert _ap(V.passo_max_cortante(100., 1000., .60), .30, 1e-12)  # 0,6·0,6 = 0,36 → 300 mm
    assert _ap(V.passo_max_cortante(700., 1000., .60), .18, 1e-12)  # 0,3·0,6 = 0,18
    assert _ap(V.passo_max_cortante(700., 1000., .80), .20, 1e-12)  # 0,24 → 200 mm


def test_espiral_fora_dos_limites():
    """8 Ø25 com espiral Ø5 c/25: Ø5 < 25/4 = 6,25 → diâmetro não atende; passo 18.4.3 = mín(200;
    600; 12·25 = 300) = 200 < 250; 18.3.3.2: r_s = 0,30 − 0,075 − 0,005 − 0,0125 = 0,2075,
    d(a) = 0,27 + 0,64·0,2075 = 0,4028, d(b) = 0,531736 − 0,0925 = 0,439236 → menor d 0,4028 →
    0,6·d = 0,24168 < 250 → passo não atende; limite = 0,20."""
    r = _ver(100., phi=25., phi_espiral=5., passo=.25)
    d = _ck(r, 'Espiral — diâmetro')
    assert d['estado'] == EST.NAO_ATENDE and _ap(d['limite'], 6.25, 1e-12)
    p = _ck(r, 'Espiral — passo máximo')
    assert p['estado'] == EST.NAO_ATENDE and _ap(p['limite'], .20, 1e-12)
    assert _ap(p['s_max_cortante'], .6 * .4028)


def test_espiral_ca60_fywd_limitado_a_435():
    """fywk = 600: fywd = mín(600/1,15 = 521,7; 435) = 435 MPa; ρsw,mín = 0,2·2,89647/600 =
    0,000965489 → Asw/s,mín = 5,7929 cm²/m (bw = D)."""
    r = _ver(200., fywk=600.)
    assert _ap(r['fywd'], 435000., 1e-12)
    assert _ap(_ck(r, 'Cortante — armadura transversal mínima')['limite'], 5.79293e-4)
    # Vsw(b) = 3,24563e-4·0,9·0,442436·435 000 = 56,219
    assert _ap(r['leituras']['quadrado']['Vsw'], 56.219)


# --------------------------------------------------------------------- sugestão
def test_sugestao_caso_base():
    r = _ver(200.)
    s = r['sugestao']
    assert s['diameter'] == 10. and _ap(s['passo'], .175, 1e-12)
    assert _ap(s['Asw_s'], 6.99389e-4) and _ap(s['VRd3'], 319.99)
    assert s['reverificar_flexao'] is True          # Ø_t mudou → r_s mudou


def test_espiral_sugerida_atende_tudo():
    r = _ver(200., phi_espiral=10., passo=.175)
    assert r['estado'] == EST.ATENDE and r['sugestao'] is None
    assert _ap(r['VRd3'], 319.99) and r['governa_VRd3'] == 'feltham'
    assert _ap(r['VRd2'], 1187.79) and r['governa_VRd2'] == 'quadrado'


def _enumera_mao(VSd, fck=30., fyk=500., D=.6, c=.075, phi=16., gc=1.4, gs=1.15):
    """Reimplementação manual (só math) da sugestão: candidatos, filtros e critério do cabeçalho."""
    fctm = .3 * fck ** (2 / 3)
    fctd = .7 * fctm / gc * 1000
    fcd = fck / gc * 1000
    fywd = min(fyk / gs, 435.) * 1000
    smax_p = min(.20, D, (12 if fyk > 250 else 24) * phi / 1000)
    melhor = None
    for pe in (5., 6.3, 8., 10., 12.5):
        if pe < max(5., phi / 4):
            continue
        rs = D / 2 - c - pe / 1000 - phi / 2000
        re = D / 2 - c - pe / 2000
        a = D * math.sqrt(math.pi) / 2
        lei = [(D, .45 * D + .64 * rs), (a, a - (D / 2 - rs))]
        if pe > min(lei[0][0], lei[1][0]) * 100:      # Ø_t ≤ bw/10 (mm)
            continue
        V2 = min(.27 * (1 - fck / 250) * fcd * bw * d for bw, d in lei)
        dmin = min(d for _, d in lei)
        smax_v = min(.6 * dmin, .30) if VSd <= .67 * V2 else min(.3 * dmin, .20)
        for k in range(7):
            s = .05 + .025 * k
            if s > min(smax_p, smax_v) + 1e-9:
                continue
            A = math.pi * (pe / 1000) ** 2 / 4
            cb = math.cos(math.atan(s / (2 * math.pi * re)))
            asw_s = 2 * A * math.pi / 4 * cb / s
            V3 = min(.6 * fctd * bw * d + asw_s * .9 * d * fywd for bw, d in lei)
            if asw_s < .2 * fctm / fyk * D - 1e-12 or V3 < VSd or VSd > V2:
                continue
            cons = 2 * A / s
            if melhor is None or cons < melhor[0] - 1e-12 or (
                    abs(cons - melhor[0]) <= 1e-12 and s > melhor[2]):
                melhor = (cons, pe, s, V3)
    return melhor


@pytest.mark.parametrize('VSd', [200., 330., 400., 600.])
def test_sugestao_por_enumeracao_a_mao(VSd):
    m = _enumera_mao(VSd)
    s = _ver(VSd)['sugestao']
    if m is None:
        assert s is None
    else:
        assert s['diameter'] == m[1] and _ap(s['passo'], m[2], 1e-12) and _ap(s['VRd3'], m[3])
        assert s['VRd3'] >= VSd


def test_sugestao_vsd_330_conta_aberta():
    """VSd = 330 > 319,99 (Ø10 c/17,5) → Ø10 c/17,5 sai. Consumos seguintes (2A/s, cm²/m): Ø8 c/10
    10,053; Ø10 c/15 10,472. Ø8 c/10: r_s = 0,30 − 0,075 − 0,008 − 0,008 = 0,209; r_esp = 0,221;
    tan β = 0,10/(2π·0,221) = 0,0720160; cos β = 0,997415; Asw,ef/s = 2·5,02655e-5·0,785398·
    0,997415/0,10 = 7,87526e-4; (a) d = 0,27 + 0,13376 = 0,40376, Vc = 868,94·0,6·0,40376 = 210,50,
    Vsw = 7,87526e-4·0,9·0,40376·434 782,6 = 124,42 → 334,93; (b) d = 0,531736 − 0,091 = 0,440736,
    Vc = 868,94·0,531736·0,440736 = 203,64, Vsw = 135,82 → 339,46. VRd3 = 334,93 ≥ 330 ✓ →
    Ø8 c/10."""
    s = _ver(330.)['sugestao']
    assert s['diameter'] == 8. and _ap(s['passo'], .10, 1e-12)
    assert _ap(s['VRd3'], 334.93, 1e-4) and _ap(s['Asw_s'], 7.87526e-4)


# --------------------------------------------------------------------- trecho
def _trecho():
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['cortina'].update(tipo='JUSTAPOSTA', s=0.60)
    return P.validate(p)['segments'][0]


def test_trecho_vsd_dos_esforcos_e_espiral_do_bloco():
    s = _trecho()
    esf = ES.esforcos_trecho(s)
    # item 8.13: sem fck/γc dados o trecho usa os limites do processo executivo (hélice: γc 2,7 —
    # test_cortina_processo.py); aqui fck/γc dos materiais são passados pelo gancho
    r = V.cortante_trecho(s, esf=esf, fck=s['materials']['fck'], gamma_c=s['materials']['gamma_c'])
    assert _ap(r['VSd'], esf.estaca['Vd'], 1e-12)
    a = s['cortina']['armadura']
    ref = V.verificar_cortante(esf.estaca['Vd'], s['cortina']['D'], a['diameter'], a['cobrimento'],
                               a['espiral']['diameter'], a['espiral']['passo'],
                               s['materials']['fck'], s['materials']['fyk'],
                               s['materials']['gamma_c'], s['materials']['gamma_s'])
    assert _ap(r['VRd3'], ref['VRd3'], 1e-12) and r['estado'] == ref['estado']
    assert V.cortante_trecho(s, esf=esf, fck=40., gamma_c=s['materials']['gamma_c'])['VRd2'] > r['VRd2']


def test_trecho_sem_esforcos_nao_verificado():
    s = _trecho()
    esf = types.SimpleNamespace(estado=EST.NAO_VERIFICADO, estaca=None, mensagem='sem ficha.')
    r = V.cortante_trecho(s, esf=esf)
    assert r['estado'] == EST.NAO_VERIFICADO and r['checks'][0]['estado'] == EST.NAO_VERIFICADO
