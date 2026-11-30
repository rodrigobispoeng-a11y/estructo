"""Item 8.13: limites do processo executivo da estaca moldada in loco (NBR 6122:2022; D-71, D-95)
aplicados ao dimensionamento da cortina (flexão 8.10, cortante 8.11, fissuração 8.12).

FONTE DA TABELA (D-71, D-95): ABNT/CB-002, *Projeto de Revisão ABNT NBR 6122*, dez. 2018 (Consulta
Nacional), 8.6.2, 8.6.3 e Tabela 4 "Estacas moldadas in loco e tubulões: parâmetros para
dimensionamento" (p. 34); o texto final aprovado em 30/09/2019 foi conferido só em parte, pelo
comentário de U. R. Alonso, "Comparação entre as normas de fundação NBR 6122:2010 e NBR 6122:2022"
(30/09/2019): "γc = 1,6 a 5,0, conforme Tabela 4" (o máximo 5,0 é o da escavada sem fluido, CAA III/IV,
da tabela do projeto) e as classes C30/C40 da hélice (N.9). Os números exatos de γc por processo
ficam "a conferir na NBR 6122:2022" (o texto oficial não estava disponível).
ITEM 8.33 (P3; D-145): o engenheiro conferiu a Tabela 4 no texto oficial (D-143 q.7) — o "a conferir"
saiu e a fonte passou a "NBR 6122:2022, 8.6.3 e Tabela 4"; os valores destes três processos não
mudaram; a Tabela completa (13 linhas) e as notas a, b e c estão em tests/test_cortina_tabela4_p3.py.

  processo (Tab. 4)                       CAA I/II         CAA III/IV
  hélice contínua                         C30, γc = 2,7    C40, γc = 3,6
  escavada com fluido (estacão)           C30, γc = 2,7    C40, γc = 3,6
  escavada sem fluido                     C25, γc = 3,1    C40, γc = 5,0
  (γs = 1,15; armadura mínima 0,4 %; comprimento armado mínimo 4,0 / 4,0 / 2,0 m)
  8.6.2: cobrimento das estacas pela NBR 6118 conforme a CAA (sem mínimo próprio do processo).

  A edição de 2019 não tem mais "fck máximo de projeto" (a de 2010 tinha 20 MPa com γc 1,8 na hélice e
  no estacão): fixa a CLASSE do concreto por CAA e um γc grande calibrado nela (30/2,7 = 40/3,6 =
  11,1 MPa = 20/1,8 da edição 2010). Regras adotadas (D-95, conservadoras):
    fck,calc = mín(fck do material, classe da Tab. 4)   ("fck máximo do processo" = classe da tabela);
    γc,calc  = máx(γc do material, γc da Tab. 4);
    fck do material < classe → check "Não atende" (o dimensionamento usa o fck do material);
    mínimos de armadura (fctm de 17.3.5.2.1 e 17.4.1.1.1): fck REAL do material (maior fctm → mais
      armadura); fissuração (wk ∝ σs²/fctm): fck LIMITADO (menor fctm → wk maior);
    cobrimento ≥ máx(Tab. 7.2 da NBR 6118 "em contato com o solo" = mínimo do processo (8.6.2);
      45 mm da D-84).

ORÁCULOS À MÃO
1) Hélice, CAA II, material C40/γc 1,4 → fck,calc = mín(40; 30) = 30 (processo), γc = máx(1,4; 2,7)
   = 2,7 (processo). Material C30/γc 3,0 → fck 30 (material = classe), γc 3,0 (material).
   Escavada sem fluido, CAA III, C40 → fck 40, γc 5,0. Estacão CAA IV C45 → fck 40, γc 3,6.
2) MRd do caso 1 do 8.10 (D 0,60, c 0,075, espiral Ø6,3, 8 Ø16, CA-50, γs 1,15) com fck 30 e
   γc 2,7 — mesmo procedimento do oráculo do 8.10 (bloco 0,8x com σcd = 0,9·0,85·fcd, barras
   discretas, concreto deslocado descontado, Es 210 GPa):
   fcd = 30/2,7 = 11,1111 MPa; σcd = 0,9·0,85·11,1111 = 8,5000 MPa; fyd = 434,78 MPa;
   r_s = 0,2107 m; A_barra = 2,0106 cm².
   ORIENTAÇÃO B (θ = 22,5° + k·45°, governa): y = 0,10534 (×2); 0,21937 (×2); 0,38063 (×2);
   0,49466 (×2); d = 0,49466; x23 = 3,5/13,5·0,49466 = 0,12825.
   Linha neutra (bisseção à mão): x = 0,158116 m > x23 → DOMÍNIO 3, εc = 3,5 ‰.
     bloco h = 0,8x = 0,126493; cos α = (0,30 − 0,126493)/0,30 = 0,578357 → A = 0,0434040 m²,
     v̄ = 0,225147 m; Cc = 8 500·0,0434040 = 368,934 kN; Cc·v̄ = 83,065 kN·m.
     y = 0,10534: ε = +1,1683 ‰, σ = +245,33 MPa, barra inteira no bloco (A_desl = 2,0106 cm²):
                  F = 49,327 − 1,709 = +47,618 kN; M = 47,618·0,19466 = +9,269 (×2)
     y = 0,21937: ε = −1,3559 ‰, σ = −284,73, F = −57,249, M = −4,616 (×2)
     y = 0,38063: ε = −4,9255 ‰ → −fyd, F = −87,418, M = +7,049 (×2)
     y = 0,49466: ε = −7,4497 ‰ → −fyd, F = −87,418, M = +17,017 (×2)
     ΣN = 368,934 + 2·47,618 − 2·57,249 − 4·87,418 = 0,000 ✓
     MRd,B = 83,065 + 2·(9,269 − 4,616 + 7,049 + 17,017) = 140,503 kN·m.
   ORIENTAÇÃO A (barra no eixo): x = 0,156749, MRd,A = 141,391 kN·m → PIOR = B, 140,50 kN·m
   (contra 156,23 com γc 1,4 — redução de 10 %).
   Ductilidade (d útil = centroide das tracionadas): B: (2·0,21937 + 2·0,38063 + 2·0,49466)/6 =
   0,364887 → x/d = 0,158116/0,364887 = 0,43333; A: 0,40173 → 0,39018; maior 0,433 (≤ 0,45; desde o
   item 8.30 o x/d é só informativo — D-139). Ductilidade (17.2.2): εs da barra mais tracionada
   B = 3,5·(0,49466 − 0,158116)/0,158116 = 7,4497 ‰ (a tabela acima) ≥ εyd = 2,070 ‰ → domínio 3 ✓.
   Conferido também pela integração em FATIAS horizontais + brentq (`_fatias`, abaixo; mesmo método
   do teste do 8.10, reescrito aqui com σcd como parâmetro), que com γc 1,4 reproduz 156,234.
3) Mínimo de flexão com material C40 (fck real): fctm = 0,3·40^(2/3) = 3,50882 MPa; fctk,sup =
   1,3·3,50882 = 4,56147 MPa; W0 = π·0,6³/32 = 0,0212058 m³; Md,mín = 0,8·0,0212058·4 561,47 =
   77,383 kN·m (com fck 30 seriam 63,88 — não conservador).
4) Cortante, hélice CAA II, fck,calc 30, γc 2,7, leitura (b) quadrado: bw = 0,531736, d = 0,442436,
   bw·d = 0,235259; αv2 = 0,88; fcd = 11 111,1 kPa → VRd2 = 0,27·0,88·11 111,1·0,235259 = 621,08 kN
   (leitura a: 0,242909 → 641,27; governa b). fctd = 0,7·2,89647/2,7 = 0,750937 MPa →
   Vc(b) = 0,6·750,937·0,235259 = 106,00 kN. Mínimo com material C40 (fck real): 0,2·3,50882/500·0,60
   = 8,4212 cm²/m.
5) Fissuração com material C40 na hélice CAA II: σs não depende do fck (αe = 15) e
   wk1 = Ø/(12,5·η1)·σs/Es·3σs/fctm ∝ 1/fctm → wk1(fck 30)/wk1(fck 40) = (40/30)^(2/3) = 1,211414.
6) Cobrimento: CAA II → máx(30 mm; 45 mm) = 45 mm; 40 mm → Não atende; CAA IV → máx(50; 45) = 50 mm,
   45 mm → Não atende; 75 mm → Atende.
"""
import copy
import math
import types

import numpy as np
import pytest
from scipy.optimize import brentq

from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as V
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as F
from estructo.fundacoes.cortinas.motor.cortina import processo as PR
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as S


def _ap(v, ref, rel=2e-3, abs_=1e-9):
    return abs(v - ref) <= max(rel * abs(ref), abs_)


def _seg(processo='helice_continua', fck=30., gamma_c=1.4, caa='II', cob=None):
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['cortina'].update(tipo='JUSTAPOSTA', s=0.60, processo=processo)
    # espiral Ø6,3 c/15 (padrão anterior ao item 8.20a, D-111): entrada dos oráculos de flexão e
    # cortante deste arquivo (MRd 140,503 / 156,23 do 8.10 e VRd2 621,08 do 8.11 com Ø6,3)
    s['cortina']['armadura']['espiral'] = dict(diameter=6.3, passo=0.15)
    m = s['materials']
    m.update(fck=fck, gamma_c=gamma_c, exposure_class=caa)
    if caa in ('III', 'IV'):
        m['cover_free'] = max(m['cover_free'], .05)
        m['cover_soil'] = max(m['cover_soil'], .05)
    s = P.validate(p)['segments'][0]
    if cob is not None:                       # cobrimento fora da validação (teste do check)
        s['cortina']['armadura']['cobrimento'] = cob
    return s


# --------------------------------------------------------------------- oráculo independente: fatias
def _fatias(x, th0, scd, D=.6, c=.075, pe=6.3, n=8, phi=16., nf=20000):
    """ΣN, ΣM por fatias horizontais do bloco (0 a 0,8x, largura 2√(R² − v²)) e do concreto
    deslocado de cada barra; σcd dado (kPa). CA-50, γs 1,15, εcu 3,5 ‰, εsu 10 ‰."""
    R, ph = D / 2, phi / 1000
    rs = R - c - pe / 1000 - ph / 2
    Ab = math.pi * ph ** 2 / 4
    fyd, Es, ecu = 500 / 1.15 * 1000, 210e6, 3.5e-3
    ys = [R - rs * math.cos(th0 + 2 * math.pi * i / n) for i in range(n)]
    d = max(ys)
    et = .010 * x / (d - x) if x <= ecu / (ecu + .010) * d else ecu
    h = .8 * x
    yy = (np.arange(nf) + .5) / nf * h
    w = 2 * np.sqrt(np.maximum(R * R - (R - yy) ** 2, 0.))
    N = scd * float(np.sum(w)) * h / nf
    M = scd * float(np.sum(w * (R - yy))) * h / nf
    for y in ys:
        s = max(-fyd, min(fyd, Es * et * (x - y) / x))
        a, b = y - ph / 2, min(y + ph / 2, h)
        Ad = 0.
        if b > a:
            m = 4000
            tt = a + (np.arange(m) + .5) / m * (b - a)
            Ad = float(np.sum(2 * np.sqrt(np.maximum((ph / 2) ** 2 - (tt - y) ** 2, 0.)))) * (b - a) / m
        F_ = Ab * s - scd * Ad
        N, M = N + F_, M + F_ * (R - y)
    return N, M


def _mrd_fatias(scd):
    out = []
    for th0 in (0., math.pi / 8):
        x = brentq(lambda x: _fatias(x, th0, scd)[0], 1e-6, .6, xtol=1e-12)
        out.append((x, _fatias(x, th0, scd)[1]))
    return out


def test_fatias_reproduzem_o_8_10_e_dao_o_oraculo_com_gamma_c_2_7():
    (xa, Ma), (xb, Mb) = _mrd_fatias(.9 * .85 * 30 / 1.4 * 1000)
    assert _ap(Ma, 156.234, 2e-5)                    # caso 1 do 8.10 (γc 1,4)
    (xa, Ma), (xb, Mb) = _mrd_fatias(.9 * .85 * 30 / 2.7 * 1000)
    assert _ap(xa, .156749, 2e-5) and _ap(Ma, 141.391, 2e-5)
    assert _ap(xb, .158116, 2e-5) and _ap(Mb, 140.503, 2e-5)


# --------------------------------------------------------------------- tabela e regras
def test_tabela_4_valores_e_fonte():
    t = PR.TABELA_4
    assert set(t) == set(P.PROCESSOS_CORTINA)
    for proc in ('helice_continua', 'estacao_fluido'):
        assert t[proc]['II'] == dict(classe=30., gamma_c=2.7) == t[proc]['I']
        assert t[proc]['IV'] == dict(classe=40., gamma_c=3.6) == t[proc]['III']
    assert t['escavada_sem_fluido']['I'] == dict(classe=25., gamma_c=3.1)
    assert t['escavada_sem_fluido']['III'] == dict(classe=40., gamma_c=5.0)
    # item 8.33 (D-145): a tabela ganhou os tipos novos (Tab. 4 completa) — os três processos antigos
    # mantêm os valores; o "a conferir" saiu (valores conferidos pelo engenheiro, D-143 q.7)
    assert {k: PR.COMPRIMENTO_ARMADO_MIN[k] for k in ('helice_continua', 'estacao_fluido',
                                                        'escavada_sem_fluido')} == {
        'helice_continua': 4., 'estacao_fluido': 4., 'escavada_sem_fluido': 2.}
    assert 'a conferir' not in PR.FONTE_TAB4 and 'NBR 6122:2022, 8.6.3 e Tabela 4' in PR.FONTE_TAB4
    # equivalência com a edição 2010 (fck máx 20, γc 1,8): fcd 11,1 MPa
    assert _ap(30 / 2.7, 20 / 1.8, 1e-12) and _ap(40 / 3.6, 20 / 1.8, 1e-12)


def test_fck_40_na_helice_e_limitado_a_classe_c30():
    par = PR.parametros_estruturais(_seg(fck=40.))
    assert par['fck_calc'] == 30. and par['origem_fck'] == 'processo'
    assert par['gamma_c_calc'] == 2.7 and par['origem_gamma_c'] == 'processo'
    assert par['fck_minimos'] == 40.                   # mínimos com o fck real (D-95)
    assert par['fck_fissuracao'] == 30.                # wk com o limitado (D-95)
    assert _ap(par['fcd'], 30 / 2.7, 1e-12)
    assert any('limitado' in a for a in par['avisos'])
    ck = [c for c in par['checks'] if c['verificacao'] == PR.VERIF_CLASSE][0]
    assert ck['estado'] == EST.ATENDE and ck['elemento'] == 'estaca'


def test_gamma_c_do_material_menor_que_o_do_processo_usa_o_do_processo():
    par = PR.parametros_estruturais(_seg(fck=30., gamma_c=1.4))
    assert par['gamma_c_calc'] == 2.7 and par['origem_gamma_c'] == 'processo'
    assert par['fck_calc'] == 30. and par['origem_fck'] == 'material'
    par3 = PR.parametros_estruturais(_seg(fck=30., gamma_c=3.0))
    assert par3['gamma_c_calc'] == 3.0 and par3['origem_gamma_c'] == 'material'


def test_outros_processos_e_caa():
    par = PR.parametros_estruturais(_seg('escavada_sem_fluido', fck=40., caa='III'))
    assert par['fck_calc'] == 40. and par['gamma_c_calc'] == 5.0
    par = PR.parametros_estruturais(_seg('estacao_fluido', fck=45., caa='IV'))
    assert par['fck_calc'] == 40. and par['gamma_c_calc'] == 3.6
    par = PR.parametros_estruturais(_seg('escavada_sem_fluido', fck=25., caa='I'))
    assert par['fck_calc'] == 25. and par['gamma_c_calc'] == 3.1


def test_fck_abaixo_da_classe_do_processo_nao_atende():
    par = PR.parametros_estruturais(_seg('escavada_sem_fluido', fck=20., caa='I'))
    assert par['fck_calc'] == 20. and par['gamma_c_calc'] == 3.1     # conservador: fck real
    ck = [c for c in par['checks'] if c['verificacao'] == PR.VERIF_CLASSE][0]
    assert ck['estado'] == EST.NAO_ATENDE and ck['valor'] == 20. and ck['limite'] == 25.


def test_valores_informados_substituem_o_processo():
    par = PR.parametros_estruturais(_seg(fck=40.), fck=35., gamma_c=1.5)
    assert par['fck_calc'] == 35. and par['gamma_c_calc'] == 1.5
    assert par['origem_fck'] == par['origem_gamma_c'] == 'informado'
    assert par['fck_minimos'] == 35.


def test_helice_avisa_comprimento_maximo_da_armadura():
    par = PR.parametros_estruturais(_seg())
    assert any('Nestas estacas' in a or 'comprimento máximo da armadura' in a for a in par['avisos'])
    # item 8.33 (P3; D-145): a nota a da Tab. 4 vale também para a escavada com fluido (estacão) —
    # sem os esforços, o aviso genérico aparece nos dois; a escavada sem fluido não tem a nota
    par_e = PR.parametros_estruturais(_seg('estacao_fluido'))
    assert any('comprimento máximo da armadura' in a for a in par_e['avisos'])
    par_s = PR.parametros_estruturais(_seg('escavada_sem_fluido'))
    assert not any('comprimento máximo da armadura' in a for a in par_s['avisos'])


def test_comprimento_armado_abaixo_do_minimo_da_tabela():
    s = _seg()
    s['cortina']['armadura']['comprimento_armado'] = 3.5
    ck = [c for c in PR.parametros_estruturais(s)['checks']
          if c['verificacao'] == PR.VERIF_COMPRIMENTO][0]
    assert ck['estado'] == EST.NAO_ATENDE and ck['limite'] == 4.
    s['cortina']['armadura']['comprimento_armado'] = None
    assert not [c for c in PR.parametros_estruturais(s)['checks']
                if c['verificacao'] == PR.VERIF_COMPRIMENTO]


# --------------------------------------------------------------------- cobrimento
@pytest.mark.parametrize('caa, cob, cmin, estado', [
    ('II', .040, .045, EST.NAO_ATENDE),
    ('II', .045, .045, EST.ATENDE),
    ('IV', .045, .050, EST.NAO_ATENDE),
    ('IV', .075, .050, EST.ATENDE),
])
def test_cobrimento_minimo(caa, cob, cmin, estado):
    s = _seg(fck=40. if caa == 'IV' else 30., caa=caa, cob=cob)
    par = PR.parametros_estruturais(s)
    ck = [c for c in par['checks'] if c['verificacao'] == PR.VERIF_COBRIMENTO][0]
    assert _ap(ck['limite'], cmin, 1e-12) and ck['estado'] == estado
    assert _ap(par['cobrimento_min_processo'], P.COVER_MIN_SOIL[caa], 1e-12)


def test_checks_processo_executivo():
    r = PR.verificar_processo(_seg())
    assert r['estado'] == EST.ATENDE and len(r['checks']) == 2
    assert all(c['verificacao'].startswith('Processo executivo') for c in r['checks'])
    r2 = PR.verificar_processo(_seg(cob=.04))
    assert r2['estado'] == EST.NAO_ATENDE


# --------------------------------------------------------------------- aplicação: flexão (8.10)
def test_flexao_trecho_com_fck_e_gamma_c_do_processo():
    s = _seg(fck=40.)
    r = S.flexao_trecho(s)
    assert _ap(r['MRd'], 140.503, 5e-4) and r['mrd']['governa'] == 'simetricas'
    assert _ap(r['x_d'], .43333, 5e-4) and r['checks'][1]['estado'] == EST.ATENDE
    # item 8.30 (D-139): o check [1] é a ductilidade pelo domínio (εs da barra mais tracionada)
    assert r['checks'][1]['verificacao'] == S.VERIF_DUCT and r['dominio'] == 3
    assert _ap(r['eps_s'], 7.4497e-3, 1e-3) and _ap(r['checks'][1]['valor'], 7.4497e-3, 1e-3)
    # mínimo de flexão com o fck REAL do material (C40): Md,mín = 77,383 kN·m
    assert _ap(r['minima']['Md_min'], 77.383, 5e-4)
    assert r['parametros']['fck_calc'] == 30. and r['parametros']['gamma_c_calc'] == 2.7
    assert any('NBR 6122' in ln for ln in r['checks'][0]['memoria'])
    # material C30 na hélice: mesmo MRd (fck 30, γc 2,7)
    assert _ap(S.flexao_trecho(_seg())['MRd'], 140.503, 5e-4)
    # valores informados (gancho) continuam valendo: C30/γc 1,4 → 156,23 do 8.10
    assert _ap(S.flexao_trecho(s, fck=30., gamma_c=1.4)['MRd'], 156.23, 5e-4)


def test_minima_fck_fct_separado():
    m30 = S.armadura_minima(.6, 8, 16., .075, 6.3, 30., 500., 2.7, 1.15)
    m40 = S.armadura_minima(.6, 8, 16., .075, 6.3, 30., 500., 2.7, 1.15, fck_fct=40.)
    assert _ap(m30['Md_min'], 63.88, 1e-3) and _ap(m40['Md_min'], 77.383, 1e-4)
    assert m40['As_flex_md'] > m30['As_flex_md']


# --------------------------------------------------------------------- cortante (8.11)
def test_cortante_trecho_com_processo():
    s = _seg(fck=40.)
    esf = ES.esforcos_trecho(s)
    r = V.cortante_trecho(s, esf=esf)
    assert _ap(r['VRd2'], 621.08, 5e-4) and r['governa_VRd2'] == 'quadrado'
    assert _ap(r['leituras']['quadrado']['Vc'], 106.00, 5e-4)
    assert _ap(r['Asw_s_min'], 8.4212e-4, 5e-4)       # fck real (C40) no mínimo
    assert r['parametros']['gamma_c_calc'] == 2.7


# --------------------------------------------------------------------- fissuração (8.12)
def test_fissuracao_trecho_usa_fck_limitado():
    s = _seg(fck=40.)
    r = F.fissuracao_trecho(s)
    a, m = s['cortina']['armadura'], s['materials']
    r40 = F.verificar_fissuracao(r['servico']['M_ser'], s['cortina']['D'], a['n'], a['diameter'],
                                 a['cobrimento'], a['espiral']['diameter'], 40., m['fyk'], 'II')
    assert _ap(r['wk_fct'] / r40['wk_fct'], (40 / 30) ** (2 / 3), 1e-9)
    assert _ap(r['fctm'], DM.fctm(30.), 1e-12) and r['wk_fct'] > r40['wk_fct']
    assert r['parametros']['fck_fissuracao'] == 30.
    # gancho: fck informado
    r_inf = F.fissuracao_trecho(s, servico=r['servico'], fck=40.)
    assert _ap(r_inf['wk'], r40['wk'], 1e-12)


def test_fissuracao_provisoria_continua_nao_aplicavel():
    s = _seg()
    s['cortina']['provisoria'] = True
    assert F.fissuracao_trecho(s)['estado'] == EST.NAO_APLICAVEL


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
