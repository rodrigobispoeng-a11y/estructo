"""Item 8.25a: viga de coroamento padrão com h 0,75 m (decisão do engenheiro, 2026-10-27 — D-129).

Motivo: no padrão de detalhe do FundaCalc (D-124) a longitudinal N2 da estaca tem arranque de
40·Øl na viga, arredondado para cima a 5 cm. Com a viga do 8.20a (h 0,65) o arranque não cabia no
comprimento disponível da verificação da viga (D-98 hip. 3), e toda cortina nova nascia com a
pendência "aumentar h da viga ou reduzir o arranque".

ORÁCULOS À MÃO (materiais do exemplo: C30, CA-50, γc 1,4, γs 1,15, CAA II, cobrimento da viga
c = cover_soil = 50 mm; estaca D 0,60, 8 Ø16, espiral Ø10, cobrimento 75 mm):

1) ARRANQUE da N2 (FundaCalc, D-124): 40·Ø16 = 40·1,6 = 64 cm → múltiplo de 5 acima: 65 cm.
   ℓ_disp = h − c − Øt − Ø_sup:
   - h 0,65 (8.20a, Ø8, Ø16): 65 − 5 − 0,8 − 1,6 = 57,6 cm < 65 → pendência (D-124);
   - h 0,75 (8.25a): 75 − 5 − 0,8 − 1,6 = 67,6 cm ≥ 65 → sem pendência.
2) VIGA PADRÃO b 0,80 × h 0,75 (NBR 6118:2026, item 8.16):
   - ancoragem reta Ø16: ℓb = (Ø/4)·fyd/fbd = 4·434,78/3,2585 = 533,7 mm (fctd = 0,21·30^(2/3)/1,4
     = 1,4482; fbd = 2,25·1,4482 = 3,2585 MPa) ≤ ℓ_disp 0,676 m;
   - As,mín por face (17.3.5.2.1, Tab. 17.3, C30 0,150 %): 0,0015·0,80·0,75 = 9,00 cm². 4 Ø16 =
     8,04 cm² NÃO atende (por isso o padrão passa a 5 Ø16 = 5·2,0106 = 10,05 cm²);
     livre (0,80 − 2·0,05 − 2·0,008 − 5·0,016)/4 = 0,604/4 = 0,151 m ≥ máx(2 cm; Ø);
     As + As' = 20,1 cm² ≤ 4 %·0,80·0,75 = 240 cm²;
   - pele (17.3.5.2.3, h > 0,60): mín(0,10 %·0,80·0,75 = 6,00; 5 cm²/m·0,75 = 3,75) = 3,75 cm².
     3 Ø12,5 = 3·1,2272 = 3,68 cm² NÃO atende; 4 Ø12,5 = 4,91 cm² atende. Espaçamento entre os eixos
     das longitudinais: z_inf = 0,05 + 0,008 + 0,008 = 0,066; z_sup = 0,75 − 0,066 = 0,684;
     (0,684 − 0,066)/(4 + 1) = 0,618/5 = 0,1236 m ≤ 0,20 (com 2 barras: 0,206 > 0,20);
   - estribo mínimo (17.4.1.1.1): fctm = 0,3·30^(2/3) = 2,8965; 0,2·2,8965/500·0,80 = 9,27 cm²/m ≤
     3·0,5027/0,10 = 15,08 cm²/m; Øt 8 ≤ b/10 = 80 mm;
   - d = 0,75 − 0,05 − 0,008 − 0,016/2 = 0,684 m; s 0,10 ≤ mín(0,6·0,684 = 0,410; 0,30);
     st (3 ramos) = (0,80 − 2·0,05 − 0,008)/2 = 0,346 ≤ d. Com 2 ramos: 0,692 > 0,684 — continua
     exigindo 3 ramos;
   - cabeça: r_s + Ø/2 = (0,30 − 0,075 − 0,010 − 0,008) + 0,008 = 0,215 ≤ b/2 − c − Øt = 0,342.
3) PRÉ-DIMENSIONAMENTO (8.18, D-102 + D-129): ℓ_disp ≥ arranque. Com Ø16 o menor ℓ_disp possível
   em h 0,70 usa o menor estribo (Ø5) e a menor longitudinal (Ø10) da busca: 0,70 − 0,05 − 0,005 −
   0,010 = 0,635 m < 0,65 → h ≥ 0,75. Ø20: arranque 40·2,0 = 80 cm; h 0,85 dá no máximo 0,85 − 0,05
   − 0,005 − 0,010 = 0,785 < 0,80 → h ≥ 0,90. Ø12,5: 40·1,25 = 50 cm, ℓ_disp(0,60) ≥ 0,60 − 0,05 −
   0,0125 − 0,025 = 0,5125 ≥ 0,50 → a regra não sobe h.
"""
import copy
import math

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import planta as PL
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import detalhamento as CD
from estructo.fundacoes.cortinas.motor.cortina import predimensionamento as PD
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG

ARRANQUE_PEND = 'arranque de 40·Ø'


def _ap(v, ref, rel=.02):
    return abs(v - ref) <= rel * abs(ref)


def _arranque_mao(phi_mm):
    """40·Ø em cm, para cima a múltiplo de 5 cm (FundaCalc, D-124) — à mão, sem o código."""
    return math.ceil(40. * phi_mm / 10. / 5. - 1e-9) * 5.


def _projeto_cortina(predim):
    p = P.example()
    S.trocar_tipologia(p['segments'][0], 'CORTINA', predimensionar_cortina=predim)
    return P.validate(p)


def _pendencias_arranque(p, i=0):
    det = CD.detalhar_trecho(p, i)
    assert det['quantificado'], det['motivo']
    return [t for t in det['pendencias'] if ARRANQUE_PEND in t]


# 8.20a, bloco de fábrica gravado em arquivo (literal, NÃO lido do código)
BLOCO_820A = dict(
    tipo='ESPACADA', processo='helice_continua', D=.60, D_primaria=None, s=1.00, H=3.0,
    arrasamento=None, ficha_modo='calculada', ficha=None,
    vedacao=dict(tipo='nenhuma', espessura=.10, fck=30., barras=dict(diameter=8., spacing=.15),
                 cota_fim=None),
    viga=dict(b=.80, h=.65, long_sup=dict(n=4, diameter=16.), long_inf=dict(n=4, diameter=16.),
              estribo=dict(diameter=8., spacing=.10, ramos=3), pele=dict(n=3, diameter=12.5)),
    armadura=dict(n=8, diameter=16., espiral=dict(diameter=10., passo=.175), cobrimento=.075,
                  comprimento_armado=None),
    na_contido=None, na_escavado=None, provisoria=False, apoios=[])


# ============================================================================= (a) sem pendência
def test_arranque_a_mao():
    assert _arranque_mao(16.) == 65. and CD.arranque_cm(16.) == pytest.approx(65.)
    assert CD.arranque_cm(20.) == pytest.approx(80.) and CD.arranque_cm(12.5) == pytest.approx(50.)


def test_padrao_de_fabrica_h_075():
    c = P.new_cortina()
    v = c['viga']
    assert v['h'] == pytest.approx(.75) and v['b'] == pytest.approx(.80)
    assert v['long_sup'] == v['long_inf'] == dict(n=5, diameter=16.)
    assert v['estribo'] == dict(diameter=8., spacing=.10, ramos=4)
    assert v['pele'] == dict(n=4, diameter=12.5)


def test_cortina_de_fabrica_sem_pendencia_do_arranque():
    p = _projeto_cortina(False)
    seg = p['segments'][0]
    assert P.cortina_de_fabrica(seg['cortina'])
    an = CD.ancoragem_na_viga(seg)
    assert an['l_disp'] == pytest.approx(.75 - .05 - .008 - .016)          # 0,676 m
    assert _ap(an['l_disp'] * 100., 67.6) and an['l_disp'] * 100. >= _arranque_mao(16.)
    assert _pendencias_arranque(p) == []


def test_contraprova_bloco_820a_tinha_a_pendencia():
    p = P.example()
    seg = p['segments'][0]
    S.trocar_tipologia(seg, 'CORTINA', predimensionar_cortina=False)
    seg['cortina'] = copy.deepcopy(BLOCO_820A)
    p = P.validate(p)
    an = CD.ancoragem_na_viga(p['segments'][0])
    assert _ap(an['l_disp'] * 100., 57.6)
    pend = _pendencias_arranque(p)
    assert len(pend) == 1 and '57,6' in pend[0]


def test_cortina_predimensionada_na_troca_sem_pendencia_do_arranque():
    p = _projeto_cortina(True)
    c = p['segments'][0]['cortina']
    assert not P.cortina_de_fabrica(c)                 # recebeu a sugestão do 8.18
    an = CD.ancoragem_na_viga(p['segments'][0])
    assert an['l_disp'] * 100. >= _arranque_mao(c['armadura']['diameter']) - 1e-9
    assert _pendencias_arranque(p) == []


def test_cortina_pela_tabela_da_planta_sem_pendencia_do_arranque():
    p = P.example()
    linhas = [dict(name=s['name'], base_level=s['base_level'],
                   wall_height=s['section']['wall_height'], typology=s['typology'],
                   fill_side=s['fill_side']) for s in p['segments']]
    linhas[0]['typology'] = 'CORTINA'
    q = PL.aplicar_tabela_trechos(p, linhas, mensagens=[])
    assert _pendencias_arranque(q) == []


# ============================================================================= (b) checks do 8.16
def test_viga_padrao_atende_todos_os_checks_do_8_16_a_mao():
    seg = _projeto_cortina(False)['segments'][0]
    r = VG.verificar_viga_trecho(seg)
    ruins = [(k['verificacao'], k['estado']) for k in r['checks'] if k['estado'] != EST.ATENDE]
    assert not ruins, ruins
    an = r['ancoragem']
    assert _ap(an['lb'], .5337) and _ap(an['l_disp'], .676) and an['l_disp'] >= an['lb_nec']
    assert _ap(r['As_min'], 9.00e-4) and _ap(r['As_sup'], 10.05e-4) and _ap(r['As_inf'], 10.05e-4)
    assert _ap(r['s_livre'], (.4 - (.054 + .692 / 3 + .012)) - .016)   # barras nos cantos dos estribos (D-165): 8,73 cm
    assert _ap(r['As_pele_min'], 3.75e-4) and _ap(r['As_pele'], 4.909e-4)
    assert _ap(r['s_pele'], .1236) and r['s_pele'] <= .20
    assert _ap(r['Asw_s_min'], 9.27e-4) and _ap(r['Asw_s'], 20.11e-4)
    assert _ap(r['d'], .684) and _ap(r['s_max'], .30)
    assert _ap(r['st'], .692 / 3) and _ap(r['st_max'], .684)


def test_contraprova_h_075_com_armaduras_do_820a_reprova_minima_e_pele():
    """4 Ø16 (8,04 < 9,00) e 3 Ø12,5 (3,68 < 3,75) não atendem com h 0,75 (oráculo 2)."""
    p = _projeto_cortina(False)
    v = p['segments'][0]['cortina']['viga']
    v.update(long_sup=dict(n=4, diameter=16.), long_inf=dict(n=4, diameter=16.),
             pele=dict(n=3, diameter=12.5))
    p = P.validate(p)
    r = VG.verificar_viga_trecho(p['segments'][0])
    ruins = {k['verificacao'] for k in r['checks'] if k['estado'] == EST.NAO_ATENDE}
    assert ruins == {VG.VERIF_AS_MIN_SUP, VG.VERIF_AS_MIN_INF, VG.VERIF_PELE}


def test_contraprova_2_ramos_ainda_reprova_com_h_075():
    p = _projeto_cortina(False)
    p['segments'][0]['cortina']['viga']['estribo']['ramos'] = 2
    p = P.validate(p)
    r = VG.verificar_viga_trecho(p['segments'][0])
    ruins = {k['verificacao'] for k in r['checks'] if k['estado'] == EST.NAO_ATENDE}
    assert ruins == {VG.VERIF_RAMOS} and _ap(r['st'], .692)


# ============================================================================= (c) arquivo 8.20a
def test_bloco_de_fabrica_e_reconhecido():
    assert P.cortina_de_fabrica(P.new_cortina())
    # o 8.20a deixou de ser reconhecido (D-165: sem compatibilidade com arquivo antigo); editado em qualquer número deixa de ser de fábrica
    assert not P.cortina_de_fabrica(copy.deepcopy(BLOCO_820A))
    b = P.new_cortina()
    b['viga']['h'] = .70
    assert not P.cortina_de_fabrica(b)
    # o anterior ao 8.20a continua reconhecido (h 0,60, 4 Ø16, 2 ramos, sem pele)
    a = P.new_cortina_anterior()
    assert a['viga']['h'] == pytest.approx(.60)
    assert a['viga']['long_sup'] == dict(n=4, diameter=16.) and a['viga']['estribo']['ramos'] == 2
    assert P.cortina_de_fabrica(a)


def test_bloco_de_fabrica_recebe_o_predim_na_troca():
    p = P.example()
    p['segments'][0]['cortina'] = P.new_cortina()
    p = P.validate(p)
    seg = copy.deepcopy(p['segments'][0])
    S.trocar_tipologia(seg, 'CORTINA', predimensionar_cortina=False)
    esperado = PD.predimensionar(seg)
    seg = p['segments'][0]
    S.trocar_tipologia(seg, 'CORTINA')
    assert seg['cortina']['viga'] == esperado['cortina']['viga']
    # a sugestão escolhe a própria bitola da estaca (no exemplo, Ø10: arranque 40 cm, h 0,60 serve);
    # o arranque dela cabe na viga sugerida
    v, a = seg['cortina']['viga'], seg['cortina']['armadura']
    ldisp = v['h'] - .05 - (v['estribo']['diameter'] + v['long_sup']['diameter']) / 1000.
    assert ldisp * 100. >= _arranque_mao(a['diameter']) - 1e-9


# ============================================================================= (d) busca do 8.18
@pytest.mark.parametrize('phi, h_esperado', [(16., .75), (20., .90), (12.5, .60)])
def test_busca_da_viga_respeita_o_arranque(phi, h_esperado):
    m = P.example()['segments'][0]['materials']
    est = dict(P.new_cortina()['armadura'], diameter=phi)
    viga, res = PD.sugerir_viga(.60, .60, est, m)
    assert res['estado'] == EST.ATENDE
    v = viga
    ldisp = v['h'] - m['cover_soil'] - (v['estribo']['diameter'] + v['long_sup']['diameter']) / 1000.
    assert ldisp * 100. >= _arranque_mao(phi) - 1e-9
    assert v['h'] == pytest.approx(h_esperado)
    assert res['ancoragem']['l_disp'] == pytest.approx(ldisp)


def test_busca_sem_h_que_comporte_o_arranque_marca_a_falha():
    """Revisão do 8.25a: com Ø16 o arranque é 65 cm e o maior ℓ_disp em h 0,70 é
    0,70 − 0,05 − 0,005 − 0,010 = 0,635 < 0,65 → limitando a busca a h_max 0,70 nenhuma altura
    serve; a última tentativa NÃO pode sair como "Atende" (falha silenciosa)."""
    m = P.example()['segments'][0]['materials']
    est = dict(P.new_cortina()['armadura'], diameter=16.)
    viga, res = PD.sugerir_viga(.60, .60, est, m, h_max=.70)
    assert viga['h'] == pytest.approx(.70)
    assert res['arranque_ok'] is False
    assert res['estado'] != EST.ATENDE
    _, ok = PD.sugerir_viga(.60, .60, est, m)
    assert ok['arranque_ok'] is True


@pytest.mark.parametrize('D', [.40, .60, .80, 1.00])
def test_busca_nunca_devolve_ldisp_menor_que_arranque(D):
    m = P.example()['segments'][0]['materials']
    for phi in (12.5, 16., 20., 25.):
        est = dict(P.new_cortina()['armadura'], diameter=phi)
        viga, res = PD.sugerir_viga(D, D, est, m)
        ldisp = viga['h'] - m['cover_soil'] - (viga['estribo']['diameter']
                                               + viga['long_sup']['diameter']) / 1000.
        assert ldisp * 100. >= _arranque_mao(phi) - 1e-9, (D, phi, viga)
        assert res['estado'] == EST.ATENDE, (D, phi)


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
