"""Dimensionamento estrutural do muro em L (item 4.6) — cálculo puro, sem interface.

Flexão simples, armaduras mínima/máxima/de distribuição, detalhamento (Ø e espaçamento),
cortante sem armadura transversal, fissuração (ELS-W) e dente de deslizamento, por metro de muro
(b = 1 m), com os esforços do item 4.5 (`murocalc.esforcos`).

Unidades: kN, m, kPa; fck/fyk em MPa; Ø das barras em mm; áreas de aço em m²/m (a memória
mostra cm²/m); tensões σs em kPa nos dicts (MPa na memória); wk em mm.

Convenções (CLAUDE.md, murocalc/esforcos.py): x horizontal para o aterro, y para cima, origem na
aresta inferior externa da base. Fuste: M > 0 traciona a face do ATERRO (armadura `stem_soil`);
base: M > 0 traciona a face INFERIOR (`base_bottom`), M < 0 a SUPERIOR (`base_top`).

Normas e referências (cada fórmula cita o item):
- NBR 6118:2026 — 8.2.5 (fctm), 8.2.10.1 (εcu), 8.3.2/Tab. 8.2 (η1), 8.3.5 (Es = 210 GPa),
  13.2.4.1/Tab. 13.2 (γn de lajes em balanço), 13.4.2/Tab. 13.4 (wk limite, combinação
  frequente), 14.6.4.3 (x/d ≤ 0,45 ou 0,35), 17.2.2 (diagrama retangular λ, αc, ηc),
  17.3.3.2 (wk, Acri, αe = 15), 17.3.3.3/Tab. 17.2 (Ømáx e smáx sem cálculo de wk),
  17.3.5.2.1/Tab. 17.3 (ρmín; elementos em balanço sempre com a mínima), 17.3.5.2.4 (As + As'
  ≤ 4 % Ac), 19.3.3.2/Tab. 19.1 (mínimas de lajes; armadura secundária), 19.4.1 (VRd1 de lajes
  sem armadura transversal), 20.1 (Ø ≤ h/8; s ≤ 2h e ≤ 20 cm na principal; secundária ≥ 20 % e
  s ≤ 33 cm).
- Bastos, P. S. S., *Flexão Normal Simples — Vigas* (UNESP, 2023), *Lajes de Concreto* (UNESP,
  2023) e *Vigas de Concreto Armado — Dimensionamento, Flecha e Fissuração* (UNESP, 2024) —
  oráculos dos testes (tests/test_dimensionamento.py).
- Fórmulas de ρmín pelo Md,mín e convenções copiadas do SapataCalc (sapcalc/rules.py e
  sapcalc/design.py, somente leitura), com ηc da NBR 6118:2026 (17.2.2) acrescentado.

Hipóteses e escolhas normativas: docs/DUVIDAS.md D-35 (e D-03, D-34).
"""
import math

from estructo.concreto import ancoragem as _anc
from estructo.fundacoes.muros.motor import armadura as _AR
from estructo.fundacoes.muros.motor import empuxo as _E
from estructo.fundacoes.muros.motor import esforcos as _ES
from estructo.fundacoes.muros.motor import estabilidade as _S
from estructo.fundacoes.muros.motor.armadura import area_por_metro
from estructo.fundacoes.muros.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE, NAO_VERIFICADO = _S.ATENDE, _S.NAO_ATENDE, _S.NAO_VERIFICADO
pior_estado = _S.pior_estado

ES_MPA = 210000.          # NBR 6118:2026, 8.3.5: Es = 210 GPa
ALPHA_E_FISSURACAO = 15.  # NBR 6118:2026, 17.3.3.2: estádio II com αe = 15
EPS_SU = 10e-3            # NBR 6118:2026, 17.2.2 e): alongamento máximo do aço 10 ‰
RHO_MIN_ABSOLUTO = .0015  # NBR 6118:2026, 17.3.5.2.1: mínimo absoluto 0,15 %
D_H_TABELA_17_3 = .8      # d/h que reproduz a Tab. 17.3 (nota a da tabela; SapataCalc)
AS_MAX_RAZAO = .04        # NBR 6118:2026, 17.3.5.2.4: As + As' ≤ 4 % Ac
S_MAX_PRINCIPAL = .20     # NBR 6118:2026, 20.1: s ≤ 2h e ≤ 20 cm (armadura principal de lajes)
S_MAX_SECUNDARIA = .33    # NBR 6118:2026, 20.1: armadura secundária, s ≤ 33 cm
AS_MIN_SECUNDARIA = .9e-4  # NBR 6118:2026, Tab. 19.1: secundária ≥ 0,9 cm²/m
RAZAO_SECUNDARIA = .20    # NBR 6118:2026, Tab. 19.1 e 20.1: secundária ≥ 20 % da principal
RHO_SECUNDARIA = .5       # NBR 6118:2026, Tab. 19.1: secundária ρs ≥ 0,5·ρmín
H_GAMMA_N = .19           # NBR 6118:2026, Tab. 13.2: γn só para lajes em balanço com h < 19 cm

# NBR 6118:2026, Tabela 17.3 (CA-50, d/h = 0,8, γc = 1,4, γs = 1,15): ρmín (%) por fck (MPa)
RHO_MIN_TABELA = ((20, .150), (25, .150), (30, .150), (35, .164), (40, .179), (45, .194),
                  (50, .208), (55, .211), (60, .219), (65, .226), (70, .233), (75, .239),
                  (80, .245), (85, .251), (90, .256))
# NBR 6118:2026, 8.3.2, Tabela 8.2 (coeficiente de aderência η1; valores do SapataCalc,
# conferidos lá contra o texto da norma): CA-25 1,00; CA-50 2,25; CA-60 1,40 (entalhado, D-572)
ETA1 = {f: _anc.ETA1[a] for a, f in _anc.FYK.items()}   # `concreto.ancoragem` (D-572: CA-60 entalhado)
# NBR 6118:2026, Tabela 13.4: abertura característica máxima de fissuras (mm), concreto armado,
# ELS-W, combinação frequente
WK_LIMITE = {'I': .4, 'II': .3, 'III': .3, 'IV': .2}
# NBR 6118:2026, Tabela 17.2 (concreto sem armaduras ativas): σs (MPa) → Ømáx (mm), smáx (m)
TABELA_17_2 = ((160., 32., .30), (200., 25., .25), (240., 20., .20), (280., 16., .15),
               (320., 12.5, .10), (360., 10., .05), (400., 8., None))

FONTE_FLEXAO = ('NBR 6118:2026, 17.2.2 (diagrama retangular, λ, αc, ηc), 14.6.4.3 (x/d), '
                '17.3.5.2.1/Tab. 17.3 (ρmín; balanço sempre com a mínima)')
FONTE_CORTANTE = 'NBR 6118:2026, 19.4.1 (VRd1, laje sem armadura transversal); Tab. 13.2 (γn)'
FONTE_FISS = ('NBR 6118:2026, 17.3.3.2 (wk, estádio II com αe = 15, Acri), Tab. 13.4 (limite, '
              'combinação frequente — 11.8.3), 17.3.3.3/Tab. 17.2 (informativa)')
FONTE_DET = ('NBR 6118:2026, 20.1 (Ø ≤ h/8; s ≤ 2h e ≤ 20 cm), 17.3.5.2.4 (As + As\' ≤ 4 % Ac)')
FONTE_DIST = ('NBR 6118:2026, Tab. 19.1 (secundária: ≥ 20 % da principal, ≥ 0,9 cm²/m, '
              'ρs ≥ 0,5·ρmín) e 20.1 (s ≤ 33 cm); D-35 (por face)')
FONTE_LIVRE = ('D-35 (face livre comprimida: armadura construtiva por analogia à secundária da '
               'NBR 6118:2026, Tab. 19.1, com s ≤ 2h e ≤ 20 cm da 20.1)')
FONTE_DENTE = ('NBR 6118:2026, 17.2.2, 17.3.5.2.1, 19.4.1; dente como console sob o passivo '
               '(Das, cap. 8, "base shear key"); D-35')

_TOL = 1e-9


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _nt(v, grandeza, casas=2):
    """Item 8.78b: número do cálculo (kN...) no sistema dos textos, sem a unidade (cadeias de fórmula)."""
    return _n(_U.vt(v, grandeza), _U.ctg(casas, grandeza))


def _cm2(v):
    """m²/m → texto em cm²/m."""
    return _n(v * 1e4)


# ============================================================================= materiais
def fctm(fck):
    """NBR 6118:2026, 8.2.5 (MPa): fct,m = 0,3·fck^(2/3) (fck ≤ 50) ou 2,12·ln[1 + 0,1·(fck + 8)]
    (50 < fck ≤ 90)."""
    return _anc.fctm(fck)                # ponto único, `concreto.ancoragem` (otimização, item 5)


def fctd(fck, gamma_c):
    """NBR 6118:2026, 8.2.5 e 12.3.2 (MPa): fctd = fctk,inf/γc, fctk,inf = 0,7·fctm."""
    return .7 * fctm(fck) / gamma_c


def eps_cu(fck):
    """NBR 6118:2026, 8.2.10.1: εcu = 3,5 ‰ (fck ≤ 50); 2,6 ‰ + 35 ‰·[(90 − fck)/100]^4."""
    return 3.5e-3 if fck <= 50 else 2.6e-3 + 35e-3 * ((90 - fck) / 100) ** 4


def bloco_retangular(fck):
    """NBR 6118:2026, 17.2.2 (diagrama retangular): (αc, λ, ηc).
    λ = 0,8 (fck ≤ 50) ou 0,8 − (fck − 50)/400; αc = 0,85 (fck ≤ 50) ou 0,85·[1 − (fck − 50)/200];
    ηc = 1 (fck ≤ 40) ou (40/fck)^(1/3) — tensão σcd = αc·ηc·fcd (largura constante; Bastos,
    Flexão Normal Simples, 2023, Eq. 15-16)."""
    if fck <= 50:
        ac, lam = .85, .8
    else:
        ac, lam = .85 * (1 - (fck - 50) / 200), .8 - (fck - 50) / 400
    eta = 1. if fck <= 40 else (40. / fck) ** (1 / 3)
    return ac, lam, eta


def x_d_limite(fck):
    """NBR 6118:2026, 14.6.4.3: x/d ≤ 0,45 (fck ≤ 50) e ≤ 0,35 (50 < fck ≤ 90)."""
    return .45 if fck <= 50 else .35


def eta1(fyk):
    """η1 (Tab. 8.2) pela categoria do aço; CA-50 (2,25) se fyk não for 250/500/600."""
    return next((v for k, v in ETA1.items() if abs(k - fyk) < 1e-6), 2.25)


def gamma_n_balanco(h):
    """NBR 6118:2026, 13.2.4.1/Tab. 13.2 — lajes em balanço com h < 19 cm: γn = 1,95 − 0,05·h
    (h em cm), aplicado aos esforços de cálculo; h ≥ 19 cm: 1. Abaixo de 10 cm (mínimo da
    13.2.4.1) vale o de 10 cm (1,45) e o chamador avisa."""
    hc = h * 100.
    if hc >= H_GAMMA_N * 100. - 1e-9:
        return 1.
    return 1.95 - .05 * max(hc, 10.)


# ============================================================================= armadura mínima
def _rho_tabela(fck):
    tab = RHO_MIN_TABELA
    if fck <= tab[0][0]:
        return tab[0][1] / 100
    for (f0, r0), (f1, r1) in zip(tab, tab[1:]):
        if fck <= f1 + 1e-9:
            return (r0 + (r1 - r0) * (fck - f0) / (f1 - f0)) / 100
    return tab[-1][1] / 100


def tabela_17_3_aplicavel(fyk, gamma_c, gamma_s):
    """A Tab. 17.3 pressupõe CA-50, γc = 1,4 e γs = 1,15 (nota a)."""
    return abs(fyk - 500.) < 1e-6 and abs(gamma_c - 1.4) < 1e-9 and abs(gamma_s - 1.15) < 1e-9


def rho_min_md(fck, fyk, gamma_c, gamma_s, d_h=D_H_TABELA_17_3):
    """NBR 6118:2026, 17.3.5.2.1: taxa mínima pelo Md,mín = 0,8·W0·fctk,sup (fctk,sup = 1,3·fctm),
    seção retangular b·h (W0 = b·h²/6), d = 0,8h, diagrama retangular (17.2.2, com ηc),
    mínimo absoluto 0,15 % (fórmula do SapataCalc, sapcalc/rules.rho_min_md)."""
    ac, _lam, eta = bloco_retangular(fck)
    sig = ac * eta * fck / gamma_c * 1000.
    fyd = fyk / gamma_s * 1000.
    m = .8 / 6. * 1.3 * fctm(fck) * 1000.          # Md,mín/(b·h²), kPa
    y = d_h - math.sqrt(d_h * d_h - 2. * m / sig)
    return max(m / (fyd * (d_h - y / 2.)), RHO_MIN_ABSOLUTO)


def rho_min(fck, fyk, gamma_c, gamma_s):
    """ρmín = As,mín/Ac: Tab. 17.3 no seu domínio; fora dele, pelo Md,mín (17.3.5.2.1)."""
    if tabela_17_3_aplicavel(fyk, gamma_c, gamma_s):
        return _rho_tabela(fck)
    return rho_min_md(fck, fyk, gamma_c, gamma_s)


# ============================================================================= flexão simples
def flexao_simples(Md, b, d, fck, fyk, gamma_c, gamma_s):
    """Armadura simples para Md (kN·m, módulo) na seção retangular b × d (m) — NBR 6118:2026,
    17.2.2 (σcd = αc·ηc·fcd, bloco y = λx) e 14.6.4.3 (x/d limite):
        Md = σcd·b·y·(d − y/2) → y = d − √(d² − 2Md/(σcd·b)); As = Md/(fyd·(d − y/2)).
    Domínio 2 se x ≤ x2,lim = εcu/(εcu + 10 ‰)·d, senão 3 (x/d ≤ limite garante o escoamento
    para CA-25/50/60: x3,lim = εcu/(εcu + εyd)·d > x/d limite).
    Devolve {Md, As (m², None se Md > momento máximo do bloco), y, x, x_d, x_d_lim, dominio, z,
    sigma_cd, fyd, ok (x/d ≤ limite)}."""
    ac, lam, eta = bloco_retangular(fck)
    sig = ac * eta * fck / gamma_c * 1000.
    fyd = fyk / gamma_s * 1000.
    lim = x_d_limite(fck)
    base = dict(Md=Md, sigma_cd=sig, fyd=fyd, x_d_lim=lim)
    if Md <= _TOL:
        return dict(base, As=0., y=0., x=0., x_d=0., dominio=2, z=d, ok=True)
    disc = d * d - 2. * Md / (sig * b)
    if disc < 0:
        return dict(base, As=None, y=None, x=None, x_d=None, dominio=None, z=None, ok=False)
    y = d - math.sqrt(disc)
    x = y / lam
    ecu = eps_cu(fck)
    dom = 2 if x <= ecu / (ecu + EPS_SU) * d + 1e-12 else 3
    eyd = fyd / (ES_MPA * 1000.)
    if x > ecu / (ecu + eyd) * d:
        dom = 4
    z = d - y / 2.
    return dict(base, As=Md / (fyd * z), y=y, x=x, x_d=x / d, dominio=dom, z=z,
                ok=x / d <= lim + 1e-12)


def flexotracao(Md, Nd, b, h, d, d_oposta, fck, fyk, gamma_c, gamma_s):
    """Armadura da face com altura útil `d` sob Md (kN·m, > 0 traciona esta face; pode ser < 0) e a tração Nd > 0 (kN) no
    centro da seção b × h; `d_oposta` é a altura útil da armadura da outra face (P.6c9d, D-2720). Equilíbrio com o
    diagrama da 17.2.2 (NBR 6118:2023), ys = d − h/2:
      - resultante fora das armaduras: Msd = Md − Nd·ys > 0 → As = As,flexão(Msd) + Nd/fyd;
      - resultante entre elas (seção toda tracionada, concreto fora): alavanca, F = (Nd·ys' + Md)/(ys + ys'), As = F/fyd;
        F <= 0: a face está comprimida, As = 0.
    A tração é um extremo ao longo do muro, então a face também resiste ao Md sozinho: a maior das duas As, e o x/d do
    Md sozinho (o maior). Mesmo formato de `flexao_simples`."""
    so_m = flexao_simples(max(Md, 0.), b, d, fck, fyk, gamma_c, gamma_s)
    if so_m['As'] is None:
        return so_m
    ys, ys2, fyd = d - h / 2., d_oposta - h / 2., so_m['fyd']
    Ms = Md - Nd * ys
    if Ms > 0.:
        fl = flexao_simples(Ms, b, d, fck, fyk, gamma_c, gamma_s)
        if fl['As'] is None:                                     # armadura no lado comprimido do centro: Msd > Md
            return fl
        As, ok = fl['As'] + Nd / fyd, fl['ok'] and so_m['ok']
    elif ys + ys2 <= _TOL:                                       # as duas camadas não formam binário
        return dict(so_m, As=None, ok=False)
    else:
        As, ok = max((Nd * ys2 + Md) / (ys + ys2), 0.) / fyd, so_m['ok']
    return dict(so_m, As=max(As, so_m['As']), ok=ok)


# ============================================================================= cortante
def vrd1_laje(d, As1, fck, gamma_c, bw=1., armadura_no_apoio=True, sigma_cp=0.):
    """NBR 6118:2026, 19.4.1 (lajes e elementos lineares com bw ≥ 5d, sem armadura transversal):
        VRd1 = [τRd·k·(1,2 + 40ρ1) + 0,15σcp]·bw·d;
        τRd = 0,25·fctd, fctd = fctk,inf/γc com fck limitado a 60 MPa;
        k = |1,6 − d| ≥ 1 (d em m) quando a armadura chega ao apoio, senão k = 1;
        ρ1 = As1/(bw·d) ≤ 0,02.
    σcp (kPa) = 0 por padrão (compressão do peso próprio desprezada — a favor da segurança).
    Devolve {VRd1 (kN/m), tau_rd (kPa), k, rho1}."""
    trd = .25 * fctd(min(fck, 60.), gamma_c) * 1000.
    k = max(1., abs(1.6 - d)) if armadura_no_apoio else 1.
    rho1 = min(As1 / (bw * d), .02)
    return dict(VRd1=(trd * k * (1.2 + 40. * rho1) + .15 * sigma_cp) * bw * d, tau_rd=trd, k=k,
                rho1=rho1)


# ============================================================================= fissuração
def estadio_ii(M, b, d, As, alpha_e=ALPHA_E_FISSURACAO):
    """Seção retangular fissurada (estádio II puro, armadura simples, concreto sem tração):
    b·x²/2 = αe·As·(d − x) → x = [−αeAs + √((αeAs)² + 2b·αeAs·d)]/b;
    I_II = b·x³/3 + αe·As·(d − x)²; σs = αe·M·(d − x)/I_II = M/(As·(d − x/3)) (kPa).
    αe = 15 (NBR 6118:2026, 17.3.3.2). Devolve {x, I, sigma_s}."""
    a = alpha_e * As
    x = (-a + math.sqrt(a * a + 2. * b * a * d)) / b
    I = b * x ** 3 / 3. + a * (d - x) ** 2
    return dict(x=x, I=I, sigma_s=alpha_e * M * (d - x) / I)


def tensao_flexotracao(M, N, b, h, d, d_oposta, As, alpha_e=ALPHA_E_FISSURACAO):
    """σs (kPa) da armadura As da face com altura útil d, em serviço, sob M (> 0 traciona esta face) e a tração N > 0 no
    centro (P.6c9d, D-2720). Resultante entre as armaduras: alavanca, σs = (N·ys' + M)/((ys + ys')·As) (0 se comprimida).
    Fora: estádio II com a armadura desta face, Ms = M − N·ys = (b·x·σc/2)·(d − x/3), σs = αe·σc·(d − x)/x e
    As·σs − b·x·σc/2 = N; x por bisseção (N = 0 dá o x do `estadio_ii`)."""
    ys, ys2 = d - h / 2., d_oposta - h / 2.
    Ms = M - N * ys
    if Ms <= 0.:
        return max((N * ys2 + M) / ((ys + ys2) * As), 0.) if ys + ys2 > _TOL else math.inf
    lo, hi = 0., d
    for _ in range(80):
        x = (lo + hi) / 2.
        Rc = Ms / (d - x / 3.)
        if As * alpha_e * 2. * Rc / (b * x) * (d - x) / x - Rc > N:
            lo = x
        else:
            hi = x
    return (Ms / (d - lo / 3.) + N) / As


def abertura_fissuras(phi_mm, sigma_s_mpa, rho_r, eta_1, fctm_mpa, Es=ES_MPA):
    """NBR 6118:2026, 17.3.3.2: wk = menor de
        wk_fct = Ø/(12,5η1)·(σs/Es)·(3σs/fctm)  e  wk_rho = Ø/(12,5η1)·(σs/Es)·(4/ρr + 45),
    Ø em mm → wk em mm; σs, Es e fctm em MPa; ρr = As da barra/Acri."""
    if sigma_s_mpa <= 0:
        return dict(wk_fct=0., wk_rho=0., wk=0.)
    f = phi_mm / (12.5 * eta_1) * sigma_s_mpa / Es
    w1 = f * 3. * sigma_s_mpa / fctm_mpa
    w2 = f * (4. / rho_r + 45.)
    return dict(wk_fct=w1, wk_rho=w2, wk=min(w1, w2))


def area_critica(phi_mm, s, h, d):
    """Acri por barra (m²) — NBR 6118:2026, 17.3.3.2/Fig. 17.4: retângulo a no máximo 7,5Ø do
    eixo da barra: largura min(s; 15Ø) (regiões das barras vizinhas não se sobrepõem) e altura
    (h − d) + 7,5Ø, limitada a h (sem limitar à zona tracionada: Acri maior → ρr menor → wk maior,
    a favor da segurança — D-35)."""
    phi = phi_mm / 1000.
    return min(s, 15. * phi) * min((h - d) + 7.5 * phi, h)


def tabela_17_2(sigma_s_mpa):
    """NBR 6118:2026, Tab. 17.2: Ømáx (mm) e smáx (m) para a tensão σs (MPa) — linha da tensão
    imediatamente SUPERIOR (sem interpolação; a favor da segurança — D-35). σs > 400 MPa: fora da
    tabela (None)."""
    for sig, phi, s in TABELA_17_2:
        if sigma_s_mpa <= sig + 1e-9:
            return dict(sigma_tab=sig, phi_max=phi, s_max=s)
    return dict(sigma_tab=None, phi_max=None, s_max=None)


def _fissuracao(M, b, d, h, bar, materials, N=0., d_oposta=None):
    """wk e Tab. 17.2 da face tracionada com M (kN·m/m, frequente) > 0 e a barra {diameter,
    spacing}. Com a tração N > 0 (P.6c9d), a σs da `tensao_flexotracao`, nunca abaixo da do M sozinho."""
    As = area_por_metro(bar['diameter'], bar['spacing']) / 1e4
    e2 = estadio_ii(max(M, 0.), b, d, As) if N > 0. else estadio_ii(M, b, d, As)
    if N > 0.:
        e2['sigma_s'] = max(e2['sigma_s'], tensao_flexotracao(M, N, b, h, d, d_oposta, As))
    sig = e2['sigma_s'] / 1000.
    acri = area_critica(bar['diameter'], bar['spacing'], h, d)
    rho_r = math.pi * (bar['diameter'] / 1000.) ** 2 / 4. / acri
    w = abertura_fissuras(bar['diameter'], sig, rho_r, eta1(materials['fyk']),
                          fctm(materials['fck']))
    t = tabela_17_2(sig)
    t['atende'] = (t['phi_max'] is not None and bar['diameter'] <= t['phi_max'] + 1e-9
                   and t['s_max'] is not None and bar['spacing'] <= t['s_max'] + 1e-9)
    return dict(M_freq=M, N_freq=N, x_II=e2['x'], sigma_s=e2['sigma_s'], Acri=acri, rho_r=rho_r,
                tabela_17_2=t, **w)


# ============================================================================= sugestão
BITOLAS_SUGESTAO = (8., 10., 12.5, 16., 20., 25.)


def sugestao(As_nec, h, s_max=S_MAX_PRINCIPAL, passo=.025, s_min=.10):
    """Bitola e espaçamento (múltiplo de 2,5 cm, de s_min a min(s_max; 2h)) que atendem As_nec
    (m²/m) com a menor área, Ø ≤ h/8 (20.1). Informativo (útil ao item 4.8). None se nenhum."""
    smax = min(s_max, 2. * h)
    melhor = None
    for phi in BITOLAS_SUGESTAO:
        if phi > h * 1000. / 8. + 1e-9:
            continue
        n = int(round((smax - s_min) / passo + 1e-9))
        for i in range(n + 1):
            s = round(s_min + i * passo, 4)
            if s > smax + 1e-9:
                break
            A = area_por_metro(phi, s) / 1e4
            if A >= As_nec - 1e-12 and (melhor is None or A < melhor['As'] - 1e-12):
                melhor = dict(diameter=phi, spacing=s, As=A)
    return melhor


# ============================================================================= checks
def _check(elemento, verificacao, estado, valor, limite, detalhe, fonte, memoria=None, **extra):
    return dict(elemento=elemento, verificacao=verificacao, estado=estado, valor=valor,
                limite=limite, detalhe=detalhe, fonte=fonte, memoria=list(memoria or []), **extra)


def _estado(ok):
    return ATENDE if ok else NAO_ATENDE


def _bar_txt(bar):
    return f"Ø{_n(bar['diameter'], 1).replace(',0', '')} c/{_n(bar['spacing'] * 100, 1).replace(',0', '')}"


def _as(bar):
    return area_por_metro(bar['diameter'], bar['spacing']) / 1e4


# ============================================================================= fuste
def _d_livre(segment, t):
    m, r = segment['materials'], segment['reinforcement']
    fd = 0. if _AR.principal_por_fora(segment) else r['distribution']['diameter'] / 1000.     # item 8.77
    return t - m['cover_free'] - fd - r['stem_free']['diameter'] / 2000.


AVISO_ENGASTE_INVERTIDO = 'Momento no engaste invertido: ancoragem e nó não verificados para este caso; confira à mão.'


AVISO_TRACAO_NO_TOPO = ('Peças apoiadas no topo com tração: o fuste foi dimensionado à flexotração (D-2720); a ligação da peça com o '
                        'topo do muro, a suspensão da carga no nó do fuste com a base e a ancoragem da face livre na base '
                        'não são verificadas.')


def _fuste(segment, es, checks, avisos):
    m, r, sec = segment['materials'], segment['reinforcement'], segment['section']
    fck, fyk, gc, gs = m['fck'], m['fyk'], m['gamma_c'], m['gamma_s']
    rho = rho_min(fck, fyk, gc, gs)
    fu = es['fuste']
    # item 8.50: com reaterro antes do travamento, as amostras das duas fases: a envoltória sai por face
    elu = fu['combinacoes']['ELU']['amostras'] + fu['combinacoes']['ELU'].get('amostras_2', [])
    frq = fu['combinacoes']['FREQUENTE']['amostras'] + fu['combinacoes']['FREQUENTE'].get('amostras_2', [])
    geo = fu['geometria'] * (2 if fu['combinacoes']['ELU'].get('amostras_2') else 1)
    bar_s, bar_f = r['stem_soil'], r['stem_free']
    As_s, As_f = _as(bar_s), _as(bar_f)
    wk_lim = WK_LIMITE[m['exposure_class']]
    am = []
    n_balanco = (len(fu['combinacoes']['ELU']['amostras'])
                 if fu['combinacoes']['ELU'].get('amostras_2') and fu.get('cargas_travado') else None)
    nt_elu, nt_frq = (fu['combinacoes'][k].get('N_tracao', 0.) for k in ('ELU', 'FREQUENTE'))     # P.6c9d
    for i_am, (a, f, g) in enumerate(zip(elu, frq, geo)):
        t = g['t']
        gn = gamma_n_balanco(t)
        if t < .10 - 1e-9:
            avisos.append(f"Fuste com t = {_n(t * 100, 1)} cm < 10 cm (mínimo da NBR 6118:2026, "
                          "13.2.4.1, para lajes em balanço).")
        Vd, Nd = gn * abs(a['V']), gn * nt_elu
        d_faces = dict(aterro=g['d'], livre=_d_livre(segment, t))
        # face tracionada: aterro (M > 0) ou livre (M < 0); com tração no topo (P.6c9d), as duas, cada uma com o M que
        # mais a traciona, e a cortante na do M
        do_m = 'aterro' if gn * a['M'] >= 0 else 'livre'
        for face in ('aterro', 'livre') if Nd > 0. else (do_m,):
            bar, As_f_ = (bar_s, As_s) if face == 'aterro' else (bar_f, As_f)
            d, d_op = d_faces[face], d_faces['livre' if face == 'aterro' else 'aterro']
            if Nd > 0. or nt_frq > 0.:
                M_, Mf = ((a['M'], f['M']) if face == 'aterro' else
                          (a.get('M_menor', a['M']), f.get('M_menor', f['M'])))
            else:
                M_, Mf = a['M'], f['M']
            sinal = 1. if face == 'aterro' else -1.
            Md = gn * M_
            if Nd > 0.:
                fl = flexotracao(sinal * Md, Nd, 1., t, d, d_op, fck, fyk, gc, gs)
                if fl['As'] is not None and fl['As'] <= _TOL and face != do_m:
                    continue                                 # face comprimida, sem a cortante
                fis = _fissuracao(sinal * Mf, 1., d, t, bar, m, nt_frq, d_op) if nt_frq > 0. or sinal * Mf > _TOL else None
                if fis is not None and fis['sigma_s'] <= _TOL:
                    fis = None
            else:
                fl = flexao_simples(abs(Md), 1., d, fck, fyk, gc, gs)
                fis = (_fissuracao(f['M'], 1., d, t, bar_s, m) if f['M'] > _TOL else
                       _fissuracao(-f['M'], 1., d_faces['livre'], t, bar_f, m) if f['M'] < -_TOL
                       else None)
            As_min = rho * t
            As_calc = fl['As']
            As_nec = None if As_calc is None else max(As_calc, As_min)
            cort = vrd1_laje(d, As_f_, fck, gc, sigma_cp=-Nd / t)      # 19.4.1: σcp < 0 com a tração
            am.append(dict(y=a['y'], t=t, d=d, gamma_n=gn, M=M_, V=a['V'], Md=Md, Vd=Vd if face == do_m else 0.,
                           face=face, As_calc=As_calc, As_min=As_min,
                           As_nec=As_nec, As_fornecida=As_f_, x_d=fl['x_d'], x_d_lim=fl['x_d_lim'],
                           dominio=fl['dominio'], ok_xd=fl['ok'], VRd1=max(cort['VRd1'], _TOL), k=cort['k'],
                           rho1=cort['rho1'], tau_rd=cort['tau_rd'],
                           M_freq=Mf, sigma_s=fis['sigma_s'] if fis else 0.,
                           wk=fis['wk'] if fis else 0., wk_fct=fis['wk_fct'] if fis else 0.,
                           wk_rho=fis['wk_rho'] if fis else 0., fissuracao=fis))
            if Nd > 0.:
                am[-1]['Nd'] = Nd
            if n_balanco is not None:
                am[-1]['fase'] = 'balanço' if i_am < n_balanco else 'apoiada'
    # item 8.50: apoio baixo: a flexão da face livre está nas amostras, mas a ancoragem na base e o nó consideram só a face do aterro
    if any(abs(a['y'] - sec['base_height']) < 1e-6 and a['Md'] < -_TOL for a in am):
        avisos.append(AVISO_ENGASTE_INVERTIDO)
    if nt_elu > 0.:
        avisos.append(AVISO_TRACAO_NO_TOPO)

    # ---- flexão: todas as amostras (D-34 item 10), por face
    for face, nome, bar, As_forn in (('aterro', 'Flexão — face do aterro', bar_s, As_s),
                                     ('livre', 'Flexão — face livre', bar_f, As_f)):
        sel = [a for a in am if a['face'] == face and (face == 'aterro' or a['Md'] < -_TOL or a.get('Nd'))]
        if not sel:
            continue

        def razao(a):
            return math.inf if a['As_nec'] is None else a['As_nec'] / As_forn
        crit = max(sel, key=lambda a: (razao(a), a['Md']))
        ok_xd = all(a['ok_xd'] for a in sel)
        ok = ok_xd and all(a['As_nec'] is not None and a['As_nec'] <= As_forn + 1e-12 for a in sel)
        mem = [f"Fuste, {len(sel)} seções de y = {_n(sel[0]['y'])} a {_n(sel[-1]['y'])} m "
               '(todas verificadas — D-34 item 10)',
               f"Seção crítica y = {_n(crit['y'])} m: t = {_n(crit['t'] * 100, 1)} cm, "
               f"d = {_n(crit['d'] * 100, 2)} cm, γn = {_n(crit['gamma_n'])}, "
               f"Md = {_n(_U.vt(abs(crit['Md']), 'momento_m'), _U.ct(2))} {_U.ut('momento_m')}"]
        if crit.get('Nd'):
            mem.append(f"Tração das peças no topo Nd = {_n(_U.vt(crit['Nd'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}: flexotração, "
                       'Msd = Md − Nd·(d − t/2), As = As(Msd) + Nd/fyd; com a resultante entre as duas armaduras, a '
                       'parcela da face pela alavanca (D-2720)')
        if crit['As_calc'] is None:
            mem.append('Md acima do momento máximo do bloco comprimido: seção insuficiente '
                       '(aumentar a espessura)')
        else:
            mem.append(f"x/d = {_n(crit['x_d'], 3)} (limite {_n(crit['x_d_lim'])}, domínio "
                       f"{crit['dominio']}); As {'' if crit.get('Nd') else '= Md/(fyd·(d − λx/2)) '}= "
                       f"{_cm2(crit['As_calc'])} cm²/m")
            mem.append(f"As,mín = ρmín·b·t = {_n(rho * 100, 3)} %·100·{_n(crit['t'] * 100, 1)} = "
                       f"{_cm2(crit['As_min'])} cm²/m; As,nec = {_cm2(crit['As_nec'])} cm²/m")
        mem.append(f"As,ef = {_bar_txt(bar)} = {_cm2(As_forn)} cm²/m")
        if not ok_xd:
            mem.append('x/d acima do limite em alguma seção (14.6.4.3): muros não usam armadura '
                       'dupla — aumentar a espessura')
        As_nec_c = crit['As_nec']
        checks.append(_check(
            'fuste', nome, _estado(ok), As_nec_c, As_forn,
            (f"As,nec = {_cm2(As_nec_c)} cm²/m em y = {_n(crit['y'])} m ≤? As,ef = "
             f"{_cm2(As_forn)} cm²/m" if As_nec_c is not None else
             f"Seção insuficiente em y = {_n(crit['y'])} m"),
            FONTE_FLEXAO, mem, y=crit['y'], Md=abs(crit['Md']), d=crit['d'],
            As_calc=crit['As_calc'], As_min=crit['As_min'], As_nec=As_nec_c,
            As_fornecida=As_forn, x_d=crit['x_d'],
            sugestao=(None if ok or As_nec_c is None else
                      sugestao(max(a['As_nec'] for a in sel if a['As_nec'] is not None),
                               min(a['t'] for a in sel)))))

    # ---- cortante (todas as amostras)
    crit = max(am, key=lambda a: a['Vd'] / a['VRd1'])
    ok = all(a['Vd'] <= a['VRd1'] + 1e-9 for a in am)
    mem = [f"Seção crítica y = {_n(crit['y'])} m: VSd = γn·V = {_n(_U.vt(crit['Vd'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} "
           '(cortante na face, sem redução — D-34)',
           f"τRd = 0,25·fctd = {_n(crit['tau_rd'] / 1000, 4)} MPa; k = |1,6 − d| = "
           f"{_n(crit['k'], 3)}; ρ1 = {_n(crit['rho1'], 5)}",
           f"VRd1 = {'[' if crit.get('Nd') else ''}τRd·k·(1,2 + 40ρ1){' − 0,15·Nd/t]' if crit.get('Nd') else ''}·b·d = {_n(_U.vt(crit['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}"]
    if not ok:
        mem.append('VSd > VRd1: muros não levam estribos (D-35) — aumentar a espessura ou a '
                   'armadura longitudinal')
    checks.append(_check('fuste', 'Cortante sem armadura transversal', _estado(ok), crit['Vd'],
                         crit['VRd1'], f"VSd = {_nt(crit['Vd'], 'forca_m')} ≤? VRd1 = {_n(_U.vt(crit['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} "
                         f"(y = {_n(crit['y'])} m)", FONTE_CORTANTE, mem, y=crit['y'],
                         Vd=crit['Vd'], VRd1=crit['VRd1']))

    # ---- fissuração (todas as amostras, combinação frequente)
    fis = [a for a in am if a['fissuracao'] is not None]
    if fis:
        crit = max(fis, key=lambda a: a['wk'])
        ok = all(a['wk'] <= wk_lim + 1e-9 for a in fis)
        fc = crit['fissuracao']
        t17 = fc['tabela_17_2']
        mem = [f"Combinação frequente (Tab. 13.4; ψ1 = {_n(segment['criteria']['psi1'])}); "
               f"seção crítica y = {_n(crit['y'])} m: M = {_n(_U.vt(fc['M_freq'], 'momento_m'), _U.ct(2))} {_U.ut('momento_m')}"
               + (f", N = {_n(_U.vt(fc['N_freq'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} (tração), face "
                  f"{'do aterro' if crit['face'] == 'aterro' else 'livre'}" if fc['N_freq'] > 0. else ''),
               (f"Estádio II (αe = 15) à flexotração (D-2720): σs = {_n(fc['sigma_s'] / 1000, 1)} MPa"
                if fc['N_freq'] > 0. else
                f"Estádio II (αe = 15): x = {_n(fc['x_II'] * 100, 2)} cm; σs = {_n(fc['sigma_s'] / 1000, 1)} MPa"),
               f"Acri = {_n(fc['Acri'] * 1e4, 1)} cm²; ρr = {_n(fc['rho_r'], 5)}; η1 = "
               f"{_n(eta1(fyk))}; fctm = {_n(fctm(fck), 3)} MPa",
               f"wk = mín({_n(fc['wk_fct'], 3)}; {_n(fc['wk_rho'], 3)}) = {_n(fc['wk'], 3)} mm "
               f"(limite {_n(wk_lim, 1)} mm, CAA {m['exposure_class']})",
               _txt_t17(t17, bar_s if crit['face'] == 'aterro' else bar_f)]
        checks.append(_check('fuste', 'Fissuração (ELS-W)', _estado(ok), crit['wk'], wk_lim,
                             f"wk = {_n(crit['wk'], 3)} ≤? {_n(wk_lim, 1)} mm (y = "
                             f"{_n(crit['y'])} m)", FONTE_FISS, mem, y=crit['y'],
                             sigma_s=fc['sigma_s'], tabela_17_2=t17))

    # ---- detalhamento: Ø ≤ h/8, s ≤ min(2h; 20 cm), As ≤ 4 % Ac (na seção mais fina)
    t_min = min(sec['t_top'], sec['t_base'])
    checks.append(_detalhamento('fuste', bar_s, t_min, As_s + As_f, 'face do aterro'))

    # ---- face livre: armadura construtiva (D-35)
    req = max(AS_MIN_SECUNDARIA, RHO_SECUNDARIA * rho * sec['t_base'])
    smax = min(S_MAX_PRINCIPAL, 2. * t_min)
    okf = As_f >= req - 1e-12 and bar_f['spacing'] <= smax + 1e-9 \
        and bar_f['diameter'] <= t_min * 1000. / 8. + 1e-9
    checks.append(_check(
        'fuste', 'Face livre (armadura construtiva)', _estado(okf), req, As_f,
        f"As,ef = {_cm2(As_f)} ≥? {_cm2(req)} cm²/m; s = {_n(bar_f['spacing'] * 100, 1)} ≤? "
        f"{_n(smax * 100, 1)} cm", FONTE_LIVRE,
        [f"Face livre comprimida pelo empuxo: armadura construtiva (D-35) = máx(0,9 cm²/m; "
         f"0,5·ρmín·b·t_base = {_cm2(RHO_SECUNDARIA * rho * sec['t_base'])} cm²/m) = "
         f"{_cm2(req)} cm²/m",
         f"As,ef = {_bar_txt(bar_f)} = {_cm2(As_f)} cm²/m"],
        As_nec=req, As_fornecida=As_f))

    # ---- distribuição (horizontal) no fuste
    checks.append(_distribuicao('fuste', r['distribution'], As_s, sec['t_base'], rho))
    return dict(amostras=am, As_fornecida=As_s, As_face_livre=As_f, rho_min=rho, wk_limite=wk_lim)


def _txt_t17(t17, bar):
    if t17['phi_max'] is None:
        return 'Tab. 17.2 (informativa): σs > 400 MPa, fora da tabela'
    s = '—' if t17['s_max'] is None else f"{_n(t17['s_max'] * 100, 0)} cm"
    return (f"Tab. 17.2 (informativa, linha σs = {_n(t17['sigma_tab'], 0)} MPa): Ømáx = "
            f"{_n(t17['phi_max'], 1)} mm, smáx = {s} — {_bar_txt(bar)} "
            f"{'atende' if t17['atende'] else 'não atende'}")


def _detalhamento(elemento, bar, h, As_total, face):
    """20.1 (Ø ≤ h/8; s ≤ 2h e ≤ 20 cm) e 17.3.5.2.4 (As + As' ≤ 4 % Ac) para b = 1 m."""
    smax = min(S_MAX_PRINCIPAL, 2. * h)
    phimax = h * 1000. / 8.
    problemas = []
    if bar['diameter'] > phimax + 1e-9:
        problemas.append(f"Ø{_n(bar['diameter'], 1)} > h/8 = {_n(phimax, 1)} mm")
    if bar['spacing'] > smax + 1e-9:
        problemas.append(f"s = {_n(bar['spacing'] * 100, 1)} cm > mín(2h; 20 cm) = "
                         f"{_n(smax * 100, 1)} cm")
    if As_total > AS_MAX_RAZAO * h + 1e-12:
        problemas.append(f"As + As' = {_cm2(As_total)} > 4 % Ac = {_cm2(AS_MAX_RAZAO * h)} cm²/m")
    det = '; '.join(problemas) if problemas else (
        f"{_bar_txt(bar)} ({face}): Ø ≤ h/8 = {_n(phimax, 1)} mm; s ≤ {_n(smax * 100, 1)} cm; "
        f"As + As' = {_cm2(As_total)} ≤ 4 % Ac = {_cm2(AS_MAX_RAZAO * h)} cm²/m")
    return _check(elemento, 'Detalhamento (Ø, espaçamento, As máx.)', _estado(not problemas),
                  None, None, det, FONTE_DET, [det], h=h)


def _distribuicao(elemento, bar, As_principal, h, rho):
    """Tab. 19.1 (secundária ≥ 20 % da principal, ≥ 0,9 cm²/m, ρs ≥ 0,5·ρmín sobre b·h) e 20.1
    (s ≤ 33 cm), por face (uma camada de distribuição por face com armadura principal — D-35)."""
    As_d = _as(bar)
    partes = (RAZAO_SECUNDARIA * As_principal, AS_MIN_SECUNDARIA, RHO_SECUNDARIA * rho * h)
    req = max(partes)
    ok = As_d >= req - 1e-12 and bar['spacing'] <= S_MAX_SECUNDARIA + 1e-9
    mem = [f"As,dist ≥ máx(20 %·{_cm2(As_principal)}; 0,9; 0,5·ρmín·b·h = "
           f"{_cm2(partes[2])}) = {_cm2(req)} cm²/m (por face — D-35)",
           f"As,ef = {_bar_txt(bar)} = {_cm2(As_d)} cm²/m; s ≤ 33 cm"]
    return _check(elemento, 'Armadura de distribuição', _estado(ok), req, As_d,
                  f"As,dist = {_cm2(As_d)} ≥? {_cm2(req)} cm²/m; s = "
                  f"{_n(bar['spacing'] * 100, 1)} ≤? 33 cm", FONTE_DIST, mem, As_nec=req,
                  As_fornecida=As_d)


# ============================================================================= base
_FACES_BASE = dict(inferior=('base_bottom', 'M_max', 1.), superior=('base_top', 'M_min', -1.))


def _console_base(segment, es, nome, checks, avisos, tirante=None):
    """Ponta ou talão (consoles nas faces do fuste; na fundação em estacas, o bloco com as
    reações das estacas — murocalc/bloco_estacas.py). `tirante` (bloco RÍGIDO com estaca neste
    console, `bloco_estacas.tirantes`): a face inferior é o tirante do modelo de biela e tirante,
    As = Rst/fyd ≥ As,mín, e a cortante sem estribos não se verifica (ruína por compressão das
    bielas, NBR 6118:2026, 22.7.2.1 — verificada no elemento 'bloco'). Em estacas (item 6.3b,
    D-57), o As,ef desta verificação é o da malha `base_bottom`/`base_top` por metro; o
    detalhamento (`murocalc.detalhamento`) concentra parte dela em feixes sobre as estacas e
    mantém o restante entre as faixas (NBR 6118:2026, 22.7.4), sem diminuir a armadura total."""
    m, r, sec = segment['materials'], segment['reinforcement'], segment['section']
    fck, fyk, gc, gs = m['fck'], m['fyk'], m['gamma_c'], m['gamma_s']
    rho = rho_min(fck, fyk, gc, gs)
    hb = sec['base_height']
    gn = gamma_n_balanco(hb)
    chave = 'talao' if nome == 'talão' else 'ponta'
    elu = es['base']['combinacoes']['ELU'][chave]
    frq = es['base']['combinacoes']['FREQUENTE'][chave]
    if elu is None:
        return None
    dd = dict(inferior=es['base']['d_ponta'], superior=es['base']['d_talao'])
    out = dict(gamma_n=gn, faces={})
    wk_lim = WK_LIMITE[m['exposure_class']]
    for face, (pos, campo, sinal) in _FACES_BASE.items():
        Mk = sinal * elu[campo]
        tir = tirante if face == 'inferior' else None
        if Mk <= _TOL and (tir is None or tir['Rst'] <= _TOL):
            continue                       # face sem tração em nenhuma combinação de ELU
        bar, d = r[pos], dd[face]
        As_forn = _as(bar)
        As_min = rho * hb
        if tir is not None:
            # bloco rígido: tirante Rst = M_S/(0,85d), As = Rst/fyd (D-55; bloco_estacas)
            Md = gn * tir['M_S']
            As_t = gn * tir['As']
            As_nec = max(As_t, As_min)
            ok = As_nec <= As_forn + 1e-12
            mem = [f"{nome.capitalize()}, face inferior — tirante do bloco rígido (biela e "
                   f"tirante): M_S = {_n(_U.vt(tir['M_S'], 'momento_m'), _U.ct(2))} {_U.ut('momento_m')} na seção do nó (x = "
                   f"{_n(tir['x_no'], 3)} m, centro da metade do fuste), envoltória ELU",
                   f"z = 0,85·d = {_n(tir['z'] * 100, 2)} cm (d = {_n(d * 100, 2)} cm); Rst = "
                   f"γn·M_S/z = {_n(_U.vt(gn * tir['Rst'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}; As = Rst/fyd = {_cm2(As_t)} cm²/m",
                   f"As,mín = {_n(rho * 100, 3)} %·100·{_n(hb * 100, 1)} = {_cm2(As_min)} cm²/m; "
                   f"As,nec = {_cm2(As_nec)} cm²/m",
                   f"As,ef = {_bar_txt(bar)} = {_cm2(As_forn)} cm²/m"]
            checks.append(_check(
                nome, 'Tirante — face inferior (bloco rígido)', _estado(ok), As_nec, As_forn,
                f"As,nec = {_cm2(As_nec)} ≤? As,ef = {_cm2(As_forn)} cm²/m",
                'NBR 6118:2026, 22.7.2.1, 22.3.1 e 17.3.5.2.1; Montoya/EHE-08 (z = 0,85d); D-55',
                mem, Md=Md, d=d, As_calc=As_t, As_min=As_min, As_nec=As_nec,
                As_fornecida=As_forn, x_d=None, Rst=gn * tir['Rst'],
                sugestao=None if ok else sugestao(As_nec, hb)))
            f = dict(Md=Md, d=d, As_calc=As_t, As_min=As_min, As_nec=As_nec,
                     As_fornecida=As_forn, x_d=None, tirante=True)
            Mf = sinal * frq[campo] if frq else 0.
            if Mf > _TOL:
                fc = _fissuracao(Mf, 1., d, hb, bar, m)
                okw = fc['wk'] <= wk_lim + 1e-9
                checks.append(_check(nome, f'Fissuração (ELS-W) — face {face}', _estado(okw),
                                     fc['wk'], wk_lim, f"wk = {_n(fc['wk'], 3)} ≤? "
                                     f"{_n(wk_lim, 1)} mm", FONTE_FISS,
                                     [f"Combinação frequente: M = {_n(_U.vt(Mf, 'momento_m'), _U.ct(2))} {_U.ut('momento_m')} (face {face})",
                                      f"Estádio II (αe = 15): σs = "
                                      f"{_n(fc['sigma_s'] / 1000, 1)} MPa; wk = mín("
                                      f"{_n(fc['wk_fct'], 3)}; {_n(fc['wk_rho'], 3)}) = "
                                      f"{_n(fc['wk'], 3)} mm (limite {_n(wk_lim, 1)} mm)",
                                      _txt_t17(fc['tabela_17_2'], bar)],
                                     sigma_s=fc['sigma_s'], tabela_17_2=fc['tabela_17_2']))
                f['fissuracao'] = fc
            out['faces'][face] = f
            continue
        Md = gn * Mk
        fl = flexao_simples(Md, 1., d, fck, fyk, gc, gs)
        As_nec = None if fl['As'] is None else max(fl['As'], As_min)
        ok = fl['ok'] and As_nec is not None and As_nec <= As_forn + 1e-12
        onde = ('envoltória ELU nas seções do bloco, com as reações das estacas — D-55'
                if not es['base'].get('direta', True) else
                'envoltória ELU na face do fuste — D-34')
        mem = [f"{nome.capitalize()}, face {face}: Md = γn·M = {_n(gn)}·{_nt(Mk, 'momento_m')} = {_nt(Md, 'momento_m')} "
               f"{_U.ut('momento_m')} ({onde}); d = {_n(d * 100, 2)} cm"]
        if fl['As'] is None:
            mem.append('Md acima do momento máximo do bloco comprimido: seção insuficiente')
        else:
            mem += [f"x/d = {_n(fl['x_d'], 3)} (limite {_n(fl['x_d_lim'])}, domínio "
                    f"{fl['dominio']}); As = {_cm2(fl['As'])} cm²/m",
                    f"As,mín = {_n(rho * 100, 3)} %·100·{_n(hb * 100, 1)} = {_cm2(As_min)} cm²/m; "
                    f"As,nec = {_cm2(As_nec)} cm²/m"]
        mem.append(f"As,ef = {_bar_txt(bar)} = {_cm2(As_forn)} cm²/m")
        checks.append(_check(
            nome, f'Flexão — face {face}', _estado(ok), As_nec, As_forn,
            (f"As,nec = {_cm2(As_nec)} ≤? As,ef = {_cm2(As_forn)} cm²/m" if As_nec is not None
             else 'Seção insuficiente'), FONTE_FLEXAO, mem, Md=Md, d=d, As_calc=fl['As'],
            As_min=As_min, As_nec=As_nec, As_fornecida=As_forn, x_d=fl['x_d'],
            sugestao=None if ok or As_nec is None else sugestao(As_nec, hb)))
        f = dict(Md=Md, d=d, As_calc=fl['As'], As_min=As_min, As_nec=As_nec,
                 As_fornecida=As_forn, x_d=fl['x_d'])
        # fissuração (combinação frequente) na mesma face
        Mf = sinal * frq[campo] if frq else 0.
        if Mf > _TOL:
            fc = _fissuracao(Mf, 1., d, hb, bar, m)
            okw = fc['wk'] <= wk_lim + 1e-9
            mem = [f"Combinação frequente: M = {_n(_U.vt(Mf, 'momento_m'), _U.ct(2))} {_U.ut('momento_m')} (face {face})",
                   f"Estádio II (αe = 15): x = {_n(fc['x_II'] * 100, 2)} cm; σs = "
                   f"{_n(fc['sigma_s'] / 1000, 1)} MPa; Acri = {_n(fc['Acri'] * 1e4, 1)} cm²; "
                   f"ρr = {_n(fc['rho_r'], 5)}",
                   f"wk = mín({_n(fc['wk_fct'], 3)}; {_n(fc['wk_rho'], 3)}) = "
                   f"{_n(fc['wk'], 3)} mm (limite {_n(wk_lim, 1)} mm, CAA "
                   f"{m['exposure_class']})", _txt_t17(fc['tabela_17_2'], bar)]
            checks.append(_check(nome, f'Fissuração (ELS-W) — face {face}', _estado(okw),
                                 fc['wk'], wk_lim, f"wk = {_n(fc['wk'], 3)} ≤? "
                                 f"{_n(wk_lim, 1)} mm", FONTE_FISS, mem,
                                 sigma_s=fc['sigma_s'], tabela_17_2=fc['tabela_17_2']))
            f['fissuracao'] = fc
        out['faces'][face] = f
    if tirante is not None:
        out.update(Vd=gn * abs(elu['V']), VRd1=None)
        return out                         # bloco rígido: bielas no elemento 'bloco' (22.7.2.1)
    # cortante: ρ1 da MENOR armadura das duas faces (D-35, a favor da segurança)
    Vd = gn * abs(elu['V'])
    As1 = min(_as(r['base_top']), _as(r['base_bottom']))
    d = min(dd.values())
    c = vrd1_laje(d, As1, fck, gc)
    ok = Vd <= c['VRd1'] + 1e-9
    mem = [f"VSd = γn·|V| = {_n(_U.vt(Vd, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} (envoltória ELU na face do fuste, sem redução — D-34)",
           f"τRd = {_n(c['tau_rd'] / 1000, 4)} MPa; k = {_n(c['k'], 3)}; ρ1 = {_n(c['rho1'], 5)} "
           '(menor armadura das duas faces, menor d — D-35)',
           f"VRd1 = {_n(_U.vt(c['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}"]
    if not ok:
        mem.append('VSd > VRd1: a base não leva estribos (D-35) — aumentar h')
    checks.append(_check(nome, 'Cortante sem armadura transversal', _estado(ok), Vd, c['VRd1'],
                         f"VSd = {_nt(Vd, 'forca_m')} ≤? VRd1 = {_n(_U.vt(c['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}", FONTE_CORTANTE, mem,
                         Vd=Vd, VRd1=c['VRd1']))
    out.update(Vd=Vd, VRd1=c['VRd1'])
    return out


def _sem_estaca(novos, nome, pendencias):
    """Console do bloco sobre estacas SEM linha de estacas sob ele (item 6.3b, D-57 item 8): o
    modelo do bloco (D-55) carrega o balanço só pelas ações e pelas reações das estacas que caem
    nele, com a reação do solo sob a base desprezada (D-53) e sem o tirante/feixe que concentra
    a armadura sobre as estacas (NBR 6118:2026, 22.7.4). Os números ficam (hipótese
    conservadora: malha contínua `base_bottom`/`base_top`), mas o que "Atende" passa a "Não
    verificado" com o motivo; "Não atende" continua "Não atende"."""
    motivo = (f'{nome.capitalize()} sem linha de estacas sob ele: o balanço não tem o apoio do '
              'tirante/biela do bloco sobre estacas (22.7.4) e a reação do solo sob a base é '
              'desprezada (D-53, D-55) — armadura da malha contínua mantida, resultado a '
              'conferir pelo engenheiro (D-57)')
    mudou = False
    for c in novos:
        if c['estado'] == ATENDE:
            c['estado'] = NAO_VERIFICADO
            c['memoria'] = list(c['memoria']) + [motivo]
            c['detalhe'] = f"{c['detalhe']} — não verificado: {nome} sem estaca sob ele"
            mudou = True
    if mudou:
        pendencias.append(f"{nome.capitalize()} sem linha de estacas sob ele: flexão/cortante do "
                          'balanço não verificadas pelo modelo do bloco sobre estacas (D-57).')


# ============================================================================= dente
def _dente(segment, checks, pendencias):
    sec, so, m, r = (segment[k] for k in ('section', 'soil', 'materials', 'reinforcement'))
    key = sec.get('key') or {}
    if not key.get('enabled'):
        return None
    fck, fyk, gc, gs = m['fck'], m['fyk'], m['gamma_c'], m['gamma_s']
    hd, w = key['height'], key['width']
    h_f = so.get('h_front') or 0.
    sf = _S.solo_fundacao(segment)
    g, phi, c = sf['gamma_front'], sf['phi_front'], sf['c']
    # passivo PLENO (sem FS) na face do dente, com o solo à frente acima da base como sobrecarga
    # e a coesão do solo de fundação: limite superior da pressão que o solo pode aplicar (D-35)
    pas = _S.empuxo_passivo(g, phi, hd, c=c, q=g * h_f, coesao=True)
    Pp = pas['Pp']
    Mp = Pp * (hd - pas['y'])                      # em torno do engaste (face inferior da base)
    # equilíbrio: força no dente ≤ ΣEh do deslizamento (atrito >= 0)
    Eh = _E.empuxo_trecho(segment, prolongamento=hd)['total']['Eh']
    f = min(1., Eh / Pp) if Pp > 0 else 0.
    Hk, Mk = Pp * f, Mp * f
    gam = max(segment['criteria']['gamma_earth'], segment['criteria']['gamma_q'],
              segment['criteria']['gamma_water'])
    gn = gamma_n_balanco(w)
    Hd, Md = gn * gam * Hk, gn * gam * Mk
    bar_dente = r.get('key')                       # armadura do dente informada (D-41, item 5.1)
    phi_b = bar_dente['diameter'] if bar_dente else r['base_bottom']['diameter']
    # item 8.77: estribo fechado no cobrimento, distribuição por dentro
    d = w - m['cover_soil'] - (0. if _AR.principal_por_fora(segment) else r['distribution']['diameter'] / 1000.) - phi_b / 2000.
    fl = flexao_simples(Md, 1., d, fck, fyk, gc, gs)
    rho = rho_min(fck, fyk, gc, gs)
    As_min = rho * w
    As_nec = None if fl['As'] is None else max(fl['As'], As_min)
    cort = vrd1_laje(d, As_nec or As_min, fck, gc)
    mem = [f"Passivo pleno na face do dente (Rankine, Kp = {_n(pas['Kp'], 3)}; solo à frente "
           f"γ = {_nt(g, 'peso_especifico', 1)}, φ' = {_n(phi, 1)}°, c' = {_nt(c, 'pressao', 1)}; sobrecarga γ·h_f = "
           f"{_n(_U.vt(g * h_f, 'pressao'), 2)} {_U.ut('pressao')}): Pp = {_n(_U.vt(Pp, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}, M = {_n(_U.vt(Mp, 'momento_m'), _U.ct(3))} {_U.ut('momento_m')}",
           f"ΣEh do deslizamento (ativo até o fundo do dente) = {_n(_U.vt(Eh, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}; força no dente "
           f"H = mín(Pp; ΣEh) = {_n(_U.vt(Hk, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} (D-35)",
           f"γ = {_n(gam)} (maior das ações horizontais); γn = {_n(gn)}: Hd = {_n(_U.vt(Hd, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}, "
           f"Md = {_n(_U.vt(Md, 'momento_m'), _U.ct(3))} {_U.ut('momento_m')}",
           f"d = {_n(d * 100, 2)} cm (Ø{_n(phi_b, 1)} "
           f"{'do dente' if bar_dente else 'da base inferior adotado'}, "
           f"{'estribo no cobrimento, distribuição por dentro — item 8.77' if _AR.principal_por_fora(segment) else 'distribuição por fora'})"]
    if fl['As'] is None:
        mem.append('Md acima do momento máximo do bloco comprimido: dente insuficiente')
        estado = NAO_ATENDE
    else:
        mem.append(f"x/d = {_n(fl['x_d'], 3)}; As = {_cm2(fl['As'])} cm²/m; As,mín = "
                   f"{_cm2(As_min)} cm²/m → As,nec = {_cm2(As_nec)} cm²/m na face voltada para "
                   'a ponta (tracionada pelo passivo)')
        if bar_dente:
            As_forn = _as(bar_dente)
            ok_d = fl['ok'] and As_nec <= As_forn + 1e-12
            mem.append(f"As,ef = {_bar_txt(bar_dente)} = {_cm2(As_forn)} cm²/m (armadura do dente, "
                       'D-41)')
            estado = _estado(ok_d)
        else:
            mem.append('Armadura do dente não informada (reinforcement.key): As,nec informada — '
                       'a detalhar (item 5.1, D-41)')
            estado = NAO_VERIFICADO if fl['ok'] else NAO_ATENDE
    As_forn_d = _as(bar_dente) if bar_dente else None
    checks.append(_check('dente', 'Flexão do dente', estado, As_nec, As_forn_d,
                         ((f"As,nec = {_cm2(As_nec)} ≤? As,ef = {_cm2(As_forn_d)} cm²/m"
                           if bar_dente else
                           f"As,nec = {_cm2(As_nec)} cm²/m (armadura do dente a detalhar)")
                          if As_nec is not None else 'Dente insuficiente'),
                         FONTE_DENTE, mem, Md=Md, d=d, As_calc=fl['As'], As_min=As_min,
                         As_nec=As_nec, As_fornecida=As_forn_d, x_d=fl['x_d'],
                         sugestao=None if As_nec is None else sugestao(As_nec, w)))
    ok = Hd <= cort['VRd1'] + 1e-9
    checks.append(_check('dente', 'Cortante sem armadura transversal', _estado(ok), Hd,
                         cort['VRd1'], f"VSd = {_nt(Hd, 'forca_m')} ≤? VRd1 = {_n(_U.vt(cort['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}",
                         FONTE_CORTANTE,
                         [f"VSd = Hd = {_n(_U.vt(Hd, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}; ρ1 com As,nec = {_n(cort['rho1'], 5)}; "
                          f"k = {_n(cort['k'], 3)}; VRd1 = {_n(_U.vt(cort['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}"],
                         Vd=Hd, VRd1=cort['VRd1']))
    if not bar_dente:
        pendencias.append(f"Dente: armadura As,nec = {_cm2(As_nec) if As_nec else '—'} cm²/m na "
                          'face voltada para a ponta, ancorada na base — informe a armadura do '
                          'dente (reinforcement.key) para detalhá-la (D-41).')
    return dict(Pp_max=Pp, Mk_passivo=Mp, Eh_deslizamento=Eh, Hk=Hk, Mk=Mk, gamma=gam,
                gamma_n=gn, Hd=Hd, Md=Md, d=d, As_calc=fl['As'], As_min=As_min, As_nec=As_nec,
                x_d=fl['x_d'], VRd1=cort['VRd1'], passivo=pas)


# ============================================================================= trecho
# P.6c9b (Estructo): esforços de fora para todo `dimensionar_trecho` chamado sem `esforcos` dentro do contexto, inclusive
# os da armadura automática (`armadura_auto_muro`) e do pré-dimensionamento, que chamam sem eles: o muro integrado
# escolhe e verifica a armadura com os esforços do modelo global. O provedor recebe o trecho (o d muda com o Ø) e
# devolve os esforços no formato de `esforcos.esforcos_trecho`. O ficha (inteiro único por contexto) entra na chave dos
# caches de quem guarda resultados entre chamadas.
import contextlib as _ctx
import contextvars as _cv
import itertools as _it

_PROVEDOR = _cv.ContextVar('estructo_esforcos_externos', default=None)
_FICHAS = _it.count(1)


@_ctx.contextmanager
def esforcos_externos(provedor):
    tok = _PROVEDOR.set((next(_FICHAS), provedor))
    try:
        yield
    finally:
        _PROVEDOR.reset(tok)


def ficha_esforcos() -> int:
    """0 fora de `esforcos_externos`; senão, o ficha do contexto (para a chave dos caches)."""
    p = _PROVEDOR.get()
    return 0 if p is None else p[0]


def dimensionar_trecho(segment, esforcos=None, n=21, subpressao='linear', emenda_fuste=None):
    """Dimensionamento estrutural de um trecho validado (itens 4.6 e 4.7).
    esforcos: de `esforcos.esforcos_trecho(segment, n, subpressao)` (calculado se None).
    emenda_fuste: 'continua' (padrão) ou 'arranque' — ancoragem/emenda do fuste (item 4.7,
    `murocalc.ancoragem`, D-36).
    Devolve {elementos {fuste, ponta, talão, dente, bloco} (None se não existir; bloco só na
    fundação em estacas — murocalc/bloco_estacas.dimensionar_bloco), ancoragem (item 4.7:
    ancoragem fuste→base, arranque, corte de barras e comprimentos das barras), checks
    [{elemento, verificacao, estado, valor, limite, detalhe, fonte, memoria, ... As_nec,
    As_fornecida, sugestao}], estado (pior), avisos, pendencias, hipoteses}."""
    from estructo.fundacoes.muros.motor import ancoragem as _A          # import local: ancoragem importa este módulo
    from estructo.fundacoes.muros.motor.trecho import exigir_muro
    exigir_muro(segment)          # trecho CORTINA: cálculo próprio (Fase 8, item 8.19)
    prov = _PROVEDOR.get()
    es = (esforcos if esforcos is not None else prov[1](segment) if prov is not None
          else _ES.esforcos_trecho(segment, n, subpressao))
    checks, avisos, pendencias = [], list(es.get('avisos', [])), []
    r = segment['reinforcement']
    fu = _fuste(segment, es, checks, avisos)
    anc = _A.ancoragem_trecho(segment, es, emenda_fuste or _A.emenda_padrao(segment))
    checks += anc['checks']
    avisos += anc['avisos']
    pendencias += anc['pendencias']
    elem = dict(fuste=fu, ponta=None, talão=None, dente=None, bloco=None)
    if es['base']['direta']:
        for nome in ('ponta', 'talão'):
            elem[nome] = _console_base(segment, es, nome, checks, avisos)
        ex = [c for c in checks if c['elemento'] in ('ponta', 'talão')]
        # detalhamento e distribuição da base (uma vez)
        hb = segment['section']['base_height']
        As_t, As_b = _as(r['base_top']), _as(r['base_bottom'])
        if ex:
            for pos, face in (('base_top', 'face superior'), ('base_bottom', 'face inferior')):
                c = _detalhamento('base', r[pos], hb, As_t + As_b, face)
                c['verificacao'] += f' — {face}'
                checks.append(c)
        m = segment['materials']
        checks.append(_distribuicao('base', r['distribution'], max(As_t, As_b), hb,
                                    rho_min(m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])))
        elem['dente'] = _dente(segment, checks, pendencias)
    else:
        # bloco corrido sobre as estacas (murocalc/bloco_estacas.py; D-55)
        from estructo.fundacoes.muros.motor import bloco_estacas as _BL     # import local: bloco_estacas importa este
        ba = es['base']
        bl = ba['bloco']
        tir = _BL.tirantes(segment, bl, ba['d_ponta']) if ba['rigido'] else {}
        for nome, chave in (('ponta', 'ponta'), ('talão', 'talao')):
            n0 = len(checks)
            elem[nome] = _console_base(segment, es, nome, checks, avisos, tir.get(chave))
            cb = bl['consoles'].get(chave)
            if elem[nome] is not None and cb is not None and not cb['linhas']:
                # D-57 item 8: console sem linha de estacas sob ele
                elem[nome]['sem_estaca'] = True
                _sem_estaca(checks[n0:], nome, pendencias)
        hb = segment['section']['base_height']
        As_t, As_b = _as(r['base_top']), _as(r['base_bottom'])
        if any(c['elemento'] in ('ponta', 'talão') for c in checks):
            for pos, face in (('base_top', 'face superior'), ('base_bottom', 'face inferior')):
                c = _detalhamento('base', r[pos], hb, As_t + As_b, face)
                c['verificacao'] += f' — {face}'
                checks.append(c)
        m = segment['materials']
        checks.append(_distribuicao('base', r['distribution'], max(As_t, As_b), hb,
                                    rho_min(m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])))
        elem['bloco'] = _BL.dimensionar_bloco(segment, bl, ba['d_ponta'], ba['d_talao'], checks,
                                              avisos, pendencias)
    if (segment['section'].get('contrafortes') or {}).get('enabled'):
        # item 8.51: haste e talão são lajes entre os contrafortes; o balanço vertical da haste e o console do talão, e as ancoragens dele, saem
        from estructo.fundacoes.cortinas.motor import contrafortes as _CF   # só a cortina os tem (M1, 10/12/2026)
        checks[:] = [c for c in checks if c['elemento'] not in ('fuste', 'talão') and not str(c['elemento']).startswith('ancoragem')]
        elem['contrafortes'] = _CF.verificar(segment, checks, avisos)
        pendencias.append('Contrafortes: limite de esbeltez a confirmar (D-176). ' + ('Com estacas, o bloco segue sem a carga concentrada de cada contraforte: não usar para execução.' if elem['bloco'] is not None else 'Estribos e suspensão na tabela de aço e no IFC, ainda sem desenho na vista 3D.'))
        if not es['base']['direta']:
            avisos.append('Contrafortes com estacas: o bloco segue como viga contínua com carga distribuída, sem a carga concentrada de cada contraforte.')
    hip = ['Faixa de b = 1 m; seção crítica e esforços do item 4.5 (D-34); fuste verificado em '
           'todas as seções amostradas (D-34 item 10)',
           'Flexão simples com diagrama retangular e ηc (NBR 6118:2026, 17.2.2), x/d ≤ 0,45/0,35 '
           '(14.6.4.3); sem armadura dupla',
           'ρmín da Tab. 17.3 (balanço: sempre, 17.3.5.2.1) sobre b·h da seção; secundária e '
           'face livre pela Tab. 19.1 por face (D-35)',
           'Cortante: laje sem estribos (19.4.1), k = 1,6 − d (armadura principal ancorada no '
           'engaste), σcp = 0; base com a menor armadura das faces (D-35)',
           'Fissuração: combinação frequente (Tab. 13.4), estádio II com αe = 15, Acri a 7,5Ø '
           'limitada a h (17.3.3.2); Tab. 17.2 informativa (D-35)',
           'γn da Tab. 13.2 nas seções com h < 19 cm (lajes em balanço)']
    if elem.get('contrafortes'):
        hip += ['Contrafortes: haste como placa engastada nos contrafortes e na base, livre no topo (Domingues, 1997; elementos finitos, conferidos com os coeficientes de Pinheiro e de Moliterno), no painel interno e no balanço de L/2 da extremidade, com a ponta livre, sem tabela publicada que confira este; cortante da haste em faixa, V 0,6·p·L; L entre eixos (decisão do engenheiro, D-176)',
                ('Talão: laje isostática entre a haste e a viga de ancoragem (o dente no fim do talão), com o balanço da ponta e a reação do terreno; cada grupo com o fator favorável ou desfavorável e a reação recalculada; viga contínua nos contrafortes, com balanço de L/2 nas pontas; flexão horizontal da viga pelo empuxo passivo não verificada (Moliterno, 1980, IV.5.2.3.3 e IV.5.2.3.4; D-176)' if elem['contrafortes']['talao_modelo'] == 'laje' else 'Talão em faixa, sem viga de ancoragem: M no apoio p·L²/8, M no vão p·L²/16, sem a reação do terreno (D-176)'),
                'Contraforte: viga em balanço engastada na base, seção T com a haste como mesa; inclinado, com Fs = Md/(z·cos θ) e cortante reduzido por Fs·sen θ; estribos somam o cortante e a suspensão da haste; talão ou viga de ancoragem suspensos por tirantes verticais (D-176)']
    if elem['bloco'] is not None:
        hip += es['base'].get('hipoteses', [])
        hip.append('Bloco rígido: biela e tirante (Blévot; Montoya/EHE-08, z = 0,85d), bielas '
                   'contra fcd1/fcd3 da NBR 6118:2026, 22.3.2, sem verificação da cortante '
                   '(22.7.2.1); face superior à flexão simples'
                   if elem['bloco']['classificacao']['rigido'] else
                   'Bloco flexível: flexão e cortante de viga (19.4.1) e punção das estacas '
                   '(19.5; NBR 6118:2026, 22.7.2.2)')
        hip.append('Direção longitudinal: viga contínua sobre as estacas de cada linha, M = '
                   'q·s²/8 e V = 0,625·q·s, faixa de influência da linha, rigidez do fuste '
                   'desprezada (D-55)')
    if elem['dente'] is not None:
        hip.append('Dente: console sob mín(passivo pleno; ΣEh do deslizamento) com o maior γ das '
                   'ações horizontais (D-35)')
    hip += anc['hipoteses']
    return dict(elementos=elem, ancoragem=anc, checks=checks,
                estado=pior_estado(c['estado'] for c in checks), avisos=avisos,
                pendencias=pendencias, hipoteses=hip)
