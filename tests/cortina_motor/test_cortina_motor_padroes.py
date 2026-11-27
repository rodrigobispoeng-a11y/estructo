"""Item 8.20a: padrões da cortina que atendem (recomendação do coordenador — D-111) e
pré-dimensionamento (8.18) aplicado quando o trecho vira CORTINA com o bloco de fábrica.

ORÁCULOS À MÃO (materiais do exemplo: C30, CA-50, γc 1,4, γs 1,15, CAA II, cobrimento da viga
c = cover_soil = 50 mm; estaca D 0,60, 8 Ø16, cobrimento 75 mm):

1) VIGA PADRÃO DO 8.20a (fixada como entrada desde o 8.25a — D-129; a de h 0,75 está em
   tests/test_cortina_viga_075.py) b = D + 0,20 = 0,80, h = 0,65, 4 Ø16 em cada face, estribo Ø8 c/10 com 3 ramos,
   pele 3 Ø12,5 por face (item 8.16; NBR 6118:2026):
   - ancoragem reta Ø16 (9.3.2.1, 9.4.2.4): fctd = 0,21·30^(2/3)/1,4 = 0,21·9,6549/1,4 = 1,4482 MPa;
     fbd = 2,25·1,4482 = 3,2585 MPa; ℓb = (Ø/4)·fyd/fbd = 4·434,78/3,2585 = 533,7 mm;
     ℓ_disp = h − c − Øt − Ø_sup = 0,65 − 0,05 − 0,008 − 0,016 = 0,576 m ≥ 0,534 (D-98 hip. 3).
     Com h 0,60 (padrão antigo): 0,526 < 0,534 — não atendia;
   - As,mín por face (17.3.5.2.1, Tab. 17.3, C30: 0,150 %): 0,0015·0,80·0,65 = 7,80 cm² ≤ 4 Ø16 =
     8,04 cm²;
   - pele (17.3.5.2.3, h > 0,60): mín(0,10 %·0,80·0,65 = 5,20; 5 cm²/m·0,65 = 3,25) = 3,25 cm² ≤
     3 Ø12,5 = 3,68 cm²; vão entre camadas (0,65 − 2·(0,05 + 0,008 + 0,008))/4 = 0,1295 ≤ 0,20 m;
   - estribo mínimo (17.4.1.1.1): fctm = 0,3·30^(2/3) = 2,8965 MPa; 0,2·2,8965/500·0,80 =
     9,27 cm²/m ≤ 3·0,503/0,10 = 15,08 cm²/m;
   - d = 0,65 − 0,05 − 0,008 − 0,016/2 = 0,584 m; st = (0,80 − 2·0,05 − 0,008)/2 = 0,346 ≤ d
     (18.3.3.2). Com 2 ramos (padrão antigo): 0,692 > 0,584 — não atendia;
   - cabeça: r_s + Ø/2 = (0,30 − 0,075 − 0,010 − 0,008) + 0,008 = 0,215 ≤ b/2 − c − Øt = 0,342.
2) ESPIRAL PADRÃO Ø10 c/17,5 em D 0,60 (item 8.11; D-93):
   r_esp = 0,30 − 0,075 − 0,005 = 0,220 m; tg β = 0,175/(2π·0,220) = 0,12660; cos β = 0,992081;
   Asw,ef/s = 2·0,7854·(π/4)·0,992081/0,175 = 6,994 cm²/m ≥ mínimo 0,2·2,8965/500·0,60 =
   6,952 cm²/m (bw = D). Antiga Ø6,3 c/15: r_esp = 0,22185, tg β = 0,10761, cos β = 0,99425,
   2·0,3117·0,7854·0,99425/0,15 = 3,245 cm²/m < 6,952 — não atendia.
3) TELA PADRÃO Ø8 c/15 na vedação h 0,10 (item 8.14; D-96 hip. 6, tela centrada):
   d = h/2 − Ø/2 = 0,046 m; Md,mín = 0,8·(h²/6)·1,3·fctm = 0,8·0,0016667·1,3·2896,5 = 5,021 kN·m/m;
   0,85·fcd·b·d² = 18214·0,002116 = 38,541 kN·m; y = d·(1 − √(1 − 2·5,021/38,541)) = 0,046·0,14008
   = 0,006444 m; As,mín = 18214·0,006444/434783 = 2,699 cm²/m ≤ As,ef = 0,503/0,15 = 3,351.
   Antiga Ø6,3 c/15: d = 0,04685 → As,mín 2,643 > As,ef 2,078 — não atendia.
4) TROCA PARA CORTINA (propriedade, como no 8.18): o bloco aplicado é o de `predimensionar` do
   próprio trecho e o trecho resultante, verificado pela análise do 8.19 (`analisar_cortina`, s
   REAL da geometria), não tem falha resolvível por D, s e armadura — só sobram as não resolvíveis
   (arqueamento sem vedação com vão admitido 0, D-69/D-100 hip. 2).
"""
import copy
import math

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import planta as PL
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
from estructo.fundacoes.cortinas.motor.cortina import predimensionamento as PD
from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
from estructo.fundacoes.cortinas.motor.cortina import vedacao as VE
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VER
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG

RUINS = (EST.NAO_ATENDE, EST.NAO_VERIFICADO)
# checks que D, s e armadura NÃO resolvem (D-100 hip. 4; predimensionamento._sugestoes)
NAO_RESOLVIVEIS = {VE.VERIF_ARQ, PRC.VERIF_CLASSE, PRC.VERIF_COBRIMENTO}


def _ap(v, ref, rel=.02):
    return abs(v - ref) <= rel * abs(ref)


def _cortina_exemplo(**mud):
    """Projeto do exemplo com o T1 em CORTINA SEM o pré-dimensionamento (bloco de fábrica)."""
    p = P.example()
    seg = p['segments'][0]
    S.trocar_tipologia(seg, 'CORTINA', predimensionar_cortina=False)
    seg['cortina'].update(mud)
    return P.validate(p)


# ============================================================================= padrões (constantes)
def test_padroes_novos_no_bloco_de_fabrica():
    # 8.25a (D-129): a viga de fábrica passou a h 0,75 (tests/test_cortina_viga_075.py); a do 8.20a
    # (h 0,65) fica em `new_cortina_820a` — entrada fixada aqui, oráculo intacto
    c = P.new_cortina_820a()
    assert c['viga']['h'] == pytest.approx(.65)
    assert c['viga']['b'] == pytest.approx(.80)
    assert c['viga']['estribo'] == dict(diameter=8., spacing=.10, ramos=3)
    assert c['viga']['pele'] == dict(n=3, diameter=12.5)
    c = P.new_cortina()
    assert c['armadura']['espiral'] == dict(diameter=10., passo=.175)
    assert c['vedacao']['barras'] == dict(diameter=8., spacing=.15)
    # o bloco de fábrica é válido no modelo
    _cortina_exemplo()


def test_bloco_anterior_guarda_os_valores_antigos_para_reverter():
    a = P.new_cortina_anterior()
    assert a['viga']['h'] == pytest.approx(.60)
    assert a['viga']['estribo']['ramos'] == 2 and a['viga']['pele']['n'] == 0
    assert a['armadura']['espiral'] == dict(diameter=6.3, passo=.15)
    assert a['vedacao']['barras'] == dict(diameter=6.3, spacing=.15)
    assert P.cortina_de_fabrica(a) and P.cortina_de_fabrica(P.new_cortina())


# ============================================================================= viga padrão (8.16)
def test_viga_padrao_atende_todos_os_checks_do_8_16_a_mao():
    # viga do 8.20a (h 0,65, pele 3 Ø12,5) fixada como entrada (8.25a, D-129), com 5 Ø16: 4 Ø16 cruzariam um ramo interno dos 4 ramos (D-165);
    # a padrão h 0,75 é conferida em tests/test_cortina_viga_075.py
    viga = P.new_cortina_820a()['viga']
    viga.update(long_sup=dict(n=5, diameter=16.), long_inf=dict(n=5, diameter=16.))
    seg = _cortina_exemplo(viga=viga)['segments'][0]
    r = VG.verificar_viga_trecho(seg)
    ruins = [(k['verificacao'], k['estado']) for k in r['checks'] if k['estado'] != EST.ATENDE]
    assert not ruins
    an = r['ancoragem']
    assert _ap(an['lb'], .5337) and _ap(an['l_disp'], .576) and an['l_disp'] >= an['lb_nec']
    assert _ap(r['As_min'], 7.80e-4) and r['As_sup'] >= r['As_min']
    assert _ap(r['As_pele_min'], 3.25e-4) and _ap(r['As_pele'], 3 * math.pi * .0125 ** 2 / 4)
    assert _ap(r['Asw_s_min'], 9.27e-4)
    assert _ap(r['d'], .584) and _ap(r['st'], .692 / 3) and r['st'] <= r['st_max']
    # b = D + 0,20 (D-78): sem aviso de largura
    assert seg['cortina']['viga']['b'] == pytest.approx(seg['cortina']['D'] + .20)


def test_viga_antiga_reprovava_ancoragem_e_ramos():
    """Contraprova (D-98 hip. 3 e 7): h 0,60 com 2 ramos e sem pele não atende."""
    a = P.new_cortina_anterior()
    seg = _cortina_exemplo(viga=a['viga'])['segments'][0]
    r = VG.verificar_viga_trecho(seg)
    ruins = {k['verificacao'] for k in r['checks'] if k['estado'] == EST.NAO_ATENDE}
    assert ruins == {VG.VERIF_ANCORAGEM, VG.VERIF_RAMOS}


# ============================================================================= espiral padrão (8.11)
def test_espiral_padrao_atende_o_minimo_do_8_11_em_D_060():
    m = P.example()['segments'][0]['materials']
    e = P.new_cortina()['armadura']['espiral']
    r = CC.verificar_cortante(10., .60, 16., .075, e['diameter'], e['passo'], m['fck'], m['fyk'],
                              m['gamma_c'], m['gamma_s'], sugerir=False)
    assert all(k['estado'] == EST.ATENDE for k in r['checks']), [k['detalhe'] for k in r['checks']]
    assert _ap(r['espiral']['Asw_s'], 6.994e-4)
    assert _ap(r['Asw_s_min'], 6.952e-4) and r['espiral']['Asw_s'] >= r['Asw_s_min']
    # contraprova: a antiga Ø6,3 c/15 não atende o mínimo
    r0 = CC.verificar_cortante(10., .60, 16., .075, 6.3, .15, m['fck'], m['fyk'], m['gamma_c'],
                               m['gamma_s'], sugerir=False)
    assert _ap(r0['espiral']['Asw_s'], 3.245e-4) and r0['espiral']['Asw_s'] < r0['Asw_s_min']


# ============================================================================= tela padrão (8.14)
def test_tela_padrao_atende_As_min_do_8_14_em_h_010():
    m = P.example()['segments'][0]['materials']
    t = P.new_cortina()['vedacao']['barras']
    l0 = VE.vao_livre_plano_medio(1.0, .60, .10)
    tc = VE.corda_plano_medio(.60, .10)
    r = VE.dimensionar_laje(1., l0, tc, .10, t, 30., m['fyk'], m['gamma_c'], m['gamma_s'],
                            m['exposure_class'], p_ser=1.)
    assert _ap(r['d'], .046) and _ap(r['Md_min'], 5.021)
    assert _ap(r['As_min'], 2.699e-4) and _ap(r['As_ef'], 3.351e-4)
    assert r['As_ef'] >= r['As_nec'] >= r['As_min'] - 1e-12
    assert r['estado'] == EST.ATENDE
    r0 = VE.dimensionar_laje(1., l0, tc, .10, dict(diameter=6.3, spacing=.15), 30., m['fyk'],
                             m['gamma_c'], m['gamma_s'], m['exposure_class'], p_ser=1.)
    assert _ap(r0['As_min'], 2.643e-4) and r0['As_ef'] < r0['As_min']


# ============================================================================= troca para CORTINA
def _esperado(p, i):
    """Pré-dimensionamento do trecho i em CORTINA, calculado à parte (bloco de fábrica)."""
    seg = copy.deepcopy(p['segments'][i])
    S.trocar_tipologia(seg, 'CORTINA', predimensionar_cortina=False)
    return PD.predimensionar(seg)


def _falhas_analise(p, i):
    a = VER.analisar_cortina(p, i)
    return [(k['verificacao'], k['estado']) for k in a['geotecnia']['checks'] + a['estrutura']['checks']
            if k['estado'] in RUINS]


def _confere_aplicado(c, r):
    s = r['cortina']
    assert c['D'] == s['D'] and c['s'] == s['s'] and c['D_primaria'] == s['D_primaria']
    assert c['armadura'] == s['armadura'] and c['viga'] == s['viga']
    if r['resumo']['tela'] is not None:
        assert c['vedacao']['barras'] == s['vedacao']['barras']


def test_troca_pela_tabela_aplica_o_predim_e_so_sobra_o_nao_resolvivel():
    p = P.example()
    p['segments'][0]['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados (vão 0); oráculo intacto
    # 8.35 (D-147) fixava aqui "deslocamento não governa" (δ fora da busca). Desde o 8.36a (D-152,
    # opção (a), decidido pelo engenheiro em 2026-10-28) o deslocamento entra na busca e a chave não
    # é mais necessária: o conjunto não resolvível (só o arqueamento) fica intacto sem ela
    r = _esperado(p, 0)
    assert r['encontrou']
    linhas = [dict(name=s['name'], base_level=s['base_level'],
                   wall_height=s['section']['wall_height'], typology=s['typology'],
                   fill_side=s['fill_side']) for s in p['segments']]
    linhas[0]['typology'] = 'CORTINA'
    msgs = []
    q = PL.aplicar_tabela_trechos(p, linhas, mensagens=msgs)
    c = q['segments'][0]['cortina']
    _confere_aplicado(c, r)
    assert not P.cortina_de_fabrica(c)
    assert len(msgs) == 1 and 'pré-dimensionamento da cortina aplicado' in msgs[0]
    # padrão ESPACADA sem vedação com vão admitido 0: só o arqueamento sobra (não resolvível)
    falhas = _falhas_analise(q, 0)
    assert falhas and {v for v, _ in falhas} <= NAO_RESOLVIVEIS, falhas
    assert 'arqueamento' in msgs[0]
    # os outros trechos e a entrada não mudam
    assert p['segments'][0]['typology'] == 'L-INT'
    assert q['segments'][1] == p['segments'][1]


def test_troca_com_vao_admitido_atende_tudo_na_analise_8_19():
    p = P.example()
    p['segments'][0]['criteria']['cortina']['vao_livre_sem_vedacao'] = .40
    # 8.36 (P6; D-152): o M de serviço do passivo pleno deixou o ELS-W de segurar s (0,60 → 0,75) e
    # o deslocamento, então fora da busca, passava a 50,9 > 45,0 mm. Desde o 8.36a (D-152, dúvida 2,
    # opção (a), decidido pelo engenheiro em 2026-10-28) o deslocamento entra na busca: a propriedade
    # "a troca atende tudo" vale SEM o "deslocamento não governa" (que estava fixado aqui no 8.36).
    p = P.validate(p)
    r = _esperado(p, 0)
    assert r['encontrou'] and r['atende']
    seg = p['segments'][0]
    msgs = S.trocar_tipologia(seg, 'CORTINA')
    _confere_aplicado(seg['cortina'], r)
    p = P.validate(p)
    assert _falhas_analise(p, 0) == []
    assert 'Ainda não atende' not in msgs[0]


def test_vedacao_editada_no_bloco_nao_recebe_o_predim():
    """O tipo de vedação é do bloco (editar tira de fábrica): com o bloco editado nada é aplicado."""
    p = P.example()
    p['segments'][0]['cortina']['vedacao']['tipo'] = 'concreto_projetado'
    p = P.validate(p)
    antes = copy.deepcopy(p['segments'][0]['cortina'])
    seg = p['segments'][0]
    msgs = S.trocar_tipologia(seg, 'CORTINA')
    assert seg['cortina'] == antes
    assert 'mantido sem mudança' in msgs[0]


@pytest.mark.parametrize('mud', [dict(D=.80), dict(H=4.5), dict(tipo='JUSTAPOSTA', s=.62)])
def test_bloco_editado_nao_e_sobrescrito(mud):
    p = P.example()
    seg = p['segments'][0]
    seg['cortina'].update(mud)
    if 'D' in mud:
        seg['cortina']['viga']['b'] = 1.0
    p = P.validate(p)
    seg = p['segments'][0]
    antes = copy.deepcopy(seg['cortina'])
    msgs = S.trocar_tipologia(seg, 'CORTINA')
    assert seg['cortina'] == antes and seg['typology'] == 'CORTINA'
    assert 'editados' in msgs[0]


def test_ida_e_volta_nao_reaplica():
    p = P.example()
    seg = p['segments'][0]
    S.trocar_tipologia(seg, 'CORTINA')
    aplicado = copy.deepcopy(seg['cortina'])
    S.trocar_tipologia(seg, 'L-INT')
    msgs = S.trocar_tipologia(seg, 'CORTINA')
    assert seg['cortina'] == aplicado and 'editados' in msgs[0]


def test_bloco_de_fabrica_antigo_tambem_recebe_o_predim():
    p = P.example()
    p['segments'][0]['cortina'] = P.new_cortina_anterior()
    p = P.validate(p)
    r = _esperado(p, 0)
    seg = p['segments'][0]
    S.trocar_tipologia(seg, 'CORTINA')
    _confere_aplicado(seg['cortina'], r)


def test_sem_solucao_mantem_os_padroes_e_avisa():
    p = P.example()
    p['segments'][0]['soil']['q'] = 150.          # sobrecarga que nenhum D até 1,20 m resolve
    p = P.validate(p)
    seg = p['segments'][0]
    antes = copy.deepcopy(seg['cortina'])
    msgs = S.trocar_tipologia(seg, 'CORTINA')
    assert seg['cortina'] == antes and P.cortina_de_fabrica(seg['cortina'])
    assert 'não achou' in msgs[0] and 'mantidos os padrões' in msgs[0]


def test_chave_de_reversao_desliga_o_predim():
    p = P.example()
    seg = p['segments'][0]
    antes = copy.deepcopy(seg['cortina'])
    assert S.trocar_tipologia(seg, 'CORTINA', predimensionar_cortina=False) == []
    assert seg['cortina'] == antes


def test_trocas_entre_muros_devolvem_lista_vazia():
    p = P.example()
    assert S.trocar_tipologia(p['segments'][0], 'L-EXT') == []


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
