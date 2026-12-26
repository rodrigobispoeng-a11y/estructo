"""1.1.1 (item A1 da avaliação): arranque com barras tracionadas e tração local no pilar.

Oráculo à mão (C30, CA-50, Ø 12,5, boa aderência, NBR 6118:2026, 9.3.2.1 e 9.4.2.4-9.4.2.5):
fctd = 0,21·30^(2/3)/1,4 = 1,4482 MPa; fbd = 2,25·fctd = 3,2585 MPa;
ℓb = (12,5/4)·(434,78/3,2585) = 416,97 mm ≥ 25Ø; com gancho em tração ℓb,nec = 0,7·ℓb = 291,9 mm
≥ ℓb,mín = máx(0,3ℓb; 10Ø; 100 mm) = 125,1 mm.
Pilar 0,40 × 0,40 m: σmín = N/A − |My|/W, W = 0,4·0,4²/6 = 0,010667 m³.
"""
import pytest

from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.project import example, validate
from estructo.fundacoes.sapatas.sapatacalc.structure import tracao_na_secao
from estructo.fundacoes.sapatas.sapatacalc.design import CargaPilar, Pilar

LB = 12.5/4*(500/1.15)/(2.25*.21*30**(2/3)/1.4)/1000   # m


def _checks(p, caso='C2'):
    validate(p)
    a = analyze(p)
    r = next(r for r in a['results'] if r['case'] == caso) if 'case' in a['results'][0] else a['results'][1]
    return {c['verificacao']: c for c in r['checks']}, r


def test_sigma_minima_da_secao():
    c = CargaPilar(Pilar('P1', 0., 0., .4, .4), 200., 0., 100.)
    assert tracao_na_secao(c) == pytest.approx(200/.16 - 100/(.4*.4**2/6))
    assert tracao_na_secao(CargaPilar(Pilar('P1', 0., 0., .4, .4), 200., 0., 5.)) > 0


def test_flexao_composta_traciona_barras_e_verifica_o_pe_dobrado():
    p = example('Centrada')
    p['footing'].update(h=.9)
    for a in p['actions']:
        f = 1.4 if a['case'] == 'C2' else 1.
        a.update(N=300.*f, My=120.*f)          # e = 0,40 m ≫ núcleo central (b/6 = 0,067 m)
    ck, r = _checks(p)
    c = ck['Arranque dos pilares']
    arr = r['design']['arranque'][0]
    assert arr['lb'] == pytest.approx(LB, rel=1e-4)
    assert arr['lb_nec_t'] == pytest.approx(.7*LB, rel=1e-4)
    assert arr['tracionados'] == ['P1'] and arr['ok_t']
    assert 'Barras tracionadas em P1' in c['detalhe'] and '29.2 cm' in c['detalhe']
    assert c['estado'] == 'Atende'


def test_tracao_local_no_pilar_da_associada():
    p = example('Associada')
    p['footing'].update(h=.8)
    for a in p['actions']:
        if a['column'] == 'P2':
            a['N'] = -40. if a['case'] == 'C1' else -56.
    ck, r = _checks(p)
    c = ck['Tração local no pilar P2']
    assert c['estado'] == 'Atende'
    assert 'Nd = −56.0 kN' in c['detalhe']
    # As ≥ Nd/fyd = 56/(500/1,15·1000) m² = 1,29 cm²
    assert '1.29 cm²' in c['detalhe']
    ck1, _ = _checks(p, 'C1')
    assert ck1['Tração local no pilar P2']['estado'] == 'Não aplicável'


def test_compressao_governa_o_arranque():
    """Com o pé dobrado, 0,7·ℓb < ℓb: a ancoragem de tração nunca governa quando a de compressão
    (barra reta, α = 1) atende; com Ø 25 as duas reprovam e o estado é «Não atende»."""
    p = example('Centrada')
    p['footing'].update(h=.9)
    p['materials']['column_bar_diameter'] = 25.
    for a in p['actions']:
        f = 1.4 if a['case'] == 'C2' else 1.
        a.update(N=300.*f, My=120.*f)
    ck, r = _checks(p)
    arr = r['design']['arranque'][0]
    assert arr['tracionados'] == ['P1']
    assert arr['lb_nec_t'] < arr['lb_nec'] and arr['lb_nec'] > arr['disponivel']
    assert ck['Arranque dos pilares']['estado'] == 'Não atende'
