"""Exemplos de Bastos (2019), «Sapatas de fundação», refeitos à mão na auditoria 0.7.19 (dossiê,
seção «Pontos estranhos»): onde o programa e o livro divergem, a conta à mão mostra que o programa
está certo. C25, Ø 10 mm, c = 4 cm, pilar 100 × 20 cm, Nd = 2240 kN, Md = 140 kN·m (My)."""
import pytest

from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.project import example


def bastos(h, N=2240., M=140.):
    p = example('Centrada')
    p['footing'].update(B=3.0, L=2.2, h=h, cover=.04)
    p['columns'][0].update(width=1.0, depth=.2)
    p['cases'] = [dict(id='C2', nature='De cálculo', self_weight_factor=0., source='Bastos (2019)')]
    p['actions'] = [dict(case='C2', column='P1', N=N, Hx=0., Hy=0., Mx=0., My=M, Mz=0., z=0.)]
    p['materials'].update(fck=25., bar_diameter=10., column_bar_diameter=16., transverse_reinforcement=False,
                          arranjos={'inferior_x': 10., 'inferior_y': 10.})   # Ø do livro, sem subir (0.7.27)
    p['soil']['limit'] = 1e4
    return analyze(p)['results'][0]


def test_ex3_contorno_c_com_o_termo_do_momento():
    """Ex. 3 (h = 80 cm, rígida): o livro dá τSd = 1,24 MPa no contorno C sem o termo K·MSd/(Wp·d);
    a NBR 6118:2026, 19.5.3.1, manda calcular τSd como em 19.5.2 (com o momento). À mão: u = 2·(1,0 +
    0,2) = 2,4 m; d = 0,80 − 0,04 − 0,01 = 0,75 m; reação sob o pilar descontada (19.5.2.1):
    q = 2240/6,6 = 339,39 kPa × 0,2 m² = 67,88 kN → F = 2172,1 kN; Wp = C1²/2 + C1·C2 = 0,5 + 0,2 =
    0,7 m²; K = 0,80 (C1/C2 = 5, Tabela 19.2, valor de C1/C2 = 3); τSd = 2172,1/(2,4·0,75) +
    0,8·140/(0,7·0,75) = 1206,7 + 213,3 = 1420,0 kPa."""
    r = bastos(.80)
    c = next(x for x in r['design']['puncao'] if x['contorno'] == 'C')
    assert r['design']['d'] == pytest.approx(.75)
    assert c['u'] == pytest.approx(2.4) and c['F'] == pytest.approx(2240 - 2240/6.6*.2, rel=1e-3)
    assert c['tau_sd'] == pytest.approx(c['F']/(2.4*.75) + .8*140/(.7*.75), rel=1e-6)
    assert c['tau_sd'] == pytest.approx(1420.0, rel=1e-3)             # o livro: 1240 kPa, sem o momento


def test_ex5_cortante_a_d_da_face():
    """Ex. 5 (h = 60 cm, flexível): VSd a d da face. À mão: d = 0,555 m (camada em x); corte em
    x = 0,5 + 0,555 = 1,055 m; q(x) = N/A + M·x/I, I = L·B³/12 = 4,95 m⁴: q(1,055) = 369,23 e
    q(1,5) = 381,81 kPa; VSd = (369,23 + 381,81)/2 · 0,445 · 2,2 = 367,6 kN. (Na face do pilar o
    livro dá 339,4 kN, mas a própria fórmula do livro dá 407,3 kN: erro de transcrição do exemplo.)"""
    r = bastos(.60)
    ck = next(c for c in r['checks'] if 'ortante' in c['verificacao'])
    assert 'VSd = 367.6 kN' in ck['detalhe'] and ck['estado'] == 'Atende'
    q1, q2 = 2240/6.6 + 140*1.055/4.95, 2240/6.6 + 140*1.5/4.95
    assert (q1 + q2)/2*.445*2.2 == pytest.approx(367.6, abs=.1)
