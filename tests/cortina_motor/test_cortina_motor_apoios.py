"""Item 8.37b (P2.2/P2.6 da especificação `docs/MELHORIAS_CORTINAS.md`; D-143 q.5, D-153): viga
sobre molas COM APOIOS (laje rígida ou mola, estronca = mola, tirante = mola com pré-carga) para as
fases com `apoios`, reaproveitando o MDF de Winkler do 8.35/8.36b (`deslocamento`).

Convenções (as de `deslocamento`): z para baixo a partir do topo do terreno contido; y > 0 = para a
escavação; p > 0 empurra para a escavação; EI·y'' = M (M > 0 traciona a face do lado contido: no vão
entre apoios empurrado para a escavação M < 0); reação do apoio R > 0 = apoio comprimido pela
parede (laje/estronca) ou tirante tracionado.

ORÁCULOS À MÃO (independentes do código; Timoshenko & Gere, *Mechanics of Materials*, tabelas de
vigas; Beer & Johnston, *Mechanics of Materials*, App. D):

1. Viga biapoiada, vão L = 6 m, carga TRIANGULAR de 0 (z = 0) a w = 30 kN/m (z = 6), EI = 1e5:
   R(0) = w·L/6 = 30 kN; R(L) = w·L/3 = 60 kN;
   M máx = w·L²/(9·√3) = 30·36/15,5885 = 69,282 kN·m em z = L/√3 = 3,4641 m;
   flecha máx = 0,00652·w·L⁴/EI = 0,00652·30·1296/1e5 = 2,535 mm em z = 0,5193·L = 3,116 m
   (Timoshenko & Gere, viga simples com carga triangular: δmáx = 0,00652·w·L⁴/EI).
2. Viga contínua de dois vãos iguais (apoios em 0, 3 e 6 m), carga uniforme w = 10 kN/m:
   M no apoio central = −w·L²/8 → |M| = 10·9/8 = 11,25 kN·m (L = 3 m);
   R extremos = 3·w·L/8 = 11,25 kN; R central = 10·w·L/8 = 37,5 kN;
   M máx no vão = 9·w·L²/128 = 6,328 kN·m.
3. Mola no meio do vão (biapoiada 0–6 m, mola K em z = 3, w = 10 kN/m, EI = 1e4):
   flecha sem a mola δ0 = 5·w·L⁴/(384·EI) = 5·10·1296/3,84e6 = 0,016875 m;
   flexibilidade no meio para carga concentrada f = L³/(48·EI) = 216/4,8e5 = 4,5e-4 m/kN;
   R = δ0/(1/K + f): K = 1 000 → R = 0,016875/1,45e-3 = 11,638 kN; K → ∞ → R = 37,5 kN (= oráculo 2).
4. Tirante com pré-carga (biapoiada 0–6 m, sem carga distribuída, tirante em z = 3 com K pequeno e
   pré-carga P0 = 20 kN, puxando a parede para o lado contido): M no meio = P0·L/4 = 30 kN·m em
   módulo (M > 0: a parede é puxada para o solo), tração no tirante T ≈ P0 = 20 kN.
5. Balanço sobre apoio fora da malha uniforme (apoios em z = 0 e z = 2,37 m, viga até 5 m, w = 10
   kN/m uniforme): M no apoio = w·a²/2 com a = 5 − 2,37 = 2,63 m → 34,585 kN·m; R(0) =
   (w·L·L/2 − w·L·… ) por estática: ΣM em 2,37: R0·2,37 = w·(2,37²/2 − 2,63²/2) → R0 = 10·(2,80845 −
   3,45845)/2,37 = −2,7426 kN; R(2,37) = 50 − R0 = 52,7426 kN.

CASO MOOV — condição final travada (especificação, "Casos de teste de aceitação"; oráculo do
engenheiro, software MOOV): H = 6,0 m; D = 0,50 m; s = 0,80 m; lajes a 0 e 3,0 m (rígidas); camada
1 de 0 a 2,4 m (γ 20, φ' 28°), camada 2 abaixo (γ 21, φ' 32°); K0 = 1 − sen φ' (Jaky); c' = 0; molas
kh = 60 MN/m³ abaixo de 6 m; EI = 0,5·10⁵ kN·m²/m. Mk (kN·m/m) e Md por estaca (γf 1,4):
   sem apoio no piso: q 15 → 74 / 83; q 20 → 78 / 87; com apoio no piso (6 m): q 15 → 57 / 64;
   q 20 → 59 / 66.
Pressões à mão (K0: camada 1 = 1 − sen 28° = 0,53053; camada 2 = 1 − sen 32° = 0,47008), q = 15:
   σ0(0) = 0,53053·15 = 7,958 kPa; σ0(2,4⁻) = 0,53053·(15 + 48) = 33,423 kPa;
   σ0(2,4⁺) = 0,47008·63 = 29,615 kPa; σ0(6) = 0,47008·(63 + 21·3,6) = 0,47008·138,6 = 65,153 kPa.
EI por estaca = 0,5e5·0,8 = 4,0e4 kN·m² (o app calcula EI = fator·Ecs·Ic: fck 30, αE 0,7 →
Eci = 0,7·5 600·√30 = 21 470,4 MPa; αi = 0,8 + 0,2·30/80 = 0,875; Ecs = 18 786,6 MPa; Ic = π·0,5⁴/64 =
3,06796e-3 m⁴; fator = 4,0e4/(18 786 600·3,06796e-3) = 0,694 01).
Tolerância: o oráculo é de outro software (MOOV), com dados de modelo não informados (comprimento
da estaca abaixo do fundo, kh por metro de parede × por estaca, discretização) — busca-se ≤ 5 %;
a investigação das diferenças está na D-153 (8.37b). O oráculo NÃO é ajustado.
"""
import copy
import json
import math

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama


def _const(v, L):
    return Diagrama.de_pontos([(0., v), (L, v)])


def _nulo(L):
    return Diagrama.de_pontos([(0., 0.), (L, 0.)])


# ============================================================================= oráculos à mão
def test_biapoiada_carga_triangular():
    L, w, EI = 6., 30., 1e5
    p = Diagrama.de_pontos([(0., 0.), (L, w)])
    r = AP.viga_molas_apoios(L, EI, p, _nulo(L), apoios=[dict(z=0.), dict(z=L)])
    assert r['convergiu'] and not r['mecanismo']
    R0, RL = (a['R'] for a in r['apoios'])
    assert R0 == pytest.approx(30., rel=2e-3)
    assert RL == pytest.approx(60., rel=2e-3)
    assert r['Mk'] == pytest.approx(30. * 36. / (9. * math.sqrt(3.)), rel=2e-3)
    assert r['z_Mmax'] == pytest.approx(L / math.sqrt(3.), abs=0.03)
    assert min(r['M']) == pytest.approx(-r['Mk'])           # vão empurrado para a escavação: M < 0
    assert max(r['y']) == pytest.approx(0.00652 * w * L ** 4 / EI, rel=5e-3)
    assert r['Vk'] == pytest.approx(60., rel=1e-2)


def test_continua_dois_vaos_uniforme():
    L, w = 6., 10.
    r = AP.viga_molas_apoios(L, 1e5, _const(w, L), _nulo(L),
                             apoios=[dict(z=0.), dict(z=3.), dict(z=6.)])
    R = [a['R'] for a in r['apoios']]
    assert R[0] == pytest.approx(11.25, rel=2e-3)
    assert R[1] == pytest.approx(37.5, rel=2e-3)
    assert R[2] == pytest.approx(11.25, rel=2e-3)
    i3 = min(range(len(r['z'])), key=lambda k: abs(r['z'][k] - 3.))
    assert r['M'][i3] == pytest.approx(11.25, rel=2e-3)      # apoio: traciona o lado contido
    assert r['Mk'] == pytest.approx(11.25, rel=2e-3)
    assert -min(r['M']) == pytest.approx(9 * w * 9 / 128., rel=2e-3)


@pytest.mark.parametrize('K, R', [(1000., 11.638), (1e9, 37.5)])
def test_mola_no_meio_do_vao_e_limite_rigido(K, R):
    L, w, EI = 6., 10., 1e4
    r = AP.viga_molas_apoios(L, EI, _const(w, L), _nulo(L),
                             apoios=[dict(z=0.), dict(z=3., rigidez=K), dict(z=6.)])
    assert r['apoios'][1]['R'] == pytest.approx(R, rel=2e-3)
    # a mola muito rígida reproduz o apoio rígido (oráculo 2)
    if K > 1e8:
        rr = AP.viga_molas_apoios(L, EI, _const(w, L), _nulo(L),
                                  apoios=[dict(z=0.), dict(z=3.), dict(z=6.)])
        assert r['Mk'] == pytest.approx(rr['Mk'], rel=1e-4)


def test_tirante_com_pre_carga():
    L = 6.
    r = AP.viga_molas_apoios(L, 1e5, _nulo(L), _nulo(L),
                             apoios=[dict(z=0.), dict(z=3., rigidez=1e-3, pre_carga=20.), dict(z=6.)])
    assert r['Mk'] == pytest.approx(30., rel=2e-3)
    assert max(r['M']) == pytest.approx(30., rel=2e-3)        # parede puxada para o solo: M > 0
    assert r['apoios'][1]['R'] == pytest.approx(20., rel=1e-4)
    assert r['apoios'][0]['R'] == pytest.approx(-10., rel=2e-3)


def test_apoio_fora_da_malha_uniforme_balanco():
    L, w = 5., 10.
    r = AP.viga_molas_apoios(L, 1e5, _const(w, L), _nulo(L), apoios=[dict(z=0.), dict(z=2.37)])
    assert any(abs(z - 2.37) < 1e-12 for z in r['z'])        # o apoio é nó da malha
    assert r['Mk'] == pytest.approx(10. * 2.63 ** 2 / 2., rel=2e-3)
    R0, R1 = (a['R'] for a in r['apoios'])
    assert R0 == pytest.approx(-2.7426, rel=5e-3)
    assert R1 == pytest.approx(52.7426, rel=2e-3)


def test_sem_apoios_reproduz_a_viga_winkler():
    # mesma malha uniforme e mesma energia: a viga com apoios sem apoios = `deslocamento.viga_winkler`
    L, EI = 8., 4e4
    p = Diagrama.de_pontos([(0., 0.), (5., 50.), (5., 0.), (8., 0.)])
    k = Diagrama.de_pontos([(0., 0.), (5., 0.), (8., 3000. * 3.)])
    a = DS.viga_winkler(L, EI, p, k, n=800)
    b = AP.viga_molas_apoios(L, EI, p, k, n=800)
    # mesma matriz a menos de arredondamento (sistema mal condicionado: viga livre sobre molas); rel 5e-5
    # (no DESKTOP-ROD Mmáx difere 1,04e-5: 277,9049 × 277,9020 kN·m)
    assert b['y'][0] == pytest.approx(a['y_topo'], rel=5e-5)
    assert max(map(abs, b['M'])) == pytest.approx(max(map(abs, a['M'])), rel=5e-5)


def test_patamar_elastoplastico_a_mao():
    """ORÁCULO À MÃO do patamar: biapoiada 0–6 m (lajes rígidas nas pontas), carga uniforme w = 10
    kN/m e mola do solo em TODO o vão, muito rígida (k = 1e7 kN/m²), com reação limitada a
    r_lim = 4 kN/m. Elástico, a mola tomaria quase toda a carga (y ≈ w/k); com o patamar, TODOS os nós
    plastificam e a viga leva a carga líquida w − r_lim = 6 kN/m como biapoiada:
    M máx = (w − r_lim)·L²/8 = 6·36/8 = 27,0 kN·m (vão empurrado para a escavação: M < 0);
    R de cada apoio = (w − r_lim)·L/2 = 18,0 kN; reação total do solo = r_lim·L = 24,0 kN.
    Sem o limite (r_lim muito grande) a mola leva tudo: y ≈ w/k = 1e-6 m no vão."""
    L, w = 6., 10.
    p, k, lim = _const(w, L), _const(1e7, L), _const(4., L)
    r = AP.viga_molas_apoios(L, 1e4, p, k, apoios=[dict(z=0.), dict(z=L)], r_lim_pos=lim,
                             r_lim_neg=lim)
    assert r['convergiu'] and r['plastificados'] >= len(r['z']) - 3
    assert -min(r['M']) == pytest.approx(27.0, rel=2e-3)
    assert r['Mk'] == pytest.approx(27.0, rel=2e-3)
    assert [a['R'] for a in r['apoios']] == pytest.approx([18.0, 18.0], rel=2e-3)
    assert r['reacao_solo'] == pytest.approx(24.0, rel=2e-3)
    el = AP.viga_molas_apoios(L, 1e4, p, k, apoios=[dict(z=0.), dict(z=L)],
                              r_lim_pos=_const(1e6, L), r_lim_neg=_const(1e6, L))
    # elástico: a mola leva a carga; só junto dos apoios rígidos há flexão — viga semi-infinita
    # apoiada na ponta com carga uniforme (Hetényi, 1946): M máx = e^(−π/4)·sen(π/4)·w/(2β²),
    # β = (k/4EI)^¼ = (1e7/4e4)^¼ = 3,9764 → 0,32240·10/(2·15,8114) = 0,10195 kN·m
    assert el['plastificados'] == 0 and el['Mk'] == pytest.approx(0.10195, rel=0.03)
    assert el['y'][len(el['y']) // 2] == pytest.approx(w / 1e7, rel=1e-3)


def test_patamar_sem_apoios_igual_a_viga_winkler():
    """O caminho com patamar SEM apoios = `deslocamento.viga_winkler(r_lim_pos=…)` (método (b) do
    8.17), com valores: balanço de 10 m com carga triangular até 5 m (50 kN/m no fundo), molas
    k = 9 000·(z − 5) abaixo e patamar 80·(z − 5) kN/m nos dois sentidos."""
    L, EI = 10., 4e4
    p = Diagrama.de_pontos([(0., 0.), (5., 50.), (5., 0.), (10., 0.)])
    k = Diagrama.de_pontos([(0., 0.), (5., 0.), (10., 9000. * 5.)])
    lim = Diagrama.de_pontos([(0., 0.), (5., 0.), (10., 400.)])
    a = DS.viga_winkler(L, EI, p, k, n=1000, r_lim_pos=lim, r_lim_neg=lim)
    b = AP.viga_molas_apoios(L, EI, p, k, n=1000, r_lim_pos=lim, r_lim_neg=lim)
    assert a['convergiu'] and b['convergiu'] and a['plastificados'] == b['plastificados'] > 0
    assert b['y'][0] == pytest.approx(a['y_topo'], rel=1e-5)
    assert b['Mk'] == pytest.approx(max(map(abs, a['M'])), rel=1e-5)
    # valores (regressão do app): y_topo e Mk
    assert b['y'][0] == pytest.approx(0.23091, rel=1e-3)
    assert b['Mk'] == pytest.approx(355.65, rel=1e-3)


def test_mecanismo_sem_restricao():
    L = 6.
    r = AP.viga_molas_apoios(L, 1e5, _const(10., L), _nulo(L), apoios=[dict(z=0.)])
    assert r['mecanismo'] and not r['convergiu']


# ============================================================================= caso MOOV
def _unico(seg):
    # alinhamento de 8 m: o espaçamento real (geometria, D-82/D-89) fica exatamente s = 0,80 m
    return dict(schema_version=P.SCHEMA_VERSION, format=P.FORMAT, name='MOOV 8.37b', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=8., y=0.)], closed=False),
                segments=[seg])


EI_FATOR_MOOV = 4.0e4 / (18786.6e3 * math.pi * 0.5 ** 4 / 64.)     # 0,69401 (docstring)


def _seg_moov(q, piso, fases_extra=(), **cortina):
    seg = copy.deepcopy(P.example()['segments'][0])
    seg['typology'] = 'CORTINA'
    seg['section']['wall_height'] = 6.0
    so = seg['soil']
    so.update(q=q, c=0., phi=28., gamma=20., h_soil=6.0, water_level=None,
              layers=[dict(thickness=2.4, gamma=20., gamma_sat=None, phi=28., c=0.),
                      dict(thickness=3.6, gamma=21., gamma_sat=None, phi=32., c=0., kh=60000.)])
    seg['criteria']['method'] = 'Rankine'
    seg['criteria']['cortina'].update(sobreescavacao=False, EI_fator=EI_FATOR_MOOV)
    c = seg['cortina']
    c.update(tipo='ESPACADA', D=0.5, s=0.8, H=6.0, processo='helice_continua')
    c.update(cortina)
    ap = [dict(cota=0., tipo='laje'), dict(cota=3., tipo='laje')]
    if piso:
        ap.append(dict(cota=6., tipo='laje'))
    c['fases'] = list(fases_extra) + [dict(nome='final', final=True, tipo_empuxo='repouso',
                                           criterio_coesao='zero', gamma_f=1.4, apoios=ap)]
    return seg


def _proj_moov(q, piso, **kw):
    return P.validate(_unico(_seg_moov(q, piso, **kw)))


def test_pressoes_moov_a_mao():
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    p = _proj_moov(15., False)
    sf = VC.segmento_fase(p['segments'][0], p['segments'][0]['cortina']['fases'][0])
    pc = PR.pressoes_trecho(sf, z_max=10.)
    assert pc.ativo.valor(0.) == pytest.approx(7.958, rel=1e-3)
    assert pc.ativo.valor(2.4, 'acima') == pytest.approx(33.423, rel=1e-3)
    assert pc.ativo.valor(2.4, 'abaixo') == pytest.approx(29.615, rel=1e-3)
    assert pc.ativo.valor(6.0, 'acima') == pytest.approx(65.153, rel=1e-3)


MOOV = [(15., False, 74., 83.), (20., False, 78., 87.), (15., True, 57., 64.), (20., True, 59., 66.)]


@pytest.mark.parametrize('q, piso, Mk_m, Md_e', MOOV)
def test_moov_modelo_de_molas_lineares(q, piso, Mk_m, Md_e):
    """Critério `molas_apoios` = 'lineares' (decidido pelo engenheiro em
    2026-10-28: patamar padrão, lineares como opção; D-153): com as PRESSÕES INICIAIS dos dois lados abaixo do fundo e molas LINEARES o
    app reproduz os quatro valores do MOOV a ±3 % (MEF independente do revisor: 71,9 / 75,8 / 57,6 /
    59,6)."""
    seg = _seg_moov(q, piso)
    seg['criteria']['cortina']['molas_apoios'] = 'lineares'
    r = VC.analisar_cortina(P.validate(_unico(seg)), 0)
    f = r['resumo']['fases'][0]
    ap = r['fases'][0]['analise']['base']['apoios']
    assert ap['patamar'] is False and ap['elu']['plastificados'] == 0
    assert f['Mk'] / 0.8 == pytest.approx(Mk_m, rel=0.03)
    assert f['Md'] == pytest.approx(Md_e, rel=0.03)
    assert any('molas LINEARES' in h for h in r['geotecnia']['hipoteses'])


def test_criterio_molas_apoios_validado():
    p = _proj_moov(15., False)
    assert p['segments'][0]['criteria']['cortina']['molas_apoios'] == 'patamar'      # padrão
    seg = _seg_moov(15., False)
    seg['criteria']['cortina']['molas_apoios'] = 'elasticas'
    with pytest.raises(ValueError, match='molas_apoios'):
        P.validate(_unico(seg))
    # arquivo antigo (sem a chave) recebe o padrão
    seg = _seg_moov(15., False)
    seg['criteria']['cortina'].pop('molas_apoios', None)
    assert P.validate(_unico(seg))['segments'][0]['criteria']['cortina']['molas_apoios'] == 'patamar'


# Mk por metro do app com o patamar (padrão) — sem piso conferido pelo MEF independente do revisor
# (scratchpad fem.py: 105,81 kN·m/m em q 15); demais = valor do próprio app (regressão)
MK_APP_PATAMAR = {(15., False): 105.81, (20., False): 112.59, (15., True): 57.60, (20., True): 59.62}


@pytest.mark.parametrize('q, piso, Mk_m, Md_e', MOOV)
def test_moov_condicao_final(q, piso, Mk_m, Md_e):
    p = _proj_moov(q, piso)
    r = VC.analisar_cortina(p, 0)
    f = r['resumo']['fases'][0]
    an = r['fases'][0]['analise']
    assert an['base']['apoios']['EI'] == pytest.approx(4.0e4, rel=1e-4)    # EI do caso, por estaca
    assert f['calculada'] and f['n_apoios'] == (3 if piso else 2)
    assert f['gamma_f'] == pytest.approx(1.4)
    assert f['Md'] == pytest.approx(1.4 * f['Mk'], rel=1e-9)
    # valor do app com o patamar (faixa estreita, 0,5 %)
    assert f['Mk'] / 0.8 == pytest.approx(MK_APP_PATAMAR[(q, piso)], rel=5e-3)
    if piso:
        # com o apoio no piso as molas não chegam ao patamar: o app = o MOOV a ≤ 5 %
        # por estaca → por metro: ÷ s = 0,8 (ESPACADA, espaçamento real 0,80 m)
        assert an['base']['apoios']['elu']['plastificados'] == 0
        assert f['Mk'] / 0.8 == pytest.approx(Mk_m, rel=0.05)
        assert f['Md'] == pytest.approx(Md_e, rel=0.05)
    else:
        # sem o apoio no piso o patamar plastifica o solo logo abaixo do fundo e o Mk fica ~43 %
        # ACIMA do MOOV (conservador; o MOOV se comporta como molas lineares — teste acima).
        # Oráculo não ajustado.
        assert an['base']['apoios']['elu']['plastificados'] > 100
        assert 1.40 < f['Mk'] / 0.8 / Mk_m < 1.46
    assert r['resumo']['Md'] == f['Md']
    # reações das lajes expostas (para a viga de coroamento, item 8.38)
    re = f['reacoes']
    assert [x['cota'] for x in re] == ([0., 3., 6.] if piso else [0., 3.])
    assert all(x['tipo'] == 'laje' for x in re)
    assert all(x['Rk_m'] == pytest.approx(x['Rk'] / 0.8) for x in re)
    assert all(x['Rd'] == pytest.approx(1.4 * x['Rk']) for x in re)


def test_moov_reacoes_equilibram_a_carga():
    # ΣH: Σ reações dos apoios + reação do solo = resultante da carga (por estaca)
    p = _proj_moov(15., True)
    an = VC.analisar_cortina(p, 0)['fases'][0]['analise']
    ap = an['base']['apoios']
    elu = ap['elu']
    tot_R = sum(a['R'] for a in elu['apoios'])
    assert tot_R + elu['reacao_solo'] == pytest.approx(elu['carga_total'], rel=1e-6)
    # por estaca: E0 (0 a 6 m) à mão = [(7,958 + 33,423)/2·2,4 + (29,615 + 65,153)/2·3,6]·0,8;
    # abaixo do fundo, pressões iniciais dos dois lados (D-153, 8.37b): contido K0·(138,6 + 21·t) −
    # escavado K0·21·t = K0·138,6 = 65,153 kPa constante (mesma camada) → 65,153·0,8 por metro até o pé
    E0 = ((7.958 + 33.423) / 2 * 2.4 + (29.615 + 65.153) / 2 * 3.6) * 0.8
    E_baixo = 65.153 * 0.8 * (ap['z_pe'] - 6.0)
    assert elu['carga_total'] == pytest.approx(E0 + E_baixo, rel=2e-3)


# ============================================================================= caso MOOV — balanço
def _proj_moov_balanco(crit, fracao=None, tipo='ESPACADA', gamma_f=1.4):
    """Caso "MOOV — fase em balanço" da especificação: mesmos dados, c' = 15 kPa (camada 1) e 30 kPa
    (camada 2), passivo de Rankine com coesão, sem Fp nos esforços (origem B: passivo pleno com a
    ficha adotada), γf 1,4; q = 15 kPa; sem água nas fendas e sem pressão mínima (o valor de 11 kN·m
    com c' integral só é possível sem água na fenda — D-153, 8.37b)."""
    seg = _seg_moov(15., False, tipo=tipo)
    seg['soil']['layers'][0]['c'] = 15.
    seg['soil']['layers'][1]['c'] = 30.
    seg['soil']['c'] = 15.
    seg['criteria']['cortina'].update(z_fenda_max='sem_agua', mefp=False, origem_Mk_Vk='B',
                                      delta_passivo='rankine')
    bal = dict(nome='balanço', final=True, tipo_empuxo='ativo', criterio_coesao=crit,
               fracao_coesao=fracao, gamma_f=gamma_f, apoios=[])
    if gamma_f < 1.4:
        # γf 1,3 só na fase de CONSTRUÇÃO (na final vale o maior com os Critérios, D-153 hip. 5)
        bal.update(final=False, verificar_ELS=False)
        seg['cortina']['fases'] = [bal, dict(nome='final', final=True, criterio_coesao='zero',
                                             apoios=[dict(cota=0., tipo='laje'),
                                                     dict(cota=3., tipo='laje')])]
    else:
        seg['cortina']['fases'] = [bal]
    return P.validate(_unico(seg))


MOOV_BALANCO = [('integral', None, 11.), ('fracao', 0.5, 162.), ('zero', None, 493.)]


@pytest.mark.parametrize('crit, fracao, Md_e', MOOV_BALANCO)
def test_moov_balanco_parede_continua(crit, fracao, Md_e):
    """Equilíbrio-limite do 8.37a com as fases: com o passivo na largura s (parede contínua por
    metro, como o MOOV — JUSTAPOSTA no app) reproduz o oráculo (Md por estaca)."""
    f = VC.analisar_cortina(_proj_moov_balanco(crit, fracao, 'JUSTAPOSTA'), 0)['resumo']['fases'][0]
    if Md_e < 20:
        assert f['Md'] == pytest.approx(Md_e, abs=1.0)        # 11 kN·m: arredondamento do oráculo
    else:
        assert f['Md'] == pytest.approx(Md_e, rel=0.02)
    # γf 1,3: multiplicar por 1,3/1,4 (especificação)
    f13 = VC.analisar_cortina(_proj_moov_balanco(crit, fracao, 'JUSTAPOSTA', 1.3),
                              0)['resumo']['fases'][0]
    assert f13['Md'] == pytest.approx(f['Md'] * 1.3 / 1.4, rel=1e-9)


@pytest.mark.parametrize('crit, fracao, Md_e, Md_app', [
    ('integral', None, 11., 10.87), ('fracao', 0.5, 162., 176.71), ('zero', None, 493., 551.17)])
def test_moov_balanco_espacada_conservador(crit, fracao, Md_e, Md_app):
    """Com a cortina ESPAÇADA (D 0,50, s 0,80) o passivo atua na largura de Weißenbach b_e ≤ s
    (item 8.10a) e o Md fica ACIMA do MOOV (parede contínua): +9 % e +12 % nos dois maiores —
    conservador. Valor do app (regressão, 0,5 %) e faixa contra o oráculo."""
    f = VC.analisar_cortina(_proj_moov_balanco(crit, fracao), 0)['resumo']['fases'][0]
    assert f['Md'] == pytest.approx(Md_app, rel=5e-3)
    if Md_e > 20:
        assert 1.05 < f['Md'] / Md_e < 1.15


def test_fase_com_apoios_calculada_sem_aviso_provisorio():
    p = _proj_moov(15., False)
    r = VC.analisar_cortina(p, 0)
    rs = r['resumo']
    assert rs['quadro_fases']['nao_verificadas'] == []
    assert VC.AVISO_PE_PROVISORIO not in r['geotecnia']['avisos']
    assert not [c for c in r['geotecnia']['checks'] + r['estrutura']['checks']
                if c['estado'] == EST.NAO_VERIFICADO and '8.37b' in c['detalhe']]
    nomes = [c['verificacao'] for c in r['geotecnia']['checks']]
    assert any(n.startswith(AP.NOME_PASSIVO) for n in nomes)
    # fase com apoios: δ = máx|y| ao longo da estaca — rótulo próprio (não "do topo")
    assert any(n.startswith(AP.VERIFICACAO_DESLOCAMENTO) for n in nomes)
    assert not any(n.startswith(DS.VERIFICACAO) for n in nomes)
    # flexão e cortante da estaca com o Md/Vd da viga com apoios
    fl = [c for c in r['estrutura']['checks'] if c['verificacao'].startswith('Flexão')]
    assert fl and fl[0]['estado'] in (EST.ATENDE, EST.NAO_ATENDE)
    # deslocamento: sem método (a) (P5.5)
    des = r['geotecnia']['deslocamento']
    assert des['metodo_a'] is None and des['delta'] is not None
    json.dumps(rs['fases'], allow_nan=False)
    json.dumps(rs['quadro_fases'], allow_nan=False)
    json.dumps(rs['diagramas'], allow_nan=False)


def test_fase_com_apoios_usa_o_pe_da_envoltoria_das_outras_fases():
    # balanço a 3 m: o pé exigido (7,73 m) fica abaixo do fundo de cálculo da final (6 m, sem
    # sobreescavação) → a fase com apoios usa o pé da envoltória
    bal = dict(nome='balanço', final=False, cota_escavacao=3.0, criterio_coesao='zero',
               gamma_f=1.3)
    p = _proj_moov(15., False, fases_extra=[bal])
    r = VC.analisar_cortina(p, 0)
    fb, ff = r['resumo']['fases']
    assert fb['calculada'] and ff['calculada']
    env = VC.pe_envoltoria_fases(p, 0, s=r['base']['s'])
    assert env is not None and env['fase'] == 'balanço'
    assert env['z_pe'] == pytest.approx(7.734, abs=2e-3)                       # valor do app
    assert env['z_pe'] > VC.z_fundo_fase(p['segments'][0], p['segments'][0]['cortina']['fases'][1])
    assert ff['z_pe'] == pytest.approx(env['z_pe'], abs=1e-9)
    assert fb['z_pe'] == pytest.approx(env['z_pe'], abs=1e-9)
    q = r['resumo']['quadro_fases']
    assert q['Md'] == max(fb['Md'], ff['Md'])
    assert q['governa_M'] == ('final' if ff['Md'] >= fb['Md'] else 'balanço')


def test_fase_com_apoios_pe_acima_do_fundo_cai_no_pe_do_trecho():
    # balanço raso (1 m): o pé exigido fica acima de 6 m → a fase travada usa o pé do trecho como
    # informado (`pe_trecho`), e a fase em balanço é refeita com ele (a estaca é uma só)
    bal = dict(nome='balanço', final=False, cota_escavacao=1.0, criterio_coesao='zero',
               gamma_f=1.3)
    p = _proj_moov(15., False, fases_extra=[bal])
    r = VC.analisar_cortina(p, 0)
    fb, ff = r['resumo']['fases']
    z_tr = VC.pe_trecho(p, 0, s=r['base']['s'])
    assert ff['calculada'] and ff['z_pe'] == pytest.approx(z_tr, abs=1e-9)
    assert fb['z_pe'] == pytest.approx(z_tr, abs=1e-9) and fb['pe_envoltoria']
    assert VC.pe_envoltoria_fases(p, 0, s=r['base']['s']) is None       # desenho = pé do trecho
    assert any('pé do trecho' in h for h in r['geotecnia']['hipoteses'])


def test_sem_fases_e_fases_sem_apoios_inalterados():
    # o caminho sem apoios não passa pelo módulo novo (bit a bit — regressão do 8.37a)
    p = _proj_moov(15., False)
    seg = p['segments'][0]
    seg['cortina'].pop('fases')
    r0 = VC.analisar_cortina(p, 0)
    seg['cortina']['fases'] = [dict(nome='f', final=True, tipo_empuxo='ativo', criterio_coesao=None,
                                    gamma_f=None, apoios=[], cota_escavacao=None,
                                    fracao_coesao=None, verificar_ELS=True)]
    r1 = VC.analisar_cortina(p, 0)
    for k in ('Mk', 'Md', 'Vk', 'Vd', 'ficha', 'z_pe', 'comprimento'):
        assert r1['resumo'][k] == r0['resumo'][k], k
    assert 'apoios' not in r0['base'] or r0['base']['apoios'] is None


def _fase_com(apoios, q=15.):
    seg = _seg_moov(q, False)
    seg['cortina']['fases'][0]['apoios'] = apoios
    r = VC.analisar_cortina(P.validate(_unico(seg)), 0)
    return r, r['resumo']['fases'][0], r['fases'][0]['analise']['base']['apoios']


def _y_no(ap, z):
    elu = ap['elu']
    return elu['y'][min(range(len(elu['z'])), key=lambda k: abs(elu['z'][k] - z))]


def test_estronca_mola_e_tirante_com_pre_carga_no_trecho():
    # estronca K = 2·10⁴ kN/m/m a 3 m: reação = K·s·y (mola) — conferida pela deslocada; valores do app
    r, fe, ap = _fase_com([dict(cota=0., tipo='laje'), dict(cota=3., tipo='estronca', rigidez=2.0e4)])
    re = fe['reacoes'][1]
    assert re['tipo'] == 'estronca' and re['rigida'] is False
    assert re['Rk'] == pytest.approx(2.0e4 * 0.8 * _y_no(ap, 3.), rel=1e-9)
    assert re['Rk'] == pytest.approx(127.29, rel=2e-3)
    assert fe['reacoes'][0]['Rk'] == pytest.approx(15.24, rel=5e-3)
    assert fe['Mk'] == pytest.approx(88.72, rel=2e-3)
    # tirante com pré-carga 50 kN/m na mesma fase em que é instalado: trava com T = P0·s = 40 kN (D-173)
    r, ft, ap = _fase_com([dict(cota=0., tipo='laje'),
                           dict(cota=3., tipo='tirante', rigidez=2.0e4, pre_carga=50.)])
    rt = ft['reacoes'][1]
    assert rt['tipo'] == 'tirante' and rt['pre_carga'] == 50.
    assert rt['Rk'] == pytest.approx(50. * 0.8, rel=1e-6)
    # rígida no mesmo ponto (caso MOOV): reação maior que a da mola
    rig = VC.analisar_cortina(_proj_moov(15., False), 0)['resumo']['fases'][0]
    assert rig['reacoes'][1]['Rk'] / 0.8 == pytest.approx(207.0, rel=2e-3)


def test_laje_com_rigidez_e_aviso_de_laje_tracionada():
    # laje do topo com rigidez axial 5·10⁴ kN/m/m: R = K·s·y; puxada (R < 0) → aviso de tração
    r, f, ap = _fase_com([dict(cota=0., tipo='laje', rigidez=5.0e4), dict(cota=3., tipo='laje')])
    r0 = f['reacoes'][0]
    assert r0['rigida'] is False and r0['rigidez'] == 5.0e4
    assert r0['Rk'] == pytest.approx(5.0e4 * 0.8 * _y_no(ap, 0.), rel=1e-9)
    assert r0['Rk'] == pytest.approx(-5.88, rel=1e-2)
    av = [a for a in r['geotecnia']['avisos'] if a.startswith('Laje em z = 0,00 m tracionada')]
    assert len(av) == 1
    # laje rígida intermediária tracionada (0, 1 e 3 m): aviso também
    r, f, _ = _fase_com([dict(cota=0., tipo='laje'), dict(cota=1., tipo='laje'),
                         dict(cota=3., tipo='laje')])
    assert f['reacoes'][1]['Rk'] == pytest.approx(-55.88, rel=5e-3)
    assert [a for a in r['geotecnia']['avisos'] if a.startswith('Laje em z = 1,00 m tracionada')]


def test_aviso_de_tirante_frouxo():
    # tirante sem pré-carga no topo e outro, com pré-carga grande (600 kN/m), a 1 m: a parede é puxada
    # para o solo no topo → o tirante do topo afrouxa e sai do modelo (item 8.47b; a conta do tirante em `test_cortina_so_tracao_847b.py`)
    # Fase a partir do repouso (etapas=False): na cadeia, cada tirante trava com a sua pré-carga (D-173)
    seg = _seg_moov(15., False)
    seg['cortina']['fases'][0]['apoios'] = [dict(cota=0., tipo='tirante', rigidez=2.0e4, pre_carga=0.),
                                            dict(cota=1., tipo='tirante', rigidez=2.0e4, pre_carga=600.),
                                            dict(cota=3., tipo='laje')]
    r = VC.analisar_cortina(P.validate(_unico(seg)), 0, etapas=False)
    f = r['resumo']['fases'][0]
    assert f['reacoes'][0]['Rk'] == 0. and f['reacoes'][0]['frouxo'] is True
    av = [a for a in r['geotecnia']['avisos'] if a.startswith('Tirante em z = 0,00 m afrouxou')]
    assert len(av) == 1


def test_memoria_gera_com_fase_com_apoios():
    import re
    from estructo.fundacoes.cortinas.motor import memoria as M
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    for proj in (_proj_moov(15., True),
                 _proj_moov(15., False, fases_extra=[dict(nome='balanço', final=False,
                                                          cota_escavacao=3.0)])):
        mem = MC.memoria_trecho_cortina(proj, 0)
        txt = json.dumps(mem['secoes'], ensure_ascii=False)
        assert 'viga sobre molas com apoios' in txt
        # sem referência interna (dúvidas, itens do roteiro) no texto que vai para o PDF
        tx = '\n'.join(M.textos(mem))
        assert not re.search(r"D-\d|docs/|ROADMAP|DUVIDAS", tx), re.search(r"D-\d|docs/|ROADMAP|DUVIDAS", tx)
        assert not re.search(r"\bitem \d{1,2}\.\d|\bhip\. \d|\bitens \d", tx)
        # texto íntegro: sem resto de referência removida e parênteses balanceados (revisão 1)
        for t in M.textos(mem):
            assert '(hipótese da' not in t and '()' not in t and '(8.37' not in t, t
            if any(x in t for x in ('apoio', 'Situações de projeto', 'Mobilização', 'molas')):
                assert t.count('(') == t.count(')'), t


# ============================================================================= revisão 2: rótulos
_PROIBIDOS = ('topo', '(a)', 'máx(a; b)', 'maior dos dois')


def _secao_memoria(mem, titulo):
    return next(s for s in mem['secoes'] if s['titulo'] == titulo)


def _textos_bloco(sec):
    from estructo.fundacoes.cortinas.motor import memoria as M
    return '\n'.join(M.textos(dict(secoes=[sec])))


# test_rotulos_do_deslocamento_na_fase_com_apoios: ficou no MuroCalc (testa a tela Streamlit do app (interface/)).


# test_rotulos_do_deslocamento_sem_fases_inalterados: ficou no MuroCalc (testa a tela Streamlit do app (interface/)).


# test_indicador_da_ficha_na_fase_com_apoios_usa_a_mobilizacao: ficou no MuroCalc (testa a tela Streamlit do app (interface/)).


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
