"""Seção circular de concreto armado à flexão (item 8.10; ESPECIFICACAO, Cálculo da cortina, item 5;
D-72, D-80, D-92, D-155). Cálculo puro, sem Streamlit. Unidades: kN, m, kPa; fck/fyk em MPa; Ø em mm
nas entradas (como no bloco `cortina.armadura`), em m dentro das contas.

Seção: círculo de diâmetro D; n barras longitudinais Ø igualmente espaçadas num círculo de raio
    r_s = D/2 − c − Ø_espiral − Ø/2       (c = cobrimento nominal da espiral);
flexo-compressão por compatibilidade de deformações com a força normal N (> 0 compressão; item
8.37e, D-155: no trecho, o peso próprio da estaca acima da seção + viga de coroamento com γf = 1,0;
até o 8.37d, N = 0 — D-80). N = 0 continua sendo o padrão das funções (flexão simples).

Diagrama do concreto (item 8.37e, decisão do engenheiro, D-155): PARÁBOLA-RETÂNGULO da NBR
6118:2026, 8.2.10.1 / 17.2.2, sem o fator 0,9 de largura decrescente (como o TQS):
    σc = 0,85·ηc·fcd·[1 − (1 − εc/εc2)^n]  (0 ≤ εc < εc2);   σc = 0,85·ηc·fcd  (εc2 ≤ εc ≤ εcu),
εc2 = 2,0 ‰ e n = 2 (fck ≤ 50); εc2 = 2,0 ‰ + 0,085 ‰·(fck − 50)^0,53 e n = 1,4 + 23,4·[(90 −
fck)/100]^4 (50 < fck ≤ 90); ηc = 1 (fck ≤ 40) ou (40/fck)^(1/3) (hipótese conservadora da D-155:
o ηc da 2023 aplicado também à parábola). Integração no ângulo φ do círculo (y = R·(1 − cos φ),
largura 2R·sen φ — integrando suave) por Gauss-Legendre na parte parabólica e pelas fórmulas
fechadas do segmento na parte retangular. O diagrama retangular (λx, 0,9·αc·ηc·fcd) continua
disponível com `diagrama='retangular'` (o modelo até o 8.37d; testes com os oráculos antigos).

Convenções (internas da seção; a estaca é simétrica): eixo y vertical PARA BAIXO a partir da borda
mais comprimida (y = 0) até a borda oposta (y = D); centro em y = R = D/2; v = R − y (distância ao
centro, > 0 do lado comprimido); deformação e tensão > 0 de COMPRESSÃO; momento resistente MRd > 0
(módulo; o sinal de Md não importa — seção duplamente simétrica). Barra i no ângulo
θ_i = θ0 + 2πi/n medido a partir do raio que aponta para a borda comprimida: v_i = r_s·cos θ_i,
y_i = R − v_i.

NBR 6118:2026 (cada fórmula cita o item):
- 17.2.2 — hipóteses do ELU: seções planas; deformação do aço εsu = 10 ‰ (domínio 2) e do concreto
  εcu (8.2.10.1; domínios 3 e 4); concreto pela parábola-retângulo (acima; padrão desde o 8.37e)
  ou, com `diagrama='retangular'`, retângulo de altura λ·x com tensão αc·ηc·fcd, REDUZIDA a
  0,9·αc·ηc·fcd quando a largura medida paralela à linha neutra diminui para a borda comprimida — o
  caso da seção circular (D-92 hip. 2); aço elastoplástico perfeito, Es = 210 GPa (8.3.5), fyd =
  fyk/γs; cada barra com a sua deformação (barras discretas, D-92 hip. 3);
- 17.2.2 — DUCTILIDADE da estaca pelos domínios do ELU (decisão do engenheiro, D-139, item 8.30):
  a seção resiste nos domínios 2 ou 3, isto é, a barra MAIS TRACIONADA escoa, εs ≥ εyd = fyd/Es
  (CA-50: 434,78/210 000 = 2,070 ‰); no domínio 4 (εs < εyd, x > x34 = εcu/(εcu + εyd)·d, d =
  profundidade da barra mais tracionada) a seção NÃO atende. Vale a pior das duas orientações das
  barras (menor εs — D-92 hip. 1). O limite x/d ≤ 0,45/0,35 da 14.6.4.3 (vigas e lajes) NÃO se
  aplica à estaca: x/d (d útil = centroide das barras tracionadas, D-92 hip. 5) fica só informativo;
- 17.3.5.2.1 — mínimo de flexão: Md,mín = 0,8·W0·fctk,sup (W0 = π·D³/32, fctk,sup = 1,3·fctm,
  8.2.5) e ρ absoluto 0,15 %; 17.3.5.3.1 — mínimo de pilar 0,4 %·Ac (N = 0: 0,15·Nd/fyd = 0); o MAIOR
  dos dois (D-72);
- 17.3.5.3.2 — máximo As ≤ 8 %·Ac inclusive nas emendas; fora das emendas usa-se 4 % (D-92 hip. 6);
- NBR 6122:2022, Tab. 4, nota c (item 8.33, D-143 q.2, D-145; `nota_c=True` no trecho): As ≤ 8 %·Ac
  para Ø ≤ 310 mm e ≤ 6 %·Ac para Ø ≥ 400 mm, verificado nas emendas; entre 310 e 400 mm a nota não
  diz — adota-se 6 % (o mais restritivo, hipótese conservadora). Com As > 6 %·Ac o concreto é
  DESPREZADO e só o aço resiste (σcd = 0 no mesmo modelo de compatibilidade, com as mesmas
  deformações-limite); com As ≤ 6 % a estaca é pilar de concreto com o fcd da Tab. 4;
- 18.4.2.1 — 10 mm ≤ Ø ≤ D/8; 18.4.2.2 — seção circular com ≥ 6 barras; espaçamento livre entre
  faces ≥ 20 mm, ≥ Ø e ≥ 1,2·dmáx do agregado; espaçamento entre eixos ≤ 2·D e ≤ 400 mm.

Geometria do bloco comprimido (fórmulas fechadas do segmento circular — p. ex. Timoshenko & Gere,
*Mechanics of Materials*, apêndice de propriedades de áreas planas; deduzidas de novo nos testes):
um segmento de altura h ≤ 2R de um círculo de raio R tem semiângulo α = arccos((R − h)/R),
    A = R²·(α − sen α·cos α),     v̄ = 2·R·sen³α / [3·(α − sen α·cos α)]   (centroide ao centro).

Fora deste módulo: o check da espiral da armadura informada (Ø ≥ 5 mm e ≥ Ø/4, passo — 18.4.3)
fica para o item 8.11 (aqui a regra só filtra a sugestão; na entrada é bloqueio, D-84).

Hipóteses e escolhas: docs/DUVIDAS.md D-72, D-80, D-92, D-139.
"""
import functools
import math

import numpy as np
from scipy.optimize import brentq

from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE, NAO_VERIFICADO = EST.ATENDE, EST.NAO_ATENDE, EST.NAO_VERIFICADO
ELEMENTO = 'estaca'
TOL = 1e-9

FATOR_LARGURA_DECRESCENTE = .9   # NBR 6118:2026, 17.2.2: 0,9·αc·ηc·fcd (largura diminui; D-92)
# item 8.37e (D-155, decisão do engenheiro): diagrama do concreto da seção circular
DIAGRAMAS = ('parabola_retangulo', 'retangular')
DIAGRAMA_PADRAO = 'parabola_retangulo'
ALPHA_PR = .85                   # NBR 6118:2026, 8.2.10.1: σc = 0,85·fcd·[1 − (1 − εc/εc2)^n]
# Gauss-Legendre (parte parabólica, em φ): 12 pontos — integrando suave (polinômio em cos φ × sen²φ);
# conferido contra 48 pontos e contra a malha de fibras do teste (erro < 1e-6 no MRd)
_GL = tuple(zip(*(v.tolist() for v in np.polynomial.legendre.leggauss(12))))
RHO_MIN_PILAR = .004             # NBR 6118:2026, 17.3.5.3.1: As,mín ≥ 0,4 %·Ac
RHO_MAX = .04                    # NBR 6118:2026, 17.3.5.3.2 (fora das emendas; D-92 hip. 6)
RHO_MAX_EMENDAS = .08            # NBR 6118:2026, 17.3.5.3.2 (inclusive nas regiões de emenda)
# NBR 6122:2022, Tab. 4, nota c (item 8.33; D-145): As ≤ 8 %·Ac (Ø ≤ 310 mm) / ≤ 6 %·Ac (Ø ≥ 400 mm)
# nas emendas; entre os dois, 6 % (hipótese conservadora); acima de 6 % só o aço resiste
RHO_NOTA_C_PEQUENO, D_NOTA_C_PEQUENO = .08, .31
RHO_NOTA_C_GRANDE, D_NOTA_C_GRANDE = .06, .40
RHO_SO_ACO = .06
N_BARRAS_MIN = 6                 # NBR 6118:2026, 18.4.2.2: seção circular, ≥ 6 barras
PHI_MIN = 10.                    # mm, NBR 6118:2026, 18.4.2.1
PHI_MAX_RAZAO = 1 / 8            # NBR 6118:2026, 18.4.2.1: Ø ≤ menor dimensão/8
S_LIVRE_MIN = .020               # m, NBR 6118:2026, 18.4.2.2
S_LIVRE_AGREGADO = 1.2           # × dmáx do agregado graúdo, NBR 6118:2026, 18.4.2.2
S_EIXOS_MAX = .40                # m, NBR 6118:2026, 18.4.2.2 (e ≤ 2·D)
BITOLAS = (10., 12.5, 16., 20., 25., 32.)   # mm, série comercial CA-50 (NBR 7480) para a sugestão
N_BARRAS_SUGESTAO_MAX = 40
GAMMA_C_INFORMATIVO = 1.4        # NBR 6118:2026, Tab. 12.1 (concreto vibrado): MRd só informativo (P3)

FONTE_FLEXAO = ('NBR 6118:2026, 17.2.2 (compatibilidade de deformações, domínios 2/3/4, εcu, '
                'parábola-retângulo da 8.2.10.1 com 0,85·ηc·fcd, sem o fator 0,9 — D-155; aço '
                'elastoplástico Es = 210 GPa), barras discretas, flexo-compressão com N = peso próprio '
                '(γf = 1,0, NBR 8681 — D-155); pior orientação das barras (D-92)')
FONTE_DUCT = ('NBR 6118:2026, 17.2.2 (domínios 2 e 3: a barra mais tracionada escoa, εs ≥ εyd = '
              'fyd/Es; domínio 4 não atende) — pior orientação das barras (D-92); sem o x/d ≤ 0,45 '
              'da 14.6.4.3, decisão do engenheiro (D-139)')
VERIF_DUCT = 'Ductilidade (escoamento da armadura)'
# item 8.38 (MELHORIAS_CORTINAS P7.3 substituído pela decisão do engenheiro — D-139, D-143 q.1; D-154):
# frase única da memória sobre o x/d da estaca (só informativo, nunca reprova)
FRASE_XD = ('x/d da estaca só informativo, sem reprovar: o limite x/d ≤ 0,45 (fck ≤ 50 MPa; 0,35 acima) '
            'da NBR 6118:2026, 14.6.4.3, é de vigas e lajes e só valeria para a estaca por analogia; além '
            'disso, x/d depende do γc adotado — com o γc da Tabela 4 da NBR 6122:2022 (fck de cálculo '
            'limitado pela classe do processo executivo) a linha neutra desce sem perda real de '
            'ductilidade. A ductilidade da estaca é verificada pelos domínios do ELU (NBR 6118:2026, '
            '17.2.2): a barra mais tracionada tem de escoar, εs ≥ εyd.')
EPS_TOL = 1e-12                  # tolerância da comparação εs ≥ εyd (adimensional)
FONTE_MIN = ('NBR 6118:2026, 17.3.5.2.1 (Md,mín = 0,8·W0·fctk,sup; 0,15 %) e 17.3.5.3.1 (0,4 %·Ac) '
             '— o maior (D-72)')
FONTE_MAX = 'NBR 6118:2026, 17.3.5.3.2 (4 % fora das emendas; 8 % com emendas — D-92)'
FONTE_MAX_NOTA_C = ('NBR 6118:2026, 17.3.5.3.2 (4 % fora das emendas; 8 % com emendas — D-92) e '
                    'NBR 6122:2022, Tab. 4, nota c (nas emendas ≤ 8 % com Ø ≤ 310 mm, ≤ 6 % com '
                    'Ø ≥ 400 mm; 6 % entre os dois, conservador — D-145)')
FONTE_N = 'NBR 6118:2026, 18.4.2.2 (seção circular: no mínimo 6 barras)'
FONTE_PHI = 'NBR 6118:2026, 18.4.2.1 (10 mm ≤ Ø ≤ D/8)'
FONTE_S_MIN = ('NBR 6118:2026, 18.4.2.2 (livre ≥ 20 mm, ≥ Ø, ≥ 1,2·dmáx do agregado; corda entre '
               'faces — D-92; = nota c da Tab. 4 da NBR 6122:2022, ≥ Ø e ≥ 20 mm); estaca '
               'concretada sem vibração/sob fluido: livre ≥ critério prático '
               '`espacamento_livre_min_estaca` (padrão 100 mm — EN 1536:2010+A1:2015, 7.5.2; '
               'FHWA GEC 10; ACI 336.3R; a conferir — D-140)')
TEXTO_S_EXECUCAO = ('concretagem submersa/sem vibração — EN 1536 7.5.2, a conferir')
FONTE_S_MAX = 'NBR 6118:2026, 18.4.2.2 (entre eixos ≤ 2·D e ≤ 400 mm; arco entre eixos — D-92)'


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _phi_txt(phi):
    return _n(phi, 1).replace(',0', '')


def _cm2(a):
    return _n(a * 1e4)


def _check(verificacao, estado, valor, limite, detalhe, fonte, memoria=None, **extra):
    """Formato dos checks do muro (`dimensionamento._check`), elemento 'estaca'."""
    return DM._check(ELEMENTO, verificacao, estado, valor, limite, detalhe, fonte, memoria,
                     **extra)


# ============================================================================= geometria
def raio_barras(D, cobrimento, phi_espiral, phi):
    """r_s = D/2 − c − Ø_espiral − Ø/2 (m); Ø em mm. ValueError se a armadura não cabe."""
    rs = D / 2 - cobrimento - phi_espiral / 1000. - phi / 2000.
    if rs <= TOL:
        raise ValueError(f'A armadura não cabe na seção: r_s = D/2 − c − Ø_espiral − Ø/2 = '
                         f'{rs:.4f} m (deve ser > 0).')
    return rs


def area_barra(phi):
    """Área de uma barra (m²), Ø em mm."""
    return math.pi * (phi / 1000.) ** 2 / 4.


def segmento_circular(R, h):
    """Segmento de altura h (limitada a [0, 2R]) de um círculo de raio R: (A, v̄), com
    α = arccos((R − h)/R), A = R²·(α − sen α·cos α) e v̄ = 2R·sen³α/[3·(α − sen α·cos α)] —
    distância do centroide ao centro do círculo, no sentido do segmento (fórmulas fechadas; ver
    cabeçalho). h = 2R: círculo inteiro (A = πR², v̄ = 0)."""
    h = min(max(h, 0.), 2. * R)
    if h <= 0.:
        return 0., 0.
    a = math.acos(max(-1., min(1., (R - h) / R)))
    k = a - math.sin(a) * math.cos(a)
    A = R * R * k
    vb = 2. * R * math.sin(a) ** 3 / (3. * k) if k > 0 else 0.
    return A, vb


def angulos_barras(n, theta0=0.):
    """θ_i = θ0 + 2πi/n (rad), a partir do raio da borda comprimida."""
    return [theta0 + 2. * math.pi * i / n for i in range(n)]


def espacamentos(D, n, r_s, phi):
    """Entre barras vizinhas no círculo r_s: corda entre eixos 2·r_s·sen(π/n), arco entre eixos
    2π·r_s/n e espaçamento LIVRE entre faces = corda − Ø (m; Ø em mm)."""
    corda = 2. * r_s * math.sin(math.pi / n)
    return dict(corda=corda, arco=2. * math.pi * r_s / n, livre=corda - phi / 1000.)


# ============================================================================= materiais
def parabola_retangulo(fck):
    """NBR 6118:2026, 8.2.10.1: (εc2, n) do diagrama parábola-retângulo — εc2 = 2,0 ‰ e n = 2
    (fck ≤ 50); εc2 = 2,0 ‰ + 0,085 ‰·(fck − 50)^0,53 e n = 1,4 + 23,4·[(90 − fck)/100]^4
    (50 < fck ≤ 90)."""
    if fck <= 50:
        return 2e-3, 2.
    return 2e-3 + .085e-3 * (fck - 50) ** .53, 1.4 + 23.4 * ((90 - fck) / 100) ** 4


def materiais(fck, fyk, gamma_c, gamma_s, so_aco=False, diagrama=None):
    """Parâmetros do ELU (NBR 6118:2026), kPa: fyd = fyk/γs, εyd = fyd/Es (8.3.5), εsu = 10 ‰
    (17.2.2), εcu (8.2.10.1) e o concreto conforme `diagrama` (D-155):
    - 'parabola_retangulo' (padrão desde o 8.37e): σcd = 0,85·ηc·fcd (patamar), εc2 e n (8.2.10.1),
      SEM o fator 0,9 (como o TQS; decisão do engenheiro);
    - 'retangular' (até o 8.37d): σcd = 0,9·αc·ηc·fcd (17.2.2, largura decrescente), altura λ·x.
    `so_aco` (NBR 6122:2022, Tab. 4, nota c — As > 6 %·Ac; D-145): concreto desprezado, σcd = 0."""
    diagrama = DIAGRAMA_PADRAO if diagrama is None else diagrama
    if diagrama not in DIAGRAMAS:
        raise ValueError(f'diagrama do concreto deve ser um de {DIAGRAMAS}.')
    ac, lam, eta = DM.bloco_retangular(fck)
    fcd = fck / gamma_c * 1000.
    fyd = fyk / gamma_s * 1000.
    ec2, n_pr = parabola_retangulo(fck)
    if diagrama == 'retangular':
        scd = FATOR_LARGURA_DECRESCENTE * ac * eta * fcd
    else:
        scd = ALPHA_PR * eta * fcd
    scd = 0. if so_aco else scd
    return dict(fck=fck, fyk=fyk, gamma_c=gamma_c, gamma_s=gamma_s, alpha_c=ac, lam=lam,
                eta_c=eta, fcd=fcd, sigma_cd=scd, so_aco=bool(so_aco), diagrama=diagrama,
                eps_c2=ec2, n_pr=n_pr,
                fyd=fyd, Es=DM.ES_MPA * 1000., eps_cu=DM.eps_cu(fck), eps_su=DM.EPS_SU,
                eps_yd=fyd / (DM.ES_MPA * 1000.))


def tensao_concreto(eps, mat):
    """σc (kPa, compressão > 0) para a deformação εc (> 0 compressão): parábola-retângulo da
    8.2.10.1 (σcd·[1 − (1 − εc/εc2)^n] até εc2, σcd acima) — 0 para εc ≤ 0. Só no diagrama
    'parabola_retangulo' (no retangular a tensão é o bloco λx, `esforcos_secao`)."""
    if eps <= 0.:
        return 0.
    if eps >= mat['eps_c2']:
        return mat['sigma_cd']
    return mat['sigma_cd'] * (1. - (1. - eps / mat['eps_c2']) ** mat['n_pr'])


def _concreto_parabola(x, et, R, mat):
    """Resultante do concreto na parábola-retângulo (8.2.10.1) para a linha neutra x e a deformação
    εc = et na borda: zona comprimida y ∈ [0, mín(x, 2R)], ε(y) = et·(x − y)/x.
    - patamar y ∈ [0, y1], y1 = x·(1 − εc2/et) (só se et > εc2): segmento circular de altura y1
      (fórmulas fechadas) com σcd;
    - parábola y ∈ [y1, mín(x, 2R)]: no ângulo φ (y = R·(1 − cos φ), dA = 2R²·sen²φ dφ, braço ao
      centro v = R·cos φ) por Gauss-Legendre de 12 pontos — integrando suave em φ.
    Devolve (Cc, Mc em relação ao centro, área comprimida, v̄)."""
    if mat['sigma_cd'] <= 0. or x <= 0.:
        return 0., 0., 0., 0.
    ec2, npr, scd = mat['eps_c2'], mat['n_pr'], mat['sigma_cd']
    yb = min(x, 2. * R)
    y1 = min(max(x * (1. - ec2 / et), 0.), yb) if et > ec2 else 0.
    A1, v1 = segmento_circular(R, y1)
    Cc, Mc, A = scd * A1, scd * A1 * v1, A1
    if yb > y1 + 1e-15:
        f1 = math.acos(max(-1., min(1., (R - y1) / R)))
        f2 = math.acos(max(-1., min(1., (R - yb) / R)))
        h, m = (f2 - f1) / 2., (f2 + f1) / 2.
        for xg, wg in _GL:
            fi = h * xg + m
            c, s = math.cos(fi), math.sin(fi)
            eps = et * (x - R * (1. - c)) / x
            u = min(max(1. - eps / ec2, 0.), 1.)
            sig = scd * (1. - u ** npr)
            dA = 2. * R * R * s * s * wg * h
            Cc += sig * dA
            Mc += sig * R * c * dA
            A += dA
    return Cc, Mc, A, (Mc / Cc if Cc > 0 else 0.)


# ============================================================================= compatibilidade
def deformacao_topo(x, d, mat):
    """Deformação da borda comprimida para a linha neutra x (NBR 6118:2026, 17.2.2):
    domínio 2 (x ≤ x23 = εcu/(εcu + εsu)·d): polo na barra mais tracionada, εs = εsu →
    εc = εsu·x/(d − x); domínios 3 e 4 (x23 < x ≤ D): polo no concreto, εc = εcu. Com N = 0 a
    seção nunca fica inteiramente comprimida (domínio 5 não ocorre — x ≤ D, D-92)."""
    ecu, esu = mat['eps_cu'], mat['eps_su']
    if x <= ecu / (ecu + esu) * d:
        return esu * x / (d - x)
    return ecu


def dominio(x, d, mat):
    """Domínio de deformação (17.2.2): 2, 3 ou 4 (d = barra mais tracionada)."""
    ecu = mat['eps_cu']
    if x <= ecu / (ecu + mat['eps_su']) * d + 1e-12:
        return 2
    if x <= ecu / (ecu + mat['eps_yd']) * d + 1e-12:
        return 3
    return 4


def esforcos_secao(x, D, ys, A_barra, phi, mat):
    """Resultantes na seção para a linha neutra x (m, da borda comprimida):
    - concreto: parábola-retângulo (8.2.10.1; `_concreto_parabola`, zona comprimida até y = x) ou,
      no diagrama 'retangular', segmento de altura y_c = λ·x com Cc = σcd·A_seg e braço v̄ ao
      centro (17.2.2);
    - barra i na profundidade y_i: ε_i = εc·(x − y_i)/x, σ_i = Es·ε_i limitada a ±fyd
      (elastoplástico, 8.3.6); força F_i = A_barra·σ_i − σc,i·A_desl,i, A_desl,i = área do círculo
      da barra dentro da zona comprimida (concreto deslocado descontado; contínuo em x — D-92
      hip. 4; reduz o MRd), σc,i = tensão do concreto no centro da barra (parábola) ou σcd
      (retangular); braço v_i = R − y_i.
    Devolve {N (kN, > 0 compressão), M (kN·m, em relação ao centro), eps_topo, y_c, A_c, v_c, Cc,
    barras [{y, eps, sigma, A_desl, F, M}]}."""
    R = D / 2.
    d = max(ys)
    et = deformacao_topo(x, d, mat)
    parab = mat.get('diagrama', 'retangular') == 'parabola_retangulo'
    if parab:
        yc = min(x, D)
        Cc, Mc, Ac, vc = _concreto_parabola(x, et, R, mat)
    else:
        yc = mat['lam'] * x
        Ac, vc = segmento_circular(R, yc)
        Cc = mat['sigma_cd'] * Ac
        Mc = Cc * vc
    N, M = Cc, Mc
    rb = phi / 2000.
    barras = []
    for y in ys:
        eps = et * (x - y) / x
        sig = max(-mat['fyd'], min(mat['fyd'], mat['Es'] * eps))
        Ad, _ = segmento_circular(rb, yc - (y - rb))
        F = A_barra * sig - (tensao_concreto(eps, mat) if parab else mat['sigma_cd']) * Ad
        N += F
        M += F * (R - y)
        barras.append(dict(y=y, eps=eps, sigma=sig, A_desl=Ad, F=F, M=F * (R - y)))
    return dict(N=N, M=M, eps_topo=et, y_c=yc, A_c=Ac, v_c=vc, Cc=Cc, barras=barras)


def momento_resistente(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                       theta0=0., A_barra=None, iter_max=200, so_aco=False, N=0.,
                       diagrama=None):
    """MRd (kN·m) da seção circular com a força normal N (kN, > 0 compressão; padrão 0) numa
    orientação θ0 das barras (17.2.2): x por bisseção de ΣN(x) = N em (0, D] — ΣN cresce com x
    (concreto e deformações das barras crescem; o concreto deslocado cresce menos que o segmento).
    N maior que ΣN(D) (domínio 5, seção toda comprimida) não é tratado aqui: ValueError (com o peso
    próprio da estaca não ocorre). A_barra (m²) substitui a área de cada barra (usado na armadura
    mínima de flexão, com Ø só para a geometria). Sem armadura: x = 0 e MRd = 0 (com N = 0).
    d = barra mais tracionada (polo do domínio 2, domínio); eps_s = deformação de TRAÇÃO (> 0) da
    barra mais tracionada no equilíbrio — εsu = 10 ‰ no domínio 2, εcu·(d − x)/x nos 3 e 4 (17.2.2) —
    e `escoa` = eps_s ≥ εyd (ductilidade, D-139); d_util = centroide das barras tracionadas
    (y_i > x) e x_d = x/d_util (só informativo desde o item 8.30; D-92 hip. 5).
    `so_aco` (nota c da Tab. 4 da NBR 6122:2022, As > 6 %·Ac): concreto desprezado (σcd = 0).
    Devolve {MRd, x, d, d_util, x_d, dominio, eps_s, eps_yd, escoa, theta0, r_s, As, eps_topo,
    secao}."""
    rs = raio_barras(D, cobrimento, phi_espiral, phi)
    Ab = area_barra(phi) if A_barra is None else A_barra
    mat = materiais(fck, fyk, gamma_c, gamma_s, so_aco, diagrama)
    R = D / 2.
    ys = [R - rs * math.cos(t) for t in angulos_barras(n, theta0)] if n > 0 else []
    d = max(ys) if ys else R + rs
    As = n * Ab
    N = float(N or 0.)
    base = dict(theta0=theta0, r_s=rs, As=As, d=d, ys=ys, materiais=mat, N=N)
    if As <= TOL:
        return dict(base, MRd=0., x=0., x_d=0., d_util=d, dominio=None, eps_topo=0., secao=None,
                    eps_s=None, eps_yd=mat['eps_yd'], escoa=False)
    if N > 0. and esforcos_secao(D, D, ys, Ab, phi, mat)['N'] < N:
        raise ValueError(f'Força normal N = {_U.vt(N, "forca"):.{_U.ct(1)}f} {_U.ut("forca")} acima da resistência com x = D (domínio 5, '
                         'não tratado na seção da cortina).')
    # raiz de ΣN(x) − N por Brent (item 8.37e: menos avaliações que a bisessão; mesma tolerância
    # 1e-12 m em x). ΣN(x → 0) < 0 (só barras tracionadas) e ΣN(D) ≥ N (conferido acima / N = 0)
    def f(xx):
        return esforcos_secao(xx, D, ys, Ab, phi, mat)['N'] - N
    lo = 1e-12 * D
    x = D if f(D) <= 0. else brentq(f, lo, D, xtol=1e-13, maxiter=iter_max)
    sec = esforcos_secao(x, D, ys, Ab, phi, mat)
    trac = [y for y in ys if y > x]          # barras tracionadas (ε < 0); todas com A_barra igual
    d_util = sum(trac) / len(trac) if trac else d
    eps_s = -min(b['eps'] for b in sec['barras'])      # tração > 0 na barra mais tracionada
    return dict(base, MRd=sec['M'], x=x, x_d=x / d_util, d_util=d_util, dominio=dominio(x, d, mat),
                eps_topo=sec['eps_topo'], secao=sec, eps_s=eps_s, eps_yd=mat['eps_yd'],
                escoa=eps_s >= mat['eps_yd'] - EPS_TOL)


def mrd_pior(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s, A_barra=None,
             so_aco=False, N=0., diagrama=None):
    """MRd da PIOR orientação das barras (D-92 hip. 1): θ0 = 0 (barra no eixo de simetria, na
    borda comprimida — com n par também na tracionada) e θ0 = π/n (barras simétricas ao eixo);
    MRd(θ0) tem período 2π/n e é simétrico, e os extremos ficam nessas duas posições.
    Ductilidade (17.2.2, D-139): a orientação de MENOR εs na barra mais tracionada governa
    (`eps_s_min`, `ductil_governa`, `dominio_ductil`; `escoa` = as duas escoam); x_d_max = maior
    x/d das duas, só informativo.
    Devolve {MRd, governa ('eixo'/'simetricas'), eixo, simetricas, critico, x_d_max, eps_s_min,
    eps_yd, escoa, ductil_governa, dominio_ductil}. `N` (kN, > 0 compressão) e `diagrama` como em
    `momento_resistente` (D-155)."""
    if n <= 0:
        r = momento_resistente(D, 0, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                               A_barra=A_barra, so_aco=so_aco, diagrama=diagrama)
        return dict(MRd=0., governa='eixo', eixo=r, simetricas=r, x_d_max=0., critico=r,
                    eps_s_min=None, eps_yd=r['eps_yd'], escoa=False, ductil_governa='eixo',
                    dominio_ductil=None)
    a = momento_resistente(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                           0., A_barra, so_aco=so_aco, N=N, diagrama=diagrama)
    b = momento_resistente(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                           math.pi / n, A_barra, so_aco=so_aco, N=N, diagrama=diagrama)
    gov, crit = ('eixo', a) if a['MRd'] <= b['MRd'] else ('simetricas', b)
    if a['eps_s'] is None:                        # sem armadura (A_barra = 0)
        gd, du = 'eixo', a
    else:
        gd, du = ('eixo', a) if a['eps_s'] <= b['eps_s'] else ('simetricas', b)
    return dict(MRd=crit['MRd'], governa=gov, eixo=a, simetricas=b, critico=crit,
                x_d_max=max(a['x_d'], b['x_d']), eps_s_min=du['eps_s'], eps_yd=du['eps_yd'],
                escoa=a['escoa'] and b['escoa'], ductil_governa=gd, dominio_ductil=du['dominio'])


# ============================================================================= mínimos/máximos
def area_concreto(D):
    return math.pi * D * D / 4.


def armadura_minima(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s, fck_fct=None, N=0.):
    """As,mín (m²) — D-72, o MAIOR de:
    - flexão (17.3.5.2.1): Md,mín = 0,8·W0·fctk,sup, W0 = π·D³/32 (módulo resistente da seção
      bruta), fctk,sup = 1,3·fctm (8.2.5); As,flex = As total (n barras iguais no mesmo r_s) com
      MRd da pior orientação = Md,mín (bisseção em As), e ≥ 0,15 %·Ac (mínimo absoluto);
    - pilar (17.3.5.3.1): máx(0,15·Nd/fyd; 0,4 %·Ac) — com o N do peso próprio (D-155) a parcela
      0,15·Nd/fyd fica, nos casos usuais, abaixo de 0,4 %·Ac.
    `fck_fct`: fck do fctk,sup (padrão: fck) — no trecho, o fck REAL do material, enquanto o MRd(As)
    usa o fck/γc de cálculo do processo executivo (item 8.13; D-95: mais fctm → mais armadura).
    Devolve {As_min, Md_min, W0, fctk_sup, As_flex_md, As_flex_abs, As_flex, As_pilar, governa}."""
    Ac = area_concreto(D)
    W0 = math.pi * D ** 3 / 32.
    fsup = 1.3 * DM.fctm(fck if fck_fct is None else fck_fct) * 1000.
    Md_min = .8 * W0 * fsup

    def mrd(As):
        return mrd_pior(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                        A_barra=As / n)['MRd']
    lo, hi = 0., RHO_MAX_EMENDAS * Ac
    while mrd(hi) < Md_min and hi < Ac:     # (não ocorre com fck ≤ 90: salvaguarda)
        hi *= 2.
    for _ in range(100):
        mid = (lo + hi) / 2.
        if mrd(mid) >= Md_min:
            hi = mid
        else:
            lo = mid
        if hi - lo < 1e-7 * Ac:          # 0,00001 % de Ac
            break
    As_md = hi
    As_abs = DM.RHO_MIN_ABSOLUTO * Ac
    As_flex = max(As_md, As_abs)
    # 0,15·Nd/fyd com Nd = 1,4·N (solicitação de cálculo da mínima; o N entra com γf 1,0 só no MRd)
    As_pilar = max(RHO_MIN_PILAR * Ac, .15 * 1.4 * max(float(N or 0.), 0.) / (fyk / gamma_s * 1000.))
    As_min = max(As_flex, As_pilar)
    return dict(As_min=As_min, Md_min=Md_min, W0=W0, fctk_sup=fsup, As_flex_md=As_md,
                As_flex_abs=As_abs, As_flex=As_flex, As_pilar=As_pilar, Ac=Ac,
                governa='pilar (0,4 %·Ac)' if As_pilar >= As_flex else
                ('flexão (Md,mín)' if As_md >= As_abs else 'flexão (0,15 %)'))


def rho_max_nota_c(D):
    """ρ máximo da nota c da Tab. 4 da NBR 6122:2022 (nas emendas): 8 % com Ø ≤ 310 mm, 6 % com
    Ø ≥ 400 mm; entre 310 e 400 mm, 6 % (o mais restritivo — hipótese conservadora, D-145)."""
    return RHO_NOTA_C_PEQUENO if D <= D_NOTA_C_PEQUENO + TOL else RHO_NOTA_C_GRANDE


def armadura_maxima(D, com_emendas=False, nota_c=False):
    """As,máx (m²) = 4 %·Ac (fora das emendas) ou 8 %·Ac (inclusive nas emendas) — 17.3.5.3.2;
    com `nota_c` (estaca da Tab. 4 da NBR 6122:2022; item 8.33, D-145), o menor com o limite da
    nota c (`rho_max_nota_c`: 8 %/6 % conforme o D). Fora das emendas os 4 % já são menores que a
    nota c. PONTO ÚNICO do máximo normativo da estaca (check, sugestão e pré-dimensionamento)."""
    rho = RHO_MAX_EMENDAS if com_emendas else RHO_MAX
    if nota_c:
        rho = min(rho, rho_max_nota_c(D))
    return rho * area_concreto(D)


def so_aco(D, As, nota_c=True):
    """NBR 6122:2022, Tab. 4, nota c: com As > 6 %·Ac despreza-se o concreto (só o aço resiste);
    com As ≤ 6 %·Ac é pilar de concreto com o fcd da tabela (D-145)."""
    return bool(nota_c) and As > RHO_SO_ACO * area_concreto(D) + TOL


def espacamento_livre_minimo(phi, d_agregado=None, s_execucao=None):
    """18.4.2.2: maior de 20 mm, Ø (mm) e 1,2·dmáx (m; None = não informado, só 20 mm e Ø —
    D-92 hip. 8); com `s_execucao` (m; critério `espacamento_livre_min_estaca` do trecho, item 8.30,
    D-140 — concretagem da estaca sem vibração/sob fluido: EN 1536:2010+A1:2015, 7.5.2, ≥ 100 mm;
    FHWA GEC 10 ≥ 5·dmáx; ACI 336.3R; a conferir), o MAIOR dos dois. Devolve m."""
    vals = [S_LIVRE_MIN, phi / 1000.]
    if d_agregado is not None:
        vals.append(S_LIVRE_AGREGADO * d_agregado)
    if s_execucao is not None:
        vals.append(float(s_execucao))
    return max(vals)


def espacamento_eixos_maximo(D):
    """18.4.2.2: ≤ 2·D e ≤ 400 mm (m)."""
    return min(2. * D, S_EIXOS_MAX)


# ============================================================================= checks
def detalhamento(D, n, phi, cobrimento, phi_espiral, d_agregado=None, s_execucao=None):
    """Checks de detalhamento (18.4.2.1, 18.4.2.2): nº de barras, Ø, espaçamento livre mínimo
    (corda entre faces — o menor) e espaçamento máximo entre eixos (arco — o maior) (D-92).
    `s_execucao` (m; None = só a regra de pilar): mínimo de execução da estaca (D-140), adotado o
    maior com a regra da 18.4.2.2."""
    rs = raio_barras(D, cobrimento, phi_espiral, phi)
    out = []
    out.append(_check('Detalhamento — nº de barras', DM._estado(n >= N_BARRAS_MIN), n,
                      N_BARRAS_MIN, f'n = {n} barras; seção circular exige ≥ {N_BARRAS_MIN}',
                      FONTE_N))
    phi_max = PHI_MAX_RAZAO * D * 1000.
    ok = PHI_MIN - TOL <= phi <= phi_max + TOL
    out.append(_check('Detalhamento — Ø longitudinal', DM._estado(ok), phi, phi_max,
                      f'Ø = {_phi_txt(phi)} mm; 10 mm ≤ Ø ≤ D/8 = {_n(phi_max, 1)} mm',
                      FONTE_PHI, phi_min=PHI_MIN))
    e = espacamentos(D, n, rs, phi) if n > 0 else None
    smin = espacamento_livre_minimo(phi, d_agregado, s_execucao)
    s_nbr = espacamento_livre_minimo(phi, d_agregado)
    if e is None:
        out.append(_check('Detalhamento — espaçamento livre mínimo', NAO_ATENDE, None, smin,
                           'Sem barras longitudinais', FONTE_S_MIN))
        out.append(_check('Detalhamento — espaçamento máximo', NAO_ATENDE, None,
                           espacamento_eixos_maximo(D), 'Sem barras longitudinais', FONTE_S_MAX))
        return out
    ag = ('' if d_agregado is None else f', 1,2·dmáx = {_n(S_LIVRE_AGREGADO * d_agregado * 1000, 1)} mm')
    nota_ag = (' (agregado não informado: só 20 mm e Ø — D-92)' if d_agregado is None else '')
    ok_s = e['livre'] >= smin - TOL
    if s_execucao is None:
        det = (f"livre = 2·r_s·sen(π/n) − Ø = {_n(e['livre'] * 1000, 1)} mm ≥? máx(20 mm, Ø{ag}) = "
               f"{_n(smin * 1000, 1)} mm{nota_ag}")
    elif not ok_s and e['livre'] >= s_nbr - TOL:
        # só o mínimo de execução da estaca (D-140) reprova: mensagem própria
        det = (f"espaçamento livre entre barras {_n(e['livre'] * 1000, 0)} mm < "
               f"{_n(smin * 1000, 0)} mm ({TEXTO_S_EXECUCAO}) — reduzir o número de barras, usar "
               f"bitola maior ou aumentar D; regra de pilar (18.4.2.2): máx(20 mm, Ø{ag}) = "
               f"{_n(s_nbr * 1000, 1)} mm{nota_ag}")
    else:
        det = (f"livre = 2·r_s·sen(π/n) − Ø = {_n(e['livre'] * 1000, 1)} mm ≥? máx(20 mm, Ø{ag}; "
               f"{_n(float(s_execucao) * 1000, 0)} mm de execução da estaca — {TEXTO_S_EXECUCAO}) "
               f"= {_n(smin * 1000, 1)} mm{nota_ag}")
    out.append(_check(
        'Detalhamento — espaçamento livre mínimo', DM._estado(ok_s), e['livre'], smin, det,
        FONTE_S_MIN, corda=e['corda'], s_execucao=s_execucao, s_nbr=s_nbr))
    smax = espacamento_eixos_maximo(D)
    out.append(_check(
        'Detalhamento — espaçamento máximo', DM._estado(e['arco'] <= smax + TOL), e['arco'], smax,
        f"entre eixos (arco 2π·r_s/n) = {_n(e['arco'] * 1000, 1)} mm ≤? mín(2·D; 400 mm) = "
        f"{_n(smax * 1000, 1)} mm", FONTE_S_MAX, corda=e['corda']))
    return out


def _avaliar(Md, D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
             d_agregado=None, com_emendas=False, fck_fct=None, s_execucao=None, nota_c=False,
             N=0.):
    """Todas as grandezas de uma armadura n × Ø (sem montar checks). `nota_c`: limites da nota c
    da Tab. 4 da NBR 6122:2022 e, com As > 6 %·Ac, MRd só do aço (D-145). `N` (kN, compressão > 0):
    flexo-compressão do MRd e parcela 0,15·Nd/fyd da mínima de pilar (D-155)."""
    Md = abs(Md)
    rs = raio_barras(D, cobrimento, phi_espiral, phi)
    As = n * area_barra(phi)
    sa = so_aco(D, As, nota_c)
    r = mrd_pior(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s, so_aco=sa, N=N)
    amin = armadura_minima(D, max(n, 1), phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                           fck_fct=fck_fct, N=N)
    As_max = armadura_maxima(D, com_emendas, nota_c)
    det = detalhamento(D, n, phi, cobrimento, phi_espiral, d_agregado, s_execucao)
    ok_det = all(c['estado'] == ATENDE for c in det)
    # ductilidade pelos domínios do ELU (17.2.2; D-139): a barra mais tracionada escoa — sem o
    # x/d ≤ 0,45 da 14.6.4.3 (x/d só informativo)
    ok = (r['MRd'] >= Md - TOL and r['escoa'] and As >= amin['As_min'] - TOL
          and As <= As_max + TOL and ok_det)
    return dict(Md=Md, r_s=rs, As=As, mrd=r, MRd=r['MRd'], x_d_max=r['x_d_max'],
                eps_s=r['eps_s_min'], eps_yd=r['eps_yd'], escoa=r['escoa'],
                minima=amin, As_max=As_max, detalhamento=det, ok=ok, so_aco=sa, N=N)


def sugerir_armadura(Md, D, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                     d_agregado=None, com_emendas=False, bitolas=BITOLAS,
                     n_max=N_BARRAS_SUGESTAO_MAX, fck_fct=None, rho_max=None,
                     s_execucao=None, phi_max=None, nota_c=False, N=0.):
    """Menor armadura n × Ø (menor As; empate: menos barras) que atende a TODOS os checks:
    MRd ≥ Md, ductilidade (εs ≥ εyd, D-139), mínima, máxima e detalhamento (Ø das `bitolas`, n de
    6 a n_max; a espiral informada fica, e só entram as Ø com Ø_espiral ≥ Ø/4, 18.4.3). `rho_max` (critério
    `rho_max_sugestao`, item 8.30, D-139; None = sem limite além do normativo): só propõe
    ρ = As/(π·D²/4) ≤ rho_max — limite da SUGESTÃO; a verificação mantém 4 %/8 % (17.3.5.3.2).
    `s_execucao` (m): espaçamento livre mínimo de execução da estaca (D-140), como no check.
    `phi_max` (mm; critério `phi_max_sugestao`, D-141; None = sem limite): só propõe Ø ≤ phi_max.
    `N` (kN): força normal da flexo-compressão (D-155). None se nenhuma atende."""
    melhor = None
    for phi in bitolas:
        if phi > PHI_MAX_RAZAO * D * 1000. + TOL or phi_espiral < phi / 4. - TOL:
            continue
        if phi_max is not None and phi > phi_max + TOL:
            continue                        # bitola máxima da sugestão (D-141)
        try:
            raio_barras(D, cobrimento, phi_espiral, phi)
        except ValueError:
            continue
        for n in range(N_BARRAS_MIN, n_max + 1):
            As = n * area_barra(phi)
            if melhor is not None and As >= melhor['As'] - 1e-12:
                break
            # filtros baratos antes do cálculo completo (a mínima de flexão exige bisseção)
            if As < RHO_MIN_PILAR * area_concreto(D) - TOL:
                continue
            if As > armadura_maxima(D, com_emendas, nota_c) + TOL:
                break
            if rho_max is not None and As > rho_max * area_concreto(D) + TOL:
                break                       # ρ da sugestão (D-139): mais barras, ρ ainda maior
            rs = raio_barras(D, cobrimento, phi_espiral, phi)
            if espacamentos(D, n, rs, phi)['livre'] < espacamento_livre_minimo(
                    phi, d_agregado, s_execucao) - TOL:
                break                       # mais barras: espaçamento ainda menor
            if mrd_pior(D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c,
                        gamma_s, so_aco=so_aco(D, As, nota_c), N=N)['MRd'] < abs(Md) - TOL:
                continue
            av = _avaliar(Md, D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                          d_agregado, com_emendas, fck_fct, s_execucao, nota_c, N)
            if av['ok']:
                melhor = dict(n=n, diameter=phi, As=As, MRd=av['MRd'])
                break
    return melhor


def _check_ductilidade(r):
    """Check de ductilidade da estaca pelos domínios do ELU (NBR 6118:2026, 17.2.2; D-139): εs da
    barra mais tracionada na pior orientação (`mrd_pior`) ≥ εyd = fyd/Es. valor = εs, limite = εyd
    (adimensionais). x/d no detalhe, só informativo (sem o limite da 14.6.4.3)."""
    orient = {'eixo': 'barra no eixo de simetria', 'simetricas': 'barras simétricas ao eixo'}
    es, eyd, dom = r['eps_s_min'], r['eps_yd'], r['dominio_ductil']
    if es is None:
        return _check(VERIF_DUCT, NAO_ATENDE, None, eyd, 'Sem armadura longitudinal', FONTE_DUCT,
                      eps_s=None, eps_yd=eyd, dominio=None, x_d=None)
    xd = (f"x/d = {_n(r['x_d_max'], 3)} (informativo; a ductilidade é verificada pelo escoamento da "
          f"barra mais tracionada)")
    if r['escoa']:
        det = (f"εs = {_n(es * 1000, 3)} ‰ ≥? εyd = {_n(eyd * 1000, 3)} ‰ na barra mais tracionada "
               f"(pior orientação: {orient[r['ductil_governa']]}), domínio {dom}; {xd}")
    else:
        det = (f"domínio {dom}: εs = {_n(es * 1000, 3)} ‰ < εyd = {_n(eyd * 1000, 3)} ‰ na barra mais "
               f"tracionada (pior orientação: {orient[r['ductil_governa']]}) — aumentar D ou reduzir a "
               f"armadura (o fck de cálculo da estaca é limitado pela classe da Tab. 4 da NBR 6122); "
               f"{xd}")
    return _check(VERIF_DUCT, DM._estado(r['escoa']), es, eyd, det, FONTE_DUCT, eps_s=es,
                  eps_yd=eyd, dominio=dom, x_d=r['x_d_max'], governa=r['ductil_governa'])


def dimensionar_flexao(Md, D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                       d_agregado=None, com_emendas=False, sugerir=True, fck_fct=None,
                       rho_max_sugestao=None, s_execucao=None, phi_max_sugestao=None,
                       nota_c=False, N=0., origem_N=None):
    """Flexão da seção circular: verifica a armadura informada n × Ø (mm) contra Md (kN·m, módulo,
    por estaca) com a força normal N (kN, compressão > 0; padrão 0 — flexão simples; no trecho, o
    peso próprio, D-155; `origem_N` = texto da memória) e sugere a menor n × Ø que atende (com o
    mesmo N). Concreto pela parábola-retângulo (8.2.10.1, D-155). fck e γc entram como
    parâmetros (no trecho vêm de `processo.parametros_estruturais`: limites do processo executivo
    da NBR 6122:2022, item 8.13 — D-71, D-95); `fck_fct` = fck do fctm do mínimo de flexão (padrão:
    fck); `rho_max_sugestao` limita só a SUGESTÃO (ρ ≤ valor; D-139) — o check de máxima
    continua 4 %/8 %; `s_execucao` (m) = espaçamento livre mínimo de execução da estaca (D-140),
    no check e na sugestão; `nota_c` = limites da nota c da Tab. 4 da NBR 6122:2022 (máximo nas
    emendas e só aço acima de 6 %; item 8.33, D-145). Devolve {estado, MRd, x_d (informativo),
    eps_s, eps_yd, dominio, minima, As, As_max, so_aco, checks, sugestao, ...}."""
    av = _avaliar(Md, D, n, phi, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                  d_agregado, com_emendas, fck_fct, s_execucao, nota_c, N)
    r, mn = av['mrd'], av['minima']
    cr = r['critico']
    Md = av['Md']
    Ac = area_concreto(D)
    orient = {'eixo': 'barra no eixo de simetria (θ0 = 0)',
              'simetricas': 'barras simétricas ao eixo (θ0 = π/n)'}
    mt = cr['materiais']
    n_txt = (f"N = {_n(_U.vt(N, 'forca'), _U.ct(1))} {_U.ut('forca')} (compressão; {origem_N})" if origem_N else
             f"N = {_n(_U.vt(N, 'forca'), _U.ct(1))} {_U.ut('forca')}" + (' (flexão simples)' if abs(N) <= TOL else ' (compressão)'))
    mem = [f"Seção circular D = {_n(D * 100, 1)} cm, {n} Ø{_phi_txt(phi)} (As = {_cm2(av['As'])} "
           f"cm², ρ = {_n(100 * av['As'] / Ac, 3)} %), r_s = D/2 − c − Ø_esp − Ø/2 = "
           f"{_n(av['r_s'] * 100, 2)} cm; flexo-compressão com {n_txt}"]
    if mt['diagrama'] == 'retangular':
        mem.append(f"σcd = 0,9·αc·ηc·fcd = {_n(mt['sigma_cd'] / 1000, 2)} MPa (largura decrescente, "
                   f"17.2.2), λ = {_n(mt['lam'])}, εcu = {_n(mt['eps_cu'] * 1000, 2)} ‰, fyd = "
                   f"{_n(mt['fyd'] / 1000, 1)} MPa")
    else:
        mem.append(f"Concreto pela parábola-retângulo (NBR 6118:2026, 8.2.10.1; sem o fator 0,9 — "
                   f"D-155): σcd = 0,85·ηc·fcd = {_n(mt['sigma_cd'] / 1000, 2)} MPa (ηc = "
                   f"{_n(mt['eta_c'], 3)}), εc2 = {_n(mt['eps_c2'] * 1000, 2)} ‰, n = {_n(mt['n_pr'], 2)}, "
                   f"εcu = {_n(mt['eps_cu'] * 1000, 2)} ‰; fyd = {_n(mt['fyd'] / 1000, 1)} MPa")
    for k in ('eixo', 'simetricas'):
        o = r[k]
        es = '—' if o['eps_s'] is None else f"{_n(o['eps_s'] * 1000, 3)} ‰"
        mem.append(f"{orient[k]}: x = {_n(o['x'] * 100, 2)} cm, d (barra mais tracionada) = "
                   f"{_n(o['d'] * 100, 2)} cm, εs (barra mais tracionada) = {es}, domínio "
                   f"{o['dominio']}, MRd = {_n(_U.vt(o['MRd'], 'momento'), _U.ct(1))} {_U.ut('momento')}; x/d = {_n(o['x_d'], 3)} (d útil "
                   f"no centroide das tracionadas = {_n(o['d_util'] * 100, 2)} cm; informativo)")
    mem.append(f"Governa a pior orientação: {orient[r['governa']]} (D-92)")
    if av['so_aco']:
        mem.append(f"As = {_n(100 * av['As'] / Ac, 2)} % > 6 %·Ac: concreto desprezado, resiste só o "
                   "aço (NBR 6122:2022, Tab. 4, nota c; mesmas deformações-limite — D-145)")
    mem.append(f"Ductilidade (17.2.2, D-139): εyd = fyd/Es = {_n(cr['materiais']['fyd'] / 1000, 2)}/"
               f"{_n(cr['materiais']['Es'] / 1000, 0)} = {_n(av['eps_yd'] * 1000, 3)} ‰; a barra "
               f"mais tracionada tem de escoar (domínios 2 e 3; x ≤ x34 = εcu/(εcu + εyd)·d)")
    checks = [_check(
        'Flexão — seção circular', DM._estado(av['MRd'] >= Md - TOL), Md, av['MRd'],
        f"Md = {_n(_U.vt(Md, 'momento'), _U.ct(1))} {_U.ut('momento')} ≤? MRd = {_n(_U.vt(av['MRd'], 'momento'), _U.ct(1))} {_U.ut('momento')} ({n} Ø{_phi_txt(phi)}, "
        f"{orient[r['governa']]})", FONTE_FLEXAO, mem, MRd=av['MRd'], x=cr['x'], d=cr['d'],
        dominio=cr['dominio'], governa=r['governa'])]
    checks.append(_check_ductilidade(r))
    checks.append(_check(
        'Armadura mínima', DM._estado(av['As'] >= mn['As_min'] - TOL), av['As'], mn['As_min'],
        f"As = {_cm2(av['As'])} cm² ≥? As,mín = {_cm2(mn['As_min'])} cm² ({mn['governa']})",
        FONTE_MIN,
        [f"Md,mín = 0,8·W0·fctk,sup = 0,8·{_n(mn['W0'] * 1e6, 0)} cm³·"
         f"{_n(mn['fctk_sup'] / 1000, 3)} MPa = {_n(_U.vt(mn['Md_min'], 'momento'), _U.ct(2))} {_U.ut('momento')} → As,flex = "
         f"{_cm2(mn['As_flex_md'])} cm² (MRd = Md,mín); 0,15 %·Ac = {_cm2(mn['As_flex_abs'])} cm²",
         f"Pilar: máx(0,4 %·Ac; 0,15·Nd/fyd) = {_cm2(mn['As_pilar'])} cm² (Nd = 1,4·{_n(_U.vt(N, 'forca'), _U.ct(1))} {_U.ut('forca')})"]))
    checks.append(_check(
        'Armadura máxima', DM._estado(av['As'] <= av['As_max'] + TOL), av['As'], av['As_max'],
        f"As = {_cm2(av['As'])} cm² ≤? {_n(100 * av['As_max'] / Ac, 0)} %·Ac = "
        f"{_cm2(av['As_max'])} cm²" + (' (nota c da Tab. 4 da NBR 6122:2022)' if nota_c and com_emendas
                                       else ''), FONTE_MAX_NOTA_C if nota_c else FONTE_MAX))
    checks += av['detalhamento']
    estado = EST.pior_estado(c['estado'] for c in checks)
    sug = None
    if sugerir and estado != ATENDE:
        sug = sugerir_armadura(Md, D, cobrimento, phi_espiral, fck, fyk, gamma_c, gamma_s,
                               d_agregado, com_emendas, fck_fct=fck_fct,
                               rho_max=rho_max_sugestao, s_execucao=s_execucao,
                               phi_max=phi_max_sugestao, nota_c=nota_c, N=N)
    if sug is not None:
        checks[0]['sugestao'] = sug
    return dict(estado=estado, Md=Md, N=N, MRd=av['MRd'], As=av['As'], r_s=av['r_s'], mrd=r,
                x_d=av['x_d_max'], eps_s=av['eps_s'], eps_yd=av['eps_yd'],
                dominio=r['dominio_ductil'], minima=mn, As_max=av['As_max'],
                so_aco=av['so_aco'], checks=checks, sugestao=sug,
                mu=av['MRd'] / (Ac * D * cr['materiais']['fcd']),
                omega=av['As'] * cr['materiais']['fyd'] / (Ac * cr['materiais']['fcd']))


# ============================================================================= trecho
def phi_max_sugestao(segment):
    """Bitola máxima (mm) da armadura SUGERIDA do trecho (criteria['cortina']['phi_max_sugestao'],
    padrão 20 — item 8.30, decisão do engenheiro, D-141)."""
    from estructo.fundacoes.cortinas.motor import project as P
    cc = (segment.get('criteria') or {}).get('cortina') or {}
    return float(cc.get('phi_max_sugestao', P.PHI_MAX_SUGESTAO_PADRAO))


def rho_max_sugestao(segment):
    """ρ máximo da armadura SUGERIDA do trecho (criteria['cortina']['rho_max_sugestao'], padrão
    0,02 — item 8.30, decisão do engenheiro, D-139)."""
    from estructo.fundacoes.cortinas.motor import project as P
    cc = (segment.get('criteria') or {}).get('cortina') or {}
    return float(cc.get('rho_max_sugestao', P.RHO_MAX_SUGESTAO_PADRAO))


def espacamento_livre_execucao(segment):
    """Espaçamento livre mínimo de execução da estaca do trecho (m; criteria['cortina']
    ['espacamento_livre_min_estaca'], padrão 0,10 — item 8.30, D-140, hipótese conservadora);
    None ou 0 = desligado (devolve None: só a regra de pilar da 18.4.2.2)."""
    from estructo.fundacoes.cortinas.motor import project as P
    cc = (segment.get('criteria') or {}).get('cortina') or {}
    v = cc.get('espacamento_livre_min_estaca', P.ESPACAMENTO_LIVRE_ESTACA_PADRAO)
    return None if v is None or float(v) <= 0. else float(v)


GAMMA_F_N = 1.0                  # NBR 8681:2003: peso próprio favorável à flexão, γf = 1,0 (D-155)
# item 8.37e (D-155): ponto único de reversão do N do peso próprio no trecho (False = N = 0, até o 8.37d)
N_PESO_PROPRIO = True


def normal_peso_proprio(segment, z, s=None):
    """Força normal de cálculo na seção z da estaca (kN, compressão > 0; item 8.37e, decisão do
    engenheiro, D-155): peso próprio da estaca acima da seção + viga de coroamento, com γf = 1,0
    (ação permanente FAVORÁVEL à flexão — NBR 8681:2003, Tab. 1/2; NBR 6118:2026, Tab. 11.1). Item
    8.37f (decidido pelo Rodrigo em 2026-10-29): o peso da estaca só conta ATÉ O FUNDO DA ESCAVAÇÃO
    (z = H, lado escavado); abaixo dele nada se soma, porque o atrito lateral que o equilibraria é
    desprezado — a favor da segurança:
        N = γf·γconc·[π·D²/4·máx(mín(z; H) − z_arr; 0) + b·h·s],
    z (m, do topo do terreno contido; a seção verificada), H = fundo da escavação (da fase, no trecho
    derivado de uma fase), z_arr = profundidade do arrasamento
    (topo da estaca = face inferior da viga, `project.cota_arrasamento`), γconc = peso específico do
    concreto dos Materiais, b·h da viga e s = espaçamento de cálculo por estaca armada (o menor
    disponível — N menor, a favor da segurança). Seção acima do arrasamento: N = 0 (nem a viga
    entra). Devolve {N, N_estaca, N_viga, z, z_arr, s, gamma, gamma_f}."""
    from estructo.fundacoes.cortinas.motor import project as P
    c = segment['cortina']
    g = float(segment['materials'].get('concrete_weight', 25.))
    z_arr = P.cota_topo_cortina(segment) - P.cota_arrasamento(segment)
    s = float(c['s'] if s is None else min(float(s), float(c['s'])))
    v = c['viga']
    z = float(z or 0.)
    if not N_PESO_PROPRIO or z < z_arr - TOL:
        ne = nv = 0.
    else:
        ne = g * area_concreto(c['D']) * max(min(z, float(c['H'])) - z_arr, 0.)
        nv = g * float(v['b']) * float(v['h']) * s
    return dict(N=GAMMA_F_N * (ne + nv), N_estaca=ne, N_viga=nv, z=z, z_arr=z_arr, s=s, gamma=g,
                gamma_f=GAMMA_F_N, H=float(c['H']))


GAMMA_F_N_DESFAVORAVEL = 1.4     # NBR 8681:2003 / NBR 6118:2026, Tab. 11.1: peso próprio desfavorável


@functools.lru_cache(maxsize=8192)
def _mrd_pior_valor(*args, **kw):
    """Só o MRd de `mrd_pior`, função pura de números: as fases e as análises repetem os mesmos N."""
    return mrd_pior(*args, **kw)['MRd']


def mrd_com_n(mrd_de_N, N):
    """MRd com o N característico do peso próprio (revisão 1 do 8.37f, D-155): o γf do N depende de o
    N ser favorável ou não (NBR 8681:2003) — com concreto, abaixo do ponto balanceado, a compressão
    AUMENTA o MRd (favorável, γf = 1,0); no ramo só aço (nota c da Tab. 4 da NBR 6122, D-145) ela o
    REDUZ (desfavorável, γf = 1,4). Adota-se MRd = mín(MRd(1,0·N); MRd(1,4·N)). Devolve (MRd, γf)."""
    a, b = mrd_de_N(GAMMA_F_N * N), mrd_de_N(GAMMA_F_N_DESFAVORAVEL * N)
    return (b, GAMMA_F_N_DESFAVORAVEL) if b < a - TOL else (a, GAMMA_F_N)


def secao_governante(segment, esf, s, mrd_de_N):
    """Item 8.37f (decidido pelo Rodrigo em 2026-10-29): flexo-compressão AO LONGO da estaca — cada
    seção z do diagrama do caso que governa M (`esf.estaca`: z, M em kN·m/estaca característicos) com
    o seu par Md(z) = |M(z)|·Md/Mk e N(z) (`normal_peso_proprio`); governa o maior aproveitamento
    u = Md(z)/MRd(N(z)). A seção do Md máximo (z_Mmax, Md; z = 0 e N = 0 se faltar z_Mmax —
    conservador) entra sempre. Poda: MRd(N) é côncavo em N no intervalo usado — verificado
    numericamente na revisão do 8.37f (crescente e côncavo abaixo do ponto balanceado; linear e
    decrescente no ramo só aço; `mrd_pior` = mínimo de duas côncavas; e o mín(1,0·N; 1,4·N) de
    `mrd_com_n` também) — logo o mínimo em [Nmín; Nmáx] fica numa ponta e uma seção com
    Md(z)/mín(MRd(Nmín); MRd(Nmáx)) ≤ u já achado não pode governar. Só o diagrama do caso que governa
    o Mmax entra (limitação registrada na D-155). `mrd_de_N(N)` → MRd (kN·m) com o N característico.
    Devolve {z, Md, N, MRd, u, n_secoes, n_calculadas, normal}."""
    e = esf.estaca
    Mk, Mdmax = float(e.get('Mk') or 0.), float(e['Md'])
    k = Mdmax / Mk if Mk > TOL else 1.
    # z_Md: na opção EC7 DA1-C2 o Md máximo pode ser o de C2, em outra profundidade (D-164)
    cands = [(float(e.get('z_Md') or getattr(esf, 'z_Mmax', None) or 0.), abs(Mdmax))]
    cands += [(float(z), abs(float(M)) * k) for z, M in zip(e.get('z') or (), e.get('M') or ())]
    nn = {z: normal_peso_proprio(segment, z, s) for z, _ in cands}
    # item 8.47c: componente vertical dos tirantes acima da seção; também sem ela, porque nem sempre N maior é o caso pior
    vert = tuple(getattr(esf, 'verticais', ()) or ())
    Nt = {z: sum(v for zl, v in vert if zl <= z + TOL) for z, _ in cands}
    Ns = [nn[z]['N'] for z, _ in cands] + [nn[z]['N'] + Nt[z] for z, _ in cands]
    cache = {}

    def mrd(N):
        if N not in cache:
            cache[N] = mrd_de_N(N)
        return cache[N]
    lb = min(mrd(min(Ns)), mrd(max(Ns)))
    best = None
    for z, Md in sorted(cands, key=lambda t: -t[1]):
        if best is not None and lb > TOL and Md / lb <= best['u'] + 1e-12:
            break                                   # nenhuma seção restante pode governar
        for t in ((0., Nt[z]) if Nt[z] > TOL else (0.,)):
            N = nn[z]['N'] + t
            R = mrd(N)
            u = Md / R if R > TOL else math.inf
            if best is None or u > best['u'] + 1e-12:
                best = dict(z=z, Md=Md, N=N, MRd=R, u=u, normal=dict(nn[z], N=N, N_tirantes=t))
    best.update(n_secoes=len(cands), n_calculadas=len(cache))
    return best


def flexao_trecho(segment, esf=None, fck=None, gamma_c=None, d_agregado=None, com_emendas=False,
                  sugerir=True, s=None, **kw):
    """Flexão da estaca de um trecho CORTINA validado: Md por estaca dos esforços do item 8.7
    (`esforcos.esforcos_trecho`, ou `esf` dado), armadura e D do bloco `cortina`, materiais do
    trecho. fck e γc de cálculo pelos limites do processo executivo da NBR 6122:2022 (item 8.13;
    `processo.parametros_estruturais`: fck = mín(material, classe da Tab. 4), γc = máx(material,
    Tab. 4); mínimo de flexão com o fck real — D-71, D-95); `fck`/`gamma_c` dados substituem esses
    valores. Flexo-compressão com N do peso próprio na seção do Md (`normal_peso_proprio`, γf =
    1,0; item 8.37e, D-155); `s` = espaçamento de cálculo (None = o dos esforços/informado).
    `sugerir` False dispensa a sugestão n × Ø (cara; a `analise()` do item 8.19 usa
    False — a sugestão completa é o pré-dimensionamento, item 8.18). kw → esforcos_trecho."""
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    from estructo.fundacoes.cortinas.motor.cortina import processo as PR
    c, m = segment['cortina'], segment['materials']
    a = c['armadura']
    esf = ES.esforcos_trecho(segment, **kw) if esf is None else esf
    par = PR.parametros_estruturais(segment, fck=fck, gamma_c=gamma_c)
    fck, gamma_c = par['fck_calc'], par['gamma_c_calc']
    if esf.estado != ATENDE or esf.estaca is None:
        msg = 'Flexão da estaca não verificada: esforços por estaca indisponíveis. ' + esf.mensagem
        ck = _check('Flexão — seção circular', NAO_VERIFICADO, None, None, msg, FONTE_FLEXAO)
        return dict(estado=NAO_VERIFICADO, Md=None, MRd=None, checks=[ck], sugestao=None,
                    mensagem=msg, parametros=par)
    # s real por estaca: o dado, ou o dos esforços (largura por estaca ARMADA; na SECANTE = 2·s)
    s_n = s
    if s_n is None and getattr(esf, 'espacamento_armadas', None) is not None:
        s_n = esf.espacamento_armadas / (2. if c['tipo'] == 'SECANTE' else 1.)
    As = a['n'] * area_barra(a['diameter'])

    def _bruto(Nd):
        return _mrd_pior_valor(c['D'], a['n'], a['diameter'], a['cobrimento'], a['espiral']['diameter'], fck,
                               m['fyk'], gamma_c, m['gamma_s'], so_aco=so_aco(c['D'], As, True), N=Nd)

    def _mrd(N):
        return mrd_com_n(_bruto, N)[0]
    # item 8.37f (D-155): a seção que governa é a de maior Md(z)/MRd(N(z)) ao longo da estaca
    sec = secao_governante(segment, esf, s_n, _mrd)
    nn = sec['normal']
    gf_n = mrd_com_n(_bruto, sec['N'])[1]
    nn = dict(nn, gamma_f=gf_n, N=gf_n * nn['N'] / GAMMA_F_N)
    orig = (f"peso próprio da estaca acima de z = {_n(nn['z'])} m, só até o fundo da escavação "
            f"H = {_n(nn['H'])} m, {_n(_U.vt(nn['N_estaca'], 'forca'), _U.ct(1))} {_U.ut('forca')} + viga {_n(_U.vt(nn['N_viga'], 'forca'), _U.ct(1))} {_U.ut('forca')}"
            + (f" + tirantes {_n(_U.vt(nn['N_tirantes'], 'forca'), _U.ct(1))} {_U.ut('forca')}" if nn.get('N_tirantes') else '')
            + f", γf = {_n(nn['gamma_f'], 1)} — ação " + ('favorável' if gf_n == GAMMA_F_N else 'desfavorável (ramo só aço: a '
            'compressão reduz o MRd)') + ", NBR 8681; atrito lateral desprezado; D-155")
    r = dimensionar_flexao(sec['Md'], c['D'], a['n'], a['diameter'], a['cobrimento'],
                           a['espiral']['diameter'], fck, m['fyk'], gamma_c, m['gamma_s'],
                           d_agregado=d_agregado, com_emendas=com_emendas,
                           fck_fct=par['fck_minimos'], sugerir=sugerir,
                           rho_max_sugestao=rho_max_sugestao(segment),
                           phi_max_sugestao=phi_max_sugestao(segment),
                           s_execucao=espacamento_livre_execucao(segment), nota_c=True,
                           N=nn['N'], origem_N=orig)
    r['parametros'] = par
    r['normal'] = nn
    r['secao'] = {k: v for k, v in sec.items() if k != 'normal'}
    r['aproveitamento'] = r['Md'] / r['MRd'] if r['MRd'] > TOL else math.inf
    r['checks'][0]['memoria'].insert(0, (
        f"Flexo-compressão verificada ao longo da estaca ({sec['n_secoes']} seções do diagrama, cada uma com "
        f"o seu par Md(z), N(z); item 8.37f, D-155): governa z = {_n(sec['z'])} m com Md = {_n(_U.vt(sec['Md'], 'momento'), _U.ct(1))} "
        f"{_U.ut('momento')}, N = {_n(_U.vt(sec['N'], 'forca'), _U.ct(1))} {_U.ut('forca')}, MRd(N) = {_n(_U.vt(sec['MRd'], 'momento'), _U.ct(1))} {_U.ut('momento')}, aproveitamento Md/MRd = "
        f"{_n(sec['u'], 3)} (Md máximo da estaca {_n(_U.vt(esf.estaca['Md'], 'momento'), _U.ct(1))} {_U.ut('momento')} em z = {_n(esf.estaca.get('z_Md', esf.z_Mmax))} m)"))
    r['checks'][0]['z'] = sec['z']
    # item 8.33 (P3; D-145): MRd informativo com γc = 1,4 (mesmo fck de cálculo), só na memória
    r['MRd_gamma_c_14'] = (r['MRd'] if r['so_aco'] else mrd_pior(
        c['D'], a['n'], a['diameter'], a['cobrimento'], a['espiral']['diameter'], fck, m['fyk'],
        GAMMA_C_INFORMATIVO, m['gamma_s'], N=nn['N'])['MRd'])
    r['checks'][0]['memoria'].insert(0, PR.memoria_processo(par, r['MRd_gamma_c_14']))
    r['mensagem'] = (f"Md = {_n(_U.vt(r['Md'], 'momento_estaca'), _U.ct(1))} {_U.ut('momento_estaca')} (z = {_n(sec['z'])} m, seção que governa), MRd = "
                     f"{_n(_U.vt(r['MRd'], 'momento'), _U.ct(1))} {_U.ut('momento')} ({a['n']} Ø{_phi_txt(a['diameter'])}): {r['estado']}.")
    return r
