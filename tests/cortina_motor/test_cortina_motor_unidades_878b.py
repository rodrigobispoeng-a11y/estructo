"""Item 8.78b: os textos das verificações e da memória de cálculo saem no sistema de unidades da tela (tf ou kN),
convertidos na origem, número a número, com a grandeza (`murocalc.unidades.vt/ut/ct`). O cálculo segue em kN/kPa.

Oráculos:
- (a) EM kN, NADA MUDA: os textos das verificações dos projetos de `projetos()` com o kN pedido são os do padrão;
- (b) EM tf, À MÃO: 1 tf = 9,80665 kN (ISO 80000-4:2019). No T1 do exemplo, o cortante do fuste sai com VSd e VRd1
  em tf/m e cada número = valor em kN / 9,80665 com três casas (conferidos à mão na docstring do teste);
- (c) EM tf, VARREDURA: nenhum texto dos mesmos projetos contém "kN" nem "kPa". Exceção documentada: o campo
  `unidade` dos resultados (`cortina.conferencia` — 'kN·m', 'kN' — e `Pressoes.unidade_forca` — 'kN/m',
  'kN/estaca') é metadado do cálculo em kN, não texto.
"""
from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import re

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import unidades as U

KN_TF = 9.80665


# ---------------------------------------------------------------- projetos e textos
def _estacas():
    """Cópia de `tests/test_dxf_estacas._estacas()` (= `_caso_layout('t1')`): example() com T1 e T2 em estacas Ø0,40,
    linhas em 0,40 e 1,60."""
    p = P.example()
    for sg in p['segments'][:2]:
        pl = P.new_piles()
        pl.update(x_front=0.4, x_back=1.6)
        sg['foundation'] = dict(type='piles', piles=pl)
    return P.validate(p)


def _um_trecho(p, s):
    p['segments'] = [s]
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    return P.validate(p)


def _contrafortes():
    """O `_seg()` de `tests/test_contrafortes_851.py` num projeto de um trecho."""
    p = P.example()
    s = p['segments'][0]
    s['section'].update(wall_height=4.3, base_height=.3, t_top=.3, t_base=.3, a=.5, B=3.3, tapered=False)
    s['soil'].update(h_soil=4.3, gamma=18., phi=30., c=0., q=0., beta=0., delta=0., water_level=None, h_front=0.,
                     layers=[])
    s['section']['contrafortes'] = dict(P.new_contrafortes(), enabled=True, t=.3, espacamento=3., b_base=2., b_topo=2.)
    return _um_trecho(p, s)


def _dente_na():
    p = P.example()
    s = p['segments'][0]
    s['section']['key'] = dict(enabled=True, width=.3, height=.4, position=.6)
    s['soil'].update(water_level=1.0, gamma_sat=20., h_front=.6, passive=True, c=5.)
    s['foundation_soil'] = dict(mode='parameters', gamma=18., gamma_sat=20., phi=30., c=5., gamma_front=18.,
                                phi_front=30.)
    return _um_trecho(p, s)


def _travado():
    p = P.example()
    s = p['segments'][0]
    s['section']['travamento'] = dict(P.new_travamento(), enabled=True)
    return _um_trecho(p, s)


def _geo5a():
    """Cópia de `docs/validacao-geo5/caso_geo5a_nbr.projeto()` (Caso GEO5-A pelos padrões NBR)."""
    from estructo.fundacoes.cortinas.motor import secao as S
    cam = [dict(thickness=1., gamma=19., gamma_sat=19., phi=30., c=0., E=9000., nu=.3),
           dict(thickness=6., gamma=16., gamma_sat=16., phi=27., c=10., E=13500., nu=.3),
           dict(thickness=5., gamma=17.5, gamma_sat=17.5, phi=27., c=15., E=21000., nu=.3),
           dict(thickness=2., gamma=18., gamma_sat=18., phi=28., c=20., E=51000., nu=.3),
           dict(thickness=30., gamma=18., gamma_sat=18., phi=28., c=20., E=87000., nu=.3)]
    lin = [dict(z=2.5, alpha=20., s_t=3., L_l=10.5, L_b=7.5, D_b=.15, q_s=200., A_s=804., E_s=205., f_yk=1050.,
                P0=240., carater='permanente', fixacao='rosca'),
           dict(z=5.87, alpha=20., s_t=2., L_l=8.5, L_b=10.5, D_b=.15, q_s=200., A_s=1018., E_s=205., f_yk=1050.,
                P0=400., carater='permanente', fixacao='rosca'),
           dict(z=10.97, alpha=20., s_t=2., L_l=6., L_b=10., D_b=.15, q_s=200., A_s=1018., E_s=205., f_yk=1050.,
                P0=400., carater='permanente', fixacao='rosca')]
    eta = [(3.3, []), (3.3, [1]), (6.67, [1]), (6.68, [1, 2]), (11.77, [1, 2]), (11.77, [1, 2, 3]),
           (14.27, [1, 2, 3])]
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=30., y=0.)], closed=False)
    g = p['segments'][0]
    S.trocar_tipologia(g, 'CORTINA', predimensionar_cortina=False)
    g['base_level'] = 0.
    g['cortina'].update(H=14.27, tipo='ESPACADA', D=.4, s=.5, ficha_modo='imposta', ficha=4.03, linhas_tirante=lin)
    g['cortina']['viga']['b'] = .6
    g['cortina']['fases'] = [dict(nome=f'{k + 1}', final=k == len(eta) - 1, cota_escavacao=h,
                                  apoios=[dict(tipo='tirante', linha=j) for j in ln]) for k, (h, ln) in enumerate(eta)]
    g['soil'].update(q=20., phi=27., c=10., gamma=16., gamma_sat=16., layers=cam)
    p['segments'] = [g]
    return P.validate(p)


def projetos():
    import exemplos_motor as EXE
    return {'exemplo': P.validate(P.example()), 'estacas_t1': _estacas(),
            'cortina': EXE.projeto_exemplo('cortina'), 'contrafortes': _contrafortes(), 'dente_na': _dente_na(),
            'travado': _travado(), 'geo5a': _geo5a()}


def _cadeias(obj, saida, vistos=None, pular=()):
    """Todas as cadeias de caracteres de um resultado (dict/list/tuple/dataclass aninhados), na ordem. `pular`: chaves
    cujos valores não entram (metadados)."""
    vistos = set() if vistos is None else vistos
    if isinstance(obj, str):
        saida.append(obj)
        return saida
    if isinstance(obj, (dict, list, tuple)) or dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        if id(obj) in vistos:
            return saida
        vistos.add(id(obj))
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                saida.append(k)
            if k not in pular:
                _cadeias(v, saida, vistos, pular)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _cadeias(v, saida, vistos, pular)
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            if f.name not in pular:
                _cadeias(getattr(obj, f.name, None), saida, vistos, pular)
    return saida


def analisar_muro(seg) -> dict:
    """As três verificações do trecho de muro; ValueError (dado faltando) não levanta."""
    from estructo.fundacoes.cortinas.motor import dimensionamento as DM
    from estructo.fundacoes.cortinas.motor import esforcos as EF
    from estructo.fundacoes.cortinas.motor import estabilidade as ES
    out = dict(esforcos=None)
    for nome, conta in (('estab', ES.verificar_trecho), ('esforcos', EF.esforcos_trecho),
                        ('estrut', lambda s: DM.dimensionar_trecho(s, esforcos=out['esforcos']))):
        try:
            out[nome] = conta(seg)
        except ValueError as exc:
            out['erro_' + nome] = str(exc)
    return out


def gerar_textos(pular=()) -> dict:
    """{projeto/trecho: [cadeias]} no sistema de textos atual (`U.definir`)."""
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
    out = {}
    for nome, p in projetos().items():
        p = copy.deepcopy(p)
        for i, sg in enumerate(p['segments']):
            r = VC.analisar_cortina(p, i) if sg.get('typology') == 'CORTINA' else analisar_muro(sg)
            out[f'{nome}/T{i + 1}/checks'] = _cadeias(r, [], pular=pular)
    return out


def hashes(textos: dict) -> dict:
    return {k: hashlib.sha256(json.dumps(v, ensure_ascii=False).encode('utf-8')).hexdigest()
            for k, v in sorted(textos.items())}


@pytest.fixture
def sistema():
    yield U.definir
    U.definir(None)


# ---------------------------------------------------------------- (a) em kN, nada muda
@pytest.fixture(scope='module')
def textos_kn(cortante_eixo_antes_218_modulo, tracao_sem_padrao_219_modulo):      # D-218: a referência gravada é a de antes do cortante a d/2
    U.definir(None)
    return gerar_textos()


@pytest.fixture(scope='module')
def textos_tf():
    U.definir('tf')
    try:
        return gerar_textos(pular=('unidade',))
    finally:
        U.definir(None)


def test_kn_explicito_igual_ao_padrao(textos_kn, sistema):
    sistema('kN')
    assert hashes(gerar_textos()) == hashes(textos_kn)


# ---------------------------------------------------------------- (b) em tf, oráculo à mão
_NUM = r'(−?\d+(?:\.\d{3})*(?:,\d+)?)'


def _f(s):
    return float(s.replace('.', '').replace(',', '.').replace('−', '-'))


def _check(an, elemento, verificacao):
    for c in an['estrut']['checks']:
        if c.get('elemento') == elemento and c['verificacao'] == verificacao:
            return c
    raise KeyError((elemento, verificacao))


def test_tf_cortante_do_fuste_t1(sistema):
    """T1 do exemplo, fuste: em kN o detalhe é "VSd = 43,22 ≤? VRd1 = 102,70 kN/m" (VSd = 43,218, VRd1 = 102,696 no
    cálculo); à mão, 43,218/9,80665 = 4,4070 e 102,696/9,80665 = 10,4720 → "4,407" e "10,472" tf/m (três casas:
    `unidades.ct`)."""
    p = P.validate(P.example())
    sistema(None)
    c_kn = _check(analisar_muro(p['segments'][0]), 'fuste', 'Cortante sem armadura transversal')
    sistema('tf')
    c_tf = _check(analisar_muro(p['segments'][0]), 'fuste', 'Cortante sem armadura transversal')
    assert c_tf['valor'] == c_kn['valor'] and c_tf['limite'] == c_kn['limite']      # o cálculo não muda
    d_kn, d_tf = c_kn['detalhe'], c_tf['detalhe']
    assert 'kN' not in d_tf, d_tf
    m_kn = re.search(r'VSd = ' + _NUM + r' ≤\? VRd1 = ' + _NUM + r' kN/m', d_kn)
    m_tf = re.search(r'VSd = ' + _NUM + r' ≤\? VRd1 = ' + _NUM + r' tf/m', d_tf)
    assert m_kn and m_tf, (d_kn, d_tf)
    assert (m_kn[1], m_kn[2]) == ('43,22', '102,70')
    assert (m_tf[1], m_tf[2]) == ('4,407', '10,472')                                # à mão, acima
    assert _f(m_tf[1]) == pytest.approx(c_kn['valor'] / KN_TF, abs=6e-4)
    assert _f(m_tf[2]) == pytest.approx(c_kn['limite'] / KN_TF, abs=6e-4)
    # a memória do check em tf: VSd = γn·V e VRd1 com a unidade do sistema
    assert all('kN' not in t for t in c_tf['memoria'])


# ---------------------------------------------------------------- (c) em tf, sem kN nem kPa
def test_tf_nenhum_texto_em_kn(textos_tf):
    # decisão de 05/11/2026: forças em tf; pressões (kPa, kPa/m) ficam em kPa e são permitidas
    ruins = sorted({(k, s) for k, v in textos_tf.items() for t in v
                    for s in re.findall(r'.{0,60}\bkN\b.{0,20}', t)})
    assert not ruins, '\n'.join(f'{k}: {s}' for k, s in ruins[:80])


def test_tf_texto_fixo_converte_e_kn_nao_muda(sistema):
    """`unidades.texto_fixo` (hipóteses e avisos fixos): 10 kN/m³ → 1,02 tf/m³ (10/9,80665 = 1,0197); pressões ficam em kPa
    (decisão de 05/11/2026); em kN, o texto não muda."""
    t = 'água 10 kN/m³; daria 55–82 kPa; k_min = 5 kPa/m'
    sistema(None)
    assert U.texto_fixo(t) == t
    sistema('tf')
    assert U.texto_fixo(t) == 'água 1,02 tf/m³; daria 55–82 kPa; k_min = 5 kPa/m'
