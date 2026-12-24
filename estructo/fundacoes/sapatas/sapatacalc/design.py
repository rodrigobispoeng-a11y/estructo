"""Dimensionamento estrutural da sapata (altura constante ou trapezoidal; NBR 6118:2026), por combinação de
cálculo, sobre um campo de pressões do solo: o contato afim (modelo rígido) ou as reações da placa
sobre molas (modelo flexível).

Pilares girados, circulares ou poligonais entram por um retângulo equivalente alinhado aos eixos,
de mesma área e mesmo centroide, com a proporção da caixa envolvente (flexão, cortante, distribuição
da carga na placa e coeficiente K); a punção usa o contorno real (envoltória convexa da seção).

Convenções (as de analysis.py): x, y no plano, z para cima; N positivo em compressão; momentos
pela mão direita, com ex = My/N e ey = −Mx/N para a resultante da reação. Momento fletor positivo
traciona a face inferior. A pressão de dimensionamento é a reação do solo menos o peso próprio
da combinação (q − g), uniforme ou, na trapezoidal, proporcional à espessura: o peso próprio
não flete a placa apoiada no solo.
Unidades: kN, m, kPa; armaduras em cm² e cm²/m nos resultados.
"""
from dataclasses import dataclass
from math import sqrt, ceil, floor, cos, sin, pi, atan2
import numpy as np

from .geometry import moments, clip_positive, outline, distance_segment, intersects, contains, edges
from . import rules
from .forma import PesoUniforme, chave_pontos
from estructo.geometria import nucleo

_rs = nucleo.modulo()

EPS = 1e-9
ATENDE, NAO_ATENDE, NAO_VERIFICADO, NAO_APLICAVEL = ('Atende', 'Não atende', 'Não verificado',
                                                     'Não aplicável')


def check(name, state, detail, source='', escopo=True):
    """Linha de verificação. escopo=False marca uma verificação que o programa não faz por
    decisão de escopo (fica «Não verificado» na tabela e nas pendências, mas não torna o
    dimensionamento incompleto). Hoje nenhuma verificação usa escopo=False: torção Mz e tração
    local voltaram a contar como pendência na 0.7.19, a favor da segurança."""
    c = dict(verificacao=name, estado=state, detalhe=detail, fonte=source)
    if not escopo:
        c['fora_do_escopo'] = True
    return c


def pendente(c):
    """A verificação pede ação do projetista: não atende, ou não foi feita por falta de dados
    (as fora do escopo do programa só informam)."""
    return c['estado'] == NAO_ATENDE or (c['estado'] == NAO_VERIFICADO and not c.get('fora_do_escopo'))


# ---------------------------------------------------------------- materiais e pilares


@dataclass(frozen=True)
class Materiais:
    fck: float
    fyk: float
    gamma_c: float
    gamma_s: float
    phi: float          # mm
    alpha_e: float
    # Estructo, D-423 (Eng. Rodrigo, 20/11/2026): eixo das barras da camada externa (0: x, o padrão do SapataCalc; 1:
    # y). O detalhe põe por baixo a direção de maior momento por metro, como as pranchas do escritório
    externa: int = 0

    def ofs(self, eixo):
        """m, do cobrimento ao eixo da barra paralela a `eixo`: Ø/2 na camada externa, 1,5·Ø na interna (E8)."""
        return self.phi/1000*(.5 if eixo == self.externa else 1.5)

    @property
    def fcd(self):      # kPa
        return self.fck/self.gamma_c*1000

    @property
    def fyd(self):      # kPa
        return self.fyk/self.gamma_s*1000

    @classmethod
    def de(cls, m):
        return cls(m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'], m['bar_diameter'], m['alpha_e'],
                   1 if m.get('outer_layer', 'x') == 'y' else 0)


@dataclass(frozen=True)
class Pilar:
    """Seção do pilar para o dimensionamento. (x, y) é o centroide; bx × by, o retângulo
    equivalente alinhado aos eixos; `contorno`, a envoltória convexa anti-horária da seção real
    (None: o próprio retângulo); (xr, yr), o ponto de referência dos esforços informados."""
    id: str
    x: float
    y: float
    bx: float
    by: float
    contorno: tuple = None
    forma: str = 'Retangular alinhado'
    area_real: float = None
    xr: float = None
    yr: float = None

    @property
    def caixa(self):
        return (self.x-self.bx/2, self.x+self.bx/2, self.y-self.by/2, self.y+self.by/2)

    @property
    def poligono(self):
        if self.contorno is not None:
            return list(self.contorno)
        x0, x1, y0, y1 = self.caixa
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    @property
    def area(self):
        return self.bx*self.by if self.area_real is None else self.area_real

    @property
    def equivalente(self):
        return self.contorno is not None


def envoltoria_convexa(pontos):
    """Envoltória convexa anti-horária (cadeia monótona de Andrew), sem pontos colineares."""
    pts = sorted(set((float(x), float(y)) for x, y in pontos))
    if len(pts) < 3:
        return pts

    def cr(o, a, b):
        return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    inf, sup = [], []
    for p in pts:
        while len(inf) >= 2 and cr(inf[-2], inf[-1], p) <= 1e-12:
            inf.pop()
        inf.append(p)
    for p in reversed(pts):
        while len(sup) >= 2 and cr(sup[-2], sup[-1], p) <= 1e-12:
            sup.pop()
        sup.append(p)
    return inf[:-1]+sup[:-1]


def pilar_alinhado(col):
    """Pilar retangular com rotação múltipla de 90° como caixa alinhada; senão None."""
    if col['shape'] != 'Retangular':
        return None
    giro = col['angle'] % 180
    if abs(giro) < 1e-9 or abs(giro-180) < 1e-9:
        return Pilar(col['id'], col['x'], col['y'], col['width'], col['depth'], xr=col['x'], yr=col['y'])
    if abs(giro-90) < 1e-9:
        return Pilar(col['id'], col['x'], col['y'], col['depth'], col['width'], xr=col['x'], yr=col['y'])
    return None


def pilar_de(col):
    """Pilar de qualquer forma: o retangular alinhado entra exato; os demais pelo retângulo
    equivalente (mesma área e centroide, bx/by = largura/altura da caixa envolvente)."""
    p = pilar_alinhado(col)
    if p is not None:
        return p
    if col['shape'] == 'Circular':
        A, xc, yc = pi*col['diameter']**2/4, col['x'], col['y']
        pts = outline(col, 64)
        forma = 'Circular'
    else:
        pts = outline(col)
        A, Sx, Sy, *_ = moments(pts)
        xc, yc = Sx/A, Sy/A
        forma = 'Retangular girado' if col['shape'] == 'Retangular' else 'Poligonal'
    wx = max(x for x, _ in pts)-min(x for x, _ in pts)
    wy = max(y for _, y in pts)-min(y for _, y in pts)
    bx, by = sqrt(A*wx/wy), sqrt(A*wy/wx)
    return Pilar(col['id'], xc, yc, bx, by, tuple(envoltoria_convexa(pts)), forma, A, col['x'], col['y'])


def distancia_poligonos(a, b):
    """Menor distância entre dois polígonos (0 se se tocam ou se sobrepõem)."""
    if any(intersects(u, v, w, z) for u, v in edges(a) for w, z in edges(b)) or \
            contains(a[0], b) or contains(b[0], a):
        return 0.
    return min(min(distance_segment(p, u, v) for p in a for u, v in edges(b)),
               min(distance_segment(p, u, v) for p in b for u, v in edges(a)))


def grupos_proximos(pilares, limite):
    """Conjuntos (ordem original) de pilares cuja distância entre contornos é < limite,
    pela relação transitiva; só grupos com dois ou mais."""
    pai = list(range(len(pilares)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    for i, a in enumerate(pilares):
        for j in range(i+1, len(pilares)):
            if distancia_poligonos(a.poligono, pilares[j].poligono) < limite:
                pai[raiz(j)] = raiz(i)
    grupos = {}
    for i in range(len(pilares)):
        grupos.setdefault(raiz(i), []).append(i)
    return [g for g in grupos.values() if len(g) > 1]


def altura_util(h, cover, phi_mm):
    """d médio das duas camadas da malha inferior: h − c − Ø (19.5.2.1: d = (dx + dy)/2). Só a
    punção usa o d médio; flexão e cortante usam o d de cada camada (altura_util_camada)."""
    return h-cover-phi_mm/1000


def altura_util_camada(h, cover, phi_mm, eixo, externa=0):
    """d da camada das barras paralelas ao eixo (0: x; 1: y). Ordem do detalhamento: barras em x
    na camada externa (d_x = h − c − Ø/2) e barras em y sobre elas (d_y = d_x − Ø); na malha
    superior, a mesma ordem a partir do topo."""
    return h-cover-phi_mm/1000*(.5 if eixo == externa else 1.5)


# ---------------------------------------------------------------- campos de pressão


def _clip_rect(poly, x0, x1, y0, y1):
    for coef in ((-x0, 1., 0.), (x1, -1., 0.), (-y0, 0., 1.), (y1, 0., -1.)):
        if len(poly) < 3:
            return []
        poly = clip_positive(poly, coef)
    return poly


def _clip_convex(poly, convex):
    for (px, py), (qx, qy) in zip(convex, convex[1:]+convex[:1]):
        if len(poly) < 3:
            return []
        b, c = -(qy-py), qx-px
        poly = clip_positive(poly, (-(b*px+c*py), b, c))
    return poly


def _momentos(poly):
    return moments(poly) if len(poly) >= 3 else (0.,)*6


def _momentos_convexo(poly, convex):
    """`_momentos(_clip_convex(poly, convex))`. ADR-0017 (11/12/2026): o laço inteiro no núcleo compilado quando ele
    existe (igual bit a bit; F1 da 3ª rodada do ranking de desempenho: 25 % do global sem pilares estava aqui)."""
    if _rs is not None:
        r, numpy = _rs.momentos_recorte_convexo(poly, convex)
        # mesmo tipo da referência: com uma coordenada numpy.float64 no recorte, os momentos saem numpy.float64
        return tuple(np.float64(v) for v in r) if numpy else r
    return _momentos(_clip_convex(poly, convex))

# PG.40 (11/12/2026): na busca da punção (80 contornos por combinação e por altura tentada) o mesmo polígono ativo é
# recortado pelo mesmo contorno muitas vezes (OBRA-3: 135 mil recortes, 2.686 diferentes). Os momentos do recorte
# ficam guardados pelo valor das coordenadas (com o sinal do zero), a mesma conta, o mesmo resultado bit a bit.
_RECORTES: dict = {}
_RECORTES_MAX = 50_000


def _momentos_recorte(poly, convex):
    """_momentos(_clip_convex(poly, convex)), guardado pelo valor (PG.40); a conta, no núcleo compilado quando existe."""
    chave = chave_pontos(poly, convex)
    m = _RECORTES.get(chave)
    if m is None:
        if len(_RECORTES) >= _RECORTES_MAX:
            _RECORTES.clear()
        m = _RECORTES[chave] = _momentos_convexo(poly, convex)
    return m


def _peso_poligono(peso, base, convexo):
    if isinstance(peso, PesoUniforme):
        return peso.g*_momentos_recorte(base, convexo)[0]
    return peso.poligono(convexo)


def _peso(g):
    """g (kPa) uniforme ou um objeto de peso variável (forma.PesoVariavel)."""
    return g if hasattr(g, 'retangulo') else PesoUniforme(g)


class CampoRigido:
    """q = max(0, a + bx + cy) no polígono ativo; peso próprio g uniforme ou variável."""

    def __init__(self, contato, B, L, g):
        self.a, self.b, self.c = contato.a, contato.b, contato.c
        self.ativo = [tuple(p) for p in contato.polygon]
        self.B, self.L = B, L
        self.peso = _peso(g)
        self.g = self.peso.g

    def retangulo(self, x0, x1, y0, y1):
        """(∫(q−g) dA, ∫(q−g)x dA, ∫(q−g)y dA) na região retangular (limitada à base)."""
        x0, x1 = max(x0, -self.B/2), min(x1, self.B/2)
        y0, y1 = max(y0, -self.L/2), min(y1, self.L/2)
        if x1 <= x0 or y1 <= y0:
            return 0., 0., 0.
        A, Sx, Sy, Sxx, Sxy, Syy = _momentos(_clip_rect(self.ativo, x0, x1, y0, y1))
        a, b, c = self.a, self.b, self.c
        W, Wx, Wy = self.peso.retangulo(x0, x1, y0, y1)
        return (a*A+b*Sx+c*Sy-W, a*Sx+b*Sxx+c*Sxy-Wx, a*Sy+b*Sxy+c*Syy-Wy)

    def poligono(self, convexo):
        """∫(q−g) dA dentro do polígono convexo (anti-horário), limitado à base."""
        base = [(-self.B/2, -self.L/2), (self.B/2, -self.L/2), (self.B/2, self.L/2), (-self.B/2, self.L/2)]
        A, Sx, Sy, *_ = _momentos_recorte(self.ativo, convexo)
        return self.a*A+self.b*Sx+self.c*Sy-_peso_poligono(self.peso, base, convexo)

    def pressao(self, x, y):
        return np.maximum(0., self.a+self.b*np.asarray(x)+self.c*np.asarray(y))


class CampoPlaca:
    """Reações nodais da placa: cada nó representa a sua célula de influência."""

    def __init__(self, coords, pressao, a, b, B, L, g):
        self.x, self.y = coords[:, 0], coords[:, 1]
        self.p = pressao
        self.a, self.b, self.B, self.L = a, b, B, L
        self.peso = _peso(g)
        self.g = self.peso.g
        self.cx0 = np.maximum(self.x-a/2, -B/2); self.cx1 = np.minimum(self.x+a/2, B/2)
        self.cy0 = np.maximum(self.y-b/2, -L/2); self.cy1 = np.minimum(self.y+b/2, L/2)

    def retangulo(self, x0, x1, y0, y1):
        x0, x1 = max(x0, -self.B/2), min(x1, self.B/2)
        y0, y1 = max(y0, -self.L/2), min(y1, self.L/2)
        if x1 <= x0 or y1 <= y0:
            return 0., 0., 0.
        ox0, ox1 = np.maximum(self.cx0, x0), np.minimum(self.cx1, x1)
        oy0, oy1 = np.maximum(self.cy0, y0), np.minimum(self.cy1, y1)
        lx, ly = np.maximum(0., ox1-ox0), np.maximum(0., oy1-oy0)
        f = self.p*lx*ly
        W, Wx, Wy = self.peso.retangulo(x0, x1, y0, y1)
        return (float(f.sum())-W, float((f*(ox0+ox1)/2).sum())-Wx, float((f*(oy0+oy1)/2).sum())-Wy)

    def poligono(self, convexo):
        dentro = np.ones(self.x.size, dtype=bool)
        for (px, py), (qx, qy) in zip(convexo, convexo[1:]+convexo[:1]):
            dentro &= (qx-px)*(self.y-py)-(qy-py)*(self.x-px) >= -EPS
        areas = (self.cx1-self.cx0)*(self.cy1-self.cy0)
        base = [(-self.B/2, -self.L/2), (self.B/2, -self.L/2), (self.B/2, self.L/2), (-self.B/2, self.L/2)]
        return float((self.p*areas)[dentro].sum())-_peso_poligono(self.peso, base, convexo)


# ---------------------------------------------------------------- cargas dos pilares


@dataclass(frozen=True)
class CargaPilar:
    pilar: Pilar
    N: float
    Mx: float
    My: float

    def faixa(self, eixo, s, lado):
        """(força, momento em relação a s) da parte da carga além do corte s, do lado `lado`
        (+1: coordenadas maiores que s). eixo 0: corte perpendicular a x; 1: a y. A carga é a
        pressão linear sobre a seção do pilar que reproduz N e o momento na direção do eixo."""
        p = self.pilar
        if eixo == 0:
            c, dim, outro = p.x, p.bx, p.by
            m = self.My          # ex = My/N
        else:
            c, dim, outro = p.y, p.by, p.bx
            m = -self.Mx         # ey = −Mx/N
        u0, u1 = c-dim/2, c+dim/2
        if lado > 0:
            u0 = max(u0, s)
        else:
            u1 = min(u1, s)
        if u1 <= u0:
            return 0., 0.
        alfa = self.N/dim                  # kN/m (integrado na outra dimensão)
        beta = 12*m/dim**3                 # kN/m² por m de afastamento do centro

        def prim(u):                       # ∫(α + β(u−c)) du e ∫(α + β(u−c))(u−s) du
            f = alfa*u+beta*(u-c)**2/2
            mm = alfa*(u**2/2-s*u)+beta*((u-c)**3/3+(c-s)*(u-c)**2/2)
            return f, mm
        f1, m1 = prim(u1)
        f0, m0 = prim(u0)
        return f1-f0, lado*(m1-m0)


def esforcos_corte(campo, cargas, eixo, s, lado, B, L):
    """Cortante e momento (positivo: tração embaixo) no corte s, pela parte do lado `lado`:
    reação líquida do solo menos as cargas dos pilares dessa parte."""
    if eixo == 0:
        reg = (s, B/2, -L/2, L/2) if lado > 0 else (-B/2, s, -L/2, L/2)
        F, Fx, _ = campo.retangulo(*reg)
        braco = Fx-s*F if lado > 0 else s*F-Fx
    else:
        reg = (-B/2, B/2, s, L/2) if lado > 0 else (-B/2, B/2, -L/2, s)
        F, _, Fy = campo.retangulo(*reg)
        braco = Fy-s*F if lado > 0 else s*F-Fy
    V, M = F, braco
    for c in cargas:
        f, m = c.faixa(eixo, s, lado)
        V -= f
        M -= m
    return V, M


def momento_do_peso(campo, eixo, s, lado, B, L):
    """Momento no corte s do peso próprio (e reaterro) que `esforcos_corte` desconta da reação do solo, pela mesma parte
    do lado `lado`. Somado ao momento de `esforcos_corte`, dá a flexão com a pressão bruta no solo (critério de projeto
    do TQS, DIMSAP.LST: o peso da sapata não é descontado; D-2366)."""
    if eixo == 0:
        reg = (s, B/2, -L/2, L/2) if lado > 0 else (-B/2, s, -L/2, L/2)
        W, Wx, _ = campo.peso.retangulo(*reg)
        return Wx-s*W if lado > 0 else s*W-Wx
    reg = (-B/2, B/2, s, L/2) if lado > 0 else (-B/2, B/2, -L/2, s)
    W, _, Wy = campo.peso.retangulo(*reg)
    return Wy-s*W if lado > 0 else s*W-Wy


# ---------------------------------------------------------------- flexão


def armadura_flexao(Md, b, d, h, mat, area=None):
    """As (m²) para Md (kN·m, módulo) na largura comprimida b (m); devolve dict com a verificação
    de x/d. As,mín = ρmín·área da seção (b·h na retangular; `area`, a área real, na de altura
    variável), ρmín pela Tabela 17.3 no seu domínio e pelo Md,mín fora dele (rules.rho_min_material)."""
    ac, lam = rules.bloco(mat.fck)
    as_min = rules.rho_min_material(mat.fck, mat.fyk, mat.gamma_c, mat.gamma_s)*(b*h if area is None else area)
    if Md <= EPS:
        return dict(Md=0., As=0., As_min=as_min, x_d=0., ok=True)
    disc = d*d-2*Md/(ac*mat.fcd*b)
    if disc < 0:
        return dict(Md=Md, As=None, As_min=as_min, x_d=None, ok=False)
    lx = d-sqrt(disc)
    x_d = lx/lam/d
    As = Md/(mat.fyd*(d-lx/2))
    return dict(Md=Md, As=As, As_min=as_min, x_d=x_d, ok=x_d <= rules.x_d_limite(mat.fck)+1e-12)


_MEMORIA_FLEXAO: dict = {}
MEMORIA_FLEXAO_MAX = 20000


def armadura_flexao_secao(Md, u, t, d, mat, n=60):
    """`_armadura_flexao_secao` guardada pelo conteúdo da entrada (IU.F15, 05/12/2026: a sapata associada repetia a
    mesma seção milhares de vezes). Chave: pickle dos argumentos (valores e tipos exatos); devolve uma cópia do dict."""
    import pickle
    try:
        chave = pickle.dumps((Md, np.asarray(u), np.asarray(t), d, mat, n), protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:                    # noqa: BLE001 (entrada que não serializa: a conta direta)
        return _armadura_flexao_secao(Md, u, t, d, mat, n)
    r = _MEMORIA_FLEXAO.get(chave)
    if r is None:
        r = _armadura_flexao_secao(Md, u, t, d, mat, n)
        if len(_MEMORIA_FLEXAO) >= MEMORIA_FLEXAO_MAX:
            _MEMORIA_FLEXAO.clear()
        _MEMORIA_FLEXAO[chave] = r
    return dict(r)


_VARREDURAS: dict = {}


def _varredura_guardada(u, t, d, mat, conta):
    """PG.40 (11/12/2026): a varredura do momento resistente em 201 profundidades só depende da seção (u, t, d, mat),
    não de Md; as combinações e as tentativas repetem a mesma seção. Guardada pelo pickle da seção (valores e tipos
    exatos), a mesma conta; o array guardado não é alterado por quem o usa."""
    import pickle
    try:
        chave = pickle.dumps((u, t, d, mat), protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:                    # noqa: BLE001 (entrada que não serializa: a conta direta)
        return conta()
    ms = _VARREDURAS.get(chave)
    if ms is None:
        if len(_VARREDURAS) >= MEMORIA_FLEXAO_MAX:
            _VARREDURAS.clear()
        ms = _VARREDURAS[chave] = conta()
        ms.flags.writeable = False
    return ms


def _bloco_no_nucleo(t, w, h, d, b_topo, ac_fcd, Md, y_max, n):
    """PG.77 (24/12/2026): a bissecção do `mr_escalar` no núcleo compilado (nucleo/src/sapata.rs, igual bit a bit), com o
    produto escalar da OpenBLAS do numpy; None sem ele (a bissecção em Python, a referência)."""
    f = getattr(_rs, 'sapata_bloco_do_momento', None)
    ddot = None if f is None else nucleo.ddot_conferido()
    if ddot is None or not t.flags.c_contiguous:
        return None
    return f(ddot, t, w, h, d, b_topo, ac_fcd, Md, y_max, n)


def _armadura_flexao_secao(Md, u, t, d, mat, n=60):
    """As (m²) para Md (kN·m, módulo) com compressão no topo da seção real de espessura t(u)
    (fundo plano, fibra mais comprimida na cota h = máx t, d medido dela): o bloco retangular de
    profundidade y = λx comprime todo o concreto acima da cota h − y, a plataforma e as rampas que
    ela alcança. Quando o bloco passa da plataforma, a largura diminui em direção à fibra mais
    comprimida e a tensão é 0,9·αc·fcd (17.2.2). As,mín pela área real da seção. Devolve o dict de
    armadura_flexao, com b_c = largura média comprimida (Ac/y)."""
    u, t = np.asarray(u, dtype=float), np.asarray(t, dtype=float)
    h = float(t.max())
    area = float(np.trapezoid(t, u))
    ac, lam = rules.bloco(mat.fck)
    as_min = rules.rho_min_material(mat.fck, mat.fyk, mat.gamma_c, mat.gamma_s)*area
    if Md <= EPS:
        return dict(Md=0., As=0., As_min=as_min, x_d=0., ok=True, b_c=0.)
    b_topo = float(np.trapezoid((t >= h-1e-9).astype(float), u))
    # pesos da regra do trapézio: ∫f du = Σ w·f (o mesmo valor de np.trapezoid, sem o custo da
    # chamada repetida milhares de vezes na varredura e na bissecção)
    du = np.diff(u)
    w = np.zeros_like(u)
    w[:-1] += du/2
    w[1:] += du/2

    def resultante(y):
        """(R, zc, A) para a profundidade y do bloco; y pode ser um array (eixo novo na frente)."""
        y = np.asarray(y, dtype=float)
        c = np.maximum(t-(h-y[..., None]), 0.)
        A = c@w
        Szc = (c*(2*y[..., None]-c))@w/2
        tem = A > EPS
        zc = np.divide(Szc, A, out=np.zeros_like(A), where=tem)   # profundidade do centroide abaixo do topo
        sig = ac*mat.fcd*np.where(A > b_topo*y*(1+1e-6), .9, 1.)
        A = np.where(tem, A, 0.)
        return sig*A, zc, A

    def mr(y):
        R, zc, _ = resultante(y)
        return R*(d-zc)

    def mr_escalar(y):
        """mr(y) para um y só, sem o custo das funções vetoriais (chamado na bissecção)."""
        c = np.maximum(t-(h-y), 0.)
        A = c@w
        if A <= EPS:
            return 0.
        zc = ((c*(2*y-c))@w)/2/A
        sig = ac*mat.fcd*(.9 if A > b_topo*y*(1+1e-6) else 1.)
        return sig*A*(d-zc)

    # momento resistente cresce com y até o máximo em [0, d]; bissecção no ramo crescente
    ys = np.linspace(0., d, 201)
    ms = _varredura_guardada(u, t, d, mat, lambda: mr(ys))
    k = int(np.argmax(ms))
    if Md > ms[k]:
        return dict(Md=Md, As=None, As_min=as_min, x_d=None, ok=False, b_c=None)
    y = _bloco_no_nucleo(t, w, h, d, b_topo, ac*mat.fcd, Md, float(ys[k]), n)
    if y is None:
        lo, hi = 0., float(ys[k])
        for _ in range(n):
            y = (lo+hi)/2
            lo, hi = (y, hi) if mr_escalar(y) < Md else (lo, y)
        y = (lo+hi)/2
    R, zc, A = (float(v) for v in resultante(y))
    x_d = y/lam/d
    return dict(Md=Md, As=R/mat.fyd, As_min=as_min, x_d=x_d, ok=x_d <= rules.x_d_limite(mat.fck)+1e-12,
                b_c=A/y)


def arranjo(As, largura, h, cover, phi_mm):
    """Barras de Ø fixo distribuídas na largura: quantidade e espaçamento (m). Espaçamento
    máximo 20.1 (≤ 2h e ≤ 20 cm) e livre mínimo 18.3.2.2 (≥ 2 cm, Ø e 1,2·dmáx)."""
    ab = rules.area_barra(phi_mm)
    util = max(largura-2*cover-phi_mm/1000, 1e-3)
    smax = min(rules.ESPACAMENTO_MAX, 2*h)
    n = max(2, ceil(As/ab - 1e-9), ceil(util/smax - 1e-9)+1)
    s = util/(n-1)
    livre_min = max(.02, phi_mm/1000, 1.2*rules.DMAX_AGREGADO)
    return dict(n=n, phi=phi_mm, s=s, As=n*ab, ok=s-phi_mm/1000 >= livre_min-1e-9, s_max=smax)


# ---------------------------------------------------------------- cortante


def cortante_laje(VSd, bw, d, rho1, mat):
    """19.4.1, sem protensão; k = |1,6 − d| ≥ 1 (armadura inferior de face a face, 22.6.4.1.1);
    τRd = 0,25·fctd limitado ao correspondente a fck = 60 MPa (19.4.1, p. 161)."""
    trd = .25*rules.fctd(min(mat.fck, 60.), mat.gamma_c)*1000
    k = max(1., 1.6-d)
    vrd1 = trd*k*(1.2+40*min(rho1, .02))*bw*d
    return vrd1


def cortante_viga(VSd, bw, d, mat):
    """17.4.2.2, modelo I, flexão simples: VRd2, Vc0 e estribos verticais (90°). Não é usada nas
    sapatas (que não levam estribos detalhados): o cortante é sempre o da laje, 19.4.1."""
    av2 = 1-mat.fck/250
    vrd2 = .27*av2*mat.fcd*bw*d
    vc = .6*rules.fctd(mat.fck, mat.gamma_c)*1000*bw*d
    fywd = min(mat.fyd, 435e3)
    asw_min = .2*rules.fctm(mat.fck)/mat.fyk*bw                     # m²/m (17.4.1.1.1)
    asw = max(asw_min, (VSd-vc)/(.9*d*fywd)) if VSd > vc else asw_min
    return vrd2, vc, asw


# ---------------------------------------------------------------- punção


def offset_convexo(poligono, r, passos=16):
    """Polígono convexo anti-horário afastado r (soma de Minkowski com o círculo de raio r):
    arestas transladadas pela normal externa e arcos nos vértices, `passos` por quarto de volta."""
    if r <= EPS:
        return list(poligono)
    n = len(poligono)
    pts = []
    for i, (vx, vy) in enumerate(poligono):
        ax, ay = poligono[i-1]
        bx, by = poligono[(i+1) % n]
        a0 = atan2(-(vx-ax), vy-ay)            # normal externa da aresta que chega
        a1 = atan2(-(bx-vx), by-vy)            # normal externa da aresta que sai
        da = (a1-a0) % (2*pi)
        k = max(1, ceil(da/(pi/2)*passos-1e-9))
        for j in range(k+1):
            t = a0+da*j/k
            pts.append((vx+r*cos(t), vy+r*sin(t)))
    return pts


def contorno_offset(p, r, passos=16):
    """Contorno do pilar (real, convexo) afastado r, com cantos em arco (PG.40: guardado pelo valor; devolve uma
    lista nova a cada chamada)."""
    chave = ("offset", passos) + chave_pontos(p.poligono, ((r,),))
    pts = _RECORTES.get(chave)
    if pts is None:
        if len(_RECORTES) >= _RECORTES_MAX:
            _RECORTES.clear()
        pts = _RECORTES[chave] = tuple(offset_convexo(p.poligono, r, passos))
    return list(pts)


def _no_contorno_da_base(a, b, B, L):
    for i, lim in ((0, B/2), (1, L/2)):
        if abs(abs(a[i])-lim) < 1e-7 and abs(abs(b[i])-lim) < 1e-7 and abs(a[i]-b[i]) < 1e-7:
            return True
    return False


def _recorte_segmento(a, b, B, L):
    """Trecho do segmento dentro da base (Liang–Barsky)."""
    t0, t1 = 0., 1.
    dx, dy = b[0]-a[0], b[1]-a[1]
    for pp, qq in ((-dx, a[0]+B/2), (dx, B/2-a[0]), (-dy, a[1]+L/2), (dy, L/2-a[1])):
        if abs(pp) < EPS:
            if qq < -EPS:
                return None
            continue
        t = qq/pp
        if pp < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
    if t1 <= t0+EPS:
        return None
    return (a[0]+t0*dx, a[1]+t0*dy), (a[0]+t1*dx, a[1]+t1*dy)


def _int_abs(e0, e1, comp):
    """∫|e| dℓ num segmento em que e varia linearmente de e0 a e1."""
    if e0*e1 >= 0:
        return abs(e0+e1)/2*comp
    t = e0/(e0-e1)
    return (abs(e0)*t+abs(e1)*(1-t))/2*comp


def perimetro(poligono, p, B, L, excluir_borda):
    """(u, Wpx, Wpy) do contorno dentro da base (PG.40: guardado pelo valor; a busca da punção pede o mesmo contorno
    em cada combinação). Ver `_perimetro`."""
    chave = ("perimetro", excluir_borda) + chave_pontos(poligono, ((p.x, p.y, B, L),))
    r = _RECORTES.get(chave)
    if r is None:
        if len(_RECORTES) >= _RECORTES_MAX:
            _RECORTES.clear()
        r = _RECORTES[chave] = _perimetro(poligono, p, B, L, excluir_borda)
    return r


def _perimetro(poligono, p, B, L, excluir_borda):
    """(u, Wpx, Wpy) do contorno dentro da base; Wpx = ∫|x − xc| dℓ (momento My) e Wpy =
    ∫|y − yc| dℓ (momento Mx), 19.5.2.2. Trechos sobre a borda da base são descartados
    quando excluir_borda (contorno C de pilar na divisa)."""
    u = wx = wy = 0.
    for a, b in zip(poligono, poligono[1:]+poligono[:1]):
        seg = _recorte_segmento(a, b, B, L)
        if seg is None:
            continue
        a2, b2 = seg
        if excluir_borda and _no_contorno_da_base(a2, b2, B, L):
            continue
        comp = sqrt((b2[0]-a2[0])**2+(b2[1]-a2[1])**2)
        if comp < 1e-9:
            continue
        if not excluir_borda and _no_contorno_da_base(a2, b2, B, L):
            continue
        u += comp
        wx += _int_abs(a2[0]-p.x, b2[0]-p.x, comp)
        wy += _int_abs(a2[1]-p.y, b2[1]-p.y, comp)
    return u, wx, wy


def puncao(carga, campo, d, B, L, mat, rho, contorno, regiao_raio, poligono=None):
    """τSd e τRd num contorno (C: r = 0; C′: r = 2d). Devolve dict ou None se o contorno não
    tem trecho dentro da base. `poligono`: contorno afastado regiao_raio deste polígono no lugar
    do pilar (C″ da armadura de punção retangular); centro e K continuam os do pilar."""
    p = carga.pilar
    poly = contorno_offset(p, regiao_raio) if poligono is None else offset_convexo(poligono, regiao_raio)
    u, wpx, wpy = perimetro(poly, p, B, L, excluir_borda=True)
    if u <= 1e-6:
        return None
    reducao = campo.poligono(poly)
    F = max(0., carga.N-reducao)
    # momentos: My com C1 = bx, Mx com C1 = by (Tabela 19.2)
    ky, kx = rules.coef_k(p.bx/p.by), rules.coef_k(p.by/p.bx)
    t = F/(u*d)+(ky*abs(carga.My)/(wpx*d) if wpx > 0 else 0)+(kx*abs(carga.Mx)/(wpy*d) if wpy > 0 else 0)
    if contorno == 'C':
        trd = .27*(1-mat.fck/250)*mat.fcd
    else:
        dcm = d*100
        ke = min(2., 1+sqrt(20/dcm))
        trd = .13*ke*(100*min(rho, .02)*mat.fck)**(1/3)*1000
    return dict(u=u, Wpx=wpx, Wpy=wpy, reducao=reducao, F=F, tau_sd=t, tau_rd=trd)


TOL_BORDA = 1e-3      # m: face do pilar a menos disso da borda da base conta como «na borda»


def _extremos(p):
    xs, ys = [v[0] for v in p.poligono], [v[1] for v in p.poligono]
    return (min(xs), max(xs)), (min(ys), max(ys))


def bordas_cortadas(p, r, B, L, tol=TOL_BORDA):
    """Bordas da base que cortam o contorno afastado r das faces do pilar, como (eixo, sinal):
    eixo 0 = bordas x = ±B/2, eixo 1 = bordas y = ±L/2."""
    out = []
    for eixo, (lo, hi), lim in ((0, _extremos(p)[0], B/2), (1, _extremos(p)[1], L/2)):
        if hi+r > lim+tol:
            out.append((eixo, 1))
        if lo-r < -lim-tol:
            out.append((eixo, -1))
    return out


def bordas_rentes(p, B, L, tol=TOL_BORDA):
    """Bordas da base em que a face do pilar está (pilar de borda ou de canto, 19.5.2.3-19.5.2.4)."""
    out = []
    for eixo, (lo, hi), lim in ((0, _extremos(p)[0], B/2), (1, _extremos(p)[1], L/2)):
        if hi >= lim-tol:
            out.append((eixo, 1))
        if lo <= -lim+tol:
            out.append((eixo, -1))
    return out


def _recorte_semiplano(a, b, eixo, sinal, c):
    """Trecho do segmento com sinal·coord[eixo] ≤ c (None se vazio)."""
    fa, fb = sinal*a[eixo]-c, sinal*b[eixo]-c
    if fa > EPS and fb > EPS:
        return None
    if fa <= EPS and fb <= EPS:
        return a, b
    t = fa/(fa-fb)
    m = (a[0]+t*(b[0]-a[0]), a[1]+t*(b[1]-a[1]))
    return (a, m) if fa <= EPS else (m, b)


def perimetro_reduzido(poligono, p, B, L, semiplanos):
    """(u*, ∫x dℓ, ∫y dℓ) do contorno dentro da base (sem os trechos sobre a borda), recortado
    pelos semiplanos (eixo, sinal, c): sinal·coord ≤ c."""
    u = sx = sy = 0.
    for a, b in zip(poligono, poligono[1:]+poligono[:1]):
        seg = _recorte_segmento(a, b, B, L)
        if seg is None or _no_contorno_da_base(seg[0], seg[1], B, L):
            continue
        for eixo, sinal, c in semiplanos:
            seg = _recorte_semiplano(seg[0], seg[1], eixo, sinal, c)
            if seg is None:
                break
        if seg is None:
            continue
        a2, b2 = seg
        comp = sqrt((b2[0]-a2[0])**2+(b2[1]-a2[1])**2)
        u += comp
        sx += (a2[0]+b2[0])/2*comp
        sy += (a2[1]+b2[1])/2*comp
    return u, sx, sy


def tau_rd1(d, rho, mat):
    """19.5.3.2: τRd1 = 0,13·(1 + √(20/d))·(100·ρ·fck)^(1/3), d em cm, ke ≤ 2, ρ ≤ 0,02 (kPa)."""
    return .13*min(2., 1+sqrt(20/(d*100)))*(100*min(rho, .02)*mat.fck)**(1/3)*1000


def puncao_borda(carga, campo, d, B, L, mat, rho, passos=64, raio=None):
    """Punção no contorno C′ (2d) de pilar com face na borda da base: 19.5.2.3 (borda) e 19.5.2.4
    (canto), NBR 6118:2026, p. 164-166.

    Borda: τSd = FSd/(u*·d) + K1·MSd1/(Wp1·d) + K2·MSd2/(Wp2·d), MSd1 = (MSd − MSd*) ≥ 0,
    MSd* = FSd·e* (e*: excentricidade do centroide de u* em relação ao centro do pilar, na direção
    perpendicular à borda), u* com os trechos perpendiculares à borda limitados ao menor entre
    1,5d e 0,5·C1 a partir da face interna (Fig. 19.3); u, Wp1 e Wp2 no perímetro u (contorno a 2d
    dentro da base); Wp pela integral de 19.5.2.2 (e medido do eixo pelo centro do pilar); K1 da
    Tabela 19.2 com C1 (perpendicular à borda)/C2; K2 com C2/(2·C1). MSd e MSd* em valor absoluto,
    como no texto. Canto: cada borda em separado, sem o termo do momento paralelo, K por C1/C2 com
    C1 perpendicular à borda adotada e os dois trechos de u* limitados (Fig. 19.4); vale o maior τSd.
    FSd = N menos a reação líquida dentro de C′ (19.5.2.1).

    Devolve None se nenhuma borda corta C′; dict com modelo None e `motivo` se o caso não é o
    de 19.5.2.3/19.5.2.4 (pilar não retangular alinhado, C′ cortado por borda que não toca o
    pilar, bordas opostas). `raio`: afastamento do contorno (padrão 2d, C′; o C″ da armadura de
    punção usa o seu, 19.5.3.4), com u* e τRd1 como em C′."""
    p = carga.pilar
    r = 2*d if raio is None else raio
    cortes = bordas_cortadas(p, r, B, L)
    if not cortes:
        return None
    rentes = bordas_rentes(p, B, L)
    if p.equivalente:
        return dict(modelo=None, motivo='C′ cortado pela borda da sapata com pilar não retangular alinhado: '
                                        '19.5.2.3/19.5.2.4 tratam o pilar retangular com face na borda livre')
    if not set(cortes) <= set(rentes):
        # recortado = True: pilar afastado de todas as bordas (só C′ é cortado); o chamador aplica o critério
        # do trecho dentro da sapata, como no C″ (0.7.20, decisão do responsável; auditoria EST-04)
        return dict(modelo=None, recortado=not rentes,
                    motivo='C′ cortado pela borda da sapata sem a face do pilar nessa borda: '
                           '19.5.2.3 (borda) e 19.5.2.4 (canto) tratam o pilar com a face na borda '
                           'livre, e a NBR não dá o modelo do pilar afastado da borda a menos de 2d')
    if len({e for e, _ in rentes}) < len(rentes) or len(rentes) > 2:
        return dict(modelo=None, motivo='pilar encostado em bordas opostas da sapata: fora de 19.5.2.3/19.5.2.4')
    poly = contorno_offset(p, r, passos)
    u, wpx, wpy = perimetro(poly, p, B, L, excluir_borda=True)
    reducao = campo.poligono(poly)
    F = max(0., carga.N-reducao)
    centro, dims = (p.x, p.y), (p.bx, p.by)
    semi = []
    for e, s in rentes:
        interna = centro[e]-s*dims[e]/2
        semi.append((e, s, s*interna+min(1.5*d, .5*dims[e])))
    ured, sx, sy = perimetro_reduzido(poly, p, B, L, semi)
    ecc = (abs(sx/ured-p.x), abs(sy/ured-p.y))
    M, W = (abs(carga.My), abs(carga.Mx)), (wpx, wpy)        # eixo 0: My (Wpx); eixo 1: Mx (Wpy)
    nomes = {(0, 1): 'x = +B/2', (0, -1): 'x = −B/2', (1, 1): 'y = +L/2', (1, -1): 'y = −L/2'}
    verif = []
    for e, s in rentes:
        o = 1-e
        C1, C2 = dims[e], dims[o]
        K1 = rules.coef_k(C1/C2)
        ms = F*ecc[e]
        m1 = max(M[e]-ms, 0.)
        t = F/(ured*d)+(K1*m1/(W[e]*d) if W[e] > 0 else 0.)
        v = dict(borda=nomes[(e, s)], C1=C1, C2=C2, K1=K1, MSd=M[e], e_star=ecc[e], MSd_star=ms, MSd1=m1,
                 Wp1=W[e])
        if len(rentes) == 1:
            K2 = rules.coef_k(C2/(2*C1))
            t += K2*M[o]/(W[o]*d) if W[o] > 0 else 0.
            v.update(K2=K2, MSd2=M[o], Wp2=W[o])
        v['tau_sd'] = t
        verif.append(v)
    return dict(modelo='borda' if len(rentes) == 1 else 'canto', u=u, u_red=ured, Wpx=wpx, Wpy=wpy,
                reducao=reducao, F=F, tau_sd=max(v['tau_sd'] for v in verif), tau_rd=tau_rd1(d, rho, mat),
                verificacoes=verif)


def puncao_busca(carga, campo, d, B, L, mat, rho, n=80, d_em=None):
    """Verificação complementar (EC2:2004, 6.4.4(2); fib MC2010, 7.3.5.3), não exigida pela NBR:
    busca do contorno crítico a ∈ (0, 2d], com τSd(a) como no C′ (reação líquida descontada
    dentro do contorno a, momentos com Wp(a) e K da Tabela 19.2) e τRd(a) = τRd1·2d/a, d junto ao
    pilar no fator 2d/a e o d do contorno (d_em) em τSd e no fator de escala de τRd1. Devolve o
    contorno de maior razão τSd/τRd (dict) ou None se nenhum contorno tem trecho na base ou se
    ρ ≤ 0 (sem armadura de flexão, τRd1 = 0: não há resistência para comparar).
    d_em(a): altura útil no contorno a (altura variável); None: d constante."""
    if rho <= 0:
        return None
    p = carga.pilar
    ky, kx = rules.coef_k(p.bx/p.by), rules.coef_k(p.by/p.bx)
    pior = None
    d0 = d
    rentes = bordas_rentes(p, B, L)
    for i in range(1, n+1):
        a = 2*d0*i/n
        # contorno cortado por borda que não toca o pilar: fora do domínio (como no C′, 19.5.2.3); os
        # contornos maiores também são cortados (auditoria EST-01: o pedaço que sobra, com o MSd
        # inteiro e quase toda a reação descontada, dava τSd fictício)
        if any(cb not in rentes for cb in bordas_cortadas(p, a, B, L)):
            break
        d = d0 if d_em is None else d_em(a)
        trd1 = .13*min(2., 1+sqrt(20/(d*100)))*(100*min(rho, .02)*mat.fck)**(1/3)*1000
        poly = contorno_offset(p, a)
        u, wpx, wpy = perimetro(poly, p, B, L, excluir_borda=True)
        if u <= 1e-6:
            continue
        reducao = campo.poligono(poly)
        F = max(0., carga.N-reducao)
        t = F/(u*d)+(ky*abs(carga.My)/(wpx*d) if wpx > 0 else 0)+(kx*abs(carga.Mx)/(wpy*d) if wpy > 0 else 0)
        trd = trd1*2*d0/a
        if pior is None or t/trd > pior['razao']:
            pior = dict(a=a, a_d=a/d0, u=u, reducao=reducao, F=F, tau_sd=t, tau_rd=trd, tau_rd1=trd1,
                        razao=t/trd, fracao_reacao_2d=None)
    if pior is not None:
        poly2 = contorno_offset(p, 2*d)
        pior['fracao_reacao_2d'] = campo.poligono(poly2)/carga.N if carga.N > EPS else None
        pior['d'] = d0 if d_em is None else d_em(pior['a'])
    return pior


# ---------------------------------------------------------------- armadura transversal (0.7.0)

PHI_ESTRIBOS = (5., 6.3, 8., 10., 12.5, 16.)    # mm, bitolas comerciais aceitas para estribos
ESPACAMENTO_MIN_ESTRIBO = .05                  # m: menor espaçamento prático entre estribos e ramos
N_MIN_CONTORNOS = 3                            # 19.5.3.3: «preferencialmente três ou mais linhas»


def _cm_abaixo(v):
    """Medida em cm inteiros, para baixo (espaçamentos que a norma limita por cima)."""
    return floor(v*100+1e-9)/100


def fywd_laje(h, mat):
    """19.4.2 (e 19.5.3.3 para a punção): tensão máxima no estribo da laje, 250 MPa até h = 15 cm e
    435 MPa (fywd) acima de 35 cm, com interpolação linear; nunca acima de fyd (kPa)."""
    lim = 250.+(435.-250.)*min(max((h-.15)/.20, 0.), 1.)
    return min(lim*1000, mat.fyd)


def estribos_laje(VSd, bw, d, h, mat, phi_t, cover):
    """Laje com armadura para força cortante (19.4.2 → 17.4.2.2, modelo I, estribos verticais):
    VRd2 = 0,27·αv2·fcd·bw·d; Vc = Vc0 = 0,6·fctd·bw·d (flexão simples); Asw/s = (VSd − Vc)/(0,9·d·fywd)
    ≥ 0,2·fct,m/fywk·bw (17.4.1.1.1), fywd pela 19.4.2. Espaçamentos de 18.3.3.2 (s ≤ 0,6d ≤ 30 cm
    ou 0,3d ≤ 20 cm; entre ramos ≤ d ≤ 80 cm ou 0,6d ≤ 35 cm), aplicados à laje a favor da
    segurança. Ramos distribuídos na largura bw (menos os cobrimentos), em número par: estribos
    fechados de dois ramos lado a lado. Unidades: kN, m; Asw/s em m²/m."""
    av2 = 1-mat.fck/250
    vrd2 = .27*av2*mat.fcd*bw*d
    vc = .6*rules.fctd(mat.fck, mat.gamma_c)*1000*bw*d
    fywd = fywd_laje(h, mat)
    asw_min = .2*rules.fctm(mat.fck)/mat.fyk*bw
    asw_calc = max(0., (VSd-vc)/(.9*d*fywd))
    asw = max(asw_min, asw_calc)
    smax = min(.6*d, .30) if VSd <= .67*vrd2 else min(.3*d, .20)
    stmax = min(d, .80) if VSd <= .20*vrd2 else min(.6*d, .35)
    pt = phi_t/1000
    largura = bw-2*cover-pt
    ab = rules.area_barra(phi_t)
    ramos = max(2, ceil(largura/stmax-1e-9)+1)
    ramos += ramos % 2
    s = _cm_abaixo(min(ramos*ab/asw, smax))
    # mais ramos (dois a dois) enquanto o espaçamento for pequeno e houver lugar entre eles
    while s < .10 and largura/(ramos+1) >= .10:
        ramos += 2
        s = _cm_abaixo(min(ramos*ab/asw, smax))
    st = largura/(ramos-1)
    ok_s = s >= ESPACAMENTO_MIN_ESTRIBO-1e-9
    ok_phi = phi_t >= 5-1e-9
    ok_biela = VSd <= vrd2+1e-9
    return dict(VSd=VSd, VRd2=vrd2, Vc=vc, fywd=fywd, Asw_s=asw, Asw_s_calc=asw_calc, Asw_s_min=asw_min,
                ramos=ramos, phi=phi_t, s=s, s_max=smax, st=st, st_max=stmax, largura=largura,
                Asw_s_ef=ramos*ab/s if s > 0 else 0., ok_biela=ok_biela, ok_s=ok_s, ok_phi=ok_phi,
                ok=ok_biela and ok_s and ok_phi)


def _pecas_contorno(poligono, a):
    """Trechos do contorno afastado a de um polígono convexo anti-horário: [(comprimento, base,
    ângulo inicial da normal, variação do ângulo, aresta)], na ordem: aresta i (base anda, normal
    fixa) e arco no vértice seguinte (base fixa, normal gira)."""
    n = len(poligono)
    pecas = []
    for i in range(n):
        v0, v1 = poligono[i], poligono[(i+1) % n]
        v2 = poligono[(i+2) % n]
        a0 = atan2(-(v1[0]-v0[0]), v1[1]-v0[1])
        a1 = atan2(-(v2[0]-v1[0]), v2[1]-v1[1])
        comp = sqrt((v1[0]-v0[0])**2+(v1[1]-v0[1])**2)
        pecas.append((comp, (v0, v1), a0, 0., True))
        da = (a1-a0) % (2*pi)
        pecas.append((a*da, v1, a0, da, False))
    return pecas


def linhas_radiais(poligono, a, m):
    """m linhas radiais de armadura de punção igualmente espaçadas no contorno afastado a do pilar
    (o último contorno da armadura): nas faces, perpendiculares à face; nos cantos, na direção da
    normal do arco (Figura 19.8). Começa no meio da primeira face (simetria). Devolve
    [((xb, yb), (ux, uy))]: perna do contorno de afastamento t em (xb + t·ux, yb + t·uy)."""
    pecas = _pecas_contorno(poligono, a)
    U = sum(p[0] for p in pecas)
    passo = U/m
    out = []
    for k in range(m):
        t = (pecas[0][0]/2+k*passo) % U
        for i, (comp, base, ang, da, aresta) in enumerate(pecas):
            if t <= comp+1e-12 or i == len(pecas)-1:
                f = min(t/comp, 1.) if comp > 1e-12 else 0.
                if aresta:
                    (x0, y0), (x1, y1) = base
                    out.append(((x0+f*(x1-x0), y0+f*(y1-y0)), (cos(ang), sin(ang))))
                else:
                    th = ang+f*da
                    out.append((base, (cos(th), sin(th))))
                break
            t -= comp
    return out, U


def _toca_convexo(poligono, caixa):
    """A caixa (x0, x1, y0, y1) tem algum ponto dentro do polígono convexo anti-horário? Testa os
    cantos e o centro da caixa e os vértices do polígono dentro da caixa."""
    x0, x1, y0, y1 = caixa
    n = len(poligono)

    def dentro(x, y):
        return all((poligono[(i+1) % n][0]-poligono[i][0])*(y-poligono[i][1])
                   - (poligono[(i+1) % n][1]-poligono[i][1])*(x-poligono[i][0]) > -1e-12 for i in range(n))
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), ((x0+x1)/2, (y0+y1)/2)]
    return any(dentro(*q) for q in pts) or any(x0 < x < x1 and y0 < y < y1 for x, y in poligono)


def linhas_retangulares(p, dist, mx, my):
    """Distribuição retangular (ortogonal) da armadura de punção do pilar retangular alinhado:
    contornos retangulares paralelos às faces, afastados dist[i] (cantos vivos). Linhas de
    estribos perpendiculares às faces: mx linhas em y nas faces y = ±by/2 (x igualmente espaçados
    de −bx/2 a +bx/2), my linhas em x nas faces x = ±bx/2; em cada quadrante de canto, uma linha
    paralela a x por contorno (y = ±(by/2 + dist[j])), com os ramos em x = ±(bx/2 + dist[i]): a
    malha de cantos põe 2k − 1 ramos por canto no contorno k. Devolve [[(contorno, (x, y))]], os
    ramos de cada linha na ordem ao longo dela."""
    ax, ay = p.bx/2, p.by/2
    n = len(dist)

    def igual(m, a):
        return [0.] if m == 1 else [-a+2*a*k/(m-1) for k in range(m)]
    linhas = []
    for xk in igual(mx, ax):
        for sy in (1, -1):
            linhas.append([(i, (p.x+xk, p.y+sy*(ay+a))) for i, a in enumerate(dist)])
    for yk in igual(my, ay):
        for sx in (1, -1):
            linhas.append([(i, (p.x+sx*(ax+a), p.y+yk)) for i, a in enumerate(dist)])
    for sx in (1, -1):
        for sy in (1, -1):
            for j, aj in enumerate(dist):
                linhas.append([(max(i, j), (p.x+sx*(ax+a), p.y+sy*(ay+aj))) for i, a in enumerate(dist)])
    return linhas


def armadura_puncao(carga, campo, d, h, B, L, mat, rho, c1, phi_t, cover, borda=False, d_em=None,
                    espessura=None, n_max=40, outros=()):
    """Armadura de punção com estribos verticais (α = 90°), NBR 6118:2026, 19.5.3.3, 19.5.3.4, 20.4
    e Figuras 19.8 e 19.9:
    - τSd ≤ τRd3 = 0,10·ke·(100·ρ·fck)^(1/3) + 1,5·(d/sr)·Asw·fywd/(u·d) no contorno C′ (σcp = 0),
      donde Asw = (τSd − τc)·u·sr/(1,5·fywd) por contorno, u = perímetro de C′ (u* na borda ou no
      canto); fywd pela 19.4.2 (250 MPa até h = 15 cm, interpolado até 435 MPa acima de 35 cm);
    - primeiro contorno a s0 = 0,5d da face, os demais a sr = 0,75d (em cm, para baixo);
    - contornos até que C″, a 2d do último, dispense armadura (τSd ≤ τRd1), com no mínimo três
      contornos (19.5.3.3, preferência da norma adotada como regra);
    - distribuição retangular no pilar retangular alinhado (`linhas_retangulares`): contornos
      retangulares paralelos às faces e estribos paralelos às barras da malha; C″ a 2d do último
      retângulo, com cantos em arco (no pilar de borda ou de canto, C″ pelo modelo de 19.5.2.3/
      19.5.2.4 a 2d do último contorno com cantos em arco, menor e a favor da segurança); no pilar
      girado, circular ou poligonal, linhas radiais (`linhas_radiais`, Figura 19.8);
    - espaçamento tangencial < 2d no último contorno (Figura 19.8);
    - Ø do estribo ≤ h/20 (20.4); estribos fechados de dois ramos ao longo de cada linha,
      ramos nos contornos (1, 2), (3, 4)... (com número ímpar, o último par é (n − 1, n));
    - pernas fora da base (menos o cobrimento), dentro da seção de outro pilar (`outros`: caixas
      x0, x1, y0, y1 dos pilares vizinhos, com folga do cobrimento) e pares incompletos não contam;
      na borda e no canto conta a fração u*/u dos ramos do contorno (a favor da segurança).
    c1: resultado do contorno C′ (u, u_red, tau_sd). d_em(r): d no contorno afastado r (sapata
    trapezoidal); espessura(x, y): altura da sapata no ponto (trapezoidal). Unidades kN, m, kPa."""
    p = carga.pilar
    pt = phi_t/1000
    ab = rules.area_barra(phi_t)
    tau_c = .10*min(2., 1+sqrt(20/(d*100)))*(100*min(rho, .02)*mat.fck)**(1/3)*1000
    fywd = fywd_laje(h, mat)
    u = c1['u_red'] if borda else c1['u']
    fator = c1['u_red']/c1['u'] if borda else 1.
    tau_sd = c1['tau_sd']
    s0, sr = _cm_abaixo(.5*d), _cm_abaixo(.75*d)
    asw_req = max(0., tau_sd-tau_c)*u*sr/(1.5*fywd)
    ok_phi = 5-1e-9 <= phi_t and pt <= h/20+1e-12
    xl, yl = B/2-cover-pt/2, L/2-cover-pt/2
    retangular = not p.equivalente

    def dentro(x, y):
        if any(x0-cover < x < x1+cover and y0-cover < y < y1+cover for x0, x1, y0, y1 in outros):
            return False
        return abs(x) <= xl+1e-9 and abs(y) <= yl+1e-9

    def contorno_c2(a_n):
        r = a_n+2*d
        dd = d_em(r) if d_em else d
        ext = Pilar(p.id, p.x, p.y, p.bx+2*a_n, p.by+2*a_n)
        poly2 = offset_convexo(ext.poligono, 2*d) if retangular else contorno_offset(p, r)
        if any(_toca_convexo(poly2, caixa) for caixa in outros):
            return dict(r=r, d=dd, modelo=None, fora=False,
                        motivo='C″ alcança a seção de outro pilar: a superfície de ruptura além da armadura '
                               'envolve os dois pilares (verifique pelo contorno conjunto ou aumente h)')
        if borda:
            rb = puncao_borda(carga, campo, dd, B, L, mat, rho, raio=r)
            if rb is not None and rb['modelo'] is None:
                return dict(r=r, d=dd, modelo=None, motivo=rb['motivo'], fora=False)
            if rb is not None:
                return dict(r=r, d=dd, modelo=rb['modelo'], u=rb['u_red'], F=rb['F'], tau_sd=rb['tau_sd'],
                            tau_rd=rb['tau_rd'], fora=False, cortado=False)
        if retangular:
            res = puncao(carga, campo, dd, B, L, mat, rho, 'C1', 2*d, poligono=ext.poligono)
            cortado = bool(bordas_cortadas(ext, 2*d, B, L))
        else:
            res = puncao(carga, campo, dd, B, L, mat, rho, 'C1', r)
            cortado = bool(bordas_cortadas(p, r, B, L))
        if res is None:
            return dict(r=r, d=dd, modelo='interno', fora=True, u=0., F=0., tau_sd=0., tau_rd=tau_rd1(dd, rho, mat),
                        cortado=True)
        return dict(r=r, d=dd, modelo='interno', u=res['u'], F=res['F'], tau_sd=res['tau_sd'], tau_rd=res['tau_rd'],
                    fora=False, cortado=cortado)

    out = dict(pilar=p.id, x=p.x, y=p.y, bx=p.bx, by=p.by, d=d, h=h, fywd=fywd, tau_c=tau_c, tau_sd=tau_sd, u=u, borda=borda,
               fator_borda=fator, s0=s0, sr=sr, Asw_req=asw_req, phi=phi_t, ok_phi=ok_phi, n=0, distancias=[],
               c2=None, distribuicao='retangular' if retangular else 'radial', linhas=0, mx=0, my=0, pares=[],
               ramos_contorno=[], Asw_ef=0., tau_rd3=tau_c, tangencial=None, espacamento_min=None, estribos=[],
               ok_c3=False, ok_c2=False, nv_c2=False, ok_s=False, ok=False, motivo='')
    if s0 <= 0 or sr <= 0:
        out['motivo'] = 'd pequeno demais para os espaçamentos de 19.5.3.3'
        return out
    # número de contornos: C″ (a 2d do último) sem armadura
    c2, n = None, None
    for k in range(N_MIN_CONTORNOS, n_max+1):
        c2 = contorno_c2(s0+(k-1)*sr)
        if c2['modelo'] is None or c2['fora'] or c2['tau_sd'] <= c2['tau_rd']+1e-9:
            n = k
            break
    out['c2'] = c2
    if n is None:
        out['motivo'] = f'C″ não atende nem com {n_max} contornos de armadura'
        return out
    dist = [s0+i*sr for i in range(n)]
    out.update(n=n, distancias=dist, nv_c2=c2['modelo'] is None)
    out['ok_c2'] = not out['nv_c2']
    pares_idx = [(i, i+1) for i in range(0, n-1, 2)]
    if n % 2:
        pares_idx.append((n-2, n-1))

    def montar(linhas):
        pares, cont = [], [0]*n
        for lin in linhas:
            usados = set()
            for i, j in pares_idx:
                pi_, pj = lin[i][1], lin[j][1]
                if dentro(*pi_) and dentro(*pj):
                    pares.append((pi_, pj))
                    usados |= {i, j}
            for i in usados:
                cont[lin[i][0]] += 1
        return pares, cont

    if retangular:
        # linhas nas faces com espaçamento < 2d; mais linhas na face de maior espaçamento até Asw
        def passo(m, b):
            return b/(m-1) if m > 1 else b
        mx, my = floor(p.bx/(2*d))+2, floor(p.by/(2*d))+2
        while True:
            linhas = linhas_retangulares(p, dist, mx, my)
            pares, cont = montar(linhas)
            n_min = min(cont)
            esp = min(passo(mx, p.bx), passo(my, p.by), s0)
            tang = max(passo(mx, p.bx), passo(my, p.by), s0, sr)
            if n_min*ab*fator >= asw_req-1e-12 or mx+my > 200:
                break
            px, py = passo(mx, p.bx), passo(my, p.by)
            mx2, my2 = mx+(px >= py-1e-9), my+(py >= px-1e-9)          # empate: as duas (simetria)
            if min(passo(mx2, p.bx), passo(my2, p.by)) < ESPACAMENTO_MIN_ESTRIBO+pt:
                break
            mx, my = mx2, my2
        m = len(linhas)
        out.update(mx=mx, my=my)
    else:
        # linhas radiais: espaçamento tangencial < 2d no último contorno; mais linhas até Asw
        poly = p.poligono
        U_n = sum(q[0] for q in _pecas_contorno(poly, dist[-1]))
        m = max(4, floor(U_n/(2*d))+1)
        m += (-m) % 4
        while True:
            radiais, _ = linhas_radiais(poly, dist[-1], m)
            linhas = [[(i, (xb+a*ux, yb+a*uy)) for i, a in enumerate(dist)] for (xb, yb), (ux, uy) in radiais]
            pares, cont = montar(linhas)
            n_min = min(cont)
            # menor distância entre ramos vizinhos no primeiro contorno
            p1 = [lin[0][1] for lin in linhas]
            esp = min(sqrt((a[0]-b[0])**2+(a[1]-b[1])**2) for a, b in zip(p1, p1[1:]+p1[:1]))
            tang = U_n/m
            if n_min*ab*fator >= asw_req-1e-12 or esp < ESPACAMENTO_MIN_ESTRIBO+pt or m > 400:
                break
            m += 4
    asw_ef = n_min*ab*fator
    tau_rd3 = tau_c+1.5*asw_ef*fywd/(u*sr)
    # estribos fechados por par: largura externa sr + Øt; altura externa h − 2c (na trapezoidal,
    # a menor das duas pernas, em múltiplos de 5 cm para baixo)
    grupos, saida = {}, []
    for a, b in pares:
        if espessura is None:
            hh = h-2*cover
        else:
            hh = floor((min(espessura(*a), espessura(*b))-2*cover)*20+1e-9)/20
        k = (round(sr+pt, 4), round(hh, 4))
        grupos[k] = grupos.get(k, 0)+1
        saida.append([list(a), list(b), k[1]])
    out.update(linhas=m, pares=saida, ramos_contorno=cont, Asw_ef=asw_ef,
               tau_rd3=tau_rd3, tangencial=tang, espacamento_min=esp,
               estribos=[dict(b=b, h=hh, n=q) for (b, hh), q in sorted(grupos.items(), key=lambda t: -t[0][1])])
    out['ok_c3'] = tau_sd <= tau_rd3+1e-9
    out['ok_s'] = esp >= ESPACAMENTO_MIN_ESTRIBO+pt-1e-9
    motivos = []
    if not ok_phi:
        motivos.append(f'Ø{phi_t:g} do estribo fora de 5 mm ≤ Ø ≤ h/20 = {h/20*1000:.1f} mm (20.4)')
    if not out['ok_c3']:
        motivos.append('ramos insuficientes por contorno: aumente o Ø do estribo ou h')
    if not out['ok_s']:
        motivos.append(f'ramos a {esp*100:.1f} cm no primeiro contorno: aumente o Ø do estribo ou h')
    if out['nv_c2']:
        motivos.append(f"C″ não verificado: {c2['motivo']}")
    out['motivo'] = '; '.join(motivos)
    out['ok'] = ok_phi and out['ok_c3'] and out['ok_s'] and out['ok_c2']
    return out


def descricao_arranjo(a):
    """Texto curto do arranjo da armadura de punção (memorial, desenho e detalhes)."""
    if a.get('distribuicao') == 'radial':
        return f"{a['linhas']} linhas radiais"
    return (f"distribuição retangular: {a['mx']} linhas em cada face paralela a x, {a['my']} em cada face "
            f"paralela a y e {a['n']} por canto")


# ---------------------------------------------------------------- malha única de estribos (0.7.2)

def _linhas_grade(o, s, lim):
    """Linhas o + j·s dentro de [−lim, lim] (o é a posição de uma das linhas)."""
    j0 = ceil((-lim-o)/s-1e-9)
    j1 = floor((lim-o)/s+1e-9)
    return [o+j*s for j in range(j0, j1+1)]


def _primeira_alem(o, s, face, lado, dmin):
    """Afastamento, da face, da primeira linha da grade a pelo menos dmin além dela, no sentido `lado`."""
    if lado > 0:
        j = ceil((face+dmin-o)/s-1e-9)
        return o+j*s-face
    j = floor((face-dmin-o)/s+1e-9)
    return face-(o+j*s)


def malha_transversal(puncoes, cortes, caixas, B, L, h, cover, phi_t, espessura=None):
    """Armadura transversal da sapata numa malha única e regular de ramos verticais, que atende ao
    mesmo tempo a punção (19.5.3.3) e o cortante (19.4.2), sem estribos sobrepostos:
    - grade de espaçamento s igual nas duas direções, em cm; s ≤ 0,75d (sr da punção), s ≤ s_máx
      e s ≤ espaçamento máximo entre ramos do cortante (18.3.3.2); o maior s que atende a tudo;
    - posição da grade (em cm) escolhida para que, em cada face de pilar com armadura de punção, a
      primeira linha fique entre 5 cm e 0,5d da face (Figura 19.9), o mais perto possível dela;
    - região armada: em volta de cada pilar com punção, os contornos (a linha k de cada lado é o
      contorno k, nos cantos o maior dos dois índices) até que o último fique, em todos os lados, a
      pelo menos o afastamento exigido para C″ (último contorno do dimensionamento da punção, `a`
      de `armadura_puncao`), com no mínimo três; e, em cada lado com cortante, a faixa da face do
      pilar até o fim do trecho, na largura toda;
    - ramos dentro dos pilares (com folga de 5 cm) ou fora da base (menos o cobrimento) não entram;
    - estribos fechados de dois ramos vizinhos ao longo de x, sem ramos repetidos: em cada fila,
      um trecho com número ímpar de ramos ganha mais um na ponta (ou no começo); se não couber,
      o ramo sobrando sai;
    - verificação com os ramos que ficam: punção, Asw do contorno mais pobre ≥ (τSd − τc)·u·s/
      (1,5·fywd) (u* e fração u*/u na borda); cortante, ramos da fila mais pobre do trecho·AØ/s ≥
      Asw/s exigida.
    puncoes: dicts de armadura_puncao; cortes: dicts de estribos_laje do fluxo (pilar, eixo,
    lado, inicio, fim, Asw_s, s_max, st_max, ok_biela); caixas: {pilar: (x0, x1, y0, y1)}.
    Devolve None sem demanda; senão dict com s, origem, pares, estribos e as verificações."""
    puncoes = [a for a in puncoes if a.get('n')]
    cortes = list(cortes)
    if not puncoes and not cortes:
        return None
    pt = phi_t/1000
    ab = rules.area_barra(phi_t)
    dmin = ESPACAMENTO_MIN_ESTRIBO
    xl, yl = B/2-cover-pt/2, L/2-cover-pt/2
    lim_s = [_cm_abaixo(.75*a['d']) for a in puncoes]+[c['s_max'] for c in cortes]+[c['st_max'] for c in cortes]
    s_hi = _cm_abaixo(min(lim_s))
    s_lo = ESPACAMENTO_MIN_ESTRIBO+pt
    caixa_pun = {a['pilar']: caixas[a['pilar']] for a in puncoes}

    def origem(s, eixo):
        """Posição da grade no eixo (0: x, 1: y) que respeita 5 cm ≤ afastamento ≤ 0,5d nas faces
        dos pilares com punção e deixa a primeira linha o mais perto possível das faces (menor
        afastamento máximo; sem punção, nas faces dos pilares com cortante); None se não há."""
        melhor = None
        for k in range(int(round(s*100))):
            o = k/100                      # cm inteiros a partir do centro da base
            folgas, ok = [], True
            for a in puncoes:
                cx = caixa_pun[a['pilar']]
                for face, lado in ((cx[2*eixo+1], 1), (cx[2*eixo], -1)):
                    dl = _primeira_alem(o, s, face, lado, dmin)
                    if dl > .5*a['d']+1e-9:
                        ok = False
                    folgas.append(dl)
            if not ok:
                continue
            if not puncoes:
                for c in cortes:
                    if c['eixo'] == 'xy'[eixo]:
                        folgas.append(_primeira_alem(o, s, c['inicio'], c['lado'], dmin))
            v = max(folgas) if folgas else 0.
            if melhor is None or v < melhor[0]-1e-9:
                melhor = (v, o)
        return None if melhor is None else melhor[1]

    def livre(x, y):
        if abs(x) > xl+1e-9 or abs(y) > yl+1e-9:
            return False
        return not any(x0-dmin+1e-9 < x < x1+dmin-1e-9 and y0-dmin+1e-9 < y < y1+dmin-1e-9
                       for x0, x1, y0, y1 in caixas.values())

    def tentar(s):
        ox, oy = origem(s, 0), origem(s, 1)
        if ox is None or oy is None:
            return None
        xs, ys = _linhas_grade(ox, s, xl), _linhas_grade(oy, s, yl)
        # contornos de cada pilar com punção: afastamento da linha k em cada lado
        aneis = []
        for a in puncoes:
            x0, x1, y0, y1 = caixa_pun[a['pilar']]
            prim = [_primeira_alem(ox, s, x0, -1, dmin), _primeira_alem(ox, s, x1, 1, dmin),
                    _primeira_alem(oy, s, y0, -1, dmin), _primeira_alem(oy, s, y1, 1, dmin)]
            a_req = a['distancias'][-1]
            n = max(N_MIN_CONTORNOS, ceil((a_req-min(prim))/s-1e-9)+1)
            ext = [p_+(n-1)*s for p_ in prim]
            aneis.append(dict(a=a, prim=prim, n=n, ext=ext,
                              ret=(x0-ext[0], x1+ext[1], y0-ext[2], y1+ext[3])))
        pontos = set()
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                if not livre(x, y):
                    continue
                dentro = any(r['ret'][0]-1e-9 <= x <= r['ret'][1]+1e-9 and r['ret'][2]-1e-9 <= y <= r['ret'][3]+1e-9
                             for r in aneis)
                if not dentro:
                    for c in cortes:
                        v = (x, y)[0 if c['eixo'] == 'x' else 1]
                        lado, face, fim = c['lado'], c['inicio'], c['fim']
                        if lado*(v-face) >= dmin-1e-9 and lado*(v-fim) <= 1e-9:
                            dentro = True
                            break
                if dentro:
                    pontos.add((i, j))
        # faixas de cortante sem nenhuma fila (trecho mais curto que 5 cm): a primeira linha além da face
        for c in cortes:
            e = 0 if c['eixo'] == 'x' else 1
            linhas = (xs, ys)[e]
            idx = [k for k, v in enumerate(linhas) if c['lado']*(v-c['inicio']) >= dmin-1e-9
                   and c['lado']*(v-c['fim']) <= 1e-9]
            if not idx:
                cand = [k for k, v in enumerate(linhas) if c['lado']*(v-c['inicio']) >= dmin-1e-9]
                if cand:
                    k = min(cand, key=lambda t: abs(linhas[t]-c['inicio']))
                    for t in range(len((ys, xs)[e])):
                        q = (k, t) if e == 0 else (t, k)
                        if livre(xs[q[0]], ys[q[1]]):
                            pontos.add(q)
        # estribos ao longo de x: pares de ramos vizinhos em cada fila, sem repetir ramo
        pares = []
        for j in sorted({q[1] for q in pontos}):
            fila = sorted(i for i, jj in pontos if jj == j)
            corridas, atual = [], [fila[0]]
            for i in fila[1:]:
                if i == atual[-1]+1:
                    atual.append(i)
                else:
                    corridas.append(atual)
                    atual = [i]
            corridas.append(atual)
            for cor in corridas:
                if len(cor) % 2:
                    fim_, ini = cor[-1]+1, cor[0]-1
                    if fim_ < len(xs) and livre(xs[fim_], ys[j]) and (fim_, j) not in pontos:
                        cor = cor+[fim_]
                    elif ini >= 0 and livre(xs[ini], ys[j]) and (ini, j) not in pontos:
                        cor = [ini]+cor
                    else:
                        cor = cor[:-1]
                for k in range(0, len(cor)-1, 2):
                    pares.append(((cor[k], j), (cor[k+1], j)))
        ramos = {q for par in pares for q in par}
        # verificação da punção
        verif_p, ok = [], True
        for r in aneis:
            a = r['a']
            x0, x1, y0, y1 = caixa_pun[a['pilar']]
            cont = [0]*r['n']
            for i, j in ramos:
                x, y = xs[i], ys[j]
                ix = iy = None
                if x >= x1+dmin-1e-9:
                    ix = round((x-x1-r['prim'][1])/s)
                elif x <= x0-dmin+1e-9:
                    ix = round((x0-r['prim'][0]-x)/s)
                if y >= y1+dmin-1e-9:
                    iy = round((y-y1-r['prim'][3])/s)
                elif y <= y0-dmin+1e-9:
                    iy = round((y0-r['prim'][2]-y)/s)
                if ix is None and iy is None:
                    continue
                if ix is not None and iy is not None:
                    k = max(ix, iy)
                else:
                    k = ix if ix is not None else iy
                if k < r['n']:
                    cont[k] += 1
            fator = a['fator_borda']
            asw_req = max(0., a['tau_sd']-a['tau_c'])*a['u']*s/(1.5*a['fywd'])
            asw_ef = min(cont)*ab*fator
            trd3 = a['tau_c']+1.5*asw_ef*a['fywd']/(a['u']*s)
            ret = r['ret']
            ext = Pilar(a['pilar'], (ret[0]+ret[1])/2, (ret[2]+ret[3])/2, ret[1]-ret[0], ret[3]-ret[2])
            alcanca = [pid for pid, cx in caixas.items()
                       if pid != a['pilar'] and _toca_convexo(offset_convexo(ext.poligono, 2*a['d']), cx)]
            vizinho = bool(alcanca)
            okp = a['tau_sd'] <= trd3+1e-9
            verif_p.append(dict(pilar=a['pilar'], n=r['n'], afastamentos=[[p_+k*s for k in range(r['n'])] for p_ in r['prim']],
                                primeiro=r['prim'], ramos_contorno=cont, Asw_req=asw_req, Asw_ef=asw_ef, tau_sd=a['tau_sd'],
                                tau_rd3=trd3, u=a['u'], borda=a['borda'], fator_borda=fator, c2_vizinho=vizinho,
                                alcanca=alcanca, retangulo=list(ret), d=a['d'],
                                ok=okp))
            ok &= okp
        verif_c = []
        for c in cortes:
            e = 0 if c['eixo'] == 'x' else 1
            linhas = (xs, ys)[e]
            idx = [k for k, v in enumerate(linhas) if c['lado']*(v-c['inicio']) >= dmin-1e-9
                   and c['lado']*(v-c['fim']) <= 1e-9]
            if not idx:
                cand = [k for k, v in enumerate(linhas) if c['lado']*(v-c['inicio']) >= dmin-1e-9]
                idx = [min(cand, key=lambda t: abs(linhas[t]-c['inicio']))] if cand else []
            filas = [sum(1 for q in ramos if q[e] == k) for k in idx]
            n_fila = min(filas) if filas else 0
            asw_s_ef = n_fila*ab/s
            okc = bool(filas) and asw_s_ef >= c['Asw_s']-1e-12 and s <= c['s_max']+1e-9 and c['ok_biela']
            verif_c.append(dict(pilar=c['pilar'], eixo=c['eixo'], lado=c['lado'], inicio=c['inicio'], fim=c['fim'],
                                filas=len(filas), ramos_fila=n_fila, Asw_s=c['Asw_s'], Asw_s_ef=asw_s_ef,
                                ok_biela=c['ok_biela'], ok=okc))
            ok &= okc
        # estribos: largura s + Ø; altura h − 2c (trapezoidal: a menor das pernas, de 5 em 5 cm)
        grupos, saida = {}, []
        for (i0, j0), (i1, j1) in pares:
            a_, b_ = (xs[i0], ys[j0]), (xs[i1], ys[j1])
            if espessura is None:
                hh = h-2*cover
            else:
                hh = floor((min(espessura(*a_), espessura(*b_))-2*cover)*20+1e-9)/20
            k = (round(s+pt, 4), round(hh, 4))
            grupos[k] = grupos.get(k, 0)+1
            saida.append([list(a_), list(b_), k[1]])
        return dict(s=s, phi=phi_t, origem=[ox, oy], ramos=len(ramos), pares=saida,
                    estribos=[dict(b=b, h=hh, n=q) for (b, hh), q in sorted(grupos.items(), key=lambda t: -t[0][1])],
                    puncao=verif_p, cortante=verif_c, ok=ok, nv=any(v['c2_vizinho'] for v in verif_p))

    melhor = None
    s = s_hi
    while s >= s_lo-1e-9:
        res = tentar(s)
        if res is not None:
            melhor = res
            if res['ok']:
                break
        s = round(s-.01, 4)
    if melhor is None:
        return dict(s=None, phi=phi_t, origem=None, ramos=0, pares=[], estribos=[], puncao=[], cortante=[], ok=False, nv=False,
                    motivo='nenhuma grade regular deixa a primeira linha entre 5 cm e 0,5d das faces dos pilares '
                           'com punção: aumente h ou o Ø do estribo')
    motivos = []
    for v in melhor['puncao']:
        if v['c2_vizinho']:
            motivos.append(f"{v['pilar']}: C″ a 2d da malha alcança {', '.join(v['alcanca'])} (verificado pelo C″ conjunto)")
        elif not v['ok']:
            motivos.append(f"{v['pilar']}: ramos insuficientes por contorno mesmo com s = {s_lo*100:.0f} cm")
    for v in melhor['cortante']:
        if not v['ok']:
            motivos.append(f"{v['pilar']} em {v['eixo']}: " + ('VSd > VRd2' if not v['ok_biela'] else 'ramos insuficientes'))
    melhor['motivo'] = '; '.join(motivos)
    return melhor
