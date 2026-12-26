"""Item 8.33 — P3 da especificação `docs/MELHORIAS_CORTINAS.md`: γc por tipo de estaca, Tabela 4
completa da NBR 6122:2022 (8.6.3 e Tabela 4; valores conferidos pelo engenheiro no texto oficial —
D-143 q.7) e notas a, b e c (D-143 q.2; D-145).

ORÁCULO 1 — a TABELA da especificação (P3, "Tabela a implementar"), transcrita aqui SEM passar pelo
código (13 linhas, chave tipo + CAA):

  tipo                                         CAA      classe  γc   arm.mín  compr. útil  σ sem armar
  hélice contínua / de deslocamento / trado    I, II    C30     2,7  0,4 %    4,0 m        6,0 MPa
    segmentado                                 III, IV  C40     3,6  0,4 %    4,0 m        6,0 MPa
  escavada sem fluido                          I, II    C25     3,1  0,4 %    2,0 m        5,0 MPa
                                               III, IV  C40     5,0  0,4 %    2,0 m        5,0 MPa
  escavada com fluido                          I, II    C30     2,7  0,4 %    4,0 m        6,0 MPa
                                               III, IV  C40     3,6  0,4 %    4,0 m        6,0 MPa
  Strauss                                      I, II    20 MPa  2,5  0,4 %    2,0 m        5,0 MPa
  Franki                                       I a IV   20 MPa  1,8  0,4 %    integral     —
  tubulão não encamisado                       I, II    C25     2,2  0,4 %    3,0 m        5,0 MPa
                                               III, IV  C40     3,6  0,4 %    3,0 m        5,0 MPa
  raiz                                         I a IV   20 MPa  1,6  0,4 %    integral     —
  microestaca                                  I a IV   20 MPa  1,8  0,4 %    integral     —
  estaca trado vazado segmentado               I a IV   20 MPa  1,8  0,4 %    integral     —

  Processos dos arquivos antigos (continuam válidos): 'helice_continua' → hélice; 'estacao_fluido'
  → escavada com fluido; 'escavada_sem_fluido' → escavada sem fluido.

ORÁCULO 2 — "Seção T1 (P3)" da especificação (D 0,60; 12 Ø20; c 45 mm; espiral Ø10 c/12,5; hélice
CAA II; C30), lida do arquivo do engenheiro `tests/dados/t1_melhorias_cortina.json`. Tolerância da
especificação: ±2 % em M_Rd, ±3 % em V.

  γc   M_Rd (kN·m)  x/d
  2,7  308          0,49
  1,8  328          0,43
  1,4  342          0,40      V_Rd3 (Feltham, γc 2,7) = 275,5 kN

  Conferência à mão do V_Rd3 (NBR 6118:2026, 17.4.2.2; Feltham 2004: bw = D, d = 0,45·D + 0,64·r_s):
    r_s = 0,30 − 0,045 − 0,010 − 0,010 = 0,235 m; d = 0,27 + 0,1504 = 0,4204 m; bw·d = 0,25224 m²
    fctm = 0,3·30^(2/3) = 2,89647 MPa; fctd = 0,7·2,89647/2,7 = 0,750937 MPa
    Vc0 = 0,6·750,937·0,25224 = 113,65 kN
    espiral: r_esp = 0,30 − 0,045 − 0,005 = 0,25 m; tan β = 0,125/(2π·0,25) = 0,0795775,
      cos β = 0,996849; Asw,ef = 2·0,785398 cm²·(π/4)·0,996849 = 1,22981 cm² → /s = 9,83850 cm²/m
    Vsw = 9,83850e-4·0,9·0,4204·434 782,6 = 161,85 kN → VRd3 = 275,50 kN (oráculo 275,5)

ORÁCULO 3 — "Seção MOOV (P3)": D 0,50; 13 Ø12,5; c 40 mm; estribo Ø6,3; escavada sem fluido CAA II.
  γc 3,1 → M_Rd 115 kN·m, x/d 0,45;  γc 1,4 → M_Rd 130 kN·m, x/d 0,34.
  A especificação não dá o fck da MOOV. Investigação (D-145): o oráculo fecha com fck = 30 MPa
  (115,3 e 128,3 kN·m na pior orientação); com a classe da linha (C25, regra fck,calc = mín(fck;
  classe)) daria 112,2 kN·m com γc 3,1 (−2,4 %, fora dos 2 %). O teste usa os ganchos `fck=30` e
  `gamma_c=` (o oráculo NÃO foi alterado); a divergência fica registrada na D-145.
  x/d: o oráculo coincide com o x/d da orientação θ0 = π/n das barras (a que o engenheiro usou nos
  dois casos); o app mostra a PIOR orientação e o x/d é só informativo (D-139).

ORÁCULO 4 — nota c, só aço acima de 6 % (NBR 6122:2022, Tab. 4, nota c): D 0,30; c 25 mm; espiral
Ø5; 10 Ø25 (As = 49,087 cm²; Ac = 706,86 cm²; ρ = 6,94 % > 6 %), CA-50 (fyd 434,783 MPa,
Es 210 GPa), concreto DESPREZADO. Barras simétricas ao eixo de flexão nas duas orientações
(n par) → com N = 0 e só aço a linha neutra passa no centro, x = R = 0,15 m; εc = εcu = 3,5 ‰ na
borda (domínio 3: x > x23 = 3,5/13,5·d); r_s = 0,15 − 0,025 − 0,005 − 0,0125 = 0,1075 m;
ε_i = 3,5 ‰·v_i/0,15; σ_i = mín(Es·ε_i; fyd); M = 2·Σ_lado A·σ_i·v_i (os dois lados iguais).
  θ0 = 0: v = 0,1075 (×1), 0,0869693 (×2), 0,0332193 (×2) por lado
     ε = 2,508 ‰ (escoa: 434,783), 2,02928 ‰ (426,149 MPa), 0,775117 ‰ (162,775 MPa)
     Σ = 434,783·0,1075 + 2·426,149·0,0869693 + 2·162,775·0,0332193 = 46,7392 + 74,1235 + 10,8145
       = 131,677 → M = 2·131,677·4,90874 cm²·0,1 = 129,27 kN·m
  θ0 = π/10: v = 0,102239 (×2), 0,0631869 (×2), 0 (×1) por lado
     ε = 2,38558 ‰ (escoa), 1,47436 ‰ (309,616 MPa)
     Σ = 2·434,783·0,102239 + 2·309,616·0,0631869 = 88,9034 + 39,1274 = 128,031
       → M = 2·128,031·0,490874 = 125,69 kN·m  →  MRd (pior) = 125,69 kN·m

ORÁCULO 5 — nota a (comprimento armado necessário, função pura): diagrama z = 0..5 m,
M = 0, 10, 30, 20, −5, 0 kN·m → Mmáx em z = 2; M troca de sinal entre z = 3 (20) e z = 4 (−5):
z(M = 0) = 3 + 20/25 = 3,8 m; ℓb = 1,0 m → 4,8 m ≤ pé (5,0); cabeça em 0,5 m → L = 4,3 m.
  ℓb do T1 (NBR 6118:2026, 9.4.2.4; boa aderência — barras verticais, 9.3.1; concreto da estaca,
  fck 30 / γc 2,7): fctd = 0,750937 MPa; fbd = 2,25·1·1·0,750937 = 1,689608 MPa;
  ℓb = 0,020/4·434,783/1,689608 = 1,28664 m (≥ 25Ø = 0,50).
  No T1 o M só volta a zero no pé (z 11,264 m): L = mín(11,264 + 1,287; 11,264) − 0,75 = 10,514 m
  (a estaca inteira, do arrasamento a 0,75 m ao pé) → sem aviso com o limite de 12 m; com 10 m, aviso.
"""
import copy
import json
import math
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as V
from estructo.fundacoes.cortinas.motor.cortina import processo as PR
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as S
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC

ARQ = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'


def _rel(v, ref):
    return abs(v - ref) / abs(ref)


# ============================================================ oráculo 1: a tabela da especificação
ESPEC = [
    # tipo, CAAs, classe, γc, ρ mín, comprimento útil mín. (None = integral), σ sem armar (None = —)
    ('helice', ('I', 'II'), 30., 2.7, .004, 4.0, 6.0),
    ('helice', ('III', 'IV'), 40., 3.6, .004, 4.0, 6.0),
    ('escavada_sem_fluido', ('I', 'II'), 25., 3.1, .004, 2.0, 5.0),
    ('escavada_sem_fluido', ('III', 'IV'), 40., 5.0, .004, 2.0, 5.0),
    ('escavada_com_fluido', ('I', 'II'), 30., 2.7, .004, 4.0, 6.0),
    ('escavada_com_fluido', ('III', 'IV'), 40., 3.6, .004, 4.0, 6.0),
    ('strauss', ('I', 'II'), 20., 2.5, .004, 2.0, 5.0),
    ('franki', ('I', 'II', 'III', 'IV'), 20., 1.8, .004, None, None),
    ('tubulao_nao_encamisado', ('I', 'II'), 25., 2.2, .004, 3.0, 5.0),
    ('tubulao_nao_encamisado', ('III', 'IV'), 40., 3.6, .004, 3.0, 5.0),
    ('raiz', ('I', 'II', 'III', 'IV'), 20., 1.6, .004, None, None),
    ('microestaca', ('I', 'II', 'III', 'IV'), 20., 1.8, .004, None, None),
    ('trado_vazado_segmentado', ('I', 'II', 'III', 'IV'), 20., 1.8, .004, None, None),
]


def test_tabela_4_tem_as_13_linhas_da_especificacao():
    assert len(PR.LINHAS_TAB4) == 13
    for lin, (tipo, caas, classe, gc, rho, comp, sig) in zip(PR.LINHAS_TAB4, ESPEC):
        assert lin['tipo'] == tipo and tuple(lin['caa']) == caas
        assert lin['classe'] == classe and lin['gamma_c'] == gc and lin['rho_min'] == rho
        assert lin['comprimento_util_min'] == comp and lin['tensao_sem_armar'] == sig
    # notas: a (hélice, escavada com fluido), b (Strauss, Franki)
    assert {t for t, *_ in ESPEC if 'a' in PR.notas_tipo(t)} == {'helice', 'escavada_com_fluido'}
    assert {t for t, *_ in ESPEC if 'b' in PR.notas_tipo(t)} == {'strauss', 'franki'}


@pytest.mark.parametrize('tipo, caas, classe, gc, rho, comp, sig', ESPEC)
def test_linha_por_tipo_e_caa(tipo, caas, classe, gc, rho, comp, sig):
    proc = next(p for p, t in PR.PROCESSO_TIPO.items() if t == tipo)
    for caa in caas:
        lim = PR.limites_processo(proc, caa)
        assert lim['admitida'] and lim['classe'] == classe and lim['gamma_c'] == gc
        assert lim['rho_min'] == rho and lim['comprimento_util_min'] == comp
        assert lim['tensao_sem_armar'] == sig and lim['gamma_s'] == 1.15


def test_processos_antigos_mapeados_e_chaves_novas_validas():
    assert PR.PROCESSO_TIPO['helice_continua'] == 'helice'
    assert PR.PROCESSO_TIPO['estacao_fluido'] == 'escavada_com_fluido'
    assert PR.PROCESSO_TIPO['escavada_sem_fluido'] == 'escavada_sem_fluido'
    assert PR.PROCESSO_TIPO['helice_deslocamento'] == PR.PROCESSO_TIPO['trado_segmentado'] == 'helice'
    novos = {'helice_deslocamento', 'trado_segmentado', 'strauss', 'franki', 'tubulao_nao_encamisado',
             'raiz', 'microestaca', 'trado_vazado_segmentado'}
    assert set(PR.PROCESSO_TIPO) == set(P.PROCESSOS_CORTINA) == novos | {
        'helice_continua', 'estacao_fluido', 'escavada_sem_fluido'}
    # os 13 tipos × CAA cobertos; cada processo valida no projeto
    for proc in P.PROCESSOS_CORTINA:
        p = P.example()
        s = p['segments'][0]
        s['typology'] = 'CORTINA'
        s['cortina'].update(tipo='JUSTAPOSTA', s=.60, processo=proc)
        assert P.validate(p)['segments'][0]['cortina']['processo'] == proc


def test_fonte_sem_a_conferir():
    assert 'NBR 6122:2022, 8.6.3 e Tabela 4' in PR.FONTE_TAB4
    assert 'a conferir' not in PR.FONTE_TAB4 and 'Projeto de Revisão' not in PR.FONTE_TAB4
    assert 'a conferir' not in PR.FONTE_COMPR


def test_strauss_nao_admitida_em_caa_iii():
    lim = PR.limites_processo('strauss', 'III')
    assert not lim['admitida']
    s = _seg('strauss', fck=40., caa='III')
    par = PR.parametros_estruturais(s)
    ck = [c for c in par['checks'] if c['verificacao'] == PR.VERIF_CAA][0]
    assert ck['estado'] == EST.NAO_ATENDE


# ============================================================ regras
def _seg(processo='helice_continua', fck=30., gamma_c=1.4, caa='II'):
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['cortina'].update(tipo='JUSTAPOSTA', s=0.60, processo=processo)
    m = s['materials']
    m.update(fck=fck, gamma_c=gamma_c, exposure_class=caa)
    if caa in ('III', 'IV'):
        m['cover_free'] = max(m['cover_free'], .05)
        m['cover_soil'] = max(m['cover_soil'], .05)
    return P.validate(p)['segments'][0]


@pytest.mark.parametrize('proc, gc, classe', [
    ('raiz', 1.6, 20.), ('franki', 1.8, 20.), ('strauss', 2.5, 20.), ('microestaca', 1.8, 20.),
    ('tubulao_nao_encamisado', 2.2, 25.), ('trado_vazado_segmentado', 1.8, 20.)])
def test_gamma_c_e_fck_de_calculo_pela_linha(proc, gc, classe):
    par = PR.parametros_estruturais(_seg(proc, fck=30.))
    assert par['gamma_c_calc'] == gc and par['origem_gamma_c'] == 'processo'
    assert par['fck_calc'] == classe                       # mín(30; classe)
    assert math.isclose(par['fcd'], classe / gc, rel_tol=1e-12)


def test_fck_abaixo_da_classe_avisa():
    par = PR.parametros_estruturais(_seg('helice_continua', fck=25.))
    assert any('abaixo da classe' in a and 'C30' in a for a in par['avisos'])
    ck = [c for c in par['checks'] if c['verificacao'] == PR.VERIF_CLASSE][0]
    assert ck['estado'] == EST.NAO_ATENDE           # D-95 hip. 3 mantida (D-145)
    assert not any('abaixo da classe' in a for a in PR.parametros_estruturais(_seg())['avisos'])


def test_nota_b_strauss_e_franki_diametro_externo():
    for proc in ('strauss', 'franki'):
        par = PR.parametros_estruturais(_seg(proc))
        assert any('diâmetro externo do revestimento' in a for a in par['avisos'])
    assert not any('revestimento' in a for a in PR.parametros_estruturais(_seg())['avisos'])


# ------------------------------------------------------------ nota a
def test_comprimento_armado_necessario_funcao_pura():
    r = PR.comprimento_armado_necessario([0, 1, 2, 3, 4, 5], [0, 10, 30, 20, -5, 0], z_cabeca=.5,
                                         lb=1.0, z_pe=5.)
    assert r['z_Mmax'] == 2 and math.isclose(r['z_M0'], 3.8, rel_tol=1e-12)
    assert math.isclose(r['L'], 4.3, rel_tol=1e-12)
    # sem troca de sinal: M = 0 só no pé; limitado à estaca
    r2 = PR.comprimento_armado_necessario([0, 1, 2, 3], [0, 10, 5, 0], z_cabeca=0., lb=1., z_pe=3.)
    assert r2['z_M0'] == 3 and r2['L'] == 3.


def test_nota_a_aviso_quando_passa_do_limite():
    a = PR.aviso_nota_a('helice_continua', 12.5, 12.)
    assert a is not None and '12,50' in a and '12,00' in a
    assert PR.aviso_nota_a('helice_continua', 11.9, 12.) is None
    assert PR.aviso_nota_a('estacao_fluido', 12.5, 12.) is not None       # escavada com fluido
    assert PR.aviso_nota_a('escavada_sem_fluido', 30., 12.) is None        # sem nota a


def test_limite_de_introducao_padrao_12_m_editavel():
    cc = P.new_criteria_cortina()
    assert cc['comprimento_introducao_armadura'] == 12.0
    p = json.loads(ARQ.read_text(encoding='utf-8'))
    assert 'comprimento_introducao_armadura' not in p['segments'][0]['criteria']['cortina']
    q = P.validate(p)                                     # arquivo antigo recebe o padrão
    assert q['segments'][0]['criteria']['cortina']['comprimento_introducao_armadura'] == 12.0
    p['segments'][0]['criteria']['cortina']['comprimento_introducao_armadura'] = -1.
    with pytest.raises(ValueError):
        P.validate(p)


def _t1(**crit):
    # T1-A ('ate_zc', origem 'A') fixado aqui: até o 8.35 o arquivo, sem as chaves, migrava para eles;
    # desde o 8.35a (D-151) abre com os padrões atuais ('ate_H', 'B') — o registro L = 10,514 m (a
    # estaca inteira, ficha 5,064 m do T1-A) não muda
    p = json.loads(ARQ.read_text(encoding='utf-8'))
    p['segments'][0]['criteria']['cortina'].update(
        dict(dict(z_fenda_max='ate_zc', origem_Mk_Vk='A'), **crit))
    return P.validate(p)


def test_nota_a_no_t1():
    lb = .020 / 4 * (500 / 1.15) / (2.25 * .7 * .3 * 30 ** (2 / 3) / 2.7)
    assert math.isclose(lb, 1.28664, rel_tol=1e-5)
    p = _t1()
    d = VC.dimensionar_cortina(p, 0)
    na = d['elementos']['estaca']['processo']['parametros']['nota_a']
    assert math.isclose(na['lb'], lb, rel_tol=1e-9)
    assert math.isclose(na['L'], 10.514, abs_tol=2e-3)          # a estaca inteira
    assert na['limite'] == 12. and not na['excede']
    assert not any('introdução da armadura' in a for a in d['avisos'])
    d10 = VC.dimensionar_cortina(_t1(comprimento_introducao_armadura=10.), 0)
    assert d10['elementos']['estaca']['processo']['parametros']['nota_a']['excede']
    assert any('introdução da armadura' in a for a in d10['avisos'])


# ------------------------------------------------------------ nota c
def test_nota_c_armadura_maxima():
    Ac = lambda D: math.pi * D * D / 4
    assert math.isclose(S.armadura_maxima(.30, True, nota_c=True), .08 * Ac(.30))
    assert math.isclose(S.armadura_maxima(.31, True, nota_c=True), .08 * Ac(.31))
    assert math.isclose(S.armadura_maxima(.40, True, nota_c=True), .06 * Ac(.40))
    assert math.isclose(S.armadura_maxima(.35, True, nota_c=True), .06 * Ac(.35))   # conservador
    # fora das emendas continua 4 % (17.3.5.3.2); sem nota_c, a NBR 6118 sozinha (8 % nas emendas)
    assert math.isclose(S.armadura_maxima(.60, nota_c=True), .04 * Ac(.60))
    assert math.isclose(S.armadura_maxima(.40, True), .08 * Ac(.40))


def _ck(r, nome):
    return next(c for c in r['checks'] if c['verificacao'] == nome)


def test_nota_c_as_7_por_cento():
    # D 0,40: 18 Ø25 = 88,357 cm² / 1 256,64 cm² = 7,03 % > 6 % → reprova
    r = S.dimensionar_flexao(10., .40, 18, 25., .025, 5., 30., 500., 2.7, 1.15, com_emendas=True,
                             nota_c=True, sugerir=False)
    assert 7. < 100 * r['As'] / (math.pi * .16 / 4) < 7.1
    assert _ck(r, 'Armadura máxima')['estado'] == EST.NAO_ATENDE
    # D 0,30: 10 Ø25 = 6,94 % ≤ 8 % → passa
    r = S.dimensionar_flexao(10., .30, 10, 25., .025, 5., 30., 500., 2.7, 1.15, com_emendas=True,
                             nota_c=True, sugerir=False)
    assert _ck(r, 'Armadura máxima')['estado'] == EST.ATENDE


def test_nota_c_so_aco_acima_de_6_por_cento():
    r = S.dimensionar_flexao(10., .30, 10, 25., .025, 5., 30., 500., 2.7, 1.15, com_emendas=True,
                             nota_c=True, sugerir=False)
    assert r['so_aco']
    eixo, sim = r['mrd']['eixo'], r['mrd']['simetricas']
    assert _rel(eixo['MRd'], 129.27) < 1e-4 and _rel(sim['MRd'], 125.69) < 1e-4
    assert math.isclose(eixo['x'], .15, rel_tol=1e-6) and math.isclose(sim['x'], .15, rel_tol=1e-6)
    assert _rel(r['MRd'], 125.69) < 1e-4
    assert any('só o aço' in x for x in _ck(r, 'Flexão — seção circular')['memoria'])
    # γc não muda o MRd só do aço; sem nota_c, o concreto entra (MRd maior)
    r2 = S.dimensionar_flexao(10., .30, 10, 25., .025, 5., 30., 500., 1.4, 1.15, com_emendas=True,
                              nota_c=True, sugerir=False)
    assert _rel(r2['MRd'], 125.69) < 1e-4
    r3 = S.dimensionar_flexao(10., .30, 10, 25., .025, 5., 30., 500., 2.7, 1.15, com_emendas=True,
                              sugerir=False)
    assert not r3['so_aco'] and r3['MRd'] > r['MRd']


# ============================================================ oráculo 2: Seção T1
@pytest.fixture(scope='module')
def t1():
    p = _t1()
    b = VC.calcular_base(p, 0)
    return p['segments'][0], b['esforcos']


@pytest.mark.parametrize('gc, MRd, xd', [(2.7, 308., .49), (1.8, 328., .43), (1.4, 342., .40)])
def test_secao_t1(t1, gc, MRd, xd):
    seg, esf = t1
    kw = {} if gc == 2.7 else dict(gamma_c=gc)          # 2,7 sai da Tab. 4; os outros pelo gancho
    r = S.flexao_trecho(seg, esf=esf, sugerir=False, **kw)
    assert r['parametros']['gamma_c_calc'] == gc
    assert _rel(r['MRd'], MRd) <= .02
    # x/d só informativo (D-139): o oráculo é o da orientação θ0 = π/n
    assert _rel(r['mrd']['simetricas']['x_d'], xd) <= .02


def test_secao_t1_vrd3_feltham(t1):
    seg, esf = t1
    r = V.cortante_trecho(seg, esf=esf)
    assert r['parametros']['gamma_c_calc'] == 2.7
    assert _rel(r['leituras']['feltham']['VRd3'], 275.5) <= .03
    assert _rel(r['leituras']['feltham']['VRd3'], 275.50) <= 1e-4      # a conta à mão do cabeçalho


def test_memoria_t1_linha_tab4_e_mrd_gamma_14(t1):
    seg, esf = t1
    r = S.flexao_trecho(seg, esf=esf, sugerir=False)
    ln = r['checks'][0]['memoria'][0]
    for txt in ('NBR 6122:2022, 8.6.3 e Tabela 4', 'Hélice contínua', 'CAA II', 'C30', 'γc = 2,70',
                'fcd = 11,111 MPa', 'γc = 1,4'):
        assert txt in ln, (txt, ln)
    assert 'a conferir' not in ln
    m14 = S.mrd_pior(.6, 12, 20., .045, 10., 30., 500., 1.4, 1.15)['MRd']
    assert math.isclose(r['MRd_gamma_c_14'], m14, rel_tol=1e-12)
    assert _rel(m14, 342.) <= .02
    assert f"{m14:.1f}".replace('.', ',') in ln


# ============================================================ oráculo 3: Seção MOOV
@pytest.mark.parametrize('gc, MRd, xd', [(3.1, 115., .45), (1.4, 130., .34)])
def test_secao_moov(gc, MRd, xd):
    r = S.mrd_pior(.50, 13, 12.5, .040, 6.3, 30., 500., gc, 1.15)
    assert _rel(r['MRd'], MRd) <= .02
    assert _rel(r['simetricas']['x_d'], xd) <= .02


def test_secao_moov_pela_tabela_limita_fck_a_c25():
    # escavada sem fluido, CAA II: γc 3,1 e classe C25 — com material C30 o fck de cálculo é 25 (a
    # regra fck,calc = mín(fck; classe)); MRd 112,2 kN·m, −2,4 % do oráculo de 115 (D-145, aberto)
    s = _seg('escavada_sem_fluido', fck=30.)
    par = PR.parametros_estruturais(s)
    assert par['gamma_c_calc'] == 3.1 and par['fck_calc'] == 25.
    r = S.mrd_pior(.50, 13, 12.5, .040, 6.3, par['fck_calc'], 500., par['gamma_c_calc'], 1.15)
    assert .02 < _rel(r['MRd'], 115.) < .03


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
