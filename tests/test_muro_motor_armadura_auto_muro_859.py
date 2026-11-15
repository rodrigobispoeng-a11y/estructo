"""Item 8.59: armadura do muro em L pré-dimensionada a cada edição, edição livre com aviso.

Oráculos à mão (áreas por metro, As = π·Ø²/4/s):
- Ø8 c/10 = 5,03; Ø10 c/15 = 5,24; Ø10 c/12,5 = 6,28; Ø12,5 c/20 = 6,14; Ø10 c/10 = 7,85; Ø12,5 c/15 = 8,18 cm²/m.
- As,nec 6,80: das opções acima, a menor que atende é Ø10 c/10 (7,85); Ø12,5 c/20 (6,14) e Ø10 c/12,5 (6,28) não alcançam.
- Dois grupos com As,nec 4,9 e 5,1, mesmo comprimento: o menor peso dá Ø8 c/10 (5,03) e Ø10 c/15 (5,24). Homogêneo com Ø10 c/15
  nos dois: o primeiro fica 5,24/4,9 = +6,9 % (≤ 10 %) e o peso total (5,24 + 5,24)/(5,03 + 5,24) = +2,0 % (≤ 5 %): uma configuração.
- Grupo A com As,nec 4,80 e uma opção de 4,80 exata, comprimento 10; grupo B com 5,24 e comprimento 1. Homogêneo com 5,24:
  A +9,2 % (≤ 10 %), mas o peso (52,4 + 5,24)/(48,0 + 5,24) = +8,3 % > 5 %: ficam duas configurações.
- Estribos do bloco pelo modelo I (NBR 6118:2026, 17.4.2.2), C25, CA-50, γc 1,4, γs 1,15, bw = 1 m, d = 0,55 m:
  fctm = 0,3·25^(2/3) = 2,565 MPa; fctd = 0,7·2,565/1,4 = 1,2825 MPa; Vc = 0,6·1282,5·1·0,55 = 423,2 kN;
  VRd2 = 0,27·(1 − 25/250)·(25/1,4)·1000·0,55 = 2386,6 kN; Asw/s mín = 0,2·2,565/500·1 = 10,26 cm²/m.
  VSd = 600: Asw/s = (600 − 423,2)/(0,9·0,55·434 783) = 8,22 cm²/m, abaixo do mínimo: vale 10,26."""
import copy
import math

import pytest

from estructo.fundacoes.muros.motor import armadura_auto_muro as AM
from estructo.fundacoes.muros.motor import dimensionamento as D
from estructo.fundacoes.muros.motor import trecho as P

OPCOES = [(8., .10, 5.03e-4), (10., .15, 5.24e-4), (12.5, .20, 6.14e-4), (10., .125, 6.28e-4), (10., .10, 7.85e-4), (12.5, .15, 8.18e-4)]


def _g(i, nec, L=1., cands=OPCOES):
    return dict(id=i, nec=nec, cands=sorted(cands, key=lambda c: c[2]), L=L, par=None)


def test_menor_opcao_que_atende_6_80():
    r = AM.escolher([_g('a', 6.80e-4)])
    assert r['escolha']['a'] == (10., .10)


def test_grupos_proximos_saem_iguais():
    r = AM.escolher([_g('a', 4.9e-4), _g('b', 5.1e-4)])
    assert r['escolha']['a'] == r['escolha']['b'] == (10., .15)
    assert r['peso'] / r['peso_min'] - 1 == pytest.approx((5.24 + 5.24) / (5.03 + 5.24) - 1, abs=1e-3)


def test_homogenizar_que_pesa_mais_de_5_porcento_fica_em_duas():
    a = _g('a', 4.80e-4, L=10., cands=[(8., .10, 4.80e-4), (10., .15, 5.24e-4)])
    b = _g('b', 5.24e-4, L=1., cands=[(8., .10, 4.80e-4), (10., .15, 5.24e-4)])
    r = AM.escolher([a, b])
    assert r['escolha'] == {'a': (8., .10), 'b': (10., .15)} and len(r['configs']) == 2


def test_excesso_de_10_porcento_por_grupo_e_menos_bitolas():
    """a: As,nec 4,9 aceita de 4,9 a 5,39 → Ø8 c/10 (5,03) ou Ø10 c/15 (5,24). b: 6,0 aceita de 6,0 a 6,6 → Ø12,5 c/20 (6,14) ou
    Ø10 c/12,5 (6,28). Nenhuma serve aos dois: duas configurações. Menor peso: Ø8 c/10 + Ø12,5 c/20 = 11,17 (duas bitolas);
    Ø10 c/15 + Ø10 c/12,5 = 11,52, +3,1 % (≤ 5 %) e uma bitola só: vence pela ordem (menos bitolas antes do peso)."""
    r = AM.escolher([_g('a', 4.9e-4), _g('b', 6.0e-4)])
    assert r['escolha'] == {'a': (10., .15), 'b': (10., .125)}
    assert r['peso'] / r['peso_min'] - 1 == pytest.approx(11.52 / 11.17 - 1, abs=1e-3)


def test_sem_opcao_fica_com_a_maior_e_avisa():
    r = AM.escolher([_g('a', 20e-4)])
    assert r['sem_opcao'] == ['a'] and r['escolha']['a'] == (12.5, .15)


def _exemplo_auto():
    p = P.validate(P.example())
    for s in p['segments']:
        s['armadura_auto'] = {k: True for k in AM.GRUPOS}
    return p


def _falhas_de_armadura(seg):
    return [c['verificacao'] for c in D.dimensionar_trecho(seg)['checks']
            if c['estado'] == D.NAO_ATENDE and (c['verificacao'].startswith('Flexão') or 'distribuição' in c['verificacao'])]


def test_exemplo_t1_falha_com_a_padrao_e_atende_pre_dimensionado(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """O T1 do exemplo tem as falhas do print: flexão do fuste face do aterro e distribuição da base."""
    p = P.validate(P.example())
    for s in p['segments']:
        s['armadura_auto'] = {k: False for k in AM.GRUPOS}
    assert _falhas_de_armadura(p['segments'][0])
    q, rel = AM.aplicar(_exemplo_auto())
    for s in q['segments']:
        assert _falhas_de_armadura(s) == [] and AM.faltas(s) == []
    assert rel['sem_opcao'] == [] and rel['peso'] <= rel['peso_min'] * 1.05 + 1e-9
    for s in q['segments']:
        for k in AM.GRUPOS:
            assert any(abs(s['reinforcement'][k]['spacing'] - e) < 1e-9 for e in AM.ESPACAMENTOS)


def test_informada_fica_e_avisa():
    p = _exemplo_auto()
    s = p['segments'][0]
    s['armadura_auto']['stem_soil'] = False
    s['reinforcement']['stem_soil'] = dict(diameter=8., spacing=.20)       # 2,51 cm²/m
    q, _ = AM.aplicar(p)
    assert q['segments'][0]['reinforcement']['stem_soil'] == dict(diameter=8., spacing=.20)
    f = AM.faltas(q['segments'][0])
    assert [x['posicao'] for x in f] == ['stem_soil'] and not f[0]['automatica']
    assert f[0]['texto'].startswith('armadura menor que a necessária: As,ef 2,51 < As,nec ')


def test_espessura_necessaria_minima(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """Fuste fino demais para a flexão com qualquer barra: a espessura devolvida atende e 1 cm a menos não."""
    p = _exemplo_auto()
    s = copy.deepcopy(p['segments'][2])
    s['section'].update(t_top=.12, t_base=.12)
    h = AM.espessura_necessaria(s, 'fuste')
    assert h is not None and h > .12

    def falhas(t):
        q, _ = AM.aplicar(dict(segments=[dict(AM._com_espessura(s, 'fuste', t), armadura_auto={k: True for k in AM.GRUPOS})]))
        return AM._falhas_elemento(D.dimensionar_trecho(q['segments'][0]), 'fuste')
    assert not falhas(h) and falhas(round(h - .01, 2))


def _pagina():
    from interface.pagina_materiais import pagina_materiais
    pagina_materiais()


def _app(projeto, monkeypatch):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_pagina, default_timeout=120)
    at.session_state['project'] = projeto
    at.session_state['generation'] = 0
    at.session_state['trecho'] = 0
    return at.run()


def _t1_auto(H, t, h, B=None):
    p = P.validate(P.example())
    s = p['segments'][0]
    s['section'].update(wall_height=H, t_top=t, t_base=t, base_height=h, **({'B': B} if B else {}))
    s['soil']['h_soil'] = H
    s['armadura_auto'] = {k: True for k in AM.GRUPOS}
    return P.validate(p)


def _estados_da_posicao(seg, p):
    from estructo.fundacoes.muros.motor import predimensionamento as PD
    elementos, nomes = PD._ALVOS[p]
    return [c['estado'] for c in PD._sel(D.dimensionar_trecho(seg)['checks'], elementos, nomes)]


@pytest.mark.parametrize('H, t, h, B', [(5, .30, .30, None), (6, .40, .60, None)])
def test_automatica_atende_tambem_a_fissuracao(H, t, h, B, arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """Oráculo: o estado de todas as verificações da posição (flexão, fissuração, detalhamento, ancoragem), não um valor copiado."""
    q, rel = AM.aplicar(_t1_auto(H, t, h, B))
    s = q['segments'][0]
    assert (0, 'stem_soil') not in rel['sem_opcao']
    assert D.NAO_ATENDE not in _estados_da_posicao(s, 'stem_soil')
    assert not [f for f in AM.faltas(s) if f['posicao'] == 'stem_soil']


@pytest.mark.parametrize('H, t, h, B', [(6, .15, .50, 3.6), (5, .25, .50, None)])
def test_quando_nenhuma_barra_atende_avisa_e_fica_sem_opcao(H, t, h, B, arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """Fuste fino (seção insuficiente ou x/d acima do limite): nenhuma barra resolve; a posição fica sem opção, com o motivo, a
    falta aparece no aviso e a espessura necessária é maior que a atual."""
    p = _t1_auto(H, t, h, B)
    q, rel = AM.aplicar(p)
    s = q['segments'][0]
    assert (0, 'stem_soil') in rel['sem_opcao'] and rel['motivos'][(0, 'stem_soil')]
    assert D.NAO_ATENDE in _estados_da_posicao(s, 'stem_soil')
    assert [f for f in AM.faltas(s) if f['posicao'] == 'stem_soil']
    h_nec = AM.espessura_necessaria(s, 'fuste')
    assert h_nec is None or h_nec > t


def test_aplicar_duas_vezes_da_o_mesmo():
    for caso in ((5, .30, .30, None), (6, .40, .60, None), (6, .15, .50, 3.6)):
        q, _ = AM.aplicar(_t1_auto(*caso))
        assert AM.aplicar(q)[0] == q
    q, _ = AM.aplicar(_exemplo_auto())
    assert AM.aplicar(q)[0] == q
