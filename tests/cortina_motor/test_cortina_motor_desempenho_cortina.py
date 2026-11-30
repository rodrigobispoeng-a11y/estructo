"""Tempo de edição da cortina (pedido de 02/11/2026): o cache e a partida do conjunto ativo não mudam o resultado.

Oráculo: o próprio cálculo sem cache, e, para a partida, o caminho antigo do conjunto ativo (regra do menor índice), que continua no código."""
import copy
import sys
from pathlib import Path

import numpy as np
import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import armadura_auto as AA
from estructo.fundacoes.cortinas.motor.cortina import memo as MM
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V

sys.path.insert(0, str(Path(__file__).resolve().parent / 'geo5'))


def _proj(fazer=None):
    from caso_geo5a_nbr import projeto
    p = projeto()
    if fazer:
        fazer(p['segments'][0])
    return P.validate(p)


def _numeros(r):
    return dict(checks=[(k['verificacao'], k['estado'], k.get('valor'), k.get('limite')) for k in r['geotecnia']['checks'] + r['estrutura']['checks']],
                externas=[(k['verificacao'], k['estado'], k.get('valor')) for k in r['geotecnia']['externas']],
                avisos=r['geotecnia']['avisos'] + r['estrutura']['avisos'],
                resumo={k: v for k, v in r['resumo'].items() if isinstance(v, (int, float, str, type(None)))},
                fases=[(f['estado'], f.get('Md')) for f in r['resumo'].get('fases') or []])


def _com_armadura(q, n, phi):
    q = copy.deepcopy(q)
    q['segments'][0]['cortina']['armadura'].update(n=n, diameter=phi, automatica=False)
    return P.validate(q)


@pytest.fixture(autouse=True)
def _cache_vazio():
    MM.limpar()
    yield
    MM.limpar()


def test_cache_igual_ao_calculo_sem_cache_trocando_a_armadura():
    # a cadeia por etapas e a ficha vêm do cache, sem a armadura na chave: tudo o que depende dela tem de sair igual ao cálculo completo
    q = _proj()
    with MM.ativo():
        V.analisar_cortina(q, 0)
    for n, phi in ((10, 16.), (14, 20.), (6, 25.)):
        a = _com_armadura(q, n, phi)
        sem = _numeros(V.analisar_cortina(a, 0))
        with MM.ativo():
            com = _numeros(V.analisar_cortina(a, 0))
            com2 = _numeros(V.analisar_cortina(a, 0))
        assert com == sem and com2 == sem


@pytest.mark.parametrize('fazer', [lambda s: s['soil'].update(q=60.), lambda s: s['cortina'].update(na_contido=4., na_escavado=3.),
                                   lambda s: s['cortina']['fases'][2].update(q=40.), lambda s: s['cortina'].update(ficha=4.)],
                         ids=['q', 'NA', 'q na etapa 3', 'ficha'])
def test_a_edicao_nao_reaproveita_o_resultado_antigo(fazer):
    q, e = _proj(), _proj(fazer)
    with MM.ativo():
        V.analisar_cortina(q, 0)
        com = _numeros(V.analisar_cortina(e, 0))
    assert com == _numeros(V.analisar_cortina(e, 0))
    assert com['checks'] != _numeros(V.analisar_cortina(q, 0))['checks']


def test_alterar_o_resultado_nao_contamina_o_cache():
    q = _proj()
    with MM.ativo():
        r = V.analisar_cortina(q, 0)
        r['resumo']['Md'] = -1.
        r['geotecnia']['checks'].clear()
        r2 = V.analisar_cortina(q, 0)
    assert r2['resumo']['Md'] > 0 and r2['geotecnia']['checks']


def test_fora_do_contexto_nada_fica_guardado():
    n = []
    assert MM.calcular('x', [1], lambda: n.append(1) or 1) == 1
    assert MM.calcular('x', [1], lambda: n.append(1) or 1) == 1
    assert len(n) == 2
    with MM.ativo():
        MM.calcular('x', [1], lambda: n.append(1) or 1)
        MM.calcular('x', [1], lambda: n.append(1) or 1)
        MM.calcular('x', [2], lambda: n.append(1) or 1)
    assert len(n) == 4


def test_edicao_com_armadura_automatica_roda_a_cadeia_uma_vez(monkeypatch):
    # guarda de desempenho determinística: a busca e a página não refazem a viga. Tempo medido no PROGRESSO
    q = copy.deepcopy(_proj())
    q['segments'][0]['cortina']['armadura']['automatica'] = True
    q['segments'][0]['soil']['q'] = 25.
    conta = []
    ve = AP._analise_etapas
    monkeypatch.setattr(AP, '_analise_etapas', lambda *a, **k: conta.append(1) or ve(*a, **k))
    with MM.ativo():
        f = AA.aplicar_automatica(P.validate(q), None)
        V.analisar_cortina(f, 0)
    assert len(conta) == 1
    # e o projeto que sai é o mesmo do cálculo sem cache
    MM.limpar()
    assert AA.aplicar_automatica(P.validate(q), None)['segments'][0]['cortina']['armadura'] == f['segments'][0]['cortina']['armadura']


@pytest.mark.parametrize('fazer', [None, lambda s: s['soil'].update(q=100.), lambda s: s['cortina'].update(na_contido=2., na_escavado=2.),
                                   lambda s: s['cortina'].update(ficha=4.)], ids=['base', 'q100', 'NA', 'ficha'])
def test_partida_do_newton_da_a_mesma_solucao_do_caminho_antigo(fazer, monkeypatch):
    # o conjunto ativo termina no mesmo estado; nós exatamente no limite ficam na folga de 1e-6 kN do próprio critério
    q = _proj(fazer)
    cap = []
    ve = AP.viga_etapas
    monkeypatch.setattr(AP, 'viga_etapas', lambda *a, **k: cap.append(ve(*a, **k)) or cap[-1])
    novo = V.analisar_cortina(q, 0)
    cad_novo, cap[:] = list(cap), []
    monkeypatch.setattr(AP, 'PARTIDA_NEWTON', False)
    antigo = V.analisar_cortina(q, 0)
    assert len(cad_novo) == len(cap) and cad_novo
    for a, b in zip(cap, cad_novo):
        assert a['convergiu'] == b['convergiu']
        for ea, eb in zip(a['etapas'], b['etapas']):
            for c in ('y', 'M', 'V'):
                assert np.abs(np.array(ea[c]) - np.array(eb[c])).max() <= 2e-6 * max(np.abs(ea[c]).max(), 1e-9)
    na, nn = _numeros(antigo), _numeros(novo)
    assert [c[:2] for c in na['checks']] == [c[:2] for c in nn['checks']]
    for ca, cn in zip(na['checks'], nn['checks']):
        if isinstance(ca[2], float):
            assert cn[2] == pytest.approx(ca[2], rel=1e-6, abs=1e-6), ca[0]
