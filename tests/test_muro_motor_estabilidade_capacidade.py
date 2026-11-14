"""Item 4.4c: solo de fundação e capacidade de carga com FS (murocalc/estabilidade.py).

ORÁCULOS (escritos ANTES do código; nunca ajustados para o código passar):

Método (Das, B. M., *Principles of Foundation Engineering*, 7ª ed., cap. 8, verificação da
capacidade de carga de muros, que aplica a equação geral de Meyerhof do cap. 3 com largura
efetiva B' = B − 2e e FS = qu/q_toe):
    qu = c'·Nc·Fcd·Fci + q·Nq·Fqd·Fqi + ½·γ2·B'·Nγ·Fγd·Fγi   (fatores de forma = 1: corrida)
    Nq = tg²(45° + φ'/2)·e^(π·tg φ') (Reissner); Nc = (Nq − 1)·cotg φ' (Prandtl);
    Nγ = 2·(Nq + 1)·tg φ' (Vesić)  — Das, cap. 3, Tabela 3.3;
    Fqd = 1 + 2·tg φ'·(1 − sen φ')²·(D/B'); Fcd = Fqd − (1 − Fqd)/(Nc·tg φ'); Fγd = 1 (Hansen);
    ψ = arctg(ΣPh/ΣV); Fci = Fqi = (1 − ψ/90°)²; Fγi = (1 − ψ/φ')² (Meyerhof & Hanna).

[Das1] Das, 7ª ed., Exemplo 8.1 (φ'2 = 20°, c'2 = 40 kPa, γ2 = 19, D = 1,5 m, B = 4 m):
       e = 0,406; B' = 4 − 2·0,406 = 3,188 m; Nc = 14,83; Nq = 6,4; Nγ = 5,39; ψ = 18,7°;
       q_toe = 189,2 kPa — conferidos na reprodução de A. A. Basma, *Foundation Engineering*,
       cap. 6, Ex. 2 (https://pdfcoffee.com/4-t-pdf-free.html), que corta o texto antes de qu.
       [C] completando com as fórmulas acima: q = 19·1,5 = 28,5; Fqd = 1 + 0,3151·(1,5/3,188)
       = 1,1483; Fcd = 1,1483 − (1 − 1,1483)/(14,83·tg 20°) = 1,1757; ψ = arctg(158,95/470,45)
       = 18,668°; Fci = Fqi = (1 − 18,668/90)² = 0,62817; Fγi = (1 − 18,668/20)² = 0,00443;
       qu = 438,26 + 131,56 + 0,72 = 570,54 kPa; FS = 570,54/189,2 = 3,02.
[Das-EN] Exemplo de muro de flexão em unidades inglesas resolvido pelo método de Das
       (retainingwalldesign.wordpress.com, 2012-04-29, "Retaining wall design calculation
       example"): c'2 = 0,9 ksf, φ'2 = 18°, γ2 = 0,107 kcf, D = 4 ft, B = 12,5 ft, e = 0,464 ft,
       ΣV = 24,98, Ph = 8,06 kip/ft → B' = 11,572; Nc = 13,1; Nq = 5,26; Nγ = 4,07;
       q = 0,428 ksf; Fqd = 1,107; ψ = 17,88°; Fci = Fqi = 0,642; Fγi = 0; qu = 10,21 ksf;
       q_toe = 2,44 → FS = 4,18.
[C]    Cálculos manuais documentados em cada teste.
"""
import copy
import math

import pytest

from estructo.fundacoes.muros.motor import estabilidade as S
from estructo.fundacoes.muros.motor import trecho as P

LIVRO = 0.02
REL = 1e-5


def _trecho(fundacao=None, **mods):
    s = P.new_segment('T1')
    for bloco in ('section', 'soil', 'criteria', 'materials'):
        s[bloco].update(mods.pop(bloco, {}))
    for k, v in mods.pop('drainage', {}).items():
        s['drainage'][k].update(v)
    if fundacao:
        s['foundation_soil'].update(fundacao)
    s.update(mods)
    proj = dict(schema_version=1, format='MuroCalc', name='teste', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[s])
    return P.validate(proj)['segments'][0]


PARAM = dict(mode='parameters', gamma=19., phi=25., c=10.)


# ----------------------------------------------------------------------------- funções básicas
def test_fatores_capacidade_das():
    """[Das1] φ' = 20°: Nc 14,83, Nq 6,4, Nγ 5,39; [Das-EN] φ' = 18°: 13,1 / 5,26 / 4,07;
    [C] φ' = 0: Nc = π + 2 = 5,14, Nq = 1, Nγ = 0."""
    assert S.fatores_capacidade(20.) == pytest.approx((14.83, 6.40, 5.39), rel=LIVRO)
    assert S.fatores_capacidade(18.) == pytest.approx((13.1, 5.26, 4.07), rel=LIVRO)
    assert S.fatores_capacidade(0.) == pytest.approx((math.pi + 2, 1., 0.), rel=1e-12)


def test_capacidade_das_8_1():
    r = S.capacidade_carga(c=40., phi=20., gamma=19., q=28.5, D=1.5, B=4., e=.406, N=470.45,
                           H=158.95)
    assert r['B_ef'] == pytest.approx(3.188, rel=LIVRO)
    assert r['psi'] == pytest.approx(18.7, rel=LIVRO)
    assert (r['Fqd'], r['Fcd']) == pytest.approx((1.1483, 1.1757), rel=REL * 100)
    assert (r['Fci'], r['Fgi']) == pytest.approx((.62817, .00443), rel=1e-3)
    assert r['qu'] == pytest.approx(570.54, rel=LIVRO)
    assert r['qu'] / 189.2 == pytest.approx(3.02, rel=LIVRO)


def test_capacidade_exemplo_ingles():
    """[Das-EN] qu = 10,21 ksf; FS = qu/q_toe = 10,21/2,44 = 4,18."""
    r = S.capacidade_carga(c=.9, phi=18., gamma=.107, q=.428, D=4., B=12.5, e=.464, N=24.98,
                           H=8.06)
    assert r['B_ef'] == pytest.approx(11.572, rel=LIVRO)
    assert r['Fqd'] == pytest.approx(1.107, rel=LIVRO)
    assert r['Fci'] == pytest.approx(.642, rel=LIVRO)
    assert r['Fgi'] == pytest.approx(0., abs=1e-3)
    assert r['qu'] == pytest.approx(10.21, rel=LIVRO)
    assert r['qu'] / 2.44 == pytest.approx(4.18, rel=LIVRO)


def test_capacidade_phi_zero_e_psi_maior_que_phi():
    """[C] φ' = 0, c' = 50, D = 0, B = 2, e = 0, H = 0: qu = 50·5,1416 = 257,08.
    ψ >= φ' → Fγi = 0 (φ' = 10°, H/N = 1 → ψ = 45°)."""
    r = S.capacidade_carga(c=50., phi=0., gamma=18., q=0., D=0., B=2., e=0., N=100., H=0.)
    assert r['qu'] == pytest.approx(50 * (math.pi + 2), rel=1e-12)
    r = S.capacidade_carga(c=0., phi=10., gamma=18., q=0., D=0., B=2., e=0., N=100., H=100.)
    assert r['Fgi'] == 0.


# ----------------------------------------------------------------------------- trecho
def test_t1_parametros_sem_embutimento_pior_caso():
    """[C] T1 com solo de fundação γ = 19, φ' = 25°, c' = 10; passivo desligado → D = 0 (D-10);
    ΣEh = 37; sem água. φ' = 25°: Nq = tg²57,5°·e^(π·tg 25°) = 2,463913·4,327394 = 10,66214;
    Nc = 9,66214/0,466308 = 20,72053; Nγ = 2·11,66214·0,466308 = 10,87629.
    Caso sem sobrecarga: N = 101,4; e = 0,314349; B' = 1,371302; ψ = arctg(37/101,4) = 20,0466°;
    Fci = (1 − 20,0466/90)² = 0,604133; Fγi = (1 − 20,0466/25)² = 0,039258;
    qu = 10·20,72053·0,604133 + ½·19·1,371302·10,87629·0,039258 = 125,1796 + 5,5624 = 130,7420;
    σmáx = 98,5125 → FS = 1,32716.
    Caso com sobrecarga: N = 116,4; e = 0,241624; B' = 1,516753; ψ = 17,6339°; qu = 147,5691;
    σmáx = 100,3875 → FS = 1,47000.
    FS = mín = 1,32716 (sem sobrecarga — não é o caso de σmáx!) < 3,0 → Não atende."""
    r = S.verificar_capacidade_carga(_trecho(fundacao=PARAM))
    assert r['casos']['nenhuma']['qu'] == pytest.approx(130.7420, rel=REL)
    assert r['casos']['sobrecarga']['qu'] == pytest.approx(147.5691, rel=REL)
    assert r['casos']['nenhuma']['FS'] == pytest.approx(1.32716, rel=REL)
    assert r['casos']['sobrecarga']['FS'] == pytest.approx(1.47000, rel=REL)
    assert r['FS'] == pytest.approx(1.32716, rel=REL) and r['caso'] == 'nenhuma'
    assert r['D'] == 0. and r['limite'] == 3.0
    assert r['estado'] == S.NAO_ATENDE
    assert r['check']['verificacao'] == 'Capacidade de carga'


@pytest.mark.usefixtures('capacidade_antes_873')
def test_t1_parametros_com_embutimento():
    """[C] idem com passivo ligado e h_frente = 1,0 → D = 1,0, q = 19·1,0 = 19 (γ do solo à
    frente = γ do solo de fundação).
    Sem sobrecarga: Fqd = 1 + 2·0,466308·(1 − 0,422618)²·(1/1,371302) = 1,226723;
    Fcd = 1,226723 + 0,226723/(20,72053·0,466308) = 1,250188;
    qu = 156,4980 + 19·10,66214·1,226723·0,604133 + 5,5624 = 156,4980 + 150,1334 + 5,5624
       = 312,1939; FS = 312,1939/98,5125 = 3,16908.
    Com sobrecarga: qu = 335,6919; FS = 3,34396. FS = 3,16908 >= 3 → Atende."""
    r = S.verificar_capacidade_carga(_trecho(fundacao=PARAM,
                                             soil=dict(passive=True, h_front=1.)))
    assert r['D'] == pytest.approx(1., rel=REL) and r['q'] == pytest.approx(19., rel=REL)
    assert r['casos']['nenhuma']['qu'] == pytest.approx(312.1939, rel=REL)
    assert r['casos']['sobrecarga']['FS'] == pytest.approx(3.34396, rel=REL)
    assert r['FS'] == pytest.approx(3.16908, rel=REL)
    assert r['estado'] == S.ATENDE


@pytest.mark.usefixtures('capacidade_antes_873')
def test_t1_parametros_com_na_gamma_submerso():
    """[C] T1 com NA = 1,0 (aterro γsat = 20) e solo de fundação γsat = 20 → γ' = 10 no termo de
    Nγ (NA acima da base: zona de ruptura submersa — D-33); D = 0. Casos do 4.4b (efetivos):
    sem sobrecarga N = 93,5, e = 0,384017, σ (total, padrão) = 101,1932; ΣEh = 40,6667;
      B' = 1,231967; ψ = arctg(40,6667/93,5) = 23,5060°; Fci = 0,545858; Fγi = 0,003571;
      qu = 113,1046 + 0,2392 = 113,3439; FS = 1,12007;
    com sobrecarga N = 108,5, e = 0,296365, σ = 102,4833: qu = 125,8259; FS = 1,22777."""
    seg = _trecho(fundacao=dict(PARAM, gamma_sat=20.), soil=dict(gamma_sat=20., water_level=1.))
    r = S.verificar_capacidade_carga(seg)
    assert r['gamma_ng'] == pytest.approx(10., rel=REL)
    assert r['casos']['nenhuma']['qu'] == pytest.approx(113.3439, rel=REL)
    assert r['casos']['sobrecarga']['qu'] == pytest.approx(125.8259, rel=REL)
    assert r['FS'] == pytest.approx(1.12007, rel=REL)


def test_na_sem_gamma_sat_do_solo_de_fundacao_erro():
    seg = _trecho(fundacao=PARAM, soil=dict(gamma_sat=20., water_level=1.))
    with pytest.raises(ValueError, match='γsat'):
        S.verificar_capacidade_carga(seg)


@pytest.mark.usefixtures('capacidade_antes_873')
def test_das_8_1_trecho_completo():
    """[Das1] + [C] trecho do 4.4a/4.4b com o solo de fundação do livro: FS = 3,02 — cálculo manual
    completando o Ex. 8.1 (o qu não foi confirmado na reprodução; ver cabeçalho)."""
    seg = _trecho(fundacao=dict(mode='parameters', gamma=19., phi=20., c=40.),
                  section=dict(wall_height=6.7, t_top=.7, t_base=.7, tapered=False,
                               base_height=.7, B=4., a=.7),
                  soil=dict(h_soil=6.7, gamma=18., phi=30., c=0., delta=20., beta=10., q=0.,
                            h_front=1.5, passive=True),
                  materials=dict(concrete_weight=23.58))
    f = [x for x in S.forcas_verticais(seg) if x['grupo'] != 'concreto_fuste']
    for pts in ([(.9, .7), (1.4, .7), (1.4, 6.7), (.9, 6.7)], [(.7, .7), (.9, .7), (.9, 6.7)]):
        p = S.peso_poligono(pts, 23.58)
        f.append(dict(nome='livro', grupo='concreto_fuste', V=p['V'], x=p['x'], y=p['y'],
                      M=p['V'] * p['x'], uso=S.USO_SEMPRE, estabilizante=True, origem='Das 8.1'))
    r = S.verificar_capacidade_carga(seg, forcas=f)
    c = r['casos']['nenhuma']
    assert c['B_ef'] == pytest.approx(3.188, rel=LIVRO)
    assert c['psi'] == pytest.approx(18.7, rel=LIVRO)
    assert c['qu'] == pytest.approx(570.54, rel=LIVRO)
    assert r['FS'] == pytest.approx(3.02, rel=LIVRO)
    assert r['estado'] == S.ATENDE
    # deslizamento com o solo de fundação (sem passar phi_base/c_base): coesão ligada e passivo
    # integral como no livro → FS 2,73 (oráculo do 4.4a)
    d = S.verificar_tombamento_deslizamento(seg, forcas=f, coesao_base=True, fs_passivo=1.,
                                            passivo_dente='das')['deslizamento']
    assert d['phi_base'] == 20. and d['c_base'] == 40.
    assert d['FS'] == pytest.approx(2.73, rel=LIVRO)


# ----------------------------------------------------------------------------- integração
def test_modo_sigma_adm_inalterado():
    """Modo σadm: 4 checks iguais aos do 4.4a/4.4b (T1: tombamento atende, deslizamento não,
    e/B e σmáx atendem); capacidade de carga "Não verificado" (D-06: sem FS sobre σadm)."""
    seg = P.validate(P.example())['segments'][0]
    t = S.verificar_trecho(seg)
    assert [c['verificacao'] for c in t['checks']] == ['FS tombamento', 'FS deslizamento',
                                                        'Excentricidade e/B',
                                                        'Tensão na base σmáx']
    assert [c['estado'] for c in t['checks']] == [S.ATENDE, S.NAO_ATENDE, S.ATENDE, S.ATENDE]
    assert t['checks'][3]['valor'] == pytest.approx(100.3875, rel=1e-9)
    assert t['checks'][1]['valor'] == pytest.approx(0.997475, rel=1e-6)
    r = S.verificar_capacidade_carga(seg)
    assert r['estado'] == S.NAO_VERIFICADO


@pytest.mark.usefixtures('capacidade_antes_873')
def test_modo_parametros_quarto_check_e_capacidade():
    """Modo parâmetros: o 4º check passa a ser "Capacidade de carga" (substitui σmáx × σadm,
    D-06/D-33). Deslizamento com φ' = 25° do solo de fundação (D-31 → D-33):
    101,4·tg(⅔·25°)/37 = 101,4·0,299560/37 = 0,820955."""
    seg = _trecho(fundacao=PARAM, soil=dict(passive=True, h_front=1.))
    t = S.verificar_trecho(seg)
    assert [c['verificacao'] for c in t['checks']] == ['FS tombamento', 'FS deslizamento',
                                                        'Excentricidade e/B',
                                                        'Capacidade de carga']
    assert t['checks'][3]['valor'] == pytest.approx(3.16908, rel=REL)
    assert t['checks'][3]['estado'] == S.ATENDE
    # passivo com o solo à frente = solo de fundação (γ 19, φ' 25°): Kp = tg²57,5° = 2,463913;
    # Pp = ½·19·1²·2,463913 = 23,4072 → ÷ 2 = 11,7036
    d = t['fs']['deslizamento']
    assert d['Pp'] == pytest.approx(11.7036, rel=REL)
    assert d['FS'] == pytest.approx((101.4 * math.tan(math.radians(50 / 3)) + 11.7036) / 37,
                                    rel=REL)


def test_solo_a_frente_proprio():
    """[C] gamma_front = 17, phi_front = 30°: q da capacidade = 17·1,0 = 17; passivo Kp = 3,
    Pp = ½·17·1·3 = 25,5 → ÷ 2 = 12,75."""
    seg = _trecho(fundacao=dict(PARAM, gamma_front=17., phi_front=30.),
                  soil=dict(passive=True, h_front=1.))
    assert S.verificar_capacidade_carga(seg)['q'] == pytest.approx(17., rel=REL)
    d = S.verificar_tombamento_deslizamento(seg)['deslizamento']
    assert d['Pp'] == pytest.approx(12.75, rel=REL)


def test_resultante_fora_da_base_nao_atende():
    seg = _trecho(fundacao=PARAM, section=dict(B=1.))
    r = S.verificar_capacidade_carga(seg)
    assert r['estado'] == S.NAO_ATENDE and r['FS'] == 0.



def test_nao_altera_o_trecho():
    seg = _trecho(fundacao=PARAM)
    antes = copy.deepcopy(seg)
    S.verificar_trecho(seg)
    assert seg == antes
