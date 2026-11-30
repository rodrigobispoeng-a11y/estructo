"""Item 8.76 (D-208, decisão do engenheiro de 2026-11-04): nas fases da cortina, c' inteiro no ativo na construção e o
`coesao_ativo` dos Critérios na final (ligado por padrão, D-163); a fração 0,5 e o zero ficam como opções.

Oráculo: o caso 8 da validação com o GEO5 (docs/validacao-geo5/caso8-comparacao.md), cadeia por etapas com o EI do GEO5
(C20, Ecm 25 000 → 265 000 kN·m²/m) e o K0 do 8.75. Valores do GEO5 2026 (relatório): etapa 1 M 5,71; etapa 2 M 28,81;
etapa 5 M 171,15, tirantes 175,91 e 234,37 kN. O MuroCalc fica a ≤ 3 % (a diferença restante é do modelo de mola e da
memória plástica, registrada) — tolerância de 3 % sobre o GEO5, sem ajuste.
"""
import numpy as np
import pytest

from estructo.fundacoes.cortinas.motor import exemplos as EX
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC


def _caso8():
    p = EX.projeto_exemplo('cortina')
    s = p['segments'][0]
    s['criteria']['cortina'].update(seguranca='Fp', Fp=1., mefp=False, coesao_ativo=True)
    s['criteria']['psi1'] = 1.
    s['soil'].update(q=10., layers=[dict(thickness=1.5, gamma=18., phi=26., c=8., E=20.),
                                    dict(thickness=14.5, gamma=19., phi=22., c=15., E=20.)])
    L = dict(z=2., alpha=15., s_t=2.4, L_l=6., L_b=6., A_s=804., E_s=205., f_yk=835., P0=150., carater='provisoria',
             fixacao='rosca')
    s['cortina'].update(H=9.0, ficha_modo='imposta', ficha=7.0, linhas_tirante=[L, dict(L, z=5.)], fases=[
        dict(nome='1', final=False, cota_escavacao=2.5),
        dict(nome='2', final=False, cota_escavacao=2.5, apoios=[dict(tipo='tirante', linha=1)]),
        dict(nome='3', final=False, cota_escavacao=5.5, apoios=[dict(tipo='tirante', linha=1)]),
        dict(nome='4', final=False, cota_escavacao=5.5, apoios=[dict(tipo='tirante', linha=1), dict(tipo='tirante', linha=2)]),
        dict(nome='5', final=True, apoios=[dict(tipo='tirante', linha=1), dict(tipo='tirante', linha=2)])])
    return P.validate(p)


def test_padroes_das_fases():
    p = _caso8()
    fs = p['segments'][0]['cortina']['fases']
    # item 8.76b: a construção sem escolha fica None e segue o padrão global dos Critérios ('integral')
    assert [f['criterio_coesao'] for f in fs] == [None] * 5
    assert p['segments'][0]['criteria']['cortina']['coesao_fases_construcao'] == 'integral'


def test_padrao_global_fracao_e_escolha_da_fase():
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC2
    p = _caso8()
    seg = p['segments'][0]
    seg['criteria']['cortina']['coesao_fases_construcao'] = 'fracao'
    s1 = VC2.segmento_fase(seg, seg['cortina']['fases'][0])
    assert s1['criteria']['cortina']['coesao_ativo'] is True and s1['_fase']['fracao_ativo'] == pytest.approx(.5)
    seg['criteria']['cortina']['coesao_fases_construcao'] = 'zero'
    assert VC2.segmento_fase(seg, seg['cortina']['fases'][0])['criteria']['cortina']['coesao_ativo'] is False
    # a escolha da fase sobrescreve o padrão global
    f = dict(seg['cortina']['fases'][0], criterio_coesao='integral')
    s3 = VC2.segmento_fase(seg, f)
    assert s3['criteria']['cortina']['coesao_ativo'] is True and s3['_fase']['fracao_ativo'] == 1.
    # a final segue a chave de c' dos Critérios
    sf = VC2.segmento_fase(seg, seg['cortina']['fases'][-1])
    assert sf['criteria']['cortina']['coesao_ativo'] is True


def test_padroes_antes(fases_coesao_antes_876):
    fs = _caso8()['segments'][0]['cortina']['fases']
    assert [f['criterio_coesao'] for f in fs] == ['fracao'] * 4 + ['zero']


def test_caso8_cadeia_proxima_do_geo5(monkeypatch):
    orig = DS.rigidez_estaca

    def rig(D, fck, EI_fator=.4, *a, **k):
        r = orig(D, fck, EI_fator, *a, **k)
        r['EI'] = 25000e3 * 1.06e-2 * .6          # C20 do GEO5, por estaca (0,60 m)
        return r
    monkeypatch.setattr(DS, 'rigidez_estaca', rig)
    p = _caso8()
    seg = p['segments'][0]
    segs = [VC.segmento_fase(seg, f, z_pe=16.) for f in seg['cortina']['fases']]
    cad = AP.analise_etapas(segs, G.geometria_trecho(p, 0)['s'], 16.)
    assert cad['convergiu']
    res = []
    for f in cad['fases']:
        a = max(f['cadeias'], key=lambda x: x['elu']['Mk'])['sv']
        M = float(np.max(np.abs(a['M']))) / .6
        T = [ap['R'] / .6 * 2.4 / np.cos(np.radians(15.)) for ap in a['apoios']]
        res.append((M, T))
    assert res[0][0] == pytest.approx(5.71, rel=.03)
    assert res[1][0] == pytest.approx(28.81, rel=.03)
    assert res[4][0] == pytest.approx(171.15, rel=.03)
    assert res[4][1][0] == pytest.approx(175.91, rel=.03)
    assert res[4][1][1] == pytest.approx(234.37, rel=.03)
