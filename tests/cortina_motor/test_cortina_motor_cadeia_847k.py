"""Item 8.47k: a viga sobre molas com patamar e tirantes só de tração é um problema convexo; se há equilíbrio, a solução é única, e a iteração não pode parar sem ela.

Causa medida com `docs/validacao-geo5/caso_geo5a_fase3.py`: a cadeia do Caso GEO5-A não fechava com o padrão, e fechava só trocando o kh ou tirando o patamar. Não era falta de equilíbrio.
ORÁCULOS:
- Dois métodos independentes: o conjunto ativo, onde ele fecha, e o Newton com busca exata dão o mesmo y.
- À mão, carga uniforme q 10 kN/m numa viga livre, mola k 1000 kN/m²: y = q/k = 0,010 m, M = 0.
- À mão, a mesma carga com patamar de 5 kN/m: a reação máxima 5·L é menor que a carga 10·L: sem equilíbrio.
- Equilíbrio global de cada etapa, que não usa o solver: Σ(solo) + Σ(tirantes) = Σ(água).
"""
import sys
from pathlib import Path

import numpy as np
import pytest

from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS

sys.path.insert(0, str(Path(__file__).resolve().parent / 'geo5'))


def _d(v, L=10.):
    return DS.Diagrama([(0., L, float(v), float(v))])


@pytest.fixture
def so_newton(monkeypatch):
    monkeypatch.setattr(AP, 'ITER_ATIVO', 0)
    monkeypatch.setattr(DS, 'ITER_MAX', 0)


def test_uniforme_a_mao(so_newton):
    r = AP.viga_molas_apoios(10., 1e4, _d(10.), _d(1000.))
    assert r['convergiu'] and np.allclose(r['y'], .01, atol=1e-6) and max(abs(np.array(r['M']))) < 1e-3


def test_sem_equilibrio_a_mao(so_newton):
    r = AP.viga_molas_apoios(10., 1e4, _d(10.), _d(1000.), r_lim_pos=_d(5.), r_lim_neg=_d(5.))
    assert not r['convergiu'] and r['mecanismo'] and 'sem equilíbrio' in r['mensagem']


@pytest.mark.parametrize('aps', [[], [dict(z=2., rigidez=5e4, pre_carga=100., tipo='tirante', y_inst=0.)], [dict(z=2., rigidez=5e4, pre_carga=0., tipo='tirante', y_inst=.05), dict(z=5., rigidez=5e4, pre_carga=200., tipo='tirante', y_inst=0.)], [dict(z=1., rigidez=None, tipo='laje')]])
def test_dois_metodos_dao_o_mesmo(monkeypatch, aps):
    L = 10.
    args = (L, 2e4, DS.Diagrama([(0., 4., 15., 15.), (4., L, 0., 0.)]), DS.Diagrama([(0., 4., 0., 0.), (4., L, 8000., 8000.)]))
    lim = DS.Diagrama([(0., 4., 0., 0.), (4., L, 60., 200.)])
    kw = dict(apoios=aps, r_lim_pos=lim, r_lim_neg=lim)
    a = AP.viga_molas_apoios(*args, **kw)
    assert a['convergiu']
    monkeypatch.setattr(DS, 'ITER_MAX', 0)
    b = AP.viga_molas_apoios(*args, **kw)
    assert b['convergiu'] and np.allclose(a['y'], b['y'], atol=1e-7) and np.allclose(a['M'], b['M'], atol=1e-3)
    assert [x['R'] for x in a['apoios']] == pytest.approx([x['R'] for x in b['apoios']], abs=1e-3)


def test_caso_geo5a_fecha_com_o_padrao_e_em_equilibrio():
    from caso_geo5a_fase3 import cadeia
    from caso_geo5a_nbr import projeto
    c = cadeia(projeto())
    assert c['convergiu'], c['mensagem']
    for f in c['fases']:
        for ca in f['cadeias']:
            e = ca['elu']
            # tração no tirante puxa para o lado contido; por estaca
            T = sum(a['R'] for a in e['apoios'])
            assert e['reacao_solo'] + T == pytest.approx(e['carga_total'], abs=1e-3)
            assert min(a['R'] for a in e['apoios'] or [dict(R=0.)]) >= -1e-6


def test_estado_do_caminho_nao_vira_mecanismo():
    # caso achado na revisão: o conjunto ativo passa por solo no patamar e tirante frouxo. Há equilíbrio, conferido na soma de forças e de momentos sem o solver
    L = 6.72
    p = DS.Diagrama([(0., 4.62, 12.66, 12.66), (4.62, L, 0., 0.)])
    k = DS.Diagrama([(0., 4.62, 0., 0.), (4.62, L, 3939., 2951.)])
    lim = DS.Diagrama([(0., 4.62, 0., 0.), (4.62, L, 27.22, 45.39)])
    aps = [dict(z=1.72, rigidez=9515., pre_carga=1.9, tipo='tirante', y_inst=.0055), dict(z=4.54, rigidez=68541., pre_carga=47.7, tipo='tirante', y_inst=.0282)]
    r = AP.viga_molas_apoios(L, 2.35e6, p, k, apoios=aps, r_lim_pos=lim, r_lim_neg=lim)
    assert r['convergiu'] and not r['mecanismo'], r['mensagem']
    z, rs = np.array(r['z']), np.array(r['reacoes_solo'])
    fp = DS._nodal(DS._janela(p, 0., L), z)
    T = [(a['z_no'], a['R']) for a in r['apoios']]
    assert rs.sum() + sum(t for _, t in T) == pytest.approx(fp.sum(), abs=.05)
    assert (rs * z).sum() + sum(zi * t for zi, t in T) == pytest.approx((fp * z).sum(), abs=.05)
    assert all(t >= 0. for _, t in T)


def test_estaca_rigida_nao_para_no_arredondamento():
    # por metro, D 1,00: diagonal da ordem de 1e12. A soma de forças é possível e o deslocamento fica em 7 mm
    from caso_geo5a_fase3 import cadeia, porm, variante
    c = cadeia(variante(porm))
    assert c['convergiu'], c['mensagem']


def test_mensagem_de_falta_real_de_equilibrio_diz_o_que_fazer():
    from caso_geo5a_nbr import projeto
    from estructo.fundacoes.cortinas.motor import project as P
    from estructo.fundacoes.cortinas.motor.cortina import geometria as G
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as V
    pr = projeto()
    seg = pr['segments'][0]
    fases = P.fases_trecho(seg)
    # pé só 0,10 m abaixo do fundo da fase final: não há passivo que feche
    segs = [V.segmento_fase(seg, f, z_pe=14.37) for f in fases]
    c = AP.analise_etapas(segs, G.geometria_trecho(pr, 0)['s'], 14.37)
    assert not c['convergiu'] and c['mecanismo'] and 'fase "' in c['mensagem'] and 'aumente a ficha ou os tirantes' in c['mensagem']
