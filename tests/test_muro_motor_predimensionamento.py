"""Item 4.8: pré-dimensionamento automático (murocalc/predimensionamento.py).

ORÁCULOS (escritos ANTES do código; nunca ajustados para o código passar)

[DAS] Das, B. M., *Principles of Foundation Engineering*, 7ª ed., seção 8.2 "Proportioning
  Retaining Walls", Fig. 8.3b (muro de flexão): topo do fuste >= 0,3 m ("for proper placement of
  concrete" — texto conferido em reprodução literal de notas de aula, Al-Mustaqbal Univ., 16th
  lecture "Design of retaining walls"); pé do fuste ≈ 0,1H; ponta ≈ 0,1H; base ≈ 0,1H;
  B = 0,5H a 0,7H; D >= 0,6 m. Os números da figura (imagem) foram conferidos em notas de aula
  que a reproduzem (upt.ro, Foundations C6; FAMU-FSU) — D-37.
  Arredondamento a 5 cm para cima (D-37):
  H = 3: t topo 0,30; t pé máx(0,30; 0,30) = 0,30; base 0,30; ponta 0,30; B = 0,6·3 = 1,80;
         faixa 1,50–2,10.
  H = 5: t pé 0,50; base 0,50; ponta 0,50; B = 3,00; faixa 2,50–3,50.
  H = 3,2: 0,1H = 0,32 → 0,35; B = 1,92 → 1,95; faixa 1,60 e 2,24 → 2,25.
  L-EXT (D-37): B = 0,7H → H = 3: 2,10, a = 2,10 − 0,30 = 1,80; H = 5: 3,50, a = 3,00.

[T1-A0-MANUAL] Trecho T1 do `example()` (H = 3; γ = 18; φ' = 30°; c' = 0; q = 10 kPa; β = 0;
  Rankine; sem NA; σadm = 200 kPa; concreto 25 kN/m³), opção a_min = 0, sugestão com
  t = h = 0,30 m (Das para H = 3), B = 2,65 m, a = 0 (fuste na borda externa; talão = 2,35 m):
  Ka = tg²(45° − 15°) = 1/3.
  Eh = Ka·(γH²/2 + qH) = (81 + 30)/3 = 37,000 kN/m;
  M_tomb = Ka·γH³/6 + Ka·qH²/2 = 27 + 15 = 42,000 kN·m/m.
  Base:  25·2,65·0,30 = 19,875 kN/m, x = 1,325  → 26,334375
  Fuste: 25·0,30·2,70 = 20,250,     x = 0,15   →  3,037500
  Solo:  18·2,70·2,35 = 114,210,    x = 0,30 + 2,35/2 = 1,475 → 168,459750
  (sobrecarga sobre o talão não estabiliza — D-17)
  ΣV = 154,335 kN/m; ΣM = 197,831625 kN·m/m.
  FS tombamento = 197,831625/42 = 4,710277 (>= 2,0).
  FS deslizamento = ΣV·tg(2/3·30°)/Eh = 154,335·0,3639702/37 = 1,518199 (>= 1,5).
  e/B sem sobrecarga: x_R = (197,831625 − 42)/154,335 = 1,009698; e = 1,325 − 1,009698 =
  0,315302; e/B = 0,118982 (<= 1/6). Com a sobrecarga sobre o talão (10·2,35 = 23,5 kN/m em
  x = 1,475 → 34,6625): N = 177,835, x_R = (232,494125 − 42)/177,835 = 1,071190, e = 0,253810,
  e/B = 0,095777; σmáx = N/B·(1 + 6e/B) = 67,107547·1,574660 = 105,671 kPa (pior caso, <= 200).
  Minimalidade: com t = h = 0,30 o FS de deslizamento exige
  ΣV >= 1,5·37/tg 20° = 152,4848; com a = 0, ΣV(B) = 7,5B + 20,25 + 48,6·(B − 0,30) =
  56,1B + 5,67 → B >= 146,8148/56,1 = 2,6170 → 2,65 m (múltiplo de 5 cm). Com a > 0 o solo
  sobre o talão diminui (48,6 kN/m por metro de ponta) e o FS cai: B = 2,60 não atende com
  nenhum a (a = 0: ΣV = 151,53, FS = 1,4906).

[T1-MANUAL] Mesmo T1 com o PADRÃO a_min = 0,1H = 0,30 m (Das, Fig. 8.3b: ponta ≈ 0,1H —
  hipótese D-37 revista pelo revisor do 4.8): t = h = 0,30, B = 2,90, a = 0,30 (talão 2,30 m).
  Eh = 37,000 e M_tomb = 42,000 (não dependem de B nem de a).
  Base:  25·2,90·0,30 = 21,750 kN/m, x = 1,45            →  31,537500
  Fuste: 25·0,30·2,70 = 20,250,      x = 0,30 + 0,15 = 0,45 →   9,112500
  Solo:  18·2,70·2,30 = 111,780,     x = 0,60 + 1,15 = 1,75 → 195,615000
  ΣV = 153,780 kN/m; ΣM = 236,265 kN·m/m.
  FS tombamento = 236,265/42 = 5,625357; FS deslizamento = 153,78·0,3639702/37 = 1,512738.
  e/B sem sobrecarga (pior caso): x_R = 194,265/153,78 = 1,263266; e = 1,45 − 1,263266 =
  0,186734; e/B = 0,064391. Com a sobrecarga sobre o talão (10·2,30 = 23,0 kN/m em x = 1,75 →
  40,25): N = 176,78; x_R = (276,515 − 42)/176,78 = 1,326592; e = 0,123408; e/B = 0,042555;
  σmáx = (176,78/2,90)·(1 + 6·0,042555) = 60,958621·1,255330 = 76,523 kPa (pior caso; sem
  sobrecarga 53,027586·1,386346 = 73,51).
  Minimalidade: com a = 0,30, ΣV(B) = 7,5B + 20,25 + 48,6·(B − 0,60) = 56,1B − 8,91 >=
  152,4848 → B >= 161,3948/56,1 = 2,8769 → 2,90; B = 2,85: ΣV = 150,975, FS = 1,48514 < 1,5
  (a maior só tira solo do talão).

[L-EXT-MANUAL] L-EXT, H = 3, mesmo solo, sem dente e sem passivo: só o concreto estabiliza.
  O candidato MAIS pesado da busca (B = 1,5H = 4,50; h = 0,25H = 0,75; t = 0,30) dá
  ΣV = 25·(4,50·0,75 + 0,30·2,25) = 25·4,05 = 101,25 kN/m e
  FS deslizamento = 101,25·0,3639702/37 = 0,99600 < 1,5 — nenhum candidato atende.
"""
import copy
import math

import pytest

from estructo.fundacoes.muros.motor import dimensionamento as D
from estructo.fundacoes.muros.motor import estabilidade as S
from estructo.fundacoes.muros.motor import predimensionamento as PD
from estructo.fundacoes.muros.motor import trecho as P

TG20 = math.tan(math.radians(20.))


def _t1():
    return P.validate(P.example())['segments'][0]


def _seg(H, tip='L-INT'):
    s = P.new_segment('T1', wall_height=H)
    if tip == 'L-EXT':
        s['typology'] = 'L-EXT'
        s['section']['a'] = s['section']['B'] - s['section']['t_base']
    return s


def _sem_nao_atende(checks):
    return [c['verificacao'] for c in checks if c['estado'] == S.NAO_ATENDE]


# ============================================================================ proporções (Das)
@pytest.mark.parametrize('H, esperado', [
    (3., dict(t_top=.30, t_base=.30, h=.30, a=.30, B=1.80, B_faixa=(1.50, 2.10))),
    (5., dict(t_top=.30, t_base=.50, h=.50, a=.50, B=3.00, B_faixa=(2.50, 3.50))),
    (3.2, dict(t_top=.30, t_base=.35, h=.35, a=.35, B=1.95, B_faixa=(1.60, 2.25))),
])
def test_proporcoes_das_l_int(H, esperado):
    p = PD.proporcoes_iniciais(H, 'L-INT')
    for k, v in esperado.items():
        if k == 'B_faixa':
            assert p[k] == pytest.approx(v)
        else:
            assert p[k] == pytest.approx(v), k
    assert p['D_min'] == pytest.approx(.60)
    assert 'Das' in p['fonte'] and '8.3' in p['fonte']


@pytest.mark.parametrize('H, B, a', [(3., 2.10, 1.80), (5., 3.50, 3.00)])
def test_proporcoes_l_ext(H, B, a):
    p = PD.proporcoes_iniciais(H, 'L-EXT')
    assert p['B'] == pytest.approx(B) and p['a'] == pytest.approx(a)
    assert p['a'] + p['t_base'] == pytest.approx(p['B'])          # D-05


def test_arredondamento_5cm_para_cima():
    assert PD.arred_cima(.30) == pytest.approx(.30)     # sem erro de ponto flutuante
    assert PD.arred_cima(.301) == pytest.approx(.35)
    assert PD.arred_cima(1.92) == pytest.approx(1.95)
    with pytest.raises(ValueError):
        PD.proporcoes_iniciais(0.)


# ============================================================================ T1 do exemplo
@pytest.fixture(scope='module')
def sug_t1():
    return PD.predimensionar(_t1())


@pytest.fixture(scope='module')
def sug_t1_a0():
    return PD.predimensionar(_t1(), dict(a_min=0.))


def test_t1_hoje_falha_e_sugestao_atende_tudo(sug_t1):
    """Antes: deslizamento (0,997) e flexão/fissuração do fuste não atendem; a sugestão aplicada
    ao projeto passa em verificar_trecho e dimensionar_trecho sem nenhum "Não atende"."""
    t1 = _t1()
    assert 'FS deslizamento' in _sem_nao_atende(S.verificar_trecho(t1)['checks'])
    assert _sem_nao_atende(D.dimensionar_trecho(t1)['checks'])
    assert sug_t1['estado'] == S.ATENDE and sug_t1['atende'] and not sug_t1['falhas']
    novo = PD.aplicar_sugestao(P.example(), 0, sug_t1)
    seg = novo['segments'][0]
    est = S.verificar_trecho(seg)
    dim = D.dimensionar_trecho(seg)
    assert est['estado'] == S.ATENDE
    assert dim['estado'] == S.ATENDE, _sem_nao_atende(dim['checks'])


def test_t1_dimensoes_e_fs_a_mao(sug_t1):
    """[T1-MANUAL]: padrão a_min = 0,1H = 0,30; t = h = 0,30, B = 2,90, a = 0,30."""
    s = sug_t1['section']
    assert (s['t_top'], s['t_base'], s['base_height']) == pytest.approx((.30, .30, .30))
    assert s['B'] == pytest.approx(2.90) and s['a'] == pytest.approx(.30)
    assert not s['tapered'] and not s['key']['enabled']
    V = 25 * 2.90 * .30 + 25 * .30 * 2.70 + 18 * 2.70 * 2.30
    M = 25 * 2.90 * .30 * 1.45 + 25 * .30 * 2.70 * .45 + 18 * 2.70 * 2.30 * 1.75
    assert V == pytest.approx(153.78) and M == pytest.approx(236.265)
    assert sug_t1['FS']['tombamento'] == pytest.approx(5.625357, rel=1e-5)
    assert sug_t1['FS']['tombamento'] == pytest.approx(M / 42., rel=1e-9)
    assert sug_t1['FS']['deslizamento'] == pytest.approx(1.512738, rel=1e-5)
    assert sug_t1['FS']['deslizamento'] == pytest.approx(V * TG20 / 37., rel=1e-9)
    est = {c['verificacao']: c for c in sug_t1['estabilidade']}
    assert est['Excentricidade e/B']['valor'] == pytest.approx(.064391, rel=1e-4)
    assert est['Tensão na base σmáx']['valor'] == pytest.approx(76.523, rel=1e-4)
    assert sug_t1['volume'] == pytest.approx(2.90 * .30 + .30 * 2.70)
    assert sug_t1['opcoes']['a_min'] == pytest.approx(.30)


def test_t1_minimalidade_de_b(sug_t1):
    """B = 2,85 com a >= 0,30 não atende ([T1-MANUAL]: B >= 2,8769)."""
    B_lim = (1.5 * 37 / TG20 - 20.25 + 18 * 2.7 * .60) / (7.5 + 18 * 2.7)
    assert B_lim == pytest.approx(2.8769, abs=1e-4)
    t1 = _t1()
    for k in range(6, int(round((2.85 - .30 - .05) / .05)) + 1):
        cand = PD._geometria(copy.deepcopy(t1), 2.85, k * .05, .30, .30)
        assert S.verificar_trecho(cand)['estado'] == S.NAO_ATENDE
    a3 = PD._geometria(copy.deepcopy(t1), 2.85, .30, .30, .30)
    fs = S.verificar_trecho(a3)['fs']['checks'][1]['valor']
    assert fs == pytest.approx(150.975 * TG20 / 37., rel=1e-6)    # 1,48514 < 1,5


def test_t1_a_min_zero_atende(sug_t1_a0):
    assert sug_t1_a0['estado'] == S.ATENDE
    novo = PD.aplicar_sugestao(P.example(), 0, sug_t1_a0)
    assert D.dimensionar_trecho(novo['segments'][0])['estado'] == S.ATENDE
    assert PD.predimensionar(_t1(), dict(a_min=None))['section'] ==         PD.predimensionar(_t1())['section']
    with pytest.raises(ValueError):
        PD.predimensionar(_t1(), dict(a_min=-.1))


def test_t1_a_min_zero_dimensoes_e_fs_a_mao(sug_t1_a0):
    """[T1-A0-MANUAL]: t = h = 0,30 (Das, H = 3), B = 2,65, a = 0; FS conferidos à mão."""
    s = sug_t1_a0['section']
    assert (s['t_top'], s['t_base'], s['base_height']) == pytest.approx((.30, .30, .30))
    assert s['B'] == pytest.approx(2.65) and s['a'] == pytest.approx(0.)
    assert not s['tapered'] and not s['key']['enabled']
    # FS à mão (cálculo do docstring, independente do pacote)
    V = 25 * 2.65 * .30 + 25 * .30 * 2.70 + 18 * 2.70 * 2.35
    M = 25 * 2.65 * .30 * 1.325 + 25 * .30 * 2.70 * .15 + 18 * 2.70 * 2.35 * 1.475
    assert V == pytest.approx(154.335) and M == pytest.approx(197.831625)
    assert sug_t1_a0['FS']['tombamento'] == pytest.approx(4.710277, rel=1e-5)
    assert sug_t1_a0['FS']['tombamento'] == pytest.approx(M / 42., rel=1e-9)
    assert sug_t1_a0['FS']['deslizamento'] == pytest.approx(1.518199, rel=1e-5)
    assert sug_t1_a0['FS']['deslizamento'] == pytest.approx(V * TG20 / 37., rel=1e-9)
    est = {c['verificacao']: c for c in sug_t1_a0['estabilidade']}
    assert est['Excentricidade e/B']['valor'] == pytest.approx(.118982, rel=1e-4)
    assert est['Tensão na base σmáx']['valor'] == pytest.approx(105.671, rel=1e-4)
    assert sug_t1_a0['volume'] == pytest.approx(2.65 * .30 + .30 * 2.70)


def test_t1_a_min_zero_minimalidade_de_b(sug_t1_a0):
    """B = 2,60 (5 cm a menos) não atende com nenhuma posição do fuste ([T1-A0-MANUAL]:
    B >= 2,617 pelo deslizamento)."""
    B_lim = (1.5 * 37 / TG20 - 20.25 + 18 * 2.7 * .30) / (7.5 + 18 * 2.7)
    assert B_lim == pytest.approx(2.6170, abs=1e-4)
    t1 = _t1()
    for k in range(int(round((2.60 - .30 - .05) / .05)) + 1):
        cand = PD._geometria(copy.deepcopy(t1), 2.60, k * .05, .30, .30)
        assert S.verificar_trecho(cand)['estado'] == S.NAO_ATENDE
    a0 = PD._geometria(copy.deepcopy(t1), 2.60, 0., .30, .30)
    fs = S.verificar_trecho(a0)['fs']['checks'][1]['valor']
    assert fs == pytest.approx(151.53 * TG20 / 37., rel=1e-6)     # 1,4906 < 1,5


def test_t1_armadura_sugerida(sug_t1):
    r = sug_t1['reinforcement']
    assert set(r) == set(P.REINFORCEMENT_POSITIONS)
    for pos, bar in r.items():
        assert bar['diameter'] in P.BITOLAS
        assert .10 - 1e-9 <= bar['spacing'] <= (.25 if pos == 'distribution' else .20) + 1e-9
    # prática (D-37): distribuição com Ø <= Ø da principal de cada peça e s <= 25 cm
    base_pr = max(r['base_top'], r['base_bottom'],
                  key=lambda b: b['diameter'] ** 2 / b['spacing'])
    assert r['distribution']['diameter'] <= min(r['stem_soil']['diameter'],
                                                base_pr['diameter'])
    # a principal do fuste cobre o As,nec do engaste
    dim = D.dimensionar_trecho(PD.aplicar_sugestao(P.example(), 0, sug_t1)['segments'][0])
    flex = next(c for c in dim['checks'] if c['verificacao'] == 'Flexão — face do aterro')
    assert flex['As_fornecida'] >= flex['As_nec']


def test_t1_historico_em_portugues(sug_t1):
    txt = '\n'.join(sug_t1['historico'])
    assert 'Das' in txt and 'menor B' in txt and 'Sugestão' in txt
    assert any('2,90' in h for h in sug_t1['historico'])
    assert any('ponta a >= 0,30' in h for h in sug_t1['historico'])


# ============================================================================ L-EXT
@pytest.fixture(scope='module')
def sug_lext():
    return PD.predimensionar(_seg(3., 'L-EXT'))


def test_l_ext_sem_dente_nao_atende_e_sugere(sug_lext):
    """[T1-MANUAL] Mesmo T1 com o PADRÃO a_min = 0,1H = 0,30 m (Das, Fig. 8.3b: ponta ≈ 0,1H —
  hipótese D-37 revista pelo revisor do 4.8): t = h = 0,30, B = 2,90, a = 0,30 (talão 2,30 m).
  Eh = 37,000 e M_tomb = 42,000 (não dependem de B nem de a).
  Base:  25·2,90·0,30 = 21,750 kN/m, x = 1,45            →  31,537500
  Fuste: 25·0,30·2,70 = 20,250,      x = 0,30 + 0,15 = 0,45 →   9,112500
  Solo:  18·2,70·2,30 = 111,780,     x = 0,60 + 1,15 = 1,75 → 195,615000
  ΣV = 153,780 kN/m; ΣM = 236,265 kN·m/m.
  FS tombamento = 236,265/42 = 5,625357; FS deslizamento = 153,78·0,3639702/37 = 1,512738.
  e/B sem sobrecarga (pior caso): x_R = 194,265/153,78 = 1,263266; e = 1,45 − 1,263266 =
  0,186734; e/B = 0,064391. Com a sobrecarga sobre o talão (10·2,30 = 23,0 kN/m em x = 1,75 →
  40,25): N = 176,78; x_R = (276,515 − 42)/176,78 = 1,326592; e = 0,123408; e/B = 0,042555;
  σmáx = (176,78/2,90)·(1 + 6·0,042555) = 60,958621·1,255330 = 76,523 kPa (pior caso; sem
  sobrecarga 53,027586·1,386346 = 73,51).
  Minimalidade: com a = 0,30, ΣV(B) = 7,5B + 20,25 + 48,6·(B − 0,60) = 56,1B − 8,91 >=
  152,4848 → B >= 161,3948/56,1 = 2,8769 → 2,90; B = 2,85: ΣV = 150,975, FS = 1,48514 < 1,5
  (a maior só tira solo do talão).

[L-EXT-MANUAL]: sem talão nenhum candidato desliza com segurança; devolve a melhor
    tentativa (a mais pesada), com falhas e sugestões — sem ligar dente/passivo/estacas."""
    s = sug_lext['section']
    assert sug_lext['estado'] == S.NAO_ATENDE and not sug_lext['atende']
    assert s['a'] + s['t_base'] == pytest.approx(s['B'])                    # D-05
    assert any(f.startswith('estabilidade: FS deslizamento') for f in sug_lext['falhas'])
    txt = ' '.join(sug_lext['sugestoes'])
    assert 'passivo' in txt and 'dente' in txt and 'estacas' in txt
    assert not s['key']['enabled']
    novo = PD.aplicar_sugestao(_proj_um(_seg(3., 'L-EXT')), 0, sug_lext)
    assert novo['segments'][0]['soil']['passive'] is False
    assert novo['segments'][0]['foundation']['type'] == 'direct'
    # melhor tentativa = a mais pesada: B = 1,5H, h = 0,25H; FS conferido à mão
    assert s['B'] == pytest.approx(4.50) and s['base_height'] == pytest.approx(.75)
    V = 25 * (4.50 * .75 + .30 * 2.25)
    assert V == pytest.approx(101.25)
    assert sug_lext['FS']['deslizamento'] == pytest.approx(V * TG20 / 37., rel=1e-6)
    assert sug_lext['FS']['deslizamento'] == pytest.approx(.99600, rel=1e-4)


# ============================================================================ propriedades
def test_b_nao_diminui_com_h_muro():
    Bs = [PD.predimensionar(_seg(H))['section']['B'] for H in (2., 2.5, 3., 3.5, 4., 5., 6.)]
    assert all(b2 >= b1 - 1e-9 for b1, b2 in zip(Bs, Bs[1:])), Bs


def test_entrada_nao_alterada():
    p = P.example()
    p0 = copy.deepcopy(p)
    seg = p['segments'][0]
    sug = PD.predimensionar(seg)
    assert p == p0
    sug0 = copy.deepcopy(sug)
    novo = PD.aplicar_sugestao(p, 0, sug)
    assert p == p0 and sug == sug0
    assert novo['segments'][1] == P.validate(p0)['segments'][1]      # outros trechos intactos
    novo['segments'][0]['section']['B'] = 99.
    assert sug['section']['B'] != 99.                                # sem alias


def _proj_um(seg):
    return dict(schema_version=P.SCHEMA_VERSION, format=P.FORMAT, name='t', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[seg])


@pytest.mark.parametrize('H, tip, opc', [
    (2., 'L-INT', None), (4., 'L-INT', None), (5., 'L-INT', dict(fuste='trapezoidal')),
    (3., 'L-INT', dict(espessuras='minimas')), (2., 'L-EXT', None), (4., 'L-EXT', None),
])
def test_sugestao_sempre_valida(H, tip, opc):
    seg = _seg(H, tip)
    sug = PD.predimensionar(seg, opc)
    novo = PD.aplicar_sugestao(_proj_um(seg), 0, sug)               # valida (ValueError se não)
    s = novo['segments'][0]['section']
    assert s['wall_height'] == pytest.approx(H) and novo['segments'][0]['typology'] == tip
    for k in ('B', 'a', 't_top', 't_base', 'base_height'):
        assert round(s[k] / .05, 6) == pytest.approx(round(s[k] / .05)), k   # múltiplo de 5 cm
    assert s['t_top'] >= .30 - 1e-9 and s['base_height'] >= .30 - 1e-9
    assert s['B'] <= 1.5 * H + 1e-9


def test_trapezoidal_e_espessuras_minimas():
    seg = _seg(5.)
    das = PD.predimensionar(seg)
    trap = PD.predimensionar(seg, dict(fuste='trapezoidal'))
    mini = PD.predimensionar(seg, dict(espessuras='minimas'))
    assert das['section']['t_base'] == pytest.approx(.50)            # Das: 0,1H
    assert trap['section']['tapered'] and trap['section']['t_top'] == pytest.approx(.30)
    assert trap['section']['t_base'] >= .50 - 1e-9
    assert trap['volume'] <= das['volume'] + 1e-9
    assert mini['volume'] <= das['volume'] + 1e-9
    for s in (das, trap, mini):
        assert s['estado'] == S.ATENDE, s['falhas']
    with pytest.raises(ValueError):
        PD.predimensionar(seg, dict(fuste='x'))
    with pytest.raises(ValueError):
        PD.predimensionar(seg, dict(espessuras='x'))


def test_dente_sob_o_fuste_acompanha():
    seg = _seg(3.)
    seg['section']['key'].update(enabled=True, position=seg['section']['a'], width=.20,
                                 height=.30)
    sug = PD.predimensionar(seg)
    s = sug['section']
    assert s['key']['enabled'] and s['key']['position'] == pytest.approx(s['a'])
    assert s['key']['position'] + s['key']['width'] <= s['B'] + 1e-9


def test_aplicar_sugestao_indice_invalido(sug_t1):
    with pytest.raises(IndexError):
        PD.aplicar_sugestao(P.example(), 7, sug_t1)


# ============================================================================ utilidades
def test_utilizacao():
    fs = dict(verificacao='FS deslizamento', estado=S.NAO_ATENDE, valor=1.2, limite=1.5)
    assert PD.utilizacao(fs) == pytest.approx(1.25)
    eb = dict(verificacao='Excentricidade e/B', estado=S.ATENDE, valor=.1, limite=1 / 6)
    assert PD.utilizacao(eb) == pytest.approx(.6)
    fora = dict(verificacao='Excentricidade e/B', estado=S.NAO_ATENDE, valor=math.inf,
                limite=1 / 6)
    assert math.isinf(PD.utilizacao(fora))
    nv = dict(verificacao='Tensão na base σmáx', estado=S.NAO_VERIFICADO, valor=None, limite=None)
    assert PD.utilizacao(nv) is None
    # "Não atende" com valor dentro do limite (regra dos 2/3·B, D-32) fica acima de 1
    assert PD.utilizacao(dict(eb, estado=S.NAO_ATENDE)) > 1.


def test_candidatos_barra():
    c = PD.candidatos_barra(.15, PD.BITOLAS_PRINCIPAL, .20)
    assert all(x['diameter'] <= 150 / 8 for x in c)                  # Ø <= h/8 (20.1)
    assert {x['diameter'] for x in c} == {8., 10., 12.5, 16.}
    areas = [x['As'] for x in c]
    assert areas == sorted(areas)
    assert c[0]['diameter'] == 8. and c[0]['spacing'] == pytest.approx(.20)
    assert c[0]['As'] == pytest.approx(math.pi * .8 ** 2 / 4 / .20 / 1e4)


def test_volume_concreto():
    s = dict(wall_height=3., base_height=.30, B=2.65, t_top=.30, t_base=.30,
             key=dict(enabled=True, width=.2, height=.3))
    assert PD.volume_concreto(s) == pytest.approx(2.65 * .3 + .3 * 2.7 + .06)
