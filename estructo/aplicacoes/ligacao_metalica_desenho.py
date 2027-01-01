"""MET.13b: o detalhe da ligação metálica: elevação, corte, cada chapa solta com os furos cotados e a lista de materiais. Sem Qt.

As vistas saem das mesmas peças da análise (`aco.ligacao_mef.Ligacao`), projetadas com as arestas escondidas tracejadas. Unidades: m na ligação,
cm de papel no desenho (`pilar_detalhe._Det`). Hipóteses do que a análise não define (comprimento do parafuso, quina das chapas) na D-3232."""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field, replace
from itertools import combinations, pairwise

import numpy as np
import shapely
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import linemerge, unary_union

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import chapa_de_no as cn
from estructo.aco import concordancia as cc
from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_emenda_chapa as emc
from estructo.aco import ligacao_emenda_tubo as emt
from estructo.aco import ligacao_emendas as emd
from estructo.aco import ligacao_livres as ll
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_mesas as ms
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aplicacoes import pilar_detalhe as pd
from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho import documento as dd
from estructo.desenho import estilos_cota as ec
from estructo.desenho import furos_metalica as fm
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo.elementos import DesenhoPlanta

ESCALA, ESCALA_CHAPA = 10, 5
X, Y, Z = np.eye(3)
DENSIDADE = 7850.0                                          # kg/m³, NBR 8800, 4.6
# o que se soma ao aperto para o comprimento do parafuso, em polegadas por diâmetro: porca pesada e ponta (RCSC 2020, Tabela C-2.2)
ALEM_DO_APERTO = ((0.5, 0.625, 0.75, 0.875, 1.0, 1.125, 1.25, 1.375, 1.5), (0.6875, 0.875, 1.0, 1.125, 1.25, 1.5, 1.625, 1.75, 1.875))
ARRUELA = 4.0                                               # mm, 5/32" (a mesma tabela)
POLEGADAS = {12.7: '1/2"', 15.9: '5/8"', 19.0: '3/4"', 19.1: '3/4"', 22.2: '7/8"', 25.4: '1"',
             28.6: '1 1/8"', 31.8: '1 1/4"', 38.1: '1 1/2"', 44.5: '1 3/4"', 50.8: '2"'}
PARAFUSO, CONCRETO, PLACA_DE_CISALHAMENTO = "Parafuso", "Concreto", "Placa de cisalhamento"
METADE_DA_CRUZ = "Placa de cisalhamento, metade da cruz"
CINZA = "#909090"


def _num(v: float, casas: int = 1) -> str:
    t = f"{v + math.copysign(2e-4, v):.{casas}f}"
    return (t.rstrip("0").rstrip(".") if "." in t else t).replace(".", ",")


def _kg(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def _mm(v_m: float) -> str:
    return _num(1000 * v_m, 0 if abs(1000 * v_m - round(1000 * v_m)) < 0.06 else 1)


def bitola(d: float) -> str:
    """O diâmetro como se compra: em polegadas quando é o caso."""
    return POLEGADAS.get(round(d, 1)) or f"{_num(d)} mm"


def comprimento_do_parafuso(aperto: float, d: float) -> str:
    """O que passa do aperto com uma arruela, a porca e a ponta: de 1/4" em 1/4", ou de 5 em 5 mm no parafuso métrico (D-3232)."""
    pede = aperto + ARRUELA + 25.4 * float(np.interp(d / 25.4, *ALEM_DO_APERTO))
    if round(d, 1) not in POLEGADAS:
        return f"{5 * math.ceil(pede / 5 - 1e-9)} mm"
    inteiro, resto = divmod(math.ceil(4 * pede / 25.4 - 1e-9), 4)
    return " ".join(x for x in (str(inteiro or ""), ("", "1/4", "1/2", "3/4")[resto]) if x) + '"'


# --------------------------------------------------------------------------------------------------------------------- sólidos e vistas
@dataclass
class Solido:
    """Uma peça como união de prismas convexos: em cada um, os vértices (n, 3) em m."""
    nome: str
    grupo: str
    partes: list[np.ndarray]
    barra: str = ""
    concordancias: int = 0                                  # as últimas `partes`: a curva entre a alma e a mesa não põe a chapa toda à frente do que encosta nela


@dataclass
class Traco:
    linha: LineString                                       # m, no plano da vista
    oculta: bool
    solido: Solido


@dataclass
class Vista:
    """O plano da vista: `direita` e `cima` no papel, olhando para `fundo`; `corte` é a cota, em `fundo`, do plano que corta as peças."""
    direita: np.ndarray
    cima: np.ndarray
    corte: float | None = None
    ate: float = math.inf                                   # quanto se vê atrás do corte
    tracos: list[Traco] = field(default_factory=list)
    inteiros: tuple[str, ...] = ()                          # grupos que o plano pega sem marcar o corte
    cortadas: list = field(default_factory=list)            # polígonos do que o plano corta

    @property
    def fundo(self) -> np.ndarray:
        return np.cross(self.cima, self.direita)

    def no_papel(self, x) -> tuple[float, float]:
        x = np.asarray(x, float)
        return float(self.direita @ x), float(self.cima @ x)


def _prisma(contorno: np.ndarray, eixo: np.ndarray) -> np.ndarray:
    return np.concatenate([contorno, contorno + eixo])


def _disco(c, eixo, r: float, n: int, l: float) -> np.ndarray:
    """Prisma regular de `n` lados, de `c` até `l` metros na direção `eixo`."""
    eixo = np.asarray(eixo, float)
    t1 = np.cross(eixo, np.eye(3)[int(np.argmin(np.abs(eixo)))])
    t1 = t1 / np.linalg.norm(t1)
    a = 2 * np.pi * np.arange(n) / n + (np.pi / 4 if n == 4 else 0.0)
    return _prisma(np.asarray(c, float) + r * (np.cos(a)[:, None] * t1 + np.sin(a)[:, None] * np.cross(eixo, t1)), l * eixo)


def _caixa(lo, hi) -> np.ndarray:
    return np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)


def _bordas(p: lm.Peca, so_contorno: bool = True) -> dict:
    """As arestas dos polígonos da peça, pela chave dos dois pontos; no contorno não entram as que duas partes dividem."""
    r: dict = {}
    for pol in p.poligonos:
        for a, b in zip(pol, np.roll(pol, -1, axis=0)):
            r.setdefault(frozenset((tuple(np.round(a, 6)), tuple(np.round(b, 6)))), []).append((a, b))
    return {k: v[0] for k, v in r.items() if len(v) == 1 or not so_contorno}


def _convexas(p: lm.Peca) -> list[np.ndarray]:
    """Os polígonos da peça, com o de alma recortada ou com abertura partido em triângulos: os prismas do sólido são convexos."""
    r = []
    for q in p.poligonos:
        a = q[1] - q[0]
        b = np.cross(p.normal, a)
        a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
        no_plano = lambda c: Polygon([(a @ (x - q[0]), b @ (x - q[0])) for x in c])  # noqa: B023, E731
        plano = no_plano(q)
        for c in p.aberturas:
            plano = plano.difference(no_plano(c))
        if plano.convex_hull.area - plano.area < 1e-9:
            r.append(q)
        else:
            r += [np.array([q[0] + u * a + v * b for u, v in t.exterior.coords[:-1]]) for t in shapely.constrained_delaunay_triangles(plano).geoms]
    return r


def _area(p: lm.Peca) -> float:
    """m², do plano médio: o que o bisel tira de uma face põe na outra."""
    area = lambda q: float(np.linalg.norm(sum(np.cross(a - q[0], b - q[0]) for a, b in pairwise(q[1:])))) / 2  # noqa: E731
    return sum(map(area, p.poligonos)) - sum(map(area, p.aberturas))


def _encontros(g: lm.Ligacao, p: lm.Peca) -> list[tuple[cc.Encontro, int, tuple[float, float], np.ndarray, np.ndarray]]:
    """[(encontro, o lugar da peça nele, espessuras, ponta, ponta)] com as outras chapas da mesma barra que têm raio (MET.33)."""
    saida = []
    if p.barra not in g.raios:
        return saida
    vez = {o.nome: i for i, o in enumerate(g.pecas)}
    lados = {o.nome: _lados(o) for o in g.pecas if o.barra == p.barra}
    for o in g.pecas:
        if o is p or o.barra != p.barra or abs(o.normal @ p.normal) > 0.01:
            continue
        for chave in lados[p.nome].keys() & lados[o.nome].keys():
            (a, b), daqui = lados[p.nome][chave]
            outras = any(chave in v for nome, v in lados.items() if nome not in (p.nome, o.nome))
            dela = lados[o.nome][chave][1]
            larguras = tuple(max((float(((q - a) @ v).max()) for q in x.poligonos for v in vs), default=0.0) for x, vs in ((p, daqui), (o, dela)))
            e = cc.encontro(0, 1, daqui, dela, g.raios[p.barra], outras, larguras)
            if e is None:
                continue
            k = e.chapas.index(0)
            if len(e.dirs[0]) == len(e.dirs[1]) and vez[p.nome] > vez[o.nome]:              # cantoneira: a curva vai com a aba da ligação, a primeira
                e, k = cc.encontro(1, 0, dela, daqui, g.raios[p.barra], outras, larguras[::-1]), 1
            saida.append((e, k, (p.t, o.t) if k == 0 else (o.t, p.t), a, b))
    return saida


def _lados(p: lm.Peca) -> dict:
    """Cada lado dos polígonos da peça: as pontas e os sentidos em que a chapa segue a partir dele."""
    r: dict = {}
    for q in p.poligonos:
        for a, b in zip(q, np.roll(q, -1, axis=0)):
            v = np.cross(p.normal, b - a)
            v = v / np.linalg.norm(v)
            r.setdefault(frozenset((tuple(np.round(a, 6)), tuple(np.round(b, 6)))), ((a, b), []))[1].append(
                v if v @ (q.mean(axis=0) - a) > 0 else -v)
    return r


def _recuada(p: lm.Peca, encontros) -> lm.Peca:
    pol = [q.copy() for q in p.poligonos]
    for e, k, t, a, b in encontros:
        for q in pol:
            for i, x in enumerate(q):
                if min(np.linalg.norm(x - a), np.linalg.norm(x - b)) < 1e-6:
                    q[i] = x + e.recuo(k, t) * e.dirs[k][0]
    return replace(p, poligonos=pol)


def _afinada(q: np.ndarray, encontros, n: np.ndarray) -> np.ndarray:
    """O prisma do polígono `q`; com a mesa do U laminado que engrossa para a alma e a borda livre em curva, quando ele é a chapa inteira (MET.33b)."""
    for e, k, t, a, b in encontros:
        s, v = e.secao(k, t), e.dirs[k][0]
        if s is None or len(q) != 4:
            continue
        inteira = np.array([a, b, b + e.larguras[k] * v, a + e.larguras[k] * v])
        if all(np.linalg.norm(inteira - x, axis=1).min() < 1e-6 for x in q):
            return _prisma(np.array([a + x * v + y * e.dirs[1 - k][0] for x, y in s]), b - a)
    return _prisma(q - n / 2, n)


def solido(g: lm.Ligacao, p: lm.Peca) -> Solido:
    """A peça com a espessura. A aba da cantoneira e a alma param no plano médio da outra chapa do perfil: aqui vão até a face de fora dela."""
    n, bordas = p.normal * p.t, lm.biseis(g).get(p.nome, [])      # a ponta inclinada acaba rente à face em que se solda
    encontros = _encontros(g, p)
    curvas = [_prisma(np.array([a + x * dx + y * dy for x, y in c]), b - a) for e, k, t, a, b in encontros if k == 0 for dx, dy, c in e.pedacos(t)]
    if any(e.dobra for e, *_ in encontros):                                                    # a chapa recua para a dobra
        return Solido(p.nome, p.grupo, [_prisma(q - n / 2, n) for q in _convexas(_recuada(p, encontros))] + curvas, p.barra)
    partes = []
    for q in _convexas(p):
        v = lm.no_bisel(q, bordas)
        partes.append(np.concatenate([q - n / 2 - v, q + n / 2 + v]) if np.any(v) else _afinada(q, encontros, n))
    meio = np.mean([q.mean(axis=0) for q in p.poligonos], axis=0)
    for o in g.pecas:
        if not p.barra or o is p or o.barra != p.barra or abs(o.normal @ p.normal) > 0.01:
            continue
        dela = _bordas(o, so_contorno=False)
        for chave, (a, b) in _bordas(p).items():
            # um corte parte a aresta da alma ou a da mesa, e elas deixam de ser iguais: vale a borda da alma no plano da mesa
            if chave in dela or (p.recortada or o.recortada) and p.nome.endswith(" alma") and max(abs((q - o.poligonos[0][0]) @ o.normal) for q in (a, b)) < 1e-6:
                fora = o.normal * (o.t / 2) * (1 if o.normal @ (a - meio) > 0 else -1)
                partes.append(_prisma(np.array([a, b, b + fora, a + fora]) - n / 2, n))
    return Solido(p.nome, p.grupo, partes + curvas, p.barra, len(curvas))


def _coroa(raio: float, t: float) -> list[np.ndarray]:
    """A parede do tubo redondo em 72 pedaços convexos."""
    v = [np.array([math.sin(k), math.cos(k)]) for k in np.linspace(0, 2 * np.pi, 73)]
    return [np.array([raio * i, raio * j, (raio - t) * j, (raio - t) * i]) for i, j in pairwise(v)]


def _tubo_redondo(g: lm.Ligacao, barra: str) -> list[np.ndarray]:
    """O tubo soldado de topo com a seção de verdade; na análise ele é um polígono. As faces dele vão no X da ligação."""
    faces = [p for p in g.pecas if p.barra == barra]
    c = np.concatenate([q for p in faces for q in p.poligonos])
    a, b = c.min(axis=0), c.max(axis=0)
    return [_prisma(np.array([(a[0], (a[1] + b[1]) / 2 + y, (a[2] + b[2]) / 2 + z) for y, z in q]), (b[0] - a[0]) * X)
            for q in _coroa(g.em_faces[barra] / 2, faces[0].t)]


def _tubo_rasgado(g: lm.Ligacao, q: lm.TuboRasgado) -> list[np.ndarray]:
    """O tubo com a seção de verdade e o rasgo na largura em que é cortado, com a folga da chapa. Na análise o redondo é um polígono e o rasgo, a chapa justa."""
    e = next(x for x in g.extremos if x.barra == q.barra)
    u, _, n = e.eixos
    dela = np.concatenate([c for p in g.pecas if p.barra == q.barra for c in p.poligonos])
    a, fim = float((dela @ u).min()), float((dela @ u).max())
    h, b, t, vao = q.ponta.largura / 2000, _largura_do_tubo(g, q) / 2000, q.ponta.tubo.parede / 1000, _largura_do_rasgo(q) / 2000
    if q.redondo:
        paredes = [Polygon(x) for x in _coroa(h, t)]
    else:
        paredes = [box(-b, h - t, b, h), box(-b, -h, b, t - h), box(-b, t - h, t - b, h - t), box(b - t, t - h, b, h - t)]
    cortadas = [x for p in paredes for lado in (box(-1, -1, -vao, 1), box(vao, -1, 1, 1)) if (x := p.intersection(lado)).area > 1e-9]
    base, meio, eixo = e.origem - float(e.origem @ u) * u, a + q.rasgo / 1000, lambda y, z: y * Y + z * n
    return [_prisma(np.array([base + x0 * u + eixo(*c) for c in p.exterior.coords[:-1]]), (x1 - x0) * u)
            for x0, x1, ps in ((a, meio, cortadas), (meio, fim, paredes)) for p in ps]


def _largura_do_tubo(g: lm.Ligacao, q: lm.TuboRasgado) -> float:
    """mm, atravessada na chapa de nó."""
    return q.ponta.largura if q.redondo else 2000 * max(float(c[:, 1].max()) + p.t / 2 for p in g.pecas if p.barra == q.barra and abs(p.normal[1]) > 0.9 for c in p.poligonos)


def _largura_do_rasgo(q: lm.TuboRasgado) -> float:
    return q.chapa.t + cn.RASGO


def solidos(g: lm.Ligacao) -> list[Solido]:
    """Peças, parafusos e o que é da base, na ordem em que se desenham."""
    s, redondos, rasgados = [], {}, {q.barra: q for q in g.tubos}
    for p in g.pecas:
        if p.barra in rasgados:
            if q := rasgados[p.barra]:                      # um corpo só, com o nome da primeira parede
                s.append(Solido(p.nome, p.grupo, _tubo_rasgado(g, q), p.barra))
                rasgados[p.barra] = None
            continue
        x = solido(g, p)
        if x.barra in redondos:                             # as faces do tubo redondo são um corpo só: a aresta entre elas é da malha
            redondos[x.barra].partes += x.partes
            continue
        s.append(x)
        if x.barra in g.em_faces:
            x.partes, redondos[x.barra] = _tubo_redondo(g, x.barra), Solido(x.nome, x.grupo, [], x.barra)
        elif x.barra in g.redondos:
            redondos[x.barra] = x
    for b in g.parafusos:
        cabeca, porca = lm.pontas_do_parafuso(g, b)
        n, d = (porca - cabeca) / np.linalg.norm(porca - cabeca), b.d / 1000
        s.append(Solido(b.nome, PARAFUSO, [_disco(cabeca - 0.65 * d * n, n, 0.866 * d, 6, 0.65 * d), _disco(porca, n, 0.866 * d, 6, 0.85 * d),
                                           _disco(porca + 0.85 * d * n, n, d / 2, 12, 0.2 * d)]))
    if g.base is not None:
        s += _da_base(g.base)
    return s


def _da_base(b) -> list[Solido]:
    en, h = b.argamassa / 1000, b.altura / 1000
    x0, x1, y0, y1 = (v / 1000 for v in b.faces(bp.ALEM_DA_PLACA))
    g0, g1, g2, g3 = (v / 1000 for v in b.faces(b.argamassa / 2))
    s = [Solido("Bloco", CONCRETO, [_caixa((x0, y0, -en - h), (x1, y1, -en))]),
         Solido("Argamassa", CONCRETO, [_caixa((g0, g2, -en), (g1, g3, 0.0))])]
    if b.chave is not None:
        c = b.chave
        t, w, h = c.t / 2000, c.largura / 2000, c.altura / 1000
        s.append(Solido(PLACA_DE_CISALHAMENTO, lm.CHAPA, [_caixa((-t, -w, -h), (t, w, 0.0))]))
        if c.cruz:                                          # a outra são duas metades, soldadas nas faces da primeira
            s += [Solido(METADE_DA_CRUZ, lm.CHAPA, [_caixa((min(k * t, k * w), -t, -h), (max(k * t, k * w), t, 0.0))]) for k in (1, -1)]
    for c in b.chumbadores:
        (lado, ta), d, topo, pe = c.arruela, c.d / 1000, b.t / 1000, -en - c.embutimento / 1000
        tipo = c.ancoragem.tipo if c.ancoragem else anc.NBR8800
        em = lambda z: np.array([c.centro[0], c.centro[1], z])  # noqa: B023
        redonda = tipo in (anc.PARABOLT, anc.QUIMICO)
        arruela = lambda z: _disco(em(z), Z, lado / 2000 * (1 if redonda else 2 ** 0.5), 24 if redonda else 4, ta / 1000)  # noqa: B023
        baixo = pe + d + c.ancoragem.pino / 2000 if tipo == anc.GANCHO else pe
        porca = topo + ta / 1000
        s.append(Solido(c.nome, PARAFUSO, [arruela(topo), _disco(em(porca), Z, 0.866 * d, 6, d), _disco(em(porca + d), Z, d / 2, 12, 0.6 * d)]))
        partes = [_disco(em(baixo), Z, d / 2, 12, topo - baixo)]           # o que fica dentro do bloco, à parte para ele o esconder
        if tipo == anc.NBR8800:
            partes += [_disco(em(pe + 0.5 * d), Z, 0.866 * d, 6, d), arruela(pe + 1.5 * d)]
        elif tipo == anc.PARABOLT:
            partes.append(_disco(em(pe), Z, 0.58 * d, 12, 1.8 * d))
        elif tipo == anc.GANCHO:
            r, para = (c.ancoragem.pino / 1000 + d) / 2, -np.array([c.centro[0], c.centro[1], 0.0])
            u = para / np.linalg.norm(para) if np.linalg.norm(para) > 1e-6 else X
            a = np.linspace(0, np.pi, 9)
            eixo = em(baixo) + r * ((1 - np.cos(a))[:, None] * u - np.sin(a)[:, None] * Z)
            eixo = np.array([*eixo, eixo[-1] + 4 * d * Z])
            partes += [_disco(p, (q - p) / np.linalg.norm(q - p), d / 2, 12, float(np.linalg.norm(q - p))) for p, q in pairwise(eixo)]
        s.append(Solido(c.nome, PARAFUSO, partes))
    return s


def _pelo_plano(v: np.ndarray, n: np.ndarray, corte: float) -> tuple[np.ndarray, np.ndarray]:
    """(o que fica atrás do plano, a seção nele) do prisma convexo `v`."""
    s = v @ n - corte
    secao = [v[i] + (v[j] - v[i]) * s[i] / (s[i] - s[j]) for i, j in combinations(range(len(v)), 2) if s[i] * s[j] < -1e-18]
    secao = np.array(secao).reshape(-1, 3)
    return np.concatenate([v[s >= -1e-9], secao]), secao


def _casca(vista: Vista, pontos: np.ndarray):
    c = MultiPoint([vista.no_papel(x) for x in pontos]).convex_hull if len(pontos) > 2 else None
    return c if c is not None and c.geom_type == "Polygon" and c.area > 1e-9 else None


def projetar(vista: Vista, lista: list[Solido]) -> Vista:
    """Enche a vista: o contorno de cada sólido, com o que os da frente escondem marcado como oculto, e a seção dos que o plano corta."""
    f, cenas = vista.fundo, []
    cortadas: dict[str, list] = {}
    for s in lista:
        pedacos, perto, longe, corta = [], math.inf, -math.inf, []
        for i, v in enumerate(s.partes):
            if vista.corte is not None:
                v, secao = _pelo_plano(v, f, vista.corte)
                if len(v) and vista.ate < math.inf:
                    v = _pelo_plano(v, -f, -(vista.corte + vista.ate))[0]
                if (q := _casca(vista, secao)) is not None:
                    corta.append(q)
            if (q := _casca(vista, v)) is not None:
                z = float((v @ f).min()), float((v @ f).max())
                pedacos.append((q, (round(z[0], 5), round(z[1], 5))))
                if i < len(s.partes) - s.concordancias:
                    perto, longe = min(perto, z[0]), max(longe, z[1])
        if corta and s.grupo not in (CONCRETO, *vista.inteiros):
            cortadas.setdefault(s.barra or s.nome, []).extend(corta)
        if pedacos:
            cenas.append((s, unary_union([q.buffer(1e-6) for q, _z in pedacos]), (round(perto, 5), round(longe, 5)), pedacos))   # no empate, a mais fina está na frente
    vista.cortadas = [_limpo(unary_union([q.buffer(1e-6) for q in v])) for v in cortadas.values()]
    na_frente = unary_union(vista.cortadas) if vista.cortadas else Polygon()
    for s, area, perto, _pedacos in cenas:
        # a chapa colada na alma fica na frente dela, mas atrás do raio de concordância, que é da mesma peça: ali cada pedaço conta com a profundidade dele
        na_alma = s.nome.startswith((lt.CHAPA_DA_ALMA, "Chapa de topo"))
        cobre = unary_union([b for o, a, z, ps in cenas if o is not s and z < perto for b in ([q for q, zq in ps if zq < perto] if na_alma else [a])] + [na_frente]).buffer(-2e-5)
        borda = _limpo(area).boundary
        for linha, oculta in ((borda.difference(cobre), False), (borda.intersection(cobre), True)):
            for q in _linhas(linha):
                if q.length > 5e-4:
                    vista.tracos.append(Traco(q, oculta, s))
    return vista


def _limpo(a):
    return a.simplify(1e-5)


def _linhas(geom) -> list[LineString]:
    if geom.is_empty:
        return []
    partes = [q for q in getattr(geom, "geoms", [geom]) if q.geom_type in ("LineString", "LinearRing")]
    if not partes:
        return []
    junto = linemerge([LineString(q.coords) for q in partes]) if len(partes) > 1 else LineString(partes[0].coords)
    return list(getattr(junto, "geoms", [junto]))


# --------------------------------------------------------------------------------------------------------------------- peças soltas
@dataclass
class Posicao:
    """Uma peça da lista: `folhas` tem uma chapa plana, ou as duas abas da cantoneira."""
    marca: str
    nome: str
    folhas: list[Folha]
    n: int = 1
    perfil: str = ""                                        # designação, quando não é chapa
    pecas: list[str] = field(default_factory=list)          # as da ligação
    kg: float | None = None                                 # de uma, quando as folhas não dizem

    @property
    def medidas(self) -> str:
        f = self.folhas[0]
        lados = sorted((f.largura, f.altura))
        if self.perfil and len(self.folhas) == 1:           # a mísula cortada de um perfil
            return f"{self.perfil}, {_mm(lados[0])} x {_mm(lados[1])}"
        return self.perfil or f"CH {_num(f.t)} x {_mm(lados[0])} x {_mm(lados[1])}"

    @property
    def na_etiqueta(self) -> str:
        """Como nas pranchas de fabricação: «Ch 300x200x16mm»."""
        f = self.folhas[0]
        lados = sorted((f.largura, f.altura), reverse=True)
        if self.perfil and len(self.folhas) == 1:
            return f"{self.nome} {_curto(self.perfil)}"
        return _curto(self.perfil) if self.perfil else f"Ch {_mm(lados[0])}x{_mm(lados[1])}x{_num(f.t)}mm"

    @property
    def peso(self) -> float:
        """kg de uma, sem descontar os furos; na cantoneira, a quina conta uma vez só."""
        if self.kg is not None:
            return self.kg
        f = self.folhas[0]
        quina = f.corre * (f.t / 1000) ** 2 if len(self.folhas) == 2 else 0.0
        return (sum(x.area * x.t / 1000 for x in self.folhas) - quina) * DENSIDADE


@dataclass
class Folha:
    """A chapa no plano dela, com o canto de baixo à esquerda na origem (m)."""
    contorno: list[tuple[float, float]]
    furos: list[tuple[float, float, float]]                 # x, y, diâmetro (m)
    t: float                                                # mm
    aco: str
    abertas: tuple[str, ...] = ()                           # lados «esq», «dir», «baixo», «cima» onde a barra continua
    titulo: str = ""
    filas: list = field(default_factory=list)               # na chapa de nó, os furos de cada barra, na ordem do eixo dela
    banzo: list = field(default_factory=list)               # e os do banzo parafusado nela
    pt: tuple[float, float] | None = None                   # na chapa de nó com tubos, o ponto de trabalho: o encontro dos eixos, que pode cair fora dela
    tubos: list = field(default_factory=list)               # e, de cada tubo, (começo no eixo, direção, comprimento soldado, largura), m
    quina: str = ""                                         # na aba de cantoneira, o lado onde está a outra aba: «esq», «dir», «baixo» ou «cima»
    metades: list = field(default_factory=list)             # no nó em que o banzo acaba, as filas das duas metades, cada uma do nó para fora
    linhas: list = field(default_factory=list)              # arestas de dentro que se veem
    cotados: list = field(default_factory=list)             # os cantos que levam cota; vazio = todos
    aberturas: list = field(default_factory=list)           # o contorno de cada uma; a de muitos lados é redonda
    eixo_da_ligacao: tuple | None = None                    # (0 ou 1, valor): o meio da ligação, na barra que continua para os dois lados
    dobra: float = 0.0                                      # graus, na linha de `linhas` da chapa dobrada, que aqui está aberta

    def cotas_dos_tubos(self) -> list[tuple[np.ndarray, np.ndarray, np.ndarray, float]]:
        """Cotas ao longo do eixo de cada tubo, do ponto de trabalho ao começo dele e no comprimento soldado: de, até (m), o lado e o afastamento em cm
        de papel."""
        k, r = 10.0 * ESCALA_CHAPA, []
        for comeco, d, solda, larg in self.tubos:
            pt, c, d = (np.array(v, float) for v in (self.pt, comeco, d))
            lado = np.array([-d[1], d[0]]) * (1 if d[1] > 1e-6 or abs(d[1]) <= 1e-6 and d[0] > 0 else -1)
            junto, fora = 1000 * larg / 2 / k + 0.45, max(float((np.array(q) - c) @ lado) for q in self.contorno) * 1000 / k + 0.35
            longe = fora if junto < fora < junto + 1.2 else junto              # além do canto da chapa, quando ele está logo ali
            l = float(np.linalg.norm(c - pt))
            if self.metades:                                # os furos delas ficam no caminho: o número foge deles
                furos, meio = [1000 * np.array(q[:2]) / k for q in self.furos], 1000 * (pt + c) / 2 / k
                livre = lambda s: all(np.linalg.norm(meio + (s + 0.2) * lado - q) > 0.6 for q in furos)  # noqa: B023, E731
                longe = next((s for s in np.arange(longe, longe + 1.2, 0.1) if livre(s)), longe)
            if l > 1e-3:                                    # o número que não cabe vai para outra linha, longe do comprimento soldado
                r.append((pt, c, lado, longe + (0.0 if largura(_mm(l)) < 1000 * l / k - 0.3 else 0.5)))
            r.append((c, c + solda * d, lado, longe))
        return r

    def cotas_das_metades(self) -> list[tuple[np.ndarray, np.ndarray, np.ndarray, float]]:
        """Entre os furos de cada metade do banzo, por fora da borda de trás da chapa: de, até (m), o lado e o afastamento em cm de papel."""
        r = []
        for fila in self.metades:
            q = [np.array(c, float) for c in fila]
            d = (q[-1] - q[0]) / np.linalg.norm(q[-1] - q[0])
            lado = np.array([-d[1], d[0]]) * (1 if d[1] > 0 else -1)
            if any(max((np.array(c) - q[0]) @ lado for c in o) > 1e-4 for o in self.metades if o is not fila and abs((np.array(o[-1]) - o[0]) @ lado) < 1e-4):
                continue                                    # a outra fila da mesma alma de U já leva
            fora = max(float((np.array(c) - q[0]) @ lado) for c in self.contorno)
            r += [(a, b, lado, 100 * fora / ESCALA_CHAPA + 0.3) for a, b in pairwise(q)]
        return r

    @property
    def sobras(self) -> tuple[float, float, float]:
        """cm de papel, quanto o ponto de trabalho e as cotas inclinadas passam da chapa: à esquerda, embaixo e em cima."""
        if self.pt is None and not self.metades:
            return 0.0, 0.0, 0.0
        k = 10.0 * ESCALA_CHAPA
        q = [1000 * p / k + (longe + 0.2) * lado for a, b, lado, longe in (*self.cotas_dos_tubos(), *self.cotas_das_metades()) for p in (a, b)]
        if self.pt is not None:
            q.append((1000 * self.pt[0] / k - 0.9, 1000 * self.pt[1] / k))
        return max(0.0, -min(v[0] for v in q)), max(0.0, -min(v[1] for v in q)), max(0.0, max(v[1] for v in q) - 1000 * self.altura / k)

    @property
    def dos_furos_do_banzo(self) -> tuple[float, float]:
        """cm de papel, o que as cotas deles ocupam à esquerda e em cima, na chapa em que as barras são tubos."""
        return (0.75, 0.9) if self.tubos and (self.banzo or self.metades) else (0.0, 0.9) if self.metades else (0.0, 0.0)

    @property
    def largura(self) -> float:
        return max(x for x, _ in self.contorno)

    @property
    def altura(self) -> float:
        return max(y for _, y in self.contorno)

    @property
    def aba(self) -> float:
        """Da quina à ponta, na aba de cantoneira."""
        return self.largura if self.quina in ("esq", "dir") else self.altura

    @property
    def corre(self) -> float:
        """O comprimento da cantoneira."""
        return self.altura if self.quina in ("esq", "dir") else self.largura

    @property
    def area(self) -> float:
        return Polygon(self.contorno, self.aberturas).area

    @property
    def do_canto(self) -> bool:
        """A chapa de nó soldada no canto da treliça, sem furos e com o recorte da chapa de topo: tem cantos perto uns dos outros."""
        return not self.furos and not self.linhas and not self.abertas and len(self.contorno) > 5 and Polygon(self.contorno).convex_hull.area > 1.001 * self.area

    @property
    def assinatura(self) -> tuple:
        """Igual para as peças iguais, também quando uma é a outra virada. A aba só é igual com a quina do mesmo lado dos furos."""
        L, H = self.largura, self.altura
        r = lambda v: round(1e4 * v)
        formas = []
        for sx in (0, 1):
            for sy in (0, 1):
                v = lambda x, y: (r(L - x if sx else x), r(H - y if sy else y))  # noqa: B023
                quina = {"esq": "dir", "dir": "esq"}.get(self.quina, self.quina) if sx else self.quina
                quina = {"baixo": "cima", "cima": "baixo"}.get(quina, quina) if sy else quina
                dentro = tuple(sorted(v(*q) for c in (*self.linhas, *self.aberturas) for q in c))
                formas.append((quina, tuple(sorted(v(*q) for q in self.contorno)), tuple(sorted((*v(x, y), r(d)) for x, y, d in self.furos)), dentro))
        return min(formas), round(self.t, 2), self.aco, round(self.dobra, 1)

    @property
    def cortes(self) -> list[tuple[tuple[float, float, float, float], bool]]:
        """(caixa, se é redonda) de cada abertura. Na redonda, a do círculo com a área do polígono."""
        r = []
        for c in self.aberturas:
            q, redonda = Polygon(c), len(c) > 8
            (x, y), raio = q.centroid.coords[0], math.sqrt(q.area / math.pi)
            r.append(((x - raio, y - raio, x + raio, y + raio) if redonda else q.bounds, redonda))
        return r


INCLINADA = math.sin(math.radians(16.0))                    # da mesa do perfil de altura variável com o eixo dele (`ligacao_tipos.CONE_MAXIMO`)


def _o_banzo_acaba(g: lm.Ligacao) -> bool:
    """Se o banzo de peças duplas acaba na chapa de nó: só uma ponta dele é presa."""
    presas = [e for e in g.extremos if e.preso]
    return g.encontro is None and _tem_chapa_de_no(g) and len(presas) == 1 and any(g.peca(k).barra == presas[0].barra for b in g.parafusos for k in b.pecas)


def _pela_bissetriz(g: lm.Ligacao) -> tuple[np.ndarray, np.ndarray, set[str]]:
    """No nó em que o banzo acaba, os eixos da folha da chapa, no esquadro da bissetriz das duas metades, com a borda de trás à esquerda; e o nome delas."""
    presa = next(e for e in g.extremos if e.preso)
    outra = max((e for e in g.extremos if not e.preso), key=lambda e: float(e.eixos[0] @ Z))
    v = outra.eixos[0] - presa.eixos[0]
    v = v / np.linalg.norm(v)
    return np.array([v[2], 0.0, -v[0]]), v, {presa.barra, outra.barra}


def folha(g: lm.Ligacao, p: lm.Peca) -> Folha:
    """A peça plana posta de pé: o eixo Z para cima, ou o eixo da barra quando ela é inclinada. A aba da cantoneira de ligação é vista por fora."""
    n, eixos = p.normal, [e for e in g.extremos if e.barra == p.barra and abs(e.eixos[0] @ p.normal) < INCLINADA]
    u = np.cross(Z, n) if abs(n @ Z) < 0.99 else X
    if p.nome.endswith(cv.PONTA):                           # a chapa de ponta da barra redonda corre com ela
        u = next(e for e in g.extremos if e.barra == p.nome.removesuffix(f" {cv.PONTA}")).eixos[0]
    if eixos and abs(eixos[0].eixos[0] @ Z) < 0.99:
        u = eixos[0].eixos[0]
    u = u - (u @ n) * n                                     # a chapa quase deitada não tem o X no plano dela
    u = u / np.linalg.norm(u)
    u = -u if (u if abs(u[0]) > 0.01 else u[1:]).flat[0] < 0 else u
    v = np.cross(n, u)
    v = -v if (v[2] if abs(v[2]) > 0.01 else v[1]) < 0 else v
    metades = set()
    if (p.nome == lt.CHAPA_DE_NO or eixos and eixos[0].preso) and _o_banzo_acaba(g):
        u, v, metades = _pela_bissetriz(g)
        if p.nome != lt.CHAPA_DE_NO:                        # deitada, como a da outra metade
            u, v = eixos[0].eixos[0], math.copysign(1.0, v @ Z) * np.cross(n, eixos[0].eixos[0])
    dobra, outra = _quina(g, p)
    if outra is not None and p.grupo == lm.CHAPA and abs(n @ Z) > 0.99 and abs(outra.normal[0]) > 0.9:                     # a aba deitada do assento e da trava: a cantoneira corre na largura, como na outra
        u, v = Y, X
    if outra is not None and p.grupo == lm.CHAPA:
        fora = n if n @ (dobra - np.mean([q.mean(axis=0) for q in outra.poligonos], axis=0)) > 0 else -n
        u = np.cross(v, fora)
    plana = p.nome == f"{p.barra} alma" and p.barra in ll.barras(g)                  # o raio fica na frente da alma e, na ponta inclinada, passaria dela
    s = solido(replace(g, raios={}) if plana else g, p)
    forma = _limpo(unary_union([MultiPoint([(u @ x, v @ x) for x in q]).convex_hull.buffer(1e-6) for q in s.partes]))
    furos = [(float(u @ c), float(v @ c), d) for c, d, _ in lm.furos(g, p)]
    aberturas = [_sem_colineares(c.coords[:-1]) for c in forma.interiors]                           # também a que passa de uma metade da mesa à outra
    x0, y0, x1, y1 = forma.bounds
    cantos = [c for c, _ in _recortes(forma.exterior.coords[:-1], forma.bounds)] if p.recortada or p.grupo == lm.PERFIL else []
    redondos = _redondos(forma.exterior.coords[:-1]) if p.recortada else []
    alcance = list(cantos)
    for (cx, cy), raio, _ in redondos:
        alcance += [(min(max(cx + k * raio, x0), x1), min(max(cy + k * raio, y0), y1)) for k in (-1, 1)]
    abertas = set()
    for e in eixos:
        k, m = float(u @ e.eixos[0]), float(v @ e.eixos[0])
        ate = max(float((x - e.origem) @ e.eixos[0]) for q in s.partes for x in q)          # até o plano do corte, onde a barra continua
        for lado, vale in (("dir", k > 0.95), ("esq", k < -0.95), ("cima", m > 0.95), ("baixo", m < -0.95)):
            if vale and abs(ate) < 1e-3 + p.t / 2 * abs(e.eixos[0] @ n):
                abertas.add(lado)
    eixo_da_ligacao = None
    if len(abertas) == 2 and (aberturas or p.recortada):    # sem ponta de onde medir o corte, mede-se do meio da ligação
        eixo_da_ligacao = (0, 0.0) if "esq" in abertas else (1, 0.0)
    if abertas and (furos or aberturas or p.recortada):     # da barra basta o trecho dos furos, das aberturas
        dentro, sobra = [*furos, *(q for c in aberturas for q in c)], 0.06                          # e do recorte dela, inteiro
        xs, ys = [c[0] for c in (*dentro, *alcance)], [c[1] for c in (*dentro, *(alcance if p.recortada else ()))]
        if eixo_da_ligacao is not None:
            (ys if eixo_da_ligacao[0] else xs).append(0.0)
        x0, x1 = (min(xs) - sobra if "esq" in abertas else x0), (max(xs) + sobra if "dir" in abertas else x1)
        y0, y1 = (min(ys) - sobra if "baixo" in abertas else y0), (max(ys) + sobra if "cima" in abertas else y1)
        forma = forma.intersection(box(x0, y0, x1, y1))
        x0, y0, x1, y1 = forma.bounds
    quina = ""
    if outra is not None:
        para = dobra - (p.poligonos[0].min(axis=0) + p.poligonos[0].max(axis=0)) / 2                # do meio da aba ao meio da dobra
        quina = max((-float(u @ para), "esq"), (float(u @ para), "dir"), (-float(v @ para), "baixo"), (float(v @ para), "cima"))[1]
    filas: dict[tuple, list] = {}
    eixo = {e.barra: e.eixos for e in g.extremos}
    presas = {e.barra for e in g.extremos if e.preso} - {e.barra for e in g.extremos if not e.preso}
    for b in g.parafusos if p.nome.startswith(lt.CHAPA_DE_NO) else ():
        if p.nome not in b.pecas:
            continue
        barra, c = b.nome.rpartition("-")[0], np.asarray(b.centro, float)
        fila = 0.0 if barra in presas - metades else round(float(eixo[barra][2] @ c), 5)              # a alma do U pode ter duas
        filas.setdefault((barra, fila), []).append(p.projetar(c, np.asarray(b.eixo, float)))
    em_ordem = {k: [(float(u @ c) - x0, float(v @ c) - y0) for c in sorted(cs, key=eixo[k[0]][0].dot)] for k, cs in filas.items()}
    na_folha = lambda c: (float(u @ np.asarray(c, float)) - x0, float(v @ np.asarray(c, float)) - y0)  # noqa: E731
    pt, tubos = None, []
    for q in g.tubos if p.nome == lt.CHAPA_DE_NO else ():
        e = next(o for o in g.extremos if o.barra == q.barra)
        pt = na_folha(e.aplicacao)
        comeco = na_folha([q.ponta.inicio[0] / 1000, 0.0, q.ponta.inicio[1] / 1000])
        tubos.append((comeco, (float(u @ e.eixos[0]), float(v @ e.eixos[0])), q.ponta.comprimento / 1000, q.ponta.largura / 1000))
    return Folha([(round(x - x0, 7), round(y - y0, 7)) for x, y in list(forma.exterior.coords)[:-1]], [(x - x0, y - y0, d) for x, y, d in furos], 1000 * p.t,
                 p.aco.nome, tuple(sorted(abertas)), filas=[q for k, q in em_ordem.items() if k[0] not in presas | metades],
                 banzo=[q for k, v in em_ordem.items() if k[0] in presas - metades for q in v], metades=[q for k, q in em_ordem.items() if k[0] in metades], pt=pt, tubos=tubos, quina=quina,
                 aberturas=[[(x - x0, y - y0) for x, y in c] for c in aberturas],
                 cotados=[(x - x0, y - y0) for x, y in (*(q for q in forma.exterior.coords[:-1] if not _no_redondo(q, redondos)), *(o for o, *_ in redondos))] if redondos else
                 [(x - x0, y - y0) for x, y in (*cantos, *box(x0, y0, x1, y1).exterior.coords[:-1])] if p.recortada and len(forma.exterior.coords) > 13 else [],
                 eixo_da_ligacao=eixo_da_ligacao and (eixo_da_ligacao[0], -(y0 if eixo_da_ligacao[0] else x0)))


def _sem_colineares(pontos) -> list[tuple[float, float]]:
    pontos = list(pontos)
    return [b for a, b, c in zip(pontos[-1:] + pontos, pontos, pontos[1:] + pontos[:1])
            if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-9]


def _desdobrada(partes: list[lm.Peca]) -> Folha:
    """O enrijecedor de dois trechos numa chapa só, aberta no plano dela: a altura é a soma deles, medidos na alma, no plano médio."""
    contornos, y0, dobras = [], 0.0, []
    a, b = (np.concatenate(p.poligonos) for p in partes)
    junta = [x for x in a if np.linalg.norm(b - x, axis=1).min() < 1e-6]                            # a aresta em que ele dobra
    sai = junta[1] - junta[0]
    larg = float(np.linalg.norm(sai))
    sai = sai / larg
    for k, q in enumerate((a, b)):
        corre = np.cross(partes[k].normal, sai)
        corre = corre if (corre @ (q.mean(axis=0) - junta[0]) > 0) == (k == 1) else -corre
        plano = np.column_stack([(q - junta[0]) @ sai, (q - junta[0]) @ corre])
        contornos.append(Polygon(plano))
        dobras.append(corre)
    forma = _limpo(unary_union([c.buffer(1e-6) for c in contornos]))
    x0, y0, *_ = forma.bounds
    rel = lambda cs: [(round(x - x0, 5), round(y - y0, 5)) for x, y in cs]  # noqa: E731
    return Folha(rel(list(forma.exterior.coords)[:-1]), [], 1000 * partes[0].t, partes[0].aco.nome, linhas=[rel([(0.0, 0.0), (larg, 0.0)])],
                 dobra=math.degrees(math.acos(min(1.0, float(dobras[0] @ dobras[1])))))


def _redondos(contorno) -> list[tuple[tuple[float, float], float, list[tuple[float, float]]]]:
    """(centro, raio, pontos) de cada corte redondo que passa da borda. O canto arredondado de um recorte acaba na horizontal e na vertical, e não é um deles."""
    contorno, n, seguidos = [tuple(q) for q in contorno], len(contorno), []
    for i in range(n):                                      # o centro do círculo por três pontos seguidos
        (ax, ay), (bx, by), (cx, cy) = (contorno[(i + j) % n] for j in range(3))
        d = 2 * ((bx - ax) * (cy - ay) - (by - ay) * (cx - ax))
        if abs(d) < 1e-9:
            continue
        b2, c2 = (bx - ax) ** 2 + (by - ay) ** 2, (cx - ax) ** 2 + (cy - ay) ** 2
        o = (ax + ((cy - ay) * b2 - (by - ay) * c2) / d, ay + ((bx - ax) * c2 - (cx - ax) * b2) / d)
        passo = 2 * math.asin(min(1.0, math.sqrt(b2) / 2 / math.dist(o, (ax, ay))))
        if abs(passo - math.tau / ll.FACES_DO_CIRCULO) < 0.02 and abs(math.dist((bx, by), (cx, cy)) - math.sqrt(b2)) < 2e-5:
            igual = next((s for s in seguidos if math.dist(s[0], o) < 5e-4), None)
            if igual is None:
                seguidos.append(igual := (o, []))
            igual[1].extend(q for q in ((ax, ay), (bx, by), (cx, cy)) if q not in igual[1])
    r = []
    for o, pontos in seguidos:
        if min(min(abs(x - o[0]), abs(y - o[1])) for x, y in pontos) > 1e-3 * math.dist(o, pontos[0]):
            r.append((o, math.dist(o, pontos[0]) / math.sqrt(math.tau / ll.FACES_DO_CIRCULO / math.sin(math.tau / ll.FACES_DO_CIRCULO)), pontos))
    return r


def _canto_em_arco(contorno) -> tuple[list[tuple[float, float]], tuple[tuple[float, float], float] | None]:
    """O recorte de canto arredondado da chapa de nó: o contorno com o canto vivo no lugar do arco, para as cotas, e (canto, raio)."""
    c = [tuple(q) for q in contorno]
    if Polygon(c).exterior.is_ccw:
        c = c[::-1]
    n = len(c)
    entra = [(c[i][0] - c[i - 1][0]) * (c[(i + 1) % n][1] - c[i][1]) - (c[i][1] - c[i - 1][1]) * (c[(i + 1) % n][0] - c[i][0]) > 1e-9 for i in range(n)]
    if sum(entra) < 3:
        return list(contorno), None
    k = next(i for i in range(n) if entra[i] and not entra[i - 1])
    c, arco = c[k:] + c[:k], sum(entra)
    (ax, ay), (bx, by), antes = c[0], c[arco - 1], c[-1]
    canto = (ax, by) if abs(antes[0] - ax) < abs(antes[1] - ay) else (bx, ay)
    return [canto, *c[arco:]], (canto, abs(ax - bx))


def _no_redondo(q, redondos) -> bool:
    return any(math.dist(q, o) < 1.02 * raio + 1e-4 for o, raio, _ in redondos)


def _recortes(contorno, caixa) -> list[tuple[tuple[float, float], float]]:
    """(canto, raio) de cada canto de dentro do contorno, o que não está em nenhum lado da caixa dele. No arredondado, o canto é o encontro dos lados."""
    x0, y0, x1, y1 = caixa
    redondos = _redondos(contorno)
    contorno = [q for q in contorno if not _no_redondo(q, redondos)]
    n = len(contorno)
    lado = [math.atan2(contorno[(i + 1) % n][1] - contorno[i][1], contorno[(i + 1) % n][0] - contorno[i][0]) for i in range(n)]
    vira = [math.remainder(lado[i] - lado[i - 1], math.tau) for i in range(n)]
    suave = [abs(v) <= math.radians(45) for v in vira]
    segue = lambda i, j: suave[j] and vira[i] * vira[j] > 0  # noqa: E731
    contorno = [q for i, q in enumerate(contorno) if not suave[i] or segue(i, i - 1) or segue(i, (i + 1) % n)]  # vira pouco e sozinho: a quebra de uma ponta inclinada, não um arco
    dentro = [x0 + 1e-3 < x < x1 - 1e-3 and y0 + 1e-3 < y < y1 - 1e-3 for x, y in contorno]          # a espessura da mesa inclinada passa do corte menos que isto
    if all(dentro) or not any(dentro):
        return []
    k = dentro.index(False)                                 # a partir de um ponto da caixa, para não partir um arco
    r, trecho = [], []
    for q, sim in [*zip(contorno[k:], dentro[k:]), *zip(contorno[:k], dentro[:k]), (None, False)]:
        if sim:
            trecho.append(q)
        elif trecho:
            (xa, ya), (xb, yb), meio = trecho[0], trecho[-1], trecho[len(trecho) // 2]
            if len(trecho) > 1 and min(abs(xa - xb), abs(ya - yb)) < 1e-4:                          # um dente no meio do lado
                r += [((xa, ya), 0.0), ((xb, yb), 0.0), *([(meio, 0.0)] if len(trecho) > 2 else [])]
                trecho = []
                continue
            r.append((min(((xb, ya), (xa, yb)), key=lambda c: math.dist(c, meio)), abs(xb - xa)))  # noqa: B023
            trecho = []
    return r


def _quina(g: lm.Ligacao, p: lm.Peca) -> tuple[np.ndarray | None, lm.Peca | None]:
    """(meio da dobra, a outra aba) quando a peça é aba de cantoneira: as duas têm a mesma borda no contorno. O U tem três peças e não entra."""
    minhas = _bordas(p)
    if len({_sem_lado(o.nome) for o in g.pecas if p.barra and o.barra == p.barra} - {_sem_lado(p.nome)}) > 1:
        return None, None
    for o in g.pecas:
        if p.barra and o is not p and o.barra == p.barra and abs(o.normal @ p.normal) < 0.01:
            for chave in minhas.keys() & _bordas(o).keys():
                return np.mean(minhas[chave], axis=0), o
    return None, None


def _mao(abas: list[Folha]) -> tuple:
    """O que distingue uma cantoneira da outra. Virada de ponta-cabeça ela troca as abas de lugar e continua a mesma; espelhada, é a peça oposta."""
    r, deitada = lambda v: round(1e4 * v), abas[0].quina in ("baixo", "cima")
    L, H = ([a.altura for a in abas], abas[0].largura) if deitada else ([a.largura for a in abas], abas[0].altura)          # as abas e o comprimento
    da_quina = []                                           # (até a quina, ao longo dela), com a chapa aberta: a segunda aba continua a primeira
    for k, a in enumerate(abas):
        longe = a.quina in ("dir", "cima")                  # a quina do lado em que a medida acaba
        gira = a.quina != (("baixo", "cima") if deitada else ("dir", "esq"))[k]
        da_quina.append([(L[k] - u if longe else u, H - v if gira else v, d) for x, y, d in a.furos for u, v in (((y, x) if deitada else (x, y)),)])
    forma = lambda vira, ordem: tuple((r(L[k]), tuple(sorted((r(x), r(H - y if vira else y), r(d)) for x, y, d in da_quina[k]))) for k in ordem)  # noqa: E731
    return min(forma(False, (0, 1)), forma(True, (1, 0))), r(H), abas[0].t, abas[0].aco


def posicoes(g: lm.Ligacao) -> list[Posicao]:
    """As chapas, com as iguais numa posição só, e no fim as pontas furadas das barras."""
    r: dict[tuple, Posicao] = {}
    vistas = set()
    for p in g.pecas:
        if p.grupo != lm.CHAPA or p.nome in vistas:
            continue
        abas = [o for o in g.pecas if p.barra and o.barra == p.barra] or [p]
        vistas |= {o.nome for o in abas}
        if len(abas) == 2 and all(o.nome in po.partes_da_misula(g, p.barra) for o in abas):
            f = _misula_de_lado(g, abas)
            cantos = np.concatenate([q for o in abas for q in o.poligonos])                    # um T é igual ao seu espelho: bastam as distâncias
            chave = tuple(sorted(round(1000 * math.dist(a, b) + 0.0137) for a, b in combinations(cantos, 2)))
            q = r.setdefault((_sem_lado(p.barra), p.aco.nome, chave), Posicao("", po.MISULA, [f], n=0, perfil=_sem_lado(p.barra).removeprefix(f"{po.MISULA} "), kg=sum(_area(o) * o.t for o in abas) * DENSIDADE))
            q.n += 1
            q.pecas += [o.nome for o in abas]
            continue
        livre = p.nome.startswith(ll.NOME)
        folhas = [_desdobrada(abas)] if livre and len(abas) == 2 else [folha(g, o) for o in abas]
        perfil, nome = "", "Enrijecedor" if livre else cv.PONTA.capitalize() if p.nome.endswith(cv.PONTA) else _sem_lado(p.nome)
        if len(folhas) == 2:
            t = abas[0].t
            nome = "Cantoneira"
            perfil = f"L {_mm(folhas[0].aba)} x {_mm(folhas[1].aba)} x {_mm(t)} x {_mm(folhas[0].corre)}"
            for f, o in zip(folhas, abas):
                f.titulo = _sem_lado(o.nome)
            folhas.sort(key=lambda f: f.quina != "dir")     # vistas por fora, lado a lado, com a quina no meio
        chave = (nome, (_mao(folhas), *sorted(round(1e4 * f.aba) for f in folhas)) if len(folhas) == 2 else folhas[0].assinatura)
        if chave in r:
            r[chave].n += 1
        else:
            r[chave] = Posicao("", nome, folhas, perfil=perfil)
        r[chave].pecas += [o.nome for o in abas]
    if g.base is not None and g.base.chave is not None:
        c = g.base.chave
        L, H = c.largura / 1000, c.altura / 1000
        r["chave"] = Posicao("", PLACA_DE_CISALHAMENTO, [Folha([(0, 0), (L, 0), (L, H), (0, H)], [], c.t, g.peca(g.base.placa).aco.nome)],
                             pecas=[PLACA_DE_CISALHAMENTO])
        if c.cruz:
            L = (c.largura - c.t) / 2000
            r["cruz"] = Posicao("", METADE_DA_CRUZ, [Folha([(0, 0), (L, 0), (L, H), (0, H)], [], c.t, g.peca(g.base.placa).aco.nome)], n=2, pecas=[METADE_DA_CRUZ])
    lista = list(r.values())
    for k, q in enumerate(lista, 1):
        q.marca = f"P{k}"
    return lista


def _misula_de_lado(g: lm.Ligacao, abas: list[lm.Peca]) -> Folha:
    """A mísula cortada de um perfil é um T só: a alma de frente, com a mesa de perfil embaixo dela."""
    mesa, alma = sorted(abas, key=lambda o: abs(o.normal[1]))
    formas = [_limpo(unary_union([MultiPoint([(x[0], x[2]) for x in q]).convex_hull.buffer(1e-6) for q in solido(g, o).partes])) for o in (mesa, alma)]
    forma = _limpo(unary_union([x.buffer(2e-5) for x in formas]))
    x0, y0, *_ = forma.bounds
    dentro = [q for q in _linhas(formas[0].exterior.intersection(formas[1].buffer(-2e-4)))]
    rel = lambda cs: [(round(x - x0, 5), round(y - y0, 5)) for x, y in cs]  # noqa: E731
    na_viga = rel([(x[0], x[2]) for x in alma.poligonos[0][:2]])                            # a borda que encosta na barra; o que quase cai na ponta da caixa sai
    L, H = forma.bounds[2] - x0, forma.bounds[3] - y0
    perto = lambda v, fim: 0.0 if v < 0.005 else fim if v > fim - 0.005 else v  # noqa: E731
    return Folha(rel(list(forma.exterior.coords)[:-1]), [], 1000 * alma.t, alma.aco.nome, linhas=[rel(q.coords) for q in dentro],
                 cotados=[(0.0, 0.0), *((perto(x, L), perto(y, H)) for x, y in na_viga), (L, H)])


def pontas_furadas(g: lm.Ligacao) -> list[tuple[str, Folha]]:
    """As abas, mesas e almas das barras que levam furos ou cortes, as iguais uma vez só."""
    r: dict[tuple, tuple[list[str], list[str], Folha]] = {}
    for p in g.pecas:
        if p.grupo == lm.PERFIL and (p.aberturas or p.recortada or lm.furos(g, p)):
            f = folha(g, p)
            barras, partes, _ = r.setdefault((_sem_lado(_parte(p)), f.assinatura), ([], [], f))
            for lista, nome in ((barras, p.barra), (partes, _parte(p))):
                if nome not in lista:
                    lista.append(nome)
    for barras, _, _ in r.values():                         # a mesma dos dois lados leva só o nome da barra
        barras[:] = [b for b in barras if (de_ca := _sem_outro_lado(b).removesuffix(cv.METADE)) == b or de_ca not in barras]
    curtos = [f"{parte} ({_e(_sem_parenteses(barras))})" for (parte, _), (barras, _, _) in r.items()]
    # duas furações na mesma família da mesma barra (mesa de cima e de baixo): o nome diz qual é qual
    return [(curto if curtos.count(curto) == 1 else f"{_e(partes)} ({_e(_sem_parenteses(barras))})", f) for curto, (barras, partes, f) in zip(curtos, r.values())]


def _e(nomes: list[str]) -> str:
    return " e ".join([", ".join(nomes[:-1]), nomes[-1]] if len(nomes) > 1 else nomes)


def _sem_parenteses(barras: list[str]) -> list[str]:
    return [b.replace(lt.OUTRO, ", outro lado") for b in barras]


def _parte(p: lm.Peca) -> str:
    """«mesa superior», «alma», «aba na chapa, esq.»: o nome da peça sem o da barra, que é o usuário que escreve."""
    return p.nome.removeprefix(p.barra).strip(" ,") if p.barra else p.nome


def _sem_outro_lado(barra: str) -> str:
    return barra.removesuffix(" (outro lado)")


def _familia(p: lm.Peca) -> str:
    """As peças que se repetem na ligação têm a mesma família: enrijecedores, mesas de uma barra, chapas dos dois lados."""
    if p.grupo == lm.CHAPA:
        return _sem_lado(p.nome).split(" , trecho")[0].split(", trecho")[0]
    return f"{_sem_outro_lado(p.barra)} {_sem_lado(_parte(p))}" if p.barra else _sem_lado(p.nome)


DE_MONTAGEM = "Chapa de montagem"
_LADOS = re.compile(r",? *\b(superior(es)?|inferior(es)?|esquerd[oa]|direit[oa]|esq\.|dir\.|em cima|embaixo)|, par \d$|(?<=Chapa), (frente|trás)$|(?<=em cima), (frente|trás)$|(?<=embaixo), (frente|trás)$|\(outro lado\) ?|^Outro lado: ?", re.IGNORECASE)


def _sem_lado(nome: str) -> str:
    if nome.startswith(DE_MONTAGEM):                        # «Chapa de montagem, direita, 1»
        return DE_MONTAGEM
    return re.sub(r"\s+", " ", _LADOS.sub("", nome)).strip(" ,")


# --------------------------------------------------------------------------------------------------------------------- soldas e lista
@dataclass(frozen=True)
class Cordao:
    """Uma chamada de solda: o filete igual em todas as bordas `de` da mesma família."""
    de: str
    na: str
    perna: float                                            # mm
    dois_lados: bool
    bordas: int                                             # quantas bordas soldadas ela representa
    ponto: tuple[float, float, float]                       # meio de um dos cordões
    peca: str                                               # e a peça dele
    em_volta: bool = False                                  # o mesmo filete em todo o contorno da peça deitada ou da barra
    pontos: tuple = ()                                      # onde a seta pode chegar; nada = `ponto`
    trechos: int = 1                                        # na aba deitada, quantas bordas dela o cordão percorre
    comprimento: float = 0.0                                # mm, para escrever; 0 = a borda toda
    topo: bool = False                                      # a de penetração total, feita na obra com chapa de espera

    @property
    def nota(self) -> str:
        """O que vai na cauda do símbolo."""
        if self.topo:
            return "PEN. TOTAL"
        return " ".join(x for x in ("TIP." if self.bordas > 1 else "", f"{self.trechos} LADOS" if self.trechos > 1 else "") if x)


def _de_aba(g: lm.Ligacao, s: lm.Solda) -> bool:
    """Na borda da aba de uma cantoneira? As chapas deitadas de outras ligações têm o símbolo delas."""
    return g.peca(s.de).barra.startswith("Cantoneira") and lm.de_borda(g, s)


def _em_volta(g: lm.Ligacao, fora: set[str]) -> list[list[lm.Solda]]:
    """Os filetes iguais que se emendam em volta de uma barra, menos os das barras `fora`: cada ponta de um é a ponta de outro (o tubo soldado de topo)."""
    grupos: dict[tuple, list[lm.Solda]] = {}
    for s in g.soldas:
        if (barra := g.peca(s.de).barra) and barra not in fora:
            grupos.setdefault((barra, s.na), []).append(s)
    pontas = lambda v: Counter(tuple(np.round(x, 5)) for s in v for x in (s.a, s.b))  # noqa: E731
    return [v for v in grupos.values() if len(v) > 2 and len({round(s.perna, 1) for s in v}) == 1 and set(pontas(v).values()) == {2}]


def cordoes(g: lm.Ligacao) -> list[Cordao]:
    grupos: dict[tuple, dict[tuple, list]] = {}
    tubos = {q.barra for q in g.tubos}
    voltas = _em_volta(g, tubos)
    na_volta = {id(s) for v in voltas for s in v}
    for s in (s for s in g.soldas if g.peca(s.de).barra not in tubos and id(s) not in na_volta):
        perna = round(s.perna, 1)
        meio = tuple(np.round((np.asarray(s.a, float) + np.asarray(s.b, float)) / 2, 5))
        # as metades de uma borda (por dentro, à esquerda e à direita da alma) são da mesma borda; as duas abas da cantoneira soldam-se em peças diferentes
        onde = _familia(g.peca(s.na)) if _de_aba(g, s) or s.de.startswith(lt.CHAPA_DA_ALMA) and lm.de_borda(g, s) else ""
        de = _familia(g.peca(s.de))
        if onde:                                            # a da esquerda e a da direita são iguais
            de = de.replace(" esq.", "").replace(" dir.", "")
        grupos.setdefault((de, perna, onde), {}).setdefault((s.de, s.na), []).append((meio, np.asarray(s.lado, float)))
    r = []
    for (de, perna, onde), bordas in grupos.items():
        (peca, na), lista = next(iter(bordas.items()))
        if not onde and lm.de_borda(g, next(s for s in g.soldas if (s.de, s.na) == (peca, na))):  # cada borda da chapa deitada tem o cordão dela, do lado de quem olha
            n, retas = sum(map(len, bordas.values())), [s for s in g.soldas if (s.de, s.na) == (peca, na)]
            pontas = [tuple(np.round(x, 5)) for s in retas for x in (s.a, s.b)]
            volta = len(retas) > 2 and all(pontas.count(x) == 2 for x in pontas)
            alto = max(retas, key=lambda s: (s.a + s.b)[2] - 1e-3 * (s.a + s.b)[1])
            r.append(Cordao(de, _familia(g.peca(na)), perna, False, len(bordas) if volta else n, tuple((alto.a + alto.b) / 2), peca, volta,
                            tuple(tuple(alto.a + k * (alto.b - alto.a)) for k in (0.5, 0.2, 0.8, 0.35, 0.65))))
            continue
        dois = not onde and all(any(a @ b < -0.5 for (_, a), (_, b) in combinations(v, 2)) for v in bordas.values())
        r.append(Cordao(de, _familia(g.peca(na)), perna, dois, len(bordas), max(lista, key=lambda q: q[0][2] - 1e-3 * q[0][1])[0], peca, trechos=len(lista) if onde else 1))
    for v in voltas:
        s = max(v, key=lambda s: float(s.a[2] + s.b[2] - 1e-3 * (s.a[1] + s.b[1])))
        meio = tuple(np.round((np.asarray(s.a, float) + np.asarray(s.b, float)) / 2, 5))
        r.append(Cordao(_sem_outro_lado(g.peca(s.de).barra), _familia(g.peca(s.na)), round(s.perna, 1), False, 1, meio, s.de, em_volta=True))
    for q in g.tubos:                                       # um símbolo por tubo: em cima e embaixo dele, nos dois lados da chapa
        s = max((s for s in g.soldas if g.peca(s.de).barra == q.barra), key=lambda s: float(s.a[2] + s.b[2] - 1e-3 * s.a[1]))
        meio = tuple(np.round((np.asarray(s.a, float) + np.asarray(s.b, float)) / 2, 5))
        r.append(Cordao(q.barra, q.na, round(s.garganta * 2 ** 0.5, 1), True, 2, meio, s.de, comprimento=q.ponta.comprimento))
    if _topo_na_obra(g):
        paredes = {p.barra: p for p in g.pecas if p.barra and p.normal[0] > 0.9}                                # a da frente do desenho, de cada tubo
        cantos = {b: np.concatenate(p.poligonos) for b, p in paredes.items()}
        z = float(np.mean([min(c[:, 2], key=abs) for c in cantos.values()]))                                  # o meio da abertura
        barra, parede = next(iter(paredes.items()))
        meio = cantos[barra].mean(axis=0)
        r.append(Cordao(barra, "", 0.0, False, 1, (float(meio[0]), float(meio[1]), z), parede.nome, em_volta=True, topo=True))
    return r


@dataclass
class Linha:
    """Uma linha da lista de materiais."""
    marca: str
    n: int
    descricao: str
    aco: str
    peso: float | None = None                               # kg, de todas
    furos: str = ""                                         # de cada uma


def aperto(g: lm.Ligacao, b: lm.Parafuso) -> float:
    """mm, da cabeça à porca."""
    c, p = lm.pontas_do_parafuso(g, b)
    return 1000 * float(np.linalg.norm(p - c))


def lista_de_materiais(g: lm.Ligacao) -> list[Linha]:
    r = [Linha(q.marca, q.n, f"{q.nome} {q.medidas}", q.folhas[0].aco, q.n * q.peso, _furos_iguais(q.folhas)) for q in posicoes(g)]
    grupos: dict[tuple, int] = {}
    for b in g.parafusos:
        k = (b.d, b.classe, comprimento_do_parafuso(aperto(g, b), b.d), b.atrito > 0)
        grupos[k] = grupos.get(k, 0) + 1
    for (d, classe, l, atrito), n in grupos.items():
        r.append(Linha("", n, f"Parafuso ø {bitola(d)} x {l}, porca e arruela" + (", protendido" if atrito else ""), lig.classe(classe).nome))
    for t in g.tirantes:
        r.append(Linha("", 1, f"Barra redonda {t.barra}, ø {bitola(t.d)}" + (", com rosca e esticador" if t.esticador else ""), t.aco.nome))
    if g.base is not None and g.base.chumbadores:
        c = g.base.chumbadores[0]
        tipo = anc.CURTO[c.ancoragem.tipo] if c.ancoragem else "com porca e arruela embutidas"
        aco = c.ancoragem.aco.nome if c.ancoragem else "ASTM A36"
        r.append(Linha("", len(g.base.chumbadores), f"Chumbador {tipo} ø {bitola(c.d)}, embutimento {_num(c.embutimento)} mm", aco))
        lado, t = c.arruela
        redonda = c.ancoragem is not None and c.ancoragem.tipo in (anc.PARABOLT, anc.QUIMICO)
        medidas = f"ø {_num(lado)} x {_num(t)} mm" if redonda else f"especial CH {_num(t)} x {_num(lado)} x {_num(lado)}"
        r.append(Linha("", len(g.base.chumbadores), f"Arruela {medidas}, sobre a placa" + (", soldada nela" if g.base.cortante == bp.ARRUELAS else ""), "-"))
    return r


# --------------------------------------------------------------------------------------------------------------------- desenho
class _Prancha(pd._Det):
    """O papel com as peças que se repetem: linhas ocultas, chamadas e cotas em cadeia."""

    def oculta(self, pontos) -> None:
        for a, b in pairwise(pontos):
            comp, t = math.dist(a, b), 0.0
            while t < comp - 1e-9:
                f = min(t + 0.15, comp)
                self.linha(vd.N_TEXTOS_ARMACAO, *((a[0] + (b[0] - a[0]) * k / comp, a[1] + (b[1] - a[1]) * k / comp) for k in (t, f)))
                t += 0.25

    def eixo(self, a, b) -> None:
        """Traço e ponto."""
        comp, t = math.dist(a, b), 0.0
        while t < comp - 1e-9:
            for i, l in ((0.0, 0.5), (0.6, 0.05)):
                if t + i < comp:
                    f = min(t + i + l, comp)
                    self.linha(vd.N_TEXTOS_ARMACAO, *((a[0] + (b[0] - a[0]) * k / comp, a[1] + (b[1] - a[1]) * k / comp) for k in (t + i, f)))
            t += 0.75

    def cheia(self, pontos, cor: str = "") -> None:
        self._add(vd.N_TEXTOS, anotacao=DesenhoPlanta(tipo="Hachura", pontos=[self.pt(q) for q in pontos], cor=cor, padrao_hachura="Sólida", opacidade=1.0))

    def ao_centro(self, texto: str, c, h: float = pd.T, nivel=vd.N_TEXTOS, graus: float = 0.0) -> None:
        meia, g = largura(texto, h) / 2, math.radians(graus)
        self.texto(nivel, texto, (c[0] - meia * math.cos(g), c[1] - meia * math.sin(g)), h, graus)

    def seta(self, de, em) -> None:
        """Linha com a ponta cheia em `em`."""
        self.linha(vd.N_TEXTOS, de, em)
        c = math.dist(de, em)
        u = ((de[0] - em[0]) / c, (de[1] - em[1]) / c)
        self.cheia([em, (em[0] + 0.2 * u[0] - 0.045 * u[1], em[1] + 0.2 * u[1] + 0.045 * u[0]),
                    (em[0] + 0.2 * u[0] + 0.045 * u[1], em[1] + 0.2 * u[1] - 0.045 * u[0])])

    def cadeia(self, valores, fixo: float, lado, afastamento: float, k: float, sai: bool = True) -> int:
        """Cotas seguidas entre `valores` (cm de papel, no eixo da cadeia), com o objeto em `fixo`; `k` leva cm de papel a mm. O número que não cabe entre
        as chamadas sai pela ponta da cadeia ou, no meio dela, quando não `sai` e onde já há outro número, sobe uma linha.
        Devolve quantas linhas subiu."""
        v = sorted({round(x, 6) for x in valores})
        v = [a for a, b in pairwise(v) if b - a > 0.01] + v[-1:]
        deitada, filas = lado[0] == 0, {}                   # nível de texto → trechos ocupados
        partes = [(n, a, b, _mm((b - a) * k / 1000)) for n, (a, b) in enumerate(pairwise(v))]
        cabe = [largura(t) < b - a - 0.04 for _, a, b, t in partes]
        for n, a, b, texto in sorted(partes, key=lambda q: not cabe[q[0]]):                 # primeiro os que cabem, que não saem do lugar
            p, q = ((a, fixo), (b, fixo)) if deitada else ((fixo, a), (fixo, b))
            c = ec.em_tracos(p, q, lado, texto, 0.1, afastamento=afastamento, fora="a" if n == 0 else "b")
            for r, t in c.linhas:
                self.linha(ec.NIVEL_COTAS, r, t)
            onde, m, meia = c.insercao, (a + b) / 2, largura(texto, c.altura) / 2
            (tx, ty), l = onde, 2 * meia
            tomado = not cabe[n] and sai and not self.livre(*((tx, ty, tx + l, ty + c.altura) if deitada else (tx - c.altura, ty, tx, ty + l)))
            if cabe[n] or 0 < n < len(partes) - 1 or not sai or tomado:
                nivel = 0 if cabe[n] else next(i for i in range(1, 9) if all(m + meia + 0.08 < x or m - meia - 0.08 > y for x, y in filas.get(i, ())))
                filas.setdefault(nivel, []).append((m - meia, m + meia))
                fora = afastamento + 0.1 + (0.18 if tomado and nivel == 1 else 0.28 * nivel)         # na ponta, sem chegar à cadeia de fora
                onde = (m - meia, fixo + lado[1] * fora - (c.altura if lado[1] < 0 else 0.0)) if deitada else (
                    fixo + lado[0] * fora + (c.altura if lado[0] > 0 else 0.0), m - meia)
            self.texto(ec.NIVEL_COTAS, texto, onde, c.altura, c.angulo)
        return max(filas, default=0)

    def livre(self, x0: float, y0: float, x1: float, y1: float) -> bool:
        """Não há texto do desenho no retângulo (cm de papel)?"""
        for o in self.objetos:
            if o.anotacao is not None and o.anotacao.tipo == "Texto":
                a, h = o.anotacao, o.anotacao.altura_texto / 10
                c, g = np.array(a.pontos[0]) / self.m, a.angulo
                u, n = np.array([math.cos(g), math.sin(g)]), np.array([-math.sin(g), math.cos(g)])
                if Polygon([c, c + u * largura(a.texto, h), c + u * largura(a.texto, h) + n * h, c + n * h]).intersects(box(x0, y0, x1, y1)):
                    return False
        return True

    def sem_tracos(self, x0: float, y0: float, x1: float, y1: float, folga: float = 0.04) -> bool:
        """Nem texto nem linha do desenho passa no retângulo (cm de papel), com a folga em volta?"""
        area = box(x0 - folga, y0 - folga, x1 + folga, y1 + folga)
        tracos = (o.primitiva for o in self.objetos if o.primitiva is not None and o.primitiva.tipo in ("Linha", "Polilinha"))
        return self.livre(*area.bounds) and not any(LineString(np.array(t.pontos) / self.m).intersects(area) for t in tracos)


def largura(texto: str, h: float = pd.T) -> float:
    return largura_do_texto(texto, 10 * h) / 10


def _titulo(f: _Prancha, texto: str, sub: str, x: float, y: float) -> None:
    """O título da vista por baixo dela, com a escala."""
    f.texto(vd.N_TITULO, texto, (x, y), 0.3)
    f.linha(vd.N_TEXTOS, (x, y - 0.1), (x + largura(texto, 0.3), y - 0.1))
    f.texto(vd.N_TEXTOS, sub, (x, y - 0.4), pd.T)


def _sem_vazios(q: Polygon) -> list[Polygon]:
    """A área partida em pedaços sem furo, para pintar: a hachura cheia só tem o contorno de fora."""
    if not q.interiors:
        return [q]
    x, (x0, y0, x1, y1) = q.interiors[0].centroid.x, q.bounds
    lados = [q.intersection(box(a, y0, b, y1)) for a, b in ((x0, x), (x, x1))]
    return [y for l in lados for p in getattr(l, "geoms", [l]) if p.geom_type == "Polygon" for y in _sem_vazios(p)]


@dataclass
class _Quadro:
    """Uma vista posta no papel: `origem` é o papel do ponto (0, 0) dela."""
    f: _Prancha
    vista: Vista
    origem: tuple[float, float]
    escala: float = ESCALA
    ruptura: Polygon = field(default_factory=Polygon)       # onde as barras foram cortadas, que não leva traço cheio

    def em(self, q) -> tuple[float, float]:
        return self.origem[0] + 100 * q[0] / self.escala, self.origem[1] + 100 * q[1] / self.escala

    def de(self, x) -> tuple[float, float]:
        """O papel de um ponto do espaço."""
        return self.em(self.vista.no_papel(x))

    def limites(self) -> tuple[float, float, float, float]:
        b = [t.linha.bounds for t in self.vista.tracos] + [q.bounds for q in self.vista.cortadas]
        (x0, y0), (x1, y1) = self.em((min(q[0] for q in b), min(q[1] for q in b))), self.em((max(q[2] for q in b), max(q[3] for q in b)))
        return x0, y0, x1, y1

    def desenhar(self, cortes=(), esconder=(), mostrar=()) -> None:
        """`cortes`: retas (ponto, direção) onde as barras foram cortadas, que ficam sem o traço cheio; `esconder`: grupos sem linha oculta, menos as
        peças de `mostrar`."""
        feitos = Polygon()
        retas = [LineString([np.subtract(p, 9 * np.asarray(d)), np.add(p, 9 * np.asarray(d))]) for p, d in cortes]
        self.ruptura = ruptura = unary_union([x.buffer(1e-4) for x in retas]) if retas else Polygon()
        for t in sorted(self.vista.tracos, key=lambda t: t.oculta):
            if t.oculta and t.solido.grupo in esconder and t.solido.nome not in mostrar:
                continue
            linha = t.linha.difference(ruptura).difference(feitos) if t.oculta else t.linha.difference(ruptura)
            for q in _linhas(linha):
                if q.length < 1e-3 * self.escala / 100 * 10:
                    continue
                pontos = [self.em(c) for c in q.coords]
                if t.oculta:
                    self.f.oculta(pontos)
                elif len(pontos) > 2 and math.dist(pontos[0], pontos[-1]) < 1e-6:
                    self.f.poli(vd.N_TEXTOS, pontos[:-1], fechada=True)
                else:
                    self.f.poli(vd.N_TEXTOS, pontos)
            if not t.oculta:
                feitos = feitos.union(t.linha.buffer(2e-4))
        for a in self.vista.cortadas:
            for q in getattr(a, "geoms", [a]):
                for x in _sem_vazios(q):
                    self.f.cheia([self.em(c) for c in list(x.exterior.coords)[:-1]], CINZA)
                for anel in (q.exterior, *q.interiors):
                    self.f.poli(vd.N_TEXTOS, [self.em(c) for c in list(anel.coords)[:-1]], fechada=True)


def _simbolo_de_solda(f: _Prancha, alvo, em, c: Cordao, para_direita: bool = True) -> None:
    """O filete pela AWS A2.4: a perna à esquerda do triângulo, embaixo da linha para o lado da seta e em cima para o outro."""
    s = 1 if para_direita else -1
    comp = 1.2 + (0.1 + largura(_num(c.comprimento)) - 0.36 if c.comprimento else 0.0)
    x = em[0] if para_direita else em[0] - comp
    f.linha(vd.N_TEXTOS, em, (em[0] + s * comp, em[1]))
    f.seta(em, alvo)
    if c.em_volta:
        f.circulo(vd.N_TEXTOS, em, 0.09)
    if c.topo:                                              # a bandeira da obra, o meio V do lado da seta e a chapa de espera do outro
        f.linha(vd.N_TEXTOS, em, (em[0], em[1] + 0.52))
        f.cheia([(em[0], em[1] + 0.52), (em[0], em[1] + 0.28), (em[0] + s * 0.32, em[1] + 0.40)])
        f.linha(vd.N_TEXTOS, (x + 0.60, em[1]), (x + 0.60, em[1] - 0.24))
        f.linha(vd.N_TEXTOS, (x + 0.60, em[1]), (x + 0.78, em[1] - 0.24))
        f.poli(vd.N_TEXTOS, [(x + 0.50, em[1]), (x + 0.50, em[1] + 0.12), (x + 0.84, em[1] + 0.12), (x + 0.84, em[1])], fechada=True)
    for lado in () if c.topo else (-1, 1) if c.dois_lados else (-1,):
        f.poli(vd.N_TEXTOS, [(x + 0.55, em[1]), (x + 0.55, em[1] + lado * 0.24), (x + 0.79, em[1])], fechada=True)
        t = _num(c.perna)
        f.texto(vd.N_TEXTOS, t, (x + 0.48 - largura(t), em[1] + (0.06 if lado > 0 else -0.26)), pd.T)
        if c.comprimento:
            f.texto(vd.N_TEXTOS, _num(c.comprimento), (x + 0.84, em[1] + (0.06 if lado > 0 else -0.26)), pd.T)
    if c.nota:
        px = em[0] + s * comp
        f.linha(vd.N_TEXTOS, (px, em[1]), (px + s * 0.15, em[1] + 0.15))
        f.linha(vd.N_TEXTOS, (px, em[1]), (px + s * 0.15, em[1] - 0.15))
        f.texto(vd.N_TEXTOS, c.nota, (px + 0.22 if para_direita else px - 0.22 - largura(c.nota), em[1] - 0.1), pd.T)


def _aberturas_iguais(folhas) -> str:
    """«1 abertura 120 x 160», «2 aberturas ø 100»."""
    d: dict[str, int] = {}
    for x in folhas:
        for (x0, y0, x1, y1), redonda in x.cortes:
            texto = f"ø {_mm(x1 - x0)}" if redonda else f"{_mm(x1 - x0)} x {_mm(y1 - y0)}"
            d[texto] = d.get(texto, 0) + 1
    return ", ".join(f"{n} aberturas {v}" if n > 1 else f"1 abertura {v}" for v, n in d.items())


def _furos_iguais(folhas) -> str:
    d: dict[str, int] = {}
    for x in folhas:
        for _, _, v in x.furos:
            d[_mm(v)] = d.get(_mm(v), 0) + 1
    return ", ".join(f"{n} furos ø {v}" if n > 1 else f"1 furo ø {v}" for v, n in d.items())


def _simbolo_do_furo(f: _Prancha, c, r: float, d: float) -> None:
    linhas, cheio = fm.tracos(fm.simbolo(d), c, r)
    f.circulo(vd.N_TEXTOS, c, r)
    for a, b in linhas:
        f.linha(vd.N_TEXTOS_ARMACAO, a, b)
    if cheio:
        f.cheia(cheio)


def _simbologia(f: _Prancha, g: lm.Ligacao, x: float, y: float) -> None:
    """O quadro dos símbolos com o canto de cima à esquerda em (x, y); os furos da ligação entram com o diâmetro e o parafuso deles."""
    _simbologia_de(f, [(b.d + b.folga, b.d) for b in g.parafusos], x, y, [(b.furo, b.d) for b in (g.base.chumbadores if g.base else ())])


def _simbologia_de(f: _Prancha, parafusos: list[tuple[float, float]], x: float, y: float, chumbadores: list[tuple[float, float]] = ()) -> None:
    """Dos (furo, parafuso), em mm."""
    nome = lambda d: bitola(d) if '"' in bitola(d) else f"M{_num(d)}"  # noqa: E731
    usados = [(furo, f"Par. {nome(d)}") for furo, d in parafusos] + [(furo, f"Chumb. {nome(d)}") for furo, d in chumbadores]
    celulas = [(s, d, f"ø{_num(d)} | {n if n.startswith(('Par.', 'Chumb.')) else f'Par. {n}'}") for s, d, n in fm.quadro([(round(d, 1), n) for d, n in usados])]
    w, h, linhas = max(largura(t) for *_, t in celulas) + 1.1, 0.75, 2
    colunas = math.ceil(len(celulas) / linhas)
    f.ao_centro(fm.TITULO.upper(), (x + w * colunas / 2, y - 0.38), 0.25)
    y -= 0.55
    for k, (s, d, texto) in enumerate(celulas):
        i, j = divmod(k, linhas)                            # de cima para baixo e depois ao lado
        c = (x + i * w + 0.45, y - (j + 0.5) * h)
        _simbolo_do_furo(f, c, min(d, 28.0) / 150, d)
        f.texto(vd.N_TEXTOS, texto, (x + i * w + 0.85, c[1] - pd.T / 2), pd.T)
    for j in range(linhas + 1):
        f.linha(vd.N_TEXTOS, (x, y - j * h), (x + colunas * w, y - j * h))
    for i in range(colunas + 1):
        f.linha(vd.N_TEXTOS, (x + i * w, y), (x + i * w, y - linhas * h))


def _solta(f: _Prancha, x: Folha, x0: float, y0: float) -> tuple[float, float, float, float]:
    """A chapa com o canto de baixo à esquerda em (x0, y0) do papel, furos e cotas. Devolve o que ela ocupa."""
    k = 10.0 * ESCALA_CHAPA                                 # mm por cm de papel
    em = lambda q: (x0 + 1000 * q[0] / k, y0 + 1000 * q[1] / k)
    pontos = [em(q) for q in x.contorno]
    L, H = 1000 * x.largura / k, 1000 * x.altura / k
    abertos = {"esq": lambda a, b: a[0] < x0 + 1e-6 and b[0] < x0 + 1e-6, "dir": lambda a, b: min(a[0], b[0]) > x0 + L - 1e-6,
               "baixo": lambda a, b: max(a[1], b[1]) < y0 + 1e-6, "cima": lambda a, b: min(a[1], b[1]) > y0 + H - 1e-6}
    for a, b in zip(pontos, pontos[1:] + pontos[:1]):
        if any(abertos[l](a, b) for l in x.abertas):
            _zigue(f, a, b)
        else:
            f.linha(vd.N_TEXTOS, a, b)
    for q in x.linhas:
        f.poli(vd.N_TEXTOS, [em(c) for c in q])
    for q in x.furos:
        c, r = em(q), 500 * q[2] / k
        _simbolo_do_furo(f, c, r, 1000 * q[2])
        if fm.simbolo(1000 * q[2]) is fm.SO_CRUZ:
            texto = _mm(q[2])
            f.texto(vd.N_TEXTOS, texto, (c[0] - 0.75 * r - 0.04 - largura(texto, 0.16), c[1] + 0.75 * r + 0.04), 0.16)
    for contorno, ((a0, b0, a1, b1), redonda) in zip(x.aberturas, x.cortes):
        if redonda:
            c, r = em(((a0 + a1) / 2, (b0 + b1) / 2)), 500 * (a1 - a0) / k
            f.circulo(vd.N_TEXTOS, c, r)
            for u in ((1, 0), (0, 1)):
                f.eixo((c[0] - (r + 0.12) * u[0], c[1] - (r + 0.12) * u[1]), (c[0] + (r + 0.12) * u[0], c[1] + (r + 0.12) * u[1]))
            f.texto(vd.N_TEXTOS, f"ø {_mm(a1 - a0)}", (c[0] + 0.08, c[1] + 0.08), pd.T)
        else:
            f.poli(vd.N_TEXTOS, [em(q) for q in contorno], fechada=True)
    if x.dobra:
        (xa, ya), (xb, _) = (em(q) for q in x.linhas[0])
        f.ao_centro(f"dobrar {_num(x.dobra, 0)}°", ((xa + xb) / 2, ya + 0.08), pd.T)
    if x.eixo_da_ligacao:
        i, v = x.eixo_da_ligacao
        a, b = ((em((v, 0))[0], y0 - 0.15), (em((v, 0))[0], y0 + H + 0.15)) if i == 0 else ((x0 - 0.15, em((0, v))[1]), (x0 + L + 0.15, em((0, v))[1]))
        f.eixo(a, b)
        na_frente = [r for r, _ in x.cortes if i == 1 and r[1] < v + 0.02 and r[3] > v and 1000 * r[0] / k < 0.25 + largura("eixo da ligação")]       # a abertura que o texto encontraria
        f.texto(vd.N_TEXTOS, "eixo" if na_frente else "eixo da ligação", (a[0] + 0.25, a[1] + 0.2 if i == 0 else a[1] + 0.06), pd.T)
    if x.quina:                                             # a outra aba, por trás
        t, z = x.t / k, {"esq": (x0, 1), "dir": (x0 + L, -1), "baixo": (y0, 1), "cima": (y0 + H, -1)}[x.quina]
        c = z[0] + z[1] * t
        f.oculta([(c, y0), (c, y0 + H)] if x.quina in ("esq", "dir") else [(x0, c), (x0 + L, c)])
        if x.quina in ("esq", "dir"):
            f.ao_centro("quina", (c + z[1] * (0.1 if z[1] < 0 else 0.26), y0 + H / 2), 0.16, graus=90.0)
        else:
            f.texto(vd.N_TEXTOS, "quina", (x0 + (L - 1.1 if "dir" in x.abertas else 0.1), c + (0.07 if z[1] > 0 else -0.23)), 0.16)
    if x.tubos:
        return _cotas_da_chapa_dos_tubos(f, x, em, k)
    filas, chapa_de_no, esq = x.filas, bool(x.filas or x.metades), x0 - x.sobras[0]
    furos = [q[0] for q in (*x.metades, *filas)] if chapa_de_no else x.furos      # nas filas inclinadas só o primeiro; os outros, pela fila
    niveis, do_lado_de_la = [], []
    cantos = _recortes(x.contorno, (0, 0, x.largura, x.altura)) if x.abertas else []
    redondos = _redondos(x.contorno)
    vivos, arco = _canto_em_arco(x.contorno) if chapa_de_no else (x.contorno, None)
    if arco:                                                # do lado de fora da chapa
        (cx, cy), raio = arco
        meio = Polygon(x.contorno).centroid
        texto = f"R{_mm(raio)}"
        f.texto(vd.N_TEXTOS, texto, (em(arco[0])[0] + (0.1 if meio.x < cx else -0.1 - largura(texto, 0.16)), em(arco[0])[1] + (0.1 if meio.y < cy else -0.26)), 0.16)
    recorte = [em(q) for q, *_ in (*cantos, *(redondos if x.abertas else ()))]
    for (cx, cy), raio, _ in redondos:                      # o centro, que pode cair na borda, e o raio
        c, r = em((cx, cy)), 500 * 2 * raio / k
        f.eixo((c[0] - 0.12, c[1]), (c[0] + 0.12, c[1]))
        f.eixo((c[0], c[1] - 0.12), (c[0], c[1] + 0.12))
        f.texto(vd.N_TEXTOS, f"R{_mm(raio)}", (c[0] + r + 0.08 if cx < x.largura / 2 else c[0] - r - 0.08 - largura(f"R{_mm(raio)}", 0.16), c[1] + (0.08 if cy < x.altura / 2 else -0.24)), 0.16)
    for (cx, cy), raio in cantos:
        if raio:                                            # no lado da peça, na diagonal do canto
            sobe = 1 if cy < y0 + H / 2 else -1
            f.texto(vd.N_TEXTOS, f"R{_mm(raio)}", (em((cx, cy))[0] + 0.12, em((cx, cy))[1] + (0.12 if sobe > 0 else -0.28)), 0.16)
    for i, (fixo, lado, (ini, fim), c0, tam) in enumerate(((y0, (0, -1), ("esq", "dir"), x0, L), (esq, (-1, 0), ("baixo", "cima"), y0, H))):
        pontas = [e for e, l in ((c0, ini), (c0 + tam, fim)) if l not in x.abertas]
        cadeias = [[em(q)[i] for q in furos] + pontas] if furos and not (chapa_de_no and i == 0) else []
        if cadeias and x.eixo_da_ligacao and x.eixo_da_ligacao[0] == i:                                   # liga os furos ao eixo de onde se medem os cortes
            cadeias[0].append(em((x.eixo_da_ligacao[1],) * 2)[i])
        if x.aberturas:                                     # a retangular pelas bordas; a redonda pelo centro
            cadeias.append(pontas + [v for (a, r) in x.cortes for v in ([(em(a[:2])[i] + em(a[2:])[i]) / 2] if r else [em(a[:2])[i], em(a[2:])[i]])]
                           + ([em((x.eixo_da_ligacao[1],) * 2)[i]] if x.eixo_da_ligacao and x.eixo_da_ligacao[0] == i else []))
        if chapa_de_no and i == 0:
            cadeias.append([em(q)[i] for q in vivos])
        if not chapa_de_no and not x.abertas and (Polygon(x.contorno).area < 0.99 * x.largura * x.altura or not furos and len(x.contorno) != 4):       # a que não é retangular: onde cai cada canto
            onde = [em(q) for q in (*(x.cotados or x.contorno), *(x.linhas[0] if x.dobra else ()))]
            vs = sorted({round(q[1], 3) for q in onde}) if i else []
            if i and not x.linhas and any(largura(_mm((b - a) * k / 1000)) > b - a - 0.04 for a, b in pairwise(vs)):      # a borda inclinada, em que dois cantos quase se encontram: os do lado de lá são cotados lá
                do_lado_de_la = [y0, *(q[1] for q in onde if q[0] > x0 + L - 1e-3), y0 + H]
                de_ca = {round(v, 3) for v in (y0, *(q[1] for q in onde if q[0] < x0 + L - 1e-3), y0 + H)}
                de_la = {round(v, 3) for v in do_lado_de_la}
                do_lado_de_la = do_lado_de_la if len(de_la) > 2 and len(de_ca) > 2 and de_la - de_ca else []          # só quando os dois lados têm cantos a cotar, em alturas diferentes
                onde = [q for q in onde if not do_lado_de_la or q[0] < x0 + L - 1e-3] + [(x0, v) for v in pontas if do_lado_de_la]
            cadeias.append([q[i] for q in onde])
        if recorte:                                         # até onde ele vai e, na cadeia dos furos, a altura dele
            eixo = [em((x.eixo_da_ligacao[1],) * 2)[i]] if x.eixo_da_ligacao and x.eixo_da_ligacao[0] == i else []
            do_lado = [*(pontas or eixo or [c0]), *(q[i] for q in recorte)]
            cadeias = [c + do_lado for c in cadeias] or [do_lado] if i else [*cadeias, do_lado]
        if x.banzo:
            cadeias.insert(0, [em(q)[i] for q in x.banzo] + [c0] + [c0 + tam] * (i == 1))
        cadeias = [c for c in cadeias if len({round(q, 3) for q in c}) > 2 or x.abertas or (x.banzo and i == 0)]
        if not {ini, fim} & set(x.abertas):
            cadeias.append([c0, c0 + tam])
        cadeias = list({tuple(sorted({round(q, 3) for q in c})): c for c in cadeias}.values())  # a mesma medida, uma vez só
        entre = 0.95 if chapa_de_no and i == 0 or x.metades or x.do_canto else 0.75 if x.banzo else 0.6      # os cantos da chapa de nó ficam perto uns dos outros: os números usam mais linhas
        nivel = [0.45 + entre * n - (0.3 if n and x.banzo and i == 0 else 0.0) for n in range(len(cadeias))]
        for c, afastamento in zip(cadeias, nivel):
            f.cadeia(c, fixo, lado, afastamento, k, sai=not (chapa_de_no and i == 0))       # a ponta de lá é da cadeia dos cantos
        niveis.append(nivel[-1] if nivel else 0.0)
    if do_lado_de_la:
        f.cadeia(do_lado_de_la, x0 + L, (1, 0), 0.45, k)
    if chapa_de_no:                                         # os cantos do lado de lá, longe das cotas dos furos
        f.cadeia([em(q)[1] for q in vivos], x0 + L, (1, 0), 0.45, k, sai=False)
    de = max((q[0] for q in x.banzo), default=0.0)          # da borda soldada, ou da última fila do banzo, ao primeiro furo
    if arco and filas:                                      # à altura do furo a borda é a do recorte: a cota sobe para fora
        f.cadeia([x0, em(filas[0][0])[0], x0 + L], y0 + H, (0, 1), 0.45, k, sai=False)
    for fila in filas if not (arco or x.metades) else ():
        p = em(fila[0])
        f.cota((em((de, 0))[0], p[1]), p, (0, 1), _mm(fila[0][0] - de), nivel=ec.NIVEL_COTAS, afastamento=0.0, origem=0.0)
    for fila in filas:
        if len(fila) > 1:
            p = [em(q) for q in fila]
            c = math.dist(p[0], p[-1])
            u = ((p[-1][0] - p[0][0]) / c, (p[-1][1] - p[0][1]) / c)
            n = (-u[1], u[0]) if abs(u[1]) < 0.01 else (u[1], -u[0])       # por baixo da fila inclinada, longe da cota do primeiro furo
            for a, b in pairwise(p):
                f.cota(a, b, n, _mm(math.dist(a, b) * k / 1000), nivel=ec.NIVEL_COTAS, afastamento=0.5)
    if x.metades:
        _cotas_das_metades(f, x, em, k)
    return esq - niveis[1] - 0.4, y0 - niveis[0] - 0.4, x0 + L + (1.0 if chapa_de_no or do_lado_de_la else 0.0), y0 + H


def _cotas_das_metades(f: _Prancha, x: Folha, em, k: float) -> None:
    """Entre os furos de cada metade do banzo e, por cima da chapa, o primeiro furo de cada fila."""
    for a, b, lado, longe in x.cotas_das_metades():
        f.cota(em(a), em(b), tuple(lado), _mm(float(np.linalg.norm(b - a))), nivel=ec.NIVEL_COTAS, afastamento=longe)
    f.cadeia([em((0, 0))[0], *(em(q[0])[0] for q in (*x.metades, *x.filas))], em((0, x.altura))[1], (0, 1), 0.45, k)


def _cotas_da_chapa_dos_tubos(f: _Prancha, x: Folha, em, k: float) -> tuple[float, float, float, float]:
    """A chapa de nó cotada a partir do ponto de trabalho, com o eixo e o contorno de cada tubo, para marcar a posição dele antes de soldar."""
    (x0, y0), (x1, y1), pt, chapa = em((0, 0)), em((x.largura, x.altura)), em(x.pt), Polygon(x.contorno)
    for comeco, d, _solda, larg in x.tubos:
        c, d, n = np.array(comeco), np.array(d), np.array([-d[1], d[0]])
        borda = [LineString([c + s * larg / 2 * n, c + s * larg / 2 * n + 9 * d]).intersection(chapa) for s in (-1, 1)]
        for r in [LineString([c - larg / 2 * n, c + larg / 2 * n]).intersection(chapa), *borda]:
            for q in _linhas(r):
                f.oculta([em(a) for a in q.coords])
        sai = LineString([c, c + 9 * d]).intersection(chapa).length
        f.eixo(pt, em(c + (sai + 0.02) * d))
    for a, b, lado, longe in x.cotas_dos_tubos():
        f.cota(em(a), em(b), tuple(lado), _mm(float(np.linalg.norm(b - a))), nivel=ec.NIVEL_COTAS, afastamento=longe)
    f.circulo(vd.N_TEXTOS, pt, 0.06)
    riscos = unary_union([LineString([pt, np.array(pt) + 3 * np.array(v)]) for v in (*(c[1] for c in x.tubos), *(c[2] for c in x.cotas_dos_tubos()))])
    l = largura("PT")
    onde = max(((pt[0] - 0.2 - l, pt[1] - 0.09), (pt[0] - 0.15 - l, pt[1] - 0.35), (pt[0] - 0.15 - l, pt[1] + 0.17), (pt[0] - l / 2, pt[1] - 0.45),
                (pt[0] - l / 2, pt[1] + 0.25), (pt[0] + 0.25, pt[1] - 0.09)), key=lambda q: round(min(riscos.distance(box(q[0], q[1], q[0] + l, q[1] + 0.18)), 0.1), 2))
    f.texto(vd.N_TEXTOS, "PT", onde, pd.T)
    esq, baixo, alto = x0 - x.sobras[0], y0 - x.sobras[1], y1 + x.sobras[2]
    xs, ys = [em(q)[0] for q in x.contorno], [em(q)[1] for q in x.contorno]
    sai = bool(x.filas)                                     # o número estreito, na ponta da cadeia, fora da chamada da cota de fora
    f.cadeia([*xs, pt[0]], baixo, (0, -1), 0.45, k, sai=sai)
    f.cadeia([x0, x1], baixo, (0, -1), 1.5, k)
    f.cadeia([y0, y1, pt[1]], esq, (-1, 0), 0.45, k, sai=False)
    f.cadeia(ys, x1, (1, 0), 0.45, k, sai=sai)
    f.cadeia([y0, y1], x1, (1, 0), 1.7, k)
    if x.banzo:                                             # os furos do banzo, por fora das outras cotas
        furos = [em(q) for q in x.banzo]
        f.cadeia([y0, *(q[1] for q in furos), y1], esq, (-1, 0), 1.2, k)
        f.cadeia([x0, *(q[0] for q in furos)], y1, (0, 1), 0.45, k)
        return esq - 1.6, baixo - 1.9, x1 + 2.1, max(alto, y1 + 0.9)
    if x.metades:
        f.cadeia([y0, *(em(q[0])[1] for q in x.metades), y1], esq, (-1, 0), 1.2, k)
        _cotas_das_metades(f, x, em, k)
        return esq - 1.6, baixo - 1.9, x1 + 2.1, max(alto, y1 + 0.9)
    if x.filas:                                             # o banzo que chega parafusado ao montante do apoio (MET.29x)
        f.cadeia([y0, *(em(q[0])[1] for q in x.filas), y1], esq, (-1, 0), 1.2, k)
        f.cadeia([x0, *(em(q[0])[0] for q in x.filas)], y1, (0, 1), 0.45, k)
        for a, b in (par for fila in x.filas for par in pairwise(fila)):
            p, q = em(a), em(b)
            n = np.array([p[1] - q[1], q[0] - p[0]]) / math.dist(p, q)
            f.cota(p, q, tuple(-n if n[1] > 0 else n), _mm(math.dist(p, q) * k / 1000), nivel=ec.NIVEL_COTAS, afastamento=0.5)
        return esq - 1.6, baixo - 1.9, x1 + 2.1, max(alto, y1 + 0.9)
    return esq - 0.85, baixo - 1.9, x1 + 2.1, alto


def _ponta_do_tubo(f: _Prancha, g: lm.Ligacao, q: lm.TuboRasgado, x0: float, y0: float) -> None:
    """O tubo visto de lado, com o rasgo, o eixo e as cotas do corte."""
    k = 10.0 * ESCALA_CHAPA
    b, vao = _largura_do_tubo(g, q) / k, _largura_do_rasgo(q) / k
    r, l = q.rasgo / k, q.rasgo / k + 1.2
    ys = [y0, y0 + (b - vao) / 2, y0 + (b + vao) / 2, y0 + b]
    f.poli(vd.N_TEXTOS, [(x0 + l, ys[0]), (x0, ys[0]), (x0, ys[1]), (x0 + r, ys[1]), (x0 + r, ys[2]), (x0, ys[2]), (x0, ys[3]), (x0 + l, ys[3])])
    _zigue(f, (x0 + l, ys[0]), (x0 + l, ys[3]))
    f.eixo((x0 - 0.2, y0 + b / 2), (x0 + l + 0.3, y0 + b / 2))
    f.cadeia(ys[1:3], x0, (-1, 0), 0.45, k)
    f.cadeia([ys[0], ys[3]], x0, (-1, 0), 1.05, k)
    f.cadeia([x0, x0 + r], y0, (0, -1), 0.45, k)


def _pontas_de_tubo(g: lm.Ligacao) -> list[tuple[str, lm.TuboRasgado]]:
    """Os rasgos iguais uma vez só."""
    r: dict[tuple, list] = {}
    for q in g.tubos:
        r.setdefault((round(q.rasgo), q.chapa.t, q.redondo, round(q.ponta.largura, 1), round(_largura_do_tubo(g, q), 1)), []).append(q)
    return [(f"PONTA: {_e([q.barra for q in qs])}", qs[0]) for qs in r.values()]


def _inclinacao(f: _Prancha, c, u) -> None:
    """O triângulo de inclinação no prolongamento do eixo, com 1000 no cateto maior."""
    maior = max(abs(u[0]), abs(u[1]))
    a = np.asarray(c, float) + (0.4 + 0.4 * abs(u[1])) * np.asarray(u)             # em pé, afasta mais, para o número não cair na ruptura
    b = a + 0.95 / maior * np.asarray(u)
    f.poli(vd.N_TEXTOS, [tuple(a), (b[0], a[1]), tuple(b)], fechada=True)
    deitado, em_pe = (_num(1000 * abs(v) / maior, 0) for v in u)
    f.ao_centro(deitado, ((a[0] + b[0]) / 2, a[1] + (-0.3 if u[1] > 0 else 0.1)), pd.T)
    f.ao_centro(em_pe, (b[0] + (0.3 if u[0] > 0 else -0.1), (a[1] + b[1]) / 2), pd.T, graus=90.0)


def _zigue(f: _Prancha, a, b) -> None:
    """A linha de ruptura de `a` a `b` (papel), com o zigue-zague no meio."""
    a, b = np.array(a, float), np.array(b, float)
    u = (b - a) / float(np.linalg.norm(b - a))
    n, m = np.array([-u[1], u[0]]), (a + b) / 2
    f.poli(vd.N_TEXTOS_ARMACAO, [tuple(q) for q in (a - 0.2 * u, m - 0.12 * u, m - 0.06 * u + 0.2 * n, m + 0.06 * u - 0.2 * n, m + 0.12 * u, b + 0.2 * u)])


def _cortes_das_barras(g: lm.Ligacao, v: Vista) -> list:
    """Retas da vista onde as barras foram cortadas para a análise."""
    r = []
    for e in g.extremos:
        d = np.array(v.no_papel(e.eixos[0]))
        if np.linalg.norm(d) > 0.99:
            r.append((np.array(v.no_papel(e.origem)), np.array([-d[1], d[0]]), e.barra))
    if g.cortado and abs(v.no_papel(Z)[1]) > 0.99:           # o topo dele, que não tem extremo
        r.append((np.array(v.no_papel(max((c for p in g.pecas if p.barra == g.cortado for q in p.poligonos for c in q), key=lambda c: c[2]))), np.array([-1.0, 0.0]), g.cortado))
    return r


def _viga_em_viga(g: lm.Ligacao) -> bool:
    return any(e.preso and abs(e.eixos[0][1]) > 0.9 for e in g.extremos)


def _por_cima(g: lm.Ligacao) -> bool:
    """A viga que passa por cima do pilar ou de outra viga: os parafusos descem da mesa dela à tampa, ao calço ou à mesa de baixo."""
    perfis = {p.nome for p in g.pecas if p.grupo == lm.PERFIL}
    return any(abs(b.eixo[2]) > 0.9 and ({ass.TAMPA, ass.CALCO} & set(b.pecas) or perfis >= set(b.pecas)) for b in g.parafusos)


def _com_chapas_de_topo(g: lm.Ligacao) -> bool:
    """As duas vigas com chapas de topo em cima do pilar."""
    return _por_cima(g) and any(p.nome.startswith(ass.PE) for p in g.pecas)


def _torta(g: lm.Ligacao) -> bool:
    """A viga inclinada em assento ou por cima do apoio: o corte sai em esquadro com ela, para a seção aparecer em verdadeira grandeza. Com chapa de topo a prumo, o
    corte acompanha a chapa."""
    if _com_chapas_de_topo(g):
        return False
    dela = next((e for e in g.extremos if not e.preso), None)
    return dela is not None and abs(dela.eixos[0][2]) > 1e-6 and any(p.nome in (ass.TAMPA, ass.CHAPA_DO_ASSENTO) for p in g.pecas)


def _sobe(e: lm.Extremo) -> bool:
    """A barra que chega inclinada na elevação, com o apoio a prumo (D-4371)."""
    return min(abs(e.eixos[0][0]), abs(e.eixos[0][2])) > 0.01


def _tem_chapa_de_no(g: lm.Ligacao) -> bool:
    """A treliça e o cruzamento: a ligação é a chapa de nó. No contraventamento do canto ela acompanha a da viga ou a da base."""
    return not g.contraventos and any(p.nome == lt.CHAPA_DE_NO for p in g.pecas)


def _no_ar(g: lm.Ligacao) -> bool:
    """O cruzamento do X: não encosta em perfil nenhum, e a barra que está presa numa ponta tem a força na outra."""
    return {e.barra for e in g.extremos if e.preso} <= {e.barra for e in g.extremos if not e.preso} and any(e.preso for e in g.extremos)


def _emenda_de_pilar(g: lm.Ligacao) -> bool:
    """Um pilar em cima do outro: a barra que traz os esforços e a presa estão as duas a prumo."""
    return len(g.extremos) == 2 and g.base is None and all(abs(e.eixos[0][2]) > 0.9 for e in g.extremos)


def _topo_na_obra(g: lm.Ligacao) -> bool:
    """Os dois tubos soldados de topo na obra (MET.14l2): a solda não está em `g.soldas`, porque a malha não a confere."""
    return any(isinstance(q, emt.SoldaDeTopo | emt.OrelhasNoTubo) for q in g.da_norma)


def _de_lado(g: lm.Ligacao) -> np.ndarray:
    """O eixo horizontal da elevação: na base com a chapa de nó na alma do pilar, o das mesas."""
    return Y if g.contraventos and abs(next(p for p in g.pecas if p.nome.startswith(lt.CHAPA_DE_NO)).normal[0]) > 0.9 else X


def _e_da_barra(g: lm.Ligacao, p: lm.Peca, barra: str) -> bool:
    """Se a peça é da barra ou da ponta dela, que leva o nome dela. O nome de uma barra pode ser o começo do de outra: vale o mais comprido."""
    return (p.barra or max((e.barra for e in g.extremos if p.nome.startswith(f"{e.barra} ")), key=len, default="")) == barra


def _corte_da_planta(g: lm.Ligacao) -> float:
    """A chapa deitada se vê de cima, com o corte logo acima da diagonal: ele abre as almas das vigas e o pilar. A cota, na direção do olhar."""
    barra = next(e.barra for e in g.extremos if not e.preso)
    fundo = Vista(X, Z).fundo
    alto = lambda p: min(float((c @ fundo)) for pol in p.poligonos for c in pol) - p.t / 2 * abs(float(p.normal @ fundo))  # noqa: E731
    acima = min(alto(p) for p in g.pecas if p.barra == barra or p.nome == lt.CHAPA_DE_NO) - 0.003
    almas = [p for p in g.pecas if p.grupo == lm.PERFIL and p.nome.endswith(" alma") and p.barra != barra]
    return max(acima, *(alto(p) + 0.005 for p in almas))


def _sem_as_diagonais(g: lm.Ligacao, corpos: list[Solido]) -> list[Solido]:
    """No corte, as diagonais do contraventamento sairiam de través: elas estão na elevação."""
    fora = {p.nome for p in g.pecas if any(_e_da_barra(g, p, b) for b in g.contraventos)}
    fora |= {b.nome for b in g.parafusos if fora & set(b.pecas)}
    return [c for c in corpos if c.nome not in fora]


def _e_canto(g: lm.Ligacao) -> bool:
    """AS.4s: o banzo na chapa de topo e as barras na de nó, no mesmo nó."""
    return g.encontro is not None and _tem_chapa_de_no(g)


def _na_chapa_de_no(g: lm.Ligacao) -> list[lm.Extremo]:
    """As barras presas na chapa de nó: no canto, o banzo não é uma delas."""
    return [e for e in g.extremos if not e.preso and (g.encontro is None or e.barra != g.encontro[0])] if _tem_chapa_de_no(g) or _no_ar(g) else []


def _elevacao(f: _Prancha, g: lm.Ligacao, corpos) -> _Quadro:
    v = Vista(_de_lado(g), Z)
    if g.deitada:
        v.corte, v.inteiros = _corte_da_planta(g), (PARAFUSO,)
    projetar(v, corpos)
    q = _Quadro(f, v, (0.0, 0.0))
    cortes = _cortes_das_barras(g, v)
    q.desenhar([(p, d) for p, d, _ in cortes])
    for p, d, barra in cortes:
        onde = [(np.array(c) - p) @ d for t in v.tracos if t.solido.barra == barra for c in t.linha.coords
                if abs((np.array(c) - p) @ np.array([d[1], -d[0]])) < 2e-3]
        if onde:
            _zigue(f, q.em(p + min(onde) * d), q.em(p + max(onde) * d))
    return q


RENTE = 0.002                                               # m, da peça ao plano do corte


def _quem_encontra(g: lm.Ligacao, outro: bool) -> tuple[str, str]:
    """(barra, a peça em que ela se solda); com `outro`, no joelho, as da viga da outra mesa do pilar."""
    barra, nome = g.encontro
    if not outro:
        return barra, nome
    return barra + lt.OUTRO, nome + lt.OUTRO if g.peca(nome).grupo == lm.CHAPA else nome.replace(*lt.MESAS_DO_PILAR)


def _encontro(g: lm.Ligacao, outro: bool = False) -> tuple[lm.Peca, np.ndarray, np.ndarray]:
    """No joelho e na cumeeira: a peça em que a barra se solda, a normal dela para o lado da barra e a direção dela no plano da ligação (para cima ou, deitada, para +X)."""
    barra, nome = _quem_encontra(g, outro)
    peca = g.peca(nome)
    n = peca.normal * (1 if peca.normal @ next(e for e in g.extremos if e.barra == barra).eixos[0] > 0 else -1)
    w = np.cross(Y, n)
    return peca, n, w if (w[2] if abs(w[2]) > 0.5 else w[0]) > 0 else -w


def _mesas_no_encontro(g: lm.Ligacao, w: np.ndarray, outro: bool = False) -> list[tuple[bool, float, float]]:
    """(se é da barra, onde começa e onde acaba em `w`) de cada mesa soldada na peça do encontro, com a espessura tomada no corte inclinado."""
    barra, nome = _quem_encontra(g, outro)
    r = {}
    for s in g.soldas:
        de = g.peca(s.de)
        if s.na == nome and abs(de.normal[1]) < 0.5 and (de.barra == barra and de.grupo == lm.PERFIL or de.nome in po.partes_da_misula(g)) and not de.nome.startswith("Outro lado"):
            meio, t = float(w @ s.a), de.t / 2 / abs(float(de.normal @ w))
            r[de.nome] = (de.grupo == lm.PERFIL, meio - t, meio + t)
    return list(r.values())


def _meio_do_encontro(g: lm.Ligacao, w: np.ndarray, outro: bool = False) -> np.ndarray:
    peca, vs = _encontro(g, outro)[0], [v for _, a, b in _mesas_no_encontro(g, w, outro) for v in (a, b)]
    c = peca.poligonos[0].mean(axis=0)
    c = c - c[1] * Y
    return c + ((min(vs) + max(vs)) / 2 - c @ w) * w


DO_PILAR = ("Chapa de fechamento", "Diagonal")             # no joelho, as chapas que não são de uma viga só
DOS_DOIS_LADOS = (ass.TAMPA, ass.CALCO)                     # as chapas em que as duas vigas se apoiam


def _do_outro_lado(g: lm.Ligacao) -> bool:
    """Se há viga carregada do outro lado do apoio com perfil, chapas ou parafusos diferentes: ela ganha o corte dela."""
    if not any(e.barra.endswith(lt.OUTRO) and not e.preso for e in g.extremos):
        return False
    if _torta(g):                                           # de través uma não espelha a outra: compara-se o que os cortes mostram
        la, ca = ([(p.barra.replace(lt.OUTRO, ""), round(p.t, 5), round(float(np.ptp(p.poligonos[0] @ e.eixos[1])), 4), round(float(np.ptp(p.poligonos[0] @ e.eixos[2])), 4) if abs(p.normal[1]) < 0.9 else 0)
                   for p in g.pecas if p.barra == e.barra] for e in g.extremos if not e.preso)
        return la != ca
    gira = np.array([-1.0, -1.0, 1.0])
    ate = min(abs(float(e.origem[0])) for e in g.extremos if not e.preso and e.barra not in g.contraventos)          # a chapa de nó maior alonga o trecho da viga dela
    forma = lambda p, k: (p.grupo, round(p.t, 5), tuple(sorted(tuple(round(min(float(x), ate), 4) + 0.0 for x in c * k) for pol in (*p.poligonos, *p.aberturas) for c in pol)))
    apoio = {e.barra for e in g.extremos if e.preso}
    fora = {p.nome for p in g.pecas if p.nome.startswith(lt.CHAPA_DE_NO) or any(_e_da_barra(g, p, b) for b in g.contraventos)}           # as diagonais estão na elevação
    la, ca = (sorted(forma(p, k) for p in g.pecas if p.barra not in apoio and p.nome not in fora and p.nome not in DOS_DOIS_LADOS and not p.nome.startswith(("Enrijecedor", *DO_PILAR)) and (lt.OUTRO in p.nome) is sim)
              for sim, k in ((True, gira), (False, np.ones(3))))
    if la != ca:
        return True
    dela = lambda b: {lt.OUTRO in n for n in b.pecas if g.peca(n).barra not in apoio and n not in DOS_DOIS_LADOS}
    furo = lambda b, k: (b.d, b.classe, b.atrito, tuple(round(float(x), 4) + 0.0 for x in b.centro * k))
    return sorted(furo(b, gira) for b in g.parafusos if dela(b) == {True} and not fora & set(b.pecas)) != sorted(furo(b, np.ones(3)) for b in g.parafusos if dela(b) == {False} and not fora & set(b.pecas))


def _corte_do_outro_lado(g: lm.Ligacao) -> tuple[Vista, np.ndarray]:
    """O corte A-A da ligação virada: atravessa a viga do outro lado, olhando para o apoio."""
    if g.encontro is not None:
        return _rente_ao_encontro(g, True)
    gira = np.diag([-1.0, -1.0, 1.0])
    solta = next(e for e in g.extremos if not e.preso and e.barra.endswith(lt.OUTRO) and e.barra not in g.contraventos)
    v, ponto = _plano_do_corte(lm.Ligacao([replace(p, poligonos=[q @ gira for q in p.poligonos]) for p in g.pecas if p.barra == solta.barra],
                                          [replace(b, centro=b.centro @ gira, eixo=b.eixo @ gira) for b in g.parafusos],
                                          extremos=[replace(solta, origem=solta.origem @ gira, eixos=solta.eixos @ gira)]))
    return Vista(v.direita @ gira, v.cima @ gira, corte=v.corte), ponto @ gira


def _corte_da_barra(g: lm.Ligacao) -> tuple[Vista, np.ndarray]:
    """Atravessado na primeira barra da chapa de nó, com um ponto dele."""
    solta = _na_chapa_de_no(g)[0]
    u, _, n = solta.eixos
    if tubo := next((q for q in g.tubos if q.barra == solta.barra), None):        # no meio do rasgo e dos cordões
        s = min(float(u @ c) for p in g.pecas if p.barra == solta.barra for pol in p.poligonos for c in pol) + tubo.ponta.comprimento / 2000
        return Vista(Y, n, corte=-s, ate=0.06), solta.origem + (s - float(u @ solta.origem)) * u
    dela = {p.nome for p in g.pecas if p.barra == solta.barra or _e_da_barra(g, p, solta.barra)}
    c = min((b for b in g.parafusos if dela & set(b.pecas)), key=lambda b: float(u @ b.centro))
    s = float(u @ c.centro) + c.d / 1000
    return Vista(n if g.deitada else Y, -Y if g.deitada else n, corte=-s, ate=0.06), solta.origem + (s - float(u @ solta.origem)) * u


def _rente_ao_encontro(g: lm.Ligacao, outro: bool = False) -> tuple[Vista, np.ndarray]:
    """Rente à peça em que a barra se solda, para a seção sair no lugar da solda e em verdadeira grandeza."""
    peca, n, w = _encontro(g, outro)
    ponto = _meio_do_encontro(g, w, outro) + (peca.t / 2 + RENTE) * n
    v = Vista(np.cross(-n, w), w) if abs(w[2]) > 0.5 else Vista(w, np.cross(w, -n))
    v.corte, v.inteiros = float(v.fundo @ ponto), (PARAFUSO,)
    if abs(n[0]) < 0.999:
        v.ate = RENTE + 1.5 * peca.t                        # o que fica atrás da chapa inclinada sairia de través
    return v, ponto


def _plano_do_corte(g: lm.Ligacao) -> tuple[Vista, np.ndarray]:
    """O corte de cada tipo e um ponto dele: na placa de base, a planta logo acima da solda; no nó de treliça, atravessado na primeira barra; nos outros,
    atravessado na viga, olhando para o apoio."""
    solta = next(e for e in g.extremos if not e.preso)
    if g.base is not None:
        t = g.base.t / 1000
        z = t + 0.6 * (float(solta.origem[2]) - t)
        if any(p.barra and 1e-6 < abs(float(p.normal[2])) < 0.999 for p in g.pecas):     # a mesa inclinada: rente à placa, onde se marca e se solda
            return Vista(X, Y, corte=-t - 1e-5, inteiros=(PARAFUSO,)), z * Z
        return Vista(X, Y, corte=-z), z * Z
    if _emenda_de_pilar(g):                                 # a planta: logo acima dos primeiros parafusos do pilar de cima ou, nas chapas de topo, da chapa dele
        acima = [float(b.centro[2]) + b.d / 1000 for b in g.parafusos if b.centro[2] > 1e-6]
        z = min(acima) if acima else 0.1 + max((p.t for p in g.pecas if p.nome == emd.CHAPA_DE_CIMA), default=0.0)
        return Vista(X, Y, corte=-z, inteiros=(PARAFUSO,)), z * Z
    if g.encontro is not None:
        return _rente_ao_encontro(g)
    if _tem_chapa_de_no(g) or _no_ar(g):
        return _corte_da_barra(g)
    if abs(solta.eixos[0][2]) > 1e-6 and any(abs(b.eixo[2]) > 0.8 for b in g.parafusos) and not _com_chapas_de_topo(g):              # a viga inclinada que só se apoia: ver `_torta`
        u, n = solta.eixos[0], solta.eixos[2]
        fim = float(u @ solta.origem)
        s = max(float(u @ b.centro) + b.d / 1000 for b in g.parafusos)
        if not _por_cima(g):
            s = (min(float((q @ u).min()) for p in g.pecas if p.barra == solta.barra for q in p.poligonos) + fim) / 2
        s = max(s, *(float((q @ u).min()) + 0.005 for p in g.pecas if p.barra == solta.barra for q in p.poligonos))            # com a ponta a prumo, uma das mesas começa mais adiante
        return Vista(Y, n, corte=-s), solta.origem + (s - fim) * u
    na_alma = [b for b in g.parafusos if abs(b.eixo[1]) > 0.9 and b.centro[0] > 0 and not any(n.startswith(lt.CHAPA_DE_NO) for n in b.pecas)]
    if _por_cima(g):
        x = max(float(b.centro[0]) + b.d / 1000 for b in g.parafusos)                       # logo depois dos parafusos, para não abrir a alma do apoio de ponta a ponta
    elif na_alma:
        x = max(float(b.centro[0]) for b in na_alma) + na_alma[0].d / 1000
    elif _sobe(solta):                                      # rente à chapa de topo: só ali as alturas da viga inclinada valem para a montagem
        x = min(float(q[:, 0].min()) for p in g.pecas if p.barra == solta.barra for q in p.poligonos) + RENTE
    else:
        x = (min(float(q[:, 0].min()) for p in g.pecas if p.barra == solta.barra for q in p.poligonos) + float(solta.origem[0])) / 2
    return Vista(Y, Z, corte=-x), x * X


# --- etiquetas em volta de uma vista
@dataclass
class _Chamada:
    """Uma etiqueta: a seta pode chegar a qualquer dos `alvos`. A de barra (`ao_longo`: retas do contorno dela) sai escrita junto da barra quando cabe."""
    alvos: list[tuple[float, float]]
    texto: str = ""
    solda: Cordao | None = None
    ao_longo: list[LineString] = field(default_factory=list)


FOLGA_DA_ETIQUETA = 0.15                                    # cm, até os traços, as cotas e as outras
_ANGULOS = np.radians((60, 50, 70, 40, 80, 30))             # da seta com a horizontal
_COMPRIMENTOS = np.arange(1.0, 10.0, 0.3)                   # cm


def _curto(perfil: str) -> str:
    """«W 310 × 38,7» → «W 310x38,7»"""
    return re.sub(r" [×x] ", "x", perfil)


def _caixa_do_texto(c, texto: str, h: float, graus: float = 0.0) -> Polygon:
    g = math.radians(graus)
    u, n = np.array([math.cos(g), math.sin(g)]), np.array([-math.sin(g), math.cos(g)])
    c, l = np.asarray(c, float), largura(texto, h)
    return Polygon([c, c + l * u, c + l * u + h * n, c + h * n])


class _Etiquetas:
    """Põe as etiquetas de uma vista como nos desenhos de fabricação do escritório: o texto em cima de um traço fino, fora das peças e perto do que ele
    nomeia, com a seta saindo inclinada da ponta do traço. `x_min` e `y_min`: até onde podem ir. `contorna`: o que as setas evitam atravessar."""

    def __init__(self, f: _Prancha, q: _Quadro, x_min: float = -math.inf, y_min: float = -math.inf, contorna: Polygon | None = None):
        self.f, self.x_min, self.y_min = f, x_min, y_min
        self.postas: list = []                              # caixas dos textos
        self.setas: list[LineString] = []
        self.pontas: list[tuple[float, float]] = []         # onde já chega ou vai chegar uma seta
        self.riscos, self.textos = [], []
        for o in f.objetos:
            if o.anotacao is not None and o.anotacao.tipo == "Texto":
                a = o.anotacao
                self.textos.append(_caixa_do_texto(np.array(a.pontos[0]) / f.m, a.texto, a.altura_texto / 10, math.degrees(a.angulo)))
            else:
                p = o.primitiva
                pts = [(x / f.m, y / f.m) for x, y in (p.pontos if p is not None else o.anotacao.pontos)]
                if p is not None and p.raio:
                    self.riscos.append(Point(pts[0]).buffer(p.raio / f.m).exterior)
                elif len(pts) > 1:
                    self.riscos.append(LineString([*pts, pts[0]] if p is None or p.fechada else pts))
        cascas = [c for x in {id(t.solido): t.solido for t in q.vista.tracos}.values() for v in x.partes if (c := _casca(q.vista, v)) is not None]
        self.pecas = unary_union([Polygon([q.em(c) for c in x.exterior.coords]) for x in cascas] + [Polygon([q.em(c) for c in p.exterior.coords])
                                 for a in q.vista.cortadas for p in getattr(a, "geoms", [a])])
        self.arvore = shapely.STRtree(self.riscos)
        self.contorna = contorna

    def _livres(self, caixas, folga: float = FOLGA_DA_ETIQUETA) -> np.ndarray:
        """Quais das caixas não tocam em peça, traço, cota nem outra etiqueta."""
        larga = shapely.buffer(caixas, folga, cap_style="square", join_style="mitre")
        b = shapely.bounds(larga)
        ok = (b[:, 0] >= self.x_min) & (b[:, 1] >= self.y_min) & ~shapely.intersects(larga, self.pecas)
        ok[np.unique(self.arvore.query(larga, predicate="intersects")[0])] = False
        for x in (*self.textos, *self.postas, *self.setas):
            ok &= ~shapely.intersects(larga, x)
        return ok

    def _na_barra(self, c: _Chamada) -> bool:
        """Junto da barra, na direção dela e por fora."""
        l = largura(c.texto)
        for reta in sorted(c.ao_longo, key=lambda r: -r.length):
            a, b = np.array(reta.coords[0]), np.array(reta.coords[-1])
            em_pe = abs((b - a)[0]) < 0.01 * reta.length
            if (b - a)[1] < 0 if em_pe else (b - a)[0] < 0:
                a, b = b, a                                 # lê-se da esquerda para a direita, ou de baixo para cima
            comp = float(np.linalg.norm(b - a))
            if comp < l + 0.3:
                continue
            u = (b - a) / comp
            n, graus = np.array([-u[1], u[0]]), math.degrees(math.atan2(u[1], u[0]))
            onde = [a + t * (comp - l) * u + lado * n for t in (0.5, 0.25, 0.75, 0.1, 0.9) for lado in (0.1, -0.1 - pd.T)]
            caixas = np.array([_caixa_do_texto(p, c.texto, pd.T, graus) for p in onde])
            livres = self._livres(caixas, 0.04)
            if livres.any():
                k = int(np.argmax(livres))
                self.f.texto(vd.N_TEXTOS, c.texto, tuple(onde[k]), pd.T, graus)
                self.postas.append(caixas[k])
                return True
        return False

    def _lugar(self, c: _Chamada) -> tuple:
        """O lugar livre com a seta mais curta e que menos cruza o desenho: (canto, para a direita, comprimento, alvo, quantos textos e setas ela risca). Fica reservado."""
        l, baixo, cima = (largura(c.texto) + 0.05, 0.0, 0.06 + pd.T) if c.solda is None else (2.0 + largura(c.solda.nota) - largura("TIP.") if c.solda.nota else 1.25, 0.3, 0.55 if c.solda.topo else 0.3)
        k, s, v, a, comp = (x.ravel() for x in np.meshgrid(np.arange(len(c.alvos)), (1, -1), (1, -1), _ANGULOS, _COMPRIMENTOS, indexing="ij"))
        alvo = np.array(c.alvos)[k]
        em = alvo + np.stack([s * np.cos(a), v * np.sin(a)], axis=1) * comp[:, None]
        caixas = shapely.box(np.minimum(em[:, 0], em[:, 0] + s * l), em[:, 1] - baixo, np.maximum(em[:, 0], em[:, 0] + s * l), em[:, 1] + cima)
        setas = shapely.linestrings(np.stack([em, alvo], axis=1))
        ok = self._livres(caixas)
        limpa = ok.copy()
        for x in (*self.textos, *self.postas, *self.setas):
            limpa &= ~shapely.intersects(setas, x)
        fica = np.flatnonzero(limpa if limpa.any() else ok if ok.any() else np.ones(len(ok), bool))
        cruza = np.bincount(self.arvore.query(setas[fica], predicate="crosses")[0], minlength=len(fica))
        custo = comp[fica] + 0.35 * cruza + 0.5 * np.abs(a[fica] - _ANGULOS[0])
        if not limpa.any():                                 # nenhuma livre de todo: a que risca menos textos
            for x in (*self.textos, *self.postas):
                custo += 3.0 * shapely.intersects(setas[fica], x)
        if c.solda is None:                                 # cada seta num ponto só dela
            for x in self.pontas:
                custo += 2.0 * (np.hypot(*(alvo[fica] - x).T) < 0.4)
            if self.contorna is not None:                   # a seta que só quer chegar à borda dele entra pouco
                custo += 4.0 * (shapely.length(shapely.intersection(setas[fica], self.contorna)) > 0.3)
        n = fica[int(np.argmin(custo))]
        riscados = 0 if limpa.any() else sum(bool(shapely.intersects(setas[n], x)) for x in (*self.textos, *self.postas, *self.setas))
        self.postas.append(caixas[n])
        self.setas.append(setas[n])
        self.pontas.append(c.alvos[k[n]])
        return tuple(map(float, em[n])), bool(s[n] > 0), l, c.alvos[k[n]], riscados

    def _desenhar(self, c: _Chamada, em: tuple[float, float], direita: bool, l: float, alvo) -> None:
        if c.solda is not None:
            _simbolo_de_solda(self.f, alvo, em, c.solda, direita)
            return
        x, y = em
        self.f.seta(em, alvo)
        self.f.linha(vd.N_TEXTOS, em, (x + (l if direita else -l), y))
        self.f.texto(vd.N_TEXTOS, c.texto, (x + 0.02 if direita else x - l + 0.03, y + 0.06), pd.T)

    def por(self, chamadas: list[_Chamada]) -> None:
        """Na ordem dada; quando uma seta acaba riscando outra etiqueta, na que risca menos entre ela, as soldas antes e de trás para a frente."""
        self.pontas += [c.alvos[0] for c in chamadas if c.solda is not None]
        if self.contorna is not None:                       # as barras só têm um lado para as chamadas: vão antes da chapa
            chamadas = sorted(chamadas, key=lambda c: not c.ao_longo)
        lista = [c for c in chamadas if not (c.ao_longo and self._na_barra(c))]
        antes, melhor = (list(self.postas), list(self.setas), list(self.pontas)), None
        for ordem in (lista, sorted(lista, key=lambda c: c.solda is None), lista[::-1]):
            self.postas, self.setas, self.pontas = map(list, antes)
            lugares = [(c, *self._lugar(c)) for c in ordem]
            riscados = sum(x[-1] for x in lugares)
            if melhor is None or riscados < melhor[0]:
                melhor = riscados, lugares, (self.postas, self.setas, self.pontas)
            if not riscados:
                break
        _, lugares, (self.postas, self.setas, self.pontas) = melhor
        for c, em, direita, l, alvo, _n in lugares:
            self._desenhar(c, em, direita, l, alvo)

    def largura(self) -> tuple[float, float]:
        """De que x a que x vai o desenho todo até aqui."""
        b = shapely.bounds(np.array([*self.riscos, *self.textos, *self.postas]))
        return float(b[:, 0].min()), float(b[:, 2].max())


def _contorno(q: _Quadro, nomes) -> list[LineString]:
    """As retas do contorno das peças `nomes`, no papel: as que se veem ou, se nenhuma, as escondidas."""
    for oculta in (False, True):
        retas = [LineString([q.em(a), q.em(b)]) for t in q.vista.tracos if t.solido.nome in nomes and t.oculta is oculta
                 for x in _linhas(t.linha.difference(q.ruptura)) for a, b in pairwise(x.coords)]
        if retas:
            return retas
    return []


def _alvos(retas: list[LineString]) -> list[tuple[float, float]]:
    """Onde a seta pode chegar: pontos das retas mais compridas."""
    maior = max((r.length for r in retas), default=0.0)
    return [r.interpolate(t, normalized=True).coords[0] for r in retas if r.length > 0.5 * maior for t in (0.5, 0.2, 0.8)]


def perfis_dos(p: lt.Parametros) -> dict[str, str]:
    """A designação de cada barra, para as chamadas."""
    r = {b.nome: b.secao.nome for b in (p.pilar, p.viga) if b is not None}
    if lt.banzo_parafusado(p):
        r[p.pilar.nome] = f"2 {p.pilar.secao.nome}"
    if p.viga is not None:
        r[f"{p.viga.nome}{lt.OUTRO}"] = ass.outra_viga(p).secao.nome if p.assento is not None and p.assento.duas else (p.outra or p).viga.secao.nome
    if p.contra is not None and p.contra.segunda is not None:
        r[p.contra.segunda.nome] = p.contra.segunda.secao.nome
    if p.emenda is not None and p.emenda.barra == emc.L_MEIO:
        r = {nome: f"2 {p.viga.secao.nome}" for nome in r}
    for lado, q in (("", p), (lt.OUTRO, p.outra)):
        r |= {d.barra.nome + lado: f"{'2 ' if d.pecas == 2 else ''}{d.barra.secao.nome}" for d in (q.diagonais if q else ())}
    return r


def _etiquetas_das_pecas(g: lm.Ligacao, q: _Quadro, lista: list[Posicao], perfis: dict[str, str]) -> list[_Chamada]:
    """As das chapas, das soldas e das barras, nesta ordem: primeiro as que têm menos onde ficar."""
    r = []
    maos = sum(p.nome == "Cantoneira" for p in lista) > 1
    for p in lista:
        existem = [n for n in p.pecas if any(o.nome == n for o in g.pecas)]
        if alvos := _alvos(_contorno(q, p.pecas)):
            maos_dela = maos and p.nome == "Cantoneira" and p.n == 1 and bool(existem) and not g.peca(existem[0]).barra.startswith((ass.ASSENTO, ass.TRAVA))  # a que serve dos dois lados do apoio não tem frente nem trás
            onde = "" if not maos_dela else " (atrás)" if g.peca(existem[0]).poligonos[0][:, 1].mean() > 0 else " (na frente)"
            r.append(_Chamada(alvos, f"{p.marca} - {p.na_etiqueta}{onde}"))
    soldas = [_Chamada([q.de(x) for x in c.pontos or (c.ponto,)], solda=c) for c in cordoes(g)]
    r = [c for c in soldas if c.solda.pontos] + r + [c for c in soldas if not c.solda.pontos]
    soltas = {e.barra for e in (g.extremos if _o_banzo_acaba(g) else _na_chapa_de_no(g))} or set(g.contraventos)          # na treliça, a furação e as notas chamam cada barra pelo nome
    dos_dois = g.contraventos if len({b.endswith(lt.OUTRO) for b in g.contraventos}) > 1 else ()                    # com muitas chamadas, as diagonais escolhem primeiro
    for barra, nome in perfis.items():
        if retas := _contorno(q, [p.nome for p in g.pecas if p.barra == barra]):
            u = next(e.eixos[0] for e in g.extremos if e.barra == barra)
            inclina = f"  i = {_num(100 * abs(u[2] / u[0]))} %" if 1e-3 < abs(u[2]) < 0.9 and barra not in soltas else ""
            c = _Chamada(_alvos(retas), f"{barra} - {_curto(nome)}" if barra in soltas else _curto(nome) + inclina, ao_longo=retas)
            r.insert(0, c) if barra in dos_dois else r.append(c)
    return r


def _etiquetas_dos_parafusos(g: lm.Ligacao, q: _Quadro, na_chapa_de_no: bool | None = None) -> list[_Chamada]:
    """`na_chapa_de_no`: só os dela ou, falso, só os outros."""
    grupos: dict[tuple, list] = {}
    dos_dois = any(e.barra.endswith(lt.OUTRO) and not e.preso for e in g.extremos)
    na_vista = {t.solido.nome for t in q.vista.tracos}
    for b in g.parafusos:
        if na_chapa_de_no is not None and any(n.startswith(lt.CHAPA_DE_NO) for n in b.pecas) is not na_chapa_de_no or g.contraventos and b.nome not in na_vista:
            continue
        if dos_dois and b.nome not in na_vista:             # cada corte conta os do lado dele
            continue
        grupos.setdefault((b.d, b.classe, comprimento_do_parafuso(aperto(g, b), b.d)), []).append(b)
    r = []
    for (d, classe, l), bs in grupos.items():
        if alvos := _alvos(_contorno(q, [b.nome for b in bs])):
            r.append(_Chamada(alvos, f"{len(bs)}x {lig.classe(classe).nome} ø {bitola(d)} x {l}"))
    if g.base is not None and g.base.chumbadores and na_chapa_de_no is not True and (alvos := _alvos(_contorno(q, [c.nome for c in g.base.chumbadores]))):
        r.append(_Chamada(alvos, f"{len(g.base.chumbadores)}x Chumbador ø {bitola(g.base.chumbadores[0].d)}"))
    return r


def _marcar_corte(f: _Prancha, q: _Quadro, ponto, vista: Vista, letra: str = "A", meia: float = 0.9, reta: float = 0.99, limpo: bool = False, alem: float = 0.0, cotas: float = 0.0) -> None:
    """A letra e a seta do sentido da vista, nas duas pontas do plano de corte. `meia`: cm, do ponto a elas no corte inclinado; `reta`: o cosseno a partir do qual ele é
    tomado por reto; `limpo`: só serve lugar sem traços; `alem`: cm que a marca a prumo se afasta do desenho, para livrar a de outro corte."""
    d = np.array(q.vista.no_papel(vista.fundo))             # para onde se olha
    t = np.array([-d[1], d[0]])
    p = np.array(q.de(ponto))
    x0, y0, x1, y1 = q.limites()
    if abs(d[0]) > reta:                                    # fora do desenho todo
        baixo, cima = y0 - 0.25 - alem, y1 + 0.25 + alem
        while cima < y1 + 2 + alem and not f.livre(p[0] - 0.4, cima - 0.15, p[0] + 0.15, cima + 0.95):    # na viga de apoio, a cota da folga fica logo ali
            cima += 0.15
        pontas = [np.array([p[0], baixo]), np.array([p[0], cima])]
    elif abs(d[1]) > reta:
        pontas = [np.array([x0 - 0.25 - cotas, p[1]]), np.array([x1 + 0.25, p[1]])]
    else:
        pontas = [p - meia * t, p + meia * t]
    for a in pontas:
        fora = t if (a - p) @ t > 0 else -t
        reto = abs(d[0]) > reta or abs(d[1]) > reta
        if reto:
            fora = (a - p) / np.linalg.norm(a - p)
        if not reto:                                        # no corte inclinado, afasta-se até a letra e a seta caírem num lugar livre
            lugares = [a + 0.25 * k * fora for k in range(13)]
            livre = lambda x, vago: vago(*(x + 0.82 * fora - 0.15), *(x + 0.82 * fora + 0.15)) and vago(*(x + 0.42 * fora + 0.13 * d - 0.2), *(x + 0.42 * fora + 0.13 * d + 0.2))  # noqa: B023, E731
            sem_nada = [x for x in lugares if (reta > 0.99 or limpo) and livre(x, f.sem_tracos) and (not limpo or livre(x, f.livre))]                 # em cima do pilar não há lugar sem traços
            a = next(iter(sem_nada or [x for x in lugares if livre(x, f.livre)]), lugares[-1])
        b = a + 0.6 * fora
        f.linha(vd.N_TEXTOS, tuple(a), tuple(b))
        f.cheia([tuple(b), tuple(b - 0.36 * fora), tuple(b - 0.18 * fora + 0.32 * d)])
        f.ao_centro(letra, tuple(b + 0.22 * fora + np.array([0, -0.12])), 0.25)


def _montante_na_frente(g: lm.Ligacao, q: _Quadro) -> Polygon | None:
    """No papel, o perfil que recebe a chapa de nó na alma: na elevação, a mesa dele fica na frente da chapa."""
    presas = {e.barra for e in g.extremos if e.preso}
    if not any(s.de == lt.CHAPA_DE_NO and g.peca(s.na).barra in presas for s in g.soldas):
        return None
    cantos = np.array([c for p in g.pecas if p.barra in presas for pol in p.poligonos for c in pol])
    if cantos[:, 0].max() < g.peca(lt.CHAPA_DE_NO).poligonos[0][:, 0].min() + 0.01:
        return None
    papel = [q.de(c) for c in cantos]
    return shapely.box(*np.min(papel, axis=0), *np.max(papel, axis=0))
def _cotar_as_barras(f: _Prancha, g: lm.Ligacao, q: _Quadro, barras: list[lm.Extremo], parafusado: bool = False, cruzam: bool = False) -> None:
    """O eixo de cada barra a partir do encontro dos eixos, a distância até ela e o ângulo."""
    riscos = unary_union([LineString([q.em(x) for x in c.coords]) for t in q.vista.tracos for c in _linhas(t.linha)])

    def longe(a, b, n) -> float:
        """O afastamento em que o número da cota não cai em cima de traço nem de outro número: atrás dela está o banzo."""
        def suja(s: float, tracos: bool) -> bool:
            c = Point((np.array(a) + b) / 2 + (s + 0.12) * n).buffer(0.26)
            return c.intersects(riscos) or not f.livre(*c.bounds) or tracos and not f.sem_tracos(*c.bounds)
        return next((s for tracos in ((True, False) if cruzam else (False,)) for s in np.arange(0.4 if cruzam else 0.9, 3.0, 0.15) if not suja(s, tracos)), 0.9)

    for e in barras:
        u, dela, pt = e.eixos[0], [p for p in g.pecas if _e_da_barra(g, p, e.barra)], np.asarray(e.aplicacao, float)
        comeco = min(float((c - pt) @ u) for p in dela for pol in p.poligonos for c in pol)
        a, b, c = q.de(pt), q.de(pt + comeco * u), q.de(e.origem)
        f.eixo(a, c)
        n = np.array(q.vista.no_papel(e.eixos[2])) * (1 if u[2] >= 0 else -1)
        if comeco > 1e-3 or comeco < -1e-3 and not _no_ar(g):                        # o nó pode cair na própria ponta da barra
            f.cota(a, b, tuple(n), _mm(abs(comeco)), nivel=ec.NIVEL_COTAS, afastamento=longe(a, b, n) if parafusado or cruzam else 0.9)
        if not (g.contraventos or g.deitada or _no_ar(g)):
            if min(abs(u[0]), abs(u[2])) > 0.01:
                _inclinacao(f, c, (u[0], u[2]))
            continue
        graus = math.degrees(math.atan2(u[2], u @ q.vista.direita))
        graus = min(abs(graus), 180 - abs(graus))
        if graus > 0.5:
            f.texto(vd.N_TEXTOS, f"{_num(abs(graus))}°", (c[0] + 0.35, c[1] - 0.1), pd.T)


def _cotar_o_canto(f: _Prancha, g: lm.Ligacao, q: _Quadro) -> None:
    """A chapa de nó do contraventamento: quanto ela corre no pilar, da face da viga ou da placa de base, e as diagonais."""
    if not g.contraventos:
        return
    lado, feitas = _de_lado(g), []
    chapas = sorted((p for p in g.pecas if p.nome.startswith(lt.CHAPA_DE_NO)), key=lambda p: float(p.poligonos[0][:, :2].sum()))        # as da esquerda primeiro
    a_esquerda = chapas[0].poligonos[0].mean(axis=0) @ lado < 0
    for p in chapas:
        soldas = {s.na: s for s in g.soldas if s.de == p.nome}
        no_pilar, na_viga = (next(s for s in soldas.values() if bool(abs(s.a[2] - s.b[2]) > 1e-6) is em_pe) for em_pe in (True, False))
        x0, z0 = no_pilar.a @ lado, na_viga.a[2]
        fim = max((no_pilar.a[2], no_pilar.b[2]), key=lambda z: abs(z - z0))
        a, b = q.em((x0, z0)), q.em((x0, fim))
        medida = (round(z0, 5), round(fim, 5))
        if medida in feitas:                                # a mesma dos dois lados do pilar
            continue
        feitas.append(medida)
        da_direita = a_esquerda and p.poligonos[0].mean(axis=0) @ lado > 0
        x, para = (q.limites()[2], 1) if da_direita else (q.limites()[0], -1)
        f.cota((x, min(a[1], b[1])), (x, max(a[1], b[1])), (para, 0), _mm(abs(fim - z0)), nivel=ec.NIVEL_COTAS, afastamento=1.45 if da_direita and g.base is not None else 0.45)
    barras = [e for e in g.extremos if e.barra in g.contraventos]
    _cotar_as_barras(f, g, q, barras, cruzam=len({e.eixos[0] @ lado > 0 for e in barras}) > 1)              # dos dois lados, as cotas se cruzam no pilar


def _cotar_a_planta(f: _Prancha, g: lm.Ligacao, q: _Quadro) -> None:
    """A chapa em volta do pilar: do eixo dele à chapa, o recorte e até onde ela corre em cada viga."""
    chapa = np.concatenate(g.peca(lt.CHAPA_DE_NO).poligonos)
    x0, y0, *_ = q.limites()
    for eixo, fixo, lado in ((0, y0, (0, -1)), (2, x0, (-1, 0))):
        na_viga = next(s for s in g.soldas if s.de == lt.CHAPA_DE_NO and abs((s.b - s.a)[eixo]) > 1e-3)
        borda = chapa[np.abs(chapa[:, 2 - eixo] - na_viga.a[2 - eixo]) < 1e-4][:, eixo]
        em = lambda c: q.em((c, c))[0 if eixo == 0 else 1]  # noqa: B023, E731
        f.cadeia([em(c) for c in (0.0, float(borda.min()), float(borda.max()))], fixo, lado, 0.45, 10.0 * ESCALA)


def _cotas_da_elevacao(f: _Prancha, g: lm.Ligacao, q: _Quadro) -> float:
    """A folga entre a viga e o apoio; na treliça, a chapa e as barras a partir do encontro dos eixos; na base, embutimento, argamassa e bloco. Devolve o x da borda
    de onde parte a cadeia da esquerda."""
    k, borda = 10.0 * ESCALA, q.limites()[0]
    if g.base is not None:
        b = g.base
        en, x = b.argamassa / 1000, q.em((b.faces(bp.ALEM_DA_PLACA)[1 if _de_lado(g) @ X else 3] / 1000, 0))[0]
        ys = [q.em((0, z))[1] for z in (-en - b.altura / 1000, -en - b.chumbadores[0].embutimento / 1000 if b.chumbadores else -en, -en, 0.0)]
        f.cadeia(ys, x, (1, 0), 0.45, k)
        f.cadeia([ys[0], ys[2]], x, (1, 0), 0.95, k)
        _cotar_o_canto(f, g, q)
        return borda
    soltas = [e for e in g.extremos if not e.preso and e.barra not in g.contraventos]
    if _emenda_de_pilar(g):
        _cotar_a_emenda(f, g, q)
        return borda
    if g.deitada:
        _cotar_a_planta(f, g, q)
        _cotar_as_barras(f, g, q, soltas, True)
        return borda
    if _tem_chapa_de_no(g):
        chapa, soltas, canto = g.peca(lt.CHAPA_DE_NO).poligonos[0], _na_chapa_de_no(g), _e_canto(g)
        presas = {e.barra for e in g.extremos if e.preso}
        parafusado = not canto and any(g.peca(k).barra in presas for b in g.parafusos for k in b.pecas)          # a chapa no banzo de duas peças
        entre_mesas = not canto and _montante_na_frente(g, q) is not None
        if canto:                                           # a chapa de nó até a de topo, e a de topo
            topo = _encontro(g)[0].poligonos[0][:, 2]
            f.cadeia([q.em((0, z))[1] for z in (chapa[:, 2].min(), topo.min(), topo.max())], q.limites()[0], (-1, 0), 0.45, k)
        elif not parafusado:
            zs, topo = (chapa[:, 2].min(), 0.0, chapa[:, 2].max()), max(c[2] for p in g.pecas if p.barra in presas for pol in p.poligonos for c in pol)
            f.cadeia([q.em((0, z))[1] for z in zs], q.limites()[0], (-1, 0), 0.45, k)
            if len([e for e in g.extremos if e.preso]) == 1 and not g.cortado:                                        # o montante que acaba no nó
                f.cadeia([q.em((0, z))[1] for z in (zs[-1], topo)], q.limites()[0], (-1, 0), 0.95, k)
        pt = np.asarray(soltas[0].aplicacao, float)         # o encontro dos eixos
        face, pe = float(chapa[:, 0].min()), q.em((0, float(chapa[:, 2].min())))[1]
        if abs(face - pt[0]) > 1e-3 and not entre_mesas and not _no_ar(g):        # na alma seria só meia espessura dela
            f.cota((q.de(pt)[0], pe), (q.em((face, 0))[0], pe), (0, -1), _mm(abs(face - pt[0])), nivel=ec.NIVEL_COTAS, afastamento=0.6)
        _cotar_as_barras(f, g, q, soltas, parafusado or entre_mesas)
        f.eixo((q.de(pt)[0], q.em((0, pt[2] - 0.02))[1]), (q.de(pt)[0], q.em((0, pt[2] + 0.02))[1]))
        if parafusado:                                      # as cotas das barras passam para trás do banzo
            borda = min(borda, *(o.anotacao.pontos[0][0] / f.m for o in f.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"))
            f.cadeia([q.em((0, z))[1] for z in (chapa[:, 2].min(), 0.0, chapa[:, 2].max())], borda, (-1, 0), 0.9 if _o_banzo_acaba(g) else 0.45, k)
        return borda
    if _no_ar(g):
        _cotar_as_barras(f, g, q, soltas)
        return borda
    for m in g.pecas:                                       # o comprimento da mísula, da chapa à ponta
        if m.nome in po.partes_da_misula(g) and abs(m.normal[1]) < 0.5:
            chapa = next(g.peca(s.na) for s in g.soldas if s.de == m.nome and s.nome.endswith("na chapa, por fora"))
            cantos, n = np.concatenate(m.poligonos), chapa.normal
            longe = (cantos - chapa.poligonos[0][0]) @ n
            canto, ponta = cantos[np.argmin(np.abs(longe))], cantos[np.argmax(np.abs(longe))]
            para = canto - ponta - ((canto - ponta) @ n) * n
            la = canto + ((ponta - canto) @ n) * n
            f.cota(q.de(canto), q.de(la), tuple(np.array(q.vista.no_papel(para)) / np.linalg.norm(para)), _mm(float(np.linalg.norm(la - canto))), nivel=ec.NIVEL_COTAS, afastamento=0.45)
    _cotar_o_canto(f, g, q)
    if g.encontro is None:
        for e in soltas:
            _cotar_a_folga(f, g, q, e)
            _cotar_a_chapa_da_alma(f, g, q, e)
    return borda


def _cotar_a_emenda(f: _Prancha, g: lm.Ligacao, q: _Quadro) -> None:
    """À esquerda, as talas da mesa a partir das pontas dos pilares; ou as chapas de topo."""
    zs = lambda ps: [float(c[2]) + s * p.t / 2 * abs(p.normal[2]) for p in ps for pol in p.poligonos for c in pol for s in (-1, 1)]  # noqa: E731
    pontas = [min(zs(p for p in g.pecas if p.barra == e.barra)) if not e.preso else max(zs(p for p in g.pecas if p.barra == e.barra)) for e in g.extremos]
    if _topo_na_obra(g) and not any(p.grupo == lm.CHAPA for p in g.pecas):                                       # só os dois tubos, soldados de topo
        return
    chapas = zs(p for p in g.pecas if p.grupo == lm.CHAPA and (p.nome.startswith(("Tala de fora", "Tala de dentro", "Chapa, ", "Orelha ")) or abs(p.normal[2]) > 0.9))
    if abs(pontas[0] - pontas[1]) < 1e-3 or any(p.nome == emd.CHAPA_DE_CIMA for p in g.pecas):                   # encostadas: a fresta é só da malha
        pontas = [0.0]
    if orelhas := [zs([p]) for p in g.pecas if p.nome.startswith("Orelha ")]:                                  # e o recuo delas até a ponta do pilar
        pontas += [f(z) for z, f in ((max(orelhas, key=max), min), (min(orelhas, key=min), max))]
    f.cadeia([q.em((0, z))[1] for z in (min(chapas), *sorted(pontas), max(chapas))], q.limites()[0], (-1, 0), 0.45, 10.0 * ESCALA)


def _cotar_os_livres(f: _Prancha, g: lm.Ligacao, q: _Quadro) -> None:
    """Onde cada enrijecedor livre encosta nas mesas, medido da ponta da barra ou, na que recebe a ligação, do eixo dela. A cota corre por fora da mesa."""
    onde: dict[str, tuple[lm.Peca, set]] = {}
    for s in g.soldas:
        mesa = g.peca(s.na)
        if s.de.startswith(ll.NOME) and mesa.grupo == lm.PERFIL and not mesa.nome.endswith(" alma"):
            onde.setdefault(mesa.nome, (mesa, set()))[1].add(tuple(np.round(s.a, 5)))
    feitos = set()
    for mesa, pontos in onde.values():
        pontas = [e for e in g.extremos if e.barra == mesa.barra]
        d = np.asarray(pontas[0].eixos[0], float)
        if max(abs(q.vista.fundo @ mesa.normal), abs(q.vista.fundo @ d)) > 0.01:   # a barra de topo ou deitada na vista
            continue
        cantos = np.concatenate(mesa.poligonos)
        ref = 0.0 if len(pontas) > 1 else float((cantos @ d).min())
        lugares = sorted({round(float(d @ x), 4) for x in map(np.array, pontos)} | {round(ref, 4)})
        if (chave := (mesa.barra, tuple(lugares))) in feitos:
            continue
        feitos.add(chave)
        alma = g.peca(f"{mesa.barra} alma").poligonos[0].mean(axis=0)
        fora = mesa.normal * (1 if mesa.normal @ (cantos[0] - alma) > 0 else -1)
        base = cantos[0] - (cantos[0] @ d) * d + mesa.t / 2 * fora
        if len(pontas) > 1:                                 # o eixo de onde se mede, de face a face da barra
            outra = -2 * float((cantos[0] - alma) @ fora) * fora
            f.eixo(q.de(base), q.de(base + outra))
        n = np.array(q.vista.no_papel(fora))
        for a, b in pairwise(lugares):
            if b - a > 1e-3:
                f.cota(q.de(base + a * d), q.de(base + b * d), tuple(n / np.linalg.norm(n)), _mm(b - a), nivel=ec.NIVEL_COTAS, afastamento=0.5)


def _cotar_a_chapa_da_alma(f: _Prancha, g: lm.Ligacao, q: _Quadro, e: lm.Extremo) -> None:
    """O reforço da alma recortada: a altura dele e quanto fica de cada face da viga."""
    chapa = next((p for p in g.pecas if p.nome.startswith(lt.CHAPA_DA_ALMA) and p.nome.endswith(lt.OUTRO) == e.barra.endswith(lt.OUTRO)), None)
    if chapa is None:
        return
    cantos, para = chapa.poligonos[0], 1 if e.eixos[0][0] > 0 else -1
    if _sobe(e):                                            # no esquadro da viga, na ponta das chapas
        u, n = e.eixos[0], e.eixos[2]
        fora = lambda m: 1 if (m.poligonos[0][0] - e.origem) @ n > 0 else -1  # noqa: E731
        vs = sorted([*(float(n @ m.poligonos[0][0]) + fora(m) * m.t / 2 for m in g.pecas if m.barra == e.barra and abs(m.normal @ n) > 0.99), float(min(cantos @ n)), float(max(cantos @ n))])
        s = float(max(cantos @ u))
        for a, b in ((vs[1], vs[0]), *pairwise(vs[1:])):    # o número que não cabe sai para fora da peça
            f.cota(q.de(s * u + a * n), q.de(s * u + b * n), tuple(q.vista.no_papel(u)), _mm(abs(b - a)), nivel=ec.NIVEL_COTAS, afastamento=0.45)
        return
    ponta = cantos[np.argmax(para * cantos[:, 0])]
    faces = [float(z) + s * m.t / 2 for m in g.pecas if m.barra == e.barra and abs(m.normal[2]) > 0.9
             for s, z in ((1 if m.poligonos[0][0][2] > cantos[:, 2].mean() else -1, m.poligonos[0][0][2]),)]
    f.cadeia([q.em((0, z))[1] for z in (*faces, cantos[:, 2].min(), cantos[:, 2].max())], q.em((float(ponta[0]), 0))[0], (para, 0), 0.45, 10.0 * ESCALA)


def _cotar_a_folga(f: _Prancha, g: lm.Ligacao, q: _Quadro, e: lm.Extremo) -> None:
    """Da viga ao apoio, por cima dela."""
    s = 1.0 if e.origem[0] > 0 else -1.0
    dela = [p for p in g.pecas if p.barra == e.barra]
    x0 = min(s * float(c[0]) for p in dela for pol in p.poligonos for c in pol)
    z1 = max(float(c[2]) + p.t / 2 for p in dela for pol in p.poligonos for c in pol)
    em_cima = {o.barra for o in g.extremos if not o.preso} if _por_cima(g) and any(a.endswith("mesa inferior") and (b in DOS_DOIS_LADOS or b.endswith("mesa superior")) for a, b in g.contatos) else None     # o apoio passa por baixo: só há folga entre as vigas
    antes = [(float((s * p.poligonos[0][:, 0]).max()) + (abs(p.normal[0]) * p.t / 2 if abs(p.normal[0]) > 0.9 else 0.0), p) for p in g.pecas
             if p.barra != e.barra and (em_cima is None or p.barra in em_cima)]
    antes = [(x, p) for x, p in antes if x <= x0 + 1e-6 and p.grupo == lm.PERFIL]
    if em_cima and lt.OUTRO in e.barra:
        return                                              # basta uma cota, a da outra
    if _viga_em_viga(g):                                    # por cima da mais alta de todas
        z1 = max([z1, *(float(c[2]) + p.t / 2 for _, p in antes for pol in p.poligonos for c in pol)])
    z1 = max([z1, *(float(c[2]) for p in g.pecas if p.barra == ass.TRAVA for pol in p.poligonos for c in pol)])         # e da cantoneira que fica em cima da viga
    soldada = any(x.de in {p.nome for p in dela} and not lm.de_borda(g, x) for x in g.soldas) or any(p.nome.startswith(lt.CHAPA_DA_ALMA) for p in g.pecas)      # ou pelas chapas da alma
    if antes and not soldada and 1e-3 < x0 - max(x for x, _ in antes) < 0.05:
        a, b = sorted((q.em((s * max(x for x, _ in antes), z1)), q.em((s * x0, z1))))
        texto = _mm(x0 - max(x for x, _ in antes))
        dos_dois = len({b.endswith(lt.OUTRO) for b in g.contraventos}) > 1
        if g.contraventos:                                  # a diagonal ocupa o lado da viga: o número vai para o do pilar
            alturas = [0.4, *np.arange(0.2, 1.21 if not dos_dois else 2.5, 0.05)]
            cabe = lambda c: all(v(*c.insercao, c.insercao[0] + largura(texto, c.altura), c.insercao[1] + c.altura) for v in (f.sem_tracos, f.livre))  # noqa: E731
            c = next((c for h in alturas if cabe(c := ec.em_tracos(a, b, (0, 1), texto, 0.1, afastamento=float(h), fora="a"))),
                     ec.em_tracos(a, b, (0, 1), texto, 0.1, afastamento=0.4, fora="a"))
            for r, t in c.linhas:
                f.linha(ec.NIVEL_COTAS, r, t)
            f.texto(ec.NIVEL_COTAS, texto, c.insercao, c.altura, c.angulo)
        else:
            f.cota(a, b, (0, 1), texto, nivel=ec.NIVEL_COTAS, afastamento=0.4 if s > 0 else 0.75)


def _so_da_barra(g: lm.Ligacao, corpos: list[Solido]) -> list[Solido]:
    """No corte da chapa de nó, só a primeira barra, a chapa e os parafusos dela."""
    barra = _na_chapa_de_no(g)[0].barra
    dela = {p.nome for p in g.pecas if p.barra == barra or _e_da_barra(g, p, barra) or p.nome == lt.CHAPA_DE_NO or _no_ar(g) and not _tem_chapa_de_no(g)}
    dela |= {b.nome for b in g.parafusos if (dela - {lt.CHAPA_DE_NO}) & set(b.pecas)}
    return [c for c in corpos if c.nome in dela]


def _so_do_lado(g: lm.Ligacao, corpos: list[Solido], outro: bool) -> list[Solido]:
    """O apoio e a viga de um lado dele, com as chapas e os parafusos dela."""
    if not any(e.barra.endswith(lt.OUTRO) and not e.preso for e in g.extremos):
        return corpos
    fora = {p.nome for p in g.pecas if (p.grupo == lm.CHAPA or p.barra.startswith(tuple(e.barra for e in g.extremos if not e.preso))) and (lt.OUTRO in p.nome) is not outro}
    apoio = {e.barra for e in g.extremos if e.preso}
    fora -= {p.nome for p in g.pecas if p.barra in apoio or p.nome.startswith(DO_PILAR)}
    fora -= set(DOS_DOIS_LADOS)
    for b in g.parafusos:
        if not any((lt.OUTRO in n) is outro for n in b.pecas if g.peca(n).barra not in apoio and n not in DOS_DOIS_LADOS):
            fora.add(b.nome)
    return [c for c in corpos if c.nome not in fora]


def _cotas_do_corte(f: _Prancha, g: lm.Ligacao, q: _Quadro, outro: bool = False) -> float:
    """A posição da barra cortada nas chapas, à esquerda e, na planta da base, embaixo também. Devolve quanto as cotas ocupam."""
    if _tem_chapa_de_no(g) and (g.encontro is None or outro) or _no_ar(g):          # no canto da treliça, o corte B-B
        barra = _na_chapa_de_no(g)[0].barra
        if tubo := next((t for t in g.tubos if t.barra == barra), None):
            _cotas_do_tubo_cortado(f, g, q, tubo)
        return 0.0
    k, v = 10.0 * ESCALA, q.vista
    if g.base is not None:
        b = g.base
        perfil = max(v.cortadas, key=lambda a: a.area).bounds
        inteiro, visto, ocupam = b.faces(), b.faces(bp.ALEM_DA_PLACA), []
        for i, (lado, fixo) in enumerate((((-1, 0), visto[0] / 1000), ((0, -1), visto[2] / 1000))):
            j = 1 - i
            placa = (b.lx, b.ly)[j] / 2000
            faces = [k / 1000 for k, m in zip(inteiro[2 * j:2 * j + 2], visto[2 * j:2 * j + 2]) if abs(k - m) < 0.5]          # a face que o desenho corta fica sem cota
            em = lambda c: q.em((0, c))[1] if i == 0 else q.em((c, 0))[0]  # noqa: B023
            onde = q.em((fixo, 0))[0] if i == 0 else q.em((0, fixo))[1]
            subiu = f.cadeia([em(c) for c in (-placa, perfil[j], perfil[j + 2], placa)], onde, lado, 0.45, k)
            f.cadeia([em(c) for c in sorted((-placa, placa, *faces))], onde, lado, 0.95 + 0.28 * subiu, k)
            ocupam.append(1.4 + 0.28 * subiu)
        return max(ocupam)
    if _emenda_de_pilar(g) or emd.de_cantoneira(g):          # o perfil cortado e o contorno dele com as chapas
        solta = next(e.barra for e in g.extremos if not e.preso)
        caixa = lambda ps: (min(a for a, *_ in ps), min(a[1] for a in ps), max(a[2] for a in ps), max(a[3] for a in ps))  # noqa: E731
        por_peca = {}
        for p in g.pecas:
            c = np.concatenate([pol + k * p.t / 2 * p.normal for pol in p.poligonos for k in (-1, 1)])
            por_peca[p.nome] = (p.barra, p.grupo, tuple(float(fn(c @ e)) for fn in (np.min, np.max) for e in (v.direita, v.cima)))
        perfil, tudo = caixa([c for b, _, c in por_peca.values() if b == solta]), caixa([c for b, gr, c in por_peca.values() if b == solta or gr == lm.CHAPA])
        x0, y0, *_ = q.limites()
        for i, (fixo, lado) in enumerate(((x0, (-1, 0)), (y0, (0, -1)))):
            j = 1 - i
            em_ = lambda c: q.em((0, c))[1] if i == 0 else q.em((c, 0))[0]  # noqa: B023, E731
            f.cadeia([em_(c) for c in (perfil[j], perfil[j + 2])], fixo, lado, 0.45, k)
            if abs(tudo[j] - perfil[j]) + abs(tudo[j + 2] - perfil[j + 2]) > 1e-3:
                f.cadeia([em_(c) for c in (tudo[j], tudo[j + 2])], fixo, lado, 0.95, k)
        return 1.4
    if g.encontro is not None:                              # a barra e as mísulas onde se soldam na chapa, e a chapa
        peca, _, w = _encontro(g, outro)
        em_pe, mesas = abs(v.cima @ w) > 0.5, _mesas_no_encontro(g, w, outro)
        da_barra = [x for sim, a, b in mesas if sim for x in (a, b)]
        todas = [*(x for _, a, b in mesas for x in (a, b)), *((w @ c for c in peca.poligonos[0]) if peca.grupo == lm.CHAPA else ())]
        em = lambda c: q.em((0, c))[1] if em_pe else q.em((c, 0))[0]  # noqa: E731
        x0, y0, *_ = q.limites()
        fixo, lado = (x0, (-1, 0)) if em_pe else (y0, (0, -1))
        so_misula = [x for sim, a, b in mesas if not sim for x in (a, b)]
        cadeia = {min(todas), min(da_barra + so_misula), min(da_barra), max(da_barra), max(da_barra + so_misula), max(todas)}
        f.cadeia([em(c) for c in cadeia], fixo, lado, 0.45, k)
        if len({round(c, 4) for c in cadeia}) > 2:
            f.cadeia([em(min(todas)), em(max(todas))], fixo, lado, 0.95, k)
        return 1.4
    solta = next(e.barra for e in g.extremos if not e.preso and e.barra.endswith(lt.OUTRO) is outro and e.barra not in g.contraventos)
    x = v.corte if outro else -v.corte
    e = next(e for e in g.extremos if e.barra == solta)
    if _sobe(e) and not _torta(g):                                            # o corte a prumo passa rente à chapa: cada mesa na altura e na espessura que tem ali
        dela = [no_corte(p, x) + k * p.t / 2 / abs(p.normal[2]) for p in g.pecas if p.barra == solta and abs(p.normal[1]) < 0.5 and p.poligonos[0][:, 0].min() < x < p.poligonos[0][:, 0].max()
                for k in (1 if (p.poligonos[0][0] - e.origem) @ e.eixos[2] > 0 else -1,)]
        # com o reforço, vão as pontas dele na chapa; a mesa que sobra já se mede na elevação
        dela = [float(z) for p in g.pecas if p.nome.startswith(lt.CHAPA_DA_ALMA) and (lt.OUTRO in p.nome) is outro for c in p.poligonos for z in (c[0, 2], c[3, 2])] or dela
    else:
        alto = [(p, float(q[0] @ v.cima)) for p in g.pecas if p.barra == solta and abs(p.normal @ v.cima) > 0.9 for q in p.poligonos if (q @ v.fundo).min() < v.corte < (q @ v.fundo).max()]
        dela = [z + (1 if z > 0 else -1) * p.t / 2 for p, z in alto]
    if solta in g.em_faces:                                 # as faces do tubo redondo encolhem para a área ser a dele: a cota é a do perfil
        meio, h = (min(dela) + max(dela)) / 2, g.em_faces[solta]
        dela = [meio - h / 2, meio + h / 2]
    viga = dela                                             # as mesas que o corte pega: a tirada pelo recorte não aparece
    if _viga_em_viga(g):                                    # e onde ela fica na altura da de apoio
        de_apoio = {e.barra for e in g.extremos if e.preso}
        apoio = [c[2] + s * p.t / 2 for p in g.pecas if p.barra in de_apoio and abs(p.normal[2]) > 0.9 for q in p.poligonos for c in q for s in (-1, 1)]
        viga = [*dela, min(apoio), max(apoio)]
    chapas = [c for p in g.pecas if not _torta(g) and p.grupo == lm.CHAPA and abs(p.normal[2]) < 0.9 and not p.nome.startswith((ms.REFORCO, ms.NERVURA, ass.DA_VIGA)) and (lt.OUTRO in p.nome) is outro and not (_sobe(e) and p.nome.startswith(lt.CHAPA_DA_ALMA)) for pol in p.poligonos for c in pol[:, 2]]
    esq = q.limites()[0]
    chapas += [c + s * p.t / 2 for p in g.pecas if p.nome in (ass.TAMPA, ass.CALCO, ass.CHAPA_DO_ASSENTO) for c in {round(float(x), 7) for pol in p.poligonos for x in pol @ v.cima} for s in (-1, 1)]
    ys = [*viga, *((min(chapas), max(chapas)) if chapas else ())]
    f.cadeia([q.em((0, y))[1] for y in ys], esq, (-1, 0), 0.45, k)
    if len({round(y, 5) for y in ys}) > 2:                                         # sem chapa, a altura já é a cota de dentro
        f.cadeia([q.em((0, y))[1] for y in (min(ys), max(ys))], esq, (-1, 0), 1.25 if _viga_em_viga(g) else 0.95, k)
    return 1.4


def no_corte(p: lm.Peca, x: float) -> float:
    """A altura do plano médio da mesa `p` no corte a prumo em `x`."""
    c = p.poligonos[0][0]
    return float(c[2] - (x - c[0]) * p.normal[0] / p.normal[2])


def _cotas_do_tubo_cortado(f: _Prancha, g: lm.Ligacao, q: _Quadro, tubo: lm.TuboRasgado) -> None:
    """A seção do tubo e, embaixo, a chapa que passa por ele."""
    e, k = next(x for x in g.extremos if x.barra == tubo.barra), 10.0 * q.escala
    _, cy = q.de(e.origem)
    cx, h, b, t = q.em((0, 0))[0], tubo.ponta.largura / 2 / k, _largura_do_tubo(g, tubo) / 2 / k, tubo.chapa.t / 2 / k
    _, y0, _, y1 = q.limites()
    if tubo.redondo:
        f.cota((cx - b, cy - h), (cx - b, cy + h), (-1, 0), f"ø {_num(tubo.ponta.largura)}", nivel=ec.NIVEL_COTAS, afastamento=0.45)
    else:
        f.cadeia([cy - h, cy + h], cx - b, (-1, 0), 0.45, k)
        f.cadeia([cx - b, cx + b], max(y1, cy + h), (0, 1), 0.45, k)
    f.cadeia([cx - t, cx + t], y0, (0, -1), 0.45, k)


def _tabela(f: _Prancha, linhas: list[Linha], x: float, y: float) -> tuple[float, float]:
    """A lista de materiais com o canto de cima à esquerda em (x, y). Devolve o canto de baixo à direita."""
    pesos = [q.peso for q in linhas if q.peso is not None]
    corpo = [(q.marca or "-", str(q.n), q.descricao, q.furos or "-", q.aco, "-" if q.peso is None else _kg(q.peso)) for q in linhas]
    cab = ("POS.", "QTD.", "DESCRIÇÃO", "FUROS POR PEÇA", "AÇO", "PESO (kg)")
    larg = [max(largura(t[i]) for t in (cab, *corpo)) + 0.3 for i in range(6)]
    xs = [x + sum(larg[:i]) for i in range(7)]
    f.ao_centro("LISTA DE MATERIAIS", ((xs[0] + xs[-1]) / 2, y - 0.38), 0.25)
    alturas, topo = [y, y - 0.55], y - 0.55
    for i, t in enumerate(cab):
        f.ao_centro(t, ((xs[i] + xs[i + 1]) / 2, topo - 0.32), pd.T)
    topo -= 0.45
    alturas.append(topo)
    for q in corpo:
        for i, t in enumerate(q):
            if i in (2, 4):
                f.texto(vd.N_TEXTOS, t, (xs[i] + 0.15, topo - 0.3), pd.T)
            else:
                f.ao_centro(t, ((xs[i] + xs[i + 1]) / 2, topo - 0.3), pd.T)
        topo -= 0.42
        alturas.append(topo)
    fim = topo
    if pesos:
        f.texto(vd.N_TEXTOS, "Peso das chapas, sem descontar os furos", (xs[0] + 0.15, topo - 0.3), pd.T)
        f.ao_centro(_kg(sum(pesos)), ((xs[5] + xs[6]) / 2, topo - 0.3), pd.T)
        fim = topo - 0.42
    for a in (*alturas, fim):
        f.linha(vd.N_TEXTOS, (xs[0], a), (xs[-1], a))
    for i, a in enumerate(xs):
        f.linha(vd.N_TEXTOS, (a, y if i in (0, 6) else y - 0.55), (a, fim if i in (0, 5, 6) else topo))
    return xs[-1], fim


def _nome_corrido(p: lm.Peca) -> str:
    """«mesa da viga», «mesa da mísula», «diagonal do painel»."""
    if p.grupo == lm.PERFIL:
        barra = _sem_outro_lado(p.barra).lower()
        return f"{_parte(p).split()[0]} {'do' if barra == 'pilar' else 'da'} {barra}"
    nome = _sem_lado(p.nome).lower()
    return f"{nome.split(', ')[1]} da {nome.split(', ')[0]}" if ", " in nome else nome


def _notas(r: lm.Resultado) -> list[str]:
    g = r.ligacao
    n = ["Medidas em milímetros."]
    if g.soldas:
        eletrodos = sorted({g.eletrodos.get(s.fw) or next((k for k, v in lig.ELETRODOS.items() if abs(v - s.fw) < 1), f"fw = {_num(s.fw)} MPa") for s in g.soldas})
        n.append("Soldas em filete pela AWS A2.4, com a perna em mm; eletrodo " + " e ".join(eletrodos) + ".")
        if any(_de_aba(g, s) and " na viga, " not in s.nome for s in g.soldas):
            n.append("Aba da cantoneira no apoio: solda só na ponta, sem contornar em cima nem embaixo.")
        if abertas := [s for s in g.soldas if s.nome in set(po.soldas_fora_do_filete(g))]:
            marcas = {k: q.marca for q in posicoes(g) for k in q.pecas if k.startswith(ll.NOME)}
            onde = _e(sorted({f"enrijecedor {marcas[s.de]}" if s.de in marcas else _nome_corrido(g.peca(s.de)) for s in abertas}))
            minima = _num(max(round(s.garganta, 1) for s in abertas))
            n += [f"{onde[:1].upper()}{onde[1:]}: nas soldas em que o ângulo entre as peças sai de 60° a 120°,",
                  f"usar penetração parcial com garganta efetiva de {minima} mm no lugar do filete."]
    if g.sem_filete:
        n += ["Travessa da base com a chapa de nó a menos de 60°: no rasgo,", "usar penetração total no lugar do filete."]
    if g.deitada:
        fundo, chapa = Vista(X, Z).fundo, g.peca(lt.CHAPA_DE_NO)
        topo = min(float(c @ fundo) - p.t / 2 for p in g.pecas if p.grupo == lm.PERFIL and abs(p.normal @ fundo) > 0.9 and any(s.na == f"{p.barra} alma" for s in g.soldas) for c in p.poligonos[0])
        n.append(f"Topo da chapa {_mm(float(chapa.poligonos[0][0] @ fundo) - chapa.t / 2 - topo)} mm abaixo do topo das vigas. A chapa não encosta no pilar.")
    if g.tubos:
        n.append("PT: ponto de trabalho, o encontro dos eixos das barras. Rasgo no eixo do tubo, para a chapa de nó.")
    if any(p.nome == lt.CHAPA_DE_NO for p in g.pecas) and not g.soldas and "Banzo alma" in {p.nome for p in g.pecas}:
        n.append("Chapa de nó soldada de topo na ponta da alma do T, com penetração total.")
    if any(b.atrito > 0 for b in g.parafusos):
        n.append("Parafusos com protensão: ligação por atrito.")
    if any(_quina(g, p)[1] is not None and p.grupo == lm.CHAPA for p in g.pecas):
        n.append("Abas das cantoneiras de ligação vistas por fora.")
    for t in g.tirantes:
        n.append(f"Barra redonda {t.barra}, ø {bitola(t.d)}, {t.aco.nome}: soldada num rasgo da chapa de ponta com quatro cordões de "
                 f"{_num(t.ponta.solda * math.sqrt(2))} mm de perna e {_num(t.ponta.solda_comprimento)} mm" + (f"; esticador com resistência de cálculo de {_num(t.esticador)} kN, no mínimo." if t.esticador else "."))
    if g.encostos:
        n.append("Pontas dos pilares cortadas em serra ou usinadas, em esquadro, encostadas em toda a seção.")
        if any(p.nome == emc.DIVISORIA for p in g.pecas):
            n.append("Chapa divisória com as duas faces usinadas ou planas, para o contato com os pilares em toda a seção.")
    if any(isinstance(q, emt.NaParede) for q in g.da_norma):
        n += ["A porca fica dentro do tubo: prever janela de acesso, porca presa por dentro na fábrica ou parafuso de um lado só.", "A janela e o parafuso de um lado só não estão neste cálculo."]
    if _topo_na_obra(g):
        n += ["Pilares soldados de topo na obra em toda a volta, com penetração total,", "chapa de espera por dentro do tubo e eletrodo compatível com o aço."]
        if any(p.nome.startswith("Orelha ") for p in g.pecas):
            n.append("Orelhas e chapas só para a montagem, até a solda de topo ficar pronta. Podem ser cortadas depois.")
    if emd.de_cantoneira(g):
        if any(p.nome.startswith(emd.COBREJUNTA) for p in g.pecas):
            n.append("Cobrejunta cortada de uma cantoneira maior ou dobrada de chapa, na medida da lista.")
        if not any(p.nome == "Chapa na aba da altura" for p in g.pecas) or any(p.nome.startswith(emd.COBREJUNTA) for p in g.pecas):
            n.append("Quina da cantoneira de dentro esmerilhada, para as abas encostarem na de fora.")
    if g.calcos:
        n.append("Calços soltos, com os mesmos furos da tala.")
    if g.parafusos:
        n.append("Comprimento do parafuso com uma arruela, do lado da porca.")
    if g.base is not None:
        n.append(f"Concreto do bloco C{_num(g.base.fck)}; argamassa de {_num(g.base.argamassa)} mm sob a placa.")
        if g.base.chave is not None:
            n.append(f"Placa de cisalhamento no centro da placa de base, {'em cruz' if g.base.chave.cruz else 'perpendicular à alma do pilar'}, soldada nela com penetração total.")
        if g.base.cortante == bp.ARRUELAS:
            n.append("Arruelas de furo-padrão, soldadas na placa de base: levam o cortante. A solda delas tem de resistir ao corte do chumbador e não está")
            n.append("dimensionada neste cálculo.")
        a = g.base.ancoragem
        if a is not None and a.tipo == anc.GANCHO:
            n.append(f"Gancho do chumbador com {_num(a.pino)} mm de diâmetro interno na dobra; o embutimento vai até o fundo dela.")
        elif a is not None and anc.proprio(a.aco.nome) is not None:
            n.append(f"Chumbador: {a.aco.nome}.")
    if any(q.folhas[0].dobra for q in posicoes(g)):
        n.append("Chapa dobrada: desenhada aberta, com os comprimentos no plano médio dela.")
    if any(p.nome.startswith("Enrijecedor") and len(p.poligonos[0]) == 4 for p in g.pecas):
        n.append("Enrijecedores: prever o recorte dos cantos no raio de concordância do perfil.")
    if any(p.nome.startswith(lt.CHAPA_DA_ALMA) for p in g.pecas):
        n.append("A alma da viga não se solda na chapa de topo: a força passa pelas chapas de reforço, uma de cada lado da alma.")
    if minimos := lm.abaixo_do_minimo(g):
        n.append(f"Força de cálculo abaixo dos 45 kN da NBR 8800 (6.1.5.2): {', '.join(b for b, _ in minimos)}.")
    if not r.ok:
        n.append(f"ATENÇÃO: a ligação não passa na verificação (aproveitamento {_num(100 * r.aproveitamento, 0)} %).")
    return n


def _como_se_fabrica(g: lm.Ligacao) -> lm.Ligacao:
    """Com as chapas que a análise corta onde a força entra, como a de nó no pé do pilar, inteiras."""
    if not g.inteiras:
        return g
    pontas = {p.barra for p in g.pecas if p.barra and p.nome.startswith(tuple(f"{n}," for n in g.inteiras))}
    return replace(g, pecas=[g.inteiras.get(p.nome, p) for p in g.pecas if p.barra not in pontas], extremos=[e for e in g.extremos if e.barra not in pontas])


def documento(r: lm.Resultado, nome: str, perfis: dict[str, str] | None = None) -> dd.DocumentoDesenho:
    """O detalhe da ligação calculada: elevação, corte A-A, peças soltas, lista de materiais e notas. `perfis`: barra → designação."""
    if r.ligacao.deitada:
        r = replace(r, ligacao=cv.em_pe(r.ligacao))
    g, nome = lm.com_os_calcos(_como_se_fabrica(r.ligacao)), nome or "Ligação metálica"
    f = _Prancha(ESCALA, ESCALA_CHAPA, pd.ESTILOS[pd.MODELO_LANCE])
    corpos, lista = solidos(g), posicoes(g)
    q = _elevacao(f, g, corpos)
    vista, ponto = _plano_do_corte(g)
    x0, y0, _, y1 = q.limites()
    _cotas_da_elevacao(f, g, q)
    _cotar_os_livres(f, g, q)
    canto = _e_canto(g)
    no = _tem_chapa_de_no(g) and not canto or _no_ar(g)
    meia = meia_b = 2.0 if _no_ar(g) else 0.9
    if g.encontro is not None:                              # as letras, além das pontas da barra e das mísulas
        def inclinado(outro: bool) -> float:
            w = _encontro(g, outro)[2]
            vs = [x for _, a, b in _mesas_no_encontro(g, w, outro) for x in (a, b)]
            return 0.5 + 100 / ESCALA * (max(vs) - min(vs)) / 2
        meia, meia_b = inclinado(False), inclinado(True) if _do_outro_lado(g) else 0.9
    if torta := _torta(g):
        dela = next(e for e in g.extremos if not e.preso)
        meia = meia_b = 0.35 + 100 / ESCALA * float(np.ptp([c @ dela.eixos[2] for p in g.pecas if p.barra == dela.barra for pol in p.poligonos for c in pol])) / 2
    _marcar_corte(f, q, ponto, vista, meia=meia, reta=0.99999 if torta else 0.99, limpo=g.deitada, cotas=0.95 if _emenda_de_pilar(g) else 0.0)
    dois = _do_outro_lado(g)
    marcas = [(vista, ponto)]
    if torta:                                               # o apoio, de través, sairia deformado
        corpos = [c for c in corpos if c.nome not in {p.nome for p in g.pecas if p.barra in {e.barra for e in g.extremos if e.preso}}]
    if dois:
        do_outro, ponto_b = _corte_do_outro_lado(g)
        perto = g.encontro is None and abs(q.de(ponto)[0] - q.de(ponto_b)[0]) < 0.8           # rente às duas chapas, as marcas cairiam uma na outra
        _marcar_corte(f, q, ponto_b, do_outro, "B", meia=meia_b, reta=0.99999 if torta else 0.99, alem=1.0 if perto else 0.0)
        marcas.append((do_outro, ponto_b))
    if canto:                                               # a barra na chapa de nó, no corte dela
        da_barra, ponto_b = _corte_da_barra(g)
        _marcar_corte(f, q, ponto_b, da_barra, "B")
        marcas.append((da_barra, ponto_b))
    embaixo = any(abs(v.fundo[0]) > 0.99 and q.de(o)[0] < x0 + largura("ELEVAÇÃO", 0.3) + 0.3 for v, o in marcas)   # a letra do corte cai em cima do título
    base = y0 - (2.2 if embaixo else 1.6)
    _titulo(f, "PLANTA" if g.deitada else "ELEVAÇÃO", f"ESCALA 1:{ESCALA}", x0, base)
    e = _Etiquetas(f, q, y_min=base - 0.5, contorna=_montante_na_frente(g, q) if no else None)
    e.por((_etiquetas_dos_parafusos(g, q, None if no else True) if no or canto or g.contraventos else []) + _etiquetas_das_pecas(g, q, lista, perfis or {}))
    ini, fim = e.largura()
    # o corte ao lado, na mesma altura quando é a mesma direção para cima
    if no:
        projetar(vista, _so_da_barra(g, corpos))
    else:
        projetar(vista, _sem_as_diagonais(g, _so_do_lado(g, corpos, False)))
    corte = _Quadro(f, vista, (0.0, 0.0), ESCALA_CHAPA if no else ESCALA)
    cx0, cy0, _, cy1 = corte.limites()
    alto = y0 - cy0 if g.base is not None else y0 - cy0 + 0.6 if abs(vista.cima[1]) > 0.5 else y1 - cy1 if no else 0.0
    corte.origem = (fim + 2.2 - cx0, alto)
    corte.desenhar(esconder=(lm.PERFIL, lm.CHAPA, PARAFUSO, CONCRETO), mostrar=(PLACA_DE_CISALHAMENTO, METADE_DA_CRUZ))
    _cotas_do_corte(f, g, corte)
    cx0, cy0, *_ = corte.limites()
    pe = min(base, cy0 - (1.6 if g.base is None and not _emenda_de_pilar(g) and not emd.de_cantoneira(g) else 2.2))
    _titulo(f, "CORTE A-A", f"ESCALA 1:{corte.escala}", cx0, pe)
    e = _Etiquetas(f, corte, fim + 0.4, pe - 0.5)
    e.por(_etiquetas_dos_parafusos(g, corte, False if canto else None))
    baixo, longe = cy0, e.largura()[1]
    if dois or canto:
        fim = longe
        if canto:
            projetar(da_barra, _so_da_barra(g, corpos))
        else:
            projetar(do_outro, _sem_as_diagonais(g, _so_do_lado(g, corpos, True)))
        corte = _Quadro(f, da_barra if canto else do_outro, (0.0, 0.0), ESCALA_CHAPA if canto else ESCALA)
        cx0, _, _, cy1 = corte.limites()
        corte.origem = (longe + 2.2 - cx0, y1 - cy1 if canto else 0.0)
        corte.desenhar(esconder=(lm.PERFIL, lm.CHAPA, PARAFUSO, CONCRETO))
        _cotas_do_corte(f, g, corte, True)
        cx0, cy0, *_ = corte.limites()
        pe = min(base, cy0 - 1.6)
        _titulo(f, "CORTE B-B", f"ESCALA 1:{corte.escala}", cx0, pe)
        e = _Etiquetas(f, corte, fim + 0.4, pe - 0.5)
        e.por(_etiquetas_dos_parafusos(g, corte))
        longe = e.largura()[1]
        baixo = min(baixo, cy0)
    base = min(base, baixo - 1.6, pe) - 1.4
    # as peças soltas, em filas até a largura do que está em cima
    x, y, funda = ini, base, base
    itens = [(p.marca, p.folhas) for p in lista] + [(f"{'FURAÇÃO' if x_.furos else 'CORTE'}: {nome_}", [x_]) for nome_, x_ in pontas_furadas(g)]
    itens += [(titulo, [q_]) for titulo, q_ in _pontas_de_tubo(g)]
    marcas = {p.marca for p in lista}
    fila: list = []
    limite = max(longe - ini, 24.0)
    k = 10.0 * ESCALA_CHAPA

    tirado = lambda fs: ", ".join(t for t in (_furos_iguais(fs), _aberturas_iguais(fs)) if t)  # noqa: E731

    def larg(it) -> float:
        if isinstance(it[1][0], lm.TuboRasgado):
            return max(it[1][0].rasgo / k + 3.4, largura(it[0], 0.3) + 1.0) + 0.8
        if it[1][0].tubos:
            return 1000 * it[1][0].largura / k + it[1][0].sobras[0] + 4.4 + it[1][0].dos_furos_do_banzo[0]
        soma = sum(1000 * x_.largura / k + (2.8 if x_.filas else 1.6) for x_ in it[1]) + 1.4 * (len(it[1]) - 1) + it[1][0].sobras[0]
        return max(soma, 2.4 if it[0] in marcas else max(largura(it[0], 0.3) + 1.0, largura(tirado(it[1])) + 0.4)) + 0.8

    def fechar(fila, y):
        altura = lambda x_: _largura_do_tubo(g, x_) / k if isinstance(x_, lm.TuboRasgado) else 1000 * x_.altura / k  # noqa: E731
        alto = max(altura(x_) + (0.0 if isinstance(x_, lm.TuboRasgado) else x_.sobras[2] + x_.dos_furos_do_banzo[1]) for it in fila for x_ in it[1])
        baixo, x = y, ini
        for titulo, folhas in fila:
            if isinstance(folhas[0], lm.TuboRasgado):
                q_ = folhas[0]
                _ponta_do_tubo(f, g, q_, x + 1.7, y - alto - 0.3)
                t = y - alto - 0.3 - 1.9
                _titulo(f, titulo, f"ESCALA 1:{ESCALA_CHAPA}", x + 0.2, t)
                f.texto(vd.N_TEXTOS, f"rasgo de {_num(_largura_do_rasgo(q_))} x {_mm(q_.rasgo / 1000)} mm", (x + 0.2, t - 0.72), pd.T)
                baixo = min(baixo, t - 1.04)
                x += larg((titulo, folhas))
                continue
            px = x + 1.5 + folhas[0].sobras[0] + folhas[0].dos_furos_do_banzo[0]
            t = y - alto - 0.3 - (2.95 if folhas[0].banzo else 2.3 if folhas[0].filas else 2.5 if folhas[0].tubos else 2.3 if folhas[0].do_canto else 1.9) - folhas[0].sobras[1]
            for x_ in folhas:
                _e, fundo, d, _c = _solta(f, x_, px, y - alto - 0.3)
                if len(folhas) > 1:
                    f.ao_centro(x_.titulo, (px + 500 * x_.largura / k, y - alto + 1000 * x_.altura / k - 0.08), pd.T)       # por cima da ponta das cotas
                px, t = d + 2.6, min(t, fundo - 0.45)       # três linhas de cota descem o título
            da_chapa = titulo in marcas                     # medidas, furos e aço dela estão na lista
            _titulo(f, f"DET. {titulo}" if da_chapa else titulo, f"ESCALA 1:{ESCALA_CHAPA}", x + 0.2, t)
            if not da_chapa:
                f.texto(vd.N_TEXTOS, tirado(folhas), (x + 0.2, t - 0.72), pd.T)
            baixo = min(baixo, t - (0.72 if da_chapa else 1.04))
            x += larg((titulo, folhas))
        return baixo - 0.7

    for it in itens:
        if fila and x + larg(it) > ini + limite:
            y = fechar(fila, y)
            fila, x = [], ini
        fila.append(it)
        x += larg(it)
    if fila:
        funda = fechar(fila, y)
    # lista e notas embaixo
    materiais = lista_de_materiais(g)
    ao_lado, y = _tabela(f, materiais, ini, funda) if materiais else (ini, funda)          # os tubos soldados de topo não levam peça nenhuma
    if g.parafusos or g.base is not None and g.base.chumbadores:
        _simbologia(f, g, ao_lado + 0.8, funda)
    for t in _notas(r):
        y -= 0.42
        f.texto(vd.N_TEXTOS, t, (ini, y), pd.T)
    topo = max(o.anotacao.pontos[0][1] if o.anotacao else max(p[1] + (o.primitiva.raio or 0) for p in o.primitiva.pontos) for o in f.objetos) / f.m
    f.texto(vd.N_TITULO, nome, (ini, topo + 0.8), vd.T_TITULO)
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome=nome, escala=ESCALA, niveis=[dd.NivelDesenho(n, t) for n, t in vd.NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "armadura_viga", "formato": vd.FORMATO_TQS, "escala": ESCALA}
    return doc
