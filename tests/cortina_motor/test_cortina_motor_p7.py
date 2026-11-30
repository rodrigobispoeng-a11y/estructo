"""Item 8.38 (MELHORIAS_CORTINAS P7; D-154): avisos e memória da cortina.

P7.1 aviso de sobrecarga q < 20 kPa, NBR 11682:2009, 7.3.3, D-169 (não reprova); P7.2 aviso de coesão no ativo da fase final;
P7.3 SUBSTITUÍDO pela decisão do engenheiro (D-139, D-143 q.1): x/d só informativo, com a frase da
memória citando a NBR 6118:2026, 14.6.4.3 por analogia e o γc da Tab. 4 da NBR 6122:2022; P7.4 z0 =
ponto de cortante máximo (D-143 q.8), numa frase única; P7.5 viga de coroamento com a reação do apoio
no topo, à flexão horizontal entre estacas; P7.6 status separado (Geotecnia, ELU, ELS, Deslocamento).

Oráculos independentes (à mão, escritos antes de rodar o código):

(1) Viga contínua de vãos iguais com carga uniforme q — equação dos três momentos (Clapeyron;
    Süssekind, Curso de Análise Estrutural, v. 2): M_{i−1} + 4·M_i + M_{i+1} = −q·L²/2, M_0 = M_n = 0.
    - 1 vão: M = q·L²/8 (vão), V = q·L/2.
    - 2 vãos: M_1 = −q·L²/8 (4·M_1 = −q·L²/2); V no apoio central = q·L/2 + q·L/8 = 5·q·L/8.
    - 3 vãos: por simetria M_1 = M_2 = m: 5m = −q·L²/2 → m = −q·L²/10; V = q·L/2 + q·L/10 = 0,6·q·L;
      M no vão de extremidade = V(0)²/(2q) com V(0) = 0,4·q·L → 0,08·q·L².
    - 5 vãos: M_1 = M_4 = a, M_2 = M_3 = b: 4a + b = −k e a + 5b = −k (k = q·L²/2) → a = −4k/19 =
      −2·q·L²/19 = −0,105 26·q·L², b = −3k/19; V máx (1º apoio interno, lado do vão 1) =
      q·L/2 + 2·q·L/19 = 0,605 26·q·L.

(2) Viga carregada (b = 0,70, h = 0,60, c = 0,05, estribo Ø8 c/10, longitudinais Ø16 em cima e em
    baixo, sem pele; C30, CA-50, γc 1,4, γs 1,15); q_d = 300 kN/m, L = 2,0 m, 5 vãos:
    Md = 2·300·2²/19 = 2 400/19 = 126,316 kN·m; Vd = 0,605 26·300·2 = 363,158 kN.
    Seção girada: bw = h = 0,60 m; d_h = 0,70 − 0,05 − 0,008 − 0,016/2 = 0,634 m.
    σcd = 0,85·30/1,4 = 18 214,29 kPa; 2·Md/(σcd·bw) = 252,632/10 928,57 = 0,023 117;
    y = 0,634 − √(0,401 956 − 0,023 117) = 0,634 − 0,615 499 = 0,018 501 m; z = 0,634 − 0,009 250 =
    0,624 750 m; fyd = 434 782,6 kPa; As,nec = 126,316/(434 782,6·0,624 750) = 4,650 cm².
    As da face = 1 Ø16 (canto de cima) + 1 Ø16 (canto de baixo) = 4,021 cm² < 4,650 → Não atende.
    Com Ø20: d_h = 0,632; y = 0,632 − √(0,399 424 − 0,023 117) = 0,018 561; z = 0,622 720;
    As,nec = 126,316/(434 782,6·0,622 720) = 4,665 cm² ≤ 2·3,1416 = 6,283 cm² → Atende.
    Cortante (Ø16): VRd2 = 0,27·(1 − 30/250)·21 428,57·0,60·0,634 = 1 936,78 kN;
    fctd = 0,7·0,3·30^(2/3)/1,4 = 1,448 24 MPa; Vc0 = 0,6·1 448,24·0,60·0,634 = 330,55 kN;
    Asw/s = 2 ramos horizontais Ø8/0,10 = 10,053 cm²/m; Vsw = 1,0053e-3·0,9·0,634·434 782,6 = 249,40 kN;
    VRd3 = 579,95 kN ≥ 363,16 → Atende; VSd/VRd2 = 0,19 ≤ 0,67 → s,máx = mín(0,6·0,634; 0,30) = 0,30 m.
    Armadura mínima da face lateral tracionada (NBR 6118:2026, 17.3.5.2.1, revisão do 8.38): C30,
    CA-50, γc 1,4, γs 1,15 → Tab. 17.3 ρmín = 0,150 %; Ac da seção girada = b·h = 0,70·0,60 = 0,42 m² →
    As,mín = 0,0015·0,42 = 6,300 cm². Ø16: 4,021 < 6,300 → Não atende; Ø20: 2·3,1416 = 6,283 < 6,300 →
    Não atende (a resistência atende, o mínimo não); Ø20 + pele 1 Ø10 por face: 6,283 + 0,785 = 7,069
    ≥ 6,300 → Atende.

(3) z0: dV/dz = p (V = ∫p dz); a pressão líquida passa de negativa a positiva em z0 → V tem ali o seu
    extremo — no T1 (arquivo do engenheiro) o |V| máximo da pressão líquida do equilíbrio de projeto
    fica em z0 (a menos da malha de 4 000 pontos) e vale R (força abaixo de z0).

(4) Status (P7.6) pela regra: Não atende > Não verificado > Aviso (check com aviso ou aviso do grupo; antes, do P7.1/
    P7.2 na geotecnia) > Atende; grupo só com "Não aplicável" → Não aplicável.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pytest

from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG
from test_cortina_motor_etapas import _seg_moov_sequencia, _unico

ARQ_T1 = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'
TEXTO_P71 = 'abaixo da sobrecarga acidental mínima da NBR 11682:2009 (7.3.3)'
TEXTO_P72 = ('coesão de longo prazo depende de ensaio inundado; verificar perda por sucção e '
             'desestruturação')


def _cortina(**kw):
    """ESPACADA padrão do `example()` em CORTINA (q = 10, c' = 0, Rankine) com alterações."""
    seg = copy.deepcopy(P.example()['segments'][0])
    seg['typology'] = 'CORTINA'
    seg['soil'].update(kw.pop('soil', {}))
    seg['criteria']['cortina'].update(kw.pop('crit', {}))
    if 'method' in kw:
        seg['criteria']['method'] = kw.pop('method')
    seg['cortina'].update(kw)
    p = dict(schema_version=P.SCHEMA_VERSION, format=P.FORMAT, name='P7', author='',
             alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
             segments=[seg])
    return P.validate(p)


def _moov(apoios_final=None):
    seg = _seg_moov_sequencia()
    if apoios_final is not None:
        seg['cortina']['fases'][1]['apoios'] = apoios_final
    return P.validate(_unico(seg))


def _textos(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _textos(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _textos(v)


def _secao(mem, titulo):
    return next(s for s in mem['secoes'] if s['titulo'] == titulo)


# ============================================================================= P7.1
@pytest.mark.parametrize('q, aviso', [(5., True), (0., True), (15., True), (19.99, True), (20., False), (30., False)])
def test_aviso_sobrecarga_puro(q, aviso):
    seg = _cortina(soil=dict(q=q))['segments'][0]
    a = VC.aviso_sobrecarga(seg)
    assert (a is not None) == aviso
    if aviso:
        assert TEXTO_P71 in a


def test_aviso_sobrecarga_na_analise_nao_reprova(monkeypatch):
    p5, p20 = _cortina(soil=dict(q=5.)), _cortina(soil=dict(q=20.))
    r5, r20 = VC.analisar_cortina(p5, 0), VC.analisar_cortina(p20, 0)
    assert any(TEXTO_P71 in a for a in r5['geotecnia']['avisos'])
    assert not any(TEXTO_P71 in a for a in r20['geotecnia']['avisos'])
    # memória: no quadro de status e nas pendências
    mem = MC.memoria_trecho_cortina(p5, 0)
    assert any(TEXTO_P71 in x for x in mem['pendencias'])
    assert any(TEXTO_P71 in t for t in _textos(mem['secoes'][0]))
    # não reprova: sem o aviso os checks são os mesmos
    monkeypatch.setattr(VC, 'aviso_sobrecarga', lambda seg: None)
    r5b = VC.analisar_cortina(p5, 0)
    assert r5b['geotecnia']['checks'] == r5['geotecnia']['checks']
    assert r5b['estrutura']['checks'] == r5['estrutura']['checks']


# ============================================================================= P7.2
def test_aviso_coesao_sem_fases():
    com = _cortina(soil=dict(c=20.), crit=dict(coesao_ativo=True))['segments'][0]
    a = VC.aviso_coesao_final(com)
    assert a is not None and TEXTO_P72 in a and "c' até 20,00 kPa" in a
    # coesão desligada no ativo ou c' = 0: não há c' no ativo; com Coulomb há (item 8.46d)
    assert VC.aviso_coesao_final(_cortina(soil=dict(c=20.), crit=dict(coesao_ativo=False))['segments'][0]) is None
    assert VC.aviso_coesao_final(_cortina(crit=dict(coesao_ativo=True))['segments'][0]) is None
    assert VC.aviso_coesao_final(_cortina(soil=dict(c=20.), crit=dict(coesao_ativo=True),
                                          method='Coulomb')['segments'][0]) is not None


def test_aviso_coesao_com_fases():
    seg = _cortina(soil=dict(c=20.), crit=dict(coesao_ativo=True))['segments'][0]
    base = dict(cota_escavacao=None, apoios=[], tipo_empuxo='ativo', gamma_f=None, verificar_ELS=True)
    final_int = dict(base, nome='final', final=True, criterio_coesao='integral', fracao_coesao=None)
    final_zero = dict(base, nome='final', final=True, criterio_coesao='zero', fracao_coesao=None)
    final_fr = dict(base, nome='final', final=True, criterio_coesao='fracao', fracao_coesao=.5)
    constr = dict(base, nome='obra', final=False, criterio_coesao='integral', fracao_coesao=None)
    final_rep = dict(final_int, tipo_empuxo='repouso')
    a = VC.aviso_coesao_final(VC.segmento_fase(seg, final_int))
    assert a is not None and TEXTO_P72 in a and 'fase final "final"' in a
    a = VC.aviso_coesao_final(VC.segmento_fase(seg, final_fr))
    assert a is not None and "c' até 10,00 kPa" in a                   # 0,5·20 usado no ativo
    for f in (final_zero, constr, final_rep):
        assert VC.aviso_coesao_final(VC.segmento_fase(seg, f)) is None


def test_aviso_coesao_t1_e_moov():
    p = P.validate(json.loads(ARQ_T1.read_text(encoding='utf-8')))
    r = VC.analisar_cortina(p, 0)
    assert any(TEXTO_P72 in a for a in r['geotecnia']['avisos'])      # coesao_ativo, c' 50, Rankine
    rm = VC.analisar_cortina(_moov(), 0)                               # final c' zero; balanço = obra
    assert not any(TEXTO_P72 in a for a in rm['geotecnia']['avisos'])


# ============================================================================= P7.3 (x/d informativo)
def test_xd_so_informativo_na_memoria():
    p = _cortina()
    mem = MC.memoria_trecho_cortina(p, 0)
    sec = _secao(mem, MC.TITULOS_CORTINA[7])
    txt = ' '.join(_textos(sec))
    assert SC.FRASE_XD in txt
    for termo in ('14.6.4.3', 'analogia', 'Tabela 4 da NBR 6122', 'informativo', 'sem reprovar', 'γc'):
        assert termo in SC.FRASE_XD
    r = VC.analisar_cortina(p, 0)
    assert not any('x/d' in k['verificacao'] for k in r['estrutura']['checks'] if k.get('elemento') == SC.ELEMENTO)


# ============================================================================= P7.4 (z0)
def test_z0_e_o_ponto_de_cortante_maximo_t1():
    p = P.validate(json.loads(ARQ_T1.read_text(encoding='utf-8')))
    r = VC.analisar_cortina(p, 0)
    eq = r['geotecnia']['ficha'].eq
    zs = np.linspace(0., eq.z_pe, 4001)
    V = np.array([eq.liquida.resultante(0., z) for z in zs])
    k = int(np.argmax(np.abs(V)))
    assert abs(zs[k] - eq.z0) <= eq.z_pe / 4000. + 1e-9
    assert abs(abs(V[k]) - eq.R) <= .005 * eq.R
    assert r['resumo']['z0'] == pytest.approx(eq.z0)                   # número inalterado


def test_frase_z0_unica_na_memoria():
    p = P.validate(json.loads(ARQ_T1.read_text(encoding='utf-8')))
    mem = MC.memoria_trecho_cortina(p, 0)
    assert 'ponto de cortante máximo' in FI.FRASE_Z0 and 'transição linear' in FI.FRASE_Z0
    for titulo in (MC.TITULOS_CORTINA[3], MC.TITULOS_CORTINA[13]):
        assert FI.FRASE_Z0 in list(_textos(_secao(mem, titulo)))
    # nenhuma outra definição concorrente ("início da transição") na memória
    todos = [t for t in _textos(mem['secoes']) if 'z0' in t and 'transição' in t]
    assert all(t == FI.FRASE_Z0 or 'inversão linear' in t for t in todos)


# ============================================================================= P7.5 (viga)
@pytest.mark.parametrize('n, M, V', [(1, 1 / 8, 1 / 2), (2, 1 / 8, 5 / 8), (3, 1 / 10, .6),
                                     (5, 2 / 19, .5 + 2 / 19)])
def test_viga_continua_tres_momentos(n, M, V):
    e = VG.esforcos_viga_continua(1., 1., n)
    assert e['M'] == pytest.approx(M, rel=1e-9)
    assert e['V'] == pytest.approx(V, rel=1e-9)
    if n == 3:
        assert e['M_vao'] == pytest.approx(.08, rel=1e-9)


def _viga(phi=16.):
    return dict(b=.70, h=.60, D=.50, long_sup=dict(n=4, diameter=phi), long_inf=dict(n=4, diameter=phi),
                estribo=dict(diameter=8., spacing=.10, ramos=3), pele=None,
                estaca=dict(n=8, diameter=16., espiral=dict(diameter=8.), cobrimento=.075),
                fck=30., fyk=500., gamma_c=1.4, gamma_s=1.15, cobrimento=.05, caa='II')


CARGA = dict(q_d=300., L=2., n_vaos=5, fase='final', apoios=['laje em z = 0,00 m'])


def test_viga_carregada_oraculo_a_mao():
    r = VG.verificar_viga(**_viga(16.), carga=CARGA)
    ck = {k['verificacao']: k for k in r['checks']}
    c = r['carga']
    assert c['Md'] == pytest.approx(126.316, rel=2e-4)
    assert c['Vd'] == pytest.approx(363.158, rel=2e-4)
    assert c['d_h'] == pytest.approx(.634, abs=1e-9)
    assert c['As_nec'] * 1e4 == pytest.approx(4.650, rel=2e-3)
    assert ck[VG.VERIF_FLEX_H]['estado'] == 'Não atende'
    assert ck[VG.VERIF_VRD2_H]['limite'] == pytest.approx(1936.78, rel=1e-3)
    assert ck[VG.VERIF_VRD3_H]['limite'] == pytest.approx(579.95, rel=1e-3)
    assert ck[VG.VERIF_VRD3_H]['estado'] == 'Atende'
    assert ck[VG.VERIF_S_H]['limite'] == pytest.approx(.30)
    assert VG.AVISO_SEM_CARGA not in r['avisos']
    assert r['avisos'][0].startswith('Viga de coroamento com a cortina travada no topo')
    r20 = VG.verificar_viga(**_viga(20.), carga=CARGA)
    ck20 = {k['verificacao']: k for k in r20['checks']}
    assert r20['carga']['As_nec'] * 1e4 == pytest.approx(4.665, rel=2e-3)
    assert ck20[VG.VERIF_FLEX_H]['estado'] == 'Atende'


@pytest.mark.parametrize('phi, pele, As_face, estado', [(16., None, 4.021, 'Não atende'),
                                                         (20., None, 6.283, 'Não atende'),
                                                         (20., dict(n=1, diameter=10.), 7.069, 'Atende')])
def test_viga_carregada_armadura_minima_da_face_lateral(phi, pele, As_face, estado):
    arg = _viga(phi)
    arg['pele'] = pele
    r = VG.verificar_viga(**arg, carga=CARGA)
    ck = {k['verificacao']: k for k in r['checks']}[VG.VERIF_AS_MIN_H]
    assert ck['limite'] * 1e4 == pytest.approx(6.300, rel=1e-4)
    assert ck['valor'] * 1e4 == pytest.approx(As_face, abs=1e-3)
    assert ck['estado'] == estado
    assert r['carga']['As_min'] * 1e4 == pytest.approx(6.300, rel=1e-4)
    # sem carga: o check não existe (identidade com a viga só construtiva)
    assert VG.VERIF_AS_MIN_H not in [k['verificacao'] for k in VG.verificar_viga(**arg)['checks']]


def test_viga_sem_carga_inalterada():
    a = VG.verificar_viga(**_viga())
    b = VG.verificar_viga(**_viga(), carga=None)
    assert a == b and a['carga'] is None and a['avisos'][0] == VG.AVISO_SEM_CARGA
    assert not any('horizontal' in k['verificacao'] for k in a['checks'])


def test_carga_apoios_topo_envoltoria_e_definicao():
    seg = _moov()['segments'][0]                      # viga h 0,75, arrasamento automático: z_arr 0,75
    assert VG.z_arrasamento(seg) == pytest.approx(.75)
    ents = [dict(nome='f1', reacoes=[dict(tipo='laje', cota=0., Rd_m=-9.87),
                                     dict(tipo='laje', cota=3., Rd_m=226.6)]),
            dict(nome='f2', reacoes=[dict(tipo='tirante', cota=.5, Rd_m=40.)]),
            dict(nome='f3', reacoes=None)]
    c = VG.carga_apoios_topo(seg, ents)
    assert c['fase'] == 'f2' and c['q_d'] == pytest.approx(40.)      # |40| > |−9,87|; z 3 m fora
    assert VG.carga_apoios_topo(seg, ents[:1])['q_d'] == pytest.approx(9.87)
    assert VG.carga_apoios_topo(seg, [dict(nome='x', reacoes=[dict(tipo='laje', cota=3., Rd_m=1.)])]) is None
    assert VG.apoios_na_viga([dict(cota=.751)], .75) == [dict(cota=.751)]   # 1 mm de tolerância
    assert VG.apoios_na_viga([dict(cota=.752)], .75) == []


def test_moov_viga_recebe_a_reacao_da_laje_do_topo():
    p = _moov()
    r = VC.analisar_cortina(p, 0)
    rs = r['resumo']
    laje0 = next(x for f in rs['reacoes_fases'] for x in f['reacoes'] if x['cota'] == 0.)
    vc = rs['viga_carga']
    assert vc['q_d'] == pytest.approx(abs(laje0['Rd_m']))
    assert vc['L'] == pytest.approx(.80) and vc['n_vaos'] == rs['n_armadas'] - 1 == 10
    # n ≥ 3 vãos: o maior momento de apoio fica entre q·L²/10 (3 vãos) e 3·q·L²/28 (4 vãos)
    qL2 = vc['q_d'] * .8 ** 2
    assert qL2 / 10 - 1e-9 <= vc['Md'] <= 3 * qL2 / 28 + 1e-9
    nomes = [k['verificacao'] for k in r['estrutura']['checks'] if k.get('origem') == 'viga']
    assert VG.VERIF_FLEX_H in nomes and VG.VERIF_VRD3_H in nomes
    assert VG.AVISO_SEM_CARGA not in r['estrutura']['hipoteses']
    assert any(h.startswith('Viga de coroamento com a cortina travada') for h in r['estrutura']['hipoteses'])
    mem = MC.memoria_trecho_cortina(p, 0)
    txt = ' '.join(_textos(_secao(mem, MC.TITULOS_CORTINA[12])))
    assert 'três momentos' in txt and 'Sem carga calculada' not in txt
    assert not any('sem carga calculada' in h for h in mem['hipoteses_obra'])


def test_moov_sem_apoio_na_viga_comportamento_atual():
    p = _moov(apoios_final=[dict(cota=3., tipo='laje')])
    r = VC.analisar_cortina(p, 0)
    assert r['resumo']['viga_carga'] is None
    assert VG.AVISO_SEM_CARGA in r['estrutura']['hipoteses']
    assert not any('horizontal' in k['verificacao'] for k in r['estrutura']['checks'])
    # os checks da viga são os construtivos de sempre
    vg = [k for k in r['estrutura']['checks'] if k.get('origem') == 'viga']
    esperado = VG.verificar_viga_trecho(p['segments'][0])['checks']
    assert [(k['verificacao'], k['estado'], k['detalhe']) for k in vg] == \
        [(k['verificacao'], k['estado'], k['detalhe']) for k in esperado]


# ============================================================================= P7.6 (status)
def _ck(origem, estado, aviso=False):
    return dict(origem=origem, estado=estado, aviso=aviso, verificacao=origem, detalhe='')


def test_status_regras():
    geo = [_ck('ficha', 'Atende'), _ck('hidraulica', 'Não aplicável'), _ck('deslocamento', 'Atende', True)]
    est = [_ck('flexao', 'Atende'), _ck('cortante', 'Não atende'), _ck('fissuracao', 'Não aplicável')]
    s = VC.status_cortina(geo, est)
    assert list(s) == ['geotecnia', 'elu', 'els', 'deslocamento']
    assert [s[k]['estado'] for k in s] == ['Atende', 'Não atende', 'Não aplicável', 'Aviso']
    assert [s[k]['rotulo'] for k in s] == ['Geotecnia', 'Estrutura ELU', 'Estrutura ELS',
                                           'Deslocamento']
    s2 = VC.status_cortina(geo, est, avisos_geo=['x'])
    assert s2['geotecnia']['estado'] == 'Aviso'
    s3 = VC.status_cortina([_ck('ficha', 'Não verificado'), _ck('secante', 'Atende', True)], [])
    assert s3['geotecnia']['estado'] == 'Não verificado' and s3['elu']['estado'] == 'Não aplicável'


def test_status_no_resumo_e_na_memoria():
    p = P.validate(json.loads(ARQ_T1.read_text(encoding='utf-8')))
    r = VC.analisar_cortina(p, 0)
    st_ = r['resumo']['status']
    geo, est = r['geotecnia']['checks'], r['estrutura']['checks']
    assert any(TEXTO_P71 in a for a in st_['geotecnia']['avisos'])
    assert all(a not in st_['geotecnia']['avisos'] for a in r['geotecnia']['deslocamento']['avisos'])
    assert st_ == VC.status_cortina(geo, est, st_['geotecnia']['avisos'], st_['elu']['avisos'], st_['deslocamento']['avisos'])
    assert st_['geotecnia']['estado'] == 'Aviso'                       # ficha atende; avisos P7.1/P7.2
    mem = MC.memoria_trecho_cortina(p, 0)
    b0 = mem['secoes'][0]['blocos']
    assert b0[0] == dict(tipo='subtitulo', texto=MC.SUBTITULO_STATUS)
    assert [l[:2] for l in b0[1]['linhas']] == [[g['rotulo'], g['estado']] for g in st_.values()]


def test_status_nao_contradiz_os_avisos_do_8_40():
    """δ = 0 (D-161) na geotecnia e viga sobre molas acima do b1 (D-158) no ELU: o quadro diz Aviso, não Atende."""
    p = P.validate(json.loads(ARQ_T1.read_text(encoding='utf-8')))
    p['segments'][0]['soil']['delta'] = 0.
    r = VC.analisar_cortina(P.validate(p), 0)
    s = r['resumo']['status']
    assert any('δ do solo = 0' in a for a in s['geotecnia']['avisos']) and s['geotecnia']['estado'] != 'Atende'
    assert any('viga sobre molas dá M' in a for a in s['elu']['avisos'])
    assert s['elu']['estado'] in ('Aviso', 'Não atende')
    a = VC.status_cortina([_ck('ficha', 'Atende')], [_ck('flexao', 'Atende')], [], ['viga sobre molas dá M 7 %'])
    assert a['elu']['estado'] == 'Aviso' and a['geotecnia']['estado'] == 'Atende'


def test_avisos_fora_do_status():
    r = dict(geotecnia=dict(avisos=['g', 'd'], fora_status=['d']), estrutura=dict(avisos=['e', 'f'], fora_status=['f']))
    assert VC._avisos_status(r) == (['g'], ['e'], ['d'])


def test_aviso_das_molas_vai_para_o_grupo_do_deslocamento():
    """δ dentro do limite, check sem aviso, mas modelos divergentes: o grupo diz Aviso, e a geotecnia não muda."""
    d = _ck('deslocamento', 'Atende')
    a = VC.status_cortina([_ck('ficha', 'Atende'), d], [], [], [], [DS.AVISO_DIVERGENCIA])
    assert a['deslocamento']['estado'] == 'Aviso' and a['geotecnia']['estado'] == 'Atende'


def test_nota_do_gamma_c_nao_tira_o_atende_do_elu():
    """A nota do γc da Tab. 4 fica na lista, mas informa regra decidida (P3): com ela só, o ELU segue Atende."""
    r = VC.analisar_cortina(_cortina(), 0)
    assert any('γc =' in a and 'Tab. 4' in a for a in r['estrutura']['avisos'])
    s = r['resumo']['status']['elu']
    assert not any('γc =' in a for a in s['avisos']) and s['estado'] == 'Atende'


def test_deslocamento_nao_vaza_para_a_geotecnia_nas_fases():
    """Com fases o texto do aviso muda por fase: todas entram em `fora_status`."""
    r = VC.analisar_cortina(_moov(apoios_final=[dict(cota=3., tipo='laje')]), 0)
    assert any('deslocamento estimado' in a for a in r['geotecnia']['avisos'])
    assert not any('deslocamento estimado' in a for a in r['resumo']['status']['geotecnia']['avisos'])
    assert any('deslocamento estimado' in a for a in r['resumo']['status']['deslocamento']['avisos'])


def test_quadro_da_memoria_so_com_os_avisos_do_p7():
    p = P.validate(json.loads(ARQ_T1.read_text(encoding='utf-8')))
    mem = MC.memoria_trecho_cortina(p, 0)
    tx = json.dumps(mem['secoes'][0]['blocos'][:6], ensure_ascii=False)
    assert TEXTO_P71 in tx and 'Tab. 4' not in tx and 'viga sobre molas dá M' not in tx


# ============================================================================= identidade
def test_projeto_sem_as_condicoes_resultados_identicos(monkeypatch):
    """q ≥ 20, c' = 0, sem apoio na viga: com as funções novas neutralizadas o resultado é o mesmo."""
    for p in (_cortina(soil=dict(q=20.)), _moov(apoios_final=[dict(cota=3., tipo='laje')])):
        p['segments'][0]['soil']['q'] = 20.
        r = VC.analisar_cortina(p, 0)
        with monkeypatch.context() as m:
            m.setattr(VC, 'aviso_sobrecarga', lambda seg: None)
            m.setattr(VC, 'aviso_coesao_final', lambda seg: None)
            m.setattr(VG, 'carga_apoios_topo', lambda seg, fases: None)
            r0 = VC.analisar_cortina(p, 0)
        for g in ('geotecnia', 'estrutura'):
            assert r[g]['checks'] == r0[g]['checks']
            assert r[g]['avisos'] == r0[g]['avisos']
            assert r[g]['hipoteses'] == r0[g]['hipoteses']
        assert {k: v for k, v in r['resumo'].items()} == {k: v for k, v in r0['resumo'].items()}
