"""Lote de segurança dos tirantes: aviso da D-180 e mecanismo não acusado.

ORÁCULO do mecanismo, à mão: L 10, apoio rígido no topo, carga uniforme p = 20 de 0 a 10, fundo em z 8, patamar r ≤ 1 kN/m nos 2 m abaixo do fundo. Equilíbrio de momentos no apoio: 20·10·5 = 1000; o passivo, a z ≈ 9, dá 2·9 = 18: o patamar esgota em toda a ficha, e a parede não tem equilíbrio sem flexão. Sai como mecanismo.
"""
import pytest

from estructo.fundacoes.cortinas.motor import memoria as M
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama


def _d(a, b, v, L=10.):
    return Diagrama.de_pontos([(0., 0.), (a, 0.), (a + 1e-6, v), (L, v)]) if a > 0 else Diagrama.de_pontos([(0., v), (L, v)])


def _viga(rlim, EI=1e6, k=1e4):
    return AP.viga_molas_apoios(10., EI, Diagrama.de_pontos([(0., 20.), (10., 20.)]), _d(8., 10., k), apoios=[dict(z=0., rigidez=None, tipo='laje')], r_lim_pos=_d(8., 10., rlim), r_lim_neg=_d(8., 10., rlim))


def test_passivo_esgotado_e_mecanismo():
    r = _viga(1.)
    assert not r['convergiu'] and r['mecanismo'] and 'Não atende — mecanismo' in r['mensagem']


def test_passivo_esgotado_com_apoio_e_pouco_deslocamento_guarda_o_numero():
    # apoio rígido no topo e outro a z 7: a laje segura; o passivo esgota com δ pequeno, e a mobilização já reprova
    r = AP.viga_molas_apoios(10., 1e6, Diagrama.de_pontos([(0., 20.), (10., 20.)]), _d(8., 10., 1e4), apoios=[dict(z=0., rigidez=None, tipo='laje'), dict(z=7., rigidez=None, tipo='laje')], r_lim_pos=_d(8., 10., .001), r_lim_neg=_d(8., 10., .001))
    assert r['convergiu'] and not r['mecanismo']


def test_passivo_com_folga_nao_e_mecanismo():
    r = _viga(1e5)
    assert r['convergiu'] and not r['mecanismo']


def test_deslocamento_acima_de_l_25():
    # só uma parte plastifica, com a viga muito flexível: δ acima de L/25 = 0,4 m
    r = _viga(1e5, EI=1., k=1.)
    assert not r['convergiu'] and 'L/25' in r['mensagem']


def test_lineares_nao_acusam_patamar():
    r = AP.viga_molas_apoios(10., 1e6, Diagrama.de_pontos([(0., 20.), (10., 20.)]), _d(8., 10., 1e4), apoios=[dict(z=0., rigidez=None, tipo='laje')])
    assert r['convergiu']


def _proj(n=2):
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    s = p['segments'][0]
    S.trocar_tipologia(s, 'CORTINA', predimensionar_cortina=False)
    lin = dict(alpha=20., s_t=3., L_l=10.5, L_b=7.5, D_b=.15, q_s=200., A_s=804., E_s=205., f_yk=1050., P0=240., carater='permanente', fixacao='rosca')
    s['cortina'].update(H=8., tipo='JUSTAPOSTA', D=.6, s=.6, linhas_tirante=[dict(lin, z=2.5), dict(lin, z=5.5)][:n])
    s['soil'].update(q=20., c=10., phi=27., delta=13.5, layers=[])
    p['segments'] = [s]
    q = P.validate(p)
    q['segments'][0]['cortina']['fases'] = TI.gerar_fases(q['segments'][0])
    return P.validate(q)


def _sempre_ativo(p):
    p['segments'][0]['criteria']['cortina']['molas_contido'] = 'ativo'
    return P.validate(p)


def test_aviso_d180_com_duas_linhas_e_lado_contido_no_ativo():
    a = V.analisar_cortina(_sempre_ativo(_proj(2)), 0)
    assert V.AVISO_TIRANTES_SUPERIORES in a['geotecnia']['avisos']
    assert 'Força nos tirantes superiores' in str(M.memoria_trecho(_sempre_ativo(_proj(2)), 0))


def test_sem_aviso_com_molas_dos_dois_lados():
    assert V.AVISO_TIRANTES_SUPERIORES not in V.analisar_cortina(_proj(2), 0)['geotecnia']['avisos']


def test_sem_aviso_com_uma_linha():
    assert V.AVISO_TIRANTES_SUPERIORES not in V.analisar_cortina(_sempre_ativo(_proj(1)), 0)['geotecnia']['avisos']


# ----------------------------------------------------------------------------- molas dos dois lados (D-180)
# ORÁCULOS à mão, L 10, kc = ke = 1000 kN/m³, σ0 = 50 dos dois lados, k total 2000:
# 1. Só a protensão P0 = 100 em z 5, viga livre sobre base elástica (Hetényi, Beams on Elastic Foundation, carga central): λ = (k/4EI)^¼; y = −P·λ/(2·k)·(cosh λL + cos λL + 2)/(senh λL + sen λL); M = P/(4·λ)·(cosh λL − cos λL)/(senh λL + sen λL). No limite rígido, y = −P/(k·L) = −0,005 e M = P·L/8 = 125.
# 2. Água líquida p = 100, uniforme, y uniforme, qualquer EI: 100 + σc − σe = 0. Elástico daria y = 0,05 e σc = 0, abaixo do ativo 10; então σc = 10: 100 + 10 − (50 + 1000·y) = 0: y = 0,06; σe = 110.
# 3. Etapa seguinte sem a água, com a memória: σc = 10 − 1000·d, σe = 110 + 1000·d, com d = y − 0,06: iguais em d = −0,05: y = 0,01; σ = 60. A deformação plástica fica. Sem memória, y = 0.
EI_T = 1e7


def _lados(sca=0., scp=1e6, sep=1e6):
    c = lambda v: Diagrama.de_pontos([(0., v), (10., v)])
    return dict(sc0=c(50.), sca=c(sca), scp=c(scp), kc=c(1000.), se0=c(50.), sea=c(0.), sep=c(sep), ke=c(1000.), patamar=True)


def _p(v):
    return Diagrama.de_pontos([(0., v), (10., v)])


def _meio(r, chave='y'):
    z = r['z'] if chave != 'V' else r['z_V']
    return r[chave][min(range(len(z)), key=lambda i: abs(z[i] - 5.))]


def test_protensao_com_molas_dos_dois_lados_a_mao():
    zero = _p(0.)
    r = AP.viga_molas_apoios(10., EI_T, zero, zero, apoios=[dict(z=5., rigidez=1e4, pre_carga=100., tipo='tirante', travando=True)], lados=_lados(), n=400)
    assert r['convergiu']
    import math
    la = (2000. / (4. * EI_T)) ** .25
    x = la * 10.
    y = -100. * la / (2. * 2000.) * (math.cosh(x) + math.cos(x) + 2.) / (math.sinh(x) + math.sin(x))
    m = 100. / (4. * la) * (math.cosh(x) - math.cos(x)) / (math.sinh(x) + math.sin(x))
    assert _meio(r) == pytest.approx(y, rel=2e-3)
    assert abs(_meio(r, 'M')) == pytest.approx(m, rel=5e-3)
    assert y == pytest.approx(-.005, rel=.03) and m == pytest.approx(125., rel=.03)
    assert r['apoios'][0]['R'] == pytest.approx(100.)


@pytest.mark.parametrize('EI', [1e5, 1e4])
def test_hetenyi_com_lambda_l_maior(EI):
    # λL = 2,66 e 4,73 com EI 1e5 e 1e4: a viga deixa de ser rígida, e a fórmula passa a discriminar
    import math
    zero = _p(0.)
    r = AP.viga_molas_apoios(10., EI, zero, zero, apoios=[dict(z=5., rigidez=1e4, pre_carga=100., tipo='tirante', travando=True)], lados=_lados(), n=800)
    la = (2000. / (4. * EI)) ** .25
    x = la * 10.
    assert _meio(r) == pytest.approx(-100. * la / (2. * 2000.) * (math.cosh(x) + math.cos(x) + 2.) / (math.sinh(x) + math.sin(x)), rel=2e-3)
    assert abs(_meio(r, 'M')) == pytest.approx(100. / (4. * la) * (math.cosh(x) - math.cos(x)) / (math.sinh(x) + math.sin(x)), rel=5e-3)


def test_contido_limitado_ao_ativo_a_mao():
    r = AP.viga_molas_apoios(10., EI_T, _p(100.), _p(0.), lados=_lados(sca=10.))
    assert r['convergiu'] and _meio(r) == pytest.approx(.06, rel=1e-3)


def test_memoria_guarda_a_deformacao_plastica_a_mao():
    zero = _p(0.)
    ch = AP.viga_etapas(10., EI_T, [dict(p=_p(100.), k=zero, apoios=[], lados=_lados(sca=10.)), dict(p=zero, k=zero, apoios=[], lados=_lados(sca=10.))])
    assert ch['convergiu']
    assert _meio(ch['etapas'][0]) == pytest.approx(.06, rel=1e-3) and _meio(ch['etapas'][1]) == pytest.approx(.01, rel=1e-2)


def test_sem_plastificar_a_memoria_nao_muda_o_resultado():
    # linear: y = p·L/((kc + ke)·L) = 10/2000 = 0,005, com ou sem etapa anterior
    zero = _p(0.)
    ch = AP.viga_etapas(10., EI_T, [dict(p=_p(5.), k=zero, apoios=[], lados=_lados()), dict(p=_p(10.), k=zero, apoios=[], lados=_lados())])
    assert _meio(ch['etapas'][1]) == pytest.approx(.005, rel=1e-3)


def _proj_na(na=3., P0=150.):
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    s = p['segments'][0]
    S.trocar_tipologia(s, 'CORTINA', predimensionar_cortina=False)
    lin = dict(alpha=20., s_t=3., L_l=12., L_b=8., D_b=.15, q_s=200., A_s=804., E_s=205., f_yk=1050., P0=P0, carater='permanente', fixacao='rosca')
    s['cortina'].update(H=12., tipo='JUSTAPOSTA', D=.6, s=.65, linhas_tirante=[dict(lin, z=2.5), dict(lin, z=5.5), dict(lin, z=8.5)], na_contido=None if na is None else 12. - na)
    s['soil'].update(q=10., c=0., phi=30., delta=0., gamma=18., gamma_sat=20., layers=[])
    p['segments'] = [s]
    q = P.validate(p)
    q['segments'][0]['cortina']['fases'] = TI.gerar_fases(q['segments'][0])
    return P.validate(q)


@pytest.mark.parametrize('na', [None, 0., 3., 6.])
def test_com_na_a_cadeia_nova_fecha_e_nao_cai_no_modelo_antigo(na):
    # caso da revisão: com NA, a iteração sem amortecimento caía em ciclo e o programa usava o modelo antigo em silêncio
    a = V.analisar_cortina(_proj_na(na), 0)
    assert a['resumo']['quadro_fases']['etapas'] is True, a['resumo']['quadro_fases'].get('motivo_etapas')
    assert any('pelas molas dos dois lados a partir do repouso' in h for h in a['geotecnia']['hipoteses'] + a['estrutura']['hipoteses'])
    assert V.AVISO_TIRANTES_SUPERIORES not in a['geotecnia']['avisos']


def test_equilibrio_da_cadeia_com_na():
    # ΣR dos tirantes + reação do solo = carga: fecha no resíduo da busca linear
    import numpy as np
    from estructo.fundacoes.cortinas.motor.cortina import largura as LG
    g = _proj_na(3.)['segments'][0]
    fs = P.fases_trecho(g)
    z = 22.
    segs = [V.segmento_fase(g, f, z_pe=z) for f in fs]
    cad = AP.analise_etapas(segs, .65, z)
    assert cad['convergiu'] and cad['dois_lados']
    r = cad['fases'][-1]['cadeias'][0]['elu']
    assert r['iteracoes'] < 400 and sum(a['R'] for a in r['apoios']) == pytest.approx(r['carga_total'] - r['reacao_solo'], rel=1e-3)


def test_padrao_e_o_modelo_novo_e_o_antigo_fica_como_opcao():
    # D-180, decisão do engenheiro em 2026-11-02: sem a envoltória. A mobilização segue em estado-limite, com o lado contido no ativo
    g = _proj_na(3.)['segments'][0]
    fs = P.fases_trecho(g)
    z = 22.
    segs = [V.segmento_fase(g, f, z_pe=z) for f in fs]
    pad = AP.analise_etapas(segs, .65, z)
    novo = AP.analise_etapas(segs, .65, z, dois_lados=True)
    velho = AP.analise_etapas(segs, .65, z, dois_lados=False)
    assert pad['dois_lados'] and not velho['dois_lados']
    difere = False
    for fa, fn, fv in zip(pad['fases'], novo['fases'], velho['fases']):
        a, n, v = (x['cadeias'][0]['elu'] for x in (fa, fn, fv))
        assert a['Mk'] == n['Mk'] and a['Vk'] == n['Vk'] and a['y'] == n['y']
        assert [x['R'] for x in a['apoios']] == [x['R'] for x in n['apoios']]
        assert a['mob_pos'] == pytest.approx(v['mob_pos'])
        difere = difere or abs(a['Mk'] - v['Mk']) > 1e-3
    assert difere


def test_modelo_antigo_em_criterios_tem_aviso():
    a = V.analisar_cortina(_sempre_ativo(_proj_na(3.)), 0)
    assert V.AVISO_TIRANTES_SUPERIORES in a['geotecnia']['avisos']


def test_mecanismo_chega_ao_projeto_sem_numero():
    import test_cortina_motor_caso_etapas as CE
    g = CE._m7('ESPACADA', 1., 2., 2.)
    g['cortina']['fases'] = [dict(nome=f'{k + 1}', final=k == len(CE.ETA7) - 1, cota_escavacao=h, criterio_coesao='integral', apoios=[dict(tipo='tirante', linha=j) for j in ln]) for k, (h, ln, _) in enumerate(CE.ETA7)]
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=30., y=0.)], closed=False)
    p['segments'] = [g]
    q = P.validate(p)
    q['segments'][0]['cortina'].update(ficha_modo='imposta', ficha=6.)
    a = V.analisar_cortina(P.validate(q), 0)
    cks = [c for c in a['geotecnia']['checks'] if 'mecanismo' in (c.get('detalhe') or '')]
    assert cks and all(c['estado'] == 'Não atende' for c in cks) and all(c['valor'] is None for c in cks)
    assert all(e.get('Md') is None for e in a['resumo']['fases'] if e.get('n_apoios'))


def test_geo5a_com_molas_dos_dois_lados():
    # GEO5-A, etapa 7: 260,01 / 457,68 / 451,17 kN (`docs/validacao-geo5/Caso-etapas.md`)
    import math
    import test_cortina_motor_caso_etapas as CE
    g = CE.C.base(14.27, 'JUSTAPOSTA', 1., 1., 13.5, 20., [dict(k) for k in CE.CAM], 27., 10., 16., [dict(l) for l in CE.LIN])
    r = CE.C.correr(g, CE.ETA, 18.3, 62750., 1., True, dois=True)[0]
    f = [3. / math.cos(math.radians(20.)), 2. / math.cos(math.radians(20.)), 2. / math.cos(math.radians(20.))]
    T7 = [t * x for t, x in zip(r[6][0]['T'], f)]
    assert T7[0] == pytest.approx(260.01, rel=.03) and T7[1] == pytest.approx(457.68, rel=.03) and T7[2] == pytest.approx(451.17, rel=.05)
    assert r[6][0]['M'] == pytest.approx(126.28, rel=.08) and r[6][0]['V'] == pytest.approx(135.53, rel=.05) and r[6][0]['d'] == pytest.approx(11., rel=.05)
