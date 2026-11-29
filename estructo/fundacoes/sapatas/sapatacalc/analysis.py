"""Estática espacial, contato e verificações limitadas com fontes explícitas."""
import copy
from .project import validate, fingerprint
from .contact import solve_contact
from . import __version__
from . import design as dz
from . import plate as pl
from . import rules
from . import structure as st
from .settlement import recalque_sapata, layers_of, FONTE_PROFUNDIDADE, rigidez_base_rigida
from . import settlement as stl
from . import bearing as bc
from . import coerencia as cr
from . import forma as fm
from . import admissivel as adm
from math import hypot, log, tan, radians


def transport(N, Hx, Hy, Mx, My, Mz, x, y, z):
    """M_O=M_P+r×F com F=(Hx,Hy,-N). Retorna N,Hx,Hy,Mx,My,Mz."""
    return (N, Hx, Hy, Mx-y*N-z*Hy, My+x*N+z*Hx, Mz+x*Hy-y*Hx)


def resultant(project, case_id):
    columns = {c['id']: c for c in project['columns']}
    case = next(c for c in project['cases'] if c['id'] == case_id)
    total = [0.]*6
    for a in project['actions']:
        if a['case'] == case_id:
            col = columns[a['column']]
            v = transport(*(a[k] for k in ('N', 'Hx', 'Hy', 'Mx', 'My', 'Mz')),
                          col['x'], col['y'], a['z'])
            total = [x+y for x, y in zip(total, v)]
    f = project['footing']
    forma = forma_do_projeto(project)
    own = forma.volume*f['concrete_weight']*case['self_weight_factor']
    total[0] += own
    if forma.trapezoidal and own:
        # plataforma fora do centro (pilar excêntrico): o peso da sapata atua no centroide do volume
        # (auditoria ACO-07); F = (0, 0, −P) em (xc, yc) dá My += P·xc e Mx += −P·yc
        _, _, gx, gy, t = forma.grade()
        xc, yc = float((gx*t).sum()/t.sum()), float((gy*t).sum()/t.sum())
        total[4] += own*xc
        total[3] -= own*yc
    return dict(zip(('N', 'Hx', 'Hy', 'Mx', 'My', 'Mz'), total)), own


def forma_do_projeto(project):
    return fm.forma_de(project['footing'], [dz.pilar_de(c) for c in project['columns']])


def peso_proprio(project, own):
    """Peso próprio da combinação para o campo de pressões: uniforme (kPa) na retangular,
    proporcional à espessura na trapezoidal."""
    f = project['footing']
    if fm.trapezoidal(f):
        forma = forma_do_projeto(project)
        return fm.PesoVariavel(forma, own/forma.volume if forma.volume > 0 else 0.)
    return own/(f['B']*f['L'])


def check(name, state, detail, source='', util=None, escopo=True):
    """Verificação. util: taxa de utilização (solicitação/resistência; > 1 não atende), usada
    para ordenar a governante do lote; só presente quando calculada. escopo=False: verificação
    que o programa não faz (fica «Não verificado» sem tornar o dimensionamento incompleto)."""
    d = dict(verificacao=name, estado=state, detalhe=detail, fonte=source)
    if util is not None:
        d['utilizacao'] = float(util)
    if not escopo:
        d['fora_do_escopo'] = True
    return d


def _settlement_rigid(project, force, W):
    """Recalque médio (≈ sapata rígida) pela pressão média líquida, meio estratificado:
    q = (N + W_reaterro)/A − γ_alívio·Df (N já traz o peso da sapata; auditoria G1)."""
    f = project['footing']
    s = dict(project['settlement'], depth=f['depth'])
    A = f['B']*f['L']
    g_alivio, origem = st.gama_alivio(project)
    q = (force['N']+W)/A-g_alivio*s['depth']
    r = recalque_sapata(f['B'], f['L'], max(q, 0.), layers_of(s), s['depth'], s['max_depth_factor'])
    return dict(q=q, q_bruto=(force['N']+W)/A, reaterro=W, gama_alivio=g_alivio, alivio=g_alivio*s['depth'],
                alivio_origem=origem, centro=r.centro, canto=r.canto,
                medio=r.medio, limite_profundidade=r.limite, limite_regra=r.limite_regra,
                fundo_perfil=r.fundo_perfil, fator_profundidade=r.fator_efetivo,
                parcelas=[dict(descricao=a, topo=b, base=c, E=e, w=w) for a, b, c, e, w in r.parcelas])


def _check_adensamento(project, force, W, w_el, r):
    """1.1.1: recalque por adensamento primário nas camadas com Cc, Cr, e0 e σ′vm, somado ao elástico
    (w_el, mm: médio da sapata rígida ou máximo da placa) e comparado ao recalque admissível."""
    f, sset = project['footing'], project['settlement']
    b = project.get('bearing') or {}
    g_alivio, _ = st.gama_alivio(project)
    q = (force['N']+W)/(f['B']*f['L'])-g_alivio*f['depth']
    gama = b.get('gamma') or g_alivio or 18.
    ad = stl.recalque_adensamento(f['B'], f['L'], q, sset['layers'], f['depth'], gama, b.get('water_depth'))
    r['adensamento'] = dict(ad, q=q, w_elastico=w_el, w_total=w_el+ad['w'])
    tot = w_el+ad['w']
    partes = '; '.join(f"{p['descricao'] or 'camada'} ({p['topo']:.2f} a {p['base']:.2f} m): {p['w']:.2f} mm"
                       for p in ad['parcelas'])
    return check('Recalque por adensamento (ELS)', 'Atende' if tot <= sset['limit'] else 'Não atende',
                 f"w = w_elástico + w_adensamento = {w_el:.2f} + {ad['w']:.2f} = {tot:.2f} mm ≤? "
                 f"{sset['limit']:.2f} mm; adensamento primário sob o centro, com q líquido = {q:.2f} kPa: {partes}. "
                 "σ′v0 pelo γ de cada camada (γ do solo de apoio onde não informado) e γ − γw abaixo do N.A."
                 + (' Avisos: '+'; '.join(ad['avisos'])+'.' if ad['avisos'] else '')
                 + ' Recalque final (o tempo de adensamento não é calculado).',
                 stl.FONTE_ADENSAMENTO+'; limite: '+sset['source'], tot/sset['limit'])


def _rotacao_base(project, force, rs, contato):
    """Rotação (desaprumo ω) da base rígida pelos momentos na base, ELS (0.7.19, auditoria GEO-01,
    GEO-02 e GEO-05). Rigidezes Kx e Ky da base rígida no meio estratificado (settlement.
    rigidez_base_rigida: matriz de flexibilidade de Steinbrenner, o mesmo meio do recalque). Com o
    contato total, θy = My/Ky e θx = Mx/Kx. Com descolamento, o plano de pressões do contato
    q = a + b·x + c·y (contact.solve_contact) dá o giro da base sobre molas só de compressão,
    θy = b/kv e θx = c/kv; escalado pela razão entre a rigidez de molas uniformes (kv·I) e a
    elástica (K), θy = b·Iy/Ky e θx = c·Ix/Kx, que recai na expressão anterior com o contato total.
    Ix = B·L³/12 (giro em torno de x), Iy = L·B³/12."""
    f = project['footing']
    s = dict(project['settlement'], depth=f['depth'])
    k = rigidez_base_rigida(f['B'], f['L'], layers_of(s), s['depth'], rs['limite_profundidade'])
    Ix, Iy = f['B']*f['L']**3/12, f['L']*f['B']**3/12
    total = contato is not None and contato.get('ratio', 1.) >= 1-1e-9
    if contato is None or total:
        tx, ty = force['Mx']/k['Kx'], force['My']/k['Ky']
    else:
        tx, ty = -contato['c']*Ix/k['Kx'], contato['b']*Iy/k['Ky']
    lim = s.get('rotation_limit') or s['distortion_limit']
    return dict(Kx=k['Kx'], Ky=k['Ky'], Kv=k['Kv'], Ix=Ix, Iy=Iy, Mx=force['Mx'], My=force['My'],
                theta_x=tx, theta_y=ty, theta=(tx*tx+ty*ty)**.5, limite=lim,
                contato_total=total or contato is None,
                kv_medio=rs['q']/(rs['medio']/1000) if rs['q'] > 1e-9 and rs['medio'] > 1e-9 else None)


FATOR_VENTO = 1.15   # NBR 6122:2022, 6.3.2: σadm até +15 % com o vento como ação variável principal


def fator_vento(project, case):
    """Majoração do limite admissível na combinação marcada «vento principal» (6.3.2); 1 nas demais e
    no limite de cálculo (a 6.3.3 não é aplicada)."""
    soil = project['soil']
    if not case.get('wind_principal') or soil.get('mode') != 'Admissível':
        return 1.
    return float(soil.get('wind_factor', FATOR_VENTO))


def _tem_vento(case):
    """A combinação tem vento? Pelo nome ou pela origem (combinações do PORLID: «VT …», «Vento …»)."""
    import re
    return bool(re.search(r'vento|\bVT\b', f"{case.get('id', '')} {case.get('source', '')}", re.IGNORECASE))


def _rot_txt(t):
    return f"1/{1/abs(t):.0f}" if abs(t) > 1e-9 else "0"


def _check_rotacao(rs, sset, W):
    fonte = rules.FONTES['rotacao']+'; limite: '+sset['source']
    rot = (rs or {}).get('rotacao')
    if W is None or not rs or rot is None:
        return check('Rotação da base (ELS)', 'Não verificado', 'Sem o perfil de recalques desta combinação não há a '
                     'rigidez à rotação da base.', fonte)
    lim = rot['limite']
    giro = ('contato total: θx = Mx/Kx, θy = My/Ky' if rot['contato_total'] else
            'base com descolamento: θ pelo plano de pressões do contato (molas só de compressão), '
            'θy = b·Iy/Ky, θx = c·Ix/Kx')
    return check('Rotação da base (ELS)', 'Atende' if rot['theta'] <= lim+1e-12 else 'Não atende',
                 f"θ = {_rot_txt(rot['theta'])} (θx = {_rot_txt(rot['theta_x'])} com Mx = {rot['Mx']:.1f} kN·m, "
                 f"θy = {_rot_txt(rot['theta_y'])} com My = {rot['My']:.1f} kN·m); {giro}; rigidezes da base rígida no "
                 f"perfil informado Kx = {rot['Kx']/1000:.1f} e Ky = {rot['Ky']/1000:.1f} MN·m/rad; limite do desaprumo "
                 f"ω ≤ 1/{1/lim:.0f}. Combinação característica.",
                 fonte, rot['theta']/lim)


def _area_positiva(v, B, L):
    """Área (m²) onde o campo nodal v ((ny+1) × (nx+1)) é positivo: cada retângulo da malha em
    dois triângulos, v linear em cada um, fração positiva exata."""
    import numpy as np
    ny, nx = v.shape[0]-1, v.shape[1]-1
    v00, v10, v11, v01 = v[:-1, :-1], v[:-1, 1:], v[1:, 1:], v[1:, :-1]

    def fracao(p, q, r):
        t = np.sort(np.stack([p.ravel(), q.ravel(), r.ravel()], axis=1), axis=1)
        lo, mid, hi = t[:, 0], t[:, 1], t[:, 2]
        out = np.zeros(len(t))
        todos = lo >= 0
        out[todos] = 1.
        um = (~todos) & (mid <= 0) & (hi > 0)          # só o vértice maior é positivo
        out[um] = hi[um]**2/((hi[um]-mid[um])*(hi[um]-lo[um]))
        dois = (~todos) & (mid > 0)                      # só o vértice menor é negativo
        out[dois] = 1.-lo[dois]**2/((mid[dois]-lo[dois])*(hi[dois]-lo[dois]))
        return out
    return float(B/nx*L/ny/2*(fracao(v00, v10, v11).sum()+fracao(v00, v11, v01).sum()))


def _area_comprimida_placa(resumo, sub=8):
    """Área comprimida (m²) da placa com a linha de pressão nula dentro dos elementos (auditoria
    G4). O campo nodal com sinal p = kv·w recebe uma correção afim c₀ + c₁x + c₂y (movimento de
    corpo rígido) tal que a pressão contínua ∫max(p, 0)dA, com p bilinear integrado em sub × sub
    pontos por elemento, reproduza a resultante (N, Mx, My) das reações nodais; a área é então a
    fração positiva exata de p nos triângulos da malha. Remove o viés das molas concentradas nos
    nós (a soma das áreas de influência dos nós ativos erra cerca de meia faixa de elementos) e
    reproduz a solução fechada do contato rígido com kv uniforme. Sem descolamento: B·L."""
    import numpy as np
    nx, ny, B, L = resumo['nx'], resumo['ny'], resumo['B'], resumo['L']
    w = np.asarray(resumo['w'], dtype=float).reshape(ny+1, nx+1)
    if 'kv' not in resumo or 'pressao' not in resumo:
        return _area_positiva(w, B, L)
    if np.all(w > 0):
        return B*L
    p = np.asarray(resumo['kv'], dtype=float).reshape(ny+1, nx+1)*w/1000.     # kPa, com sinal
    xs, ys = np.linspace(-B/2, B/2, nx+1), np.linspace(-L/2, L/2, ny+1)
    fx = np.full(nx+1, B/nx); fx[[0, -1]] /= 2
    fy = np.full(ny+1, L/ny); fy[[0, -1]] /= 2
    R = np.asarray(resumo['pressao'], dtype=float).reshape(ny+1, nx+1)*np.outer(fy, fx)
    gx, gy = np.meshgrid(xs, ys)
    u, v = gx/(B/2), gy/(L/2)                                           # coordenadas normalizadas
    alvo = np.array([R.sum(), (R*u).sum(), (R*v).sum()])
    # pontos de integração: centros de sub × sub subcélulas de cada elemento (bilinear)
    t = (np.arange(sub)+.5)/sub
    i0 = np.repeat(np.arange(nx), sub); s_ = np.tile(t, nx)
    j0 = np.repeat(np.arange(ny), sub); r_ = np.tile(t, ny)
    I, S = i0[None, :], s_[None, :]
    J, Rr = j0[:, None], r_[:, None]
    pq = (p[J, I]*(1-S)*(1-Rr)+p[J, I+1]*S*(1-Rr)+p[J+1, I+1]*S*Rr+p[J+1, I]*(1-S)*Rr).ravel()
    uq = np.broadcast_to(-1+2*(I+S)/nx, pq.reshape(len(j0), len(i0)).shape).ravel()
    vq = np.broadcast_to(-1+2*(J+Rr)/ny, pq.reshape(len(j0), len(i0)).shape).ravel()
    dA = B*L/(nx*ny*sub*sub)
    V = np.stack([np.ones_like(uq), uq, vq])

    def forca(c):
        q = pq+c[0]+c[1]*uq+c[2]*vq
        on = q > 0
        return (V[:, on]*q[on]).sum(axis=1)*dA, on
    c = np.zeros(3)
    escala = max(abs(alvo[0]), 1e-12)
    for _ in range(50):
        F, on = forca(c)
        res = np.linalg.norm(F-alvo)
        if res/escala < 1e-12:
            break
        Jm = (V[:, on] @ V[:, on].T)*dA
        try:
            passo = np.linalg.solve(Jm, alvo-F)
        except np.linalg.LinAlgError:
            break
        for k in range(30):
            cand = c+passo*.5**k
            if np.linalg.norm(forca(cand)[0]-alvo) < res:
                c = cand
                break
        else:
            break
    return _area_positiva(p+c[0]+c[1]*u+c[2]*v, B, L)


def _column_settlements(project, summary):
    """Recalque (mm) da placa no centro de cada pilar (nó mais próximo)."""
    import numpy as np
    from .structure import _coords
    xy = _coords(summary)
    w = np.array(summary['w'])
    out = []
    for col in project['columns']:
        k = int(np.argmin((xy[:, 0]-col['x'])**2+(xy[:, 1]-col['y'])**2))
        out.append((col['id'], col['x'], col['y'], float(w[k])))
    return out


def gama_reaterro_informado(project):
    """γ do reaterro informado na sapata (footing.backfill_gamma, 1.2.1) ou None."""
    return project['footing'].get('backfill_gamma')


def _gama_reaterro(project):
    """γ do reaterro (kN/m³) e a origem: o informado na sapata (footing.backfill_gamma); sem ele,
    o do solo de apoio (bloco bearing) ou o γ do solo escavado do perfil de recalques; None se nenhum
    foi informado."""
    b, s = project.get('bearing'), project.get('settlement')
    g = gama_reaterro_informado(project)
    if g is not None:
        return g, 'γ do reaterro informado'
    if b:
        return b['gamma'], 'γ do solo de apoio'
    if s and s['relief_unit_weight'] > 0:
        return s['relief_unit_weight'], 'γ do solo escavado (perfil de recalques)'
    return None, None


def _peso_reaterro(project, case):
    """(W, motivo): peso do solo sobre a sapata (kN) com o fator de peso próprio da combinação,
    ou (None, motivo) quando faltam Df ou γ e há volume de reaterro (nunca vira zero)."""
    f = project['footing']
    if f['depth'] is None:
        return None, 'Informe a cota de apoio Df (página Sapata) para o peso do reaterro.'
    areas = sum(dz.pilar_de(c).area for c in project['columns'])
    volume = fm.volume_solo_acima(forma_do_projeto(project), f['depth'], areas)
    if volume <= 1e-12:
        return 0., ''
    g, _ = _gama_reaterro(project)
    if g is None:
        return None, ('Informe γ do solo (página Solo e sondagem) para o peso do reaterro sobre a sapata '
                      f'({volume:.3f} m³).')
    return g*volume*case['self_weight_factor'], ''


def _reaterro(project, case):
    """Peso do solo sobre a sapata (kN), com o fator de peso próprio da combinação: na
    retangular γ·(Df − h)·(B·L − Σ área dos pilares), zero se Df ≤ h; na trapezoidal, γ vezes o
    volume entre as faces inclinadas e a superfície (forma.volume_solo_acima)."""
    f, b = project['footing'], project['bearing']
    areas = sum(dz.pilar_de(c).area for c in project['columns'])
    volume = fm.volume_solo_acima(forma_do_projeto(project), f['depth'], areas)
    g = gama_reaterro_informado(project)
    return (b['gamma'] if g is None else g)*volume*case['self_weight_factor']


def _finalidade(case):
    return case.get('finalidade', 'geral')


def _geotecnia(project, case, force, r, tem_calculo, tem_desl=False):
    """Capacidade de carga (equação geral, NBR 6122:2022, 6.2.1.1.1) e deslizamento (6.2.1.1.2)."""
    f, b = project['footing'], project.get('bearing')
    out = []
    H = hypot(force['Hx'], force['Hy'])
    nome_cap = 'Capacidade de carga'
    falta = None
    if not b:
        falta = 'Informe c, φ e γ do solo de apoio (página Solo e sondagem).'
    elif f['depth'] is None:
        falta = 'Informe a cota de apoio Df da sapata (página Sapata).'
    elif force['N'] <= 0:
        falta = 'Resultante vertical de tração: a capacidade de carga não se aplica (verifique o arrancamento).'
    cap = None
    if _finalidade(case) == 'deslizamento':
        # combinação só do deslizamento (permanente × 1/1,2): a capacidade de carga é verificada nas
        # combinações gerais (auditoria ACO-09)
        out.append(check(nome_cap, 'Não aplicável', 'Combinação própria do deslizamento: verificada nas '
                         'combinações gerais.', rules.FONTES['capacidade']))
    elif falta:
        out.append(check(nome_cap, 'Não verificado', falta, rules.FONTES['capacidade']))
    else:
        W = _reaterro(project, case)
        N = force['N']+W
        solo = bc.Solo(b['c'], b['phi'], b['gamma'], b['gamma_sat'], b['water_depth'], b['depth_factors'], b['source'])
        try:
            cap = bc.capacidade(f['B'], f['L'], f['depth'], solo, N, force['Hx'], force['Hy'], force['Mx'], force['My'],
                                rules.GAMMA_W)
        except ValueError as exc:
            out.append(check(nome_cap, 'Não verificado', str(exc), rules.FONTES['capacidade']))
        if cap is not None:
            dados = dict(cap.__dict__, N=N, reaterro=W, Df=f['depth'], fonte=b['source'])
            base = (f"B′ × L′ = {cap.B_ef:.3f} × {cap.L_ef:.3f} m; Nc, Nq, Nγ = {cap.Nc:.2f}, {cap.Nq:.2f}, {cap.Ngama:.2f}; "
                    f"q = {cap.q:.2f} kPa; qult = {cap.qult:.1f} kPa; Rult = {cap.Rult:.1f} kN; N = {N:.1f} kN "
                    f"(inclui reaterro {W:.1f} kN, {_gama_reaterro(project)[1]} = {_gama_reaterro(project)[0]:.1f} kN/m³)")
            if b['water_depth'] is not None and b['water_depth'] < f['depth']:
                base += ('; N total, sem descontar a subpressão u·A (a favor da segurança)')
            if case['nature'] == 'Característica':
                fs = cap.Rult/N
                dados.update(FS=fs, exigido=rules.FSG_ANALITICO)
                ok = fs >= rules.FSG_ANALITICO-1e-12
                util = rules.FSG_ANALITICO/fs
                txt = base+f'; FS = Rult/N = {fs:.2f} ≥? {rules.FSG_ANALITICO:.2f}'
            else:
                rd = cap.Rult/rules.GAMMA_M_ANALITICO
                dados.update(Rd=rd, gamma_m=rules.GAMMA_M_ANALITICO)
                ok = N <= rd+1e-9
                util = N/rd
                txt = base+f'; Rd = Rult/{rules.GAMMA_M_ANALITICO:.2f} = {rd:.1f} kN ≥? Nd'
            if cap.avisos:
                txt += '. Avisos: '+' '.join(cap.avisos)
            r['bearing'] = dados
            out.append(check(nome_cap, 'Atende' if ok else 'Não atende', txt+'.',
                             rules.FONTES['capacidade']+'; parâmetros: '+b['source'], util))
    if H > 1e-12:
        nome = 'Deslizamento na base'
        sem_desl = ('Sem combinação de deslizamento: a parcela favorável do peso deve entrar × 1/1,2 '
                    '(NBR 6122:2022, 6.2.1.1.2), e as combinações gerais (permanente × 1,4 ou × 1,0) não servem '
                    'para o deslizamento. Gere as combinações de deslizamento (casos G e Q separados) ou marque '
                    'um caso de cálculo com a finalidade «deslizamento».')
        if tem_desl and _finalidade(case) != 'deslizamento':
            out.append(check(nome, 'Não aplicável', 'Verificado nas combinações de deslizamento '
                             '(permanente favorável minorada).', rules.FONTES['deslizamento']))
        elif case['nature'] == 'Característica':
            out.append(check(nome, 'Não aplicável' if tem_desl else 'Não verificado',
                             'Verificado nas combinações de deslizamento.' if tem_desl else sem_desl,
                             rules.FONTES['deslizamento']))
        elif _finalidade(case) != 'deslizamento':
            out.append(check(nome, 'Não verificado', sem_desl, rules.FONTES['deslizamento']))
        elif falta and (not b or f['depth'] is None):
            out.append(check(nome, 'Não verificado', falta, rules.FONTES['deslizamento']))
        elif force['N'] <= 0:
            out.append(check(nome, 'Não atende', 'Resultante de tração: não há atrito na base.', rules.FONTES['deslizamento']))
        elif case['self_weight_factor'] > 1/1.2+1e-9:
            # TST-03: com o peso majorado a resistência por atrito cresce na mesma proporção (contra a segurança)
            out.append(check(nome, 'Não verificado',
                             f"Combinação de deslizamento com o peso próprio × {case['self_weight_factor']:.3f} > 1/1,2: "
                             'a parcela favorável do peso deve ser minorada (NBR 6122:2022, 6.2.1.1.2), e as ações '
                             'permanentes dos pilares também; refaça a combinação com G × 1/1,2.', rules.FONTES['deslizamento']))
        else:
            normal = _normal_efetiva(project, case, force)
            if normal.get('erro'):
                out.append(check(nome, 'Não verificado', normal['erro'], rules.FONTES['deslizamento']))
                return _torcao(project, case, force, r, tem_desl, out)
            N = normal['N_ef']
            if N <= 0:
                out.append(check(nome, 'Não atende', f"Normal efetiva N′ = {N:.1f} kN ≤ 0 (subpressão "
                                 f"{normal['U']:.1f} kN): não há atrito na base.", rules.FONTES['deslizamento']))
                return _torcao(project, case, force, r, tem_desl, out)
            ex, ey = force['My']/N, -force['Mx']/N
            area = max(f['B']-2*abs(ex), 0.)*max(f['L']-2*abs(ey), 0.)
            g_m = rules.GAMMA_M_DESLIZAMENTO
            # adesão ca = α·c na interface concreto-solo (auditoria GEO-06): α = 2/3 por padrão (Bowles, 1996,
            # cap. 4; Das, ca entre 0,5c e 1,0c em argilas), editável em bearing.adhesion_factor
            alfa = b.get('adhesion_factor', ADESAO_PADRAO)
            rd = (N*tan(radians(b['phi']))+alfa*b['c']*area)/g_m
            r['sliding'] = dict(H=H, N=N, A_ef=area, Rd=rd, N_total=normal['N_total'],
                                reaterro=normal['W'], subpressao=normal['U'], alfa_adesao=alfa)
            agua = (f"; subpressão u·A = γw·(Df − zw)·B·L = {normal['U']:.1f} kN descontada e reaterro com "
                    "γsat abaixo do N.A. (equivale a γ′ no reaterro e empuxo no concreto)" if normal['U'] > 0 else '')
            out.append(check(nome, 'Atende' if H <= rd+1e-9 else 'Não atende',
                             f"Hd = {H:.1f} kN ≤? Rd = (N′·tg φ′ + α·c′·A′)/γ = {rd:.1f} kN, γ = {g_m:.1f} "
                             f"(NBR 6122:2022, 6.2.1.1.2); N′ = N + W_reaterro − u·A = {N:.1f} kN "
                             f"(N = {force['N']:.1f} kN, reaterro {normal['W']:.1f} kN{agua}), A′ = {area:.3f} m²; "
                             f"δ = φ′ e adesão ca = α·c′ com α = {alfa:.2f} (Bowles, 1996, cap. 4). Cargas, peso próprio e reaterro entram como na "
                             "combinação (fator de peso próprio da combinação); nenhum fator adicional é aplicado "
                             "aqui às parcelas favoráveis — a minoração delas deve vir das combinações de deslizamento.",
                             rules.FONTES['deslizamento']+'; parâmetros: '+b['source'], H/rd if rd > 0 else None))
    return _torcao(project, case, force, r, tem_desl, out)


ADESAO_PADRAO = 2/3     # α da adesão no deslizamento (GEO-06; ca = α·c, Bowles, 1996)


def distancia_media_retangulo(a, b):
    """r̄ = (1/A)∫r dA: distância média ao centro de um retângulo a × b (m). Por quadrante p × q
    (p = a/2, q = b/2, d = √(p² + q²)): ∫∫r dA = [2pqd + p³·ln((q + d)/p) + q³·ln((p + d)/q)]/6."""
    if a <= 0 or b <= 0:
        return 0.
    p, q = a/2, b/2
    d = (p*p+q*q)**.5
    return (2*p*q*d+p**3*log((q+d)/p)+q**3*log((p+d)/q))/6/(p*q)


def resistencia_atrito(project, case, force):
    """Hu = Rd = (N′·tg φ′ + α·c′·A′)/γm na área efetiva de Meyerhof B′ × L′ (a mesma do
    deslizamento, NBR 6122:2022, 6.2.1.1.2) e o centro dessa área (ex, ey). dict ou o motivo (str)."""
    f, b = project['footing'], project.get('bearing')
    if not b or f['depth'] is None:
        return 'Informe c, φ e γ do solo de apoio e a cota de apoio Df.'
    if force['N'] <= 0:
        return 'Resultante de tração: não há atrito na base.'
    normal = _normal_efetiva(project, case, force)
    if normal.get('erro'):
        return normal['erro']
    N = normal['N_ef']
    if N <= 0:
        return f"Normal efetiva N′ = {N:.1f} kN ≤ 0: não há atrito na base."
    ex, ey = force['My']/N, -force['Mx']/N
    Bl, Ll = max(f['B']-2*abs(ex), 0.), max(f['L']-2*abs(ey), 0.)
    alfa = b.get('adhesion_factor', ADESAO_PADRAO)
    rd = (N*tan(radians(b['phi']))+alfa*b['c']*Bl*Ll)/rules.GAMMA_M_DESLIZAMENTO
    return dict(Rd=rd, N=N, ex=ex, ey=ey, B=Bl, L=Ll)


def _torcao(project, case, force, r, tem_desl, out):
    """Torção Mz na interface sapata-solo (1.1.1): atrito plástico uniforme τu = Hu/A′ na área
    efetiva; torção resistente Tu = Hu·r̄ (r̄ = distância média ao centro de A′) e interação linear
    H/Hu + |Mz′|/Tu ≤ 1, com Mz′ transportado ao centro de A′. A curva de interação do atrito
    plástico é convexa e passa por (Hu, 0) e (0, Tu), então a reta fica a favor da segurança. Como o
    deslizamento, só nas combinações de deslizamento (permanente favorável × 1/1,2)."""
    if abs(force['Mz']) <= 1e-12:
        return out
    nome, fonte = 'Torção da interface (Mz)', rules.FONTES['torcao']
    fin = _finalidade(case)
    if fin != 'deslizamento':
        out.append(check(nome, 'Não aplicável' if tem_desl else 'Não verificado',
                         'Verificada nas combinações de deslizamento (permanente favorável minorada).' if tem_desl
                         else f"Mz = {force['Mz']:.1f} kN·m sem combinação de deslizamento: a torção é resistida pelo "
                              'mesmo atrito da base e precisa da parcela favorável do peso × 1/1,2 (NBR 6122:2022, '
                              '6.2.1.1.2); gere as combinações de deslizamento.', fonte))
        return out
    if case['self_weight_factor'] > 1/1.2+1e-9:
        out.append(check(nome, 'Não verificado', f"Combinação de deslizamento com o peso próprio × "
                         f"{case['self_weight_factor']:.3f} > 1/1,2: refaça a combinação com G × 1/1,2.", fonte))
        return out
    res = resistencia_atrito(project, case, force)
    if isinstance(res, str):
        out.append(check(nome, 'Não atende' if 'não há atrito' in res else 'Não verificado', res, fonte))
        return out
    H = hypot(force['Hx'], force['Hy'])
    rbar = distancia_media_retangulo(res['B'], res['L'])
    mz = force['Mz']-res['ex']*force['Hy']+res['ey']*force['Hx']
    tu = res['Rd']*rbar
    if tu <= 0:
        out.append(check(nome, 'Não atende', 'Área efetiva nula: não há atrito para a torção.', fonte))
        return out
    util = H/res['Rd']+abs(mz)/tu
    r['torcao'] = dict(Mz=force['Mz'], Mz_c=mz, H=H, Hu=res['Rd'], r_medio=rbar, Tu=tu, util=util,
                       B_ef=res['B'], L_ef=res['L'])
    out.append(check(nome, 'Atende' if util <= 1+1e-9 else 'Não atende',
                     f"H/Hu + |Mz′|/Tu = {H:.1f}/{res['Rd']:.1f} + {abs(mz):.1f}/{tu:.1f} = {util:.3f} ≤? 1; "
                     f"Hu = (N′·tg φ′ + α·c′·A′)/γ = {res['Rd']:.1f} kN (o mesmo do deslizamento), Tu = Hu·r̄ com "
                     f"r̄ = {rbar:.3f} m, distância média ao centro da área efetiva {res['B']:.3f} × {res['L']:.3f} m; "
                     f"Mz′ = Mz − ex·Hy + ey·Hx = {mz:.1f} kN·m no centro dessa área. Atrito plástico uniforme e "
                     'interação linear, a favor da segurança (critério do programa).', fonte, util))
    return out


def _normal_efetiva(project, case, force):
    """Normal efetiva na base para o atrito (auditoria G3): N′ = N + W − u·A, com W o reaterro
    (γ acima do N.A. e γsat abaixo, fator de peso próprio da combinação) e u = γw·(Df − zw) na
    área B·L quando o N.A. está acima da base (γw = rules.GAMMA_W, sem fator). Equivale a γ′ no
    reaterro submerso mais o empuxo no concreto (equilíbrio da sapata isolada)."""
    f, b = project['footing'], project['bearing']
    Df, zw = f['depth'], b['water_depth']
    areas = sum(dz.pilar_de(c).area for c in project['columns'])
    forma = forma_do_projeto(project)
    V = fm.volume_solo_acima(forma, Df, areas)
    V_sub, U = 0., 0.
    if zw is not None and zw < Df:
        z = max(zw, 0.)
        V_sub = fm.volume_solo_acima(forma, Df-z, areas)
        U = rules.GAMMA_W*(Df-z)*f['B']*f['L']
    if V_sub > 1e-12 and b['gamma_sat'] is None:
        return dict(erro="N.A. acima do topo da sapata: informe γsat do solo para o reaterro submerso.")
    gsat = b['gamma_sat'] if V_sub > 1e-12 else 0.
    g_r = gama_reaterro_informado(project)
    W = ((b['gamma'] if g_r is None else g_r)*(V-V_sub)+gsat*V_sub)*case['self_weight_factor']
    N_total = force['N']+W
    return dict(N_total=N_total, W=W, U=U, N_ef=N_total-U)


def _state(checks):
    """Pior verificação; as «Não verificado» fora do escopo do programa não contam (o estado
    «ATENDE NO DOMÍNIO IMPLEMENTADO» já diz que elas ficam de fora)."""
    estados = {c['estado'] for c in checks if not c.get('fora_do_escopo')}
    if 'Não atende' in estados:
        return 'NÃO ATENDE'
    if 'Não verificado' in estados:
        return 'DIMENSIONAMENTO INCOMPLETO'
    return 'ATENDE NO DOMÍNIO IMPLEMENTADO'


ENVOLTORIA_MOLAS_FONTE = ('Envoltória de molas: análise repetida com kv × fator mínimo e kv × fator máximo, '
                          'a verificação mais desfavorável governa (sensibilidade ao kv, prática recomendada '
                          'pela ACI 336.2R e por Bowles, 1996; seções não conferidas nesta etapa)')


def analyze(project):
    """Análise de todas as combinações. Na placa sobre molas com a envoltória de molas
    (plate.kv_min_factor e kv_max_factor), repete a análise com kv × mínimo e kv × máximo e
    combina as três (_envoltoria)."""
    validate(project)
    base_do_usuario = project
    if any(project['soil'].get(k) for k in ('auto', 'bearing_auto', 'settlement_auto')):
        # tensão admissível e parâmetros do solo pela sondagem para a geometria atual
        project = adm.atualizar(copy.deepcopy(project))
    motivo = None
    if project.get('contact_auto'):
        project = copy.deepcopy(project)
        motivo = st.resolver_modelo(project)
    # variantes «(N resist.)» das combinações favoráveis em que o N da variável entrou × 1,0 (0.7.26)
    project, variantes = cr.expandir(project)
    kv_memo = {}        # kv dos nós: o mesmo nos cenários da envoltória e na classificação

    def rodar(project):
        base = _analisar(project, 1., kv_memo)
        base['variantes'] = variantes
        if motivo:
            base['model'] = 'Modelo automático. ' + motivo + ' ' + base['model']
        pl_ = project['plate']
        if project['rigid_contact'] or pl_.get('kv_min_factor') is None:
            return base
        fatores = (1., pl_['kv_min_factor'], pl_['kv_max_factor'])
        return _envoltoria(base, [base] + [_analisar(project, k, kv_memo) for k in fatores[1:]], fatores, project)
    out = rodar(project)
    # bitola que o detalhamento adota (a da combinação que governa cada malha, já subida para s ≥ 10 cm)
    # vale para todas as combinações, a altura útil, a ancoragem e a auditoria (0.7.27)
    for _ in range(3):
        auto = bitolas_auto(project, out)
        if not auto:
            break
        project = copy.deepcopy(project)
        project['materials']['arranjos'] = {**(project['materials'].get('arranjos') or {}), **auto}
        out = rodar(project)
        out['bitolas_auto'] = {**out.get('bitolas_auto', {}), **auto}
    # Estructo (fatia «ancoragem que não fecha», 28/11/2026; desligado no app): malha automática cuja ancoragem não
    # cabe (ℓb,nec > comprimento disponível) passa à bitola menor seguinte, mantida a área exigida: ℓb = (Ø/4)·fyd/fbd
    # (9.4.2.4) cai com Ø e o comprimento disponível não depende dele; tenta até a menor bitola com arranjo possível
    if (project.get('materials') or {}).get('ancoragem_reduz_phi'):
        escolhidos = set(st.arranjos_escolhidos(base_do_usuario))
        antes, trocadas = dict(project['materials'].get('arranjos') or {}), {}
        auto_antes = out.get('bitolas_auto')
        for _ in range(len(rules.BITOLAS)):
            menores = bitolas_ancoragem(out, escolhidos, project['footing']['cover'])
            if not menores:
                break
            project = copy.deepcopy(project)
            project['materials']['arranjos'] = {**(project['materials'].get('arranjos') or {}), **menores}
            out = rodar(project)
            trocadas.update(menores)
        # a troca só fica onde a ancoragem passou a caber: se nem a menor bitola possível fecha, volta à de antes (o
        # detalhe não muda sem ganho; a verificação segue «Não atende» para o engenheiro decidir: largura da faixa,
        # gancho ou altura)
        sem_ganho = set(trocadas) & falhas_de_ancoragem(out)
        if sem_ganho:
            project = copy.deepcopy(project)
            arr = project['materials']['arranjos']
            for k in sem_ganho:
                trocadas.pop(k)
                if k in antes:
                    arr[k] = antes[k]
                else:
                    arr.pop(k, None)
            out = rodar(project)
        if trocadas:
            out['bitolas_ancoragem'] = trocadas
        if auto_antes:
            out['bitolas_auto'] = auto_antes
    if project.get('materials') and project['materials'].get('arranjos'):
        out['arranjos'] = dict(project['materials']['arranjos'])
    return out


def falhas_de_ancoragem(analise):
    """Malhas («face_eixo») cuja ancoragem não cabe (`ok_lb` falso) em alguma combinação de cálculo."""
    return {f"{a.get('face')}_{a.get('eixo')}" for r in analise.get('results') or []
            for a in (r.get('design') or {}).get('ancoragem') or []
            if a.get('eta1') is not None and not a.get('ok_lb', True)}


def bitolas_ancoragem(analise, escolhidos, cover):
    """{malha: Ø menor} das malhas não escolhidas pelo usuário em que a ancoragem não cabe em alguma combinação de
    cálculo (`ok_lb` falso) e que têm bitola menor na lista permitida com arranjo possível (espaçamento livre
    18.3.2.2, `design.arranjo`) para a MAIOR área exigida entre as combinações (a envoltória é que vai ao detalhe)."""
    falha, pior = set(), {}
    for r in analise.get('results') or []:
        det = r.get('design') or {}
        arm = det.get('armaduras') or {}
        for k, ai in arm.items():
            if k not in pior or ai['req'] > pior[k]['req']:
                pior[k] = ai
        for a in det.get('ancoragem') or []:
            k = f"{a.get('face')}_{a.get('eixo')}"
            if a.get('eta1') is not None and not a.get('ok_lb', True) and k not in escolhidos and k in arm:
                falha.add(k)
    saida = {}
    for k in falha:
        ai = pior[k]
        menores = [b for b in rules.bitolas() if b < float(ai['phi']) - 1e-9 and (
            not ai.get('largura') or dz.arranjo(ai['req'] * 1e-4, ai['largura'], ai.get('h_arr') or 1., cover,
                                                b)['ok'])]
        if menores:
            saida[k] = max(menores)
    return saida


def bitolas_auto(project, analise):
    """{malha: Ø} das malhas sem bitola escolhida em que a combinação de maior As exigida subiu a
    bitola (espaçamento < 10 cm com a do projeto): o detalhamento usa essa bitola."""
    m = project.get('materials')
    if not m:
        return {}
    escolha = st.arranjos_escolhidos(project)
    pior = {}
    for r in analise['results']:
        for k, a in ((r.get('design') or {}).get('armaduras') or {}).items():
            if a.get('req') and (k not in pior or a['req'] > pior[k]['req']):
                pior[k] = a
    return {k: float(a['phi']) for k, a in pior.items()
            if k in st.CHAVES_ARRANJO and k not in escolha and abs(a['phi']-m['bar_diameter']) > 1e-9}


def projeto_da_analise(project, analise):
    """O projeto como a análise o viu: variantes «(N resist.)» e bitolas adotadas por malha."""
    p = cr.com_variantes(project, analise)
    arr = (analise or {}).get('arranjos')
    if arr and p.get('materials') and (p['materials'].get('arranjos') or {}) != arr:
        p = dict(p, materials=dict(p['materials'], arranjos=dict(arr)))
    return p


def _fmt_fator(k):
    return f'{k:.2f}'.replace('.', ',')


def _envoltoria(base, cenarios, fatores, project=None):
    """Por combinação: cada verificação (pelo nome e pela ordem de ocorrência) fica com o estado
    mais grave entre os cenários e, no empate, a maior utilização; o detalhe ganha o fator de kv.
    Armaduras: cada posição fica com a do cenário de maior As exigida. Recalque: o do cenário de
    maior recalque máximo. A placa exibida é a do kv nominal."""
    import copy
    ordem = ('Não aplicável', 'Atende', 'Não verificado', 'Não atende')
    out = copy.deepcopy(base)
    for i, r in enumerate(out['results']):
        rs = [c['results'][i] for c in cenarios]
        def chave(k):
            return (ordem.index(k['estado']) if k['estado'] in ordem else 0, k.get('utilizacao') or 0.)
        por_nome = []
        for rr, fat in zip(rs, fatores):
            cont = {}
            m = {}
            for k in rr['checks']:
                j = cont.get(k['verificacao'], 0)
                cont[k['verificacao']] = j+1
                m[(k['verificacao'], j)] = k
            por_nome.append(m)
        chaves = list(por_nome[0])
        for m in por_nome[1:]:
            chaves += [c for c in m if c not in chaves]
        checks = []
        for c in chaves:
            cand = [(m[c], fat) for m, fat in zip(por_nome, fatores) if c in m]
            k, fat = max(cand, key=lambda t: chave(t[0]))
            k = dict(k)
            if len(cand) > 1 and fat != 1. and k['estado'] != 'Não aplicável':
                k['detalhe'] = f'[governa kv × {_fmt_fator(fat)}] ' + k['detalhe']
            checks.append(k)
        r['checks'] = checks
        dets = [rr.get('design') for rr in rs]
        if all(dets):
            d = copy.deepcopy(dets[0])
            arm = d.get('armaduras') or {}
            for key in arm:
                cands = [(dd['armaduras'][key], fat) for dd, fat in zip(dets, fatores)
                         if key in (dd.get('armaduras') or {})]
                a, fat = max(cands, key=lambda t: (t[0].get('req') or 0., t[0].get('As') or 0.))
                arm[key] = dict(copy.deepcopy(a), kv_fator=fat)
            # armadura transversal (0.7.0): por pilar (punção) e por lado (cortante), a de mais aço
            for lista, ident, peso in (
                    ('armadura_puncao', lambda a: a['pilar'], lambda a: (a['n'], a['Asw_ef'])),
                    ('estribos', lambda a: (a['pilar'], a['eixo'], a['lado']),
                     lambda a: (a['Asw_s_ef']*abs(a['fim']-a['inicio']), a['ramos']))):
                escolha = {}
                for dd, fat in zip(dets, fatores):
                    for a in dd.get(lista) or []:
                        k = ident(a)
                        if k not in escolha or peso(a) > peso(escolha[k][0]):
                            escolha[k] = (a, fat)
                d[lista] = [dict(copy.deepcopy(a), kv_fator=fat) for a, fat in escolha.values()]
            # malha única: uma grade que atende às exigências dos três cenários
            dem = dict(puncao=[a for dd in dets for a in dd.get('armadura_puncao') or []],
                       cortante=[e for dd in dets for e in dd.get('estribos') or []])
            d['demandas_transversais'] = copy.deepcopy(dem)
            if project is not None and any(dd.get('malha_estribos') for dd in dets):
                from .structure import malha_do_projeto
                d['malha_estribos'] = malha_do_projeto(project, dem['puncao'], dem['cortante'])
            r['design'] = d
        sets = [(rr.get('settlement') or {}).get('wmax') for rr in rs]
        if all(v is not None for v in sets):
            j = max(range(len(rs)), key=lambda t: sets[t])
            r['settlement'] = dict(copy.deepcopy(rs[j]['settlement']), kv_fator=fatores[j])
        qs = [rr.get('q_solo') for rr in rs]
        if all(v is not None for v in qs):
            r['q_solo'] = max(qs)
        r['envoltoria_molas'] = [dict(fator=fat, wmax=(rr.get('settlement') or {}).get('wmax'),
                                      qmax=max(rr['plate']['pressao']) if rr.get('plate') else None,
                                      estado=rr['global_state']) for rr, fat in zip(rs, fatores)]
        r['global_state'] = _state(checks)
    out['model'] += (f' Envoltória de molas: kv × {_fmt_fator(fatores[1])}, × 1,00 e × {_fmt_fator(fatores[2])}.')
    out['envoltoria_molas'] = dict(fatores=list(fatores), fonte=ENVOLTORIA_MOLAS_FONTE)
    return out


def _analisar(project, kv_fator=1., kv_memo=None):
    f, soil = project['footing'], project['soil']
    natures = {c['nature'] for c in project['cases']}
    rigid = project['rigid_contact']
    kv_memo = {} if kv_memo is None else kv_memo

    def kv_base():
        # o cálculo do kv (recalque de Steinbrenner em cada nó) é o mais caro da placa: uma vez só
        if 'kv' not in kv_memo:
            malha_kv = pl.malha_para(f['B'], f['L'], project['plate']['elements'])
            kv_memo['kv'] = st.kv_nos(project, malha_kv, malha_kv.coordenadas())
        return kv_memo['kv']

    kv_cache = kv_memo          # kv nominal: a placa preenche o mesmo memo (kv e fatorações)
    if not rigid and kv_fator != 1.:
        kv0, origem0 = kv_base()
        kv_cache = {'kv': (None, origem0) if kv0 is None else
                    (kv0*kv_fator, f'{origem0}; × {_fmt_fator(kv_fator)} (envoltória de molas)')}
    stiffness = None
    if len(project['columns']) > 1 and project.get('materials'):
        kv, _ = kv_base()
        stiffness = st.classificar_rigidez(project, None if kv is None else float(kv.mean()))
    tem_desl = any(_finalidade(c) == 'deslizamento' for c in project['cases'])
    so_desl = ('Área comprimida mínima', 'Pressão de borda × limite informado')
    results = []
    for case in project['cases']:
        desl = _finalidade(case) == 'deslizamento'
        force, own = resultant(project, case['id'])
        r = dict(case=case['id'], nature=case['nature'], force=force, self_weight=own,
                 contact=None, plate=None, design=None, settlement=None, bearing=None, sliding=None,
                 checks=[], error=None)
        checks = r['checks']
        field = None
        minimum = 2/3 if case['nature'] == 'Característica' else .5
        try:
            if rigid:
                contact = solve_contact(f['B'], f['L'], force['N'], force['Mx'], force['My'])
                r['contact'] = contact.to_dict()
                field = dz.CampoRigido(contact, f['B'], f['L'], peso_proprio(project, own))
                ratio, qmax = contact.ratio, contact.qmax
                checks.append(check('Equilíbrio do contato', 'Atende', f'Resíduo normalizado {contact.residual:.3e}.', 'Integração exata de pressão afim sobre polígono ativo.'))
            else:
                rp = st.analisar_placa(project, case['id'], own, kv_cache)
                if 'erro' in rp:
                    raise ValueError('Placa sobre molas: '+rp['erro'])
                r['plate'] = st.resumo_placa(rp)
                if case['nature'] == 'Característica' and project.get('settlement'):
                    # recalque com o alívio de escavação γ·Df (G5); pressões e esforços seguem brutos
                    rs_ = st.analisar_placa_recalque(project, case['id'], own, kv_cache)
                    if 'erro' not in rs_:
                        r['plate']['w_recalque'] = st.resumo_placa(rs_)['w']
                field = rp['campo']
                r['plate']['area_contato_nos'] = r['plate']['area_contato']
                r['plate']['area_contato'] = _area_comprimida_placa(r['plate'])
                ratio = r['plate']['area_contato']/(f['B']*f['L'])
                qmax = max(r['plate']['pressao'])
                res = abs(r['plate']['reacao']-r['plate']['carga'])/max(r['plate']['carga'], 1e-9)
                conv = r['plate'].get('convergiu', True)
                checks.append(check('Equilíbrio do contato',
                    'Não verificado' if not conv else 'Atende' if res < 1e-6 else 'Não atende',
                    (f'O contato da placa não convergiu em {r["plate"]["iteracoes"]} iterações (as molas ativas não '
                     'estabilizaram): resultados da placa não confiáveis; confira cargas, kv e malha. ' if not conv else '')
                    + f'Placa sobre molas só de compressão: reação {r["plate"]["reacao"]:.3f} kN para carga {r["plate"]["carga"]:.3f} kN '
                    f'(resíduo {res:.1e}); {r["plate"]["iteracoes"]} iterações de contato. {r["plate"]["kv_origem"]}.',
                    rules.FONTES['wood_armer'].split(':')[0]+'; Winkler com molas calibradas'))
            checks.append(check('Área comprimida mínima', 'Atende' if ratio >= minimum else 'Não atende',
                f'Área {100*ratio:.3f}%; mínimo exigido {100*minimum:.3f}% '
                + ('(contato rígido, ' if rigid else '(placa: linha de pressão nula interpolada nos elementos, ')
                + 'sem o reaterro, a favor da segurança). Tombamento (NBR 6122:2022, 6.2.1.1.2: peso favorável '
                '× 1/1,2, γf = 1,4; sem verificação explícita aqui): a área mínima implica FS = (B/2)/e ≥ 1,80 '
                'nas características e ≥ 1,50 nas de cálculo (excentricidade numa direção); na combinação de '
                'cálculo favorável (G × 1,0) a área ≥ 50 % é mais restritiva que o tombamento da 6122 — sem '
                'combinação favorável o tombamento não fica coberto. A majoração da NBR 6122:2022, 6.3.2 '
                '(tensão admissível até +15 % com o vento como ação variável principal, FSg ≥ 1,6; até +30 % em '
                'galpões industriais, torres, reservatórios, silos e tanques) só entra na pressão de borda das '
                'combinações marcadas «vento principal»; a 6.3.3 (tensão resistente de cálculo até +10 %) não é '
                'aplicada, a favor da segurança. A exigência de área 100 % comprimida sob as '
                'permanentes é de literatura, não da NBR 6122 (7.6), e não é verificada.',
                'NBR 6122:2022, 7.6.2; p. 24 / PDF 43 do acervo.', minimum/ratio if ratio > 0 else None))
            nome_p = 'Pressão de borda × limite informado'
            if not (soil['limit'] > 0 and soil['source'].strip()):
                checks.append(check(nome_p, 'Não verificado', 'Informe limite e fonte com natureza compatível com a combinação.'))
            elif case['nature'] != soil['nature']:
                if soil['nature'] in natures:
                    checks.append(check(nome_p, 'Não aplicável',
                        f"Limite {soil['mode'].lower()} ({soil['nature'].lower()}): comparado nas combinações "
                        f"de natureza {soil['nature'].lower()}."))
                else:
                    checks.append(check(nome_p, 'Não verificado',
                        f"Nenhuma combinação de natureza {soil['nature'].lower()}, a do limite informado."))
            else:
                W, falta_w = _peso_reaterro(project, case)
                if W is None:
                    checks.append(check(nome_p, 'Não verificado', falta_w+' A pressão comparada é bruta, com o '
                                        'reaterro, como na capacidade de carga.'))
                else:
                    if rigid:
                        cs = solve_contact(f['B'], f['L'], force['N']+W, force['Mx'], force['My'])
                        r['contact_solo'] = cs.to_dict()
                        q_solo = cs.qmax
                        modo = 'contato rígido com N + W'
                    else:
                        q_solo = qmax+W/(f['B']*f['L'])
                        modo = ('pico nodal da placa (conservador: o kv calibrado é maior nos cantos) + W/(B·L)')
                    r['q_solo'] = q_solo
                    fv = fator_vento(project, case)
                    limite = soil['limit']*fv
                    if fv > 1:
                        txt_lim = (f'limite {fv:.2f} × {soil["limit"]:.3f} = {limite:.3f} kPa (vento como ação '
                                   f'variável principal, NBR 6122:2022, 6.3.2: FSg ≥ 1,6 na capacidade de carga'
                                   + ('; acima de 1,15 só em galpões industriais, torres, reservatórios, silos e '
                                      'tanques' if fv > FATOR_VENTO+1e-9 else '') + ')')
                    elif case.get('wind_principal'):
                        txt_lim = (f'limite {soil["limit"]:.3f} kPa (combinação marcada «vento principal», mas a '
                                   'majoração da 6.3.2 vale só para a tensão admissível; a 6.3.3 não é aplicada)')
                    else:
                        txt_lim = f'limite {soil["limit"]:.3f} kPa'
                    checks.append(check(nome_p, 'Atende' if q_solo <= limite else 'Não atende',
                        f'Pressão bruta {q_solo:.3f} kPa ({modo}; cargas, peso próprio e reaterro {W:.1f} kN, este '
                        f'admitido centrado — mesma convenção da capacidade de carga: o limite informado deve ser '
                        f'bruto); {txt_lim}. Aplicabilidade do limite depende do laudo informado.',
                        'NBR 6122:2022, 7.6.2' + (', 6.3.2' if fv > 1 else '') + ' + parâmetro externo: '
                        + soil['source'], q_solo/limite))
        except ValueError as exc:
            r['error'] = str(exc)
            checks.append(check('Contato', 'Não verificado', str(exc)))
        boxes = [dz.pilar_de(c) for c in project['columns']]
        if len(boxes) == 1:
            col = boxes[0]
            cl = st.classificar_isolada(f['B'], f['L'], col, f['h'])
            r['classification'] = cl['classificacao']
            r['height_required'] = cl['h_min']
        else:
            cl = st.classificar_associada(f['B'], f['L'], boxes, f['h'])
            r['classification'] = cl['classificacao']
            r['height_required'] = cl['h_min']
        # hipótese de distribuição plana
        if not rigid:
            checks.append(check('Distribuição das pressões', 'Atende', 'Calculada pela placa sobre molas (não admite distribuição plana).', rules.FONTES['flexivel']))
        elif len(boxes) == 1:
            if r['classification'] == 'Rígida':
                checks.append(check('Distribuição das pressões', 'Atende', 'Sapata rígida: distribuição plana admitida (22.6.1).', rules.FONTES['classificacao']))
            else:
                checks.append(check('Distribuição das pressões', 'Não verificado', 'Sapata flexível: a distribuição plana deve ser revista; use o modelo de placa.', rules.FONTES['flexivel']))
        elif stiffness is None:
            checks.append(check('Distribuição das pressões', 'Não verificado', 'Associada no modelo rígido: para conferir a rigidez relativa informe materiais e kv (ou o perfil do solo).', rules.FONTES['aci336']))
        else:
            s_ = stiffness
            checks.append(check('Distribuição das pressões', 'Atende' if s_['rigida'] else 'Não atende',
                f"Maior vão entre pilares em {s_['eixo']}: {s_['vao']:.3f} m; limite 1,75/λ = {s_['limite']:.3f} m (λ = {s_['lambda_']:.4f} 1/m)."
                + ('' if s_['rigida'] else ' A hipótese rígida não se justifica: use o modelo de placa.'), rules.FONTES['aci336']))
        # ELU: dimensionamento estrutural
        if case['nature'] == 'De cálculo' and desl:
            checks += [check(n, 'Não aplicável', 'Combinação só para o deslizamento.') for n in st.ITENS_ESTRUTURAIS]
            checks.append(check('Recalques (ELS)', 'Não aplicável', 'Verificados nas combinações características.'))
        elif case['nature'] == 'De cálculo':
            if field is None:
                checks += [check(n, 'Não verificado', 'Sem campo de pressões nesta combinação.') for n in st.ITENS_ESTRUTURAIS]
            else:
                ck, det = st.dimensionar(project, case['id'], field, 'rígido' if rigid else 'placa', r['plate'])
                checks += ck
                r['design'] = det
            checks.append(check('Recalques (ELS)', 'Não aplicável', 'Verificados nas combinações características.'))
        else:
            if 'De cálculo' not in natures:
                checks.append(check('Flexão, cortante e punção', 'Não verificado', 'Cadastre ao menos uma combinação de cálculo (ELU).'))
            else:
                checks.append(check('Flexão, cortante e punção', 'Não aplicável', 'Verificados nas combinações de cálculo.'))
            sset = project.get('settlement')
            if not sset:
                checks.append(check('Recalques (ELS)', 'Não verificado', 'Informe o perfil do solo e o recalque admissível (página Solo e sondagem).'))
            elif sset.get('sem_vento') and _tem_vento(case):
                # GEO-07: recalque de longo prazo com as combinações sem vento (ação variável de curta duração)
                txt = ('Combinação com vento excluída do recalque e da rotação por critério do projeto (página '
                       'Critérios): o vento é ação de curta duração e o recalque de longo prazo é o das ações '
                       'permanentes e quase permanentes (NBR 8681:2025, 5.1.5).')
                checks.append(check('Recalques (ELS)', 'Não aplicável', txt))
                if abs(force['Mx'])+abs(force['My']) > 1e-9:
                    checks.append(check('Rotação da base (ELS)', 'Não aplicável', txt))
            elif rigid:
                W, falta_w = _peso_reaterro(project, case)
                if W is None:
                    checks.append(check('Recalques (ELS)', 'Não verificado', falta_w+' A pressão líquida é '
                                        '(N + W_reaterro)/A − γ·Df.'))
                else:
                    rs = _settlement_rigid(project, force, W)
                    r['settlement'] = rs
                    if rs['fundo_perfil'] < rs['limite_regra']-1e-9:
                        base_txt = (f"base indeslocável no fim do perfil informado, {rs['limite_profundidade']:.2f} m "
                                    f"(acima de Df + {rs['fator_profundidade']:.2f}·B = {rs['limite_regra']:.2f} m): "
                                    "o perfil deve terminar no indeslocável real — confirme")
                    else:
                        base_txt = (f"base indeslocável em Df + {rs['fator_profundidade']:.2f}·B = "
                                    f"{rs['limite_profundidade']:.2f} m (fator dependente de L/B)")
                    if abs(force['Mx'])+abs(force['My']) > 1e-9:
                        rs['rotacao'] = _rotacao_base(project, force, rs, r.get('contact'))
                    checks.append(check('Recalques (ELS)', 'Atende' if rs['medio'] <= sset['limit'] else 'Não atende',
                        f"Recalque médio da área flexível, adotado para a sapata rígida (a favor da segurança: a "
                        f"solução rígida é ≈ 8% a 16% menor), {rs['medio']:.2f} mm; centro da área flexível "
                        f"{rs['centro']:.2f} mm; limite {sset['limit']:.2f} mm. q líquido = (N + W_reaterro)/A − "
                        f"γ·Df = {rs['q_bruto']:.2f} − {rs['gama_alivio']:.2f}·{f['depth']:.2f} = {rs['q']:.2f} kPa "
                        f"(reaterro {W:.1f} kN; {rs['alivio_origem']}); {base_txt}. Combinação característica, como pede a NBR "
                        "6122:2022, 6.2.2.1 (recalque com as ações características).",
                        rules.FONTES['steinbrenner']+'; '+FONTE_PROFUNDIDADE+'; limite: '+sset['source'],
                        rs['medio']/sset['limit']))
                    if stl.tem_adensamento(sset):
                        checks.append(_check_adensamento(project, force, W, rs['medio'], r))
                if abs(force['Mx'])+abs(force['My']) > 1e-9:
                    checks.append(_check_rotacao(r.get('settlement'), sset, W))
            elif r['plate']:
                w_ = r['plate'].get('w_recalque', r['plate']['w'])
                cols = _column_settlements(project, dict(r['plate'], w=w_))
                wmax = max(w_)
                r['settlement'] = dict(wmax=wmax, pilares=[dict(pilar=a, x=b, y=c, w=w) for a, b, c, w in cols])
                checks.append(check('Recalques (ELS)', 'Atende' if wmax <= sset['limit'] else 'Não atende',
                    f'Recalque máximo da placa {wmax:.2f} mm (com o alívio de escavação γ·Df); limite {sset["limit"]:.2f} mm.',
                    'Placa sobre molas; limite: '+sset['source'], wmax/sset['limit']))
                if stl.tem_adensamento(sset):
                    W, falta_w = _peso_reaterro(project, case)
                    checks.append(_check_adensamento(project, force, W, wmax, r) if W is not None else
                                  check('Recalque por adensamento (ELS)', 'Não verificado', falta_w))
                if len(cols) > 1:
                    pior = max(((abs(a[3]-b[3])/1000/max(((a[1]-b[1])**2+(a[2]-b[2])**2)**.5, 1e-9), a[0], b[0])
                                for i, a in enumerate(cols) for b in cols[i+1:]))
                    checks.append(check('Distorção angular entre pilares (ELS)', 'Atende' if pior[0] <= sset['distortion_limit'] else 'Não atende',
                        f'Pior par {pior[1]}–{pior[2]}: δ/ℓ = 1/{1/pior[0]:.0f}' if pior[0] > 0 else 'Recalques iguais nos pilares.',
                        f"Limite informado 1/{1/sset['distortion_limit']:.0f}; {sset['source']}",
                        pior[0]/sset['distortion_limit']))
            else:
                checks.append(check('Recalques (ELS)', 'Não verificado', 'Sem solução da placa nesta combinação.'))
        if case.get('variante') == 'resist':   # estabilidade na combinação de N estabilizante
            for i, c in enumerate(checks):
                if c['verificacao'] in ('Área comprimida mínima',):
                    checks[i] = check(c['verificacao'], 'Não aplicável',
                                      f"Estabilidade verificada em «{case['de']}», com o N estabilizante.")
        if desl:   # combinação só para o deslizamento: área e pressão ficam nas demais
            r.pop('q_solo', None)
            r.pop('contact_solo', None)
            for i, c in enumerate(checks):
                if c['verificacao'] in so_desl:
                    checks[i] = check(c['verificacao'], 'Não aplicável', 'Combinação só para o deslizamento.')
        checks += _geotecnia(project, case, force, r, 'De cálculo' in natures, tem_desl)
        feitas = {c['verificacao'] for c in checks}
        for action in project['actions']:
            nome = 'Tração local no pilar '+action['column']
            if action['case'] == case['id'] and action['N'] < 0 and nome not in feitas:
                # 1.1.1: verificada no dimensionamento (arranque) das combinações de cálculo
                if case['nature'] != 'De cálculo' and 'De cálculo' in natures:
                    checks.append(check(nome, 'Não aplicável', 'Verificada nas combinações de cálculo (ancoragem '
                                        'do arranque tracionado).', rules.FONTES['tracao_local']))
                else:
                    checks.append(check(nome, 'Não verificado', 'Tração no pilar sem o dimensionamento do arranque '
                                        'nesta combinação (falta a combinação de cálculo, o Ø do arranque ou a '
                                        'armadura de flexão).', rules.FONTES['tracao_local']))
        r['global_state'] = _state(checks)
        results.append(r)
    model = ('Contato afim unilateral em base rígida; integração poligonal exata.' if rigid else
             'Placa de Kirchhoff (ACM) sobre molas de Winkler só de compressão.')
    return dict(version=__version__, input_hash=fingerprint(project), model=model,
                stiffness=stiffness, results=results)
