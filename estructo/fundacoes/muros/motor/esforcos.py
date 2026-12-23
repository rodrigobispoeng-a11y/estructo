"""Esforços solicitantes no fuste e na base do muro em L (item 4.5) — cálculo puro, sem Streamlit.

Unidades: kN, m, kPa; esforços por metro de muro (V em kN/m, M em kN·m/m).

Convenções (CLAUDE.md, murocalc/project.py): x horizontal apontando para o aterro, y vertical
para cima, origem na aresta inferior da base do lado externo. Hipóteses e escolhas normativas
em docs/DUVIDAS.md D-34.

FUSTE — console vertical engastado no topo da base (Moliterno, *Caderno de Muros de Arrimo*;
Marchetti, *Muros de Arrimo*; Bowles, *Foundation Analysis and Design*, 5ª ed., cap. 12; Das,
*Principles of Foundation Engineering*, 7ª ed., cap. 8: "the stem is designed as a cantilever"):
- seção crítica (flexão E cortante) na face superior da base, y = h (engaste). A cortante NÃO é
  reduzida para a seção a d (ou d/2) da face: a ligação fuste-base é um nó de pórtico, não um
  apoio direto com biela comprimida (NBR 6118:2026, 17.4.1.2.1, só para apoio direto) — a
  favor da segurança (D-34). As funções aceitam qualquer y para o 4.6/4.7 avaliarem outras
  seções;
- carga = diagrama de pressões HORIZONTAIS NA FACE DO FUSTE (não no plano virtual x = B), de
  y = h_solo (superfície junto ao fuste, onde parte o terrapleno — D-09) até y = h: altura
  carregada H_f = h_solo − h. Prática usual (Moliterno; Marchetti; Bowles cap. 12): Rankine na
  face, Ka = ka_rankine(φ', β), sobrecarga Ka·q, água γw·(z − z_w) (D-29), camadas (D-29);
  componente horizontal tomada igual à pressão inteira (ω = 0 — a favor da segurança: Ka·cos β
  seria menor com β > 0; o atrito vertical na face comprime o fuste e é desprezado). Com o
  método de Coulomb escolhido em Critérios calcula-se também Coulomb NA FACE REAL do fuste (θ da
  face do aterro, δ do usuário, componente horizontal σ·cos(θ + δ)) e vale o diagrama de MAIOR
  momento no engaste (o Coulomb na face inclinada, θ > 0, pode passar o Rankine). Coesão
  desprezada (D-28). O peso do solo sobre a face inclinada do fuste trapezoidal (comprime e
  alivia a flexão) é desprezado;
- M(y) > 0 traciona a face do ATERRO (tardoz); V(y) > 0 no sentido do empuxo (para fora do
  aterro). N(y) = peso próprio do fuste acima de y (compressão, informativo; a favor da
  segurança desprezá-lo na flexão).
- d(y) = t(y) − c_solo − Ø_distribuição − Ø_principal/2 (barras de distribuição por FORA,
  hipótese conservadora — D-34); o fuste trapezoidal só muda t(y) e d(y).

BASE — ponta e talão como consoles engastados nas faces do fuste (Das, cap. 8; Bowles cap. 12;
Moliterno):
- ponta: x de 0 a a, engaste em x = a; talão (só L-INT): x de a + t_base a B, engaste em
  x = a + t_base. L-EXT (divisa): só ponta (de 0 a B − t_base);
- cargas: reação do solo = tensão de contato TOTAL σ'(x) + u(x) para cima, com σ' da
  distribuição linear do 4.4b (`estabilidade.distribuicao_tensoes`: trapezoidal ou base
  parcialmente comprimida) e u da subpressão (`empuxo.subpressao_base`, D-29/D-30); para baixo:
  peso próprio da base (e do dente, na parte sob o console), solo sobre o talão (só a parte com
  x >= face do fuste; γ/γsat por faixa de NA e camada, D-30), sobrecarga sobre o talão e a
  componente vertical Ev do empuxo no plano x = B (L-INT; Das: Pv no fim do talão). Solo sobre
  a ponta desprezado na carga E na reação (D-10; a favor da segurança na ponta);
- M > 0 traciona a face INFERIOR, M < 0 traciona a face SUPERIOR (o talão normalmente tem
  M < 0, a ponta M > 0); V = resultante das cargas do console para cima (> 0: domina a reação);
- seção crítica na face do fuste para M e V (sem redução a d — D-34).

COMBINAÇÕES (NBR 8681:2003; NBR 6118:2026, 11.7 e Tab. 11.1/11.2; D-34):
- ELU normal: permanentes (peso do concreto, peso do solo) γg = 1,4 desfavorável / 1,0
  favorável (NBR 6118:2026, Tab. 11.1); empuxo de terra (ação permanente direta, NBR 6118:2026,
  11.3.2) com campo PRÓPRIO γe = 1,4 / 1,0 (NBR 6118:2026, Tab. 11.1, permanentes agrupadas —
  decisão do engenheiro em 2026-10-22, D-34; o 1,5 da NBR 8681:2003 para empuxos considerados
  separadamente se obtém alterando `gamma_earth`); a sobrecarga e o seu empuxo seguem
  γq (variável); água
  (empuxo hidrostático e subpressão no NA de cálculo) γw = 1,4 / 1,0 (hipótese conservadora,
  D-34); sobrecarga variável γq = 1,4 desfavorável / 0 favorável; cunha de solo da divisa
  (D-08/D-30: só onde desfavorável) γg / 0;
- ELS (Fd,ser = ΣFgk + ψ·Fqk, NBR 6118:2026, 11.8.3): rara (ψ = 1), frequente (ψ1, ELS-W —
  NBR 6118:2026, 13.4.2/Tab. 13.4) e quase permanente (ψ2);
- favorável × desfavorável POR ESFORÇO: no fuste todas as ações empurram para o mesmo lado →
  fatores máximos. Na base cada grupo de ações recebe, independentemente, o seu fator
  favorável ou desfavorável; para cada combinação de fatores a reação do solo é RECALCULADA com
  as cargas majoradas (equilíbrio da seção inteira) e os esforços na ponta e no talão são
  envoltos (máximo e mínimo) em todas elas. Isso contém o "γf único × esforço característico"
  (todos os fatores desfavoráveis) e o "majorar o caso de estabilidade inteiro"; é a opção mais
  conservadora das duas usuais (D-34). Grupos separados: peso do concreto, peso do solo, empuxo
  do solo, água, empuxo da sobrecarga, sobrecarga vertical, cunha da divisa (empuxo e peso do
  solo como ações distintas — mais conservador que o "single source" do Eurocódigo 7, D-34);
- resultante fora da base numa combinação de ELU (N > 0, |e| >= B/2): reação concentrada na
  borda do lado da resultante (limite do triângulo parcialmente comprimido) + aviso; N <= 0:
  sem reação + aviso.
"""
import copy
import itertools
import math

from estructo.fundacoes.muros.motor import armadura as _AR
from estructo.fundacoes.muros.motor import empuxo as _E
from estructo.fundacoes.muros.motor import estabilidade as _S
from estructo.fundacoes.muros.motor import secao as _G
from estructo.fundacoes.muros.motor import unidades as _U  # item 8.78b: textos no sistema da tela

COMBINACOES = ('ELU', 'RARA', 'FREQUENTE', 'QUASE_PERMANENTE')

G_CONCRETO = 'peso_concreto'
G_SOLO = 'peso_solo'
G_EMPUXO = 'empuxo_solo'
G_AGUA = 'agua'
G_Q_EMPUXO = 'sobrecarga_empuxo'
G_Q_VERTICAL = 'sobrecarga_vertical'
G_CUNHA = 'cunha_divisa'
# natureza de cada grupo: g = permanente (fav./desfav.); e = empuxo de terra (permanente com
# campo próprio, padrão 1,4 — D-34); w = água; q = variável (0/desfav.);
# g0 = permanente só onde desfavorável (0/desfav. — D-08/D-30)
NATUREZA = {G_CONCRETO: 'g', G_SOLO: 'g', G_EMPUXO: 'e', G_AGUA: 'w', G_Q_EMPUXO: 'q',
            G_Q_VERTICAL: 'q', G_CUNHA: 'g0'}
_GRUPO_FORCA = dict(concreto_base=G_CONCRETO, concreto_fuste=G_CONCRETO, concreto_contrafortes=G_CONCRETO,
                    concreto_dente=G_CONCRETO, solo_talao=G_SOLO,
                    sobrecarga_talao=G_Q_VERTICAL, sobrecarga_cunha_divisa=G_Q_VERTICAL,
                    solo_cunha_divisa=G_CUNHA)
_TOL = 1e-12


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


# ============================================================================= combinações
def fatores_possiveis(criteria, combinacao):
    """{natureza: (fatores possíveis)} da combinação (NBR 8681:2003; NBR 6118:2026, Tab. 11.1 e
    11.2; D-34). ELU: g (γg_fav, γg), e = empuxo de terra (γe_fav, γe; padrão 1,0/1,4 — NBR
    6118:2026, Tab. 11.1, decisão do engenheiro em 2026-10-22, D-34),
    w (γw_fav, γw), q (0, γq), g0 (0, γg). ELS: permanentes, empuxo e água 1,0; q (0, ψ) com
    ψ = 1 (rara), ψ1 (frequente), ψ2 (quase permanente); g0 (0, 1)."""
    c = criteria
    if combinacao == 'ELU':
        out = dict(g=(c['gamma_g_fav'], c['gamma_g']),
                   e=(c['gamma_earth_fav'], c['gamma_earth']), w=(c['gamma_water_fav'], c['gamma_water']),
                   q=(0., c['gamma_q']), g0=(0., c['gamma_g']))
    elif combinacao in ('RARA', 'FREQUENTE', 'QUASE_PERMANENTE'):
        psi = dict(RARA=1., FREQUENTE=c['psi1'], QUASE_PERMANENTE=c['psi2'])[combinacao]
        out = dict(g=(1.,), e=(1.,), w=(1.,), q=(0., psi), g0=(0., 1.))
    else:
        raise ValueError(f"Combinação deve ser uma de: {', '.join(COMBINACOES)}.")
    return {k: tuple(sorted(set(v))) for k, v in out.items()}


def fatores_fuste(criteria, combinacao):
    """Fatores do fuste: todas as ações horizontais são desfavoráveis (mesmo sentido) — o maior
    fator de cada grupo: {empuxo_solo, sobrecarga_empuxo, agua}."""
    fp = fatores_possiveis(criteria, combinacao)
    return {G_EMPUXO: max(fp['e']), G_Q_EMPUXO: max(fp['q']), G_AGUA: max(fp['w'])}


# ============================================================================= carga no topo (Estructo, P.6c9c3)
def topo_entradas(segment):
    """[{natureza ('g' | 'q'), N_max, N_min, M_max, M_min}] das peças apoiadas no topo
    (`segment['cargas_topo']`, os valores por metro da D-381: picos e mínimos ao longo do muro; sem eles, a média),
    uma por caso, cada uma com o seu fator (sem somar casos, para não anular sinais). N > 0 para baixo;
    M > 0 traciona a face do aterro."""
    out = []
    for c in segment.get('cargas_topo') or ():
        N, M = float(c.get('N', 0.)), float(c.get('M', 0.))
        e = dict(natureza='g' if c.get('permanente', True) else 'q',
                 N_max=float(c.get('N_max', N)), N_min=float(c.get('N_min', N)),
                 M_max=float(c.get('M_max', M)), M_min=float(c.get('M_min', M)))
        if max(abs(e[k]) for k in ('N_max', 'N_min', 'M_max', 'M_min')) > _TOL:
            out.append(e)
    return out


def topo_no_fuste(entradas, criteria, combinacao):
    """(ΔM_max, ΔM_min) de cálculo do binário das peças no topo do fuste (constante ao longo do fuste) na combinação:
    cada caso com o fator desfavorável onde o seu M aumenta o esforço da face (M_max > 0 para o aterro, M_min < 0 para
    a face livre) e o favorável onde alivia (NBR 8681; D-34: fator por grupo de ação)."""
    fp = fatores_possiveis(criteria, combinacao)
    dmax = dmin = 0.
    for e in entradas:
        nat = fp[e['natureza']]
        dmax += (max(nat) if e['M_max'] > 0 else min(nat)) * e['M_max']
        dmin += (max(nat) if e['M_min'] < 0 else min(nat)) * e['M_min']
    return dmax, dmin


def topo_tracao(entradas, criteria, combinacao):
    """Tração de cálculo (kN/m, >= 0) das peças no topo do fuste na combinação (P.6c9d, D-2720): cada caso com o seu
    menor N por metro, o fator desfavorável onde ele traciona e o favorável onde comprime; 0 se a soma não traciona. O
    peso próprio do fuste, que alivia, fica fora (a favor da segurança)."""
    fp = fatores_possiveis(criteria, combinacao)
    n = sum((max(fp[e['natureza']]) if e['N_min'] < 0 else min(fp[e['natureza']])) * e['N_min'] for e in entradas)
    return -n if n < -_TOL else 0.


def topo_resultantes(topo, fp):
    """[(V, Mv)] de cálculo das peças no topo que podem governar a base ou as estacas, com `topo` = {entradas, x_c} de
    `preparar_base` e os fatores possíveis `fp` (P.6c9d, D-2720). Mv = N·x_c − M (M > 0 traciona o aterro e tira braço em
    torno da ponta). Cada caso contribui com um dos pontos γ·(N, M), N e M o maior ou o menor ao longo do muro sem
    concomitância (D-381), γ o favorável ou o desfavorável, e os casos somam em qualquer combinação. As peças não
    carregam console nenhum: só a resultante importa, e bastam os vértices do casco convexo das somas (soma de
    Minkowski): em cada direção, o ponto extremo de cada caso. São da ordem do número de casos, e não 2^n.
    Vale onde a reação é linear na resultante (estacas, bloco e a base com a resultante dentro dela). Com a resultante
    fora da base ou N ≤ 0 a reação deixa de ser linear e o produto inteiro pode dar mais; o muro já não atende à
    estabilidade e sai o aviso de revê-la."""
    if not topo:
        return [(0., 0.)]
    x_c = topo['x_c']
    pontos = [sorted({(g * N, g * (N * x_c - M)) for g in fp[e['natureza']]
                      for N in (e['N_max'], e['N_min']) for M in (e['M_max'], e['M_min'])}) for e in topo['entradas']]
    ang = sorted({round(math.atan2(q[1] - p[1], q[0] - p[0]) % math.pi, 12)
                  for ps in pontos for p, q in itertools.combinations(ps, 2) if math.dist(p, q) > _TOL})
    ang += [a + math.pi for a in ang]
    if not ang:                                       # um ponto só por caso
        return [(sum(ps[0][0] for ps in pontos), sum(ps[0][1] for ps in pontos))]
    out = {}
    for a, b in zip(ang, ang[1:] + [ang[0] + 2. * math.pi]):      # entre as normais de duas arestas, o vértice é único
        c, s = math.cos((a + b) / 2. + math.pi / 2.), math.sin((a + b) / 2. + math.pi / 2.)
        ex = [max(ps, key=lambda p: p[0] * c + p[1] * s) for ps in pontos]
        v = (sum(p[0] for p in ex), sum(p[1] for p in ex))
        out[(round(v[0], 9), round(v[1], 9))] = v
    return list(out.values())


# ============================================================================= fuste
def esforcos_diagrama(pontos, y):
    """(V, M) na seção de cota y devidos à parte ACIMA de y de um diagrama horizontal linear por
    trechos [(y_i, p_i)] (kPa por altura vertical; pontos em qualquer ordem de y, pontos duplos
    nas descontinuidades). Integração exata de cada trapézio (estática; Beer & Johnston):
        V = ∫ p(s) ds,  M = ∫ p(s)·(s − y) ds,  s de y ao topo.
    Para um trecho [lo, hi] com p linear, d0 = lo − y, L = hi − lo:
        ∫ = p_lo·(d0·L + L²/2) + (p_hi − p_lo)·(d0·L/2 + L²/3)."""
    V = M = 0.
    for (y1, p1), (y2, p2) in zip(pontos, pontos[1:]):
        if y1 < y2:
            (y1, p1), (y2, p2) = (y2, p2), (y1, p1)
        hi, lo, p_hi, p_lo = y1, y2, p1, p2
        if hi - lo <= _TOL or hi <= y:
            continue
        if lo < y:
            p_lo = p_lo + (p_hi - p_lo) * (y - lo) / (hi - lo)
            lo = y
        L, d0 = hi - lo, lo - y
        V += (p_lo + p_hi) / 2. * L
        M += p_lo * (d0 * L + L * L / 2.) + (p_hi - p_lo) * (d0 * L / 2. + L * L / 3.)
    return V, M


def espessura_fuste(section, y):
    """t(y) do fuste (m), linear de t_base (y = h) a t_topo (y = h_muro) — D-08."""
    H, tt, tb, hb = (section[k] for k in ('wall_height', 't_top', 't_base', 'base_height'))
    y = min(max(y, hb), H)
    return tb - (tb - tt) * (y - hb) / (H - hb)


def d_fuste(segment, y, distribuicao_por_fora=True):
    """Altura útil do fuste na cota y para a armadura da face do aterro (tracionada pelo empuxo):
    d = t(y) − c_solo − [Ø_distribuição] − Ø_principal/2 (m). Padrão: barras de distribuição
    por fora (d menor, conservador — D-34)."""
    m, r = segment['materials'], segment['reinforcement']
    d = espessura_fuste(segment['section'], y) - m['cover_soil'] - r['stem_soil']['diameter'] / 2000.
    if distribuicao_por_fora and not _AR.principal_por_fora(segment):     # item 8.77: principal por fora
        d -= r['distribution']['diameter'] / 1000.
    return d


def _na_fuste(na, hs, hb):
    """NA (m acima do topo da base = pé do diagrama do fuste) ou None. NA >= h_solo: saturado até
    a superfície (D-13/D-29); NA <= h: sem água no fuste."""
    if na is None or na <= hb + 1e-12:
        return None
    if na >= hs - 1e-9:
        return hs - hb
    return na - hb


def cargas_fuste(segment, sem_travamento=False):
    """Diagramas de pressão horizontal na face do fuste (ver o cabeçalho e D-34).
    Devolve {altura (H_f = h_solo − h), y_base (= h), y_topo (= h_solo), metodo ('Rankine' |
    'Coulomb' — o candidato que governou), candidatos {nome: M_base característico}, Ka, theta,
    nivel_agua (acima do topo da base, ou None), na_motivo, diagramas {'com_sobrecarga',
    'sem_sobrecarga', 'agua'}: [(y, p)]}. Sem solo acima da base: altura 0 e diagramas vazios."""
    sec, so = segment['section'], segment['soil']
    hb, hs = sec['base_height'], so['h_soil']
    Hf = hs - hb
    na, motivo = _E.na_de_calculo(segment)
    vazio = dict(altura=0., y_base=hb, y_topo=hb, metodo=None, candidatos={}, Ka=None, theta=0.,
                 nivel_agua=None, na_motivo=motivo,
                 diagramas=dict(com_sobrecarga=[], sem_sobrecarga=[], agua=[]))
    if Hf <= 1e-9:
        return vazio
    na_f = _na_fuste(na, hs, hb)
    if na_f is not None and so.get('gamma_sat') is None and not so.get('layers'):
        raise ValueError(f"Informe γsat em Solo e cargas: {motivo}.")
    camadas = _E.camadas_no_plano(so, Hf)
    beta = so.get('beta') or 0.
    # item 8.74 (D-206): c' no ativo do fuste pelos Critérios (só no candidato Rankine; o de Coulomb fica sem c')
    usa_c, mefp, ag_f, _ = _E.coesao_do_trecho(segment)

    def calc(metodo, theta, delta, incl, q, sem_c=False):
        cc = usa_c and metodo == 'Rankine' and not sem_c       # repouso (`_para_repouso`): sem c' (revisão do 8.74)
        return _E.empuxo_ativo(so['gamma'], so['phi'], Hf, q, metodo, beta=beta, delta=delta,
                               theta=theta, inclinacao=incl, nivel_agua=na_f,
                               gamma_sat=so.get('gamma_sat'), camadas=camadas,
                               c=so.get('c') or 0., coesao=cc, agua_na_fenda=ag_f if cc else True,
                               mefp=mefp if cc else 0.)

    # Rankine na face, componente horizontal = pressão inteira (ω = 0; D-34)
    cands = {'Rankine': dict(metodo='Rankine', theta=0., delta=0., incl=0.)}
    if segment['criteria']['method'] == 'Coulomb':
        # Coulomb na face real do aterro do fuste: θ da reta do pé (y = h) ao ponto na cota h_solo
        xb, xt = _E._x_face(sec, hb), _E._x_face(sec, hs)
        theta = math.degrees(math.atan2(xb - xt, Hf))
        cands['Coulomb'] = dict(metodo='Coulomb', theta=theta, delta=so.get('delta') or 0.,
                                incl=None)
    q = so.get('q') or 0.
    res = {}
    for nome, k in cands.items():
        rq = calc(k['metodo'], k['theta'], k['delta'], k['incl'], q)
        r0 = calc(k['metodo'], k['theta'], k['delta'], k['incl'], 0.)
        dg = dict(com_sobrecarga=[(hs - p['z'], p['sigma_h']) for p in rq['pontos']],
                  sem_sobrecarga=[(hs - p['z'], p['sigma_h']) for p in r0['pontos']],
                  agua=[(hs - p['z'], p['u']) for p in rq['agua']['pontos']])
        Mb = esforcos_diagrama(dg['com_sobrecarga'], hb)[1] + esforcos_diagrama(dg['agua'], hb)[1]
        res[nome] = dict(diagramas=dg, M=Mb, Ka=rq['Ka'], theta=k['theta'])
    gov = max(res, key=lambda n: (res[n]['M'], n == 'Rankine'))
    g = res[gov]
    tv = {} if sem_travamento else (sec.get('travamento') or {})
    trav = None
    dgs = g['diagramas']
    # D-179: opção de haste livre em repouso, com o ativo como padrão, até a decisão do engenheiro
    if sec.get('empuxo_haste', 'ativo') == 'repouso' and not tv.get('enabled'):
        rq = calc('Rankine', 0., 0., 0., q, sem_c=True)
        r0 = calc('Rankine', 0., 0., 0., 0., sem_c=True)
        dgs = dict(com_sobrecarga=_para_repouso([(hs - p['z'], p['sigma_h']) for p in rq['pontos']], so, hs),
                   sem_sobrecarga=_para_repouso([(hs - p['z'], p['sigma_h']) for p in r0['pontos']], so, hs),
                   agua=[(hs - p['z'], p['u']) for p in rq['agua']['pontos']])
    if tv.get('enabled'):
        # item 8.50: topo travado. Empuxo em repouso, K0 = 1 − sen φ' (Jaky, 1944), sobre o Rankine da mesma camada (D-174, a confirmar); opção de manter o ativo
        if tv.get('empuxo', 'repouso') == 'repouso':
            rq = calc('Rankine', 0., 0., 0., q, sem_c=True)
            r0 = calc('Rankine', 0., 0., 0., 0., sem_c=True)
            dgs = dict(com_sobrecarga=_para_repouso([(hs - p['z'], p['sigma_h']) for p in rq['pontos']], so, hs),
                       sem_sobrecarga=_para_repouso([(hs - p['z'], p['sigma_h']) for p in r0['pontos']], so, hs),
                       agua=[(hs - p['z'], p['u']) for p in rq['agua']['pontos']])
        y_a = float(sec['wall_height'] if tv.get('y') is None else tv['y'])
        Rq = reacao_apoio(dgs['com_sobrecarga'], hb, y_a)
        R0 = reacao_apoio(dgs['sem_sobrecarga'], hb, y_a)
        trav = dict(y=y_a, empuxo=tv.get('empuxo', 'repouso'), R={G_EMPUXO: R0, G_Q_EMPUXO: Rq - R0, G_AGUA: reacao_apoio(dgs['agua'], hb, y_a)})
    return dict(altura=Hf, y_base=hb, y_topo=hs, metodo=gov,
                candidatos={n: r['M'] for n, r in res.items()}, Ka=g['Ka'], theta=g['theta'],
                nivel_agua=na_f, na_motivo=motivo, diagramas=dgs, travamento=trav)


def _para_repouso(pontos, so, hs):
    """Pressões de Rankine → repouso, trecho a trecho: σ·K/Ka da camada. K = K0·(1 + sen β), K0 = 1 − sen φ' (Jaky, 1944; EN 1997-1, 9.5.2(6), válido para β ≤ φ'; hipótese a confirmar, D-174), nunca abaixo do ativo; β > φ': o ativo. Pontos duplos nas interfaces ficam."""
    def razao(z):
        t = 0.
        phi = so['phi']
        for k in so.get('layers') or ():
            t += float(k.get('thickness') or 0.)
            phi = k['phi']
            if z < t:
                break
        beta = so.get('beta') or 0.
        if beta > phi:
            return 1.
        ka = _E.ka_rankine(phi, beta)
        return max((1. - math.sin(math.radians(phi))) * (1. + math.sin(math.radians(beta))), ka) / ka
    out = []
    for (y1, p1), (y2, p2) in zip(pontos, pontos[1:]):
        r = razao(hs - (y1 + y2) / 2.)
        out += [(y1, p1 * r), (y2, p2 * r)]
    return out


def reacao_apoio(pontos, y_base, y_a):
    """Reação do apoio em y_a de um console engastado em y_base, com EI constante, sob o diagrama [(y, p)]: compatibilidade no apoio (Timoshenko & Gere, tabelas de vigas), com L = y_a − y_base e x medido da base:
    R = ∫ p·x²·(3L − x)/(2L³) dx até o apoio e ∫ p·(3x − L)/(2L) dx acima dele. Uniforme: 3qL/8; triangular com p0 na base: p0·L/10."""
    L = float(y_a) - float(y_base)
    if L <= _TOL:
        return 0.
    GX, GW = (-.7745966692, 0., .7745966692), (5. / 9., 8. / 9., 5. / 9.)

    def f(x):
        return x * x * (3. * L - x) / (2. * L ** 3) if x <= L else (3. * x - L) / (2. * L)
    R = 0.
    for (y1, p1), (y2, p2) in zip(pontos, pontos[1:]):
        if y1 > y2:
            (y1, p1), (y2, p2) = (y2, p2), (y1, p1)
        lim = [max(y1, y_base), y2] if not (max(y1, y_base) < y_a < y2) else [max(y1, y_base), y_a, y2]
        for a, b in zip(lim, lim[1:]):
            if b - a <= _TOL:
                continue
            for g, w in zip(GX, GW):
                y = (a + b) / 2. + g * (b - a) / 2.
                R += w * (b - a) / 2. * (p1 + (p2 - p1) * (y - y1) / (y2 - y1)) * f(y - y_base)
    return R


def _menos_apoio(par, R, y, y_a):
    """(V, M) do console menos a parcela do apoio em y_a: abaixo dele, V − R e M − R·(y_a − y)."""
    V, M = par
    return (V - R, M - R * (y_a - y)) if y < y_a - _TOL else (V, M)


def esforcos_fuste_grupos(cargas, y):
    """{grupo: (V, M)} característicos na cota y: empuxo_solo, sobrecarga_empuxo (= com − sem
    sobrecarga; o diagrama é linear em q), agua. Item 8.50: com o topo travado, viga engastada na base e apoiada."""
    dg = cargas['diagramas']
    Vq, Mq = esforcos_diagrama(dg['com_sobrecarga'], y)
    V0, M0 = esforcos_diagrama(dg['sem_sobrecarga'], y)
    g = {G_EMPUXO: (V0, M0), G_Q_EMPUXO: (Vq - V0, Mq - M0), G_AGUA: esforcos_diagrama(dg['agua'], y)}
    tr = cargas.get('travamento')
    if tr:
        g = {k: _menos_apoio(v, tr['R'][k], y, tr['y']) for k, v in g.items()}
    return g


def esforcos_fuste_em(cargas, y, fatores):
    """(V, M) de cálculo na cota y: Σ γ_grupo·(V, M)_grupo (superposição — linear)."""
    gr = esforcos_fuste_grupos(cargas, y)
    return (sum(fatores[k] * v[0] for k, v in gr.items()),
            sum(fatores[k] * v[1] for k, v in gr.items()))


def esforcos_fuste_combinacao(fu, y, nome, fases=True):
    """[(V, M)] de cálculo na cota y na combinação `nome` ('ELU', 'FREQUENTE', ...), para quem precisa do fuste fora
    das amostras (o corte de barras, `ancoragem.corte_barras_fuste`). Do diagrama de cargas do motor: um par, ou dois
    no reaterro antes do travamento com `fases` (item 8.50). Muro integrado do Estructo (P.6c9a): a envoltória do
    modelo global, `fu['esforcos_em'](y, nome)`, sem diagrama de cargas (pares com o M máximo e o mínimo)."""
    if fu.get('esforcos_em') is not None:
        return list(fu['esforcos_em'](y, nome))
    f = fu['combinacoes'][nome]['fatores']
    cargas = (fu['cargas'], fu.get('cargas_travado')) if fases else (fu['cargas'],)
    pares = [esforcos_fuste_em(c, y, f) for c in cargas if c]
    topo = fu['combinacoes'][nome].get('topo')          # P.6c9c3: binário das peças no topo, M máximo e mínimo
    if topo:
        pares = [(V, M + d) for V, M in pares for d in topo]
    return pares


def fuste(segment, n=21):
    """Esforços no fuste (console engastado no topo da base) para as 4 combinações.
    Devolve {cargas, y_engaste, comprimento (h_muro − h), combinacoes {nome: {fatores, M_base,
    V_base, amostras [{y, V, M}]}}, geometria [{y, t, d}] (n pontos de y = h a h_muro),
    d_base, N_base (peso próprio do fuste, kN/m, informativo), hipoteses}."""
    if n < 2:
        raise ValueError('Amostragem do fuste: n >= 2 pontos.')
    sec = segment['section']
    hb, H = sec['base_height'], sec['wall_height']
    c = cargas_fuste(segment)
    ys = [hb + (H - hb) * i / (n - 1) for i in range(n)]
    if c.get('travamento'):       # item 8.50: a seção do apoio entra na amostragem, e a malha fica mais fina por causa do M de vão
        ys = sorted({round(hb + (H - hb) * i / (2 * n - 2), 9) for i in range(2 * n - 1)} | {round(c['travamento']['y'], 9)})
    # item 8.50: reaterro antes do travamento: duas fases, balanço com o ativo durante o reaterro e, depois, engastada-apoiada; `amostras` é o balanço e `amostras_2` a outra, e o dimensionamento toma a envoltória por face
    antes = bool(c.get('travamento')) and (sec.get('travamento') or {}).get('sequencia') == 'reaterro_antes'
    c2 = c
    if antes:
        c = cargas_fuste(segment, sem_travamento=True)
    # P.6c9c3 (D-381): o binário das peças apoiadas no topo livre, constante no fuste; duas cargas (o maior M e o menor),
    # a envoltória por face sai como no item 8.50 (`amostras_2`); com o topo travado vai só à estabilidade e à base
    entradas = topo_entradas(segment)
    topo = entradas if not c.get('travamento') and not c2.get('travamento') else []
    combs = {}
    for nome in COMBINACOES:
        f = fatores_fuste(segment['criteria'], nome)
        am = []
        for y in ys:
            V, M = esforcos_fuste_em(c, y, f)
            am.append(dict(y=y, V=V, M=M))
        combs[nome] = dict(fatores=f, M_base=am[0]['M'], V_base=am[0]['V'], amostras=am)
        if topo:
            dmax, dmin = topo_no_fuste(topo, segment['criteria'], nome)
            combs[nome].update(topo=(dmax, dmin), amostras=[dict(a, M=a['M'] + dmax) for a in am],
                               amostras_2=[dict(a, M=a['M'] + dmin) for a in am], M_base=am[0]['M'] + dmax)
        if antes:
            combs[nome]['amostras_2'] = [dict(y=y, V=esforcos_fuste_em(c2, y, f)[0], M=esforcos_fuste_em(c2, y, f)[1]) for y in ys]
        # P.6c9d (D-2720): tração constante no fuste (também com o topo travado) e, em cada amostra, o menor M (empuxo com o
        # fator favorável), que é o que mais traciona a face livre junto com ela
        nt = topo_tracao(entradas, segment['criteria'], nome)
        if nt > 0.:
            fp = fatores_possiveis(segment['criteria'], nome)
            fmin = {G_EMPUXO: min(fp['e']), G_Q_EMPUXO: min(fp['q']), G_AGUA: min(fp['w'])}
            combs[nome]['N_tracao'] = nt
            for chave, cg, d in (('amostras', c, combs[nome].get('topo', (0., 0.))[0]),
                                 ('amostras_2', c2, combs[nome].get('topo', (0., 0.))[1])):
                for a in combs[nome].get(chave, ()):
                    a['M_menor'] = min(a['M'], esforcos_fuste_em(cg, a['y'], fmin)[1] + d)
    geo = [dict(y=y, t=espessura_fuste(sec, y), d=d_fuste(segment, y)) for y in ys]
    gc = segment['materials']['concrete_weight']
    N_base = gc * (sec['t_base'] + sec['t_top']) / 2. * (H - hb)
    hip = [f"Fuste: console engastado no topo da base (y = {_n(hb)} m); cortante na face, sem "
           "redução a d (D-34)",
           f"Carga na face do fuste, altura h_solo − h = {_n(c['altura'])} m; "
           + (f"{c['metodo']} (Ka = {_n(c['Ka'], 4)}), componente horizontal integral; "
              if c['metodo'] else '')
           + "sobrecarga Ka·q; água γw·(z − z_w); coesão desprezada (D-28, D-29, D-34)",
           "M > 0 traciona a face do aterro; " + ("d com a armadura principal por fora e a distribuição por dentro (item 8.77)"
                                                  if _AR.principal_por_fora(segment) else "d com barras de distribuição por fora (D-34)")]
    if segment.get('cargas_topo'):
        hip.append('Peças apoiadas no topo (muro não integrado, D-381): carga por metro com espraiamento a 45° até o '
                   'engaste; no fuste, o binário da excentricidade em relação à superfície média do topo, constante, com '
                   'o maior e o menor M por metro e o fator de cada caso pelo lado que solicita a face'
                   + (' (topo travado: só na estabilidade e na base)' if c2.get('travamento') else '')
                   + '; o N de compressão das peças no fuste fica fora da flexão simples, como o peso próprio do fuste')
    if combs['ELU'].get('N_tracao'):
        hip.append(f"Tração das peças no topo: Nd = {_n(_U.vt(combs['ELU']['N_tracao'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} "
                   'constante no fuste, à flexotração com o maior e o menor M da seção, sem concomitância (D-381) e sem o '
                   'alívio do peso próprio do fuste (D-2720)')
    if sec.get('empuxo_haste', 'ativo') == 'repouso' and not c2.get('travamento'):
        hip[1] = "Haste livre em empuxo em repouso, K0 = 1 − sen φ' (Jaky, 1944), com terrapleno inclinado K0·(1 + sen β) (EN 1997-1, 9.5.2(6), hipótese a confirmar), nunca abaixo do ativo; opção do projeto. Estabilidade segue com o ativo."
    trav = None
    if c2.get('travamento'):      # item 8.50 (D-174): reação informada, para a estrutura de travamento
        tr = c2['travamento']
        fe = fatores_fuste(segment['criteria'], 'ELU')
        trav = dict(y=tr['y'], empuxo=tr['empuxo'], R_k=sum(tr['R'].values()), R_d=sum(fe[k] * v for k, v in tr['R'].items()))
        hip[0] = (f"Topo da haste travado: viga engastada no topo da base (y = {_n(hb)} m) e apoiada em y = {_n(tr['y'])} m, EI constante (Timoshenko & Gere); "
                  f"reação no apoio Rk = {_n(_U.vt(trav['R_k'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}, Rd = {_n(_U.vt(trav['R_d'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}, carga para a estrutura de travamento; empuxo "
                  + ("em repouso, K0 = 1 − sen φ' (Jaky, 1944), com terrapleno inclinado K0·(1 + sen β) (EN 1997-1, 9.5.2(6), hipótese a confirmar), nunca abaixo do ativo" if tr['empuxo'] == 'repouso' else 'ativo') + "; "
                  + ('reaterro antes do travamento: envoltória por face do balanço e da viga apoiada; tombamento e deslizamento como muro livre' if antes else
                     'reaterro depois do travamento: tombamento e deslizamento não se aplicam') + '; tensões na base sem o alívio do apoio (D-174)')
    return dict(cargas=c, y_engaste=hb, comprimento=H - hb, combinacoes=combs, geometria=geo,
                d_base=geo[0]['d'], N_base=N_base, hipoteses=hip, travamento=trav, cargas_travado=c2 if antes else None)


# ============================================================================= base
def _recortar_x(pontos, x_min):
    """Parte do polígono com x >= x_min (Sutherland–Hodgman, como estabilidade.recortar_faixa)."""
    def corte(p, q):
        t = (x_min - p[0]) / (q[0] - p[0])
        return (x_min, p[1] + t * (q[1] - p[1]))
    pts = _S._recortar([(float(x), float(y)) for x, y in pontos], lambda p: p[0] >= x_min, corte)
    if len(pts) < 3:
        return []
    return pts if _G.area_assinada(pts) > 1e-12 else []


def _carga(grupo, F, x, nome):
    return dict(grupo=grupo, F=F, x=x, nome=nome)


def preparar_base(segment, subpressao='linear'):
    """Dados da base independentes dos fatores (um trecho validado, fundação direta).
    Devolve {B, consoles {ponta, talao?: {x0, x1, face, cargas [{grupo, F (kN/m, > 0 para
    baixo), x, nome}]}}, grupos {grupo: {V, Mv, Mt}} (V > 0 para baixo; Mv = V·x e Mt = momento
    tombador, em torno de x = 0), U, M_U, subpressao, empuxo, empuxo_sem_sobrecarga, forcas}."""
    sec, so, tip = segment['section'], segment['soil'], segment['typology']
    B, a, tb, hb = sec['B'], sec['a'], sec['t_base'], sec['base_height']
    gc = segment['materials']['concrete_weight']
    emp = _E.empuxo_trecho(segment)
    s0 = copy.deepcopy(segment)
    s0['soil']['q'] = 0.
    emp0 = _E.empuxo_trecho(s0)
    forcas = _S.forcas_verticais(segment, emp)

    grupos = {g: dict(V=0., Mv=0., Mt=0.) for g in NATUREZA}
    for f in forcas:
        g = _GRUPO_FORCA.get(f['grupo'])
        if g is not None:                       # solo da ponta (D-10), Ev e Uv tratados abaixo
            grupos[g]['V'] += f['V']
            grupos[g]['Mv'] += f['M']
    # empuxo: solo (sem sobrecarga) e a parcela da sobrecarga (diferença; com c' no ativo não é linear em q — D-206)
    ag = emp['agua']
    grupos[G_EMPUXO].update(V=emp0['Ev'], Mv=emp0['Ev'] * emp0['x_ap'],
                            Mt=emp0['Eh'] * emp0['y_ap_secao'])
    grupos[G_Q_EMPUXO].update(V=emp['Ev'] - emp0['Ev'],
                              Mv=emp['Ev'] * emp['x_ap'] - emp0['Ev'] * emp0['x_ap'],
                              Mt=emp['Eh'] * emp['y_ap_secao'] - emp0['Eh'] * emp0['y_ap_secao'])
    grupos[G_AGUA].update(V=ag['Uv'], Mv=ag['Uv'] * ag['x_ap'], Mt=ag['Uh'] * ag['y_ap_secao'])
    # P.6c9c3 (D-381): peças apoiadas no topo, em x_c = a + t_top/2; nenhum console recebe a carga direto, ela muda a
    # reação do solo ou das estacas (`topo_resultantes`)
    entradas = topo_entradas(segment)
    sp = _E.subpressao_base(B, emp.get('nivel_agua'), None, gamma_w=emp.get('gamma_w'),
                            distribuicao=subpressao)

    def concreto(x0, x1):
        out = [_carga(G_CONCRETO, gc * hb * (x1 - x0), (x0 + x1) / 2., 'Peso próprio da base')]
        key = sec.get('key') or {}
        if key.get('enabled'):
            k0, k1 = max(key['position'], x0), min(key['position'] + key['width'], x1)
            if k1 - k0 > 1e-12:
                out.append(_carga(G_CONCRETO, gc * key['height'] * (k1 - k0), (k0 + k1) / 2.,
                                  'Peso próprio do dente'))
        return out

    consoles = {}
    if a > 1e-9:
        consoles['ponta'] = dict(x0=0., x1=a, face=a, cargas=concreto(0., a))
    if tip == 'L-INT':
        xt = a + tb
        cg = concreto(xt, B)
        na, _ = _E.na_de_calculo(segment)
        talao = _G.poligonos_solo(sec, tip, so).get('solo_talao')
        if talao is not None:
            for y0, y1, gam, rot, _sat in _S._faixas_solo(so, na):
                pts = _S.recortar_faixa(talao['pontos'], y0, y1)
                pts = _recortar_x(pts, xt) if pts else []
                if pts:
                    p = _S.peso_poligono(pts, gam)
                    cg.append(_carga(G_SOLO, p['V'], p['x'],
                                     'Solo sobre o talão' + (f' ({rot.strip()})' if rot.strip()
                                                             else '')))
        q = so.get('q') or 0.
        xq = max(_E._x_face(sec, max(so['h_soil'], hb)), xt)
        if q > 0 and B - xq > 1e-12:
            cg.append(_carga(G_Q_VERTICAL, q * (B - xq), (xq + B) / 2., 'Sobrecarga sobre o talão'))
        # componente vertical do empuxo no plano x = B (fim do talão; Das: Pv)
        for g, V, x, nome in ((G_EMPUXO, emp0['Ev'], emp0['x_ap'], 'Ev do empuxo do solo'),
                              (G_Q_EMPUXO, emp['Ev'] - emp0['Ev'], emp['x_ap'],
                               'Ev do empuxo da sobrecarga'),
                              (G_AGUA, ag['Uv'], ag['x_ap'], 'Uv da água')):
            if abs(V) > 1e-12 and x >= xt - 1e-9:
                cg.append(_carga(g, V, x, nome))
        consoles['talao'] = dict(x0=xt, x1=B, face=xt, cargas=cg)
    return dict(B=B, consoles=consoles, grupos=grupos, U=sp['U'], M_U=sp['U'] * sp['x_ap'],
                subpressao=sp, empuxo=emp, empuxo_sem_sobrecarga=emp0, forcas=forcas,
                tipologia=tip, topo=dict(entradas=entradas, x_c=a + sec['t_top'] / 2.) if entradas else None)


def _reacao_console(dist, sp, f_w, x0, x1, face):
    """(F, M) da reação de contato σ'(x) + γw·u(x) (para cima) sobre [x0, x1], M em torno da face
    (braço |x − face|). σ' e u são lineares por trechos: Simpson em cada trecho (exato para o
    produto linear × linear)."""
    xs = {x0, x1}
    if dist['regime'] == 'parcial':
        xc = dist['comprimento'] if dist['lado_max'] == 'ponta' else dist['B'] - dist['comprimento']
        if x0 < xc < x1:
            xs.add(xc)
    xs = sorted(xs)

    def s(x):
        v = _S.tensao_em(dist, x) if dist['regime'] != 'fora' else 0.
        return v + f_w * _S._u_em(sp, x)
    F = M = 0.
    for xa, xb in zip(xs, xs[1:]):
        L, xm = xb - xa, (xa + xb) / 2.
        F += L / 6. * (s(xa) + 4. * s(xm) + s(xb))
        M += L / 6. * (s(xa) * abs(xa - face) + 4. * s(xm) * abs(xm - face)
                       + s(xb) * abs(xb - face))
    if dist['regime'] == 'fora' and dist['N'] > 0:
        xe = 0. if dist['e'] > 0 else dist['B']   # reação concentrada na borda (limite)
        if x0 - 1e-12 <= xe <= x1 + 1e-12:
            F += dist['N']
            M += dist['N'] * abs(xe - face)
    return F, M


def resultantes_caso(grupos, U, M_U, fatores):
    """Resultantes por metro de um caso com fatores {grupo: γ} (grupos ausentes = 0):
    N = Σ γ·V − γw·U; M (em torno de x = 0, y = 0, estabilizante +) = Σ γ·(Mv − Mt) − γw·M_U;
    H = Σ γ·H (grupos sem 'H' = 0). γw = fator do grupo da água (subpressão com o fator da água,
    D-30/D-34; Das, cap. 8). Usada por `base_caso` e por `estacas` (item 6.1). Devolve (N, M, H)."""
    f = {g: fatores.get(g, 0.) for g in grupos}
    fw = fatores.get(G_AGUA, 0.)
    N = sum(f[g] * v['V'] for g, v in grupos.items()) - fw * U
    M = sum(f[g] * (v['Mv'] - v['Mt']) for g, v in grupos.items()) - fw * M_U
    H = sum(f[g] * v.get('H', 0.) for g, v in grupos.items())
    return N, M, H


def base_caso(dados, fatores, topo=(0., 0.)):
    """Um caso de carga da base com fatores {grupo: γ} (grupos ausentes = 0) e a resultante de cálculo das peças no topo
    `topo` = (V, Mv), somada a N e a M.
    N = Σ γ·V − γw·U; M (em torno de x = 0) = Σ γ·(Mv − Mt) − γw·M_U; e = B/2 − M/N (Das,
    cap. 8); distribuição de `estabilidade.distribuicao_tensoes`. Para cada console:
    M = Σ F_cima·braço − Σ F_baixo·braço (> 0 traciona a face inferior), V = Σ F_cima − Σ F_baixo.
    Devolve {fatores, N, M, e, regime, dist, ponta?: {M, V, F_reacao, M_reacao, F_cargas,
    M_cargas}, talao?: {...}}."""
    B = dados['B']
    f = {g: fatores.get(g, 0.) for g in NATUREZA}
    fw = f[G_AGUA]
    N, M, _ = resultantes_caso(dados['grupos'], dados['U'], dados['M_U'], f)
    N, M = N + topo[0], M + topo[1]
    e = B / 2. - M / N if N > 0 else math.inf
    dist = _S.distribuicao_tensoes(N, B, e)
    out = dict(fatores=f, N=N, M=M, e=e, regime=dist['regime'], dist=dist)
    for nome, c in dados['consoles'].items():
        Fr, Mr = _reacao_console(dist, dados['subpressao'], fw, c['x0'], c['x1'], c['face'])
        Fc = sum(f[k['grupo']] * k['F'] for k in c['cargas'])
        Mc = sum(f[k['grupo']] * k['F'] * abs(k['x'] - c['face']) for k in c['cargas'])
        out[nome] = dict(M=Mr - Mc, V=Fr - Fc, F_reacao=Fr, M_reacao=Mr, F_cargas=Fc, M_cargas=Mc)
    return out


def _grupos_presentes(dados):
    pres = set()
    for g, v in dados['grupos'].items():
        if max(abs(v['V']), abs(v['Mv']), abs(v['Mt'])) > 1e-12:
            pres.add(g)
    if dados['U'] > 1e-12:
        pres.add(G_AGUA)
    for c in dados['consoles'].values():
        pres.update(k['grupo'] for k in c['cargas'] if abs(k['F']) > 1e-12)
    return [g for g in NATUREZA if g in pres]


def casos_base(dados, criteria, combinacao):
    """Todos os casos da combinação: produto dos fatores possíveis de cada grupo presente e, com peças no topo do fuste,
    das resultantes extremas delas (`topo_resultantes`)."""
    fp = fatores_possiveis(criteria, combinacao)
    gs = _grupos_presentes(dados)
    topo = topo_resultantes(dados.get('topo'), fp)
    return [base_caso(dados, dict(zip(gs, fs)), t)
            for fs in itertools.product(*(fp[NATUREZA[g]] for g in gs)) for t in topo]


def _envoltoria(casos, nome):
    if nome not in casos[0]:
        return None
    im = max(range(len(casos)), key=lambda i: casos[i][nome]['M'])
    imin = min(range(len(casos)), key=lambda i: casos[i][nome]['M'])
    iv = max(range(len(casos)), key=lambda i: abs(casos[i][nome]['V']))
    return dict(M_max=casos[im][nome]['M'], caso_M_max=im,
                M_min=casos[imin][nome]['M'], caso_M_min=imin,
                V=casos[iv][nome]['V'], caso_V=iv)


def esforcos_base(segment, subpressao='linear'):
    """Esforços na ponta e no talão (faces do fuste) para as 4 combinações (envoltórias).
    Fundação em estacas: {direta: False, estacas: True, bloco (bloco_estacas.esforcos_bloco),
    rigido, ...} com as mesmas envoltórias da ponta e do talão, calculadas com as reações das
    estacas (bloco sobre estacas — D-55).
    Devolve {direta, dados, combinacoes {nome: {casos, ponta, talao}}, d_ponta, d_talao,
    avisos, hipoteses}; ponta/talao = {M_max (> 0: tração embaixo), M_min (< 0: tração em
    cima), V (maior |V|, com sinal), caso_* (índice em casos)} ou None se não existir."""
    sec, m, r = segment['section'], segment['materials'], segment['reinforcement']
    hb = sec['base_height']
    # item 8.60: com estacas, a malha fica por dentro do estribo do bloco (Ø próprio, `bloco_estacas.estribo_bloco`); sem estacas,
    # o desconto é o da distribuição, como sempre
    if segment['foundation']['type'] == 'piles':
        from estructo.fundacoes.muros.motor.bloco_estacas import estribo_bloco
        fe_ = estribo_bloco(r)['diameter'] / 1000.
    elif _AR.base_em_u(segment):            # item 8.77: os dois U no cobrimento, a distribuição por dentro
        fe_ = 0.
    else:
        fe_ = r['distribution']['diameter'] / 1000.
    d_ponta = hb - m['cover_soil'] - r['base_bottom']['diameter'] / 2000. - fe_
    d_talao = hb - m['cover_soil'] - r['base_top']['diameter'] / 2000. - fe_
    if segment['foundation']['type'] != 'direct':
        # bloco corrido sobre as duas linhas de estacas (murocalc/bloco_estacas.py; D-55): mesmas
        # chaves da fundação direta (envoltórias da ponta e do talão nas faces críticas) + 'bloco'
        from estructo.fundacoes.muros.motor import bloco_estacas as _BL   # import local: bloco_estacas importa este
        bl = _BL.esforcos_bloco(segment, subpressao)
        combs = {nome: dict(casos=c['casos'], ponta=c['ponta'], talao=c['talao'])
                 for nome, c in bl['combinacoes'].items()}
        cls = bl['classificacao']
        avisos = []
        if (segment['section'].get('key') or {}).get('enabled'):
            avisos.append('Fundação em estacas: o dente de deslizamento não é dimensionado (o '
                          'esforço horizontal vai às estacas — D-53).')
        hip = list(bl['hipoteses']) + [
            'Ponta e talão: M e V nas faces críticas com as reações das estacas; M > 0 traciona '
            'a face inferior (D-55)',
            'Cada grupo de ações com o fator favorável ou desfavorável e as reações do binário '
            'recalculadas em cada combinação; envoltória (NBR 8681; NBR 6118:2026, Tab. 11.1 — '
            'D-34, D-53)']
        return dict(direta=False, estacas=True, dados=bl['dados'], combinacoes=combs,
                    d_ponta=d_ponta, d_talao=d_talao, bloco=bl, rigido=cls['rigido'],
                    avisos=avisos, hipoteses=hip)
    dados = preparar_base(segment, subpressao)
    combs, avisos = {}, []
    for nome in COMBINACOES:
        cs = casos_base(dados, segment['criteria'], nome)
        combs[nome] = dict(casos=cs, ponta=_envoltoria(cs, 'ponta'),
                           talao=_envoltoria(cs, 'talao'))
        if any(c['regime'] == 'fora' for c in cs):
            avisos.append(f'{nome}: em alguma combinação a resultante sai da base — reação '
                          'concentrada na borda (limite) ou nula; reveja a estabilidade (D-34).')
    if segment['typology'] == 'L-EXT' and any(
            c['regime'] in ('parcial', 'fora') for c in combs['ELU']['casos']):
        avisos.append('Muro de divisa (L-EXT): base parcialmente comprimida em combinações de ELU '
                      '— considerar fundação em estacas (binário).')
    hip = ['Base: ponta e talão como consoles engastados nas faces do fuste; M e V na face, sem '
           'redução a d (D-34)',
           "Reação = tensão de contato total σ' + u da distribuição linear do 4.4b, recalculada "
           'para cada combinação de fatores (D-32, D-34)',
           'Cada grupo de ações com o fator favorável ou desfavorável; envoltória de todas as '
           'combinações (NBR 8681; NBR 6118:2026, Tab. 11.1 — D-34)',
           'Solo sobre a ponta desprezado (D-10); solo sobre a face inclinada do fuste fora do '
           'talão; M > 0 traciona a face inferior']
    return dict(direta=True, dados=dados, combinacoes=combs, d_ponta=d_ponta, d_talao=d_talao,
                avisos=avisos, hipoteses=hip)


def esforcos_trecho(segment, n=21, subpressao='linear'):
    """Fuste + base de um trecho validado: {fuste, base, avisos, hipoteses}."""
    fu = fuste(segment, n)
    ba = esforcos_base(segment, subpressao)
    return dict(fuste=fu, base=ba, avisos=list(ba['avisos']),
                hipoteses=fu['hipoteses'] + ba['hipoteses'])
