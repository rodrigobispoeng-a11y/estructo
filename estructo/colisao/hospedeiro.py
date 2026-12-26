"""Concreto que hospeda as barras (P.4b, PLANEJAMENTO 12.1): prisma reto de contorno qualquer, faces externas e
trechos de barra dentro do concreto. Sem Qt.

- `Prisma`: contorno simples no plano (u, v) do hospedeiro e extrusão de 0 a `comprimento` ao longo de w = u × v.
  Pilar: u = x, v = y; viga ao longo de x: u = y, v = z; sapata: contorno em planta.
- O concreto é a união dos hospedeiros. A face de um hospedeiro só é externa onde não está dentro de outro: cada
  hospedeiro convexo vizinho abre um "furo" na face (recorte de Sutherland–Hodgman do polígono da face pelos
  semiespaços do vizinho). Vizinho não convexo não abre furo (hipótese conservadora: a face conta inteira, o
  cobrimento pode acusar a mais, nunca a menos).
- Distância de um segmento à região externa R de uma face (polígono menos furos), exata: a distância ao plano é
  linear ao longo do segmento, então o mínimo fica numa ponta cuja projeção cai em R ou num ponto que projeta na
  borda de R; logo d = min(distâncias às arestas da borda de R, distâncias ao plano das pontas que projetam em R).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.colisao import distancia as dist

TOL = 1e-9


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    # IU.F18 (06/12/2026): a soma de `sum()` (compensada no Python 3.12+) sobre a tupla dá os mesmos bits da soma
    # sobre o gerador, sem o custo dele (a verificação de cobrimentos chama isto ~1 milhão de vezes)
    return sum((a[0] * b[0], a[1] * b[1], a[2] * b[2]))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(v):
    n = math.sqrt(_dot(v, v))
    if n < TOL:
        raise ValueError("eixo nulo")
    return (v[0] / n, v[1] / n, v[2] / n)


# IU.F18: a base (u, v, w) de cada prisma, calculada uma vez (a mesma conta, guardada pelo objeto; pelo id e conferida
# com `is`, porque eixos iguais com zero de sinal trocado são iguais para o dicionário e não para os bits)
_BASES: dict = {}


def _base(prisma):
    par = _BASES.get(id(prisma))
    if par is not None and par[0] is prisma:
        return par[1]
    u, v = _unit(prisma.eixo_u), _unit(prisma.eixo_v)
    b = (u, v, _cross(u, v))
    if len(_BASES) > 4096:
        _BASES.clear()
    _BASES[id(prisma)] = (prisma, b)
    return b


def _area2(pol) -> float:
    return sum(pol[i][0] * pol[(i + 1) % len(pol)][1] - pol[(i + 1) % len(pol)][0] * pol[i][1] for i in range(len(pol)))


def dentro_poligono(p, pol, borda: bool = True) -> bool:
    """Ponto no polígono 2D (raio horizontal); a borda conta como dentro se `borda`."""
    n = len(pol)
    px, py = p[0], p[1]
    tol2 = TOL * TOL
    for i in range(n):
        # distância do ponto à aresta no plano (a mesma de `dist.segmentos` com o segmento degenerado no ponto, em
        # conta direta: é o laço mais quente da verificação de cobrimentos)
        (ax, ay), (bx, by) = pol[i], pol[(i + 1) % n]
        ux, uy = bx - ax, by - ay
        l2 = ux * ux + uy * uy
        t = 0.0 if l2 <= 0.0 else min(max(((px - ax) * ux + (py - ay) * uy) / l2, 0.0), 1.0)
        dx, dy = ax + t * ux - px, ay + t * uy - py
        if dx * dx + dy * dy <= tol2:
            return borda
    dentro = False
    for i in range(n):
        (x1, y1), (x2, y2) = pol[i], pol[(i + 1) % n]
        if (y1 > p[1]) != (y2 > p[1]):
            x = x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1)
            if x > p[0]:
                dentro = not dentro
    return dentro


def _convexo(pol) -> bool:
    s = 0
    n = len(pol)
    for i in range(n):
        a, b, c = pol[i], pol[(i + 1) % n], pol[(i + 2) % n]
        z = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(z) > TOL:
            if s and (z > 0) != (s > 0):
                return False
            s = z
    return True


@dataclass(frozen=True)
class Prisma:
    id: str
    contorno: tuple                    # ((u, v), ...) m, polígono simples
    comprimento: float                 # m, ao longo de w
    origem: tuple = (0.0, 0.0, 0.0)
    eixo_u: tuple = (1.0, 0.0, 0.0)
    eixo_v: tuple = (0.0, 1.0, 0.0)
    cobrimento: float = 0.025          # m, cobrimento nominal (NBR 6118:2023 7.4.7)
    papel: str = ""                    # P.4e3b: "" (não declarado) | "pilar" | "viga" | "fundacao"; o nó viga–pilar
                                       # só procura em pilar (ou não declarado, extrudado na vertical)

    def __post_init__(self):
        if len(self.contorno) < 3 or abs(_area2(self.contorno)) < TOL or self.comprimento <= 0:
            raise ValueError(f"hospedeiro {self.id}: contorno ou comprimento inválido")
        if abs(_dot(_unit(self.eixo_u), _unit(self.eixo_v))) > 1e-9:
            raise ValueError(f"hospedeiro {self.id}: eixos u e v devem ser ortogonais")

    @property
    def base(self):
        return _base(self)

    def local(self, p) -> tuple:
        u, v, w = self.base
        d = _sub(p, self.origem)
        return (_dot(d, u), _dot(d, v), _dot(d, w))

    def global_(self, q) -> tuple:
        u, v, w = self.base
        o = self.origem
        return (o[0] + q[0] * u[0] + q[1] * v[0] + q[2] * w[0], o[1] + q[0] * u[1] + q[1] * v[1] + q[2] * w[1],
                o[2] + q[0] * u[2] + q[1] * v[2] + q[2] * w[2])

    def contem(self, p, folga: float = TOL) -> bool:
        q = self.local(p)
        return -folga <= q[2] <= self.comprimento + folga and dentro_poligono(q[:2], self.contorno)

    @property
    def convexo(self) -> bool:
        return _convexo(self.contorno)

    def semiespacos(self):
        """[(ponto, normal para fora)] das faces, só para contorno convexo."""
        u, v, w = self.base
        pol = list(self.contorno)
        if _area2(pol) < 0:
            pol.reverse()
        saida = [(self.origem, tuple(-x for x in w)), (self.global_((0, 0, self.comprimento)), w)]
        for i in range(len(pol)):
            a, b = pol[i], pol[(i + 1) % len(pol)]
            t = (b[0] - a[0], b[1] - a[1])
            n2 = (t[1], -t[0])                         # para fora no anti-horário
            n3 = _unit(tuple(n2[0] * u[k] + n2[1] * v[k] for k in range(3)))
            saida.append((self.global_((a[0], a[1], 0.0)), n3))
        return saida

    def intervalos_dentro(self, a, b) -> list[tuple[float, float]]:
        """Trechos [t0, t1] de a + t·(b − a), t em [0, 1], dentro do prisma (fechado)."""
        qa, qb = self.local(a), self.local(b)
        dw = qb[2] - qa[2]
        if abs(dw) < TOL:
            if not (-TOL <= qa[2] <= self.comprimento + TOL):
                return []
            lo, hi = 0.0, 1.0
        else:
            t0, t1 = (0.0 - qa[2]) / dw, (self.comprimento - qa[2]) / dw
            lo, hi = max(0.0, min(t0, t1)), min(1.0, max(t0, t1))
            if lo > hi + TOL:
                return []
        ts = {lo, hi}
        pol = self.contorno
        p0, p1 = qa[:2], qb[:2]
        d = (p1[0] - p0[0], p1[1] - p0[1])
        for i in range(len(pol)):
            e0, e1 = pol[i], pol[(i + 1) % len(pol)]
            f = (e1[0] - e0[0], e1[1] - e0[1])
            den = d[0] * f[1] - d[1] * f[0]
            if abs(den) < TOL:
                continue
            r = (e0[0] - p0[0], e0[1] - p0[1])
            t = (r[0] * f[1] - r[1] * f[0]) / den
            s = (r[0] * d[1] - r[1] * d[0]) / den
            if -TOL <= s <= 1 + TOL and lo < t < hi:
                ts.add(t)
        ts = sorted(ts)
        saida = []
        for t0, t1 in zip(ts, ts[1:]):
            m = (t0 + t1) / 2
            if dentro_poligono((p0[0] + m * d[0], p0[1] + m * d[1]), pol):
                if saida and abs(saida[-1][1] - t0) < TOL:
                    saida[-1] = (saida[-1][0], t1)
                else:
                    saida.append((t0, t1))
        if not saida and lo <= hi and abs(hi - lo) < TOL and dentro_poligono((p0[0] + lo * d[0], p0[1] + lo * d[1]), pol):
            saida.append((lo, hi))
        return saida


@dataclass(frozen=True)
class MalhaDeVista:
    """Concreto que não é prisma (a laje helicoidal, K.9d6): aparece na vista e fica fora das verificações C3 a C5, que pedem prismas."""
    id: str
    vertices: tuple                    # ((x, y, z), ...) m
    triangulos: tuple                  # anti-horários vistos de fora
    arestas: tuple = ()
    cobrimento: float = 0.025
    papel: str = "laje"


def prismas(hospedeiros) -> list:
    return [h for h in hospedeiros if not isinstance(h, MalhaDeVista)]


# --- faces externas ----------------------------------------------------------------------------------------------
@dataclass
class Face:
    hospedeiro: str
    origem: tuple
    eu: tuple
    ev: tuple
    poligono: list                     # 2D na base (eu, ev)
    furos: list = field(default_factory=list)

    @property
    def normal(self):
        return _cross(self.eu, self.ev)

    def para_2d(self, p):
        d = _sub(p, self.origem)
        return (_dot(d, self.eu), _dot(d, self.ev))

    def para_3d(self, q):
        return tuple(self.origem[k] + q[0] * self.eu[k] + q[1] * self.ev[k] for k in range(3))

    def em_r(self, q) -> bool:
        """q no fecho de R (face menos os furos). Na borda de um furo, só se R chega até q: um ponto na borda comum do
        furo e do polígono (a junta de dois sólidos, P.4e3b) fica coberto pelo vizinho e não é borda de R."""
        if not dentro_poligono(q, self.poligono):
            return False
        furos = self._furos_perto(q)
        if any(dentro_poligono(q, f, borda=False) for f in furos):
            return False
        if not any(dentro_poligono(q, f) for f in furos):
            return True
        eps = 1e-7
        for k in range(16):
            a = 2.0 * math.pi * (k + 0.5) / 16
            v = (q[0] + eps * math.cos(a), q[1] + eps * math.sin(a))
            if dentro_poligono(v, self.poligono, borda=False) and not any(dentro_poligono(v, f) for f in furos):
                return True
        return False

    def _furos_perto(self, q) -> list:
        """Os furos cuja caixa (inchada de 1e-6 m, acima de TOL e do passo de 1e-7 do `em_r`) tem q: os outros não
        contêm q nem os pontos a 1e-7 dele, nem na borda (JA.7, 15/12/2026: a face de cima de uma laje tem um furo por
        viga ou laje vizinha e cada ponto perguntava a todos)."""
        cx = self.__dict__.get("_caixas_furos")
        if cx is None or len(cx) != len(self.furos):
            cx = [(min(p[0] for p in f) - 1e-6, min(p[1] for p in f) - 1e-6, max(p[0] for p in f) + 1e-6,
                   max(p[1] for p in f) + 1e-6) for f in self.furos]
            self._caixas_furos = cx
        x, y = q[0], q[1]
        return [f for f, c in zip(self.furos, cx) if c[0] <= x <= c[2] and c[1] <= y <= c[3]]

    def borda(self) -> list[tuple[tuple, tuple]]:
        """Arestas 3D da borda de R: arestas do polígono fora dos furos e arestas dos furos fora dos outros furos."""
        saida = []
        polys = [(self.poligono, None)] + [(f, i) for i, f in enumerate(self.furos)]
        for pol, proprio in polys:
            for i in range(len(pol)):
                a, b = pol[i], pol[(i + 1) % len(pol)]
                ts = {0.0, 1.0}
                for outro, j in polys:
                    if j == proprio or (j is None and proprio is None):
                        continue
                    for k in range(len(outro)):
                        c, d = outro[k], outro[(k + 1) % len(outro)]
                        t = _cruza(a, b, c, d)
                        if t is not None:
                            ts.add(t)
                ts = sorted(ts)
                for t0, t1 in zip(ts, ts[1:]):
                    if t1 - t0 < TOL:
                        continue
                    m = (t0 + t1) / 2
                    pm = (a[0] + m * (b[0] - a[0]), a[1] + m * (b[1] - a[1]))
                    furos = [f for jj, f in enumerate(self.furos) if jj != proprio]
                    if any(dentro_poligono(pm, f, borda=proprio is None) for f in furos):
                        continue
                    if proprio is not None and not dentro_poligono(pm, self.poligono, borda=False):
                        continue
                    pa = (a[0] + t0 * (b[0] - a[0]), a[1] + t0 * (b[1] - a[1]))
                    pb = (a[0] + t1 * (b[0] - a[0]), a[1] + t1 * (b[1] - a[1]))
                    saida.append((self.para_3d(pa), self.para_3d(pb)))
        return saida

    def mais_proximo(self, a, b, borda=None) -> tuple:
        """(distância, ponto de R, ponto do segmento) do segmento a–b à região externa R da face (ver o cabeçalho).
        Sem R: (inf, None, None)."""
        n = self.normal
        melhor = (math.inf, None, None)
        for p in (a, b):
            if self.em_r(self.para_2d(p)):
                h = _dot(_sub(p, self.origem), n)
                if abs(h) < melhor[0]:
                    melhor = (abs(h), tuple(p[k] - h * n[k] for k in range(3)), p)
        da, db = _dot(_sub(a, self.origem), n), _dot(_sub(b, self.origem), n)
        if da * db < 0:                                  # atravessa o plano
            t = da / (da - db)
            x = tuple(a[k] + t * (b[k] - a[k]) for k in range(3))
            if self.em_r(self.para_2d(x)):
                return (0.0, x, x)
        lo = (min(a[0], b[0]), min(a[1], b[1]), min(a[2], b[2]))
        hi = (max(a[0], b[0]), max(a[1], b[1]), max(a[2], b[2]))
        for p, q in (borda if borda is not None else self.borda()):
            # a folga entre as caixas é um limite inferior da distância: a aresta que não chega ao melhor já achado
            # nem é medida (o mesmo resultado, com menos contas nas faces furadas)
            folga = max(min(p[0], q[0]) - hi[0], lo[0] - max(p[0], q[0]), min(p[1], q[1]) - hi[1],
                        lo[1] - max(p[1], q[1]), min(p[2], q[2]) - hi[2], lo[2] - max(p[2], q[2]))
            if folga >= melhor[0]:
                continue
            d, cs, ce = dist.segmentos(a, b, p, q)
            if d < melhor[0]:
                melhor = (d, ce, cs)
        return melhor

    def distancia(self, a, b, borda=None) -> float:
        """Distância exata do segmento a–b à região externa R da face."""
        return self.mais_proximo(a, b, borda)[0]


def _cruza(a, b, c, d):
    """Parâmetro t em (0, 1) onde o segmento 2D a–b cruza c–d, ou None."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < TOL:
        return None
    q = (c[0] - a[0], c[1] - a[1])
    t = (q[0] * s[1] - q[1] * s[0]) / den
    u = (q[0] * r[1] - q[1] * r[0]) / den
    return t if TOL < t < 1 - TOL and -TOL <= u <= 1 + TOL else None


def _recortar(pol3, semiespacos):
    """Sutherland–Hodgman de um polígono 3D pelos semiespaços (dentro: (p − o)·n ≤ folga)."""
    saida = list(pol3)
    for o, n in semiespacos:
        entrada, saida = saida, []
        if not entrada:
            break
        for i in range(len(entrada)):
            p, q = entrada[i], entrada[(i + 1) % len(entrada)]
            dp, dq = _dot(_sub(p, o), n) - 1e-7, _dot(_sub(q, o), n) - 1e-7
            if dp <= 0:
                saida.append(p)
            if (dp < 0 < dq) or (dq < 0 < dp):
                t = dp / (dp - dq)
                saida.append(tuple(p[k] + t * (q[k] - p[k]) for k in range(3)))
    return saida


def faces(h: Prisma, vizinhos=()) -> list[Face]:
    """Faces do prisma com os furos abertos pelos vizinhos convexos que encostam nelas."""
    u, v, w = h.base
    pol = list(h.contorno)
    if _area2(pol) < 0:
        pol.reverse()
    L = h.comprimento
    lista = [Face(h.id, h.origem, v, u, [(q[1], q[0]) for q in pol]),           # base (normal −w)
             Face(h.id, h.global_((0, 0, L)), u, v, list(pol))]                  # topo (normal +w)
    for i in range(len(pol)):
        a, b = pol[i], pol[(i + 1) % len(pol)]
        comp = math.hypot(b[0] - a[0], b[1] - a[1])
        eu = _unit(tuple((b[0] - a[0]) * u[k] + (b[1] - a[1]) * v[k] for k in range(3)))
        lista.append(Face(h.id, h.global_((a[0], a[1], 0.0)), eu, w, [(0, 0), (comp, 0), (comp, L), (0, L)]))
    for f in lista:
        n = f.normal
        for g in vizinhos:
            if g.id == h.id or not g.convexo:
                continue
            pol3 = [f.para_3d(q) for q in f.poligono]
            corte = _recortar(pol3, g.semiespacos())
            if len(corte) < 3:
                continue
            furo = [f.para_2d(p) for p in corte]
            if abs(_area2(furo)) > 1e-10 and all(abs(_dot(_sub(p, f.origem), n)) < 1e-6 for p in corte):
                # P.4e3b: o vizinho com uma face coplanar de mesma normal (dois sólidos com o fundo no mesmo plano)
                # não cobre a face: ela continua externa. Só fura o que o vizinho tem do lado de fora da face.
                cen = tuple(sum(p[k] for p in corte) / len(corte) for k in range(3))
                if not g.contem(tuple(cen[k] + 1e-6 * n[k] for k in range(3)), folga=0.0):
                    continue
                f.furos.append(furo)
    return lista
