"""Locação dos pilares e detalhes das bases da estrutura metálica (MET.22d): o bloco, o grout, a chapa, os chumbadores e a vista. Sem Qt."""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import (
    ESCALAS_DE_PLANTA,
    LIGACOES,
    MONTAGEM,
    N_CHAPA,
    N_CHUMBADOR,
    N_CORTE,
    N_EIXO,
    N_MARCA,
    N_PERFIL,
    N_QUADRO,
    PLANTA_MM,
    _documento,
    _escala,
    _Folha,
    _largura,
    _tracejar,
    _unicos,
)
from estructo.aplicacoes.sapata_desenho import N_COTA
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd

IGUAL = 6.0                      # mm: a mesma base
MESMA_ESPESSURA = 0.6            # mm: a placa de 1" ora é 25, ora 25,4
NA_BORDA = 0.04                  # do tamanho da obra: o pilar é do contorno


@dataclass(eq=False)
class Base:
    """A fundação e o que está sobre ela, nos eixos do pilar: x no eixo de u, y na alma (mm, planta)."""
    pilares: list
    centro: np.ndarray
    x: np.ndarray
    y: np.ndarray
    bloco: list
    topo: float
    altura: float
    nominal: bool
    chapas: list = field(default_factory=list)            # [(contorno, z de baixo, z de cima)]
    arruelas: list = field(default_factory=list)          # [(contorno, z de baixo, z de cima, marca)]
    porcas: list = field(default_factory=list)            # [(x, y, z0, z1, meia largura)]
    grouts: list = field(default_factory=list)            # [(contorno de baixo, de cima, z0, z1)]
    chumbadores: list = field(default_factory=list)       # [(pontos (n, 3) nos eixos da base, d, nome)]
    ancoras: list = field(default_factory=list)           # [(contorno, z de baixo, z de cima)]: a porca e a placa no fundo do chumbador reto
    do_modelo: mc.DaBase | None = None                    # os aços, o tipo do chumbador e a solda; None: a base típica dos critérios
    numero: int = 0

    def planta(self, q) -> tuple[float, float]:
        w = np.asarray(q, float)[:2] - self.centro[:2]
        return float(w @ self.x[:2]), float(w @ self.y[:2])

    def local(self, q) -> np.ndarray:
        w = np.asarray(q, float) - self.centro
        return np.array([w @ self.x, w @ self.y, w[2]])

    def chave(self, giro: int) -> list:
        s = -1.0 if giro else 1.0
        itens = [("b", *sorted((round(s * x, 1), round(s * y, 1)) for x, y in self.bloco))] + [("a", self.altura)]
        itens += [("c", *sorted((round(s * x, 1), round(s * y, 1)) for x, y in c)) for c, _a, _b in self.chapas]
        itens += sorted(("h", n, round(s * p[0][0], 1), round(s * p[0][1], 1), round(p[0][2], 1), round(p[:, 2].min(), 1)) for p, _d, n in self.chumbadores)
        return itens


def _iguais(a: Base, b: Base) -> int | None:
    """0 ou 1 (meia volta) se são a mesma base."""
    if [len(x) for x in (a.chapas, a.chumbadores, a.pilares, a.ancoras)] != [len(x) for x in (b.chapas, b.chumbadores, b.pilares, b.ancoras)] or abs(a.altura - b.altura) > IGUAL or \
            a.do_modelo != b.do_modelo or sorted(p.perfil for p in a.pilares) != sorted(p.perfil for p in b.pilares):
        return None
    for giro in (0, 1):
        s = -1.0 if giro else 1.0
        if _mesmos(a.bloco, [(s * x, s * y) for x, y in b.bloco]) and \
                all(any(_mesmos(c[0], [(s * x, s * y) for x, y in d[0]]) and abs((c[2] - c[1]) - (d[2] - d[1])) < MESMA_ESPESSURA for d in b.chapas)
                    for c in a.chapas) and \
                _mesmos([(*p[0], p[:, 2].min()) for p, _d, _n in a.chumbadores], [(s * p[0][0], s * p[0][1], p[0][2], p[:, 2].min()) for p, _d, _n in b.chumbadores]) and \
                Counter(n for _p, _d, n in a.chumbadores) == Counter(n for _p, _d, n in b.chumbadores):
            return giro
    return None


def _mesmos(ps, qs) -> bool:
    if len(ps) != len(qs):
        return False
    a, b = np.array(ps, float), np.array(qs, float)
    if not len(a) or not len(b):
        return len(a) == len(b)
    return bool((np.linalg.norm(a[:, None] - b[None], axis=2).min(1) < IGUAL).all())


def _contorno(c: vs.Corpo, cima: bool = True) -> list:
    """A face horizontal de cima (ou de baixo) do corpo: [(x, y)]."""
    faces = [f for f in c.faces if np.ptp(f[:, 2]) < 0.5]
    f = (max if cima else min)(faces, key=lambda q: (q[0, 2], len(q)) if cima else (q[0, 2], -len(q)))
    return [tuple(p[:2]) for p in _sem_alinhados(f)]


def _sem_alinhados(f) -> list:
    n = len(f)
    fica = [k for k in range(n) if abs(vs.cruz(f[k] - f[k - 1], f[(k + 1) % n] - f[k])[2]) > 1.0]
    return [f[k] for k in fica]


def bases(cena: mc.Cena) -> list[Base]:
    """Uma por bloco com pilar em cima, já com o número: as iguais têm o mesmo."""
    from shapely.geometry import Point, Polygon
    saida: list[Base] = []
    pes = [(p, p.ponto(p.s0)) for p in cena.pilares]
    meios = {g: np.array([(c.caixa[0] + c.caixa[1]) / 2 for c in getattr(cena, g)]).reshape(-1, 3) for g in ("arruelas", "porcas", "grouts")}
    for b in cena.blocos:
        pts = _contorno(b)
        poli, topo = Polygon(pts), float(b.caixa[1][2])
        em_cima = [(p, q) for p, q in pes if abs(q[2] - topo) < 400 and poli.contains(Point(q[:2]))]
        if not em_cima:
            continue
        em_cima.sort(key=lambda i: (round(i[1][0], -1), round(i[1][1], -1)))
        p, q = em_cima[0]
        x, y = p.R[:, 1].copy(), p.R[:, 2].copy()
        if len(em_cima) > 1:                               # dois pilares no bloco: ao longo dele
            y = em_cima[1][1] - q
            y[2] = 0.0
            y /= np.linalg.norm(y)
            x = np.cross(y, mv.Z)
            q = (q + em_cima[-1][1]) / 2
        elif np.cross(x, y)[2] < 0:
            x = -x
        o = Base([i[0] for i in em_cima], np.array([q[0], q[1], topo]), x, y, [], topo, topo - float(b.caixa[0][2]), b.dados == "nominal")
        o.bloco = [o.planta(v) for v in pts]
        o.do_modelo = cena.bases_do_modelo.get(p.elemento_id)
        lo, hi = b.caixa[0] - 5, b.caixa[1] + 5
        for i in em_cima:
            chapas = [c for c in i[0].corpos if c.tipo == pd.CHAPA and c.caixa[0][2] < topo + 150 and c.caixa[1][2] - c.caixa[0][2] < 80]
            for c in sorted(chapas, key=lambda c: c.caixa[0][2])[:1]:
                o.chapas.append(([o.planta(v) for v in _contorno(c)], c.caixa[0][2] - topo, c.caixa[1][2] - topo))

        def dentro(grupo: str, lo=lo, hi=hi, topo=topo) -> list:
            m = meios[grupo]
            dela = (m[:, :2] > lo[:2]).all(1) & (m[:, :2] < hi[:2]).all(1) & (topo - 200 < m[:, 2]) & (m[:, 2] < topo + 400)
            return [getattr(cena, grupo)[k] for k in np.flatnonzero(dela) if any(np.ptp(q[:, 2]) < 0.5 for q in getattr(cena, grupo)[k].faces)]
        o.arruelas = [([o.planta(v) for v in _contorno(c)], c.caixa[0][2] - topo, c.caixa[1][2] - topo, getattr(c.dados, "marca", "")) for c in dentro("arruelas")]
        o.porcas = [(*o.planta((c.caixa[0] + c.caixa[1]) / 2), c.caixa[0][2] - topo, c.caixa[1][2] - topo, float(min(c.caixa[1][:2] - c.caixa[0][:2])) / 2)
                    for c in dentro("porcas")]
        o.grouts = [([o.planta(v) for v in _contorno(c, False)], [o.planta(v) for v in _contorno(c)], c.caixa[0][2] - topo, c.caixa[1][2] - topo)
                    for c in dentro("grouts")]
        o.chumbadores = [(np.array([o.local(v) for v in c.eixo]), c.d, c.nome) for c in cena.chumbadores
                         if (c.eixo[0][:2] > lo[:2]).all() and (c.eixo[0][:2] < hi[:2]).all() and abs(c.eixo[0][2] - topo) < 600]
        o.ancoras = [([o.planta(v) for v in _contorno(c)], c.caixa[0][2] - topo, c.caixa[1][2] - topo) for c in cena.ancoras
                     if (c.caixa[0][:2] > lo[:2]).all() and (c.caixa[1][:2] < hi[:2]).all() and abs(c.caixa[1][2] - topo) < 3000 and
                     any(np.ptp(q[:, 2]) < 0.5 for q in c.faces)]
        saida.append(o)
    # as formas, da base com mais chumbadores para a com menos
    formas: list[list[Base]] = []
    for o in saida:
        achou = next((g for g in formas if (_iguais(g[0], o)) is not None), None)
        if achou is None:
            formas.append([o])
        else:
            if _iguais(achou[0], o) == 1:
                _virar(o)
            achou.append(o)
    formas.sort(key=lambda g: (len(g[0].pilares), -max(map(_area, (c for c, _a, _b in g[0].chapas)), default=0), -len(g)))
    for n, g in enumerate(formas, 1):
        for o in g:
            o.numero = n
    return saida


def _virar(o: Base) -> None:
    o.x, o.y = -o.x, -o.y

    def v(c):
        return [(-x, -y) for x, y in c]
    o.bloco = v(o.bloco)
    o.chapas = [(v(c), a, b) for c, a, b in o.chapas]
    o.arruelas = [(v(c), a, b, m) for c, a, b, m in o.arruelas]
    o.grouts = [(v(c), v(d), a, b) for c, d, a, b in o.grouts]
    o.ancoras = [(v(c), a, b) for c, a, b in o.ancoras]
    o.porcas = [(-x, -y, a, b, m) for x, y, a, b, m in o.porcas]
    o.chumbadores = [(p * (-1.0, -1.0, 1.0), d, n) for p, d, n in o.chumbadores]


def caixa_em_planta(pontos) -> tuple:
    xs, ys = zip(*pontos)
    return min(xs), min(ys), max(xs), max(ys)


def _area(c) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, [*c[1:], c[0]]))) / 2


def _no_edificio(o: Base, c) -> list:
    """m, nos eixos do edifício."""
    return [tuple((o.centro[:2] + x * o.x[:2] + y * o.y[:2]) / 1000) for x, y in c]


# --- a planta -------------------------------------------------------------------------------------------------------------
def _marca_da_arruela(o, b: Base) -> list[tuple[str, int]]:
    """A marca na lista de chapas da arruela da base típica, pelo tamanho dela; a do modelo já vem marcada."""
    lados = {round(max(q[0] for q in c) - min(q[0] for q in c)) for c, _a, _b, _m in b.arruelas}
    return [(m, 1) for c, m in o.f.chapas.items() if getattr(c, "prefixo", "") == fb.ARRUELA and round(c.largura) in lados][:1]


def _planta_da_base(f: _Folha, o: Base, simples: bool = False) -> None:
    """O bloco, o grout, a chapa, o pilar, as arruelas e os ganchos, nos eixos de `f.em`/`f.p` (mm da base)."""
    fora = [g[0] for g in o.grouts] or [c for c, _a, _b in o.chapas]
    mv.hachura(f, o.bloco, "Concreto", 0.6 if simples else 1.0, fora)
    for g in o.grouts:
        if not simples:
            mv.hachura(f, g[0], "Concreto", 0.45, [g[1]])
            for a in g[0]:
                f.reta(mv.N_CONCRETO, a, min(g[1], key=lambda b, a=a: math.dist(a, b)))
    for c, _a, _b in o.chapas:
        f.anel(N_CHAPA, c)
    for p in o.pilares:
        corte = p.ponto(p.s0)[2] + 90.0
        ls = mv.linhas(f, [c for c in p.corpos if c.caixa[1][2] > corte and c.caixa[0][2] < corte and c.tipo == pd.PERFIL], o.centro, o.x, o.y,
                       [((0, 0, corte), (0, 0, -1.0))], limpar=False)
        for x in ls:
            if x.cortada:
                f.reta(N_PERFIL, x.a, x.b)
        for c in p.corpos if p.nome and not simples else ():  # AS.2y: as nervuras do arquivo em cima da placa
            if c.tipo == pd.CHAPA and 1.0 < c.caixa[0][2] - o.topo < 60.0 and np.ptp(np.array(c.caixa), 0)[2] > 40.0:
                x0, y0, x1, y1 = caixa_em_planta([o.planta(v) for fa in c.faces for v in fa])
                f.anel(N_CHAPA, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    for pts, d, _n in o.chumbadores:
        c = pts[:, :2]
        if not simples:
            mv.barra(f, _planas(c), d, roscada=True)
            for r in (0.95, 0.5):
                f.prim(N_CHUMBADOR, "Círculo", [f.p(c[0])], raio=r * d * f.k / 1000)
        elif np.linalg.norm(c[-1] - c[0]) > d:
            f.reta(N_CHUMBADOR, tuple(c[0]), tuple(c[-1]))
    for c, _a, _b, _m in o.arruelas:
        f.anel(N_CHAPA, c)


def _planas(c) -> list:
    """O gancho em planta: do pé da barra à ponta."""
    fim = max(range(len(c)), key=lambda k: float(np.linalg.norm(c[k] - c[0])))
    return [c[0], c[fim]]


LOCACAO = "Locação dos pilares"


def locacao(o, cena: mc.Cena, lista: list[Base]):
    centros = [tuple(p.ponto(p.s0)[:2] / 1000) for b in lista for p in b.pilares]
    x0, y0, x1, y1 = caixa_em_planta([q for b in lista for q in _no_edificio(b, b.bloco)] + centros)
    f = _Folha(o.escala(LOCACAO, _escala(ESCALAS_DE_PLANTA, (1000 * (x1 - x0), PLANTA_MM[0] - 60), (1000 * (y1 - y0), PLANTA_MM[1] + 65))))
    oc = mv.Ocupado()
    for b in lista:
        c = _no_edificio(b, b.bloco)
        xs, ys = zip(*c)
        oc.caixa(min(xs), min(ys), max(xs), max(ys))
    for b in lista:
        _em(f, b)
        _planta_da_base(f, b, simples=True)
    f.em(0.0, 0.0)
    mv.eixos(f, o.eixos, (x0, y0, x1, y1), (26.2 * f.mm, 20.7 * f.mm, 20.7 * f.mm, 26.2 * f.mm), oc=oc)
    if cena.lidas:                                           # AS.2y: o texto da base não cai em cima do eixo
        for _nome, (ax, ay), (dx, _dy) in o.eixos:
            k = 0.3 * f.mm
            oc.caixa(*((x0, ay - k, x1, ay + k) if dx else (ax - k, y0, ax + k, y1)))
    _cotas_da_locacao(f, o, lista, (x0, y0, x1, y1), oc)
    for b in lista:
        _giro(f, b, oc)
    for b in lista:
        c = _no_edificio(b, b.bloco)
        cx, cy = np.mean(c, axis=0)
        r = min(math.dist(c[0], c[1]), math.dist(c[1], c[2])) / 2
        marcas = Counter(cena.nome(p.marca) for p in b.pilares)
        fora = (cx - (x0 + x1) / 2, cy - (y0 + y1) / 2)
        n = math.hypot(*fora) or 1.0
        mv.chamada_livre(f, oc, [f"BASE {b.numero:02d}", *(f"{k}X {m}" if k > 1 else m for m, k in marcas.items())], (float(cx), float(cy)), r,
                         preferir=(-fora[0] / n, -fora[1] / n))
    _rodape(f, "PLANTA DE LOCAÇÃO DOS PILARES", cena)
    return _documento(f, LOCACAO, MONTAGEM, 1)


def _em(f: _Folha, b: Base) -> None:
    """Os eixos da base na folha em metros do edifício."""
    f.em(0.0, 0.0)
    f.p = lambda q: tuple(float(v) for v in (b.centro[:2] + q[0] * b.x[:2] + q[1] * b.y[:2]) / 1000)


def _rodape(f: _Folha, texto: str, cena: mc.Cena, notas=()) -> None:
    x0, y0, x1, _y1 = f.caixa()
    y = y0 - 2.2 * f.t
    mv.titulo(f, texto, (x0, y))
    for k, n in enumerate(notas):
        f.texto(N_QUADRO, n, (x0, y - (5.2 + 1.7 * k) * f.t), alinhar="esquerda")
    if cena.prefixo:
        w = (_largura(f"* = {cena.prefixo}", 2.5) + 8) * f.mm
        mv.legenda(f, cena.prefixo, (x1 - w, y + 1.5 * f.t))


def _giro(f: _Folha, b: Base, oc) -> None:
    """O ângulo do bloco com os eixos do edifício, a partir de um canto dele."""
    a = math.degrees(math.atan2(b.y[1], b.y[0])) % 90.0
    if min(a, 90.0 - a) < 0.5:
        return
    c = _no_edificio(b, b.bloco)
    L = 7.0 * f.mm
    melhor = None
    for k, v in enumerate(c):                              # do vértice, a aresta que desce e a vertical (ou a horizontal)
        for w in (c[k - 1], c[(k + 1) % len(c)]):
            d = math.atan2(w[1] - v[1], w[0] - v[0])
            reto = round(d / (math.pi / 2)) * math.pi / 2
            for alvo in (reto,):
                dif = d - alvo
                if abs(dif) < math.radians(0.5):
                    continue
                m = (d + alvo) / 2
                q = (v[0] + (math.dist(v, w) + 0 * L) * 0, v[1])
                p = (w[0] + L * math.cos(m), w[1] + L * math.sin(m))
                r = math.dist(v, w) + 4.0 * f.mm
                p = (v[0] + (r + 1.8 * f.mm) * math.cos(m), v[1] + (r + 1.8 * f.mm) * math.sin(m))
                z = 2.6 * f.mm
                peso = oc.peso((p[0] - z, p[1] - z, p[0] + z, p[1] + z)) + 0.02 * r / f.mm
                if melhor is None or peso < melhor[0]:
                    melhor = (peso, v, d, alvo, r, p, z, q)
    if melhor is None:
        return
    _peso, v, d, alvo, r, p, z, _q = melhor
    for a in (d, alvo):
        inicio = r - 4.0 * f.mm if a == d else 0.0
        _tracejar(f, N_COTA, (v[0] + inicio * math.cos(a), v[1] + inicio * math.sin(a)),
                  (v[0] + (r + 1.2 * f.mm) * math.cos(a), v[1] + (r + 1.2 * f.mm) * math.sin(a)), mv.TRACO_LONGO)
    mv.angulo(f, v, alvo, d, r)
    oc.caixa(p[0] - z, p[1] - z, p[0] + z, p[1] + z)


def _cotas_da_locacao(f: _Folha, o, lista: list[Base], caixa, oc) -> None:
    """Por fora, os pilares que se alcançam de cada lado, amarrados aos eixos; por dentro, cada linha de pilares aos eixos vizinhos."""
    from shapely.geometry import MultiPoint, Point
    ex, ey = mv.ortogonais(o.eixos)
    exs, eys = [v for v, _n in ex], [v for v, _n in ey]
    x0, y0, x1, y1 = caixa
    pilares = [(p, *(p.ponto(p.s0)[:2] / 1000)) for b in lista for p in b.pilares]
    if not pilares:
        return
    comum = Counter(p.perfil for p, _x, _y in pilares).most_common(1)[0][0]
    pesados = max((pf_altura(p) for p, _x, _y in pilares), default=0)
    principal = {p.perfil for p, _x, _y in pilares if pf_altura(p) > 0.95 * pesados} | {comum}
    casco = MultiPoint([(x, y) for _p, x, y in pilares]).convex_hull.boundary
    na_borda = [casco.distance(Point(x, y)) < NA_BORDA * max(x1 - x0, y1 - y0) for _p, x, y in pilares]

    def livre(k: int, eixo: int, sinal: float) -> bool:
        """Se a linha do pilar até a cota de fora não passa por cima de outro bloco."""
        _p, *q = pilares[k]
        outro = 1 - eixo
        return not any(j != k and 0.01 < abs(w[1 + eixo] - q[eixo]) < 0.3 and (w[1 + outro] - q[outro]) * sinal > 0 for j, w in enumerate(pilares))
    meio = ((x0 + x1) / 2, (y0 + y1) / 2)
    lados: dict[tuple, list] = {(0, 1): [], (0, -1): [], (1, -1): [], (1, 1): []}      # (coordenada medida, lado)
    dentro: tuple[list, list] = ([], [])
    fora: tuple[list, list] = ([], [])                       # as linhas de cota de fora: a de dentro não encosta nelas
    for k, (_p, *q) in enumerate(pilares):
        for eixo in (0, 1):
            outro = 1 - eixo
            perto = 1 if q[outro] >= meio[outro] else -1
            if na_borda[k] and livre(k, eixo, perto):
                lados[(eixo, perto)].append(k)
            elif min((abs(q[eixo] - v) for v in (exs if eixo == 0 else eys)), default=1.0) > 0.005:
                dentro[eixo].append(k)
    for (eixo, sinal), ks in lados.items():
        es = exs if eixo == 0 else eys
        borda = {(0, 1): y1, (0, -1): y0, (1, -1): x0, (1, 1): x1}[(eixo, sinal)]
        s = float(sinal)
        filas = []
        pos = {round(pilares[k][1 + eixo], 4): pilares[k][2 - eixo] for k in ks}
        grandes = [round(pilares[k][1 + eixo], 4) for k in ks if pilares[k][0].perfil in principal]
        if len(pos) > len(grandes) and pos:
            filas.append((sorted(pos), pos, 6.2))
        if grandes and _unicos([*grandes, *es], 0.002) != _unicos(es, 0.002):
            filas.append((sorted({*grandes, *_vizinhos(es, grandes)}), {k: v for k, v in pos.items() if k in grandes}, 6.0))
        if len(es) > 1:
            filas.append((es, {}, 5.5))
            if len(es) > 2 and (eixo, sinal) in ((0, 1), (1, -1)):           # o total de um lado só
                filas.append(([es[0], es[-1]], {}, 5.5))
        onde = borda + s * 2.5 * f.mm
        for vs_, pes, passo in filas:
            onde += s * passo * f.mm
            mv.corrente(f, vs_, onde, eixo == 1, pes, oc)
            fora[eixo].append(onde)
    for eixo in (0, 1):                                      # os de dentro: por linha
        es = exs if eixo == 0 else eys
        linhas: dict[tuple, list[int]] = {}
        for k in dentro[eixo]:                               # os do mesmo perfil, entre os mesmos eixos, do mesmo lado
            v, w = pilares[k][1 + eixo], pilares[k][2 - eixo]
            linhas.setdefault((pilares[k][0].perfil, sum(e < v for e in es), sum(e < w for e in (eys if eixo == 0 else exs)), w > meio[1 - eixo]), []).append(k)
        for g in linhas.values():
            for trecho in _trechos(sorted(pilares[k][1 + eixo] for k in g), es):
                pes = {round(pilares[k][1 + eixo], 4): pilares[k][2 - eixo] for k in g}
                base = float(np.mean([pilares[k][2 - eixo] for k in g]))
                valores = [round(v, 4) for v in trecho]
                melhor = min(((oc.peso(_faixa(eixo, valores, base + d * f.mm, f)) + 0.03 * abs(d) + 9.0 * any(o.cena.lidas and abs(base + d * f.mm - v) < 5.0 * f.mm for v in fora[eixo]), d)
                              for d in (9, -9, 12, -12, 16, -16, 20, -20, 25, -25, 30, -30)))
                onde = base + melhor[1] * f.mm
                mv.corrente(f, valores, onde, eixo == 1, {v: p for v, p in pes.items() if v in valores}, oc)


def _faixa(eixo: int, valores, onde: float, f) -> tuple:
    a, b = min(valores), max(valores)
    return (a, onde - 0.5 * f.mm, b, onde + 2.8 * f.mm) if eixo == 0 else (onde - 2.8 * f.mm, a, onde + 0.5 * f.mm, b)


def pf_altura(p: mc.Peca) -> float:
    from estructo.modelo import perfis_metalicos as pf
    try:
        q = pf.perfil(p.perfil)
        return q.h * q.b
    except Exception:
        return 0.0


def _vizinhos(es, valores) -> list:
    """Os eixos de um pouco antes a um pouco depois dos valores."""
    if not es:
        return []
    a, b = min(valores), max(valores)
    antes, depois = [e for e in es if e <= a], [e for e in es if e >= b]
    i, j = (antes[-1] if antes else es[0]), (depois[0] if depois else es[-1])
    return [e for e in es if i <= e <= j]


def _trechos(valores, es) -> list:
    """Os pilares da linha com os eixos dos lados; o vão largo sem pilar no meio separa em trechos."""
    if not es:
        return [valores] if len(valores) > 1 else []
    saida: list[list[float]] = []
    for v in valores:
        antes, depois = [e for e in es if e <= v], [e for e in es if e >= v]
        cerca = [*(antes[-1:]), v, *(depois[:1])]
        if not antes or not depois:
            pass
        if saida and saida[-1][-1] >= cerca[0] - 1e-6:
            saida[-1] = sorted({*saida[-1], *cerca})
        else:
            saida.append(cerca)
    return [s for s in saida if len(s) > 1]


# --- os detalhes ------------------------------------------------------------------------------------------------------------
def detalhes(o, cena: mc.Cena, lista: list[Base], verificada=None) -> list:
    """`verificada`: {«Base 01»: a linha embaixo do título, da ligação dimensionada} (MET.22c)."""
    por: dict[int, list[Base]] = {}
    for b in lista:
        por.setdefault(b.numero, []).append(b)
    return [_detalhe(o, cena, n, bs, 200 + n, (verificada or {}).get(f"Base {n:02d}", "")) for n, bs in sorted(por.items())]


def nome_do_desenho(numero: int) -> str:
    return f"Base {numero:02d}"


def _detalhe(o, cena: mc.Cena, numero: int, bs: list[Base], ordem: int, sob: str = ""):
    """Em quatro quadrantes, como os outros detalhes de ligação (Eng. Rodrigo, 01/01/2027): a planta, a elevação embaixo dela, a vista de lado com as
    alturas e a perspectiva."""
    from estructo.aplicacoes import metalica_ligacoes_lidas as ll
    nome, b = nome_do_desenho(numero), bs[0]
    f = _Folha(o.escala(nome, 10 if b.pilares[0].nome else o.escala_tipica("base")))
    partes, caixas = [], []
    for desenho in (lambda: _vista(f, o, de_frente(b), cotas=False), lambda: desenhar(f, o, b), lambda: _vista(f, o, b), lambda: _perspectiva(f, cena, b)):
        f.em(0.0, 0.0)
        f.__dict__.pop("p", None)
        desenho()
        partes.append(f.objetos[:])
        caixas.append(ll._caixa(f))
        f.objetos.clear()
    f.__dict__.pop("p", None)
    ll.em_quadrantes(f, partes, caixas, f"DETALHE BASE {numero:02d} ({len(bs)}X)", "\n".join(x for x in (sob, *_materiais(b), *_do_arquivo(b, b.pilares[0])) if x))
    marcas = {cena.nome(q.marca) for x in bs for q in x.pilares}
    return _documento(f, nome, LIGACOES, ordem, pecas=sorted(marcas))


def de_frente(b: Base) -> Base:
    """A mesma base com o x dela no lugar do y: a vista de lado desta é a de frente, com a direita da planta à direita."""
    def g(q):
        return (-q[1], q[0], *q[2:])

    def contorno(c):
        return [g(q) for q in c]
    return replace(b, x=-b.y, y=b.x, bloco=contorno(b.bloco), chapas=[(contorno(c), *z) for c, *z in b.chapas], arruelas=[(contorno(c), *z) for c, *z in b.arruelas],
                   porcas=[(*g(q[:2]), *q[2:]) for q in b.porcas], grouts=[(contorno(x), contorno(y), *z) for x, y, *z in b.grouts],
                   chumbadores=[(np.column_stack([-p[:, 1], p[:, 0], p[:, 2]]), *resto) for p, *resto in b.chumbadores], ancoras=[(contorno(c), *z) for c, *z in b.ancoras])


def _perspectiva(f: _Folha, cena: mc.Cena, b: Base) -> None:
    """Do canto: o pé do pilar com as chapas e os chumbadores, cortado na mesma altura das vistas, sobre o bloco."""
    from estructo.aplicacoes import metalica_criadas as mk
    from estructo.aplicacoes import metalica_plantas as mp
    meia = max(abs(v) for q in b.bloco for v in q) + 60.0
    baixo, alto = -b.altura - 20.0, _corte(b)
    j = mk.Janela(b.centro + np.array([0.0, 0.0, (alto + baixo) / 2]), np.array(b.x, float), np.array(mv.Z, float), (meia, (alto - baixo) / 2, meia))
    parte = mk.recortada(cena, j, {i for p in b.pilares for i in (p.elemento_id, *p.elementos) if i} or None)
    az = math.degrees(math.atan2(-b.y[1], -b.y[0])) + 35.0
    mp.linhas_da_perspectiva(f, mp.da_perspectiva(parte), *mp.olhar(az, 25.0), mp.dos_furos(parte.pecas))


def _corte(b: Base) -> float:
    """mm acima do bloco em que o pilar sai cortado."""
    return max(max((p[0][2] for p, _d, _n in b.chumbadores), default=150.0) + 130.0, max((z1 for _c, _z0, z1 in b.chapas), default=0.0) + 230.0)


def desenhar(f: _Folha, o, b: Base) -> None:
    """A planta da base com as cotas."""
    _planta_da_base(f, b)
    xs, ys = zip(*b.bloco)
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    hx, hy = _unicos((p[0][0] for p, _d, _n in b.chumbadores), 2.0), _unicos((p[0][1] for p, _d, _n in b.chumbadores), 2.0)
    d = b.chumbadores[0][1] if b.chumbadores else 25.0
    alem = 11.0 * f.mm * 1000
    # as linhas de eixo do pilar e dos chumbadores
    cx, cy = [0.0], sorted({round(b.planta(p.ponto(p.s0))[1], 1) for p in b.pilares})
    for v in cx:
        mv.reta_tracejada(f, N_EIXO, (v, y0 - alem), (v, y1 + alem), mv.EIXO_LONGO)
    for v in cy:
        mv.reta_tracejada(f, N_EIXO, (x0 - alem, v), (x1 + alem, v), mv.EIXO_LONGO)
    for p, _d, _n in b.chumbadores:
        x, y = p[0][:2]
        r = 1.4 * d
        f.reta(N_CHUMBADOR, (x - r, y), (x + r, y))
        f.reta(N_CHUMBADOR, (x, y - r), (x, y + r))
    m = 1000.0

    def corrente(valores, onde, em_pe=False, pe=None):
        mv.corrente(f, [round(v / m, 5) for v in valores], onde, em_pe, {round(v / m, 5): pe / m for v in valores} if pe is not None else None, por_fora=True)
    cima, esq = y1 / m, x0 / m
    passo = 7.5 * f.mm
    livre = b.nominal
    borda_x = [] if livre else [x0, x1]
    borda_y = [] if livre else [y0, y1]
    chapa_x = _unicos((x for c, _a, _b in b.chapas for x, _y in c), 2.0)
    chapa_y = _unicos((y for c, _a, _b in b.chapas for _x, y in c), 2.0)
    centros = [v for v in cy if min((abs(v - h) for h in hy), default=1e9) > 2.0]
    # em cima: do eixo aos chumbadores, dos chumbadores às bordas e o total
    corrente(_unicos([*hx, 0.0], 2.0), cima + passo)
    corrente(_unicos([*borda_x, *hx] if not livre else [chapa_x[0], *hx, chapa_x[-1]], 2.0), cima + 2 * passo)
    corrente(borda_x or [chapa_x[0], chapa_x[-1]], cima + 3 * passo)
    for v in hx:
        f.chamada_da_cota(f.p((v, _mais_alto(b, v, 0))), f.p((v, (cima + 2 * passo) * m)))
    for v in borda_x:
        f.chamada_da_cota(f.p((v, y1)), f.p((v, (cima + 3 * passo) * m)))
    corrente(_unicos([*hy, *centros], 2.0), esq - passo, True)
    corrente(_unicos([*borda_y, *hy] if not livre else [chapa_y[0], *hy, chapa_y[-1]], 2.0), esq - 2 * passo, True)
    corrente(borda_y or [chapa_y[0], chapa_y[-1]], esq - 3 * passo, True)
    for v in hy:
        f.chamada_da_cota(f.p((_mais_alto(b, v, 1), v)), f.p(((esq - 2 * passo) * m, v)))
    for v in borda_y:
        f.chamada_da_cota(f.p((x0, v)), f.p(((esq - 3 * passo) * m, v)))
    if not livre:                                           # do eixo do pilar às bordas do bloco
        corrente(_unicos([x0, 0.0, x1], 2.0), y0 / m - 1.3 * passo, pe=y0)
        corrente(_unicos([y0, *cy, y1], 2.0), x1 / m + 1.3 * passo, True, pe=x1)
    p = b.pilares[0]
    d = b.do_modelo
    lidas = _soldas_lidas(b, p)
    for k, (alvo, *solda) in enumerate(lidas):
        _solda_lida(f, f.p(alvo), (x0 / m + 1.0 * passo, y0 / m - (0.9 + 1.3 * k) * passo), *solda)
    solda = (d.perna or o.r_solda(p, b), d.de_obra, d.contorno, d.solda) if d else (o.r_solda(p, b), True, True)
    mesa = min(((v[0], v[1]) for v in _secao(b, p)), key=lambda v: (v[1], v[0]))
    mesa = (mesa[0] * 0.6, mesa[1])
    alvo = f.p(mesa)
    if not lidas:
        _solda(f, alvo, (x0 / m - 1.0 * passo, y0 / m - 0.9 * passo) if (y1 - y0) < 1400 else (x0 / m - 1.0 * passo, (y0 + 0.14 * (y1 - y0)) / m), *solda)


def _materiais(b: Base) -> list[str]:
    """Os da base do modelo, que podem não ser os das notas."""
    if b.do_modelo is None:
        return []
    from estructo.modelo import pecas_soldadas as ps
    tipo = {ps.GANCHO: "EM J", ps.COM_PLACA: "RETO COM PLACA NO FUNDO", ps.PARABOLT: "PARABOLT", ps.QUIMICO: "QUÍMICO"}[b.do_modelo.chumbador]
    return [f"CHUMBADOR {tipo}, {b.do_modelo.classe}", f"CHAPA {b.do_modelo.aco}"]


def _soldas_lidas(b: Base, p: mc.Peca) -> list[tuple]:
    """AS.2y: os cordões que o arquivo traz na placa de base: [(ponto em planta, perna, lados, nome do que se solda)], um de cada, de baixo para cima."""
    placa = next((c for c in p.corpos if c.tipo == pd.CHAPA and abs(c.caixa[1][2] - b.topo - b.chapas[0][2]) < 1.0), None) if b.chapas else None
    saida: dict[tuple, tuple] = {}
    for a, c, perna, lados, _quantos, comprimento, filete in p.soldas:
        if placa is None or not filete or a is not placa and c is not placa:
            continue
        outro = c if a is placa else a
        q = np.array([b.planta(v) for fa in outro.faces for v in fa if v[2] < b.topo + b.chapas[0][2] + 30.0])
        if outro.tipo == pd.PERFIL:                           # a alma tem o cordão mais comprido; as mesas, o da largura delas
            na_alma = comprimento > 1.05 * min(np.ptp(q, 0))
            onde, nome = ((0.0, 0.25 * q[:, 1].min()), "ALMA") if na_alma else ((0.6 * q[:, 0].min(), q[:, 1].min()), "MESAS")
        else:
            onde, nome = (float(q[:, 0].mean()), float(q[:, 1].mean())), "NERVURAS"
            if (ja := saida.get((nome, perna, lados))) and ja[0][1] < onde[1]:
                continue
        saida[nome, perna, lados] = (onde, perna, lados, nome)
    return sorted(saida.values(), key=lambda x: -x[0][1])


def _solda_lida(f: _Folha, alvo, onde, perna: float, lados: int, nome: str) -> None:
    """De fábrica, com um cordão de cada lado quando são dois."""
    from estructo.aplicacoes.metalica_folha import N_SOLDA, _mm
    from estructo.desenho import simbolos_metalica as sm
    q = sm.lado("Filete", tamanho=_mm(perna))
    f.solda(N_SOLDA, alvo, onde, sm.solda(q, acima=q if lados == 2 else None, cauda=nome))


def _do_arquivo(b: Base, p: mc.Peca) -> list[str]:
    """AS.2y: a placa e os chumbadores como estão no modelo de fabricação, e o que ele não traz."""
    if not p.nome or b.do_modelo is not None:
        return []
    from estructo.aplicacoes.metalica_folha import _mm
    saida = [f"PLACA {c.dados.marca}: {c.dados.nome}" for c in p.corpos if c.tipo == pd.CHAPA and b.chapas and abs(c.caixa[1][2] - b.topo - b.chapas[0][2]) < 1.0]
    if b.chumbadores:
        pontos, d, nome = b.chumbadores[0]
        saida.append(f"{len(b.chumbadores)} CHUMBADORES {nome}, BARRA DE {_mm(float(np.ptp(pontos[:, 2])))} mm")
        if (m := re.fullmatch(r"M(\d+)", nome)) and abs(float(m[1]) - d) > 2.0:
            saida.append(f"CONFIRMAR O DIÂMETRO: {nome} NO NOME E ø{_mm(round(d))} mm NO MODELO")
    if b.nominal:
        saida.append("O BLOCO É SÓ INDICATIVO: A FUNDAÇÃO NÃO ESTÁ NO MODELO")
    return saida


def _secao(b: Base, p: mc.Peca) -> list:
    return [b.planta(q) for c in p.corpos if c.tipo == pd.PERFIL for f in c.faces for q in f if abs(p.local(q)[0] - p.s0) < 60] or [(0.0, 0.0)]


def _mais_alto(b: Base, v: float, eixo: int) -> float:
    """De onde sobe (ou sai) a linha de chamada: o chumbador mais perto da cota."""
    ps = [p[0][1 - eixo] for p, _d, _n in b.chumbadores if abs(p[0][eixo] - v) < 3]
    return (max(ps) if eixo == 0 else min(ps)) if ps else 0.0


def _solda(f: _Folha, alvo, onde, perna: float, de_obra: bool, contorno: bool, tipo: str = "") -> None:
    """Típica: a linha para a esquerda, com a cauda; a bandeira na de obra e o círculo na que dá a volta. A de penetração tem o bisel, sem perna, e o tipo
    na cauda."""
    from estructo.aplicacoes.metalica_folha import N_SOLDA, _mm
    from estructo.desenho import simbolos_metalica as sm
    from estructo.modelo import pecas_soldadas as ps
    filete = tipo in ("", ps.FILETE)
    q = sm.lado("Filete", tamanho=_mm(perna)) if filete else sm.lado("Meio V (bisel)")
    f.solda(N_SOLDA, alvo, onde, sm.solda(q, contorno=contorno, obra=de_obra, cauda="\n".join(["TÍP."] if filete else [*tipo.upper().split(), "TÍP."])))


def _vista(f: _Folha, o, b: Base, cotas: bool = True) -> None:
    """A vista de lado: y da base na horizontal e z para cima, com o topo do bloco na origem. Sem `cotas`, só o desenho."""
    from estructo.aplicacoes.metalica_folha import _mm
    m, _t, mmp = 1000.0, f.t, f.mm * 1000
    ys = [q[1] for q in b.bloco]
    y0, y1 = min(ys), max(ys)
    f.em(0.0, 0.0)
    passo = 7.5 * f.mm
    fora = [(g[0], g[1], g[2], g[3]) for g in b.grouts]
    mv.hachura(f, [(y0, -b.altura), (y1, -b.altura), (y1, 0.0), (y0, 0.0)], "Concreto", 1.0)
    for baixo, alto, z0, z1 in fora:
        a, c, e, g = min(q[1] for q in baixo), max(q[1] for q in baixo), min(q[1] for q in alto), max(q[1] for q in alto)
        mv.hachura(f, [(a, z0), (c, z0), (g, z1), (e, z1)], "Concreto", 0.45)
    for c, z0, z1 in b.chapas:
        a, e = min(q[1] for q in c), max(q[1] for q in c)
        f.anel(N_CHAPA, [(a, z0), (e, z0), (e, z1), (a, z1)])
    tc = max((z1 for _c, _z0, z1 in b.chapas), default=0.0)
    ponta = max((p[0][2] for p, _d, _n in b.chumbadores), default=150.0)
    corte = _corte(b)
    for p in b.pilares:                                     # o pilar em projeção, tracejado
        ys_ = _unicos((q[1] for q in _secao(b, p)), 1.0)
        for v in ys_:
            mv.reta_tracejada(f, N_PERFIL, (v, tc), (v, corte))
        mv.reta_tracejada(f, N_PERFIL, (ys_[0] - 3 * mmp, corte), (ys_[-1] + 3 * mmp, corte))
        alvo = f.p((ys_[-1], (tc + corte) / 2 + 20))
    vistos = set()
    for p, d, _n in sorted(b.chumbadores, key=lambda c: -c[0][0][0]):
        if round(p[0][1]) in vistos:
            continue
        vistos.add(round(p[0][1]))
        q = p[:, 1:]
        k = max(next((i for i in range(1, len(p)) if np.linalg.norm(p[i][:2] - p[0][:2]) > 0.5), len(p)) - 1, 1)
        embaixo = _curva(q[k:]) if np.ptp(q[k:, 0]) > d else [q[k], np.array([q[0][0], p[:, 2].min()])]      # o gancho de frente, ou de perfil
        f.reta(N_CHUMBADOR, tuple(q[0] - (d / 2, 0)), (q[0][0] - d / 2, tc))
        f.reta(N_CHUMBADOR, tuple(q[0] + (d / 2, 0)), (q[0][0] + d / 2, tc))
        f.reta(N_CHUMBADOR, tuple(q[0] - (d / 2, 0)), tuple(q[0] + (d / 2, 0)))
        for e in (-0.35 * d, 0.35 * d):
            f.reta(N_CHUMBADOR, (q[0][0] + e, q[0][1]), (q[0][0] + e, tc))
        for e in (-d / 2, d / 2):
            mv.reta_tracejada(f, N_CHUMBADOR, (q[0][0] + e, tc), (q[0][0] + e, q[k][1]))
        if len(embaixo) > 1:
            mv.barra(f, embaixo, d, roscada=True)
    ja = set()
    for px, py, z0, z1, meia in b.porcas:
        if (round(py), round(z0)) not in ja:
            ja.add((round(py), round(z0)))
            w = 1.15 * meia
            f.anel(N_CHUMBADOR, [(py - w, z0), (py + w, z0), (py + w, z1), (py - w, z1)])
            if z1 - z0 > 10:
                for e in (-0.5 * w, 0.5 * w):
                    f.reta(N_CHUMBADOR, (py + e, z0), (py + e, z1))
    for c, z0, z1, _m in b.arruelas:
        a, e = min(q[1] for q in c), max(q[1] for q in c)
        if (round(a), round(z0)) not in ja:
            ja.add((round(a), round(z0)))
            f.anel(N_CHAPA, [(a, z0), (e, z0), (e, z1), (a, z1)])
    for c, z0, z1 in b.ancoras:
        a, e = min(q[1] for q in c), max(q[1] for q in c)
        if (round(a), round(z0)) not in ja:
            ja.add((round(a), round(z0)))
            f.anel(N_CHUMBADOR, [(a, z0), (e, z0), (e, z1), (a, z1)])
    if not cotas:
        return
    # cotas de cima
    hy = _unicos((p[0][1] for p, _d, _n in b.chumbadores), 2.0)
    cy = [b.planta(p.ponto(p.s0))[1] for p in b.pilares]
    X0, Y0 = f.x0, f.y0

    def corrente(valores, onde, em_pe=False, pe=None):
        o_ = Y0 if em_pe else X0
        mv.corrente(f, [round(o_ + v / m, 6) for v in valores], onde, em_pe, {round(o_ + v / m, 6): pe for v in valores} if pe is not None else None, por_fora=True)
    alto = Y0 + corte / m
    corrente(_unicos([*hy, *(v for v in cy if min((abs(v - h) for h in hy), default=1e9) > 2)], 2.0), alto + 2.0 * passo)
    corrente(_unicos([y0, *hy, y1] if not b.nominal else hy, 2.0), alto + 3.0 * passo)
    if not b.nominal:
        corrente([y0, y1], alto + 4.0 * passo)
    for v in hy:
        f.chamada_da_cota(f.p((v, ponta)), (f.p((v, 0))[0], alto + 3.0 * passo))
    for v in () if b.nominal else (y0, y1):
        f.chamada_da_cota(f.p((v, 0.0)), (f.p((v, 0))[0], alto + 4.0 * passo))
        f.chamada_da_cota(f.p((v, -b.altura)), (f.p((v, 0))[0], Y0 - b.altura / m - 1.3 * passo))
    if not b.nominal:
        corrente(_unicos([y0, *cy, y1], 2.0), Y0 - b.altura / m - 1.3 * passo)
        for v in cy:
            mv.reta_tracejada(f, N_EIXO, (v, 2.0 * mmp), (v, -b.altura - 12 * mmp), mv.EIXO_LONGO)
    # à esquerda: o grout e o bloco
    esq = X0 + y0 / m
    zg = max((g[3] for g in fora), default=0.0)
    if zg > 1:
        _de_fora(f, zg, 0.0, min(esq - 1.4 * passo, X0 + (hy[0] if hy else 0.0) / m - 60.0 * f.mm), X0 + min(q[1] for g in fora for q in g[1]) / m, f"{_mm(zg)}", "GROUT")
    if not b.nominal:
        corrente([-b.altura, 0.0], esq - 1.4 * passo, True, esq)
    # à direita: rosca, embutimento, total e o que falta até o fundo
    dire = max(X0 + y1 / m, X0 + (hy[-1] if hy else 0.0) / m + 50.0 * f.mm)
    fundo = _fundo(b)
    if b.chumbadores:
        corrente([fundo, 0.0, ponta], dire + 1.4 * passo, True)
        for z, w in ((ponta, "ROSCA"), (0.0, "EMBUT.")):              # abreviado sempre: por extenso encosta no número nas escalas menores
            c = (z + (0.0 if w == "ROSCA" else fundo)) / 2
            f.texto(N_COTA, w, (dire + 1.4 * passo + 1.8 * f.mm, Y0 + c / m), angulo=math.pi / 2)
        corrente([-b.altura, fundo, ponta] if not b.nominal else [fundo, ponta], dire + 2.5 * passo, True)
        ultimo = max(b.chumbadores, key=lambda c: c[0][0][1])
        f.chamada_da_cota(f.p((ultimo[0][0][1] + ultimo[1], ponta)), (dire + 2.5 * passo, Y0 + ponta / m))
        f.chamada_da_cota(f.p((ultimo[0][0][1] + ultimo[1], fundo)), (dire + 2.5 * passo, Y0 + fundo / m))
        if not b.nominal:
            f.chamada_da_cota((X0 + y1 / m, Y0 - b.altura / m), (dire + 2.5 * passo, Y0 - b.altura / m))
    nomes = {round(p.cota, 2): p.nome.upper() for p in o.edificio.pavimentos}
    nome = nomes.get(round(b.topo / 1000, 2), "TOPO DO BLOCO")
    mv.nivel_el(f, (dire + 3.4 * passo, Y0), b.topo, nome)
    # chamadas
    if b.chumbadores:
        nome_d = b.chumbadores[0][2]
        n_porcas = len({round(z0) for px, py, z0, z1, _w in b.porcas if abs(py - hy[0]) < 5 and z1 - z0 > 8})
        nome_d = nome_d if nome_d.startswith("M") else f"ø{nome_d}"
        textos = (["PORCA+CONTRAPORCA", f"+ARRUELA {nome_d}"] if n_porcas > 1 else [f"PORCA+ARRUELA {nome_d}"]) + ([f"+PORCA DE NIVELAMENTO {nome_d}"] if n_porcas > 2 else [])
        textos += ["+PLACA E PORCA NO FUNDO"] if b.ancoras else []
        alvo_y = alto + 0.75 * passo
        toco = f.p((hy[0], 0))[0]
        fim = f.p((hy[-1], 0))[0]
        f.prim(N_MARCA, "Linha", [(toco - 6.0 * f.mm, alvo_y), (fim, alvo_y)])
        for v in hy:
            q = f.p((v, 0))[0]
            mv.seta_cheia(f, N_MARCA, (q - 2.0 * f.mm, alvo_y), (q, alvo_y))
        for k, w in enumerate(textos):
            f.texto(N_MARCA, w, (toco - 7.0 * f.mm, alvo_y + ((len(textos) - 1) / 2 - k) * 1.65 * f.t), alinhar="direita")
        ar = Counter(a[3] for a in b.arruelas if a[3]).most_common(1) or _marca_da_arruela(o, b)
        if ar:
            # à esquerda, como no projeto de exemplo: à direita passa a linha de chamada da rosca
            c = min(b.arruelas, key=lambda a: min(q[1] for q in a[0]))
            q = f.p((min(v[1] for v in c[0]), c[2]))
            mv.chamada(f, [o.cena.nome(ar[0][0]), "(TÍP.)"], q, (q[0] - 5.0 * f.mm, q[1] + 4.5 * f.mm), -1.0)
    mv.chamada(f, ["VER INDICAÇÃO DO PILAR", "NA PLANTA DE LOCAÇÃO"], alvo, (alvo[0] + 6.0 * f.mm + max(0.0, f.p((hy[-1] if hy else 0, 0))[0] - alvo[0]), alto + 0.35 * passo), 1.0)


def _fundo(b: Base) -> float:
    """O ponto mais baixo dos chumbadores: embaixo da volta do gancho ou na ponta da barra reta."""
    return min((p[:, 2].min() - (d / 2 if np.ptp(p[:, :2], axis=0).max() > 0.5 else 0.0) for p, d, _n in b.chumbadores), default=0.0)


def _curva(q) -> list:
    """A projeção do gancho sem os trechos que voltam sobre si (visto de topo ele vira uma reta)."""
    return [q[0], *(b for a, b in zip(q, q[1:]) if np.linalg.norm(b - a) > 0.5)]


def _de_fora(f: _Folha, a: float, b: float, x: float, pe: float, numero: str, nome: str) -> None:
    """A cota pequena em pé, com o número e o nome acima dela."""
    ya, yb = f.y0 + a / 1000, f.y0 + b / 1000
    alto = ya + 17.0 * f.mm
    f.prim(N_COTA, "Linha", [(x, yb - 1.0 * f.mm), (x, alto)])
    for y in (ya, yb):
        f.prim(N_COTA, "Linha", [(x - 0.8 * f.mm, y - 0.8 * f.mm), (x + 0.8 * f.mm, y + 0.8 * f.mm)])
    f.chamada_da_cota((pe, ya), (x - 1.2 * f.mm, ya))
    f.texto(N_COTA, numero, (x - 1.5 * f.mm, ya + 9.0 * f.mm), angulo=math.pi / 2)
    f.texto(N_COTA, nome, (x + 1.8 * f.mm, ya + 9.0 * f.mm), angulo=math.pi / 2)


__all__ = ["Base", "bases", "detalhes", "locacao", "N_CORTE"]
