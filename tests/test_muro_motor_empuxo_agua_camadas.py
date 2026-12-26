"""Item 4.2: água (NA) e solo em camadas no empuxo ativo (murocalc/empuxo.py).

ORÁCULOS (escritos antes do código; nunca ajustados):

[Mu] Murthy, V. N. S., *Geotechnical Engineering: Principles and Practices of Soil Mechanics and
     Foundation Engineering*, Marcel Dekker, 2003, cap. 11 "Lateral Earth Pressure" (γw = 9,81
     kN/m³ e 62,4 pcf no livro — os testes passam gamma_w igual ao do livro):
     - Exemplo 11.2 (p. 434–435): H = 7 m, φ' = 30° (Ka = 1/3), γd = 17,66, γsat = 20,92,
       γb = 11,1 kN/m³. Seco: Pa = 144,2 kN/m. Submerso (NA no topo): solo Pa = ½·25,9·7 =
       90,65 kN/m; água Pw = ½·9,81·7² = 240,35 kN/m.
     - Exemplo 11.3 (p. 435–436): H1 = 9,8 ft seco (γd = 100,22 pcf) sobre H2 = 23 ft submerso
       (γb = 62,4 pcf → γsat = 124,8 pcf), φ' = 30°, q = 292 psf: p1 = 327,39; p2 = 478,4;
       p3 = 97,33; p4 (água) = 1435,2 psf; empuxo total = 34.333 lb/ft.
     - Exemplo 11.9 (p. 446–447): H = 7,32 m, γ = γsat = 17,3 kN/m³, c' = 12 kPa, φ' = 20°
       (Ka = 0,49), NA a 2,75 m acima do pé (drenos entupidos), fenda de tração SEM água:
       z0 = 1,98 m; Pa = 139,7 ≈ 140 kN/m a h = 1,66 m do pé.
     - Exemplo 11.11 (p. 448–449): duas camadas, 1,5 m de argila arenosa (φ' = 20°,
       c' = 12,15 kPa, γ = 16,4) sobre 4,5 m de areia (φ' = 30°, γ = 17,25): fenda (z0 = 2,12 m)
       atravessa toda a 1ª camada; areia com pa = 8,2 kPa no topo e 34,1 kPa no pé (H = 6 m).
       PDF consultado: http://civilwares.free.fr/Geotechnical%20engineering%20-%20Principles%20and%20Practices%20of%20Soils%20Mechanics%20and%20Foundation%20Engineering/Chapter%2011.pdf
[C]  Cálculo manual passo a passo documentado em cada teste (γw = 10 kN/m³, padrão do app).

Tolerância dos exemplos de livro: 2 % (os livros arredondam Ka e γ').
"""
import math

import pytest

from estructo.fundacoes.muros.motor import empuxo as E
from estructo.fundacoes.muros.motor import trecho as P

LIVRO = 0.02
REL = 1e-6


def _trecho(**mods):
    s = P.new_segment('T1')
    for bloco in ('section', 'soil', 'criteria'):
        s[bloco].update(mods.pop(bloco, {}))
    for k, v in mods.pop('drainage', {}).items():
        s['drainage'][k].update(v)
    s.update(mods)
    proj = dict(schema_version=1, format='MuroCalc', name='teste', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[s])
    return P.validate(proj)['segments'][0]


def _soma_trapezios(pts, chave):
    return sum((a[chave] + b[chave]) / 2 * (b['z'] - a['z']) for a, b in zip(pts, pts[1:]))


# ----------------------------------------------------------------------------- NA (livro)
def test_murthy_11_2_na_no_topo():
    seco = E.empuxo_ativo(17.66, 30., 7.)
    assert seco['E'] == pytest.approx(144.2, rel=LIVRO)
    r = E.empuxo_ativo(17.66, 30., 7., nivel_agua=7., gamma_sat=20.92, gamma_w=9.81)
    assert r['z_w'] == pytest.approx(0.)
    assert r['pontos'][-1]['sigma'] == pytest.approx(25.9, rel=LIVRO)
    assert r['E'] == pytest.approx(90.65, rel=LIVRO)
    assert r['agua']['pontos'][-1]['u'] == pytest.approx(68.67, rel=LIVRO)
    assert r['agua']['U'] == pytest.approx(240.35, rel=LIVRO)
    assert r['agua']['y_ap'] == pytest.approx(7 / 3, rel=1e-12)
    assert r['total']['Eh'] == pytest.approx(90.65 + 240.35, rel=LIVRO)


def test_murthy_11_3_na_no_meio_com_sobrecarga():
    """[Mu] total 34.333 lb/ft. [C] ponto de aplicação (o livro não dá), por partes do diagrama:
    ½·327,39·9,8 = 1604,2 a 23 + 9,8/3 = 26,267 ft; 327,39·23 = 7530,0 a 11,5;
    ½·478,4·23 = 5501,6 a 23/3; 97,33·32,8 = 3192,4 a 16,4; água ½·1435,2·23 = 16504,8 a 23/3
    → ΣM = 349.803 lb·ft/ft → y = 349.803/34.333 = 10,189 ft acima do pé."""
    r = E.empuxo_ativo(100.22, 30., 32.8, q=292., nivel_agua=23., gamma_sat=124.8, gamma_w=62.4)
    s = {round(p['z'], 6): p['sigma'] for p in r['pontos']}
    assert s[9.8] - 97.33 == pytest.approx(327.39, rel=LIVRO)          # p1 (sem a sobrecarga)
    assert r['pontos'][-1]['sigma'] - 97.33 - 327.39 == pytest.approx(478.4, rel=LIVRO)  # p2
    assert r['agua']['pontos'][-1]['u'] == pytest.approx(1435.2, rel=LIVRO)
    assert r['total']['Eh'] == pytest.approx(34333., rel=LIVRO)
    assert r['total']['y_ap'] == pytest.approx(10.189, rel=LIVRO)


def test_murthy_11_9_na_com_coesao_fenda_seca():
    r = E.empuxo_ativo(17.3, 20., 7.32, c=12., coesao=True, nivel_agua=2.75, gamma_sat=17.3,
                       gamma_w=9.81, agua_na_fenda=False)
    assert r['z_c'] == pytest.approx(1.98, rel=LIVRO)
    assert r['total']['Eh'] == pytest.approx(139.7, rel=LIVRO)
    assert r['total']['y_ap'] == pytest.approx(1.66, rel=LIVRO)
    assert r['agua']['U'] == pytest.approx(37.13, rel=LIVRO)          # ½·2,75·27 do livro


def test_fenda_cheia_d_agua_padrao_conservador():
    """[C] D-29: mesmo caso do [Mu] 11.9 com a fenda cheia d'água (padrão): soma-se
    ½·γw·z_c² = ½·9,81·1,981246² = 19,2541 kN/m à água, a z_c/3 abaixo do topo da fenda."""
    seca = E.empuxo_ativo(17.3, 20., 7.32, c=12., coesao=True, nivel_agua=2.75, gamma_sat=17.3,
                          gamma_w=9.81, agua_na_fenda=False)
    cheia = E.empuxo_ativo(17.3, 20., 7.32, c=12., coesao=True, nivel_agua=2.75, gamma_sat=17.3,
                           gamma_w=9.81)
    zc = 24 / (17.3 * math.sqrt(math.tan(math.radians(35)) ** 2))
    assert cheia['z_c'] == pytest.approx(zc, rel=1e-9)
    assert cheia['agua']['U'] - seca['agua']['U'] == pytest.approx(0.5 * 9.81 * zc ** 2, rel=1e-9)
    assert cheia['E'] == pytest.approx(seca['E'], rel=1e-12)


# ----------------------------------------------------------------------------- NA (manual)
def test_na_no_meio_manual():
    """[C] Rankine, H = 6, γ = 18, γsat = 20, γw = 10 (γ' = 10), φ' = 30° (Ka = 1/3), q = 10,
    NA a 3 m do pé (z_w = 3):
    σ'v: 10 (z = 0); 10 + 18·3 = 64 (z = 3); 64 + 10·3 = 94 (z = 6)
    σ'a = σ'v/3: 3,3333; 21,3333; 31,3333 kPa
    E_solo = (3,3333 + 21,3333)/2·3 + (21,3333 + 31,3333)/2·3 = 37 + 79 = 116 kN/m
    centroides (do topo): 3·(3,3333 + 42,6667)/(3·24,6667) = 1,864865; 3 + 3·(21,3333 +
    62,6667)/(3·52,6667) = 4,594937 → z_ap = (37·1,864865 + 79·4,594937)/116 = 432/116
    y_solo = 6 − 432/116 = 2,275862 m. Água: ½·10·3² = 45 kN/m a 1,0 m.
    Total horizontal 161 kN/m a (116·2,275862 + 45·1)/161 = 309/161 = 1,919255 m."""
    r = E.empuxo_ativo(18., 30., 6., q=10., nivel_agua=3., gamma_sat=20.)
    assert r['gamma_w'] == 10.
    assert [p['sigma'] for p in r['pontos']] == pytest.approx([10 / 3, 64 / 3, 94 / 3], rel=1e-12)
    assert r['E'] == pytest.approx(116., rel=1e-12)
    assert r['y_ap'] == pytest.approx(6 - 432 / 116, rel=1e-12)
    assert r['agua']['U'] == pytest.approx(45., rel=1e-12)
    assert r['agua']['y_ap'] == pytest.approx(1., rel=1e-12)
    assert r['total']['Eh'] == pytest.approx(161., rel=1e-12)
    assert r['total']['y_ap'] == pytest.approx(309 / 161, rel=1e-12)
    assert r['parcelas'] is None                       # parcelas só para homogêneo seco


def test_na_no_topo_trecho_manual():
    """[C] T1 do example (L-INT, h_solo = 3, q = 10, φ' = 30°) com NA = 3 e γsat = 20:
    σ'v: 10 → 10 + 3·(20 − 10) = 40; σ'a: 10/3 → 40/3; E_solo = 25 kN/m a
    y = 3 − 3·(10 + 80)/(3·50) = 3 − 1,8 = 1,2 m; água ½·10·9 = 45 kN/m a 1,0 m.
    M_tomb = 25·1,2 + 45·1,0 = 75 kN·m/m; M_agua = −45 kN·m/m."""
    r = E.empuxo_trecho(_trecho(soil=dict(water_level=3., gamma_sat=20.)))
    assert r['E'] == pytest.approx(25., rel=1e-12)
    assert r['y_ap_secao'] == pytest.approx(1.2, rel=1e-12)
    assert r['agua']['U'] == pytest.approx(45., rel=1e-12)
    assert (r['agua']['x_ap'], r['agua']['y_ap_secao']) == pytest.approx((2.0, 1.0), rel=1e-12)
    assert r['M_tomb'] == pytest.approx(75., rel=1e-12)
    assert r['M_agua'] == pytest.approx(-45., rel=1e-12)
    assert r['na_motivo'].startswith('NA informado')


def test_agua_na_face_inclinada_tem_componente_vertical():
    """[C] L-EXT trapezoidal Coulomb (mesma geometria de test_empuxo: reta de (2,0; 0) a
    (1,8; 4), θ = atan 0,05), NA = 2: U = ½·10·2² = 20 kN/m normal à face → Uh = 20,
    Uv = 20·tg θ = 1,0 kN/m; a 2/3 m do pé: x = 1,8 + 0,2·(4 − 2/3)/4 = 1,966667 m."""
    s = _trecho(typology='L-EXT',
                section=dict(wall_height=4., t_top=.2, t_base=.4, tapered=True, base_height=.4,
                             B=2., a=1.6),
                soil=dict(h_soil=4., water_level=2., gamma_sat=20.), criteria=dict(method='Coulomb'))
    r = E.empuxo_trecho(s)
    ag = r['agua']
    assert ag['Uh'] == pytest.approx(20., rel=1e-12) and ag['Uv'] == pytest.approx(1.0, rel=1e-12)
    assert ag['y_ap_secao'] == pytest.approx(2 / 3, rel=1e-12)
    assert ag['x_ap'] == pytest.approx(1.966667, rel=REL)
    assert r['total']['Ev'] == pytest.approx(r['Ev'] + 1.0, rel=1e-12)


# ----------------------------------------------------------------------------- camadas
def test_murthy_11_11_duas_camadas_com_coesao():
    """[Mu] areia: 8,2 kPa (topo) e 34,1 kPa (pé); argila toda tracionada (z0 = 2,12 > 1,5).
    [C] E = (24,6/3 + 102,225/3)/2·4,5 = (8,2 + 34,075)·2,25 = 95,11875 kN/m (fenda seca)."""
    cam = [dict(thickness=1.5, gamma=16.4, phi=20., c=12.15),
           dict(thickness=4.5, gamma=17.25, phi=30., c=0.)]
    r = E.empuxo_ativo(None, None, 6., camadas=cam, coesao=True, agua_na_fenda=False)
    pts = [(round(p['z'], 9), p['sigma']) for p in r['pontos']]
    assert (1.5, pytest.approx(8.2, rel=LIVRO)) in pts
    assert pts[-1] == (6., pytest.approx(34.1, rel=LIVRO))
    assert all(s == 0. for z, s in pts if z < 1.5)
    assert r['z_c'] == pytest.approx(1.5)
    assert r['E'] == pytest.approx(95.11875, rel=1e-9)


def test_duas_camadas_sem_na_manual():
    """[C] H = 6, q = 10; camada 1: 2 m, γ = 18, φ' = 30° (Ka1 = 1/3); camada 2: 4 m, γ = 19,
    φ' = 35° (Ka2 = tg² 27,5° = 0,270990):
    σ'v: 10 (0); 46 (2); 46 + 4·19 = 122 (6)
    camada 1: 3,333333 → 15,333333; camada 2: 46·Ka2 = 12,465542 → 122·Ka2 = 33,060787
    (descontinuidade em z = 2: dois pontos)
    E1 = (3,333333 + 15,333333)/2·2 = 18,666667; E2 = (12,465542 + 33,060787)/2·4 = 91,052658
    E = 109,719325 kN/m; z_ap = (18,666667·1,214286 + 91,052658·4,301588)/E = 3,776341
    → y = 2,223659 m do pé."""
    cam = [dict(thickness=2., gamma=18., phi=30.), dict(thickness=4., gamma=19., phi=35.)]
    r = E.empuxo_ativo(None, None, 6., q=10., camadas=cam)
    assert r['Ka_camadas'] == pytest.approx([1 / 3, 0.270990], rel=REL)
    assert [(p['z'], p['sigma']) for p in r['pontos']] == [
        (0., pytest.approx(3.333333, rel=REL)), (2., pytest.approx(15.333333, rel=REL)),
        (2., pytest.approx(12.465542, rel=REL)), (6., pytest.approx(33.060787, rel=REL))]
    assert r['E'] == pytest.approx(109.719325, rel=REL)
    assert r['y_ap'] == pytest.approx(2.223659, rel=REL)
    assert r['agua']['U'] == 0.


def test_duas_camadas_com_na_manual():
    """[C] mesmo caso com NA a 3 m do pé (z_w = 3, dentro da camada 2), γsat2 = 21, γw = 10
    (γ'2 = 11):
    σ'v: 10; 46 (z = 2); 46 + 19 = 65 (z = 3); 65 + 3·11 = 98 (z = 6)
    camada 2: 12,465542 (z = 2); 65·Ka2 = 17,614354 (z = 3); 98·Ka2 = 26,557025 (z = 6)
    E = 18,666667 + (12,465542 + 17,614354)/2 + (17,614354 + 26,557025)/2·3
      = 18,666667 + 15,039948 + 66,257069 = 99,963683 kN/m; y = 2,343078 m
    água ½·10·3² = 45 a 1,0 m; total 144,963683 a (99,963683·2,343078 + 45)/144,963683
    = 1,926156 m."""
    cam = [dict(thickness=2., gamma=18., phi=30.),
           dict(thickness=4., gamma=19., gamma_sat=21., phi=35.)]
    r = E.empuxo_ativo(None, None, 6., q=10., camadas=cam, nivel_agua=3.)
    assert [p['z'] for p in r['pontos']] == pytest.approx([0., 2., 2., 3., 6.])
    assert r['pontos'][3]['sigma'] == pytest.approx(17.614354, rel=REL)
    assert r['pontos'][4]['sigma'] == pytest.approx(26.557025, rel=REL)
    assert r['E'] == pytest.approx(99.963683, rel=REL)
    assert r['y_ap'] == pytest.approx(2.343078, rel=REL)
    assert r['agua']['U'] == pytest.approx(45., rel=1e-12)
    assert r['total']['Eh'] == pytest.approx(144.963683, rel=REL)
    assert r['total']['y_ap'] == pytest.approx(1.926156, rel=REL)


def test_camadas_iguais_reproduzem_homogeneo():
    cam = [dict(thickness=1., gamma=18., gamma_sat=20., phi=30.),
           dict(thickness=5., gamma=18., gamma_sat=20., phi=30.)]
    a = E.empuxo_ativo(None, None, 6., q=10., camadas=cam, nivel_agua=2.5)
    b = E.empuxo_ativo(18., 30., 6., q=10., gamma_sat=20., nivel_agua=2.5)
    assert a['total']['Eh'] == pytest.approx(b['total']['Eh'], rel=1e-12)
    assert a['total']['y_ap'] == pytest.approx(b['total']['y_ap'], rel=1e-12)


def test_camadas_no_trecho_com_terrapleno_inclinado():
    """[C] T1 com β = 10°: H' = 3,264490 (test_empuxo). Camadas na face: 1,0 + 2,0 = h_solo;
    no plano x = B a 1ª camada ganha a parte acima de h_solo: 1,0 + 0,264490 = 1,264490 m.
    Camadas iguais ao solo homogêneo → mesmo empuxo do 4.1 (44,93322 kN/m)."""
    s = _trecho(soil=dict(beta=10., layers=[dict(thickness=1., gamma=18., phi=30.),
                                            dict(thickness=2., gamma=18., phi=30.)]))
    r = E.empuxo_trecho(s)
    assert E.camadas_no_plano(s['soil'], r['H'])[0]['thickness'] == pytest.approx(1.264490, rel=REL)
    assert r['E'] == pytest.approx(44.93322, rel=REL)
    assert [p['z'] for p in r['pontos']][1] == pytest.approx(1.264490, rel=REL)


def test_diagrama_integra_para_as_resultantes():
    cam = [dict(thickness=2., gamma=18., phi=30.),
           dict(thickness=4., gamma=19., gamma_sat=21., phi=35.)]
    r = E.empuxo_ativo(None, None, 6., q=10., camadas=cam, nivel_agua=3., beta=10.)
    assert _soma_trapezios(r['pontos'], 'sigma_h') == pytest.approx(r['Eh'], rel=1e-12)
    assert _soma_trapezios(r['pontos'], 'sigma_v') == pytest.approx(r['Ev'], rel=1e-12)
    assert _soma_trapezios(r['agua']['pontos'], 'u') == pytest.approx(r['agua']['U'], rel=1e-12)


def test_na_exige_gamma_sat_e_fica_no_plano():
    with pytest.raises(ValueError, match='γsat'):
        E.empuxo_ativo(18., 30., 3., nivel_agua=1.)
    with pytest.raises(ValueError):
        E.empuxo_ativo(18., 30., 3., nivel_agua=4., gamma_sat=20.)
    with pytest.raises(ValueError):
        E.empuxo_ativo(18., 30., 3., nivel_agua=1., gamma_sat=9.)       # γsat <= γw


# ----------------------------------------------------------------------------- subpressão
def test_subpressao_triangular_sem_na_a_frente():
    """[C] B = 2, NA do tardoz a 3 m da face inferior: u_B = 30 kPa, u_0 = 0 (triangular)
    U = 30·2/2 = 30 kN/m a 2·(0 + 60)/(3·30) = 4/3 m de x = 0."""
    s = E.subpressao_base(2., 3.)
    assert (s['u_0'], s['u_B'], s['U']) == pytest.approx((0., 30., 30.))
    assert s['x_ap'] == pytest.approx(4 / 3, rel=1e-12)


def test_subpressao_trapezoidal_e_retangular():
    """[C] NA à frente a 1 m: u_0 = 10 → U = (10 + 30)/2·2 = 40 a 2·(10 + 60)/(3·40) = 7/6 m.
    Retangular (D-29): u = 30 em toda a base → U = 60 a 1,0 m."""
    s = E.subpressao_base(2., 3., 1.)
    assert s['U'] == pytest.approx(40.) and s['x_ap'] == pytest.approx(7 / 6, rel=1e-12)
    r = E.subpressao_base(2., 3., distribuicao='retangular')
    assert r['U'] == pytest.approx(60.) and r['x_ap'] == pytest.approx(1.)
    assert E.subpressao_base(2., None)['U'] == 0.


# ----------------------------------------------------------------------------- NA de cálculo (D-13)
def test_na_de_calculo_com_drenagem_eficaz():
    s = _trecho()                                          # example: dreno + barbacãs + fundo
    assert E.drenagem_efetiva(s) and E.na_de_calculo(s)[0] is None
    s = _trecho(soil=dict(water_level=1., gamma_sat=20.))
    assert E.na_de_calculo(s)[0] == 1.
    # só dreno de fundo como saída também é eficaz
    s = _trecho(drainage=dict(weep_holes=dict(enabled=False)))
    assert E.drenagem_efetiva(s)


@pytest.mark.parametrize('drenagem', [
    dict(back_drain=dict(enabled=False)),
    dict(weep_holes=dict(enabled=False), bottom_drain=dict(enabled=False)),
])
def test_na_de_calculo_sem_drenagem_eficaz_satura_o_aterro(drenagem):
    s = _trecho(drainage=drenagem)
    na, motivo = E.na_de_calculo(s)
    assert na == 3.0 and 'D-13' in motivo                  # NA = h_solo
    s = _trecho(drainage=drenagem, soil=dict(water_level=1., gamma_sat=20.))
    assert E.na_de_calculo(s)[0] == 3.0                    # NA informado mais baixo é elevado
    # sem γsat o cálculo pede o dado (nada é inventado)
    with pytest.raises(ValueError, match='γsat'):
        E.empuxo_trecho(_trecho(drainage=drenagem))
    # com γsat: igual ao NA no topo (test_na_no_topo_trecho_manual): 25 + 45 kN/m
    r = E.empuxo_trecho(_trecho(drainage=drenagem, soil=dict(gamma_sat=20.)))
    assert r['total']['Eh'] == pytest.approx(70., rel=1e-12)


def test_sem_drenagem_com_terrapleno_inclinado_satura_ate_o_topo_do_plano():
    """[C] T1 (B = 2,0; face do aterro em x = 0,5; h_solo = 3; q = 10; φ' = 30°) com β = 10°,
    dreno do tardoz desligado, γsat = 20, γw = 10 (γ' = 10). Revisão do 4.2: o NA de cálculo
    (h_solo) vira o topo do plano virtual, H' = 3 + 1,5·tg 10° = 3,264490 m (z_w = 0).
    Ka = 0,349520 ([B] 0,3495).
    Solo efetivo: σ'v = 10 + 10·z → σ'a(0) = 3,495198; σ'a(H') = 0,349520·42,644905 = 14,905240
      E_q = 0,349520·10·3,264490 = 11,410042; E_γ' = 0,349520·½·10·3,264490² = 18,623986
      E = 30,034028 kN/m (paralelo ao terrapleno, ω = 10°) a
      y = (11,410042·H'/2 + 18,623986·H'/3)/E = 1,294862 m
      Eh = 30,034028·cos 10° = 29,577743; Ev = 30,034028·sen 10° = 5,215354 (em x = 2,0)
    Água: U = ½·10·3,264490² = 53,284490 kN/m, horizontal, a H'/3 = 1,088163 m
    Total horizontal = 82,862234 kN/m; M_tomb = 29,577743·1,294862 + 53,284490·1,088163
      = 96,281339 kN·m/m; M_estab = 5,215354·2,0 = 10,430708 kN·m/m."""
    s = _trecho(soil=dict(beta=10., gamma_sat=20.), drainage=dict(back_drain=dict(enabled=False)))
    r = E.empuxo_trecho(s)
    assert r['H'] == pytest.approx(3.264490, rel=REL)
    assert r['z_w'] == pytest.approx(0., abs=1e-12)
    assert [p['sigma'] for p in r['pontos']] == pytest.approx([3.495198, 14.905240], rel=REL)
    assert r['E'] == pytest.approx(30.034028, rel=REL)
    assert r['y_ap_secao'] == pytest.approx(1.294862, rel=REL)
    assert r['Eh'] == pytest.approx(29.577743, rel=REL)
    assert r['Ev'] == pytest.approx(5.215354, rel=REL)
    assert r['agua']['U'] == pytest.approx(53.284490, rel=REL)
    assert r['agua']['y_ap_secao'] == pytest.approx(1.088163, rel=REL)
    assert r['total']['Eh'] == pytest.approx(82.862234, rel=REL)
    assert r['M_tomb'] == pytest.approx(96.281339, rel=REL)
    assert r['M_estab'] == pytest.approx(10.430708, rel=REL)
    # NA informado = h_solo com drenagem eficaz: mesmo tratamento (saturado até H')
    s2 = _trecho(soil=dict(beta=10., gamma_sat=20., water_level=3.))
    assert E.empuxo_trecho(s2)['total']['Eh'] == pytest.approx(82.862234, rel=REL)
    # NA abaixo de h_solo: não muda (z_w = H' − NA)
    s3 = _trecho(soil=dict(beta=10., gamma_sat=20., water_level=1.))
    assert E.empuxo_trecho(s3)['z_w'] == pytest.approx(3.264490 - 1., rel=REL)


def test_example_inalterado_pelo_item_4_2():
    # o example() tem drenagem completa e nenhum NA: empuxo do 4.1 (T1 = 37 kN/m, sem água)
    r = E.empuxo_trecho(P.validate(P.example())['segments'][0])
    assert r['E'] == pytest.approx(37., rel=1e-12) and r['agua']['U'] == 0.
