"""Contrafortes no muro em L (item 8.51; `docs/ESPEC-8.51-contrafortes.md`; hipóteses na D-176, a confirmar pelo engenheiro). Sem Streamlit.

Haste, decisão do engenheiro em 2026-11-02: placa engastada nos contrafortes e na base, livre no topo (Domingues, 1997, 1.2.3 e 3.5.2; `placa`), no painel interno e, no balanço de L/2 da extremidade, com o lado da ponta livre; governa o maior dos dois, por momento. Cortante da haste e talão em faixas: M no apoio = p·L²/8, do balanço de extremidade de até L/2; M no vão = p·L²/16; V = 0,6·p·L. L = espaçamento entre eixos, a favor da segurança. A pior faixa sai da varredura das cotas. Contraforte: viga em balanço engastada na base, seção T com a haste como mesa (NBR 6118:2026, 14.6.2.2; balanço, a = 2·l), carga na largura do espaçamento. Inclinado: a armadura segue a face, Fs = Md/(z·cos θ), e o cortante é reduzido por Fs·sen θ.
Talão a favor da segurança: sem a reação do terreno, que aliviaria a faixa.
Talão com viga de ancoragem (o dente no fim do talão, item 8.51h; decisão do engenheiro): laje isostática armada numa direção, entre a haste e a viga, com o balanço da ponta e a reação do terreno, e viga contínua nos contrafortes (Moliterno, 1980, IV.5.2.3.3 e IV.5.2.3.4; Domingues, 1997, 3.5.6). Sem viga: a faixa acima, com aviso.
Armaduras próprias: `haste_h` (horizontal, nas duas faces da haste), `talao_l` (longitudinal, nas duas faces do talão), `n` barras de Ø `phi` no contraforte, estribos e tirantes verticais de suspensão do talão, `viga_anc` na viga de ancoragem.
"""
import math

from estructo.fundacoes.cortinas.motor import armadura as _AR
from estructo.fundacoes.cortinas.motor import dimensionamento as D
from estructo.fundacoes.cortinas.motor import esforcos as ES
from estructo.fundacoes.cortinas.motor import placa as PL
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ELEMENTO_HASTE, ELEMENTO_TALAO, ELEMENTO_CONTRAFORTE, ELEMENTO_VIGA = 'haste (laje)', 'talão (laje)', 'contraforte', 'viga de ancoragem'
FONTE_LAJE = 'Haste: placa (Domingues, 1997). Talão: laje isostática (Moliterno, 1980) ou faixa, M⁻ = p·L²/8, M⁺ = p·L²/16, V = 0,6·p·L. NBR 6118:2026, 17.2, 19.4, 17.3.3'
FONTE_T = 'NBR 6118:2026, 14.6.2.2, 17.2, 17.4 (modelo I), 18.3'
N_NIVEIS = 11
FAIXA_USUAL = (.4, .85)       # espaçamento/H: dos exemplos de Moliterno (3,00/7,00 e 4,00/5,65) e Domingues (3,50/4,20), não é limite: só aviso (D-176)
COBRIMENTO_RASGO = .03


def ativo(segment):
    c = segment['section'].get('contrafortes') or {}
    return bool(c.get('enabled'))


def poligono(sec):
    """Contorno do contraforte na seção. A face da frente segue a face do aterro do fuste, inclusive no trapezoidal. Reto: face traseira vertical. Inclinado: `b_topo` medido da face no topo."""
    c = sec['contrafortes']
    hb, H, bb = float(sec['base_height']), float(sec['wall_height']), float(c['b_base'])
    x_b, x_t = S.x_face_aterro(sec, hb), S.x_face_aterro(sec, H)
    tras_b = x_b + bb
    tras_t = tras_b if c['tipo'] == 'reto' else x_t + float(c['b_topo'])
    return [(x_b, hb), (tras_b, hb), (tras_t, H), (x_t, H)]


def geometria(segment):
    """Área lateral, volume por metro de muro e centroide, no x e y de `secao`."""
    sec = segment['section']
    c = sec['contrafortes']
    pts = poligono(sec)
    p = S.poligono(pts if abs(pts[2][0] - pts[3][0]) > 1e-9 else pts[:2] + pts[3:])
    L = float(sec['wall_height']) - float(sec['base_height'])
    s, t = float(c['espacamento']), float(c['t'])
    A = abs(float(p['area']))
    bb, bt = pts[1][0] - pts[0][0], pts[2][0] - pts[3][0]
    return dict(tipo=c['tipo'], t=t, s=s, b_base=bb, b_topo=bt, L=L, area=A, volume_m=A * t / s, x=float(p['xc']), y=float(p['yc']), x0=pts[0][0],
                theta=math.atan2(pts[1][0] - pts[2][0], L))


def gamma_em(segment, y):
    """Peso específico do solo na cota y (da face inferior da base): pela camada, γsat abaixo do NA de cálculo."""
    so = segment['soil']
    z = float(so['h_soil']) - y
    k = so
    t_ = 0.
    for c in so.get('layers') or ():
        t_ += float(c.get('thickness') or 0.)
        k = c
        if z < t_:
            break
    na = so.get('water_level')
    return float((k.get('gamma_sat') or so.get('gamma_sat') or k['gamma']) if na is not None and y < float(na) else k['gamma'])


def _peso_solo_area(segment, n=40):
    """∫γ·b(y) dy do solo que o contraforte ocupa, só até o terreno; kN/m por metro de espessura."""
    sec = segment['section']
    pts = poligono(sec)
    hb, H = float(sec['base_height']), float(sec['wall_height'])
    hs = min(float(segment['soil']['h_soil']), H)
    tot = 0.
    if hs <= hb:
        return 0.
    dy = (hs - hb) / n
    for i in range(n):
        y = hb + (i + .5) * dy
        f = (y - hb) / (H - hb)
        tot += gamma_em(segment, y) * (pts[1][0] + (pts[2][0] - pts[1][0]) * f - (pts[0][0] + (pts[3][0] - pts[0][0]) * f)) * dy
    return tot


def forca_peso(segment):
    """Peso médio por metro: o concreto menos o solo que ele ocupa, por camada e com γsat abaixo do NA, no centroide (D-176)."""
    g = geometria(segment)
    gc = float(segment['materials']['concrete_weight'])
    return dict(g, V=(gc * g['area'] - _peso_solo_area(segment)) * g['t'] / g['s'])


def posicoes(L, s, segment=None):
    """Posições ao longo do trecho. Com estacas: as da linha do tardoz, um contraforte sobre cada estaca. Sem estacas: n = menor inteiro com L/n ≤ s, o primeiro a meio vão."""
    f = (segment or {}).get('foundation') or {}
    if f.get('type') != 'direct' and f.get('piles'):
        from estructo.fundacoes.cortinas.motor import estacas as E_
        pl = f['piles']
        return list(E_.estacas_da_linha(float(L), float(s), float(pl['diameter']))['ts'])
    n = max(int(math.ceil(float(L) / float(s) - 1e-9)), 1)
    return [(k + .5) * float(L) / n for k in range(n)]


def quantidades(segment, L):
    """Concreto e estimativa rápida do aço dos contrafortes do trecho. Barra: comprimento da face traseira, sem ancoragem nem ganchos. Estribo: 2·(b médio + t), a cada est_s, ao longo da altura. Massa linear ≈ 0,00617·Ø² kg/m (NBR 7480:2007).
    O aço do quantitativo vem das posições do detalhamento; esta massa não entra nele."""
    g = geometria(segment)
    arm = _arm(segment)
    n = len(posicoes(L, g['s'], segment))
    Lf = math.hypot(g['L'], g['b_base'] - g['b_topo'])
    ml, me = .00617 * arm['phi'] ** 2, .00617 * arm['est_phi'] ** 2
    b_med = (g['b_base'] + g['b_topo']) / 2.
    n_est = int(math.ceil(g['L'] / arm['est_s']))
    return dict(n=n, volume=n * g['area'] * g['t'], forma=n * 2. * g['area'], massa_barras=n * arm['n'] * Lf * ml, massa_estribos=n * n_est * 2. * (b_med + g['t']) * me)


def _pressao(pts, y):
    v = 0.
    for (y1, p1), (y2, p2) in zip(pts, pts[1:]):
        a, b = min(y1, y2), max(y1, y2)
        if a - 1e-9 <= y <= b + 1e-9 and b > a:
            v = max(v, p1 + (p2 - p1) * (y - y1) / (y2 - y1))
    return v


def pressao_faixa(cargas, y, fatores):
    """Pressão na faixa horizontal da cota y: Σ γ·σ dos três grupos, kPa."""
    dg = cargas['diagramas']
    s0, sq = _pressao(dg['sem_sobrecarga'], y), _pressao(dg['com_sobrecarga'], y)
    return fatores[ES.G_EMPUXO] * s0 + fatores[ES.G_Q_EMPUXO] * (sq - s0) + fatores[ES.G_AGUA] * _pressao(dg['agua'], y)


def momentos_faixa(p, L):
    # no apoio, governa o balanço de extremidade, de até L/2: o primeiro contraforte fica a meio vão da ponta: p·(L/2)²/2 = p·L²/8 > p·L²/12
    return dict(M_apoio=p * L * L / 8., M_vao=p * L * L / 16., V=.6 * p * L)


def _flexao(segment, elem, nome, Md, Mf, d, h, bar, checks):
    m = segment['materials']
    fck, fyk, gc, gs = m['fck'], m['fyk'], m['gamma_c'], m['gamma_s']
    fl = D.flexao_simples(Md, 1., d, fck, fyk, gc, gs)
    As_min = D.rho_min(fck, fyk, gc, gs) * h
    As = D._as(bar)
    if fl['As'] is None:
        checks.append(D._check(elem, nome, D.NAO_ATENDE, Md, None, f'Md = {D._n(_U.vt(Md, 'momento_m'), _U.ct(2))} {_U.ut('momento_m')}: seção insuficiente em flexão simples (x/d acima do limite).', FONTE_LAJE))
        return
    nec = max(fl['As'], As_min)
    det = f'Md = {D._n(_U.vt(Md, 'momento_m'), _U.ct(2))} {_U.ut('momento_m')}; As,nec = {D._cm2(nec)} cm²/m; {D._bar_txt(bar)}: {D._cm2(As)} cm²/m'
    checks.append(D._check(elem, nome, D._estado(As >= nec - 1e-12), nec / As, 1., det, FONTE_LAJE, [det], As_nec=nec, As_fornecida=As))
    if Mf > 0.:
        fis = D._fissuracao(Mf, 1., d, h, bar, m)
        lim = D.WK_LIMITE[m['exposure_class']]
        det = f'wk = {D._n(fis["wk"], 3)} mm ≤ {D._n(lim, 2)} mm' if fis['wk'] <= lim else f'wk = {D._n(fis["wk"], 3)} mm > {D._n(lim, 2)} mm'
        checks.append(D._check(elem, nome.replace('Flexão', 'Fissuração').replace('flexão', 'fissuração'), D._estado(fis['wk'] <= lim), fis['wk'], lim, det, FONTE_LAJE, [det]))


def _corte_laje(segment, elem, Vd, d, bar, checks, nome='Cortante — faixa'):
    m = segment['materials']
    c = D.vrd1_laje(d, D._as(bar), m['fck'], m['gamma_c'])
    det = f"Vd = {D._n(_U.vt(Vd, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}; VRd1 = {D._n(_U.vt(c['VRd1'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}"
    checks.append(D._check(elem, nome, D._estado(Vd <= c['VRd1'] + 1e-9), Vd, c['VRd1'], det, FONTE_LAJE, [det]))


def viga_ativa(segment):
    """O dente no fim do talão faz de viga de ancoragem, só na fundação direta e só se o contraforte alcança o eixo dele: sem isso, a viga não tem apoio."""
    sec = segment['section']
    k = sec.get('key') or {}
    if not (segment['foundation']['type'] == 'direct' and bool(k.get('enabled')) and float(k['position']) + float(k['width']) >= float(sec['B']) - .01):
        return False
    if not sec.get('contrafortes'):          # trecho sem o bloco de contrafortes (projeto antigo/exemplo): não há viga
        return False
    return poligono(sec)[1][0] >= float(k['position']) + float(k['width']) / 2. - 1e-9


def ramos_viga(segment):
    """Abscissas dos ramos de suspensão dentro da largura da viga: os outros não a abraçam. Ramo da largura útil do contraforte, até onde ele tem altura para ancorar (NBR 6118:2026, 9.4.2)."""
    from estructo.fundacoes.cortinas.motor import ancoragem as A_
    sec, m = segment['section'], segment['materials']
    k, arm = sec['key'], _arm(segment)
    cs, hb = float(m['cover_soil']), float(sec['base_height'])
    lb = A_.lb_necessario(A_.lb_basico(arm['sus_phi'], m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'], True), arm['sus_phi'], 1., 1.)
    pts = poligono(sec)
    H = float(sec['wall_height'])
    topo = min(hb + lb, H - cs)
    x_lim = pts[1][0] + (pts[2][0] - pts[1][0]) * (topo - hb) / (H - hb) - cs
    x0, x1 = float(k['position']) + cs + arm['est_phi'] / 1000., min(float(k['position']) + float(k['width']) - cs - arm['est_phi'] / 1000., x_lim)
    if x1 < x0 - 1e-9:
        return [], topo
    n = int(math.floor((x1 - x0) / arm['sus_s'] + 1e-9)) + 1
    return [x0 + i * arm['sus_s'] for i in range(n)], topo


def laje_talao(s, M_A, q, n=400):
    """Laje isostática de vão s, u de 0 (haste) a s (viga). M_A: momento do balanço da ponta no apoio A, > 0 tracionando embaixo. q(u): carga líquida, > 0 para baixo (solo, peso e sobrecarga menos a reação do terreno). M(u) = M_A·(1 − u/s) + M da viga simples; Moliterno (1980), p. 121-122. M > 0 traciona embaixo. Devolve M_max, M_min, R_A, R_B e V, o maior cortante em módulo."""
    du = s / n
    us = [(i + .5) * du for i in range(n)]
    qs = [float(q(u)) for u in us]
    Q = sum(qs) * du
    mq = sum(q_ * u for q_, u in zip(qs, us)) * du
    R_B = mq / s + M_A / s
    R_A = Q - mq / s - M_A / s
    M, M_max, M_min, Qa, Mu, V_ = M_A, M_A, M_A, 0., 0., abs(R_A)
    for i, (q_, u) in enumerate(zip(qs, us)):
        Qa += q_ * du
        Mu += q_ * du * u
        x = (i + 1) * du
        M = M_A + R_A * x - (Qa * x - Mu)
        M_max, M_min, V_ = max(M_max, M), min(M_min, M), max(V_, abs(R_A - Qa))
    return dict(M_max=M_max, M_min=M_min, R_A=R_A, R_B=R_B, V=V_)


def viga_continua(q, L, n, inicio='balanco', fim='balanco', balanco=0.):
    """Viga contínua de n vãos iguais L com q uniforme, pelos três momentos (Süssekind, v. 2): M_{i−1} + 4·M_i + M_{i+1} = q·L²/2. Extremos: 'apoio', M = 0; 'balanco', M = q·a²/2; 'engaste', 2·M_n + M_{n−1} = q·L²/4. M > 0 traciona em cima. Devolve M por apoio, V nos extremos de cada vão, M_apoio e M_vao, os máximos."""
    import numpy as np
    A = np.zeros((n + 1, n + 1))
    b = np.zeros(n + 1)
    for i in range(1, n):
        A[i, i - 1], A[i, i], A[i, i + 1], b[i] = 1., 4., 1., q * L * L / 2.
    for i_, viz, tipo in ((0, 1, inicio), (n, n - 1, fim)):
        if tipo == 'engaste':
            A[i_, i_], A[i_, viz], b[i_] = 2., 1., q * L * L / 4.
        else:
            A[i_, i_], b[i_] = 1., (q * balanco * balanco / 2. if tipo == 'balanco' else 0.)
    M = np.linalg.solve(A, b)
    V, vaos = [], []
    for i in range(n):
        Va = q * L / 2. + (M[i] - M[i + 1]) / L     # à esquerda do vão, para cima
        Vb = q * L - Va
        V += [float(Va), float(Vb)]
        vaos.append(Va * Va / (2. * q) - M[i] if q > 0. else 0.)
    # reação de cada apoio: os dois cortantes vizinhos, ou o do balanço na ponta
    Rs = [(q * balanco if inicio == 'balanco' else 0.) + V[0]] + [V[2 * i + 1] + V[2 * i + 2] for i in range(n - 1)] + [V[-1] + (q * balanco if fim == 'balanco' else 0.)]
    return dict(M=[float(x) for x in M], V=V, M_apoio=float(np.max(M)), M_vao=float(max(vaos)), V_max=max(max(V), q * balanco), R_max=max(Rs))


def laje_do_caso(cargas, tensao, x_a, x_b, B, M_A):
    """Laje de um caso de carga. `cargas`: [(F, x)] já com os fatores, cada uma distribuída no maior trecho simétrico em torno de x dentro de [x_a, B]; a que fica em x_a ou B é concentrada. `tensao(x)`: reação total (σ' + γw·u). O que está além do eixo da viga, x_b, vai direto para ela.
    Devolve os valores de `laje_talao`, com R_B somado desse trecho."""
    faixas, pontos = [], []
    for F, x in cargas:
        h_ = min(x - x_a, B - x)
        if h_ <= 1e-9:
            pontos.append((F, x))
        else:
            faixas.append((F / (2. * h_), x - h_, x + h_))
    dens = lambda x: sum(d_ for d_, x0, x1 in faixas if x0 - 1e-12 <= x <= x1 + 1e-12) - tensao(x)
    s = x_b - x_a
    lj = laje_talao(s, M_A, lambda u: dens(x_a + u))
    n, extra = 100, 0.
    for i in range(n):
        x = x_b + (B - x_b) * (i + .5) / n
        extra += dens(x) * (B - x_b) / n
    extra += sum(F for F, x in pontos if x >= x_b)
    # carga concentrada na face da haste não entra na laje; a que está no vão não existe: `h_` só zera nos extremos
    return dict(lj, R_B=lj['R_B'] + extra)


def _talao_laje(segment):
    """Laje do talão em todos os casos de `esforcos.casos_base`: cada grupo com o fator favorável ou desfavorável, a reação recalculada, Ev, água e o momento da ponta do próprio caso (D-34). Inclui o peso médio do contraforte, que está na reação. Devolve a envoltória ELU, a frequente e o vão."""
    from estructo.fundacoes.cortinas.motor import estabilidade as EB
    sec = segment['section']
    k = sec['key']
    dados = ES.preparar_base(segment)
    c_t = dados['consoles']['talao']
    x_a, B = c_t['face'], float(sec['B'])
    x_b = float(k['position']) + float(k['width']) / 2.
    pf = forca_peso(segment)
    res = {}
    for comb in ('ELU', 'FREQUENTE'):
        env = None
        for c in ES.casos_base(dados, segment['criteria'], comb):
            if c['regime'] == 'fora':
                continue
            f_ = c['fatores']
            fw = f_[ES.G_AGUA]
            sp = dados['subpressao']
            cargas = [(f_[q_['grupo']] * q_['F'], q_['x']) for q_ in c_t['cargas']]
            cargas.append((f_[ES.G_CONCRETO] * pf['V'], pf['x']))
            M_A = c['ponta']['M'] if 'ponta' in c else 0.
            tens = lambda x, d_=c['dist'], w_=fw: EB.tensao_em(d_, x) + w_ * EB._u_em(sp, x)
            lj = laje_do_caso(cargas, tens, x_a, x_b, B, M_A)
            if env is None:
                env = dict(lj)
            else:
                env = dict(M_max=max(env['M_max'], lj['M_max']), M_min=min(env['M_min'], lj['M_min']), R_B=max(env['R_B'], lj['R_B']), R_A=max(env['R_A'], lj['R_A']), V=max(env['V'], lj['V']))
        res[comb] = env
    return res['ELU'], res['FREQUENTE'], x_b - x_a


def _viga_checks(segment, q_v, s, fe, checks):
    arm = _arm(segment)['viga_anc']
    sec, m, rf = segment['section'], segment['materials'], segment['reinforcement']
    k = sec['key']
    bw, h = float(k['width']), float(sec['base_height']) + float(k['height'])
    cs_, fi_, fe_ = float(m['cover_soil']), arm['phi'] / 1000., arm['est_phi'] / 1000.
    # o apoio tem as barras por baixo da malha superior da base; o vão, só o cobrimento e o estribo, no dente
    d_sup = h - cs_ - rf['distribution']['diameter'] / 1000. - rf['base_top']['diameter'] / 1000. - fe_ - fi_ / 2.
    d_inf = h - cs_ - fe_ - fi_ / 2.
    # balanço de s/2 nas pontas, que `posicoes` deixa; oito vãos representam o muro longo
    r = viga_continua(q_v, s, 8, 'balanco', 'balanco', s / 2.)
    fck, fyk, gc_, gs = m['fck'], m['fyk'], m['gamma_c'], m['gamma_s']
    rho = D.rho_min(fck, fyk, gc_, gs)
    A1 = math.pi * arm['phi'] ** 2 / 4. * 1e-6
    fonte = 'Moliterno, Caderno de muros de arrimo, IV.5.2.3.4; NBR 6118:2026, 17.2, 17.4'
    d = min(d_sup, d_inf)
    for nome, Md, n, d_ in (('apoio', r['M_apoio'], arm['n_sup'], d_sup), ('vão', r['M_vao'], arm['n_inf'], d_inf)):
        n = int(n)
        livre = (bw - 2. * (cs_ + fe_) - n * fi_) / max(n - 1, 1)
        lim = max(.02, fi_)
        if n > 1:
            det = f'{n} Ø{D._n(arm["phi"], 0)} no {nome}: livre {D._n(livre * 1000., 1)} mm; mínimo {D._n(lim * 1000., 1)} mm'
            checks.append(D._check(ELEMENTO_VIGA, f'Viga de ancoragem: barras em uma camada, {nome}', D._estado(livre >= lim - 1e-9), livre, lim, det, 'NBR 6118:2026, 18.3.2.2', [det]))
        fl = D.flexao_simples(Md, bw, d_, fck, fyk, gc_, gs)
        As = n * A1
        if fl['As'] is None:
            checks.append(D._check(ELEMENTO_VIGA, f'Viga de ancoragem: flexão no {nome}', D.NAO_ATENDE, Md, None, f'Md = {D._n(_U.vt(Md, 'momento'), _U.ct(2))} {_U.ut('momento')}: seção insuficiente em flexão simples.', fonte))
            continue
        nec = max(fl['As'], rho * bw * h)
        det = f'Md = {D._n(_U.vt(Md, 'momento'), _U.ct(2))} {_U.ut('momento')}; As,nec = {D._cm2(nec)} cm²; {int(n)} Ø{D._n(arm["phi"], 0)}: {D._cm2(As)} cm²'
        checks.append(D._check(ELEMENTO_VIGA, f'Viga de ancoragem: flexão no {nome}', D._estado(As >= nec - 1e-12), nec / As, 1., det, fonte, [det], As_nec=nec, As_fornecida=As))
    fcd, fyd, fctd_ = float(fck) * 1000. / float(gc_), float(fyk) * 1000. / float(gs), D.fctd(fck, gc_) * 1000.
    V = r['V_max']
    VRd2 = .27 * (1. - float(fck) / 250.) * fcd * bw * d
    Vc = .6 * fctd_ * bw * d
    Asw_s = 2. * math.pi * arm['est_phi'] ** 2 / 4. * 1e-6 / arm['est_s']
    Asw_nec = max(.2 * D.fctm(fck) / float(fyk) * bw, max(V - Vc, 0.) / (.9 * d * fyd))
    ut = max(V / VRd2, Asw_nec / Asw_s)
    det = f'Vd = {D._n(_U.vt(V, 'forca'), _U.ct(2))} {_U.ut('forca')}; VRd2 = {D._n(_U.vt(VRd2, 'forca'), _U.ct(2))} {_U.ut('forca')}; Vc = {D._n(_U.vt(Vc, 'forca'), _U.ct(2))} {_U.ut('forca')}; estribos: {D._cm2(Asw_nec)} cm²/m; adotado {D._cm2(Asw_s)} cm²/m'
    checks.append(D._check(ELEMENTO_VIGA, 'Viga de ancoragem: cortante', D._estado(ut <= 1.), ut, 1., det, 'NBR 6118:2026, 17.4 (modelo I)', [det]))
    return dict(r, q=q_v, d=d, d_sup=d_sup, d_inf=d_inf)


def _arm(segment):
    c = segment['section']['contrafortes']
    return dict(viga_anc=dict(c.get('viga_anc') or dict(n_sup=4, n_inf=2, phi=16., est_phi=8., est_s=.15)), n=int(c.get('n', 4)), phi=float(c.get('phi', 16.)), est_phi=float(c.get('est_phi', 8.)), est_s=float(c.get('est_s', .15)), sus_phi=float(c.get('sus_phi', 10.)), sus_s=float(c.get('sus_s', .15)),
                haste_h=dict(c.get('haste_h') or dict(diameter=10., spacing=.15)), talao_l=dict(c.get('talao_l') or dict(diameter=12.5, spacing=.15)))


def ancoragem_barra(segment):
    """Barra do contraforte na base: y0 da camada inferior, por dentro das barras da base; lb; trecho ao longo do talão, até completar lb, com 10Ø no mínimo e sem passar do contraforte; `disp`, o que cabe: base + talão (NBR 6118:2026, 9.4.2). Mesma conta no check e no detalhamento."""
    from estructo.fundacoes.cortinas.motor import ancoragem as A_
    m, r = segment['materials'], segment['reinforcement']
    g = geometria(segment)
    arm = _arm(segment)
    phi, cs, hb = arm['phi'] / 1000., float(m['cover_soil']), float(segment['section']['base_height'])
    y0 = cs + r['base_bottom']['diameter'] / 1000. + arm['talao_l']['diameter'] / 1000. + phi / 2.
    lb = A_.lb_necessario(A_.lb_basico(arm['phi'], m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'], True), arm['phi'], 1., 1.)
    lim = g['b_base'] - 2. * cs
    return dict(y0=y0, lb=lb, lh=min(max(lb - (hb - y0), 10. * phi), lim), disp=hb - y0 + lim)


def secao_t(segment, y):
    """Largura colaborante e altura útil do contraforte na cota y. bf = bw + 2·b1, b1 ≤ 0,5·(s − t) e ≤ 0,1·a, com a = 2·l no balanço (NBR 6118:2026, 14.6.2.2)."""
    g = geometria(segment)
    sec = segment['section']
    tf = ES.espessura_fuste(sec, y)
    frac = (y - float(sec['base_height'])) / g['L']
    b = g['b_base'] + (g['b_topo'] - g['b_base']) * frac
    arm = _arm(segment)
    m = segment['materials']
    # cobrimento normal à face inclinada
    d = tf + b - (float(m['cover_soil']) + arm['est_phi'] / 1000. + arm['phi'] / 2000.) / math.cos(g['theta'])
    bf = g['t'] + 2. * min(.5 * (g['s'] - g['t']), .1 * 2. * g['L'])
    return dict(bf=bf, bw=g['t'], hf=tf, d=d, b=b, theta=g['theta'])


def contraforte_em(segment, cargas, y, fatores):
    """Md, Vd e, no inclinado, a força na armadura e o cortante reduzido, na cota y."""
    g = geometria(segment)
    V, M = ES.esforcos_fuste_em(cargas, y, fatores)
    Vd, Md = V * g['s'], M * g['s']
    t = secao_t(segment, y)
    m = segment['materials']
    fl = D.flexao_simples(Md, t['bf'], t['d'], m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])
    # mesa: com x além dela, a seção é retangular com a alma, a favor da segurança
    if fl['As'] is not None and fl['x_d'] * t['d'] * .8 > t['hf']:
        fl = D.flexao_simples(Md, t['bw'], t['d'], m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])
    z = None if fl['As'] is None else t['d'] * (1. - .4 * fl['x_d'])
    Fs = None if z is None else Md / z / math.cos(t['theta'])
    return dict(Md=Md, Vd=Vd, As=fl['As'], z=z, Fs=Fs, Vd_red=abs(Vd) - (0. if Fs is None else Fs * math.sin(t['theta'])), **t)


def verificar(segment, checks, avisos):
    """Haste, talão e contraforte (itens 8.51c e 8.51d). Acrescenta em `checks` e `avisos`; devolve o resumo dos esforços."""
    g = geometria(segment)
    sec, m, r, so = segment['section'], segment['materials'], segment['reinforcement'], segment['soil']
    H, hb, s = float(sec['wall_height']), float(sec['base_height']), g['s']
    if not FAIXA_USUAL[0] * H <= s <= FAIXA_USUAL[1] * H:
        avisos.append(f'Contrafortes a {D._n(s)} m: fora da faixa dos exemplos publicados, de 0,4 a 0,85·H.')
    cargas = ES.cargas_fuste(segment)
    fe = ES.fatores_fuste(segment['criteria'], 'ELU')
    ff = ES.fatores_fuste(segment['criteria'], 'FREQUENTE')
    arm = _arm(segment)
    bar_h, bar_l = arm['haste_h'], arm['talao_l']
    rho = D.rho_min(m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])
    # item 8.77b: com o arranjo do 8.77 as verticais ficam por fora e as horizontais da haste por dentro (d delas menor)
    fora = _AR.principal_por_fora(segment)
    fv_s = r['stem_soil']['diameter'] / 1000. if fora else 0.
    fv_l = r['stem_free']['diameter'] / 1000. if fora else 0.
    fh_v = 0. if fora else bar_h['diameter'] / 1000.
    # a pior faixa, por As necessária em cada cota: pressão, espessura e d mudam com a altura
    pior = None
    for i in range(N_NIVEIS + 1):
        y = hb + (H - hb) * i / N_NIVEIS
        pd_ = pressao_faixa(cargas, y + (1e-6 if i == 0 else (-1e-6 if i == N_NIVEIS else 0.)), fe)
        t_ = ES.espessura_fuste(sec, y)
        dd = t_ - float(m['cover_soil']) - fv_s - bar_h['diameter'] / 2000.
        gn_ = D.gamma_n_balanco(t_) if t_ < .19 else 1.
        Md_ = gn_ * momentos_faixa(pd_, s)['M_apoio']
        fl_ = D.flexao_simples(Md_, 1., dd, m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])
        crit = float('inf') if fl_['As'] is None else max(fl_['As'], rho * t_)
        if pior is None or crit > pior[0] + 1e-12 or (crit >= pior[0] - 1e-12 and pd_ > pior[1]):
            pior = (crit, pd_, y, t_, gn_)
    _, pd, y0, t0, gn = pior
    pf = pressao_faixa(cargas, y0 + 1e-6 if y0 < H else y0 - 1e-6, ff)
    # camadas: o pico fica na interface, fora das cotas regulares
    for (yi, _) in cargas['diagramas']['com_sobrecarga']:
        if hb < yi < H:
            p_i = pressao_faixa(cargas, yi, fe)
            if p_i > pd:
                t_i = ES.espessura_fuste(sec, yi)
                if t_i <= t0 + 1e-9 or p_i * (t0 / t_i) > pd:
                    pd, y0, t0 = p_i, yi, t_i
                    pf = pressao_faixa(cargas, yi, ff)
                    gn = D.gamma_n_balanco(t0) if t0 < .19 else 1.
    d_s = t0 - float(m['cover_soil']) - fv_s - bar_h['diameter'] / 2000.
    d_l = t0 - float(m['cover_free']) - fv_l - bar_h['diameter'] / 2000.
    ms, mf = momentos_faixa(pd, s), momentos_faixa(pf, s)
    # placa com as pressões reais, de rigidez constante; d e h pela cota que governa. Interno, largura s; extremo, o balanço de s/2, que `posicoes` deixa nas pontas, com o lado da ponta livre. Governa o maior
    Ly = H - hb
    plc = lambda fat, Lx, lado: PL.resolver(Lx, Ly, lambda v: pressao_faixa(cargas, min(hb + max(v, 1e-6), H - 1e-6), fat), lado_esq=lado)
    interno, extremo = plc(fe, s, 'engaste'), plc(fe, s / 2., 'livre')
    interno_f, extremo_f = plc(ff, s, 'engaste'), plc(ff, s / 2., 'livre')
    junta = lambda i_, e_: dict(mx_apoio=max(i_['mx_apoio'], e_['mx_apoio']), my_base=max(i_['my_base'], e_['my_base']), my_vao=max(i_['my_vao'], e_['my_vao']), mx_vao=max(i_['mx_vao'], i_['mx_topo']))
    placa, placa_f = junta(interno, extremo), junta(interno_f, extremo_f)
    placa['interno'], placa['extremo'] = interno, extremo
    y_v = interno['y_my_vao'] if interno['my_vao'] >= extremo['my_vao'] else extremo['y_my_vao']
    # γn da NBR 6118:2026, 13.2.4.1: a placa da extremidade é balanço, e o painel interno, de vão grande, tende a ele: nos dois, a favor da segurança
    gn = D.gamma_n_balanco(t0) if t0 < .19 else 1.
    ms = dict(ms, M_apoio=gn * placa['mx_apoio'], M_vao=gn * placa['mx_vao'])
    _flexao(segment, ELEMENTO_HASTE, f'Flexão — horizontal nos contrafortes, face do aterro (y = {D._n(y0)} m)', ms['M_apoio'], placa_f['mx_apoio'], d_s, t0, bar_h, checks)
    _flexao(segment, ELEMENTO_HASTE, f'Flexão — horizontal no vão, face livre (y = {D._n(y0)} m)', ms['M_vao'], placa_f['mx_vao'], d_l, t0, bar_h, checks)
    _corte_laje(segment, ELEMENTO_HASTE, gn * ms['V'], d_s, bar_h, checks)
    As_h = D._as(bar_h)
    checks.append(D._detalhamento(ELEMENTO_HASTE, bar_h, t0, 2. * As_h, 'duas faces'))
    # armadura vertical da haste: na base e no vão, pela placa, por dentro das horizontais
    t_b, t_v = ES.espessura_fuste(sec, hb), ES.espessura_fuste(sec, hb + y_v)
    b_v, b_l = r['stem_soil'], r['stem_free']
    gn_b, gn_v = (D.gamma_n_balanco(x_) if x_ < .19 else 1. for x_ in (t_b, t_v))
    _flexao(segment, ELEMENTO_HASTE, 'Flexão — vertical na base, face do aterro', gn_b * placa['my_base'], placa_f['my_base'], t_b - float(m['cover_soil']) - fh_v - b_v['diameter'] / 2000., t_b, b_v, checks)
    _flexao(segment, ELEMENTO_HASTE, 'Flexão — vertical no vão, face livre', gn_v * placa['my_vao'], placa_f['my_vao'], t_v - float(m['cover_free']) - fh_v - b_l['diameter'] / 2000., t_v, b_l, checks)
    checks.append(D._distribuicao(ELEMENTO_HASTE, b_v, As_h, t0, rho))
    # talão: peso do solo, por camada e com a cunha do terrapleno, da base e a sobrecarga, sem a reação do terreno
    q = float(so.get('q') or 0.)
    hs = max(float(so['h_soil']) - hb, 0.)
    n_ = 20
    psolo = sum(gamma_em(segment, hb + (i + .5) * hs / n_) * hs / n_ for i in range(n_)) if hs > 0. else 0.
    beta = float(so.get('beta') or 0.)
    if beta > 0.:
        psolo += gamma_em(segment, float(so['h_soil'])) * (float(sec['B']) - S.x_face_aterro(sec, min(float(so['h_soil']), H))) * math.tan(math.radians(beta))
    gc = float(m['concrete_weight'])
    p_t = fe[ES.G_EMPUXO] * (psolo + gc * hb) + fe[ES.G_Q_EMPUXO] * q
    pf_t = ff[ES.G_EMPUXO] * (psolo + gc * hb) + ff[ES.G_Q_EMPUXO] * q
    mt, mft = momentos_faixa(p_t, s), momentos_faixa(pf_t, s)
    cov = float(m['cover_soil'])
    viga_ok = viga_ativa(segment)
    res_viga, R_laje, lj_ = None, None, None
    if viga_ok:
        # item 8.51h: laje entre a haste e a viga; as barras principais são as transversais da base, por fora
        lj_, lj_f, s_l = _talao_laje(segment)
        # como no detalhe: as barras transversais ficam por dentro da distribuição da base
        fd_b = 0. if _AR.base_em_u(segment) else r['distribution']['diameter'] / 1000.     # item 8.77b: os U por fora
        d_b = hb - cov - fd_b - r['base_bottom']['diameter'] / 2000.
        d_top = hb - cov - fd_b - r['base_top']['diameter'] / 2000.
        if lj_ is None:
            checks.append(D._check(ELEMENTO_TALAO, 'Laje do talão', D.NAO_ATENDE, None, None, 'Resultante fora da base: sem reação do terreno para a laje.', FONTE_LAJE))
        else:
            _flexao(segment, ELEMENTO_TALAO, f'Laje do talão: flexão, face inferior (vão {D._n(s_l)} m)', max(lj_['M_max'], 0.), max(lj_f['M_max'], 0.) if lj_f else 0., d_b, hb, r['base_bottom'], checks)
            if lj_['M_min'] < -1e-6:
                _flexao(segment, ELEMENTO_TALAO, 'Laje do talão: flexão, face superior', -lj_['M_min'], -min(lj_f['M_min'], 0.) if lj_f else 0., d_top, hb, r['base_top'], checks)
            _corte_laje(segment, ELEMENTO_TALAO, lj_['V'], min(d_b, d_top), r['base_bottom'], checks, 'Laje do talão: cortante')
            checks.append(D._distribuicao(ELEMENTO_TALAO, bar_l, D._as(r['base_bottom']), hb, rho))
            # a carga da viga é a reação da laje, que já tem o peso do dente e o fator de cada grupo
            R_laje = lj_['R_B']
            if R_laje <= 0.:
                checks.append(D._check(ELEMENTO_TALAO, 'Laje do talão: apoio na viga', D.NAO_ATENDE, R_laje, 0., f'R = {D._n(_U.vt(R_laje, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}: a laje não comprime a viga; o modelo não se aplica.', FONTE_LAJE))
            else:
                res_viga = _viga_checks(segment, R_laje, s, fe, checks)
    else:
        if segment['foundation']['type'] == 'direct':
            avisos.append('Contrafortes: talão em faixa, sem a reação do terreno, porque não há viga de ancoragem apoiada. Com o dente no fim do talão e o contraforte alcançando o eixo dele, o talão passa a laje isostática com a reação, armadura bem menor.')
        # barras longitudinais, por dentro das transversais da base
        d_t = lambda bar_t: hb - cov - bar_t['diameter'] / 1000. - bar_l['diameter'] / 2000.
        _flexao(segment, ELEMENTO_TALAO, 'Flexão — faixa, nos contrafortes, face superior', mt['M_apoio'], mft['M_apoio'], d_t(r['base_top']), hb, bar_l, checks)
        _flexao(segment, ELEMENTO_TALAO, 'Flexão — faixa, no vão, face inferior', mt['M_vao'], mft['M_vao'], d_t(r['base_bottom']), hb, bar_l, checks)
        _corte_laje(segment, ELEMENTO_TALAO, mt['V'], d_t(r['base_top']), bar_l, checks)
        checks.append(D._detalhamento(ELEMENTO_TALAO, bar_l, hb, 2. * D._as(bar_l), 'duas faces'))
    # barras numa camada só, como em `secao_t`: livre ≥ máx(20 mm; Ø), NBR 6118:2026, 18.3.2.2
    if arm['n'] > 1:
        livre = (g['t'] - 2. * (float(m['cover_soil']) + arm['est_phi'] / 1000.) - arm['n'] * arm['phi'] / 1000.) / (arm['n'] - 1)
        lim = max(.02, arm['phi'] / 1000.)
        det = f"Livre entre as {arm['n']} barras Ø{D._n(arm['phi'], 0)}: {D._n(livre * 1000., 1)} mm; mínimo {D._n(lim * 1000., 1)} mm"
        checks.append(D._check(ELEMENTO_CONTRAFORTE, 'Barras em uma camada', D._estado(livre >= lim - 1e-9), livre, lim, det, 'NBR 6118:2026, 18.3.2.2', [det]))
    # o estribo fechado precisa caber: a perna do gancho e a dobra, na espessura do contraforte
    from estructo.fundacoes.cortinas.motor import ancoragem as A_
    h_e = g['t'] - 2. * float(m['cover_soil']) - arm['est_phi'] / 1000.
    # 05/11/2026: gancho a 90° se couber; senão a 45° interno (135°), também da 9.4.6.1 — contrafortes estreitos, como pilares
    tipo_g, _, nec_e = A_.gancho_estribo_que_cabe(arm['est_phi'], m['fyk'], h_e)
    det = (f"Eixo do estribo com {D._n(h_e * 100., 1)} cm; perna do gancho{'' if tipo_g == '90' else ' a 45° interno (135°)'} e "
           f"dobra: {D._n(nec_e * 100., 1)} cm. Sem caber, reduzir o cobrimento ou o Ø, ou aumentar t")
    checks.append(D._check(ELEMENTO_CONTRAFORTE, 'Estribo cabe na espessura', D._estado(h_e >= nec_e), nec_e, h_e, det, 'NBR 6118:2026, 9.4.6.1 e Tab. 9.2', [det]))
    # flambagem na construção, antes do reaterro: ℓf = 0,7·h, λ = 3,46·ℓf/t ≤ 80 (Moliterno, 1980, IV.5.2.4.1, com a NB-1/78; limite a conferir na NBR 6118:2026, D-176)
    lam = 3.46 * .7 * (H - hb) / g['t']
    det = f"λ = 3,46·0,7·{D._n(H - hb)}/{D._n(g['t'])} = {D._n(lam, 1)}; máximo 80"
    checks.append(D._check(ELEMENTO_CONTRAFORTE, 'Esbeltez na construção', D._estado(lam <= 80.), lam, 80., det, 'Moliterno, Caderno de muros de arrimo, IV.5.2.4.1 (a confirmar, D-176)', [det]))
    # contraforte: flexão e cortante nas cotas, ligações
    As_f = arm['n'] * math.pi * arm['phi'] ** 2 / 4. * 1e-6
    fyd = float(m['fyk']) * 1000. / float(m['gamma_s'])
    fcd = float(m['fck']) * 1000. / float(m['gamma_c'])
    fctd = D.fctd(m['fck'], m['gamma_c']) * 1000.
    Asw_s = 2. * math.pi * arm['est_phi'] ** 2 / 4. * 1e-6 / arm['est_s']
    # NBR 6118:2026, 17.4.1.1.1: ρsw,mín = 0,2·fctm/fywk
    Asw_min = .2 * D.fctm(m['fck']) / float(m['fyk']) * g['t']
    R_h = pd * s
    pior_f, pior_v, res = None, None, None
    for i in range(N_NIVEIS):
        y = hb + (H - hb) * i / N_NIVEIS
        c = contraforte_em(segment, cargas, y, fe)
        if c['d'] <= .05:
            continue
        nec = float('inf') if c['As'] is None else max((0. if c['Fs'] is None else c['Fs'] / fyd), c['As'], rho * g['t'] * (c['d'] + .05))
        if pior_f is None or nec > pior_f[0]:
            pior_f = (nec, y, c)
        VRd2 = .27 * (1. - float(m['fck']) / 250.) * fcd * g['t'] * c['d']
        Vc = .6 * fctd * g['t'] * c['d']
        # estribos: cortante pelo modelo I, somado à suspensão da haste na mesma cota, sem passar pelo mínimo
        V_ = abs(c['Vd_red'])
        Asw_v = max((V_ - Vc) / (.9 * c['d'] * fyd), 0.)
        R_y = pressao_faixa(cargas, y + 1e-6, fe) * s
        Asw_nec = max(Asw_min, Asw_v + R_y / fyd)
        ut = max(V_ / VRd2, Asw_nec / Asw_s)
        if pior_v is None or ut > pior_v[0]:
            pior_v = (ut, y, c, VRd2, Vc, Asw_nec)
        res = res or c
    nec, y_, c_ = pior_f
    det = f"y = {D._n(y_)} m: Md = {D._n(_U.vt(c_['Md'], 'momento'), _U.ct(2))} {_U.ut('momento')}, d = {D._n(c_['d'])} m; As,nec = {D._cm2(nec)} cm²; {arm['n']} Ø{D._n(arm['phi'], 0)}: {D._cm2(As_f)} cm²"
    checks.append(D._check(ELEMENTO_CONTRAFORTE, 'Flexão — tração na face traseira', D._estado(As_f >= nec), nec / As_f, 1., det, FONTE_T, [det], As_nec=nec, As_fornecida=As_f))
    ut, y_, c_, VRd2, Vc, Asw_nec = pior_v
    det = f"y = {D._n(y_)} m: Vd,red = {D._n(_U.vt(abs(c_['Vd_red']), 'forca'), _U.ct(2))} {_U.ut('forca')}; VRd2 = {D._n(_U.vt(VRd2, 'forca'), _U.ct(2))} {_U.ut('forca')}; Vc = {D._n(_U.vt(Vc, 'forca'), _U.ct(2))} {_U.ut('forca')}; estribos, com a suspensão da haste e o mínimo: {D._cm2(Asw_nec)} cm²/m; adotado {D._cm2(Asw_s)} cm²/m"
    checks.append(D._check(ELEMENTO_CONTRAFORTE, 'Cortante e ligação haste–contraforte', D._estado(ut <= 1.), ut, 1., det, FONTE_T, [det]))
    smax = min(.6 * c_['d'], .3)
    det = f"Estribos a cada {D._n(arm['est_s'])} m; s,máx = {D._n(smax)} m"
    checks.append(D._check(ELEMENTO_CONTRAFORTE, 'Espaçamento dos estribos', D._estado(arm['est_s'] <= smax + 1e-9), arm['est_s'], smax, det, 'NBR 6118:2026, 18.3.3.2', [det]))
    # o talão pendura no contraforte por tirantes verticais de suspensão, não pelos estribos
    Asus = 2. * math.pi * arm['sus_phi'] ** 2 / 4. * 1e-6 / arm['sus_s']
    R_t = p_t * s
    if res_viga is not None:
        # a viga de ancoragem entrega a reação na ponta do contraforte: só os ramos dentro da altura dela
        n_b = len(ramos_viga(segment)[0])
        As_b = n_b * 2. * math.pi * arm['sus_phi'] ** 2 / 4. * 1e-6
        R_c = res_viga['R_max']
        det = f'Viga de ancoragem: R = {D._n(_U.vt(R_c, 'forca'), _U.ct(2))} {_U.ut('forca')}; As,nec = {D._cm2(R_c / fyd)} cm²; {n_b} pares de ramos dentro da largura da viga: {D._cm2(As_b)} cm². Se faltar, aumentar o Ø ou reduzir o espaçamento da suspensão'
        checks.append(D._check(ELEMENTO_CONTRAFORTE, 'Ligação viga de ancoragem–contraforte', D._estado(As_b > 0. and As_b >= R_c / fyd), R_c / fyd / As_b if As_b > 0. else None, 1., det, FONTE_T, [det]))
    else:
        det = f'Talão: R = {D._n(_U.vt(R_t, 'forca_m'), _U.ct(2))} {_U.ut('forca_m')}; As,nec = {D._cm2(R_t / fyd)} cm²/m; suspensão vertical {D._cm2(Asus)} cm²/m'
        checks.append(D._check(ELEMENTO_CONTRAFORTE, 'Ligação talão–contraforte', D._estado(Asus >= R_t / fyd), R_t / fyd / Asus, 1., det, FONTE_T, [det]))
    # ancoragem das barras na base: a altura dela e o trecho dobrado ao longo do talão
    anc = ancoragem_barra(segment)
    lb, disp = anc['lb'], anc['disp']
    det = f"lb,nec = {D._n(lb)} m; disponível, altura da base mais o trecho ao longo do talão: {D._n(disp)} m"
    checks.append(D._check(ELEMENTO_CONTRAFORTE, 'Ancoragem das barras na base', D._estado(lb <= disp), lb, disp, det, 'NBR 6118:2026, 9.4.2', [det]))
    return dict(talao_modelo='laje' if viga_ok else 'faixa', laje_talao=lj_, viga=res_viga, R_talao_laje=R_laje, placa=placa, p_haste=pd, p_talao=p_t, haste=ms, talao=mt, contraforte=res, Asw_s=Asw_s, R_haste=R_h, R_talao=R_t)
