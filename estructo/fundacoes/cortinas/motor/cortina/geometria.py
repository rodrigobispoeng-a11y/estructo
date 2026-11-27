"""Geometria em planta da cortina de estacas (item 8.2). Cálculo puro, sem Streamlit; m, m².

Convenções (ESPECIFICACAO, "Cortina de estacas moldadas in loco"; D-82, D-85):
- o trecho i vai do vértice i ao i+1 da polilinha (`project.extremidades_trecho`); a estação t de
  cada estaca é a distância ao longo do segmento a partir do vértice i (0 <= t <= L);
- primeira estaca no início, última no fim, espaçamento eixo a eixo AJUSTADO PARA BAIXO
  (s_real = L/n_vãos <= s informado) para fechar o comprimento (D-82); o s_real é o que vale na
  largura de cálculo, na sobreposição e nas áreas;
- SECANTE: alternância secundária (armada, Ø D) / primária (sem armadura, Ø Dp), com SECUNDÁRIA
  nas duas extremidades → nº de vãos par (hipótese conservadora D-85: a estaca de ponta e a de
  canto ficam armadas);
- estaca de canto comum a dois trechos CORTINA consecutivos contada uma vez, numeração P1, P2…
  única no projeto (na ordem dos trechos; no fechamento a última estaca do último trecho é a P1);
  trecho de cortina vizinho de muro em L: sem estaca compartilhada, com aviso (D-82);
- tipos de estaca: 'armada' (ESPACADA/JUSTAPOSTA), 'secundaria' (armada) e 'primaria' (SECANTE).

Fórmulas de geometria analítica (círculos no plano):
- corda comum de dois círculos de raios r1, r2 com centros a d: a1 = (d² + r1² − r2²)/(2d) é a
  distância do centro 1 à corda; meia corda h = √(r1² − a1²); corda = 2h;
- área da lente (interseção dos dois círculos):
  A = r1²·acos(a1/r1) + r2²·acos(a2/r2) − d·h, a2 = d − a1 (soma de dois segmentos circulares);
  com r1 = r2 = r: A = 2r²·acos(d/2r) − (d/2)·√(4r² − d²).
"""
import math

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P

TOL = 1e-9
TIPOS = P.CORTINA_TIPOS

# item 8.22a (D-117, D-118): verificação do espaçamento REAL (s ajustado para baixo, D-82)
NOME_ESPACAMENTO = 'Geometria — espaçamento real'
FONTE_ESPACAMENTO = ('D-82/D-85 (s real = L/nº de vãos <= s informado), D-84 hip. 2 (secantes: '
                     '2·s >= max(D, Dp)), D-118 (JUSTAPOSTA: s real >= D; ESPACADA: s real > D); '
                     'geometria dos círculos em planta')


def _n(v, casas=3):
    return f'{v:.{casas}f}'.replace('.', ',')


# ----------------------------------------------------------------------------- distribuição (D-82)
def distribuir(L, s_max, tipo):
    """Estações das estacas num trecho de comprimento L com espaçamento máximo s_max (D-82):
    n_vãos = teto(L/s_max) (SECANTE: 2·teto(L/(2·s_max)), nº par para ter secundária nas duas
    pontas — D-85); s = L/n_vãos <= s_max; n = n_vãos + 1 estacas em t = k·s."""
    if L <= TOL:
        raise ValueError('Comprimento do trecho deve ser > 0.')
    if s_max <= TOL:
        raise ValueError('Espaçamento eixo a eixo deve ser > 0.')
    if tipo not in TIPOS:
        raise ValueError(f'Tipo de cortina inválido: {tipo}.')
    if tipo == 'SECANTE':
        n_vaos = 2 * max(1, math.ceil(L / (2 * s_max) - TOL))
    else:
        n_vaos = max(1, math.ceil(L / s_max - TOL))
    s = L / n_vaos
    estacoes = [k * s for k in range(n_vaos)] + [L]
    return dict(n_vaos=n_vaos, n=n_vaos + 1, s=s, estacoes=estacoes)


def s_recomendado(L, D, Dp, tipo):
    """Menor s informado que devolve um s real aceitável no trecho de comprimento L (D-118), = o s
    real que resulta (s = L/n_vãos → teto(L/s) = n_vãos):
    - JUSTAPOSTA: s_real >= D → n_vãos = piso(L/D) → s = L/piso(L/D);
    - ESPACADA: s_real > D → n_vãos = teto(L/D) − 1 (o maior n com L/n > D) → s = L/n_vãos;
    - SECANTE: 2·s_real >= max(D, Dp), n_vãos par → n_vãos = 2·piso(L/max(D, Dp)) → s = L/n_vãos.
    None se o trecho é curto demais (nenhum n_vãos >= 1 serve)."""
    if tipo == 'JUSTAPOSTA':
        n = math.floor(L / D + TOL)
    elif tipo == 'ESPACADA':
        n = math.ceil(L / D - TOL) - 1
    else:
        n = 2 * math.floor(L / max(D, Dp) + TOL)
    return L / n if n >= 1 else None


def s_minimo_exibido(s, casas=3):
    """s arredondado PARA CIMA na precisão exibida (padrão 1 mm): o número mostrado, digitado como
    s informado, dá teto(L/s) <= o nº de vãos de `s` → s real >= s (revisão do 8.22a)."""
    k = 10 ** casas
    return math.ceil(round(s * k, 6)) / k


def check_espacamento_real(tipo, D, Dp, s_real, s_informado=None, L=None, n_vaos=None, nome=''):
    """Check "Geometria — espaçamento real" (item 8.22a; D-117, D-118), com o s real do trecho
    (s_real = L/n_vãos <= s informado, D-82):
    - JUSTAPOSTA: s_real >= D (senão as estacas se cortam: sobreposição D − s_real);
    - ESPACADA: s_real > D (senão deixou de ser espaçada: vão livre s_real − D <= 0);
    - SECANTE: 2·s_real >= max(D, Dp) (as secundárias, a 2·s, não se cortam — D-84 hip. 2); a
      sobreposição e = (D + Dp)/2 − s_real só aumenta com o ajuste (a favor).
    valor/limite: s_real e D (JUSTAPOSTA/ESPACADA); 2·s_real e max(D, Dp) (SECANTE)."""
    if tipo not in TIPOS:
        raise ValueError(f'Tipo de cortina inválido: {tipo}.')
    Dp = D if Dp is None else Dp
    pref = f'{nome}: ' if nome else ''
    orig = ''
    if L is not None and n_vaos:
        orig = f' (L/n = {_n(L, 2)}/{n_vaos})'
    inf = f'; s informado {_n(s_informado)} m' if s_informado is not None else ''
    rec = s_recomendado(L, D, Dp, tipo) if L is not None else None
    if rec is not None:
        # revisão do 8.22a: o valor EXIBIDO tem de resolver quando digitado — teto a 1 mm de L/n
        # (s_mostrado >= L/n → teto(L/s_mostrado) <= n → s real >= L/n, que atende nos três tipos)
        s_mostrado = s_minimo_exibido(rec)
        rec_txt = (f's informado >= {_n(s_mostrado)} m, L/n arredondado para cima ao mm; s real '
                   f'{_n(L / round(L / rec))} m')
    else:
        rec_txt = 'trecho curto demais para o D'
    if tipo == 'JUSTAPOSTA':
        valor, limite = s_real, D
        ok = s_real >= D - TOL
        if ok:
            det = (f's real = {_n(s_real)} m{orig} >= D = {_n(D)} m: estacas justapostas sem se '
                   f'cortar (folga {_n(s_real - D)} m){inf}')
        else:
            det = (f's real = {_n(s_real)} m{orig} < D = {_n(D)} m: as estacas justapostas se cortam '
                   f'(sobreposição {_n(D - s_real)} m); aumentar o s ({rec_txt}) ou mudar para '
                   f'SECANTE{inf}')
    elif tipo == 'ESPACADA':
        valor, limite = s_real, D
        ok = s_real - D > TOL
        if ok:
            det = (f's real = {_n(s_real)} m{orig} > D = {_n(D)} m: vão livre {_n(s_real - D)} m{inf}')
        else:
            det = (f's real = {_n(s_real)} m{orig} <= D = {_n(D)} m: deixou de ser espaçada (vão livre '
                   f'{_n(s_real - D)} m); aumentar o s ({rec_txt}) ou mudar para JUSTAPOSTA/SECANTE{inf}')
    else:
        valor, limite = 2 * s_real, max(D, Dp)
        ok = 2 * s_real >= max(D, Dp) - TOL
        if ok:
            det = (f'2·s real = 2·{_n(s_real)} = {_n(2 * s_real)} m{orig} >= max(D, Dp) = '
                   f'{_n(max(D, Dp))} m: secundárias sem se cortar; sobreposição com o s real '
                   f'{_n(sobreposicao(D, Dp, s_real))} m{inf}')
        else:
            det = (f'2·s real = 2·{_n(s_real)} = {_n(2 * s_real)} m{orig} < max(D, Dp) = '
                   f'{_n(max(D, Dp))} m: as secundárias (a 2·s) se cortam; aumentar o s ({rec_txt}) '
                   f'ou reduzir D/Dp{inf}')
    det = pref + det + ' (D-82, D-118).'
    return EST._check(NOME_ESPACAMENTO, EST.ATENDE if ok else EST.NAO_ATENDE, valor, limite, det,
                      FONTE_ESPACAMENTO)


def tipos_estacas(n, tipo):
    """Tipo de cada estaca na ordem do trecho: SECANTE alterna secundária (índices pares, inclusive
    as duas pontas) e primária (D-85); os outros tipos têm todas armadas."""
    if tipo == 'SECANTE':
        return ['secundaria' if k % 2 == 0 else 'primaria' for k in range(n)]
    return ['armada'] * n


def diametros(cortina):
    """(D da estaca armada/secundária, D da primária) — Dp None = D (só nas secantes)."""
    D = cortina['D']
    Dp = cortina.get('D_primaria')
    return D, (D if Dp is None or cortina['tipo'] != 'SECANTE' else Dp)


# ----------------------------------------------------------------------------- círculos
def area_secao(D):
    """Área da seção circular: π·D²/4 (m²)."""
    return math.pi * D * D / 4


def sobreposicao(D1, D2, s):
    """Sobreposição e = (D1 + D2)/2 − s = soma dos raios − distância entre centros (m)."""
    return (D1 + D2) / 2 - s


def vao_livre(D, s):
    """Vão livre entre faces de estacas espaçadas (ou folga das justapostas): s − D (m)."""
    return s - D


def _contato(r1, r2, d):
    """False se os círculos não se cortam (d >= r1 + r2); erro se um contém o outro."""
    if r1 <= 0 or r2 <= 0 or d < 0:
        raise ValueError('Raios devem ser > 0 e distância entre centros >= 0.')
    if d >= r1 + r2 - TOL:
        return False
    if d <= abs(r1 - r2) + TOL:
        raise ValueError(f'Um círculo contém o outro (d = {d:.4f} m <= |r1 − r2| = '
                         f'{abs(r1 - r2):.4f} m): sem lente definida.')
    return True


def _corda(r1, r2, d):
    a1 = (d * d + r1 * r1 - r2 * r2) / (2 * d)       # distância do centro 1 à corda
    h = math.sqrt(max(r1 * r1 - a1 * a1, 0.))        # meia corda
    return a1, d - a1, h


def corda_comum(r1, r2, d):
    """Corda comum (espessura da junta das secantes) de dois círculos de raios r1, r2 com centros
    a d: 2·√(r1² − a1²), a1 = (d² + r1² − r2²)/(2d) (geometria analítica). 0 sem contato."""
    if not _contato(r1, r2, d):
        return 0.
    return 2 * _corda(r1, r2, d)[2]


def area_lente(r1, r2, d):
    """Área da lente de dois círculos (geometria analítica, soma de dois segmentos circulares):
    A = r1²·acos(a1/r1) + r2²·acos(a2/r2) − d·h. 0 sem contato."""
    if not _contato(r1, r2, d):
        return 0.
    a1, a2, h = _corda(r1, r2, d)
    c1 = max(-1., min(1., a1 / r1))
    c2 = max(-1., min(1., a2 / r2))
    return r1 * r1 * math.acos(c1) + r2 * r2 * math.acos(c2) - d * h


# ----------------------------------------------------------------------------- larguras e áreas
def largura_calculo(cortina, s):
    """Largura de cálculo por estaca ARMADA (m), com o espaçamento real s do trecho:
    - ESPACADA: ativo s (arqueamento leva o empuxo do vão à estaca), passivo D = largura BASE
      (D-68); o ganho tridimensional de Weißenbach (<= s) é aplicado em `largura.por_estaca`
      quando `criteria['cortina']['passivo_3d']` = 'weissenbach' (item 8.10a);
    - JUSTAPOSTA: s nos dois lados (ESPECIFICACAO, "Largura de cálculo");
    - SECANTE: 2·s por secundária nos dois lados — primárias fora da resistência (D-70)."""
    tipo = cortina['tipo']
    if tipo == 'ESPACADA':
        return dict(ativo=s, passivo=cortina['D'])
    if tipo == 'JUSTAPOSTA':
        return dict(ativo=s, passivo=s)
    if tipo == 'SECANTE':
        return dict(ativo=2 * s, passivo=2 * s)
    raise ValueError(f'Tipo de cortina inválido: {tipo}.')


def area_liquida_por_metro(cortina, s):
    """Área de concreto em planta por metro de cortina corrida (m²/m), sem contar duas vezes a
    lente de sobreposição (quantitativo, item 8.24):
    - SECANTE: período 2s com 1 secundária + 1 primária − 2 lentes → (A_D + A_Dp − 2·A_lente)/(2s);
    - ESPACADA/JUSTAPOSTA: período s com 1 estaca (− 1 lente se o s real ficou < D) → (A − A_lente)/s."""
    D, Dp = diametros(cortina)
    if cortina['tipo'] == 'SECANTE':
        lente = area_lente(D / 2, Dp / 2, s)
        return (area_secao(D) + area_secao(Dp) - 2 * lente) / (2 * s)
    return (area_secao(D) - area_lente(D / 2, D / 2, s)) / s


def _cortina_do_trecho(project, i):
    seg = project['segments'][i]
    if seg.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {seg.get("name", i)}: não é CORTINA (tipologia {seg.get("typology")}).')
    return seg, seg['cortina']


def _area_cadeia(Ds, pos):
    """Área em planta de uma fileira de estacas consecutivas: Σ áreas − Σ lentes dos pares vizinhos."""
    a = sum(area_secao(D) for D in Ds)
    for k in range(len(Ds) - 1):
        d = math.dist(pos[k], pos[k + 1])
        a -= area_lente(Ds[k] / 2, Ds[k + 1] / 2, d)
    return a


def geometria_trecho(project, i):
    """Geometria em planta do trecho CORTINA i (projeto validado). Devolve dict com:
    L, s_informado, s (real), n_vaos, n, n_armadas, n_primarias, D, Dp, largura {ativo, passivo},
    vao_livre (ESPACADA) / folga (JUSTAPOSTA) / sobreposicao, sobreposicao_informada,
    espessura_junta (corda), area_lente (SECANTE), area_secao, area_secao_primaria,
    area_por_metro, area_planta (do trecho isolado, estacas das pontas inteiras), estacas
    [{indice, t, x, y, tipo, armada, D}], avisos (lista de textos), check_espacamento (check
    "Geometria — espaçamento real", item 8.22a/D-118) e avisos_espacamento (os avisos que o check
    substitui na verificação)."""
    seg, c = _cortina_do_trecho(project, i)
    tipo = c['tipo']
    (x0, y0), (x1, y1) = P.extremidades_trecho(project, i)
    L = math.hypot(x1 - x0, y1 - y0)
    dist = distribuir(L, c['s'], tipo)
    s = dist['s']
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    D, Dp = diametros(c)
    tipos = tipos_estacas(dist['n'], tipo)
    estacas = []
    for k, (t, tp) in enumerate(zip(dist['estacoes'], tipos)):
        x, y = (x1, y1) if k == dist['n'] - 1 else (x0 + t * ux, y0 + t * uy)
        estacas.append(dict(indice=k, t=t, x=x, y=y, tipo=tp, armada=tp != 'primaria',
                            D=Dp if tp == 'primaria' else D))
    nome = seg.get('name', f'T{i + 1}')
    avisos = []
    g = dict(trecho=i, nome=nome, tipo=tipo, L=L, s_informado=c['s'], s=s, n_vaos=dist['n_vaos'],
             n=dist['n'], n_armadas=sum(e['armada'] for e in estacas),
             n_primarias=sum(not e['armada'] for e in estacas), D=D, Dp=Dp,
             largura=largura_calculo(c, s), vao_livre=None, folga=None, sobreposicao=None,
             sobreposicao_informada=None, espessura_junta=None, area_lente=0.,
             area_secao=area_secao(D), area_secao_primaria=area_secao(Dp) if tipo == 'SECANTE' else None,
             area_por_metro=area_liquida_por_metro(c, s), estacas=estacas, avisos=avisos)
    if tipo == 'ESPACADA':
        g['vao_livre'] = vao_livre(D, s)
        if g['vao_livre'] <= TOL:
            avisos.append(f'{nome}: com o espaçamento ajustado s = {_n(s)} m (<= D = {_n(D)} m) as '
                          f'estacas espaçadas encostam ou se cortam; reduza D, aumente s ou use '
                          f'JUSTAPOSTA/SECANTE (D-82, D-85; Não atende em "{NOME_ESPACAMENTO}", D-118).')
    elif tipo == 'JUSTAPOSTA':
        g['folga'] = vao_livre(D, s)
        if g['folga'] < -TOL:
            avisos.append(f'{nome}: com o espaçamento ajustado s = {_n(s)} m < D = {_n(D)} m as estacas '
                          f'justapostas passam a se cortar (sobreposição {_n(-g["folga"])} m); ajuste s '
                          f'ou use SECANTE (D-82, D-85; Não atende em "{NOME_ESPACAMENTO}", D-118).')
    else:
        g['sobreposicao'] = sobreposicao(D, Dp, s)
        g['sobreposicao_informada'] = sobreposicao(D, Dp, c['s'])
        g['espessura_junta'] = corda_comum(D / 2, Dp / 2, s)
        g['area_lente'] = area_lente(D / 2, Dp / 2, s)
        if 2 * s < max(D, Dp) - TOL:
            avisos.append(f'{nome}: com o espaçamento ajustado s = {_n(s)} m as secundárias (a 2·s = '
                          f'{_n(2 * s)} m) se cortam: 2·s < max(D, Dp) = {_n(max(D, Dp))} m (D-84, D-85; '
                          f'Não atende em "{NOME_ESPACAMENTO}", D-118).')
    g['area_planta'] = _area_cadeia([e['D'] for e in estacas], [(e['x'], e['y']) for e in estacas])
    # item 8.22a (D-118): o ajuste de s que muda a natureza geométrica reprova (o aviso acima fica
    # para Planta/Cortina; a verificação da cortina usa o check e não repete o aviso)
    g['check_espacamento'] = check_espacamento_real(tipo, D, Dp, s, s_informado=c['s'], L=L,
                                                    n_vaos=dist['n_vaos'])
    g['avisos_espacamento'] = list(avisos)
    return g


# ----------------------------------------------------------------------------- projeto (cantos)
def planta_cortina(project):
    """Estacas de todos os trechos CORTINA do projeto (validado), com a estaca de canto comum a
    dois trechos CORTINA consecutivos contada uma vez (D-82). Devolve dict com:
    - estacas: [{numero, rotulo 'Pn', x, y, D, tipo, armada, trechos [i...], estacoes [(i, t)]}];
      no canto, D = maior dos dois trechos (aviso se diferentes; D-85) e tipo 'secundaria' só se
      os dois trechos forem SECANTE (senão 'armada');
    - trechos: {i: [números das estacas na ordem do trecho]} (só trechos CORTINA);
    - geometria: {i: geometria_trecho(project, i)};
    - n_armadas, n_primarias, area_planta (Σ áreas das estacas únicas − Σ lentes dos pares
      vizinhos de cada trecho; m²; vizinha contida na estaca de canto de D maior: desconta o
      círculo menor inteiro, π·r_min², com aviso — D-85) e avisos (lista de textos)."""
    al = project['alignment']
    nseg = P.n_segments(al)
    nv = len(al['vertices'])
    segs = project['segments']
    cort = [segs[i].get('typology') == 'CORTINA' for i in range(nseg)]

    def anterior(i):
        return i - 1 if i > 0 else (nseg - 1 if al['closed'] else None)

    def seguinte(i):
        return i + 1 if i < nseg - 1 else (0 if al['closed'] else None)

    def nome(i):
        return segs[i].get('name', f'T{i + 1}')

    estacas, trechos, geo, canto, avisos = [], {}, {}, {}, []
    for i in range(nseg):
        if not cort[i]:
            continue
        g = geo[i] = geometria_trecho(project, i)
        avisos.extend(g['avisos'])
        nums = []
        for e in g['estacas']:
            vert = None
            if e['indice'] == 0 and anterior(i) is not None and cort[anterior(i)]:
                vert = i
            elif e['indice'] == g['n'] - 1 and seguinte(i) is not None and cort[seguinte(i)]:
                vert = (i + 1) % nv
            if vert is not None and vert in canto:
                est = estacas[canto[vert] - 1]
                if abs(est['D'] - e['D']) > TOL:
                    avisos.append(f'Canto {est["rotulo"]} entre {nome(est["trechos"][0])} e {nome(i)}: '
                                  f'diâmetros diferentes ({est["D"]:.2f} m e {e["D"]:.2f} m); a estaca '
                                  f'de canto usa o maior (D-85).')
                    est['D'] = max(est['D'], e['D'])
                est['trechos'].append(i)
                est['estacoes'].append((i, e['t']))
                if e['tipo'] != 'secundaria':
                    est['tipo'] = 'armada'
                nums.append(est['numero'])
                continue
            num = len(estacas) + 1
            estacas.append(dict(numero=num, rotulo=f'P{num}', x=e['x'], y=e['y'], D=e['D'],
                                tipo=e['tipo'], armada=e['armada'], trechos=[i], estacoes=[(i, e['t'])]))
            if vert is not None:
                canto[vert] = num
            nums.append(num)
        trechos[i] = nums

    # encontro cortina × muro em L: sem estaca compartilhada, junta sem emenda (D-82)
    for i in range(nseg):
        j = seguinte(i)
        if j is None or cort[i] == cort[j]:
            continue
        c_, m_ = (i, j) if cort[i] else (j, i)
        avisos.append(f'Encontro de {nome(c_)} (cortina) com {nome(m_)} (muro em L) no vértice '
                      f'V{(i + 1) % nv}: sem estaca compartilhada, junta sem emenda — detalhar a '
                      f'transição (D-82).')

    # estacas de trechos vizinhos que se cortam no canto (canto agudo), fora a estaca comum
    for i in range(nseg):
        j = seguinte(i)
        if j is None or j == i or not (cort[i] and cort[j]):
            continue
        comum = set(trechos[i]) & set(trechos[j])
        pior = None
        for a in trechos[i]:
            for b in trechos[j]:
                if a in comum or b in comum or a == b:
                    continue
                ea, eb = estacas[a - 1], estacas[b - 1]
                d = math.hypot(ea['x'] - eb['x'], ea['y'] - eb['y'])
                folga = d - (ea['D'] + eb['D']) / 2
                if folga < -TOL and (pior is None or folga < pior[0]):
                    pior = (folga, ea['rotulo'], eb['rotulo'], d)
        if pior:
            avisos.append(f'Canto entre {nome(i)} e {nome(j)}: estacas {pior[1]} e {pior[2]} se cortam '
                          f'(eixos a {pior[3]:.3f} m, sobreposição {-pior[0]:.3f} m) — canto agudo; '
                          f'rever a distribuição no canto (D-85).')

    area = sum(area_secao(e['D']) for e in estacas)
    for nums in trechos.values():
        for a, b in zip(nums, nums[1:]):
            ea, eb = estacas[a - 1], estacas[b - 1]
            ra, rb = ea['D'] / 2, eb['D'] / 2
            d = math.hypot(ea['x'] - eb['x'], ea['y'] - eb['y'])
            if d <= abs(ra - rb) + TOL:
                # estaca de canto com o maior D (D-85, hip. 3) engole a vizinha: a interseção é o
                # círculo menor inteiro, π·r_min² (geometria analítica); aviso (D-85, hip. 4)
                area -= math.pi * min(ra, rb) ** 2
                peq, gde = (ea, eb) if ra < rb else (eb, ea)
                avisos.append(f'Estaca {peq["rotulo"]} (D {peq["D"]:.2f} m) fica dentro da estaca de '
                              f'canto {gde["rotulo"]} (D {gde["D"]:.2f} m, eixos a {d:.3f} m): é '
                              f'absorvida por ela — rever a distribuição no canto (D-85).')
                continue
            area -= area_lente(ra, rb, d)
    return dict(estacas=estacas, trechos=trechos, geometria=geo,
                n_armadas=sum(e['armada'] for e in estacas),
                n_primarias=sum(not e['armada'] for e in estacas),
                area_planta=area, avisos=avisos)
