"""1.1.1: oráculos dedicados da regra 1/5 do CEB-70 e da punção conjunta (itens que a auditoria
0.7.19 deixou sem oráculo próprio). Valores refeitos à mão, por caminho independente do programa."""
import math

import pytest

from estructo.fundacoes.sapatas.sapatacalc import rules
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.project import example, validate


def _flexao_retangular(Md, b, d, fck=30., fyk=500.):
    """As (cm²) do bloco retangular (NBR 6118:2026, 17.2.2: 0,85·fcd, y = 0,8x), resolvido à mão."""
    fcd, fyd = fck/1.4*1000, fyk/1.15*1000
    # Md = 0,85·fcd·b·0,8x·(d − 0,4x)  →  0,272·fcd·b·x² − 0,68·fcd·b·d·x + Md = 0
    a, bb, c = .272*fcd*b, -.68*fcd*b*d, Md
    x = (-bb - math.sqrt(bb*bb - 4*a*c))/(2*a)
    return Md/(fyd*(d - .4*x))*1e4


def test_regra_um_quinto_do_ceb70(monkeypatch):
    """Sapata 1,00 × 4,00 × 0,60 m, pilar 0,40 × 0,40 m, Nd = 840 kN (q = 210 kPa).
    S1 a 0,15·ap dentro da face: balanços até S1 de 0,36 m (x) e 1,86 m (y).
    M_y = 210·1,00·1,86²/2 = 363,258 kN·m; M_x = 210·4,00·0,36²/2 = 54,432 kN·m.
    Com ρmín anulado, As_x (do momento) < As_y/5: a malha em x sobe a As_y/5 (CEB-70) e depois
    recebe a concentração da sapata alongada, × 2A/(A + W), W = ap + 2h = 1,60 m → × 1,4286."""
    monkeypatch.setattr(rules, 'rho_min_material', lambda *a, **k: 1e-9)
    p = example('Centrada')
    p['footing'].update(B=1.0, L=4.0, h=.6)
    validate(p)
    det = analyze(p)['results'][1]['design']
    ax, ay = det['armaduras']['inferior_x'], det['armaduras']['inferior_y']
    assert ay['Md'] == pytest.approx(210*1.0*1.86**2/2)
    assert ax['Md'] == pytest.approx(210*4.0*.36**2/2)
    dy = det['d_camadas']['y']
    As_y = _flexao_retangular(363.258, 1.0, dy)
    assert ay['req'] == pytest.approx(As_y, rel=1e-6)
    As_x_momento = _flexao_retangular(54.432, 4.0, .45)       # d = 1,5·c = 0,45 m (CEB-70)
    assert As_x_momento < As_y/5                               # a regra 1/5 governa
    assert ax['req'] == pytest.approx(As_y/5*2*4/(4+1.6), rel=1e-6)
    assert 'Elevada a 1/5 da maior (CEB-70)' in ax['nota']


def test_regra_um_quinto_nao_age_quando_nao_governa():
    """Sapata quadrada centrada: as duas malhas iguais, 1/5 não muda nada."""
    p = example('Centrada')
    p['footing'].update(B=2.6, L=2.6, h=.8)
    validate(p)
    arm = analyze(p)['results'][1]['design']['armaduras']
    assert '1/5' not in arm['inferior_x'].get('nota', '') + arm['inferior_y'].get('nota', '')


def test_puncao_conjunta_de_dois_pilares_proximos():
    """Associada 6,00 × 4,00 × 0,60 m, P1 e P2 (0,40 × 0,40 m) em x = ±0,50 m, 420 kN cada no
    cálculo, base rígida com q = 840/24 = 35 kPa. Envoltória convexa dos dois pilares: retângulo
    1,40 × 0,40 m; C′ conjunto afastado 2d (d = 0,5475 m):
    u = 2·(1,40 + 0,40) + 2π·2d; área = 1,40·0,40 + 2d·2·(1,40 + 0,40) + π·(2d)²;
    τSd = (ΣN − q·área)/(u·d), sem momentos (grupo simétrico)."""
    p = example('Associada')
    p['footing'].update(B=6.0, L=4.0, h=.6)
    p['columns'][0]['x'], p['columns'][1]['x'] = -.5, .5
    validate(p)
    det = analyze(p)['results'][1]['design']
    g = next(x for x in det['puncao'] if x.get('contorno') == 'C′ conjunto')
    d = det['d']
    assert d == pytest.approx(.6 - .04 - .0125)                # média das camadas: h − c − Ø
    r = 2*d
    u = 2*(1.4 + .4) + 2*math.pi*r
    area = 1.4*.4 + r*2*(1.4 + .4) + math.pi*r*r
    reducao = 35*area
    tau = (840 - reducao)/(u*d)
    assert g['membros'] == ['P1', 'P2']
    # o programa discretiza os arcos em polígono inscrito: diferença < 0,1 %
    assert g['u'] == pytest.approx(u, rel=1e-3)
    assert g['reducao'] == pytest.approx(reducao, rel=2e-3)
    assert g['tau_sd'] == pytest.approx(tau, rel=3e-3)
    assert g['tau_sd'] >= tau*(1 - 1e-9)                       # polígono inscrito: a favor da segurança
