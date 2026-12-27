"""Orquestra o dimensionamento por combinação de cálculo e a análise da placa sobre molas.

Modelos (escolha do usuário, `rigid_contact`, ou automática pela classificação com
`contact_auto`, resolver_modelo):
- rígido: contato afim unilateral (contact.py); seções de referência CEB-70 na isolada e cortes
  em toda a largura e, na associada, faixas sob os pilares que definem a taxa da malha
  transversal única;
- placa: placa de Kirchhoff sobre molas de Winkler só de compressão (plate.py), com kv calibrado
  pelo recalque do meio estratificado ou informado; flexão por Wood–Armer.
As verificações locais (cortante e punção) usam o campo de pressões do modelo escolhido.
"""
from dataclasses import replace
from math import sqrt, ceil, floor
import numpy as np

from . import design as dz
from . import detalhamento as dt
from . import plate as pl
from . import rules
from . import forma as fm
from .geometry import contains
from .settlement import kv_calibrated
from .design import ATENDE, NAO_ATENDE, NAO_VERIFICADO, NAO_APLICAVEL, check

ITEM_BUSCA = 'Punção: busca do perímetro crítico a ≤ 2d (complementar EC2/fib)'
ITEM_SUPERIOR = 'Armadura superior (tração no topo)'
ITENS_ESTRUTURAIS = ('Flexão e armaduras', ITEM_SUPERIOR, 'Cortante (uma direção)', 'Punção: contorno C',
                     'Punção: contorno C′', ITEM_BUSCA, 'Punção conjunta (pilares próximos)', 'Bielas e tirantes',
                     'Pressão de contato do pilar', 'Ancoragem das armaduras', 'Arranque dos pilares',
                     'Fendilhamento (Ø ≥ 25 mm)')


def cm2(v):
    return None if v is None else v*1e4


def fmt(v, casas=2):
    return '—' if v is None else f'{v:.{casas}f}'


def cargas_no_topo(project, case_id, pilares):
    """N, Mx, My de cada pilar no topo da sapata (z = h) e no centroide da seção:
    M' = M + r×F com r = (xr − xc, yr − yc, z − h), F = (Hx, Hy, −N)."""
    h = project['footing']['h']
    acoes = {a['column']: a for a in project['actions'] if a['case'] == case_id}
    out = []
    for p in pilares:
        a = acoes[p.id]
        dz_ = a['z']-h
        rx = (p.x if p.xr is None else p.xr)-p.x
        ry = (p.y if p.yr is None else p.yr)-p.y
        out.append(dz.CargaPilar(p, a['N'], a['Mx']-ry*a['N']-dz_*a['Hy'], a['My']+rx*a['N']+dz_*a['Hx']))
    return out


# ---------------------------------------------------------------- placa


def kv_nos(project, malha, coords):
    """kv (kN/m³) em cada nó e a descrição da origem; None e o motivo se faltam dados."""
    pl_ = project['plate']
    f = project['footing']
    if pl_['kv_mode'] == 'Informado':
        if pl_['kv'] <= 0 or not pl_['kv_source'].strip():
            return None, 'Informe kv > 0 e a sua procedência (ensaio, correlação ou laudo).'
        return np.full(len(coords), pl_['kv']), f"kv informado = {pl_['kv']:.0f} kN/m³ ({pl_['kv_source']})"
    s = project.get('settlement')
    if not s:
        return None, 'Molas calibradas exigem o perfil do solo (página Solo e sondagem).'
    s = dict(s, depth=f['depth'])
    try:
        kv = kv_calibrated(s, f['B'], f['L'], coords)
    except ValueError as exc:
        return None, str(exc)
    return kv, (f'kv calibrado pelo recalque do meio estratificado (Steinbrenner): {kv.min():.0f} a '
                f'{kv.max():.0f} kN/m³, média {kv.mean():.0f} kN/m³')


def gama_alivio(project):
    """(γ, origem) do alívio de escavação no recalque (0.7.26, revisão do caso S1): o γ do solo
    escavado informado no perfil; informado 0, o γ do solo de apoio (página Solo e sondagem), porque o
    reaterro já entra em N e sem o alívio o peso do solo conta duas vezes; 0 só com a justificativa
    (settlement.relief_zero_reason) ou sem γ do solo informado."""
    s, b = project.get('settlement') or {}, project.get('bearing')
    g = float(s.get('relief_unit_weight') or 0.)
    if g > 0:
        return g, 'γ do solo escavado informado no perfil de recalques'
    motivo = (s.get('relief_zero_reason') or '').strip()
    if motivo:
        return 0., f'sem alívio, por justificativa do projeto: {motivo}'
    if b and b.get('gamma'):
        return float(b['gamma']), 'γ do solo de apoio (página Solo e sondagem), padrão quando o perfil traz γ = 0'
    return 0., 'sem alívio: γ do solo não informado'


def alivio_escavacao(project):
    """γ·Df (kPa) do alívio de escavação para o recalque (o mesmo do modelo rígido: gama_alivio ×
    footing.depth); 0 sem perfil ou sem Df."""
    s, f = project.get('settlement'), project['footing']
    if not s or f.get('depth') is None:
        return 0.
    return gama_alivio(project)[0]*float(f['depth'])


def analisar_placa(project, case_id, force_own, kv_cache, alivio=False):
    """Resolve a placa para a combinação. Devolve dict com o resultado e o campo, ou erro.
    alivio=True (só para o recalque, ELS, combinação característica; auditoria G5): aplica o
    alívio de escavação γ·Df como carga uniforme para cima em cada nó (γ·Df·A_trib), coerente
    com o modelo rígido, q_líq = q − γ·Df. O ELU estrutural e as pressões de contato usam
    sempre alivio=False (cargas brutas)."""
    f, mat = project['footing'], project.get('materials')
    if not mat:
        return dict(erro='O modelo de placa exige os materiais (fck e αE) para a rigidez.')
    malha = pl.malha_para(f['B'], f['L'], project['plate']['elements'])
    coords = malha.coordenadas()
    if 'kv' not in kv_cache:
        kv_cache['kv'] = kv_nos(project, malha, coords)
    kv, origem = kv_cache['kv']
    if kv is None:
        return dict(erro=origem)
    cargas = [dz.pilar_de(col) for col in project['columns']]
    forcas = np.zeros(malha.nos)
    for c in cargas_no_topo(project, case_id, cargas):
        forcas += pl.cargas_nodais(malha, [pl.CargaPilar(c.pilar.x, c.pilar.y, c.pilar.bx, c.pilar.by,
                                                          c.N, c.Mx, c.My)])
    from .analysis import peso_proprio, forma_do_projeto
    g = peso_proprio(project, force_own)
    forcas += dz._peso(g).nos(coords, malha.areas())
    q_alivio = alivio_escavacao(project) if alivio else 0.
    if q_alivio > 0:
        forcas -= dz._peso(q_alivio).nos(coords, malha.areas())
    E = rules.ecs(mat['fck'], mat['alpha_e'])*1000*project['plate']['stiffness_factor']
    h = f['h']
    if fm.trapezoidal(f):       # espessura no centro de cada elemento
        h = forma_do_projeto(project).espessura(*malha.centros_elementos())
    try:
        r = pl.resolver(malha, kv, forcas, E, h, rules.NU_CONCRETO,
                        fatoracoes=kv_cache.setdefault('fatoracoes', {}))
    except ValueError as exc:
        return dict(erro=str(exc))
    campo = dz.CampoPlaca(r.coords, r.pressao, malha.a, malha.b, f['B'], f['L'], g)
    return dict(resultado=r, campo=campo, origem=origem, E=E, g=dz._peso(g).g, alivio=q_alivio)


def analisar_placa_recalque(project, case_id, force_own, kv_cache):
    """Placa para o recalque (ELS): com o alívio de escavação γ·Df (G5)."""
    return analisar_placa(project, case_id, force_own, kv_cache, alivio=True)


def resumo_placa(rp):
    r = rp['resultado']
    m = r.malha
    ix, iy, sx, sy = pl.wood_armer(r.mx, r.my, r.mxy)
    return dict(nx=m.nx, ny=m.ny, B=m.largura, L=m.comprimento, kv_origem=rp['origem'],
                E=rp['E'], iteracoes=r.iteracoes, convergiu=r.convergiu, w=(r.w*1000).round(4).tolist(),
                pressao=r.pressao.round(3).tolist(), contato=r.contato.tolist(),
                kv=r.kv.round(1).tolist(), mx=r.mx.round(3).tolist(), my=r.my.round(3).tolist(),
                mxy=r.mxy.round(3).tolist(), wa_inf_x=ix.round(3).tolist(),
                wa_inf_y=iy.round(3).tolist(), wa_sup_x=sx.round(3).tolist(),
                wa_sup_y=sy.round(3).tolist(), area_contato=float((m.areas()*r.contato).sum()),
                reacao=r.reacao_total, carga=r.carga_total)


def classificar_isolada(B, L, pilar, h):
    """Rígida/flexível da sapata isolada (22.6.1) pelo maior balanço real, da face do pilar à
    borda, em cada direção: rígida se h ≥ (2/3)·c_máx nas duas. No pilar centrado c = (a − ap)/2
    e o critério é o da NBR, h ≥ (a − ap)/3; com o pilar fora do centro (divisa, excêntrico) o
    maior balanço governa (Bastos; Campos: c ≤ 1,5h)."""
    x0, x1, y0, y1 = pilar.caixa
    cx = max(B/2-x1, x0+B/2, 0.)
    cy = max(L/2-y1, y0+L/2, 0.)
    hx, hy = 2*cx/3, 2*cy/3
    h_min = max(hx, hy)
    rigida = h >= h_min-1e-12
    return dict(c_x=cx, c_y=cy, h_min_x=hx, h_min_y=hy, h_min=h_min, rigida=rigida,
                classificacao='Rígida' if rigida else 'Flexível')


def classificar(project):
    """Classificação rígida/flexível (22.6.1) da sapata do projeto: isolada ou associada."""
    f = project['footing']
    pilares = [dz.pilar_de(c) for c in project['columns']]
    if len(pilares) == 1:
        return classificar_isolada(f['B'], f['L'], pilares[0], f['h'])
    return classificar_associada(f['B'], f['L'], pilares, f['h'])


def resolver_modelo(project):
    """Com contact_auto, escolhe o modelo pela classificação: sapata rígida no contato rígido,
    flexível na placa sobre molas. Sem dados para as molas (kv), fica no rígido e diz o motivo.
    A viga alavanca mantém a escolha manual. Altera o próprio projeto e devolve o motivo
    (None sem contact_auto)."""
    if not project.get('contact_auto') or project.get('lever'):
        return None
    cl = classificar(project)
    if cl['rigida']:
        project['rigid_contact'] = True
        return 'Sapata rígida: base rígida (contato afim).'
    centro = np.zeros((1, 2))
    kv, motivo = kv_nos(project, None, centro)
    if kv is None:
        project['rigid_contact'] = True
        return 'Sapata flexível, mas sem molas para a placa: base rígida. ' + motivo
    project['rigid_contact'] = False
    return 'Sapata flexível: placa sobre molas.'


def classificar_associada(B, L, pilares, h):
    """Rígida/flexível da associada pelo critério da isolada (22.6.1) aplicado ao maior balanço:
    na direção dos pilares, só os balanços externos (da face do pilar extremo à borda; entre
    pilares há vão, não balanço); na transversal, os dois lados de cada pilar (Bastos, 2019,
    Exemplo 9: c = 162,5 cm, h ≥ 2c/3)."""
    longo = 0 if np.ptp([p.x for p in pilares]) >= np.ptp([p.y for p in pilares]) else 1
    caixas = [p.caixa for p in pilares]
    lim = ((-B/2, B/2), (-L/2, L/2))
    c = [0., 0.]
    a0, a1 = lim[longo]
    c[longo] = max(min(k[2*longo] for k in caixas)-a0, a1-max(k[2*longo+1] for k in caixas), 0.)
    t = 1-longo
    b0, b1 = lim[t]
    c[t] = max(max(k[2*t]-b0, b1-k[2*t+1]) for k in caixas)
    c[t] = max(c[t], 0.)
    h_min = 2*max(c)/3
    rigida = h >= h_min-1e-12
    return dict(c_x=c[0], c_y=c[1], h_min_x=2*c[0]/3, h_min_y=2*c[1]/3, h_min=h_min, rigida=rigida,
                classificacao='Rígida' if rigida else 'Flexível')


def classificar_rigidez(project, kv_medio):
    """Rigidez relativa da associada (ACI 336.2R): vão entre pilares adjacentes ≤ 1,75/λ."""
    f, mat = project['footing'], project.get('materials')
    pts = [(c['x'], c['y']) for c in project['columns']]
    if len(pts) < 2 or not mat or kv_medio is None:
        return None
    E = rules.ecs(mat['fck'], mat['alpha_e'])*1000*project['plate']['stiffness_factor']
    eixo = 0 if np.ptp([p[0] for p in pts]) >= np.ptp([p[1] for p in pts]) else 1
    h_eq = f['h']
    if fm.trapezoidal(f):     # inércia da seção transversal real no meio do vão entre pilares
        forma = fm.forma_de(f, [dz.pilar_de(c) for c in project['columns']])
        h_eq = forma.espessura_equivalente(eixo, float(np.mean([p[eixo] for p in pts])))
    lam = (3*kv_medio/(E*h_eq**3))**.25
    coords = sorted(p[eixo] for p in pts)
    vao = max(b-a for a, b in zip(coords, coords[1:]))
    return dict(lambda_=lam, vao=vao, limite=1.75/lam, rigida=vao <= 1.75/lam, eixo='xy'[eixo], h_eq=h_eq)


# ---------------------------------------------------------------- dimensionamento


def _fora_do_dominio(motivo):
    return [check(n, NAO_VERIFICADO, motivo) for n in ITENS_ESTRUTURAIS]


def _flexao_s1(f, forma, trap, campo, mat, eixo, caixa, B, L, h, d_camada, c_min=0.):
    """(a, M, c, s, d, texto) da flexão embaixo na S1 do CEB-70 (0,15 do pilar para dentro da face), com as escolhas do TQS da
    `footing` (D-2366, D-2499, D-3688, D-3689); `caixa` do pilar (x0, x1, y0, y1): o da isolada ou a envolvente dos da associada (D-3863),
    que só olha os lados com balanço ≥ `c_min`."""
    x0, x1, y0, y1 = caixa
    balancos = ((B/2-x1, x0+B/2), (L/2-y1, y0+L/2))
    larg = (L, B)
    dim = (x1-x0, y1-y0)[eixo]
    centro = ((x0+x1)/2, (y0+y1)/2)[eixo]
    Ms = []
    for lado, cbal in zip((1, -1), balancos[eixo]):
        # Estructo (sapata de divisa sem alavanca, 20/11/2026): face do pilar rente à borda não tem balanço, e
        # a seção S1 do CEB-70 só existe do lado em que há balanço (c > 0)
        if cbal < c_min or cbal <= 1e-6 and max(balancos[eixo]) > 1e-6:
            continue
        # D-2366 (critério de projeto do TQS, DIMSAP.LST): `s1_recuo` recua a S1 para dentro do pilar (o
        # colar da sapata); 0 = a S1 do CEB-70 a 0,15·ap da face
        s = centro+lado*(dim/2-.15*dim-float(f.get('s1_recuo') or 0.))
        # CEB-70: só a reação do solo entre S1 e a borda (a carga do pilar não entra)
        M_s1 = dz.esforcos_corte(campo, [], eixo, s, lado, B, L)[1]
        if f.get('flexao_pressao_bruta'):    # D-2366: TQS não desconta o peso próprio da pressão
            M_s1 += dz.momento_do_peso(campo, eixo, s, lado, B, L)
        Ms.append((M_s1*float(f.get('gama_n') or 1.), cbal, s))    # D-2366: γn do TQS (GamaN do DIMSAP.LST)
    M, cbal, s = max(Ms, key=lambda t: t[0])
    d_ef = min(d_camada, 1.5*cbal)
    # D-2499 (critério de projeto do TQS, DIMSAP.LST): a área sai do momento em tf·m × 10 kN; M listado não muda
    M_as = max(M, 0.)*(10./9.80665 if f.get('momento_10kn_tf') else 1.)
    real = forma.perfil(eixo, s) if trap else (np.array([0., larg[eixo]]), np.array([h, h]))
    if trap:    # zona comprimida na seção real (plataforma e rampas); As,mín pela área real
        secao = _perfil_da_plataforma_y(forma) if eixo == 1 and f.get('plataforma_y_nas_duas') else real
        a = dz.armadura_flexao_secao(M_as, *secao, d_ef, mat)
        extra = (f'; compressão na seção real (largura média comprimida {a["b_c"]:.3f} m; '
                 f'plataforma {forma.plataforma[1-eixo]:.3f} m)' if a['b_c'] else '')
    else:
        a = dz.armadura_flexao(M_as, larg[eixo], d_ef, h, mat)
        extra = ''
    if f.get('minima_md_min_fck'):
        # D-3688 (DIMSAP.LST do TQS): mínima = a As do Md,mín da seção, com piso de 0,15 % da área real
        Mmin = dz.momento_minimo_da_secao(*(secao if trap else real), float(f['minima_md_min_fck']))
        a0_ = (dz.armadura_flexao_secao(Mmin, *secao, d_ef, mat) if trap else
               dz.armadura_flexao(Mmin, larg[eixo], d_ef, h, mat))
        a['As_min'] = max(a0_['As'] or 0., rules.RHO_MIN_ABSOLUTO*float(np.trapezoid(real[1], real[0])))
        extra += f'; Md,mín = {Mmin:.2f} kN·m e 0,15 % da seção (17.3.5.2.1; D-3688)'
    a['Md'] = max(M, 0.)
    if (f.get('gama_n') or 1.) != 1.:
        extra += f'; M com γn = {float(f["gama_n"]):.2f} (D-2366)'
    if f.get('momento_10kn_tf'):
        extra += '; As pelo momento a 10 kN/tf (D-2499)'
    return a, M, cbal, s, d_ef, extra


def dimensionar(project, case_id, campo, modelo, resumo=None):
    """Verificações estruturais de uma combinação de cálculo. modelo: 'rígido' ou 'placa'
    (resumo = resumo_placa). Devolve (checks, detalhe)."""
    f = project['footing']
    B, L, h, cover = f['B'], f['L'], f['h'], f['cover']
    if not project.get('materials'):
        return _fora_do_dominio('Informe os materiais (página Armadura).'), None
    mat = dz.Materiais.de(project['materials'])
    # bitola escolhida pelo usuário em cada malha (página Detalhamento); sem escolha, a do projeto.
    # A altura útil usa a maior bitola da malha inferior (a favor da segurança).
    escolha = arranjos_escolhidos(project)
    phi_proj = mat.phi
    phi_inf = [escolha[k] for k in ('inferior_x', 'inferior_y') if k in escolha]
    if phi_inf and max(phi_inf) > mat.phi:
        mat = replace(mat, phi=max(phi_inf))

    def phi_de(face, eixo):
        return escolha.get(f"{face}_{'xy'[eixo]}", phi_proj)

    def fixo_de(face, eixo):
        return f"{face}_{'xy'[eixo]}" in escolha
    d = dz.altura_util(h, cover, mat.phi)
    if d <= .05:
        return _fora_do_dominio('Altura útil insuficiente para o cobrimento e o Ø informados.'), None
    pilares = [dz.pilar_de(c) for c in project['columns']]
    forma = fm.forma_de(f, pilares)
    trap = fm.trapezoidal(f)
    inclinada = forma.trapezoidal      # h0 < h: faces de fato inclinadas
    h0 = fm.altura_borda(f)       # altura na borda: espaçamento máximo e perna dos ganchos
    cargas = cargas_no_topo(project, case_id, pilares)
    isolada = len(pilares) == 1
    transv = bool(project['materials'].get('transverse_reinforcement'))
    phi_t = project['materials'].get('stirrup_diameter')
    det = dict(d=d, modelo=modelo, isolada=isolada, secoes=[], cortes=[], puncao=[], faixas=[],
               bielas=[], contato=[], ancoragem=[], arranque=[], grupos=[], armadura_puncao=[], estribos=[],
               armadura_transversal=transv,
               equivalentes=[dict(pilar=p.id, forma=p.forma, x=p.x, y=p.y, bx=p.bx, by=p.by, area=p.area)
                             for p in pilares if p.equivalente])
    checks = []
    if det['equivalentes']:
        checks.append(check('Pilares girados ou poligonais', ATENDE,
                            '; '.join(f"{e['pilar']} ({e['forma'].lower()}): retângulo equivalente {e['bx']:.3f} × {e['by']:.3f} m "
                                      f"no centroide ({e['x']:.3f}; {e['y']:.3f}) m, área {e['area']:.4f} m²"
                                      for e in det['equivalentes'])
                            + '. Esforços transportados ao centroide; punção pelo contorno real.',
                            rules.FONTES['pilar_equivalente']))
    rigida = None
    dl = (dz.altura_util_camada(h, cover, mat.phi, 0, mat.externa), dz.altura_util_camada(h, cover, mat.phi, 1, mat.externa))
    det['d_camadas'] = dict(x=dl[0], y=dl[1])
    if isolada:
        p = pilares[0]
        cl = classificar_isolada(B, L, p, h)
        rigida = cl['rigida']
        det['classificacao'] = cl['classificacao']
        det['classificacao_balancos'] = cl
        det['classificacao_texto'] = (f"maior balanço da face do pilar à borda: c_x = {cl['c_x']:.3f} m, "
                                      f"c_y = {cl['c_y']:.3f} m; h = {h:.3f} m ≥? (2/3)·c_máx = {cl['h_min']:.3f} m")
    else:
        det['classificacao'] = 'Associada'

    if trap:
        checks.append(_geometria_trapezoidal(det, forma))
    det['forma'] = dict(tipo=f['shape'], h=h, h0=h0, volume=forma.volume,
                        plataforma=[forma.px0, forma.px1, forma.py0, forma.py1])

    # ---------------- flexão
    arm = {}     # (face, eixo) → arranjo; eixo 0: barras em x
    flex_ok, flex_motivos, flex_nv = True, [], []
    larg = (L, B)
    sup_txt = []      # malha superior: por que existe (ou não)
    sup_falha = False  # trapezoidal: tração no topo fora da plataforma acima do concreto simples
    if modelo == 'placa':
        r = resumo
        xs = np.array(_coords(r))
        dentro = np.zeros(len(xs), dtype=bool)
        for p in pilares:
            poly = p.poligono
            dentro |= np.array([contains((float(x), float(y)), poly) and
                                min(dz.distance_segment((x, y), u, v) for u, v in dz.edges(poly)) > 1e-9
                                for x, y in xs])
        for face, chaves in (('inferior', ('wa_inf_x', 'wa_inf_y')), ('superior', ('wa_sup_x', 'wa_sup_y'))):
            for eixo, chave in enumerate(chaves):
                m = np.array(r[chave])
                fora = ~dentro if (~dentro).any() else np.ones(len(m), dtype=bool)
                if face == 'superior' and float(m[fora].max()) <= M_TOL:
                    sup_txt.append(f"em {'xy'[eixo]}: Wood–Armer superior ≤ {M_TOL:g} kN·m/m fora dos pilares (sem tração no topo)")
                    continue
                ofs = mat.ofs(eixo)      # d da camada (E8)
                if inclinada and face == 'superior':
                    # topo plano só na plataforma: momento de cada corte integrado na largura toda e
                    # dimensionado na seção real, com as barras no topo da plataforma
                    nx1, ny1 = r['nx']+1, r['ny']+1
                    gx = np.linspace(-r['B']/2, r['B']/2, nx1)
                    gy = np.linspace(-r['L']/2, r['L']/2, ny1)
                    mm_ = m.reshape(ny1, nx1)
                    if eixo == 0:
                        tot = [float(np.trapezoid(mm_[:, i], gy)) for i in range(nx1)]
                        cortes_ = gx
                    else:
                        tot = [float(np.trapezoid(mm_[j, :], gx)) for j in range(ny1)]
                        cortes_ = gy
                    Ms_ = [(-v, float(s)) for v, s in zip(tot, cortes_) if v > M_TOL]
                    plat_t = (forma.py0, forma.py1) if eixo == 0 else (forma.px0, forma.px1)
                    a, Md, s_, nota, sp = _corte_trapezoidal(forma, eixo, 'superior', Ms_, cover, mat, dl[eixo], plat_t)
                    if sp is not None:
                        sup_txt.append(_texto_simples(eixo, sp))
                        if sp['razao'] > 1+1e-9:
                            sup_falha = True
                            flex_ok = False
                            flex_motivos.append(f"superior em {'xy'[eixo]}: tração no concreto simples fora da plataforma "
                                                f"{sp['sigma']/1000:.3f} MPa > {sp['limite']/1000:.3f} MPa no corte "
                                                f"{sp['s']:.3f} m (amplie a folga da plataforma ou aumente h0)")
                    if a is None:
                        continue
                    sup_txt.append(f"em {'xy'[eixo]}: Wood–Armer superior integrado no corte {'xy'[eixo]} = {s_:.3f} m: "
                                   f"{-Md:.2f} kN·m na largura toda (tração no topo)")
                    _registrar(det, arm, face, eixo, a, plat_t[1]-plat_t[0], h, cover, mat, B, L,
                               f'Placa (Wood–Armer superior integrado na largura), corte {"xy"[eixo]} = {s_:.3f} m; '
                               f'M = {-Md:.2f} kN·m; {nota}', phi=phi_de(face, eixo), fixo=fixo_de(face, eixo))
                    arm[(face, eixo)]['trecho'] = list(plat_t)
                    arm[(face, eixo)]['vao'] = [forma.px0, forma.px1] if eixo == 0 else [forma.py0, forma.py1]
                    continue
                if trap:        # d local: governa o maior As entre os nós
                    t = forma.espessura(xs[:, 0], xs[:, 1])
                    cand = [(dz.armadura_flexao(float(m[k]), 1., float(t[k])-cover-ofs, float(t[k]), mat), k)
                            for k in np.flatnonzero(fora)]
                    a, k = max(cand, key=lambda c: (c[0]['As'] is None, c[0]['As'] or 0.))
                    Md = float(m[k])
                    nota = (f'Placa (Wood–Armer), nó de maior As fora da seção dos pilares ({xs[k, 0]:.3f}; '
                            f'{xs[k, 1]:.3f}) m: {Md:.2f} kN·m/m com d local = {float(t[k])-cover-ofs:.3f} m')
                else:
                    Md = float(m[fora].max())     # kN·m/m
                    a = dz.armadura_flexao(Md, 1., dl[eixo], h, mat)
                    nota = f'Placa (Wood–Armer), máximo fora da seção dos pilares; {Md:.2f} kN·m/m; d = {dl[eixo]:.4f} m'
                if face == 'superior':
                    sup_txt.append(f"em {'xy'[eixo]}: Wood–Armer superior {Md:.2f} kN·m/m (tração no topo)")
                _registrar(det, arm, face, eixo, a, larg[eixo], h0, cover, mat, B, L, nota, por_metro=True,
                           phi=phi_de(face, eixo), fixo=fixo_de(face, eixo))
    elif isolada:
        p, c = pilares[0], cargas[0]
        for eixo in (0, 1):
            a, M, cbal, s, d_ef, extra = _flexao_s1(f, forma, trap, campo, mat, eixo, p.caixa, B, L, h, dl[eixo])
            if not h/2 <= cbal <= 2*h:
                flex_nv.append(f"balanço c = {cbal:.3f} m fora de h/2 ≤ c ≤ 2h (CEB-70) na direção {'xy'[eixo]}"
                               + ('; use o modelo de placa' if cbal > 2*h else '; trata-se de bloco'))
            det['secoes'].append(dict(eixo='xy'[eixo], s=s, M=M, c=cbal, d=d_ef, ref='S1 (CEB-70)'))
            _registrar(det, arm, 'inferior', eixo, a, larg[eixo], h0, cover, mat, B, L,
                       f'S1 em {"xy"[eixo]} = {s:.3f} m; M = {M:.2f} kN·m; d = {d_ef:.4f} m (camada {"externa" if eixo == mat.externa else "interna"})'+extra,
                       phi=phi_de('inferior', eixo), fixo=fixo_de('inferior', eixo))
        # CEB-70: menor armadura ≥ 1/5 da maior
        a0, a1 = arm[('inferior', 0)], arm[('inferior', 1)]
        if a0['req'] is not None and a1['req'] is not None:
            maior = max(a0['req'], a1['req'])
            for eixo in (0, 1):
                ai = arm[('inferior', eixo)]
                if ai['req'] < maior/5:
                    ai['req'] = maior/5
                    ai.update(dz.arranjo(ai['req'], larg[eixo], h0, cover, ai['phi']))
                    ai['nota'] = ai.get('nota', '')+' Elevada a 1/5 da maior (CEB-70).'
        _concentracao_ceb70(arm, B, L, p, h, h0, cover, larg, so_calculo=bool(f.get('ceb70_so_calculo')))
        if rigida:      # o tirante das bielas (22.6.3) pode pedir mais que a flexão
            for eixo in (0, 1):
                ts = [t['T'] for t in _tirantes_isolada(c, campo, B, L, d) if t['eixo'] == 'xy'[eixo]]
                if ts:
                    _armadura_do_tirante(arm[('inferior', eixo)], max(ts), larg[eixo], h0, cover, mat)
        sup_txt.append('modelo de seções CEB-70 da isolada: só momento positivo (tração embaixo)')
        if not rigida:
            checks.append(check('Concentração da flexão junto ao pilar', NAO_VERIFICADO,
                                'Sapata flexível: a tração não é uniforme na largura; use o modelo de placa.',
                                rules.FONTES['flexivel']))
    else:
        xs_c = [p.x for p in pilares]
        ys_c = [p.y for p in pilares]
        longo = 0 if np.ptp(xs_c) >= np.ptp(ys_c) else 1
        # D-3863 (DIMSAP.LST do TQS): embaixo, também a flexão na S1 do pilar único que envolve todos, com a mínima dela
        envolve = {}
        if f.get('associada_envolvente'):
            cx = [p.caixa for p in pilares]
            caixa = (min(c[0] for c in cx), max(c[1] for c in cx), min(c[2] for c in cx), max(c[3] for c in cx))
            for eixo in (0, 1):
                # só os lados com balanço ≥ h/2, o domínio da S1: com menos, o d reduzido a 1,5c não serve ao braço do pilar envolvente
                if max((B, L)[eixo]/2-caixa[2*eixo+1], caixa[2*eixo]+(B, L)[eixo]/2) >= h/2:
                    envolve[eixo] = _flexao_s1(f, forma, trap, campo, mat, eixo, caixa, B, L, h, dl[eixo], h/2)
        # cortes em toda a largura nas duas direções: na longitudinal, momento positivo e negativo;
        # na transversal, o negativo entre linhas de pilares (reação do solo entre eles, tração no
        # topo), que as faixas em balanço sob cada pilar não enxergam (auditoria independente, 0.7.28)
        for eixo_c in (longo, 1-longo):
            lim = (B, L)[eixo_c]/2
            ss = list(np.linspace(-lim, lim, 401)[1:-1])
            vaos = []
            for p in pilares:
                c0, c1 = (p.caixa[0], p.caixa[1]) if eixo_c == 0 else (p.caixa[2], p.caixa[3])
                ss += [c0, c1]
                vaos.append((c0, c1))
            if eixo_c != longo:
                # transversal: só entre as linhas de pilares e fora da seção deles (momento na face).
                # Nos balanços externos a reação do solo só dá tração embaixo; o resíduo do binário
                # H·h (H no topo, atrito na base) não entra nos cortes e não é momento negativo real
                e0, e1 = min(c0 for c0, _ in vaos), max(c1 for _, c1 in vaos)
                ss = [v for v in ss if e0-1e-9 <= v <= e1+1e-9 and not any(c0+1e-9 < v < c1-1e-9 for c0, c1 in vaos)]
                if not ss:
                    continue
            Ms = [(dz.esforcos_corte(campo, cargas, eixo_c, s, 1, B, L)[1], s) for s in ss if -lim < s < lim]
            mpos = max(Ms, key=lambda t: t[0])
            mneg = min(Ms, key=lambda t: t[0])
            plat_t = (forma.py0, forma.py1) if eixo_c == 0 else (forma.px0, forma.px1)    # plataforma na largura do corte
            faces = (('inferior', mpos), ('superior', mneg)) if eixo_c == longo else (('superior', mneg),)
            for face, (M, s) in faces:
                if face == 'superior' and M >= -M_TOL:
                    det['secoes'].append(dict(eixo='xy'[eixo_c], s=s, M=M, ref='corte em toda a largura (superior)'))
                    sup_txt.append(f"em {'xy'[eixo_c]}: menor momento dos cortes {M:.2f} kN·m (sem momento negativo)")
                    continue
                largura_arm, extra = larg[eixo_c], ''
                if inclinada:
                    a, M, s, extra, sp = _corte_trapezoidal(forma, eixo_c, face, Ms, cover, mat, dl[eixo_c], plat_t)
                    if sp is not None:
                        sup_txt.append(_texto_simples(eixo_c, sp))
                        if sp['razao'] > 1+1e-9:
                            sup_falha = True
                            flex_ok = False
                            flex_motivos.append(f"superior em {'xy'[eixo_c]}: tração no concreto simples fora da plataforma "
                                                f"{sp['sigma']/1000:.3f} MPa > {sp['limite']/1000:.3f} MPa no corte "
                                                f"{sp['s']:.3f} m (amplie a folga da plataforma ou aumente h0)")
                    if a is None:
                        continue
                    if face == 'superior':        # barras superiores só no topo plano da plataforma
                        largura_arm = plat_t[1]-plat_t[0]
                else:
                    a = dz.armadura_flexao(abs(M) if (M > 0) == (face == 'inferior') else 0., larg[eixo_c], dl[eixo_c], h, mat)
                    extra = f'd = {dl[eixo_c]:.4f} m'
                if face == 'inferior' and eixo_c in envolve and a['As'] is not None:
                    e_ = envolve[eixo_c]
                    a, texto = _com_envolvente(a, e_[0])
                    extra += f"; {texto}: S1 em {e_[3]:.3f} m, M = {e_[1]:.2f} kN·m, d = {e_[4]:.4f} m{e_[5]} (D-3863)"
                det['secoes'].append(dict(eixo='xy'[eixo_c], s=s, M=M, ref=f'corte em toda a largura ({face})'))
                if face == 'superior':
                    sup_txt.append(f"em {'xy'[eixo_c]}: momento negativo {M:.2f} kN·m em {s:.3f} m (tração no topo"
                                   + (', entre linhas de pilares)' if eixo_c != longo else ')'))
                _registrar(det, arm, face, eixo_c, a, largura_arm, h if face == 'superior' else h0, cover, mat, B, L,
                           f'Corte em {"xy"[eixo_c]} = {s:.3f} m; M = {M:.2f} kN·m (toda a largura); {extra}',
                           phi=phi_de(face, eixo_c), fixo=fixo_de(face, eixo_c))
                if inclinada and face == 'superior':
                    arm[(face, eixo_c)]['trecho'] = list(plat_t)
                    arm[(face, eixo_c)]['vao'] = [forma.px0, forma.px1] if eixo_c == 0 else [forma.py0, forma.py1]
        # direção transversal: faixa sob cada pilar, d/2 além das faces (Bastos, Fig. 1.143)
        trans = 1-longo
        Bt = (B, L)[trans]
        dt_ = dl[trans]
        S_l = (B, L)[longo]
        centros_l = sorted((c.pilar.x, c.pilar.y)[longo] for c in cargas)
        for c in cargas:
            p = c.pilar
            dim_l = (p.bx, p.by)[longo]
            pc = (p.x, p.y)[longo]
            # faixa = pilar + d/2 de cada lado (Bastos, Fig. 1.143), recortada na extremidade da sapata
            # e na meia distância ao pilar vizinho (auditoria EST-03: a faixa não pode contar largura
            # que não existe nem a que pertence ao vizinho)
            f0, f1 = max(pc-(dim_l+d)/2, -S_l/2), min(pc+(dim_l+d)/2, S_l/2)
            viz = [v for v in centros_l if abs(v-pc) > 1e-9]
            esq, dir_ = [v for v in viz if v < pc], [v for v in viz if v > pc]
            if esq:
                f0 = max(f0, (pc+max(esq))/2)
            if dir_:
                f1 = min(f1, (pc+min(dir_))/2)
            largura = f1-f0
            centro_t = (p.x, p.y)[trans]
            meia = (p.bx, p.by)[trans]/2
            et = (c.My/c.N if trans == 0 else -c.Mx/c.N) if c.N > 0 else 0.
            Ms = []
            for lado in (1, -1):
                face = centro_t+lado*meia
                borda = lado*Bt/2
                Ms.append(_balanco_faixa(c.N, centro_t+et, Bt, face, borda))
            M = max(Ms)
            if c.N > 0 and abs(centro_t+et) >= Bt/2-1e-9:
                flex_ok = False
                flex_motivos.append(f'faixa transversal de {p.id}: resultante fora da largura da sapata '
                                    f'(e = {abs(centro_t+et):.2f} m ≥ {Bt/2:.2f} m); aumente a largura')
            if inclinada:    # face do pilar dentro da plataforma: d pleno; compressão no topo plano da faixa
                c0, c1 = f0, f1
                p0, p1 = (forma.px0, forma.px1) if longo == 0 else (forma.py0, forma.py1)
                s_face = centro_t+meia
                a = dz.armadura_flexao_secao(M, *forma.perfil(trans, s_face, trecho=(c0, c1)), dt_, mat)
            else:
                a = dz.armadura_flexao(M, largura, dt_, h, mat)
            det['faixas'].append(dict(pilar=p.id, largura=largura, M=M, As=cm2(a['As']), d=dt_,
                                      As_min=cm2(a['As_min']), arranjo=None, x_d=a['x_d'],
                                      centro=(f0+f1)/2,
                                      req_m=None if a['As'] is None else
                                      (a['As'] if trans in envolve else max(a['As'], a['As_min']))/largura))
            if a['As'] is None or not a['ok']:
                flex_ok = False
                flex_motivos.append(f'faixa transversal de {p.id}: compressão excessiva (aumente h)')
        # malha transversal única, uniforme no comprimento todo, dimensionada pela maior taxa por
        # metro (faixas sob os pilares e mínima); se a taxa pede mais, o espaçamento diminui até
        # 10 cm e depois a bitola aumenta (pedido do responsável, 0.5.1: sem faixas separadas)
        for c in cargas:     # o tirante das bielas (22.6.3) pode pedir mais que a flexão da faixa rígida
            fx = next(f for f in det['faixas'] if f['pilar'] == c.pilar.id)
            if fx['req_m'] is None or h < 2*_balanco_transversal(c.pilar, trans, Bt)/3-1e-12:
                continue
            ts = [t['T'] for t in _tirantes_faixa(c, trans, Bt, d)]
            q_t = max(ts)/mat.fyd/fx['largura'] if ts else 0.
            if q_t > fx['req_m']+1e-12:
                fx['req_m'] = q_t
                fx['tirante'] = max(ts)
        S = (B, L)[longo]
        extras = det['faixas']
        minima = None
        if trans in envolve:
            a_e = envolve[trans][0]
            if a_e['As'] is None or not a_e['ok']:
                flex_ok = False
                flex_motivos.append(f"S1 do pilar envolvente em {'xy'[trans]}: compressão excessiva (aumente h)")
            else:
                minima = a_e['As_min']/S
                extras = extras+[dict(pilar='o pilar envolvente (D-3863)', req_m=a_e['As']/S)]
        malha = _malha_transversal_unica(extras, S, h, cover, mat, h0, phi0=phi_proj,
                                         phi_fixo=escolha.get(f"inferior_{'xy'[trans]}"), q_min=minima)
        det['transversal'] = 'xy'[trans]
        det['malha_transversal'] = malha
        arm[('inferior', trans)] = dict(n=malha['n'], phi=malha['phi'], s=malha['s'], As=malha['As'], ok=malha['ok'],
                                        s_max=malha['s_max'], req=malha['req'], calc=malha['calc'],
                                        minimo=malha['minimo'], x_d=0., ok_xd=True, Md=0., nota=malha['texto'],
                                        largura=S, h_arr=h if h0 is None else h0)
        for fx in det['faixas']:     # parcela da malha única na largura da faixa (punção e tirante)
            q = malha['As']/S
            fx['arranjo'] = dict(n=max(1, round(fx['largura']/malha['s'])) if malha['s'] > 0 else 0, phi=malha['phi'],
                                 s=malha['s'], As=cm2(q*fx['largura']), ok=malha['ok'], na_malha=True)
        if not malha['ok']:
            flex_ok = False
            flex_motivos.append(f"malha transversal: {malha['motivo']}")
    for (face, eixo), a in arm.items():
        if a['req'] is None or not a['ok_xd']:
            flex_ok = False
            flex_motivos.append(f'{face} em {"xy"[eixo]}: x/d acima do limite ou compressão excessiva (aumente h)')
        elif not a['ok']:
            flex_ok = False
            flex_motivos.append(f'{face} em {"xy"[eixo]}: espaçamento livre abaixo do mínimo (aumente Ø ou h)')
    det['armaduras'] = {f'{face}_{"xy"[eixo]}': _publico(a) for (face, eixo), a in arm.items()}
    env_min = (' e '.join('xy'[e] for e in sorted(envolve)) if modelo != 'placa' and not isolada and f.get('associada_envolvente')
               and f.get('minima_md_min_fck') else '')
    fonte_flex = rules.FONTES['flexao']+'; '+rules.FONTES['rho_min']+'; '+(
        rules.FONTES['wood_armer'] if modelo == 'placa' else rules.FONTES['ceb70'] if isolada else rules.FONTES['faixa'])
    ex, ix = 'xy'[mat.externa], 'yx'[mat.externa]
    nota_d = (f" d por camada (E8): barras em {ex} na camada externa, d_{ex} = {dl[mat.externa]:.4f} m; barras em {ix} "
              f"sobre elas, d_{ix} = d_{ex} − Ø = {dl[1-mat.externa]:.4f} m (punção com o d médio {d:.4f} m).")
    rho_txt = (' As,mín: a do Md,mín = 0,8·W0·fctk,sup da seção S1, com piso de 0,15 % da área (17.3.5.2.1; D-3688).'
               if isolada and modelo != 'placa' and f.get('minima_md_min_fck') else
               f' As,mín embaixo em {env_min}: a do Md,mín = 0,8·W0·fctk,sup da seção S1 do pilar que envolve todos, com piso de 0,15 % da área '
               '(17.3.5.2.1; D-3863); no resto, a taxa ρmín sobre a seção.'
               if env_min else
               ' ρmín: Tabela 17.3.' if rules.tabela_17_3_aplicavel(mat.fyk, mat.gamma_c, mat.gamma_s) else
               f' ρmín = {rules.rho_min_material(mat.fck, mat.fyk, mat.gamma_c, mat.gamma_s)*100:.3f} % pelo Md,mín = '
               '0,8·W0·fctk,sup (17.3.5.2.1): fyk, γc ou γs fora do domínio da Tabela 17.3.')
    nota_min = '' if env_min else ' As,mín sobre b·h na largura toda (divergências: 0,67·ρmín da Tabela 19.1 e 0,0018·b·h do ACI; E12).'
    if flex_nv:
        checks.append(check('Flexão e armaduras', NAO_VERIFICADO, '; '.join(flex_nv)+'.'+nota_d+rho_txt+nota_min, fonte_flex))
    else:
        resumo_txt = '; '.join(f'{k.replace("_", " em ")}: {fmt(cm2(a["req"]))} cm² → {a["n"]} Ø{a["phi"]:g} c/{a["s"]*100:.1f} cm'
                               for k, a in ((f'{fc}_{"xy"[e]}', a) for (fc, e), a in arm.items()))
        if det.get('malha_transversal'):
            resumo_txt += '; ' + det['malha_transversal']['texto']
        checks.append(check('Flexão e armaduras', ATENDE if flex_ok else NAO_ATENDE,
                            (resumo_txt+'.' if flex_ok else '; '.join(flex_motivos)+'.')+nota_d+rho_txt
                            + nota_min,
                            fonte_flex))
    tem_sup = any(fc == 'superior' for fc, _ in arm)
    checks.append(check(ITEM_SUPERIOR, NAO_ATENDE if sup_falha else checks[-1]['estado'] if tem_sup else NAO_APLICAVEL,
                        ('Malha superior exigida: ' if tem_sup else 'Tração no topo fora da plataforma: ' if sup_falha else
                         'Malha superior não exigida (sem tração no topo; Tabela 19.1: armadura negativa mínima '
                         'só onde há momento negativo): ')+'; '.join(sup_txt)+'.'
                        + ('' if tem_sup or sup_falha else ' Não entra no detalhamento nem no quantitativo.'),
                        rules.FONTES['rho_min']))

    # ---------------- cortante em uma direção (sempre laje, 19.4.1, bw = largura total)
    pend_cortante = None
    rho_x = arm[('inferior', 0)]['As']/(L*dl[0]) if ('inferior', 0) in arm else 0.
    rho_y = arm[('inferior', 1)]['As']/(B*dl[1]) if ('inferior', 1) in arm else 0.
    if isolada and rigida:
        checks.append(check('Cortante (uma direção)', NAO_APLICAVEL,
                            'Sapata rígida (maior balanço ≤ 1,5h): ruptura por compressão diagonal, verificada no contorno C.',
                            rules.FONTES['rigida']))
    else:
        piores = []
        ok = True
        for c in cargas:
            p = c.pilar
            for eixo in (0, 1):
                centro, dim = (p.x, p.y)[eixo], (p.bx, p.by)[eixo]
                lim = (B, L)[eixo]/2
                bw = (L, B)[eixo]
                for lado in (1, -1):
                    s = centro+lado*(dim/2+dl[eixo])
                    if not -lim < s < lim:
                        continue
                    V, M = dz.esforcos_corte(campo, cargas, eixo, s, lado, B, L)
                    face = 'inferior' if M >= 0 else 'superior'
                    a = arm.get((face, eixo))
                    if trap:
                        ds = forma.altura_util_secao(eixo, s, cover, mat.phi)+mat.phi/1000*(.5 if eixo == mat.externa else -.5)
                    else:
                        ds = dl[eixo]
                    rho1 = a['As']/(bw*ds) if a else 0.
                    linha = dict(pilar=p.id, eixo='xy'[eixo], s=s, V=abs(V), bw=bw, rho1=rho1, d=ds)
                    vr = dz.cortante_laje(abs(V), bw, ds, rho1, mat)
                    linha.update(tipo='laje (19.4.1)', VRd=vr, ok=bool(abs(V) <= vr))
                    if not linha['ok'] and transv:
                        e = _estribos_cortante(campo, cargas, pilares, p, eixo, lado, abs(V), bw, ds, rho1, h, dl[eixo],
                                               B, L, cover, mat, phi_t, forma, trap)
                        e['VRd1'] = vr
                        det['estribos'].append(e)
                        # ramos e espaçamento: os da malha única (verificada depois, com a punção)
                        linha.update(tipo='laje com estribos (19.4.2)', estribos=True, lado=lado,
                                     ok=bool(e['ok_biela'] and e['ok_phi']))
                    det['cortes'].append(linha)
                    ok &= linha['ok']
                    piores.append(linha)
        if not piores:
            checks.append(check('Cortante (uma direção)', NAO_APLICAVEL,
                                'As seções a d das faces ficam fora da sapata.', rules.FONTES['cortante_laje']))
        else:
            # o item entra aqui, na ordem; o estado e o texto saem depois da malha única de estribos
            pend_cortante = (len(checks), piores)
            checks.append(None)

    def _check_cortante(piores, malha):
        ok = all(l['ok'] for l in piores)
        vc = {(v['pilar'], v['eixo'], v['lado']): v for v in (malha or {}).get('cortante') or []}
        for l in piores:
            if l.get('estribos'):
                v = vc.get((l['pilar'], l['eixo'], l['lado']))
                l['ok'] = bool(l['ok'] and v is not None and v['ok'])
                ok &= l['ok']
        pior = max(piores, key=lambda l: l['V']/l['VRd'])
        txt = (f"Pior seção: pilar {pior['pilar']}, corte em {pior['eixo']} = {pior['s']:.3f} m, "
               f"VSd = {pior['V']:.1f} kN ≤? VRd1 = {pior['VRd']:.1f} kN (laje sem armadura transversal, 19.4.1, "
               f"bw = {pior['bw']:.3f} m = largura total, d = {pior['d']:.4f} m).")
        if det['estribos']:
            txt += (' Com estribos (19.4.2 → 17.4.2.2, modelo I): '
                    + '; '.join(_texto_estribos(e, vc.get((e['pilar'], e['eixo'], e['lado'])), malha)
                                for e in det['estribos']) + '.')
        if trap:
            txt += (f" Altura variável: d da seção retangular equivalente de mesma área no corte, na camada da "
                    f"direção ({pior['d']:.3f} m na pior seção).")
        if not ok:
            txt += (' Estribos insuficientes ou inviáveis: aumente h.' if transv else
                    ' Sem armadura transversal (opção desligada na página Armadura): aumente h ou ligue os estribos.')
        txt += ' Seção a d da face (ACI 318); divergência: CEB-70 usa S2 a d/2 da face (Bastos, 2019, 1.6.5.3; E13).'
        return check('Cortante (uma direção)', ATENDE if ok else NAO_ATENDE, txt,
                     rules.FONTES['cortante_laje']+('; '+rules.FONTES['estribos_laje'] if det['estribos'] else ''))

    # ---------------- punção
    rho_pilar = {}
    for c in cargas:
        rx, ry = rho_x, rho_y
        for fx in det['faixas']:
            if fx['pilar'] == c.pilar.id and fx['arranjo']:
                taxa = fx['arranjo']['As']*1e-4/(fx['largura']*d)
                if det.get('transversal') == 'x':
                    rx = taxa
                else:
                    ry = taxa
        rho_pilar[c.pilar.id] = sqrt(max(rx, 0.)*max(ry, 0.))
    rho = min(rho_pilar.values())
    okc, okc1, txtc, txtc1, c1_estado, nv_c1 = True, True, [], [], None, []
    grupos = dz.grupos_proximos(pilares, 4*d)
    # C′ individual só faz sentido se nenhum outro pilar fica dentro dele (distância ≥ 2d)
    invalido = set()
    for i, a in enumerate(pilares):
        for b in pilares[i+1:]:
            if dz.distancia_poligonos(a.poligono, b.poligono) < 2*d:
                invalido |= {a.id, b.id}
    for c in cargas:
        rc = dz.puncao(c, campo, d, B, L, mat, rho_pilar[c.pilar.id], 'C', 0.)
        if rc is None:
            okc = None
            txtc.append(f'{c.pilar.id}: perímetro C nulo')
            continue
        rc.update(pilar=c.pilar.id, contorno='C')
        det['puncao'].append(rc)
        if okc is not None:
            okc &= rc['tau_sd'] <= rc['tau_rd']
        txtc.append(f"{c.pilar.id}: τSd = {rc['tau_sd']/1000:.3f} MPa ≤? τRd2 = {rc['tau_rd']/1000:.3f} MPa")
        if isolada and rigida:
            c1_estado = NAO_APLICAVEL
            # informativo (0.7.26): o C′ a 2d que valeria se a sapata fosse flexível, para o alerta de
            # rigidez limítrofe da auditoria; não entra no estado nem na tabela de punção
            d1 = _d_contorno(forma, c.pilar, 2*d, cover, mat.phi) if trap else d
            r1 = dz.puncao(c, campo, d1, B, L, mat, rho_pilar[c.pilar.id], 'C1', 2*d)
            if r1 is not None and r1.get('tau_rd'):
                det.setdefault('c1_informativo', []).append(dict(pilar=c.pilar.id, tau_sd=r1['tau_sd'],
                                                                 tau_rd=r1['tau_rd'], razao=r1['tau_sd']/r1['tau_rd']))
            continue
        if c.pilar.id in invalido:
            txtc1.append(f'{c.pilar.id}: outro pilar a menos de 2d; vale o contorno conjunto')
            continue
        d1 = _d_contorno(forma, c.pilar, 2*d, cover, mat.phi) if trap else d
        r1 = dz.puncao(c, campo, d1, B, L, mat, rho_pilar[c.pilar.id], 'C1', 2*d)
        if r1 is None:
            txtc1.append(f'{c.pilar.id}: C′ fora da sapata')
            continue
        r1.update(pilar=c.pilar.id, contorno='C′')
        rb = dz.puncao_borda(c, campo, d1, B, L, mat, rho_pilar[c.pilar.id], raio=2*d)
        recorte = ''
        if rb is not None and rb['modelo'] is None and rb.get('recortado'):
            # pilar afastado das bordas e C′ cortado pela borda da sapata: só o trecho do contorno dentro da
            # sapata (u, Wp), FSd = N menos a reação dentro dele, τRd1 sem o fator 2d/a* que a NBR 6118:2026
            # retirou; o mesmo critério do C″ (19.5.3.4). Decisão do responsável (0.7.20; auditoria EST-04)
            recorte = (' (C′ cortado pela borda da sapata, que não toca o pilar: critério adotado, como no C″ '
                       '(19.5.3.4), só o trecho do contorno dentro da sapata, '
                       f"u = {r1['u']:.3f} m, FSd = N − reação dentro do contorno = {r1['F']:.1f} kN, τRd1 sem o fator "
                       '2d/a*, que a NBR 6118:2026 retirou)')
            rb = None
        if rb is not None and rb['modelo'] is None:
            nv_c1.append(c.pilar.id)
            txtc1.append(f"{c.pilar.id}: Não verificado — {rb['motivo']} (NBR 6118:2026, 19.5.2.3 e 19.5.2.4); "
                         'a expressão do pilar interno não é usada')
            continue
        borda = recorte
        if rb is not None:
            r1.update(tau_sd=rb['tau_sd'], modelo=rb['modelo'], u_red=rb['u_red'], verificacoes=rb['verificacoes'])
            vs = '; '.join(f"borda {v['borda']}: C1 = {v['C1']:.2f} m, C2 = {v['C2']:.2f} m, K1 = {v['K1']:.3f}, "
                           f"MSd = {v['MSd']:.1f}, MSd* = FSd·e* = {v['MSd_star']:.1f} (e* = {v['e_star']:.3f} m), "
                           f"MSd1 = {v['MSd1']:.1f} kN·m, Wp1 = {v['Wp1']:.3f} m²"
                           + (f", K2 = {v['K2']:.3f}, MSd2 = {v['MSd2']:.1f} kN·m, Wp2 = {v['Wp2']:.3f} m²" if 'K2' in v else '')
                           + f", τSd = {v['tau_sd']/1000:.3f} MPa" for v in rb['verificacoes'])
            borda = (f" (pilar de {rb['modelo']}, {'19.5.2.3' if rb['modelo'] == 'borda' else '19.5.2.4'}: "
                     f"u = {rb['u']:.3f} m, u* = {rb['u_red']:.3f} m; {vs})")
        det['puncao'].append(r1)
        r1['d'] = d1
        ap = None
        sem_c = r1['tau_sd'] > r1['tau_rd'] and transv and rc['tau_sd'] > rc['tau_rd']
        if r1['tau_sd'] > r1['tau_rd'] and transv and rc['tau_sd'] <= rc['tau_rd']:
            ap = dz.armadura_puncao(
                c, campo, d1, d1+(h-d), B, L, mat, rho_pilar[c.pilar.id], r1, phi_t, cover, borda=rb is not None,
                d_em=(lambda a, p_=c.pilar: _d_contorno(forma, p_, a, cover, mat.phi)) if trap else None,
                espessura=(lambda x, y: float(forma.espessura(x, y))) if trap else None,
                outros=[(*dz._extremos(q.pilar)[0], *dz._extremos(q.pilar)[1]) for q in cargas if q.pilar.id != c.pilar.id])
            det['armadura_puncao'].append(ap)
            okc1 = okc1 and bool(ap['n']) and ap['ok_phi']          # ramos: os da malha única, abaixo
        else:
            okc1 = okc1 and r1['tau_sd'] <= r1['tau_rd']
        txtc1.append(f"{c.pilar.id}: τSd = {r1['tau_sd']/1000:.3f} MPa ≤? τRd1 = {r1['tau_rd']/1000:.3f} MPa"
                     + borda
                     + (f'; altura variável: d no contorno = {d1:.3f} m (menor das quatro direções)' if trap else '')
                     + (('; com armadura de punção: ' + _texto_puncao(ap)) if ap else '')
                     + ('; o contorno C não atende: a armadura de punção não resolve (aumente h)' if sem_c else ''))
    # malha única de estribos: punção e cortante juntos, grade regular sem sobreposição
    malha = malha_do_projeto(project, det['armadura_puncao'], det['estribos']) if transv else None
    det['malha_estribos'] = malha
    det['c2_conjunto'] = _c2_conjunto(malha, cargas, campo, B, L, mat, rho_pilar) if malha else []
    if malha and det['armadura_puncao']:
        vp = {v['pilar']: v for v in malha['puncao']}
        okc1 = okc1 and malha['s'] is not None and all(v['ok'] for v in malha['puncao'])
        txtc1.append(_texto_malha_puncao(malha, vp))
    if pend_cortante:
        checks[pend_cortante[0]] = _check_cortante(pend_cortante[1], malha)
    checks.append(check('Punção: contorno C', NAO_VERIFICADO if okc is None else ATENDE if okc else NAO_ATENDE,
                        '; '.join(txtc)+'.', rules.FONTES['puncao_c']))
    if c1_estado == NAO_APLICAVEL:
        info = det.get('c1_informativo') or []
        checks.append(check('Punção: contorno C′', NAO_APLICAVEL,
                            'Sapata rígida: punção fisicamente impossível; verifica-se apenas a compressão diagonal '
                            'no contorno C — NBR 6118:2026, 22.6.2.2.'
                            + (' Informativo, se a sapata fosse flexível: C′ a 2d com ' + '; '.join(
                                f"{x['pilar']} τSd/τRd1 = {x['razao']:.2f}" for x in info) + '.' if info else ''),
                            rules.FONTES['rigida']))
    else:
        individuais = [r for r in det['puncao'] if r['contorno'] == 'C′']
        estado = ((ATENDE if okc1 else NAO_ATENDE) if individuais else NAO_APLICAVEL)
        if nv_c1 and estado != NAO_ATENDE:
            estado = NAO_VERIFICADO
        if not txtc1:
            txtc1 = ['contornos fora da sapata']
        nota_arm = (' Armadura de punção (estribos verticais) dimensionada onde τSd > τRd1 em C′ e o contorno C atende '
                    '(19.5.3.3); se ainda não atender, aumente h.' if transv else
                    ' Sem armadura de punção (opção desligada na página Armadura): se não atender, aumente h.')
        checks.append(check('Punção: contorno C′', estado,
                            '; '.join(txtc1)+f'. ρ mínimo entre os pilares = {rho*100:.3f} % (armadura inferior adotada).'
                            + nota_arm,
                            rules.FONTES['puncao_c1']+('; '+rules.FONTES['armadura_puncao'] if det['armadura_puncao'] else '')))
    checks.append(_contorno_c2(det))
    checks.append(_busca_puncao(det, project, cargas, campo, d, B, L, mat, rho_pilar, invalido, forma, trap, cover,
                                {a['pilar'] for a in det['armadura_puncao']}))
    # contorno conjunto dos pilares próximos
    if not grupos:
        checks.append(check('Punção conjunta (pilares próximos)', NAO_APLICAVEL,
                            f'Nenhum par de pilares a menos de 4d = {4*d:.3f} m.', rules.FONTES['puncao_grupo']))
    elif isolada and rigida:
        checks.append(check('Punção conjunta (pilares próximos)', NAO_APLICAVEL,
                            'Sapata rígida: fica dentro do cone de punção.', rules.FONTES['rigida']))
    else:
        okg, txtg = True, []
        for g in grupos:
            membros = [cargas[i] for i in g]
            cg = _carga_grupo(membros)
            dg = _d_contorno(forma, cg.pilar, 2*d, cover, mat.phi) if trap else d
            rg = dz.puncao(cg, campo, dg, B, L, mat, min(rho_pilar[m.pilar.id] for m in membros), 'C1', 2*d)
            nome = cg.pilar.id
            if rg is None:
                txtg.append(f'{nome}: contorno conjunto fora da sapata')
                continue
            rg.update(pilar=nome, contorno='C′ conjunto', membros=[m.pilar.id for m in membros],
                      N=cg.N, Mx=cg.Mx, My=cg.My, x=cg.pilar.x, y=cg.pilar.y)
            det['puncao'].append(rg)
            det['grupos'].append(dict(pilares=[m.pilar.id for m in membros], contorno=dz.contorno_offset(cg.pilar, 2*d)))
            okg &= rg['tau_sd'] <= rg['tau_rd']
            txtg.append(f"{nome}: ΣN = {cg.N:.1f} kN, redução do solo {rg['reducao']:.1f} kN, u = {rg['u']:.3f} m, "
                        f"τSd = {rg['tau_sd']/1000:.3f} MPa ≤? τRd1 = {rg['tau_rd']/1000:.3f} MPa"
                        + (f'; altura variável: d no contorno = {dg:.3f} m' if trap else ''))
        estado = (ATENDE if okg else NAO_ATENDE) if det['grupos'] else NAO_APLICAVEL
        checks.append(check('Punção conjunta (pilares próximos)', estado,
                            '; '.join(txtg)+f'. Pilares a menos de 4d = {4*d:.3f} m entre contornos; momentos do grupo no centroide da envoltória.',
                            rules.FONTES['puncao_grupo']+'; '+rules.FONTES['puncao_c1']))

    # ---------------- bielas e tirantes, contato, ancoragem
    checks += _bielas(det, cargas, campo, arm, d, B, L, h, mat, isolada, rigida)
    checks.append(_contato(det, cargas, B, L, mat, h))
    checks += _ancoragens(det, project, pilares, arm, d, B, L, h, cover, mat, isolada, h0, cargas)
    return checks, det


def _busca_puncao(det, project, cargas, campo, d, B, L, mat, rho_pilar, invalido, forma, trap, cover, armados=()):
    """Verificação complementar (auditoria E3): busca do perímetro crítico a ≤ 2d com τRd1·2d/a
    (EC2:2004, 6.4.4(2); fib MC2010, 7.3.5.3), não exigida pela NBR 6118. Entra no estado global
    (a favor da segurança) enquanto materials.verificacoes_complementares for verdadeiro (padrão);
    com False o resultado é só informado e o item fica «Não aplicável»."""
    ligada = (project.get('materials') or {}).get('verificacoes_complementares', True) is not False
    fonte = rules.FONTES['puncao_busca']
    txt, falha, linhas, sem_rho = [], False, [], False
    for c in cargas:
        if c.pilar.id in invalido:
            txt.append(f'{c.pilar.id}: outro pilar a menos de 2d (contorno conjunto)')
            continue
        if c.pilar.id in armados:
            txt.append(f'{c.pilar.id}: com armadura de punção, verificada em C′ (τRd3, 19.5.3.3) e C″; '
                       'a busca sem armadura não se aplica')
            continue
        if rho_pilar[c.pilar.id] <= 0:    # flexão sem arranjo: τRd1 = 0 e a busca não tem resistência para comparar
            sem_rho = True
            txt.append(f'{c.pilar.id}: sem armadura de flexão adotada (ρ = 0); a busca só é avaliada depois que a flexão atender')
            continue
        d_em = (lambda a, p_=c.pilar: _d_contorno(forma, p_, a, cover, mat.phi)) if trap else None
        r = dz.puncao_busca(c, campo, d, B, L, mat, rho_pilar[c.pilar.id], d_em=d_em)
        if r is None:
            continue
        r.update(pilar=c.pilar.id)
        linhas.append(r)
        falha |= r['razao'] > 1+1e-12
        fr = r['fracao_reacao_2d']
        txt.append(f"{c.pilar.id}: pior contorno em a = {r['a']:.3f} m (a/d = {r['a_d']:.2f}), τSd = {r['tau_sd']/1000:.3f} MPa "
                   f"≤? τRd1·2d/a = {r['tau_rd']/1000:.3f} MPa (razão {r['razao']:.2f}"
                   + (f"; d no contorno = {r['d']:.3f} m" if trap else '') + ')'
                   + (f'; reação descontada dentro de 2d = {100*fr:.0f} % de N' if fr is not None else ''))
    det['puncao_busca'] = linhas
    if not linhas:
        if sem_rho:
            return check(ITEM_BUSCA, NAO_VERIFICADO, '; '.join(txt)+'.', fonte)
        return check(ITEM_BUSCA, NAO_APLICAVEL, '; '.join(txt)+'.' if armados and txt else
                     'Nenhum contorno a ≤ 2d dentro da sapata para pilar isolado.', fonte)
    base = ('; '.join(txt)+'. Verificação complementar (EC2/fib), não exigida pela NBR 6118; divergência registrada: '
            'a NBR (19.5.3.2) só verifica C′ a 2d.')
    if not ligada:
        return check(ITEM_BUSCA, NAO_APLICAVEL, base+(' Resultado: NÃO ATENDERIA' if falha else ' Resultado: atenderia')
                     + '. Excluída do estado global por opção do projeto (verificações complementares desligadas).', fonte)
    if det.get('classificacao') == 'Rígida':
        return check(ITEM_BUSCA, NAO_APLICAVEL, base+(' Resultado: NÃO ATENDERIA' if falha else ' Resultado: atenderia')
                     + '. Só informativa na sapata rígida: a NBR 6118:2026, 22.6.2.2 b), dispensa a punção («não havendo '
                     'possibilidade física de punção»); vale o contorno C (auditoria EST-01).', fonte)
    if falha:
        return check(ITEM_BUSCA, NAO_ATENDE, base+' Incluída no estado global por opção do projeto (padrão, a favor da '
                     'segurança); aumente h.', fonte)
    return check(ITEM_BUSCA, NAO_VERIFICADO if sem_rho else ATENDE, base, fonte)


ITEM_C2 = 'Punção: contorno C″'


def malha_do_projeto(project, puncoes, cortes):
    """Malha única de estribos (design.malha_transversal) com a geometria do projeto: caixas dos
    pilares, base, cobrimento, Ø do estribo e, na trapezoidal, a espessura em cada ponto. Recebe as
    exigências de uma ou de várias combinações (envoltória). None sem exigência."""
    if not puncoes and not cortes:
        return None
    f = project['footing']
    pilares = [dz.pilar_de(c) for c in project['columns']]
    forma = fm.forma_de(f, pilares)
    caixas = {p.id: (*dz._extremos(p)[0], *dz._extremos(p)[1]) for p in pilares}
    return dz.malha_transversal(puncoes, cortes, caixas, f['B'], f['L'], f['h'], f['cover'],
                                project['materials'].get('stirrup_diameter'),
                                espessura=(lambda x, y: float(forma.espessura(x, y))) if fm.trapezoidal(f) else None)


def _texto_puncao(a):
    """Exigência de armadura de punção de um pilar (para o contorno C′); os ramos são os da malha."""
    if not a['n']:
        return a['motivo']
    return (f"τc = 0,10·ke·(100ρfck)^(1/3) = {a['tau_c']/1000:.3f} MPa, fywd = {a['fywd']/1000:.0f} MPa (19.4.2), "
            f"u = {a['u']:.3f} m{' (u*)' if a['borda'] else ''}, Asw = (τSd − τc)·u·sr/(1,5·fywd) por contorno "
            f"(com sr = 0,75d = {a['sr']*100:.0f} cm: {a['Asw_req']*1e4:.2f} cm²); C″ pede contornos até "
            f"{a['distancias'][-1]*100:.0f} cm da face (no mínimo {dz.N_MIN_CONTORNOS})"
            + (f"; {a['motivo']}" if a['motivo'] and not a['ok_phi'] else ''))


def _texto_malha_puncao(m, vp):
    """Armadura de punção fornecida pela malha única, pilar a pilar."""
    if m['s'] is None:
        return f"malha de estribos: {m['motivo']}"
    partes = []
    for pid, v in vp.items():
        partes.append(f"{pid}: {v['n']} contornos (primeira linha a "
                      f"{min(v['primeiro'])*100:.0f} a {max(v['primeiro'])*100:.0f} cm das faces, sr = s), no mínimo "
                      f"{min(v['ramos_contorno'])} ramos Ø{m['phi']:g} por contorno"
                      + (f" (conta {v['fator_borda']*100:.0f} % = u*/u)" if v['borda'] else '')
                      + f" → Asw,ef = {v['Asw_ef']*1e4:.2f} cm² ≥? Asw = {v['Asw_req']*1e4:.2f} cm², "
                      f"τRd3 = {v['tau_rd3']/1000:.3f} MPa")
    return (f"malha única de estribos (punção e cortante juntos), grade regular de {m['s']*100:.0f} × {m['s']*100:.0f} cm: "
            + '; '.join(partes))


def _contorno_c2(det):
    """19.5.3.4: com armadura de punção, o contorno C″ a 2d do último contorno de armadura
    dispensa armadura (τSd ≤ τRd1, 19.5.3.2)."""
    arm = det['armadura_puncao']
    fonte = rules.FONTES['armadura_puncao']
    if not arm:
        return check(ITEM_C2, NAO_APLICAVEL, 'Sem armadura de punção: C″ só é verificado quando há armadura (19.5.1).',
                     fonte)
    txt, estado = [], ATENDE
    viz = {v['pilar'] for v in ((det.get('malha_estribos') or {}).get('puncao') or []) if v['c2_vizinho']}
    for a in arm:
        c2 = a['c2']
        if a['pilar'] in viz:
            g = next((g for g in det.get('c2_conjunto') or [] if a['pilar'] in g['pilares']), None)
            if g is None:
                txt.append(f"{a['pilar']}: Não verificado — C″ a 2d do último contorno da malha alcança outro pilar")
                if estado != NAO_ATENDE:
                    estado = NAO_VERIFICADO
            elif g['fora']:
                txt.append(f"{a['pilar']}: C″ conjunto ({' + '.join(g['pilares'])}) fica fora da sapata")
            else:
                txt.append(f"{a['pilar']}: o C″ a 2d da malha alcança outro pilar; C″ conjunto ({' + '.join(g['pilares'])}), "
                           f"a 2d da envoltória das regiões armadas: ΣN = {g['N']:.1f} kN, redução do solo "
                           f"{g['reducao']:.1f} kN, u = {g['u']:.3f} m, τSd = {g['tau_sd']/1000:.3f} MPa ≤? τRd1 = "
                           f"{g['tau_rd']/1000:.3f} MPa (prática adotada)")
                if not g['ok']:
                    estado = NAO_ATENDE
            continue
        if c2 is None or not a['n']:
            txt.append(f"{a['pilar']}: {a['motivo']}")
            estado = NAO_ATENDE
            continue
        if c2['modelo'] is None:
            txt.append(f"{a['pilar']}: Não verificado — {c2['motivo']}")
            if estado != NAO_ATENDE:
                estado = NAO_VERIFICADO
            continue
        if c2['fora']:
            txt.append(f"{a['pilar']}: C″ a {c2['r']:.3f} m da face fica fora da sapata (armadura até a borda)")
            continue
        txt.append(f"{a['pilar']}: C″ a {c2['r']:.3f} m da face (2d além do contorno {a['n']}), u = {c2['u']:.3f} m, "
                   f"FSd = {c2['F']:.1f} kN, τSd = {c2['tau_sd']/1000:.3f} MPa ≤? τRd1 = {c2['tau_rd']/1000:.3f} MPa"
                   + (' (contorno cortado pela borda: só o trecho dentro da sapata, reação descontada)'
                      if c2.get('cortado') else '')
                   + (f" (pilar de {c2['modelo']}, u*)" if c2['modelo'] in ('borda', 'canto') else ''))
    return check(ITEM_C2, estado, '; '.join(txt)+'.', fonte)


def _texto_estribos(e, v=None, m=None):
    """Exigência de estribos de cortante de um lado de pilar e o que a malha única fornece (v)."""
    txt = (f"{e['pilar']} em {e['eixo']} ({'+' if e['lado'] > 0 else '−'}): VSd = {e['VSd']:.1f} kN > VRd1 = "
           f"{e['VRd1']:.1f} kN; VRd2 = {e['VRd2']:.1f} kN, Vc = {e['Vc']:.1f} kN, fywd = {e['fywd']/1000:.0f} MPa, "
           f"Asw/s = {e['Asw_s']*1e4:.2f} cm²/m (mín. {e['Asw_s_min']*1e4:.2f}), s ≤ {e['s_max']*100:.0f} cm e ramos a "
           f"≤ {e['st_max']*100:.0f} cm, de {e['inicio']:.3f} a {e['fim']:.3f} m")
    if v is not None and m and m['s']:
        txt += (f"; malha de {m['s']*100:.0f} cm: {v['filas']} filas, no mínimo {v['ramos_fila']} ramos Ø{m['phi']:g} "
                f"por fila → Asw/s,ef = {v['Asw_s_ef']*1e4:.2f} cm²/m")
    falhas = [t for t, ok in (('VSd > VRd2 (aumente h)', e['ok_biela']), ('Ø < 5 mm', e['ok_phi']),
                              ('ramos insuficientes na malha (aumente o Ø do estribo ou h)', v is None or v['ok']))
              if not ok]
    if v is None and m is not None and not m['s']:
        falhas.append(m['motivo'])
    return txt + ('; NÃO ATENDE: ' + ', '.join(falhas) if falhas else '')


def _estribos_cortante(campo, cargas, pilares, p, eixo, lado, VSd, bw, ds, rho1, h, d, B, L, cover, mat, phi_t,
                       forma, trap):
    """Estribos da laje na faixa do lado `lado` do pilar, na direção `eixo` (19.4.2 → 17.4.2.2):
    da face do pilar até d além da última seção com VSd > VRd1 (seções a cada 2 cm a partir de d
    da face, até a borda menos o cobrimento ou a face do pilar vizinho nessa direção), com o mesmo
    ρ1 da seção a d; filas a partir de 5 cm da face, espaçadas s; ramos na largura toda."""
    centro, dim = (p.x, p.y)[eixo], (p.bx, p.by)[eixo]
    lim = (B, L)[eixo]/2
    face = centro+lado*dim/2
    limite = lado*(lim-cover)
    for q in pilares:
        qc, qd = (q.x, q.y)[eixo], (q.bx, q.by)[eixo]
        if q.id != p.id and lado*(qc-centro) > 0:
            f2 = qc-lado*qd/2
            if lado*(f2-limite) < 0:
                limite = f2
    hs = ds+(h-d) if trap else h          # espessura na seção (19.4.2)
    e = dz.estribos_laje(VSd, bw, ds, hs, mat, phi_t, cover)
    ultimo = face+lado*ds
    k = 0
    while True:
        x = face+lado*(ds+.02*k)
        if lado*(x-limite) > 0:
            break
        V, _ = dz.esforcos_corte(campo, cargas, eixo, x, lado, B, L)
        if trap:
            dx_ = forma.altura_util_secao(eixo, x, cover, mat.phi)+mat.phi/1000*(.5 if eixo == mat.externa else -.5)
        else:
            dx_ = ds
        if abs(V) > dz.cortante_laje(abs(V), bw, dx_, rho1, mat):
            ultimo = x
        k += 1
    fim = ultimo+lado*ds
    if lado*(fim-limite) > 0:
        fim = limite
    filas = []
    a = .05
    while a <= abs(fim-face)+1e-9:
        filas.append(face+lado*a)
        a += e['s']
    if not filas:
        filas = [face+lado*min(.05, abs(fim-face))]
    # estribos fechados de dois ramos vizinhos na largura; altura h − 2c (trapezoidal: a menor das
    # pernas, em múltiplos de 5 cm para baixo)
    W = (L, B)[eixo]
    pt = phi_t/1000
    ws = [-W/2+cover+pt/2+j*e['st'] for j in range(e['ramos'])]
    grupos, tracos = {}, []
    for x in filas:
        for j in range(0, e['ramos'], 2):
            pts = [(x, ws[j]), (x, ws[j+1])] if eixo == 0 else [(ws[j], x), (ws[j+1], x)]
            if trap:
                hh = floor((min(float(forma.espessura(*q)) for q in pts)-2*cover)*20+1e-9)/20
            else:
                hh = h-2*cover
            kk = (round(e['st']+pt, 4), round(hh, 4))
            grupos[kk] = grupos.get(kk, 0)+1
            tracos.append([*pts[0], *pts[1], kk[1]])
    e.update(pilar=p.id, eixo='xy'[eixo], lado=lado, secao=face+lado*ds, d=ds, bw=bw, inicio=face, fim=fim,
             filas=filas, pernas=ws, tracos=tracos,
             estribos=[dict(b=b, h=hh, n=n) for (b, hh), n in sorted(grupos.items(), key=lambda t: -t[0][1])])
    return e


def _d_contorno(forma, p, r, cover, phi_mm):
    """d da sapata trapezoidal no contorno afastado r das faces do pilar: o menor dos quatro
    pontos sobre os eixos do pilar (a favor da segurança). PG.40: guardado pelo valor (a busca da punção pede os
    mesmos contornos em cada combinação)."""
    chave = ("d_contorno",) + forma._chave() + fm.chave_pontos(((p.x, p.y, p.bx, p.by, r, cover, phi_mm),))
    v = dz._RECORTES.get(chave)
    if v is None:
        if len(dz._RECORTES) >= dz._RECORTES_MAX:
            dz._RECORTES.clear()
        v = dz._RECORTES[chave] = _d_contorno_(forma, p, r, cover, phi_mm)
    return v


def _d_contorno_(forma, p, r, cover, phi_mm):
    pts = [(p.x+p.bx/2+r, p.y), (p.x-p.bx/2-r, p.y), (p.x, p.y+p.by/2+r), (p.x, p.y-p.by/2-r)]
    pts = [(min(max(x, -forma.B/2), forma.B/2), min(max(y, -forma.L/2), forma.L/2)) for x, y in pts]
    t = min(float(forma.espessura(x, y)) for x, y in pts)
    return t-cover-phi_mm/1000


def _geometria_trapezoidal(det, forma):
    """Prática de projeto da sapata de faces inclinadas (Bastos, 2019, 1.6.2): h0 ≥ máx(h/3; 15 cm) e inclinação das
    faces ≤ 30° (concretagem sem fôrma na face superior)."""
    h, h0 = forma.h, forma.h0
    h0_min = max(h/3, rules.H0_MIN_TRAPEZOIDAL)
    corridas = [forma.px0+forma.B/2, forma.B/2-forma.px1, forma.py0+forma.L/2, forma.L/2-forma.py1]
    corridas = [c for c in corridas if c > 1e-9]
    from math import atan, degrees
    ang = max((degrees(atan((h-h0)/c)) for c in corridas), default=0.)
    det['trapezoidal'] = dict(h0_min=h0_min, inclinacao=ang, volume=forma.volume, plataforma=forma.plataforma)
    ok = h0 >= h0_min-1e-9 and ang <= rules.INCLINACAO_MAX_TRAPEZOIDAL+1e-9
    bt, lt = forma.plataforma
    txt = (f"h0 = {h0:.3f} m ≥? máx(h/3; {rules.H0_MIN_TRAPEZOIDAL:.2f}) = {h0_min:.3f} m; maior inclinação das faces "
           f"{ang:.1f}° ≤? {rules.INCLINACAO_MAX_TRAPEZOIDAL:.0f}°; plataforma {bt:.3f} × {lt:.3f} m; volume {forma.volume:.3f} m³")
    if ang > rules.INCLINACAO_MAX_TRAPEZOIDAL:
        txt += '. Faces mais inclinadas exigem fôrma na face superior'
    return check('Geometria da sapata trapezoidal', ATENDE if ok else NAO_ATENDE, txt+'.', rules.FONTES['trapezoidal'])


def _corte_trapezoidal(forma, longo, face, Ms, cover, mat, d_pleno, plat_t):
    """Associada trapezoidal, cortes em toda a largura (Ms: [(M, s)], M > 0 tracionando embaixo):
    governa o corte de maior As (não o de maior M), com a seção real em cada corte; As,mín pela área
    real do corte.
    - Face inferior (compressão no topo): no trecho da plataforma, d pleno e zona comprimida na
      seção real (a plataforma e as rampas que o bloco alcança; armadura_flexao_secao); fora dela,
      seção retangular equivalente de mesma área
      (d = A/b − c − Ø na camada).
    - Face superior (compressão embaixo, largura toda): barras só no topo plano da plataforma, com
      d pleno. Fora da plataforma não há barra superior: o corte é verificado como concreto
      simples (NBR 6118:2026, 24.5.2.1 e 24.5.2.2), σct = M/W_topo ≤ 0,85·fctk,inf/(1,2·γc), com a
      seção transversal total (24.5.3).
    Devolve (a | None, M, s, nota, simples); a = None quando nenhum corte da plataforma pede
    armadura; simples = pior corte fora da plataforma (dict) ou None."""
    sinal = 1 if face == 'inferior' else -1
    b_t = (forma.L, forma.B)[longo]
    ofs = mat.ofs(longo)
    melhor, simples = None, None
    lim = .85*rules.fctd(mat.fck, rules.GAMMA_C_SIMPLES*mat.gamma_c)*1000      # kPa
    for M, s in Ms:
        Mf = sinal*M
        if Mf <= M_TOL:
            continue
        area = forma.area_secao(longo, s)
        if face == 'superior' and not forma.na_plataforma(longo, s):
            sig = Mf/forma.modulo_topo(longo, s)
            if simples is None or sig/lim > simples['razao']:
                simples = dict(s=s, M=M, sigma=sig, limite=lim, razao=sig/lim)
            continue
        if forma.na_plataforma(longo, s):
            d_s, onde = d_pleno, 'plataforma'
            if face == 'inferior':      # compressão no topo da seção real (plataforma e rampas)
                a = dz.armadura_flexao_secao(Mf, *forma.perfil(longo, s), d_s, mat)
                b_c = a['b_c'] or plat_t[1]-plat_t[0]
            else:
                b_c = b_t
                a = dz.armadura_flexao(Mf, b_c, d_s, forma.h, mat, area=area)
        else:
            b_c, d_s, onde = b_t, area/b_t-cover-ofs, 'seção equivalente de mesma área'
            a = dz.armadura_flexao(Mf, b_c, d_s, forma.h, mat, area=area)
        chave = (a['As'] is None, a['As'] or 0.)
        if melhor is None or chave > melhor[0]:
            melhor = (chave, a, M, s, f'd = {d_s:.4f} m ({onde}; compressão em {b_c:.3f} m; As,mín pela área real '
                                      f'{area:.3f} m²; governa o corte de maior As)')
    if melhor is None:
        if face == 'superior':
            return None, 0., 0., '', simples
        M, s = Ms[0]
        return dz.armadura_flexao(0., b_t, d_pleno, forma.h, mat, area=forma.area_secao(longo, s)), 0., s, 'sem momento', simples
    return melhor[1], melhor[2], melhor[3], melhor[4], simples


def _texto_simples(eixo, sp):
    return (f"em {'xy'[eixo]}, fora da plataforma (sem barra superior), concreto simples no corte {sp['s']:.3f} m: "
            f"M = {abs(sp['M']):.2f} kN·m, σct = {sp['sigma']/1000:.3f} MPa ≤? 0,85·fctk,inf/(1,2·γc) = "
            f"{sp['limite']/1000:.3f} MPa (NBR 6118:2026, 24.5.2.1 e 24.5.2.2)")


def _c2_conjunto(malha, cargas, campo, B, L, mat, rho_pilar):
    """C″ conjunto (19.5.3.4 estendido aos pilares próximos, prática adotada): quando o C″ a 2d do
    último contorno da malha de um pilar alcança outro pilar, a superfície de ruptura além da
    armadura envolve os dois. Contorno a 2d da envoltória convexa das regiões armadas (ou da seção,
    no pilar sem armadura de punção) do grupo, com ΣN e a reação descontada, τSd ≤ τRd1 com o menor
    d e o menor ρ do grupo."""
    vp = {v['pilar']: v for v in malha['puncao']}
    pais = {}

    def raiz(i):
        while pais.get(i, i) != i:
            i = pais[i]
        return i
    for v in malha['puncao']:
        for o in v['alcanca']:
            pais[raiz(o)] = raiz(v['pilar'])
    grupos = {}
    for i in set(pais) | set(pais.values()):
        grupos.setdefault(raiz(i), set()).add(i)
    por_id = {c.pilar.id: c for c in cargas}
    out = []
    for g in grupos.values():
        membros = [por_id[i] for i in sorted(g) if i in por_id]
        if len(membros) < 2:
            continue
        pts = []
        for m in membros:
            v = vp.get(m.pilar.id)
            if v:
                x0, x1, y0, y1 = v['retangulo']
                pts += [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            else:
                pts += list(m.pilar.poligono)
        hull = dz.envoltoria_convexa(pts)
        cg = _carga_grupo(membros)
        dd = min(vp[m.pilar.id]['d'] for m in membros if m.pilar.id in vp)
        rho = min(rho_pilar[m.pilar.id] for m in membros)
        r = dz.puncao(cg, campo, dd, B, L, mat, rho, 'C1', 2*dd, poligono=hull)
        item = dict(pilares=[m.pilar.id for m in membros], d=dd, N=cg.N)
        if r is None:
            item.update(fora=True, ok=True)
        else:
            item.update(fora=False, u=r['u'], F=r['F'], reducao=r['reducao'], tau_sd=r['tau_sd'],
                        tau_rd=r['tau_rd'], ok=bool(r['tau_sd'] <= r['tau_rd']+1e-9))
        out.append(item)
    return out


def _carga_grupo(membros):
    """Pilar fictício do grupo: envoltória convexa das seções, centroide da envoltória, ΣN e os
    momentos transportados a esse centroide."""
    pts = [q for m in membros for q in m.pilar.poligono]
    hull = dz.envoltoria_convexa(pts)
    A, Sx, Sy, *_ = dz.moments(hull)
    xg, yg = Sx/A, Sy/A
    wx = max(x for x, _ in hull)-min(x for x, _ in hull)
    wy = max(y for _, y in hull)-min(y for _, y in hull)
    N = sum(m.N for m in membros)
    Mx = sum(m.Mx-(m.pilar.y-yg)*m.N for m in membros)
    My = sum(m.My+(m.pilar.x-xg)*m.N for m in membros)
    p = dz.Pilar('+'.join(m.pilar.id for m in membros), xg, yg, wx, wy, tuple(hull), 'Grupo', A)
    return dz.CargaPilar(p, N, Mx, My)


def _no_sob_o_pilar(c, eixo, lado):
    """Nó superior da biela do lado `lado`: centroide da parte comprimida da seção do pilar naquela metade. Com e > a/6
    um lado do pilar traciona e a pressão linear inteira (compressão menos tração) daria um nó fora do pilar, até a
    dezenas de metros quando as duas quase se anulam (D-3370). Metade sem compressão: a biela vai à resultante
    comprimida, do outro lado."""
    p = c.pilar
    a, centro = (p.bx, p.by)[eixo], (p.x, p.y)[eixo]
    if c.N <= EPS_:
        return centro+lado*a/4
    e = (c.My if eixo == 0 else -c.Mx)/c.N
    f, t = dt.resultante_linear(c.N, a, e, *((0., a/2) if lado > 0 else (-a/2, 0.)))
    return centro+(t if f > EPS_ else max(-a/2, min(a/2, e)))


def _tirantes_isolada(c, campo, B, L, d):
    """Tirante de cada metade da isolada (modelo de Lebelle, Bastos, 2019, 1.6.6), nas duas direções."""
    p = c.pilar
    linhas = []
    for eixo in (0, 1):
        centro = (p.x, p.y)[eixo]
        for lado in (1, -1):
            reg = ((centro, B/2, -L/2, L/2) if lado > 0 else (-B/2, centro, -L/2, L/2)) if eixo == 0 else \
                  ((-B/2, B/2, centro, L/2) if lado > 0 else (-B/2, B/2, -L/2, centro))
            F, Fx, Fy = campo.retangulo(*reg)
            if F <= EPS_:
                continue
            xR = (Fx, Fy)[eixo]/F
            xn = _no_sob_o_pilar(c, eixo, lado)
            t = dt.tirante(F, xR, xn, d)
            t.update(pilar=p.id, eixo='xy'[eixo], lado=lado)
            linhas.append(t)
    return linhas


def _balanco_transversal(p, trans, Bt):
    """Maior balanço real da face do pilar à borda, na direção transversal da associada (E1)."""
    at = (p.bx, p.by)[trans]
    centro = (p.x, p.y)[trans]
    return max(Bt/2-(centro+at/2), centro-at/2+Bt/2, 0.)


def _tirantes_faixa(c, trans, Bt, d):
    """Tirante de cada metade da faixa transversal sob o pilar da associada (`detalhamento.pressao_linear`)."""
    p = c.pilar
    centro = (p.x, p.y)[trans]
    et = (c.My/c.N if trans == 0 else -c.Mx/c.N) if c.N > 0 else 0.
    linhas = []
    for lado in (1, -1):
        a0, a1 = (centro, Bt/2) if lado > 0 else (-Bt/2, centro)
        F, xR = dt.resultante_linear(c.N, Bt, centro+et, a0, a1)
        if F <= EPS_:
            continue
        xn = _no_sob_o_pilar(c, trans, lado)
        t = dt.tirante(F, xR, xn, d)
        t.update(pilar=p.id, eixo='xy'[trans], lado=lado)
        linhas.append(t)
    return linhas


def _armadura_do_tirante(ai, T, largura, h, cover, mat):
    """Eleva a malha para As ≥ T/fyd quando o tirante das bielas pede mais que a flexão (22.6.4.1.1:
    a armadura do tirante é a malha inferior), mantendo o Ø do arranjo."""
    As_t = T/mat.fyd
    if ai.get('req') is None or As_t <= ai['req']+1e-12:
        return
    ai['req'] = As_t
    ai.update(dz.arranjo(As_t, largura, h, cover, ai['phi']))
    ai['nota'] = ai.get('nota', '')+(f' Elevada pelo tirante das bielas: T = {T:.1f} kN, As = T/fyd = '
                                     f'{As_t*1e4:.2f} cm² (22.6.3).')
    ai['tirante'] = T


def _bielas(det, cargas, campo, arm, d, B, L, h, mat, isolada, rigida):
    fonte = rules.FONTES['bielas']
    if isolada and not rigida:
        return [check('Bielas e tirantes', NAO_APLICAVEL,
                      'Sapata flexível: comportamento de laje (22.6.2.3); valem a flexão e a punção.',
                      rules.FONTES['flexivel'])]
    linhas, ok, motivos = [], True, []
    if isolada:
        for t in _tirantes_isolada(cargas[0], campo, B, L, d):
            eixo = 'xy'.index(t['eixo'])
            As = arm[('inferior', eixo)]['As'] if ('inferior', eixo) in arm else 0.
            t.update(As=As, Rs=As*mat.fyd)
            linhas.append(t)
    else:
        if 'transversal' in det:
            trans = 0 if det['transversal'] == 'x' else 1
        else:       # placa: transversal à maior dispersão dos pilares
            trans = 1 if np.ptp([c.pilar.x for c in cargas]) >= np.ptp([c.pilar.y for c in cargas]) else 0
        Bt = (B, L)[trans]
        comprimento = (B, L)[1-trans]
        for c in cargas:
            p = c.pilar
            fx = next((f for f in det['faixas'] if f['pilar'] == p.id), None)
            c_max = _balanco_transversal(p, trans, Bt)
            if h < 2*c_max/3-1e-12:
                motivos.append(f'{p.id}: faixa transversal flexível (h < (2/3)·c_máx = {2*c_max/3:.3f} m); vale a flexão da faixa')
                continue
            if fx and fx['arranjo']:
                As = fx['arranjo']['As']*1e-4
            else:   # malha uniforme (placa): parcela na largura ap + d sob o pilar
                malha = arm.get(('inferior', trans))
                largura = min((p.bx, p.by)[1-trans]+d, comprimento)
                As = malha['As']*largura/comprimento if malha and malha.get('As') else 0.
            for t in _tirantes_faixa(c, trans, Bt, d):
                t.update(As=As, Rs=As*mat.fyd)
                linhas.append(t)
    if not linhas:
        return [check('Bielas e tirantes', NAO_APLICAVEL, '; '.join(motivos)+'.' if motivos else
                      'Sem metade com reação positiva.', fonte)]
    txt = []
    for pid in dict.fromkeys(l['pilar'] for l in linhas):
        ls = [l for l in linhas if l['pilar'] == pid]
        c = next(c for c in cargas if c.pilar.id == pid)
        tg_min = min(l['tg'] for l in ls)
        if isolada:
            area_contato = B*L
        else:
            fx = next((f for f in det['faixas'] if f['pilar'] == pid), None)
            area_contato = (fx['largura'] if fx else min((c.pilar.bx, c.pilar.by)[1-trans]+d, comprimento))*Bt
        nos = dt.tensoes_nos(c.N, c.pilar.area, area_contato, tg_min, mat)
        for eixo in sorted({l['eixo'] for l in ls}):
            le = [l for l in ls if l['eixo'] == eixo]
            T = max(l['T'] for l in le)
            Rs = le[0]['Rs']
            ok_t = T <= Rs+1e-9
            ok_tg = min(l['tg'] for l in le) >= rules.TG_BIELA[0]-1e-12
            ok &= ok_t and ok_tg
            if not ok_tg:
                motivos.append(f'{pid} em {eixo}: biela abatida, tg θ = {min(l["tg"] for l in le):.2f} < 0,57 (22.3.1)')
            if not ok_t:
                motivos.append(f'{pid} em {eixo}: tirante {T:.1f} kN > As·fyd = {Rs:.1f} kN')
            txt.append(f"{pid} em {eixo}: tg θ = {min(l['tg'] for l in le):.2f}"
                       + (' (> 2: braço tomado como d/2)' if any(l['limitado'] for l in le) else '')
                       + f", T = {T:.1f} kN ≤? As·fyd = {Rs:.1f} kN")
        # nó superior (CCC) confinado pelo concreto da sapata: verificado pela pressão de contato do
        # pilar (21.2.1, até 3,3·fcd); σ/fcd1 sem confinamento fica só como informação
        ok_n = nos['sigma_inf'] <= nos['fcd2']+1e-9
        ok &= ok_n
        if not ok_n:
            motivos.append(f"{pid}: nó inferior σ = {nos['sigma_inf']/1000:.3f} MPa > fcd2 = {nos['fcd2']/1000:.2f} MPa")
        txt.append(f"{pid}: nó inferior (CTT) σ = {nos['sigma_inf']/1000:.3f} MPa ≤? fcd2 = {nos['fcd2']/1000:.2f} MPa; "
                   f"nó superior (CCC) na pressão de contato do pilar (21.2.1, confinado; sem confinamento "
                   f"σ = {nos['sigma_sup']/1000:.2f} MPa e fcd1 = {nos['fcd1']/1000:.2f} MPa, só informativo)")
        det['bielas'].append(dict(pilar=pid, tirantes=[{k: l[k] for k in ('eixo', 'lado', 'F', 'x_reacao', 'x_no', 'tg', 'T', 'Rs', 'limitado')}
                                                       for l in ls], **nos))
    tg_abatida = sorted({l['pilar'] for l in linhas if l['tg'] < 1-1e-12})
    nota = (' Nó superior: barras do pilar não descontadas (a favor da segurança).'
            + (f" Aviso (divergência, E14): tg θ < 1 em {', '.join(tg_abatida)}; Lebelle/Bastos limitam o método "
               'a d ≥ (a − ap)/4 (tg θ ≥ 1), a NBR 22.3.1 aceita 0,57 ≤ tg θ ≤ 2.' if tg_abatida else '')
            + (' Associada: modelo na direção transversal, sob cada pilar.' if not isolada else ''))
    return [check('Bielas e tirantes', ATENDE if ok else NAO_ATENDE,
                  ('; '.join(txt) if ok else '; '.join(motivos))+'.'+nota, fonte)]


EPS_ = 1e-9
M_TOL = 1e-6     # kN·m (ou kN·m/m): abaixo disso o momento é ruído numérico, sem tração na face


def _contato(det, cargas, B, L, mat, h=None):
    ok, txt, nao_unif = True, [], []
    for c in cargas:
        r = dt.pressao_contato(c.N, c.pilar, B, L, mat, h, c.Mx, c.My)
        r['pilar'] = c.pilar.id
        det['contato'].append(r)
        ok &= r['ok']
        if r['nao_uniforme']:
            nao_unif.append(c.pilar.id)
        txt.append(f"{c.pilar.id}: Nd = {c.N:.1f} kN ≤? FRd = {r['FRd']:.1f} kN (Ac1/Ac0 = {r['Ac1']/r['Ac0_ef']:.2f}); "
                   f"a1 × b1 = {r['a1']:.3f} × {r['b1']:.3f} m"
                   + (f" (Ac0 retangular com proporção entre os lados > 2: considerado a0 × b0 = {r['a0']:.3f} × "
                      f"{r['b0']:.3f} m, 21.2.1; sem aumento de resistência no restante do pilar)" if r['proporcao_limitada'] else '')
                   + (f"; fretagem {cm2(r['As_fret_x']):.2f} cm² em x e {cm2(r['As_fret_y']):.2f} cm² em y "
                      f"(espraiamento até a1 × b1 = {r['a1_fret']:.3f} × {r['b1_fret']:.3f} m, limitado a ap + h)"
                      if r['fretagem'] else
                      f"; σc = Nd/Ac0 = {r['sigma_c']/1000:.2f} MPa ≤ fcd = {r['fcd']/1000:.2f} MPa e FRd = Ac0·fcd: "
                      "fretagem não necessária"))
    aviso = ''
    if nao_unif:
        aviso = (f" Aviso ({', '.join(nao_unif)}: momento no pilar, carga não uniforme): pela NBR 6118:2026, 21.2.1, "
                 '«os valores dados por essa equação devem ser reduzidos se a carga não for uniformemente distribuída '
                 'ou se existirem tensões de cisalhamento»; a NBR não dá o método de redução, e o FRd acima não está '
                 'reduzido — avalie a redução no projeto.')
    return check('Pressão de contato do pilar', ATENDE if ok else NAO_ATENDE,
                 '; '.join(txt)+'. Nó superior das bielas (sob o pilar) confinado, verificado por esta pressão de '
                 'contato (21.2.1). ' + ('Armadura de fretagem a detalhar junto ao topo da sapata. '
                                         if any(c_['fretagem'] for c_ in det['contato']) else '') + 'Ac1 inscrito na base, sem '
                 'limite pela altura (o limite a1 ≤ ap + h é do EC2:2004, 6.7(3), não da NBR).'+aviso, rules.FONTES['contato'])


def tracao_na_secao(c):
    """σmín na seção bruta do pilar (retângulo equivalente bx × by), em kPa: N/A − |Mx|/Wx − |My|/Wy.
    Negativa: parte das barras do pilar está tracionada (resultante fora do núcleo central), e o
    arranque dessas barras precisa da ancoragem de tração."""
    p = c.pilar
    A = p.bx*p.by
    return c.N/A - abs(c.Mx)/(p.bx*p.by**2/6) - abs(c.My)/(p.by*p.bx**2/6)


def _ancoragens(det, project, pilares, arm, d, B, L, h, cover, mat, isolada, h0=None, cargas=()):
    out = []
    ok, txt, nv, estrita, ganchos = True, [], [], [], []
    for (face, eixo), a in arm.items():
        if a['req'] is None or not a.get('As'):
            continue
        lim = (B, L)[eixo]/2
        faces = [((p.caixa[0], p.caixa[1]) if eixo == 0 else (p.caixa[2], p.caixa[3])) for p in pilares]
        cs = [v for f0, f1 in faces for v in (f0+lim, lim-f1)]
        # Estructo (sapata de divisa sem alavanca, 20/11/2026): face do pilar rente à borda não tem balanço nem
        # ancoragem a verificar; a ancoragem conta no lado com balanço (c > 0)
        c = min([v for v in cs if v > 1e-6] or cs)
        phi_a = a.get('phi') or mat.phi
        ofs = mat.ofs(eixo)
        z = cover+ofs if face == 'inferior' else h-cover-ofs
        r = dt.ancoragem_flexao(c, h, cover, phi_a, mat, a['req']/a['As'], z, h if h0 is None else h0)
        r.update(face=face, eixo='xy'[eixo])
        det['ancoragem'].append(r)
        nome = f"{face} em {'xy'[eixo]}"
        if r.get('eta1') is None:
            nv.append(f"{nome}: {r['motivo']}")
            continue
        if r['ok'] is None:
            nv.append(f"{nome}: Ø{phi_a:g} fora da Tabela 9.1 para fyk = {mat.fyk:g} MPa (pino do gancho indefinido)")
            continue
        ok &= r['ok']
        txt.append(f"{nome}: ℓb,nec = {r['lb_nec']*100:.1f} cm ≤? {r['disponivel']*100:.1f} cm = "
                   f"{r['reto']*100:.1f} (reto) + {r['perna']*100:.1f} (perna) "
                   f"({r['regra']}; c = {c:.3f} m; {'boa' if r['boa'] else 'má'} aderência; η1 = {r['eta1']:g})")
        ganchos.append(f"{nome}: perna {r['perna']*100:.1f} cm ≥? 8Ø + D/2 + Ø = {r['perna_min']*100:.1f} cm (D = {r['D']*100:.1f} cm)"
                       + ('' if r['ok_gancho'] else ' — NÃO CABE: reduza Ø ou aumente h' + ('0' if h0 is not None and h0 < h-1e-12 else '')))
        e = r.get('estrita')
        if e:
            estrita.append(f"{nome}: trecho reto {e['reto']*100:.1f} cm (da {e['inicio']} ao início do gancho) contra "
                           f"ℓb,nec {e['lb_nec']*100:.1f} cm (α = {e['alfa']:g})"
                           + ('' if e['ok'] else ' — não atenderia'))
    fonte = rules.FONTES['ancoragem']
    if nv:
        out.append(check('Ancoragem das armaduras', NAO_VERIFICADO, '; '.join(nv)+'.', fonte))
    elif txt:
        corpo = ('; '.join(txt)+'. Barras de face a face com ganchos nas extremidades (22.6.4.1.1)'
                 + (f'; perna vertical na borda com h0 = {h0:.3f} m' if h0 is not None and h0 < h-1e-12 else '')
                 + '. Gancho a 90° (9.4.2.3, Tabela 9.1): ' + '; '.join(ganchos)
                 + '. Leitura adotada: CEB-70/Bastos (α = 1, perna contada: com a perna somada ao comprimento, '
                 + 'o gancho não reduz ℓb,nec de novo). Verificação informativa (α = 0,7 '
                 + 'com gancho, 9.4.2.5, e ℓb,nec só no trecho reto até o início do gancho — essa medida é '
                 + 'interpretação de literatura, não texto da 9.4.2.5): '
                 + '; '.join(estrita) + ' — divergência registrada, sem alterar o estado.')
        out.append(check('Ancoragem das armaduras', ATENDE if ok else NAO_ATENDE, corpo, fonte))
    else:
        out.append(check('Ancoragem das armaduras', NAO_VERIFICADO, 'Sem armadura de flexão calculada.', fonte))
    phi_p = project['materials'].get('column_bar_diameter')
    if phi_p is None:
        out.append(check('Arranque dos pilares', NAO_VERIFICADO,
                         'Informe o Ø das barras longitudinais dos pilares (página Armadura).', rules.FONTES['arranque']))
    else:
        # trecho reto disponível: a barra do pilar apoia sobre as duas camadas da malha inferior e termina num
        # pé dobrado que não conta na compressão (9.4.2.1): h − c − Øx − Øy − 3,5·Øp (D/2 + Ø do pé, D = 5Ø)
        # em vez de d (auditoria DET-5: 4 a 5 cm a menos)
        phi_m = sum((arm.get(('inferior', e)) or {}).get('phi') or mat.phi for e in (0, 1))/1000
        disp = h-cover-phi_m-3.5*phi_p/1000
        r = dt.arranque(phi_p, disp, mat)
        if r is None:
            out.append(check('Arranque dos pilares', NAO_VERIFICADO,
                             f'fyk = {mat.fyk:g} MPa fora de CA-25, CA-50 e CA-60: η1 (9.3.2.1) indefinido.',
                             rules.FONTES['arranque']))
        else:
            # 1.1.1 (A1): barras tracionadas pela flexão composta ou pela tração do pilar, ancoradas com o pé
            # dobrado a 90° sobre a malha inferior (9.4.2.3): ℓb,nec = 0,7·ℓb (9.4.2.5, gancho em tração),
            # com As,calc/As,ef = 1 (tensão fyd, a favor da segurança), medido no mesmo trecho reto até o pé
            trac = [(c.pilar.id, c.N, tracao_na_secao(c)) for c in cargas if tracao_na_secao(c) < -1e-9]
            r['lb_nec_t'] = rules.lb_necessario(r['lb'], phi_p, .7, 1.)
            r['ok_t'] = r['lb_nec_t'] <= disp+1e-9
            r['tracionados'] = [t[0] for t in trac]
            r['tracao_pilar'] = [dict(pilar=i, T=-n_, As_min=-n_/mat.fyd)
                                 for i, n_, _ in trac if n_ < 0]
            r['ok'] = r['ok'] and (r['ok_t'] or not trac)
            det['arranque'].append(r)
            if trac:
                txt_t = (f" Barras tracionadas em {', '.join(r['tracionados'])} (σmín na seção bruta do pilar < 0): "
                         f"ℓb,nec = 0,7·ℓb = {r['lb_nec_t']*100:.1f} cm ≤? {disp*100:.1f} cm, com o pé dobrado a 90° "
                         f"sobre a malha inferior (9.4.2.3 e 9.4.2.5; As,calc/As,ef = 1)"
                         + ('' if r['ok_t'] else ' — não atende') + '.')
            else:
                txt_t = ' Sem barras tracionadas nesta combinação (σmín ≥ 0 na seção bruta de cada pilar).'
            out.append(check('Arranque dos pilares', ATENDE if r['ok'] else NAO_ATENDE,
                             f"Ø{phi_p:g}: ℓb,nec = {r['lb_nec']*100:.1f} cm ≤? trecho reto = h − c − Øx − Øy − 3,5·Øp = "
                             f"{disp*100:.1f} cm "
                             f"(barras comprimidas, retas, boa aderência, As,calc/As,ef = 1)."
                             + txt_t + ('' if r['ok'] else ' Aumente h ou reduza o Ø do arranque.'),
                             rules.FONTES['arranque']))
            for t in r['tracao_pilar']:
                ok_l = r['ok_t']
                out.append(check('Tração local no pilar '+t['pilar'], ATENDE if ok_l else NAO_ATENDE,
                                 f"Nd = −{t['T']:.1f} kN (tração): as barras do arranque, com o pé dobrado sobre a "
                                 f"malha inferior, levam a tração ao fundo da sapata; ancoragem ℓb,nec = 0,7·ℓb = "
                                 f"{r['lb_nec_t']*100:.1f} cm ≤? {disp*100:.1f} cm"
                                 + ('' if ok_l else ' — não atende') + f". O arranque precisa de As ≥ Nd/fyd = "
                                 f"{t['As_min']*1e4:.2f} cm² (armadura do pilar, conferir no projeto do pilar); o "
                                 "equilíbrio da sapata (peso próprio e reaterro contra a tração) entra na capacidade de "
                                 "carga pela resultante.", rules.FONTES['tracao_local']))
    bitolas = [mat.phi]+[a['phi'] for a in arm.values() if a.get('phi')]+([phi_p] if phi_p is not None else [])
    if max(bitolas) >= 25:
        out.append(check('Fendilhamento (Ø ≥ 25 mm)', NAO_VERIFICADO,
                         f'Ø{max(bitolas):g} mm ≥ 25 mm: verificar o fendilhamento em plano horizontal (não implementado).',
                         rules.FONTES['fendilhamento']))
    else:
        out.append(check('Fendilhamento (Ø ≥ 25 mm)', NAO_APLICAVEL, 'Barras com Ø < 25 mm.', rules.FONTES['fendilhamento']))
    return out


def _coords(r):
    xs = np.linspace(-r['B']/2, r['B']/2, r['nx']+1)
    ys = np.linspace(-r['L']/2, r['L']/2, r['ny']+1)
    gx, gy = np.meshgrid(xs, ys)
    return np.column_stack([gx.ravel(), gy.ravel()])


def _com_envolvente(a, e):
    """(a, texto) do corte de toda a largura da associada com a flexão `e` da S1 do pilar envolvente (D-3863): a maior As das duas e a
    mínima da envolvente (a do Md,mín da seção); a compressão excessiva em qualquer uma reprova."""
    if e['As'] is None:
        return dict(a, As=None, ok=False), 'pilar envolvente com compressão excessiva'
    maior = e if e['As'] > a['As'] else a
    return (dict(maior, As_min=e['As_min'], ok=a['ok'] and e['ok']),
            f"pilar envolvente {'governa a flexão' if maior is e else 'não governa a flexão'}")


def _malha_transversal_unica(faixas, S, h, cover, mat, h_borda=None, phi0=None, phi_fixo=None, q_min=None):
    """Malha transversal única da associada, uniforme ao longo do comprimento S: a taxa exigida
    (m²/m) é a maior entre as faixas sob os pilares (máx(As,calc; As,mín)/largura, Bastos 1.12.2)
    e a mínima ρmín·h. Com o Ø do projeto, o espaçamento é o que dá a taxa, até 10 cm; abaixo
    disso passa à bitola seguinte (rules.BITOLAS). Espaçamento máximo 20.1 (≤ 2h e ≤ 20 cm) e
    livre mínimo 18.3.2.2. Áreas em m². phi0: Ø de partida (o do projeto); phi_fixo: Ø escolhido
    pelo usuário, usado sem trocar de bitola. q_min: a taxa mínima já calculada (D-3863); None, a de ρmín·h."""
    phi0 = mat.phi if phi0 is None else phi0
    rho = rules.rho_min_material(mat.fck, mat.fyk, mat.gamma_c, mat.gamma_s)
    hb = h if h_borda is None else h_borda
    smax = min(rules.ESPACAMENTO_MAX, 2*hb)
    q_min = rho*h if q_min is None else q_min
    q_fx = [(fx['req_m'], fx['pilar']) for fx in faixas if fx.get('req_m') is not None]
    q_req, gov = max(q_fx+[(q_min, 'mínima')])
    util = max(S-2*cover-(phi_fixo or phi0)/1000, 1e-3)
    bitolas = [phi_fixo] if phi_fixo else [phi0]+[b for b in rules.bitolas() if b > phi0+1e-9]
    escolha = None
    for phi in bitolas:
        ab = rules.area_barra(phi)
        livre_min = max(.02, phi/1000, 1.2*rules.DMAX_AGREGADO)
        s_alvo = min(smax, floor(ab/q_req*100+1e-9)/100)
        n = max(2, ceil(util/max(s_alvo, 1e-3)-1e-9)+1)
        sp = util/(n-1)
        ok_livre = sp-phi/1000 >= livre_min-1e-9
        escolha = dict(phi=phi, n=n, s=sp, As=n*ab, ok=ok_livre and n*ab/S >= q_req-1e-12,
                       livre_min=livre_min)
        if s_alvo >= S_MIN_TRANSVERSAL-1e-9 and ok_livre:
            break
    e = escolha
    motivo = '' if e['ok'] else (f"espaçamento livre {100*(e['s']-e['phi']/1000):.1f} cm < {100*e['livre_min']:.1f} cm "
                                 'mesmo com a maior bitola (aumente h ou a largura)')
    origem = 'armadura mínima' if gov == 'mínima' else f'faixa sob {gov}'+(
        ' (tirante das bielas, 22.6.3)' if any(fx['pilar'] == gov and fx.get('tirante') for fx in faixas) else '')
    texto = (f"malha transversal única: {e['n']} Ø{e['phi']:g} c/{e['s']*100:.1f} cm em todo o comprimento "
             f"({e['As']/S*1e4:.2f} cm²/m ≥ {q_req*1e4:.2f} cm²/m, governada pela {origem}"
             + ('; Ø escolhido no detalhamento' if phi_fixo else
                (f"; Ø aumentado de {phi0:g} para {e['phi']:g} mm para s ≥ {S_MIN_TRANSVERSAL*100:.0f} cm"
                 if e['phi'] > phi0+1e-9 else '')) + ')')
    return dict(n=e['n'], phi=e['phi'], s=e['s'], As=e['As'], req=q_req*S, calc=q_req*S, minimo=q_min*S,
                q_req=q_req, governa=gov, ok=e['ok'], motivo=motivo, s_max=smax, texto=texto)


S_MIN_TRANSVERSAL = .10     # m; espaçamento mínimo antes de passar à bitola seguinte
ALONGADA = 2.              # A/B acima do qual a sapata é tratada como alongada (EST-05; decisão registrada)


def _perfil_da_plataforma_y(forma, n=2001):
    """D-3689 (DIMSAP.LST do TQS): (u, t) da S1 perpendicular a y como o TQS a monta, com a largura da plataforma em y
    (Ypil + 2·colar) no lugar da em x, centrada na plataforma e limitada à base."""
    u = np.linspace(-forma.B/2, forma.B/2, n)
    centro, meia = (forma.px0+forma.px1)/2, forma.plataforma[1]/2
    a0, a1 = max(centro-meia, -forma.B/2), min(centro+meia, forma.B/2)
    esq = np.clip((u+forma.B/2)/max(a0+forma.B/2, 1e-12), 0., 1.) if a0 > -forma.B/2+1e-9 else np.ones(n)
    dir_ = np.clip((forma.B/2-u)/max(forma.B/2-a1, 1e-12), 0., 1.) if a1 < forma.B/2-1e-9 else np.ones(n)
    return u, forma.h0+(forma.h-forma.h0)*np.minimum(esq, dir_)


def _concentracao_ceb70(arm, B, L, p, h, h0, cover, larg, so_calculo=False):
    """Sapata alongada (NBR 6118:2026, 22.6.2.2 a: a tração uniforme na largura «não se aplica [...]
    a sapatas muito alongadas em relação à forma do pilar»): a armadura paralela ao lado menor recebe
    a concentração do CEB-70 (Bastos, 2019, 1.6.5.1, eq. 1.29 e 1.30), uma fração 2W/(A + W) de As na
    faixa W sob o pilar, W = a_p + 2h se o lado menor < a_p + 2h, senão W = lado menor. Como a NBR pede
    a distribuição uniforme (22.6.4.1.1), a taxa da faixa é estendida a toda a largura:
    As,uniforme = As·2A/(A + W), a favor da segurança. Vale quando o lado menor < a_p + 2h ou A/B > 2
    (critério do projeto, auditoria EST-05; o Bastos aceita a distribuição uniforme no Ex. 1, com
    A/B = 1,29, mas o lado menor 2,05 < a_p + 2h = 2,20 m e o CEB-70 já pede a concentração).
    `so_calculo` (D-2439, como o DIMSAP.LST do TQS): o fator multiplica só a As de flexão (`calc`); a mínima
    (ρmín·Ac, 17.3.5.2.1) e o 1/5 da maior ficam sem ele, As = máx(calc·fator; req). A faixa W continua com a taxa
    2W/(A + W)·calc que a concentração pede."""
    if abs(B-L) < 1e-9:
        return
    eixo = 0 if B < L else 1            # barras paralelas ao lado menor: em x se B < L
    curto, A = min(B, L), max(B, L)
    ap = (p.bx, p.by)[1-eixo]           # dimensão do pilar paralela ao lado maior
    faixa = ap+2*h
    if curto >= faixa-1e-9 and A/curto <= ALONGADA+1e-9:
        return
    W = faixa if curto < faixa else curto
    fator = 2*A/(A+W)
    ai = arm[('inferior', eixo)]
    if ai['req'] is None or fator <= 1+1e-9:
        return
    if so_calculo:                      # D-2439: a mínima não se concentra
        novo = max(float(ai.get('calc') or 0.)*fator, ai['req'])
        if novo <= ai['req']+1e-12:
            ai['nota'] = ai.get('nota', '')+(f' Sapata alongada: concentração do CEB-70 (× {fator:.3f}) só na As de '
                                             'flexão, abaixo da mínima (D-2439).')
            ai['ceb70_fator'] = fator
            return
        ai['req'] = novo
    else:
        ai['req'] *= fator
    ai.update(dz.arranjo(ai['req'], larg[eixo], h0, cover, ai['phi']))
    ai['nota'] = ai.get('nota', '')+(f' Sapata alongada: concentração do CEB-70 na faixa W = {W:.3f} m sob o pilar '
                                     f"({'a_p + 2h' if curto < faixa else 'lado menor'}), fração 2W/(A + W) = "
                                     f'{2*W/(A+W):.3f}; a taxa da faixa estendida à largura toda (distribuição uniforme, '
                                     f'22.6.4.1.1): As × 2A/(A + W) = × {fator:.3f} (22.6.2.2 a; Bastos, eq. 1.29/1.30).')
    ai['ceb70_fator'] = fator


def _balanco_faixa(N, centro_carga, Bt, face, borda):
    """Momento no engaste da face do pilar (kN·m) da faixa transversal carregada pela reação do solo
    (`detalhamento.pressao_linear`, só de compressão; t a partir do centro da sapata, e = centro de carga)."""
    a0, a1 = sorted((face, borda))
    if a1-a0 <= 1e-12:
        return 0.
    F, t = dt.resultante_linear(N, Bt, centro_carga, a0, a1)
    return abs(F*(t-face))


def _registrar(det, arm, face, eixo, a, largura, h, cover, mat, B, L, nota, por_metro=False, phi=None, fixo=False):
    """Armadura requerida (m²; por metro se por_metro) → arranjo na largura toda, com o Ø phi
    (padrão: o do projeto). fixo: Ø escolhido no detalhamento (não sobe de bitola, mesmo quando
    igual ao do projeto). largura e h_arr ficam no registro para as opções de arranjo."""
    phi = mat.phi if phi is None else phi
    if a['As'] is None:
        arm[(face, eixo)] = dict(req=None, ok=False, ok_xd=False, nota=nota, n=0, phi=phi, s=0., As=0.)
        return
    fator = largura if por_metro else 1.
    req = max(a['As'], a['As_min'])*fator
    arr = dz.arranjo(req, largura, h, cover, phi)
    phi0 = phi
    if not fixo:
        # Ø automático (não escolhido no detalhamento): passa à bitola seguinte enquanto o espaçamento ficar
        # abaixo de 10 cm, como na malha transversal da associada, sem passar de h/8 (20.1) (auditoria EST-07)
        for prox in (b for b in rules.bitolas() if b > phi+1e-9):
            if arr['s'] >= S_MIN_TRANSVERSAL-1e-9 or prox/1000 > h/8+1e-9:
                break
            arr = dz.arranjo(req, largura, h, cover, prox)
    if arr['phi'] > phi0+1e-9:
        nota += (f"; Ø aumentado de {phi0:g} para {arr['phi']:g} mm para s ≥ {S_MIN_TRANSVERSAL*100:.0f} cm "
                 f"(d calculado com o Ø de projeto, {phi0:g} mm: diferença de {(arr['phi']-phi0)/2:.1f} mm em d)")
    arm[(face, eixo)] = dict(arr, req=req, calc=a['As']*fator, minimo=a['As_min']*fator,
                             x_d=a['x_d'], ok_xd=a['ok'], nota=nota, Md=a['Md'], largura=largura, h_arr=h)


CHAVES_ARRANJO = ('inferior_x', 'inferior_y', 'superior_x', 'superior_y')


def arranjos_escolhidos(project):
    """{chave: Ø (mm)} escolhido no detalhamento para cada malha (materials.arranjos); vazio se
    nada foi escolhido (arranjo automático com o Ø do projeto)."""
    m = project.get('materials') or {}
    return {k: float(v) for k, v in (m.get('arranjos') or {}).items() if k in CHAVES_ARRANJO and v}


def _publico(a):
    return {k: (cm2(v) if k in ('req', 'calc', 'minimo', 'As') else v) for k, v in a.items()}
