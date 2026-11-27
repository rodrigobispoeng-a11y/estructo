"""Detalhamento das armaduras: posições N1, N2… por trecho, tabela de aço e resumo por bitola
(item 5.1) — cálculo puro, sem Streamlit.

As posições saem do resultado do dimensionamento (Ø e espaçamento do modelo, ancoragem e cortes
do item 4.7); nada é digitado à mão. As decisões de convenção estão em docs/DUVIDAS.md (D-41).

Coordenadas da seção (as de murocalc/secao.py): x horizontal para o aterro, y para cima, origem
na aresta inferior externa da base; t = distância ao longo do trecho a partir do vértice inicial
(linha de referência da planta, D-22). Unidades: m, mm (Ø), kg; a tabela mostra cm.

CONVENÇÕES (cada uma citada na posição ou em D-41)
- Barra = polilinha do EIXO da barra, com raio de dobramento pelo eixo r = D/2 + Ø/2, D = pino da
  Tab. 9.1 da NBR 6118:2026 (`ancoragem.pino_dobramento`). Em cada dobra de ângulo θ a polilinha
  perde a tangente T = r·tan(θ/2) de cada lado e ganha o arco r·θ.
- Comprimento de corte unitário = Σ trechos retos (entre tangentes) + Σ arcos pelo eixo; cada
  trecho reto é arredondado PARA CIMA em cm inteiro (`arred`, como `armacao.arred` do SapataCalc,
  que arredonda cada medida de peça para cima) e o total também. O SapataCalc soma as dimensões
  externas das pernas (perna + reta + perna, sem tirar a curva): comprimento maior que o do eixo;
  aqui vale o do eixo (pedido do item 5.1), com a diferença registrada em D-41.
- Quantidade ao longo do trecho: n = ⌊(L − e0 − e1)/s⌋ + 1, primeiro eixo a e0 do vértice
  inicial; e = c + Ø/2 numa PONTA livre (c = cobrimento da face lateral) e e = s/2 num CANTO (a
  outra barra do trecho vizinho completa o espaçamento s). Mesma regra do SapataCalc
  (`_coords_malha`: primeira barra a c + Ø/2 da borda, espaçadas s).
- Cantos: L_ef = L + p0 + p1 (face mais longa, `prolongamentos_trecho`) para quantidade e
  comprimento; a colocação é limitada ao concreto (D-41); aço do canto não quantificado (pendência).
- Barras longitudinais (distribuição): comprimento da linha = L − e0 − e1, com e = c numa ponta e
  e = −ℓ0t/2 num canto (cada trecho avança metade do traspasse para dentro do vizinho); barras
  de 12 m (BARRA_COMERCIAL, como o SapataCalc) com emenda por traspasse ℓ0t em linhas mais
  longas.
- Fundação em estacas (item 6.3b, D-57): a malha da base fica entre as faixas das estacas; sobre
  cada estaca, feixe em U (esforço por estaca, NBR 6118:2026 22.7.4); estribo fechado e corridas
  "C=COR" da viga longitudinal; camadas de fora para dentro: cobrimento, estribo, armadura
  transversal, corrida.
- Massa: kg/m da Tabela 1 da NBR 7480:2007 (`MASSA_LINEAR`), sem perdas; o +10 % é opcional
  (`perda`), prática de obra — nem a norma nem o SapataCalc o aplicam.
- Numeração: N1… por trecho, na ordem fixa por elemento (ORDEM_PAPEIS); sem unificar posições
  iguais de trechos diferentes (como o SapataCalc, uma numeração por sapata); o consolidado do
  projeto soma por (aço, Ø).
"""
import math

from estructo.fundacoes.cortinas.motor import ancoragem as A
from estructo.fundacoes.cortinas.motor import armadura as AR
from estructo.fundacoes.cortinas.motor import dimensionamento as D
from estructo.fundacoes.cortinas.motor import estacas as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S

# NBR 7480:2007, Tabela 1 — massa linear nominal (kg/m) das barras (Ø nominal em mm)
MASSA_LINEAR = {5.: .154, 6.3: .245, 8.: .395, 10.: .617, 12.5: .963, 16.: 1.578, 20.: 2.466,
                22.: 2.984, 25.: 3.853, 32.: 6.313, 40.: 9.865}
DENSIDADE_ACO = 7850.            # kg/m³ (NBR 7480: massa nominal = 7850·π·Ø²/4)
BARRA_COMERCIAL = 12.            # m (comprimento comercial das barras; como o SapataCalc)
PERDA_USUAL = .10                # prática de obra (não normativa): +10 % de perdas, opcional
ACOS = {250.: 'CA-25', 500.: 'CA-50', 600.: 'CA-60'}
FONTE_COMPRIMENTO = ('eixo da barra: trechos retos + arcos r·θ, r = D/2 + Ø/2 (D da Tab. 9.1 da '
                     'NBR 6118:2026); medidas arredondadas para cima em cm; D-41')
FONTE_MASSA = 'NBR 7480:2007, Tabela 1 (massa linear nominal); sem perdas'
_TOL = 1e-9

# ordem fixa das posições (numeração N1, N2… por trecho; as ausentes são puladas)
# bloco_* (item 6.3b, fundação em estacas, D-57): feixes em U sobre as estacas (tirante/flexão,
# NBR 6118:2026 22.7.4; camadas extras `..._c2`), corridas longitudinais "C=COR" (viga sobre as
# estacas, murocalc.bloco_estacas) e o estribo fechado; a malha base_inferior/base_superior
# continua, mas só entre as faixas das estacas.
ORDEM_PAPEIS = ('fuste_terra_longa', 'fuste_terra_curta', 'fuste_terra_arranque', 'fuste_livre', 'fuste_livre_arranque',
                'base_inferior', 'base_superior', 'dente',
                'bloco_feixe_inferior', 'bloco_feixe_superior',
                'bloco_feixe_inferior_frente', 'bloco_feixe_inferior_tardoz',
                'bloco_feixe_superior_frente', 'bloco_feixe_superior_tardoz',
                'bloco_corrida_frente_inf', 'bloco_corrida_frente_sup',
                'bloco_corrida_tardoz_inf', 'bloco_corrida_tardoz_sup', 'bloco_estribo',
                'dist_fuste_terra', 'dist_fuste_livre', 'dist_base_inferior', 'dist_base_superior',
                'dist_dente', 'dist_talao_inferior', 'dist_talao_superior', 'cf_barra', 'cf_estribo', 'cf_estribo_topo', 'cf_suspensao', 'cf_viga_superior', 'cf_viga_inferior', 'cf_viga_estribo')
ELEMENTO = {'fuste_terra_longa': 'fuste', 'fuste_terra_curta': 'fuste',
            'fuste_terra_arranque': 'fuste', 'fuste_livre': 'fuste', 'fuste_livre_arranque': 'fuste', 'base_inferior': 'base',
            'base_superior': 'base', 'dente': 'dente', 'dist_fuste_terra': 'distribuicao',
            'dist_fuste_livre': 'distribuicao', 'dist_base_inferior': 'distribuicao',
            'dist_base_superior': 'distribuicao', 'dist_dente': 'distribuicao',
            'bloco_feixe_inferior': 'base', 'bloco_feixe_superior': 'base',
            'bloco_corrida_frente_inf': 'base', 'bloco_corrida_frente_sup': 'base',
            'bloco_corrida_tardoz_inf': 'base', 'bloco_corrida_tardoz_sup': 'base',
            'bloco_estribo': 'base', 'cf_barra': 'contraforte', 'cf_estribo': 'contraforte', 'cf_estribo_topo': 'contraforte', 'cf_suspensao': 'contraforte', 'cf_viga_superior': 'base', 'cf_viga_inferior': 'base', 'cf_viga_estribo': 'base'}


def _elemento(papel):
    return ELEMENTO.get(papel) or ('base' if papel.startswith('bloco_') else 'distribuicao')


def _ordem(papel):
    """Posição na ORDEM_PAPEIS; camadas extras do feixe (`..._c2`) logo depois da primeira."""
    base, _, cam = papel.rpartition('_c')
    if base and cam.isdigit():
        return ORDEM_PAPEIS.index(base) + int(cam) / 100.
    return float(ORDEM_PAPEIS.index(papel))


# faces com tração presumida quando o dimensionamento não é informado (D-41)
_TRACIONADAS_PADRAO = {('ponta', 'inferior'), ('talão', 'superior')}


# ============================================================================= básicos
def arred(x):
    """Medida de peça: para cima, em cm inteiros (com tolerância) — `armacao.arred` do SapataCalc.
    Entrada e saída em m."""
    if not math.isfinite(x):
        raise ValueError(f'medida de peça não finita: {x}')
    return math.ceil(x * 100. - 1e-6) / 100.


def massa_linear(phi_mm):
    """kg/m da NBR 7480:2007 (Tabela 1); Ø fora da tabela: 7850·π·Ø²/4."""
    for k, v in MASSA_LINEAR.items():
        if abs(k - phi_mm) < 1e-6:
            return v
    return DENSIDADE_ACO * math.pi * (phi_mm / 1000.) ** 2 / 4.


def categoria_aco(fyk):
    return next((n for f, n in ACOS.items() if abs(fyk - f) < 1e-6), f'fyk {fyk:g}')


def _bitola(phi):
    return f'{phi:g}'.replace('.', ',')


def _br(v, casas=1):
    """Número em pt-BR (vírgula decimal) para os textos."""
    return f'{v:.{casas}f}'.replace('.', ',')


def _cm(v):
    return round(v * 100., 4)


def perfil(cantos, raios):
    """Barra a partir da polilinha do EIXO (vértices `cantos`, na interseção dos trechos retos) e
    do raio do eixo de cada vértice interior. Devolve {segmentos, comprimento_exato,
    pontos (cantos)}; `segmentos` alterna 'reta' (comprimento entre tangentes, extremos p0/p1) e
    'dobra' (ângulo de desvio θ, raio, arco = r·θ). Tangente da dobra: T = r·tan(θ/2)."""
    pts = [(float(x), float(y)) for x, y in cantos]
    n = len(pts)
    if len(raios) != max(n - 2, 0):
        raise ValueError('um raio por vértice interior')
    un, trim, arc, ang = [], [0.] * n, [0.] * n, [0.] * n
    for i in range(n - 1):
        dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        d = math.hypot(dx, dy)
        if d < _TOL:
            raise ValueError('vértices repetidos na barra')
        un.append((dx / d, dy / d, d))
    for i in range(1, n - 1):
        u, v = un[i - 1], un[i]
        th = math.acos(max(-1., min(1., u[0] * v[0] + u[1] * v[1])))
        ang[i], trim[i], arc[i] = th, raios[i - 1] * math.tan(th / 2.), raios[i - 1] * th
    segs = []
    for i in range(n - 1):
        ux, uy, d = un[i]
        c = d - trim[i] - trim[i + 1]
        if c < -1e-9:
            raise ValueError('a dobra não cabe no trecho reto (tangentes se cruzam)')
        segs.append(dict(tipo='reta', comprimento=max(c, 0.),
                         p0=(pts[i][0] + ux * trim[i], pts[i][1] + uy * trim[i]),
                         p1=(pts[i + 1][0] - ux * trim[i + 1], pts[i + 1][1] - uy * trim[i + 1])))
        if i + 1 < n - 1:
            segs.append(dict(tipo='dobra', angulo=math.degrees(ang[i + 1]),
                             raio_eixo=raios[i], comprimento=arc[i + 1], vertice=pts[i + 1]))
    return dict(segmentos=segs, pontos=pts,
                comprimento_exato=sum(s['comprimento'] for s in segs))


def _tipo_forma(segs):
    dobras = [s for s in segs if s['tipo'] == 'dobra']
    if not dobras:
        return 'reta'
    if len(dobras) == 1:
        return 'L'
    retas = [s for s in segs if s['tipo'] == 'reta']
    # duas dobras: U se as pernas ficam do mesmo lado, senão Z
    u = (retas[0]['p1'][0] - retas[0]['p0'][0], retas[0]['p1'][1] - retas[0]['p0'][1])
    w = (retas[-1]['p1'][0] - retas[-1]['p0'][0], retas[-1]['p1'][1] - retas[-1]['p0'][1])
    return 'U' if (u[0] * w[0] + u[1] * w[1]) < 0 else 'Z'


def comprimento_corte(segs):
    """Comprimento de corte (m): Σ retos arredondados para cima em cm + Σ arcos, tudo arredondado
    para cima em cm (convenção do módulo)."""
    return arred(sum(arred(s['comprimento']) for s in segs if s['tipo'] == 'reta')
                 + sum(s['comprimento'] for s in segs if s['tipo'] == 'dobra'))


def _estacoes(L, ext, s, c, phi_mm):
    """Posições t (m) dos eixos das barras ao longo do trecho: n = ⌊(L − e0 − e1)/s⌋ + 1; e = c +
    Ø/2 numa ponta e s/2 num canto. Devolve (ts, avisos)."""
    e = [(c + phi_mm / 2000.) if x == 'ponta' else s / 2. for x in ext]
    vao = L - e[0] - e[1]
    if vao < -_TOL:
        return [L / 2.], [f'trecho de {_br(L, 3)} m curto demais para o espaçamento/cobrimentos: '
                          'uma barra a meio do trecho']
    n = int(math.floor(vao / s + 1e-9)) + 1
    return [e[0] + k * s for k in range(n)], []


class _Ctx:
    """Constantes do trecho (m, mm)."""

    def __init__(self, segment):
        sec, m, r = segment['section'], segment['materials'], segment['reinforcement']
        self.seg = segment
        self.sec, self.mat, self.r = sec, m, r
        self.H, self.hb, self.B, self.a, self.tb = (sec[k] for k in
                                                    ('wall_height', 'base_height', 'B', 'a',
                                                     't_base'))
        self.cs, self.cl = m['cover_soil'], m['cover_free']
        self.fck, self.fyk, self.gc, self.gs = m['fck'], m['fyk'], m['gamma_c'], m['gamma_s']
        self.fd = r['distribution']['diameter'] / 1000.
        # item 8.51f: com contrafortes, as verticais ficam por dentro das horizontais próprias da haste
        cf_ = sec.get('contrafortes') or {}
        self.fh = cf_['haste_h']['diameter'] / 1000. if cf_.get('enabled') and cf_.get('haste_h') else self.fd
        self.lint = segment['typology'] == 'L-INT'
        self.avisos = []
        self.pend = []
        # item 6.3b: referencial do trecho (L da linha de referência e avanço p0 da face mais
        # longa) e cobrimento da armadura transversal por dentro do estribo fechado
        self.L_ref, self.p0 = None, 0.
        self.estacas = None                # `estacas_projeto` do trecho (item 6.3b)
        # item 8.60: com estacas, o estribo do bloco tem Ø próprio (`bloco_estacas.estribo_bloco`); sem estacas, fe = fd
        from estructo.fundacoes.cortinas.motor.bloco_estacas import estribo_bloco
        self.est_bloco = estribo_bloco(r) if _piles(segment) else None
        self.fe = self.est_bloco['diameter'] / 1000. if self.est_bloco else self.fd
        self.ci = self.cs + (self.fe if _piles(segment) else 0.)
        # item 8.77: principal por fora (no cobrimento) e distribuição por dentro; base em dois U; dente em estribo fechado
        self.fora = AR.principal_por_fora(segment)
        self.u = AR.base_em_u(segment)

    def pino(self, phi_mm):
        """Diâmetro do pino (m) da Tab. 9.1; fora da tabela: 8Ø (o maior da tabela, a favor da
        segurança) com aviso."""
        D_ = A.pino_dobramento(phi_mm, self.fyk)
        if D_ is None:
            D_ = 8. * phi_mm / 1000.
            self.avisos.append(f'Ø{_bitola(phi_mm)} sem pino na Tab. 9.1 para fyk = {self.fyk:g} '
                               'MPa: adotado D = 8Ø (hipótese conservadora, D-41)')
        return D_

    def lb(self, phi_mm, boa=True):
        return A.lb_basico(phi_mm, self.fck, self.fyk, self.gc, self.gs, boa)


VERTICAL_CF_RETA_893 = True    # 05/11/2026; False = U de dois ramos (o de antes do item 8.93)
ESTRIBO_CF_CANTO_891 = True    # 05/11/2026; False = fecho no meio do lado com ganchos a 90° (o de antes do item 8.91)


def _estribo_fecho_canto(w, h, rr, phi_mm):
    """Item 8.91 (pedido de 05/11/2026: "a dobra fica no canto a 135°"): estribo fechado retangular w x h (eixo a eixo,
    m) com o fecho num canto, (0, h), e os dois ganchos a 45° interno (dobra de 135°) entrando no núcleo, na diagonal.
    NBR 6118:2026, 9.4.6.1: ponta reta além da dobra ≥ máx(5Ø; 5 cm). O vértice do gancho fica a ponta + T do canto,
    T = r·tg(135°/2) a tangente da dobra, para a ponta reta medida depois da curva ser a da norma. Devolve (cantos, raios,
    ponta reta)."""
    ponta = A.perna_gancho_estribo(phi_mm, '45')
    d = (ponta + rr * math.tan(math.radians(67.5))) / math.sqrt(2.)
    ce = [(d, h - d), (0., h), (w, h), (w, 0.), (0., 0.), (0., h), (d, h - d)]
    return ce, [rr] * 5, ponta


def _pos(ctx, papel, descricao, face, phi_mm, espacamento, cantos, raios, ts, avisos=None,
         **extra):
    """Posição de barras no plano da seção (perfil) repetidas nas estações `ts`."""
    pf = perfil(cantos, raios)
    segs = pf['segmentos']
    C = comprimento_corte(segs)
    return dict(papel=papel, elemento=_elemento(papel), descricao=descricao, face=face,
                aco=categoria_aco(ctx.fyk), phi=phi_mm, espacamento=espacamento,
                quantidade=len(ts), forma=dict(tipo=_tipo_forma(segs), segmentos=segs,
                                               dimensoes_cm=[math.ceil(_cm(s['comprimento'])
                                                                       - 1e-6)
                                                             for s in segs if s['tipo'] == 'reta']),
                comprimento_exato=pf['comprimento_exato'], comprimento=C,
                colocacao=dict(tipo='perfil', perfil=[list(p) for p in pf['pontos']],
                               raios=list(raios), estacoes=list(ts)),
                avisos=list(avisos or []), **extra)


# ============================================================================= ancoragens
def _gancho_ou_pe(ctx, phi_mm, razao, lv, disp_pe, boa=True, cob_normal=None):
    """Mesma lógica do item 4.7 (`ancoragem_fuste_base`) para outra barra: (a) gancho a 90°, α =
    0,7 se o cobrimento ≥ 3Ø, ℓb,nec contado até o início da curva (ℓv); senão (b) pé longo com
    α = 1 e perna contada: pé = máx(8Ø; ℓb,nec − ℓv). ok = a curva cabe e o pé ≤ disponível."""
    lb = ctx.lb(phi_mm, boa)
    cob = min(ctx.cs, ctx.cl) if cob_normal is None else cob_normal
    ag = A.alfa_gancho(cob, phi_mm)
    nec_g = A.lb_necessario(lb, phi_mm, ag, razao)
    nec_1 = A.lb_necessario(lb, phi_mm, 1., razao)
    ponta = A.ponta_reta_gancho(phi_mm, '90')
    if lv > _TOL and nec_g <= lv + _TOL:
        forma, pe = 'gancho', ponta
    else:
        forma, pe = 'pe', max(ponta, nec_1 - max(lv, 0.))
    return dict(forma=forma, pe=pe, lb=lb, lb_nec=nec_g if forma == 'gancho' else nec_1,
                ok=lv > _TOL and pe <= disp_pe + _TOL, lv=lv, disp_pe=disp_pe, alfa=ag)


# ============================================================================= fuste
def _fuste(ctx, L, ext, anc, posicoes):
    r, hb, H = ctx.r, ctx.hb, ctx.H
    bar = r['stem_soil']
    phi, phi_mm, s = bar['diameter'] / 1000., bar['diameter'], bar['spacing']
    bb = r['base_bottom']['diameter'] / 1000.
    barras, a_anc = anc['barras'], anc['ancoragem']
    geo = a_anc.get('geometria')
    na = barras.get('na_base')
    sentido = 1. if ctx.lint else -1.
    xb = ctx.a + ctx.tb - ctx.cs - (0. if ctx.fora else ctx.fh) - phi / 2.
    y_pe = ctx.cs + ctx.fd + bb + phi / 2.
    # item 8.77: a barra que chega ao topo dobra a 90° e segue horizontal até o cobrimento da face livre (cruza a da face livre)
    y_tt, x_tt = H - ctx.cl - phi / 2., ctx.a + ctx.cl + phi / 2.
    rr_t = ctx.pino(phi_mm) / 2. + phi / 2.

    # item 8.77: no fuste trapezoidal a barra segue a face inclinada (antes subia vertical e saía do concreto no topo) e
    # dobra para a vertical no topo da base
    inclinado = ctx.fora and abs(ctx.tb - ctx.sec['t_top']) > 1e-9
    x_bar = lambda y: S.x_face_aterro(ctx.sec, y) - ctx.cs - phi / 2.

    def inclina(cantos, raios):
        if not inclinado:
            return cantos, raios
        y0 = cantos[0][1]
        if cantos[1][1] < hb - 1e-6:
            return [(x_bar(y0), y0), (xb, hb)] + cantos[1:], [rr_t] + raios
        return [(x_bar(y0), y0)] + cantos[1:], raios

    # a dobra do topo só cabe se o trecho horizontal até a face livre tiver ao menos o raio da curva (pino da Tab. 9.2); senão a
    # barra sobe reta até o topo e fica a pendência (antes o desenho quebrava: "a dobra não cabe no trecho reto"; 05/11/2026)
    dobra_cabe = abs(x_bar(y_tt) - x_tt) >= rr_t + 1e-9 if ctx.fora else True
    if ctx.fora and not dobra_cabe:
        ctx.pend.append(f"Fuste face do aterro: a dobra a 90° do topo (Ø{phi_mm:g}, raio {rr_t * 100:.1f} cm) não cabe na espessura do fuste; "
                        "barra detalhada reta até o topo — aumentar t ou reduzir o Ø (NBR 6118:2026, 9.4.2.3).")

    def com_topo(cantos, raios):
        if ctx.fora and dobra_cabe and cantos[0][1] >= y_tt - 1e-6:
            return [(x_tt, y_tt), (x_bar(y_tt), y_tt)] + cantos[1:], [rr_t] + raios
        return cantos, raios
    ts, av = _estacoes(L, ext, s, ctx.cl, phi_mm)
    ctx.avisos += [f'fuste face do aterro: {x}' for x in av]
    emenda = barras['emenda']
    Llong, Lcurta = barras['longa'], barras['curta']
    arr = barras.get('arranque')
    # pé do item 4.7 (gancho/pé a 90° na base); sem ele (CA-25, pino fora da tabela, curva que
    # não cabe) a barra desce reta até a malha inferior e fica a pendência
    if na is not None and geo is not None:
        rr, pe = geo['raio_eixo'], a_anc['pe']
        base_ancorada = dict(forma=a_anc['forma'], pe=pe, lv=a_anc['lv'], lb=a_anc['lb'],
                             lb_nec=(a_anc['lb_nec_gancho'] if a_anc['forma'] == 'gancho'
                                     else a_anc['lb_nec_reto']), ok=a_anc['ok'],
                             lado_pe=geo['lado_pe'], D=geo['D'], raio_eixo=rr, y_pe=y_pe,
                             x_barra=xb, norma='NBR 6118:2026, 9.4.2.3/Tab. 9.1, 9.4.2.4, '
                                                '9.4.2.5; D-36')
        topo_base = lambda y_topo: ([(xb, y_topo), (xb, y_pe), (xb + sentido * (rr + pe), y_pe)],
                                    [rr])
    else:
        base_ancorada = None
        y_fim = ctx.cs + ctx.fd + bb
        topo_base = lambda y_topo: ([(xb, y_topo), (xb, y_fim)], [])
        ctx.pend.append('Fuste face do aterro: ancoragem na base não resolvida pelo item 4.7 '
                        f"({a_anc['check']['detalhe']}); barra detalhada reta até a malha inferior "
                        '- detalhar o gancho (CA-25: semicircular) à parte.')
    if base_ancorada and not a_anc['ok']:
        ctx.pend.append('Fuste face do aterro: ' + a_anc['check']['detalhe'])
    curta = Lcurta is not None
    if curta:
        ts_long, ts_curta = ts[0::2], ts[1::2]
    else:
        ts_long, ts_curta = ts, []

    def faz(papel, desc, comp_acima, ts_x, reto=False):
        if not ts_x:
            return
        if reto:
            cantos, raios = [(xb, hb + comp_acima), (xb, hb)], []
        else:
            cantos, raios = topo_base(hb + comp_acima)
        cantos, raios = inclina(cantos, raios)
        if papel != 'fuste_terra_arranque':
            cantos, raios = com_topo(cantos, raios)
        p = _pos(ctx, papel, desc, 'terra', phi_mm, s, cantos, raios, ts_x,
                 ancoragem=base_ancorada if not reto else None, acima_da_base=comp_acima)
        posicoes.append(p)

    if emenda == 'arranque' and arr is not None:
        faz('fuste_terra_longa', 'Fuste, face do aterro, barra longa (reta, traspasse com o '
            'arranque)', Llong, ts_long, reto=True)
        if curta:
            faz('fuste_terra_curta', 'Fuste, face do aterro, barra curta (reta, traspasse com o '
                'arranque)', Lcurta, ts_curta, reto=True)
        faz('fuste_terra_arranque', 'Fuste, face do aterro, arranque (espera ancorada na base)',
            arr['projecao'], ts)
        posicoes[-1]['traspasse'] = arr['projecao']
    else:
        faz('fuste_terra_longa', 'Fuste, face do aterro, barra longa (da base ao topo)', Llong,
            ts_long)
        if curta:
            faz('fuste_terra_curta', 'Fuste, face do aterro, barra curta (cortada na altura)',
                Lcurta, ts_curta)
    _fuste_livre(ctx, L, ext, posicoes)


def _fuste_livre(ctx, L, ext, posicoes):
    r, hb, H = ctx.r, ctx.hb, ctx.H
    bar = r['stem_free']
    phi, phi_mm, s = bar['diameter'] / 1000., bar['diameter'], bar['spacing']
    bb = r['base_bottom']['diameter'] / 1000.
    xf = ctx.a + ctx.cl + (0. if ctx.fora else ctx.fh) + phi / 2.
    ts, av = _estacoes(L, ext, s, ctx.cl, phi_mm)
    ctx.avisos += [f'fuste face livre: {x}' for x in av]
    y_topo = H - ctx.cl
    y_ponta_reta = ctx.cs + ctx.fd + bb                       # apoiada na malha inferior
    embute = hb - y_ponta_reta
    lb = ctx.lb(phi_mm, True)
    nec = A.lb_necessario(lb, phi_mm, 1., 1.)                 # razão 1: a favor da segurança
    info = dict(lb=lb, lb_nec=nec, embutimento=embute,
                norma='NBR 6118:2026, 9.4.2.4/9.4.2.5; razão As,calc/As,ef = 1 (D-41)')
    if nec <= embute + _TOL and not ctx.fora:      # item 8.77: sempre em L na base
        cantos, raios = [(xf, y_topo), (xf, y_ponta_reta)], []
        info.update(forma='reta')
    else:
        D_ = ctx.pino(phi_mm)
        rr = D_ / 2. + phi / 2.
        y_pe = y_ponta_reta + phi / 2.
        sf = -1. if ctx.lint else 1.                          # pé oposto ao da face do aterro
        # pedido do Eng. Rodrigo (05/11/2026): com a base terminando alinhada com a face livre (sem ponta, ou ponta menor que a
        # curva do pé), o pé saía do concreto; vira para dentro, no mesmo sentido do arranque da face do aterro
        if sf < 0 and (xf - rr) - ctx.cs < -_TOL:
            sf = 1.
        lv = hb - y_pe - rr
        disp = ((xf - rr) - ctx.cs) if sf < 0 else ((ctx.B - ctx.cs) - (xf + rr))
        g = _gancho_ou_pe(ctx, phi_mm, 1., lv, disp)
        cantos = [(xf, y_topo), (xf, y_pe), (xf + sf * (rr + g['pe']), y_pe)]
        raios = [rr]
        info.update(forma=g['forma'], pe=g['pe'], lv=lv, ok=g['ok'], D=D_, raio_eixo=rr,
                    lado_pe='ponta' if sf < 0 else 'talão')
        if not g['ok']:
            ctx.pend.append('Fuste face livre: ancoragem na base não cabe (pé necessário '
                            f"{_br(_cm(g['pe']), 1)} cm, disponível {_br(_cm(max(disp, 0)), 1)} cm).")
    if ctx.fora:
        # item 8.77: no topo dobra a 90° e segue horizontal até o cobrimento da face do aterro (cruza a do aterro); item 8.77d:
        # arranque em L ancorado na base (o pé de cima) e a barra do fuste do topo da base ao topo, emendada por traspasse
        # ℓ0t = α0t·ℓb,nec (NBR 6118:2026, 9.5.2.2.1; α = 1, As,calc/As,ef = 1, boa aderência; 100 % das barras emendadas
        # na mesma seção → α0t = 2,0, hipótese conservadora, D-209)
        # revisão do 8.77: a dobra da face livre passa por baixo da do aterro (camadas; antes as duas no mesmo y)
        y_t = H - ctx.cl - r['stem_soil']['diameter'] / 1000. - phi / 2.
        x_t = S.x_face_aterro(ctx.sec, H) - ctx.cs - phi / 2.
        t = A.traspasse_tracao(lb, A.lb_necessario(lb, phi_mm, 1., 1.), phi_mm, 1.)
        arr = [(xf, hb + t['l0t'])] + [tuple(p) for p in cantos[1:]]
        posicoes.append(_pos(ctx, 'fuste_livre', 'Fuste, face livre (do topo da base ao topo, traspasse com o arranque)',
                             'livre', phi_mm, s, [(x_t, y_t), (xf, y_t), (xf, hb)], [ctx.pino(phi_mm) / 2. + phi / 2.], ts,
                             acima_da_base=y_t - hb))
        p_arr = _pos(ctx, 'fuste_livre_arranque', 'Fuste, face livre, arranque (espera ancorada na base)', 'livre',
                     phi_mm, s, arr, raios, ts, ancoragem=info, acima_da_base=t['l0t'])
        p_arr['traspasse'] = t['l0t']
        p_arr['emenda'] = dict(t, lb=lb, norma='NBR 6118:2026, 9.5.2.2.1/Tab. 9.4 (100 % emendadas na mesma seção)')
        posicoes.append(p_arr)
        return
    posicoes.append(_pos(ctx, 'fuste_livre', 'Fuste, face livre (da base ao topo)', 'livre',
                         phi_mm, s, cantos, raios, ts, ancoragem=info,
                         acima_da_base=y_topo - hb))


# ============================================================================= base
def _razao_face(dim, console, face):
    """As,calc/As,ef (≤ 1) da face do console, ou None se a face não é tracionada (sem gancho).
    Sem o dimensionamento: tração presumida em baixo na ponta e em cima no talão, razão 1."""
    if dim is None:
        return 1. if (console, face) in _TRACIONADAS_PADRAO else None
    el = dim['elementos'].get(console)
    if not el:
        return 1. if (console, face) in _TRACIONADAS_PADRAO else None
    f = el['faces'].get(face)
    if f is None:
        return None
    if f.get('As_nec') is None or not f.get('As_fornecida'):
        return 1.
    return min(1., f['As_nec'] / f['As_fornecida'])


def _piles(segment):
    return (segment.get('foundation') or {}).get('type') == 'piles'


def _barra_completa(ctx, phi_mm, y, sv, boa, criticos, desc_pend, forcar=False):
    """Barra plana que vai de face a face do bloco (x = ci a B − ci, `ctx.ci` = cobrimento mais o
    estribo quando há estribo fechado), reta ou com gancho a 90° nas pontas. `criticos`:
    {'ponta': (x_crit, razão) | None, 'talão': (x_crit, razão) | None} — x_crit é onde a barra
    começa a ser exigida (face do fuste na malha da base direta; FACE INTERNA da estaca no feixe
    sobre as estacas, NBR 6118:2026, 22.7.4) e `razão` = As,calc/As,ef (9.4.2.5). Sem `forcar`,
    reta quando ℓb,nec cabe entre x_crit e a ponta e gancho caso contrário (lógica da base
    direta, `_base`); com `forcar`, SEMPRE em U com gancho nas duas pontas (feixe, 22.7.4).
    Devolve (pontos, raios, ancs)."""
    phi = phi_mm / 1000.
    B, ci = ctx.B, ctx.ci
    rr = ctx.pino(phi_mm) / 2. + phi / 2.
    ganchos, ancs = {}, {}
    for console, tip in (('ponta', ci), ('talão', B - ci)):
        info = criticos.get(console)
        if info is None:
            continue
        x_crit, razao = info
        lb = ctx.lb(phi_mm, boa)
        nec1 = A.lb_necessario(lb, phi_mm, 1., razao)
        disp = abs(x_crit - tip)
        ac = dict(console=console, razao=razao, lb=lb, lb_nec_reto=nec1, disponivel=disp,
                  norma='NBR 6118:2026, 9.4.2.4/9.4.2.5')
        if nec1 <= disp + _TOL and not forcar:
            ac.update(forma='reta', ok=True)
        else:
            ag = A.alfa_gancho(min(ctx.cs, ctx.cl), phi_mm)
            nec_g = A.lb_necessario(lb, phi_mm, ag, razao)
            x_leg = (ci + phi / 2.) if console == 'ponta' else (B - ci - phi / 2.)
            tang = abs(x_crit - x_leg) - rr                 # reto até o início da curva
            leg = A.ponta_reta_gancho(phi_mm, '90')
            y_fim = y + sv * (rr + leg)
            cabe = (y_fim <= ctx.hb - ci + _TOL) if sv > 0 else (y_fim >= ci - _TOL)
            ok = nec_g <= tang + _TOL and cabe
            ac.update(forma='gancho', ok=ok, lb_nec=nec_g, alfa=ag, ponta_reta=leg,
                      D=ctx.pino(phi_mm), raio_eixo=rr, reto_ate_curva=tang)
            ganchos[console] = (x_leg, y_fim)
            if not ok:
                ctx.pend.append(f'{desc_pend}, extremo da {console}: ancoragem não cabe '
                                f'(ℓb,nec = {_br(_cm(nec_g), 1)} cm, reto disponível '
                                f'{_br(_cm(max(tang, 0)), 1)} cm; perna '
                                f'{"cabe" if cabe else "não cabe"} na altura da base).')
        ancs[console] = ac
    pontos = []
    if 'ponta' in ganchos:
        pontos += [ganchos['ponta'], (ganchos['ponta'][0], y)]
    else:
        pontos.append((ci, y))
    if 'talão' in ganchos:
        pontos += [(ganchos['talão'][0], y), ganchos['talão']]
    else:
        pontos.append((B - ci, y))
    raios = [rr] * len(ganchos)
    return pontos, raios, ancs


def _base(ctx, L, ext, dim, posicoes):
    """Armadura transversal da base. Fundação direta: malha contínua base_inferior/
    base_superior (barra de ponta a talão, ancorada a partir das faces do fuste). Em estacas
    (item 6.3b, D-57): a MESMA malha (Ø e espaçamento do projeto, a armadura que a verificação
    de `dimensionamento._console_base` usa) fica só ENTRE as faixas das estacas e a parte
    tracionada sobre cada estaca é concentrada em feixes (`_plano_feixe`); estribo fechado e
    corridas longitudinais fecham o bloco (`_extras_estacas`)."""
    if ctx.u:
        _base_u(ctx, L, ext, dim, posicoes)
        return
    piles = _piles(ctx.seg)
    r, hb, B, a, tb = ctx.r, ctx.hb, ctx.B, ctx.a, ctx.tb
    dados = _dados_estacas(ctx) if piles else None
    for papel, pos, face in (('base_inferior', 'base_bottom', 'inferior'),
                             ('base_superior', 'base_top', 'superior')):
        bar = r[pos]
        phi, phi_mm, s = bar['diameter'] / 1000., bar['diameter'], bar['spacing']
        y = (ctx.cs + ctx.fe + phi / 2.) if face == 'inferior' else (hb - ctx.cs - ctx.fe - phi / 2.)
        ts, av = _estacoes(L, ext, s, ctx.cs, phi_mm)
        ctx.avisos += [f'base {face}: {x}' for x in av]
        boa = A.boa_aderencia(0., y, hb)
        criticos = {}
        # extremo da ponta (seção crítica em x = a) e do talão (x = a + t_base): reto até a face
        # (menos o cobrimento) se ℓb,nec couber; senão gancho a 90° (perna 8Ø, Tab. 9.1)
        for console, x_crit in (('ponta', a), ('talão', a + tb)):
            balanco = a if console == 'ponta' else B - a - tb
            razao = _razao_face(dim, console, face) if balanco > _TOL else None
            criticos[console] = None if razao is None else (x_crit, razao)
        sv = 1. if face == 'inferior' else -1.      # dobra da ponta para cima / do talão para baixo
        pontos, raios, ancs = _barra_completa(ctx, phi_mm, y, sv, boa, criticos, f'Base {face}')
        plano = _plano_feixe(ctx, face, bar, L, ts, dados, dim) if dados else None
        extra = {}
        if plano:
            ts, s = plano['ts_malha'], plano['s_malha']
            extra['malha_entre_faixas'] = dict(faixa=plano['faixa'], s_max=plano['s_malha'],
                                               barras_por_estaca=plano['m_por_estaca'])
        desc = f'Base, face {face} (de ponta a talão)' \
            + (' — entre as faixas dos feixes sobre as estacas' if plano else '')
        if ts:
            posicoes.append(_pos(ctx, papel, desc, face, phi_mm, s, pontos, raios, ts,
                                 ancoragem=ancs, **extra))
        if plano:
            _feixes(ctx, plano, posicoes)
    if piles:
        _extras_estacas(ctx, L, ext, dim, posicoes)


def _base_u(ctx, L, ext, dim, posicoes):
    """Item 8.77 (decisão do Eng. Rodrigo em 2026-11-04): base da fundação direta em DOIS U, como no bloco de coroamento.
    U de baixo no cobrimento (eixo a c + Øi/2 da face inferior e das laterais), ramos subindo até o cobrimento de cima; U de
    cima no cobrimento de cima, com os ramos POR DENTRO dos do U de baixo (x = c + Øi + Øs/2) e descendo até apoiar no U de
    baixo (y = c + Øi + Øs/2). Ancoragem de cada extremo tracionado: a perna do U é um gancho a 90° (9.4.2.3 c, ponta reta
    ≥ 8Ø, aqui o ramo inteiro) — ℓb,nec com α = 0,7 (cobrimento ≥ 3Ø, 9.4.2.5) contado da face do fuste até o início da
    curva, como em `_barra_completa`."""
    r, hb, B, a, tb, c = ctx.r, ctx.hb, ctx.B, ctx.a, ctx.tb, ctx.cs
    fi, fs = r['base_bottom']['diameter'] / 1000., r['base_top']['diameter'] / 1000.
    for papel, pos, face in (('base_inferior', 'base_bottom', 'inferior'), ('base_superior', 'base_top', 'superior')):
        bar = r[pos]
        phi, phi_mm, s = bar['diameter'] / 1000., bar['diameter'], bar['spacing']
        if face == 'inferior':
            y, x_l, y_ramo = c + fi / 2., c + fi / 2., hb - c - fi / 2.
        else:
            # revisão do 8.77: o ramo termina acima da dobra do U de baixo (centro a c + Øi/2 + r da face), ao lado do ramo dele
            r_i = ctx.pino(r['base_bottom']['diameter']) / 2. + fi / 2.
            y, x_l, y_ramo = hb - c - fs / 2., c + fi + fs / 2., c + fi / 2. + r_i
        x_r = B - x_l
        rr = ctx.pino(phi_mm) / 2. + phi / 2.
        ts, av = _estacoes(L, ext, s, c, phi_mm)
        ctx.avisos += [f'base {face}: {x}' for x in av]
        boa = A.boa_aderencia(0., y, hb)
        ramo = abs(y_ramo - y) - rr
        if ramo < A.ponta_reta_gancho(phi_mm, '90') - _TOL:
            ctx.pend.append(f'Base {face}: ramo do U de {_br(_cm(max(ramo, 0)), 1)} cm, menor que a ponta reta de 8Ø '
                            '(NBR 6118:2026, 9.4.2.3) — aumentar a altura da base.')
        ancs = {}
        for console, x_crit, x_leg in (('ponta', a, x_l), ('talão', a + tb, x_r)):
            balanco = a if console == 'ponta' else B - a - tb
            razao = _razao_face(dim, console, face) if balanco > _TOL else None
            if razao is None:
                continue
            lb = ctx.lb(phi_mm, boa)
            ag = A.alfa_gancho(min(ctx.cs, ctx.cl), phi_mm)
            nec_g = A.lb_necessario(lb, phi_mm, ag, razao)
            tang = abs(x_crit - x_leg) - rr
            ok = nec_g <= tang + _TOL
            ancs[console] = dict(console=console, razao=razao, lb=lb, forma='gancho', ok=ok, lb_nec=nec_g, alfa=ag,
                                 ponta_reta=ramo, D=ctx.pino(phi_mm), raio_eixo=rr, reto_ate_curva=tang,
                                 disponivel=abs(x_crit - x_leg), norma='NBR 6118:2026, 9.4.2.3/9.4.2.4/9.4.2.5; item 8.77')
            if not ok:
                ctx.pend.append(f'Base {face}, extremo da {console}: ancoragem não cabe (ℓb,nec = {_br(_cm(nec_g), 1)} cm, '
                                f'reto disponível {_br(_cm(max(tang, 0)), 1)} cm).')
        cantos = [(x_l, y_ramo), (x_l, y), (x_r, y), (x_r, y_ramo)]
        desc = f'Base, U {"de baixo" if face == "inferior" else "de cima"} (de ponta a talão, ramos até a face oposta)'
        posicoes.append(_pos(ctx, papel, desc, face, phi_mm, s, cantos, [rr, rr], ts, ancoragem=ancs))


# ============================================================================= bloco em estacas
FAIXA_FEIXE = 1.2       # NBR 6118:2026, 22.7.4: armadura concentrada em faixa ≈ 1,2·Ø da estaca
D_MAX_AGREGADO = 0.019  # m: brita 1 (hipótese D-57; o projeto não tem o campo)


def afastamentos_livres(phi_mm, d_max=D_MAX_AGREGADO):
    """NBR 6118:2026, 18.3.2.2 (m): espaçamento livre mínimo entre barras — horizontal a_h ≥
    máx(20 mm; Ø; 1,2·d_máx) e vertical a_v ≥ máx(20 mm; Ø; 0,5·d_máx)."""
    phi = phi_mm / 1000.
    return max(.02, phi, 1.2 * d_max), max(.02, phi, .5 * d_max)


def _dados_estacas(ctx):
    """Estacas do trecho no referencial do detalhamento (item 6.3b, D-57): geometria
    (`estacas.dados_estacas`) e, por linha, estações (deslocadas de p0, referencial do
    comprimento efetivo), espaçamento real e número. As estações vêm de `estacas_projeto` (cada
    linha limitada às esquadrias do canto, compatibilizada com o vizinho) ou, sem projeto, do
    trecho isolado. `lo`/`hi`: extensão do bloco com a largura inteira entre as esquadrias (os
    feixes só existem aí; no canto o aço fica para D-22/D-41). None com pendência se inválido."""
    try:
        est = EST.dados_estacas(ctx.seg)
    except ValueError as e:
        ctx.pend.append(f'Bloco sobre estacas: {e}')
        return None
    info = ctx.estacas or _estacas_isolado(ctx.seg, ctx.L_ref)
    tr = info['res']
    linhas = {}
    for k, nome in (('frente', 'da frente'), ('tardoz', 'do tardoz')):
        f = tr[k]
        if f['s_real'] is None:
            ctx.avisos.append(f'Linha {nome} com uma só estaca no trecho (trecho curto demais '
                              'para a borda mínima e o espaçamento — D-57).')
        linhas[k] = dict(ts=[t + ctx.p0 for t in f['ts']], n=f['n'],
                         s=f['s_real'] if f['s_real'] is not None else ctx.L_ref)
    for a in info.get('avisos', []):
        if a not in ctx.avisos:
            ctx.avisos.append(a)
    return dict(est=est, tr=tr, linhas=linhas, borda=tr['frente']['borda'],
                lo=info['lo'] + ctx.p0, hi=info['hi'] + ctx.p0)


def _as_com_delta(ctx, f, delta):
    """As,calc (m²/m) da face `f` de `dimensionamento` com o d reduzido de `delta` (m) pelas
    camadas extras do feixe: tirante do bloco rígido (z = 0,85d → As·d/(d − δ)); flexão simples
    refeita com d − δ. None se a face não tem As,calc (sem tração, ou seção insuficiente)."""
    a = f.get('As_calc')
    if a is None or delta <= 0.:
        return a
    d = f.get('d')
    if not d or d - delta <= 0.:
        return a
    if f.get('tirante'):
        return a * d / (d - delta)
    fl = D.flexao_simples(f['Md'], 1., d - delta, ctx.fck, ctx.fyk, ctx.gc, ctx.gs)
    return fl['As'] if fl['As'] is not None else float('inf')


ESP_MIN_MALHA = .10       # m: espaçamento mínimo prático da malha entre as faixas dos feixes (item 8.67, D-199)


def _plano_feixe(ctx, face, bar, L, ts_orig, dados, dim):
    """Plano dos feixes de uma face (NBR 6118:2026, 22.7.4), ou None se não há feixe.
    - QUEM GERA O FEIXE: cada linha de estacas sob um console cuja face é tracionada
      (`As,calc` > 0) ganha um feixe sobre CADA estaca dela, com a força do console dela; se os
      dois consoles tracionam, há feixes sobre as estacas das duas linhas (famílias separadas,
      cada uma com o seu espaçamento real); se as estações das duas linhas coincidem (mesmo
      espaçamento, trecho reto) as famílias se fundem num feixe só, com o maior As,calc.
    - FEIXE pelo esforço por estaca: F = As,calc · s (tração do tirante/flexão de
      `dimensionamento`, por metro, SEM o piso de As,mín, vezes o espaçamento das estacas da
      linha); n = ⌈F / As1⌉ barras (mesma bitola da malha da face) na faixa ≈ 1,2·Ø da estaca.
    - CAMADAS (18.3.2.2): na faixa cabem n_máx = ⌊(faixa − Ø)/(Ø + a_h)⌋ + 1 barras por camada;
      acima disso empilham-se camadas com folga vertical máx(a_v; Ø da corrida). As camadas
      extras baixam o centro de gravidade da armadura de δ = Σ n_k·k·(Ø + folga)/n e o d da face
      cai de δ: o As,calc é RECALCULADO com d − δ (flexão simples de novo; no tirante, z = 0,85d
      → As ∝ 1/d) e n, camadas e δ iteram até estabilizar.
    - MALHA ENTRE FAIXAS: na zona de influência de cada estaca (de meio vão a meio vão entre
      os eixos de todas as estacas com feixe) a armadura total tem que ser As,nec (com As,mín) de
      TODOS os consoles tracionados — a barra atravessa a base inteira; o que o feixe não dá fica
      na malha, m = ⌈(As,nec·ℓ − n·As1)/As1⌉ barras igualmente espaçadas fora das faixas, no
      mínimo As,mín por metro (17.3.5.2.1) e com espaçamento ≤ máx(s do projeto; 20 cm). Estacas
      sem feixe (no canto) mantêm a malha original na zona delas."""
    if dim is None:
        return None
    est = dados['est']
    xt = ctx.a + ctx.tb
    faces = []                                   # faces tracionadas de cada console
    gera = {}                                    # linha -> face do console dela, se traciona
    for console in ('ponta', 'talão'):
        f = ((dim['elementos'].get(console) or {}).get('faces') or {}).get(face)
        if not f:
            continue
        faces.append(f)
        for lin, x in (('frente', est['x_front']), ('tardoz', est['x_back'])):
            if EST.console_da_linha(x, ctx.a, xt, ctx.lint) == console and \
                    (f.get('As_calc') or 0.) > 1e-12:
                gera[lin] = f
    if not gera:
        return None
    mn = max((f.get('As_min') or 0. for f in faces), default=0.)
    phi_mm = bar['diameter']
    from estructo.fundacoes.cortinas.motor import bloco_estacas as _BE
    rigido = _BE.MODELO_COROAMENTO and (((dim.get('elementos') or {}).get('bloco') or {}).get('classificacao') or {}).get('rigido')
    phi = phi_mm / 1000.
    A1 = math.pi * phi * phi / 4.
    faixa = FAIXA_FEIXE * est['diametro']
    a_h, a_v = afastamentos_livres(phi_mm)
    passo = phi + a_h
    n_max = max(1, int((faixa - phi) / passo + 1e-9) + 1)
    folga = max(a_v, ctx.r['base_bottom']['diameter'] / 1000.)
    linhas = dados['linhas']
    fams = []                                    # famílias de feixes
    lins = list(gera)
    if len(lins) == 2 and len(linhas['frente']['ts']) == len(linhas['tardoz']['ts']) and all(
            abs(a - b) < 1e-6 for a, b in zip(linhas['frente']['ts'], linhas['tardoz']['ts'])):
        fams.append(dict(linha='comum', linhas=lins, s=linhas['frente']['s'],
                         ts=linhas['frente']['ts']))
    else:
        for lin in lins:
            fams.append(dict(linha=lin, linhas=[lin], s=linhas[lin]['s'], ts=linhas[lin]['ts']))
    for fm in fams:
        fm.update(delta=0., calc=0., n=1, tamanhos=[1])
    for _ in range(8):
        mudou = False
        dmax = max(fm['delta'] for fm in fams)
        for fm in fams:
            fm['calc'] = max((v for v in (_as_com_delta(ctx, gera[l], fm['delta'])
                                          for l in fm['linhas']) if v is not None), default=0.)
            fm['n'] = max(1, int(math.ceil(fm['calc'] * fm['s'] / A1 - 1e-9)))
            n_cam = int(math.ceil(fm['n'] / n_max))
            fm['tamanhos'] = [fm['n'] // n_cam + (1 if k < fm['n'] % n_cam else 0)
                              for k in range(n_cam)]
            novo = sum(t * k for k, t in enumerate(fm['tamanhos'])) * (phi + folga) / fm['n']
            if abs(novo - fm['delta']) > 1e-9:
                fm['delta'], mudou = novo, True
        if not mudou:
            break
    dmax = max(fm['delta'] for fm in fams)
    req = max((max(f.get('As_nec') or 0., _as_com_delta(ctx, f, dmax) or 0.) for f in faces),
              default=0.)
    if rigido:
        # item 8.67 (D-199): bloco RÍGIDO = bloco de coroamento (22.7.2.1, 22.7.4): o tirante (As,calc, sem o piso de As,mín
        # de laje) vai inteiro nos feixes sobre as estacas; entre as faixas fica a armadura de distribuição, 1/5 do tirante
        # por metro (22.7.4.1.3, a confirmar), com espaçamento ≤ s_cap — não a As,mín de laje 0,15 %·h (que dava a malha
        # densa da base de 60 cm)
        req = max((_as_com_delta(ctx, f, dmax) or 0. for f in faces), default=0.)
        mn = req / 5.
    # centros: toda estaca das linhas geradoras; sem feixe (canto) quando a faixa não cabe
    centros = []
    for fm in fams:
        fm['ts_ok'] = []
        for T in fm['ts']:
            ok = fm['lo_ok'] <= T <= fm['hi_ok'] if 'lo_ok' in fm else \
                dados['lo'] + faixa / 2. + ctx.cs <= T <= dados['hi'] - faixa / 2. - ctx.cs
            if ok:
                fm['ts_ok'].append(T)
            centros.append((T, fm['n'] if ok else 0, ok, fm['s']))
    if not any(c[2] for c in centros):
        ctx.pend.append('Feixes sobre as estacas não detalhados: nenhuma estaca com a faixa dentro '
                        'do trecho entre as esquadrias dos cantos (D-22/D-41, D-57).')
        return None
    nao = sum(1 for c in centros if not c[2])
    if nao:
        ctx.pend.append(f'{nao} estaca(s) na região do canto (face {face}): feixe não detalhado, '
                        'malha mantida - detalhar à parte com o aço do canto (D-22/D-41, D-57).')
    centros.sort()
    faixas = [(c[0] - faixa / 2., c[0] + faixa / 2.) for c in centros if c[2]]
    s_cap = max(bar['spacing'], .20)
    e = ctx.cs + phi / 2.                                  # primeira/última barra da malha
    # item 8.67 (D-199): o tirante fica concentrado sobre as estacas (22.7.4). Se o que o feixe não dá deixaria a malha entre
    # as faixas com espaçamento < ESP_MIN_MALHA (antes: 148 Ø8 a 5,5 cm num trecho de 10 m), as barras que faltam vão para
    # o FEIXE da família (mais barras/camadas sobre a estaca) e a malha fica com espaçamento >= ESP_MIN_MALHA
    def _util(k):
        T = centros[k][0]
        lo = 0. if k == 0 else (centros[k - 1][0] + T) / 2.
        hi = L if k == len(centros) - 1 else (T + centros[k + 1][0]) / 2.
        iv = [(max(lo, e), min(hi, L - e))]
        for fa, fb in faixas:
            novo = []
            for u, v in iv:
                if fb <= u or fa >= v:
                    novo.append((u, v))
                else:
                    if fa > u:
                        novo.append((u, fa))
                    if fb < v:
                        novo.append((fb, v))
            iv = novo
        return lo, hi, sum(v - u for u, v in iv if v - u > _TOL)
    extra_fam = {}
    for k, (T, n, ok, s_f) in enumerate(centros):
        if not ok or not _BE.MODELO_COROAMENTO:
            continue
        lo, hi, comp = _util(k)
        m_req = max(0, int(math.ceil((req * (hi - lo) - n * A1) / A1 - 1e-9)))
        m_cab = int(comp / ESP_MIN_MALHA + 1e-9) if comp > _TOL else 0
        falta = max(0, m_req - max(m_cab, 1 if comp > _TOL else 0))
        fm = next((f for f in fams if T in f.get('ts_ok', [])), None)
        if falta and fm is not None:
            extra_fam[id(fm)] = max(extra_fam.get(id(fm), 0), falta)
    if extra_fam:
        for fm in fams:
            ex = extra_fam.get(id(fm), 0)
            if ex:
                fm['n'] += ex
                n_cam = int(math.ceil(fm['n'] / n_max))
                fm['tamanhos'] = [fm['n'] // n_cam + (1 if k_ < fm['n'] % n_cam else 0) for k_ in range(n_cam)]
                fm['delta'] = sum(t * k_ for k_, t in enumerate(fm['tamanhos'])) * (phi + folga) / fm['n']
        centros = [(T, (next(f['n'] for f in fams if T in f.get('ts_ok', [])) if ok else n), ok, s_f)
                   for T, n, ok, s_f in centros]
    ts_malha, m_por, esp = [], [], 0.
    for k, (T, n, ok, s_f) in enumerate(centros):
        lo = 0. if k == 0 else (centros[k - 1][0] + T) / 2.
        hi = L if k == len(centros) - 1 else (T + centros[k + 1][0]) / 2.
        if not ok:                                 # sem feixe (canto): a malha original fica
            ts_malha += [t for t in ts_orig if lo <= t < hi]
            m_por.append(None)
            continue
        # trechos úteis da zona de influência: fora das faixas e dentro do cobrimento
        iv = [(max(lo, e), min(hi, L - e))]
        for fa, fb in faixas:
            novo = []
            for u, v in iv:
                if fb <= u or fa >= v:
                    novo.append((u, v))
                else:
                    if fa > u:
                        novo.append((u, fa))
                    if fb < v:
                        novo.append((fb, v))
            iv = novo
        iv = [(u, v) for u, v in iv if v - u > _TOL]
        comp = sum(v - u for u, v in iv)
        m = max(0, int(math.ceil((req * (hi - lo) - n * A1) / A1 - 1e-9)))
        if comp > _TOL:
            # ao menos As,mín por metro (17.3.5.2.1) e espaçamento ≤ s_cap entre as faixas
            m = max(m, int(math.ceil(mn * comp / A1 - 1e-9)), int(math.ceil(comp / s_cap - 1e-9)))
        else:
            m = 0
        m_por.append(m)
        if m:
            esp = max(esp, comp / m)
            for q in range(m):
                u = (q + .5) * comp / m                    # posição ao longo dos trechos úteis
                for a_, b_ in iv:
                    if u <= b_ - a_ + _TOL:
                        ts_malha.append(a_ + u)
                        break
                    u -= b_ - a_
    if _BE.MODELO_COROAMENTO and not rigido and esp and esp < ESP_MIN_MALHA - 1e-9:
        # item 8.71 (D-199 d): bloco flexível com a malha da face abaixo do espaçamento prático — a verificação "Detalhamento
        # ... malha do bloco flexível" (bloco_estacas) reprova e a armadura automática sobe o Ø; informada, fica o aviso
        ctx.pend.append(f"Malha da face {face} entre os feixes (bloco flexível): Ø{_bitola(phi_mm)} a {_br(esp * 100, 1)} cm, abaixo de "
                        f"{_br(ESP_MIN_MALHA * 100, 0)} cm — aumentar o Ø da face {face} da base (D-199).")
    return dict(face=face, bar=bar, phi_mm=phi_mm, As_req=req, As_min=mn, fams=fams,
                n_max=n_max, passo=passo, a_h=a_h, a_v=a_v, folga=folga, faixa=faixa, est=est,
                borda=dados['borda'], ts_malha=sorted(ts_malha), s_malha=esp or bar['spacing'],
                m_por_estaca=m_por)


def _feixes(ctx, plano, posicoes):
    """Posições dos feixes (uma por família e camada): barra de face a face em U — gancho a 90°
    nas duas pontas, ancorada a partir do ponto crítico de cada lado (NBR 6118:2026, 22.7.4;
    padrão de bloco sobre estacas) — repetida em cada barra do feixe sobre cada estaca da
    linha (estações = posição de cada barra ao longo do trecho). Ponto crítico: a FACE INTERNA da
    estaca quando a linha daquele lado está sob um console (limitada à face do fuste se a estaca a
    atravessa — item 8.34a, D-148); senão a face do fuste daquele lado
    (x = a na ponta, a + t_base no talão — conservador: para a força do talão o ponto coerente
    na ponta seria a + t_base, D-57)."""
    face, est = plano['face'], plano['est']
    phi_mm = plano['phi_mm']
    phi = phi_mm / 1000.
    sv = 1. if face == 'inferior' else -1.
    y1 = (ctx.cs + ctx.fe + phi / 2.) if face == 'inferior' else (ctx.hb - ctx.cs - ctx.fe - phi / 2.)
    A1 = math.pi * phi * phi / 4.
    D = est['diametro']
    xt = ctx.a + ctx.tb
    # item 8.34a (D-148): com a folga de 0,10 m a estaca pode atravessar a face do fuste (a < Ø + 0,10,
    # ex.: T1 do example(), a 0,30 e estaca de 0,10 a 0,40). A ancoragem conta da seção que exige a
    # tensão plena MAIS próxima da borda: a face interna da estaca ou a face do fuste — mín na ponta,
    # máx no talão (conservador: menos comprimento reto disponível até a borda).
    x_p = (min(est['x_front'] + D / 2., ctx.a)
           if EST.console_da_linha(est['x_front'], ctx.a, xt, ctx.lint) == 'ponta' else ctx.a)
    x_t = (max(est['x_back'] - D / 2., xt)
           if EST.console_da_linha(est['x_back'], ctx.a, xt, ctx.lint) == 'talão' else xt)
    varias = len(plano['fams']) > 1
    for fm in plano['fams']:
        n_tot = fm['n']
        razao = min(1., fm['calc'] * fm['s'] / (n_tot * A1))      # As,calc/As,ef (9.4.2.5)
        criticos = dict(ponta=(x_p, razao), talão=(x_t, razao))
        n_cam = len(fm['tamanhos'])
        papel0 = f"bloco_feixe_{face}" + (f"_{fm['linha']}" if varias else '')
        rot = {'frente': 'da frente', 'tardoz': 'do tardoz', 'comum': 'das duas linhas'}[fm['linha']]
        for k, n_l in enumerate(fm['tamanhos']):
            y = y1 + sv * k * (phi + plano['folga'])
            boa = A.boa_aderencia(0., y, ctx.hb)
            pontos, raios, ancs = _barra_completa(
                ctx, phi_mm, y, sv, boa, criticos,
                f'Feixe {face} sobre as estacas {rot} (camada {k + 1})', forcar=True)
            ts = [T + (i - (n_l - 1) / 2.) * plano['passo'] for T in fm['ts_ok']
                  for i in range(n_l)]
            avisos = []
            if n_cam > 1 and k == 0:
                avisos.append(f"{n_tot} barras não cabem numa camada na faixa de "
                              f"{_br(plano['faixa'], 2)} m (18.3.2.2: a_h ≥ "
                              f"{_br(plano['a_h'] * 1000, 1)} mm, até {plano['n_max']} por "
                              f"camada): {n_cam} camadas; o d da face cai "
                              f"{_br(fm['delta'] * 100, 2)} cm e o As,calc foi recalculado com ele "
                              '(D-57).')
            if k == 0 and varias and abs(fm['s'] - [g for g in plano['fams'] if g is not fm][0]['s']) > 1e-6:
                avisos.append('Linhas com espaçamentos diferentes: um feixe sobre cada estaca de '
                              f"cada linha tracionada, com o espaçamento da linha {rot} (D-57).")
            papel = papel0 if k == 0 else f'{papel0}_c{k + 1}'
            desc = (f'Feixe {face} sobre as estacas {rot}, camada {k + 1} (NBR 6118:2026, 22.7.4: '
                    'faixa ≈1,2Ø sobre a estaca; U com ancoragem a partir da face interna da '
                    'estaca)')
            posicoes.append(_pos(ctx, papel, desc, face, phi_mm, fm['s'], pontos, raios, ts,
                                 avisos, ancoragem=ancs,
                                 feixe=dict(barras_por_feixe=n_l, feixes=len(fm['ts_ok']),
                                            camada=k + 1, camadas=n_cam, barras_total=n_tot,
                                            s_par=fm['s'], As_calc_m=fm['calc'],
                                            As_nec_m=plano['As_req'], passo=plano['passo'],
                                            faixa=plano['faixa'], linha=fm['linha'],
                                            borda=plano['borda'], eixos=[T - ctx.p0 for T in fm['ts_ok']])))


def _estribo_fechado(ctx, L, ext, posicoes):
    """Estribo fechado do bloco (armadura de suspensão/distribuição em malha da NBR 6118:2026,
    22.7.4; sem fórmula normativa própria — hipótese D-57: bitola e espaçamento da distribuição
    da base): retângulo de cobrimento a cobrimento, dobras com o pino de estribo (Tab. 9.2) e
    DOIS ganchos a 90° no lado de cima, cada um com ponta reta ≥ máx(10Ø; 7 cm) (9.4.6.1),
    trespassados por ov = 2Ø."""
    bar = ctx.est_bloco               # item 8.60: Ø, s e ramos do estribo do bloco (antes: os da distribuição, 2 ramos)
    phi_mm, s = bar['diameter'], bar['spacing']
    phi = phi_mm / 1000.
    D_ = A.pino_estribo(phi_mm, ctx.fyk)
    if D_ is None:
        D_ = ctx.pino(phi_mm)
    rr = D_ / 2. + phi / 2.
    leg = A.perna_gancho_estribo(phi_mm, '90')
    x0, x1 = ctx.cs + phi / 2., ctx.B - ctx.cs - phi / 2.
    y0, y1 = ctx.cs + phi / 2., ctx.hb - ctx.cs - phi / 2.
    if x1 - x0 < 4. * rr + _TOL or y1 - y0 - leg < 2. * rr + _TOL:
        ctx.pend.append('Estribo fechado do bloco: seção pequena demais para o cobrimento/Ø/gancho '
                        'adotados (D-57).')
        return
    ts, av = _estacoes(L, ext, s, ctx.cs, phi_mm)
    ctx.avisos += [f'estribo do bloco: {x}' for x in av]
    xc, ov = (x0 + x1) / 2., 2. * phi
    xa, xb = xc + ov / 2., xc - ov / 2.
    cantos = [(xa, y1 - leg), (xa, y1), (x0, y1), (x0, y0), (x1, y0), (x1, y1), (xb, y1),
              (xb, y1 - leg)]
    posicoes.append(_pos(ctx, 'bloco_estribo',
                         'Estribo fechado do bloco (suspensão/distribuição em malha, NBR '
                         '6118:2026, 22.7.4; ganchos a 90° pela 9.4.6.1; D-57)', 'estribo',
                         phi_mm, s, cantos, [rr] * 6, ts,
                         ancoragem=dict(pino=D_, raio_eixo=rr, ponta_reta=leg, traspasse=ov,
                                        norma='NBR 6118:2026, 9.4.6.1 e Tab. 9.2')))
    # item 8.60 (D-193): com mais de 2 ramos, estribos internos fechados, um por par de ramos do meio, igualmente espaçados
    # (`bloco_estacas.pernas_estribo`), com os mesmos Ø, s, pino e ganchos; cada um é uma posição (papel bloco_estribo_cN)
    from estructo.fundacoes.cortinas.motor.bloco_estacas import pernas_estribo
    xs = pernas_estribo(ctx.B, ctx.cs, phi, bar['ramos'])
    for j, k in enumerate(range(1, len(xs) - 1, 2), start=2):
        xa_, xb_ = xs[k], xs[k + 1]
        if xb_ - xa_ < 4. * rr + _TOL:
            ctx.pend.append(f'Estribo interno {j - 1} do bloco: largura {xb_ - xa_:.3f} m pequena demais para o pino e os ganchos (D-193).')
            continue
        xc_ = (xa_ + xb_) / 2.
        ca, cb = xc_ + ov / 2., xc_ - ov / 2.
        cantos_i = [(ca, y1 - leg), (ca, y1), (xa_, y1), (xa_, y0), (xb_, y0), (xb_, y1), (cb, y1), (cb, y1 - leg)]
        posicoes.append(_pos(ctx, f'bloco_estribo_c{j}',
                             f'Estribo interno do bloco ({bar["ramos"]} ramos no total, modelo I, NBR 6118:2026, 17.4.2.2; '
                             'ganchos a 90° pela 9.4.6.1; D-193)', 'estribo',
                             phi_mm, s, cantos_i, [rr] * 6, ts,
                             ancoragem=dict(pino=D_, raio_eixo=rr, ponta_reta=leg, traspasse=ov,
                                            norma='NBR 6118:2026, 9.4.6.1 e Tab. 9.2')))


def _corridas_longitudinais(ctx, L, ext, dim, posicoes):
    """Barras corridas "C=COR" da viga longitudinal sobre cada linha de estacas
    (`bloco_estacas.dimensionar_bloco`: quantidade e bitola já dimensionadas para o As,nec
    INTEIRO e o espaçamento da distribuição — D-57), nas faces superior (sobre as estacas) e
    inferior (no vão), por dentro do estribo e encostadas à armadura transversal (eixo a
    c + Øe + Øt + Øc/2 da face — o d da viga), distribuídas na faixa da linha."""
    bloco = ((dim or {}).get('elementos') or {}).get('bloco')
    if not bloco:
        return
    fe = ctx.fe
    for vl in bloco.get('longitudinal', []):
        linha, n, phi_mm = vl.get('linha'), vl.get('n_barras_corrida'), vl.get('phi_corrida')
        if linha is None or not phi_mm or not n:
            continue
        b, phi = vl['b'], phi_mm / 1000.
        x0, x1 = vl['x0_corrida'], vl['x1_corrida']
        rot = 'da frente' if linha == 'frente' else 'do tardoz'
        if x1 <= x0 + _TOL and n > 1:
            ctx.pend.append(f'Corrida sobre as estacas da linha {rot}: faixa de {_br(b, 2)} m '
                            'pequena demais para o cobrimento/estribo adotados (D-57).')
            continue
        xs = [(x0 + x1) / 2.] if n == 1 else [x0 + k * (x1 - x0) / (n - 1) for k in range(n)]
        s_disp = (x1 - x0) / (n - 1) if n > 1 else 0.
        for face, ft in (('superior', ctx.r['base_top']['diameter']),
                         ('inferior', ctx.r['base_bottom']['diameter'])):
            off = ctx.cs + fe + ft / 1000. + phi / 2.
            y = ctx.hb - off if face == 'superior' else off
            boa = A.boa_aderencia(0., y, ctx.hb)
            desc = f'Corrida longitudinal sobre as estacas, linha {rot}, face {face}'
            _linhas(ctx, f'bloco_corrida_{linha}_{face[:3]}', desc, face, [(x, y) for x in xs],
                    L, ext, ctx.cs, boa, posicoes, bar=dict(diameter=phi_mm, spacing=s_disp))


def _extras_estacas(ctx, L, ext, dim, posicoes):
    """Estribo fechado e corridas "C=COR" do bloco sobre estacas (item 6.3b, D-57); os feixes e a
    malha entre faixas saem de `_base`."""
    for console in ('ponta', 'talão'):
        el = (dim or {}).get('elementos', {}).get(console) if dim else None
        if el and el.get('sem_estaca'):
            ctx.avisos.append(f'{console.capitalize()} sem linha de estacas sob ele: armadura da '
                              'malha contínua, sem feixe; verificação "Não verificado" (D-57).')
    if dim is None:
        ctx.pend.append('Bloco sobre estacas detalhado sem o dimensionamento: feixes e corridas '
                        '"C=COR" dependem dele e não foram gerados (D-57).')
    _estribo_fechado(ctx, L, ext, posicoes)
    _corridas_longitudinais(ctx, L, ext, dim, posicoes)


def _dente(ctx, L, ext, dim, posicoes):
    key = ctx.sec.get('key') or {}
    bar = ctx.r.get('key')
    if not key.get('enabled'):
        return
    if not bar:
        ctx.pend.append('Dente ligado sem armadura (reinforcement.key): informe Ø e espaçamento '
                        'para gerar as posições (D-41).')
        return
    hb, B = ctx.hb, ctx.B
    hd, w, pos_x = key['height'], key['width'], key['position']
    phi, phi_mm, s = bar['diameter'] / 1000., bar['diameter'], bar['spacing']
    fbt = ctx.r['base_top']['diameter'] / 1000.
    if ctx.fora:
        _dente_estribo(ctx, L, ext, dim, posicoes, key, bar)
        return
    xk = pos_x + ctx.cs + ctx.fd + phi / 2.            # face voltada para a ponta (tracionada)
    ts, av = _estacoes(L, ext, s, ctx.cs, phi_mm)
    ctx.avisos += [f'dente: {x}' for x in av]
    D_ = ctx.pino(phi_mm)
    rr = D_ / 2. + phi / 2.
    y_pe = hb - ctx.cs - ctx.fd - fbt - phi / 2.       # pé sob a malha superior da base
    y_ponta = -hd + ctx.cs
    sd = 1. if (B - xk) >= xk else -1.                 # pé para o lado de mais espaço
    lv = (y_pe - rr) - 0.                              # da face inferior da base (engaste)
    disp = ((B - ctx.cs) - (xk + rr)) if sd > 0 else ((xk - rr) - ctx.cs)
    razao = 1.
    el = (dim or {}).get('elementos', {}).get('dente') if dim else None
    if el and el.get('As_nec') is not None:
        razao = min(1., el['As_nec'] / D._as(bar))
        if el['As_nec'] > D._as(bar) + 1e-12:
            ctx.pend.append(f"Dente: As,nec = {_br(el['As_nec'] * 1e4, 2)} cm²/m > As,ef = "
                            f"{_br(D._as(bar) * 1e4, 2)} cm²/m (armadura do dente insuficiente).")
    g = _gancho_ou_pe(ctx, phi_mm, razao, lv, disp)
    info = dict(forma=g['forma'], pe=g['pe'], lv=lv, lb=g['lb'], lb_nec=g['lb_nec'], ok=g['ok'],
                razao=razao, D=D_, raio_eixo=rr, lado_pe='base (talão)' if sd > 0 else 'base (ponta)',
                norma='NBR 6118:2026, 9.4.2.3/Tab. 9.1, 9.4.2.4/9.4.2.5; D-41')
    if not g['ok']:
        ctx.pend.append('Dente: ancoragem na base não cabe (pé necessário '
                        f"{_br(_cm(g['pe']), 1)} cm, disponível {_br(_cm(max(disp, 0)), 1)} cm; trecho "
                        f"vertical {_br(_cm(lv), 1)} cm).")
    cantos = [(xk, y_ponta), (xk, y_pe), (xk + sd * (rr + g['pe']), y_pe)]
    posicoes.append(_pos(ctx, 'dente', 'Dente, face voltada para a ponta (da ponta do dente à '
                         'base)', 'ponta', phi_mm, s, cantos, [rr], ts, ancoragem=info))


def _dente_estribo(ctx, L, ext, dim, posicoes, key, bar):
    """Item 8.77 (decisão do Eng. Rodrigo em 2026-11-04): dente em ESTRIBO FECHADO no cobrimento, do fundo do dente até o
    cobrimento de cima da base, com a distribuição longitudinal por dentro. Fecho com dois ganchos a 90° no lado de cima
    (ponta reta ≥ máx(10Ø; 7 cm), 9.4.6.1; pino da Tab. 9.2), trespassados de 2Ø, como o estribo do bloco
    (`_estribo_fechado`). Ancoragem do ramo tracionado: do fundo da base (engaste do dente) até o início da dobra de cima,
    como gancho a 90° (α = 0,7 com cobrimento ≥ 3Ø, 9.4.2.5)."""
    hb, hd, w, px = ctx.hb, key['height'], key['width'], key['position']
    phi, phi_mm, s = bar['diameter'] / 1000., bar['diameter'], bar['spacing']
    D_ = A.pino_estribo(phi_mm, ctx.fyk) or ctx.pino(phi_mm)
    rr = D_ / 2. + phi / 2.
    leg = A.perna_gancho_estribo(phi_mm, '90')
    x0, x1 = px + ctx.cs + phi / 2., px + w - ctx.cs - phi / 2.
    y0, y1 = -hd + ctx.cs + phi / 2., hb - ctx.cs - phi / 2.
    if ctx.u:
        # revisão do 8.77: com a base em dois U, os ramos do estribo ficam por dentro dos ramos dos U (dente junto de uma ponta
        # da base) e o fecho fica abaixo do U de cima e da distribuição dele
        fi_, fs_ = ctx.r['base_bottom']['diameter'] / 1000., ctx.r['base_top']['diameter'] / 1000.
        x0 = max(x0, ctx.cs + fi_ + fs_ + phi / 2.)
        x1 = min(x1, ctx.B - ctx.cs - fi_ - fs_ - phi / 2.)
        y1 = hb - ctx.cs - fs_ - ctx.fd - phi / 2.
    if x1 - x0 < 4. * rr + _TOL:
        ctx.pend.append('Dente: largura pequena demais para o estribo fechado (cobrimento, Ø e pino adotados).')
        return
    ts, av = _estacoes(L, ext, s, ctx.cs, phi_mm)
    if ctx.u:
        # revisão do 8.77: os estribos ficam entre as barras dos U (meio passo do U de baixo), não na mesma estação delas
        meio = ctx.r['base_bottom']['spacing'] / 2.
        ts = [t_ + meio for t_ in ts if t_ + meio <= L - ctx.cs - phi / 2. + _TOL]
    ctx.avisos += [f'dente: {x}' for x in av]
    razao = 1.
    el = (dim or {}).get('elementos', {}).get('dente') if dim else None
    if el and el.get('As_nec') is not None:
        razao = min(1., el['As_nec'] / D._as(bar))
        if el['As_nec'] > D._as(bar) + 1e-12:
            ctx.pend.append(f"Dente: As,nec = {_br(el['As_nec'] * 1e4, 2)} cm²/m > As,ef = "
                            f"{_br(D._as(bar) * 1e4, 2)} cm²/m (armadura do dente insuficiente).")
    lb = ctx.lb(phi_mm, True)
    ag = A.alfa_gancho(ctx.cs, phi_mm)
    nec = A.lb_necessario(lb, phi_mm, ag, razao)
    lv = y1 - rr
    ok = nec <= lv + _TOL
    if not ok:
        ctx.pend.append(f'Dente: ancoragem do estribo na base não cabe (ℓb,nec = {_br(_cm(nec), 1)} cm, trecho na base '
                        f'{_br(_cm(lv), 1)} cm).')
    xc, ov = (x0 + x1) / 2., 2. * phi
    xa, xb = xc + ov / 2., xc - ov / 2.
    cantos = [(xa, y1 - leg), (xa, y1), (x0, y1), (x0, y0), (x1, y0), (x1, y1), (xb, y1), (xb, y1 - leg)]
    info = dict(forma='estribo fechado', lb=lb, lb_nec=nec, alfa=ag, lv=lv, ok=ok, razao=razao, D=D_, raio_eixo=rr,
                ponta_reta=leg, traspasse=ov, norma='NBR 6118:2026, 9.4.2.4/9.4.2.5, 9.4.6.1 e Tab. 9.2; item 8.77')
    posicoes.append(_pos(ctx, 'dente', 'Dente, estribo fechado (do fundo do dente ao topo da base)', 'ponta', phi_mm, s,
                         cantos, [rr] * 6, ts, ancoragem=info))


# ============================================================================= distribuição
def _linhas(ctx, papel, desc, face, pontos, L, ext, c_ext, boa, posicoes, bar=None):
    """Barras longitudinais (ao longo do trecho): uma linha em cada ponto (x, y) da seção.
    `bar` (opcional): {diameter (mm), spacing (m, só para o rótulo)} no lugar de
    `ctx.r['distribution']` — usado pelas corridas "C=COR" sobre as estacas (item 6.3b)."""
    bar = bar or ctx.r['distribution']
    phi_mm, s = bar['diameter'], bar['spacing']
    if not pontos:
        return
    lb = ctx.lb(phi_mm, boa)
    nec = A.lb_necessario(lb, phi_mm, 1., 1.)
    t = A.traspasse_tracao(lb, nec, phi_mm, 1.)
    l0t = t['l0t']
    e = [c_ext if x == 'ponta' else -l0t / 2. for x in ext]
    Ll = L - e[0] - e[1]
    avisos = []
    if Ll <= _TOL:
        ctx.avisos.append(f'{desc}: trecho curto demais para a distribuição longitudinal')
        return
    n_pec = 1 if Ll <= BARRA_COMERCIAL + _TOL else \
        int(math.ceil((Ll - l0t) / (BARRA_COMERCIAL - l0t) - 1e-9))
    unit = (Ll + (n_pec - 1) * l0t) / n_pec
    C = arred(unit)
    if n_pec > 1:
        avisos.append(f'linha de {_br(Ll, 2)} m > barra comercial de {BARRA_COMERCIAL:g} m: {n_pec} '
                      f'peças por linha com traspasse ℓ0t = {_br(_cm(l0t), 1)} cm (NBR 6118:2026, '
                      '9.5.2.2.1; α0t = 2,0)')
    seg = dict(tipo='reta', comprimento=C, p0=(0., 0.), p1=(C, 0.))
    posicoes.append(dict(
        papel=papel, elemento=_elemento(papel), descricao=desc, face=face,
        aco=categoria_aco(ctx.fyk), phi=phi_mm, espacamento=s, quantidade=len(pontos) * n_pec,
        forma=dict(tipo='reta', segmentos=[seg], dimensoes_cm=[int(round(_cm(C)))]),
        comprimento_exato=unit, comprimento=C,
        # colocação LIMITADA AO CONCRETO (face mais longa menos o cobrimento): o avanço de ℓ0t/2
        # no canto entra só no comprimento/quantidade; no desenho a barra dobra no canto (D-41)
        colocacao=dict(tipo='linhas', pontos_secao=[list(p) for p in pontos], t0=c_ext,
                       t1=L - c_ext, linhas=len(pontos), pecas_por_linha=n_pec, traspasse=l0t,
                       avanco_canto=[l0t / 2. if x == 'canto' else 0. for x in ext]),
        avisos=avisos, ancoragem=dict(l0t=l0t, lb=lb, boa=boa, alfa_0t=t['alfa_0t'],
                                      norma='NBR 6118:2026, 9.5.2.2.1/Tab. 9.4 (100 % emendadas)')))


def _distribuicao(ctx, L, ext, posicoes):
    hb, H, B = ctx.hb, ctx.H, ctx.B
    s, fd = ctx.r['distribution']['spacing'], ctx.fd
    cf = ctx.sec.get('contrafortes') or {}
    # item 8.51f: com contrafortes, as horizontais da haste são a armadura principal (`haste_h`, D-176)
    bar_h = dict(cf['haste_h']) if cf.get('enabled') else None
    if bar_h:
        s, fd = bar_h['spacing'], bar_h['diameter'] / 1000.
    # fuste: linhas do topo (c_livre + Ø/2) até a base, nas duas faces; má aderência (conservador)
    # item 8.77: com a principal por fora, a distribuição fica por dentro das verticais (e abaixo das dobras do topo)
    fT = ctx.r['stem_soil']['diameter'] / 1000. if ctx.fora else 0.
    fL = ctx.r['stem_free']['diameter'] / 1000. if ctx.fora else 0.
    y0 = H - ctx.cl - fT - fL - fd / 2.          # revisão do 8.77: abaixo das duas dobras do topo, uma sobre a outra
    n = int(math.floor((y0 - hb) / s + 1e-9)) + 1
    ys = [y0 - k * s for k in range(max(n, 0))]
    ptsT = [(S.x_face_aterro(ctx.sec, y) - ctx.cs - fT - fd / 2., y) for y in ys]
    ptsL = [(ctx.a + ctx.cl + fL + fd / 2., y) for y in ys]
    _linhas(ctx, 'dist_fuste_terra', 'Horizontais da haste, face do aterro' if bar_h else 'Distribuição do fuste, face do aterro', 'terra', ptsT, L,
            ext, ctx.cl, False, posicoes, bar=bar_h)
    _linhas(ctx, 'dist_fuste_livre', 'Horizontais da haste, face livre' if bar_h else 'Distribuição do fuste, face livre', 'livre', ptsL, L, ext,
            ctx.cl, False, posicoes, bar=bar_h)
    s, fd = ctx.r['distribution']['spacing'], ctx.fd
    # base: linhas ao longo da largura B, faces inferior e superior — na fundação em estacas
    # (item 6.3b) essas duas faces são detalhadas em feixes e corridas (`_base_estacas`), não
    # como distribuição contínua
    if not _piles(ctx.seg):
        # item 8.77: nos dois U, a distribuição fica por dentro (sobre o U de baixo, sob o de cima, entre os ramos)
        fi = ctx.r['base_bottom']['diameter'] / 1000. if ctx.u else 0.
        fs = ctx.r['base_top']['diameter'] / 1000. if ctx.u else 0.
        x0 = ctx.cs + fi + fs + fd / 2.
        nb = int(math.floor((B - x0 - x0) / s + 1e-9)) + 1
        xs = [x0 + k * s for k in range(max(nb, 0))]
        if bar_h:          # o talão tem as longitudinais próprias (`_talao_contrafortes`)
            xs = [x for x in xs if x <= S.x_face_aterro(ctx.sec, hb)]
        yb, yt = ctx.cs + fi + fd / 2., hb - ctx.cs - fs - fd / 2.
        _linhas(ctx, 'dist_base_inferior', 'Distribuição da base, face inferior', 'inferior',
                [(x, yb) for x in xs], L, ext, ctx.cs, A.boa_aderencia(0., yb, hb), posicoes)
        _linhas(ctx, 'dist_base_superior', 'Distribuição da base, face superior', 'superior',
                [(x, yt) for x in xs], L, ext, ctx.cs, A.boa_aderencia(0., yt, hb), posicoes)
    key = ctx.sec.get('key') or {}
    if key.get('enabled') and ctx.r.get('key') and not bar_h:
        hd, w, px = key['height'], key['width'], key['position']
        fk = ctx.r['key']['diameter'] / 1000. if ctx.fora else 0.     # item 8.77: por dentro do estribo do dente
        yb0 = -hd + ctx.cs + fk + fd / 2.
        nd = int(math.floor((-ctx.cs - fd / 2. - yb0) / s + 1e-9)) + 1
        yd = [yb0 + k * s for k in range(max(nd, 0))]
        xl_, xr_ = px + ctx.cs, px + w - ctx.cs
        if ctx.u:                     # revisão do 8.77: por dentro do estribo, que fica por dentro dos ramos dos U
            fu_ = ctx.r['base_bottom']['diameter'] / 1000. + ctx.r['base_top']['diameter'] / 1000.
            xl_, xr_ = max(xl_, ctx.cs + fu_), min(xr_, B - ctx.cs - fu_)
        pts = [(xl_ + fk + fd / 2., y) for y in yd] + \
              [(xr_ - fk - fd / 2., y) for y in yd]
        _linhas(ctx, 'dist_dente', 'Distribuição do dente (duas faces)', 'dente', pts, L, ext,
                ctx.cs, True, posicoes)


# item 8.68 (D-200, pedido do engenheiro em 2026-11-03, 21:19, com croqui): o tirante externo do contraforte dobra no topo e
# entra no fuste; estribos horizontais e barras verticais com C variável, uma posição com o C de cada barra
# ("C=VAR" com a tabela do C de cada barra); a elevação de cada barra fora do plano da seção fica em `colocacao['elevacao']`.
# Os testes com oráculo do detalhe anterior (D-176) desligam com a fixture `contraforte_antes_868` (oráculos intactos)
CONTRAFORTE_868 = True


def _variavel(qs):
    """Item 8.68: junta as barras de mesma bitola, forma e função e C diferente numa posição só, com C médio ponderado (o
    total de aço é o mesmo: Σ n·C) e a tabela `faixas_c` = [{n, C, C_exato, dimensoes_cm}] — uma linha por C (cm) distinto,
    na ordem das barras; o rótulo sai "C=VAR". Barras de mesmo C (cm) somam na mesma linha."""
    junt = []
    for q in qs:
        if junt and round(_cm(junt[-1]['comprimento'])) == round(_cm(q['comprimento'])):
            junt[-1] = dict(junt[-1], quantidade=junt[-1]['quantidade'] + q['quantidade'],
                            colocacao=dict(junt[-1]['colocacao'], estacoes=junt[-1]['colocacao']['estacoes'] + q['colocacao']['estacoes']))
        else:
            junt.append(q)
    qs = junt
    q0 = dict(qs[0])
    n = sum(q['quantidade'] for q in qs)
    q0['quantidade'] = n
    q0['comprimento'] = sum(q['quantidade'] * q['comprimento'] for q in qs) / n
    q0['comprimento_exato'] = sum(q['quantidade'] * q['comprimento_exato'] for q in qs) / n
    q0['colocacao'] = dict(q0['colocacao'], estacoes=[t for q in qs for t in q['colocacao']['estacoes']])
    q0['faixas_c'] = [dict(n=q['quantidade'], C=q['comprimento'], C_exato=q['comprimento_exato'],
                           dimensoes_cm=list(q['forma']['dimensoes_cm'])) for q in qs]
    if len(qs) == 1:
        q0.pop('faixas_c')
    return q0


def _talao_contrafortes(ctx, L, ext, posicoes):
    """Longitudinais do talão entre contrafortes (`talao_l`, duas faces), por dentro das transversais da base, como em `contrafortes.verificar`."""
    bar = dict(ctx.sec['contrafortes']['talao_l'])
    s, phi = bar['spacing'], bar['diameter'] / 1000.
    x0 = S.x_face_aterro(ctx.sec, ctx.hb) + s / 2.
    n = int(math.floor((ctx.B - ctx.cs - phi / 2. - x0) / s + 1e-9)) + 1
    xs = [x0 + k * s for k in range(max(n, 0))]
    yb = ctx.cs + ctx.r['base_bottom']['diameter'] / 1000. + phi / 2.
    yt = ctx.hb - ctx.cs - ctx.r['base_top']['diameter'] / 1000. - phi / 2.
    _linhas(ctx, 'dist_talao_inferior', 'Longitudinais do talão, face inferior', 'inferior', [(x, yb) for x in xs], L, ext, ctx.cs, A.boa_aderencia(0., yb, ctx.hb), posicoes, bar=bar)
    _linhas(ctx, 'dist_talao_superior', 'Longitudinais do talão, face superior', 'superior', [(x, yt) for x in xs], L, ext, ctx.cs, A.boa_aderencia(0., yt, ctx.hb), posicoes, bar=bar)


def _contrafortes(ctx, L, posicoes):
    """Barras, estribos e suspensão dos contrafortes (D-176). Barra: pela face traseira, entra na base até a camada inferior e dobra ao longo do talão até completar lb. Estribo fechado: abraça a alma e a haste, com ganchos a 90° (NBR 6118:2026, 9.4.6.1), comprimento médio no inclinado. Suspensão: U de dois ramos, sob o talão e lb acima dele.
    Estribo e suspensão ficam fora do plano da seção: `plano` = 'transversal', `perfil` em coordenadas locais."""
    from estructo.fundacoes.cortinas.motor import contrafortes as CF
    from estructo.fundacoes.cortinas.motor import esforcos as ES
    sec, seg = ctx.sec, ctx.seg
    g = CF.geometria(seg)
    arm = CF._arm(seg)
    pts = CF.poligono(sec)
    (xb, _), (trb, _), (trt, _), (xt, _) = pts
    # posições no referencial do início de L_ef
    tcs = [t + ctx.p0 for t in CF.posicoes(ctx.L_ref, g['s'], seg)]
    phi, fe, fs = arm['phi'] / 1000., arm['est_phi'] / 1000., arm['sus_phi'] / 1000.
    cob = ctx.cs + fe + phi / 2.
    anc = CF.ancoragem_barra(seg)
    y0, lb, lh = anc['y0'], anc['lb'], anc['lh']
    # cobrimento normal à face inclinada
    x_b, x_t = trb - cob / math.cos(g['theta']), trt - cob / math.cos(g['theta'])
    cantos = [(x_t, ctx.H - ctx.cs)] + ([(x_b, ctx.hb)] if abs(x_t - x_b) > 1e-9 else []) + [(x_b, y0), (x_b - lh, y0)]
    anc_topo = None
    livre = next((q for q in posicoes if q['papel'] == 'fuste_livre'), None)
    if CONTRAFORTE_868 and livre is not None:
        # item 8.68 (D-200): no topo, a barra dobra na horizontal, atravessa o fuste por dentro das verticais da face livre e
        # desce junto a elas. Ancoragem contada da face do fuste do lado do aterro: trecho horizontal dentro do fuste + perna
        # >= ℓb,nec (NBR 6118:2026, 9.4.2.4 e 9.4.2.5), com ℓb de MÁ aderência (topo da peça, 9.3.1) e α = 1 (sem o 0,7 do
        # gancho: hipótese conservadora); perna >= 8Ø (ponta reta do gancho a 90°, 9.4.2.3)
        y_h = ctx.H - ctx.cs
        # x da perna VERTICAL da barra da face livre (o ponto mais baixo do perfil; o 1º ponto é a ponta do gancho do topo,
        # que deixava a barra do contraforte descer junto à face do aterro, sem entrar no fuste; Eng. Rodrigo, 05/11/2026)
        x_liv = min(livre['colocacao']['perfil'], key=lambda c: c[1])[0]
        lado = 1. if S.x_face_aterro(sec, y_h) > x_liv else -1.
        x_h = x_liv + lado * (livre['phi'] / 1000. + phi) / 2.
        dentro = S.x_face_aterro(sec, y_h) - x_h
        lb_t = A.lb_necessario(ctx.lb(arm['phi'], False), arm['phi'], 1., 1.)
        perna = max(lb_t - dentro, A.ponta_reta_gancho(arm['phi'], '90'))
        if y_h - perna < ctx.hb + _TOL:
            ctx.pend.append('Barra do contraforte: a perna de ancoragem no fuste não cabe na altura do fuste.')
        else:
            cantos = [(x_h, y_h - perna), (x_h, y_h)] + cantos
            anc_topo = dict(lb_nec=lb_t, dentro_do_fuste=dentro, perna=perna, norma='NBR 6118:2026, 9.4.2 (má aderência, α = 1)')
    r = ctx.pino(arm['phi']) / 2. + phi / 2.
    n = arm['n']
    larg = g['t'] - 2. * (ctx.cs + fe) - phi
    off = [-larg / 2. + k * larg / (n - 1) for k in range(n)] if n > 1 else [0.]
    posicoes.append(_pos(ctx, 'cf_barra', 'Contraforte: barras de tração na face traseira' + (', dobradas no topo e ancoradas no fuste' if anc_topo else ''), 'traseira', arm['phi'], larg / max(n - 1, 1), cantos, [r] * (len(cantos) - 2),
                         [t + o for t in tcs for o in off], ancoragem=dict(lb=lb, ao_longo_do_talao=lh, norma='NBR 6118:2026, 9.4.2', **({'topo': anc_topo} if anc_topo else {}))))
    # estribo: largura média, da face traseira até a face livre da haste
    tf = max(ES.espessura_fuste(sec, ctx.hb), ES.espessura_fuste(sec, ctx.H))
    h = g['t'] - 2. * ctx.cs - fe
    # detalhe para a obra (decisão do engenheiro, D-176): reto, um trecho; inclinado, dois, cada um com o comprimento médio do trecho, C variável na obra
    inclinado = g['b_base'] != g['b_topo']
    trechos = [('cf_estribo', 'inferior', .5, .75), ('cf_estribo_topo', 'superior', .5, .25)] if inclinado else [('cf_estribo', '', 1., .5)]
    w_max = max(g['b_base'], g['b_topo']) + tf - ctx.cs - ctx.cl - fe
    D_ = A.pino_estribo(arm['est_phi'], ctx.fyk) or ctx.pino(arm['est_phi'])
    rr = D_ / 2. + fe / 2.
    # 05/11/2026: o mesmo gancho da verificação (contrafortes.py): 90° se couber, senão 45° interno (135°), 9.4.6.1
    _tg, leg, _nec = A.gancho_estribo_que_cabe(arm['est_phi'], ctx.fyk, h)
    if h - leg < 2. * rr + _TOL or w_max < 4. * rr + _TOL:
        ctx.pend.append('Estribo do contraforte: seção pequena demais para o cobrimento, a bitola e o gancho adotados.')
    elif CONTRAFORTE_868:
        # item 8.68 (D-200): estribo horizontal fechado em cada cota, do cobrimento da face livre do fuste ao da face traseira
        # (cobrimento NORMAL à face inclinada: cs/cos θ na horizontal). Revisão: C de cada estribo, não o médio de uma faixa —
        # o médio não cabe na peça (sobra na cota de cima, falta na de baixo); a tabela "C=VAR" lista o C de cada cota
        ov = 2. * fe
        n_tot = int(math.ceil(g['L'] / arm['est_s'] - 1e-9))
        ys = [ctx.hb + (k + .5) * g['L'] / n_tot for k in range(n_tot)]
        qs, elev = [], []
        for y in ys:
            xr = trb + (trt - trb) * (y - ctx.hb) / g['L'] - (ctx.cs + fe / 2.) / math.cos(g['theta'])
            xf = S.x_face_aterro(sec, y) - ES.espessura_fuste(sec, y) + ctx.cl + fe / 2.
            w = max(xr - xf, 4. * rr + _TOL)
            if ESTRIBO_CF_CANTO_891:
                ce, rs, leg135 = _estribo_fecho_canto(w, h, rr, arm['est_phi'])
                anc = dict(pino=D_, raio_eixo=rr, ponta_reta=leg135, gancho='135', fecho='canto',
                           norma='NBR 6118:2026, 9.4.6.1 e Tab. 9.2 (gancho a 45° interno, 135°); item 8.91')
            else:
                xc = w / 2.
                xa, xc_b = xc + ov / 2., xc - ov / 2.
                ce, rs = [(xa, h - leg), (xa, h), (0., h), (0., 0.), (w, 0.), (w, h), (xc_b, h), (xc_b, h - leg)], [rr] * 6
                anc = dict(pino=D_, raio_eixo=rr, ponta_reta=leg, traspasse=ov, norma='NBR 6118:2026, 9.4.6.1 e Tab. 9.2')
            qs.append(_pos(ctx, 'cf_estribo', 'Contraforte: estribo fechado horizontal, alma e haste' + (', C variável com a altura' if inclinado else ''), 'estribo', arm['est_phi'], arm['est_s'], ce, rs,
                           list(tcs), ancoragem=anc))
            elev.append([[xf, y], [xf + w, y]])
        perfis = [dict(perfil=q_['colocacao']['perfil'], raios=q_['colocacao']['raios']) for q_ in qs]
        q = _variavel(qs)
        q['colocacao']['plano'] = 'transversal'
        q['colocacao']['elevacao'] = elev
        # item 8.92 (IFC): o perfil de cada cota, o contraforte (centro t) e a largura de eixo h, para as barras no 3D:
        # u do perfil = x da seção a partir de xf (elevacao), v = deslocamento ao longo do trecho, t = centro − h/2 + v
        q['colocacao']['transversal'] = dict(tipo='horizontal', perfis=perfis, centros=list(tcs), largura=h)
        posicoes.append(q)
    else:
        ov = 2. * fe
        n_tot = int(math.ceil(g['L'] / arm['est_s'] - 1e-9))
        n_ini = 0
        for k_t, (pap, nome_t, frac, rel) in enumerate(trechos):
            n_est = n_tot - n_ini if k_t == len(trechos) - 1 else int(round(n_tot * frac))
            n_ini += n_est
            b_t = g['b_base'] + (g['b_topo'] - g['b_base']) * (1. - rel)
            tf_t = ES.espessura_fuste(sec, ctx.hb + (1. - rel) * g['L'])
            w = max(b_t + tf_t - ctx.cs - ctx.cl - fe, 4. * rr + _TOL)
            xc = w / 2.
            xa, xc_b = xc + ov / 2., xc - ov / 2.
            ce = [(xa, h - leg), (xa, h), (0., h), (0., 0.), (w, 0.), (w, h), (xc_b, h), (xc_b, h - leg)]
            q = _pos(ctx, pap, 'Contraforte: estribo fechado, alma e haste' + (f', trecho {nome_t}, C médio, variável na obra' if inclinado else ''), 'estribo', arm['est_phi'], arm['est_s'], ce, [rr] * 6, [t for t in tcs for _ in range(n_est)],
                     ancoragem=dict(pino=D_, raio_eixo=rr, ponta_reta=leg, traspasse=ov, norma='NBR 6118:2026, 9.4.6.1 e Tab. 9.2'))
            q['colocacao']['plano'] = 'transversal'
            posicoes.append(q)
    # suspensão do talão
    lb_s = A.lb_necessario(ctx.lb(arm['sus_phi'], True), arm['sus_phi'], 1., 1.)
    topo = min(ctx.hb + lb_s, ctx.H - ctx.cs)
    w_s = g['t'] - 2. * ctx.cs - fs
    fundo = ctx.cs + fs / 2.
    viga_ = CF.viga_ativa(seg)
    if viga_:       # a laje descarrega na viga: a suspensão abraça a viga, por baixo dela
        fundo = -float(sec['key']['height']) + ctx.cs + fs / 2.
    # no inclinado, a face traseira recua com a altura: o ramo precisa caber até o topo dele
    x_lim = trb + (trt - trb) * (topo - ctx.hb) / g['L'] - ctx.cs
    n_s = int(math.floor((x_lim - xb - ctx.cs) / arm['sus_s'] + 1e-9)) + 1
    if viga_:
        n_s = len(CF.ramos_viga(seg)[0])
    elif xb + ctx.cs + (n_s - 1) * arm['sus_s'] + arm['sus_s'] < trb - ctx.cs:
        ctx.avisos.append(f"Suspensão do talão: além de x = {_br(xb + ctx.cs + (n_s - 1) * arm['sus_s'], 2)} m, sem altura de contraforte para ancorar o ramo; esse trecho fica sem suspensão.")
    r_s = ctx.pino(arm['sus_phi']) / 2. + fs / 2.
    if n_s < 1:
        ctx.pend.append('Suspensão: nenhum ramo cabe dentro da largura da viga de ancoragem.')
    elif w_s < 2. * r_s + _TOL:
        ctx.pend.append('Suspensão do talão: contraforte estreito demais para a dobra da bitola adotada.')
    elif CONTRAFORTE_868 and not viga_:
        # item 8.68 (D-200): armadura vertical do contraforte — o U de suspensão sobe até a face traseira (cobrimento normal a
        # ela), com C variável ao longo da largura: o C de cada ramo na tabela "C=VAR". A ancoragem acima do
        # talão (>= ℓb,nec, 9.4.2) continua garantida: só há ramo onde a face fica acima de hb + ℓb,nec
        xs = [xb + ctx.cs + k * arm['sus_s'] for k in range(n_s)]
        dx = (ctx.cs + fs / 2.) / math.cos(g['theta'])

        def topo_x(x):
            if abs(trb - trt) < _TOL:
                return ctx.H - ctx.cs
            return min(ctx.H - ctx.cs, ctx.H - (x + dx - trt) / (trb - trt) * g['L'])
        lb_b = ctx.lb(arm['sus_phi'], True)
        ag_s = A.alfa_gancho(ctx.cs, arm['sus_phi'])
        nec_s = A.lb_necessario(lb_b, arm['sus_phi'], ag_s, 1.)          # 9.4.2.5: com gancho, α = 0,7 se c ≥ 3Ø
        pe_s = A.ponta_reta_gancho(arm['sus_phi'], '90')
        lv_s = ctx.hb - fundo - r_s                                      # reto no talão até o início da curva do pé
        if r_s + pe_s > w_s + _TOL:
            ctx.pend.append('Armadura vertical do contraforte: o gancho do pé não cabe na largura do contraforte.')
        qs, elev, qs_b, elev_b = [], [], [], []       # 8.93: as barras de uma face e depois as da outra (faixas de C juntas)
        for x in xs:                            # revisão: C de cada ramo (o médio do grupo passava da face inclinada)
            tp = max(topo_x(x), topo)
            if VERTICAL_CF_RETA_893:
                # item 8.93 (pedido de 05/11/2026): no lugar do U, duas barras retas, uma em cada face do contraforte, do
                # fundo do talão até a face traseira, com dobra a 90° no topo seguindo horizontal até o cobrimento da face
                # oposta, como as do fuste (8.77): as duas dobras se cruzam, a segunda uma bitola abaixo da primeira
                # 8.93b (Rodrigo, 05/11/2026, D-223): gancho a 90° no pé (9.4.2.3: ponta reta 8Ø depois da curva), por baixo
                # da malha inferior, para dentro do contraforte; o pé da 2ª barra uma bitola acima do da 1ª (cruzam)
                d_pe = min(r_s + pe_s, w_s)
                for k_, perfil_ in enumerate(([(w_s, tp), (0., tp), (0., fundo), (d_pe, fundo)],
                                              [(0., tp - fs), (w_s, tp - fs), (w_s, fundo + fs), (w_s - d_pe, fundo + fs)])):
                    (qs if k_ == 0 else qs_b).append(_pos(ctx, 'cf_suspensao', 'Contraforte: armadura vertical, barra do fundo do talão até a face traseira, '
                                   'gancho a 90° no pé e dobra a 90° no topo até a face oposta', 'suspensao', arm['sus_phi'], arm['sus_s'], perfil_, [r_s, r_s], list(tcs),
                                   ancoragem=dict(lb=lb_s, lb_nec_gancho=nec_s, alfa=ag_s, lv=lv_s, ponta_reta=pe_s,
                                                  norma='NBR 6118:2026, 9.4.2.3 e 9.4.2.5; itens 8.93 e D-223')))
                    (elev if k_ == 0 else elev_b).append([[x, fundo], [x, perfil_[0][1]]])
                continue
            qs.append(_pos(ctx, 'cf_suspensao', 'Contraforte: armadura vertical, U de dois ramos do talão até a face traseira', 'suspensao', arm['sus_phi'], arm['sus_s'],
                           [(0., tp), (0., fundo), (w_s, fundo), (w_s, tp)], [r_s, r_s], list(tcs),
                           ancoragem=dict(lb=lb_s, norma='NBR 6118:2026, 9.4.2')))
            elev.append([[x, fundo], [x, tp]])
        qs, elev = qs + qs_b, elev + elev_b
        if VERTICAL_CF_RETA_893 and lv_s < nec_s - _TOL:
            ctx.avisos.append(f"Armadura vertical do contraforte: o trecho reto no talão até o gancho do pé ({_br(_cm(lv_s), 1)} cm) é menor que "
                              f"ℓb,nec = {_br(_cm(nec_s), 1)} cm (com gancho, α = {_br(ag_s, 1)}); aumente a altura da base ou reduza a bitola (D-223).")
        perfis = [dict(perfil=q_['colocacao']['perfil'], raios=q_['colocacao']['raios']) for q_ in qs]
        q = _variavel(qs)
        q['colocacao']['plano'] = 'transversal'
        q['colocacao']['elevacao'] = elev
        # item 8.92 (IFC): U vertical no plano do contraforte, na abscissa x da seção (elevacao); u do perfil ao longo do
        # trecho (t = centro − w_s/2 + u), y do perfil = cota
        q['colocacao']['transversal'] = dict(tipo='vertical', perfis=perfis, centros=list(tcs), largura=w_s)
        posicoes.append(q)
    else:
        q = _pos(ctx, 'cf_suspensao', 'Contraforte: suspensão do talão, U de dois ramos', 'suspensao', arm['sus_phi'], arm['sus_s'], [(0., topo), (0., fundo), (w_s, fundo), (w_s, topo)], [r_s, r_s], [t for t in tcs for _ in range(n_s)],
                 ancoragem=dict(lb=lb_s, norma='NBR 6118:2026, 9.4.2'))
        q['colocacao']['plano'] = 'transversal'
        posicoes.append(q)


def _viga_ancoragem(ctx, L, ext, posicoes):
    """Viga de ancoragem no dente do fim do talão (item 8.51h): barras corridas em cima e embaixo, estribo fechado de espaçamento constante, com ganchos a 90° (NBR 6118:2026, 9.4.6.1)."""
    from estructo.fundacoes.cortinas.motor import contrafortes as CF
    arm = CF._arm(ctx.seg)['viga_anc']
    k = ctx.sec['key']
    phi, fe = arm['phi'] / 1000., arm['est_phi'] / 1000.
    x0, x1 = float(k['position']) + ctx.cs + fe + phi / 2., float(k['position']) + float(k['width']) - ctx.cs - fe - phi / 2.
    # em cima, por baixo da malha da base: distribuição, transversal e estribo
    tampa = ctx.cs + ctx.fd + ctx.r['base_top']['diameter'] / 1000.
    y_i, y_s = -float(k['height']) + ctx.cs + fe + phi / 2., ctx.hb - tampa - fe - phi / 2.
    linha = lambda n: [x0 + (x1 - x0) * i_ / max(n - 1, 1) for i_ in range(n)]
    bar = dict(diameter=arm['phi'], spacing=(x1 - x0) / max(int(arm['n_sup']) - 1, 1))
    _linhas(ctx, 'cf_viga_superior', 'Viga de ancoragem: barras superiores', 'superior', [(x, y_s) for x in linha(int(arm['n_sup']))], L, ext, ctx.cs, False, posicoes, bar=bar)
    _linhas(ctx, 'cf_viga_inferior', 'Viga de ancoragem: barras inferiores', 'inferior', [(x, y_i) for x in linha(int(arm['n_inf']))], L, ext, ctx.cs, True, posicoes, bar=dict(bar))
    D_ = A.pino_estribo(arm['est_phi'], ctx.fyk) or ctx.pino(arm['est_phi'])
    rr = D_ / 2. + fe / 2.
    leg = A.perna_gancho_estribo(arm['est_phi'], '90')
    xa, xb = float(k['position']) + ctx.cs + fe / 2., float(k['position']) + float(k['width']) - ctx.cs - fe / 2.
    ya, yb = -float(k['height']) + ctx.cs + fe / 2., ctx.hb - tampa - fe / 2.
    xc, ov = (xa + xb) / 2., 2. * fe
    ts, av = _estacoes(L, ext, arm['est_s'], ctx.cs, arm['est_phi'])
    ctx.avisos += [f'estribo da viga de ancoragem: {x}' for x in av]
    if yb - ya - leg < 2. * rr + _TOL or xb - xa < 4. * rr + _TOL:
        ctx.pend.append('Estribo da viga de ancoragem: seção pequena demais para o cobrimento, a bitola e o gancho adotados.')
        return
    ce = [(xc + ov / 2., yb - leg), (xc + ov / 2., yb), (xa, yb), (xa, ya), (xb, ya), (xb, yb), (xc - ov / 2., yb), (xc - ov / 2., yb - leg)]
    posicoes.append(_pos(ctx, 'cf_viga_estribo', 'Viga de ancoragem: estribo fechado', 'estribo', arm['est_phi'], arm['est_s'], ce, [rr] * 6, ts,
                         ancoragem=dict(pino=D_, raio_eixo=rr, ponta_reta=leg, traspasse=ov, norma='NBR 6118:2026, 9.4.6.1 e Tab. 9.2')))


# ============================================================================= trecho
def detalhar_trecho(segment, L, extremos=('ponta', 'ponta'), nome=None, ancoragem=None,
                    dimensionamento=None, emenda=None, prolongamentos=(0., 0.), estacas=None):
    """Posições de armadura de um trecho validado, de comprimento L (m, linha de referência).

    extremos: ('ponta' | 'canto', 'ponta' | 'canto') nos vértices inicial e final (canto =
    vértice interior em meia-esquadria, D-41). ancoragem: `ancoragem_trecho` / `dimensionar_trecho
    ['ancoragem']` (calculada se None). dimensionamento: `dimensionar_trecho` (opcional; dá as
    razões As,calc/As,ef dos ganchos da base e do dente; sem ele, razão 1 e tração presumida).
    emenda: 'continua' (padrão) ou 'arranque' (usada só se `ancoragem` for calculada aqui).
    estacas: item do `estacas_projeto` deste trecho (fundação em estacas; sem ele, o trecho é
    tratado isolado, sem esquadrias de canto).
    prolongamentos: (p0, p1) em m - quanto a FACE MAIS LONGA do trecho passa da linha de
    referência em cada extremo (canto em meia-esquadria, `prolongamentos_trecho`; 0 na ponta). A
    quantidade e o comprimento das barras usam L_ef = L + p0 + p1 (D-41); `colocacao.estacoes` e
    `t0/t1` ficam no referencial do vértice inicial (t < 0 antes dele).
    Devolve {trecho, comprimento, extremos, posicoes, tabela, resumo, massa, avisos, pendencias,
    hipoteses}."""
    if not L > 0:
        raise ValueError('comprimento do trecho deve ser positivo')
    for x in extremos:
        if x not in ('ponta', 'canto'):
            raise ValueError("extremo deve ser 'ponta' ou 'canto'")
    if ancoragem is None:
        ancoragem = (dimensionamento['ancoragem'] if dimensionamento is not None else
                     A.ancoragem_trecho(segment, None, emenda or A.emenda_padrao(segment)))
    p0, p1 = (float(x) for x in prolongamentos)
    if p0 < 0 or p1 < 0:
        raise ValueError('prolongamentos devem ser >= 0')
    Lef = L + p0 + p1
    ctx = _Ctx(segment)
    ctx.L_ref, ctx.p0 = L, p0
    ctx.estacas = estacas
    posicoes = []
    _fuste(ctx, Lef, extremos, ancoragem, posicoes)
    _base(ctx, Lef, extremos, dimensionamento, posicoes)
    from estructo.fundacoes.cortinas.motor import contrafortes as _CFv
    if not _CFv.viga_ativa(segment) or not (segment['section'].get('contrafortes') or {}).get('enabled'):      # a viga de ancoragem tem armadura própria (item 8.51h)
        _dente(ctx, Lef, extremos, dimensionamento, posicoes)
    _distribuicao(ctx, Lef, extremos, posicoes)
    if (segment['section'].get('contrafortes') or {}).get('enabled'):
        _talao_contrafortes(ctx, Lef, extremos, posicoes)
        _contrafortes(ctx, Lef, posicoes)
        from estructo.fundacoes.cortinas.motor import contrafortes as _CF
        if _CF.viga_ativa(segment):
            _viga_ancoragem(ctx, Lef, extremos, posicoes)
    for q in posicoes:                       # volta ao referencial do vértice inicial
        c = q['colocacao']
        if c['tipo'] == 'perfil':
            c['estacoes'] = [t - p0 for t in c['estacoes']]
        else:
            c['t0'], c['t1'] = c['t0'] - p0, c['t1'] - p0
    posicoes.sort(key=lambda p: _ordem(p['papel']))
    nome = nome or segment.get('name', 'T')
    vistos, k = {}, 0
    for p in posicoes:
        # item 8.69 (D-201): barras iguais — aço, Ø, forma e cotas das pernas, C — levam o mesmo N, onde quer que estejam
        ch = chave_barra(p) if UNIR_POSICOES else id(p)
        if ch in vistos:
            N, j = vistos[ch]
            vistos[ch] = (N, j + 1)
            p['N'], p['id'] = N, f'{nome}/{N}.{j + 1}'
        else:
            k += 1
            vistos[ch] = (f'N{k}', 1)
            p['N'], p['id'] = f'N{k}', f'{nome}/N{k}'
        p['trecho'] = nome
        p['comprimento_total'] = p['quantidade'] * p['comprimento']
        p['massa_linear'] = massa_linear(p['phi'])
        p['massa'] = p['comprimento_total'] * p['massa_linear']
        p['rotulo'] = rotulo(p)
        if p['comprimento'] > BARRA_COMERCIAL + _TOL:
            p['avisos'].append(f"{p['N']}: C = {_br(_cm(p['comprimento']), 0)} cm passa da barra "
                               f'comercial de {BARRA_COMERCIAL:g} m; emenda não detalhada')
    avisos = ctx.avisos + [a for p in posicoes for a in p['avisos']]
    hip = HIPOTESES + HIPOTESES_ESTACAS if _piles(segment) else list(HIPOTESES)
    if ctx.fora:
        hip.append(HIPOTESE_877 if ctx.u else HIPOTESE_877.split('; base em')[0] + ' (base do bloco sobre estacas como no item 6.3b)')
    det = dict(trecho=nome, comprimento=L, comprimento_efetivo=Lef, prolongamentos=(p0, p1),
               extremos=tuple(extremos), posicoes=posicoes,
               avisos=avisos, pendencias=ctx.pend, hipoteses=hip, emenda=ancoragem['barras']['emenda'])
    resumo_e = resumo_estacas(segment, L, estacas)
    if resumo_e is not None:
        det['estacas'] = resumo_e
    det.update(tabela_aco(det))
    return det


def resumo_estacas(segment, L, estacas=None):
    """Estacas do trecho para o desenho (item 6.3c, DXF no padrão de bloco sobre estacas): as MESMAS estações
    do detalhamento dos feixes (`estacas_projeto` do trecho, ou o trecho isolado), no referencial
    do vértice inicial (m): {diametro, comprimento (da estaca, m; None se não informado), x_front,
    x_back, B, L, lo, hi, frente/tardoz: {x, ts, n, s_real, s_nominal, borda}}. None se o trecho
    não é em estacas (ou a geometria é inválida)."""
    if not _piles(segment):
        return None
    try:
        est = EST.dados_estacas(segment)
    except ValueError:
        return None
    info = estacas or _estacas_isolado(segment, L)
    tr = info['res']
    out = dict(diametro=est['diametro'], comprimento=est.get('comprimento'), x_front=est['x_front'],
               x_back=est['x_back'], B=est['B'], L=L, lo=info['lo'], hi=info['hi'])
    for k, x, sn in (('frente', est['x_front'], est['s_front']), ('tardoz', est['x_back'], est['s_back'])):
        r = tr[k]
        out[k] = dict(x=x, ts=list(r['ts']), n=r['n'], s_real=r['s_real'], s_nominal=sn,
                      borda=r['borda'])
    return out


# item 8.69 (D-201; pedido de 2026-11-03, 21:18: "unir posições que têm a mesma bitola, forma e função"): mesmo N para a
# mesma barra; cada lugar continua sendo uma colocação (desenho, IFC), e a tabela de aço soma as quantidades por N. Os testes
# com a numeração anterior desligam com a fixture `posicoes_antes_869`
UNIR_POSICOES = True


def chave_barra(p):
    """O que define a barra para o armador: aço, Ø, tipo de forma, cotas das pernas (cm), C (cm), feixe e faixas de C."""
    fx = p.get('feixe') or {}
    # item 8.71 (D-201 a, DECIDIDO pelo engenheiro em 2026-11-03): a malha de cima e a de baixo da base ficam com N próprios,
    # mesmo iguais — a face entra na chave das barras da base
    face = p['face'] if p['papel'].startswith('base_') else None
    return (face, p['aco'], p['phi'], p['forma']['tipo'], tuple(p['forma'].get('dimensoes_cm') or ()),
            int(round(_cm(p['comprimento']))), fx.get('barras_por_feixe'),
            tuple((v['n'], int(round(_cm(v['C'])))) for v in p.get('faixas_c') or ()))


def agrupar_por_n(posicoes):
    """Uma posição por N (a primeira colocação), com a quantidade, o comprimento total e a massa somados."""
    out, idx = [], {}
    for p in posicoes:
        if p['N'] in idx:
            q = idx[p['N']]
            q['quantidade'] += p['quantidade']
            for c in ('comprimento_total', 'massa'):
                if c in q:
                    q[c] += p[c]
            if p['descricao'] not in q['descricao']:
                q['descricao'] += '; ' + p['descricao']
            q['colocacoes'] = q.get('colocacoes', 1) + 1
        else:
            idx[p['N']] = q = dict(p)
            out.append(q)
    for q in out:
        if q.get('colocacoes'):
            # feixe em várias camadas: "2x7x6 N4 Ø8 C=156" (camadas × barras por feixe × feixes)
            q['rotulo'] = (f"{q['colocacoes']}x" if 'feixe' in q else '') + rotulo(q)
    return out


POR_QUANTIDADE = ('cf_barra', 'cf_viga_superior', 'cf_viga_inferior', 'bloco_corrida')


def rotulo(p):
    """Chamada da posição como nas pranchas: "67 N1 Ø10 C/15 C=306" (C em cm); feixe sobre as
    estacas (item 6.3b): "13x6 N6 Ø10 C=208" (barras por feixe × número de feixes, D-57)."""
    if 'feixe' in p:
        fx = p['feixe']
        return (f"{fx['barras_por_feixe']}x{fx['feixes']} {p['N']} Ø{_bitola(p['phi'])} "
                f"C={_br(_cm(p['comprimento']), 0)}")
    if 'faixas_c' in p:                       # item 8.68: C variável por faixa, a tabela de comprimentos vai junto
        return f"{p['quantidade']} {p['N']} Ø{_bitola(p['phi'])} C/{_br(p['espacamento'] * 100, 0)} C=VAR"
    if p.get('papel', '').startswith(POR_QUANTIDADE):
        # item 8.67: barras contadas (contraforte, viga de ancoragem, corridas do bloco): "18 N16 Ø16 C=359", sem "C/" — o
        # "espaçamento" delas é a distância entre barras na seção, não um passo ao longo do muro
        return f"{p['quantidade']} {p['N']} Ø{_bitola(p['phi'])} C={_br(_cm(p['comprimento']), 0)}"
    # item 8.60: o espaçamento padronizado de 12,5 cm aparece como 12,5 (antes, 12); os demais, arredondados ao cm como sempre
    esp = p['espacamento'] * 100
    meio = abs(esp * 2 - round(esp * 2)) < 1e-6 and abs(esp - round(esp)) > 1e-6
    esp_txt = f"{esp:.1f}".replace('.', ',') if meio else str(int(round(esp)))
    return (f"{p['quantidade']} {p['N']} Ø{_bitola(p['phi'])} C/{esp_txt}"
            f" C={_br(_cm(p['comprimento']), 0)}")


def _colocacao_linhas(p) -> dict | None:
    """Dados da colocação em linhas: a posição do detalhamento (p['colocacao']) ou a de
    armadura3d (tipo/pecas_por_linha/traspasse no próprio dict); None se não for em linhas."""
    c = p.get('colocacao')
    if c is not None:
        return c if c['tipo'] == 'linhas' else None
    return p if p.get('tipo') == 'linhas' else None


def regiao_rotulo(papel):
    """Item 8.77 (pedido do engenheiro em 2026-11-04): região do rótulo na seção — fuste, base, dente ou contraforte (a
    viga de ancoragem conta como base). Um rótulo por posição N em cada região, com uma linha de chamada por ocorrência."""
    if 'dente' in papel:
        return 'dente'
    if papel.startswith('cf_') and not papel.startswith('cf_viga'):
        return 'contraforte'
    if 'fuste' in papel:
        return 'fuste'
    return 'base'


def rotulo_tela(p):
    """Rótulo de APRESENTAÇÃO (item 7.1, D-60): barras corridas (colocação em linhas) na convenção
    da prancha (padrão de bloco sobre estacas) — "N12 Ø6,3 C/20 C=COR", como `dxf.rotulo_prancha` ("-CORR-" na tabela de
    aço); as demais posições, o `rotulo` numérico. O `rotulo` (IFC, tabela de aço) não muda."""
    if _colocacao_linhas(p) is None:
        return p['rotulo']
    return f"{p['N']} Ø{_bitola(p['phi'])} C/{int(round(p['espacamento'] * 100))} C=COR"


def corrida(p):
    """Barras corridas (item 7.1): {linhas, pecas (por linha), peca (m, C de corte de uma peça),
    linha (m, comprimento da linha = pecas·C_exato − (pecas − 1)·ℓ0t, ver `_linhas`), l0t (m)};
    None se a posição não for em linhas. A quantidade da posição é linhas × peças."""
    c = _colocacao_linhas(p)
    if c is None:
        return None
    n = int(c['pecas_por_linha'])
    l0t = float(c['traspasse'])
    return dict(linhas=int(round(p['quantidade'] / n)), pecas=n, peca=p['comprimento'],
                linha=n * p['comprimento_exato'] - (n - 1) * l0t, l0t=l0t)


HIPOTESES = [
    'Comprimento de corte pelo eixo (retos + arcos r = D/2 + Ø/2), medidas para cima em cm (D-41)',
    'Quantidade n = ⌊(L − e0 − e1)/s⌋ + 1; e = c + Ø/2 na ponta, s/2 no canto (D-41)',
    'Cantos em meia-esquadria: comprimento do trecho pela linha de referência; distribuição '
    'avança ℓ0t/2 além do vértice (D-41)',
    'Massa pela NBR 7480:2007 (Tab. 1), sem perdas; +10 % opcional (prática de obra)',
    'Ancoragem do fuste na base, cortes e arranque do item 4.7 (D-36); face livre, base e dente '
    'ancoradas pela mesma lógica (ℓb,nec; gancho a 90° se não couber reta)']

# item 8.77 (decisão do Eng. Rodrigo em 2026-11-04)
HIPOTESE_877 = ('Arranjo do item 8.77: armadura principal no cobrimento e distribuição por dentro (d sem o Ø da '
                'distribuição); verticais do fuste com dobra a 90° no topo até o cobrimento da face oposta e pé em L na '
                'base; base em dois U (ramos até a face oposta, o de cima por dentro do de baixo); dente em estribo fechado')

# só nos trechos em estacas (item 6.3b, D-57)
HIPOTESES_ESTACAS = [
    'Fundação em estacas (item 6.3b, D-57): estacas do trecho com borda mínima nas extremidades e '
    'vãos iguais arredondados para cima; feixe em U sobre cada estaca (F = As,calc·s, faixa '
    '≈1,2Ø, camadas pela 18.3.2.2), ancorado a partir da face interna da estaca com gancho a 90° '
    '(NBR 6118:2026, 22.7.4); malha só entre as faixas (As,mín e As,nec da zona de influência)',
    'Corridas "C=COR" para o As,nec inteiro da viga sobre as estacas (a distribuição da base não '
    'é detalhada) e estribo fechado com dois ganchos a 90° (9.4.6.1, pino da Tab. 9.2)']


# ============================================================================= tabelas
def tabela_aco(det, perda=0.):
    """Tabela de aço do trecho: linhas {N, elemento, descricao, aco, phi, quantidade, unit_cm,
    total_cm, forma, rotulo} e resumo por (aço, Ø) {aco, phi, comprimento (m), massa (kg),
    massa_com_perda}. `perda` (fração, ex.: PERDA_USUAL) só afeta `massa_com_perda`."""
    linhas = [dict(N=p['N'], id=p['id'], elemento=p['elemento'], descricao=p['descricao'],
                   face=p['face'], aco=p['aco'], phi=p['phi'], quantidade=p['quantidade'],
                   corrida=p['colocacao']['tipo'] == 'linhas',
                   unit_cm=_cm(p['comprimento']), total_cm=_cm(p['comprimento_total']),
                   forma=p['forma']['tipo'], rotulo=p['rotulo'],
                   faixas_c=[dict(n=v['n'], unit_cm=_cm(v['C'])) for v in p.get('faixas_c') or []])
              for p in agrupar_por_n(det['posicoes'])]
    resumo = resumo_bitolas(det['posicoes'], perda)
    return dict(tabela=linhas, resumo=resumo, massa=sum(r['massa'] for r in resumo),
                comprimento_total=sum(r['comprimento'] for r in resumo),
                perda=perda)


def resumo_bitolas(posicoes, perda=0.):
    acc = {}
    for p in posicoes:
        k = (p['aco'], p['phi'])
        c, m = acc.get(k, (0., 0.))
        acc[k] = (c + p['comprimento_total'], m + p['massa'])
    return [dict(aco=a, phi=f, comprimento=c, massa=m, massa_com_perda=m * (1. + perda),
                 massa_linear=massa_linear(f))
            for (a, f), (c, m) in sorted(acc.items(), key=lambda kv: (kv[0][0], kv[0][1]))]


# ============================================================================= projeto
def extremos_trecho(project, i):
    """('ponta' | 'canto', 'ponta' | 'canto') do trecho i: vértice interior (ou qualquer vértice
    de polilinha fechada) = canto em meia-esquadria (`geometria3d.cantos`)."""
    from estructo.fundacoes.cortinas.motor import geometria3d as G
    cs = G.cantos(project)
    n = len(project['alignment']['vertices'])
    ini, fim = cs[i], cs[(i + 1) % n]
    return ('canto' if ini['tipo'] != 'ponta' else 'ponta',
            'canto' if fim['tipo'] != 'ponta' else 'ponta')


def detalhar_projeto(project, dimensionar=True, emenda=None, perda=0.):
    """Detalha todos os trechos do projeto validado. Com `dimensionar` (padrão) roda
    `dimensionar_trecho` por trecho (razões dos ganchos e As,nec do dente). Devolve {trechos
    [detalhe de cada trecho], resumo (consolidado por aço e Ø), massa, comprimento_total,
    avisos, pendencias}. Numeração por trecho (sem unificar entre trechos, D-41)."""
    est = estacas_projeto(project)
    trechos = [trecho_do_projeto(project, i, est, dimensionar, emenda)
               for i in range(len(project['segments']))]
    out = consolidar(trechos, perda)
    out['cantos'] = pendencias_cantos(project)
    out['pendencias'] += [c['texto'] for c in out['cantos']]
    return out


def trecho_do_projeto(project, i, estacas=None, dimensionar=True, emenda=None):
    """Detalhamento do trecho i do projeto (dimensionamento, extremos, prolongamentos e, em
    estacas, as estações de `estacas_projeto`). Único caminho usado por `detalhar_projeto`, pelo
    DXF, pelo 3D e pelo quantitativo. Em estacas, se o espaçamento real passou do nominal (estacas
    tiradas por não caberem, D-57) o bloco é dimensionado com o real (conservador)."""
    from estructo.fundacoes.cortinas.motor import geometria3d as G
    seg = project['segments'][i]
    info = (estacas if estacas is not None else estacas_projeto(project))[i]
    seg_d = segmento_com_espacamento_real(seg, info)
    cs = G.cantos(project)
    nv = len(project['alignment']['vertices'])
    dim = D.dimensionar_trecho(seg_d, emenda_fuste=emenda) if dimensionar else None
    ext = tuple('canto' if cs[k % nv]['tipo'] != 'ponta' else 'ponta' for k in (i, i + 1))
    return detalhar_trecho(seg_d, P.comprimento_trecho(project, i), ext, nome=seg['name'],
                           dimensionamento=dim, emenda=emenda,
                           prolongamentos=prolongamentos_trecho(project, i), estacas=info)


# ============================================================================= estacas no projeto
def _estacas_isolado(segment, L):
    """Estacas de um trecho sem projeto (sem esquadrias de canto): `estacas_do_trecho`."""
    est = EST.dados_estacas(segment)
    return dict(res=EST.estacas_do_trecho(est, L), lo=0., hi=L, avisos=[])


def segmento_com_espacamento_real(seg, info):
    """Cópia do trecho com o espaçamento de cada linha = o real de `estacas_projeto` quando passou
    do nominal (estacas tiradas por não caberem, `acima_nominal`); o próprio trecho se nada mudou.
    O bloco usa M = q·s²/8 e V = 0,625·q·s com o s do modelo (D-57)."""
    if not info:
        return seg
    est = EST.dados_estacas(seg)
    novo = {}
    for chave, k, s0 in (('spacing_front', 'frente', est['s_front']),
                         ('spacing_back', 'tardoz', est['s_back'])):
        r = info['res'][k]
        if r['acima_nominal'] and r['s_real'] > s0 + _TOL:
            novo[chave] = r['s_real']
    if not novo:
        return seg
    import copy
    seg2 = copy.deepcopy(seg)
    seg2['foundation']['piles'].update(novo)
    return seg2


def segmento_do_projeto(project, i, estacas=None):
    """Trecho i com o espaçamento REAL das estacas (`segmento_com_espacamento_real`) — o que as
    verificações oficiais (Resultados, memória, quantitativo, detalhamento) devem usar; o próprio
    trecho se não é em estacas ou o real não passou do nominal (D-57 item 7)."""
    info = (estacas if estacas is not None else estacas_projeto(project))[i]
    return segmento_com_espacamento_real(project['segments'][i], info)


def _extensao(project, i, w):
    """Avanço (m) da face à distância w da linha de referência (positiva para o aterro) além da
    referência no vértice inicial e no final do trecho i, pela meia-esquadria (D-22; mesma conta
    de `prolongamentos_trecho`, SEM limitar a zero: negativo = a face é mais curta)."""
    from estructo.fundacoes.cortinas.motor import geometria3d as G
    seg = project['segments'][i]
    nv = len(project['alignment']['vertices'])
    dx, dy, _ = G.direcao(project, i)
    n = G.normal_aterro((dx, dy), seg['fill_side'])
    out = []
    for k, sinal in ((i % nv, +1.), ((i + 1) % nv, -1.)):
        m = G.plano_canto(project, k)
        if m is None:
            out.append(0.)
            continue
        r = (n[0] * m[0] + n[1] * m[1]) / (dx * m[0] + dy * m[1])
        out.append(sinal * w * r)
    return tuple(out)


# espaçamento mínimo entre estacas de trechos vizinhos no canto (item 6.3b, D-57): 2,5·Ø desde a
# decisão do engenheiro de 2026-10-28 03:25Z (D-148, "mantenha apenas 2,5Ø"; era 3Ø da D-53)
FATOR_ESPACAMENTO_CANTO = EST.E_MIN_FATOR


def estacas_projeto(project):
    """Estacas de todos os trechos em estacas, cada linha ENTRE as esquadrias do canto (D-22) e
    compatibilizadas com os vizinhos (item 6.3b, D-57). Lista (um item por trecho; None se o
    trecho não é em estacas): {est, L, res (`estacas.estacas_do_trecho`), lo, hi (m; extensão do
    bloco comum a todas as larguras, a partir do vértice inicial), b0, b1 (borda extra no canto),
    avisos}.
    1. Cada linha x (w = x − x_ref da linha de referência) vai de t = −e0(w) a t = L + e1(w), com
       e0/e1 a `_extensao`; a primeira/última estaca ficam a `borda` (padrão máx(Ø; Ø/2 + 0,15))
       desses extremos, medida na própria linha — não na referência.
    2. Em cada canto entre dois trechos em estacas, a menor distância em planta entre estacas de
       um e do outro deve ser ≥ mín(2,5·Ø; menores espaçamentos nominais das linhas) (o espaçamento
       mínimo entre estacas, 2,5·Ø desde a D-148 — era 3Ø, D-53); senão a borda nesse canto cresce de 5 em 5 cm, nos dois
       trechos, até cumprir (limite 3 m: então aviso)."""
    from estructo.fundacoes.cortinas.motor import geometria3d as G
    segs = project['segments']
    m = len(segs)
    al = project['alignment']
    info = [None] * m
    for i, s in enumerate(segs):
        if not _piles(s):
            continue
        try:
            est = EST.dados_estacas(s)
        except ValueError:
            continue
        xr = G.linha_referencia(s)
        L = P.comprimento_trecho(project, i)
        e_bloco = [_extensao(project, i, w) for w in (-xr, s['section']['B'] - xr)]
        info[i] = dict(est=est, L=L, xr=xr, b0=0., b1=0.,
                       ext=dict(frente=_extensao(project, i, est['x_front'] - xr),
                                tardoz=_extensao(project, i, est['x_back'] - xr)),
                       lo=max(-e[0] for e in e_bloco), hi=L + min(e[1] for e in e_bloco),
                       avisos=[])

    def montar(i):
        d = info[i]
        bm = EST.borda_minima_estaca(d['est']['diametro'])
        d['res'] = EST.estacas_do_trecho(d['est'], d['L'], d['ext'], max(bm, d['b0']),
                                         max(bm, d['b1']))

    def planta(i, ts_linhas):
        d = info[i]
        (x0, y0), _ = P.extremidades_trecho(project, i)
        dx, dy, _L = G.direcao(project, i)
        n = G.normal_aterro((dx, dy), segs[i]['fill_side'])
        pts = []
        for lin, x in (('frente', d['est']['x_front']), ('tardoz', d['est']['x_back'])):
            w = x - d['xr']
            pts += [(x0 + t * dx + w * n[0], y0 + t * dy + w * n[1]) for t in ts_linhas[lin]]
        return pts

    def dist(i, j):
        pi = planta(i, {k: info[i]['res'][k]['ts'] for k in ('frente', 'tardoz')})
        pj = planta(j, {k: info[j]['res'][k]['ts'] for k in ('frente', 'tardoz')})
        return min(math.hypot(a[0] - b[0], a[1] - b[1]) for a in pi for b in pj)

    def limite(i, j):
        Di = max(info[i]['est']['diametro'], info[j]['est']['diametro'])
        return min(FATOR_ESPACAMENTO_CANTO * Di,
                   *(info[k]['est'][c] for k in (i, j) for c in ('s_front', 's_back')))

    pares = [(i, (i + 1) % m) for i in range(m) if al['closed'] or i + 1 < m]
    pares = [(i, j) for i, j in pares if i != j and info[i] and info[j]]
    for i in range(m):
        if info[i]:
            montar(i)
    for _ in range(80):
        mudou = False
        for i, j in pares:
            if max(info[i]['b1'], info[j]['b0']) < 3. and dist(i, j) < limite(i, j) - 1e-6:
                for k, ch in ((i, 'b1'), (j, 'b0')):
                    bm = EST.borda_minima_estaca(info[k]['est']['diametro'])
                    info[k][ch] = max(bm, info[k][ch]) + .05
                    montar(k)
                mudou = True
        if not mudou:
            break
    for i, j in pares:
        dm = dist(i, j)
        if dm < limite(i, j) - 1e-6:
            txt = (f"Canto entre {segs[i]['name']} e {segs[j]['name']}: estacas a {_br(dm, 2)} m "
                   f"uma da outra (< {_br(limite(i, j), 2)} m) mesmo afastadas da esquadria - "
                   'rever o espaçamento ou a posição das linhas (D-57).')
            info[i]['avisos'].append(txt)
            info[j]['avisos'].append(txt)
    for i in range(m):
        if info[i]:
            for k, rot in (('frente', 'da frente'), ('tardoz', 'do tardoz')):
                r = info[i]['res'][k]
                if r['acima_nominal']:
                    info[i]['avisos'].append(
                        f"Linha {rot}: espaçamento real {_br(r['s_real'], 2)} m > nominal (estacas "
                        'tiradas por não caberem); bloco dimensionado com o real (D-57).')
    return info


def consolidar(trechos, perda=0.):
    todas = [p for t in trechos for p in t['posicoes']]
    resumo = resumo_bitolas(todas, perda)
    return dict(trechos=trechos, resumo=resumo, massa=sum(r['massa'] for r in resumo),
                comprimento_total=sum(r['comprimento'] for r in resumo), perda=perda,
                avisos=[f"{t['trecho']}: {a}" for t in trechos for a in t['avisos']],
                pendencias=[f"{t['trecho']}: {a}" for t in trechos for a in t['pendencias']])


def prolongamentos_trecho(project, i):
    """(p0, p1): quanto a face MAIS LONGA do trecho i passa da linha de referência no vértice
    inicial e no final (D-41). No plano bissetor m do canto, a face à distância w da referência
    (positiva para o aterro) termina em t1(w) = L - w·(n·m)/(d·m) e começa em t0(w) = -w·(n·m)/
    (d·m) (geometria3d, D-22); o prolongamento é o máximo dessa extensão para as faces da base
    (w = -x_ref e w = B - x_ref), nunca negativo. 0 na ponta (corte reto)."""
    from estructo.fundacoes.cortinas.motor import geometria3d as G
    seg = project['segments'][i]
    nv = len(project['alignment']['vertices'])
    dx, dy, _ = G.direcao(project, i)
    n = G.normal_aterro((dx, dy), seg['fill_side'])
    xr = G.linha_referencia(seg)
    ws = (-xr, seg['section']['B'] - xr)
    out = []
    for k, sinal in ((i % nv, +1.), ((i + 1) % nv, -1.)):
        m = G.plano_canto(project, k)
        if m is None:
            out.append(0.)
            continue
        r = (n[0] * m[0] + n[1] * m[1]) / (dx * m[0] + dy * m[1])
        out.append(max(0., max(sinal * w * r for w in ws)))
    return tuple(out)


def pendencias_cantos(project):
    """Uma pendência por canto em meia-esquadria: o aço da região do canto e do concreto de
    ligação (D-22) NÃO é quantificado (D-41). Cada item: {vertice, trechos, volume_ligacao (m³,
    estimativa do concreto de ligação, `geometria3d.ligacoes_canto`), texto}. O 5.4 deve
    carregar estas pendências para o quantitativo."""
    from estructo.fundacoes.cortinas.motor import geometria3d as G
    nomes = [s['name'] for s in project['segments']]
    out = []
    for c in G.cantos(project):
        if c['tipo'] != 'meia-esquadria':
            continue
        vol = sum(q['volume'] for q in G.ligacoes_canto(project, c['vertice']))
        ia, ib = c['trechos']
        texto = (f"V{c['vertice']} (canto entre {nomes[ia]} e {nomes[ib]}): aço da região do "
                 'canto/ligação (D-22) não quantificado'
                 + (f"; concreto de ligação ~{_br(vol, 3)} m³" if vol > 0 else '')
                 + ' - detalhar à parte (D-41).')
        out.append(dict(vertice=c['vertice'], trechos=(ia, ib), volume_ligacao=vol, texto=texto))
    return out
