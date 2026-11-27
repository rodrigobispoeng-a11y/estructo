"""Vedação das cortinas ESPACADAS (item 8.14; ESPECIFICACAO, Cálculo da cortina, item 6; D-69,
D-96). Cálculo puro, sem Streamlit. Unidades: kN, m, kPa; fck/fyk em MPa; Ø das barras em mm; áreas
de aço em m²/m (cm²/m na memória); σs em kPa nos dicts; wk em mm.

Dois casos (só ESPACADA; JUSTAPOSTA/SECANTE → "Não aplicável"):

1. **Sem vedação** (`vedacao.tipo` 'nenhuma'): o solo entre estacas fica só por arqueamento. Não há
   valor na norma (D-69): o vão livre s − D (s real da geometria, `geometria_trecho`, ou o informado
   em `verificar_vedacao(segment)` — maior, conservador) tem de ser ≤ o vão admitido dos Critérios,
   `project.vao_livre_admissivel`: o absoluto `vao_livre_sem_vedacao` (m) quando informado, senão
   `vao_livre_fracao_D`·D (padrão 0,3·D desde o item 8.29, decisão do engenheiro — D-138; antes
   0 m absoluto, que arquivos antigos mantêm). Acima do limite: "Não atende — vedação necessária".
   Com vedação que termina acima do fundo da escavação (`cota_fim`), o trecho descoberto entre ela e
   o fundo é verificado da mesma forma.

2. **Parede de concreto projetado armado** (`vedacao.tipo` 'concreto_projetado'): faixa horizontal
   de 1 m de altura = laje armada em uma direção, contínua sobre as estacas (Bowles, *Foundation
   Analysis and Design*, 5ª ed., cap. 13, "lagging" entre estacas/perfis; Gaba et al., CIRIA C580,
   2003, vedação de concreto projetado entre estacas espaçadas), sob a pressão ativa PLENA sem
   redução por arqueamento (D-69), dimensionada pela NBR 6118:2026 com as funções do muro
   (`murocalc.dimensionamento`). Hipóteses (D-96, conservadoras):
   - geometria (sem dado da posição da parede, conservador): parede RENTE à face escavada das
     estacas; no plano médio da parede (a h/2 da face) a estaca tem a corda t = 2·√(R² − (R − h/2)²)
     e o vão livre é a distância entre cordas, l0 = s − t (≥ s − D; exemplo R 0,30, h 0,10:
     t = 0,3317, l0 = 0,6683 m contra s − D = 0,40);
   - vão de cálculo l = l0 + a1 + a2, ai = mín(t/2; 0,3h) com t = a corda acima (NBR 6118:2026,
     14.7.2.2); fica ≤ s (eixo a eixo) por construção;
   - pressão: p(z) = σa + (u_contido − u_escavado) (vedação tratada como ESTANQUE — drenos podem
     colmatar; diferença líquida de água como na D-89 hip. 2), sem passivo, máximo entre o topo do
     terreno contido e o fim da vedação (`cota_fim`; None = fundo da escavação H, sem a
     sobreescavação, que é do ELU da ficha); p_d = γf·p_k com o γf único da estaca (D-90 hip. 6,
     `esforcos.gamma_f_trecho`);
   - momentos: envoltória das vigas contínuas de vãos iguais sob carga uniforme — |M| = p·l²/8 nos
     dois sinais (vão isolado: positivo p·l²/8; dois vãos: apoio central p·l²/8; mais vãos: menores)
     e cortante V = 5·p·l/8 (apoio central de dois vãos; vão isolado p·l/2) — tabelas clássicas de
     vigas contínuas (p. ex. Süssekind, *Curso de Análise Estrutural*, v. 2; Bowles cap. 13 usa
     p·l²/8 a p·l²/12 para a vedação);
   - armadura: UMA tela (as `barras` informadas, iguais nas duas direções) CENTRADA na espessura —
     a única posição em que uma camada resiste aos dois sinais de momento: d = h/2 − Ø/2 (barra
     principal do lado desfavorável do cruzamento) e cobrimento c = h/2 − Ø ≥ c_nom da NBR 6118:2026,
     Tab. 7.2 "elemento em contato com o solo" da CAA do trecho;
   - flexão simples (17.2.2, 14.6.4.3); As,mín pelo Md,mín = 0,8·W0·fctk,sup (17.3.5.2.1) com o d/h
     REAL da tela centrada (`dimensionamento.rho_min_md(..., d_h=d/h)`, piso 0,15 %) — a Tab. 17.3
     pressupõe d/h = 0,8 e não vale aqui (d/h ≈ 0,47); Ø ≤ h/8 e s ≤ mín(2h; 20 cm) (20.1);
   - cortante sem armadura transversal VRd1 (19.4.1) com k = 1 (a tela termina na face das estacas
     sem garantia de ancoragem no apoio — conservador) e σcp = 0;
   - fissuração ELS-W só na cortina permanente (D-74): combinação frequente (terra e água com γ = 1,
     q·ψ1; NBR 6118:2026, 11.8.3.1, Tab. 13.4), wk pela 17.3.3.2 (`dimensionamento._fissuracao`);
   - concreto da vedação: `vedacao.fck` com γc, fyk e γs dos materiais do trecho (a Tab. 4 da NBR
     6122:2022 é das estacas, não do concreto projetado).

Convenção: faixa horizontal de 1 m de altura (b = 1 m); M em kN·m/m, V em kN/m, p em kPa.
"""
import copy
import math

from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.armadura import area_por_metro
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE, NAO_APLICAVEL = EST.ATENDE, EST.NAO_ATENDE, EST.NAO_APLICAVEL
ELEMENTO = 'vedacao'
TOL = 1e-9

COEF_M = 1 / 8          # envoltória |M| = p·l²/8 (vão isolado / apoio central de dois vãos; D-96)
COEF_V = 5 / 8          # envoltória V = 5·p·l/8 (apoio central de dois vãos; D-96)
APOIO_FRACAO_H = .3     # NBR 6118:2026, 14.7.2.2: ai = mín(t/2; 0,3h)

VERIF_ARQ = 'Vedação / arqueamento'
VERIF_FLEX = 'Vedação — flexão'
VERIF_CORT = 'Vedação — cortante sem armadura transversal'
VERIF_FISS = 'Vedação — fissuração (ELS-W)'
VERIF_DET = 'Vedação — detalhamento'
VERIF_COB = 'Vedação — cobrimento'

FONTE_ARQ = ('D-69 (arqueamento sem vedação: vão livre ≤ valor dos Critérios; sem valor normativo); '
             'Bowles, Foundation Analysis and Design, 5ª ed., cap. 13; CIRIA C580')
FONTE_LAJE = ('NBR 6118:2026, 14.7.2.2 (vão efetivo), 17.2.2 e 14.6.4.3 (flexão, x/d), '
              '17.3.5.2.1 (ρmín pelo Md,mín com o d/h real, piso 0,15 %); laje contínua entre estacas '
              'sob o ativo pleno (D-69), parede rente à face escavada, envoltória p·l²/8, tela única '
              'centrada (D-96)')
FONTE_CORT = ('NBR 6118:2026, 19.4.1 (VRd1 sem armadura transversal, k = 1, σcp = 0); V = 5·p·l/8 '
              '(D-96)')
FONTE_FISS = ('NBR 6118:2026, 17.3.3.2 (wk), Tab. 13.4 (limite, combinação frequente — 11.8.3.1); '
              'D-74, D-96')
FONTE_DET = 'NBR 6118:2026, 20.1 (Ø ≤ h/8; s ≤ 2h e ≤ 20 cm)'
FONTE_COB = 'NBR 6118:2026, Tab. 7.2 (elemento em contato com o solo, pela CAA); tela centrada (D-96)'

MSG_TIPO = 'Vedação: só se aplica à cortina ESPACADA (JUSTAPOSTA/SECANTE fecham a cortina).'


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _check(verificacao, estado, valor, limite, detalhe, fonte, memoria=None, **extra):
    return DM._check(ELEMENTO, verificacao, estado, valor, limite, detalhe, fonte, memoria, **extra)


def _bar_txt(bar):
    return DM._bar_txt(bar)


# ============================================================================= funções puras
def corda_plano_medio(D, h):
    """Largura da estaca no plano médio da parede rente à face escavada (D-96 hip. 2):
    t = 2·√(R² − (R − h/2)²), R = D/2 (geometria do círculo; 0 se h/2 >= D)."""
    R = D / 2.
    return 2. * math.sqrt(max(R * R - (R - h / 2.) ** 2, 0.))


def vao_livre_plano_medio(s, D, h):
    """Vão livre da parede entre as cordas das estacas no plano médio: l0 = s − t (D-96 hip. 2)."""
    return s - corda_plano_medio(D, h)


def vao_calculo(l0, h, t):
    """Vão de cálculo da faixa de vedação entre estacas: l = l0 + 2·mín(t/2; 0,3h) (NBR 6118:2026,
    14.7.2.2; t = largura do apoio no plano médio). Fica ≤ l0 + t = s (eixo a eixo)."""
    if l0 < 0 or h <= 0 or t < 0:
        raise ValueError('Vedação: exige l0 >= 0, h > 0 e t >= 0.')
    return l0 + 2. * min(t / 2., APOIO_FRACAO_H * h)


def esforcos_laje(p, l):
    """Envoltória por metro de altura (D-96): |M| = p·l²/8 (os dois sinais) e V = 5·p·l/8."""
    return dict(M=COEF_M * p * l * l, V=COEF_V * p * l)


def posicao_tela(h, phi_mm):
    """Tela única centrada (D-96): d = h/2 − Ø/2; cobrimento c = h/2 − Ø (m)."""
    phi = phi_mm / 1000.
    return dict(d=h / 2. - phi / 2., c=h / 2. - phi)


def pressao_vedacao(pc, z_fim):
    """Pressão máxima p = σa + u_contido − u_escavado (kPa, por metro) entre z = 0 e z_fim e a
    profundidade em que ocorre (D-96): diagrama linear por trechos → máximo nas quebras (dos dois
    lados das descontinuidades) ou nas pontas."""
    dg = pc.ativo + pc.u_contido - pc.u_escavado
    zs = [0., z_fim] + [z for z in dg.quebras() if TOL < z < z_fim - TOL]
    best = (-math.inf, 0.)
    for z in zs:
        lados = ('abaixo',) if z <= TOL else ('acima',) if z >= z_fim - TOL else ('acima', 'abaixo')
        for lado in lados:
            v = dg.valor(z, lado)
            if v > best[0] + 1e-12:
                best = (v, z)
    return dict(p=max(best[0], 0.), z=best[1])


def dimensionar_laje(p_d, l0, t, h, barras, fck, fyk, gamma_c, gamma_s, caa, p_ser=None):
    """Dimensionamento da faixa de 1 m da vedação de concreto projetado (laje contínua entre
    estacas; NBR 6118:2026; D-96). l0: vão livre no plano médio (m); t: largura do apoio no plano
    médio (m; `corda_plano_medio`); p_d: pressão de cálculo (kPa); p_ser: pressão da combinação
    frequente (kPa) ou None (cortina provisória → fissuração "Não aplicável"); barras {diameter mm,
    spacing m}. Devolve {l, M_d, V_d, d, c, As_calc, As_min, As_nec, As_ef, flexao, VRd1, wk, checks,
    estado}."""
    phi = barras['diameter']
    l = vao_calculo(l0, h, t)
    ef = esforcos_laje(p_d, l)
    Md, Vd = ef['M'], ef['V']
    pos = posicao_tela(h, phi)
    d, c = pos['d'], pos['c']
    As_ef = area_por_metro(phi, barras['spacing']) / 1e4
    # 17.3.5.2.1: Md,mín = 0,8·W0·fctk,sup com o d/h real (tela centrada), piso 0,15 % (D-96 hip. 6)
    rho = DM.rho_min_md(fck, fyk, gamma_c, gamma_s, d_h=d / h) if d > TOL else DM.RHO_MIN_ABSOLUTO
    As_min = rho * h
    Md_min = .8 * h * h / 6. * 1.3 * DM.fctm(fck) * 1000.
    checks = []
    mem0 = [f"Vão livre l0 = {_n(l0, 3)} m; vão de cálculo l = l0 + 2·mín(D/2; 0,3h) = "
            f"{_n(l0, 3)} + 2·{_n(min(t / 2, APOIO_FRACAO_H * h), 3)} = {_n(l, 3)} m (14.7.2.2; t = "
            f"{_n(t, 3)} m)",
            f"p_d = {_n(_U.vt(p_d, 'pressao'), 2)} {_U.ut('pressao')}; Md = p·l²/8 = {_n(_U.vt(Md, 'momento_m'), _U.ct(3))} {_U.ut('momento_m')} (envoltória, os dois sinais; "
            f"D-96)",
            f"Tela única centrada: d = h/2 − Ø/2 = {_n(d * 100)} cm (h = {_n(h * 100, 1)} cm)"]

    # ---- cobrimento (Tab. 7.2, contato com o solo)
    cmin = P.COVER_MIN_SOIL[caa]
    checks.append(_check(
        VERIF_COB, DM._estado(c >= cmin - TOL), c, cmin,
        f"c = h/2 − Ø = {_n(c * 1000, 1)} mm ≥? {_n(cmin * 1000, 0)} mm (Tab. 7.2, CAA {caa}, "
        f"contato com o solo)", FONTE_COB))

    # ---- flexão
    fl = DM.flexao_simples(Md, 1., d, fck, fyk, gamma_c, gamma_s) if d > TOL else \
        dict(As=None, ok=False, x_d=None, x_d_lim=DM.x_d_limite(fck), dominio=None)
    As_calc = fl['As']
    As_nec = None if As_calc is None else max(As_calc, As_min)
    ok_f = As_nec is not None and fl['ok'] and As_nec <= As_ef + 1e-12
    mem = list(mem0)
    if As_calc is None:
        mem.append('Md acima do momento máximo do bloco comprimido: espessura insuficiente')
    else:
        mem.append(f"x/d = {_n(fl['x_d'], 3)} (limite {_n(fl['x_d_lim'])}); As = Md/(fyd·(d − "
                   f"λx/2)) = {DM._cm2(As_calc)} cm²/m")
        mem.append(f"Md,mín = 0,8·W0·fctk,sup = 0,8·(h²/6)·1,3·fctm = {_n(_U.vt(Md_min, 'momento_m'), _U.ct(3))} {_U.ut('momento_m')} com "
                   f"d/h = {_n(d / h, 3)} → ρmín = {_n(rho * 100, 3)} % (piso 0,15 %); As,mín = "
                   f"{DM._cm2(As_min)} cm²/m; As,nec = {DM._cm2(As_nec)} cm²/m")
        if not fl['ok']:
            mem.append('x/d acima do limite (14.6.4.3): aumentar a espessura')
    mem.append(f"As,ef = {_bar_txt(barras)} = {DM._cm2(As_ef)} cm²/m (tela, cada direção)")
    checks.append(_check(
        VERIF_FLEX, DM._estado(ok_f), As_nec, As_ef,
        (f"As,nec = {DM._cm2(As_nec)} ≤? As,ef = {DM._cm2(As_ef)} cm²/m (Md = {_n(_U.vt(Md, 'momento_m'), _U.ct(2))} {_U.ut('momento_m')}, "
         f"l = {_n(l, 3)} m)" if As_nec is not None else
         f"Espessura insuficiente: Md = {_n(_U.vt(Md, 'momento_m'), _U.ct(2))} {_U.ut('momento_m')} acima do máximo do bloco (h = "
         f"{_n(h * 100, 1)} cm)"),
        FONTE_LAJE, mem, Md=Md, d=d, l=l, As_calc=As_calc, As_min=As_min, As_nec=As_nec,
        As_fornecida=As_ef, x_d=fl['x_d'],
        sugestao=(None if ok_f or As_nec is None else DM.sugestao(As_nec, h))))

    # ---- cortante (VRd1, k = 1)
    cv = DM.vrd1_laje(d, As_ef, fck, gamma_c, armadura_no_apoio=False) if d > TOL else \
        dict(VRd1=0., tau_rd=0., k=1., rho1=0.)
    ok_v = Vd <= cv['VRd1'] + 1e-9
    checks.append(_check(
        VERIF_CORT, DM._estado(ok_v), Vd, cv['VRd1'],
        f"VSd = 5·p·l/8 = {_n(_U.vt(Vd, 'forca_m'), _U.ct(2))} ≤? VRd1 = {_n(_U.vt(cv['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}",
        FONTE_CORT,
        [f"VSd = 5·p_d·l/8 = 5·{_n(_U.vt(p_d, 'pressao'), 2)}·{_n(l, 3)}/8 = {_n(_U.vt(Vd, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} (D-96)",
         f"τRd = 0,25·fctd = {_n(cv['tau_rd'] / 1000, 4)} MPa; k = 1 (tela sem ancoragem garantida "
         f"no apoio); ρ1 = {_n(cv['rho1'], 5)}",
         f"VRd1 = τRd·k·(1,2 + 40ρ1)·b·d = {_n(_U.vt(cv['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}"]
        + ([] if ok_v else ['VSd > VRd1: aumentar a espessura ou a armadura']),
        Vd=Vd, VRd1=cv['VRd1']))

    # ---- fissuração (ELS-W, permanente)
    wk = None
    if p_ser is None:
        checks.append(_check(VERIF_FISS, NAO_APLICAVEL, None, None,
                             'Cortina provisória: ELS-W não verificado (D-74).', FONTE_FISS))
    else:
        M_ser = COEF_M * p_ser * l * l
        wk_lim = DM.WK_LIMITE[caa]
        if M_ser <= TOL:
            wk = 0.
            checks.append(_check(VERIF_FISS, ATENDE, 0., wk_lim, 'M de serviço nulo.', FONTE_FISS))
        else:
            fi = DM._fissuracao(M_ser, 1., d, h, barras, dict(fck=fck, fyk=fyk))
            wk = fi['wk']
            checks.append(_check(
                VERIF_FISS, DM._estado(wk <= wk_lim + 1e-9), wk, wk_lim,
                f"wk = {_n(wk, 3)} ≤? {_n(wk_lim, 1)} mm (CAA {caa})", FONTE_FISS,
                [f"Combinação frequente: p_ser = {_n(_U.vt(p_ser, 'pressao'), 2)} {_U.ut('pressao')}; M_ser = p·l²/8 = "
                 f"{_n(_U.vt(M_ser, 'momento_m'), _U.ct(3))} {_U.ut('momento_m')}",
                 f"Estádio II (αe = 15): x = {_n(fi['x_II'] * 100)} cm; σs = "
                 f"{_n(fi['sigma_s'] / 1000, 1)} MPa; Acri = {_n(fi['Acri'] * 1e4, 1)} cm²; "
                 f"ρr = {_n(fi['rho_r'], 5)}",
                 f"wk = mín({_n(fi['wk_fct'], 3)}; {_n(fi['wk_rho'], 3)}) = {_n(wk, 3)} mm"],
                sigma_s=fi['sigma_s'], M_ser=M_ser))

    # ---- detalhamento (20.1)
    smax = min(DM.S_MAX_PRINCIPAL, 2. * h)
    ok_d = phi <= h * 1000. / 8. + 1e-9 and barras['spacing'] <= smax + 1e-9
    checks.append(_check(
        VERIF_DET, DM._estado(ok_d), phi, h * 1000. / 8.,
        f"Ø = {_n(phi, 1)} ≤? h/8 = {_n(h * 1000 / 8, 1)} mm; s = {_n(barras['spacing'] * 100, 1)} "
        f"≤? {_n(smax * 100, 1)} cm", FONTE_DET))

    return dict(l=l, t=t, l0=l0, Md_min=Md_min, M_d=Md, V_d=Vd, d=d, c=c, As_calc=As_calc, As_min=As_min, As_nec=As_nec,
                As_ef=As_ef, rho_min=rho, flexao=fl, VRd1=cv['VRd1'], wk=wk, checks=checks,
                estado=EST.pior_estado(ck['estado'] for ck in checks))


def check_arqueamento(vao, limite, trecho_txt='entre estacas', origem=None):
    """Check "Vedação / arqueamento" (D-69): vão livre ≤ limite dos Critérios (`limite` já
    resolvido por `project.vao_livre_admissivel`; `origem` = texto "0,3·D = 0,3·0,700" quando o
    limite vem da fração de D — D-138)."""
    ok = vao <= limite + TOL
    lim_txt = f"{origem} = {_n(limite, 3)}" if origem else _n(limite, 3)
    det = (f"vão livre s − D = {_n(vao, 3)} m ≤? {lim_txt} m admitido sem vedação "
           f"({trecho_txt})")
    if not ok:
        det += ' — vedação necessária'
    return _check(VERIF_ARQ, DM._estado(ok), vao, limite, det, FONTE_ARQ,
                  ['Sem vedação o solo entre estacas fica só por arqueamento; a norma não dá vão '
                   'admissível — limite dos Critérios: absoluto informado pelo engenheiro ou fração '
                   'de D (padrão 0,3·D, decisão do engenheiro; D-69, D-138)'])


# ============================================================================= trecho
def _p_servico(segment, z_fim):
    """Pressão da combinação frequente (q·ψ1, terra e água com γ = 1), refazendo as pressões."""
    seg = copy.deepcopy(segment)
    so = seg['soil']
    so['q'] = (so.get('q') or 0.) * seg['criteria']['psi1']
    pc = PR.pressoes_trecho(seg, z_max=_z_max(seg, z_fim))
    return pressao_vedacao(pc, z_fim)['p']


def _z_max(segment, z_fim):
    c, cc = segment['cortina'], segment['criteria']['cortina']
    H = c['H']
    zf = H + PR.sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'],
                               cc['sobreescavacao_max'])
    return max(4. * zf, z_fim + 1.)


def verificar_vedacao(segment, s=None):
    """Checks da vedação de um trecho CORTINA validado (D-69, D-96). `s` = espaçamento eixo a eixo
    (None = o informado, ≥ o real ajustado — conservador; `vedacao_projeto` usa o real). Devolve
    {estado, checks, avisos, vao_livre (s − D, arqueamento), z_fim, t_apoio e l0_plano_medio (laje),
    p_k, p_d, p_ser, gamma_f, laje (ou None)}."""
    if segment.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {segment.get("name", "")}: a vedação exige a tipologia CORTINA.')
    c = segment['cortina']
    ve = c['vedacao']
    out = dict(vao_livre=None, z_fim=None, p_k=None, p_d=None, p_ser=None, gamma_f=None, laje=None,
               avisos=[])
    if c['tipo'] != 'ESPACADA':
        ck = _check(VERIF_ARQ, NAO_APLICAVEL, None, None, MSG_TIPO, FONTE_ARQ)
        return dict(out, estado=NAO_APLICAVEL, checks=[ck])
    D = c['D']
    s = c['s'] if s is None else s
    vao = G.vao_livre(D, s)
    out['vao_livre'] = vao
    cc = segment['criteria']['cortina']
    lim = P.vao_livre_admissivel(cc, D)          # absoluto ou fração de D (D-69, D-138)
    origem = (f"{_n(cc['vao_livre_fracao_D'])}·D = {_n(cc['vao_livre_fracao_D'])}·{_n(D, 3)}"
              if P.vao_livre_relativo(cc) else None)
    H = c['H']
    checks = []
    if ve['tipo'] == 'nenhuma':
        checks.append(check_arqueamento(vao, lim, origem=origem))
        return dict(out, estado=EST.pior_estado(ck['estado'] for ck in checks), checks=checks)

    # concreto projetado
    topo = P.cota_topo_cortina(segment)
    z_fim = H if ve.get('cota_fim') is None else topo - ve['cota_fim']
    out['z_fim'] = z_fim
    if z_fim < H - TOL:
        checks.append(check_arqueamento(
            vao, lim, f'trecho sem vedação entre a cota {_n(ve["cota_fim"])} e o fundo da escavação',
            origem=origem))
    if vao <= TOL:
        checks.append(_check(VERIF_FLEX, NAO_APLICAVEL, None, None,
                             f'Vão livre s − D = {_n(vao, 3)} m ≤ 0: as estacas encostam, não há '
                             f'vão para a vedação.', FONTE_LAJE))
        return dict(out, estado=EST.pior_estado(ck['estado'] for ck in checks), checks=checks)
    pc = PR.pressoes_trecho(segment, z_max=_z_max(segment, z_fim))
    pm = pressao_vedacao(pc, z_fim)
    gf = ES.gamma_f_trecho(segment, pc)
    p_ser = None if c.get('provisoria') else _p_servico(segment, z_fim)
    m = segment['materials']
    hv = ve['espessura']
    t_ap = corda_plano_medio(D, hv)                 # parede rente à face escavada (D-96 hip. 2)
    l0 = s - t_ap
    out.update(t_apoio=t_ap, l0_plano_medio=l0)
    laje = dimensionar_laje(gf * pm['p'], l0, t_ap, hv, ve['barras'], ve['fck'],
                            m['fyk'], m['gamma_c'], m['gamma_s'], m['exposure_class'], p_ser=p_ser)
    pre = (f"Pressão máxima sobre a vedação (ativo pleno, sem arqueamento — D-69; água líquida u_c − "
           f"u_e, vedação estanque — D-96): p_k = {_n(_U.vt(pm['p'], 'pressao'), 2)} {_U.ut('pressao')} em z = {_n(pm['z'])} m "
           f"(trecho com vedação: z = 0 a {_n(z_fim)} m); γf = {_n(gf)} (D-90) → p_d = "
           f"{_n(_U.vt(gf * pm['p'], 'pressao'), 2)} {_U.ut('pressao')}. Parede rente à face escavada das estacas (D-96): corda no plano "
           f"médio t = 2·√(R² − (R − h/2)²) = {_n(t_ap, 4)} m; vão livre l0 = s − t = {_n(s, 3)} − "
           f"{_n(t_ap, 4)} = {_n(l0, 4)} m")
    for ck in laje['checks']:
        ck['memoria'].insert(0, pre)
    checks.extend(laje['checks'])
    return dict(out, estado=EST.pior_estado(ck['estado'] for ck in checks), checks=checks,
                p_k=pm['p'], z_p=pm['z'], p_d=gf * pm['p'], p_ser=p_ser, gamma_f=gf, laje=laje)


def vedacao_projeto(project, i):
    """`verificar_vedacao` do trecho CORTINA i com o espaçamento REAL (`geometria_trecho`; D-82)."""
    seg = project['segments'][i]
    if seg.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {seg.get("name", i)}: não é CORTINA.')
    return verificar_vedacao(seg, s=G.geometria_trecho(project, i)['s'])
