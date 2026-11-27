"""Item 8.30 — limites da armadura da estaca da cortina (decisões do engenheiro, 2026-10-27):
- D-139 (21:04Z): a SUGESTÃO (pré-dimensionamento e sugestão n × Ø do check de flexão) só propõe
  ρ = As/Ac ≤ `rho_max_sugestao` (padrão 0,02); a VERIFICAÇÃO mantém o máximo normativo de 4 %
  (8 % nas emendas; NBR 6118:2026, 17.3.5.3.2 — `secao_circular.armadura_maxima`, ponto único);
- D-141 (21:44Z): a SUGESTÃO só propõe Ø ≤ `phi_max_sugestao` (padrão 20 mm: arranque 40·Ø =
  80 cm na viga); a verificação aceita qualquer Ø informado (10 mm ≤ Ø ≤ D/8);
- D-140 (21:14Z): espaçamento livre entre as barras = máx(regra normativa — NBR 6122:2022, Tab. 4,
  nota c / NBR 6118:2026, 18.4.2.2: ≥ Ø e ≥ 20 mm —; critério prático `espacamento_livre_min_estaca`,
  padrão 0,10 m LIGADO — EN 1536:2010+A1:2015, 7.5.2, a conferir), no check, na sugestão e no
  pré-dimensionamento; None/0 desliga o critério prático.

Oráculos À MÃO (círculo das barras r_s = D/2 − c − Ø_esp − Ø/2; espaçamento livre = corda entre
faces 2·r_s·sen(π/n) − Ø, D-92 hip. 8 — a medida menor; o arco π·(D − 2c − 2Ø_esp − Ø)/n − Ø dá
alguns mm a mais; ρ = n·(π·Ø²/4)/(π·D²/4) = n·Ø²/D²):
 (1) FRONTEIRA DO ESPAÇAMENTO — D 0,50, c 0,075, espiral Ø8, Ø25: r_s = 0,25 − 0,075 − 0,008 − 0,0125
     = 0,1545 m.
     7 Ø25: corda = 2·0,1545·sen(25,714°) = 0,309·0,433884 = 0,134070 → livre = 0,109070 m = 109 mm
            ≥ 100 → atende (arco: π·0,309/7 − 0,025 = 0,113676); ρ = 7·0,025²/0,5² = 1,75 %;
     8 Ø25: corda = 0,309·sen 22,5° = 0,309·0,382683 = 0,118249 → livre = 0,093249 m = 93 mm < 100 →
            NÃO atende (só pelo critério prático: a regra normativa pede máx(20; 25) = 25 mm);
            ρ = 8·0,025²/0,5² = 2,00 %.
 (2) ρ 16 Ø16 em D 0,40 = 16·0,016²/0,40² = 2,56 % > 2 % (a sugestão do T2 antes destes limites).
 (3) ARMADURA DO USUÁRIO entre 2 % e 4 % ATENDE ao check:
     D 0,50, c 0,05, espiral Ø8, 7 Ø32: r_s = 0,25 − 0,05 − 0,008 − 0,016 = 0,176; livre =
     2·0,176·sen(π/7) − 0,032 = 0,152727 − 0,032 = 0,120727 m ≥ 100 mm; ρ = 7·0,032²/0,5² = 2,867 %
     ≤ 4 % — atende com o critério prático ligado;
     D 0,40, c 0,075, espiral Ø6,3, 12 Ø20: ρ = 12·0,020²/0,40² = 3,00 % ≤ 4 % (livre 36 mm: com o
     critério prático desligado, só a regra normativa máx(20; 20) = 20 mm) — atende.
 (4) Arquivo antigo sem as chaves → `_merge` dá 0,02, 0,10 e 20,0.
 (5) T2 com Ø ≤ 20 (D-141) e espiral com livre ≥ 100 mm entre voltas (D-142): D 0,50, 8 Ø20,
     espiral Ø8 c/12,5: livre entre voltas = 125 − 8 = 117 mm ≥ 100; consumo geométrico
     2·A/s = 2·0,5027/0,125 = 8,04 cm²/m (Asw,ef/s = 8,04·(π/4)·cos β = 6,27 ≥ mínimo 0,2·2,8965/500·
     0,50 = 5,79 cm²/m). (A espiral Ø5 c/5 da rodada anterior tinha 50 − 5 = 45 mm entre voltas.)
     Barras: r_s = 0,25 − 0,075 − 0,008 − 0,010 = 0,157; livre = 2·0,157·sen 22,5° − 0,020 =
     0,314·0,382683 − 0,020 = 0,100163 m ≥ 100 mm (com a espiral Ø5 seriam 0,102459);
     ρ = 8·0,020²/0,50² = 1,28 %. Viga: ℓ_disp = h − c − Øt − Ø_sup ≥ 40·Ø (D-129):
     Ø20 → h ≥ 0,80 + c 0,05 + Øt 0,0125 (estribo Ø12,5) + Ø_sup 0,0125 (Ø12,5) = 0,875 → 0,90 m
     (múltiplo de 5 cm); Ø25 → h ≥ 1,00 + c 0,05 + Øt 0,0125 (estribo Ø12,5) + Ø_sup 0,010 (Ø10) =
     1,0725 → 1,10 m.
"""
import copy
import json
import math

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import predimensionamento as PD
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC

C30_HELICE = dict(fck=30., fyk=500., gamma_c=2.7, gamma_s=1.15)


def _ck(r, nome):
    return {c['verificacao']: c for c in r['checks']}[nome]


def _rho(n, phi_mm, D):
    return n * (phi_mm / 1000) ** 2 / D ** 2


def _livre(D, c, pe, n, phi_mm):
    rs = D / 2 - c - pe / 1000 - phi_mm / 2000
    return 2 * rs * math.sin(math.pi / n) - phi_mm / 1000


# ----------------------------------------------------------------------------- padrões e arquivo
def test_padroes_e_arquivo_antigo():
    cc = P.new_criteria_cortina()
    assert cc['rho_max_sugestao'] == 0.02 and cc['espacamento_livre_min_estaca'] == 0.10
    p = P.example()
    p['segments'][1]['typology'] = 'CORTINA'
    js = json.loads(json.dumps(P.validate(p)))
    for s in js['segments']:
        s['criteria']['cortina'].pop('rho_max_sugestao')
        s['criteria']['cortina'].pop('espacamento_livre_min_estaca')
        s['criteria']['cortina'].pop('phi_max_sugestao')
    k = P.validate(js)['segments'][1]['criteria']['cortina']
    assert k['rho_max_sugestao'] == 0.02 and k['espacamento_livre_min_estaca'] == 0.10
    assert k['phi_max_sugestao'] == 20.0 and cc['phi_max_sugestao'] == 20.0
    assert P.BITOLAS_SUGESTAO_ESTACA == SC.BITOLAS


def test_validacao_dos_criterios():
    for chave, ruim in (('rho_max_sugestao', 0.), ('rho_max_sugestao', .09),
                        ('espacamento_livre_min_estaca', -.01), ('espacamento_livre_min_estaca', .31),
                        ('phi_max_sugestao', 18.), ('phi_max_sugestao', 0.), ('phi_max_sugestao', 40.)):
        p = P.example()
        p['segments'][0]['criteria']['cortina'][chave] = ruim
        with pytest.raises(ValueError):
            P.validate(p)
    p = P.example()
    p['segments'][0]['criteria']['cortina']['espacamento_livre_min_estaca'] = None   # desligado
    assert P.validate(p)['segments'][0]['criteria']['cortina']['espacamento_livre_min_estaca'] is None


# ----------------------------------------------------------------------------- (1) espaçamento
def test_fronteira_do_espacamento_100mm():
    assert _livre(.5, .075, 8., 7, 25.) == pytest.approx(.109070, abs=1e-6)
    assert _livre(.5, .075, 8., 8, 25.) == pytest.approx(.093249, abs=1e-6)
    ok = SC.detalhamento(.5, 7, 25., .075, 8., s_execucao=.10)
    nok = SC.detalhamento(.5, 8, 25., .075, 8., s_execucao=.10)
    nome = 'Detalhamento — espaçamento livre mínimo'
    a = next(c for c in ok if c['verificacao'] == nome)
    b = next(c for c in nok if c['verificacao'] == nome)
    assert a['estado'] == EST.ATENDE and a['valor'] == pytest.approx(.109070, abs=1e-6)
    assert b['estado'] == EST.NAO_ATENDE and b['limite'] == pytest.approx(.10)
    assert b['detalhe'].startswith('espaçamento livre entre barras 93 mm < 100 mm (concretagem '
                                   'submersa/sem vibração — EN 1536 7.5.2, a conferir) — reduzir o '
                                   'número de barras, usar bitola maior ou aumentar D')
    # sem o critério prático (None ou 0 no trecho), só a regra normativa: 93 mm ≥ 25 mm
    c = next(c for c in SC.detalhamento(.5, 8, 25., .075, 8.) if c['verificacao'] == nome)
    assert c['estado'] == EST.ATENDE and c['limite'] == pytest.approx(.025)
    # as armações citadas pelo revisor reprovam com o critério ligado
    for D, n, phi, pe, livre in ((.40, 16, 16., 6.3, .0272), (.40, 16, 20., 5., .0222),
                                 (.60, 23, 25., 6.3, .0311), (1.20, 39, 32., 10., .0476)):
        d = next(c for c in SC.detalhamento(D, n, phi, .075, pe, s_execucao=.10)
                 if c['verificacao'] == nome)
        assert d['estado'] == EST.NAO_ATENDE and d['valor'] == pytest.approx(livre, abs=1e-3)


def test_espacamento_do_trecho_desligavel():
    seg = P.example()['segments'][0]
    assert SC.espacamento_livre_execucao(seg) == .10
    for v in (None, 0.):
        seg['criteria']['cortina']['espacamento_livre_min_estaca'] = v
        assert SC.espacamento_livre_execucao(seg) is None


# ----------------------------------------------------------------------------- (2) sugestão
def test_sugerir_armadura_respeita_rho_e_espacamento():
    s = SC.sugerir_armadura(150., .50, .075, 8., **C30_HELICE, rho_max=.02, s_execucao=.10)
    assert s is not None
    assert _rho(s['n'], s['diameter'], .50) <= .02 + 1e-12
    assert _livre(.5, .075, 8., s['n'], s['diameter']) >= .10 - 1e-9
    # sem os limites a menor área é outra (mais barras finas, livre < 100 mm)
    s0 = SC.sugerir_armadura(150., .50, .075, 8., **C30_HELICE)
    assert s0['As'] <= s['As'] + 1e-12


def test_sugestao_do_check_de_flexao_usa_os_limites():
    r = SC.dimensionar_flexao(250., .50, 7, 25., .075, 8., **C30_HELICE, rho_max_sugestao=.02,
                              s_execucao=.10)
    s = r['sugestao']
    assert r['estado'] == EST.NAO_ATENDE
    if s is not None:
        assert _rho(s['n'], s['diameter'], .5) <= .02 + 1e-12
        assert _livre(.5, .075, 8., s['n'], s['diameter']) >= .10 - 1e-9


# ----------------------------------------------------------------------------- (3) usuário 2–4 %
def test_armadura_do_usuario_entre_2_e_4_por_cento_atende():
    assert _rho(7, 32., .5) == pytest.approx(.028672) and _livre(.5, .05, 8., 7, 32.) == \
        pytest.approx(.120727, abs=1e-6)
    r = SC.dimensionar_flexao(100., .50, 7, 32., .05, 8., **C30_HELICE, rho_max_sugestao=.02,
                              s_execucao=.10, sugerir=False)
    assert r['estado'] == EST.ATENDE
    assert _ck(r, 'Armadura máxima')['estado'] == EST.ATENDE
    assert _ck(r, 'Armadura máxima')['limite'] == pytest.approx(.04 * math.pi * .25 / 4)
    assert _rho(12, 20., .4) == pytest.approx(.03)
    r = SC.dimensionar_flexao(100., .40, 12, 20., .075, 6.3, **C30_HELICE, rho_max_sugestao=.02,
                              s_execucao=None, sugerir=False)
    assert r['estado'] == EST.ATENDE and _ck(r, 'Armadura máxima')['estado'] == EST.ATENDE


def test_trecho_com_rho_3_por_cento_atende_ao_maximo_e_ao_espacamento():
    """O critério ρ ≤ 2 % do trecho não entra na verificação: 7 Ø32 (2,87 %) em D 0,50, c 0,05."""
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['cortina'].update(tipo='JUSTAPOSTA', D=.50, s=.52)
    s['cortina']['armadura'].update(n=7, diameter=32., cobrimento=.05)
    s['cortina']['armadura']['espiral'] = dict(diameter=8., passo=.10)
    seg = P.validate(p)['segments'][0]
    assert seg['criteria']['cortina']['rho_max_sugestao'] == .02
    r = SC.flexao_trecho(seg, sugerir=False)
    assert _ck(r, 'Armadura máxima')['estado'] == EST.ATENDE
    assert _ck(r, 'Detalhamento — espaçamento livre mínimo')['estado'] == EST.ATENDE
    assert _ck(r, 'Detalhamento — espaçamento livre mínimo')['limite'] == pytest.approx(.10)


# ----------------------------------------------------------------------------- T2 do exemplo
def _t2(**cc):
    p = P.example()
    s = p['segments'][1]
    s['criteria']['cortina'].update(cc)
    S.trocar_tipologia(s, 'CORTINA', comprimento=P.comprimento_trecho(p, 1))
    return P.validate(p)['segments'][1]['cortina']


def test_t2_sugestao_com_os_limites_padrao():
    """Só com a ductilidade: D 0,40, s 0,50, 16 Ø16 (ρ 2,56 %, livre 27 mm); com ρ ≤ 2 % e livre
    ≥ 100 mm: D 0,50, s 0,65, 7 Ø25 (viga h 1,10). Com os três limites (Ø ≤ 20, D-141), valor do app
    (regressão) até o 8.35: D 0,50, s 0,60, 8 Ø20, espiral Ø8 c/12,5 (D-142; antes Ø5 c/5) — ρ 1,28 %,
    livre 100,2 mm entre barras (oráculo (5), conferido abaixo) e 117 mm entre voltas, viga 0,70 × 0,90.
    Item 8.36 (P6; D-152): o M de serviço passou ao passivo pleno com o pé adotado (84,4 kN·m/estaca
    com s 0,60 → 72,1 com s 0,65) e o ELS-W deixou de segurar s: D 0,50, s 0,65, 7 Ø20 (valor do app,
    regressão; a regra antiga do M de serviço foi removida pela especificação, não há entrada que
    a reproduza).
    À mão: r_s = 0,157; livre = 2·0,157·sen(π/7) − 0,020 = 0,314·0,433884 − 0,020 = 0,116240 m;
    ρ = 7·0,020²/0,50² = 1,12 %. Espiral e viga inalteradas.
    Item 8.37b rev. 1 (D-153): com as pressões iniciais abaixo do fundo o deslocamento passou a
    governar o T2 (D 0,70, s 0,85, 13 Ø12,5 — test_cortina_padroes_ec7); este teste é dos limites de ρ
    e de espaçamento da sugestão, por isso fixa "deslocamento não governa" (mesmo bloco de antes)."""
    c = _t2(deslocamento_nao_governa=True)
    a = c['armadura']
    assert (c['D'], c['s'], a['n'], a['diameter']) == (.50, .65, 7, 20.)
    assert a['diameter'] <= 20.
    rho = _rho(a['n'], a['diameter'], c['D'])
    assert rho == pytest.approx(.0112) and rho <= .02
    livre = _livre(c['D'], a['cobrimento'], a['espiral']['diameter'], a['n'], a['diameter'])
    assert livre == pytest.approx(.116240, abs=1e-6) and livre >= .10
    # oráculo (5) do cabeçalho (8 Ø20, a sugestão até o 8.35), intacto
    assert _livre(.50, a['cobrimento'], 8., 8, 20.) == pytest.approx(.100163, abs=1e-6)
    assert _rho(8, 20., .50) == pytest.approx(.0128)
    e = a['espiral']
    assert (e['diameter'], e['passo']) == (8., .125)
    livre_voltas = e['passo'] - e['diameter'] / 1000
    assert livre_voltas == pytest.approx(.117) and livre_voltas >= .10 - 1e-9
    assert 2 * math.pi * (e['diameter'] / 1000) ** 2 / 4 / e['passo'] == pytest.approx(8.0425e-4, rel=1e-4)
    v = c['viga']
    c_viga = P.validate(P.example())['segments'][1]['materials']['cover_soil']
    l_disp = v['h'] - c_viga - v['estribo']['diameter'] / 1000 - v['long_sup']['diameter'] / 1000
    assert l_disp >= 40 * a['diameter'] / 1000 - 1e-9                  # arranque 0,80 m (D-129)
    assert (v['b'], v['h']) == (.70, .90)
    assert not (c['D'] == .40 and a['n'] == 16 and a['diameter'] == 16.)


def test_t2_com_phi_max_25_volta_7_phi_25():
    """Até o 8.35, com Ø ≤ 25 voltava 7 Ø25 (viga h 1,10 — o ELS-W pedia As maior). Item 8.36 (P6;
    D-152): com o M de serviço do passivo pleno basta 7 Ø20 também com Ø ≤ 25 (menor As; valor do
    app, regressão) — viga h 0,90 (Ø20: 0,80 + 0,05 + 0,0125 + 0,0125 = 0,875 → 0,90, oráculo (5))."""
    # 8.37b rev. 1 (D-153): "deslocamento não governa" fixado (ver o teste acima)
    c = _t2(phi_max_sugestao=25., deslocamento_nao_governa=True)
    a = c['armadura']
    assert (c['D'], c['s'], a['n'], a['diameter']) == (.50, .65, 7, 20.)
    assert c['viga']['h'] == pytest.approx(.90)
    assert c == _t2(deslocamento_nao_governa=True)        # o limite de Ø não chega a atuar


def test_sugerir_armadura_respeita_phi_max():
    s = SC.sugerir_armadura(150., .60, .075, 8., **C30_HELICE, rho_max=.02, s_execucao=.10,
                            phi_max=20.)
    assert s is not None and s['diameter'] <= 20.
    s25 = SC.sugerir_armadura(150., .60, .075, 8., **C30_HELICE, rho_max=.02, s_execucao=.10)
    assert s25['As'] <= s['As'] + 1e-12            # sem o limite a área não é maior


def test_armadura_do_usuario_com_phi_25_atende():
    """Ø25 informado (acima do Ø máximo da sugestão): o check aceita (10 mm ≤ 25 ≤ D/8 = 62,5 mm);
    7 Ø25 em D 0,50 (livre 109 mm, ρ 1,75 %)."""
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['cortina'].update(tipo='JUSTAPOSTA', D=.50, s=.52)
    s['cortina']['armadura'].update(n=7, diameter=25.)
    s['cortina']['armadura']['espiral'] = dict(diameter=8., passo=.10)
    seg = P.validate(p)['segments'][0]
    assert seg['criteria']['cortina']['phi_max_sugestao'] == 20.
    r = SC.flexao_trecho(seg, sugerir=False)
    for nome in ('Detalhamento — Ø longitudinal', 'Detalhamento — espaçamento livre mínimo',
                 'Armadura máxima'):
        assert _ck(r, nome)['estado'] == EST.ATENDE, nome


def test_t2_volta_a_sugestao_anterior_sem_os_limites():
    """ρ da sugestão = 4 % e critério prático desligado: volta D 0,40, 16 Ø16 (ρ 2,56 %)."""
    # 8.34 (D-146): a "sugestão anterior" é a do Mk da D-67 — opção A fixada (regressão intacta)
    # 8.36a (D-152): o deslocamento entrou na busca e recusa D 0,40 (EI menor); este teste é dos
    # limites da ARMADURA — entrada fixada com "deslocamento não governa" (busca sem o deslocamento,
    # como até o 8.36); regressão intacta
    c = _t2(rho_max_sugestao=.04, espacamento_livre_min_estaca=None, origem_Mk_Vk='A',
            deslocamento_nao_governa=True)
    a = c['armadura']
    assert (c['D'], a['n'], a['diameter']) == (.40, 16, 16.)
    assert _rho(16, 16., .40) == pytest.approx(.0256)
    # só com ρ 4 % (espaçamento ligado) não volta: 16 Ø16 tem livre 27 mm < 100
    c2 = _t2(rho_max_sugestao=.04, origem_Mk_Vk='A')
    assert not (c2['D'] == .40 and c2['armadura']['n'] == 16)


# ----------------------------------------------------------------------------- memória
def test_frases_da_memoria_conforme_o_trecho():
    p = P.example()
    seg = p['segments'][1]
    seg['typology'] = 'CORTINA'
    seg = P.validate(p)['segments'][1]
    t139, c139 = MC.frase_condicional(139, seg)
    assert 'ρ ≤ 2,0 % (prática; decisão do engenheiro) — editável' in t139 and not c139
    assert 'sugestão limitada a Ø ≤ 20 mm (decisão do engenheiro) — editável' in t139
    t140, c140 = MC.frase_condicional(140, seg)
    assert '100 mm (padrão;' in t140 and c140
    seg2 = copy.deepcopy(seg)
    seg2['criteria']['cortina'].update(rho_max_sugestao=.03, espacamento_livre_min_estaca=None)
    seg2['criteria']['cortina']['phi_max_sugestao'] = 25.
    t, _ = MC.frase_condicional(139, seg2)
    assert 'ρ ≤ 3,0 % (valor editado em Critérios)' in t
    assert 'Ø ≤ 25 mm (valor editado em Critérios)' in t
    t, c = MC.frase_condicional(140, seg2)
    assert 'só pela regra de pilar' in t and not c


def test_escoa_falso_sem_armadura():
    r = SC.momento_resistente(.6, 0, 16., .075, 6.3, **C30_HELICE)
    assert r['escoa'] is False
    assert SC.mrd_pior(.6, 0, 16., .075, 6.3, **C30_HELICE)['escoa'] is False


def test_mensagem_do_dominio_4_sem_aumentar_fck():
    r = SC.dimensionar_flexao(100., .40, 8, 32., .075, 8., **C30_HELICE, com_emendas=True,
                              sugerir=False)
    d = _ck(r, SC.VERIF_DUCT)['detalhe']
    assert 'aumentar D ou reduzir a armadura' in d and 'aumentar o fck' not in d
    assert 'limitado pela classe da Tab. 4 da NBR 6122' in d


def test_predim_melhor_tentativa_tambem_limita_rho():
    """Sem solução (q 250 kPa): a melhor tentativa aplicada também tem ρ ≤ 2 %."""
    p = P.example()
    p['segments'][0]['soil']['q'] = 250.
    p['segments'][0]['typology'] = 'CORTINA'
    p = P.validate(p)
    r = PD.predimensionar(p['segments'][0])
    a = r['cortina']['armadura']
    assert not r['encontrou'] and _rho(a['n'], a['diameter'], r['cortina']['D']) <= .02 + 1e-12
    assert a['diameter'] <= 20.


# ----------------------------------------------------------------------------- D-142: espiral
def test_espiral_sugerida_com_livre_entre_voltas():
    """D-142 (hipótese conservadora): passo − Ø_t ≥ `espacamento_livre_min_estaca`. D 0,50, 8 Ø20,
    C30/γc 2,7, VSd 50 kN: sem a regra vence Ø5 c/5 (menor consumo 2·0,1963/0,05 = 7,85 cm²/m;
    Asw,ef/s 6,16 ≥ mínimo 0,2·2,8965/500·0,50 = 5,79 cm²/m; livre 50 − 5 = 45 mm); com a regra,
    Ø8 c/12,5 (8,04 cm²/m; livre 125 − 8 = 117 mm)."""
    from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
    s0 = CC.sugerir_espiral(50., .5, 20., .075, 30., 500., 2.7, 1.15)
    s1 = CC.sugerir_espiral(50., .5, 20., .075, 30., 500., 2.7, 1.15, s_execucao=.10)
    assert (s0['diameter'], s0['passo']) == (5., .05)
    assert s0['consumo'] == pytest.approx(2 * math.pi * .005 ** 2 / 4 / .05)
    assert (s1['diameter'], s1['passo']) == (8., .125)
    assert s1['consumo'] == pytest.approx(8.0425e-4, rel=1e-4)
    assert s1['passo'] - s1['diameter'] / 1000 >= .10


def test_check_da_espiral_informada_livre_entre_voltas():
    from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
    r = CC.verificar_cortante(50., .5, 20., .075, 5., .10, 30., 500., 2.7, 1.15, s_execucao=.10,
                              sugerir=False)
    ck = _ck(r, CC.VERIF_LIVRE_ESPIRAL)
    assert ck['estado'] == EST.NAO_ATENDE and ck['valor'] == pytest.approx(.095)
    assert ck['detalhe'].startswith('espaçamento livre entre voltas da espiral 95 mm < 100 mm '
                                    '(concretagem submersa/sem vibração — EN 1536 7.5.2, a conferir) '
                                    '— usar bitola maior com passo maior')
    ok = CC.verificar_cortante(50., .5, 20., .075, 8., .125, 30., 500., 2.7, 1.15, s_execucao=.10,
                               sugerir=False)
    assert _ck(ok, CC.VERIF_LIVRE_ESPIRAL)['estado'] == EST.ATENDE
    # sem o critério (None) o check não existe — só as regras de antes
    r0 = CC.verificar_cortante(50., .5, 20., .075, 5., .10, 30., 500., 2.7, 1.15, sugerir=False)
    assert CC.VERIF_LIVRE_ESPIRAL not in {c['verificacao'] for c in r0['checks']}


def test_trecho_aplica_o_livre_entre_voltas_e_desliga():
    from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['cortina']['armadura']['espiral'] = dict(diameter=6.3, passo=.10)     # livre 93,7 mm
    seg = P.validate(p)['segments'][0]
    r = CC.cortante_trecho(seg)
    assert _ck(r, CC.VERIF_LIVRE_ESPIRAL)['estado'] == EST.NAO_ATENDE
    seg['criteria']['cortina']['espacamento_livre_min_estaca'] = None
    r = CC.cortante_trecho(seg)
    assert CC.VERIF_LIVRE_ESPIRAL not in {c['verificacao'] for c in r['checks']}


@pytest.mark.parametrize('nome', ['justaposta_areia', 'secante_areia', 'espacada_vao_04'])
def test_predim_espiral_com_livre_entre_voltas(nome):
    import test_cortina_motor_predim as TP
    _, r = TP._predim(nome)
    e = r['cortina']['armadura']['espiral']
    assert e['passo'] - e['diameter'] / 1000 >= .10 - 1e-9


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
