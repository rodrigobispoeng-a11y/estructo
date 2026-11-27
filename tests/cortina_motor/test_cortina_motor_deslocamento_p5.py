"""Item 8.35 — P5 da especificação `docs/MELHORIAS_CORTINAS.md`: molas de Winkler e status do
deslocamento do topo (D-147; revê D-77, D-99 e D-106; decisão do engenheiro na D-143 q.6).

ORÁCULO 1 — a especificação, seção "Deslocamento T1 (P5)": viga sobre molas com a carga da hipótese
A (T1-A, fenda d'água até z_c), EI = 83 662 kN·m²/estaca:
    nh = 271 kN/m³    → "metros (artefato)";
    nh = 5 000 kN/m³  → ≈ 450 mm;
    nh = 18 000 kN/m³ → ≈ 230 mm;
    método (a) do programa: 204 mm.
  Tolerância da especificação para o deslocamento ("Casos de teste de aceitação"): ORDEM DE GRANDEZA.
  Lida aqui como fator 2 (0,5× a 2× o valor de referência) — não é ajuste do oráculo: é a tolerância
  que a própria especificação dá; o número do app e a diferença ficam registrados na D-147. O método
  (a) é número do programa citado na especificação: ±2 %.

ORÁCULO 2 — a especificação, P5 "Aceitação": "T1 sem k_h informado: mola por φ' = 38°, deslocamento
na ordem de 200 a 250 mm, status 'Não atende (ELS)'". Mesma tolerância (ordem de grandeza: 100 a
500 mm). Limite H/200 = 6,20/200 = 0,031 m = 31 mm; 3 × 31 = 93 mm.

ORÁCULO 3 — cálculos à mão:
  (a) Davisson (1970), kh = 67·su/D (φ' = 0, su = c da camada não drenada): su = 40 kPa, D = 0,60 m
      → kh = 67·40/0,60 = 4 466,67 kN/m³; mola por metro de estaca k = kh·D = 67·su = 2 680 kN/m².
  (b) su = 20 kPa < 25 kPa (argila mole; Terzaghi & Peck, consistência "mole" 12–25 kPa) → argila
      mole, nh = 271 kN/m³ (Davisson & Prakash, 1963), não Davisson.
  (c) φ' = 38° com c' = 50 kPa: compacidade de Meyerhof (1956) 35° ≤ φ' < 40° → média → nh de
      Terzaghi (1955) 6 600 kN/m³ seco ou úmido; 4 400 kN/m³ submerso (a coesão não muda a mola).
  (d) fronteiras do status, limite L: δ = L → Atende; δ = 3·L → Atende com aviso; δ = 3,01·L →
      Não atende (ELS — deslocamento); com "deslocamento não governa", 3,01·L → Atende com aviso.

Entrada do T1: o projeto do engenheiro `tests/dados/t1_melhorias_cortina.json`, com z_fenda_max 'ate_zc'
e origem 'A' FIXADOS no teste — a "hipótese A" da especificação. O arquivo, gravado antes do
8.32/8.34/8.35, abre com os padrões ATUAIS ('ate_H', 'B', 'phi'), sem aviso: decisão do engenheiro
(2026-10-28 02:39Z, D-147 e D-151: "os projetos anteriores foram apenas testes"; até o 8.35 as duas
primeiras chaves migravam para 'ate_zc'/'A'). Os testes fixam as chaves explicitamente.
"""
import copy
import json
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V

ARQ = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'
ESPEC = .02


def _raw():
    return json.loads(ARQ.read_text(encoding='utf-8'))


def _t1(soil=None, **crit):
    p = copy.deepcopy(_raw())
    p['segments'][0]['criteria']['cortina'].update(
        dict(dict(z_fenda_max='ate_zc', origem_Mk_Vk='A', mola_coesivo='phi'), **crit))
    if soil:
        p['segments'][0]['soil'].update(soil)
    return P.validate(p)


def _desl(p):
    b = V.calcular_base(p, 0)
    return DS.deslocamento_trecho(p['segments'][0], ficha=b['ficha'], s=b['s'])


def _mm(x):
    return x * 1000.


# ----------------------------------------------------------------------------- oráculo 3: molas à mão
def test_davisson_kh_67_su_sobre_D_a_mao():
    d = DS.mola_solo(0., c=40., D=.60)
    assert d['kh'] == pytest.approx(67 * 40 / .60, rel=1e-12)          # 4 466,67 kN/m³
    assert d['kh'] == pytest.approx(4466.67, abs=.01)
    assert d['k'] == pytest.approx(2680., rel=1e-12)                    # k = kh·D = 67·su
    assert d['nh'] is None and d['origem'] == 'correlacao' and d['classe'] == 'nao_drenado'
    assert 'Davisson' in d['fonte']


def test_su_abaixo_de_25_kpa_e_argila_mole():
    d = DS.mola_solo(0., c=20., D=.60)
    assert d['nh'] == 271. and d['k'] is None and d['classe'] == 'argila_mole'
    assert 'su < 25' in d['motivo']
    # su = 25 exatamente não é "< 25": Davisson
    assert DS.mola_solo(0., c=25., D=.60)['k'] == pytest.approx(67 * 25.)


def test_phi_positivo_com_coesao_usa_terzaghi_meyerhof():
    seco = DS.mola_solo(38., c=50., D=.60)
    sub = DS.mola_solo(38., c=50., submerso=True, D=.60)
    assert seco['nh'] == 6600. and sub['nh'] == 4400.
    assert seco['classe'] == 'media' and not seco['coesivo']
    # sem coesão: o mesmo
    assert DS.mola_solo(38., c=0., D=.60)['nh'] == 6600.


def test_argila_mole_so_por_escolha_explicita():
    d = DS.mola_solo(26., c=10., D=.60, argila_mole=True)
    assert d['nh'] == 271. and d['classe'] == 'argila_mole' and d['coesivo']
    assert 'escolha' in d['motivo']
    assert DS.mola_solo(26., c=10., D=.60)['nh'] == 2200.          # sem a escolha: fofa (φ' < 35°)


def test_regra_antiga_argila_mole_para_c_positivo():
    """Regra antiga, só por escolha em Critérios (`mola_coesivo` 'argila_mole'): nh 271 em toda camada com c' > 0."""
    d = DS.mola_solo(38., c=50., D=.60, regra='argila_mole')
    assert d['nh'] == 271. and d['coesivo']
    assert DS.mola_solo(38., c=0., D=.60, regra='argila_mole')['nh'] == 6600.


def test_nh_e_kh_informados_tem_prioridade():
    d = DS.mola_solo(38., c=50., D=.60, nh=12000.)
    assert d['nh'] == 12000. and d['origem'] == 'informado'
    d = DS.mola_solo(0., c=40., D=.60, kh=5000.)
    assert d['k'] == pytest.approx(5000. * .60) and d['kh'] == 5000. and d['origem'] == 'informado'
    # informado vence também a escolha de argila mole e a regra antiga
    assert DS.mola_solo(20., c=5., D=.6, nh=900., argila_mole=True, regra='argila_mole')['nh'] == 900.
    with pytest.raises(ValueError):
        DS.mola_solo(30., D=.6, nh=1000., kh=1000.)


# ----------------------------------------------------------------------------- oráculo 3(d): status
@pytest.mark.parametrize('fator, estado, aviso', [
    (0.5, EST.ATENDE, False),
    (1.0, EST.ATENDE, False),
    (1.0001, EST.ATENDE, True),
    (3.0, EST.ATENDE, True),
    (3.01, EST.NAO_ATENDE, False),
    (10., EST.NAO_ATENDE, False),
])
def test_fronteiras_do_status(fator, estado, aviso):
    lim = 6.20 / 200.                                           # 31 mm (T1)
    s = DS.status_deslocamento(fator * lim, lim)
    assert (s['estado'], s['aviso']) == (estado, aviso)
    assert s['nao_governa_aplicado'] is False


def test_nao_governa_rebaixa_para_aviso():
    lim = .031
    s = DS.status_deslocamento(3.01 * lim, lim, nao_governa=True)
    assert s['estado'] == EST.ATENDE and s['aviso'] and s['nao_governa_aplicado']
    # abaixo de 3× a chave não muda nada
    s = DS.status_deslocamento(2. * lim, lim, nao_governa=True)
    assert s['estado'] == EST.ATENDE and s['aviso'] and not s['nao_governa_aplicado']


def test_ponto_de_extensao_fases_com_apoios():
    """P5.5: em fase com apoios (P2, 8.37b) o método (a) não se aplica — só o ponto de extensão."""
    assert DS.metodo_a_aplicavel(None) and DS.metodo_a_aplicavel([])
    assert not DS.metodo_a_aplicavel([dict(tipo='laje', cota=0.)])


# ----------------------------------------------------------------------------- oráculo 1: T1, nh informado
@pytest.fixture(scope='module')
def t1_nh():
    return {nh: _desl(_t1(soil=dict(nh=nh))) for nh in (271., 5000., 18000.)}


def test_t1_ei_e_metodo_a(t1_nh):
    r = t1_nh[18000.]
    assert r['EI'] == pytest.approx(83662., rel=ESPEC)
    assert _mm(r['metodo_a']['delta']) == pytest.approx(204., rel=ESPEC)


def test_t1_nh_271_da_metros(t1_nh):
    assert _mm(t1_nh[271.]['metodo_b']['delta']) > 1000.          # "metros (artefato)"


@pytest.mark.parametrize('nh, ref', [(5000., 450.), (18000., 230.)])
def test_t1_nh_ordem_de_grandeza(t1_nh, nh, ref):
    db = _mm(t1_nh[nh]['metodo_b']['delta'])
    assert ref / 2 <= db <= ref * 2                                # ordem de grandeza (especificação)


def test_t1_nh_informado_aparece_na_memoria(t1_nh):
    r = t1_nh[5000.]
    assert all(m['origem'] == 'informado' and m['nh'] == 5000. for m in r['metodo_b']['molas'])
    mem = ' '.join(r['checks'][0]['memoria'])
    assert 'informado' in mem and '5 000' in mem.replace('5000', '5 000')


def test_t1_registro_do_app_nh(t1_nh):
    """Regressão (valores do app no 8.35, não oráculo): nh 271/5 000/18 000 → 3 547/332/199 mm."""
    # item 8.37b rev. 1 (D-153): pressões iniciais abaixo do fundo — antes 3 546,7 / 332,0 / 199,3 mm
    assert _mm(t1_nh[271.]['metodo_b']['delta']) == pytest.approx(3548.3, abs=1.)
    assert _mm(t1_nh[5000.]['metodo_b']['delta']) == pytest.approx(334.6, abs=1.)
    assert _mm(t1_nh[18000.]['metodo_b']['delta']) == pytest.approx(201.7, abs=1.)


# ----------------------------------------------------------------------------- oráculo 2: T1 sem kh
@pytest.fixture(scope='module')
def t1_phi():
    return _desl(_t1())


def test_t1_mola_por_phi_e_nao_atende(t1_phi):
    r = t1_phi
    molas = r['metodo_b']['molas']
    assert molas and all(m['nh'] == 6600. and m['origem'] == 'correlacao' for m in molas)
    assert 100. <= _mm(r['delta']) <= 500.                          # ordem de 200 a 250 mm
    assert _mm(r['limite']) == pytest.approx(31., abs=1e-9)
    assert r['delta'] > 3 * r['limite']                             # > 93 mm
    assert r['estado'] == EST.NAO_ATENDE and r['checks'][0]['estado'] == EST.NAO_ATENDE
    assert 'Não atende (ELS — deslocamento)' in r['checks'][0]['detalhe']
    assert not r['divergem']
    # registro do app (não oráculo); antes do 8.37b rev. 1 (D-153): 287,3 mm
    assert _mm(r['delta']) == pytest.approx(289.9, abs=1.)


def test_t1_divergencia_com_nh_271(t1_nh):
    r = t1_nh[271.]
    assert r['metodo_b']['delta'] / r['metodo_a']['delta'] > 5
    assert r['divergem'] and DS.AVISO_DIVERGENCIA in r['avisos']
    assert not t1_nh[18000.]['divergem']


def test_t1_nao_governa(t1_phi):
    r = _desl(_t1(deslocamento_nao_governa=True))
    assert r['delta'] == pytest.approx(t1_phi['delta'], rel=1e-12)
    assert r['estado'] == EST.ATENDE and r['aviso'] and r['checks'][0]['aviso']
    mem = ' '.join(r['checks'][0]['memoria'])
    assert 'não governa' in mem and 'decisão do engenheiro' in mem


def test_t1_arquivo_salvo_recebe_mola_por_phi():
    """Arquivo salvo antes do 8.35 (sem as chaves): recebe o padrão 'phi', sem aviso (decisão do
    engenheiro, 2026-10-28 02:39Z — os projetos anteriores eram testes; D-147, D-151) e o status novo.
    Oráculo 2 (especificação, hipótese A): mola por φ' 38°, δ na ordem de 200 a 250 mm (100 a 500 mm),
    Não atende (ELS). A hipótese A ('ate_zc', origem 'A') é fixada aqui; `mola_coesivo` e
    `deslocamento_nao_governa` continuam ausentes (recebem o padrão)."""
    p = P.validate(copy.deepcopy(_raw()))
    cc = p['segments'][0]['criteria']['cortina']
    assert cc['mola_coesivo'] == 'phi' and cc['deslocamento_nao_governa'] is False
    q = copy.deepcopy(_raw())
    q['segments'][0]['criteria']['cortina'].update(z_fenda_max='ate_zc', origem_Mk_Vk='A')
    p = P.validate(q)
    assert p['segments'][0]['criteria']['cortina']['mola_coesivo'] == 'phi'
    r = _desl(p)
    assert all(m['nh'] == 6600. and m['origem'] == 'correlacao' for m in r['metodo_b']['molas'])
    assert 100. <= _mm(r['delta']) <= 500. and _mm(r['delta']) == pytest.approx(289.9, abs=1.)  # antes 287,3
    assert r['estado'] == EST.NAO_ATENDE and not r['divergem']
    # sem aviso da migração (nem nota de argila mole na memória e nos avisos)
    txt = ' '.join(r['avisos'] + r['checks'][0]['memoria'])
    assert 'tratada como argila mole' not in txt and DS.AVISO_COESIVO not in r['avisos']
    assert 'arquivo' not in txt.lower()


def test_bloco_novo_recebe_padroes_novos():
    cc = P.new_criteria_cortina()
    assert cc['mola_coesivo'] == 'phi' and cc['deslocamento_nao_governa'] is False


# ----------------------------------------------------------------------------- validação do modelo
def test_validacao_nh_kh_por_camada():
    p = _t1(soil=dict(nh=8000.))
    assert p['segments'][0]['soil']['nh'] == 8000.
    for soil in (dict(nh=-1.), dict(kh=0.), dict(nh=1000., kh=1000.), dict(argila_mole='sim')):
        with pytest.raises(ValueError):
            _t1(soil=soil)
    q = copy.deepcopy(_raw())
    q['segments'][0]['soil']['layers'] = [
        dict(thickness=2., gamma=21., phi=38., c=50., kh=9000.),
        dict(thickness=1., gamma=21., phi=38., c=50., nh=1000., kh=2.)]
    with pytest.raises(ValueError):
        P.validate(q)
    q['segments'][0]['soil']['layers'][1].pop('kh')
    P.validate(q)


def test_camada_com_kh_informado_no_winkler():
    """Camadas (a última vai até o pé): kh informado na 2ª camada → k = kh·D constante, origem
    informado; a 1ª camada fica acima do fundo (sem mola)."""
    q = copy.deepcopy(_raw())
    q['segments'][0]['criteria']['cortina'].update(z_fenda_max='ate_zc', origem_Mk_Vk='A', mola_coesivo='phi')
    q['segments'][0]['soil']['layers'] = [
        dict(thickness=2., gamma=21., phi=38., c=50.),
        dict(thickness=1., gamma=21., phi=38., c=50., kh=20000.)]
    r = _desl(P.validate(q))
    molas = r['metodo_b']['molas']
    assert molas and all(m['origem'] == 'informado' and m['k'] == pytest.approx(20000. * .60) for m in molas)


# ----------------------------------------------------------------------------- pré-dimensionamento
def test_predim_deslocamento_fora_da_busca_e_sugestao(monkeypatch):
    """Regra do 8.35 (D-147), mantida como caminho de REVERSÃO do 8.36a (`DESLOCAMENTO_NA_BUSCA`
    False): o deslocamento não entra no critério da busca; a reverificação final o calcula e, com
    δ > 3·limite, a sugestão sai "Não atende" com a falha e o texto do que fazer. Desde o 8.36a (D-152,
    opção (a), decidido pelo engenheiro em 2026-10-28) o padrão é o deslocamento NA busca — testado em
    `test_cortina_predim_deslocamento`. Cenário do test_cortina_predim 'espacada_concreto_projetado'
    (areia φ' 30°, ESPACADA s 1,0 com concreto projetado, critérios anteriores ao 8.29, origem A):
    D/s/armadura iguais com e sem "não governa"."""
    from estructo.fundacoes.cortinas.motor.cortina import predimensionamento as PD
    monkeypatch.setattr(PD, 'DESLOCAMENTO_NA_BUSCA', False)

    def proj(ng):
        p = P.example()
        seg = p['segments'][0]
        seg['typology'] = 'CORTINA'
        seg['criteria']['cortina'] = dict(P.new_criteria_cortina_anterior(), origem_Mk_Vk='A',
                                          sobreescavacao=False, deslocamento_nao_governa=ng)
        seg['cortina'].update(tipo='ESPACADA', s=1.0, H=3.)
        seg['cortina']['vedacao'].update(tipo='concreto_projetado')
        seg['soil']['q'] = 0.
        return P.validate(p)
    r = PD.predimensionar(proj(False)['segments'][0])
    r_ng = PD.predimensionar(proj(True)['segments'][0])
    assert r['cortina'] == r_ng['cortina'] and r['encontrou']             # busca inalterada
    des = r['resumo']['deslocamento']
    lim = 3. / 200.
    assert des > 3 * lim
    assert r['estado'] == EST.NAO_ATENDE and any(DS.VERIFICACAO in f for f in r['falhas'])
    assert any('Deslocamento do topo acima de 3' in s for s in r['sugestoes'])
    assert r_ng['estado'] == EST.ATENDE
