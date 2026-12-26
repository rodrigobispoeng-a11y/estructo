# P.6c10 (17/11/2026): vindo do MuroCalc (`tests/test_estacas_verificacao.py`, commit c4b71cf, inalterado até c02aea7) com o motor das estacas
# e do bloco; só os imports trocados para `estructo.fundacoes.muros.motor` e fora os testes do detalhamento, da memória,
# do quantitativo e do DXF do app (módulos que não vieram). Oráculos intactos.
"""Item 6.2a — verificação das estacas com as capacidades informadas (murocalc/estacas.py,
`verificar_estacas`) e a ligação com a estabilidade do trecho (murocalc/estabilidade.py).

Critério (decisão do Eng. Rodrigo, D-54, 2026-10-23): capacidade ADMISSÍVEL por estaca (já com o
FS do projeto geotécnico), comparada SÓ com o esforço da combinação CARACTERÍSTICA — NBR
6122:2022. O ELU do binário não entra nesta verificação (serve ao bloco, item 6.2b).
Compressão: P_máx de cada linha ≤ R_c. Tração: |P_mín| (P_mín < 0) de cada linha ≤ R_t (linha
que nunca traciona: atende sem precisar de R_t). Horizontal: |H por estaca| ≤ R_h
(`piles.horizontal`, opcional; ausente → "Não verificado"). Aproveitamento = solicitação/R.

Os esforços por estaca usados aqui foram calculados À MÃO em tests/test_estacas.py (item 6.1),
repetidos abaixo com a conta; as comparações e os aproveitamentos são contas à mão novas.

Item 8.34a (D-148): os eixos são derivados (x_front = Ø/2 + 0,10; x_back = B − Ø/2 − 0,10). Para os
oráculos À MÃO continuarem intactos (x 0,40/1,60 e 0,40/1,10) os trechos usam Ø 0,60 — o Ø não
entra nas reações nem nas capacidades. Com Ø 0,60 a verificação nova "Estacas — distância entre
eixos" (e >= 2,5·Ø = 1,50) fica Não atende por construção (e = 1,20 e 0,70); os estados globais
abaixo são os das verificações de CAPACIDADE (`_estado`, sem a da distância entre eixos), que são
o objeto deste arquivo; a distância entre eixos tem os seus testes em
tests/test_estacas_geometria_834a.py.
"""
import copy
import math

import pytest

from estructo.fundacoes.muros.motor import estabilidade as S
from estructo.fundacoes.muros.motor import estacas as EST
from estructo.fundacoes.muros.motor import trecho as P

TOL = 0.02          # tolerância relativa do oráculo (2 %, CLAUDE.md)

PILHA = ('Estacas — distância entre eixos', 'Estacas — espaçamento ao longo do muro',
         'Estacas — compressão (linha da frente)', 'Estacas — compressão (linha do tardoz)',
         'Estacas — tração (linha da frente)', 'Estacas — tração (linha do tardoz)',
         'Estacas — esforço horizontal')
ESTAB = ('FS tombamento', 'FS deslizamento', 'Excentricidade e/B', 'Tensão na base σmáx')


def _c(r, nome):
    return next(c for c in r['checks'] if c['verificacao'] == nome)


def _estado(r):
    """Pior estado das verificações de capacidade (sem a distância entre eixos — ver o cabeçalho)."""
    assert _c(r, EST.NOME_DISTANCIA_EIXOS)['estado'] == S.NAO_ATENDE      # Ø 0,60 (oráculo antigo)
    geo = (EST.NOME_DISTANCIA_EIXOS, EST.NOME_ESPACAMENTO_LONGITUDINAL)    # geometria (D-148)
    return S.pior_estado(c['estado'] for c in r['checks'] if c['verificacao'] not in geo)


# ---------------------------------------------------------------------------- trechos
def _t1(**piles):
    """T1 do example() (L-INT, h_muro 3,0, h 0,30, B 2,0, a 0,30, t 0,20, solo 18/30°, q 10,
    Rankine, sem NA) em estacas: x_f = 0,40, x_b = 1,60, s = 2,0 m (Ø 0,60 — cabeçalho).

    Esforços por estaca À MÃO (tests/test_estacas.py, item 6.1; F_b = (M_O − N·x_f)/(x_b − x_f),
    F_f = N − F_b, P = F·s):
      característica — P_f máx 163,275 (q completo: N 116,4; M_O 88,275), P_f mín 129,525;
                       P_b máx 94,525, P_b mín 48,275 (> 0: sem tração); H/estaca máx 37,0
      ELU            — P_f máx 228,585 (1,4 em tudo: 1,4·97,965/1,2·2), P_f mín 129,525;
                       P_b máx 150,335, P_b mín 20,275 (> 0); H/estaca máx 1,4·37 = 51,8"""
    p = P.example()
    s = p['segments'][0]
    pl = P.new_piles()
    pl.update(diameter=0.6)                  # x 0,40/1,60 pela folga de 0,10 m (8.34a, D-148)
    pl.update(piles)
    s['foundation'] = dict(type='piles', piles=pl)
    return P.validate(p)['segments'][0]


def _lext(**piles):
    """Divisa (L-EXT) sem solo sobre o talão: B 1,50, a 1,30, t 0,20, h 0,30, h_muro 3,0, solo
    18/30°, q 10, Rankine; estacas x_f 0,40, x_b 1,10 (Ø 0,60 — cabeçalho, s 2,0).
    Mão (plano x = B; Ev = 0; momentos em O):
      base 1,5·0,3·25 = 11,25 kN/m em x 0,75; fuste 0,2·2,7·25 = 13,5 kN/m em x 1,40; N = 24,75
      Eh solo 27,0 em y 1,0 (Mt 27); Eh da sobrecarga 10,0 em y 1,5 (Mt 15)
      F_b = [Σγ·V·(x − 0,40) − Σγ·Mt]/0,70, com Σ V·(x − 0,4) do concreto = 11,25·0,35 +
            13,5·1,00 = 17,4375 (favorável ao tardoz → γg = 1,0 no mínimo)
      característica: com q  F_b = (17,4375 − 42)/0,7 = −35,0893 → P_b = −70,179 kN (TRAÇÃO)
                      sem q  F_b = (17,4375 − 27)/0,7 = −13,6607 → P_b = −27,321 kN
                      → P_b máx = −27,321 < 0: o tardoz nunca comprime
      ELU (γg 1,0; γe 1,4; γq 1,4): F_b = (17,4375 − 37,8 − 21)/0,7 = −59,0893 → P_b = −118,179 kN
      linha da frente: F_f = [Σγ·V·(1,10 − x) + Σγ·Mt]/0,7; concreto 11,25·0,35 − 13,5·0,30 =
            −0,1125 (γg = 1,0 no máximo)
      característica: P_f máx = 2·(−0,1125 + 42)/0,7 = 119,679; P_f mín = 2·(−0,1125·1,0 + 27)/0,7
                      = 76,821 > 0 (frente sem tração)
      ELU: P_f máx = 2·(−0,1125 + 1,4·42)/0,7 = 167,679 kN
      H/estaca: Σn = 1/2 + 1/2 = 1 → característica 37,0; ELU 51,8 kN"""
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'L-EXT'
    s['section'].update(B=1.5, a=1.3)
    pl = P.new_piles()
    pl.update(diameter=0.6)                  # x 0,40/1,10 pela folga de 0,10 m (8.34a, D-148)
    pl.update(piles)
    s['foundation'] = dict(type='piles', piles=pl)
    return P.validate(p)['segments'][0]


# ============================================================================ caso OK
@pytest.mark.usefixtures('estacas_antes_872')
def test_caso_ok_admissivel_x_caracteristica():
    """T1, capacidades admissíveis: R_c = 200, R_t = 0, R_h = 50 kN.
    Mão: frente 163,275 ≤ 200 (aprov. 0,8164); tardoz 94,525 ≤ 200 (0,4726); nenhuma linha
    traciona (P_mín 129,525 e 48,275 > 0) → tração atende mesmo com R_t = 0 (aprov. 0);
    H 37,0 ≤ 50 (0,74). Estado global: Atende."""
    r = EST.verificar_estacas(_t1(compression=200., tension=0., horizontal=50.))
    assert [c['verificacao'] for c in r['checks']] == list(PILHA)
    assert r['combinacao'] == 'CARACTERISTICA'
    cf = _c(r, PILHA[2])
    assert cf['estado'] == S.ATENDE and cf['combinacao'] == 'CARACTERISTICA'
    assert cf['valor'] == pytest.approx(163.275, rel=TOL) and cf['limite'] == 200.
    assert cf['aproveitamento'] == pytest.approx(0.8164, rel=TOL)
    cb = _c(r, PILHA[3])
    assert cb['valor'] == pytest.approx(94.525, rel=TOL)
    assert cb['aproveitamento'] == pytest.approx(0.4726, rel=TOL)
    for nome in PILHA[4:6]:
        assert _c(r, nome)['estado'] == S.ATENDE and _c(r, nome)['valor'] == 0.
        assert _c(r, nome)['aproveitamento'] == 0.
    ch = _c(r, PILHA[6])
    assert ch['valor'] == pytest.approx(37.0, rel=TOL)
    assert ch['aproveitamento'] == pytest.approx(0.74, rel=TOL)
    assert _estado(r) == S.ATENDE
    assert any('Capacidade admissível (já com o FS do projeto geotécnico), comparada com a '
               'combinação característica — NBR 6122:2022' in h for h in r['hipoteses'])


# ============================================================================ compressão
def test_nao_ok_por_compressao_caracteristica():
    """T1, R_c,adm = 150, R_h,adm = 60 kN (D-54: só a característica).
    Mão: frente 163,275 > 150 → Não atende, aprov. 163,275/150 = 1,0885;
    tardoz 94,525 ≤ 150 (0,6302); H 37,0 ≤ 60 (0,6167)."""
    r = EST.verificar_estacas(_t1(compression=150., tension=50., horizontal=60.))
    cf = _c(r, PILHA[2])
    assert cf['estado'] == S.NAO_ATENDE and cf['combinacao'] == 'CARACTERISTICA'
    assert cf['valor'] == pytest.approx(163.275, rel=TOL)
    assert cf['aproveitamento'] == pytest.approx(1.0885, rel=TOL)
    cb = _c(r, PILHA[3])
    assert cb['estado'] == S.ATENDE and cb['aproveitamento'] == pytest.approx(0.6302, rel=TOL)
    assert _c(r, PILHA[6])['aproveitamento'] == pytest.approx(0.6167, rel=TOL)
    assert _estado(r) == S.NAO_ATENDE


def test_elu_nao_entra_e_capacity_basis_antigo_e_ignorado():
    """Decisão D-54: a capacidade é admissível e só a combinação característica entra. Com
    R_c = 200 a frente atende (163,275 → 0,8164), embora o ELU do binário (228,585, que serve ao
    bloco do 6.2b) passe de 200. Um `capacity_basis` de arquivo do 6.2a ('design') é aceito e
    removido por project.validate, sem mudar o resultado; `verificar_estacas` também o ignora
    num trecho não normalizado."""
    s = _t1(compression=200., tension=50., horizontal=60., capacity_basis='design')
    assert 'capacity_basis' not in s['foundation']['piles']
    r = EST.verificar_estacas(s)
    cf = _c(r, PILHA[2])
    assert cf['estado'] == S.ATENDE and cf['combinacao'] == 'CARACTERISTICA'
    assert set(cf['por_combinacao']) == {'CARACTERISTICA'}
    assert cf['aproveitamento'] == pytest.approx(0.8164, rel=TOL)
    assert r['binario']['combinacoes']['ELU']['frente']['P_max'] == pytest.approx(228.585,
                                                                                  rel=TOL)
    s2 = copy.deepcopy(s)
    s2['foundation']['piles']['capacity_basis'] = 'qualquer'
    assert EST.verificar_estacas(s2)['checks'] == r['checks']
    assert not any('Natureza' in a for a in r['avisos'])


# ============================================================================ tração (L-EXT)
def test_nao_ok_por_tracao_no_tardoz_l_ext(tracao_sem_padrao_219):
    """L-EXT, admissíveis: R_c = 200, R_t = 50, R_h = 40 kN.
    Mão: tardoz traciona 70,179 > 50 → Não atende, aprov. 1,4036; o tardoz nunca comprime
    (P_b máx = −27,321) → compressão do tardoz atende com 0; frente 119,679 ≤ 200 (0,5984) e
    sem tração; H 37 ≤ 40 (0,925)."""
    r = EST.verificar_estacas(_lext(compression=200., tension=50., horizontal=40.))
    ct = _c(r, PILHA[5])
    assert ct['estado'] == S.NAO_ATENDE
    assert ct['valor'] == pytest.approx(70.179, rel=TOL)
    assert ct['aproveitamento'] == pytest.approx(1.4036, rel=TOL)
    cb = _c(r, PILHA[3])
    assert cb['estado'] == S.ATENDE and cb['valor'] == 0.
    cf = _c(r, PILHA[2])
    assert cf['valor'] == pytest.approx(119.679, rel=TOL)
    assert cf['aproveitamento'] == pytest.approx(0.5984, rel=TOL)
    assert _c(r, PILHA[4])['estado'] == S.ATENDE and _c(r, PILHA[4])['valor'] == 0.
    assert _c(r, PILHA[6])['aproveitamento'] == pytest.approx(0.925, rel=TOL)
    assert _estado(r) == S.NAO_ATENDE
    assert any('tardoz' in a and 'tração' in a for a in r['avisos'])


def test_tracao_l_ext_limite_caracteristico(tracao_sem_padrao_219):
    """L-EXT: só a característica (T = 70,179 kN) contra R_t,adm (D-54); o ELU (118,179) não
    entra. R_t = 80 → atende (70,179/80 = 0,8772); R_t = 70 → Não atende por pouco
    (70,179/70 = 1,0026)."""
    r = EST.verificar_estacas(_lext(compression=200., tension=80., horizontal=60.))
    ct = _c(r, PILHA[5])
    assert ct['estado'] == S.ATENDE and ct['combinacao'] == 'CARACTERISTICA'
    assert ct['valor'] == pytest.approx(70.179, rel=TOL)
    assert ct['aproveitamento'] == pytest.approx(0.8772, rel=TOL)
    r2 = EST.verificar_estacas(_lext(compression=200., tension=70., horizontal=60.))
    assert _c(r2, PILHA[5])['estado'] == S.NAO_ATENDE
    assert _c(r2, PILHA[5])['aproveitamento'] == pytest.approx(1.0026, rel=1e-3)


def test_capacidade_a_tracao_nula_com_estaca_tracionada(tracao_sem_padrao_219):     # D-219: oráculo da regra D-12
    """R_t = 0 ("não resiste à tração", tela da Fundação) com o tardoz tracionado (70,179 kN,
    característica): Não atende, aproveitamento infinito. R_t não informada (None): Não
    verificado (sem inventar capacidade)."""
    r = EST.verificar_estacas(_lext(compression=200., tension=0., horizontal=40.))
    ct = _c(r, PILHA[5])
    assert ct['estado'] == S.NAO_ATENDE and ct['limite'] == 0.
    assert ct['valor'] == pytest.approx(70.179, rel=TOL)
    assert math.isinf(ct['aproveitamento'])
    nv = EST.verificar_estacas(_lext(compression=200., tension=None, horizontal=40.))
    assert _c(nv, PILHA[5])['estado'] == S.NAO_VERIFICADO
    assert _c(nv, PILHA[5])['valor'] == pytest.approx(70.179, rel=TOL)
    assert _c(nv, PILHA[5])['aproveitamento'] is None
    assert _estado(nv) == S.NAO_VERIFICADO


# ============================================================================ horizontal
@pytest.mark.usefixtures('estacas_antes_872')
def test_nao_ok_pelo_horizontal():
    """T1, admissíveis R_c = 200, R_h = 30 kN: H/estaca característico = 37/(0,5 + 0,5) = 37,0
    > 30 → Não atende, aprov. 1,2333 (compressão e tração atendem). Sem R_h (campo ausente):
    Não verificado; R_h = 0 com H > 0: Não atende."""
    r = EST.verificar_estacas(_t1(compression=200., tension=0., horizontal=30.))
    ch = _c(r, PILHA[6])
    assert ch['estado'] == S.NAO_ATENDE
    assert ch['valor'] == pytest.approx(37.0, rel=TOL)
    assert ch['aproveitamento'] == pytest.approx(1.2333, rel=TOL)
    assert all(_c(r, n)['estado'] == S.ATENDE for n in PILHA[2:6])
    assert _estado(r) == S.NAO_ATENDE
    sem = EST.verificar_estacas(_t1(compression=200., tension=0.))
    assert _c(sem, PILHA[6])['estado'] == S.NAO_VERIFICADO
    assert _estado(sem) == S.NAO_VERIFICADO
    zero = EST.verificar_estacas(_t1(compression=200., tension=0., horizontal=0.))
    assert _c(zero, PILHA[6])['estado'] == S.NAO_ATENDE


@pytest.mark.usefixtures('estacas_antes_872')
def test_capacidades_nao_informadas():
    """new_piles() sem capacidades (D-12): compressão e horizontal "Não verificado"; tração
    atende (nenhuma linha do T1 traciona). Nada é inventado. A solicitação mostrada é a
    característica: P_f máx 163,275; H 37,0 kN."""
    r = EST.verificar_estacas(_t1())
    est = {c['verificacao']: c['estado'] for c in r['checks']}
    assert est[PILHA[2]] == est[PILHA[3]] == est[PILHA[6]] == S.NAO_VERIFICADO
    assert est[PILHA[4]] == est[PILHA[5]] == S.ATENDE
    assert _estado(r) == S.NAO_VERIFICADO
    assert _c(r, PILHA[2])['valor'] == pytest.approx(163.275, rel=TOL)
    assert _c(r, PILHA[6])['valor'] == pytest.approx(37.0, rel=TOL)


@pytest.mark.parametrize('extra', [dict(horizontal=-1.), dict(horizontal='10')])
def test_campos_novos_invalidos(extra):
    s = _t1(compression=200.)
    s['foundation']['piles'].update(extra)
    with pytest.raises(ValueError):
        EST.verificar_estacas(s)
    p = P.example()
    p['segments'][0] = s
    with pytest.raises(ValueError):
        P.validate(p)


# ============================================================================ estabilidade
def test_trecho_do_example_em_estacas_estado_global_coerente():
    """T1 do example() em estacas com R_c = 200, R_t = 50, R_h = 50 (admissíveis):
    tombamento, deslizamento, e/B e σmáx "Não aplicável" (o equilíbrio é do binário; reação do
    solo sob a base desprezada — D-53/D-54); as 5 verificações das estacas atendem (oráculos
    acima) → estabilidade "Atende". Com R_h = 30 o horizontal falha → "Não atende"; sem
    capacidades → "Não verificado"."""
    t = S.verificar_trecho(_t1(compression=200., tension=50., horizontal=50.))
    assert [c['verificacao'] for c in t['checks']] == list(ESTAB) + list(PILHA)
    assert all(c['estado'] == S.NAO_APLICAVEL for c in t['checks'][:4])
    assert all('estacas' in c['detalhe'] for c in t['checks'][:4])
    assert all(c['estado'] == S.ATENDE for c in t['checks'][5:])        # s 2,0 ≥ 2,5·0,60 = 1,50
    assert S.pior_estado(c['estado'] for c in t['checks'][5:]) == S.ATENDE and t['direta'] is False
    assert _estado(t['estacas']) == S.ATENDE
    assert t['empuxo']['Eh'] == pytest.approx(37.0, rel=TOL)     # 27 + 10 (Rankine, q 10)
    falha = S.verificar_trecho(_t1(compression=200., tension=50., horizontal=30.))
    assert _estado(falha) == S.NAO_ATENDE
    assert _estado(S.verificar_trecho(_t1())) == S.NAO_VERIFICADO
    # cada função de estabilidade da fundação direta diz "Não aplicável" em estacas
    s = _t1()
    assert S.verificar_tombamento_deslizamento(s)['estado'] == S.NAO_APLICAVEL
    assert S.tensoes_base(s)['estado'] == S.NAO_APLICAVEL
    assert S.verificar_capacidade_carga(s)['estado'] == S.NAO_APLICAVEL


def test_pior_estado_ignora_nao_aplicavel():
    assert S.pior_estado([S.NAO_APLICAVEL, S.ATENDE]) == S.ATENDE
    assert S.pior_estado([S.NAO_APLICAVEL, S.NAO_VERIFICADO]) == S.NAO_VERIFICADO
    assert S.pior_estado([S.NAO_APLICAVEL, S.NAO_ATENDE, S.ATENDE]) == S.NAO_ATENDE




def test_nao_altera_o_trecho():
    s = _t1(compression=200., tension=50., horizontal=50.)
    s0 = copy.deepcopy(s)
    EST.verificar_estacas(s)
    S.verificar_trecho(s)
    assert s == s0
