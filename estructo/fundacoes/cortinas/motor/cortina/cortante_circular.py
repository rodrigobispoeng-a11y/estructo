"""Cortante na seção circular da estaca e espiral (item 8.11; ESPECIFICACAO, Cálculo da cortina,
item 5; D-73, D-93). Cálculo puro, sem Streamlit. Unidades: kN, m, kPa; fck/fyk/fywk em MPa; Ø em mm
nas entradas (como no bloco `cortina.armadura`), em m dentro das contas.

Seção: círculo de diâmetro D; barras longitudinais Ø no círculo de raio
    r_s = D/2 − c − Ø_t − Ø/2   (`secao_circular.raio_barras`);
espiral (hélice) Ø_t de passo s, eixo da barra no raio r_esp = D/2 − c − Ø_t/2. N = 0 (D-80).

NBR 6118:2026 (cada fórmula cita o item):
- 17.4.2.2 — modelo de cálculo I (bielas a 45°):
    VRd2 = 0,27·αv2·fcd·bw·d,  αv2 = 1 − fck/250 (fck em MPa);
    VRd3 = Vc + Vsw;  flexão simples (N = 0): Vc = Vc0 = 0,6·fctd·bw·d,  fctd = fctk,inf/γc =
    0,7·fctm/γc (8.2.5);  Vsw = (Asw/s)·0,9·d·fywd·(sen α + cos α), α = 90° (espiral tratada como
    estribo vertical — o ganho de inclinação é desprezado, D-93), fywd = fywk/γs ≤ 435 MPa;
- 17.4.1.1.1 — armadura transversal mínima: ρsw = Asw/(bw·s·sen α) ≥ 0,2·fctm/fywk;
- 18.3.3.2 — espaçamento máximo dos estribos: s ≤ 0,6·d ≤ 300 mm se VSd ≤ 0,67·VRd2;
  s ≤ 0,3·d ≤ 200 mm se VSd > 0,67·VRd2; Ø_t ≥ 5 mm e ≤ bw/10;
- 18.4.3 — estribos de pilares: Ø_t ≥ 5 mm e ≥ Ø/4 (Ø da barra longitudinal); espaçamento ≤ 200 mm,
  ≤ menor dimensão da seção (D) e ≤ 24·Ø (CA-25) ou 12·Ø (CA-50). A exceção Ø_t < Ø/4 com
  s ≤ 90 000·Ø_t²/(Ø·fyk) não é usada (a entrada já bloqueia Ø_t < Ø/4, D-84).

Seção circular (a NBR 6118 não define bw, d nem a eficiência da espiral — D-73, D-93):
- leitura (a), Feltham, I., "Shear in reinforced concrete piles and circular columns", The
  Structural Engineer, v. 82, n. 11, 2004: bw = D, d = 0,45·D + 0,64·r_s;
- leitura (b), seção quadrada de MESMA ÁREA: lado a = D·√π/2 (a² = π·D²/4), bw = a,
  d = a − (c + Ø_t + Ø/2) — mesmo cobrimento até o centro da barra que na seção circular;
- VRd2 e VRd3 = a MENOR das duas leituras (cada leitura com o seu bw e d; D-73);
- espiral: Asw,ef = 2·A_barra·(π/4)·cos β por passo s. O π/4 é a eficiência do anel circular em
  relação ao estribo de 2 ramos de mesmo braço (dedução no teste: Σ Asw1·fyw·sen φ ao longo da
  fissura a 45° → (π/4)·2·Asw1·fyw·2r/s; resultado coincidente com Turmo, Ramos e Aparicio,
  Engineering Structures 31, 2009 — a conferir); cos β tira a parcela da força da hélice
  inclinada fora do plano da seção (tan β = s/(2π·r_esp)); sem ganho de confinamento (D-73);
- mínimo (17.4.1.1.1) com bw = D (o maior bw das leituras) e Asw,ef; espaçamentos 0,6·d / 0,3·d
  (18.3.3.2) com o MENOR d das leituras e VRd2 adotado (o menor) — conservadores (D-93).

Hipóteses e escolhas: docs/DUVIDAS.md D-73, D-93.
"""
import math

from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE, NAO_VERIFICADO = EST.ATENDE, EST.NAO_ATENDE, EST.NAO_VERIFICADO
TOL = 1e-9

FYWD_MAX = 435000.            # kPa, NBR 6118:2026, 17.4.2.2: fywd ≤ 435 MPa
VRD2_COEF = .27               # NBR 6118:2026, 17.4.2.2 (modelo I)
VC0_COEF = .6                 # NBR 6118:2026, 17.4.2.2: Vc0 = 0,6·fctd·bw·d
Z_COEF = .9                   # NBR 6118:2026, 17.4.2.2: braço 0,9·d
RHO_SW_COEF = .2              # NBR 6118:2026, 17.4.1.1.1: ρsw ≥ 0,2·fctm/fywk
PHI_T_MIN = 5.                # mm, NBR 6118:2026, 18.3.3.2 e 18.4.3
PHI_T_RAZAO_LONG = 1 / 4      # NBR 6118:2026, 18.4.3: Ø_t ≥ Ø/4
PHI_T_RAZAO_BW = 1 / 10       # NBR 6118:2026, 18.3.3.2: Ø_t ≤ bw/10
S_MAX_PILAR = .20             # m, NBR 6118:2026, 18.4.3
S_PILAR_CA25, S_PILAR_CA50 = 24., 12.   # × Ø longitudinal, NBR 6118:2026, 18.4.3
LIMIAR_VRD2 = .67             # NBR 6118:2026, 18.3.3.2
S_MAX_V_BAIXO, S_MAX_V_ALTO = .30, .20  # m, NBR 6118:2026, 18.3.3.2
EFICIENCIA_ANEL = math.pi / 4  # anel circular × 2 ramos (D-93)

BITOLAS_ESPIRAL = (5., 6.3, 8., 10., 12.5)   # mm (NBR 7480) para a sugestão
PASSOS_SUGESTAO = tuple(round(.05 + .025 * k, 4) for k in range(7))   # 5 a 20 cm (D-93)

NOMES = {'feltham': '(a) Feltham: bw = D, d = 0,45·D + 0,64·r_s',
         'quadrado': '(b) quadrado de mesma área: bw = a = D·√π/2, d = a − (c + Ø_t + Ø/2)'}

FONTE_VRD2 = ('NBR 6118:2026, 17.4.2.2 (modelo I: VRd2 = 0,27·αv2·fcd·bw·d); bw/d da seção circular '
              '— menor entre Feltham (2004) e quadrado de mesma área (D-73, D-93)')
FONTE_VRD3 = ('NBR 6118:2026, 17.4.2.2 (VRd3 = Vc0 + Vsw, Vc0 = 0,6·fctd·bw·d, Vsw = (Asw/s)·0,9·d·'
              'fywd, fywd ≤ 435 MPa); espiral com (π/4)·cos β, sem confinamento (D-73, D-93)')
FONTE_MIN = ('NBR 6118:2026, 17.4.1.1.1 (ρsw = Asw/(bw·s) ≥ 0,2·fctm/fywk); bw = D e Asw,ef da '
             'espiral (D-93)')
FONTE_PHI = 'NBR 6118:2026, 18.4.3 (Ø_t ≥ 5 mm e ≥ Ø/4) e 18.3.3.2 (Ø_t ≤ bw/10)'
FONTE_LIVRE_ESPIRAL = ('Espaçamento livre entre voltas da espiral s − Ø_t ≥ critério '
                       '`espacamento_livre_min_estaca` (o mesmo das barras longitudinais, D-140): '
                       'concretagem sem vibração/sob fluido — EN 1536:2010+A1:2015, 7.5.2; FHWA GEC 10 '
                       '(≥ 5·dmáx também entre espiras); a conferir — hipótese conservadora (D-142)')
VERIF_LIVRE_ESPIRAL = 'Espiral — espaçamento livre entre voltas'
FONTE_PASSO = ('NBR 6118:2026, 18.4.3 (s ≤ 200 mm, ≤ D, ≤ 12·Ø CA-50 / 24·Ø CA-25) e 18.3.3.2 '
               '(s ≤ 0,6·d ≤ 300 mm ou 0,3·d ≤ 200 mm conforme VSd/VRd2; menor d — D-93)')

_n, _phi_txt = SC._n, SC._phi_txt


def _check(verificacao, estado, valor, limite, detalhe, fonte, memoria=None, **extra):
    return SC._check(verificacao, estado, valor, limite, detalhe, fonte, memoria, **extra)


# ============================================================================= geometria
def raio_espiral(D, cobrimento, phi_espiral):
    """r_esp = D/2 − c − Ø_t/2 (m): raio do eixo da barra da espiral."""
    return D / 2. - cobrimento - phi_espiral / 2000.


def leituras(D, r_s, cobrimento, phi_espiral, phi):
    """bw e d (m) das duas leituras da seção circular (D-73, D-93):
    (a) Feltham (2004): bw = D, d = 0,45·D + 0,64·r_s;
    (b) quadrado de mesma área: a = D·√π/2, bw = a, d = a − (c + Ø_t + Ø/2)."""
    a = D * math.sqrt(math.pi) / 2.
    return {'feltham': dict(bw=D, d=.45 * D + .64 * r_s),
            'quadrado': dict(bw=a, d=a - (cobrimento + phi_espiral / 1000. + phi / 2000.))}


def espiral_efetiva(phi_espiral, passo, r_esp):
    """Área efetiva da espiral por passo (D-93): Asw,ef = 2·A_barra·(π/4)·cos β,
    tan β = s/(2π·r_esp) (ângulo da hélice com o plano da seção). Devolve {A_barra, tan_beta,
    cos_beta, Asw_ef (m²), Asw_s (m²/m)}."""
    A = SC.area_barra(phi_espiral)
    tb = passo / (2. * math.pi * r_esp)
    cb = 1. / math.sqrt(1. + tb * tb)
    Asw = 2. * A * EFICIENCIA_ANEL * cb
    return dict(A_barra=A, tan_beta=tb, cos_beta=cb, Asw_ef=Asw, Asw_s=Asw / passo)


# ============================================================================= resistências
def fywd(fywk, gamma_s):
    """fywd = fywk/γs ≤ 435 MPa (NBR 6118:2026, 17.4.2.2); kPa."""
    return min(fywk / gamma_s * 1000., FYWD_MAX)


def resistencias(bw, d, Asw_s, fck, fywk, gamma_c, gamma_s):
    """Modelo de cálculo I, N = 0 (NBR 6118:2026, 17.4.2.2): VRd2, Vc = Vc0, Vsw (α = 90°), VRd3
    (kN), com Asw_s (m²/m)."""
    av2 = 1. - fck / 250.
    fcd = fck / gamma_c * 1000.
    ftd = DM.fctd(fck, gamma_c) * 1000.
    fy = fywd(fywk, gamma_s)
    V2 = VRD2_COEF * av2 * fcd * bw * d
    Vc = VC0_COEF * ftd * bw * d
    Vsw = Asw_s * Z_COEF * d * fy * (math.sin(math.pi / 2) + math.cos(math.pi / 2))
    return dict(bw=bw, d=d, alpha_v2=av2, fcd=fcd, fctd=ftd, fywd=fy, VRd2=V2, Vc=Vc, Vsw=Vsw,
                VRd3=Vc + Vsw)


def asw_s_min(fck, fywk, bw):
    """(Asw/s)mín = 0,2·fctm/fywk·bw (m²/m; NBR 6118:2026, 17.4.1.1.1, α = 90°)."""
    return RHO_SW_COEF * DM.fctm(fck) / fywk * bw


def passo_max_pilar(D, phi, fyk):
    """NBR 6118:2026, 18.4.3: s ≤ 200 mm, ≤ menor dimensão (D) e ≤ 24·Ø (CA-25) ou 12·Ø (CA-50);
    aço com fyk > 250 MPa (CA-50, CA-60) usa 12·Ø (conservador, D-93). m."""
    k = S_PILAR_CA25 if fyk <= 250. + TOL else S_PILAR_CA50
    return min(S_MAX_PILAR, D, k * phi / 1000.)


def passo_max_cortante(VSd, VRd2, d):
    """NBR 6118:2026, 18.3.3.2: VSd ≤ 0,67·VRd2 → 0,6·d ≤ 300 mm; senão 0,3·d ≤ 200 mm. m."""
    if abs(VSd) <= LIMIAR_VRD2 * VRd2 + TOL:
        return min(.6 * d, S_MAX_V_BAIXO)
    return min(.3 * d, S_MAX_V_ALTO)


def _avaliar(VSd, D, phi, cobrimento, phi_espiral, passo, fck, fyk, gamma_c, gamma_s, fywk,
             fck_fct=None, s_execucao=None):
    """Todas as grandezas de uma espiral (sem montar checks). `s_execucao` (m; None = sem a regra):
    espaçamento livre mínimo entre voltas, passo − Ø_t ≥ s_execucao (D-142)."""
    rs = SC.raio_barras(D, cobrimento, phi_espiral, phi)
    re = raio_espiral(D, cobrimento, phi_espiral)
    esp = espiral_efetiva(phi_espiral, passo, re)
    lei = {k: resistencias(g['bw'], g['d'], esp['Asw_s'], fck, fywk, gamma_c, gamma_s)
           for k, g in leituras(D, rs, cobrimento, phi_espiral, phi).items()}
    g2 = min(lei, key=lambda k: lei[k]['VRd2'])
    g3 = min(lei, key=lambda k: lei[k]['VRd3'])
    V2, V3 = lei[g2]['VRd2'], lei[g3]['VRd3']
    bw_max = max(v['bw'] for v in lei.values())
    bw_min = min(v['bw'] for v in lei.values())
    d_min = min(v['d'] for v in lei.values())
    # mínimo com o fck real do material (mais fctm → mais espiral; item 8.13, D-95)
    amin = asw_s_min(fck if fck_fct is None else fck_fct, fywk, bw_max)
    phi_t_min = max(PHI_T_MIN, PHI_T_RAZAO_LONG * phi)
    phi_t_max = PHI_T_RAZAO_BW * bw_min * 1000.
    sp = passo_max_pilar(D, phi, fyk)
    sv = passo_max_cortante(VSd, V2, d_min)
    smax = min(sp, sv)
    livre = passo - phi_espiral / 1000.          # entre voltas (D-142)
    ok = dict(VRd2=VSd <= V2 + TOL, VRd3=VSd <= V3 + TOL, minima=esp['Asw_s'] >= amin - TOL,
              phi=phi_t_min - TOL <= phi_espiral <= phi_t_max + TOL, passo=passo <= smax + TOL,
              livre=s_execucao is None or livre >= s_execucao - TOL)
    return dict(VSd=VSd, r_s=rs, r_esp=re, espiral=esp, leituras=lei, governa_VRd2=g2,
                governa_VRd3=g3, VRd2=V2, VRd3=V3, Asw_s_min=amin, bw_minimo=bw_max, d_min=d_min,
                phi_t_min=phi_t_min, phi_t_max=phi_t_max, s_max_pilar=sp, s_max_cortante=sv,
                s_max=smax, ok=ok, atende=all(ok.values()), livre_espiral=livre,
                s_execucao=s_execucao,
                alpha_v2=lei[g2]['alpha_v2'], fywd=lei[g2]['fywd'])


# ============================================================================= sugestão
def sugerir_espiral(VSd, D, phi, cobrimento, fck, fyk, gamma_c, gamma_s, fywk=None,
                    bitolas=BITOLAS_ESPIRAL, passos=PASSOS_SUGESTAO, fck_fct=None,
                    s_execucao=None):
    """Espiral (Ø_t, passo) de MENOR consumo 2·A/s (empate: maior passo) que atende a todos os
    checks (VRd2, VRd3, mínimo, Ø_t, passo máximo) — Ø_t das `bitolas`, passo de 5 a 20 cm em
    2,5 cm (D-93). Cada candidato recalcula r_s (a espiral muda a posição das barras). Com
    `s_execucao` (m), só passos com s − Ø_t ≥ s_execucao (D-142). None se nenhuma atende (p. ex.
    VSd > VRd2: só D ou fck resolvem)."""
    fywk = fyk if fywk is None else fywk
    melhor = None
    for pt in bitolas:
        try:
            SC.raio_barras(D, cobrimento, pt, phi)
        except ValueError:
            continue
        for s in passos:
            av = _avaliar(abs(VSd), D, phi, cobrimento, pt, s, fck, fyk, gamma_c, gamma_s, fywk,
                          fck_fct, s_execucao)
            if not av['atende']:
                continue
            cons = 2. * SC.area_barra(pt) / s
            if melhor is None or cons < melhor['consumo'] - 1e-12 or (
                    abs(cons - melhor['consumo']) <= 1e-12 and s > melhor['passo']):
                melhor = dict(diameter=pt, passo=s, consumo=cons, Asw_s=av['espiral']['Asw_s'],
                              VRd2=av['VRd2'], VRd3=av['VRd3'])
    return melhor


# ============================================================================= verificação
def verificar_cortante(VSd, D, phi, cobrimento, phi_espiral, passo, fck, fyk, gamma_c, gamma_s,
                       fywk=None, sugerir=True, fck_fct=None, s_execucao=None):
    """Cortante da estaca circular (N = 0) e checks da espiral informada (Ø_t mm, passo m) contra
    VSd (kN por estaca, módulo). fywk (MPa) da espiral; padrão = fyk dos materiais. phi = Ø
    longitudinal (mm). Devolve {estado, VSd, VRd2, VRd3, governa_VRd2, governa_VRd3, leituras,
    espiral, Asw_s_min, checks, sugestao, ...}. `fck_fct` = fck do fctm do mínimo (padrão: fck;
    no trecho, o fck real do material — D-95). `s_execucao` (m; None = sem o check): espaçamento
    livre mínimo entre voltas da espiral (D-142) — check próprio e filtro da sugestão."""
    fywk = fyk if fywk is None else fywk
    VSd = abs(VSd)
    av = _avaliar(VSd, D, phi, cobrimento, phi_espiral, passo, fck, fyk, gamma_c, gamma_s, fywk,
                  fck_fct, s_execucao)
    lei, esp, ok = av['leituras'], av['espiral'], av['ok']
    esp_txt = f'Ø{_phi_txt(phi_espiral)} c/{_n(passo * 100, 1).replace(",0", "")}'
    mem = [f"Seção circular D = {_n(D * 100, 1)} cm, r_s = {_n(av['r_s'] * 100, 2)} cm, "
           f"r_esp = {_n(av['r_esp'] * 100, 2)} cm, espiral {esp_txt}, N = 0 (Vc = Vc0)",
           f"αv2 = 1 − fck/250 = {_n(av['alpha_v2'], 3)}; fctd = "
           f"{_n(lei['feltham']['fctd'] / 1000, 3)} MPa; fywd = {_n(av['fywd'] / 1000, 1)} MPa"]
    for k in ('feltham', 'quadrado'):
        L = lei[k]
        mem.append(f"{NOMES[k]}: bw = {_n(L['bw'] * 100, 2)} cm, d = {_n(L['d'] * 100, 2)} cm → "
                   f"VRd2 = {_n(_U.vt(L['VRd2'], 'forca'), _U.ct(1))}, Vc = {_n(_U.vt(L['Vc'], 'forca'), _U.ct(1))}, Vsw = {_n(_U.vt(L['Vsw'], 'forca'), _U.ct(1))}, "
                   f"VRd3 = {_n(_U.vt(L['VRd3'], 'forca'), _U.ct(1))} {_U.ut('forca')}")
    mem_e = [f"Espiral: A = {_n(esp['A_barra'] * 1e4, 3)} cm², tan β = s/(2π·r_esp) = "
             f"{_n(esp['tan_beta'], 4)}, cos β = {_n(esp['cos_beta'], 4)}; Asw,ef = 2·A·(π/4)·cos β "
             f"= {_n(esp['Asw_ef'] * 1e4, 3)} cm² → Asw,ef/s = {_n(esp['Asw_s'] * 1e4, 3)} cm²/m "
             '(sem ganho de confinamento — D-73, D-93)']
    checks = [
        _check('Cortante — biela (VRd2)', DM._estado(ok['VRd2']), VSd, av['VRd2'],
               f"VSd = {_n(_U.vt(VSd, 'forca'), _U.ct(1))} {_U.ut('forca')} ≤? VRd2 = {_n(_U.vt(av['VRd2'], 'forca'), _U.ct(1))} {_U.ut('forca')} (menor leitura: "
               f"{NOMES[av['governa_VRd2']]})"
               + ('' if ok['VRd2'] else ' — aumentar D ou fck'), FONTE_VRD2, mem,
               governa=av['governa_VRd2']),
        _check('Cortante — tração diagonal (VRd3)', DM._estado(ok['VRd3']), VSd, av['VRd3'],
               f"VSd = {_n(_U.vt(VSd, 'forca'), _U.ct(1))} {_U.ut('forca')} ≤? VRd3 = Vc + Vsw = {_n(_U.vt(av['VRd3'], 'forca'), _U.ct(1))} {_U.ut('forca')} (menor leitura: "
               f"{NOMES[av['governa_VRd3']]})", FONTE_VRD3, mem + mem_e,
               governa=av['governa_VRd3']),
        _check('Cortante — armadura transversal mínima', DM._estado(ok['minima']), esp['Asw_s'],
               av['Asw_s_min'],
               f"Asw,ef/s = {_n(esp['Asw_s'] * 1e4, 3)} cm²/m ≥? 0,2·fctm/fywk·bw = "
               f"{_n(av['Asw_s_min'] * 1e4, 3)} cm²/m (bw = D)", FONTE_MIN, mem_e),
        _check('Espiral — diâmetro', DM._estado(ok['phi']), phi_espiral, av['phi_t_min'],
               f"Ø_t = {_phi_txt(phi_espiral)} mm; ≥ máx(5 mm; Ø/4 = {_n(phi / 4, 2)} mm) = "
               f"{_n(av['phi_t_min'], 2)} mm e ≤ bw/10 = {_n(av['phi_t_max'], 1)} mm",
               FONTE_PHI, phi_t_max=av['phi_t_max']),
        _check('Espiral — passo máximo', DM._estado(ok['passo']), passo, av['s_max'],
               f"s = {_n(passo * 1000, 0)} mm ≤? mín(18.4.3: {_n(av['s_max_pilar'] * 1000, 0)} mm; "
               f"18.3.3.2: {_n(av['s_max_cortante'] * 1000, 0)} mm) = {_n(av['s_max'] * 1000, 0)} mm",
               FONTE_PASSO, s_max_pilar=av['s_max_pilar'], s_max_cortante=av['s_max_cortante']),
    ]
    if s_execucao is not None:
        lv = av['livre_espiral']
        det = (f"espaçamento livre entre voltas da espiral s − Ø_t = {_n(lv * 1000, 0)} mm ≥? "
               f"{_n(s_execucao * 1000, 0)} mm (concretagem submersa/sem vibração — EN 1536 7.5.2, a "
               f"conferir)" if ok['livre'] else
               f"espaçamento livre entre voltas da espiral {_n(lv * 1000, 0)} mm < "
               f"{_n(s_execucao * 1000, 0)} mm (concretagem submersa/sem vibração — EN 1536 7.5.2, a "
               f"conferir) — usar bitola maior com passo maior")
        checks.append(_check(VERIF_LIVRE_ESPIRAL, DM._estado(ok['livre']), lv, s_execucao, det,
                             FONTE_LIVRE_ESPIRAL))
    estado = EST.pior_estado(c['estado'] for c in checks)
    sug = None
    if sugerir and estado != ATENDE:
        sug = sugerir_espiral(VSd, D, phi, cobrimento, fck, fyk, gamma_c, gamma_s, fywk,
                              fck_fct=fck_fct, s_execucao=s_execucao)
        if sug is not None:
            sug['reverificar_flexao'] = abs(sug['diameter'] - phi_espiral) > TOL
            checks[1]['sugestao'] = sug
    return dict(av, estado=estado, checks=checks, sugestao=sug, fywk=fywk)


# ============================================================================= trecho
def cortante_trecho(segment, esf=None, fck=None, gamma_c=None, fywk=None, **kw):
    """Cortante da estaca de um trecho CORTINA validado: VSd = Vd por estaca dos esforços do item
    8.7 (envoltória; `esforcos.esforcos_trecho`, ou `esf` dado), D, Ø, cobrimento e espiral do
    bloco `cortina`, materiais do trecho. fck e γc de cálculo pelos limites do processo executivo
    da NBR 6122:2022 (item 8.13, `processo.parametros_estruturais`; mínimo da espiral com o fck
    real — D-71, D-95); `fck`/`gamma_c` dados substituem esses valores; `fywk` da espiral (padrão:
    fyk). kw → esforcos_trecho."""
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    from estructo.fundacoes.cortinas.motor.cortina import processo as PR
    c, m = segment['cortina'], segment['materials']
    a = c['armadura']
    esf = ES.esforcos_trecho(segment, **kw) if esf is None else esf
    par = PR.parametros_estruturais(segment, fck=fck, gamma_c=gamma_c)
    fck, gamma_c = par['fck_calc'], par['gamma_c_calc']
    if esf.estado != ATENDE or esf.estaca is None:
        msg = 'Cortante da estaca não verificado: esforços por estaca indisponíveis. ' + esf.mensagem
        ck = _check('Cortante — tração diagonal (VRd3)', NAO_VERIFICADO, None, None, msg, FONTE_VRD3)
        return dict(estado=NAO_VERIFICADO, VSd=None, VRd2=None, VRd3=None, checks=[ck],
                    sugestao=None, mensagem=msg, parametros=par)
    r = verificar_cortante(esf.estaca['Vd'], c['D'], a['diameter'], a['cobrimento'],
                           a['espiral']['diameter'], a['espiral']['passo'], fck, m['fyk'],
                           gamma_c, m['gamma_s'], fywk=fywk, fck_fct=par['fck_minimos'],
                           s_execucao=SC.espacamento_livre_execucao(segment))
    r['parametros'] = par
    for ck in r['checks'][:1]:
        ck['memoria'].insert(0, PR.memoria_processo(par))
    r['mensagem'] = (f"VSd = {_n(_U.vt(r['VSd'], 'forca_estaca'), _U.ct(1))} {_U.ut('forca_estaca')} (z = {_n(esf.z_Vmax)} m), VRd2 = "
                     f"{_n(_U.vt(r['VRd2'], 'forca'), _U.ct(1))}, VRd3 = {_n(_U.vt(r['VRd3'], 'forca'), _U.ct(1))} {_U.ut('forca')}: {r['estado']}.")
    return r
