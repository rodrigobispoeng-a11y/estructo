"""As peças de aço como prismas no espaço (MET.25): o que um parafuso atravessa, a folga entre duas peças a soldar e os sólidos das chapas e
dos parafusos. Sem Qt.

Cada trecho reto de pilar, viga, barra ou chapa é uma seção plana levada ao longo de um eixo. Isso basta para achar a pega do parafuso e o
contato da solda; os recortes de fabricação são de `aco.fabricacao`. Tudo em m.
"""
from __future__ import annotations

import math
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from functools import cached_property, lru_cache
from hashlib import blake2b

import numpy as np

from estructo.geometria.guardados import Guardados
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

ALCANCE = 0.15                   # m, do ponto lançado à face da peça que o parafuso prende
NO_TUBO = 0.35                   # m, o mesmo no parafuso que atravessa um tubo: dá na chapa do outro lado dos mais largos
FOLGA_NA_PEGA = 0.003            # m entre peças apertadas pelo mesmo parafuso
CONTATO = 0.003                  # m: folga até a qual as peças se tocam para soldar (D-3202)
DIRETO = 0.995                   # cosseno: o parafuso é perpendicular à parede que fura
PASSO = 0.004                    # m entre os pontos com que se mede a folga
# MT.1: um galpão médio tem 800 barras, 1.700 chapas e 1.200 grupos de parafusos
_PRISMAS, _PEGAS, _SOLIDOS, _FUROS, _ENCOSTAM = *(Guardados(1 << 15) for _ in range(2)), *(Guardados(1 << 14) for _ in range(3))
for _guardados in (_PRISMAS, _PEGAS, _SOLIDOS, _FUROS):
    pf.ao_mudar(_guardados.limpar)


@dataclass(frozen=True)
class PrismaDeAco:
    id: str
    origem: np.ndarray
    R: np.ndarray                                    # colunas: ao longo, largura (u) e altura (v)
    secao: tuple                                     # contorno em (u, v)
    s0: float
    s1: float
    vazio: tuple = ()
    nome: str = field(default="", compare=False)     # o perfil
    n0: tuple | None = field(default=None, compare=False)      # a normal do corte em cada ponta, nos eixos da peça; None: no esquadro (MET.28)
    n1: tuple | None = field(default=None, compare=False)
    secao1: tuple = ()                               # AS.4b: o contorno em `s1`, com os mesmos vértices, na altura variável
    aberturas: tuple = field(default=(), compare=False)        # MET.42b: os contornos dos vazios da chapa, em (u, v)
    empenada: bool = field(default=False, compare=False)       # MET.32f: a face entre duas arestas torce, e vai em dois triângulos, como no desenho

    def local(self, p) -> np.ndarray:
        return (np.asarray(p, float) - self.origem) @ self.R

    @cached_property
    def faces(self) -> list[np.ndarray]:
        """Os polígonos da superfície, nos eixos do edifício (o tubo, fechado na ponta)."""
        n = len(self.secao)
        retas = [np.column_stack([np.full(n, s), np.array(q, float)]) for s, q in ((self.s0, self.secao), (self.s1, self.secao1 or self.secao))]
        aresta, pontas = retas[1] - retas[0], []
        for r, c in zip(retas, (self.n0, self.n1)):          # cada vértice corre na aresta dele até o plano do corte, que passa pelo eixo
            if c:
                vs = r[:, 2]
                meio = (vs.min() + vs.max()) / 2 if self.secao1 and not self.empenada else 0.0
                r = r - ((r - (r[0, 0], 0.0, meio)) @ np.array(c, float) / (aresta @ np.array(c, float)))[:, None] * aresta
            pontas.append(r)
        a, b = pontas
        lados = [(i, (i + 1) % n) for i in range(n)]
        if self.empenada:                                    # a diagonal de `solidos_pecas._malha`: da borda esquerda, no começo, à direita, no fim
            lados = [(i, j) if a[i, 1] > a[j, 1] else (j, i) for i, j in lados]
            locais = [a, b, *(np.array(f) for i, j in lados for f in ((a[i], a[j], b[j]), (a[i], b[j], b[i])))]
        else:
            locais = [a, b, *(np.array([a[i], a[j], b[j], b[i]]) for i, j in lados)]
        return [f @ self.R.T + self.origem for f in locais]

    @cached_property
    def caixa(self) -> tuple[np.ndarray, np.ndarray]:
        p = np.vstack(self.faces[:2])
        return p.min(0), p.max(0)

    @cached_property
    def poligono(self):
        from shapely.geometry import Polygon
        return Polygon(self.secao, [self.vazio] if self.vazio else self.aberturas)

    def _poligono_em(self, s: float):
        if not self.secao1:
            return self.poligono
        from shapely.geometry import Polygon
        t = min(1.0, max(0.0, (s - self.s0) / (self.s1 - self.s0)))
        return Polygon(np.array(self.secao) * (1.0 - t) + np.array(self.secao1) * t, self.aberturas)

    def trechos(self, p, d) -> list[tuple[float, float]]:
        """Onde a reta p + t·d passa por dentro da peça: [(t0, t1)]."""
        from shapely.geometry import LineString, Point
        q, w = self.local(p), np.asarray(d, float) @ self.R
        t0, t1 = -10.0, 10.0
        for s, c, lado in ((self.s0, self.n0, -1.0), (self.s1, self.n1, 1.0)):              # dentro dos dois planos das pontas
            n = np.array(c) * math.copysign(1.0, c[0]) * lado if c else np.array([lado, 0.0, 0.0])
            alem, anda = float(n @ (q - (s, 0.0, 0.0))), float(n @ w)
            if abs(anda) > 1e-9:
                t0, t1 = (t0, min(t1, -alem / anda)) if anda > 0 else (max(t0, -alem / anda), t1)
            elif alem > 0:
                return []
        if t1 <= t0:
            return []
        no_plano = math.hypot(w[1], w[2])
        poligono = self._poligono_em(q[0])                   # o parafuso é quase perpendicular ao eixo: a seção é a do ponto dado
        if no_plano < 1e-6:
            return [(t0, t1)] if poligono.contains(Point(q[1], q[2])) else []
        a, b = (q[1:] + t * w[1:] for t in (t0, t1))
        corte = poligono.intersection(LineString([a, b]))
        partes = [g for g in getattr(corte, "geoms", [corte]) if g.geom_type == "LineString" and g.length > 1e-7]
        saida = []
        for g in partes:
            ts = [float((np.array(c) - a) @ w[1:]) / no_plano ** 2 + t0 for c in (g.coords[0], g.coords[-1])]
            saida.append((min(ts), max(ts)))
        return sorted(saida)


def tangente(tubo: PrismaDeAco, chega) -> PrismaDeAco | None:
    """O tubo redondo como o quadrado que o circunscreve, com uma face de frente para a peça que chega na direção `chega`: a solda da viga se mede no plano que o tangencia, como se a ponta
    dela já tivesse o recorte da curva (D-4008). None se a peça corre ao longo dele."""
    X = tubo.R[:, 0]
    y = np.asarray(chega, float) - float(np.asarray(chega, float) @ X) * X
    if (longe := float(np.linalg.norm(y))) < 0.3:
        return None
    y = y / longe
    fora, dentro = (max(abs(c) for q in s for c in q) if s else 0.0 for s in (tubo.secao, tubo.vazio))
    quadro = lambda a: ((a, -a), (a, a), (-a, a), (-a, -a)) if a else ()  # noqa: E731
    return PrismaDeAco(tubo.id, tubo.origem, np.column_stack([X, y, np.cross(X, y)]), quadro(fora), tubo.s0, tubo.s1, quadro(dentro) or tubo.vazio, tubo.nome)


def da_chapa(c: ps.ChapaMetalica) -> PrismaDeAco:
    if c.aba:                                                                # AS.9u4: o L ao longo da dobra
        ys, t, k = [y for _x, y in c.contorno], c.espessura / 1000.0, c.lado
        a = max(x for x, _y in c.contorno)
        secao = [(k * n, x) for n, x in ((0.0, 0.0), (c.aba, 0.0), (c.aba, t), (t, t), (t, a), (0.0, a))]
        return PrismaDeAco(c.id, np.array(c.origem, float), np.column_stack([c.v, c.normal, c.u]), tuple(secao[::k]), min(ys), max(ys))
    R = np.column_stack([c.normal, c.u, c.v])
    if c.biseis:                                             # MET.25m
        atras, frente = (tuple(map(tuple, f)) for f in c.nas_faces)
        return PrismaDeAco(c.id, np.array(c.origem, float), R, atras, *c.faixa, secao1=frente, aberturas=tuple(tuple(map(tuple, a)) for a in c.aberturas))
    return PrismaDeAco(c.id, np.array(c.origem, float), R, tuple(map(tuple, c.contorno)), *c.faixa, aberturas=tuple(tuple(map(tuple, a)) for a in c.aberturas))


def _o_mesmo(x: PrismaDeAco) -> PrismaDeAco:
    """O prisma igual a este que já existe, com as faces e a caixa prontas; as pegas o reconhecem pelo objeto."""
    return _PRISMAS(repr((x.id, x.nome, x.secao, x.vazio, x.origem.tolist(), x.R.tolist(), x.s0, x.s1, x.n0, x.n1, x.secao1, x.empenada, x.aberturas)), lambda: x)


def _da_barra(b, x, corpos) -> list[PrismaDeAco]:
    from estructo.geometria.solidos_metalicos import eixos_do_trecho, trechos_da_barra
    saida, p = [], pf.perfil(b.perfil)
    for t in trechos_da_barra(b, x):
        if p.alturas:                                        # AS.4b
            R = np.column_stack(eixos_do_trecho(b, t))
            n0, n1 = (tuple(x.tolist()) if abs(x[0]) < 0.99999 else None for x in (np.array(t.na) @ R, np.array(t.nb) @ R))
            fim = (np.array(t.b, float) - t.a) @ R
            pontas = [tuple((u, v + d) for u, v in pf.contorno(pf.na_altura(p, f))) for f, d in ((t.t0, 0.0), (t.t1, fim[2]))]
            saida.append(PrismaDeAco(b.id, np.array(t.a, float), R, pontas[0], 0.0, float(fim[0]), (), b.perfil, n0, n1, pontas[1]))
            continue
        nome = t.perfil or b.perfil
        saida += [do_trecho(b.id, t, b.angulo, cs, vz, nome) for cs, vz in corpos(nome)]
    return saida


def trechos_da_chapa(c: ps.ChapaMetalica) -> list[PrismaDeAco]:
    """Um prisma ou, na dobrada (AS.7), um por região plana e por faceta dos arcos."""
    if not c.dobras:
        return [da_chapa(c)]
    from shapely.geometry import Point

    from estructo.geometria import chapa_dobrada as cd
    saida = []
    for g, *q in cd.aberta(c).pedacos():
        R, o = cd.no_edificio(c, *q)
        dentro = tuple(tuple(map(tuple, a)) for a in c.aberturas if g.contains(Point(a[0])))
        saida.append(PrismaDeAco(c.id, o, R[:, [2, 0, 1]], tuple(tuple(p) for p in g.exterior.coords[:-1]), *c.faixa, aberturas=dentro))
    return saida


def do_trecho(ident: str, t, angulo: float, contorno, vazio, perfil: str) -> PrismaDeAco:
    """A barra reta de um `solidos_metalicos.Trecho`, com o esquadro de cada ponta."""
    R = np.column_stack(bm.eixos_locais(t.a, t.b, angulo + t.giro))
    n0, n1 = (tuple(x.tolist()) if abs(x[0]) < 0.99999 else None for x in (np.array(t.na) @ R, np.array(t.nb) @ R))
    return PrismaDeAco(ident, np.array(t.a, float), R, contorno, 0.0, math.dist(t.a, t.b), vazio, perfil, n0, n1)


def _da_viga_quebrada(viga, peca, h: float, secao, vazio) -> list[PrismaDeAco]:
    """Um prisma por trecho reto da viga de eixo quebrado, cortado na bissetriz de cada dobra (MET.32e). Na inclinada, os cantos são os do
    desenho: as duas bordas da mesa sobem o mesmo no trecho, a de dentro da dobra em menos metros, e a seção de uma ponta difere pouco da outra
    (MET.32f). `h`: m."""
    from estructo.geometria.solidos_metalicos import caimento
    contorno = np.array(peca.contorno, float)                # um lado, do início ao fim, e o outro de volta
    direita, esquerda = contorno[:len(contorno) // 2], contorno[len(contorno) // 2:][::-1]
    corte = esquerda - direita
    k = math.hypot(1.0, cai) if (cai := caimento(viga, peca)) else 1.0                          # a altura do perfil medida a prumo
    topos = np.full(len(corte), peca.z1) if k == 1.0 else _topos(peca, direita, corte)
    eixo = np.column_stack([(direita + esquerda) / 2, topos - k * h / 2])
    fora, (u, v) = corte / np.linalg.norm(corte, axis=1)[:, None], np.array(secao, float).T
    largura = float(u.max() - u.min())
    saida = []
    for i, (a, b) in enumerate(zip(eixo, eixo[1:])):
        comprimento = math.dist(a, b)
        if comprimento < 1e-6:
            continue
        R = np.column_stack(bm.eixos_locais(a, b, 0.0))
        n0, n1 = (tuple((np.array([c[1], -c[0], 0.0]) @ R).tolist()) for c in fora[i:i + 2])
        s0, s1 = secao, ()
        if k != 1.0:
            p, q = (np.column_stack([np.outer(u / largura, corte[j]), k * v]) @ R + (s, 0.0, 0.0) for j, s in ((i, 0.0), (i + 1, comprimento)))
            aresta = (q - p) / (q - p)[:, :1]                # por metro ao longo do eixo
            s0, s1 = (tuple(map(tuple, (p + (s - p[:, :1]) * aresta)[:, 1:].tolist())) for s in (0.0, comprimento))
        saida.append(PrismaDeAco(viga.id, a, R, s0, 0.0, comprimento, vazio, viga.perfil, n0, n1, s1, empenada=k != 1.0))
    return saida


def _topos(peca, direita, corte) -> np.ndarray:
    """m, a cota do topo do sólido desenhado em cada seção dele: a dos vértices que estão, em planta, na reta de uma borda à outra."""
    q, saida = np.array(peca.vertices, float), []
    for p, c in zip(direita, corte):
        t = np.clip((q[:, :2] - p) @ c / float(c @ c), 0.0, 1.0)
        saida.append(q[np.linalg.norm(q[:, :2] - p - t[:, None] * c, axis=1) < 1e-5, 2].max())
    return np.array(saida)


def prismas(edificio, ids=None, perto=None, inteiras: bool = False, quebradas: bool = False, ligadas=None) -> list[PrismaDeAco]:
    """Os prismas das peças de aço. `ids`: só estas; `perto`: (mínimo, máximo) da caixa que interessa; `inteiras`: sem o que as ligações
    cortam (MET.28); `quebradas`: também as vigas de eixo quebrado, em trechos; `ligadas`: o `dos_perfis` já lido."""
    from estructo.aco.fabricacao import _retas_da_viga
    from estructo.geometria.solidos import PilarDeAco, solidos_do_pilar
    from estructo.geometria.solidos_metalicos import das_vigas, do_pilar, reta_inclinada
    from estructo.modelo.barras_metalicas import linha
    from estructo.modelo.ligacoes_modelo import dos_perfis
    from estructo.modelo.perfis_metalicos import catalogo, contornos
    cat = catalogo()
    if inteiras or ligadas is None:
        ligadas = {} if inteiras else dos_perfis(edificio)

    def quer(i: str) -> bool:
        return ids is None or i in ids

    def na_planta(pontos, folga: float) -> bool:
        if perto is None:
            return True
        p = np.array([q[:2] for q in pontos], float)
        return bool(np.all(p.min(0) - folga <= perto[1][:2]) and np.all(p.max(0) + folga >= perto[0][:2]))

    def corpos(nome: str) -> list[tuple]:
        """[(contorno, vazio)]: na dupla cantoneira, um prisma para cada uma."""
        return [(c.contorno, c.vazio) for c in contornos(cat[nome])]
    saida = []
    for p in edificio.pilares:
        if not quer(p.id) or not any(lc.perfil for lc in p.lances) or not na_planta([(p.x, p.y)], 1.5):
            continue
        c, s = math.cos(p.angulo), math.sin(p.angulo)
        lances = solidos_do_pilar(edificio, p)
        for x in do_pilar(edificio, p, lances, ligadas) if p.id in ligadas else lances:
            if isinstance(x, PilarDeAco) and x.perfil in cat:
                q = np.array(x.contorno) @ np.array([[c, -s], [s, c]])               # na largura e na altura do perfil
                u, v = (q.min(0) + q.max(0)) / 2
                (cs, vz), = corpos(x.perfil)
                saida.append(_o_mesmo(PrismaDeAco(p.id, np.array([u * c - v * s, u * s + v * c, 0.0]),
                                                  np.array([[0.0, c, -s], [0.0, s, c], [1.0, 0.0, 0.0]]), cs, x.z0, x.z1, vz, x.perfil)))
    vigas = {v.id: v for pav in edificio.pavimentos for v in pav.vigas if quer(v.id) and v.perfil in cat and na_planta(v.pontos, 0.5)}
    for i, barras in (das_vigas(edificio, set(vigas), inteiras) if vigas else {}).items():
        (cs, vz), = corpos(vigas[i].perfil)
        for prisma, a, b, d in _retas_da_viga(barras, vigas[i]):
            if a is None and (t := reta_inclinada(vigas[i], prisma, ligadas.get(i))) is not None:      # MET.28c
                saida.append(_o_mesmo(do_trecho(i, t, 0.0, cs, vz, vigas[i].perfil)))
            elif a is None and quebradas:
                saida += map(_o_mesmo, _da_viga_quebrada(vigas[i], prisma, cat[vigas[i].perfil].h / 1000.0, cs, vz))
            if a is not None:
                o = np.array(a, float) / 1000.0 - (0.0, 0.0, cat[vigas[i].perfil].h / 2000.0)
                R, L = np.array([[d[0], -d[1], 0.0], [d[1], d[0], 0.0], [0.0, 0.0, 1.0]]), math.dist(a, b) / 1000.0
                ns = [ligadas[i].normal_em(o + s * R[:, 0], R[:, 0]) if i in ligadas else None for s in (0.0, L)]      # MET.34
                saida.append(_o_mesmo(PrismaDeAco(i, o, R, cs, 0.0, L, vz, vigas[i].perfil, *(tuple((np.array(n) @ R).tolist()) if n else None for n in ns))))
    for b in edificio.barras_metalicas:
        if quer(b.id) and b.perfil in cat and b.comprimento > 1e-6 and na_planta(linha(b), 0.5 + cat[b.perfil].h / 1000.0):
            x = ligadas.get(b.id)
            saida += _PRISMAS(texto_da_barra(edificio, b, x), lambda b=b, x=x: _da_barra(b, x, corpos))
    saida += [x for c in edificio.chapas_metalicas if quer(c.id) for x in _PRISMAS(_texto(edificio, c), lambda c=c: trechos_da_chapa(c))]
    if perto is not None:
        saida = [x for x in saida if np.all(x.caixa[0] <= perto[1]) and np.all(x.caixa[1] >= perto[0])]
    return saida


_LIDOS = threading.local()


@contextmanager
def lendo(edificio):
    """Quem percorre todos os parafusos sem mexer no edifício lê os prismas uma vez só (MET.28: um galpão tem centenas de ligações)."""
    antes = getattr(_LIDOS, "valor", None)
    if antes is None or antes["edificio"] is not edificio:
        _LIDOS.valor = {"edificio": edificio}
    try:
        yield
    finally:
        _LIDOS.valor = antes


def _lidos(edificio) -> dict | None:
    lidos = getattr(_LIDOS, "valor", None)
    return lidos if lidos is not None and lidos["edificio"] is edificio else None


def _texto(edificio, x) -> str:
    """O `repr` da chapa ou do grupo, feito uma vez por leitura."""
    lidos = _lidos(edificio)
    if lidos is None:
        return repr(x)
    textos = lidos.setdefault("textos", {})
    pronto = textos.get(id(x)) or textos.setdefault(id(x), (x, repr(x)))              # o objeto fica junto: a chapa com os oblongos é feita na hora
    return pronto[1]


def texto_da_barra(edificio, b, cortes) -> str:
    """A barra e o que as ligações cortam nela, por valor: a chave do sólido e do prisma, feita uma vez por leitura."""
    lidos = _lidos(edificio)
    textos = {} if lidos is None else lidos.setdefault("barras", {})
    pronto = textos.get(b.id)
    if pronto is not None and pronto[0] is b and pronto[1] == cortes:
        return pronto[2]
    texto = repr((b, cortes))
    textos[b.id] = b, cortes, texto
    return texto


def cotas_das_plantas(edificio) -> tuple:
    lidos = _lidos(edificio)
    if lidos is None:
        return tuple([(p.id, p.cota) for p in edificio.pavimentos])
    if "plantas" not in lidos:
        lidos["plantas"] = tuple([(p.id, p.cota) for p in edificio.pavimentos])
    return lidos["plantas"]


def _caixas(lo, hi) -> np.ndarray:
    import shapely
    return shapely.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1])


def _que_se_tocam(a: tuple, b: tuple) -> dict[int, list[int]]:
    """Das caixas `a` e `b`, cada par (mínimos, máximos): a posição em `a` → as que tocam em `b`, em ordem."""
    import shapely
    if not len(a[0]) or not len(b[0]):
        return {}
    i, j = shapely.STRtree(_caixas(*b)).query(_caixas(*a))
    toca = np.all(b[0][j] <= a[1][i], axis=1) & np.all(b[1][j] >= a[0][i], axis=1)
    i, j = i[toca], j[toca]
    ordem = np.lexsort((j, i))
    saida: dict[int, list[int]] = {}
    for x, y in zip(i[ordem].tolist(), j[ordem].tolist()):
        saida.setdefault(x, []).append(y)
    return saida


def _alcance(grupo: ps.ParafusosMetalicos) -> tuple[np.ndarray, np.ndarray]:
    p = np.array(grupo.lugares, float)
    return p.min(0) - alcance(grupo), p.max(0) + alcance(grupo)


def _guardar_prismas(lidos: dict, todos: list[PrismaDeAco]) -> None:
    lidos["prismas"] = todos
    lidos["caixas"] = tuple(np.array([x.caixa[k] for x in todos]).reshape(-1, 3) for k in (0, 1))


def prismas_lidos(edificio) -> list[PrismaDeAco]:
    """Os de todas as peças, dentro de `lendo`."""
    lidos = _lidos(edificio)
    if "prismas" not in lidos:
        _guardar_prismas(lidos, prismas(edificio))
    return lidos["prismas"]


def dar_por_lidos(edificio, todos: list[PrismaDeAco], em_volta: dict) -> None:
    """Dentro de `lendo`, para quem vai ver poucas chapas e parafusos: os prismas já prontos de todas as peças e, em `em_volta`, os grupos que podem
    furar cada chapa (id → grupos, na ordem do edifício), sem relacionar tudo com tudo."""
    lidos = _lidos(edificio)
    _guardar_prismas(lidos, todos)
    lidos["dos_grupos"], lidos["das_chapas"], lidos["em_volta"] = {}, {}, em_volta


def _perto(edificio, grupo: ps.ParafusosMetalicos) -> list[PrismaDeAco]:
    """As peças que os parafusos do grupo podem prender."""
    lidos = _lidos(edificio)
    if lidos is None:
        return prismas(edificio, perto=_alcance(grupo))
    if "prismas" not in lidos:
        _guardar_prismas(lidos, prismas(edificio))
    if "dos_grupos" not in lidos:
        todos = lidos["prismas"]
        grupos = [g for g in edificio.parafusos_metalicos if g.lugares]
        alcances = [_alcance(g) for g in grupos]
        tocam = _que_se_tocam(tuple(np.array([x[k] for x in alcances]).reshape(-1, 3) for k in (0, 1)), lidos["caixas"])
        lidos["dos_grupos"] = {id(g): [todos[j] for j in tocam.get(i, ())] for i, g in enumerate(grupos)}
    if id(grupo) in lidos["dos_grupos"]:
        return lidos["dos_grupos"][id(grupo)]
    (lo, hi), (a, b) = _alcance(grupo), lidos["caixas"]              # um grupo que ainda não está no edifício
    return [lidos["prismas"][k] for k in np.flatnonzero(np.all(a <= hi, axis=1) & np.all(b >= lo, axis=1))]


# --- parafusos ----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Pega:
    """O que um parafuso aperta: a face de baixo da cabeça, a espessura e os trechos (peça, do começo ao fim, a partir da cabeça), em m."""
    cabeca: tuple[float, float, float]
    espessura: float
    trechos: tuple[tuple[str, float, float], ...] = ()

    @property
    def ids(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(t[0] for t in self.trechos))


def pega(ponto, direcao, vizinhos, atravessa: bool = False) -> Pega:
    """As peças encostadas umas nas outras que a reta do parafuso atravessa junto do ponto dado; com `atravessa`, o vazio entre as duas paredes da
    mesma peça não separa a pilha."""
    todos = sorted(((a, b, x.id) for x in vizinhos for a, b in x.trechos(ponto, direcao)), key=lambda t: t[:2])
    pilhas: list[list] = []
    for t in todos:
        if atravessa and (k := next((k for k, q in enumerate(pilhas) if any(x[2] == t[2] for x in q)), None)) is not None:
            pilhas[k:] = [[*(x for q in pilhas[k:] for x in q), t]]             # com o que houver no vazio do tubo
        elif pilhas and t[0] - max(x[1] for x in pilhas[-1]) <= FOLGA_NA_PEGA:
            pilhas[-1].append(t)
        else:
            pilhas.append([t])
    if not pilhas:
        return Pega(tuple(ponto), 0.0)

    def longe(pilha) -> tuple:
        a, b = pilha[0][0], max(x[1] for x in pilha)
        return max(a, -b, 0.0), -len({x[2] for x in pilha})
    melhor = min(pilhas, key=longe)
    if longe(melhor)[0] > ALCANCE:
        return Pega(tuple(ponto), 0.0)
    a, b = melhor[0][0], max(x[1] for x in melhor)
    return Pega(tuple(float(p + a * d) for p, d in zip(ponto, direcao)), b - a, tuple((i, x - a, y - a) for x, y, i in melhor))


def alcance(grupo: ps.ParafusosMetalicos) -> float:
    return NO_TUBO if grupo.atravessa else ALCANCE


def _pelo_valor(memo: Guardados, lista: list) -> list:
    """A lista igual que já estava guardada: a peça vizinha que muda sem mexer nesta não refaz o sólido, que tem o `id` dela na chave."""
    return memo(("valor", repr(lista)), lambda: lista)


def pegas(edificio, grupo: ps.ParafusosMetalicos, todos=None) -> list[Pega]:
    if todos is None:
        todos = _perto(edificio, grupo)
    return list(_pegas(_texto(edificio, grupo), grupo, todos))


def _pegas(texto: str, grupo: ps.ParafusosMetalicos, todos) -> list[Pega]:
    if grupo.pecas:
        todos = [x for x in todos if x.id in grupo.pecas]
    return _PEGAS((texto, *map(id, todos)), lambda: _pelo_valor(_PEGAS, [pega(x, grupo.direcao, todos, grupo.atravessa) for x in grupo.lugares]), tuple(todos))


def _das_chapas(edificio, campo: str) -> dict:
    """id → a chapa com alguma coisa em `campo`, achadas uma vez por leitura; quase nenhuma tem."""
    lidos = _lidos(edificio)
    if lidos is None:
        return {c.id: c for c in reversed(edificio.chapas_metalicas) if getattr(c, campo)}
    if campo not in lidos:
        lidos[campo] = {c.id: c for c in reversed(edificio.chapas_metalicas) if getattr(c, campo)}
    return lidos[campo]


ESCAREADA = "cabeça escareada"


def cabeca_escareada(edificio, grupo: ps.ParafusosMetalicos, presa: Pega) -> tuple[float, float] | None:
    """AS.7b: (ø na face da chapa, altura do cone), em mm, da cabeça que entra na boca do furo; None na sextavada. A boca que conta é a da
    primeira chapa da pega, na face em que a cabeça encosta."""
    if grupo.tipo != ps.PARAFUSO or not presa.trechos:
        return None
    from estructo.aco.fabricacao import PARAFUSOS
    c = _das_chapas(edificio, "escareados").get(presa.trechos[0][0])
    if c is None:
        return None
    from estructo.geometria.chapa_dobrada import regioes
    d, w = PARAFUSOS[grupo.diametro][0], np.array(grupo.direcao, float)
    for r in regioes(c):
        x, y, z = r.no_plano(presa.cabeca)
        cos = float(w @ np.array(r.normal))
        if abs(cos) < DIRETO or min(abs(z - f) for f in r.faixa) > 0.001:
            continue
        face = ps.CHANFRO_NA_FRENTE if cos < 0 else ps.CHANFRO_ATRAS
        achado = next((e for e in escareados_da_chapa(edificio, c) if e[5] == face and math.dist(e[:2], (x, y)) < 0.002), None)
        if achado is not None:
            return achado[3], ps.fundo_do_escareado(d, achado[3], achado[4])
    return None


def comprimento(grupo: ps.ParafusosMetalicos, espessura: float) -> str:
    """O do grupo ou, sem ele, o comercial que serve à pega; em polegadas. O do chumbador é o do corte da barra, em mm."""
    if grupo.so_furo:
        return ""
    if grupo.chumbador:
        return grupo.comprimento or f"{corte_do_chumbador(grupo, 1000.0 * espessura):.0f} mm"
    from estructo.aco.fabricacao import comprimento_do_parafuso
    return grupo.comprimento or comprimento_do_parafuso(grupo.diametro, 1000.0 * espessura)


# --- a folga entre duas peças -------------------------------------------------------------------------------------------
def encostam(a: list[PrismaDeAco], b: list[PrismaDeAco]) -> bool:
    """Se a `folga` não passa de `CONTATO`, sem medir além de onde isso fica claro (MT.1)."""
    texto = blake2b(digest_size=20)
    for p in (a, b):
        for f in (f for x in p for f in x.faces):
            texto.update(f"{len(f)} ".encode() + f.tobytes())
        texto.update(b"|")
    return _ENCOSTAM(texto.digest(), lambda: folga(a, b, CONTATO) <= CONTATO)


def folga(a: list[PrismaDeAco], b: list[PrismaDeAco], basta: float = 0.0) -> float:
    """m, a menor distância entre as superfícies, medida em pontos a cada 4 mm das arestas de uma contra as faces da outra. As peças que se
    atravessam dão zero ou perto disso. Quem só quer saber se elas se tocam diz com quanto `basta`: a conta para ali."""
    melhor = math.inf
    for x in a:
        for y in b:
            fora = float(np.linalg.norm(np.maximum(0.0, np.maximum(x.caixa[0] - y.caixa[1], y.caixa[0] - x.caixa[1]))))
            if fora < melhor:
                if fora >= 0.10:
                    melhor = fora
                    continue
                for p, q in ((x, y), (y, x)):
                    melhor = min(melhor, _ate(p, q, basta))
                    if melhor <= basta:
                        return melhor
    return melhor


def _ate(x: PrismaDeAco, y: PrismaDeAco, basta: float = 0.0) -> float:
    lo, hi = y.caixa[0] - 0.10, y.caixa[1] + 0.10
    pontos = []
    for f in x.faces:
        for p, q in zip(f, (*f[1:], f[0])):
            # só o pedaço da aresta que passa perto da outra peça
            d, t0, t1 = q - p, 0.0, 1.0
            for k in range(3):
                if abs(d[k]) < 1e-12:
                    if not lo[k] <= p[k] <= hi[k]:
                        t1 = -1.0
                else:
                    u0, u1 = sorted(((lo[k] - p[k]) / d[k], (hi[k] - p[k]) / d[k]))
                    t0, t1 = max(t0, u0), min(t1, u1)
            if t1 >= t0:
                n = max(2, math.ceil((t1 - t0) * float(np.linalg.norm(d)) / PASSO) + 1)
                pontos.append(p + np.linspace(t0, t1, n)[:, None] * d)
    if not pontos:
        return math.inf
    P = np.vstack(pontos)
    melhor = math.inf
    for f in y.faces:
        # fora da caixa da face a distância não é menor que a da caixa
        fora = np.maximum(0.0, np.maximum(f.min(0) - P, P - f.max(0)))
        perto = P[(fora * fora).sum(1) < melhor * melhor]
        if len(perto):
            melhor = min(melhor, float(_do_poligono(perto, f).min()))
            if melhor <= basta:
                break
    return melhor


def _vetorial(f: np.ndarray) -> np.ndarray:
    """A soma dos produtos vetoriais das arestas: a normal com o dobro da área, com as mesmas contas do `np.cross` (MT.1)."""
    q = (f - f[0]).tolist()
    x = y = z = 0.0
    for (a0, a1, a2), (b0, b1, b2) in zip(q, (*q[1:], q[0])):
        x += a1 * b2 - a2 * b1
        y += a2 * b0 - a0 * b2
        z += a0 * b1 - a1 * b0
    return np.array([x, y, z])


def _do_poligono(P: np.ndarray, f: np.ndarray) -> np.ndarray:
    """A distância de cada ponto ao polígono plano."""
    n = _vetorial(f)
    n = n / max(float(np.linalg.norm(n)), 1e-15)
    k = int(np.argmax(np.abs(n)))
    i, j = [c for c in range(3) if c != k]
    alto = (P - f[0]) @ n
    pe = P - alto[:, None] * n                       # o pé da perpendicular, visto na projeção que derruba o eixo mais próximo da normal
    dentro = np.zeros(len(P), bool)
    borda = np.full(len(P), math.inf)
    for a, b in zip(f, (*f[1:], f[0])):
        if abs(b[j] - a[j]) > 1e-15:
            cruza = (a[j] > pe[:, j]) != (b[j] > pe[:, j])
            dentro ^= cruza & (pe[:, i] < (b[i] - a[i]) * (pe[:, j] - a[j]) / (b[j] - a[j]) + a[i])
        d = b - a
        t = np.clip(((P - a) @ d) / max(float(d @ d), 1e-18), 0.0, 1.0)
        borda = np.minimum(borda, np.linalg.norm(P - a - t[:, None] * d, axis=1))
    return np.where(dentro, np.abs(alto), borda)


# --- sólidos para a vista 3D, as perspectivas e o IFC -------------------------------------------------------------------
@lru_cache(maxsize=512)
def _tampa(contorno: tuple, furos: tuple) -> tuple[list, list]:
    """(pontos, triângulos): as chapas e os parafusos se repetem às centenas."""
    from estructo.geometria.triangulacao import triangular_aneis
    return triangular_aneis(list(contorno), [list(f) for f in furos])


def _malha(pecas) -> tuple[list, list, list]:
    """Junta prismas (contorno, furos, ponto(x, y, z), z0, z1) numa malha só."""
    vertices, triangulos, arestas = [], [], []
    for contorno, furos, ponto, z0, z1 in pecas:
        contorno = contorno if ps._area(contorno) > 0 else contorno[::-1]
        furos = [f if ps._area(f) < 0 else f[::-1] for f in furos]
        planos, tampa = _tampa(tuple(map(tuple, contorno)), tuple(tuple(map(tuple, f)) for f in furos))
        base, n = len(vertices), len(planos)
        vertices += [ponto(x, y, z) for z in (z0, z1) for x, y in planos]
        triangulos += [(base + a, base + c, base + b) for a, b, c in tampa] + [(base + n + a, base + n + b, base + n + c) for a, b, c in tampa]
        inicio = base
        for k, anel in enumerate((contorno, *furos)):
            m = len(anel)
            for i in range(m):
                a, b = inicio + i, inicio + (i + 1) % m
                triangulos += [(a, b, b + n), (a, b + n, a + n)]
                arestas += [(a, b), (a + n, b + n)] + ([(a, a + n)] if k == 0 and (m < 12 or i % (m // 4) == 0) else [])          # do redondo, quatro linhas
            inicio += m
    return vertices, triangulos, arestas


def _circulo(x: float, y: float, raio: float, n: int = 16) -> list[tuple[float, float]]:
    return [(x + raio * math.cos(2 * math.pi * k / n), y + raio * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _solido(pav: str, x, tipo: str, pecas, volume: float):
    return _solido_da_malha(pav, x, tipo, *_malha(pecas), volume)


def _solido_da_malha(pav: str, x, tipo: str, vertices, triangulos, arestas, volume: float):
    from functools import partial

    from estructo.geometria.solidos import COR_ACO, COR_MADEIRA, Prancha, SolidoMalha
    from estructo.geometria.solidos_metalicos import _silhueta
    zs, madeira = [v[2] for v in vertices], getattr(x, "madeira", "")
    classe = partial(Prancha, material=x.aco) if madeira else SolidoMalha
    return [classe(f"{x.id}:{pav}:1", x.id, tipo, pav, 1, _silhueta(vertices), (), min(zs), max(zs), vertices=tuple(vertices),
                   triangulos=tuple(triangulos), arestas=tuple(arestas), cor=COR_MADEIRA if madeira else COR_ACO, volume_exato=volume, nome=x.nome)]


_SEM_FUROS: list = []
TIPO_CHAPA, TIPO_PARAFUSOS, TIPO_SOLDA = "Chapa metálica", "Parafusos", "Solda"
LADOS_DA_SOLDA = 6


def solido_da_solda(edificio, chave: str, linhas, perna: float):
    """MET.25e: os cordões de uma solda como barras finas em volta da linha deles, com o raio da perna (mm); 6 mm sem ela."""
    from estructo.geometria.solidos import COR_ACO, SolidoMalha
    from estructo.geometria.solidos_metalicos import _silhueta
    raio, pecas = (perna or 6.0) / 1000.0, []
    contorno = [(raio * math.cos(2 * math.pi * k / LADOS_DA_SOLDA), raio * math.sin(2 * math.pi * k / LADOS_DA_SOLDA)) for k in range(LADOS_DA_SOLDA)]
    for a, b in linhas:
        a, d = np.array(a, float), np.subtract(b, a)
        L = float(np.linalg.norm(d))
        if L < 1e-6:
            continue
        d = d / L
        u = _unitario(np.cross(d, (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)))
        w = np.cross(d, u)

        def ponto(x, y, z, a=a, d=d, u=u, w=w):
            return tuple((a + x * u + y * w + z * d).tolist())
        pecas.append((contorno, [], ponto, 0.0, L))
    if not pecas:
        return None
    vertices, triangulos, _arestas = _malha(pecas)
    zs = [v[2] for v in vertices]
    alto = max(zs) - 0.05
    ordem = sorted(edificio.pavimentos, key=lambda p: p.cota)
    pav = next((p.id for p in ordem if p.cota >= alto), ordem[-1].id if ordem else "")
    return SolidoMalha(f"{chave}:{pav}:1", chave, TIPO_SOLDA, pav, 1, _silhueta(vertices), (), min(zs), max(zs), vertices=tuple(vertices),
                       triangulos=tuple(triangulos), arestas=(), cor=COR_ACO, volume_exato=0.0, nome="")


def furos_dos_parafusos(edificio, chapa: ps.ChapaMetalica, grupos=None) -> list[tuple[float, float, float]]:
    """(x m, y m, ø mm) dos parafusos perpendiculares à chapa que passam por ela, com o furo-padrão do diâmetro. `grupos`: só destes."""
    return list(_furos(edificio, chapa, grupos))


def _furos(edificio, chapa: ps.ChapaMetalica, grupos=None) -> list[tuple[float, float, float]]:
    if chapa.dobras:                                         # cada região plana, nas coordenadas da chapa aberta
        from estructo.geometria.chapa_dobrada import regioes
        partes = [_furos(edificio, r, grupos) for r in regioes(chapa)]
        return _FUROS(("regiões", *map(id, partes)), lambda: [f for x in partes for f in x], tuple(partes))
    grupos = _grupos_em(edificio, chapa) if grupos is None else grupos
    if not grupos:
        return _SEM_FUROS
    chave = (_texto(edificio, chapa), *(_texto(edificio, g) for g in grupos))
    achados = _FUROS(chave, lambda: _furos_dos_parafusos(chapa, grupos))
    duvidas = list(dict.fromkeys(x[1] for x in achados if x[1] is not None))
    if not duvidas:
        return _FUROS(("firmes", id(achados)), lambda: _pelo_valor(_FUROS, [f for f, _k, _p in achados]), (achados,))
    vizinhos = {k: _perto(edificio, grupos[k]) for k in duvidas}
    todos = [x for k in duvidas for x in vizinhos[k]]
    return _FUROS(("pilha", id(achados), chapa.id, *((k, *map(id, vizinhos[k])) for k in duvidas)),
                  lambda: _pelo_valor(_FUROS, [f for f, k, p in achados if k is None or _aperta(vizinhos[k], grupos[k], p, chapa)]), (achados, *todos))


def _em_volta(chapa: ps.ChapaMetalica) -> tuple[tuple, float]:
    """O centro da chapa e até onde um parafuso ainda pode furá-la."""
    xs, ys = zip(*chapa.contorno)
    z0, z1 = chapa.faixa
    return chapa.ponto((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2), \
        math.hypot(max(xs) - min(xs), max(ys) - min(ys)) / 2 + 2 * (NO_TUBO + abs(z0) + abs(z1))


def _grupos_em(edificio, chapa: ps.ChapaMetalica) -> list[ps.ParafusosMetalicos]:
    """Os grupos com algum parafuso em volta da chapa."""
    lidos = _lidos(edificio)
    if lidos is not None and "das_chapas" not in lidos:
        lugares = np.array([p for g in edificio.parafusos_metalicos for p in g.lugares], float).reshape(-1, 3)
        dono = np.repeat(np.arange(len(edificio.parafusos_metalicos)), [len(g.lugares) for g in edificio.parafusos_metalicos]).tolist()
        volta = [_em_volta(c) for c in edificio.chapas_metalicas]
        meio, raio = np.array([m for m, _r in volta], float).reshape(-1, 3), np.array([r for _m, r in volta]).reshape(-1, 1)
        tocam = _que_se_tocam((meio - raio, meio + raio), (lugares, lugares))
        lidos["das_chapas"] = {id(c): list(dict.fromkeys(dono[j] for j in tocam.get(i, ()))) for i, c in enumerate(edificio.chapas_metalicas)}
    if lidos is not None and id(chapa) in lidos["das_chapas"]:
        return [edificio.parafusos_metalicos[k] for k in lidos["das_chapas"][id(chapa)]]
    meio, raio = _em_volta(chapa)
    return [g for g in (lidos or {}).get("em_volta", {}).get(chapa.id, edificio.parafusos_metalicos)
            if any(abs(p[0] - meio[0]) <= raio and abs(p[1] - meio[1]) <= raio and abs(p[2] - meio[2]) <= raio for p in g.lugares)]


def _furos_dos_parafusos(chapa: ps.ChapaMetalica, grupos) -> list[tuple]:
    """[(furo, None ou a posição do grupo, o lugar)]: com a posição, a chapa não está no lugar do parafuso, e falta ver se ele a aperta."""
    from shapely.geometry import Point, Polygon
    saida, n = [], chapa.normal
    z0, z1 = chapa.faixa
    contorno = None
    for k, g in enumerate(grupos):
        cos = ps.escalar(g.direcao, n)
        if abs(cos) < DIRETO or g.pecas and chapa.id not in g.pecas:
            continue
        for p in g.lugares:
            x, y, z = chapa.no_plano(p)
            t = ((z0 + z1) / 2 - z) / cos                        # o furo é onde o parafuso passa no meio da espessura
            x, y = x + t * ps.escalar(g.direcao, chapa.u), y + t * ps.escalar(g.direcao, chapa.v)
            if z0 - alcance(g) <= z <= z1 + alcance(g):
                contorno = contorno or Polygon(chapa.contorno, chapa.aberturas)
                if contorno.contains(Point(x, y)):
                    saida.append(((x, y, g.largura_do_furo), None if z0 - 0.001 <= z <= z1 + 0.001 else k, p))
    return saida


def _aperta(vizinhos, grupo, lugar, chapa) -> bool:
    """A chapa que não está no lugar do parafuso só leva o furo quando está na pilha que ele aperta, e não quando apenas passa perto.
    `vizinhos`: as peças em volta do grupo."""
    lo, hi = np.array(lugar) - alcance(grupo), np.array(lugar) + alcance(grupo)
    vizinhos = [x for x in vizinhos if np.all(x.caixa[0] <= hi) and np.all(x.caixa[1] >= lo)]
    achada = pega(lugar, grupo.direcao, vizinhos, grupo.atravessa)
    return not achada.ids or chapa.id in achada.ids or all(x.id != chapa.id for x in vizinhos)


def com_os_oblongos(edificio, chapa: ps.ChapaMetalica) -> ps.ChapaMetalica:
    """AS.7c: a chapa com os furos oblongos dela e os que os parafusos pedem (`ParafusosMetalicos.oblongos`); a mesma, quando não há outros."""
    novos = []
    for g in _com_oblongos(edificio):
        forma = g.oblongo_em(chapa.id)
        if forma is None:
            continue
        novos += [(x, y, d, forma[0], 90.0 if forma[1] else 0.0) for x, y, d in _furos(edificio, chapa, [g])
                  if not any(math.dist((x, y), o[:2]) < 0.002 for o in (*chapa.oblongos, *novos))]
    return replace(chapa, oblongos=[*chapa.oblongos, *novos]) if novos else chapa


def _com_oblongos(edificio) -> list[ps.ParafusosMetalicos]:
    lidos = _lidos(edificio)
    if lidos is None:
        return [g for g in edificio.parafusos_metalicos if g.oblongos]
    if "com_oblongos" not in lidos:
        lidos["com_oblongos"] = [g for g in edificio.parafusos_metalicos if g.oblongos]
    return lidos["com_oblongos"]


def furos_da_chapa(edificio, chapa: ps.ChapaMetalica) -> list[tuple[float, float, float]]:
    """Os redondos: os lançados na chapa e os dos parafusos, sem repetir o mesmo furo nem o que é oblongo (`chapa.oblongos`). A grade não tem furo:
    o parafuso dela passa entre as barras (AS.6)."""
    chapa = com_os_oblongos(edificio, chapa)
    return _sem_repetir(chapa, _furos(edificio, chapa))


def _sem_repetir(chapa: ps.ChapaMetalica, dos_parafusos) -> list[tuple[float, float, float]]:
    if chapa.grade:
        return []
    saida = [tuple(map(float, f)) for f in chapa.furos]
    for f in dos_parafusos:
        if not any(math.dist(f[:2], g[:2]) < 0.002 for g in (*saida, *chapa.oblongos)):
            saida.append(f)
    return saida


def escareados_da_chapa(edificio, chapa: ps.ChapaMetalica, furos=None) -> list[tuple[float, float, float, float, float, str]]:
    """AS.7b: (x m, y m, ø do furo, ø da boca, ângulo do cone, face) das bocas que têm um furo menor embaixo; sem o furo, a boca não se abre."""
    if not chapa.escareados:
        return []
    return _escareados(chapa, furos_da_chapa(edificio, chapa) if furos is None else furos)


def _escareados(chapa: ps.ChapaMetalica, furos) -> list[tuple[float, float, float, float, float, str]]:
    return [(*f, *e[2:]) for e in chapa.escareados for f in furos if math.dist(e[:2], f[:2]) < 0.002 and e[2] > f[2] + 0.05]


def aneis_dos_escareados(chapa: ps.ChapaMetalica, escareados, n: int = 16) -> list:
    from estructo.geometria.chapa_dobrada import escareado
    return [escareado(*e, *chapa.faixa, n) for e in escareados]


def furos_dos_grupos(edificio, ident: str) -> list[tuple]:
    """AS.7c: [(grupo, centro do furo em m no espaço, largura mm)] dos parafusos que atravessam a peça."""
    meus = prismas(edificio, {ident})
    if not meus:
        return []
    lo, hi = np.min([q.caixa[0] for q in meus], axis=0) - ALCANCE, np.max([q.caixa[1] for q in meus], axis=0) + ALCANCE
    saida = []
    for g in edificio.parafusos_metalicos:
        p = np.array(g.lugares, float).reshape(-1, 3)
        if not ((p > lo) & (p < hi)).all(1).any():
            continue
        for x in pegas(edificio, g):
            for i, a, b in x.trechos:
                if i == ident:
                    saida.append((g, tuple(map(float, np.array(x.cabeca) + np.array(g.direcao, float) * (a + b) / 2)), g.largura_do_furo))
    return saida


def contornos_no_grupo(edificio, grupo, ident: str) -> list[list[tuple]]:
    """AS.7c: a volta do furo que o grupo abre na peça, em m no espaço, no meio da espessura de cada lugar."""
    from estructo.geometria.chapa_dobrada import oblongo
    chapa, meus = next((c for c in edificio.chapas_metalicas if c.id == ident), None), prismas(edificio, {ident})
    if not meus:
        return []
    forma, d = grupo.oblongo_em(ident), np.array(grupo.direcao, float)
    saida = []
    for g, centro, largura in furos_dos_grupos(edificio, ident):
        if g.id != grupo.id:
            continue
        eixo = np.array(chapa.u if chapa is not None and not chapa.dobras else meus[0].R[:, 0], float)
        a = eixo - float(eixo @ d) * d
        a /= np.linalg.norm(a)
        volta = oblongo(0.0, 0.0, largura, *((forma[0], 90.0 if forma[1] else 0.0) if forma else (largura, 0.0)))
        saida.append([tuple(map(float, np.array(centro) + x * a + y * np.cross(d, a))) for x, y in volta])
    return saida


def furos_na_borda(edificio, chapa: ps.ChapaMetalica) -> list[tuple[float, float, float]]:
    """Os furos que cortam a borda da chapa ou outro furo."""
    return _na_borda(chapa, furos_da_chapa(edificio, chapa))


def _na_borda(chapa: ps.ChapaMetalica, furos) -> list[tuple[float, float, float]]:
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    planas = [Polygon(chapa.contorno)]
    if chapa.dobras:
        from estructo.geometria.chapa_dobrada import aberta
        planas = aberta(chapa).planas
    if chapa.aberturas:                                      # MET.42b
        vazios = unary_union([Polygon(a) for a in chapa.aberturas])
        planas = [p.difference(vazios) for p in planas]
    return [f for k, f in enumerate(furos)
            if not any(g.contains(ps._disco(f)) for g in planas) or any(math.dist(f[:2], g[:2]) < (f[2] + g[2]) / 2000 for g in furos[:k])]


def _da_grade(chapa: ps.ChapaMetalica) -> list:
    """AS.5: as barras portantes, ao longo de `u`, e as de ligação, faceadas em cima, dentro do contorno."""
    from shapely.geometry import Polygon, box
    _h, t, passo, ligacao = (x / 1000.0 for x in ps.medidas_da_grade(chapa.grade))
    d, forma = ps.LIGACAO_DA_GRADE / 1000.0, Polygon(chapa.contorno)
    x0, y0, x1, y1 = forma.bounds
    z0, z1 = chapa.faixa
    cima = (z1 - d, z1) if chapa.normal[2] >= 0 else (z0, z0 + d)

    def lugares(a, b, passo_):
        n = max(1, math.floor((b - a) / passo_ + 1e-6))
        return [a + (b - a - n * passo_) / 2 + k * passo_ for k in range(n + 1)]
    faixas = [(box(x0, max(y0, y - t / 2), x1, min(y1, y + t / 2)), z0, z1) for y in lugares(y0, y1, passo)]
    faixas += [(box(max(x0, x - d / 2), y0, min(x1, x + d / 2), y1), *cima) for x in lugares(x0, x1, ligacao)]
    saida = []
    for faixa, a, b in faixas:
        corte = faixa.intersection(forma)
        for g in getattr(corte, "geoms", [corte]):
            if g.geom_type == "Polygon" and g.area > 1e-7:
                saida.append((list(g.exterior.coords)[:-1], [], chapa.ponto, a, b))
    return saida


def solidos_da_chapa(edificio, chapa: ps.ChapaMetalica) -> list:
    if chapa.aba:                                            # AS.9u4: a chapa em L são duas planas
        return _da_dobrada_em_l(edificio, chapa)
    chapa = com_os_oblongos(edificio, chapa)
    furos = _furos(edificio, chapa)
    return list(_SOLIDOS((_texto(edificio, chapa), id(furos), cotas_das_plantas(edificio)),
                         lambda: _solidos_da_chapa(ps.pavimento_de(edificio, chapa), chapa, _sem_repetir(chapa, furos)), (furos,)))


def _da_dobrada_em_l(edificio, chapa: ps.ChapaMetalica) -> list:
    pecas, area = [], chapa.area
    for c in (chapa, chapa.outra_aba):
        furos = furos_da_chapa(edificio, c)
        fora = furos_na_borda(edificio, c) if furos else []
        dentro = [f for f in furos if f not in fora]
        area -= sum(math.pi * (d / 2000.0) ** 2 for _x, _y, d in dentro)
        pecas.append((list(c.contorno), [_circulo(x, y, d / 2000.0) for x, y, d in dentro], c.ponto, *c.faixa))
    return _solido(ps.pavimento_de(edificio, chapa), chapa, TIPO_CHAPA, pecas, area * chapa.espessura / 1000.0)


def _solidos_da_chapa(pav: str, chapa: ps.ChapaMetalica, furos) -> list:
    # o furo que corta a borda aparece no aviso da fabricação; aqui a chapa fica inteira
    fora = _na_borda(chapa, furos) if furos else []
    dentro = [f for f in furos if f not in fora]
    if ps.trabalhada(chapa):
        cones = _escareados(chapa, dentro)
        retos = [f for f in dentro if not any(f[:2] == e[:2] for e in cones)]
        return _solido_trabalhado(pav, chapa, [*(_circulo(x, y, d / 2000.0) for x, y, d in retos), *aneis_dos_escareados(chapa, cones)])
    aneis = [_circulo(x, y, d / 2000.0) for x, y, d in dentro]
    area = chapa.area - sum(math.pi * (d / 2000.0) ** 2 for _x, _y, d in dentro)
    if chapa.grade:
        return _solido(pav, chapa, TIPO_CHAPA, _da_grade(chapa), area * chapa.espessura / 1000.0 * chapa.cheio)
    ponto = chapa.ponto
    if chapa.biseis:                                         # cada canto do contorno vai ao lugar dele na face
        na_face = {z: dict(zip(map(tuple, chapa.contorno), face)) for z, face in zip(chapa.faixa, chapa.nas_faces)}

        def ponto(x, y, z):
            return chapa.ponto(*na_face[z].get((x, y), (x, y)), z)
    return _solido(pav, chapa, TIPO_CHAPA, [(list(chapa.contorno), aneis, ponto, *chapa.faixa)], area * chapa.espessura / 1000.0 * chapa.cheio)


def concreto_da_bandeja(edificio, chapa: ps.ChapaMetalica) -> list:
    """AS.11g: o enchimento do degrau em bandeja, que não é peça de aço nem entra na fabricação."""
    from estructo.geometria.solidos import COR_ENCHIMENTO, ENCHIMENTO, Prancha
    from estructo.geometria.solidos_metalicos import _silhueta
    if not chapa.enchimento:
        return []
    base = chapa.origem[2] + chapa.espessura / 2000.0

    def ponto(x, y, z):
        return (*(o + x * a + y * b for o, a, b in zip(chapa.origem[:2], chapa.u, chapa.v)), base + z)
    vertices, triangulos, arestas = _malha([(chapa.enchimento, [], ponto, 0.0, chapa.concreto / 1000.0)])
    if chapa.normal[2] < 0.0:                                # o plano corre ao contrário do z daqui
        triangulos = [(a, c, b) for a, b, c in triangulos]
    pav, zs = ps.pavimento_de(edificio, chapa), [v[2] for v in vertices]
    return [Prancha(f"{chapa.id}:{pav}:2", chapa.id, TIPO_CHAPA, pav, 1, _silhueta(vertices), (), min(zs), max(zs), vertices=tuple(vertices), triangulos=tuple(triangulos),
                    arestas=tuple(arestas), cor=COR_ENCHIMENTO, volume_exato=chapa.volume_de_concreto, nome=f"{chapa.nome} concreto", material=ENCHIMENTO, cor_propria=COR_ENCHIMENTO)]


def contornos_dos_oblongos(chapa: ps.ChapaMetalica) -> list[list[tuple[float, float]]]:
    """Os vazios que não são furos redondos: os furos oblongos e as aberturas (MET.42b)."""
    from estructo.geometria.chapa_dobrada import oblongo
    return [*(oblongo(*o) for o in chapa.oblongos), *(list(map(tuple, a)) for a in chapa.aberturas)]


def _solido_trabalhado(pav: str, chapa: ps.ChapaMetalica, redondos) -> list:
    """AS.7: com dobras, chanfros de solda ou furos oblongos ou escareados."""
    from estructo.geometria.chapa_dobrada import corpo
    c = corpo(chapa, [*redondos, *contornos_dos_oblongos(chapa)])
    vertices, indices, triangulos = [], {}, []

    def indice(p) -> int:
        chave = tuple(round(float(x), 7) + 0.0 for x in p)
        if chave not in indices:
            indices[chave] = len(vertices)
            vertices.append(tuple(float(x) for x in p))
        return indices[chave]
    for contorno, vazios in c.faces:
        # cada face no plano dela, para triangular
        n = sum(np.cross(p - contorno[0], q - contorno[0]) for p, q in zip(contorno, np.roll(contorno, -1, 0)))
        w = _unitario(n)
        a = _unitario(np.cross(np.eye(3)[int(np.argmin(np.abs(w)))], w))
        b = np.cross(w, a)
        aneis = [contorno, *vazios]
        no_plano = [tuple((round(float(p @ a), 9), round(float(p @ b), 9)) for p in anel) for anel in aneis]
        planos, tampa = _tampa(no_plano[0], tuple(f if ps._area(f) < 0 else f[::-1] for f in no_plano[1:]))
        alto = float(contorno[0] @ w)
        meus = {tuple(round(float(x), 6) for x in (p @ a, p @ b)): indice(p) for anel in aneis for p in anel}
        ids = [meus.get((round(x, 6), round(y, 6))) for x, y in planos]
        ids = [i if i is not None else indice(x * a + y * b + alto * w) for i, (x, y) in zip(ids, planos)]
        triangulos += [t for i, j, k in tampa if len(set(t := (ids[i], ids[j], ids[k]))) == 3]
    arestas = {tuple(sorted(par)) for p, q in c.linhas if (par := (indice(p), indice(q)))[0] != par[1]}
    return _solido_da_malha(pav, chapa, TIPO_CHAPA, vertices, triangulos, sorted(arestas), c.volume)


def rosca_do_chumbador(grupo: ps.ParafusosMetalicos, espessura: float) -> float:
    """mm, do concreto à ponta: graute, chapa, arruela, porca e contraporca com folga (`aco.fabricacao.Regras`)."""
    from estructo.aco.fabricacao import PARAFUSOS
    return 10.0 * math.ceil((grupo.graute + espessura + 9.5 + 3 * PARAFUSOS[grupo.diametro][0] + 10) / 10.0)


def raio_do_gancho(grupo: ps.ParafusosMetalicos) -> float:
    """mm, no eixo da barra: o pino de dobramento da NBR 6118, 9.4.2.3, que é o da conta da ancoragem (`aco.ancoragem.Ancoragem.pino`)."""
    from estructo.aco.ancoragem import pino_de_dobramento
    from estructo.aco.fabricacao import PARAFUSOS
    d = PARAFUSOS[grupo.diametro][0]
    return (pino_de_dobramento(d, 500.0 if grupo.classe in ("CA-50", "ASTM A193 B7") else 250.0) + d) / 2


def corte_do_chumbador(grupo: ps.ParafusosMetalicos, espessura: float) -> float:
    """mm da barra: a haste e, no gancho em J, a meia volta (`raio_do_gancho`) e a ponta de 2·d."""
    from estructo.aco.fabricacao import PARAFUSOS
    d = PARAFUSOS[grupo.diametro][0]
    haste = grupo.embutimento + rosca_do_chumbador(grupo, espessura)
    return 10.0 * math.ceil((haste + ((math.pi - 1) * raio_do_gancho(grupo) + 1.5 * d if grupo.tipo == ps.GANCHO else 0.0)) / 10.0 - 1e-9)


TIPO_FUROS, BORDA_DO_FURO, RESSALTO = "Furos", 0.0015, 0.0003      # m: o anel que marca o furo sem parafuso nas duas faces


def _solido_dos_furos(pav: str, grupo: ps.ParafusosMetalicos, das_pegas, _cones=()) -> list:
    """AS.7d: um anel rente às paredes de cada furo, para ele se ver e se escolher. Não tem volume nem peso."""
    w, r = np.array(grupo.direcao, float), grupo.largura_do_furo / 2000.0
    a = _unitario(np.cross(np.eye(3)[int(np.argmin(np.abs(w)))], w))
    b, pecas = np.cross(w, a), []
    for g in das_pegas:
        o = np.array(g.cabeca, float)
        pecas += [(_circulo(0.0, 0.0, r, 24), [_circulo(0.0, 0.0, r - min(BORDA_DO_FURO, r / 3), 24)],
                   lambda x, y, z, o=o: tuple(float(c) for c in o + x * a + y * b + z * w), t0 - RESSALTO, t1 + RESSALTO) for _i, t0, t1 in g.trechos or (("", 0.0, 0.001),)]
    return _solido(pav, grupo, TIPO_FUROS, pecas, 0.0)


def _solido_dos_chumbadores(pav: str, grupo: ps.ParafusosMetalicos, das_pegas, _cones=()) -> list:
    """Haste, porca, contraporca e arruela em cima da chapa; embaixo, o gancho, a porca com placa ou só a ponta."""
    from estructo.aco.fabricacao import PARAFUSOS
    d = PARAFUSOS[grupo.diametro][0] / 1000.0
    w = -np.array(grupo.direcao, float)                          # para fora do concreto
    e = np.eye(3)[int(np.argmin(np.abs(w)))]
    a = _unitario(np.cross(e, w))
    b = np.cross(w, a)
    # o gancho vira para o meio do grupo
    centro = np.mean(np.array(grupo.lugares, float), axis=0)
    hexa = [(0.92 * d * math.cos(k * math.pi / 3), 0.92 * d * math.sin(k * math.pi / 3)) for k in range(6)]
    pecas, volume = [], 0.0
    for g, lugar in zip(das_pegas, grupo.lugares):
        o = np.array(g.cabeca if g.trechos else lugar, float)
        base = -(g.espessura + grupo.graute / 1000.0)            # a face do concreto, a partir do topo da chapa
        alto = base + rosca_do_chumbador(grupo, 1000.0 * g.espessura) / 1000.0
        fundo = base - grupo.embutimento / 1000.0

        def ponto(x, y, z, o=o):
            return tuple(float(c) for c in o + x * a + y * b + z * w)
        redondo, area = _circulo(0.0, 0.0, d / 2, 12), math.pi * d * d / 4
        pecas += [(_circulo(0.0, 0.0, 1.3 * d, 16), [], ponto, 0.0, 0.0095), (hexa, [], ponto, 0.0095, 0.0095 + 0.98 * d),
                  (hexa, [], ponto, 0.0095 + 0.98 * d, 0.0095 + 1.6 * d)]
        volume += abs(ps._area(hexa)) * 1.6 * d + math.pi * (1.3 * d) ** 2 * 0.0095
        if grupo.tipo == ps.GANCHO:
            raio = raio_do_gancho(grupo) / 1000.0
            pecas.append((redondo, [], ponto, fundo + d / 2 + raio, alto))
            r = centro - o
            r = r - (r @ w) * w
            r = _unitario(r) if np.linalg.norm(r) > 1e-6 else a
            volta = [np.array(o + (fundo + d / 2 + raio) * w + raio * (1 - math.cos(t)) * r - raio * math.sin(t) * w) for t in np.linspace(0, math.pi, 9)]
            volta.append(volta[-1] + 2 * d * w)
            for p, q in zip(volta, volta[1:]):
                x = _unitario(q - p)
                y1 = _unitario(np.cross(np.eye(3)[int(np.argmin(np.abs(x)))], x))
                y2 = np.cross(x, y1)
                pecas.append((redondo, [], lambda u, v, z, p=p, x=x, y1=y1, y2=y2: tuple(float(c) for c in p + u * y1 + v * y2 + z * x), 0.0,
                              float(np.linalg.norm(q - p))))
            volume += area * corte_do_chumbador(grupo, 1000.0 * g.espessura) / 1000.0
        else:
            pecas.append((redondo, [], ponto, fundo, alto))
            volume += area * (alto - fundo)
            if grupo.tipo == ps.COM_PLACA:
                lado = 2 * d
                pecas += [([(-lado, -lado), (lado, -lado), (lado, lado), (-lado, lado)], [], ponto, fundo + d, fundo + d + 0.0095),
                          (hexa, [], ponto, fundo + 0.1 * d, fundo + d)]
                volume += 4 * lado * lado * 0.0095
            elif grupo.tipo == ps.PARABOLT:
                pecas.append((_circulo(0.0, 0.0, 0.62 * d, 12), [], ponto, fundo, fundo + 2 * d))
    return _solido(pav, grupo, TIPO_PARAFUSOS, pecas, volume)


def _unitario(v) -> np.ndarray:
    return np.asarray(v, float) / float(np.linalg.norm(v))


def solidos_dos_parafusos(edificio, grupo: ps.ParafusosMetalicos) -> list:
    """Cabeça, haste e porca de cada parafuso, com a haste do comprimento comercial."""
    texto = _texto(edificio, grupo)
    das_pegas = _pegas(texto, grupo, _perto(edificio, grupo))
    fazer = _solido_dos_chumbadores if grupo.chumbador else _solido_dos_furos if grupo.so_furo else _solido_dos_parafusos
    cones = tuple(cabeca_escareada(edificio, grupo, g) for g in das_pegas) if _das_chapas(edificio, "escareados") else (None,) * len(das_pegas)
    return list(_SOLIDOS((texto, id(das_pegas), cones, cotas_das_plantas(edificio)),
                         lambda: fazer(ps.pavimento_de(edificio, grupo), grupo, das_pegas, cones), (das_pegas,)))


def _solido_dos_parafusos(pav: str, grupo: ps.ParafusosMetalicos, das_pegas, cones) -> list:
    from estructo.aco.fabricacao import PARAFUSOS, polegadas
    d = PARAFUSOS[grupo.diametro][0] / 1000.0
    w = np.array(grupo.direcao, float)
    e = np.eye(3)[int(np.argmin(np.abs(w)))]
    a = np.cross(e, w)
    a /= np.linalg.norm(a)
    b = np.cross(w, a)
    hexa = [(0.92 * d * math.cos(k * math.pi / 3), 0.92 * d * math.sin(k * math.pi / 3)) for k in range(6)]
    pecas, volume = [], 0.0
    area_hexa = abs(ps._area(hexa))
    for g, cone in zip(das_pegas, cones):
        o, haste = np.array(g.cabeca), polegadas(comprimento(grupo, g.espessura)) / 1000.0

        def ponto(x, y, z, o=o):
            return tuple(float(c) for c in o + x * a + y * b + z * w)
        redondo, porca = _circulo(0.0, 0.0, d / 2, 12), (hexa, [], ponto, g.espessura, g.espessura + 0.98 * d)
        if cone is None:
            pecas += [(hexa, [], ponto, -0.63 * d, 0.0), (redondo, [], ponto, 0.0, haste), porca]
            volume += area_hexa * 1.61 * d + math.pi * d * d / 4 * (haste - 0.98 * d)
            continue
        raio, alto = cone[0] / 2000.0, cone[1] / 1000.0

        def no_cone(x, y, z, ponto=ponto, raio=raio, alto=alto):
            k = 1.0 - z / alto * (1.0 - d / 2 / raio)        # o contorno dado é o da face da chapa
            return ponto(k * x, k * y, z)
        pecas += [(_circulo(0.0, 0.0, raio, 24), [], no_cone, 0.0, alto), (redondo, [], ponto, alto, haste), porca]
        volume += area_hexa * 0.98 * d + math.pi * (d * d / 4 * (haste - 0.98 * d - alto) + alto / 3 * (raio * raio + raio * d / 2 + d * d / 4))
    return _solido(pav, grupo, TIPO_PARAFUSOS, pecas, volume)
