"""Sapata de divisa com viga alavanca (viga de equilíbrio): pilar P1 na divisa ligado ao pilar
interno P2 por uma viga que centra a reação do solo sob a sapata 1.

Modelo (Bastos, Sapatas de fundação, 2019, 1.10, eq. 1.77 e 1.78; Campos, 2015, 8.4):
- x ao longo da viga, a partir da borda da sapata 1 na divisa; o pilar P1 ocupa [f, f + bp1]
  (f = folga da face do pilar à borda da sapata) e o eixo do P2 fica em x = f + bp1/2 + z;
- a sapata 1 (B1 na direção da viga, A1 na transversal) recebe R1 centrada:
  e1 = B1/2 − f − bp1/2 e R1 = N1·z/(z − e1); o alívio no P2 é ΔN = R1 − N1;
- na viga, a reação da sapata é p = R1/B1 em [0, B1] (para cima) e o pilar P1 é q = N1/bp1 em
  [f, f + bp1] (para baixo); V(x) e M(x) são integrados exatamente, trecho a trecho, e M(x) = 0 no
  eixo do P2 (equilíbrio); o momento é negativo (tração no topo) entre o P1 e o P2;
- NBR 6122:2022, 5.7, p. 15: a sapata do P2 é dimensionada com apenas 50 % do alívio,
  N2 − ΔN/2; se o alívio total puder tracionar a fundação do P2 (N2 − ΔN < 0), a fundação deve
  resistir à tração total, o que o SapataCalc não dimensiona (Não atende);
- a sapata 1 é a laje em balanço transversal à viga (Bastos, 2019, 1.10.4, CEB-70): seção a
  0,15·bw dentro da face da viga, xA = (A1 − bw)/2 + 0,15·bw e M = p·B1·xA²/2 com
  p = R1/(A1·B1); rígida se h1 ≥ (A1 − bw)/3; armadura de distribuição ≥ As/5 e ≥ 0,9 cm²/m
  (Bastos, eq. 1.69); as verificações geotécnicas (pressão, capacidade de carga, recalque) são as
  da sapata isolada do SapataCalc com a carga R1 centrada;
- a sapata 2 é a sapata isolada do SapataCalc sob o P2 com N2 − ΔN/2, com todas as verificações.

Hipóteses e limitações declaradas: só a força normal dos pilares (momentos e forças horizontais
não entram); peso próprio da viga fora da sapata 1 desprezado (Bastos); viga de altura
constante, com a base no nível da base da sapata 1 (hv ≥ h1); viga normal à divisa.
Unidades: kN, m, kPa; armaduras em m² (cm² nos textos).
"""
import copy
from math import ceil, floor, sqrt

from . import design as dz
from . import detalhamento as dt
from . import rules
from .project import NATURES, number, text, validate

FONTE = ('Bastos, Sapatas de fundação, 2019, 1.10 (eq. 1.77 e 1.78, Exemplo 8); '
         'Campos, Fundações, 2015, 8.4')
FONTE_6122 = 'NBR 6122:2022, 5.7, p. 15 (redução de carga por viga alavanca: só 50 % do alívio)'
FONTE_SAPATA1 = ('Bastos, 2019, 1.10.4 (sapata de divisa: CEB-70, xA = (A1 − bw)/2 + 0,15·bw; '
                 'rígida se h ≥ (A1 − bw)/3; distribuição ≥ As/5 e ≥ 0,9 cm²/m, eq. 1.69)')
KMAJ = 1.1                 # majoração da área pelo peso da sapata e do solo (pré-dimensionamento)
PASSO = .05                # m, arredondamento do pré-dimensionamento
ESTRUTURAIS = None         # preenchido em _estruturais()


# ------------------------------------------------------------------ dados


def new_lever():
    """Exemplo 8 de Bastos (2019, 1.10.5): N1 = 550 kN e N2 = 850 kN característicos; z = 4 m;
    P1 20 × 30 cm (30 na direção da viga) a 2,5 cm da divisa; B1 = 1,35 m e bw = 35 cm. Aqui
    A1 = 2,75 m (Bastos: 2,60 m com Kmaj = 1,1), h1 = hv = 80 cm, P2 40 × 40 cm e a sapata do P2
    com 2,20 × 2,20 × 0,65 m: com o peso real da sapata e o reaterro até Df = 1,5 m, a pressão
    bruta passaria de 200 kPa com 2,60 m."""
    return dict(
        P1=dict(id='P1', bx=.30, by=.20), P2=dict(id='P2', bx=.40, by=.40),
        f=.025, z=4.,
        footing1=dict(A=2.75, B=1.35, h=.80, h0=.30),
        beam=dict(bw=.35, h=.80, phi_l=16., phi_t=8., phi_pele=8.),
        footing2=dict(B=2.2, L=2.2, h=.65),
        cases=[dict(id='C1', nature='Característica', self_weight_factor=1., N1=550., N2=850.,
                    source='Bastos (2019), Exemplo 8: cargas características.'),
               dict(id='C2', nature='De cálculo', self_weight_factor=1.4, N1=770., N2=1190.,
                    source='C1 × 1,4 (γf = 1,4), já combinado.')],
        source='Exemplo 8 de Bastos (2019, 1.10.5), para conferência.')


def validate_lever(lv):
    """Falha fechada: dados da viga alavanca (project['lever']); None se não há."""
    if lv is None:
        return
    if not isinstance(lv, dict):
        raise ValueError('lever: objeto ou null.')
    text(lv, 'source', False)
    for k in ('P1', 'P2', 'footing1', 'beam', 'footing2'):
        if not isinstance(lv.get(k), dict):
            raise ValueError(f'Viga alavanca: {k} ausente.')
    for k in ('P1', 'P2'):
        text(lv[k], 'id')
        number(lv[k], 'bx', 0, True); number(lv[k], 'by', 0, True)
    if lv['P1']['id'] == lv['P2']['id']:
        raise ValueError('Viga alavanca: os pilares devem ter nomes diferentes.')
    number(lv, 'f', 0); number(lv, 'z', 0, True)
    s1, vg, s2 = lv['footing1'], lv['beam'], lv['footing2']
    for k in ('A', 'B', 'h', 'h0'):
        number(s1, k, 0, True)
    for k in ('bw', 'h', 'phi_l', 'phi_t', 'phi_pele'):
        number(vg, k, 0, True)
    for k in ('phi_l', 'phi_t', 'phi_pele'):
        if vg[k] > 40:
            raise ValueError(f'Viga alavanca: {k} é o Ø em mm (até 40).')
    for k in ('B', 'L', 'h'):
        number(s2, k, 0, True)
    p1, p2 = lv['P1'], lv['P2']
    if s1['h0'] > s1['h']+1e-12:
        raise ValueError('Sapata de divisa: h0 não pode passar de h.')
    if lv['f']+p1['bx'] > s1['B']+1e-12:
        raise ValueError('Sapata de divisa: o pilar P1 (com a folga f) não cabe em B1.')
    if vg['bw'] > s1['A']+1e-12:
        raise ValueError('Viga alavanca: bw maior que A1.')
    if p1['by'] > s1['A']+1e-12:
        raise ValueError('Sapata de divisa: o pilar P1 não cabe em A1.')
    if p2['bx'] > s2['B']+1e-12 or p2['by'] > s2['L']+1e-12:
        raise ValueError('Sapata do P2: o pilar não cabe na base.')
    e1 = excentricidade(lv)
    if e1 <= 1e-9:
        raise ValueError('Viga alavanca: e1 = B1/2 − f − bp1/2 ≤ 0 (a sapata já centra o P1; '
                         'não há alavanca).')
    if lv['z'] <= e1+1e-9:
        raise ValueError('Viga alavanca: z deve ser maior que e1.')
    cases = lv.get('cases')
    if not isinstance(cases, list) or not 1 <= len(cases) <= 200 or not all(isinstance(c, dict) for c in cases):
        raise ValueError('Viga alavanca: lista de 1 a 200 combinações.')
    ids = []
    for c in cases:
        ids.append(text(c, 'id'))
        text(c, 'source', False)
        if c.get('nature') not in NATURES:
            raise ValueError('Viga alavanca: natureza da combinação inválida.')
        number(c, 'self_weight_factor', 0)
        number(c, 'N1', 0, True); number(c, 'N2', 0, True)
    if len(set(ids)) != len(ids):
        raise ValueError('Viga alavanca: IDs de combinações devem ser únicos.')


# ------------------------------------------------------------------ geometria e reações


def excentricidade(lv):
    """e1 = B1/2 − f − bp1/2 (Bastos, eq. 1.77): do eixo do P1 ao centro da sapata 1."""
    return lv['footing1']['B']/2-lv['f']-lv['P1']['bx']/2


def x_p1(lv):
    return lv['f']+lv['P1']['bx']/2


def x_p2(lv):
    return x_p1(lv)+lv['z']


def reacoes(lv, N1, N2):
    """R1 = N1·z/(z − e1); ΔN = R1 − N1; carga de projeto do P2 N2 − ΔN/2 (NBR 6122, 5.7) e
    com o alívio total N2 − ΔN."""
    e1, z = excentricidade(lv), lv['z']
    R1 = N1*z/(z-e1)
    dN = R1-N1
    return dict(e1=e1, R1=R1, dN=dN, N2_projeto=N2-dN/2, N2_alivio_total=N2-dN)


def _clip(u, L):
    return min(max(u, 0.), L)


def _int_clip(u, L):
    """∫₀ᵘ clip(t, 0, L) dt."""
    if u <= 0:
        return 0.
    return u*u/2 if u <= L else L*L/2+L*(u-L)


class Diagrama:
    """V(x) e M(x) exatos na viga (convenção: V = soma das forças à esquerda, para cima
    positivo; M > 0 traciona a face inferior)."""

    def __init__(self, B1, f, bp1, N1, R1, x2):
        self.B1, self.f, self.bp1, self.N1, self.R1, self.x2 = B1, f, bp1, N1, R1, x2
        self.p, self.q = R1/B1, N1/bp1

    def V(self, x):
        return self.p*_clip(x, self.B1)-self.q*_clip(x-self.f, self.bp1)

    def M(self, x):
        return self.p*_int_clip(x, self.B1)-self.q*_int_clip(x-self.f, self.bp1)

    def pontos(self):
        return sorted({0., self.f, self.f+self.bp1, self.B1, self.x2})

    def raizes_V(self):
        """Zeros de V (extremos de M) nos trechos lineares."""
        xs = self.pontos()
        out = []
        for a, b in zip(xs, xs[1:]):
            va, vb = self.V(a), self.V(b)
            if va*vb < 0:
                out.append(a+(b-a)*va/(va-vb))
        return out

    def momento_minimo(self):
        cand = self.pontos()+self.raizes_V()
        x = min(cand, key=self.M)
        return x, self.M(x)

    def momento_maximo(self):
        cand = self.pontos()+self.raizes_V()
        x = max(cand, key=self.M)
        return x, self.M(x)

    def cortante_sapata(self):
        """Maior |V| em [0, B1] (trecho da sapata de divisa) e a posição."""
        xs = [x for x in self.pontos() if x <= self.B1+1e-12]
        lados = []
        for x in xs:
            lados.append((abs(self.V(x)), x))
        v, x = max(lados)
        return v, x

    def amostras(self, n=200):
        xs = sorted(set(self.pontos()+self.raizes_V()+[self.x2*i/n for i in range(n+1)]))
        return [(x, self.V(x), self.M(x)) for x in xs]


def diagrama(lv, N1, R1):
    return Diagrama(lv['footing1']['B'], lv['f'], lv['P1']['bx'], N1, R1, x_p2(lv))


# ------------------------------------------------------------------ sub-projetos


def _base(project):
    p = copy.deepcopy(project)
    p['lever'] = None
    if 'batch' in p:
        p['batch'] = None
    return p


def _casos(lv):
    return [dict({k: c[k] for k in ('id', 'nature', 'self_weight_factor')},
                 source=(c.get('source') or 'Combinação da viga alavanca.')[:1000]) for c in lv['cases']]


def _acao(case, col, N):
    return dict(case=case, column=col, N=N, Hx=0., Hy=0., Mx=0., My=0., Mz=0., z=0.)


def projeto_sapata1(project, lv=None):
    """Sapata 1 como sapata isolada do SapataCalc para as verificações geotécnicas: a viga é o
    «pilar» V de B1 × bw no centro, com R1 mais o peso da viga sobre a sapata (bw·B1·(hv − h1),
    com o fator de peso próprio da combinação); contato rígido; sem materiais (o dimensionamento
    estrutural é o da viga alavanca, Bastos 1.10.4)."""
    lv = lv or project['lever']
    s1, vg = lv['footing1'], lv['beam']
    p = _base(project)
    trap = s1['h0'] < s1['h']-1e-12
    p['name'] = f"{project['name']} — sapata de divisa {lv['P1']['id']}"
    p['footing'] = dict(p['footing'], B=s1['B'], L=s1['A'], h=s1['h'],
                        shape='Trapezoidal' if trap else 'Retangular',
                        h0=s1['h0'] if trap else None, folga=0. if trap else None)
    col = dict(id='V', shape='Retangular', x=0., y=0., angle=0., width=s1['B'], depth=vg['bw'],
               diameter=vg['bw'], vertices=[[-.1, -.1], [.1, -.1], [.1, .1], [-.1, .1]])
    p['columns'] = [col]
    p['cases'] = _casos(lv)
    gc = project['footing']['concrete_weight']
    acoes = []
    for c in lv['cases']:
        r = reacoes(lv, c['N1'], c['N2'])
        wv = gc*vg['bw']*s1['B']*max(vg['h']-s1['h'], 0.)*c['self_weight_factor']
        acoes.append(_acao(c['id'], 'V', r['R1']+wv))
    p['actions'] = acoes
    p['rigid_contact'] = True
    p['contact_auto'] = False
    p['materials'] = None
    return validate(p)


def projeto_sapata2(project, lv=None):
    """Sapata isolada do P2 com N2 − ΔN/2 (NBR 6122, 5.7), com todas as verificações do SapataCalc.
    A forma (retangular), o cobrimento, os materiais e o solo são os do projeto."""
    lv = lv or project['lever']
    s2, p2 = lv['footing2'], lv['P2']
    p = _base(project)
    p['name'] = f"{project['name']} — sapata do {p2['id']}"
    p['footing'] = dict(p['footing'], B=s2['B'], L=s2['L'], h=s2['h'], shape='Retangular', h0=None,
                        folga=None)
    col = dict(id=p2['id'], shape='Retangular', x=0., y=0., angle=0., width=p2['bx'], depth=p2['by'],
               diameter=p2['bx'], vertices=[[-.1, -.1], [.1, -.1], [.1, .1], [-.1, .1]])
    p['columns'] = [col]
    p['cases'] = _casos(lv)
    p['actions'] = [_acao(c['id'], p2['id'], reacoes(lv, c['N1'], c['N2'])['N2_projeto']) for c in lv['cases']]
    p['contact_auto'] = False      # na viga alavanca o modelo do P2 é a escolha manual do projeto
    return validate(p)


def _estruturais():
    global ESTRUTURAIS
    if ESTRUTURAIS is None:
        from . import structure as st
        ESTRUTURAIS = set(st.ITENS_ESTRUTURAIS) | {'Distribuição das pressões', 'Flexão, cortante e punção'}
    return ESTRUTURAIS


# ------------------------------------------------------------------ viga


def _check(nome, estado, detalhe, fonte='', util=None):
    d = dict(verificacao=nome, estado=estado, detalhe=detalhe, fonte=fonte)
    if util is not None:
        d['utilizacao'] = float(util)
    return d


def _ok(v):
    return 'Atende' if v else 'Não atende'


def camadas_viga(n, bw, cover, phi_t, phi_l):
    """Barras por camada (18.3.2.2: livre horizontal ≥ 2 cm, Ø e 1,2·dmáx; vertical ≥ 2 cm, Ø e
    0,5·dmáx). Devolve (barras por camada, distância do centroide à face, ah, av)."""
    pl, pt = phi_l/1000, phi_t/1000
    ah = max(.02, pl, 1.2*rules.DMAX_AGREGADO)
    av = max(.02, pl, .5*rules.DMAX_AGREGADO)
    por = max(int(floor((bw-2*cover-2*pt-pl)/(pl+ah)+1e-9))+1, 0)
    if por < 2:
        return None, None, ah, av
    lista, resto = [], n
    while resto > 0:
        lista.append(min(por, resto)); resto -= lista[-1]
    y = sum(k*(cover+pt+pl/2+i*(pl+av)) for i, k in enumerate(lista))/n
    return lista, y, ah, av


def armadura_viga(Md, bw, h, cover, phi_t, phi_l, mat):
    """Armadura longitudinal de tração: As por armadura_flexao com d da distribuição em camadas
    (iterado), As,mín (17.3.5.2.1) e As,máx = 4 % Ac (17.3.5.2.4)."""
    ab = rules.area_barra(phi_l)
    y = cover+(phi_t+phi_l/2)/1000
    for _ in range(8):
        d = h-y
        r = dz.armadura_flexao(Md, bw, d, h, mat)
        if r['As'] is None:
            return dict(r, d=d, n=None, camadas=None, ok=False, motivo='seção insuficiente (domínio 4)')
        As = max(r['As'], r['As_min'])
        n = max(2, ceil(As/ab-1e-9))
        cam, y2, ah, av = camadas_viga(n, bw, cover, phi_t, phi_l)
        if cam is None:
            return dict(r, d=d, n=n, camadas=None, ok=False, motivo='bw não comporta duas barras por camada')
        if abs(y2-y) < 1e-6:
            break
        y = y2
    As_ef = n*ab
    okmax = As_ef <= .04*bw*h+1e-12
    motivo = '' if r['ok'] else 'x/d acima do limite (14.6.4.3)'
    if len(cam) > 3:
        motivo = 'mais de 3 camadas'
    if not okmax:
        motivo = 'As > 4 % Ac (17.3.5.2.4)'
    return dict(r, d=h-y, n=n, phi=phi_l, As_ef=As_ef, camadas=cam, ah=ah, av=av,
                ok=r['ok'] and okmax and len(cam) <= 3, motivo=motivo)


def estribos(VSd, bw, d, cover, phi_t, mat):
    """Estribos verticais, modelo I (17.4.2.2), Asw,mín (17.4.1.1.1) e o detalhamento de
    18.3.3.2: Ø ≥ 5 mm e ≤ bw/10; s ≤ 0,6d ≤ 30 cm (VSd ≤ 0,67·VRd2) ou 0,3d ≤ 20 cm;
    distância transversal entre ramos ≤ d ≤ 80 cm (VSd ≤ 0,20·VRd2) ou 0,6d ≤ 35 cm."""
    vrd2, vc, asw = dz.cortante_viga(VSd, bw, d, mat)
    smax = min(.6*d, .30) if VSd <= .67*vrd2 else min(.3*d, .20)
    stmax = min(d, .80) if VSd <= .20*vrd2 else min(.6*d, .35)
    pt = phi_t/1000
    largura = bw-2*cover-pt
    ramos = 2
    while largura/(ramos-1) > stmax+1e-9:
        ramos += 1
    ab = rules.area_barra(phi_t)
    # mais ramos (até ~8 cm entre eles) enquanto o espaçamento ficar abaixo de 10 cm
    while floor(ramos*ab/asw*100+1e-9)/100 < .10 and largura/ramos >= .08:
        ramos += 1
    s = floor(ramos*ab/asw*100+1e-9)/100
    s = min(s, floor(smax*100+1e-9)/100)
    ok_phi = 5 <= phi_t+1e-9 and pt <= bw/10+1e-12
    ok_s = s >= .05-1e-9
    return dict(VSd=VSd, VRd2=vrd2, Vc=vc, Asw=asw, ramos=ramos, phi=phi_t, s=s, s_max=smax,
                st_max=stmax, Asw_ef=ramos*ab/s if s > 0 else 0., ok_biela=VSd <= vrd2+1e-9,
                ok_phi=ok_phi, ok_s=ok_s, ok=VSd <= vrd2+1e-9 and ok_phi and ok_s)


def pele(bw, h, cover, phi_t, phi_l, phi_p):
    """17.3.5.2.3: Asp = 0,10 % Ac,alma por face, s ≤ 20 cm, ≤ 5 cm²/m por face; dispensável com
    h ≤ 60 cm."""
    if h <= .60+1e-12:
        return None
    asp = min(.001*bw*h, 5e-4*h)
    ab = rules.area_barra(phi_p)
    altura = h-2*(cover+(phi_t+phi_l)/1000)
    n = max(ceil(asp/ab-1e-9), ceil(altura/.20-1e-9)-1, 1)
    return dict(As=asp, n=n, phi=phi_p, s=altura/(n+1), As_ef=n*ab)


def _sapata1_estrutural(lv, mat, cover, phi_mm, cases_calc):
    """Flexão, cortante e ancoragem da sapata de divisa (Bastos, 2019, 1.10.4), na combinação
    de cálculo de maior R1."""
    s1, vg = lv['footing1'], lv['beam']
    A1, B1, h, h0, bw = s1['A'], s1['B'], s1['h'], s1['h0'], vg['bw']
    c = (A1-bw)/2
    rigida = h >= (A1-bw)/3-1e-9
    if not cases_calc:
        return None
    caso = max(cases_calc, key=lambda k: reacoes(lv, k['N1'], k['N2'])['R1'])
    R1 = reacoes(lv, caso['N1'], caso['N2'])['R1']
    p = R1/(A1*B1)
    xA = c+.15*bw
    M = p*B1*xA**2/2
    d = h-cover-phi_mm/2000
    fl = dz.armadura_flexao(M, B1, d, h, mat)
    req = None if fl['As'] is None else max(fl['As'], fl['As_min'])
    arr = None if req is None else dz.arranjo(req, B1, h, cover, phi_mm)
    # distribuição (ao longo de B1, sobre a principal): ≥ As/5, ≥ 0,9 cm²/m e ≥ 0,5·ρmín·h (NBR 6118:2026,
    # Tabela 19.1, armadura secundária; auditoria DET-2: Bastos, eq. 1.69, omite o 3.º limite); s ≤ 33 cm
    rho_min = rules.rho_min_material(mat.fck, mat.fyk, mat.gamma_c, mat.gamma_s)
    dist_m = None if req is None else max(req/B1/5, .9e-4, .5*rho_min*h)
    dist = None
    if dist_m is not None:
        ab = rules.area_barra(phi_mm)
        util = A1-2*cover
        n = max(2, ceil(dist_m*A1/ab-1e-9), ceil(util/.33-1e-9)+1)
        dist = dict(As_m=dist_m, n=n, phi=phi_mm, s=util/(n-1), As=n*ab)
    if rigida:
        V = p*B1*c
        vrd = .27*rules.alfa_v2(mat.fck)*mat.fcd*B1*d
        cort = dict(modelo='rígida', VSd=V, VRd=vrd, d=d, secao='face da viga', ok=V <= vrd+1e-9,
                    fonte='NBR 6118:2026, 22.6.2.2 e 19.5.3.1 (compressão diagonal, τRd2 = 0,27·αv2·fcd)')
    else:
        a = max(c-d, 0.)
        hx = h-(h-h0)*(d/c if c > 0 else 0.)
        dx = hx-cover-phi_mm/2000
        V = p*B1*a
        rho = 0. if arr is None else arr['As']/(B1*dx)
        vrd = dz.cortante_laje(V, B1, dx, rho, mat)
        cort = dict(modelo='flexível', VSd=V, VRd=vrd, d=dx, secao='a d da face da viga', ok=V <= vrd+1e-9,
                    fonte=rules.FONTES['cortante_laje'])
    anc = None
    if arr is not None:
        anc = dt.ancoragem_flexao(c, h, cover, phi_mm, mat, req/arr['As'], cover+phi_mm/2000,
                                  h0 if h0 < h-1e-12 else None)
    return dict(caso=caso['id'], R1=R1, p=p, xA=xA, M=M, d=d, rigida=rigida, c=c, flexao=fl,
                As_req=req, arranjo=arr, distribuicao=dist, cortante=cort, ancoragem=anc)


def dimensionar_viga(lv, mat, cover, phi_col, cases_calc):
    """Envoltória das combinações de cálculo: M mínimo (topo), M máximo (fundo), cortante no
    trecho da sapata 1 e além dela (ΔN), armaduras, pele, costura e ancoragens."""
    vg = lv['beam']
    bw, hv = vg['bw'], vg['h']
    env = []
    for c in cases_calc:
        r = reacoes(lv, c['N1'], c['N2'])
        dg = diagrama(lv, c['N1'], r['R1'])
        xm, Mm = dg.momento_minimo()
        xM, MM = dg.momento_maximo()
        v1, xv = dg.cortante_sapata()
        env.append(dict(caso=c['id'], R1=r['R1'], dN=r['dN'], x_Mmin=xm, Mmin=Mm, x_Mmax=xM, Mmax=MM,
                        V1=v1, x_V1=xv, V2=abs(r['dN']), M_face=dg.M(lv['f']+lv['P1']['bx']), dg=dg))
    if not env:
        return None
    gov_m = min(env, key=lambda e: e['Mmin'])
    Md = -gov_m['Mmin']
    sup = armadura_viga(Md, bw, hv, cover, vg['phi_t'], vg['phi_l'], mat)
    Mpos = max(e['Mmax'] for e in env)
    inf = armadura_viga(max(Mpos, 0.), bw, hv, cover, vg['phi_t'], vg['phi_l'], mat)
    d = sup['d']
    V1 = max(e['V1'] for e in env)
    V2 = max(e['V2'] for e in env)
    est1 = estribos(V1, bw, d, cover, vg['phi_t'], mat)
    est2 = estribos(V2, bw, d, cover, vg['phi_t'], mat)
    pl = pele(bw, hv, cover, vg['phi_t'], vg['phi_l'], vg['phi_pele'])
    costura = None if sup['As'] is None else .4*max(sup['As'], sup['As_min'])
    # ancoragem do topo junto à divisa: da face interna do P1 até a ponta da perna na extremidade
    anc = None
    if sup.get('n'):
        e1 = rules.eta1(mat.fyk)
        if e1 is not None:
            z_barra = hv-cover-(vg['phi_t']+vg['phi_l']/2)/1000
            boa = rules.boa_aderencia(z_barra, hv)
            fb = rules.fbd(mat.fck, mat.gamma_c, vg['phi_l'], boa, e1)
            lb = rules.lb_basico(vg['phi_l'], mat.fyd/1000, fb)
            # força no banzo tracionado com o diagrama deslocado de aℓ = d·VSd/[2(VSd − Vc)], 0,5d ≤ aℓ ≤ d
            # (NBR 6118:2026, 17.4.2.2 c) e 18.3.2.3.1; modelo I): o momento a ancorar é o de x_face + aℓ
            # (auditoria DET-1: sem a decalagem, ℓb,nec saía 30 cm no Exemplo 8 de Bastos, contra 79 cm)
            vc = est1['Vc'] if est1 else 0.
            a_l = d if V1 <= vc+1e-9 else min(max(d*V1/(2*(V1-vc)), .5*d), d)
            x_face = lv['f']+lv['P1']['bx']
            mf = max(abs(e['dg'].M(x_face+a_l)) for e in env)
            razao = min(mf/Md, 1.)*max(sup['As'], sup['As_min'])/sup['As_ef'] if Md > 0 else 0.
            nec = rules.lb_necessario(lb, vg['phi_l'], 1., razao)
            disp = lv['f']+lv['P1']['bx']-cover+hv-2*cover
            anc = dict(boa=boa, fbd=fb, lb=lb, razao=razao, lb_nec=nec, disponivel=disp, M_face=mf, a_l=a_l,
                       ok=nec <= disp+1e-9)
    arr_p1 = None
    if phi_col:
        arr_p1 = dt.arranque(phi_col, d, mat)
    for e in env:
        e.pop('dg', None)
    return dict(envoltoria=env, caso_M=gov_m['caso'], Md=Md, superior=sup, Mpos=Mpos, inferior=inf,
                d=d, estribos_sapata=est1, estribos_vao=est2, pele=pl, costura=costura,
                ancoragem_topo=anc, arranque_P1=arr_p1)


# ------------------------------------------------------------------ análise completa


def analisar(project):
    """Reações por combinação, viga, sapata 1 (estrutural + geotecnia) e sapata 2 (SapataCalc)."""
    from .analysis import analyze
    validate(project)
    lv = project.get('lever')
    if lv is None:
        raise ValueError('Cadastre a viga alavanca (página Viga alavanca).')
    s1, s2, vg = lv['footing1'], lv['footing2'], lv['beam']
    out = dict(e1=excentricidade(lv), x_p1=x_p1(lv), x_p2=x_p2(lv), casos=[], checks=[],
               viga=None, sapata1=None, geo1=None, sapata2=None, interacao=None)
    ck = out['checks']
    for c in lv['cases']:
        r = reacoes(lv, c['N1'], c['N2'])
        out['casos'].append(dict(r, caso=c['id'], nature=c['nature'], N1=c['N1'], N2=c['N2']))
    # geometria
    folga = x_p2(lv)-s2['B']/2-s1['B']
    ck.append(_check('Afastamento entre as sapatas', _ok(folga >= -1e-9),
                     f'Da borda da sapata 1 (x = B1 = {s1["B"]:.3f} m) à borda da sapata do {lv["P2"]["id"]} '
                     f'(x = {x_p2(lv)-s2["B"]/2:.3f} m): {folga:.3f} m.', FONTE))
    folga_bw = vg['bw']-lv['P1']['by']
    ck.append(_check('Largura da viga', _ok(folga_bw >= -1e-9),
                     f'bw = {vg["bw"]*100:.1f} cm; pilar {lv["P1"]["id"]} com {lv["P1"]["by"]*100:.1f} cm na '
                     f'transversal (recomendado bw ≥ ap1 + 5 cm = {(lv["P1"]["by"]+.05)*100:.1f} cm, Bastos 1.10.2)'
                     + ('; abaixo do recomendado: as barras do pilar ficam junto aos estribos da viga'
                        if -1e-9 <= folga_bw < .05-1e-9 else '') + '.', FONTE))
    ck.append(_check('Altura da viga × sapata 1', _ok(vg['h'] >= s1['h']-1e-9),
                     f'hv = {vg["h"]*100:.1f} cm; h1 = {s1["h"]*100:.1f} cm (a viga atravessa a sapata: hv ≥ h1, '
                     'Bastos 1.10.2).', FONTE))
    # NBR 6122, 5.7: tração no P2 com o alívio total
    tr = [k for k in out['casos'] if k['N2_alivio_total'] < 0]
    pior = min(out['casos'], key=lambda k: k['N2_alivio_total'])
    ck.append(_check(f'Alívio no {lv["P2"]["id"]} (NBR 6122, 5.7)', 'Não atende' if tr else 'Atende',
                     (f'Com o alívio total o {lv["P2"]["id"]} ficaria tracionado em {", ".join(k["caso"] for k in tr)} '
                      f'(N2 − ΔN = {pior["N2_alivio_total"]:.1f} kN): a fundação deveria resistir à tração total e a '
                      '≥ 50 % da compressão sem o alívio; o SapataCalc não dimensiona tração na fundação.') if tr else
                     (f'N2 − ΔN ≥ 0 em todas as combinações (mínimo {pior["N2_alivio_total"]:.1f} kN em {pior["caso"]}); '
                      'a sapata do P2 é dimensionada com N2 − ΔN/2. Inclua uma combinação com a carga mínima do P2 '
                      '(só permanente) para que esta verificação valha.'), FONTE_6122))
    calc = [c for c in lv['cases'] if c['nature'] == 'De cálculo']
    m = project.get('materials')
    if not calc:
        ck.append(_check('Viga alavanca e sapata de divisa (ELU)', 'Não verificado',
                         'Cadastre ao menos uma combinação de cálculo.'))
    elif not m:
        ck.append(_check('Viga alavanca e sapata de divisa (ELU)', 'Não verificado',
                         'Informe os materiais (página Armadura).'))
    else:
        mat = dz.Materiais.de(m)
        cover = project['footing']['cover']
        vgd = dimensionar_viga(lv, mat, cover, m.get('column_bar_diameter'), calc)
        out['viga'] = vgd
        _checks_viga(ck, lv, vgd, mat)
        sp = _sapata1_estrutural(lv, mat, cover, mat.phi, calc)
        out['sapata1'] = sp
        _checks_sapata1(ck, lv, sp)
    # geotecnia da sapata 1 e sapata 2 completas
    try:
        p1 = projeto_sapata1(project, lv)
        a1 = analyze(p1)
        est = _estruturais()
        from .analysis import _state
        for r in a1['results']:
            r['checks'] = [k for k in r['checks'] if k['verificacao'] not in est]
            r['global_state'] = _state(r['checks'])
        out['geo1'] = dict(project=p1, analysis=a1)
    except ValueError as exc:
        ck.append(_check('Sapata de divisa: geotecnia', 'Não verificado', str(exc)))
    try:
        p2 = projeto_sapata2(project, lv)
        out['sapata2'] = dict(project=p2, analysis=analyze(p2))
    except ValueError as exc:
        ck.append(_check(f'Sapata do {lv["P2"]["id"]}', 'Não verificado', str(exc)))
    _distorcao(ck, project, lv, out)
    return out


def interacao(project, lv, r1, r2):
    """Recalques médios das duas sapatas com a interação entre elas (superposição elástica,
    settlement.recalque_induzido): w1 = w11 + w12 e w2 = w22 + w21, com w11 e w22 das análises
    isoladas. Planta: x ao longo da viga a partir da divisa, y = 0 no eixo da viga; a sapata de
    divisa ocupa [0, B1] × [−A1/2, A1/2] e a do P2 é centrada no eixo do P2. r1, r2: os dicionários
    `settlement` das análises das sapatas na mesma combinação."""
    from .settlement import layers_of, recalque_induzido
    s = project['settlement']
    s1, s2 = lv['footing1'], lv['footing2']
    a1 = (s1['B']/2, 0., s1['B'], s1['A'])
    a2 = (x_p2(lv), 0., s2['B'], s2['L'])
    cam, df = layers_of(s), project['footing']['depth']
    w12 = recalque_induzido(a1, a2, max(r2['q'], 0.), cam, df, r2['limite_profundidade'])*1000
    w21 = recalque_induzido(a2, a1, max(r1['q'], 0.), cam, df, r1['limite_profundidade'])*1000
    return dict(w11=r1['medio'], w12=w12, w1=r1['medio']+w12, w22=r2['medio'], w21=w21, w2=r2['medio']+w21)


FONTE_INTERACAO = ('Superposição elástica dos retângulos carregados, método do canto com sinais (Bowles, 1996, '
                   'cap. 5; Velloso & Lopes, 2010), Steinbrenner no meio estratificado')


def _distorcao(ck, project, lv, out):
    s = project.get('settlement')
    if not s or not out['geo1'] or not out['sapata2']:
        return
    pares = []
    r2 = {r['case']: r for r in out['sapata2']['analysis']['results']}
    for r in out['geo1']['analysis']['results']:
        a, b = r.get('settlement'), (r2.get(r['case']) or {}).get('settlement')
        if a and b and 'medio' in a and 'medio' in b:
            it = interacao(project, lv, a, b)
            pares.append((abs(it['w1']-it['w2'])/1000/lv['z'], r['case'], it))
    if not pares:
        return
    out['interacao'] = {c: it for _, c, it in pares}
    lim, wlim = s['distortion_limit'], s['limit']
    p1, p2 = lv['P1']['id'], lv['P2']['id']
    for chave, nome in (('w1', f'sapata de divisa ({p1})'), ('w2', f'sapata do {p2}')):
        w, caso, it = max((it[chave], c, it) for _, c, it in pares)
        proprio, viz = (it['w11'], it['w12']) if chave == 'w1' else (it['w22'], it['w21'])
        ck.append(_check(f'Recalque com interação: {nome} (ELS)', _ok(w <= wlim+1e-12),
                         f'{caso}: {proprio:.2f} mm da própria carga + {viz:.2f} mm da vizinha = {w:.2f} mm; '
                         f'limite {wlim:.2f} mm.', FONTE_INTERACAO+'; limite: '+s['source'], util=w/wlim))
    beta, caso, it = max(pares, key=lambda t: t[0])
    ck.append(_check('Distorção angular entre as sapatas (ELS)', _ok(beta <= lim+1e-12),
                     f'{caso}: w1 = {it["w1"]:.2f} mm, w2 = {it["w2"]:.2f} mm (com a interação), β = |w1 − w2|/z = '
                     f'1/{1/beta:.0f}' if beta > 0 else f'{caso}: w1 = w2 = {it["w1"]:.2f} mm, β = 0',
                     f'Recalques com a interação entre as sapatas ({FONTE_INTERACAO}); limite 1/{1/lim:.0f}',
                     util=beta/lim))


def _checks_viga(ck, lv, v, mat):
    sup, inf = v['superior'], v['inferior']
    vg = lv['beam']
    if sup['As'] is None or not sup.get('camadas'):
        ck.append(_check('Viga alavanca: flexão (topo)', 'Não atende',
                         f'Md = {v["Md"]:.1f} kN·m em {v["caso_M"]}: {sup.get("motivo", "")}; aumente hv ou bw.',
                         rules.FONTES['flexao']))
    else:
        ck.append(_check('Viga alavanca: flexão (topo)', _ok(sup['ok']),
                         f'Md = {v["Md"]:.1f} kN·m ({v["caso_M"]}); d = {sup["d"]*100:.1f} cm; x/d = {sup["x_d"]:.3f}; '
                         f'As = {sup["As"]*1e4:.2f} cm² (mín. {sup["As_min"]*1e4:.2f}) → {sup["n"]} Ø{vg["phi_l"]:g} '
                         f'({sup["As_ef"]*1e4:.2f} cm²) em {len(sup["camadas"])} camada(s) {sup["camadas"]}'
                         + (f'; {sup["motivo"]}' if sup['motivo'] else '') + '.',
                         rules.FONTES['flexao']+'; 17.3.5.2.1 e 17.3.5.2.4; 18.3.2.2'))
    if inf.get('n'):
        ck.append(_check('Viga alavanca: armadura inferior', _ok(inf['ok']),
                         f'M+ = {v["Mpos"]:.1f} kN·m; As = {max(inf["As"] or 0, inf["As_min"])*1e4:.2f} cm² '
                         f'→ {inf["n"]} Ø{vg["phi_l"]:g}.', rules.FONTES['rho_min']))
    for nome, e, trecho in (('no trecho da sapata 1', v['estribos_sapata'], 'máx. |V| em [0, B1]'),
                            ('além da sapata 1', v['estribos_vao'], 'V = ΔN')):
        txt = (f'VSd = {e["VSd"]:.1f} kN ({trecho}); VRd2 = {e["VRd2"]:.1f} kN; Vc = {e["Vc"]:.1f} kN; '
               f'Asw = {e["Asw"]*1e4:.2f} cm²/m → estribo Ø{e["phi"]:g} com {e["ramos"]} ramos c/ '
               f'{e["s"]*100:.0f} cm ({e["Asw_ef"]*1e4:.2f} cm²/m; s ≤ {e["s_max"]*100:.0f} cm; '
               f'ramos a ≤ {e["st_max"]*100:.0f} cm)')
        if not e['ok_biela']:
            txt += '; VSd > VRd2: aumente bw ou hv'
        if not e['ok_phi']:
            txt += f'; Ø do estribo fora de 5 mm ≤ Ø ≤ bw/10 = {lv["beam"]["bw"]*100:.1f} mm'
        if not e['ok_s']:
            txt += '; espaçamento < 5 cm: aumente o Ø do estribo'
        ck.append(_check(f'Viga alavanca: cortante {nome}', _ok(e['ok']), txt+'.',
                         rules.FONTES['cortante_viga']+'; 18.3.3.2', util=e['VSd']/e['VRd2']))
    if v['pele']:
        pl = v['pele']
        ck.append(_check('Viga alavanca: armadura de pele', 'Atende',
                         f'hv > 60 cm: Asp = 0,10 %·bw·h = {pl["As"]*1e4:.2f} cm² por face → {pl["n"]} Ø{pl["phi"]:g} '
                         f'por face (s ≈ {pl["s"]*100:.0f} cm ≤ 20 cm).', 'NBR 6118:2026, 17.3.5.2.3'))
    if v['ancoragem_topo']:
        a = v['ancoragem_topo']
        ck.append(_check('Viga alavanca: ancoragem do topo na divisa', _ok(a['ok']),
                         f'ℓb,nec = {a["lb_nec"]*100:.1f} cm ({"boa" if a["boa"] else "má"} aderência; '
                         f'M na face interna do P1 = {a["M_face"]:.1f} kN·m, As,calc/As,ef·M/Mmáx = {a["razao"]:.2f}); '
                         f'disponível (f + bp1 − c) + (hv − 2c) = {a["disponivel"]*100:.1f} cm'
                         + ('' if a['ok'] else '; use laços sob o P1 (Bastos, Fig. 1.129)') + '.',
                         rules.FONTES['ancoragem']))
    else:
        ck.append(_check('Viga alavanca: ancoragem do topo na divisa', 'Não verificado',
                         'η1 indefinido para o aço informado ou armadura não calculada.'))
    a = v['arranque_P1']
    if a is None:
        ck.append(_check(f'Arranque do {lv["P1"]["id"]} na viga', 'Não verificado',
                         'Informe o Ø das barras dos pilares (página Armadura) e um aço CA-25/50/60.'))
    else:
        ck.append(_check(f'Arranque do {lv["P1"]["id"]} na viga', _ok(a['ok']),
                         f'ℓb,nec = {a["lb_nec"]*100:.1f} cm (Ø{a["phi"]:g}); dv = {a["disponivel"]*100:.1f} cm.',
                         rules.FONTES['arranque']))


def _checks_sapata1(ck, lv, s):
    if s is None:
        return
    fl, arr = s['flexao'], s['arranjo']
    if arr is None:
        ck.append(_check('Sapata de divisa: flexão', 'Não atende',
                         f'M = {s["M"]:.1f} kN·m em {s["caso"]}: seção insuficiente; aumente h1.', FONTE_SAPATA1))
        return
    ck.append(_check('Sapata de divisa: flexão', _ok(fl['ok'] and arr['ok']),
                     f'{s["caso"]}: R1 = {s["R1"]:.1f} kN; p = R1/(A1·B1) = {s["p"]:.1f} kPa; xA = {s["xA"]:.3f} m; '
                     f'M = p·B1·xA²/2 = {s["M"]:.1f} kN·m; d = {s["d"]*100:.1f} cm; x/d = {fl["x_d"]:.3f}; '
                     f'As = {s["As_req"]*1e4:.2f} cm² (mín. {fl["As_min"]*1e4:.2f}) → {arr["n"]} Ø{arr["phi"]:g} '
                     f'c/ {arr["s"]*100:.1f} cm ao longo de B1.', FONTE_SAPATA1+'; '+rules.FONTES['flexao']))
    di = s['distribuicao']
    ck.append(_check('Sapata de divisa: armadura de distribuição', 'Atende',
                     f'≥ máx(As/5; 0,9 cm²/m) = {di["As_m"]*1e4:.2f} cm²/m → {di["n"]} Ø{di["phi"]:g} c/ '
                     f'{di["s"]*100:.1f} cm ao longo de A1 (s ≤ 33 cm).', FONTE_SAPATA1))
    c = s['cortante']
    ck.append(_check('Sapata de divisa: cortante', _ok(c['ok']),
                     f'Sapata {c["modelo"]} (h1 {"≥" if s["rigida"] else "<"} (A1 − bw)/3 = {(2*s["c"])/3*100:.1f} cm); '
                     f'VSd = {c["VSd"]:.1f} kN na {c["secao"]}; VRd = {c["VRd"]:.1f} kN (d = {c["d"]*100:.1f} cm).',
                     c['fonte'], util=c['VSd']/c['VRd'] if c['VRd'] > 0 else None))
    a = s['ancoragem']
    if a is None or a['ok'] is None:
        ck.append(_check('Sapata de divisa: ancoragem', 'Não verificado',
                         (a or {}).get('motivo', 'Armadura não calculada.')))
    else:
        ck.append(_check('Sapata de divisa: ancoragem', _ok(a['ok']),
                         f'c = {a["c"]:.3f} m; ℓb,nec = {a["lb_nec"]*100:.1f} cm; disponível {a["disponivel"]*100:.1f} cm '
                         f'({a["regra"]}); perna {a["perna"]*100:.1f} cm.', rules.FONTES['ancoragem']))


# ------------------------------------------------------------------ resumo


ESTADOS = ('Não aplicável', 'Atende', 'Não verificado', 'Não atende')


def todas_verificacoes(res, lv):
    """Lista única (grupo, combinação, verificação) da viga, da sapata 1 e da sapata 2."""
    out = [dict(k, grupo='Viga alavanca', caso='—') for k in res['checks']]
    for chave, nome in (('geo1', f'Sapata de divisa ({lv["P1"]["id"]})'), ('sapata2', f'Sapata do {lv["P2"]["id"]}')):
        if res[chave]:
            for r in res[chave]['analysis']['results']:
                out += [dict(k, grupo=nome, caso=r['case']) for k in r['checks']]
    return out


def estado_geral(res, lv):
    estados = [k['estado'] for k in todas_verificacoes(res, lv) if not k.get('fora_do_escopo')]
    return max(estados, key=ESTADOS.index) if estados else 'Não verificado'


# ------------------------------------------------------------------ pré-dimensionamento


def _acima(v, passo=PASSO):
    return round(ceil(v/passo-1e-9)*passo, 6)


def predimensionar(project, lv=None):
    """Roteiro de Bastos (2019, 1.10.5): R1′ = 1,2·N1; S1 = Kmaj·R1/σ (Kmaj = 1,1); A1 ≈ 2·B1;
    iteração até 0,95·R1″ ≤ R1′ ≤ 1,05·R1″; h1 ≥ (A1 − bw)/3 (rígida); bw ≥ ap1 + 5 cm;
    h0 ≥ máx(h1/3; 20 cm); hv a partir de h1, aumentada até a viga atender; sapata do P2 com
    S2 = 1,1·(N2 − ΔN/2)/σ e balanços iguais. Usa as combinações da natureza do limite do solo.
    Devolve uma cópia de lever com as dimensões; nada é gravado."""
    lv = copy.deepcopy(lv or project['lever'])
    soil = project['soil']
    nat = 'Característica' if soil['mode'] == 'Admissível' else 'De cálculo'
    casos = [c for c in lv['cases'] if c['nature'] == nat]
    if not casos:
        raise ValueError(f'Pré-dimensionamento: cadastre uma combinação {nat.lower()} (a do limite do solo).')
    sig = soil['limit']
    if sig <= 0:
        raise ValueError('Pré-dimensionamento: informe o limite do solo.')
    p1, s1 = lv['P1'], lv['footing1']
    z, f = lv['z'], lv['f']

    def r1(c, B1):
        e1 = B1/2-f-p1['bx']/2
        return c['N1']*z/(z-e1) if z > e1 else float('inf')

    B1 = None
    for c in casos:
        R = 1.2*c['N1']
        for _ in range(30):
            b = max(_acima(sqrt(KMAJ*R/sig/2)), _acima(f+p1['bx']))
            Rn = r1(c, b)
            if .95*Rn <= R <= 1.05*Rn:
                break
            R = Rn
        B1 = b if B1 is None else max(B1, b)
    A1 = max(_acima(max(KMAJ*r1(c, B1)/sig/B1 for c in casos)), _acima(p1['by']))
    bw = max(_acima(p1['by']+.05), .20)
    h1 = max(_acima((A1-bw)/3), .30)
    lv['footing1'] = dict(A=A1, B=B1, h=h1, h0=min(max(_acima(h1/3), .20), h1))
    lv['beam'] = dict(lv['beam'], bw=bw, h=h1)
    m = project.get('materials')
    calc = [c for c in lv['cases'] if c['nature'] == 'De cálculo']
    if m and calc:
        mat = dz.Materiais.de(m)
        cover = project['footing']['cover']
        hv = h1
        while hv < 3.:
            lv['beam']['h'] = hv
            v = dimensionar_viga(lv, mat, cover, m.get('column_bar_diameter'), calc)
            ok = (v['superior']['ok'] and v['estribos_sapata']['ok_biela'] and v['estribos_vao']['ok_biela']
                  and (v['arranque_P1'] is None or v['arranque_P1']['ok']))
            if ok:
                break
            hv = round(hv+PASSO, 6)
    p2 = lv['P2']
    N2r = max(reacoes(lv, c['N1'], c['N2'])['N2_projeto'] for c in casos)
    S2 = KMAJ*max(N2r, 0.)/sig
    # balanços iguais: (bx + 2c)(by + 2c) = S2
    a, b = p2['bx'], p2['by']
    cb = (-(a+b)+sqrt((a+b)**2+4*max(S2-a*b, 0.)))/4
    B2, L2 = _acima(a+2*cb), _acima(b+2*cb)
    lv['footing2'] = dict(B=B2, L=L2, h=max(_acima(max(B2-a, L2-b)/3), .30))
    # ajuste com os pesos reais (sapata, viga sobre a sapata e reaterro): aumenta A1 e a sapata
    # do P2 em passos de 5 cm até a pressão e a capacidade de carga atenderem
    q = copy.deepcopy(project)
    q['lever'] = lv
    for _ in range(60):
        if _geo_ok(projeto_sapata1(q, lv)):
            break
        s1 = lv['footing1']
        s1['A'] = round(s1['A']+PASSO, 6)
        s1['h'] = max(s1['h'], _acima((s1['A']-bw)/3))
        lv['beam']['h'] = max(lv['beam']['h'], s1['h'])
    for _ in range(60):
        p2s = projeto_sapata2(q, lv)
        p2s['materials'] = None
        if _geo_ok(p2s):
            break
        s2 = lv['footing2']
        s2['B'], s2['L'] = round(s2['B']+PASSO, 6), round(s2['L']+PASSO, 6)
        s2['h'] = max(s2['h'], _acima(max(s2['B']-a, s2['L']-b)/3))
    if m:
        from .analysis import analyze
        for _ in range(30):
            if not any(k['estado'] == 'Não atende' for r in analyze(projeto_sapata2(q, lv))['results']
                       for k in r['checks']):
                break
            lv['footing2']['h'] = round(lv['footing2']['h']+PASSO, 6)
    return lv


def _geo_ok(p):
    from .analysis import analyze
    nomes = ('Pressão de borda × limite informado', 'Capacidade de carga')
    return not any(k['estado'] == 'Não atende' and k['verificacao'] in nomes
                   for r in analyze(p)['results'] for k in r['checks'])
