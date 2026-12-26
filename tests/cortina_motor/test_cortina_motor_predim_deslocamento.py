"""Item 8.36a — o deslocamento do topo entra na busca do pré-dimensionamento da cortina (D-152,
dúvida 2, opção (a) — decidido pelo engenheiro (Rodrigo) em 2026-10-28).

Regra: a busca (D, s, armadura) só aceita candidatos com δ ≤ 3 × o limite (o "Não atende (ELS —
deslocamento)" do 8.35, D-147), a menos que `deslocamento_nao_governa` esteja ligado — aí o
deslocamento não restringe a busca. δ NÃO é monótono em s nem em D (contraexemplos do revisor,
D-152): a busca varre, para cada D, os s que atendem aos demais checks, do maior para o menor, e não
descarta D nenhum por suposição de monotonia. Sem solução, a mensagem diz a verdade: "nenhum
D/s/armadura avaliado atende ao deslocamento" só se TODOS os (D, s) avaliados passam de 3·limite;
senão "nenhum candidato avaliado atende".

ORÁCULOS (independentes da busca):
  1. PROPRIEDADE — a sugestão aplicada e reverificada com as funções PÚBLICAS do item 8.17
     (`deslocamento.deslocamento_trecho` com o s informado e `deslocamento_projeto` com o s real da
     geometria, 8.2) tem δ ≤ 3·limite. Cenários: os 8 do `test_cortina_predim` sem "não governa",
     argila φ' = 0 (mola de Davisson, kh = 67·su/D) e solo em camadas com nh informado.
  2. VALORES REGISTRADOS antes deste item (D-147 e D-152, calculados pelo 8.17 com oráculos próprios
     no `test_cortina_deslocamento*`): T2 do `example()` em CORTINA, D 0,50 — s 0,60: δ = 42,2 mm;
     s 0,65: δ = 45,2 mm; limite 15,0 mm → 3·limite = 45,0 mm. A ELU/ELS-W admite 0,65 desde o 8.36
     (D-152). Com o comprimento do trecho (L 6 m) o δ é calculado no s REAL: s informado 0,65 →
     s real 0,60 → δ 42,2 mm ≤ 45,0 — a sugestão é D 0,50, s 0,65 (real 0,60), 7 Ø20, e o mesmo bloco
     sai com "não governa". Os 45,2 mm do 8.36 vinham do s informado (artefato).
     ITEM 8.37b, REVISÃO 1 (D-153, decidido pelo engenheiro em 2026-10-28): o método (b) passou a
     carregar abaixo do fundo com as pressões iniciais dos dois lados → valores do app (regressão,
     não oráculo de livro) refeitos: D 0,50 passa de 3·limite em todos os s (s 0,65/0,60 real: 51,9
     mm; s 0,55: 47,8 mm), D 0,60 s 0,70: 45,2 mm; a sugestão passa a D 0,70, s 0,85 (s real 6/8 =
     0,75 m), 13 Ø12,5, δ real 44,9 mm ≤ 45,0 (s informado: 49,5 mm). "Não governa" mantém o bloco
     antigo (D 0,50, s 0,65, 7 Ø20).
  3. SEM SOLUÇÃO — VARREDURA COMPLETA de todos os (D, s) das listas da busca (`diametros_processo`
     × `_faixa_s`) com a função pública do 8.17: todo par com δ ≤ 3·limite reprova outro check; e,
     quando a mensagem afirma "nenhum D/s/armadura avaliado atende ao deslocamento", todos os pares
     avaliados (as tentativas) têm δ > 3·limite pela função pública.
  4. CONTRAEXEMPLO DA MONOTONIA (revisor, rodada 1): T1 do engenheiro com desloc_limite = 0,38/3/6,2
     (3·limite = 380 mm). Em D 1,20: s 1,25 → δ 380,8 mm (recusado), s 1,30 → 378,9 mm (atende a
     tudo). A versão anterior descartava o D pelo menor s e devolvia "sem solução"; agora, sem o
     comprimento do trecho: D 1,20, s 1,30. COM o comprimento do arquivo (L = 10 m) todo s de 1,25 a
     1,40 tem s REAL = 10/8 = 1,25 m (D-82) e δ real = 380,8 mm > 380: "sem solução" é a resposta
     certa — por isso δ usa o s real quando L é dado (δ não é monótono em s: o s informado ≥ s real
     não é a favor da segurança no deslocamento, ao contrário dos esforços, D-118).
"""
import copy
import json
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import predimensionamento as PD
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC

import test_cortina_motor_predim as TP

RUINS = (EST.NAO_ATENDE, EST.NAO_VERIFICADO)
ARQ_T1 = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'
DELTA_S060 = 42.2e-3      # m, D-147 (T2, D 0,50, s 0,60) — até o 8.37b (histórico)
DELTA_S065 = 45.2e-3      # m, D-152 dúvida 2 (T2, D 0,50, s 0,65) — até o 8.37b (histórico)
# item 8.37b rev. 1 (D-153): T2 com a nova sugestão D 0,70, s 0,85 (regressão do app)
DELTA_D070_REAL = 44.94e-3     # m, s real 0,75
DELTA_D070_INF = 49.55e-3      # m, s informado 0,85
LIM3_T2 = 45.0e-3         # m, 3 × limite do T2 (15,0 mm, D-147) = 45,0 mm
LIM_CONTRA = .38 / 3 / 6.2   # desloc_limite do contraexemplo: 3·limite·H = 0,38 m (H = 6,20 m)
FRASE_FORTE = 'nenhum D/s/armadura avaliado na busca atende ao deslocamento'
FRASE_FRACA = 'nenhum candidato avaliado atende a todos os checks'


def _t2(**cc):
    p = P.example()
    p['segments'][1]['criteria']['cortina'].update(cc)
    return P.validate(p)


def _troca_t2(**cc):
    p = _t2(**cc)
    seg = p['segments'][1]
    msgs = S.trocar_tipologia(seg, 'CORTINA', comprimento=P.comprimento_trecho(p, 1))
    return P.validate(p), msgs


def _t1(**cc):
    raw = json.loads(ARQ_T1.read_text(encoding='utf-8'))
    raw['segments'][0]['criteria']['cortina'].update(cc)
    return P.validate(raw)


def _delta(seg, s=None, L=None):
    """δ pela função pública do 8.17 (s informado; `s` dado = s de cálculo; com L, o s REAL
    L/n_vãos da geometria, D-82 — o que a análise do projeto usa)."""
    if L is not None:
        s = G.distribuir(L, seg['cortina']['s'], seg['cortina']['tipo'])['s']
    return DS.deslocamento_trecho(seg, ficha=FI.ficha_trecho(seg, s=s), s=s)


def _acima(d):
    return d['delta'] is not None and d['delta'] > DS.FATOR_NAO_ATENDE * d['limite'] * (1 + 1e-9)


def _varredura(seg0, L):
    """Todos os (D, s) das listas da busca (sem SECANTE) com δ pela função pública do 8.17."""
    c0 = seg0['cortina']
    assert c0['tipo'] != 'SECANTE'
    out = []
    for D in PD.diametros_processo(c0['processo']):
        Dp = PD._dp_sugerido(c0, D)
        lista, _ = PD._faixa_s(seg0, D, Dp, PD.opcoes_padrao(), L=L)
        for s in lista:
            cand = PD.validar_trecho(PD._candidato(seg0, D, s, Dp), L)
            out.append((D, s, Dp, _delta(cand, L=L)))
    return out


def _confere_sem_solucao(seg0, L, r):
    """Oráculo 3: varredura completa (δ público); par com δ ≤ 3·limite tem de reprovar outro check;
    a frase forte só com todas as tentativas acima de 3·limite."""
    assert not r['encontrou']
    for D, s, Dp, d in _varredura(seg0, L):
        if not _acima(d):
            assert not PD._avaliar(seg0, D, s, Dp, L=L)['ok'], (D, s, d['delta'])
    txt = ' '.join(r['sugestoes'])
    if FRASE_FORTE in txt:
        c0 = seg0['cortina']
        for t in r['tentativas']:
            if t['s'] is None:
                continue
            Dp = PD._dp_sugerido(c0, t['D'])
            d = _delta(PD.validar_trecho(PD._candidato(seg0, t['D'], t['s'], Dp), L), L=L)
            assert _acima(d), (t['D'], t['s'], d['delta'])
    return txt


# ----------------------------------------------------------------------------- T2 do example()
@pytest.fixture(scope='module')
def troca_t2():
    return _troca_t2()


def test_troca_t2_sem_flag_sugere_delta_ate_3x_e_atende_tudo(troca_t2):
    """Sem flag: D 0,50, s 0,65 (s REAL = 6/10 = 0,60 m com L = 6 m, D-82) e δ real 42,2 mm ≤ 45,0
    (valor da D-147 para s 0,60) — o mesmo bloco do 8.36; os 45,2 mm do 8.36 eram a reverificação
    do pré-dimensionamento com o s INFORMADO 0,65, não o que a análise do projeto calcula."""
    p, msgs = troca_t2
    assert msgs and 'pré-dimensionamento da cortina aplicado' in msgs[0]
    assert 'Ainda não atende' not in msgs[0]
    c = p['segments'][1]['cortina']
    r = VC.analisar_cortina(p, 1)
    cks = r['geotecnia']['checks'] + r['estrutura']['checks']
    falhas = [k['verificacao'] for k in cks if k['estado'] in RUINS]
    assert not falhas, falhas
    L = P.comprimento_trecho(p, 1)
    assert L == pytest.approx(6.)
    assert (c['D'], c['s']) == (.70, .85)                                  # 8.37b rev. 1 (D-153)
    assert G.distribuir(L, c['s'], 'ESPACADA')['s'] == pytest.approx(.75)
    # oráculo 1: δ pela função pública com o s real (= deslocamento_projeto) ≤ 3·limite
    dr = DS.deslocamento_projeto(p, 1)
    assert not _acima(dr)
    # oráculo 2: valores registrados na D-147/D-152 (±2 %): s 0,60 → 42,2; s 0,65 → 45,2 mm
    assert dr['limite'] * DS.FATOR_NAO_ATENDE == pytest.approx(LIM3_T2, rel=.02)
    assert dr['delta'] == pytest.approx(DELTA_D070_REAL, rel=.02)
    assert _delta(p['segments'][1])['delta'] == pytest.approx(DELTA_D070_INF, rel=.02)   # s informado
    # regressão do app (8.37b rev. 1): 13 Ø12,5 (até o 8.37b: 7 Ø20 em D 0,50)
    assert (c['armadura']['n'], c['armadura']['diameter']) == (13, 12.5)


def test_troca_t2_s_seguinte_reprova(troca_t2):
    """O s seguinte (0,90; s real 6/7 = 0,857 m) reprova em algum check — conferido pela análise
    do projeto, sem supor monotonia (8.37b rev. 1: a sugestão passou a D 0,70, s 0,85)."""
    p, _ = troca_t2
    q = copy.deepcopy(p)
    q['segments'][1]['cortina']['s'] = .90
    q = P.validate(q)
    r = VC.analisar_cortina(q, 1)
    cks = r['geotecnia']['checks'] + r['estrutura']['checks']
    assert any(k['estado'] in RUINS for k in cks)


def test_troca_t2_com_nao_governa_mesmo_bloco():
    """Com "deslocamento não governa" o deslocamento não restringe: no T2 o resultado é o mesmo (o
    δ real já atende) e o check fica Atende com aviso."""
    p, msgs = _troca_t2(deslocamento_nao_governa=True)
    c = p['segments'][1]['cortina']
    assert (c['D'], c['s']) == (.50, .65)
    assert (c['armadura']['n'], c['armadura']['diameter']) == (7, 20.)
    assert 'Ainda não atende' not in msgs[0]


def test_nao_governa_ignora_o_deslocamento_na_busca():
    """Limite apertado (H/1000): sem flag não há solução; com "não governa" a busca acha a mesma
    solução da busca sem o deslocamento (constante desligada)."""
    p, _ = _troca_t2(desloc_limite=1 / 1000)
    assert P.cortina_de_fabrica(p['segments'][1]['cortina'])           # sem solução: não aplicou
    p_ng, _ = _troca_t2(desloc_limite=1 / 1000, deslocamento_nao_governa=True)
    c = p_ng['segments'][1]['cortina']
    assert not P.cortina_de_fabrica(c)
    assert (c['D'], c['s'], c['armadura']['n']) == (.50, .65, 7)


def test_ponto_unico_de_reversao(monkeypatch):
    """`DESLOCAMENTO_NA_BUSCA` False = regra do 8.35/8.36 (deslocamento fora da busca): com o limite
    apertado a troca aplica e a mensagem diz a verdade — a falha fica FORA do critério da busca."""
    monkeypatch.setattr(PD, 'DESLOCAMENTO_NA_BUSCA', False)
    p, msgs = _troca_t2(desloc_limite=1 / 1000)
    c = p['segments'][1]['cortina']
    assert (c['D'], c['s']) == (.50, .65)
    assert 'Ainda não atende' in msgs[0]
    assert 'fora do critério da busca' in msgs[0]
    assert 'que D, s e armadura não resolvem' not in msgs[0]


def test_historico_registra_o_deslocamento_na_busca():
    p = _t2()
    seg = copy.deepcopy(p['segments'][1])
    S.trocar_tipologia(seg, 'CORTINA', predimensionar_cortina=False)
    r = PD.predimensionar(seg, comprimento=P.comprimento_trecho(p, 1))
    assert r['encontrou'] and r['atende'] and r['deslocamento_na_busca']
    assert any('deslocamento' in h.lower() and 'D-152' in h for h in r['historico'])
    com_d = [t for t in r['tentativas'] if t.get('delta') is not None]
    assert com_d and com_d[-1]['ok'] and (com_d[-1]['D'], com_d[-1]['s']) == (.70, .85)
    assert com_d[-1]['delta'] == pytest.approx(DELTA_D070_REAL, rel=.02)    # s real 0,75 (8.37b rev. 1)
    # D 0,50 recusado pelo deslocamento (> 3·limite) em todos os s avaliados
    assert all(not t['ok'] and t['delta'] > LIM3_T2 for t in com_d if t['D'] == .50)


def test_opcao_deslocamento_desligada_nao_estima_nem_restringe():
    """opcoes['deslocamento'] False: δ não é estimado na busca nem na reverificação — o histórico diz
    isso (não "só na reverificação final")."""
    p = _t2(desloc_limite=1 / 1000)
    seg = copy.deepcopy(p['segments'][1])
    S.trocar_tipologia(seg, 'CORTINA', predimensionar_cortina=False)
    L = P.comprimento_trecho(p, 1)
    r = PD.predimensionar(seg, dict(deslocamento=False), comprimento=L)
    assert not r['deslocamento_na_busca']
    h = ' '.join(r['historico'])
    assert 'NÃO estimado' in h and 'fora da reverificação final' in h
    assert 'só na reverificação final' not in h
    assert r['resumo']['deslocamento'] is None
    assert not any(k['origem'] == 'deslocamento' for k in r['checks'])
    assert all(t.get('delta') is None for t in r['tentativas'])
    assert r['encontrou'] and (r['resumo']['D'], r['resumo']['s']) == (.50, .65)


# ----------------------------------------------------------------------------- contraexemplo
def test_contraexemplo_monotonia_t1_acha_D_120_s_130():
    """Oráculo 4: δ cai com s em D 1,20 do T1 (380,8 → 378,9 mm, valores do revisor ±2 %, s
    informado); com 3·limite = 380 mm a busca (sem o comprimento) tem de achar D 1,20, s 1,30."""
    p = _t1(desloc_limite=LIM_CONTRA)
    seg0 = PD.validar_trecho(p['segments'][0])
    d125 = _delta(PD.validar_trecho(PD._candidato(seg0, 1.2, 1.25)))
    d130 = _delta(PD.validar_trecho(PD._candidato(seg0, 1.2, 1.30)))
    assert DS.FATOR_NAO_ATENDE * d125['limite'] == pytest.approx(.380, rel=1e-9)
    assert d125['delta'] == pytest.approx(.3808, rel=.02) and _acima(d125)
    assert d130['delta'] == pytest.approx(.3789, rel=.02) and not _acima(d130)
    r = PD.predimensionar(seg0)
    assert r['encontrou'] and r['atende']
    assert (r['resumo']['D'], r['resumo']['s']) == (1.2, 1.3)
    q = PD.aplicar_sugestao(p, 0, r)
    assert not _acima(_delta(q['segments'][0]))


def test_contraexemplo_com_comprimento_usa_o_s_real():
    """Mesmo caso com o comprimento do arquivo (L = 10 m): s 1,25 a 1,40 → n_vãos = teto(10/s) = 8,
    s real = 10/8 = 1,25 m (D-82) → δ real = 380,8 mm > 380 em todos: sem solução, e a análise do
    projeto (s real) concordaria. A varredura completa (oráculo 3) confirma a mensagem."""
    p = _t1(desloc_limite=LIM_CONTRA)
    L = P.comprimento_trecho(p, 0)
    assert L == pytest.approx(10.)
    for s in (1.25, 1.30, 1.35, 1.40):
        assert G.distribuir(L, s, 'ESPACADA')['s'] == pytest.approx(1.25)
    seg0 = PD.validar_trecho(p['segments'][0], L)
    d130 = _delta(PD.validar_trecho(PD._candidato(seg0, 1.2, 1.30), L), L=L)
    assert d130['delta'] == pytest.approx(.3808, rel=.02) and _acima(d130)
    r = PD.predimensionar_trecho(p, 0)
    txt = _confere_sem_solucao(seg0, L, r)
    assert FRASE_FORTE in txt or FRASE_FRACA in txt


# ----------------------------------------------------------------------------- sem solução
def test_sem_solucao_por_deslocamento_mensagem_verdadeira():
    """Limite apertado (H/1000): nenhum D da lista atende — a troca mantém os padrões e a mensagem é
    verdadeira (oráculo 3 por varredura completa)."""
    p = _t2(desloc_limite=1 / 1000)
    seg = p['segments'][1]
    antes = copy.deepcopy(seg['cortina'])
    L = P.comprimento_trecho(p, 1)
    msgs = S.trocar_tipologia(seg, 'CORTINA', comprimento=L)
    m = msgs[0]
    assert seg['cortina'] == antes                     # sem solução: padrões mantidos (D-111)
    assert 'não achou D, s e armadura' in m
    assert FRASE_FORTE in m or FRASE_FRACA in m
    assert 'tirante/estronca' in m and 'deslocamento não governa' in m
    assert 'que D, s e armadura não resolvem' not in m
    seg0 = PD.validar_trecho(seg, L)
    r = PD.predimensionar(seg0, comprimento=L)
    _confere_sem_solucao(seg0, L, r)


def test_t1_do_engenheiro_sem_solucao_com_mensagem_verdadeira():
    p = _t1()
    L = P.comprimento_trecho(p, 0)
    r = PD.predimensionar_trecho(p, 0)
    assert any(k['origem'] == 'deslocamento' and k['estado'] == EST.NAO_ATENDE for k in r['checks'])
    seg0 = PD.validar_trecho(p['segments'][0], L)
    txt = _confere_sem_solucao(seg0, L, r)
    assert FRASE_FORTE in txt or FRASE_FRACA in txt
    assert 'tirante/estronca' in txt and 'deslocamento não governa' in txt
    # com "não governa" o deslocamento não restringe: a busca acha solução
    r2 = PD.predimensionar_trecho(_t1(deslocamento_nao_governa=True), 0)
    assert r2['encontrou']


# ----------------------------------------------------------------------------- propriedade
def _solo(layers, cc):
    def f(p):
        s = p['segments'][0]
        s['soil']['delta'] = 0.          # δ (atrito solo-muro) ≤ φ' da camada: argila φ' = 0
        s['soil']['layers'] = layers
        s['criteria']['cortina'].update(cc)
    return f


ARGILA = [dict(thickness=3., gamma=18., phi=0., c=60.)]                    # su 60 ≥ 25: Davisson
CAMADAS_NH = [dict(thickness=2., gamma=18., phi=30., c=0.),
              dict(thickness=1., gamma=19., phi=34., c=0., nh=8000.)]
# areia sobre argila: abaixo do fundo vale a última camada (argila φ' = 0 → Davisson)
CAMADAS_AREIA_ARGILA = [dict(thickness=2., gamma=18., phi=30., c=0.),
                        dict(thickness=1., gamma=18., phi=0., c=60.)]
EXTRAS = {
    'argila_davisson_justaposta': (dict(tipo='JUSTAPOSTA'), _solo(ARGILA, dict(coesao_ativo=True))),
    'argila_davisson_espacada': (dict(tipo='ESPACADA', s=1.0, vao_livre_sem_vedacao=.40),
                                 _solo(ARGILA, dict(coesao_ativo=True))),
    'camadas_nh_justaposta': (dict(tipo='JUSTAPOSTA'), _solo(CAMADAS_NH, {})),
    'camadas_nh_secante': (dict(tipo='SECANTE', s=.45), _solo(CAMADAS_NH, {})),
    'camadas_areia_argila_espacada': (dict(tipo='ESPACADA', s=1.0, vao_livre_sem_vedacao=.40),
                                      _solo(CAMADAS_AREIA_ARGILA, dict(coesao_ativo=True))),
}
CENARIOS = {**{k: (v, None) for k, v in TP.CASOS.items()}, **EXTRAS}


@pytest.mark.parametrize('nome', sorted(CENARIOS))
def test_propriedade_cenarios_sem_flag(nome):
    """Cenários do `test_cortina_predim` + argila (Davisson) + camadas com nh informado, SEM "não
    governa": sugestão com δ ≤ 3·limite (função pública), ou sem solução com a mensagem verdadeira."""
    kw, ajuste = CENARIOS[nome]
    p = TP._projeto(**kw)
    p['segments'][0]['criteria']['cortina']['deslocamento_nao_governa'] = False
    if ajuste is not None:
        ajuste(p)
    p = P.validate(p)
    seg = p['segments'][0]
    r = PD.predimensionar(seg)
    if 'argila' in nome:
        molas = _delta(seg)['metodo_b']['molas']
        assert any('Davisson' in str(m.get('fonte', '')) for m in molas), molas
    if 'nh' in nome:
        molas = _delta(seg)['metodo_b']['molas']
        assert any(m.get('origem') == 'informado' for m in molas), molas
    if r['encontrou']:
        q = PD.aplicar_sugestao(p, 0, r)
        d = _delta(q['segments'][0])
        assert not _acima(d), (nome, d['delta'])
        assert not any(k['origem'] == 'deslocamento' and k['estado'] == EST.NAO_ATENDE
                       for k in r['checks'])
    else:
        desl = [k for k in r['checks'] if k['origem'] == 'deslocamento' and k['estado'] == EST.NAO_ATENDE]
        txt = ' '.join(r['sugestoes'])
        if desl:
            assert 'deslocamento' in txt.lower()
        if seg['cortina']['tipo'] != 'SECANTE':
            _confere_sem_solucao(PD.validar_trecho(seg), None, r)


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
