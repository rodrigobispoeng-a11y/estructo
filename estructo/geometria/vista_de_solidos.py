"""Vista em linhas de corpos de faces planas: o que se vê, o que fica encoberto e o que um plano corta (MET.22d). Sem Qt.

Serve às vistas da estrutura metálica, em que se cruzam centenas de perfis, chapas e parafusos em qualquer direção. As faces vão para um
mapa de profundidades (a distância da face mais perto do observador em cada quadradinho do papel) e cada aresta se compara com ele. O erro
fica abaixo de um quadradinho; por isso ele é pequeno perto da espessura da linha.
"""
from __future__ import annotations

import copy
import math
from collections import defaultdict
from dataclasses import dataclass, field, fields, replace

import numpy as np

from estructo.geometria.guardados import Guardados

VIVA = math.cos(math.radians(20.0))          # as faces que se encontram com menos do que isto são uma superfície só
TIRA = 40.0                                  # mm: a tira da curva é mais estreita; o trecho da viga curva, mais comprido
RETA_E_CURVA = 2.0                           # a parte reta é pelo menos tantas vezes mais larga do que a tira da curva ao lado
QUADROS = 6_000_000                          # do mapa de profundidades, no máximo


@dataclass
class Corpo:
    faces: list                              # [(n, 3)] mm; contornos fechados, sem repetir o primeiro ponto
    arestas: np.ndarray                      # (m, 2, 3)
    tipo: str = ""
    dono: object = None                      # a peça de que ele faz parte
    dados: object = None
    caixa: tuple = field(default=None, repr=False)
    vazios: dict = field(default_factory=dict)           # {índice da face: [contornos vazados nela]}
    lisas: tuple | None = field(default=None, repr=False)       # (arestas entre faces quase no mesmo plano, normais dos dois lados)
    concordancias: np.ndarray | None = field(default=None, repr=False)          # (m, 2, 3): onde a curva do perfil ou da dobra encontra a parte reta
    molde: Corpo | None = field(default=None, repr=False, init=False)            # MT.2h: o corpo guardado de que ele é uma cópia no mesmo lugar (`copia`)

    def __post_init__(self) -> None:
        if self.caixa is None:
            p = np.vstack(self.faces) if self.faces else self.arestas.reshape(-1, 3)
            self.caixa = (p.min(0), p.max(0))

    def movido(self, R: np.ndarray, T: np.ndarray, dono=None) -> Corpo:
        return Corpo([f @ R.T + T for f in self.faces], self.arestas @ R.T + T, self.tipo, self.dono if dono is None else dono, self.dados,
                     vazios={k: [a @ R.T + T for a in v] for k, v in self.vazios.items()},
                     lisas=self.lisas and (self.lisas[0] @ R.T + T, self.lisas[1] @ R.T),
                     concordancias=None if self.concordancias is None else self.concordancias @ R.T + T)

    def copia(self, dono=None, dados=None) -> Corpo:
        """MT.2h: no mesmo lugar, com as mesmas faces, para outra montagem. O que se conta só da geometria fica no `molde`, para todas as cópias."""
        novo = Corpo(self.faces, self.arestas, self.tipo, dono, dados, self.caixa, self.vazios, self.lisas, self.concordancias)
        novo.molde = self.molde or self
        return novo

    def __deepcopy__(self, memo) -> Corpo:
        """MT.2h: quem copia fundo pode mexer nas faces: a cópia sai sem o molde e sem o que se contou da geometria antiga."""
        novo = memo[id(self)] = object.__new__(type(self))
        for f in fields(self):
            setattr(novo, f.name, None if f.name == "molde" else copy.deepcopy(getattr(self, f.name), memo))
        return novo

    def da_geometria(self, nome: str, fazer):
        """MT.2h: `fazer(corpo)`, contado uma vez para o corpo e as cópias dele no mesmo lugar. Só do que depende das faces."""
        guardados = (self.molde or self).__dict__
        if nome not in guardados:
            guardados[nome] = fazer(self)
        return guardados[nome]

    def visto_de(self, para) -> Corpo:
        """Com o contorno aparente: as arestas lisas entre uma face que olha para o observador e outra que não, como os lados do tubo redondo."""
        if self.lisas is None:
            return self
        h = self.lisas[1] @ para > 2e-3                 # a face de perfil conta como a de trás: a linha é a da frente dela
        mais = self.lisas[0][h[:, 0] != h[:, 1]]
        return replace(self, arestas=np.concatenate([self.arestas, mais]), lisas=None) if len(mais) else self


@dataclass(frozen=True)
class Linha:
    a: tuple[float, float]
    b: tuple[float, float]
    oculta: bool
    cortada: bool                            # contorno do que o plano cortou
    corpo: Corpo


_YZX, _ZXY = (1, 2, 0), (2, 0, 1)


def cruz(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """O `np.cross` de vetores de três coordenadas, no último eixo, bit a bit e em um décimo do tempo."""
    if a.ndim == b.ndim == 1:
        (x, y, z), (u, v, w) = a.tolist(), b.tolist()
        return np.array([y * w - z * v, z * u - x * w, x * v - y * u])
    return a.take(_YZX, -1) * b.take(_ZXY, -1) - a.take(_ZXY, -1) * b.take(_YZX, -1)


def normal(p: np.ndarray) -> np.ndarray:
    q = (p - p[0]).tolist()
    x = y = z = 0.0
    for (a0, a1, a2), (b0, b1, b2) in zip(q, (*q[1:], q[0])):          # MT.1: o produto vetorial à mão, com as mesmas contas do numpy
        x += a1 * b2 - a2 * b1
        y += a2 * b0 - a0 * b2
        z += a0 * b1 - a1 * b0
    n = np.array([x, y, z])
    t = math.sqrt(n.dot(n))
    return n / t if t > 1e-9 else n


def corpo(faces, tipo: str = "", dono=None, dados=None, vazios=None, quais=None) -> Corpo:
    """`quais`: o `_quais_arestas` das mesmas faces noutro lugar."""
    faces = [np.asarray(f, float) for f in faces]
    quais = _quais_arestas(faces) if quais is None else quais
    vivas, lisas = _arestas(faces, quais)
    return Corpo(faces, vivas, tipo, dono, dados, vazios=vazios or {}, lisas=lisas, concordancias=_concordancias(faces, quais[1]))


def _concordancias(faces, lisas) -> np.ndarray | None:
    """As arestas lisas entre uma tira estreita, que é pedaço da curva, e uma face bem mais larga, a parte reta. O tubo redondo, todo de tiras
    iguais, não tem nenhuma."""
    saida = []
    for f, k, i, j, _contrarios in lisas:
        a, b = faces[f][k], faces[f][(k + 1) % len(faces[f])]
        e = (b - a) / np.linalg.norm(b - a)
        larguras = sorted(float(np.linalg.norm(cruz(faces[g] - a, e), axis=1).max()) for g in (i, j))
        if RETA_E_CURVA * larguras[0] < larguras[1] and larguras[0] < TIRA:
            saida.append((a, b))
    return np.array(saida, float) if saida else None


_DO_PRISMA = Guardados(1 << 10)                 # MT.1: parafusos e chumbadores repetem o mesmo prisma em centenas de lugares


def _quais_arestas(faces) -> tuple[list, list]:
    """Onde estão, nas faces, as arestas que se desenham sempre [(face, vértice)] e as lisas [(face, vértice, uma face, a outra, sentido)]."""
    lados, exatos, normais = defaultdict(list), {}, []
    for i, f in enumerate(faces):
        normais.append(normal(f))
        ks = list(map(tuple, np.round(f, 1).tolist()))
        for k in range(len(f)):
            a, b = ks[k], ks[(k + 1) % len(f)]
            if a != b:
                chave = (a, b) if a < b else (b, a)
                lados[chave].append((i, a < b))
                exatos[chave] = (i, k)                           # o arredondado só junta as faces; a linha é a do vértice
    vivas, lisas = [], []
    for k, ns in lados.items():
        m = normais[ns[0][0]]
        if len(ns) < 2 or any(abs(float(m @ normais[j])) < VIVA for j, _s in ns[1:]):
            vivas.append(exatos[k])
        elif len(ns) == 2:
            (i, a), (j, b) = ns                              # faces vizinhas percorrem a aresta em sentidos contrários
            n = normais[j] if a != b else -normais[j]
            if 1e-6 < float(np.linalg.norm(m - n)) < 1.0:
                lisas.append((*exatos[k], i, j, a != b))
    return vivas, lisas


def _arestas(faces, quais) -> tuple[np.ndarray, tuple | None]:
    """(as arestas que se desenham sempre, as lisas para `Corpo.lisas`)."""
    vivas, lisas = quais

    def aresta(i: int, k: int) -> tuple:
        f = faces[i]
        return f[k], f[(k + 1) % len(f)]
    fixas = np.array([aresta(*x) for x in vivas], float).reshape(-1, 2, 3)
    if not lisas:
        return fixas, None
    normais = {i: normal(faces[i]) for x in lisas for i in x[2:4]}
    return fixas, (np.array([aresta(i, k) for i, k, *_r in lisas], float),
                   np.array([(normais[i], normais[j] if contrarios else -normais[j]) for _f, _k, i, j, contrarios in lisas]))


def prisma(contorno, a: float, b: float, R=None, T=None, **k) -> Corpo:
    """O contorno (x, y) levado de z = a até z = b, nos eixos (colunas de R) e na origem T."""
    base = np.array([(x, y, 0.0) for x, y in contorno])
    n = len(base)
    baixo, alto = base + (0.0, 0.0, a), base + (0.0, 0.0, b)
    faces = [baixo, alto, *(np.array([baixo[i], baixo[(i + 1) % n], alto[(i + 1) % n], alto[i]]) for i in range(n))]
    quais = _DO_PRISMA((tuple(map(tuple, contorno)), a, b), lambda: _quais_arestas(faces))
    if R is None:
        return corpo(faces, quais=quais, **k)
    faces = [f @ np.asarray(R).T + np.asarray(T) for f in faces]
    return corpo(faces, quais=quais, **k)


# --- corte por planos -------------------------------------------------------------------------------------------------
def _fatia(c: Corpo, p: np.ndarray, n: np.ndarray, tampa: bool) -> tuple[Corpo | None, np.ndarray]:
    """O pedaço do corpo do lado de n e o contorno do corte (m, 2, 3)."""
    lo, hi = c.caixa
    meio, meia = (lo + hi) / 2, (hi - lo) / 2
    d, r = float((meio - p) @ n), float(np.abs(n) @ meia)
    vazio = np.zeros((0, 2, 3))
    if d >= r:
        return c, vazio
    if d <= -r:
        return None, vazio
    faces, segs = [], []
    for f in c.faces:
        h = (f - p) @ n
        h = np.where(np.abs(h) < 1e-6, 1e-6, h)
        if (h > 0).all():
            faces.append(f)
            continue
        if (h < 0).all():
            continue
        novo, cruza = [], []
        for i in range(len(f)):
            j = (i + 1) % len(f)
            if h[i] > 0:
                novo.append(f[i])
            if (h[i] > 0) != (h[j] > 0):
                q = f[i] + (f[j] - f[i]) * (h[i] / (h[i] - h[j]))
                novo.append(q)
                cruza.append(q)
        if len(novo) >= 3:
            faces.append(np.array(novo))
        e = np.cross(n, normal(f))
        cruza.sort(key=lambda q: float(q @ e))
        segs += [(a, b) for a, b in zip(cruza[::2], cruza[1::2]) if np.linalg.norm(a - b) > 1e-3]
    ar = c.arestas
    if len(ar):
        h = (ar - p) @ n
        fica = (h > 0).any(1)
        ar, h = ar[fica].copy(), h[fica]
        for k in (0, 1):
            m = h[:, k] <= 0
            if m.any():
                t = (h[m, 1 - k] / (h[m, 1 - k] - h[m, k]))[:, None]
                ar[m, k] = ar[m, 1 - k] + (ar[m, k] - ar[m, 1 - k]) * t
    contorno = np.array(segs).reshape(-1, 2, 3)
    if tampa and len(contorno):
        faces += _tampas(contorno, n)
    if not faces:
        return None, contorno
    lisas = None
    if c.lisas is not None:                                  # sem elas o tubo redondo cortado perde os lados
        fica = ((c.lisas[0] - p) @ n > 0).any(1)
        lisas = (_aparar(c.lisas[0], p, n), c.lisas[1][fica]) if fica.any() else None
    retas = None if c.concordancias is None else _aparar(c.concordancias, p, n)
    return Corpo(faces, ar, c.tipo, c.dono, c.dados, lisas=lisas, concordancias=retas), contorno


def _tampas(segs: np.ndarray, n: np.ndarray) -> list:
    """As faces do corte, só do que é cheio. A do perfil fechado sai em duas, uma de cada lado do vazio."""
    return [f for face, furos in secoes_cortadas(segs, n) for f in (_em_duas(face, furos, n) if furos else (face,))]


def _em_duas(face, furos, n) -> list:
    from shapely.geometry import Polygon, box
    x = np.cross(n, (0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0))
    x /= np.linalg.norm(x)
    y, o = np.cross(n, x), face[0]

    def plano(a) -> np.ndarray:
        return np.column_stack([(a - o) @ x, (a - o) @ y])
    cheio, meio = Polygon(plano(face), [plano(q) for q in furos]), float(plano(furos[0])[:, 0].mean())
    lados = (cheio.intersection(box(a, -1e6, b, 1e6)) for a, b in ((-1e6, meio), (meio, 1e6)))
    return [np.array([o + a * x + b * y for a, b in p.exterior.coords[:-1]]) for g in lados for p in getattr(g, "geoms", [g])
            if p.geom_type == "Polygon"]


def secoes_cortadas(segs: np.ndarray, n: np.ndarray) -> list[tuple[np.ndarray, list[np.ndarray]]]:
    """[(contorno, vazios)] do que o plano de normal n corta, pelo contorno do corte. Dentro do vazio do perfil fechado não há aço."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import polygonize, unary_union
    x = np.cross(n, (0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0))
    x /= np.linalg.norm(x)
    y, o = np.cross(n, x), segs[0, 0]
    linhas = [LineString([(round(float((q - o) @ x), 2), round(float((q - o) @ y), 2)) for q in s]) for s in segs]
    saida = []

    def anel(coords) -> np.ndarray:
        return np.array([o + a * x + b * y for a, b in coords[:-1]])
    partes = list(polygonize(unary_union([q for q in linhas if q.length > 0])))
    buracos = [Polygon(r) for p in partes for r in p.interiors]
    for p in partes:
        if sum(q.covers(p) for q in buracos) % 2 == 0:
            saida.append((anel(p.exterior.coords), [anel(r.coords) for r in p.interiors]))
    return saida


# --- a vista ----------------------------------------------------------------------------------------------------------
def vista(corpos, direita, cima, planos=(), quadro: float = 1.0, tampa: bool = True, ocultas=None, juntar: bool = True) -> list[Linha]:
    """As linhas da vista, em mm, com x ao longo de `direita` e y ao longo de `cima`; o observador está do lado de direita × cima.

    `planos`: [(ponto, direção que fica)]; `quadro`: o tamanho (mm) do quadradinho do mapa de profundidades; `ocultas(corpo)`: diz de quais
    corpos o que está encoberto também sai (nenhum, sem ela)."""
    direita, cima = np.asarray(direita, float), np.asarray(cima, float)
    para = np.cross(direita, cima)
    B = np.column_stack([direita, cima, para])
    itens = []                                              # (corpo, faces na vista, arestas na vista, cortes na vista)
    planos = [(np.asarray(p, float), np.asarray(n, float)) for p, n in planos]
    for c in corpos:
        cortes, d = [], c.visto_de(para)
        for p, n in planos:
            d, s = _fatia(d, p, n, tampa)
            cortes = [t for x in cortes if len(t := _aparar(x, p, n))]
            if len(s):
                cortes.append(s)
            if d is None:
                break
        if d is None:
            continue
        itens.append((c, [f @ B for f in d.faces], d.arestas @ B, np.concatenate(cortes) @ B if cortes else np.zeros((0, 2, 3))))
    if not itens:
        return []
    todas = np.concatenate([np.vstack([*fs, *a.reshape(-1, 3)[None]]) for _c, fs, a, _s in itens])
    lo, hi = todas.min(0), todas.max(0)
    q = max(quadro, math.sqrt((hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1) / QUADROS))
    mapa = _profundidades([f for _c, fs, _a, _s in itens for f in fs], lo[:2], hi[:2], q)
    segs, donos, corta = [], [], []
    for c, _fs, a, s in itens:
        for grupo, marca in ((a, False), (s, True)):
            segs.append(grupo)
            donos += [c] * len(grupo)
            corta += [marca] * len(grupo)
    segs = np.concatenate(segs)
    linhas = _visiveis(segs, donos, corta, mapa, lo[:2], q, ocultas)
    return _juntar(linhas) if juntar else linhas


def perspectiva(corpos, direita, cima, curto: float = 0.0, soltas=()) -> list[Linha]:
    """As linhas que se veem de todos os corpos, sem depender de resolução (`linhas_ocultas`). `curto` (mm): a linha menor do que isto não sai;
    `soltas`: [(corpo, segmentos)] desenhados sobre as faces, como os furos."""
    from estructo.geometria import linhas_ocultas as lo
    if not corpos:
        return []
    direita, cima = np.asarray(direita, float), np.asarray(cima, float)
    B = np.column_stack([direita, cima, np.cross(direita, cima)])
    grupos = [(c, a) for c in corpos if len(a := c.visto_de(B[:, 2]).arestas)] + list(soltas)
    if not grupos:
        return []
    segs = np.concatenate([a for _c, a in grupos]) @ B
    faces, vazios = [], {}
    for c in corpos:
        vazios |= {len(faces) + k: v for k, v in c.vazios.items()}
        faces += c.faces
    tris = lo.triangulos(faces, vazios)
    donos = np.repeat(np.arange(len(grupos)), [len(a) for _c, a in grupos])
    s, u, v = lo.visiveis(segs, tris @ B)
    a, d = segs[s, 0, :2], segs[s, 1, :2] - segs[s, 0, :2]
    p, q = a + d * u[:, None], a + d * v[:, None]
    fica = np.linalg.norm(q - p, axis=1) > max(curto, 0.3)
    p, q, donos = p[fica], q[fica], donos[s[fica]]
    # a mesma linha em dois corpos que se encostam sai uma vez
    troca = (p[:, 0] > q[:, 0]) | (p[:, 0] == q[:, 0]) & (p[:, 1] > q[:, 1])
    p, q = np.where(troca[:, None], q, p), np.where(troca[:, None], p, q)
    _c, k = np.unique(np.round(np.hstack([p, q]) / 0.5), axis=0, return_index=True)
    k.sort()
    return [Linha(tuple(a), tuple(b), False, False, grupos[g][0]) for a, b, g in zip(p[k].tolist(), q[k].tolist(), donos[k].tolist())]


def _aparar(segs: np.ndarray, p, n) -> np.ndarray:
    h = (segs - p) @ n
    fica = (h > 0).any(1)
    segs, h = segs[fica].copy(), h[fica]
    for k in (0, 1):
        m = h[:, k] < 0
        if m.any():
            t = (h[m, 1 - k] / (h[m, 1 - k] - h[m, k]))[:, None]
            segs[m, k] = segs[m, 1 - k] + (segs[m, k] - segs[m, 1 - k]) * t
    return segs


def _profundidades(faces, lo, hi, q: float) -> np.ndarray:
    nx, ny = (int(math.ceil((hi[k] - lo[k]) / q)) + 3 for k in (0, 1))
    mapa = np.full((ny, nx), -np.inf, np.float32)
    for f in faces:
        n = normal(f)
        if abs(n[2]) < 1e-4:                                # de perfil
            continue
        x, y = (f[:, 0] - lo[0]) / q + 1.0, (f[:, 1] - lo[1]) / q + 1.0            # o centro do quadradinho (i, j) está em i, j
        i0, i1 = int(math.ceil(x.min())), int(math.floor(x.max()))
        j0, j1 = int(math.ceil(y.min())), int(math.floor(y.max()))
        if i1 < i0 or j1 < j0:
            continue
        a, b = -n[0] / n[2] * q, -n[1] / n[2] * q
        c = float(f[0, 2]) - a * x[0] - b * y[0]
        js = np.arange(j0, j1 + 1)
        xi, yi, xj, yj = x, y, np.concatenate((x[1:], x[:1])), np.concatenate((y[1:], y[:1]))
        cruza = (yi[None] > js[:, None]) != (yj[None] > js[:, None])
        with np.errstate(divide="ignore", invalid="ignore"):
            onde = np.where(cruza, xi[None] + (js[:, None] - yi[None]) * (xj - xi)[None] / np.where(yj == yi, 1.0, yj - yi)[None], np.inf)
        onde.sort(axis=1)
        inicio, fim = onde[:, 0::2], onde[:, 1::2]
        if inicio.shape[1] > fim.shape[1]:
            inicio = inicio[:, :fim.shape[1]]
        linhas, vaos = np.nonzero(np.isfinite(fim))
        if len(linhas) == 0:
            continue
        s0, s1 = np.ceil(inicio[linhas, vaos]).astype(int), np.floor(fim[linhas, vaos]).astype(int)
        larg = s1 - s0 + 1
        bons = larg > 0
        if not bons.any():
            continue
        linhas, s0, larg = linhas[bons], s0[bons], larg[bons]
        if len(linhas) == linhas[-1] - linhas[0] + 1 and (s0 == s0[0]).all() and (larg == larg[0]).all():
            # face retangular alinhada com a vista: de uma vez, sem um índice por quadradinho
            recorte = (slice(j0 + linhas[0], j0 + linhas[-1] + 1), slice(s0[0], s0[0] + larg[0]))
            z = a * np.arange(s0[0], s0[0] + larg[0]) + (b * js[linhas] + c)[:, None]
            np.maximum(mapa[recorte], z.astype(np.float32), out=mapa[recorte])
            continue
        total = int(larg.sum())
        base = np.repeat(np.cumsum(larg) - larg, larg)
        ii = np.arange(total) - base + np.repeat(s0, larg)
        jj = np.repeat(js[linhas], larg)
        z = (a * ii + b * jj + c).astype(np.float32)
        atual = mapa[jj, ii]
        sobe = z > atual
        mapa[jj[sobe], ii[sobe]] = z[sobe]
    return mapa


def _visiveis(segs, donos, corta, mapa, lo, q: float, ocultas) -> list[Linha]:
    # em volta de cada quadradinho, a menor profundidade: a aresta se vê se de um dos lados dela nada está na frente
    menor = mapa.copy()
    for eixo in (0, 1):
        menor = np.minimum(menor, np.minimum(np.roll(mapa if eixo == 0 else (m := menor.copy()), 1, eixo), np.roll(mapa if eixo == 0 else m, -1, eixo)))
    folga = 1.0 + 0.6 * q
    comp = np.linalg.norm(segs[:, 1, :2] - segs[:, 0, :2], axis=1)
    n = np.maximum(2, np.ceil(comp / q).astype(int) + 1)
    n = np.where(comp < 1e-6, 0, n)
    saida = []
    for ini in range(0, len(segs), 20000):
        fatia = slice(ini, ini + 20000)
        m, s = n[fatia], segs[fatia]
        if m.sum() == 0:
            continue
        dono = np.repeat(np.arange(len(m)), m)
        k = np.arange(int(m.sum())) - np.repeat(np.cumsum(m) - m, m)
        t = (k + 0.5) / m[dono]
        p = s[dono, 0] + (s[dono, 1] - s[dono, 0]) * t[:, None]
        i, j = np.rint((p[:, 0] - lo[0]) / q + 1.0).astype(int), np.rint((p[:, 1] - lo[1]) / q + 1.0).astype(int)
        ve = p[:, 2] >= menor[np.clip(j, 0, menor.shape[0] - 1), np.clip(i, 0, menor.shape[1] - 1)] - folga
        fim = np.cumsum(m)
        for x in np.nonzero(m)[0]:
            v = ve[fim[x] - m[x]:fim[x]]
            g = ini + x
            c = donos[g]
            esconde = ocultas is not None and ocultas(c)
            a, b = segs[g, 0, :2], segs[g, 1, :2]
            for u0, u1, vis in _trechos(v):
                if vis or esconde:
                    saida.append(Linha(tuple(a + (b - a) * u0), tuple(a + (b - a) * u1), not vis, corta[g], c))
    return saida


def _trechos(v: np.ndarray, curto: int = 3) -> list[tuple[float, float, bool]]:
    """[(de, até, visível)] em frações da aresta; o trecho de até dois quadradinhos no meio dos outros é ruído do mapa."""
    n = len(v)
    muda = np.nonzero(np.diff(v.astype(np.int8)))[0] + 1
    if not len(muda):
        return [(0.0, 1.0, bool(v[0]))]
    lim = [0, *muda.tolist(), n]
    grupos = [[lim[k], lim[k + 1], bool(v[lim[k]])] for k in range(len(lim) - 1)]
    saida = []
    for g in grupos:
        if saida and (g[1] - g[0] < curto and n >= 2 * curto or saida[-1][2] == g[2]):
            saida[-1][1] = g[1]
        else:
            saida.append(g)
    if len(saida) > 1 and saida[0][1] - saida[0][0] < curto <= n / 2:
        saida[1][0] = 0
        saida.pop(0)
    return [(a / n, b / n, x) for a, b, x in saida]


def lado_a_lado(p: np.ndarray, perto: float, cos: float) -> tuple:
    """Os pares (i, j), com j < i, de linhas de `p` (n, 2, 2) quase paralelas (o cosseno passa de `cos`) a até `perto` (mm) uma da outra, com as
    pontas de i medidas ao longo de j, o comprimento de i nessa direção, o de j e o quanto as pontas de i se afastam da reta de j.

    A comparação é entre as duas linhas, e não pela distância delas à origem: a centenas de metros, um milésimo de grau vale milímetros."""
    from shapely import STRtree, linestrings
    tracos = linestrings(p)
    i, j = STRtree(tracos).query(tracos, predicate="dwithin", distance=perto)
    n = np.linalg.norm(p[:, 1] - p[:, 0], axis=1)
    e = (p[:, 1] - p[:, 0]) / n[:, None]
    m = (j < i) & (np.abs((e[i] * e[j]).sum(1)) > cos)
    i, j = i[m], j[m]
    r = p[i] - p[j, :1]
    ao_longo, fora = (r * e[j][:, None]).sum(2), r[..., 0] * e[j, 1][:, None] - r[..., 1] * e[j, 0][:, None]
    passo = ao_longo[:, 1] - ao_longo[:, 0]
    return i, j, ao_longo, passo, n[j], fora


def _juntar(linhas: list[Linha], perto: float = 0.6) -> list[Linha]:
    """As que caem na mesma reta do papel, a menos de `perto` (mm), viram uma só; onde uma se vê, a encoberta não sai."""
    ordem = sorted((x for x in linhas if math.dist(x.a, x.b) >= 0.3), key=lambda x: (x.oculta, not x.cortada, -math.dist(x.a, x.b)))
    if len(ordem) < 2:
        return ordem
    p = np.array([(x.a, x.b) for x in ordem], float)
    n = np.linalg.norm(p[:, 1] - p[:, 0], axis=1)
    i, _j, ao_longo, passo, nj, fora = lado_a_lado(p, perto, 0.99)
    # o trecho de i que fica ao lado de j, em frações de i, e a que distância da reta de j ele está nas duas pontas
    t = np.sort(np.column_stack([-ao_longo[:, 0] / passo, (nj - ao_longo[:, 0]) / passo]), axis=1).clip(0.0, 1.0)
    longe = np.abs(fora[:, :1] + (fora[:, 1:] - fora[:, :1]) * t).max(1)
    m = (longe <= perto) & (t[:, 1] > t[:, 0])
    cobertos = defaultdict(list)
    for k, u, v in zip(i[m].tolist(), t[m, 0].tolist(), t[m, 1].tolist()):
        cobertos[k].append((u, v))
    saida = []
    for k, x in enumerate(ordem):
        if k not in cobertos:
            saida.append(x)
            continue
        livre, a, d = 0.0, p[k, 0], p[k, 1] - p[k, 0]
        for u, v in [*sorted(cobertos[k]), (1.0, 1.0)]:
            if (u - livre) * n[k] > 0.8:
                saida.append(replace(x, a=tuple((a + d * livre).tolist()), b=tuple((a + d * u).tolist())))
            livre = max(livre, v)
    return saida
