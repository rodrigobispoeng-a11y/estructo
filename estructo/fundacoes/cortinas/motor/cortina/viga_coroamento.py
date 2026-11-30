"""Viga de coroamento da cortina em balanço (item 8.16; ESPECIFICACAO, Cálculo da cortina, item 8;
D-78, D-84, D-98). Cálculo puro, sem Streamlit. Unidades: m, kPa; fck/fyk em MPa; Ø em mm nas entradas
(como no bloco `cortina.viga`), em m dentro das contas; áreas de aço em m² (cm² na memória) e
Asw/s em m²/m.

Em balanço sem tirantes a viga não recebe carga calculada (D-78): amarra o topo das estacas e
distribui diferenças entre elas. Não há MSd nem VSd; as verificações são CONSTRUTIVAS (NBR 6118:2026):
- largura b ≥ max(D, Dp) (a cabeça da estaca fica dentro da viga; D-84); b < D + 0,20 m (padrão
  prático da D-78) só gera aviso;
- cabeça da estaca dentro dos estribos: r_s + Ø/2 ≤ b/2 − c − Øt (barras da estaca no interior da
  armação da viga, viga centrada na estaca — D-98);
- ancoragem RETA das barras longitudinais da estaca na viga (9.3.1: barra vertical → boa aderência;
  9.3.2.1 fbd = η1·η2·η3·fctd; 9.4.2.4 ℓb = (Ø/4)·fyd/fbd ≥ 25Ø; 9.4.2.5 ℓb,nec = α·ℓb·As,calc/As,ef ≥
  ℓb,mín = máx(0,3ℓb; 10Ø; 100 mm)) contra o comprimento disponível, por padrão (conservador, D-98)
  ℓ_disp = h − c − Øt − Ø_sup (a barra sobe da face inferior da viga — arrasamento — e para SOB a
  camada superior: estribo e longitudinal superior); opção `ldisp_modo='cobrimento'`: ℓ_disp = h − c
  (a barra passa entre estribos e longitudinais até o cobrimento da face superior). As,calc/As,ef = 1
  por padrão (D-98); gancho a 90° opcional (α = 0,7 se o cobrimento lateral ≥ 3Ø; o gancho inteiro
  dentro de ℓ_disp: ℓb,nec + D_pino/2 + Ø), com aviso de que a NBR 6118 não admite gancho em barra que
  tende a ser comprimida (9.4.2.1 — a barra da estaca alterna tração e compressão; D-98);
- longitudinal mínima de viga em CADA face, superior e inferior (17.3.5.2.1, ρmín da Tab. 17.3 ou do
  Md,mín, na seção b × h; a viga pode ser fletida nos dois sentidos — D-98) e máxima As + As' ≤ 4 % Ac
  (17.3.5.2.4);
- armadura de pele se h > 60 cm (17.3.5.2.3: 0,10 %·Ac,alma por face, Ac,alma = b·h, s ≤ 20 cm, "não
  sendo necessária uma armadura superior a 5 cm²/m por face" — teto aplicado com a altura h da face:
  As,pele = mín(0,10 %·b·h; 5 cm²/m·h) — D-98);
- estribos: ρsw,mín = 0,2·fctm/fywk (17.4.1.1.1, fywk = mín(fyk; 500 MPa) — D-98), Asw/s ≥ ρsw·b;
  5 mm ≤ Øt ≤ b/10 (18.3.3.2); espaçamento longitudinal ≤ 0,6d ≤ 300 mm e transversal entre ramos
  ≤ d ≤ 800 mm (18.3.3.2 com VSd = 0: VSd ≤ 0,67·VRd2 e ≤ 0,20·VRd2);
- espaçamento livre horizontal das longitudinais ≥ máx(20 mm; Ø; 1,2·dmáx) (18.3.2.2; dmáx não está
  no modelo — parâmetro `d_agregado`);
- cobrimento ≥ Tab. 7.2 "elemento em contato com o solo" pela CAA.

Concreto da viga: fck, γc, fyk e γs dos MATERIAIS do trecho — a Tab. 4 da NBR 6122:2022 (D-95) é das
estacas moldadas in loco, não da viga moldada a céu aberto (D-98). Cobrimento da viga = campo próprio (`viga.cobrimento`, face em contato com o solo contido; D-165, revê a D-98). Altura
útil d = h − c − Øt − Ø/2, a MENOR entre as duas faces (conservador).

Item 8.38 (MELHORIAS_CORTINAS P7.5; D-154) — cortina TRAVADA no topo: com fase que tem apoio (laje,
estronca, tirante) na altura da viga (profundidade z ≤ z_arr = topo do terreno contido − cota do
arrasamento, `apoios_na_viga`), a viga recebe a reação de cálculo do apoio por metro (Rd_m, da
análise das fases com apoios — `apoios.analise_fase`; envoltória |ΣRd_m| entre as fases,
`carga_apoios_topo`) e é dimensionada à FLEXÃO HORIZONTAL entre as estacas armadas (vão L =
espaçamento das armadas, a largura tributária da reação): viga contínua de vãos iguais com carga
uniforme, momentos nos apoios pela equação dos três momentos (Clapeyron) e M/V máximos de todos os
vãos (`esforcos_viga_continua`); seção b × h girada (largura bw = h, altura útil horizontal
d_h = b − c − Øt − Ø/2), armadura da face lateral = as duas barras de canto (uma de cada camada) e a
pele dessa face (NBR 6118:2026, 17.2.2 e 14.6.4.3 pela `dimensionamento.flexao_simples`), com o
mínimo de tração da 17.3.5.2.1 nessa face (ρmín·b·h); cortante
horizontal pelo modelo I (17.4.2.2) com os 2 ramos horizontais do estribo fechado e o espaçamento
máximo da 18.3.3.2 com esse VSd. Sem apoio na viga: verificações só construtivas (como antes).

Hipóteses e escolhas: docs/DUVIDAS.md D-78, D-84, D-98, D-154.
"""
import math

import numpy as np

from estructo.fundacoes.cortinas.motor import ancoragem as AN
from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE, NAO_APLICAVEL = EST.ATENDE, EST.NAO_ATENDE, EST.NAO_APLICAVEL
ELEMENTO = 'viga_coroamento'
TOL = 1e-9

H_PELE = .60                 # m, NBR 6118:2026, 17.3.5.2.3: pele dispensável com h ≤ 60 cm
RHO_PELE = .001              # NBR 6118:2026, 17.3.5.2.3: 0,10 %·Ac,alma por face
S_PELE_MAX = .20             # m, NBR 6118:2026, 17.3.5.2.3
AS_PELE_TETO = 5e-4          # m²/m de altura da face, NBR 6118:2026, 17.3.5.2.3 ("não superior a 5 cm²/m por face")
LDISP_MODOS = ('sob_camada_superior', 'cobrimento')   # ℓ_disp = h − c − Øt − Ø_sup (padrão) | h − c (D-98)
RHO_SW_COEF = .2             # NBR 6118:2026, 17.4.1.1.1: ρsw,mín = 0,2·fctm/fywk
FYWK_MAX = 500.              # MPa, teto de fywk no ρsw,mín (conservador com CA-60 — D-98)
PHI_T_MIN = 5.               # mm, NBR 6118:2026, 18.3.3.2
PHI_T_MAX_B = .1             # NBR 6118:2026, 18.3.3.2: Øt ≤ b/10
S_MAX_FRACAO_D = .6          # NBR 6118:2026, 18.3.3.2 (VSd ≤ 0,67·VRd2): smáx = 0,6d ≤ 300 mm
S_MAX_ABS = .30
ST_MAX_ABS = .80             # NBR 6118:2026, 18.3.3.2 (VSd ≤ 0,20·VRd2): st,máx = d ≤ 800 mm
S_LIVRE_MIN = .020           # m, NBR 6118:2026, 18.3.2.2
S_LIVRE_AGREGADO = 1.2       # × dmáx, NBR 6118:2026, 18.3.2.2

VERIF_LARGURA = 'Viga — largura'
VERIF_CABECA = 'Viga — cabeça da estaca dentro dos estribos'
VERIF_ANCORAGEM = 'Viga — ancoragem das barras da estaca'
VERIF_AS_MIN_SUP = 'Viga — armadura longitudinal mínima (face superior)'
VERIF_AS_MIN_INF = 'Viga — armadura longitudinal mínima (face inferior)'
VERIF_AS_MAX = 'Viga — armadura longitudinal máxima'
VERIF_PELE = 'Viga — armadura de pele'
VERIF_ESTRIBO_MIN = 'Viga — estribos mínimos'
VERIF_ESTRIBO_PHI = 'Viga — diâmetro do estribo'
VERIF_ESTRIBO_S = 'Viga — espaçamento dos estribos'
VERIF_RAMOS = 'Viga — espaçamento entre ramos dos estribos'
VERIF_BARRAS_RAMOS = 'Viga — barras nos cantos dos estribos'
VERIF_LONG_S = 'Viga — espaçamento das longitudinais'
VERIF_COBRIMENTO = 'Viga — cobrimento'

FONTE_LARGURA = 'D-84 (b ≥ max(D, Dp): a cabeça da estaca fica dentro da viga); padrão D + 0,20 m (D-78)'
FONTE_CABECA = 'Geometria: barras da estaca no interior dos estribos da viga centrada na estaca (D-98)'
FONTE_ANC = ('NBR 6118:2026, 9.3.1 (barra vertical: boa aderência), 9.3.2.1 (fbd), 9.4.2.4 (ℓb), '
             '9.4.2.5 (ℓb,nec, ℓb,mín, α do gancho), 9.4.2.1 (gancho), Tab. 9.1 (pino); ℓ_disp = '
             'h − c − Øt − Ø_sup por padrão; As,calc/As,ef = 1 por padrão (D-98)')
FONTE_AS_MIN = ('NBR 6118:2026, 17.3.5.2.1 (ρmín, Tab. 17.3 ou Md,mín) na seção b × h, em cada face '
                '(D-98)')
FONTE_AS_MAX = 'NBR 6118:2026, 17.3.5.2.4 (As + As\' ≤ 4 % Ac)'
FONTE_PELE = ('NBR 6118:2026, 17.3.5.2.3 (h > 60 cm: 0,10 %·Ac,alma por face, s ≤ 20 cm, até 5 cm²/m '
              'por face — teto com a altura h, D-98)')
FONTE_ESTRIBO = 'NBR 6118:2026, 17.4.1.1.1 (ρsw,mín = 0,2·fctm/fywk; fywk ≤ 500 MPa — D-98)'
FONTE_PHI_T = 'NBR 6118:2026, 18.3.3.2 (5 mm ≤ Øt ≤ b/10)'
FONTE_S = 'NBR 6118:2026, 18.3.3.2 (VSd = 0 ≤ 0,67·VRd2: smáx = 0,6d ≤ 300 mm; D-78)'
FONTE_ST = 'NBR 6118:2026, 18.3.3.2 (VSd = 0 ≤ 0,20·VRd2: st,máx = d ≤ 800 mm; D-78)'
FONTE_LONG_S = ('NBR 6118:2026, 18.3.2.2 (livre horizontal ≥ 20 mm, ≥ Ø, ≥ 1,2·dmáx — dmáx não '
                'informado no modelo)')
FONTE_COB = 'NBR 6118:2026, Tab. 7.2 (elemento em contato com o solo, pela CAA); c = cobrimento da viga, campo próprio'

AVISO_SEM_CARGA = ('Viga de coroamento da cortina em balanço sem tirantes: não recebe carga calculada '
                   '(MSd = VSd = 0); verificações apenas construtivas — dimensões, armaduras mínimas, '
                   'estribos e ancoragem das barras da estaca (D-78, D-98).')
AVISO_COM_CARGA = ('Viga de coroamento com a cortina travada no topo: recebe a reação de cálculo do apoio '
                   '{apoios} (q_d = |ΣRd| = {q} kN/m, fase "{fase}") e é dimensionada à flexão horizontal '
                   'entre as estacas armadas (vão L = {L} m, viga contínua de {n} vão(s) iguais, equação dos '
                   'três momentos); as verificações construtivas continuam valendo.')
VERIF_FLEX_H = 'Viga — flexão horizontal (reação do apoio no topo)'
VERIF_VRD2_H = 'Viga — cortante horizontal, compressão diagonal (VRd2)'
VERIF_VRD3_H = 'Viga — cortante horizontal, tração diagonal (VRd3)'
VERIF_S_H = 'Viga — espaçamento dos estribos (cortante horizontal)'
VERIF_AS_MIN_H = 'Viga — armadura mínima da face lateral (flexão horizontal)'
FONTE_AS_MIN_H = ('NBR 6118:2026, 17.3.5.2.1 (ρmín da Tab. 17.3 ou do Md,mín = 0,8·W0·fctk,sup) na seção '
                  'girada h × b (Ac = b·h), face lateral tracionada = 2 barras de canto + pele (D-154)')
FONTE_ESF_H = ('Viga contínua de vãos iguais com carga uniforme: equação dos três momentos (Clapeyron; '
               'Süssekind, Curso de Análise Estrutural, v. 2); carga = Rd por metro da fase com apoio na '
               'viga (D-154)')
FONTE_FLEX_H = ('NBR 6118:2026, 17.2.2 (bloco retangular), 14.6.4.3 (x/d ≤ 0,45); seção girada bw = h, '
                'd_h = b − c − Øt − Ø/2; As da face = 2 barras de canto + pele da face (D-154); ' + FONTE_ESF_H)
FONTE_VRD_H = ('NBR 6118:2026, 17.4.2.2 (modelo I, α = 90°): VRd2 = 0,27·αv2·fcd·bw·d, VRd3 = Vc0 + Vsw; '
               'Asw = 2 ramos horizontais do estribo fechado (D-154)')
FONTE_S_H = 'NBR 6118:2026, 18.3.3.2 (VSd ≤ 0,67·VRd2: 0,6d ≤ 300 mm; senão 0,3d ≤ 200 mm), com d = d_h'
RAMOS_HORIZONTAIS = 2        # estribo fechado: os dois ramos horizontais (topo e fundo) — D-154
TOL_COTA = 1e-3              # m: apoio "na viga" com z ≤ z_arr + 1 mm (D-154)
AVISO_GANCHO = ('Gancho nas barras da estaca: a NBR 6118:2026 (9.4.2.1) não admite gancho em barras '
                'que tendem a ser comprimidas nem nas com alternância de tração e compressão — a barra '
                'da estaca da cortina pode ficar no lado comprimido (orientação não garantida). Use a '
                'ancoragem reta (aumentar h) ou confirme com o engenheiro (D-98).')


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _phi_txt(phi):
    return _n(phi, 1).replace(',0', '')


def _cm2(a):
    return _n(a * 1e4)


def _check(verificacao, estado, valor, limite, detalhe, fonte, memoria=None, **extra):
    return DM._check(ELEMENTO, verificacao, estado, valor, limite, detalhe, fonte, memoria, **extra)


def area_barras(n, phi_mm):
    """Área de n barras de Ø (mm), em m²."""
    return n * math.pi * (phi_mm / 1000.) ** 2 / 4.


# ============================================================================= funções puras
def altura_util(h, c, phi_t_mm, phi_mm):
    """d = h − c − Øt − Ø/2 (m)."""
    return h - c - phi_t_mm / 1000. - phi_mm / 2000.


def armadura_minima_face(b, h, fck, fyk, gamma_c, gamma_s):
    """As,mín (m²) de UMA face: ρmín·b·h (NBR 6118:2026, 17.3.5.2.1; `dimensionamento.rho_min`: Tab.
    17.3 no seu domínio, senão Md,mín = 0,8·W0·fctk,sup). Devolve (As_min, ρmín)."""
    rho = DM.rho_min(fck, fyk, gamma_c, gamma_s)
    return rho * b * h, rho


def armadura_pele_minima(b, h):
    """As,pele (m²) por face lateral (NBR 6118:2026, 17.3.5.2.3): se h > 60 cm, 0,10 %·Ac,alma
    (Ac,alma = b·h), "não sendo necessária uma armadura superior a 5 cm²/m por face" — teto em m² com
    a altura h da face (a maior medida da face, conservador): mín(0,10 %·b·h; 5 cm²/m·h) (D-98);
    senão 0."""
    if h <= H_PELE + TOL:
        return 0.
    return min(RHO_PELE * b * h, AS_PELE_TETO * h)


def estribo_minimo(b, fck, fyk):
    """(Asw/s)mín = ρsw,mín·bw (m²/m), ρsw,mín = 0,2·fctm/fywk (NBR 6118:2026, 17.4.1.1.1; estribos
    verticais, sen α = 1), fywk = mín(fyk; 500 MPa) (D-98). Devolve (Asw_s_min, ρsw,mín)."""
    rho = RHO_SW_COEF * DM.fctm(fck) / min(fyk, FYWK_MAX)
    return rho * b, rho


def espacamento_max_estribos(d):
    """smáx = 0,6d ≤ 300 mm (NBR 6118:2026, 18.3.3.2, VSd ≤ 0,67·VRd2 — aqui VSd = 0, D-78)."""
    return min(S_MAX_FRACAO_D * d, S_MAX_ABS)


def espacamento_max_ramos(d):
    """st,máx = d ≤ 800 mm (NBR 6118:2026, 18.3.3.2, VSd ≤ 0,20·VRd2 — aqui VSd = 0, D-78)."""
    return min(d, ST_MAX_ABS)


def espacamento_ramos(b, c, phi_t_mm, ramos):
    """Distância entre eixos de ramos sucessivos (m), ramos igualmente espaçados: os extremos ficam a
    c + Øt/2 das faces → (b − 2c − Øt)/(ramos − 1)."""
    return (b - 2. * c - phi_t_mm / 1000.) / (ramos - 1)


def largura_estribo(b, c, phi_t_mm, ramos):
    """Largura de eixos de cada estribo fechado (m). 4 ramos (D-165, escolha do projeto; a NBR 6118 não fixa): dois estribos iguais com
    2/3 da largura de eixos, deslocados, para os quatro ramos ficarem equiespaçados: st = (b − 2c − Øt)/3."""
    w = b - 2. * c - phi_t_mm / 1000.
    return w * 2. / 3. if ramos == 4 else w


def _entre(a, b, n):
    """`n` pontos equiespaçados estritamente entre a e b."""
    return [a + (b - a) * (j + 1) / (n + 1) for j in range(n)]


def posicoes_barras(b, c, phi_t_mm, n, phi_mm, ramos=2):
    """x das `n` barras longitudinais de uma face (m, da face da viga). 2 ramos: equiespaçadas de c + Øt + Ø/2 a b − (c + Øt + Ø/2).
    4 ramos (decisão do engenheiro, D-165): uma barra em cada canto dos dois estribos, por dentro do estribo, e as demais simétricas
    entre elas, no trecho que deixa o maior espaço. Mínimo 4 por face; com menos, equiespaçadas (a verificação reprova)."""
    pt, phi = phi_t_mm / 1000., phi_mm / 1000.
    if ramos != 4 or n < 4:
        xi = c + pt + phi / 2.
        return [(b / 2.)] if n == 1 else [xi + (b - 2. * xi) * j / (n - 1) for j in range(n)]
    x0, st, a = c + pt / 2., (b - 2. * c - pt) / 3., (pt + phi) / 2.
    q = [x0 + a, x0 + st + a, x0 + 2. * st - a, x0 + 3. * st - a]
    Ls, Lm = q[1] - q[0], q[2] - q[1]
    m = (n - 4) % 2
    s = (n - 4 - m) // 2
    while s > 0 and min(Lm / (m + 3), Ls / s) > min(Lm / (m + 1), Ls / (s + 1)):
        s, m = s - 1, m + 2
    return ([q[0]] + _entre(q[0], q[1], s) + [q[1]] + _entre(q[1], q[2], m) + [q[2]]
            + _entre(q[2], q[3], s) + [q[3]])


def livre_barras(b, c, phi_t_mm, n, phi_mm, ramos=2):
    """Menor espaçamento livre horizontal (m) entre barras de uma face, nas posições reais."""
    x = posicoes_barras(b, c, phi_t_mm, n, phi_mm, ramos)
    return min((v - u for u, v in zip(x, x[1:])), default=math.inf) - phi_mm / 1000.


def folga_barras_ramos(b, c, phi_t_mm, n, phi_mm):
    """Menor folga livre (m) entre uma barra e os ramos internos de 4 ramos, nas posições reais; 0 = barra encostada no ramo, como no canto."""
    pt, phi = phi_t_mm / 1000., phi_mm / 1000.
    x0, w = c + pt / 2., b - 2. * c - pt
    return min(abs(x - (x0 + w * k / 3.)) - (phi + pt) / 2.
               for x in posicoes_barras(b, c, phi_t_mm, n, phi_mm, 4) for k in (1, 2))


def raio_gancho(phi_t_mm, fyk):
    """Raio do eixo da dobra do estribo (m): pino da Tab. 9.1 da NBR 6118:2026 / 2 + Øt/2, como no detalhamento."""
    phi = phi_t_mm / 1000.
    Dp = AN.pino_estribo(phi_t_mm, fyk)
    if Dp is None:
        Dp = AN.pino_dobramento(phi_t_mm, fyk) or 8. * phi
    return Dp / 2. + phi / 2.


def x_gancho(xe0, xe1, xs, ov, rr, ultimo=False):
    """x do centro do gancho do estribo de eixos xe0 a xe1 (D-165): o maior vão entre as barras superiores do próprio estribo, com reta para as dobras até os cantos; sem nenhum, no centro. `ov`: distância entre as pernas.
    No empate, o 1º vão; `ultimo`, o último, para os dois estribos de 4 ramos ficarem simétricos."""
    den = [x for x in xs if xe0 < x < xe1]
    vaos = [(q - u, (u + q) / 2.) for u, q in zip(den, den[1:])
            if (u + q) / 2. - ov / 2. - xe0 >= 2. * rr + TOL and xe1 - (u + q) / 2. - ov / 2. >= 2. * rr + TOL]
    if not vaos:
        return (xe0 + xe1) / 2.
    maior = max(g for g, _ in vaos)
    return [m for g, m in vaos if g >= maior - 1e-9][-1 if ultimo else 0]


def folga_gancho(b, c, phi_t_mm, n, phi_mm, ramos, rr):
    """Menor folga livre (m) entre uma perna do gancho e as barras superiores ou os ramos do outro estribo; negativa, bate (item 8.46c). Pernas a Øt do eixo do gancho, 2·Øt entre elas, como no detalhamento."""
    pt, phi = phi_t_mm / 1000., phi_mm / 1000.
    xs = posicoes_barras(b, c, phi_t_mm, n, phi_mm, ramos)
    x0, x1 = c + pt / 2., b - c - pt / 2.
    w = largura_estribo(b, c, phi_t_mm, ramos)
    faixas = [(x0, x0 + w, False)] + ([(x1 - w, x1, True)] if ramos == 4 else [])
    folga = math.inf
    for k, (xe0, xe1, ult) in enumerate(faixas):
        xc = x_gancho(xe0, xe1, xs, 2. * pt, rr, ult)
        outros = [e for j, f in enumerate(faixas) if j != k for e in f[:2]]
        for perna in (xc - pt, xc + pt):
            folga = min([folga] + [abs(x - perna) - (phi + pt) / 2. for x in xs] + [abs(r - perna) - pt for r in outros])
    return folga


def espacamento_livre_long(b, c, phi_t_mm, n, phi_mm):
    """Espaçamento livre horizontal (m) entre n barras Ø numa camada: (b − 2c − 2Øt − n·Ø)/(n − 1)."""
    return (b - 2. * c - 2. * phi_t_mm / 1000. - n * phi_mm / 1000.) / (n - 1)


def raio_barras_estaca(D, cobrimento, phi_espiral_mm, phi_mm):
    """r_s = D/2 − c − Ø_espiral − Ø/2 (m) — mesmo de `secao_circular.raio_barras`."""
    return D / 2. - cobrimento - phi_espiral_mm / 1000. - phi_mm / 2000.


def ancoragem_estaca(phi_mm, h, c, fck, fyk, gamma_c, gamma_s, razao=1., gancho=False,
                     cob_lateral=None, desconto=0.):
    """Ancoragem das barras longitudinais da estaca (Ø em mm) na viga de altura h (m) e cobrimento c:
    barra vertical → boa aderência (9.3.1 a); ℓb (9.4.2.4) com o concreto da viga; ℓb,nec = α·ℓb·razão
    ≥ ℓb,mín (9.4.2.5; razão = As,calc/As,ef, padrão 1 — D-98). Sem gancho: α = 1 e a barra ocupa
    ℓb,nec; com gancho a 90°: α = 0,7 se `cob_lateral` ≥ 3Ø (9.4.2.5) e a barra ocupa ℓb,nec + D_pino/2
    + Ø (o gancho inteiro dentro da viga — leitura conservadora, D-98). ℓ_disp = h − c − desconto
    (`desconto` = Øt + Ø_sup no padrão de `verificar_viga`: a barra para sob a camada superior).
    Devolve {boa_aderencia, fbd (MPa), lb, lb_min, lb_nec, alfa, razao, l_disp, l_ocupado,
    altura_gancho, h_min, cob_lateral, ok}."""
    boa = AN.boa_aderencia(90.)
    f = AN.fbd(fck, gamma_c, fyk, phi_mm, boa)
    lb = AN.lb_basico(phi_mm, fck, fyk, gamma_c, gamma_s, boa)
    alfa, hg = 1., 0.
    if gancho:
        alfa = AN.alfa_gancho(cob_lateral if cob_lateral is not None else 0., phi_mm)
        pino = AN.pino_dobramento(phi_mm, fyk)
        pino = 8. * phi_mm / 1000. if pino is None else pino       # fora da Tab. 9.1: maior pino
        hg = pino / 2. + phi_mm / 1000.
    lnec = AN.lb_necessario(lb, phi_mm, alfa, razao)
    ldisp = h - c - desconto
    locup = lnec + hg
    return dict(boa_aderencia=boa, fbd=f, lb=lb, lb_min=AN.lb_minimo(lb, phi_mm), lb_nec=lnec,
                alfa=alfa, razao=min(max(razao, 0.), 1.), l_disp=ldisp, l_ocupado=locup,
                altura_gancho=hg, h_min=locup + c + desconto, cob_lateral=cob_lateral,
                gancho=gancho, desconto=desconto,
                ok=locup <= ldisp + TOL)


# ============================================================================= viga carregada (8.38)
def momentos_apoios_continua(q, L, n_vaos):
    """Momentos fletores nos apoios (kN·m; negativos = tração na face do lado do apoio) de uma viga
    contínua de `n_vaos` vãos iguais L (m), carga uniforme q (kN/m), apoios simples nas pontas —
    equação dos três momentos (Clapeyron) para vãos e inércia iguais:
        M_{i−1} + 4·M_i + M_{i+1} = −q·L²/2,  M_0 = M_n = 0
    (Süssekind, Curso de Análise Estrutural, v. 2; Timoshenko & Young, Theory of Structures).
    Devolve a lista M_0 … M_n."""
    n = int(n_vaos)
    if n < 1:
        raise ValueError('viga contínua: n_vaos ≥ 1')
    if n == 1:
        return [0., 0.]
    A = np.zeros((n - 1, n - 1))
    for k in range(n - 1):
        A[k, k] = 4.
        if k > 0:
            A[k, k - 1] = 1.
        if k < n - 2:
            A[k, k + 1] = 1.
    Mi = np.linalg.solve(A, np.full(n - 1, -q * L * L / 2.))
    return [0.] + [float(m) for m in Mi] + [0.]


def esforcos_viga_continua(q, L, n_vaos):
    """M e V máximos (em módulo) da viga contínua de `n_vaos` vãos iguais L com carga uniforme q
    (`momentos_apoios_continua`): no vão i, V(0) = q·L/2 + (M_{i+1} − M_i)/L e o momento máximo do
    vão M_v = M_i + V(0)²/(2q) (onde V = 0). Devolve {M_apoio, M_vao, M (o maior módulo), V, n_vaos,
    momentos}. Ex.: 1 vão q·L²/8 e q·L/2; 2 vãos q·L²/8 e 5qL/8; 3 vãos q·L²/10 e 0,6·q·L."""
    Ms = momentos_apoios_continua(q, L, n_vaos)
    Mv, V = 0., 0.
    for i in range(len(Ms) - 1):
        v0 = q * L / 2. + (Ms[i + 1] - Ms[i]) / L
        v1 = v0 - q * L
        V = max(V, abs(v0), abs(v1))
        if q > TOL and 0. <= v0 / q <= L:
            Mv = max(Mv, Ms[i] + v0 * v0 / (2. * q))
    Ma = max(abs(m) for m in Ms)
    return dict(M_apoio=Ma, M_vao=Mv, M=max(Ma, abs(Mv)), V=V, n_vaos=int(n_vaos), momentos=Ms)


def z_arrasamento(segment):
    """Profundidade (m, do topo do terreno contido) da face inferior da viga de coroamento
    (arrasamento): topo − cota do arrasamento (`project.cota_arrasamento`; padrão = h da viga)."""
    return P.cota_topo_cortina(segment) - P.cota_arrasamento(segment)


def apoios_na_viga(reacoes, z_arr):
    """Reações (lista de `apoios.analise_fase`['reacoes']) dos apoios que atuam na viga de coroamento:
    profundidade z ≤ z_arr + 1 mm (o apoio fica na altura da viga ou acima dela — D-154)."""
    # item 8.94 (D-224): a mola automática da contribuição da viga é a própria viga, não um apoio sobre ela
    return [r for r in reacoes or () if r.get('cota') is not None and r['cota'] <= z_arr + TOL_COTA
            and r.get('tipo') != 'viga_coroamento']


def carga_apoios_topo(segment, fases):
    """Carga de cálculo da viga travada (D-154): para cada fase calculada com reações (entradas do
    resumo das fases, `verificacao._entrada_fase`: {nome, reacoes}), q_d = |Σ Rd_m| dos apoios na
    viga (`apoios_na_viga`); vale a ENVOLTÓRIA (a fase de maior q_d). Devolve None sem apoio na viga
    ou sem reação calculada; senão {q_d, fase, apoios [rótulos], Rd_m (com sinal), z_arr}."""
    z_arr = z_arrasamento(segment)
    melhor = None
    for e in fases or ():
        rs = [r for r in apoios_na_viga(e.get('reacoes'), z_arr) if r.get('Rd_m') is not None]
        if not rs:
            continue
        soma = float(sum(r['Rd_m'] for r in rs))
        if melhor is None or abs(soma) > melhor['q_d'] + TOL:
            melhor = dict(q_d=abs(soma), Rd_m=soma, fase=e.get('nome') or e.get('fase'),
                          apoios=[f"{r['tipo']} em z = {_n(r['cota'])} m" for r in rs], z_arr=z_arr)
    return melhor


def _checks_carga(b, h, c, pt, long_sup, long_inf, pele, estribo, fck, fyk, gamma_c, gamma_s, carga):
    """Checks da viga com a reação do apoio no topo (D-154): flexão e cortante horizontais."""
    from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
    q, L, nv = float(carga['q_d']), float(carga['L']), max(int(carga.get('n_vaos') or 1), 1)
    # item 8.94 (D-224): contribuição da viga — esforços da viga biapoiada/engastada entre cantos, dados prontos
    ef = dict(carga['esforcos']) if carga.get('esforcos') else esforcos_viga_continua(q, L, nv)
    # item 8.47g: tirantes na viga: cargas pontuais, somadas em módulo à parcela uniforme (lado da segurança)
    for Pd, s_t in carga.get('pontuais') or ():
        from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI
        ep = TI.esforcos_longarina(Pd, s_t, L, nv)
        ef = dict(ef, M=ef['M'] + ep['M'], V=ef['V'] + ep['V'], M_apoio=ef['M_apoio'] + ep['M_apoio'], M_vao=abs(ef['M_vao']) + ep['M_vao'])
    Md, Vd = ef['M'], ef['V']
    phi_c = max(long_sup['diameter'], long_inf['diameter'])
    d_h = altura_util(b, c, pt, phi_c)
    np_ = (pele or {}).get('n', 0) or 0
    As_face = (area_barras(1, long_sup['diameter']) + area_barras(1, long_inf['diameter'])
               + (area_barras(np_, pele['diameter']) if np_ else 0.))
    fl = DM.flexao_simples(Md, h, d_h, fck, fyk, gamma_c, gamma_s)
    ap_txt, fase_txt = '; '.join(carga.get('apoios') or []), str(carga.get('fase'))
    if carga.get('esforcos'):
        mem_esf = [f"Reação de cálculo na viga (mola da contribuição da viga): q_d = máx|Rd/m| = {_n(_U.vt(q, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} "
                   f"(etapa \"{fase_txt}\"); vão L = {_n(L, 3)} m entre cantos/apoios rígidos, viga {carga.get('vinculo') or 'biapoiada'}",
                   carga.get('texto_esforcos') or '']
    else:
        mem_esf = [f"Reação de cálculo na viga: q_d = |ΣRd| = {_n(_U.vt(q, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} ({ap_txt}; fase \"{fase_txt}\"); "
                 + ''.join(f"tirante: carga pontual P_d = {_n(_U.vt(Pd, 'forca'), _U.ct(1))} {_U.ut('forca')} a cada {_n(s_t)} m; " for Pd, s_t in carga.get('pontuais') or ())
                 + f"vão L = {_n(L, 3)} m (espaçamento das estacas armadas); "
                 f"{nv} vão(s) iguais",
                 f"Equação dos três momentos: M nos apoios máx. = {_n(_U.vt(ef['M_apoio'], 'momento'), _U.ct(2))} {_U.ut('momento')}; M no vão máx. = "
                 f"{_n(_U.vt(ef['M_vao'], 'momento'), _U.ct(2))} {_U.ut('momento')} → Md = {_n(_U.vt(Md, 'momento'), _U.ct(2))} {_U.ut('momento')}; Vd = {_n(_U.vt(Vd, 'forca'), _U.ct(2))} {_U.ut('forca')}"]
    if fl['As'] is None:
        ok, det = False, (f"Md = {_n(_U.vt(Md, 'momento'), _U.ct(2))} {_U.ut('momento')} acima do momento máximo do bloco comprimido da seção "
                          f"girada (bw = h = {_n(h, 2)} m, d_h = {_n(d_h, 3)} m) — aumentar b ou h")
    else:
        ok = As_face >= fl['As'] - TOL and fl['ok']
        det = (f"Md = {_n(_U.vt(Md, 'momento'), _U.ct(2))} {_U.ut('momento')} ({('viga ' + str(carga.get('vinculo') or 'biapoiada') + ' entre cantos, contribuição da viga') if carga.get('esforcos') else str(nv) + ' vão(s), equação dos três momentos'}); seção girada "
               f"bw = h = {_n(h, 2)} m, d_h = b − c − Øt − Ø/2 = {_n(d_h, 3)} m: As,nec = {_cm2(fl['As'])} cm², "
               f"x/d = {_n(fl['x_d'], 3)} ≤? {_n(fl['x_d_lim'])}; As da face = 1 Ø{_phi_txt(long_sup['diameter'])}"
               f" + 1 Ø{_phi_txt(long_inf['diameter'])}"
               + (f" + {np_} Ø{_phi_txt(pele['diameter'])} (pele)" if np_ else '')
               + f" = {_cm2(As_face)} cm² ≥? {_cm2(fl['As'])} cm²")
        if not ok:
            det += ' — aumentar as barras de canto ou a pele, ou b'
    cks = [_check(VERIF_FLEX_H, DM._estado(ok), As_face, fl['As'], det, FONTE_FLEX_H, mem_esf + [det],
                  Md=Md, d_h=d_h, x_d=fl['x_d'])]
    # armadura mínima de tração da flexão horizontal (NBR 6118:2026, 17.3.5.2.1): a face lateral passa a
    # ser a face tracionada — ρmín·Ac com Ac = b·h (a mesma área da seção girada; revisão do 8.38, D-154)
    As_min_h, rho_h = armadura_minima_face(b, h, fck, fyk, gamma_c, gamma_s)
    cks.append(_check(
        VERIF_AS_MIN_H, DM._estado(As_face >= As_min_h - TOL), As_face, As_min_h,
        f"As da face lateral = {_cm2(As_face)} cm² ≥? As,mín = ρmín·b·h = {_n(100 * rho_h, 3)} %·"
        f"{_n(b, 2)}·{_n(h, 2)} = {_cm2(As_min_h)} cm²"
        + ('' if As_face >= As_min_h - TOL else ' — aumentar as barras de canto ou a pele'),
        FONTE_AS_MIN_H))
    Asw_s = area_barras(RAMOS_HORIZONTAIS, pt) / estribo['spacing']
    rv = CC.resistencias(h, d_h, Asw_s, fck, min(fyk, FYWK_MAX), gamma_c, gamma_s)
    cks.append(_check(
        VERIF_VRD2_H, DM._estado(Vd <= rv['VRd2'] + TOL), Vd, rv['VRd2'],
        f"VSd = {_n(_U.vt(Vd, 'forca'), _U.ct(1))} {_U.ut('forca')} ≤? VRd2 = 0,27·αv2·fcd·bw·d_h = 0,27·{_n(rv['alpha_v2'], 3)}·"
        f"{_n(rv['fcd'] / 1000., 2)}·{_n(h, 2)}·{_n(d_h, 3)} = {_n(_U.vt(rv['VRd2'], 'forca'), _U.ct(1))} {_U.ut('forca')}", FONTE_VRD_H,
        mem_esf))
    cks.append(_check(
        VERIF_VRD3_H, DM._estado(Vd <= rv['VRd3'] + TOL), Vd, rv['VRd3'],
        f"VSd = {_n(_U.vt(Vd, 'forca'), _U.ct(1))} {_U.ut('forca')} ≤? VRd3 = Vc0 + Vsw = {_n(_U.vt(rv['Vc'], 'forca'), _U.ct(1))} + {_n(_U.vt(rv['Vsw'], 'forca'), _U.ct(1))} = "
        f"{_n(_U.vt(rv['VRd3'], 'forca'), _U.ct(1))} {_U.ut('forca')} (Asw/s = {RAMOS_HORIZONTAIS} ramos horizontais Ø{_phi_txt(pt)} c/"
        f"{_n(estribo['spacing'] * 100, 1)} = {_cm2(Asw_s)} cm²/m)", FONTE_VRD_H, mem_esf))
    s_max = CC.passo_max_cortante(Vd, rv['VRd2'], d_h)
    cks.append(_check(
        VERIF_S_H, DM._estado(estribo['spacing'] <= s_max + TOL), estribo['spacing'], s_max,
        f"s = {_n(estribo['spacing'] * 100, 1)} cm ≤? {_n(s_max * 100, 1)} cm (VSd "
        f"{'≤' if Vd <= .67 * rv['VRd2'] + TOL else '>'} 0,67·VRd2; d_h = {_n(d_h, 3)} m)", FONTE_S_H))
    info = dict(q_d=q, L=L, n_vaos=nv, Md=Md, Vd=Vd, M_apoio=ef['M_apoio'], M_vao=ef['M_vao'], d_h=d_h,
                As_face=As_face, As_nec=fl['As'], As_min=As_min_h, x_d=fl['x_d'], VRd2=rv['VRd2'], VRd3=rv['VRd3'],
                s_max=s_max, fase=carga.get('fase'), apoios=list(carga.get('apoios') or []))
    return cks, info


# ============================================================================= verificação
def verificar_viga(b, h, D, long_sup, long_inf, estribo, pele, estaca, fck, fyk, gamma_c, gamma_s,
                   cobrimento, caa, D_max=None, razao=1., gancho=False, d_agregado=None,
                   ldisp_modo='sob_camada_superior', carga=None):
    """Verificações construtivas da viga de coroamento (D-78, D-98). `carga` (item 8.38, D-154) =
    {q_d (kN/m), L (m), n_vaos, fase, apoios} da cortina travada no topo (`carga_apoios_topo` + vão e
    nº de vãos): acrescenta a flexão e o cortante horizontais e troca o aviso "sem carga" (None = como
    antes). `long_sup`/`long_inf` = {n,
    diameter}; `estribo` = {diameter, spacing, ramos}; `pele` = {n por face, diameter} ou None;
    `estaca` = {n, diameter, espiral: {diameter}, cobrimento} (armadura da estaca); D = diâmetro da
    estaca armada, D_max = max(D, Dp) nas secantes (None = D); cobrimento da viga (m); CAA;
    `ldisp_modo` 'sob_camada_superior' (padrão, ℓ_disp = h − c − Øt − Ø_sup) ou 'cobrimento' (h − c).
    Devolve {estado, checks, avisos, cobrimento, d, ancoragem, As_min, rho_min, As_sup, As_inf,
    As_max, As_pele_min, As_pele, s_pele, rho_sw_min, Asw_s_min, Asw_s, s_max, st, st_max, s_livre}."""
    if ldisp_modo not in LDISP_MODOS:
        raise ValueError(f'ldisp_modo deve ser um de {LDISP_MODOS}.')
    Dm = D if D_max is None else max(D, D_max)
    c = cobrimento
    pt = estribo['diameter']
    avisos = [AVISO_SEM_CARGA] if carga is None else []
    checks = []

    # largura (D-84) e padrão prático (D-78)
    checks.append(_check(
        VERIF_LARGURA, DM._estado(b >= Dm - TOL), b, Dm,
        f"b = {_n(b, 3)} m ≥? max(D, Dp) = {_n(Dm, 3)} m", FONTE_LARGURA))
    if b < D + P.VIGA_FOLGA_AVISO - TOL:          # padrão D + 0,20; aviso só abaixo de D + 0,10 (Eng. Rodrigo, 13/11/2026)
        avisos.append(f"Viga de coroamento com b = {_n(b, 3)} m < D + 0,10 = "
                      f"{_n(D + P.VIGA_FOLGA_AVISO, 3)} m (folga prática mínima, D-78, não normativo).")

    # cabeça da estaca dentro dos estribos
    phi_e = estaca['diameter']
    r_s = raio_barras_estaca(D, estaca['cobrimento'], estaca['espiral']['diameter'], phi_e)
    ext = r_s + phi_e / 2000.
    interno = b / 2. - c - pt / 1000.
    checks.append(_check(
        VERIF_CABECA, DM._estado(ext <= interno + TOL), ext, interno,
        f"face externa das barras da estaca a r_s + Ø/2 = {_n(ext, 4)} m do eixo ≤? face interna "
        f"dos estribos b/2 − c − Øt = {_n(interno, 4)} m", FONTE_CABECA))

    # ancoragem das barras da estaca
    cob_lat = b / 2. - ext
    desc = (pt + long_sup['diameter']) / 1000. if ldisp_modo == 'sob_camada_superior' else 0.
    an = ancoragem_estaca(phi_e, h, c, fck, fyk, gamma_c, gamma_s, razao=razao, gancho=gancho,
                          cob_lateral=cob_lat, desconto=desc)
    mem_an = [f"Barra Ø{_phi_txt(phi_e)} da estaca vertical → boa aderência (9.3.1 a): η1 = "
              f"{_n(DM.eta1(fyk))}, η2 = 1, η3 = {_n(AN.eta3(phi_e))}; concreto da viga fck = "
              f"{_n(fck, 0)} MPa, γc = {_n(gamma_c)} (materiais, não a Tab. 4 da NBR 6122 — D-98)",
              f"fbd = η1·η2·η3·0,7·fctm/γc = {_n(an['fbd'], 4)} MPa; ℓb = (Ø/4)·fyd/fbd ≥ 25Ø = "
              f"{_n(an['lb'], 4)} m; ℓb,mín = máx(0,3ℓb; 10Ø; 100 mm) = {_n(an['lb_min'], 4)} m",
              f"ℓb,nec = α·ℓb·As,calc/As,ef = {_n(an['alfa'])}·{_n(an['lb'], 4)}·{_n(an['razao'])} "
              f"≥ ℓb,mín → {_n(an['lb_nec'], 4)} m"
              + (' (As,calc/As,ef = 1, conservador — no arrasamento da cortina em balanço M = 0; D-98)'
                 if an['razao'] >= 1. - TOL else '')]
    if gancho:
        mem_an.append(f"Gancho a 90°: cobrimento lateral b/2 − (r_s + Ø/2) = {_n(cob_lat, 4)} m "
                      f"{'≥' if an['alfa'] < 1. else '<'} 3Ø → α = {_n(an['alfa'])}; altura do gancho "
                      f"D_pino/2 + Ø = {_n(an['altura_gancho'], 4)} m (o gancho inteiro dentro da "
                      f"viga — D-98)")
        mem_an.append(AVISO_GANCHO)
        avisos.append(AVISO_GANCHO)
    if desc > 0.:
        txt_ld = (f"ℓ_disp = h − c − Øt − Ø_sup = {_n(h, 3)} − {_n(c, 3)} − {_n(pt / 1000., 3)} − "
                  f"{_n(long_sup['diameter'] / 1000., 3)} = {_n(an['l_disp'], 3)} m (a barra para sob a "
                  f"camada superior — D-98)")
    else:
        txt_ld = (f"ℓ_disp = h − c = {_n(h, 3)} − {_n(c, 3)} = {_n(an['l_disp'], 3)} m (a barra passa "
                  f"entre estribos e longitudinais — opção, D-98)")
    det = (f"comprimento ocupado {_n(an['l_ocupado'], 3)} m ≤? {txt_ld}; ancoragem "
           f"{'com gancho' if gancho else 'reta'}; h mínimo = {_n(an['h_min'], 3)} m")
    if not an['ok']:
        det += ' — aumentar h' + ('' if gancho else ' (ou gancho, a verificar pelo engenheiro)')
    checks.append(_check(VERIF_ANCORAGEM, DM._estado(an['ok']), an['l_disp'], an['l_ocupado'], det,
                         FONTE_ANC, mem_an, lb_nec=an['lb_nec'], h_min=an['h_min']))

    # longitudinais mínima (cada face) e máxima
    As_min, rho = armadura_minima_face(b, h, fck, fyk, gamma_c, gamma_s)
    As_sup = area_barras(long_sup['n'], long_sup['diameter'])
    As_inf = area_barras(long_inf['n'], long_inf['diameter'])
    for nome, bar, As in ((VERIF_AS_MIN_SUP, long_sup, As_sup), (VERIF_AS_MIN_INF, long_inf, As_inf)):
        checks.append(_check(
            nome, DM._estado(As >= As_min - TOL), As, As_min,
            f"{bar['n']} Ø{_phi_txt(bar['diameter'])} = {_cm2(As)} cm² ≥? As,mín = ρmín·b·h = "
            f"{_n(100 * rho, 3)} %·{_n(b, 2)}·{_n(h, 2)} = {_cm2(As_min)} cm²", FONTE_AS_MIN))
    As_max = DM.AS_MAX_RAZAO * b * h
    checks.append(_check(
        VERIF_AS_MAX, DM._estado(As_sup + As_inf <= As_max + TOL), As_sup + As_inf, As_max,
        f"As + As' = {_cm2(As_sup + As_inf)} cm² ≤? 4 %·b·h = {_cm2(As_max)} cm²", FONTE_AS_MAX))

    # armadura de pele
    As_pele_min = armadura_pele_minima(b, h)
    z_inf = c + pt / 1000. + long_inf['diameter'] / 2000.
    z_sup = h - c - pt / 1000. - long_sup['diameter'] / 2000.
    np_ = (pele or {}).get('n', 0) or 0
    As_pele = area_barras(np_, pele['diameter']) if np_ else 0.
    s_pele = (z_sup - z_inf) / (np_ + 1) if np_ else None
    if As_pele_min <= 0.:
        checks.append(_check(
            VERIF_PELE, NAO_APLICAVEL, As_pele, 0.,
            f"h = {_n(h, 2)} m ≤ 0,60 m: armadura de pele dispensada (17.3.5.2.3)", FONTE_PELE))
    else:
        ok = np_ > 0 and As_pele >= As_pele_min - TOL and s_pele <= S_PELE_MAX + TOL
        if np_:
            det = (f"{np_} Ø{_phi_txt(pele['diameter'])} por face = {_cm2(As_pele)} cm² ≥? mín(0,10 %·b·h "
                   f"= {_cm2(RHO_PELE * b * h)}; 5 cm²/m·h = {_cm2(AS_PELE_TETO * h)}) = "
                   f"{_cm2(As_pele_min)} cm²; espaçamento (entre os eixos das longitudinais) = "
                   f"{_n(s_pele * 100, 1)} ≤? 20 cm")
        else:
            det = (f"h = {_n(h, 2)} m > 0,60 m sem armadura de pele: exige mín(0,10 %·b·h; "
                   f"5 cm²/m·h) = {_cm2(As_pele_min)} cm² por face, s ≤ 20 cm")
        checks.append(_check(VERIF_PELE, DM._estado(ok), As_pele, As_pele_min, det, FONTE_PELE,
                             s=s_pele))

    # estribos
    Asw_s_min, rho_sw = estribo_minimo(b, fck, fyk)
    Asw_s = area_barras(estribo['ramos'], pt) / estribo['spacing']
    checks.append(_check(
        VERIF_ESTRIBO_MIN, DM._estado(Asw_s >= Asw_s_min - TOL), Asw_s, Asw_s_min,
        f"Ø{_phi_txt(pt)} c/{_n(estribo['spacing'] * 100, 1)}, {estribo['ramos']} ramos: Asw/s = "
        f"{_cm2(Asw_s)} cm²/m ≥? ρsw,mín·b = {_n(rho_sw * 100, 4)} %·{_n(b, 2)} = "
        f"{_cm2(Asw_s_min)} cm²/m", FONTE_ESTRIBO,
        [f"ρsw,mín = 0,2·fctm/fywk = 0,2·{_n(DM.fctm(fck), 4)}/{_n(min(fyk, FYWK_MAX), 0)} = "
         f"{_n(rho_sw, 6)}"]))
    phi_max = PHI_T_MAX_B * b * 1000.
    checks.append(_check(
        VERIF_ESTRIBO_PHI, DM._estado(PHI_T_MIN - TOL <= pt <= phi_max + TOL), pt, phi_max,
        f"5 mm ≤ Øt = {_phi_txt(pt)} mm ≤? b/10 = {_n(phi_max, 0)} mm", FONTE_PHI_T))
    d = min(altura_util(h, c, pt, long_sup['diameter']), altura_util(h, c, pt, long_inf['diameter']))
    s_max = espacamento_max_estribos(d)
    checks.append(_check(
        VERIF_ESTRIBO_S, DM._estado(estribo['spacing'] <= s_max + TOL), estribo['spacing'], s_max,
        f"s = {_n(estribo['spacing'] * 100, 1)} cm ≤? mín(0,6d; 30 cm) = {_n(s_max * 100, 1)} cm "
        f"(d = {_n(d, 3)} m, menor das duas faces)", FONTE_S))
    st = espacamento_ramos(b, c, pt, estribo['ramos'])
    st_max = espacamento_max_ramos(d)
    ok = st <= st_max + TOL
    checks.append(_check(
        VERIF_RAMOS, DM._estado(ok), st, st_max,
        f"{estribo['ramos']} ramos: (b − 2c − Øt)/(ramos − 1) = {_n(st, 3)} m ≤? mín(d; 0,80) = "
        f"{_n(st_max, 3)} m" + ('' if ok else ' — usar 4 ramos'), FONTE_ST))

    if estribo['ramos'] == 4:
        nmin = min(long_sup['n'], long_inf['n'])
        checks.append(_check(
            VERIF_BARRAS_RAMOS, DM._estado(nmin >= 4), nmin, 4,
            f"{nmin} barras na face com menos ≥? 4: uma em cada canto dos dois estribos (decisão do engenheiro)",
            'detalhamento da viga'))

    # item 8.46c: só aviso; o desenho ainda sai
    fg = folga_gancho(b, c, pt, long_sup['n'], long_sup['diameter'], estribo['ramos'], raio_gancho(pt, fyk))
    if fg < -TOL:
        avisos.append(f"O gancho do estribo bate em barra ou ramo: folga {_n(fg * 100, 1)} cm com {long_sup['n']} Ø{_phi_txt(long_sup['diameter'])} na face superior. "
                      'Rever o número ou a bitola das barras, ou o estribo.')

    # espaçamento livre das longitudinais
    s_min = max(S_LIVRE_MIN, S_LIVRE_AGREGADO * d_agregado if d_agregado else 0.)
    livres = []
    for bar in (long_sup, long_inf):
        sl = livre_barras(b, c, pt, bar['n'], bar['diameter'], estribo['ramos'])
        livres.append((sl, max(s_min, bar['diameter'] / 1000.), bar))
    sl, lim, bar = min(livres, key=lambda t: t[0] - t[1])
    checks.append(_check(
        VERIF_LONG_S, DM._estado(sl >= lim - TOL), sl, lim,
        f"livre horizontal ({bar['n']} Ø{_phi_txt(bar['diameter'])}) = {_n(sl * 100, 1)} cm ≥? "
        f"máx(20 mm; Ø{'; 1,2·dmáx' if d_agregado else ''}) = {_n(lim * 100, 1)} cm", FONTE_LONG_S))

    # cobrimento
    cmin = P.COVER_MIN_SOIL[caa]
    checks.append(_check(
        VERIF_COBRIMENTO, DM._estado(c >= cmin - TOL), c, cmin,
        f"c = {_n(c * 1000, 0)} mm ≥? {_n(cmin * 1000, 0)} mm (Tab. 7.2, CAA {caa}, em contato com o "
        f"solo)", FONTE_COB))

    # item 8.38 (P7.5; D-154): cortina travada no topo — a viga recebe a reação do apoio
    info = None
    if carga is not None:
        cks, info = _checks_carga(b, h, c, pt, long_sup, long_inf, pele, estribo, fck, fyk, gamma_c,
                                  gamma_s, carga)
        checks += cks
        # item 8.78b: q no sistema dos textos
        avisos.insert(0, AVISO_COM_CARGA.replace('{q} kN/m', '{q} ' + _U.ut('forca_m')).format(
                                                apoios=' e '.join(info['apoios']) or '—',
                                                q=_n(_U.vt(info['q_d'], 'forca_m'), _U.ct(2)), fase=info['fase'],
                                                L=_n(info['L'], 3), n=info['n_vaos']))
    return dict(estado=EST.pior_estado(ck['estado'] for ck in checks), checks=checks, avisos=avisos,
                carga=info, cobrimento=c, d=d, ancoragem=an, As_min=As_min, rho_min=rho, As_sup=As_sup,
                As_inf=As_inf, As_max=As_max, As_pele_min=As_pele_min, As_pele=As_pele,
                s_pele=s_pele, rho_sw_min=rho_sw, Asw_s_min=Asw_s_min, Asw_s=Asw_s, s_max=s_max,
                st=st, st_max=st_max, s_livre=sl, r_s=r_s)


def verificar_viga_trecho(segment, razao=1., gancho=False, d_agregado=None,
                          ldisp_modo='sob_camada_superior', carga=None):
    """Checks da viga de coroamento de um trecho CORTINA validado (D-78, D-98): dados de
    `cortina.viga` e `cortina.armadura`, materiais do trecho (fck, γc, fyk, γs — não a Tab. 4 da
    NBR 6122), cobrimento = `P.cobrimento_viga`, D_max = max(D, Dp) nas secantes."""
    if segment.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {segment.get("name", "")}: a viga de coroamento exige a tipologia '
                         f'CORTINA.')
    c, m = segment['cortina'], segment['materials']
    v = c['viga']
    Dp = c.get('D_primaria')
    Dmax = max(c['D'], Dp) if (c['tipo'] == 'SECANTE' and Dp is not None) else c['D']
    return verificar_viga(v['b'], v['h'], c['D'], v['long_sup'], v['long_inf'], v['estribo'],
                          v.get('pele'), c['armadura'], m['fck'], m['fyk'], m['gamma_c'],
                          m['gamma_s'], P.cobrimento_viga(segment), m['exposure_class'], D_max=Dmax,
                          razao=razao, gancho=gancho, d_agregado=d_agregado,
                          ldisp_modo=ldisp_modo, carga=carga)
