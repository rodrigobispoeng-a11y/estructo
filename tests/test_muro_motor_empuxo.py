"""Item 4.1: empuxo ativo de Rankine e de Coulomb com sobrecarga (murocalc/empuxo.py).

ORÁCULOS (escritos ANTES do código; nunca ajustados para o código passar):

[B] Bowles, J. E., *Foundation Analysis and Design*, McGraw-Hill (3ª ed., 1982), p. 389 —
    tabela "Active-earth-pressure coefficients Ka for the Rankine equation" (terrapleno
    inclinado β = 0°, 5°, 10°, ... por φ'). Valores conferidos na reprodução da tabela em
    R. Tiller, "Engineering analysis of a timber cribwork retaining wall", Department of
    Fisheries and Oceans (Canadá), dez/1987, Table 1 (p. 11 do PDF, "From: Bowles, J.E.
    Foundation Analysis and Design, McGraw Hill, 1982, p. 389"),
    https://waves-vagues.dfo-mpo.gc.ca/Library/103500.pdf. Usadas só as linhas com leitura
    limpa (φ' = 30°, 34°, 38°, 42°; a linha de 28° tem erro de digitalização e foi descartada).
    Valores com 4 casas → tolerância absoluta 6e-5.

[W] Weber, R. P., *Earth Pressure and Retaining Wall Basics for Non-Geotechnical Engineers*,
    PDHonline Course C155, https://www.pdhonline.com/courses/c155/c155content.pdf:
    - Table 2 (p. 7): Ka de Coulomb, face vertical, terrapleno horizontal, δ = 0…20°;
    - Table 4 (p. 13): Ka de Coulomb, face a 80° da horizontal (θ = 10°), δ = 2/3·φ';
    - Example (1.0) (p. 11): Rankine, H = 10 ft, γ = 120 pcf, φ' = 32°, q = 100 psf →
      Ka = 0,307, Ps = 307 lb (a H/2), Pa = 1842 lb (a H/3), total 2149 lb/ft;
    - Figure 4 (p. 15): Coulomb, H = 9 ft, γ = 125 pcf, φ' = 32°, face a 80°, δ = 2/3·φ' →
      Ka = 0,3545, Pa = 1792,1 lb (a H/3), inclinado 31,3° da horizontal,
      Pah = 1531,3 lb, Pav = 931,0 lb.

[D] Das, B. M., *Principles of Foundation Engineering*, 7ª ed. (Cengage, 2011), cap. 8,
    Exemplo 8.2 (muro de gravidade, Coulomb): H = 6,5 m, γ₁ = 18,5 kN/m³, φ'₁ = 32°,
    δ = 2/3·φ'₁, face a 75° da horizontal (θ = 15°), terrapleno horizontal →
    Ka = 0,4023, Pa = ½·18,5·6,5²·0,4023 = 157,22 kN/m, Ph = Pa·cos(15° + 21,3°) = 126,65,
    Pv = Pa·sen(36,3°) = 93,15 kN/m, a H/3 = 2,17 m. Números conferidos na reprodução do
    exemplo em METU CE366 (Recitation 5, Retaining Structures, 2012), problema P2, p. 7,
    https://users.metu.edu.tr/nejan/366/files/Recitation5_RetainingStructures_Part_A_Spring2012-NEW.pdf
    (a página do livro em si não foi consultada; o exemplo também aparece como Ex. 17.2 na 9ª ed.).

[M] METU CE366 (mesma recitação), problema P1, p. 1–2 — muro de flexão (cantilever) com talão:
    H = 8 m (da face inferior da base ao terreno), base B = 5 m × 1 m, fuste 0,5 m no topo e
    1,0 m no pé com a face do aterro inclinada, ponta a = 1 m, terrapleno horizontal,
    γ = 18 kN/m³, φ' = 30°, c' = 0, q = 30 kPa, empuxo de Rankine no plano vertical pelo fim
    do talão: Ka = 0,333; pa(0) = 10 kPa, pa(8) = 58 kPa; H1 = 10·8 = 80 kN/m a 4 m;
    H2 = (58 − 10)·8/2 = 192 kN/m a 8/3 m; ΣH = 272 kN/m; Mov = 832 kN·m/m.
    (Recitação universitária, não livro: usada como oráculo de integração com a seção.)

[C] Cálculo manual passo a passo, documentado em cada teste (feito à parte, sem o código).

Convenções: ver murocalc/empuxo.py (θ com a vertical, convenção de Das; z vertical a partir do
topo do plano; momentos em torno da origem da seção, estabilizantes positivos).
"""
import math

import pytest

from estructo.fundacoes.muros.motor import empuxo as E
from estructo.fundacoes.muros.motor import trecho as P

TOL_LIVRO = 0.02          # 2 % (CLAUDE.md) para exemplos de livro com valores arredondados
REL = 1e-6                # cálculos manuais com 6+ algarismos


def _trecho(**mods):
    """Trecho validado: new_segment com alterações em section/soil/criteria/typology."""
    s = P.new_segment('T1')
    for bloco in ('section', 'soil', 'criteria'):
        s[bloco].update(mods.pop(bloco, {}))
    s.update(mods)
    proj = dict(schema_version=1, format='MuroCalc', name='teste', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[s])
    return P.validate(proj)['segments'][0]


# ----------------------------------------------------------------------------- Rankine: Ka
@pytest.mark.parametrize('phi, ka', [(30, .3333), (34, .2827), (38, .2379), (42, .1982)])
def test_rankine_beta_zero_bowles(phi, ka):
    # [B] coluna β = 0; Ka = tg²(45° − φ'/2)
    assert E.ka_rankine(phi) == pytest.approx(ka, abs=6e-5)
    assert E.ka_rankine(phi) == pytest.approx(math.tan(math.radians(45 - phi / 2)) ** 2, rel=1e-12)


def test_rankine_phi30_exato():
    # [C] tg 30° = 1/√3 → Ka = 1/3 exato
    assert E.ka_rankine(30.) == pytest.approx(1 / 3, rel=1e-12)


BOWLES = {  # [B] φ': Ka para β = 5°, 10°, 15°, ...
    30: (.3372, .3495, .3730, .4142, .4936, .8660),
    34: (.2855, .2944, .3108, .3381, .3847, .4776),
    38: (.2399, .2464, .2581, .2769, .3070, .3582, .4677),
    42: (.1997, .2044, .2129, .2262, .2465, .2784, .3340, .4668),
}


@pytest.mark.parametrize('phi, beta, ka', [(phi, 5 * (i + 1), k) for phi, v in BOWLES.items()
                                           for i, k in enumerate(v)])
def test_rankine_terrapleno_inclinado_bowles(phi, beta, ka):
    assert E.ka_rankine(phi, beta) == pytest.approx(ka, abs=6e-5)


def test_rankine_beta_igual_phi():
    # [C] β = φ': √(cos²β − cos²φ') = 0 → Ka = cos β (= 0,8660 para 30°, [B])
    assert E.ka_rankine(30., 30.) == pytest.approx(math.cos(math.radians(30)), rel=1e-12)


def test_rankine_dominio():
    with pytest.raises(ValueError):
        E.ka_rankine(30., 31.)
    with pytest.raises(ValueError):
        E.ka_rankine(90.)


# ----------------------------------------------------------------------------- Coulomb: Ka
WEBER_T2 = {  # [W] Table 2: φ': Ka para δ = 0, 5, 10, 15, 20 (face vertical, β = 0)
    28: (.3610, .3448, .3330, .3251, .3203),
    30: (.3333, .3189, .3085, .3014, .2973),
    32: (.3073, .2945, .2853, .2791, .2755),
}


@pytest.mark.parametrize('phi, delta, ka', [(phi, 5 * i, k) for phi, v in WEBER_T2.items()
                                            for i, k in enumerate(v)])
def test_coulomb_face_vertical_weber(phi, delta, ka):
    assert E.ka_coulomb(phi, delta) == pytest.approx(ka, abs=6e-5)


@pytest.mark.parametrize('phi, ka', [(28, .4007), (30, .3769), (32, .3545)])
def test_coulomb_face_inclinada_weber(phi, ka):
    # [W] Table 4: face a 80° da horizontal → θ = 10° com a vertical; δ = 2/3·φ'
    assert E.ka_coulomb(phi, 2 / 3 * phi, 0., 10.) == pytest.approx(ka, abs=6e-5)


def test_coulomb_das_exemplo_8_2_ka():
    # [D] φ' = 32°, δ = 2/3·32°, θ = 15° → Ka = 0,4023
    assert E.ka_coulomb(32., 64 / 3, 0., 15.) == pytest.approx(.4023, abs=6e-5)


def test_coulomb_com_beta_e_theta_manual():
    """[C] φ' = 30°, δ = 20°, β = 10°, θ = 10° (fórmula de Das, cap. 7):
    cos²(φ' − θ) = cos²20° = 0,883022
    cos²θ = cos²10° = 0,969846;  cos(δ + θ) = cos 30° = 0,866025
    sen(δ + φ') = sen 50° = 0,766044;  sen(φ' − β) = sen 20° = 0,342020;  cos(θ − β) = 1
    raiz = √(0,766044·0,342020 / (0,866025·1)) = √0,302535 = 0,550032
    Ka = 0,883022 / (0,969846·0,866025·1,550032²) = 0,883022 / 2,017970 = 0,43758"""
    assert E.ka_coulomb(30., 20., 10., 10.) == pytest.approx(0.43758, rel=2e-5)


@pytest.mark.parametrize('phi, beta', [(30, 0), (30, 10), (34, 20), (38, 15)])
def test_coulomb_delta_igual_beta_reproduz_rankine(phi, beta):
    # Identidade clássica (Das, cap. 7): face vertical com δ = β → Ka de Coulomb = Ka de Rankine
    assert E.ka_coulomb(phi, beta, beta, 0.) == pytest.approx(E.ka_rankine(phi, beta), rel=1e-10)


def test_coulomb_dominio():
    with pytest.raises(ValueError):
        E.ka_coulomb(30., 31.)           # δ > φ'
    with pytest.raises(ValueError):
        E.ka_coulomb(30., 20., 35.)      # β > φ'


# ----------------------------------------------------------------------------- sobrecarga
def test_sobrecarga_equivalente_manual():
    # [C] θ = 0 → q_eq = q (qualquer β); θ = β → q_eq = q·cos²β; β = 0 → q_eq = q
    assert E.sobrecarga_equivalente(10., 20., 0.) == pytest.approx(10., rel=1e-12)
    assert E.sobrecarga_equivalente(10., 0., 15.) == pytest.approx(10., rel=1e-12)
    assert E.sobrecarga_equivalente(10., 10., 10.) == pytest.approx(10 * math.cos(math.radians(10)) ** 2,
                                                                    rel=1e-12)


def test_rankine_sobrecarga_manual():
    """[C] (o oráculo do antigo tests/test_provisorio.py, item 1.1): φ' = 30° → Ka = 1/3; γ = 18, H = 3,
    q = 10: σ(0) = 10/3, σ(3) = 64/3 kPa; E_solo = 27 kN/m a 1,0 m; E_q = 10 kN/m a 1,5 m;
    E = 37 kN/m; y = (27 + 15)/37 = 42/37 m acima do pé."""
    r = E.empuxo_ativo(18., 30., 3., q=10.)
    assert r['Ka'] == pytest.approx(1 / 3, rel=1e-12)
    assert [p['sigma'] for p in r['pontos']] == pytest.approx([10 / 3, 64 / 3], rel=1e-12)
    assert r['E'] == pytest.approx(37., rel=1e-12)
    assert r['Eh'] == pytest.approx(37., rel=1e-12) and r['Ev'] == pytest.approx(0., abs=1e-12)
    assert r['y_ap'] == pytest.approx(42 / 37, rel=1e-12)
    assert r['parcelas']['solo']['E'] == pytest.approx(27.) and r['parcelas']['sobrecarga']['E'] == pytest.approx(10.)


def test_weber_exemplo_1_rankine_com_sobrecarga():
    """[W] Example (1.0): Ps = 307 lb a H/2 = 5 ft; Pa = 1842 lb a H/3 = 10/3 ft; total 2149 lb.
    [C] ponto de aplicação do total (não dado no exemplo): (1842·10/3 + 307·5)/2149 = 3,5714 ft."""
    r = E.empuxo_ativo(120., 32., 10., q=100.)
    assert r['Ka'] == pytest.approx(.307, rel=TOL_LIVRO)
    assert r['parcelas']['sobrecarga']['E'] == pytest.approx(307., rel=TOL_LIVRO)
    assert r['parcelas']['solo']['E'] == pytest.approx(1842., rel=TOL_LIVRO)
    assert r['E'] == pytest.approx(2149., rel=TOL_LIVRO)
    assert r['y_ap'] == pytest.approx((1842 * 10 / 3 + 307 * 5) / 2149, rel=TOL_LIVRO)


# ----------------------------------------------------------------------------- exemplos de livro
def test_das_exemplo_8_2_coulomb_completo():
    # [D] Pa = 157,22; Ph = 126,65; Pv = 93,15 kN/m; a H/3 = 2,17 m do pé
    r = E.empuxo_ativo(18.5, 32., 6.5, metodo='Coulomb', delta=64 / 3, theta=15.)
    assert r['inclinacao'] == pytest.approx(15 + 64 / 3, rel=1e-12)
    assert r['E'] == pytest.approx(157.22, rel=TOL_LIVRO)
    assert r['Eh'] == pytest.approx(126.65, rel=TOL_LIVRO)
    assert r['Ev'] == pytest.approx(93.15, rel=TOL_LIVRO)
    assert r['y_ap'] == pytest.approx(2.17, rel=TOL_LIVRO)
    assert r['Eh'] * r['y_ap'] == pytest.approx(274.83, rel=TOL_LIVRO)   # Mov do exemplo


def test_weber_figura_4_coulomb_face_inclinada():
    # [W] Figure 4: Pa = 1792,1 lb a H/3 = 3 ft, 31,3° da horizontal; Pah 1531,3; Pav 931,0
    r = E.empuxo_ativo(125., 32., 9., metodo='Coulomb', delta=64 / 3, theta=10.)
    assert r['inclinacao'] == pytest.approx(31.3, rel=TOL_LIVRO)
    assert r['E'] == pytest.approx(1792.1, rel=TOL_LIVRO)
    assert r['Eh'] == pytest.approx(1531.3, rel=TOL_LIVRO)
    assert r['Ev'] == pytest.approx(931.0, rel=TOL_LIVRO)
    assert r['y_ap'] == pytest.approx(3.0, rel=TOL_LIVRO)


def _trecho_metu():
    # [M] B = 5, base 1 m, a = 1, fuste 0,5 (topo) / 1,0 (pé), H = 8, terreno no topo, q = 30
    return _trecho(section=dict(wall_height=8., t_top=.5, t_base=1., tapered=True, base_height=1.,
                                B=5., a=1.),
                   soil=dict(h_soil=8., gamma=18., phi=30., c=0., delta=20., beta=0., q=30.,
                             h_front=2.))


def test_metu_p1_muro_de_flexao_lint():
    # [M] ΣH = 272 kN/m; Mov = 832 kN·m/m → y = 832/272 = 3,0588 m; diagrama 10 → 58 kPa
    r = E.empuxo_trecho(_trecho_metu())
    assert r['plano']['tipo'] == 'virtual' and r['plano']['x_pe'] == pytest.approx(5.)
    assert r['H'] == pytest.approx(8.)
    assert [p['sigma_h'] for p in r['pontos']] == pytest.approx([10., 58.], rel=TOL_LIVRO)
    assert r['Eh'] == pytest.approx(272., rel=TOL_LIVRO)
    assert r['M_tomb'] == pytest.approx(832., rel=TOL_LIVRO)
    assert r['y_ap_secao'] == pytest.approx(832 / 272, rel=TOL_LIVRO)
    assert r['Ev'] == pytest.approx(0., abs=1e-9)


# ----------------------------------------------------------------------------- trechos (seção)
def test_example_rankine_manual():
    """[C] example(): β = 0, sem coesão, sem NA e L-INT prismático → o plano virtual x = B tem
    H' = h_solo; φ' = 30° → Ka = 1/3, γ = 18, q = 10.
    T1 e T2 (H = 3): E_solo = 18·9/6 = 27; E_q = 10·3/3 = 10; E = 37 kN/m;
        y = (27·1 + 10·1,5)/37 = 42/37 m.
    T3 (H = 3,5): E_solo = 18·12,25/6 = 36,75; E_q = 10·3,5/3 = 35/3; E = 581/12 kN/m;
        y = (36,75·3,5/3 + (35/3)·1,75)/(581/12) = (1519/24)/(1162/24) = 217/166 m."""
    proj = P.validate(P.example())
    oraculo = {'T1': (37., 42 / 37), 'T2': (37., 42 / 37), 'T3': (581 / 12, 217 / 166)}
    for seg in proj['segments']:
        r = E.empuxo_trecho(seg)
        E_, y = oraculo[seg['name']]
        assert r['E'] == pytest.approx(E_, rel=1e-12)
        assert r['y_ap_secao'] == pytest.approx(y, rel=1e-12)
    t1 = E.empuxo_trecho(proj['segments'][0])
    assert t1['E'] == pytest.approx(37., rel=1e-12)
    # momento em torno da origem: só Eh (Ev = 0); estabilizante positivo → M = −37·42/37 = −42
    assert t1['M_tomb'] == pytest.approx(42., rel=1e-12)
    assert t1['M'] == pytest.approx(-42., rel=1e-12)


def test_lint_rankine_terrapleno_inclinado_manual():
    """[C] T1 do example (B = 2,0; a = 0,3; t = 0,2; h_solo = 3; γ = 18; φ' = 30°; q = 10) com
    β = 10°: face do aterro em x = 0,5 → H' = 3 + (2,0 − 0,5)·tg 10° = 3 + 1,5·0,176327 =
    3,264490 m (D-09). Ka = 0,349520 ([B]: 0,3495).
    E_solo = ½·18·3,264490²·0,349520 = 33,52318; E_q = 10·3,264490·0,349520 = 11,41004
    E = 44,93322 kN/m; y = (33,52318·H'/3 + 11,41004·H'/2)/E = 1,226324 m
    ω = β: Eh = E·cos 10° = 44,25058; Ev = E·sen 10° = 7,80257 kN/m, em x = B = 2,0
    M = 7,80257·2,0 − 44,25058·1,226324 = −38,66041 kN·m/m"""
    r = E.empuxo_trecho(_trecho(soil=dict(beta=10.)))
    assert r['H'] == pytest.approx(3.264490, rel=REL)
    assert r['inclinacao'] == pytest.approx(10.)
    assert r['E'] == pytest.approx(44.93322, rel=REL)
    assert r['y_ap_secao'] == pytest.approx(1.226324, rel=REL)
    assert r['Eh'] == pytest.approx(44.25058, rel=REL)
    assert r['Ev'] == pytest.approx(7.80257, rel=REL)
    assert r['x_ap'] == pytest.approx(2.0)
    assert r['M'] == pytest.approx(-38.66041, rel=REL)
    # pontos do diagrama no plano virtual: topo (B, H') e pé (B, 0)
    assert (r['pontos'][0]['x'], r['pontos'][0]['y']) == pytest.approx((2.0, 3.264490), rel=REL)
    assert (r['pontos'][-1]['x'], r['pontos'][-1]['y']) == pytest.approx((2.0, 0.0), abs=1e-12)


def test_lint_coulomb_usa_plano_virtual_com_delta_min_beta():
    # D-28: L-INT Coulomb → plano vertical x = B com δ_plano = min(δ, β) → igual ao Rankine
    for beta in (0., 10.):
        sr = _trecho(soil=dict(beta=beta))
        sc = _trecho(soil=dict(beta=beta), criteria=dict(method='Coulomb'))
        rr, rc = E.empuxo_trecho(sr), E.empuxo_trecho(sc)
        assert rc['plano']['delta'] == pytest.approx(min(20., beta))
        assert rc['E'] == pytest.approx(rr['E'], rel=1e-10)
        assert rc['Eh'] == pytest.approx(rr['Eh'], rel=1e-10)


def _lext(**soil):
    return _trecho(typology='L-EXT', section=dict(a=1.8),
                   soil=dict(h_soil=3., **soil), criteria=dict(method='Coulomb'))


def test_lext_coulomb_prismatico_manual():
    """[C] L-EXT prismático (B = 2,0; face do aterro em x = 2,0), Coulomb, h_solo = 3, γ = 18,
    φ' = 30°, δ = 20°, q = 10: Ka = 0,297314 ([W] 0,2973); θ = 0, q_eq = q
    E = 0,297314·(½·18·9 + 10·3) = 0,297314·111 = 33,00184 kN/m
    y = (81·1,0 + 30·1,5)/111 = 126/111 = 1,135135 m; ω = δ = 20°
    Eh = 33,00184·cos 20° = 31,01158; Ev = 33,00184·sen 20° = 11,28729 em x = 2,0"""
    r = E.empuxo_trecho(_lext())
    assert r['plano']['tipo'] == 'face' and r['plano']['theta'] == pytest.approx(0., abs=1e-12)
    assert r['E'] == pytest.approx(33.00184, rel=REL)
    assert r['y_ap_secao'] == pytest.approx(126 / 111, rel=1e-10)
    assert r['Eh'] == pytest.approx(31.01158, rel=REL)
    assert r['Ev'] == pytest.approx(11.28729, rel=REL)
    assert r['x_ap'] == pytest.approx(2.0)
    assert r['M'] == pytest.approx(11.28729 * 2.0 - 31.01158 * 126 / 111, rel=REL)


def test_lext_coulomb_trapezoidal_manual():
    """[C] L-EXT trapezoidal: H = 4, base 0,4, B = 2,0, t_topo = 0,2, t_base = 0,4 → a = 1,6;
    face do aterro de (2,0; 0,4) a (1,8; 4,0); h_solo = 4 → reta de (2,0; 0) a (1,8; 4):
    θ = atan(0,2/4) = 2,862405°. Coulomb φ' = 30°, δ = 20°, β = 0:
    cos²(27,137595°) = 0,791946; cos²θ = 0,997506; cos(δ + θ) = 0,921441
    raiz = √(sen 50°·sen 30°/(0,921441·cos θ)) = √0,416197 = 0,645133
    Ka = 0,791946/(0,997506·0,921441·1,645133²) = 0,318354
    q_eq = q (β = 0); E_solo = ½·18·16·0,318354 = 45,84302; E_q = 10·4·0,318354 = 12,73417
    E = 58,57719 kN/m; z_ap = (45,84302·8/3 + 12,73417·2)/58,57719 = 2,521739 m do topo
    y = 4 − 2,521739 = 1,478261 m; x = 1,8 + 0,2·2,521739/4 = 1,926087 m
    ω = θ + δ = 22,862405°: Eh = 53,97540; Ev = 22,75838 kN/m"""
    s = _trecho(typology='L-EXT',
                section=dict(wall_height=4., t_top=.2, t_base=.4, tapered=True, base_height=.4,
                             B=2., a=1.6),
                soil=dict(h_soil=4.), criteria=dict(method='Coulomb'))
    r = E.empuxo_trecho(s)
    assert r['plano']['theta'] == pytest.approx(2.862405, rel=REL)
    assert r['Ka'] == pytest.approx(0.318354, rel=REL)
    assert r['E'] == pytest.approx(58.57719, rel=REL)
    assert r['y_ap_secao'] == pytest.approx(1.478261, rel=REL)
    assert r['x_ap'] == pytest.approx(1.926087, rel=REL)
    assert r['Eh'] == pytest.approx(53.97540, rel=REL)
    assert r['Ev'] == pytest.approx(22.75838, rel=REL)


def test_lext_rankine_inclinacao_limitada_a_delta():
    """[C] L-EXT prismático, Rankine, β = 25° > δ = 20° (D-28: ω = min(β, δ) = 20°):
    Ka(30°, 25°) = 0,493592; H = h_solo = 3 (x_face = B); E = 0,493592·(81 + 30) = 54,78868
    Eh = 54,78868·cos 20° = 51,48452; Ev = 54,78868·sen 20° = 18,73883 kN/m"""
    s = _trecho(typology='L-EXT', section=dict(a=1.8), soil=dict(h_soil=3., beta=25.))
    r = E.empuxo_trecho(s)
    assert r['plano']['tipo'] == 'face' and r['H'] == pytest.approx(3.)
    assert r['inclinacao'] == pytest.approx(20.)
    assert r['E'] == pytest.approx(54.78868, rel=REL)
    assert r['Eh'] == pytest.approx(51.48452, rel=REL)
    assert r['Ev'] == pytest.approx(18.73883, rel=REL)


def test_lint_solo_abaixo_do_topo_da_base():
    # [C] h_solo = 0,2 < h = 0,3, β = 0: H' = 0,2; E = ½·18·0,04/3 + 10·0,2/3 = 0,12 + 0,66667
    r = E.empuxo_trecho(_trecho(soil=dict(h_soil=.2)))
    assert r['H'] == pytest.approx(.2)
    assert r['E'] == pytest.approx(.12 + 2 / 3, rel=1e-12)


def test_diagrama_integra_para_a_resultante():
    r = E.empuxo_trecho(_trecho(soil=dict(beta=10.)))
    pts = r['pontos']
    Eh = sum((a['sigma_h'] + b['sigma_h']) / 2 * (b['z'] - a['z']) for a, b in zip(pts, pts[1:]))
    Ev = sum((a['sigma_v'] + b['sigma_v']) / 2 * (b['z'] - a['z']) for a, b in zip(pts, pts[1:]))
    assert Eh == pytest.approx(r['Eh'], rel=1e-12) and Ev == pytest.approx(r['Ev'], rel=1e-12)


# ----------------------------------------------------------------------------- coesão
def test_coesao_desprezada_por_padrao():
    # D-28: padrão = c' desprezada → γ = 18, H = 6, φ' = 30°: E = ½·18·36/3 = 108 kN/m
    r = E.empuxo_ativo(18., 30., 6., c=10.)
    assert r['coesao'] is False and r['z_c'] == 0.
    assert r['E'] == pytest.approx(108., rel=1e-12)


def test_coesao_rankine_fenda_de_tracao_manual():
    """[C] Das, cap. 7 (Rankine c'–φ'): γ = 18, φ' = 30° (Ka = 1/3, √Ka = 0,577350), c' = 10, H = 6
    z_c = 2c'/(γ√Ka) = 20/(18·0,577350) = 1,924501 m
    σ(6) = 18·6/3 − 2·10·0,577350 = 36 − 11,547005 = 24,452995 kPa
    E = ½·24,452995·(6 − 1,924501) = 49,829079 kN/m, a (6 − 1,924501)/3 = 1,358500 m do pé"""
    r = E.empuxo_ativo(18., 30., 6., c=10., coesao=True)
    assert r['z_c'] == pytest.approx(1.924501, rel=REL)
    assert r['pontos'][-1]['sigma'] == pytest.approx(24.452995, rel=REL)
    assert r['E'] == pytest.approx(49.829079, rel=REL)
    assert r['y_ap'] == pytest.approx(1.358500, rel=REL)
    assert r['reducao_coesao'] == pytest.approx(49.829079 - 108., rel=REL)


def test_coesao_com_sobrecarga_manual():
    """[C] mesmo caso com q = 10: z_c = (2c'/√Ka − q)/γ = (34,641016 − 10)/18 = 1,368945 m
    σ(6) = (18·6 + 10)/3 − 11,547005 = 27,786328; E = ½·27,786328·(6 − 1,368945) = 64,340002"""
    r = E.empuxo_ativo(18., 30., 6., q=10., c=10., coesao=True)
    assert r['z_c'] == pytest.approx(1.368945, rel=REL)
    assert r['E'] == pytest.approx(64.340002, rel=REL)


def test_coesao_fenda_maior_que_h_zera_o_empuxo():
    r = E.empuxo_ativo(18., 30., 2., c=50., coesao=True)
    assert r['E'] == pytest.approx(0., abs=1e-12) and r['z_c'] == pytest.approx(2.)


def test_coesao_so_rankine_horizontal():
    with pytest.raises(ValueError, match='Coesão'):
        E.empuxo_ativo(18., 30., 6., c=10., coesao=True, metodo='Coulomb', delta=20.)
    with pytest.raises(ValueError, match='Coesão'):
        E.empuxo_ativo(18., 30., 6., c=10., coesao=True, beta=10.)


def test_rankine_exige_plano_vertical():
    with pytest.raises(ValueError):
        E.empuxo_ativo(18., 30., 3., theta=5.)


def test_nao_altera_a_entrada():
    s = _trecho(soil=dict(beta=10.))
    antes = repr(s)
    E.empuxo_trecho(s)
    assert repr(s) == antes


def test_modulo_sem_streamlit():
    import pathlib
    texto = pathlib.Path(E.__file__).read_text(encoding='utf-8')
    assert 'import streamlit' not in texto and 'from streamlit' not in texto
