"""Item 8.37c (P2.7, P2.8, P2.9 e "Memória" da especificação `docs/MELHORIAS_CORTINAS.md`; D-153):
análise INCREMENTAL por etapas das fases da cortina — a fase k parte da deformada e dos esforços da
fase k − 1; o apoio que entra na fase k só recebe o acréscimo de carga após a instalação (laje
rígida: y = y_inst; estronca/tirante: R = P0 + K·(y − y_inst)); memória com uma subseção por fase e
o quadro-resumo.

Convenções (as de `deslocamento`/`apoios`): z para baixo a partir do topo; y > 0 = para a escavação;
p > 0 empurra para a escavação; EI·y'' = M (M > 0 traciona a face do lado contido); R > 0 = apoio
comprimido / tirante tracionado.

Formulação (Ou, C.-Y., *Deep Excavation: Theory and Practice*, Taylor & Francis, 2006, cap. 7 —
viga sobre fundação elástica por etapas): cada fase com a carga TOTAL e os apoios instalados no
deslocamento existente. Com molas lineares e as mesmas molas é exatamente a superposição dos
incrementos.

ORÁCULOS À MÃO (independentes do código; Timoshenko & Gere, *Mechanics of Materials*, tabelas de
vigas — balanço e viga engastada-apoiada; Beer & Johnston, App. D):

Viga em balanço "engastada" no pé: estaca de 0 a 5,01 m com apoios rígidos em z = 5,00 e 5,01 m
(engaste aproximado: a rotação no engaste é M·a/(3EI), a = 0,01 m → erro na flecha do topo
4a/(3Lc) = 0,27 %); Lc = 5,0 m; EI = 1,0·10⁴ kN·m²; carga uniforme de 0 a 5 m.

(a) Fase 1: balanço com w1 = 10 kN/m.
      y_topo,1 = w1·Lc⁴/(8EI) = 10·625/80 000 = 0,078125 m;
      M(z) = w1·z²/2 → M(5) = 125 kN·m (traciona o lado contido).
    Fase 2: laje RÍGIDA instalada no topo (z = 0) após a fase 1 + carga adicional w2 = 6 kN/m
    (total 16 kN/m). Só o incremento w2 atua na viga engastada-apoiada:
      R_laje = 3·w2·Lc/8 = 3·6·5/8 = 11,25 kN (NÃO 3·16·5/8 = 30 kN da análise independente);
      y_topo,2 = y_topo,1 = 0,078125 m (o deslocamento da 1ª fase fica preservado; Δy = 0 na laje);
      M2(z) = (w1 + w2)·z²/2 − R·z:
        M2(5) = 16·25/2 − 11,25·5 = 200 − 56,25 = 143,75 kN·m (= w1·Lc²/2 + w2·Lc²/8);
        M2(1,875) = 16·1,875²/2 − 11,25·1,875 = 28,125 − 21,09375 = 7,03125 kN·m
        (z = 3·Lc/8, onde o incremento tem o momento de vão −9·w2·Lc²/128 = −10,546875).
    Independente (laje desde o repouso): R = 30 kN, y_topo = 0, M(5) = 16·25/8 = 50 kN·m.

(b) Fase 1 igual. Fase 2: TIRANTE no topo com rigidez K = 3EI/Lc³ = 3·10⁴/125 = 240 kN/m e
    pré-carga P0 = 50 kN (puxa a parede para o lado contido), mais w2 = 6 kN/m. Flexibilidade do topo do balanço a uma carga na ponta: Lc³/(3EI) = 1/240 m/kN.
    Protensão com a carga da fase 1 (D-173, revê o 8.37c): a força P0 sozinha recua o topo em P0·Lc³/(3EI) = 0,2083333 m, e o tirante trava com T = P0, em y_trava = y_topo,1 − 0,2083333.
    Depois, só w2 com a mola: Δ = w2·Lc⁴/(8EI)/(1 + K·Lc³/(3EI)) = 0,046875/2 = 0,0234375 m;
      T = P0 + K·Δ = 50 + 240·0,0234375 = 55,625 kN;
      M2(5) = 16·25/2 − T·Lc = 200 − 278,125 = −78,125 kN·m.
    Independente (tirante desde o repouso, carga total 16): Δ' = (0,125 − 0,2083333)/2 = −0,0416667;
      T' = 50 − 10 = 40 kN.

(c) Caso MOOV, sequência balanço (construção, escavação a 6 m, c' fração 0,5, γf 1,3) → condição
    final travada (lajes rígidas a 0 e 3 m instaladas após a escavação, empuxo em repouso, c' zero,
    γf 1,4): sem oráculo publicado — coerência (equilíbrio global da fase final, laje no deslocamento
    de instalação, superposição exata com molas lineares) e a diferença para a análise independente
    registrada em D-153 (8.37c). Nunca ajustar o oráculo ao código.
"""
import copy
import json
import math

import numpy as np
import pytest

from estructo.fundacoes.cortinas.motor import memoria as M
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama

EI, LC, A_ENG = 1.0e4, 5.0, 0.01
L = LC + A_ENG
W1, W2 = 10., 6.


def _unif(w):
    """Carga uniforme w de 0 a Lc e nula no trecho do engaste (Lc a L)."""
    return Diagrama.de_pontos([(0., w), (LC, w), (LC, 0.), (L, 0.)])


def _nulo():
    return Diagrama.de_pontos([(0., 0.), (L, 0.)])


ENGASTE = [dict(z=LC, tipo='engaste'), dict(z=L, tipo='engaste2')]


def _valor(r, chave, z):
    zs = r['z']
    return r[chave][min(range(len(zs)), key=lambda k: abs(zs[k] - z))]


def _apoio(r, tipo):
    return next(a for a in r['apoios'] if a.get('tipo') == tipo)


# ============================================================================= (a) laje após o balanço
def test_laje_instalada_apos_balanco_recebe_so_o_incremento():
    et = [dict(p=_unif(W1), k=_nulo(), apoios=list(ENGASTE)),
          dict(p=_unif(W1 + W2), k=_nulo(), apoios=[dict(z=0., tipo='laje')] + list(ENGASTE))]
    ch = AP.viga_etapas(L, EI, et)
    assert ch['convergiu']
    r1, r2 = ch['etapas']
    # fase 1: balanço
    assert r1['y'][0] == pytest.approx(W1 * LC ** 4 / (8 * EI), rel=1e-2)        # 0,078125 m
    assert _valor(r1, 'M', LC) == pytest.approx(W1 * LC ** 2 / 2, rel=5e-3)      # 125 kN·m
    # fase 2: laje no topo instalada com o deslocamento da fase 1
    laje = _apoio(r2, 'laje')
    assert laje['y_inst'] == pytest.approx(r1['y'][0], rel=1e-12) and laje['etapa_inst'] == 1
    assert r2['y'][0] == pytest.approx(r1['y'][0], rel=1e-12)                     # preservado
    assert laje['R'] == pytest.approx(3 * W2 * LC / 8, rel=1e-2)                  # 11,25 kN
    assert _valor(r2, 'M', LC) == pytest.approx(143.75, rel=1e-2)
    assert _valor(r2, 'M', 3 * LC / 8) == pytest.approx(7.03125, rel=2e-2)
    # análise independente (laje desde o repouso): reação com a carga TOTAL
    ind = AP.viga_molas_apoios(L, EI, _unif(W1 + W2), _nulo(),
                               apoios=[dict(z=0., tipo='laje')] + list(ENGASTE))
    assert _apoio(ind, 'laje')['R'] == pytest.approx(3 * (W1 + W2) * LC / 8, rel=1e-2)   # 30 kN
    assert abs(ind['y'][0]) < 1e-12
    assert _valor(ind, 'M', LC) == pytest.approx((W1 + W2) * LC ** 2 / 8, rel=1e-2)       # 50 kN·m


def test_superposicao_exata_com_molas_lineares():
    """Com molas LINEARES e as mesmas molas nas duas fases, a fase 2 da cadeia = fase 1 + a solução do
    incremento Δp com o apoio novo em Δy = 0 (superposição; identidade numérica)."""
    Lb = 8.
    p1 = Diagrama.de_pontos([(0., 0.), (5., 40.), (5., 10.), (Lb, 10.)])
    p2 = Diagrama.de_pontos([(0., 8.), (5., 60.), (5., 15.), (Lb, 15.)])
    k = Diagrama.de_pontos([(0., 0.), (5., 0.), (Lb, 6000. * 3.)])
    est = dict(z=2.5, tipo='estronca', rigidez=5000.)
    ch = AP.viga_etapas(Lb, 4e4, [dict(p=p1, k=k, apoios=[]),
                                  dict(p=p2, k=k, apoios=[dict(z=0., tipo='laje'), est])])
    r1, r2 = ch['etapas']
    inc = AP.viga_molas_apoios(Lb, 4e4, p2 - p1, k, apoios=[dict(z=0., tipo='laje'), est],
                               pontos_malha=[0., 2.5])
    y_sup = np.asarray(r1['y']) + np.asarray(inc['y'])
    M_sup = np.asarray(r1['M']) + np.asarray(inc['M'])
    # identidade exata a menos do arredondamento (viga livre sobre molas: sistema mal condicionado)
    # tolerância absoluta relativa à escala de y (1e-6·máx|y|): no DESKTOP-ROD a diferença chega a
    # 1,6e-8 m em nós com y ≈ 0 (máx|y| = 0,27 m) — arredondamento do sistema mal condicionado
    assert np.allclose(r2['y'], y_sup, rtol=1e-6, atol=1e-6 * float(np.max(np.abs(y_sup))))
    assert np.allclose(r2['M'], M_sup, rtol=1e-5, atol=1e-5 * float(np.max(np.abs(M_sup))))
    for a, b in zip(r2['apoios'], inc['apoios']):
        assert a['R'] == pytest.approx(b['R'], rel=1e-5)
    assert r2['dy_max'] == pytest.approx(float(np.max(np.abs(inc['y']))), rel=1e-5)


# ============================================================================= (b) tirante
def test_tirante_com_pre_carga_instalado_apos_deslocamento():
    K, P0 = 3 * EI / LC ** 3, 50.                                   # 240 kN/m
    tir = dict(z=0., tipo='tirante', rigidez=K, pre_carga=P0)
    ch = AP.viga_etapas(L, EI, [dict(p=_unif(W1), k=_nulo(), apoios=list(ENGASTE)),
                                dict(p=_unif(W1 + W2), k=_nulo(), apoios=[tir] + list(ENGASTE))])
    r1, r2 = ch['etapas']
    t = _apoio(r2, 'tirante')
    assert t['y_inst'] == pytest.approx(r1['y'][0] - 0.2083333, rel=1e-2)
    assert r2['y'][0] - t['y_inst'] == pytest.approx(0.0234375, rel=2e-2)        # Δ
    assert t['R'] == pytest.approx(55.625, rel=1e-2)                              # T
    assert _valor(r2, 'M', LC) == pytest.approx(-78.125, rel=2e-2)
    ind = AP.viga_molas_apoios(L, EI, _unif(W1 + W2), _nulo(), apoios=[tir] + list(ENGASTE))
    assert _apoio(ind, 'tirante')['R'] == pytest.approx(40., rel=1e-2)            # T'
    assert ind['y'][0] == pytest.approx(-0.0416667, rel=1e-2)


def test_apoio_removido_e_mantido_entre_etapas():
    """Apoio que continua (mesmo tipo e cota) mantém o y_inst da instalação; o que sai deixa de reagir."""
    et = [dict(p=_unif(W1), k=_nulo(), apoios=list(ENGASTE)),
          dict(p=_unif(W1 + W2), k=_nulo(), apoios=[dict(z=0., tipo='laje')] + list(ENGASTE)),
          dict(p=_unif(W1 + 2 * W2), k=_nulo(), apoios=[dict(z=0., tipo='laje')] + list(ENGASTE))]
    r1, r2, r3 = AP.viga_etapas(L, EI, et)['etapas']
    l2, l3 = _apoio(r2, 'laje'), _apoio(r3, 'laje')
    assert l3['y_inst'] == l2['y_inst'] and l3['etapa_inst'] == 1
    assert l3['R'] == pytest.approx(2 * 3 * W2 * LC / 8, rel=1e-2)                # 22,5 kN
    # remoção: sem a laje na 3ª etapa a viga volta a ser balanço com a carga total
    et[2]['apoios'] = list(ENGASTE)
    r3b = AP.viga_etapas(L, EI, et)['etapas'][2]
    assert r3b['y'][0] == pytest.approx((W1 + 2 * W2) * LC ** 4 / (8 * EI), rel=1e-2)


def test_uma_etapa_igual_a_analise_independente():
    p = _unif(W1 + W2)
    ap = [dict(z=0., tipo='laje')] + list(ENGASTE)
    a = AP.viga_etapas(L, EI, [dict(p=p, k=_nulo(), apoios=ap)])['etapas'][0]
    b = AP.viga_molas_apoios(L, EI, p, _nulo(), apoios=ap)
    assert a['y'] == b['y'] and a['M'] == b['M']


# ============================================================================= (c) caso MOOV
def _unico(seg):
    return dict(schema_version=P.SCHEMA_VERSION, format=P.FORMAT, name='MOOV 8.37c', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=8., y=0.)], closed=False),
                segments=[seg])


EI_FATOR_MOOV = 4.0e4 / (18786.6e3 * math.pi * 0.5 ** 4 / 64.)


def _seg_moov_sequencia(molas='patamar'):
    """Caso MOOV (especificação, "Casos de teste de aceitação"): H 6 m, D 0,50, s 0,80, camadas
    (γ 20, φ' 28°, c' 15) até 2,4 m e (γ 21, φ' 32°, c' 30, kh 60 MN/m³) abaixo, q 15 kPa, EI 4·10⁴
    kN·m²/estaca. Sequência: balanço a 6 m (construção) → final com lajes a 0 e 3 m."""
    seg = copy.deepcopy(P.example()['segments'][0])
    seg['typology'] = 'CORTINA'
    seg['section']['wall_height'] = 6.0
    so = seg['soil']
    so.update(q=15., c=15., phi=28., gamma=20., h_soil=6.0, water_level=None,
              layers=[dict(thickness=2.4, gamma=20., gamma_sat=None, phi=28., c=15.),
                      dict(thickness=3.6, gamma=21., gamma_sat=None, phi=32., c=30., kh=60000.)])
    seg['criteria']['method'] = 'Rankine'
    seg['criteria']['cortina'].update(sobreescavacao=False, EI_fator=EI_FATOR_MOOV,
                                      z_fenda_max='sem_agua', mefp=False, origem_Mk_Vk='B',
                                      delta_passivo='rankine', molas_apoios=molas)
    c = seg['cortina']
    c.update(tipo='ESPACADA', D=0.5, s=0.8, H=6.0, processo='helice_continua')
    c['fases'] = [dict(nome='balanço', final=False, tipo_empuxo='ativo', criterio_coesao='fracao',
                       fracao_coesao=0.5, gamma_f=1.3, verificar_ELS=False, apoios=[]),
                  dict(nome='final', final=True, tipo_empuxo='repouso', criterio_coesao='zero',
                       gamma_f=1.4, apoios=[dict(cota=0., tipo='laje'), dict(cota=3., tipo='laje')])]
    return seg


def _moov(molas='patamar'):
    return P.validate(_unico(_seg_moov_sequencia(molas)))


@pytest.fixture(scope='module')
def moov():
    p = _moov()
    return p, VC.analisar_cortina(p, 0), VC.analisar_cortina(p, 0, etapas=False)


def _ap(r, k):
    return r['fases'][k]['analise']['base']['apoios']


def test_moov_sequencia_etapas_feita_sem_aviso_de_fallback(moov):
    p, r, ri = moov
    q = r['resumo']['quadro_fases']
    assert q['etapas'] is True and q['aviso_fallback'] is None
    assert VC.AVISO_FALLBACK not in r['geotecnia']['avisos']
    assert any('Análise incremental por etapas' in h for h in r['geotecnia']['hipoteses'])
    # independente (fallback do P2.8): aviso exato
    qi = ri['resumo']['quadro_fases']
    assert qi['etapas'] is False and qi['aviso_fallback'] == VC.AVISO_FALLBACK
    assert VC.AVISO_FALLBACK in ri['geotecnia']['avisos']


def test_moov_sequencia_coerencia_e_equilibrio(moov):
    p, r, ri = moov
    ap = _ap(r, 1)
    elu = ap['elu']
    assert ap['etapas'] is not None and ap['etapas']['anterior'] == 'balanço'
    # equilíbrio global da fase final (ΣH por estaca): Σ R + reação do solo = carga total
    assert sum(a['R'] for a in elu['apoios']) + elu['reacao_solo'] == pytest.approx(
        elu['carga_total'], rel=1e-6)
    # lajes instaladas na fase final no deslocamento que a fase em balanço deixou no ponto
    for a in elu['apoios']:
        assert a['fase_inst'] == 'final' and a['y_inst'] > 0.
        assert elu['y'][a['no']] == pytest.approx(a['y_inst'], rel=1e-12)
    # serviço: o y de instalação da laje do topo = o topo do balanço da cadeia (combinação frequente)
    fb = r['resumo']['fases'][0]
    sv = ap['servico']
    assert sv['apoios'][0]['y_inst'] == pytest.approx(fb['etapas']['y_topo'], rel=1e-12)
    assert sv['y'][0] == pytest.approx(fb['etapas']['y_topo'], rel=1e-12)     # topo travado
    # reações expostas com o y de instalação; Md = γf·Mk da fase final
    f = r['resumo']['fases'][1]
    assert all(x['fase_inst'] == 'final' and x['y_inst'] > 0 for x in f['reacoes'])
    assert f['modelo'] == 'etapas' and fb['modelo'] == 'equilibrio'
    # laje do topo puxada pela parede (R < 0) → aviso de laje tracionada (modelo linear do apoio)
    if f['reacoes'][0]['Rk'] < 0:
        assert any(a.startswith('Laje em z = 0,00 m tracionada') for a in r['geotecnia']['avisos'])
    assert f['Md'] == pytest.approx(1.4 * f['Mk'], rel=1e-9)
    # envoltória (P2.9) com os esforços acumulados
    q = r['resumo']['quadro_fases']
    assert q['Md'] == max(fb['Md'], f['Md'])
    assert q['governa_M'] == ('final' if f['Md'] > fb['Md'] else 'balanço')
    json.dumps(r['resumo']['fases'], allow_nan=False)
    json.dumps(q, allow_nan=False)


def test_moov_sequencia_diferenca_para_a_independente(moov):
    """Valores do app (regressão, 0,5 %) e a diferença para a análise independente (D-153, 8.37c):
    com a parede já deslocada pelo balanço, as lajes só recebem o acréscimo (repouso − ativo com
    metade do c'); os momentos e o deslocamento são os acumulados."""
    p, r, ri = moov
    f, fi = r['resumo']['fases'][1], ri['resumo']['fases'][1]
    R = [x['Rk'] for x in f['reacoes']]
    Ri = [x['Rk'] for x in fi['reacoes']]
    # a laje do topo e a de 3 m recebem menos que na análise a partir do repouso
    assert sum(R) < sum(Ri)
    d, di = (r['fases'][1]['analise']['geotecnia']['deslocamento']['delta'],
             ri['fases'][1]['analise']['geotecnia']['deslocamento']['delta'])
    assert d > di                       # deslocamento acumulado desde o balanço
    print('MOOV etapas: Mk', f['Mk'], 'Md', f['Md'], 'R', R, 'delta', d)
    print('MOOV indep.: Mk', fi['Mk'], 'Md', fi['Md'], 'R', Ri, 'delta', di)
    assert f['Mk'] == pytest.approx(MOOV_ETAPAS['Mk'], rel=5e-3)
    assert R == pytest.approx(MOOV_ETAPAS['R'], rel=5e-3, abs=0.05)
    assert fi['Mk'] == pytest.approx(MOOV_INDEP['Mk'], rel=5e-3)
    assert Ri == pytest.approx(MOOV_INDEP['R'], rel=5e-3, abs=0.05)


# valores do app (regressão; sem oráculo publicado — D-153, 8.37c)
MOOV_ETAPAS = dict(Mk=92.43, R=[-5.64, 129.48])
MOOV_INDEP = dict(Mk=60.48, R=[1.93, 138.14])


def test_moov_sequencia_molas_lineares_superposicao():
    """Com molas lineares e a mesma escavação (6 m) nas duas fases, as molas do solo são as mesmas: a
    fase final da cadeia = balanço da cadeia + o incremento (carga final − carga do balanço) com as
    lajes em Δy = 0 (superposição exata — identidade numérica)."""
    p = _moov('lineares')
    r = VC.analisar_cortina(p, 0)
    assert r['resumo']['quadro_fases']['etapas'] is True
    ap = _ap(r, 1)
    seg = p['segments'][0]
    fases = seg['cortina']['fases']
    z_pe = ap['z_pe']
    s = r['base']['s']
    segs = [VC.segmento_fase(seg, f, z_pe=z_pe) for f in fases]
    cad = AP.analise_etapas(segs, s, z_pe)
    assert cad['convergiu']
    bal, fin = cad['fases'][0]['cadeias'][0], cad['fases'][1]['cadeias'][0]
    inc = AP.viga_molas_apoios(z_pe, cad['EI'], fin['m']['carga'] - bal['m']['carga'],
                               fin['m']['molas'],
                               apoios=[dict(a, y_inst=0.) for a in fin['elu']['apoios']],
                               pontos_malha=[0., 3.])
    assert np.allclose(fin['elu']['y'], np.asarray(bal['elu']['y']) + np.asarray(inc['y']),
                       rtol=1e-6, atol=1e-9)
    for a, b in zip(fin['elu']['apoios'], inc['apoios']):
        assert a['R'] == pytest.approx(b['R'], rel=1e-5, abs=1e-4)
    # o mesmo que a análise do trecho
    assert ap['elu']['y'] == fin['elu']['y']


def test_fallback_quando_a_cadeia_nao_converge(monkeypatch):
    """Cadeia por etapas sem solução (ex.: mecanismo numa fase): fallback do P2.8 (fases com apoios
    a partir do repouso) com o aviso exato e o motivo."""
    def falha(*a, **k):
        return dict(convergiu=False, mensagem='fase "balanço" (cargas características): mecanismo')
    monkeypatch.setattr(AP, 'analise_etapas', falha)
    r = VC.analisar_cortina(_moov(), 0)
    q = r['resumo']['quadro_fases']
    assert q['etapas'] is False and q['aviso_fallback'] == VC.AVISO_FALLBACK
    av = [a for a in r['geotecnia']['avisos'] if a.startswith('Análise por etapas não realizada')]
    assert len(av) == 1 and 'mecanismo' in av[0]
    assert r['resumo']['fases'][1]['calculada']
    assert _ap(r, 1)['etapas'] is None


def test_fases_sem_apoios_etapas_nao_se_aplica():
    """Sem fase com apoios a cadeia não muda nada (o balanço não tem histórico): o fallback literal do
    P2.8 continua (8.37a) e os números são os de sempre."""
    seg = _seg_moov_sequencia()
    seg['cortina']['fases'][1]['apoios'] = []
    p = P.validate(_unico(seg))
    r = VC.analisar_cortina(p, 0)
    q = r['resumo']['quadro_fases']
    assert q['etapas'] is False and q['aviso_fallback'] == VC.AVISO_FALLBACK
    r2 = VC.analisar_cortina(p, 0, etapas=False)
    assert r['resumo']['Md'] == r2['resumo']['Md']


# ============================================================================= (d) memória
# test_memoria_com_subsecao_por_fase_e_quadro_resumo: ficou no MuroCalc (usa a memória em PDF do app (pdf_memoria/pdf_figuras_cortina), que não veio para o Estructo).


def test_memoria_sem_fases_inalterada():
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    seg = _seg_moov_sequencia()
    seg['cortina'].pop('fases')
    p = P.validate(_unico(seg))
    mem = MC.memoria_trecho_cortina(p, 0)
    titulos = [s['titulo'] for s in mem['secoes']]
    assert titulos == list(MC.TITULOS_CORTINA)
    assert MC.TITULO_FASES not in titulos
    assert not any(b['tipo'] == 'figura_cortina_fase' for s in mem['secoes'] for b in s['blocos'])


# ============================================================================= revisão 1 (memória e textos)
def _strings_desenho(d):
    from reportlab.graphics.shapes import String
    out = []
    for c in getattr(d, 'contents', []):
        if isinstance(c, String):
            out.append(c.text)
        else:
            out += _strings_desenho(c)
    return out


def _secao_fases(mem):
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    return next(s for s in mem['secoes'] if s['titulo'] == MC.TITULO_FASES)


def test_hipoteses_da_cadeia_impressas_na_memoria(moov):
    """Revisão 1, item 1: molas sem memória (não comprovadamente conservadora), apoios bilaterais,
    ordem da lista = ordem executiva e identidade do apoio por (tipo, cota) — na seção das fases e na
    lista "Hipóteses do cálculo", marcadas como hipótese."""
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    p, r, ri = moov
    mem = MC.memoria_trecho_cortina(p, 0)
    sec = _secao_fases(mem)
    subs = [b['texto'] for b in sec['blocos'] if b['tipo'] == 'subtitulo']
    assert MC.SUBTITULO_HIPOTESES_FASES in subs
    lst = next(b['itens'] for b in sec['blocos'] if b['tipo'] == 'lista')
    txt = ' '.join(lst)
    for chave in ('sem descarga elástica', 'carregamento monotônico',
                  'não é comprovadamente conservadora', 'apoios bilaterais', 'resistem à tração',
                  'ordem executiva', 'mesmo tipo na mesma cota'):
        assert chave in txt, chave
    assert all(h.startswith('Hipótese adotada') for h in lst[:4])
    # item 8.37d (revisão): impressas UMA vez (na seção das fases); "Hipóteses do cálculo" remete a ela
    hip = next(s for s in mem['secoes'] if s['titulo'] == MC.TITULOS_CORTINA[-1])
    hip_calc = ' '.join(next(b['itens'] for b in hip['blocos'] if b['tipo'] == 'lista'))
    assert 'sem descarga elástica' not in hip_calc and MC.TITULO_FASES in hip_calc
    # sem a cadeia (independente) só a dos apoios bilaterais
    qi = ri['resumo']['quadro_fases']
    assert qi['hipoteses'] == [VC.HIPOTESE_APOIOS_BILATERAIS]


def test_referencias_ou_e_becci_nova():
    """Revisão 1, item 2: as fontes citadas no texto estão nas referências (Ou: ISBN conferido;
    Becci & Nova: dados de citação secundária, original não consultado — D-153:
    Ou, 2006, ISBN 978-0-415-40330-6, cap. 7 = beam on elastic foundation; Becci & Nova, Riv. Ital.
    Geotec., 1987, p. 33–47)."""
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    refs = ' '.join(MC.REFERENCIAS_CORTINA)
    assert 'OU, C.-Y. Deep Excavation: Theory and Practice. Taylor & Francis, 2006' in refs
    assert '978-0-415-40330-6' in refs
    assert 'BECCI, B.; NOVA, R.' in refs and 'Rivista Italiana di Geotecnica' in refs
    assert '33–47' in refs


def test_y_inst_rotulado_com_cargas_caracteristicas(moov):
    """Revisão 1, item 3: y_inst é o da cadeia com as cargas características (não o δ frequente)."""
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    p, r, _ = moov
    sec = _secao_fases(MC.memoria_trecho_cortina(p, 0))
    tabs = [b for b in sec['blocos'] if b['tipo'] == 'tabela' and 'Apoio' in b['colunas']]
    assert tabs and any('cargas características' in c for c in tabs[0]['colunas'])
    assert all('y_inst =' in linha[4] for linha in tabs[0]['linhas'])
    hip = ' '.join(r['fases'][1]['analise']['geotecnia']['hipoteses'])
    assert 'mm, cargas características)' in hip


# test_figura_da_fase_com_apoios_sem_delta_a: ficou no MuroCalc (usa a memória em PDF do app (pdf_memoria/pdf_figuras_cortina), que não veio para o Estructo).


def test_rotulo_do_deslocamento_sem_redundancia(moov):
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    p, _, _ = moov
    sec = _secao_fases(MC.memoria_trecho_cortina(p, 0))
    pares = [a for b in sec['blocos'] if b['tipo'] == 'chave_valor' for a, _ in b['pares']]
    assert 'Deslocamento do topo' in pares and 'Deslocamento máximo da estaca' in pares
    assert not any(a.startswith('Deslocamento (') for a in pares)


def test_sem_referencia_a_especificacao_interna_no_texto(moov):
    """Revisão 1, item 7: "MELHORIAS_CORTINAS P2.x" sai do texto impresso (como D-nn, regra do 8.23),
    sem deixar parênteses vazios ou pontuação solta."""
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    p, _, _ = moov
    sem = _seg_moov_sequencia()
    sem['cortina'].pop('fases')
    for proj in (p, P.validate(_unico(sem))):
        mem = MC.memoria_trecho_cortina(proj, 0)
        for t in M.textos(mem) + mem['pendencias'] + mem['hipoteses_obra']:
            assert 'MELHORIAS' not in t, t
            assert '()' not in t and '( ' not in t and ';)' not in t, t
    assert MC.limpar('Hipótese (MELHORIAS_CORTINAS P5.5): fase') == 'Hipótese: fase'
    assert MC.limpar('x (MELHORIAS_CORTINAS P2.6 e P5.5; D-153); status') == 'x; status'
    assert MC.limpar('(fase "f"; MELHORIAS_CORTINAS P2.7): as') == '(fase "f"): as'
    assert MC.limpar('NBR 8681; MELHORIAS_CORTINAS P2.9') == 'NBR 8681'


# ----------------------------------------------------------------------------- nota da sequência
def _notas(r):
    return [a for a in r['geotecnia']['avisos']
            if a.startswith('sequência executiva é hipótese de projeto')]


def test_nota_da_sequencia_sem_nota_quando_fase_anterior_ja_alcancou(moov):
    """Revisão 1, item 5: no MOOV o balanço já escavou até 6 m antes das lajes (de baixo para cima):
    a nota "escavar até 6 m só após as lajes" diria uma sequência que o projeto não segue."""
    _, r, ri = moov
    assert _notas(r) == [] and _notas(ri) == []
    assert r['resumo']['quadro_fases']['notas_sequencia'] == []


def test_nota_da_sequencia_no_caso_positivo():
    """Caso positivo: balanço só até 3 m e a final (6 m) com lajes a 0 e 3 m — escavar até 6 m
    depende das lajes acima do fundo."""
    seg = _seg_moov_sequencia()
    seg['cortina']['fases'][0]['cota_escavacao'] = 3.0
    r = VC.analisar_cortina(P.validate(_unico(seg)), 0)
    n = _notas(r)
    assert len(n) == 1
    assert '6,00 m' in n[0] and 'laje em z = 0,00 m' in n[0] and 'laje em z = 3,00 m' in n[0]


# ----------------------------------------------------------------------------- texto do AVISO_ETAPAS
def test_aviso_etapas_cita_o_balanco_so_quando_ha_fase_de_balanco(moov):
    _, _, ri = moov
    av = [a for a in ri['geotecnia']['avisos'] if a.startswith('Análise por etapas não realizada')]
    assert len(av) == 1 and 'momento do balanço' in av[0]
    # estroncas (construção, 3 m) → final travada: sem fase em balanço
    seg = _seg_moov_sequencia()
    seg['cortina']['fases'][0] = dict(nome='estroncas', final=False, cota_escavacao=3.0,
                                      tipo_empuxo='ativo', criterio_coesao='fracao',
                                      fracao_coesao=0.5, gamma_f=1.3, verificar_ELS=False,
                                      apoios=[dict(cota=1.0, tipo='estronca', rigidez=2.0e4)])
    p = P.validate(_unico(seg))
    r2 = VC.analisar_cortina(p, 0, etapas=False)
    av = [a for a in r2['geotecnia']['avisos'] if a.startswith('Análise por etapas não realizada')]
    assert len(av) == 1 and 'balanço' not in av[0] and 'acréscimo' in av[0]
    assert VC.AVISO_FALLBACK not in r2['geotecnia']['avisos']
    # com as etapas (padrão) ela é feita: sem aviso
    r3 = VC.analisar_cortina(p, 0)
    assert r3['resumo']['quadro_fases']['etapas'] is True
    assert not [a for a in r3['geotecnia']['avisos'] if a.startswith('Análise por etapas não')]
