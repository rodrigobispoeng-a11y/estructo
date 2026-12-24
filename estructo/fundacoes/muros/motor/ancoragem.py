"""Ancoragem, ganchos, traspasse, ancoragem do fuste na base e cortes de barras no fuste
(item 4.7) — cálculo puro, sem interface.

Unidades: kN, m, kPa; fck/fyk em MPa; Ø das barras em mm; comprimentos em m (a memória mostra
cm); áreas de aço em m²/m.

Convenções (CLAUDE.md, murocalc/esforcos.py): x horizontal para o aterro, y para cima, origem na
aresta inferior externa da base. Fuste: M > 0 traciona a face do ATERRO (`stem_soil`). A face
do aterro do fuste encontra o topo da base em x = a + t_base (L-INT e L-EXT).

Normas e referências (cada fórmula cita o item):
- NBR 6118:2026 — 9.3.1 (boa/má aderência), 9.3.2.1 (fbd = η1·η2·η3·fctd; η1 da Tab. 8.2),
  9.4.1.1 (confinamento da ancoragem: cobrimento e espaçamento ≥ 3Ø), 9.4.2.1 (ganchos: barras
  lisas só com gancho; não recomendado para Ø > 32 mm), 9.4.2.3 e Tab. 9.1 (tipos de gancho e
  pino de dobramento), 9.4.2.4 (ℓb = (Ø/4)·(fyd/fbd) ≥ 25Ø), 9.4.2.5 (ℓb,nec = α·ℓb·As,calc/As,ef
  ≥ ℓb,mín; α = 0,7 com gancho e cobrimento no plano normal ao do gancho ≥ 3Ø), 9.4.2.6.1
  (armadura transversal na ancoragem: 25 % da força de uma barra), 9.5.2 (traspasse só até
  Ø 32 mm), 9.5.2.1 e Tab. 9.3 (proporção máxima de barras emendadas na mesma seção),
  9.5.2.2.1 e Tab. 9.4 (ℓ0t = α0t·ℓb,nec ≥ ℓ0t,mín), 9.5.2.4.1 (armadura transversal na emenda),
  18.3.2.3.1 (ponto A, ℓb,nec além de A e 10Ø além de B), 19.4.1 (lajes sem armadura
  transversal: decalagem aℓ = 1,5d), 20.1 (s ≤ 2h e ≤ 20 cm na armadura principal).
- Bastos, P. S. S., *Ancoragem e Emenda de Armaduras* (UNESP, mar./2024) — texto e Tabela A-1
  (ℓb do CA-50 por fck e Ø); *Vigas de Concreto Armado* (UNESP, abr./2024) — 13.2 (pontos A e
  B) e exemplos 19.11.1/21.10.1 (ℓb,nec); *Lajes de Concreto* (UNESP, out./2023), 3.11.2.1
  (aℓ = 1,5d). Oráculos em tests/test_ancoragem.py.
- Fórmulas de fbd, ℓb, ℓb,mín, pino e gancho a 90° iguais às do SapataCalc
  (sapcalc/rules.py: fbd, lb_basico, lb_necessario, pino_gancho, perna_minima_gancho; somente
  leitura) e a leitura "perna incluída, α = 1" da ancoragem junto à borda
  (sapcalc/detalhamento.ancoragem_flexao; Bastos, Sapatas, 2019, 1.6.5.2 / CEB-70).
- Detalhamento usual do muro em L (barra da face do aterro do fuste dobrada na base com pé
  horizontal; arranques com traspasse acima da base; metade das barras interrompida na altura):
  Moliterno, *Caderno de Muros de Arrimo*; Marchetti, *Muros de Arrimo*; Bowles, *Foundation
  Analysis and Design*, 5ª ed., cap. 12.

Hipóteses e escolhas: docs/DUVIDAS.md D-36.
"""
import math

from estructo.concreto import ancoragem as _anc
from estructo.fundacoes.muros.motor import armadura as _AR
from estructo.fundacoes.muros.motor import dimensionamento as _D
from estructo.fundacoes.muros.motor import esforcos as _ES
from estructo.fundacoes.muros.motor.armadura import area_por_metro

ATENDE, NAO_ATENDE, NAO_VERIFICADO = _D.ATENDE, _D.NAO_ATENDE, _D.NAO_VERIFICADO

ETA2_MA = .7               # NBR 6118:2026, 9.3.2.1: η2 = 0,7 em má aderência
LB_MIN_PHI = 25.           # NBR 6118:2026, 9.4.2.4: ℓb ≥ 25Ø
ALFA_GANCHO = .7           # NBR 6118:2026, 9.4.2.5: barras tracionadas com gancho
DECALAGEM_LAJE = 1.5       # NBR 6118:2026, 19.4.1: aℓ = 1,5d (lajes sem armadura transversal)
PONTA_GANCHO = {'semicircular': 2., '45': 4., '90': 8.}   # NBR 6118:2026, 9.4.2.3 (em Ø)
# NBR 6118:2026, Tabela 9.1: diâmetro do pino de dobramento dos ganchos (em Ø): (Ø < 20, Ø ≥ 20)
PINO_GANCHO = {250.: (4., 5.), 500.: (5., 8.), 600.: (6., None)}
# NBR 6118:2026, Tabela 9.4: α0t pela proporção de barras emendadas na mesma seção
ALFA_0T = ((.20, 1.2), (.25, 1.4), (1. / 3., 1.6), (.50, 1.8), (1., 2.0))
EMENDAS = ('continua', 'arranque')
EMENDA_PADRAO = 'continua'   # D-36: barra contínua (sem emenda na seção crítica) é o padrão


def emenda_padrao(segment):
    """Item 8.77d (decisão do Eng. Rodrigo em 2026-11-04): no arranjo do 8.77 (principal por fora), arranque em L nas duas
    faces do fuste, com a barra do fuste emendada por traspasse acima do topo da base; fora dele, a barra contínua (D-36)."""
    return 'arranque' if _AR.principal_por_fora(segment) else EMENDA_PADRAO

FONTE_ANC = ('NBR 6118:2026, 9.3.1, 9.3.2.1, 9.4.1.1, 9.4.2.3/Tab. 9.1, 9.4.2.4, 9.4.2.5; '
             'pé horizontal com α = 1 e perna contada (Bastos, 2019, 1.6.5.2; SapataCalc); D-36')
FONTE_EMENDA = ('NBR 6118:2026, 9.5.2, 9.5.2.1/Tab. 9.3, 9.5.2.2.1/Tab. 9.4, 9.5.2.4.1; D-36')
FONTE_CORTE = ('NBR 6118:2026, 18.3.2.3.1 (pontos A e B: ℓb,nec além de A, 10Ø além de B), '
               '19.4.1 (aℓ = 1,5d), 20.1 (s ≤ 2h e ≤ 20 cm), 17.3.5.2.1 (ρmín); D-36')

_TOL = 1e-9
_n, _cm2, _bar_txt = _D._n, _D._cm2, _D._bar_txt


def _cm(v, casas=1):
    return _n(v * 100., casas)


# ============================================================================= aderência
def boa_aderencia(inclinacao_graus, z=None, h=None):
    """NBR 6118:2026, 9.3.1 — boa situação de aderência:
    a) trechos com inclinação maior que 45° sobre a horizontal (barras verticais: sempre boa);
    b) horizontais ou com inclinação ≤ 45°: em elementos com h < 60 cm, a no máximo 30 cm acima
       da face inferior (ou da junta de concretagem mais próxima); com h ≥ 60 cm, a no mínimo
       30 cm abaixo da face superior (ou da junta).
    z = cota da barra acima da face inferior do elemento (m), h = altura do elemento (m)."""
    if inclinacao_graus > 45. + _TOL:
        return True
    if z is None or h is None:
        return False                     # posição desconhecida: má (a favor da segurança)
    if h < .60 - _TOL:
        return z <= .30 + _TOL
    return h - z >= .30 - _TOL


def eta2(boa=True):
    """NBR 6118:2026, 9.3.2.1: η2 = 1,0 (boa aderência) ou 0,7 (má)."""
    return 1. if boa else ETA2_MA


def eta3(phi_mm):
    """NBR 6118:2026, 9.3.2.1: η3 = 1,0 (Ø < 32 mm) ou (132 − Ø)/100 (Ø ≥ 32 mm)."""
    return _anc.eta3(phi_mm)


def fbd(fck, gamma_c, fyk, phi_mm, boa=True):
    """NBR 6118:2026, 9.3.2.1 (MPa): fbd = η1·η2·η3·fctd, fctd = 0,7·fctm/γc (8.2.5);
    η1 pela Tab. 8.2 (CA-25 1,00; CA-50 2,25; CA-60 1,00 — `dimensionamento.eta1`)."""
    return _D.eta1(fyk) * eta2(boa) * eta3(phi_mm) * _D.fctd(fck, gamma_c)


def lb_basico(phi_mm, fck, fyk, gamma_c, gamma_s, boa=True):
    """NBR 6118:2026, 9.4.2.4 (m): ℓb = (Ø/4)·(fyd/fbd) ≥ 25Ø (como sapcalc/rules.lb_basico)."""
    phi = phi_mm / 1000.
    fyd = fyk / gamma_s
    return max(phi / 4. * fyd / fbd(fck, gamma_c, fyk, phi_mm, boa), LB_MIN_PHI * phi)


def lb_minimo(lb, phi_mm):
    """NBR 6118:2026, 9.4.2.5 (m): ℓb,mín = máx(0,3·ℓb; 10Ø; 100 mm)."""
    return max(.3 * lb, 10. * phi_mm / 1000., .10)


def lb_necessario(lb, phi_mm, alfa=1., razao=1.):
    """NBR 6118:2026, 9.4.2.5 (m): ℓb,nec = α·ℓb·As,calc/As,ef ≥ ℓb,mín.
    `razao` = As,calc/As,ef, limitada a [0; 1] (a barra não ancora mais que As·fyd; razão > 1
    significa armadura insuficiente, já acusada na flexão — D-36)."""
    r = min(max(razao, 0.), 1.)
    return max(alfa * lb * r, lb_minimo(lb, phi_mm))


def alfa_gancho(cobrimento_normal, phi_mm):
    """NBR 6118:2026, 9.4.2.5: α = 0,7 para barra tracionada com gancho e cobrimento no plano
    normal ao do gancho ≥ 3Ø; senão α = 1,0."""
    return ALFA_GANCHO if cobrimento_normal >= 3. * phi_mm / 1000. - _TOL else 1.


# ============================================================================= ganchos
def pino_dobramento(phi_mm, fyk):
    """NBR 6118:2026, Tabela 9.1 (m): diâmetro interno D da curvatura dos ganchos —
    CA-25 4Ø/5Ø, CA-50 5Ø/8Ø, CA-60 6Ø/— (Ø < 20 / Ø ≥ 20 mm). None fora da tabela."""
    k = next((k for k in PINO_GANCHO if abs(k - fyk) < 1e-6), None)
    if k is None:
        return None
    f = PINO_GANCHO[k][0 if phi_mm < 20. else 1]
    return None if f is None else f * phi_mm / 1000.


def ponta_reta_gancho(phi_mm, tipo='90'):
    """NBR 6118:2026, 9.4.2.3 (m): ponta reta ≥ 2Ø (semicircular), 4Ø (45° interno) ou 8Ø
    (ângulo reto)."""
    return PONTA_GANCHO[tipo] * phi_mm / 1000.


def pino_estribo(phi_mm, fyk):
    """NBR 6118:2026, 9.4.6.1 e Tabela 9.2 (m): diâmetro interno D do pino de dobramento dos
    ESTRIBOS — Ø ≤ 10 mm: 3Ø (qualquer aço); 10 < Ø < 20 mm: 4Ø (CA-25) ou 5Ø (CA-50); Ø ≥ 20 mm:
    5Ø (CA-25) ou 8Ø (CA-50). CA-60 só até Ø 10 (3Ø). None fora da tabela. Valores da Tab. 9.2
    a conferir no texto da norma (D-57)."""
    k = next((k for k in (250., 500., 600.) if abs(k - fyk) < 1e-6), None)
    if k is None:
        return None
    if phi_mm <= 10. + 1e-9:
        f = 3.
    elif phi_mm < 20.:
        f = {250.: 4., 500.: 5., 600.: None}[k]
    else:
        f = {250.: 5., 500.: 8., 600.: None}[k]
    return None if f is None else f * phi_mm / 1000.


def perna_gancho_estribo(phi_mm, tipo='90'):
    """NBR 6118:2026, 9.4.6.1 (ganchos dos estribos; m): ponta reta além da dobra ≥ máx(10Ø;
    7 cm) para o gancho em ângulo reto, ou ≥ máx(5Ø; 5 cm) para o gancho a 45° interno ou
    semicircular. Diferente da `ponta_reta_gancho` (9.4.2.3), que é a das BARRAS longitudinais
    (8Ø a 90°), não dos estribos (item 6.3b, estribo fechado do bloco sobre estacas)."""
    phi = phi_mm / 1000.
    return max(10. * phi, .07) if tipo == '90' else max(5. * phi, .05)


GANCHO_45_ESTRIBO = True     # 05/11/2026; False = só o de 90° (o de antes; fixture `gancho_90_antes` dos testes)


def gancho_estribo_que_cabe(phi_mm, fyk, h_eixo):
    """Gancho do estribo fechado que cabe na altura `h_eixo` (m, eixo a eixo) — NBR 6118:2026, 9.4.6.1: o de 90° (perna
    máx(10Ø; 7 cm)) se couber; senão o a 45° interno, 135° (perna máx(5Ø; 5 cm)), o usual em pilares e peças estreitas
    (pedido de 05/11/2026: contrafortes como pilares de 20 cm). Devolve (tipo '90' | '45', perna, necessário = perna + pino + Ø)."""
    pino = pino_estribo(phi_mm, fyk) or 8. * phi_mm / 1000.
    for tipo in (('90', '45') if GANCHO_45_ESTRIBO else ('90',)):
        perna = perna_gancho_estribo(phi_mm, tipo)
        nec = perna + pino + phi_mm / 1000.
        if h_eixo >= nec - 1e-12:
            return tipo, perna, nec
    t_ = '45' if GANCHO_45_ESTRIBO else '90'
    return t_, perna_gancho_estribo(phi_mm, t_), perna_gancho_estribo(phi_mm, t_) + pino + phi_mm / 1000.


def gancho_90(phi_mm, fyk):
    """Gancho em ângulo reto (9.4.2.3 c) com o pino da Tab. 9.1 — geometria no eixo da barra:
    D, raio do eixo r = D/2 + Ø/2, arco = (π/2)·r, ponta reta 8Ø e perna externa mínima
    8Ø + D/2 + Ø (sapcalc/rules.perna_minima_gancho). None se o pino não está na tabela."""
    D = pino_dobramento(phi_mm, fyk)
    if D is None:
        return None
    phi = phi_mm / 1000.
    r = D / 2. + phi / 2.
    return dict(D=D, raio_eixo=r, arco=math.pi / 2. * r, ponta=ponta_reta_gancho(phi_mm, '90'),
                perna_externa=ponta_reta_gancho(phi_mm, '90') + D / 2. + phi)


# ============================================================================= traspasse
def alfa_0t(proporcao):
    """NBR 6118:2026, Tabela 9.4: α0t = 1,2 (≤ 20 %), 1,4 (25 %), 1,6 (33 %), 1,8 (50 %),
    2,0 (> 50 %). Proporção intermediária: coluna imediatamente superior (a favor da
    segurança)."""
    for p, a in ALFA_0T:
        if proporcao <= p + 1e-9:
            return a
    return ALFA_0T[-1][1]


def alta_aderencia(fyk):
    """Tab. 9.3 separa barras de alta aderência e lisas. Só o CA-50 (η1 = 2,25, nervurado) é
    tratado como de alta aderência; CA-25 (liso) e CA-60 (η1 = 1,0 na Tab. 8.2 de 2023) como
    lisas (a favor da segurança — D-36)."""
    return _D.eta1(fyk) >= 2.25 - 1e-9


def proporcao_maxima_emendas(fyk, phi_mm, uma_camada=True, dinamico=False):
    """NBR 6118:2026, Tabela 9.3 — proporção máxima de barras tracionadas emendadas na mesma
    seção: alta aderência 100 % (uma camada) ou 50 % (mais de uma), estático ou dinâmico; lisas
    Ø < 16 mm 50 % (estático) / 25 % (dinâmico); Ø ≥ 16 mm 25 %."""
    if alta_aderencia(fyk):
        return 1. if uma_camada else .5
    if phi_mm < 16.:
        return .25 if dinamico else .5
    return .25


def traspasse_tracao(lb, lb_nec, phi_mm, proporcao):
    """NBR 6118:2026, 9.5.2.2.1 (barras tracionadas isoladas, distância livre entre 0 e 4Ø):
    ℓ0t = α0t·ℓb,nec ≥ ℓ0t,mín = máx(0,3·α0t·ℓb; 15Ø; 200 mm). Devolve {alfa_0t, l0t, l0t_min}."""
    a = alfa_0t(proporcao)
    lmin = max(.3 * a * lb, 15. * phi_mm / 1000., .20)
    return dict(alfa_0t=a, l0t=max(a * lb_nec, lmin), l0t_min=lmin)


def decalagem_laje(d):
    """NBR 6118:2026, 19.4.1 (lajes sem armadura para força cortante): a distribuição da
    armadura longitudinal segue 18.3.2.3.1 com aℓ = 1,5d (Bastos, Lajes, 2023, 3.11.2.1)."""
    return DECALAGEM_LAJE * d


# ============================================================================= fuste → base
def _materiais(segment):
    m = segment['materials']
    return m['fck'], m['fyk'], m['gamma_c'], m['gamma_s']


def _as_fuste(segment, fu, t, d, M):
    """A flexão da face do aterro do fuste com γn·M de ELU; com tração das peças no topo (P.6c9d), à flexotração."""
    fck, fyk, gc, gs = _materiais(segment)
    gn = _D.gamma_n_balanco(t)
    nt = fu['combinacoes']['ELU'].get('N_tracao', 0.)
    if nt > 0.:
        return _D.flexotracao(gn * M, gn * nt, 1., t, d, _D._d_livre(segment, t), fck, fyk, gc, gs)
    return _D.flexao_simples(gn * M, 1., d, fck, fyk, gc, gs)


def as_nec_engaste(segment, esforcos):
    """As,nec (m²/m) no engaste do fuste (y = h): máx(As de flexão com γn·M de ELU; ρmín·b·t)
    — o mesmo do item 4.6 (dimensionamento._fuste). None se a seção é insuficiente."""
    fck, fyk, gc, gs = _materiais(segment)
    a0 = esforcos['fuste']['combinacoes']['ELU']['amostras'][0]
    g0 = esforcos['fuste']['geometria'][0]
    fl = _as_fuste(segment, esforcos['fuste'], g0['t'], g0['d'], max(a0['M'], 0.))
    if fl['As'] is None:
        return None
    return max(fl['As'], _D.rho_min(fck, fyk, gc, gs) * g0['t'])


def geometria_fuste_base(segment):
    """Posição da barra da face do aterro do fuste dentro da base (eixo da barra; m):
    - x_barra = a + t_base − c_solo − Ø_dist − Ø/2 (distribuição por fora, como d — D-34); no arranjo do item 8.77
      (principal por fora), x_barra = a + t_base − c_solo − Ø/2;
    - eixo do pé horizontal em y_pe = c_solo + Ø_dist + Ø_base_inf + Ø/2: o pé apoiado SOBRE a
      malha inferior da base (a favor da segurança: menor trecho vertical — D-36);
    - gancho a 90° com o pino da Tab. 9.1: o trecho vertical reto vai do topo da base (seção de
      início da ancoragem, engaste do fuste) até o início da curva:
      ℓv = h − y_pe − r = h − c_solo − Ø_dist − Ø_base_inf − Ø − D/2;
    - pé para o TALÃO no L-INT (+x) e para a PONTA no L-EXT (−x) (figura do item 1.1); pé reto
      disponível do fim da curva até a face lateral da base com o cobrimento c_solo.
    None se o pino não está na Tab. 9.1."""
    sec, m, r = segment['section'], segment['materials'], segment['reinforcement']
    hb, B, a, tb = sec['base_height'], sec['B'], sec['a'], sec['t_base']
    c = m['cover_soil']
    phi_mm = r['stem_soil']['diameter']
    phi = phi_mm / 1000.
    fd = r['distribution']['diameter'] / 1000.
    fbb = r['base_bottom']['diameter'] / 1000.
    g = gancho_90(phi_mm, m['fyk'])
    if g is None:
        return None
    x_barra = a + tb - c - (0. if _AR.principal_por_fora(segment) else fd) - phi / 2.     # item 8.77: por fora
    y_pe = c + fd + fbb + phi / 2.
    lv = hb - y_pe - g['raio_eixo']
    if segment['typology'] == 'L-INT':
        sentido, lado = 1., 'talão'
        pe_disp = (B - c) - (x_barra + g['raio_eixo'])
    else:
        sentido, lado = -1., 'ponta'
        pe_disp = (x_barra - g['raio_eixo']) - c
    # cobrimento lateral da barra na base (confinamento, 9.4.1.1): no L-EXT a face x = B
    cob_lat = (B - x_barra - phi / 2.) if segment['typology'] == 'L-EXT' else \
        min(B - x_barra, x_barra) - phi / 2.
    return dict(phi=phi_mm, x_barra=x_barra, y_pe=y_pe, lv=lv, vertical_ate_pe=hb - y_pe,
                pe_disponivel=pe_disp, sentido=sentido, lado_pe=lado, cobrimento_lateral=cob_lat,
                **g)


def ancoragem_fuste_base(segment, esforcos=None, razao=None, boa=None):
    """Ancoragem da armadura da face do aterro do fuste dentro da base (item 4.7; D-36).

    Seção de início da ancoragem: topo da base (engaste do fuste). Duas formas, nesta ordem:
    (a) GANCHO a 90° (9.4.2.3 c, Tab. 9.1): ℓb,nec com α = 0,7 se o cobrimento no plano normal
        ao do gancho ≥ 3Ø (9.4.2.5; tomado o MENOR cobrimento do trecho, o das barras das
        extremidades) cabe no trecho vertical reto ℓv → pé = ponta reta de 8Ø;
    (b) PÉ HORIZONTAL LONGO: comprimento contado ao longo da barra, trecho vertical + pé, com
        α = 1 (sem o redutor do gancho; curva não contada) — leitura do SapataCalc / Bastos
        (2019, 1.6.5.2; CEB-70): pé = máx(8Ø; ℓb,nec − ℓv) ≤ pé disponível na base.
    Não atende se a curva não cabe na base (ℓv ≤ 0) ou se o pé necessário passa da face lateral
    da base — aumentar h da base ou usar Ø menor.
    razao = As,calc/As,ef (None: As,nec do engaste/As,ef, limitada a 1). boa = aderência
    (None: 9.3.1 — trecho vertical, inclinação > 45°, e pé junto à face inferior: boa).
    Devolve dict com o check em 'check'."""
    m, r = segment['materials'], segment['reinforcement']
    fck, fyk, gc, gs = _materiais(segment)
    bar = r['stem_soil']
    phi_mm = bar['diameter']
    phi = phi_mm / 1000.
    hb = segment['section']['base_height']
    As_ef = area_por_metro(phi_mm, bar['spacing']) / 1e4
    nome = 'Ancoragem fuste→base'
    if razao is None:
        es = esforcos if esforcos is not None else _ES.esforcos_trecho(segment)
        As_nec = as_nec_engaste(segment, es)
        razao = 1. if As_nec is None else As_nec / As_ef
    else:
        As_nec = None
    rz = min(max(razao, 0.), 1.)
    geo = geometria_fuste_base(segment)
    base = dict(phi=phi_mm, As_ef=As_ef, As_nec=As_nec, razao=razao, razao_usada=rz,
                geometria=geo)
    if abs(fyk - 250.) < 1e-6 or geo is None:
        motivo = ('CA-25 (barras lisas): ancoragem obrigatoriamente com gancho semicircular '
                  '(9.4.2.1 a e 9.4.2.3); o pé a 90° não se aplica — ancoragem não verificada'
                  if abs(fyk - 250.) < 1e-6 else
                  f'Ø{_n(phi_mm, 1)} sem pino de dobramento na Tab. 9.1 para fyk = '
                  f'{_n(fyk, 0)} MPa — ancoragem não verificada')
        base.update(ok=None, check=_D._check('fuste', nome, NAO_VERIFICADO, None, None, motivo,
                                              FONTE_ANC, [motivo]))
        return base
    # 9.3.1: o trecho vertical (inclinação 90° > 45°) e o pé junto à face inferior são de boa
    # aderência (h < 60: a ≤ 30 cm da face inferior; h ≥ 60: ≥ 30 cm abaixo da face superior)
    if boa is None:
        boa = boa_aderencia(90.) and boa_aderencia(0., geo['y_pe'], hb)
    lb = lb_basico(phi_mm, fck, fyk, gc, gs, boa)
    fb = fbd(fck, gc, fyk, phi_mm, boa)
    c_normal = min(m['cover_soil'], m['cover_free'])
    ag = alfa_gancho(c_normal, phi_mm)
    nec_g = lb_necessario(lb, phi_mm, ag, rz)
    nec_1 = lb_necessario(lb, phi_mm, 1., rz)
    lv = geo['lv']
    ponta = geo['ponta']
    cabe_curva = lv > _TOL
    gancho_ok = cabe_curva and nec_g <= lv + _TOL
    if gancho_ok:
        forma, pe = 'gancho', ponta
    else:
        forma, pe = 'pe', max(ponta, nec_1 - max(lv, 0.))
    ok = cabe_curva and pe <= geo['pe_disponivel'] + _TOL
    # confinamento da ancoragem (9.4.1.1): cobrimento ≥ 3Ø e distância livre entre barras ≥ 3Ø
    livre = bar['spacing'] - phi
    confinada = geo['cobrimento_lateral'] >= 3. * phi - _TOL and livre >= 3. * phi - _TOL
    desenv = max(lv, 0.) + geo['arco'] + pe
    mem = [f"{_bar_txt(bar)} (As,ef = {_cm2(As_ef)} cm²/m); "
           f"As,calc/As,ef = {_n(razao, 3)}" + (' → limitada a 1 (D-36)' if razao > 1 else ''),
           f"Aderência {'boa' if boa else 'má'} (9.3.1: trecho vertical e pé junto à face "
           f"inferior); fbd = η1·η2·η3·fctd = {_n(fb, 3)} MPa",
           f"ℓb = (Ø/4)·(fyd/fbd) ≥ 25Ø = {_cm(lb)} cm (9.4.2.4); ℓb,mín = "
           f"{_cm(lb_minimo(lb, phi_mm))} cm (9.4.2.5)",
           f"Gancho a 90°: D = {_n(geo['D'] * 1000, 1)} mm (Tab. 9.1), ponta reta 8Ø = "
           f"{_cm(ponta)} cm; pé para o {geo['lado_pe']}",
           f"Trecho vertical reto na base ℓv = h − c − Ø_dist − Ø_base,inf − Ø − D/2 = "
           f"{_cm(lv)} cm (pé sobre a malha inferior — D-36)",
           f"(a) com gancho: α = {_n(ag, 1)} (cobrimento normal ao gancho {_cm(c_normal)} cm "
           f"{'≥' if ag < 1 else '<'} 3Ø) → ℓb,nec = {_cm(nec_g)} cm "
           f"{'≤' if gancho_ok else '>'} ℓv = {_cm(lv)} cm",
           f"(b) pé horizontal (α = 1, perna contada): ℓb,nec = {_cm(nec_1)} cm → pé = "
           f"máx(8Ø; ℓb,nec − ℓv) = {_cm(max(ponta, nec_1 - max(lv, 0.)))} cm; disponível "
           f"{_cm(geo['pe_disponivel'])} cm"]
    if not cabe_curva:
        det = (f"A curva do gancho (D = {_n(geo['D'] * 1000, 1)} mm) não cabe na base de "
               f"h = {_cm(hb)} cm: aumentar h da base ou usar Ø menor")
    elif not ok:
        det = (f"Pé necessário {_cm(pe)} cm > disponível {_cm(geo['pe_disponivel'])} cm: "
               'aumentar h da base (trecho vertical) ou usar Ø menor')
    else:
        det = (f"{'Gancho a 90°' if forma == 'gancho' else 'Pé horizontal'} de {_cm(pe)} cm "
               f"para o {geo['lado_pe']} (ℓv = {_cm(lv)} cm; desenvolvido na base "
               f"{_cm(desenv)} cm)")
    mem.append(det)
    estado = _D._estado(ok)
    if ok and not confinada:
        estado = NAO_VERIFICADO
        mem.append(f"Confinamento (9.4.1.1): cobrimento lateral {_cm(geo['cobrimento_lateral'])} "
                   f"cm ou distância livre {_cm(livre)} cm < 3Ø = {_cm(3 * phi)} cm — detalhar "
                   'armadura transversal na ancoragem (9.4.2.6.1: 25 % da força de uma barra)')
    if phi_mm > 32.:
        mem.append('Ø > 32 mm: gancho não recomendado (9.4.2.1 c)')
    chk = _D._check('fuste', nome, estado, pe if cabe_curva else None, geo['pe_disponivel'], det,
                    FONTE_ANC, mem, forma=forma, lb=lb, lb_nec=nec_g if forma == 'gancho'
                    else nec_1, lv=lv, pe=pe)
    base.update(ok=ok, boa=boa, fbd=fb, lb=lb, lb_min=lb_minimo(lb, phi_mm), alfa_gancho=ag,
                lb_nec_gancho=nec_g, lb_nec_reto=nec_1, lv=lv, forma=forma, pe=pe,
                pe_disponivel=geo['pe_disponivel'], desenvolvido_base=desenv,
                confinada=confinada, check=chk)
    return base


def emenda_arranque(segment, anc, proporcao=1., uma_camada=True, dinamico=False):
    """Arranque (barra de espera ancorada na base como `ancoragem_fuste_base`) emendado por
    traspasse com a barra do fuste logo acima do topo da base (D-36).
    ℓb,nec da emenda com α = 1 (barras retas) e a mesma As,calc/As,ef do engaste; aderência boa
    (barras verticais, 9.3.1 a). ℓ0t = α0t·ℓb,nec ≥ ℓ0t,mín (9.5.2.2.1, Tab. 9.4); proporção ≤
    Tab. 9.3; Ø ≤ 32 mm (9.5.2). Armadura transversal (9.5.2.4.1): Ø ≥ 16 mm ou proporção ≥ 25 %
    → capaz da força de uma barra, Ast/2 em cada terço extremo da emenda (só as barras de
    distribuição do fuste, paralelas ao plano da emenda; em cada terço contam ⌊(ℓ0t/3)/s⌋
    barras) e barras fechadas se a distância livre entre emendas vizinhas (s − 2Ø) < 10Ø; caso
    contrário 9.4.2.6.1 (25 % da força de uma barra em ℓ0t)."""
    r = segment['reinforcement']
    fck, fyk, gc, gs = _materiais(segment)
    bar, dist = r['stem_soil'], r['distribution']
    phi_mm = bar['diameter']
    phi = phi_mm / 1000.
    nome = 'Emenda do arranque (traspasse)'
    if anc.get('lb') is None:
        msg = 'Ancoragem na base não verificada: emenda do arranque não verificada'
        return dict(ok=None, check=_D._check('fuste', nome, NAO_VERIFICADO, None, None, msg,
                                             FONTE_EMENDA, [msg]))
    lb = lb_basico(phi_mm, fck, fyk, gc, gs, True)
    nec = lb_necessario(lb, phi_mm, 1., anc['razao_usada'])
    t = traspasse_tracao(lb, nec, phi_mm, proporcao)
    pmax = proporcao_maxima_emendas(fyk, phi_mm, uma_camada, dinamico)
    A_bar = math.pi * phi ** 2 / 4.
    A_dist = math.pi * (dist['diameter'] / 1000.) ** 2 / 4.
    problemas = []
    if phi_mm > 32. + 1e-9:
        problemas.append('traspasse não permitido para Ø > 32 mm (9.5.2)')
    if proporcao > pmax + 1e-9:
        problemas.append(f"proporção emendada {_n(proporcao * 100, 0)} % > máxima "
                         f"{_n(pmax * 100, 0)} % (Tab. 9.3)")
    forte = phi_mm >= 16. - 1e-9 or proporcao >= .25 - 1e-9
    if forte:
        n_terco = math.floor(t['l0t'] / 3. / dist['spacing'] + 1e-9)
        Ast_terco = n_terco * A_dist
        ok_t = Ast_terco >= A_bar / 2. - 1e-12
        txt_t = (f"armadura transversal (9.5.2.4.1): {n_terco} barra(s) Ø{_n(dist['diameter'], 1)} "
                 f"por terço extremo = {_n(Ast_terco * 1e4, 3)} cm² ≥? Ast/2 = "
                 f"{_n(A_bar / 2 * 1e4, 3)} cm²")
        livre = bar['spacing'] - 2. * phi
        if livre < 10. * phi - 1e-9:
            problemas.append(f"distância livre entre emendas {_cm(livre)} cm < 10Ø: a armadura "
                             'transversal deve ser de barras fechadas (9.5.2.4.1) — muros não '
                             'levam estribos' + ('; grampos fechados detalhados à parte pelo projetista (D-212)'
                                                 if _AR.principal_por_fora(segment) else ''))
    else:
        n = math.floor(t['l0t'] / dist['spacing'] + 1e-9)
        Ast_terco = n * A_dist
        ok_t = Ast_terco >= .25 * A_bar - 1e-12
        txt_t = (f"armadura transversal (9.4.2.6.1): {n} barra(s) em ℓ0t = "
                 f"{_n(Ast_terco * 1e4, 3)} cm² ≥? 25 % de uma barra = "
                 f"{_n(.25 * A_bar * 1e4, 3)} cm²")
    if not ok_t:
        problemas.append(txt_t.replace('≥?', '<'))
    ok = not problemas
    mem = [f"Arranque Ø{_n(phi_mm, 1)} ancorado na base (ver Ancoragem fuste→base) e emendado "
           'por traspasse acima do topo da base (seção do engaste)',
           f"ℓb = {_cm(lb)} cm (boa aderência, barras verticais — 9.3.1 a); ℓb,nec = α·ℓb·"
           f"As,calc/As,ef = 1·{_cm(lb)}·{_n(anc['razao_usada'], 3)} ≥ ℓb,mín → {_cm(nec)} cm",
           f"Proporção emendada na mesma seção {_n(proporcao * 100, 0)} % (máx. "
           f"{_n(pmax * 100, 0)} %, Tab. 9.3) → α0t = {_n(t['alfa_0t'], 1)} (Tab. 9.4)",
           f"ℓ0t = α0t·ℓb,nec = {_cm(t['alfa_0t'] * nec)} cm ≥ ℓ0t,mín = máx(0,3·α0t·ℓb; 15Ø; "
           f"20 cm) = {_cm(t['l0t_min'])} cm → ℓ0t = {_cm(t['l0t'])} cm",
           txt_t]
    mem += problemas
    det = (f"ℓ0t = {_cm(t['l0t'])} cm (α0t = {_n(t['alfa_0t'], 1)})" if ok else
           '; '.join(problemas))
    chk_t = None
    if _AR.principal_por_fora(segment):
        # item 8.77d: a armadura transversal da emenda é a distribuição do fuste (a automática dela resolve), e o resto (Ø,
        # proporção, distância livre entre emendas) é da barra do fuste: duas verificações, cada uma com a sua posição
        prob_b = [x for x in problemas if x != txt_t.replace('≥?', '<')]
        det_b = f"ℓ0t = {_cm(t['l0t'])} cm (α0t = {_n(t['alfa_0t'], 1)})" if not prob_b else '; '.join(prob_b)
        chk = _D._check('fuste', nome, _D._estado(not prob_b), t['l0t'], None, det_b, FONTE_EMENDA, mem[:-len(problemas) or None] + prob_b,
                        l0t=t['l0t'], alfa_0t=t['alfa_0t'])
        chk_t = _D._check('fuste', 'Emenda do arranque — armadura transversal', _D._estado(ok_t), Ast_terco, None,
                          txt_t, FONTE_EMENDA, [txt_t])
        ok = not prob_b and ok_t
    else:
        chk = _D._check('fuste', nome, _D._estado(ok), t['l0t'], None, det, FONTE_EMENDA, mem,
                        l0t=t['l0t'], alfa_0t=t['alfa_0t'])
    extra = dict(check_transversal=chk_t) if chk_t else {}       # só no arranjo do 8.77 (a saída de antes fica igual)
    return dict(ok=ok, lb=lb, lb_nec=nec, proporcao=proporcao, proporcao_max=pmax,
                armadura_transversal=Ast_terco, check=chk, **extra, **t)


# ============================================================================= cortes
def corte_barras_fuste(segment, esforcos=None, fracao_curta=.5, passo=.01, n_busca=400):
    """Interrupção de parte das barras da face do aterro do fuste (barras alternadas; padrão
    metade) — NBR 6118:2026, 18.3.2.3.1 com aℓ = 1,5d (19.4.1), por metro (D-36):

    - diagrama de forças R(y') = As,calc(y')·fyd (= M/z da flexão simples com γn·M de ELU e
      d(y')), decalado de aℓ = 1,5·d_engaste para cima (a d maior: decalagem maior, a favor da
      segurança): R_dec(y) = R(máx(h; y − aℓ)); demanda em área: máx(R_dec/fyd; ρmín·b·t(y));
    - B = cota a partir da qual As,longa = (1 − f)·As,ef cobre a demanda (barras curtas
      desnecessárias); A = cota mais alta em que As,calc decalada ≥ As,ef (tensão máxima nas
      curtas); sem cruzamento, A = topo da base (a favor da segurança);
    - fim da barra curta: y_fim = máx(A + ℓb,nec; B + 10Ø) com ℓb,nec reto (α = 1), As,calc/As,ef
      = 1 e aderência boa (barras verticais);
    - só se o espaçamento das longas s/(1 − f) ≤ mín(20 cm; 2·t_mín) (20.1); acima do corte (e na
      faixa d + ℓb,nec abaixo do fim das curtas, onde elas ainda não contam — 19.4.1) a
      cortante VRd1 e a fissuração (ELS-W frequente) são verificadas só com as longas; se
      falharem, y_fim sobe em `passo` até atender ou chegar ao topo (sem corte).
    Comprimentos medidos A PARTIR DO TOPO DA BASE. Devolve {permitido, motivo, y_A, y_B, y_fim,
    L_longa, L_curta, aℓ, lb_nec, s_longa, As_longa, ...}."""
    es = esforcos if esforcos is not None else _ES.esforcos_trecho(segment)
    sec, m, r = segment['section'], segment['materials'], segment['reinforcement']
    fck, fyk, gc, gs = _materiais(segment)
    hb, H = sec['base_height'], sec['wall_height']
    bar = r['stem_soil']
    phi_mm, s = bar['diameter'], bar['spacing']
    phi = phi_mm / 1000.
    As_ef = area_por_metro(phi_mm, s) / 1e4
    As_l = (1. - fracao_curta) * As_ef
    s_l = s / (1. - fracao_curta)
    rho = _D.rho_min(fck, fyk, gc, gs)
    fu = es['fuste']
    d0 = _ES.d_fuste(segment, hb)
    al = decalagem_laje(d0)
    lb = lb_basico(phi_mm, fck, fyk, gc, gs, True)
    lbn = lb_necessario(lb, phi_mm, 1., 1.)
    L_longa = (H - hb) - m['cover_free']
    t_min = min(sec['t_top'], sec['t_base'])
    smax = min(_D.S_MAX_PRINCIPAL, 2. * t_min)
    out = dict(fracao_curta=fracao_curta, As_ef=As_ef, As_longa=As_l, s_longa=s_l, a_l=al,
               d_engaste=d0, lb=lb, lb_nec=lbn, L_longa=L_longa, L_curta=None, y_A=None,
               y_B=None, y_fim=None, permitido=False, motivo='')

    def t_de(y):
        return _ES.espessura_fuste(sec, y)

    memo_as = {}                      # desempenho (05/11/2026): a mesma cota não é recalculada (resultado idêntico)

    def as_calc(yp):
        if yp not in memo_as:
            memo_as[yp] = _as_calc(yp)
        return memo_as[yp]

    def _as_calc(yp):
        # item 8.50: com reaterro antes do travamento, a maior das duas fases
        Ms = [vm[1] for vm in _ES.esforcos_fuste_combinacao(fu, yp, 'ELU')]
        M = max(Ms)
        if min(Ms) < -_TOL:
            return math.inf                   # face livre tracionada: não cortar (D-36)
        fl = _as_fuste(segment, fu, t_de(yp), _ES.d_fuste(segment, yp), max(M, 0.))
        return math.inf if fl['As'] is None else fl['As']

    def calc_dec(y):
        return as_calc(max(hb, y - al))

    def demanda(y):
        return max(calc_dec(y), rho * t_de(y))

    if s_l > smax + 1e-9:
        out['motivo'] = (f"espaçamento das barras longas {_cm(s_l)} cm > mín(20 cm; 2t) = "
                         f"{_cm(smax)} cm (20.1): todas as barras até o topo")
        return out
    ys = [hb + (H - hb) * i / n_busca for i in range(n_busca + 1)]

    def ultimo_acima(f, lim):
        """Maior y amostrado com f(y) > lim e bisseção até a próxima amostra (None se nenhum)."""
        # de cima para baixo, parando na primeira que passa: o mesmo "maior índice" da varredura completa, sem avaliar o resto
        k = next((i for i in range(len(ys) - 1, -1, -1) if f(ys[i]) > lim + 1e-12), None)
        if k is None:
            return None
        if k == len(ys) - 1:
            return ys[-1]
        lo, hi = ys[k], ys[k + 1]
        for _ in range(60):
            mid = (lo + hi) / 2.
            if f(mid) > lim + 1e-12:
                lo = mid
            else:
                hi = mid
        return hi

    yB = ultimo_acima(demanda, As_l)
    yB = hb if yB is None else yB
    yA = ultimo_acima(calc_dec, As_ef - 1e-12)
    yA = hb if yA is None else yA
    y_fim = max(yA + lbn, yB + 10. * phi)
    out.update(y_A=yA, y_B=yB, y_regra=y_fim)
    bar_l = dict(diameter=phi_mm, spacing=s_l)
    k_v = []

    memo_v, memo_w = {}, {}          # desempenho (05/11/2026): cada cota passa ou falha sempre igual; não recalcula

    def cortante_ok(y):
        if y not in memo_v:
            gn = _D.gamma_n_balanco(t_de(y))
            Vd = gn * max(abs(vm[0]) for vm in _ES.esforcos_fuste_combinacao(fu, y, 'ELU', False))
            scp = -gn * fu['combinacoes']['ELU'].get('N_tracao', 0.) / t_de(y)              # P.6c9d
            memo_v[y] = not Vd > _D.vrd1_laje(_ES.d_fuste(segment, y), As_l, fck, gc, sigma_cp=scp)['VRd1'] + 1e-9
        return memo_v[y]

    def fissuracao_ok(y):
        if y not in memo_w:
            Mf = max(vm[1] for vm in _ES.esforcos_fuste_combinacao(fu, y, 'FREQUENTE', False))
            ok = True
            nt = fu['combinacoes']['FREQUENTE'].get('N_tracao', 0.)                         # P.6c9d
            if Mf > _TOL or nt > 0.:
                w = _D._fissuracao(Mf, 1., _ES.d_fuste(segment, y), t_de(y), bar_l, m, nt, _D._d_livre(segment, t_de(y)))['wk']
                ok = not w > _D.WK_LIMITE[m['exposure_class']] + 1e-9
            memo_w[y] = ok
        return memo_w[y]

    def acima_ok(yf):
        """Cortante (19.4.1) e fissuração (17.3.3.2) só com as longas acima do corte."""
        pts = [y for y in ys if y >= yf - (d0 + lbn) - 1e-12] + [max(hb, yf - (d0 + lbn))]
        for y in pts:
            if not cortante_ok(y):
                k_v.append(('cortante', y))
                return False
            if y >= yf - 1e-12 and not fissuracao_ok(y):
                k_v.append(('fissuração', y))
                return False
        return True

    while y_fim < hb + L_longa - _TOL and not acima_ok(y_fim):
        y_fim += passo
    if y_fim >= hb + L_longa - _TOL:
        motivo = (f"o fim das barras curtas (y = {_n(y_fim)} m) chega ao topo do fuste: todas as "
                  'barras até o topo')
        if k_v:
            motivo += f" ({k_v[-1][0]} com só as longas)"
        out.update(y_fim=y_fim, motivo=motivo)
        return out
    out.update(permitido=True, y_fim=y_fim, L_curta=y_fim - hb,
               motivo=(f"elevado de {_n(out['y_regra'])} para {_n(y_fim)} m pela {k_v[0][0]} "
                       'com só as longas') if k_v else '')
    return out


def _check_corte(segment, corte, emenda, l0t):
    bar = segment['reinforcement']['stem_soil']
    if corte['permitido']:
        Lc = corte['L_curta'] if emenda != 'arranque' else max(corte['L_curta'], l0t or 0.)
        det = (f"{_n(corte['fracao_curta'] * 100, 0)} % das barras (alternadas) com "
               f"{_cm(Lc)} cm acima do topo da base; as demais até o topo ({_cm(corte['L_longa'])}"
               ' cm)')
    else:
        det = f"Sem corte: {corte['motivo']}"
    mem = [f"Decalagem aℓ = 1,5d = 1,5·{_cm(corte['d_engaste'], 2)} = {_cm(corte['a_l'], 2)} cm "
           '(19.4.1 → 18.3.2.3.1)',
           f"Barras longas: {_bar_txt(dict(diameter=bar['diameter'], spacing=corte['s_longa']))} "
           f"= {_cm2(corte['As_longa'])} cm²/m"]
    if corte['y_B'] is not None:
        mem += [f"Ponto B (curtas desnecessárias no diagrama decalado, mínima incluída): y = "
                f"{_n(corte['y_B'], 3)} m; ponto A (tensão máxima nas curtas): y = "
                f"{_n(corte['y_A'], 3)} m",
                f"Fim das curtas = máx(A + ℓb,nec; B + 10Ø) = máx({_n(corte['y_A'], 3)} + "
                f"{_n(corte['lb_nec'], 3)}; {_n(corte['y_B'], 3)} + "
                f"{_n(10 * bar['diameter'] / 1000, 3)}) = {_n(corte['y_regra'], 3)} m "
                '(ℓb,nec reto, As,calc/As,ef = 1, boa aderência)']
        if corte['motivo'] and corte['permitido']:
            mem.append(corte['motivo'])
    if emenda == 'arranque' and corte['permitido'] and l0t and l0t > corte['L_curta']:
        mem.append(f"Arranque: curtas prolongadas até cobrir o traspasse ℓ0t = {_cm(l0t)} cm")
    mem.append(det)
    return _D._check('fuste', 'Corte de barras', ATENDE, corte['L_curta'], corte['L_longa'], det,
                     FONTE_CORTE, mem, informativo=True)


# ============================================================================= trecho
def ancoragem_trecho(segment, esforcos=None, emenda=None, proporcao_emendada=1.,
                     fracao_curta=.5):
    """Item 4.7 de um trecho validado: ancoragem do fuste na base, arranque (sempre calculado;
    vira check só com `emenda='arranque'`), cortes de barras no fuste e os comprimentos das
    barras para o detalhamento (item 5.1), medidos a partir do topo da base.
    emenda: 'continua' (padrão — barra da base ao topo, sem emenda na seção crítica, D-36) ou
    'arranque' (espera ancorada na base + traspasse acima do topo da base).
    Devolve {ancoragem, arranque, corte, barras, checks, avisos, pendencias, hipoteses}."""
    emenda = emenda or emenda_padrao(segment)
    if emenda not in EMENDAS:
        raise ValueError(f"Emenda do fuste deve ser uma de: {', '.join(EMENDAS)}.")
    es = esforcos if esforcos is not None else _ES.esforcos_trecho(segment)
    anc = ancoragem_fuste_base(segment, es)
    arr = emenda_arranque(segment, anc, proporcao_emendada)
    corte = corte_barras_fuste(segment, es, fracao_curta)
    checks = [anc['check']]
    if emenda == 'arranque':
        checks.append(arr['check'])
        if arr.get('check_transversal'):
            checks.append(arr['check_transversal'])
    l0t = arr.get('l0t')
    checks.append(_check_corte(segment, corte, emenda, l0t))
    geo = anc['geometria']
    na_base = None
    if anc.get('lb') is not None and geo is not None and anc['lv'] > _TOL:
        na_base = dict(vertical_reto=anc['lv'], vertical_ate_eixo_pe=geo['vertical_ate_pe'],
                       D=geo['D'], arco=geo['arco'], pe=anc['pe'], lado_pe=geo['lado_pe'],
                       desenvolvido=anc['desenvolvido_base'])
    Lc = corte['L_curta']
    if emenda == 'arranque' and Lc is not None and l0t:
        Lc = max(Lc, l0t)
    barras = dict(emenda=emenda, na_base=na_base, longa=corte['L_longa'], curta=Lc,
                  arranque=(None if emenda != 'arranque' or l0t is None else
                            dict(projecao=l0t, na_base=na_base)),
                  referencia='comprimentos acima do topo da base (y = h), em m')
    avisos, pend = [], []
    if anc['check']['estado'] == NAO_VERIFICADO:
        pend.append('Ancoragem fuste→base: ' + anc['check']['detalhe'])
    pend.append('Comprimentos de barras (longa/curta, pé, arranque) a arredondar e desenhar no '
                'detalhamento (item 5.1); gancho no topo do fuste não calculado.')
    hip = ['Ancoragem do fuste a partir do topo da base: gancho a 90° (α = 0,7 se cobrimento '
           '≥ 3Ø) ou pé horizontal com α = 1 e perna contada; pé sobre a malha inferior (D-36)',
           f"Emenda do fuste: {'barra contínua' if emenda == 'continua' else 'arranque + traspasse'}"
           ' (padrão: contínua — D-36)',
           'Corte de barras: diagrama As,calc·fyd decalado de aℓ = 1,5d (19.4.1), ℓb,nec além de '
           'A e 10Ø além de B (18.3.2.3.1); só as longas acima do corte na cortante e na '
           'fissuração (D-36)']
    return dict(ancoragem=anc, arranque=arr, corte=corte, barras=barras, checks=checks,
                avisos=avisos, pendencias=pend, hipoteses=hip)
