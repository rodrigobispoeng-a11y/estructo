"""Tensão admissível pela sondagem (σadm = qult/3 com Df, B e L da sapata) e dimensão mínima
iterativa pelo limite do solo."""
import copy

import pytest

from estructo.fundacoes.sapatas.sapatacalc import admissivel as adm
from estructo.fundacoes.sapatas.sapatacalc import bearing as bc
from estructo.fundacoes.sapatas.sapatacalc import correlacoes as co
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.project import example, validate
from test_correlacoes import furo


def projeto_auto():
    p = example()
    p['boring'] = furo()
    p['soil']['auto'] = True
    return adm.atualizar(p)


def test_sigma_e_qult_da_equacao_geral_sobre_tres():
    res, _ = adm.tensao_admissivel(furo(), 1.5, 2., 3.)
    apoio, _ = co.parametros_apoio(furo(), 1.5, 2., 3.)
    solo = bc.Solo(apoio['c'], apoio['phi'], apoio['gamma'], apoio['gamma_sat'], apoio['water_depth'], False, '')
    cap = bc.capacidade(2., 3., 1.5, solo, 1., 0., 0., 0., 0., 10.)
    assert res['sigma'] == pytest.approx(cap.qult/3)
    assert 'qult/FSg' in res['texto'] and 'Tabela 1' in res['texto']


def test_atualizar_recalcula_com_df_e_dimensoes():
    p = projeto_auto()
    s0 = p['soil']['limit']
    assert s0 > 0 and p['soil']['mode'] == 'Admissível' and p['soil']['source'].startswith('σadm')
    validate(p)
    q = copy.deepcopy(p); q['footing']['depth'] = 2.5
    assert adm.atualizar(q)['soil']['limit'] != s0
    q = copy.deepcopy(p); q['footing'].update(B=3., L=3.)
    assert adm.atualizar(q)['soil']['limit'] != s0


def test_atualizar_sem_sondagem_ou_df_deixa_nao_informado():
    p = projeto_auto(); p['boring'] = None
    assert adm.atualizar(p)['soil']['limit'] == 0 and 'sondagem' in p['soil']['source']
    p = projeto_auto(); p['footing']['depth'] = None
    assert adm.atualizar(p)['soil']['limit'] == 0 and 'Df' in p['soil']['source']
    p = example()                                   # sem auto: nada muda
    assert adm.atualizar(copy.deepcopy(p))['soil'] == p['soil']


def test_auto_invalido_e_rejeitado():
    p = example(); p['soil']['auto'] = 'sim'
    with pytest.raises(ValueError, match='soil.auto'):
        validate(p)


def test_analise_usa_o_sigma_da_geometria_atual():
    p = projeto_auto()
    p['soil']['limit'] = 1.                         # valor velho: a análise recalcula
    r = next(r for r in analyze(p)['results'] if r['case'] == 'C1')
    c = next(c for c in r['checks'] if c['verificacao'] == 'Pressão de borda × limite informado')
    # 0.7.19 (GEO-03): com a ruptura local em areia pouco compacta a σadm cai (81 kPa) e a pressão
    # pode não atender; o que se testa aqui é que o limite foi recalculado pela geometria atual
    assert 'qult/FSg' in c['fonte'] and c['estado'] in ('Atende', 'Não atende') and '= 1 kPa' not in c['fonte']


def test_dimensao_minima_menor_que_atende_e_anterior_nao():
    p = projeto_auto()
    prop, tent, motivo = adm.dimensao_minima(p)
    assert prop and not motivo and tent[-1]['ok'] and not any(t['ok'] for t in tent[:-1])
    assert prop['q_max'] <= prop['limite'] and abs(prop['B'] - prop['L']) < 1e-9   # pilar quadrado centrado
    assert round(prop['B']/.05, 6) == round(prop['B']/.05)
    anterior = tent[-2]
    assert anterior['q_max'] > anterior['limite']
    q = copy.deepcopy(p); q['footing'].update(B=prop['B'], L=prop['L'])
    adm.atualizar(q)
    r = next(r for r in analyze(q)['results'] if r['case'] == 'C1')
    assert next(c for c in r['checks'] if c['verificacao'] == 'Pressão de borda × limite informado')['estado'] == 'Atende'


def test_dimensao_minima_com_limite_fixo_e_sem_limite():
    p = example()                                   # σadm = 200 kPa informada
    prop, _, _ = adm.dimensao_minima(p)
    assert prop['limite'] == 200 and prop['q_max'] <= 200
    p['soil'].update(limit=0.)
    prop, tent, motivo = adm.dimensao_minima(p)
    assert prop is None and not tent and 'tensão admissível' in motivo


# ---------------------------------------------------------------- parâmetros do solo pela sondagem


def projeto_parametros():
    p = example()
    p['boring'] = furo()
    p['soil'].update(bearing_auto=True, settlement_auto=True)
    return adm.atualizar(p)


def test_bearing_pela_sondagem_igual_a_parametros_apoio_e_recalculado():
    p = projeto_parametros()
    apoio, _ = co.parametros_apoio(furo(), 1.5, 2., 3.)
    for k in ('c', 'phi', 'gamma', 'gamma_sat', 'water_depth'):
        assert p['bearing'][k] == apoio[k], k
    validate(p)
    # Df e B mudam a zona de apoio: o bloco é refeito
    q = copy.deepcopy(p); q['footing'].update(depth=4.)
    assert adm.atualizar(q)['bearing'] == dict(co.parametros_apoio(furo(), 4., 2., 3.)[0], depth_factors=False)
    # os fatores de profundidade (página Critérios) são mantidos
    q = copy.deepcopy(p); q['bearing']['depth_factors'] = True
    assert adm.atualizar(q)['bearing']['depth_factors'] is True


def test_perfil_pela_sondagem_a_partir_de_df_com_gama_escavado():
    p = projeto_parametros()
    s = p['settlement']
    camadas, _ = co.camadas_recalque(furo(), 1.5)
    abaixo = [c for c in camadas if c['bottom'] > 1.5]
    assert s['layers'][0]['top'] == 1.5 and len(s['layers']) == len(abaixo)
    assert [c['E'] for c in s['layers']] == [c['E'] for c in abaixo]
    lista, _ = co.trechos(furo(), 1.5)
    g = sum((min(t.base, 1.5) - t.topo)*t.props.gamma for t in lista if t.topo < 1.5)/1.5
    assert s['relief_unit_weight'] == pytest.approx(g, abs=.01)
    assert s['limit'] == 25. and 'Sondagem' in s['source']
    validate(p)
    # o recalque admissível editado (Critérios) é mantido ao refazer o perfil
    q = copy.deepcopy(p); q['settlement']['limit'] = 40.; q['footing']['depth'] = 2.
    assert adm.atualizar(q)['settlement']['limit'] == 40. and q['settlement']['layers'][0]['top'] == 2.


def test_sem_sondagem_ou_df_os_blocos_ficam_vazios_nao_verificado():
    p = projeto_parametros(); p['boring'] = None
    adm.atualizar(p)
    assert p['bearing'] is None and p['settlement'] is None
    validate(p)
    estados = {c['verificacao']: c['estado'] for c in analyze(p)['results'][0]['checks']}
    assert estados['Recalques (ELS)'] == 'Não verificado'
    assert adm.parametros_sondagem(p)[1].startswith('Importe')
    p = projeto_parametros(); p['footing']['depth'] = None
    assert adm.perfil_sondagem(p)[0] is None and 'Df' in adm.perfil_sondagem(p)[1]


def test_manual_nao_muda_e_flag_invalida_rejeitada():
    p = example(); p['boring'] = furo()
    assert adm.atualizar(copy.deepcopy(p))['bearing'] == p['bearing']
    p['soil']['bearing_auto'] = 'sim'
    with pytest.raises(ValueError, match='bearing_auto'):
        validate(p)


def test_analise_usa_os_parametros_da_geometria_atual():
    p = projeto_parametros()
    p['bearing']['c'] = 999.                        # valor velho: a análise recalcula
    r = analyze(p)['results'][0]
    assert r['bearing'] is not None
    assert '999' not in str(r['bearing'])
