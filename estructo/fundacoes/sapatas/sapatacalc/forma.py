"""Forma da sapata: retangular (altura constante h) ou trapezoidal (faces superiores inclinadas),
isolada ou associada.

Trapezoidal: plataforma horizontal no topo, com altura h, que contorna o retângulo envolvente dos
pilares (um na isolada; todos na associada) com a folga informada em cada lado (fôrma dos pilares); daí as quatro faces planas descem até a altura h0
nas bordas da base B × L. Cada face é o plano que passa pela aresta da plataforma e pela aresta
da base paralela a ela; as arestas inclinadas ligam os cantos da plataforma aos cantos da base,
de modo que o sólido acima de h0 é um prismoide e o seu volume é exato pela fórmula
V = H/6·(A1 + A2 + 4·Am). A espessura num ponto é t = h0 + (h − h0)·min(fx, fy), com fx e fy as
frações da distância à borda em cada direção (1 na plataforma, 0 na borda).

Unidades: m, m², m³, kN.
"""
from dataclasses import dataclass
from math import copysign

import numpy as np

from estructo.geometria import nucleo

# PG.77 (24/12/2026): a área da seção e o peso próprio variável no núcleo compilado (nucleo/src/sapata.rs), iguais bit a
# bit; None sem ele: as contas em numpy abaixo, que são a referência
_AREA_RS = getattr(nucleo.modulo(), "sapata_area_secao", None)
_PESO_RETANGULO_RS = getattr(nucleo.modulo(), "sapata_peso_retangulo", None)
_PESO_POLIGONO_RS = getattr(nucleo.modulo(), "sapata_peso_poligono", None)

RETANGULAR, TRAPEZOIDAL = 'Retangular', 'Trapezoidal'

# IU.F15 (05/12/2026, desempenho): contas puras da forma guardadas pelo conteúdo. Na sapata associada S3 do
# edifício-modelo, 275 mil cortes pediam a área da seção e o peso do retângulo de só ~1 200 entradas diferentes (260 s
# de cálculo). A chave tem os floats em hexadecimal (exatos, e 0.0 e −0.0 não se confundem) e o tipo de cada valor;
# a mesma entrada dá a mesma conta, então o resultado guardado é bit a bit o de antes.
_MEMORIA: dict = {}
MEMORIA_MAX = 50000
_CHAVES_FORMA: dict = {}             # id da Forma → (a Forma, a chave dela): a mesma instância não refaz a chave


def _chave(*valores):
    return tuple((type(v), v.hex()) if isinstance(v, float) else
                 (tuple, _chave(*v)) if isinstance(v, (tuple, list)) else (type(v), v) for v in valores)


def chave_pontos(*listas):
    """Chave exata de listas de pontos (PG.40), mais barata que `_chave`: os valores numa tupla só e, à parte, os
    índices dos que não são float ou são −0.0 (com o tipo), para que 0 e 0.0 ou 0.0 e −0.0 não se confundam."""
    xs = []
    for pts in listas:
        xs.append(None)
        xs.extend([v for pt in pts for v in pt])
    xs = tuple(xs)
    return xs, tuple([(i, type(v)) for i, v in enumerate(xs)
                      if type(v) is not float or (v == 0. and copysign(1., v) < 0.)])


def _guardado(chave, conta):
    try:
        r = _MEMORIA.get(chave)
    except TypeError:                    # valor sem hash (array no lugar do número): a conta direta
        return conta()
    if r is None:
        r = conta()
        if len(_MEMORIA) >= MEMORIA_MAX:
            _MEMORIA.clear()
        _MEMORIA[chave] = r
    return r
FORMAS = (RETANGULAR, TRAPEZOIDAL)
N_GRADE = 240       # células por lado na integração do peso próprio variável


def trapezoidal(f):
    return f.get('shape') == TRAPEZOIDAL


def altura_borda(f):
    """Altura na borda da base: h0 na trapezoidal, h na retangular."""
    return f['h0'] if trapezoidal(f) else f['h']


@dataclass(frozen=True)
class Forma:
    B: float
    L: float
    h: float
    h0: float
    px0: float          # plataforma: limites em x e y (coordenadas da sapata)
    px1: float
    py0: float
    py1: float

    @property
    def trapezoidal(self):
        return self.h0 < self.h-1e-12

    @property
    def plataforma(self):
        return self.px1-self.px0, self.py1-self.py0

    def _frac(self, u, a0, a1, meia):
        u = np.asarray(u, dtype=float)
        f = np.ones_like(u)
        if meia-a1 > 1e-12:
            f = np.where(u > a1, (meia-u)/(meia-a1), f)
        if a0+meia > 1e-12:
            f = np.where(u < a0, (u+meia)/(a0+meia), f)
        return np.clip(f, 0., 1.)

    def espessura(self, x, y):
        """Espessura (m) no ponto (x, y); aceita arrays."""
        fx = self._frac(x, self.px0, self.px1, self.B/2)
        fy = self._frac(y, self.py0, self.py1, self.L/2)
        return self.h0+(self.h-self.h0)*np.minimum(fx, fy)

    @property
    def volume(self):
        bt, lt = self.plataforma
        H = self.h-self.h0
        return self.B*self.L*self.h0+H/6*(self.B*self.L+bt*lt+(self.B+bt)*(self.L+lt))

    def area_secao(self, eixo, s, n=4001, trecho=None):
        """Área (m²) da seção vertical no corte s, perpendicular a x (eixo 0) ou a y (eixo 1),
        em toda a largura ou só no trecho (u0, u1) dela."""
        return _guardado(("area_secao",) + self._chave() + _chave(eixo, s, n, trecho),
                         lambda: self._area_secao(eixo, s, n, trecho))

    def _chave(self):
        guardada = _CHAVES_FORMA.get(id(self))
        if guardada is not None and guardada[0] is self:
            return guardada[1]
        chave = _chave(self.B, self.L, self.h, self.h0, self.px0, self.px1, self.py0, self.py1)
        if len(_CHAVES_FORMA) >= MEMORIA_MAX:
            _CHAVES_FORMA.clear()
        _CHAVES_FORMA[id(self)] = (self, chave)
        return chave

    def _area_secao(self, eixo, s, n, trecho):
        meia = (self.L, self.B)[eixo]/2
        u0, u1 = trecho if trecho is not None else (-meia, meia)
        if _AREA_RS is not None:
            em_x, em_y = (self.px0, self.px1, self.B/2), (self.py0, self.py1, self.L/2)
            fixo, ao_longo = (em_y, em_x) if eixo else (em_x, em_y)
            area = _AREA_RS(self.h, self.h0, (s, *fixo), ao_longo, max(u0, -meia), min(u1, meia), n)
            if area is not None:
                return area
        u = np.linspace(max(u0, -meia), min(u1, meia), n)
        if eixo == 0:
            t = self.espessura(np.full(n, s), u)
        else:
            t = self.espessura(u, np.full(n, s))
        return float(np.trapezoid(t, u))

    def perfil(self, eixo, s, n=2001, trecho=None):
        """Posições u (m) ao longo da seção vertical no corte s, perpendicular a x (eixo 0) ou a y
        (eixo 1), e a espessura t(u) (m), em toda a largura ou só no trecho (u0, u1)."""
        meia = (self.L, self.B)[eixo]/2
        u0, u1 = trecho if trecho is not None else (-meia, meia)
        u = np.linspace(max(u0, -meia), min(u1, meia), n)
        t = self.espessura(np.full(n, s), u) if eixo == 0 else self.espessura(u, np.full(n, s))
        return u, t

    def na_plataforma(self, eixo, s):
        """O corte s (perpendicular a x no eixo 0, a y no eixo 1) passa pela plataforma?"""
        a0, a1 = ((self.px0, self.px1), (self.py0, self.py1))[eixo]
        return a0-1e-9 <= s <= a1+1e-9

    def modulo_topo(self, eixo, s):
        """Módulo resistente (m³) da fibra superior mais alta da seção no corte s (largura toda,
        fundo plano): W = I/(t_máx − zc)."""
        b = (self.L, self.B)[eixo]
        u = np.linspace(-b/2, b/2, 4001)
        t = self.espessura(np.full_like(u, s), u) if eixo == 0 else self.espessura(u, np.full_like(u, s))
        A = float(np.trapezoid(t, u))
        zc = float(np.trapezoid(t*t/2, u))/A
        I = float(np.trapezoid(t**3/12+t*(t/2-zc)**2, u))
        return I/(float(t.max())-zc)

    def espessura_equivalente(self, eixo, s):
        """Espessura (m) da seção retangular de mesma inércia à flexão da seção no corte s
        (largura toda, fundo plano): h_eq = (12·I/b)^(1/3)."""
        b = (self.L, self.B)[eixo]
        u = np.linspace(-b/2, b/2, 4001)
        t = self.espessura(np.full_like(u, s), u) if eixo == 0 else self.espessura(u, np.full_like(u, s))
        A = float(np.trapezoid(t, u))
        zc = float(np.trapezoid(t*t/2, u))/A
        I = float(np.trapezoid(t**3/12+t*(t/2-zc)**2, u))
        return (12*I/b)**(1/3)

    def largura(self, eixo):
        """Largura do corte perpendicular a x (eixo 0: L) ou a y (eixo 1: B)."""
        return (self.L, self.B)[eixo]

    def altura_util_secao(self, eixo, s, cover, phi_mm):
        """d da seção retangular equivalente de mesma área no corte: A/b − c − Ø."""
        return self.area_secao(eixo, s)/self.largura(eixo)-cover-phi_mm/1000

    def grade(self, n=N_GRADE):
        """Centros e limites das células da grade de integração e a espessura em cada uma."""
        xs = np.linspace(-self.B/2, self.B/2, n+1)
        ys = np.linspace(-self.L/2, self.L/2, n+1)
        cx, cy = (xs[:-1]+xs[1:])/2, (ys[:-1]+ys[1:])/2
        gx, gy = np.meshgrid(cx, cy)
        return xs, ys, gx, gy, self.espessura(gx, gy)


def forma_de(f, pilares):
    """Forma da sapata para a lista de pilares (design.Pilar). Na retangular a plataforma é a
    base inteira; na trapezoidal, é a caixa envolvente das seções de todos os pilares (um na isolada)
    mais a folga, limitada à base."""
    B, L, h = f['B'], f['L'], f['h']
    if not trapezoidal(f):
        return Forma(B, L, h, h, -B/2, B/2, -L/2, L/2)
    pts = [q for p in pilares for q in p.poligono]
    x0, x1 = min(x for x, _ in pts), max(x for x, _ in pts)
    y0, y1 = min(y for _, y in pts), max(y for _, y in pts)
    g = f['folga']
    return Forma(B, L, h, f['h0'], max(x0-g, -B/2), min(x1+g, B/2), max(y0-g, -L/2), min(y1+g, L/2))


class PesoUniforme:
    """Peso próprio uniforme g (kPa) na base."""

    def __init__(self, g):
        self.g = g

    def retangulo(self, x0, x1, y0, y1):
        area = (x1-x0)*(y1-y0)
        return self.g*area, self.g*area*(x0+x1)/2, self.g*area*(y0+y1)/2

    def area_poligono(self, area):
        return self.g*area

    def nos(self, coords, areas):
        return self.g*areas


class PesoVariavel:
    """Peso próprio γ·t(x, y)·fator da sapata trapezoidal, integrado numa grade de N_GRADE²
    células (t constante por célula; retângulos com recorte exato das células)."""

    def __init__(self, forma, peso_especifico):
        self.forma, self.gamma = forma, peso_especifico
        xs, ys, gx, gy, t = forma.grade()
        self.xs, self.ys, self.gx, self.gy = xs, ys, gx, gy
        self.cx, self.cy = gx[0].copy(), gy[:, 0].copy()         # centros das colunas e das linhas da grade (PG.77)
        self.q = peso_especifico*t                               # kPa por célula
        self.g = peso_especifico*forma.volume/(forma.B*forma.L)  # média (informativo)

    def retangulo(self, x0, x1, y0, y1):
        return _guardado(("peso",) + self.forma._chave() + _chave(self.gamma, N_GRADE, x0, x1, y0, y1),
                         lambda: self._retangulo(x0, x1, y0, y1))

    def _retangulo(self, x0, x1, y0, y1):
        if _PESO_RETANGULO_RS is not None:
            r = _PESO_RETANGULO_RS(self.xs, self.ys, self.q, x0, x1, y0, y1)
            if r is not None:
                return r
        lx = np.clip(np.minimum(self.xs[1:], x1)-np.maximum(self.xs[:-1], x0), 0., None)
        ly = np.clip(np.minimum(self.ys[1:], y1)-np.maximum(self.ys[:-1], y0), 0., None)
        cx = (np.clip(self.xs[:-1], x0, x1)+np.clip(self.xs[1:], x0, x1))/2
        cy = (np.clip(self.ys[:-1], y0, y1)+np.clip(self.ys[1:], y0, y1))/2
        a = np.outer(ly, lx)
        w = self.q*a
        return float(w.sum()), float((w*cx[None, :]).sum()), float((w*cy[:, None]).sum())

    def poligono(self, convexo):
        return _guardado(("peso_poligono",) + self.forma._chave() + _chave(self.gamma, N_GRADE) + chave_pontos(convexo),
                         lambda: self._poligono(convexo))

    def _poligono(self, convexo):
        if _PESO_POLIGONO_RS is not None:
            r = _PESO_POLIGONO_RS(self.xs, self.ys, self.cx, self.cy, self.q, convexo)
            if r is not None:
                return r
        # só as células da caixa envolvente do polígono entram na conta (os contornos de punção
        # são pequenos diante da base: a grade inteira custava 240² testes por aresta). O teste de
        # cada aresta separa em um termo por linha e outro por coluna da grade (os mesmos números
        # do teste célula a célula); a célula fica dentro se o menor deles, entre as arestas, passa
        xs, ys = [p[0] for p in convexo], [p[1] for p in convexo]
        i0, i1 = np.searchsorted(self.xs, min(xs))-1, np.searchsorted(self.xs, max(xs))+1
        j0, j1 = np.searchsorted(self.ys, min(ys))-1, np.searchsorted(self.ys, max(ys))+1
        i0, j0 = max(i0, 0), max(j0, 0)
        cx, cy, q = self.gx[0, i0:i1], self.gy[j0:j1, 0], self.q[j0:j1, i0:i1]
        menor = np.full(q.shape, np.inf)
        teste = np.empty(q.shape)
        for (px, py), (qx, qy) in zip(convexo, convexo[1:]+convexo[:1]):
            np.subtract.outer((qx-px)*(cy-py), (qy-py)*(cx-px), out=teste)
            np.minimum(menor, teste, out=menor)
        da = (self.xs[1]-self.xs[0])*(self.ys[1]-self.ys[0])
        return float(q[menor >= -1e-12].sum()*da)

    def nos(self, coords, areas):
        """Força nodal (kN) pelo peso da célula de influência de cada nó."""
        return self.gamma*self.forma.espessura(coords[:, 0], coords[:, 1])*areas


def volume_solo_acima(forma, Df, area_pilares):
    """Volume (m³) de solo entre o topo da sapata e a superfície (cota de apoio Df): ∫max(0,
    Df − t) dA na base, menos a seção dos pilares onde o topo fica abaixo da superfície."""
    if not forma.trapezoidal:
        return max(Df-forma.h, 0.)*(forma.B*forma.L-area_pilares)
    xs, ys, _, _, t = forma.grade()
    da = (xs[1]-xs[0])*(ys[1]-ys[0])
    return float(np.maximum(Df-t, 0.).sum()*da)-max(Df-forma.h, 0.)*area_pilares
