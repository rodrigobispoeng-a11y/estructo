"""Fissuração (ELS-W) da seção circular da estaca da cortina PERMANENTE (item 8.12; ESPECIFICACAO,
Cálculo da cortina, item 5; D-74, D-94). Cálculo puro, sem Streamlit. Unidades: kN, m, kPa; fck/fyk
em MPa; Ø em mm nas entradas (como no bloco `cortina.armadura`); σs em kPa nos dicts (MPa na
memória); wk em mm.

Só se aplica com `cortina.provisoria` False (D-74); cortina provisória → check "Não aplicável" com
o motivo.

Momento de serviço (D-94 hip. 1, REVISTA pela D-152 — item 8.36, P6 da especificação
MELHORIAS_CORTINAS — e pela D-160, item 8.40b2):
- combinação FREQUENTE (NBR 8681:2003, 5.1.5; NBR 6118:2026, 11.8.3.1 e Tab. 13.4 — ELS-W de
  concreto armado): empuxo de terra e água permanentes com γf = 1; sobrecarga q com ψ1 dos
  Critérios (`criteria['psi1']`, o mesmo do muro, `murocalc.esforcos.fatores_possiveis`);
- pressões refeitas com q → ψ1·q (não são lineares em q — fenda de tração, MEFP, coesão — então
  não se escala Mk);
- M_ser = |M|máx por estaca do equilíbrio com PASSIVO PLENO (Fp = 1), NUNCA do equilíbrio com o
  passivo reduzido /Fp (P6.3; CIRIA C580: o equilíbrio com Fp não é estado real): o equilíbrio-limite
  com Fp = 1 nas cargas da combinação frequente ((b1), dos métodos e cenários calculados), em qualquer
  ficha, como o Mk da opção B (8.40b, D-158; D-160). Só informativos: o (b2) de PÉ FIXO no pé ADOTADO
  do projeto, que cresce com a ficha imposta longa (D-90 hip. 5) e chegava a passar o Mk do ELU, e a
  viga sobre molas nas mesmas cargas. A ficha e os esforços de serviço do item 8.7 refeitos com ψ1·q
  continuam servindo ao deslocamento (D-99) e ao (b1).

Estádio II da seção circular (NBR 6118:2026, 17.3.3.2 — concreto sem tração, comportamento linear,
αe = 15) com barras DISCRETAS (D-94 hip. 2):
- convenção interna (a mesma de `secao_circular`): y para BAIXO a partir da borda mais comprimida,
  centro em y = R = D/2, barra i em θ_i = θ0 + 2πi/n a partir do raio da borda comprimida,
  y_i = R − r_s·cos θ_i;
- linha neutra x pelo equilíbrio N = 0 da seção homogeneizada fissurada = momento estático nulo
  em relação à LN:  A_seg(x)·(x − y_seg) + αe·A_barra·Σ(x − y_i) = 0, com o segmento comprimido de
  altura x (A_seg, centroide y_seg = R − v̄ — fórmulas fechadas de `secao_circular.segmento_
  circular`). dF/dx = A_seg + n·αe·A_barra > 0 → raiz única em (0, D) por bisseção;
- todas as barras com αe (as comprimidas também; sem descontar o concreto deslocado — D-94 hip. 2);
- I_II = I_seg,LN + αe·A_barra·Σ(y_i − x)²; I_seg,LN = I_O − 2·v_LN·A_seg·v̄ + v_LN²·A_seg com
  v_LN = R − x e I_O = momento de inércia do segmento em relação ao diâmetro paralelo à corda,
  I_O = (R⁴/4)·(α − sen 4α/4), α = arccos((R − x)/R) (dedução no teste: ∫ v²·2√(R² − v²) dv com
  v = R·cos t);
- σs = αe·M·(y_máx − x)/I_II na barra mais tracionada (y_máx). Com n ≥ 3 barras igualmente
  espaçadas Σcos θ_i = 0 e Σcos² θ_i = n/2 → x e I_II NÃO dependem da orientação θ0; só y_máx
  depende, e o pior é uma barra no eixo, do lado tracionado (y_máx = R + r_s). Por generalidade
  calculam-se θ0 = 0 e θ0 = π/n e adota-se o maior σs (D-94 hip. 3).

Abertura de fissuras (NBR 6118:2026, 17.3.3.2; `dimensionamento.abertura_fissuras`):
wk = menor de Ø/(12,5η1)·(σs/Es)·(3σs/fctm) e Ø/(12,5η1)·(σs/Es)·(4/ρr + 45), ρr = A_barra/Acri.
Acri da barra mais tracionada (D-94 hip. 4): a região de até 7,5·Ø do eixo da barra (Fig. 17.4),
no círculo tomada como SETOR DE COROA: raios r_in = máx(r_s − 7,5Ø; 0) a r_out = mín(r_s + 7,5Ø;
R) (limitada à face da seção) e abertura angular Δθ = w/r_s com w = mín(15Ø; arco entre eixos
2π·r_s/n) — sem sobrepor as regiões das barras vizinhas; Acri = Δθ·(r_out² − r_in²)/2. Não se
limita à zona tracionada (Acri maior → ρr menor → wk maior: a favor da segurança, como no muro,
D-35). Limite wk pela CAA: NBR 6118:2026, Tab. 13.4 (`dimensionamento.WK_LIMITE`).

Verificação simplificada (NBR 6118:2026, 17.3.3.3, Tab. 17.2; `dimensionamento.tabela_17_2`):
Ømáx e smáx pela σs; s = ARCO entre eixos 2π·r_s/n (a maior medida entre barras vizinhas —
conservador; D-94 hip. 5). Como no muro, a Tab. 17.2 é INFORMATIVA: o estado do check sai de wk.

Domínio da fórmula do wk (item 8.36, P6.1–P6.2; D-152): a 17.3.3.2 supõe a armadura em regime
elástico (σs = Es·εs, estádio II linear). Regras, pela σs do estádio II:
- σs > fyk: a seção PLASTIFICA em serviço; wk NÃO é calculado (fora do domínio) e o check é
  "Não atende — seção plastificada em serviço (σs = X MPa > fyk)" (regra 'plastificada');
- 0,8·fyk < σs ≤ fyk: wk calculado e AVISO de tensão de serviço elevada (regra 'aviso'; o estado
  continua o do wk; o 0,8·fyk é o limite da EN 1992-1-1:2004, 7.2(5), para a combinação
  característica — usado aqui como critério de alerta, D-152);
- σs ≤ 0,8·fyk: só o wk (regra 'wk').
Fases de construção (P6.4; item 8.37, P2): ELS-W só como aviso (`els_w_obrigatorio`); hoje só há
a fase única (final), em que é obrigatório — ponto de extensão.
Sugestão (P6.5): menor As (n × Ø) que dá wk ≤ wk,lim e σs ≤ fyk com M_ser, dentro dos limites da
sugestão do item 8.30 (ρ ≤ ρ_máx da sugestão, Ø ≤ Ø_máx da sugestão, espaçamento livre de
execução — D-139 a D-141) — `sugerir_as_fissuracao`.

Hipóteses e escolhas: docs/DUVIDAS.md D-74, D-94, D-152.
"""
import copy
import math

from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE, NAO_VERIFICADO = EST.ATENDE, EST.NAO_ATENDE, EST.NAO_VERIFICADO
NAO_APLICAVEL = EST.NAO_APLICAVEL
VERIFICACAO = 'Fissuração (ELS-W)'
TOL = 1e-9
ACRI_RAIO = 7.5        # × Ø: NBR 6118:2026, 17.3.3.2, Fig. 17.4 (região de envolvimento)

FONTE_FISS = ('NBR 6118:2026, 17.3.3.2 (wk; estádio II, αe = 15, sem tração no concreto; Acri), '
              'Tab. 13.4 (wk limite pela CAA, combinação frequente), 17.3.3.3/Tab. 17.2 '
              '(informativa); NBR 8681:2003 e NBR 6118:2026, 11.8.3.1 (combinação frequente, ψ1); '
              'seção circular com barras discretas e Acri em setor de coroa (D-94); σs > fyk → '
              'seção plastificada, sem wk, e aviso acima de 0,8·fyk (EN 1992-1-1:2004, 7.2(5), k3) '
              '— D-152')
MOTIVO_PROVISORIA = ('Cortina provisória: ELS-W de fissuração não verificado (D-74 — "provisória" '
                     'desliga só o ELS-W; o ELU continua).')

# item 8.36 (P6; D-152): domínio da fórmula do wk pela σs do estádio II
FATOR_AVISO_SIGMA = 0.8      # × fyk: aviso de σs de serviço elevada (EN 1992-1-1:2004, 7.2(5), k3)
REGRA_WK, REGRA_AVISO, REGRA_PLASTIFICADA = 'wk', 'aviso', 'plastificada'
TEXTO_REGRA = {
    REGRA_WK: 'σs ≤ 0,8·fyk: wk calculado (17.3.3.2)',
    REGRA_AVISO: '0,8·fyk < σs ≤ fyk: wk calculado, com aviso de tensão de serviço elevada',
    REGRA_PLASTIFICADA: 'σs > fyk: seção plastificada em serviço, wk não calculado (fora do domínio '
                        'da 17.3.3.2)',
}
# fases de construção (P6.4; item 8.37, P2): ELS-W só como aviso; a fase final (hoje a única) exige
FASE_FINAL = 'final'
# origem do M de serviço (D-152, D-160)
ORIGEM_LIMITE = 'limite_fp1'
TEXTO_ORIGEM = {ORIGEM_LIMITE: 'equilíbrio-limite com passivo pleno (Fp = 1) (D-152)'}


def els_w_obrigatorio(fase=None):
    """P6.4 (D-152): o ELS-W reprova só na fase final (None = fase única de hoje = final); nas fases
    de construção (item 8.37) o resultado vira aviso."""
    return fase is None or fase == FASE_FINAL


def texto_plastificada(sig_mpa, fyk):
    """Mensagem do P6.1 (D-152)."""
    return (f'Não atende — seção plastificada em serviço (σs = {_n(sig_mpa, 1)} MPa > fyk = '
            f'{_n(fyk, 0)} MPa)')


def texto_aviso_sigma(sig_mpa, fyk):
    """Aviso do P6.2 (D-152)."""
    return (f'Tensão de serviço elevada na armadura da estaca: σs = {_n(sig_mpa, 1)} MPa > '
            f'0,8·fyk = {_n(FATOR_AVISO_SIGMA * fyk, 0)} MPa (wk mantido; EN 1992-1-1, 7.2(5), '
            f'como alerta — D-152)')


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _phi_txt(phi):
    return _n(phi, 1).replace(',0', '')


def _check(estado, valor, limite, detalhe, memoria=None, **extra):
    """Formato dos checks do muro (`dimensionamento._check`), elemento 'estaca'."""
    return DM._check(SC.ELEMENTO, VERIFICACAO, estado, valor, limite, detalhe, FONTE_FISS, memoria,
                     **extra)


# ============================================================================= estádio II
def segmento_inercia(R, h):
    """Segmento comprimido de altura h de um círculo de raio R: {alpha, A, v_bar, I_O}, I_O = momento
    de inércia em relação ao diâmetro paralelo à corda = (R⁴/4)·(α − sen 4α/4)."""
    h = min(max(h, 0.), 2. * R)
    A, vb = SC.segmento_circular(R, h)
    a = math.acos(max(-1., min(1., (R - h) / R))) if h > 0 else 0.
    return dict(alpha=a, A=A, v_bar=vb, I_O=R ** 4 / 4. * (a - math.sin(4. * a) / 4.))


def _estadio_ii_orientacao(M, D, ys, A_barra, alpha_e, iter_max=200):
    R = D / 2.
    aA = alpha_e * A_barra

    def estatico(x):          # momento estático da seção fissurada homogeneizada em relação à LN
        s = segmento_inercia(R, x)
        return s['A'] * (x - (R - s['v_bar'])) + aA * sum(x - y for y in ys)

    lo, hi = 0., D
    for _ in range(iter_max):
        mid = (lo + hi) / 2.
        if estatico(mid) > 0:
            hi = mid
        else:
            lo = mid
        if hi - lo < 1e-13:
            break
    x = (lo + hi) / 2.
    s = segmento_inercia(R, x)
    vln = R - x
    I_c = s['I_O'] - 2. * vln * s['A'] * s['v_bar'] + vln * vln * s['A']
    I_s = aA * sum((y - x) ** 2 for y in ys)
    I = I_c + I_s
    ymax = max(ys)
    return dict(x=x, I=I, I_concreto=I_c, I_aco=I_s, A_c=s['A'], alpha=s['alpha'], y_max=ymax,
                sigma_s=alpha_e * M * (ymax - x) / I, sigma_c=M * x / I,
                sigma_barras=[alpha_e * M * (y - x) / I for y in ys], ys=list(ys),
                residuo=estatico(x))


def estadio_ii_circular(M, D, n, phi, r_s, alpha_e=DM.ALPHA_E_FISSURACAO, theta0=None):
    """Estádio II puro da seção circular com n barras Ø (mm) no raio r_s (m) sob M (kN·m, módulo):
    NBR 6118:2026, 17.3.3.2 (αe = 15, concreto sem tração). theta0 None = pior orientação (maior σs
    entre θ0 = 0 e θ0 = π/n; com n ≥ 3, x e I_II independem de θ0 — D-94 hip. 3).
    Devolve {x, I, sigma_s (kPa, barra mais tracionada, > 0 tração), sigma_c (kPa, borda), y_max,
    theta0, sigma_barras, ys, residuo, ...}."""
    if n <= 0:
        raise ValueError('Estádio II: a seção precisa de barras (n >= 1).')
    M = abs(M)
    Ab = SC.area_barra(phi)
    R = D / 2.
    thetas = (0., math.pi / n) if theta0 is None else (theta0,)
    melhor = None
    for t0 in thetas:
        ys = [R - r_s * math.cos(t) for t in SC.angulos_barras(n, t0)]
        r = _estadio_ii_orientacao(M, D, ys, Ab, alpha_e)
        r['theta0'] = t0
        if melhor is None or r['sigma_s'] > melhor['sigma_s'] + 1e-9:
            melhor = r
    return melhor


# ============================================================================= Acri e wk
def area_critica_circular(phi, D, n, r_s):
    """Acri (m²) da barra no círculo r_s (D-94 hip. 4): setor de coroa de r_in = máx(r_s − 7,5Ø; 0)
    a r_out = mín(r_s + 7,5Ø; D/2), abertura Δθ = w/r_s, w = mín(15Ø; 2π·r_s/n);
    Acri = Δθ·(r_out² − r_in²)/2 (NBR 6118:2026, 17.3.3.2, Fig. 17.4). Ø em mm."""
    p = phi / 1000.
    arco = 2. * math.pi * r_s / n
    w = min(2. * ACRI_RAIO * p, arco)
    r_out = min(r_s + ACRI_RAIO * p, D / 2.)
    r_in = max(r_s - ACRI_RAIO * p, 0.)
    dth = w / r_s
    return dict(Acri=dth * (r_out ** 2 - r_in ** 2) / 2., w=w, arco=arco, r_in=r_in, r_out=r_out,
                dtheta=dth)


def _txt_t17(t17, phi, s):
    if t17['phi_max'] is None:
        return 'Tab. 17.2 (informativa): σs > 400 MPa, fora da tabela'
    sm = '—' if t17['s_max'] is None else f"{_n(t17['s_max'] * 100, 0)} cm"
    return (f"Tab. 17.2 (informativa, linha σs = {_n(t17['sigma_tab'], 0)} MPa): Ømáx = "
            f"{_n(t17['phi_max'], 1)} mm, smáx = {sm} — Ø{_phi_txt(phi)}, arco entre eixos "
            f"{_n(s * 100, 1)} cm {'atende' if t17['atende'] else 'não atende'}")


def regra_sigma(sig_mpa, fyk):
    """Regra do P6 pela σs do estádio II (MPa; D-152): 'plastificada' (σs > fyk), 'aviso'
    (0,8·fyk < σs ≤ fyk) ou 'wk'."""
    if sig_mpa > fyk * (1. + 1e-12):
        return REGRA_PLASTIFICADA
    if sig_mpa > FATOR_AVISO_SIGMA * fyk * (1. + 1e-12):
        return REGRA_AVISO
    return REGRA_WK


def verificar_fissuracao(M_ser, D, n, phi, cobrimento, phi_espiral, fck, fyk, exposure_class,
                         alpha_e=DM.ALPHA_E_FISSURACAO, memoria_previa=(), fase=None):
    """ELS-W da seção circular (cortina permanente) com M_ser (kN·m por estaca, combinação
    frequente, módulo): estádio II (σs da barra mais tracionada), regra do domínio do wk (item
    8.36, P6; D-152 — σs > fyk: plastificada, sem wk; σs > 0,8·fyk: aviso), wk (17.3.3.2) contra a
    CAA (Tab. 13.4) e Tab. 17.2 informativa. `fase` (P6.4): None/'final' = ELS-W obrigatório;
    outra (fase de construção, item 8.37) = só aviso. Devolve {estado, regra, aviso, M_ser,
    sigma_s, wk (None se plastificada), wk_fct, wk_rho, wk_limite, Acri, rho_r, tabela_17_2,
    estadio_ii, checks}."""
    M = abs(M_ser)
    rs = SC.raio_barras(D, cobrimento, phi_espiral, phi)
    if exposure_class not in DM.WK_LIMITE:
        raise ValueError(f'CAA inválida: {exposure_class!r} (use I, II, III ou IV).')
    wk_lim = DM.WK_LIMITE[exposure_class]
    e2 = estadio_ii_circular(M, D, n, phi, rs, alpha_e)
    sig = e2['sigma_s'] / 1000. if M > TOL else 0.
    ac = area_critica_circular(phi, D, n, rs)
    Ab = SC.area_barra(phi)
    rho_r = Ab / ac['Acri']
    eta = DM.eta1(fyk)
    fct = DM.fctm(fck)
    regra = regra_sigma(sig, fyk)
    t17 = DM.tabela_17_2(sig)
    t17['s'] = ac['arco']
    t17['atende'] = (t17['phi_max'] is not None and phi <= t17['phi_max'] + 1e-9
                     and t17['s_max'] is not None and ac['arco'] <= t17['s_max'] + 1e-9)
    orient = 'barra no eixo' if abs(e2['theta0']) < TOL else 'barras simétricas ao eixo'
    mem = list(memoria_previa) + [
        f"Seção circular D = {_n(D * 100, 1)} cm, {n} Ø{_phi_txt(phi)}, r_s = "
        f"{_n(rs * 100, 2)} cm; M_ser = {_n(_U.vt(M, 'momento_estaca'), _U.ct(2))} {_U.ut('momento_estaca')} (combinação frequente)",
        f"Estádio II (17.3.3.2, αe = {_n(alpha_e, 0)}, concreto sem tração): x = "
        f"{_n(e2['x'] * 100, 2)} cm (momento estático nulo), I_II = {_n(e2['I'] * 1e8, 0)} cm⁴",
        f"σs = αe·M·(y_máx − x)/I_II = {_n(sig, 1)} MPa na barra mais tracionada (y_máx = "
        f"{_n(e2['y_max'] * 100, 2)} cm, {orient}; D-94); σc = {_n(e2['sigma_c'] / 1000, 2)} MPa",
        f"Regra pela σs (D-152): {TEXTO_REGRA[regra]} — fyk = {_n(fyk, 0)} MPa, 0,8·fyk = "
        f"{_n(FATOR_AVISO_SIGMA * fyk, 0)} MPa"]
    aviso = None
    if regra == REGRA_PLASTIFICADA:
        # P6.1 (D-152): fora do domínio da 17.3.3.2 — sem wk
        w = dict(wk=None, wk_fct=None, wk_rho=None)
        ok = False
        msg = texto_plastificada(sig, fyk)
        mem += [f"{msg}: a fórmula do wk (17.3.3.2) supõe a armadura elástica — wk não calculado",
                _txt_t17(t17, phi, ac['arco'])]
        valor, limite = sig, fyk
        det = (f"σs = {_n(sig, 1)} ≤? fyk = {_n(fyk, 0)} MPa — seção plastificada em serviço, wk "
               f"não calculado (CAA {exposure_class}, limite wk {_n(wk_lim, 1)} mm)")
    else:
        w = DM.abertura_fissuras(phi, sig, rho_r, eta, fct)
        ok = w['wk'] <= wk_lim + 1e-9
        mem += [
            f"Acri (setor de coroa, r {_n(ac['r_in'] * 100, 2)} a {_n(ac['r_out'] * 100, 2)} cm, w = "
            f"{_n(ac['w'] * 100, 2)} cm no raio r_s) = {_n(ac['Acri'] * 1e4, 1)} cm²; ρr = "
            f"{_n(rho_r, 5)}; η1 = {_n(eta)}; fctm = {_n(fct, 3)} MPa",
            f"wk = mín({_n(w['wk_fct'], 3)}; {_n(w['wk_rho'], 3)}) = {_n(w['wk'], 3)} mm (limite "
            f"{_n(wk_lim, 1)} mm, CAA {exposure_class}, Tab. 13.4)",
            _txt_t17(t17, phi, ac['arco'])]
        valor, limite = w['wk'], wk_lim
        det = (f"wk = {_n(w['wk'], 3)} ≤? {_n(wk_lim, 1)} mm (σs = {_n(sig, 1)} MPa, CAA "
               f"{exposure_class})")
        if regra == REGRA_AVISO:
            aviso = texto_aviso_sigma(sig, fyk)
            mem.append('AVISO: ' + aviso)
            det += ' — AVISO: σs > 0,8·fyk'
    estado = DM._estado(ok)
    if not els_w_obrigatorio(fase) and estado == NAO_ATENDE:
        # P6.4 (D-152): fase de construção — ELS-W só como aviso (ponto de extensão do item 8.37)
        nota = f'Fase de construção "{fase}": ELS-W só como aviso (P6.4; D-152) — {det}'
        aviso = nota if aviso is None else f'{aviso}; {nota}'
        mem.append('AVISO: ' + nota)
        estado = ATENDE
    # `aviso` no check só com "Atende" (convenção do deslocamento, D-106: o "Não atende" já é
    # pendência); o texto fica no resultado e na memória em qualquer estado
    ck = _check(estado, valor, limite, det, mem, sigma_s=sig * 1000., M_ser=M, tabela_17_2=t17,
                regra=regra, aviso=aviso if estado == ATENDE else None)
    return dict(estado=ck['estado'], regra=regra, aviso=aviso, M_ser=M, r_s=rs,
                sigma_s=sig * 1000., wk=w['wk'], wk_fct=w['wk_fct'], wk_rho=w['wk_rho'],
                wk_limite=wk_lim, Acri=ac['Acri'], acri=ac, rho_r=rho_r, eta1=eta, fctm=fct,
                tabela_17_2=t17, estadio_ii=e2, checks=[ck])


# ============================================================================= sugestão (P6.5)
def sugerir_as_fissuracao(M_ser, D, cobrimento, phi_espiral, fck, fyk, exposure_class,
                          bitolas=SC.BITOLAS, rho_max=None, phi_max=None, s_execucao=None,
                          n_max=SC.N_BARRAS_SUGESTAO_MAX):
    """Item 8.36 (P6.5; D-152): menor As = n × Ø (empate: menos barras) com σs ≤ fyk e
    wk ≤ wk,lim (`verificar_fissuracao`, fase final) sob M_ser (kN·m/estaca), iterando o número e o
    diâmetro das barras DENTRO dos limites da sugestão do item 8.30: Ø ≤ `phi_max` (D-141) e
    ≤ D/8 (NBR 6118:2026, 18.4.2.1), espiral ≥ Ø/4 (18.4.3), n ≥ 6 (18.4.2.2), ρ = As/Ac ≤
    `rho_max` (D-139; None = 4 %, 17.3.5.3.2) e espaçamento livre ≥ `espacamento_livre_minimo`
    (18.4.2.2 com `s_execucao`, D-140). Só o ELS-W: a flexão (MRd) tem a sua sugestão (8.10).
    Devolve (sugestão {n, diameter, As, wk, sigma_s, wk_limite} ou None, motivos)."""
    M = abs(M_ser)
    Ac = SC.area_concreto(D)
    As_max = SC.armadura_maxima(D) if rho_max is None else min(SC.armadura_maxima(D), rho_max * Ac)
    melhor, motivos = None, set()
    for phi in bitolas:
        if phi > SC.PHI_MAX_RAZAO * D * 1000. + TOL or phi_espiral < phi / 4. - TOL:
            continue
        if phi_max is not None and phi > phi_max + TOL:
            continue
        try:
            rs = SC.raio_barras(D, cobrimento, phi_espiral, phi)
        except ValueError:
            continue
        Ab = SC.area_barra(phi)
        s_livre = SC.espacamento_livre_minimo(phi, s_execucao=s_execucao)
        n_hi = min(n_max, math.floor(As_max / Ab + 1e-9))
        while n_hi >= SC.N_BARRAS_MIN and SC.espacamentos(D, n_hi, rs, phi)['livre'] < s_livre - TOL:
            n_hi -= 1
        if n_hi < SC.N_BARRAS_MIN:
            motivos.add(f'Ø{_phi_txt(phi)}: barras não cabem (espaçamento livre/taxa)')
            continue
        achou = False
        for n in range(SC.N_BARRAS_MIN, n_hi + 1):
            if melhor is not None and n * Ab >= melhor['As'] - 1e-12:
                achou = True
                break
            r = verificar_fissuracao(M, D, n, phi, cobrimento, phi_espiral, fck, fyk,
                                     exposure_class)
            if r['estado'] == ATENDE:
                melhor = dict(n=n, diameter=phi, As=n * Ab, wk=r['wk'], sigma_s=r['sigma_s'],
                              wk_limite=r['wk_limite'], regra=r['regra'])
                achou = True
                break
        if not achou:
            motivos.add(f'Ø{_phi_txt(phi)}: wk > wk,lim ou σs > fyk até {n_hi} barras (limite de '
                        'ρ/espaçamento)')
    return melhor, motivos


def _txt_sugestao(sug, motivos, rho_max, phi_max, s_exec):
    lim = (f"ρ ≤ {_n(100 * rho_max, 1)} %" if rho_max is not None else 'ρ ≤ 4 %') + (
        f", Ø ≤ {_phi_txt(phi_max)} mm" if phi_max is not None else '') + (
        f", espaçamento livre ≥ {_n(s_exec * 1000, 0)} mm" if s_exec is not None else '')
    if sug is None:
        return (f"Sugestão (P6.5; D-152): sem armadura que atenda ao ELS-W (σs ≤ fyk e wk ≤ wk,lim) "
                f"dentro dos limites da sugestão ({lim}; item 8.30) — aumentar D ou rever os "
                f"limites em Critérios" + (f" [{'; '.join(sorted(motivos))}]" if motivos else ''))
    return (f"Sugestão (P6.5; D-152): As para wk ≤ wk,lim = {sug['n']} Ø{_phi_txt(sug['diameter'])} "
            f"(As = {_n(sug['As'] * 1e4, 2)} cm²; σs = {_n(sug['sigma_s'] / 1000, 1)} MPa, wk = "
            f"{_n(sug['wk'], 3)} ≤ {_n(sug['wk_limite'], 1)} mm), dentro dos limites da sugestão "
            f"({lim}; item 8.30) — só o ELS-W; conferir a flexão")


# ============================================================================= M de serviço
def _segmento_frequente(segment):
    s = copy.deepcopy(segment)
    psi1 = segment['criteria']['psi1']
    q = segment['soil'].get('q') or 0.
    s['soil']['q'] = psi1 * q
    return s, psi1, q


def casos_pe_fixo_servico(seg_s, ficha_s, z_pe):
    """Casos (b2) de pé fixo com passivo pleno (Fp = 1) no pé ADOTADO `z_pe` do projeto (m do topo;
    a ficha do ELU) sobre as pressões da combinação frequente (`seg_s`, na unidade de `ficha_s` —
    a ficha refeita com ψ1·q), no cenário de água que governa e, no caso duplo, também no outro
    (D-108). Lista vazia sem distribuição admissível (D-90 hip. 5). Item 8.36 (P6; D-152); só
    informativos desde o 8.40b2 (D-160)."""
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    if getattr(ficha_s, 'eq', None) is None or z_pe is None:
        return []
    out = []
    for nome, pc in (('servico_pe_fixo', ES._pressoes_para(seg_s, ficha_s, z_ate=z_pe)),
                     ('servico_pe_fixo_agua', ES._pressoes_alternativa(seg_s, ficha_s, z_ate=z_pe))):
        if pc is None:
            continue
        c = ES._caso_pe_fixo(nome, pc, z_pe, ES.PASSO,
                             'Só informativo (D-160): combinação frequente, pé adotado do projeto.')
        if c is not None:
            out.append(c)
    return out


def _servico(esf, psi1, q, casos_pe=None, viga=None):
    """M_ser por estaca da combinação frequente (item 8.36, P6.3; D-152; 8.40b2, D-160): o MAIOR |M| do
    equilíbrio-limite com Fp = 1 (casos (b1) de `esf`, dos métodos e cenários calculados), em qualquer
    ficha. NUNCA o equilíbrio com o passivo reduzido /Fp. Só informativos, em `M_pe_fixo` e `M_viga`: os
    casos de pé fixo no pé adotado (`casos_pe`; None = os 'pleno_pe_fixo*' de `esf`) e a viga sobre molas
    (`viga`; None = a de `esf`, no pé da ficha de `esf`)."""
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    base = dict(esf=esf, psi1=psi1, q=q, q_freq=psi1 * q, mensagem=esf.mensagem)
    if esf.estado != ATENDE or esf.estaca is None:
        return dict(base, estado=NAO_VERIFICADO, M_ser=None, caso=None, z=None, origem=None,
                    z_pe=None, M_fp=None)
    if casos_pe is None:
        casos_pe = [c for c in esf.casos if c.nome in ES.CASOS_B]
    if viga is None:
        viga = [c for c in esf.casos if c.nome in ES.CASOS_VIGA]
    M_pe = max((c.Mk for c in casos_pe), default=None)
    M_viga = max((c.Mk for c in viga), default=None)
    gov = [c for c in esf.casos if c.nome not in ES.INFORMATIVOS and abs(c.Fp - 1.) < 1e-12]
    # informativo: o que o equilíbrio com Fp (opção A, D-94 antiga) daria — não usado
    a = (getattr(esf, 'opcoes', None) or {}).get('A')
    M_fp = abs(a['Mk']) if a is not None else None
    if not gov:
        msg = ('Momento de serviço não calculado: sem equilíbrio-limite com passivo pleno (Fp = 1) '
               '(D-152). ' + esf.mensagem)
        return dict(base, estado=NAO_VERIFICADO, M_ser=None, caso=None, z=None, origem=None,
                    z_pe=None, M_fp=M_fp, mensagem=msg)
    c = max(gov, key=lambda k: k.Mk)
    return dict(base, estado=ATENDE, M_ser=abs(c.Mk), caso=c.nome, z=c.z_Mmax, origem=ORIGEM_LIMITE, z_pe=None,
                M_fp=M_fp, descricao=c.descricao, M_pe_fixo=M_pe, M_viga=M_viga)


def momento_servico(esf_s, psi1, q, seg_s=None, ficha_s=None, z_pe=None):
    """M de serviço (D-160) dos esforços de serviço `esf_s` (item 8.7 com ψ1·q). Os informativos de pé fixo e
    de viga sobre molas usam o pé ADOTADO do projeto `z_pe` (do ELU); se ele coincide com o pé de `esf_s`
    (q = 0 ou ficha imposta) ou faltam `seg_s`/`ficha_s`, os casos do próprio `esf_s`."""
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    casos = viga = None
    z_s = getattr(esf_s, 'z_pe', None)
    if (seg_s is not None and ficha_s is not None and z_pe is not None
            and (z_s is None or abs(z_s - z_pe) > 1e-9) and esf_s.estado == ATENDE):
        casos = casos_pe_fixo_servico(seg_s, ficha_s, z_pe)
        # no caso duplo de água (D-108), nos dois cenários, como o pé fixo
        cen = getattr(ficha_s, 'agua_escavado', None)
        outros = [c for c in ES.PR.caso_duplo_trecho(seg_s).get('cenarios') or () if c != cen]
        cs = [(cen, '')] + ([(outros[0], '_agua')] if getattr(ficha_s, 'alternativa', None) is not None and cen is not None and outros else [])
        viga = [v for v in (ES.caso_viga(seg_s, ficha_s, z_pe, a, suf) for a, suf in cs) if v is not None]
    return _servico(esf_s, psi1, q, casos_pe=casos, viga=viga)


def _z_pe_projeto(ficha):
    return ficha.z_pe if ficha.z_pe is not None else ficha.eq.z_pe


def momento_servico_trecho(segment, esf=None, ficha=None, **kw):
    """M_ser por estaca da combinação frequente (item 8.36, P6.3; D-152; 8.40b2, D-160): pressões e ficha de
    serviço refeitas com q → ψ1·q (empuxo e água com γf = 1); M_ser = equilíbrio-limite com Fp = 1; o pé
    ADOTADO do projeto (a ficha do ELU — de `ficha`, do `esf` do 8.7 ou calculada) só entra nos informativos.
    Qualquer que seja a origem de Mk/Vk do ELU.
    `esf` (do 8.7) só é reaproveitado se q = 0 (mesmas cargas). kw → esforcos_trecho."""
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    s, psi1, q = _segmento_frequente(segment)
    if q <= 0:
        esf = ES.esforcos_trecho(segment, ficha=ficha, **kw) if esf is None else esf
        return _servico(esf, psi1, q)
    if ficha is not None and getattr(ficha, 'eq', None) is not None:
        z_pe = _z_pe_projeto(ficha)
    elif esf is not None and getattr(esf, 'z_pe', None) is not None:
        z_pe = esf.z_pe
    else:
        f = FI.ficha_trecho(segment, **kw)
        z_pe = _z_pe_projeto(f) if f.eq is not None else None
    ficha_s = FI.caracteristica(FI.ficha_trecho(s, **kw))
    esf_s = ES.esforcos_trecho(s, ficha=ficha_s)
    return momento_servico(esf_s, psi1, q, seg_s=s, ficha_s=ficha_s, z_pe=z_pe)


def momento_servico_projeto(project, i, **kw):
    """Como `momento_servico_trecho`, com o espaçamento REAL (`ficha.ficha_projeto`)."""
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    p = copy.deepcopy(project)
    s, psi1, q = _segmento_frequente(p['segments'][i])
    if q <= 0:
        return _servico(ES.esforcos_projeto(project, i, **kw), psi1, q)
    f = FI.ficha_projeto(project, i, **kw)
    z_pe = _z_pe_projeto(f) if f.eq is not None else None
    p['segments'][i] = s
    ficha_s = FI.caracteristica(FI.ficha_projeto(p, i, **kw))
    esf_s = ES.esforcos_trecho(s, ficha=ficha_s)
    return momento_servico(esf_s, psi1, q, seg_s=s, ficha_s=ficha_s, z_pe=z_pe)


# ============================================================================= trecho
def _nao_aplicavel():
    ck = _check(NAO_APLICAVEL, None, None, MOTIVO_PROVISORIA, [MOTIVO_PROVISORIA])
    return dict(estado=NAO_APLICAVEL, M_ser=None, wk=None, checks=[ck], mensagem=MOTIVO_PROVISORIA)


def texto_servico(sv):
    """Linha da memória com o M de serviço e a origem (item 8.36, P6.3; D-152)."""
    origem = TEXTO_ORIGEM.get(sv.get('origem'), sv.get('caso') or '—')
    txt = (f"Combinação frequente (NBR 8681; NBR 6118:2026, 11.8.3.1): empuxo e água com γf = 1, "
           f"q·ψ1 = {_n(_U.vt(sv['q'], 'pressao'), 2)}·{_n(sv['psi1'])} = {_n(_U.vt(sv['q_freq'], 'pressao'), 2)} {_U.ut('pressao')} → M_ser = "
           f"{_n(_U.vt(sv['M_ser'], 'momento_estaca'), _U.ct(2))} {_U.ut('momento_estaca')} em z = {_n(sv['z'])} m ({origem}); nunca o "
           f"equilíbrio com o passivo reduzido /Fp (P6.3)")
    if sv.get('M_fp') is not None:
        txt += (f"; informativo: o equilíbrio com Fp (regra anterior, D-94) daria "
                f"{_n(_U.vt(sv['M_fp'], 'momento_estaca'), _U.ct(2))} {_U.ut('momento_estaca')} — não usado")
    for chave, rotulo in (('M_pe_fixo', 'o pé adotado fixo'), ('M_viga', 'a viga sobre molas')):
        if sv.get(chave) is not None:
            txt += f"; informativo: {rotulo} daria {_n(_U.vt(sv[chave], 'momento_estaca'), _U.ct(2))} {_U.ut('momento_estaca')} — não usado"
    return txt


def _fissuracao_servico(segment, sv, fck=None, fase=None):
    from estructo.fundacoes.cortinas.motor.cortina import processo as PR
    c, m = segment['cortina'], segment['materials']
    a = c['armadura']
    # fctm do fck de cálculo do processo executivo (limitado): wk1 ∝ σs²/fctm — menor fctm, wk
    # maior, conservador (item 8.13; D-95); `fck` dado substitui
    par = PR.parametros_estruturais(segment, fck=fck)
    if sv['estado'] != ATENDE:
        msg = ('Fissuração da estaca não verificada: esforços de serviço indisponíveis. '
               + sv['mensagem'])
        ck = _check(NAO_VERIFICADO, None, DM.WK_LIMITE.get(m['exposure_class']), msg, [msg])
        return dict(estado=NAO_VERIFICADO, M_ser=None, wk=None, checks=[ck], mensagem=msg,
                    servico=sv, parametros=par, regra=None, aviso=None, sugestao=None)
    pre = [texto_servico(sv),
           f"fctm com fck = {_n(par['fck_fissuracao'], 1)} MPa ({par['origem_fck']}; fck de cálculo "
           f"do processo {par['processo_nome']}, NBR 6122:2022, 8.6.3 e Tabela 4; menor fctm, wk "
           f"maior — D-95)"]
    r = verificar_fissuracao(sv['M_ser'], c['D'], a['n'], a['diameter'], a['cobrimento'],
                             a['espiral']['diameter'], par['fck_fissuracao'], m['fyk'],
                             m['exposure_class'], memoria_previa=pre, fase=fase)
    r['servico'] = sv
    r['parametros'] = par
    r['sugestao'] = None
    if r['estado'] != ATENDE:
        # P6.5 (D-152): As para wk = wk,lim dentro dos limites da sugestão do item 8.30
        rho_max, phi_max = SC.rho_max_sugestao(segment), SC.phi_max_sugestao(segment)
        s_exec = SC.espacamento_livre_execucao(segment)
        sug, mot = sugerir_as_fissuracao(sv['M_ser'], c['D'], a['cobrimento'],
                                         a['espiral']['diameter'], par['fck_fissuracao'], m['fyk'],
                                         m['exposure_class'], rho_max=rho_max, phi_max=phi_max,
                                         s_execucao=s_exec)
        r['sugestao'] = dict(armadura=sug, motivos=sorted(mot),
                             texto=_txt_sugestao(sug, mot, rho_max, phi_max, s_exec))
        r['checks'][0]['memoria'].append(r['sugestao']['texto'])
        r['checks'][0]['sugestao'] = r['sugestao']
    sig = _n(r['sigma_s'] / 1000, 1)
    if r['regra'] == REGRA_PLASTIFICADA:
        r['mensagem'] = (f"M_ser = {_n(_U.vt(r['M_ser'], 'momento_estaca'), _U.ct(1))} {_U.ut('momento_estaca')}: "
                         f"{texto_plastificada(r['sigma_s'] / 1000, m['fyk'])}.")
    else:
        r['mensagem'] = (f"M_ser = {_n(_U.vt(r['M_ser'], 'momento_estaca'), _U.ct(1))} {_U.ut('momento_estaca')}, σs = {sig} MPa, wk = "
                         f"{_n(r['wk'], 3)} mm (limite {_n(r['wk_limite'], 1)}): {r['estado']}"
                         + (' (aviso: σs > 0,8·fyk)' if r['regra'] == REGRA_AVISO else '') + '.')
    return r


def fissuracao_trecho(segment, servico=None, esf=None, fck=None, **kw):
    """ELS-W da estaca de um trecho CORTINA validado (D-74): provisória → "Não aplicável";
    permanente → M_ser frequente (`servico` = resultado de `momento_servico_trecho`, ou calculado;
    `esf` do 8.7: se q = 0, os próprios esforços; o pé adotado só nos informativos), armadura e D do bloco `cortina`,
    materiais e CAA do trecho; fctm do fck de cálculo do processo executivo (item 8.13, D-95; `fck`
    dado substitui); regras do P6 (item 8.36, D-152). kw → esforcos_trecho."""
    if segment['cortina'].get('provisoria'):
        return _nao_aplicavel()
    sv = momento_servico_trecho(segment, esf=esf, **kw) if servico is None else servico
    return _fissuracao_servico(segment, sv, fck=fck)


def fissuracao_projeto(project, i, fck=None, **kw):
    """Como `fissuracao_trecho`, com o espaçamento REAL (D-82, D-89)."""
    seg = project['segments'][i]
    if seg['cortina'].get('provisoria'):
        return _nao_aplicavel()
    return _fissuracao_servico(seg, momento_servico_projeto(project, i, **kw), fck=fck)
