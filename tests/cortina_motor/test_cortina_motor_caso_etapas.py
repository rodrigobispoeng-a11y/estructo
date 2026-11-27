"""Comparação por etapas com o GEO5 (`docs/validacao-geo5/Caso-etapas.md`). Os números do GEO5 são os das telas, nunca ajustados; as tolerâncias marcam a diferença registrada, não validam o caso.

À mão: T = P0 na instalação (D-173): 240·cos 20°/3 = 75,18 kN/m na horizontal, por metro.
"""
import importlib.util
import math
import pathlib

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
_e = importlib.util.spec_from_file_location('caso_etapas', pathlib.Path(__file__).resolve().parent / 'geo5' / 'caso_etapas.py')
C = importlib.util.module_from_spec(_e)
_e.loader.exec_module(C)

CAM = [dict(thickness=1., gamma=19., gamma_sat=19., phi=30., c=0., kh=14700.), dict(thickness=6., gamma=16., gamma_sat=16., phi=27., c=10., kh=25240.), dict(thickness=5., gamma=17.5, gamma_sat=17.5, phi=27., c=15., kh=45490.),
       dict(thickness=2., gamma=18., gamma_sat=18., phi=28., c=20., kh=148500.), dict(thickness=30., gamma=18., gamma_sat=18., phi=28., c=20., kh=302680.)]
LIN = [dict(z=2.5, alpha=20., s_t=3., L_l=10.5, L_b=7.5, D_b=.15, q_s=200., A_s=804., E_s=205., f_yk=1050., P0=240., carater='permanente', fixacao='rosca'),
       dict(z=5.87, alpha=20., s_t=2., L_l=8.5, L_b=10.5, D_b=.15, q_s=200., A_s=1018., E_s=205., f_yk=1050., P0=400., carater='permanente', fixacao='rosca'),
       dict(z=10.97, alpha=20., s_t=2., L_l=6., L_b=10., D_b=.15, q_s=200., A_s=1018., E_s=205., f_yk=1050., P0=400., carater='permanente', fixacao='rosca')]
ETA = [(3.3, [], None), (3.3, [1], None), (6.67, [1], None), (6.68, [1, 2], None), (11.77, [1, 2], None), (11.77, [1, 2, 3], None), (14.27, [1, 2, 3], None)]


@pytest.fixture(scope='module')
def res():
    g = C.base(14.27, 'JUSTAPOSTA', 1., 1., 13.5, 20., [dict(k) for k in CAM], 27., 10., 16., [dict(l) for l in LIN])
    return {p: C.correr(g, ETA, 18.3, 62750., 1., p, dois=False)[0] for p in (True, False)}


def test_balanco_confere(res):
    x = res[True][0][0]
    assert x['M'] == pytest.approx(56.56, rel=.05) and x['V'] == pytest.approx(31.24, rel=.10) and x['d'] == pytest.approx(11.9, rel=.10)


def test_protensao_na_instalacao_a_mao(res):
    assert res[True][1][0]['T'][0] == pytest.approx(240. * math.cos(math.radians(20.)) / 3., abs=.1)
    assert res[True][3][0]['T'][1] == pytest.approx(400. * math.cos(math.radians(20.)) / 2., rel=.002)


def test_envoltoria_registrada(res):
    Mp, Ml = (max(f[0]['M'] for f in res[p]) for p in (True, False))
    assert Mp == pytest.approx(152.04, rel=.05)
    assert Ml == pytest.approx(152.04, rel=.20) and Ml < Mp


M7 = ([(4.5, 19.5, 20., 16.), (1., 19.5, 22., 14.), (10.6, 22., 40., 100.), (4., 19., 24., 20.), (1., 21., 30., 35.), (10., 21., 40., 100.)])
ETA7 = [(3., [], 10.), (3., [1], 10.), (6.5, [1], 10.), (6.5, [1, 2], 10.), (9., [1, 2], 10.), (9., [1, 2, 3], 10.), (11.5, [1, 2, 3], 12.), (11.5, [1, 2, 3, 4], 12.), (13.5, [1, 2, 3, 4], 15.5), (13.5, [1, 2, 3, 4, 5], 15.5), (15., [1, 2, 3, 4, 5], 15.5)]


def _m7(tipo, D, s, f):
    cam, t = [], 0.
    for h, y, fi, c in M7:
        fim = t + h
        while t < fim - 1e-9:
            e = min(1. if t < 5. else fim - t, fim - t)
            cam.append(dict(thickness=e, gamma=y, gamma_sat=y, phi=fi, c=c, kh=f * 2000. * min(t + e / 2., 5.)))
            t += e
    mk = lambda z, Ll, Lb, a, F: dict(z=z, alpha=a, s_t=4., L_l=Ll, L_b=Lb, D_b=.15, q_s=200., A_s=804.25, E_s=210., f_yk=1050., P0=F, carater='permanente', fixacao='rosca')
    lin = [mk(2.5, 13., 6., 15., 300.), mk(5.5, 10., 6., 17.5, 350.), mk(8.5, 7., 6., 20., 400.), mk(11., 6., 4., 22.5, 500.), mk(13., 5., 3., 25., 550.)]
    return C.base(15., tipo, D, s, 7.5, 25., cam, 20., 16., 19.5, lin, na=10.)


def test_m7_por_metro_fica_a_favor_da_seguranca_em_m_e_v():
    r = C.correr(_m7('JUSTAPOSTA', 1., 1., 1.), ETA7, 21., 210e6 * 29210e-8 / 2., 1., True, dois=True)[0]
    f = next(c for c in r[10] if c['cen'] == 'informado')
    assert 41.03 < f['M'] < 41.03 * 1.45 and 86.41 < f['V'] < 86.41 * 1.25
    assert max(next((c for c in e if c['cen'] == 'informado'), e[0])['M'] for e in r) == pytest.approx(50.73, rel=.15)


def test_m7_perfil_espacado_no_ativo_acusa_mecanismo():
    r, msg = C.correr(_m7('ESPACADA', 1., 2., 2.), ETA7, 21., 210e6 * 29210e-8, 2., True, escala=2., dois=False)
    assert r is None and 'Não atende — mecanismo' in msg


def test_tirante_de_cima_abaixo_do_geo5_fica_registrado(res):
    # D-180, lado contido sempre no ativo: 88,8 contra 260,01; a verificação usa o piso de P0, 240 (D-173)
    t = res[True][6][0]['T'][0] * 3. / math.cos(math.radians(20.))
    assert t < 260.01 * .5
