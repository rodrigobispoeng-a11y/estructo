"""Do corpo da peça às faces do arquivo NC (MET.31): contornos, recortes, pontas inclinadas, furos e rasgos de perfis e chapas. Sem Qt.

O perfil chega como as faces do corpo dele, dos critérios (`conjuntos_soldados.faces_do_perfil`) ou lidas do IFC. Cada parede (alma, mesa, aba)
é cortada junto das duas superfícies: a união dos cortes é o contorno, e a diferença entre eles, o chanfro. As convenções são as da norma DSTV
de 1998 e as dos arquivos do Tekla Structures 2025 (`tests/dados/cnc_tekla`). Tudo em mm.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import pecas_exatas as px
from estructo.aco.cnc_dstv import (
    ESPELHADAS,
    EXTERNO,
    INTERNO,
    Contorno,
    Dobra,
    FuroNC,
    Gravacao,
    PecaCNC,
    Ponto,
)
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

FURO_MAXIMO = 60.0               # mm: acima disto o furo é cortado pelo contorno, não pela broca (padrão do Tekla para perfis e chapas)
RAIO_DO_CANTO = 2.0              # mm: furo no canto reentrante dos perfis (padrão do Tekla)
RENTE = 0.02                     # mm, da superfície ao corte
FORA_DO_PLANO = 0.12             # mm, do vértice ao plano da parede em que ele devia estar
ENCONTRO = 0.03                  # mm entre os vértices de duas faces no mesmo canto
FACETA = math.radians(23.0)      # o arco desenhado em lados gira menos que isto em cada um; o polígono de até 15 lados sai como polígono
CANTO = math.radians(20.0)       # giro a partir do qual o vértice reentrante é um canto
NA_PAREDE = 1.5                  # mm: o furo é da parede em que está
# o T com a mesa na face «v» e a alma na «o» (`_na_maquina`); o I de mesas diferentes vai como perfil especial, porque o cabeçalho só tem uma
# mesa (D-3575)
CODIGO = {"I": "I", "T": "T", "U": "U", "Ue": "C", "L": "L", "TR": "M", "TC": "RO"}

ESPECIAL = "SO"


class SemNC(ValueError):
    """A peça não sai no arquivo; a mensagem diz por quê."""


# --- contornos ----------------------------------------------------------------------------------------------------------
def _segmentos(aneis, eixo: int, nivel: float) -> list:
    """Onde o plano corta uma face (contorno e vazios): [(p, q)] nas outras duas coordenadas."""
    outros = [j for j in range(3) if j != eixo]
    pontos = []
    for a in aneis:
        b = np.roll(a, -1, 0)
        da, db = a[:, eixo] - nivel, b[:, eixo] - nivel
        for i in np.nonzero((da >= 0) != (db >= 0))[0]:
            # sempre da ponta menor para a maior, para a aresta vizinha dar o mesmo ponto
            p, q, u, w = (a[i], b[i], da[i], db[i]) if tuple(a[i]) <= tuple(b[i]) else (b[i], a[i], db[i], da[i])
            pontos.append(tuple(np.round((p + (q - p) * u / (u - w))[outros], 3) + 0.0))
    pontos.sort()
    return [(p, q) for p, q in zip(pontos[::2], pontos[1::2]) if p != q]


def cortar(faces, eixo: int, nivel: float):
    """A seção do corpo pelo plano `eixo` = `nivel`. `faces`: [[contorno, *vazios], ...]. O que fica dentro é o que uma reta alcança depois de
    cruzar um número ímpar de lados: trechos encostados do mesmo perfil dão um corpo só."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import polygonize, unary_union
    segs = [s for aneis in faces for s in _segmentos(aneis, eixo, nivel)]
    if not segs:
        return Polygon()
    # as faces lidas do IFC se encontram a menos dos centésimos do arredondamento delas
    vistos: list = []

    def junta(p):
        q = next((q for q in vistos if abs(q[0] - p[0]) < ENCONTRO and abs(q[1] - p[1]) < ENCONTRO), None)
        if q is None:
            vistos.append(p)
        return q or p
    segs = [(p, q) for p, q in ((junta(p), junta(q)) for p, q in segs) if p != q]
    a, b = np.array([s[0] for s in segs]), np.array([s[1] for s in segs])

    def dentro(c) -> bool:
        p = c.representative_point()
        cruza = (a[:, 0] > p.x) != (b[:, 0] > p.x)
        m, n = a[cruza], b[cruza]
        return bool(np.count_nonzero(m[:, 1] + (p.x - m[:, 0]) / (n[:, 0] - m[:, 0]) * (n[:, 1] - m[:, 1]) > p.y) % 2)
    return unary_union([c for c in polygonize(unary_union([LineString(s) for s in segs])) if dentro(c)])


def _poligonos(g) -> list:
    return [x for x in getattr(g, "geoms", [g]) if x.geom_type == "Polygon" and x.area > 1.0]


def _limpo(anel) -> np.ndarray:
    """Os vértices sem o repetido do fim e sem os que ficam no meio de um lado reto."""
    p = np.asarray(anel, float)
    p = p[:-1] if len(p) > 1 and np.allclose(p[0], p[-1]) else p
    p = p[np.linalg.norm(p - np.roll(p, 1, 0), axis=1) > 0.02]
    while len(p) > 3:
        a, b = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
        desvio = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / np.linalg.norm(np.roll(p, -1, 0) - np.roll(p, 1, 0), axis=1).clip(1e-6)
        k = int(np.argmin(desvio))
        if desvio[k] > 0.02:
            break
        p = np.delete(p, k, 0)
    return p


def _area(p) -> float:
    q = np.roll(p, -1, 0)
    return float((p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum()) / 2


def _com_arcos(p: np.ndarray) -> list[tuple[float, float, float]]:
    """[(x, y, raio)] com as facetas de cada arco juntas; raio positivo gira para a esquerda."""
    n = len(p)
    lado = np.roll(p, -1, 0) - p                                 # lado k: do vértice k ao k + 1
    comp = np.linalg.norm(lado, axis=1)
    ang = np.arctan2(lado[:, 1], lado[:, 0])
    giro = (ang - np.roll(ang, 1) + math.pi) % (2 * math.pi) - math.pi           # no vértice k

    def segue(k: int) -> bool:
        """O lado k continua o arco do lado k − 1."""
        a, b = comp[(k - 1) % n], comp[k % n]
        return 1e-3 < abs(giro[k % n]) < FACETA and abs(a - b) < 0.05 * max(a, b) + 0.05
    inicio = next((k for k in range(n) if not segue(k)), None)
    if inicio is None:                                           # a volta inteira
        c = p.mean(0)
        r = math.copysign(float(np.linalg.norm(p - c, axis=1).mean()), giro[0])
        k = int(np.lexsort((p[:, 1], p[:, 0]))[0])
        d = c - p[k]
        return [(*p[k], r), (*(c + d), r)]
    saida, k = [], inicio
    while k < inicio + n:
        m = k + 1
        while m < inicio + n and segue(m) and giro[m % n] * giro[(k + 1) % n] > 0 and \
                abs(abs(giro[m % n]) - abs(giro[(k + 1) % n])) < 0.15 * abs(giro[(k + 1) % n]) + 0.01:
            m += 1
        if m - k < 3:
            saida.append((*p[k % n], 0.0))
            k += 1
            continue
        passo = float(np.mean(giro[[i % n for i in range(k + 1, m)]]))
        r = float(np.mean(comp[[i % n for i in range(k, m)]])) / 2 / math.sin(passo / 2)
        partes = 2 if abs(passo) * (m - k) > math.pi + 0.01 else 1               # a norma vai até 180° por arco
        saida += [(*p[(k + j * ((m - k) // 2)) % n], r) for j in range(partes)]
        k = m
    return saida


def _contorno(anel, face: str, bloco: str, raio_do_canto: float | None, chanfro=None) -> Contorno:
    """`raio_do_canto`: o do furo nos cantos reentrantes; 0 só marca o canto; None não mexe nele. `chanfro(p, q)`: o do lado."""
    p = _limpo(anel)
    mao = -1.0 if face in ESPELHADAS else 1.0
    if (_area(p) > 0) != ((mao > 0) == (bloco == EXTERNO)):
        p = p[::-1]
    q = _com_arcos(p)
    k = min(range(len(q)), key=lambda i: (round(q[i][0], 1), round(q[i][1], 1)))
    q = q[k:] + q[:k]
    pontos: list[Ponto] = []
    for i, (x, y, r) in enumerate(q):
        (ax, ay, ar), (bx, by, _br) = q[i - 1], q[(i + 1) % len(q)]
        borda = chanfro((x, y), (bx, by)) if chanfro and not r else (0.0, 0.0)
        u, v = (np.array([x - ax, y - ay]), np.array([bx - x, by - y]))
        nu, nv = float(np.linalg.norm(u)), float(np.linalg.norm(v))
        giro = math.atan2(u[0] * v[1] - u[1] * v[0], float(u @ v)) * mao
        if raio_do_canto is None or bloco != EXTERNO or r or ar or giro > -CANTO:
            pontos.append(Ponto(x, y, r * mao, "", borda))
        elif not raio_do_canto or min(nu, nv) < 2 * raio_do_canto:
            pontos += [Ponto(x, y), Ponto(x, y, 0.0, "w", borda)]
        else:
            u, v, r = u / nu * raio_do_canto, v / nv * raio_do_canto, -raio_do_canto
            pontos += [Ponto(x - u[0], y - u[1], r), Ponto(x, y, r, "w"), Ponto(x - v[0], y - v[1], r), Ponto(x + v[0], y + v[1], 0.0, "", borda)]
    return _arredondar(Contorno(bloco, face, (*pontos, Ponto(pontos[0].x, pontos[0].y))))


def _arredondar(c: Contorno) -> Contorno:
    n = lambda v: round(float(v), 2) + 0.0
    return Contorno(c.bloco, c.face, tuple(Ponto(n(p.x), n(p.y), n(p.raio), p.marca, tuple(map(n, p.chanfro))) for p in c.pontos))


def _circulo(face: str, x: float, y: float, d: float) -> Contorno:
    r = d / 2
    return _arredondar(Contorno(INTERNO, face, (Ponto(x, y + r, r), Ponto(x, y - r, r), Ponto(x, y + r))))


def _rasgo(anel, face: str) -> FuroNC | None:
    """O furo oblongo: um retângulo com meia-volta nas duas pontas."""
    from shapely.geometry import Polygon
    g = Polygon(anel)
    m = np.array(g.minimum_rotated_rectangle.exterior.coords)
    a, b = m[1] - m[0], m[2] - m[1]
    la, lb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    e, comp, d = (a / la, la, lb) if la > lb else (b / lb, lb, la)
    cheio = (comp - d) * d + math.pi * d * d / 4
    # a meia-volta em facetas tem até 2,5 % menos área que a redonda
    if comp - d < 0.5 or d > FURO_MAXIMO or not -0.02 < (cheio - g.area) / (math.pi * d * d / 4) < 0.05:
        return None
    if e[0] < -1e-6 or abs(e[0]) <= 1e-6 and e[1] < 0:
        e = -e
    c = (m[0] + m[2]) / 2 - e * (comp - d) / 2
    return FuroNC(face, round(float(c[0]), 2), round(float(c[1]), 2), round(d, 1), round(comp - d, 2), round(math.degrees(math.atan2(e[1], e[0])), 2) + 0.0)


def _da_face(p: PecaCNC, face: str, poligono, redondos, raio: float, chanfro=None) -> None:
    """Põe na peça o contorno, as janelas e os furos (x, y, ø) de uma face."""
    for x, y, d in [f for f in redondos if isinstance(f[2], ps.FuroAlongado)]:        # AS.7c: ao longo do x da face, ou atravessado
        entre = d.comprimento - d
        x0, y0 = (x, y - entre / 2) if d.atravessado else (x - entre / 2, y)
        p.furos.append(FuroNC(face, round(x0, 2) + 0.0, round(y0, 2) + 0.0, float(d), round(entre, 2), 90.0 if d.atravessado else 0.0))
    redondos = [f for f in redondos if not isinstance(f[2], ps.FuroAlongado)]
    grandes = sorted(f for f in redondos if f[2] > FURO_MAXIMO)
    p.contornos += [_circulo(face, *f) for f in grandes]
    p.furos += [FuroNC(face, round(x, 2) + 0.0, round(y, 2) + 0.0, d) for x, y, d in redondos if d <= FURO_MAXIMO]
    janelas = []
    for g in sorted(_poligonos(poligono), key=lambda g: (round(g.bounds[0], 1), -g.bounds[1])):
        p.contornos.append(_contorno(g.exterior.coords, face, EXTERNO, raio, chanfro))
        for anel in g.interiors:
            rasgo = _rasgo(anel, face)
            if rasgo is not None:
                p.furos.append(rasgo)
            else:
                janelas.append(_contorno(anel.coords, face, INTERNO, None))
    p.contornos += sorted(janelas, key=lambda c: (c.pontos[0].x, c.pontos[0].y))


# --- perfis -------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class _Parede:
    face: str
    eixo: int                                        # 1: a parede é uma faixa de y (mesa); 2: de z (alma)
    a: float
    b: float
    alto: bool                                       # a superfície à vista é a de cima da faixa


def _faixas(secao, eixo: int, onde: float) -> list[tuple[float, float]]:
    """Os trechos da seção (z, y) numa reta: `eixo` 2 com y = `onde`, 1 com z = `onde`."""
    from shapely.geometry import LineString
    reta = LineString([(-1e4, onde), (1e4, onde)] if eixo == 2 else [(onde, -1e4), (onde, 1e4)])
    corte = secao.intersection(reta)
    k = 0 if eixo == 2 else 1
    return sorted(tuple(sorted((g.coords[0][k], g.coords[-1][k]))) for g in getattr(corte, "geoms", [corte]) if g.length > 0.5)


def _na_maquina(p: pf.Perfil) -> tuple[float, float]:
    """(tamanho da seção em y, em z) na posição do arquivo. O T vai deitado, com a mesa atrás e a alma para a frente: é o desenho do padrão DSTV
    (7ª ed., p. 7) e o que o Tekla 2025 grava (D-3575)."""
    return (p.b, p.h) if p.forma == "T" else (p.h, p.b)


def _paredes(p: pf.Perfil, secao) -> list[_Parede]:
    _z0, _y0, b, h = secao.bounds

    def mesa(face: str, z: float, k: int) -> _Parede:
        return _Parede(face, 1, *_faixas(secao, 1, z)[k], face == "o")

    def alma(face: str, y: float, k: int) -> _Parede:
        return _Parede(face, 2, *_faixas(secao, 2, y)[k], face == "v")
    if p.forma == "I":
        z = b / 2 - 0.4 * min(larg for larg, _t in pf.mesas_do_i(p))
        return [alma("v", h / 2, 0), mesa("o", z, -1), mesa("u", z, 0)]
    if p.forma == "T":
        return [alma("v", 0.1 * h, 0), _Parede("o", 1, *_faixas(secao, 1, b / 2)[0], True)]         # aqui a «alma» é a mesa
    if p.forma == "U":
        return [alma("v", h / 2, 0), mesa("o", 0.8 * b, -1), mesa("u", 0.8 * b, 0)]
    if p.forma == "L":
        return [alma("v", 0.8 * h, 0), mesa("u", 0.8 * b, 0)]
    if p.forma == "Ue":                              # de frente para a abertura: v são os enrijecedores e h, a alma
        return [alma("v", p.enrijecedor / 2, -1), mesa("o", b / 2, -1), mesa("u", b / 2, 0), alma("h", h / 2, 0)]
    lados = [alma("v", h / 2, -1), mesa("o", b / 2, -1), mesa("u", b / 2, 0), alma("h", h / 2, 0)]
    if secao.interiors:
        return lados
    return [replace(w, a=w.b - p.tw) if w.alto else replace(w, b=w.a + p.tw) for w in lados]       # sem o oco, cada lado é a parede dele


def _no_sistema(perfil: pf.Perfil, faces) -> tuple[np.ndarray, np.ndarray, object]:
    """O sistema do arquivo pelo eixo da peça; no toco mais curto que a altura do perfil, em que as arestas da seção somam mais que as do
    comprimento, pela direção seguinte."""
    e = px.eixo_do_perfil([f[0] for f in faces])
    a = max((np.cross(e, d) for f in faces for d in np.roll(f[0], -1, 0) - f[0]), key=np.linalg.norm)
    a /= np.linalg.norm(a)
    for eixo in (e, a, np.cross(e, a)):
        achado = _pelo_eixo(perfil, faces, eixo)
        if achado is not None:
            return achado
    raise SemNC(f"a seção não é a do {perfil.nome}, ou o corpo não fecha")


def _pelo_eixo(perfil: pf.Perfil, faces, e: np.ndarray) -> tuple[np.ndarray, np.ndarray, object] | None:
    """(eixos x, y e z do arquivo nas colunas, origem de y e z, a seção em (z, y)) da peça. Só giros: a peça nunca se espelha."""
    from shapely import affinity
    from shapely.geometry import Polygon
    pontos = np.concatenate([f[0] for f in faces])
    a = np.cross(e, np.eye(3)[int(np.argmin(np.abs(e)))])
    a /= np.linalg.norm(a)
    b = np.cross(e, a)
    M = np.column_stack([e, a, b])
    girados = [[np.asarray(x) @ M for x in f] for f in faces]
    s0, s1 = (pontos @ e).min(), (pontos @ e).max()
    secao = max((cortar(girados, 0, s0 + (s1 - s0) * k) for k in (0.031, 0.17, 0.29, 0.43, 0.503, 0.61, 0.73, 0.87, 0.969)), key=lambda g: g.area)
    if secao.is_empty or secao.geom_type != "Polygon":
        return None
    q = np.array(secao.exterior.coords)
    d = np.diff(q, axis=0)
    u = d[int(np.argmax(np.linalg.norm(d, axis=1)))]
    u /= np.linalg.norm(u)
    vazio = pf.vazio(perfil) if secao.interiors else ()       # o corpo dos critérios é o tubo fechado
    alvo = Polygon([(1000 * x, 1000 * y) for x, y in pf.contorno(perfil)], [[(1000 * x, 1000 * y) for x, y in vazio]] if vazio else [])
    alto, fundo = _na_maquina(perfil)
    if perfil.forma == "T":                          # z sai da face de fora da mesa para a ponta da alma
        alvo = affinity.affine_transform(alvo, [0, -1, 1, 0, 0, 0])
    alvo = affinity.translate(alvo, fundo / 2, alto / 2)
    es = np.array([1.0, 0.0, 0.0])
    melhor = None
    for y in (u, -u, np.array([-u[1], u[0]]), np.array([u[1], -u[0]])):
        for z in (np.array([-y[1], y[0]]), np.array([y[1], -y[0]])):
            s = affinity.affine_transform(secao, [z[0], z[1], y[0], y[1], 0, 0])
            z0, y0, z1, y1 = s.bounds
            if abs(z1 - z0 - fundo) > 3.0 or abs(y1 - y0 - alto) > 3.0:
                continue
            s = affinity.translate(s, -z0, -y0)
            Y, Z = M[:, 1:] @ y, M[:, 1:] @ z
            X = np.cross(Y, Z)
            # a mesma seção em mais de uma posição: a do sentido da peça e com o alto para cima
            chave = (round(s.symmetric_difference(alvo).area / (0.02 * alvo.area)), -round(float(X @ es), 3), -round(float(Y[2]), 3), -round(float(Y[1]), 3))
            if melhor is None or chave < melhor[0]:
                melhor = (chave, np.column_stack([X, Y, Z]), np.array([y0, z0]), s)
    return None if melhor is None or melhor[0][0] > 10 else melhor[1:]


def _medidor(cortes, alturas, t: float, folga: float):
    """O chanfro do lado p–q do contorno, pela distância dele a cada corte, do de trás ao da frente. +ângulo na superfície à vista, −ângulo na de
    trás, os dois quando há chanfro dos dois lados; a altura é a do ponto em que ele começa, contada da de trás. `folga` (mm): o que os cortes
    diferem sem haver chanfro."""
    from shapely.geometry import Point
    bordas = [g.boundary for g in cortes]

    def medir(p, q) -> tuple[float, ...]:
        m = Point((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        d = [g.distance(m) for g in bordas]
        cheios = [i for i, v in enumerate(d) if v < min(d) + folga]
        saida: list[float] = []
        for i, fim, sinal in ((cheios[-1], -1, 1.0), (cheios[0], 0, -1.0)):
            fundo, altura = d[fim] - d[i], abs(alturas[fim] - alturas[i])
            if fundo > folga and altura > folga and fundo < 6 * altura:
                saida += [sinal * math.degrees(math.atan(fundo / altura)), 0.0 if i == 0 else t if i == len(d) - 1 else round(alturas[i], 1)]
        return tuple(saida) or (0.0, 0.0)
    return medir


def _niveis(coordenadas, a: float, b: float) -> list[float]:
    """Rente às duas superfícies e, entre elas, onde há vértices: é onde um chanfro parcial começa."""
    dentro = sorted({round(float(v), 1) for v in coordenadas if a + 0.3 < v < b - 0.3})
    meio = (a + b) / 2
    return [a + RENTE, *(v + (0.003 if v < meio else -0.003) for v in dentro), b - RENTE]


def _assentar(corpo, paredes, q: pf.Perfil) -> None:
    """Põe nos planos das paredes os vértices que o arquivo de origem deixou a décimos deles, para o corte rente não os perder."""
    for eixo, cheio in enumerate(_na_maquina(q), 1):
        planos = np.array([0.0, cheio, *(v for w in paredes if w.eixo == eixo for v in (w.a, w.b))])
        for aneis in corpo:
            for a in aneis:
                d = np.abs(a[:, eixo, None] - planos)
                k = d.argmin(1)
                perto = d[np.arange(len(a)), k] < FORA_DO_PLANO
                a[perto, eixo] = planos[k[perto]]


def _na_largura(g, secao, eixo: int, nivel: float, largura: float):
    """O corte de uma parede até as bordas da seção: os cantos arredondados do perfil encolhem o corte rente à superfície, mas a face do arquivo é a
    da seção inteira, como no Tekla."""
    from shapely.geometry import Polygon
    faixas = _faixas(secao, 3 - eixo, nivel)
    if not faixas or g.is_empty:
        return g
    # a borda do próprio corte, se é a da seção e não a de um recorte
    _x0, y0, _x1, y1 = g.bounds
    limites = [(de, para) for de, na_secao, para in ((y0, faixas[0][0], 0.0), (y1, faixas[-1][1], largura)) if abs(de - na_secao) < 1.5]

    def levar(anel) -> list:
        p = _limpo(anel.coords)
        n, saida = len(p), p.copy()
        for k in range(n):
            for de, para in limites:
                if abs(p[k][1] - de) > 0.06 or abs(de - para) < 1e-6:
                    continue
                # na ponta inclinada o canto segue pela linha do corte
                viz = next((p[j] for j in ((k - 1) % n, (k + 1) % n) if abs(p[j][1] - p[k][1]) > 5.0), None)
                inclina = 0.0 if viz is None else (p[k][0] - viz[0]) / (p[k][1] - viz[1])
                saida[k] = (p[k][0] + (para - p[k][1]) * (inclina if abs(inclina) < 3 else 0.0), para)
        return saida.tolist()
    from shapely.ops import unary_union
    return unary_union([Polygon(levar(q.exterior), [list(i.coords) for i in q.interiors]).buffer(0) for q in _poligonos(g)])


def _angulo_da_ponta(poligonos, largura: float, fim: bool) -> float:
    """Da linha de corte com a perpendicular da peça, quando ela atravessa a face inteira."""
    if len(poligonos) != 1:
        return 0.0
    p = _limpo(poligonos[0].exterior.coords)
    x = p[:, 0]
    baixo, alto = p[np.abs(p[:, 1] - p[:, 1].min()) < 0.05], p[np.abs(p[:, 1] - p[:, 1].max()) < 0.05]
    a, b = (max(q, key=lambda v: v[0]) if fim else min(q, key=lambda v: v[0]) for q in (baixo, alto))
    if b[1] - a[1] < largura - 1.0:
        return 0.0
    # nenhum vértice além da linha nem recorte aquém dela
    n = len(p)
    ia, ib = (next(i for i in range(n) if p[i] is v or np.array_equal(p[i], v)) for v in (a, b))
    if (ia - ib) % n not in (1, n - 1) or np.ptp(x) < 0.05:
        return 0.0
    return round(-math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])), 3) + 0.0


def perfil_pelo_nome(nome: str, massa: float = 0.0) -> pf.Perfil:
    """O do catálogo; fora dele, o dobrado e a cantoneira cujo nome diz as medidas todas («U300X60X3.00», «L150X150X12.70»)."""
    if nome in pf.catalogo():
        return pf.perfil(nome)
    m = re.fullmatch(r"(UE|U|L)(\d[\d.]*)X(\d[\d.]*)(?:X(\d[\d.]*))?X(\d[\d.]*)", re.sub(r"\s", "", nome.upper()).replace("×", "X").replace(",", "."))
    if m is None or (m[1] == "UE") != (m[4] is not None):
        raise SemNC("o perfil não está no catálogo")
    h, b, d, t = (float(v or 0.0) for v in m.groups()[1:])
    return pf.Perfil(nome, "fora do catálogo", m[1].capitalize(), h, b, t, t, massa, enrijecedor=d)


def _perimetro(q: pf.Perfil) -> float:
    c = pf.contorno(q)
    return sum(math.dist(a, b) for a, b in zip(c, (*c[1:], c[0])))


def do_perfil(marca: str, nome: str, aco: str, faces, furos=(), vazios=(), massa: float = 0.0, rasgos=()) -> tuple[PecaCNC, list[str]]:
    """(a peça, o que não coube no arquivo). `furos`: [(ponto, direção, ø, distância de cada face furada ao ponto...)]. `massa` (kg/m): do
    perfil fora do catálogo. `rasgos` do tubo, que não estão nas faces: [(A, B, normal da chapa, largura)], um por parede (MET.22b10)."""
    q, avisos = perfil_pelo_nome(nome, massa), []
    if q.forma == "R":
        raise SemNC("cabo de aço: corta-se e monta-se com os laços" if q.familia == pf.CABO else "barra redonda: corta-se e rosqueia-se fora da máquina de perfis")
    if q.alturas:                                            # AS.4b: o DSTV só descreve o I de altura constante
        raise SemNC("perfil soldado de altura variável: corta-se em chapas")
    dentro: dict[int, list] = {}
    for k, anel in vazios:
        dentro.setdefault(k, []).append(np.asarray(anel, float))
    corpo = [[np.asarray(f, float), *dentro.get(k, ())] for k, f in enumerate(faces)]
    if q.forma == "TC":
        return _tubo_redondo(marca, q, aco, corpo, furos, rasgos)
    if rasgos and q.forma != "TR":
        raise SemNC("rasgo de chapa de nó num perfil que não é tubo")
    R, (y0, z0), secao = _no_sistema(q, corpo)
    x0 = min(float((f[0] @ R[:, 0]).min()) for f in corpo)
    origem = np.array([x0, y0, z0])
    corpo = [[a @ R - origem for a in f] for f in corpo]
    comprimento = max(float(f[0][:, 0].max()) for f in corpo)
    p = PecaCNC(marca, aco, nome, CODIGO[q.forma], comprimento, _medidas(q), q.massa, _perimetro(q))
    if q.mesas:
        p.codigo = ESPECIAL
    paredes = _paredes(q, secao)
    _assentar(corpo, paredes, q)
    from shapely.ops import unary_union
    livres = [(np.asarray(f[0], float) @ R - origem, np.asarray(f[1], float) @ R, f[2], f[3:]) for f in furos]
    usados: set[int] = set()
    angulos = {}
    dos_rasgos = _rasgos_por_face(q, [((np.asarray(a, float) @ R - origem), (np.asarray(b, float) @ R - origem), np.asarray(n, float) @ R, largo)
                                      for a, b, n, largo in rasgos], comprimento)
    for w in paredes:
        # (x, y) para as almas e (x, z) para as mesas
        largura = pf.mesa_do_lado(q, 1 if w.face == "o" else -1)[0] if q.mesas and w.eixo == 1 else _na_maquina(q)[2 - w.eixo]
        niveis = _niveis(np.concatenate([f[0][:, w.eixo] for f in corpo]), w.a, w.b)
        cortes = [cortar(corpo, w.eixo, v) for v in niveis]
        if not q.mesas:                              # nas mesas diferentes a borda de cada uma é a dela, e as chapas não têm canto arredondado
            cortes = [_na_largura(g, secao, w.eixo, v, largura) for g, v in zip(cortes, niveis)]
        alturas = [v - w.a for v in niveis]
        if not w.alto:
            cortes, alturas = cortes[::-1], [w.b - v for v in reversed(niveis)]
        junto = unary_union(cortes).buffer(1e-3, join_style="mitre").buffer(-1e-3, join_style="mitre")
        if junto.is_empty:
            raise SemNC("o corpo do perfil não fecha")
        redondos = []
        for i, (c, d, n, onde) in enumerate(livres):
            if abs(float(d[w.eixo])) < px.DE_FRENTE or not _na_parede(c, d, onde, w, [x for x in paredes if x.eixo == w.eixo]):
                continue
            usados.add(i)
            redondos.append((float(c[0]), float(c[1 if w.eixo == 2 else 2]), n))
        inteira = junto
        for r in dos_rasgos.get(w.face, ()):
            junto = junto.difference(r)
        medir = _medidor(cortes, alturas, w.b - w.a, 0.05) if junto is inteira else lambda _a, _b: (0.0, 0.0)
        # ao longo da peça a borda é a do perfil: sem chanfro
        _da_face(p, w.face, junto, redondos, RAIO_DO_CANTO, lambda a, b, m=medir: m(a, b) if abs(a[1] - b[1]) > 1.0 else (0.0, 0.0))
        angulos[w.face] = [_angulo_da_ponta(_poligonos(inteira), largura, f) for f in (False, True)]
    alma, mesa = angulos.get("v" if q.forma != "Ue" else "h", [0.0, 0.0]), angulos.get("u") or angulos.get("o", [0.0, 0.0])
    p.angulos = (*alma, *mesa)
    if len(usados) < len(livres):
        avisos.append("furo fora do esquadro ou fora das faces do perfil, que não vai no arquivo")
    return p, avisos


def _rasgos_por_face(q: pf.Perfil, rasgos, comprimento: float) -> dict[str, list]:
    """Face → os retângulos que a chapa de nó pede nela. O tubo retangular se corta parede por parede."""
    from shapely.geometry import box
    saida: dict[str, list] = {}
    for a, b, n, largo in rasgos:
        perto = {"v": abs(a[2] - q.b), "h": abs(a[2]), "o": abs(a[1] - q.h), "u": abs(a[1])}
        face = min(perto, key=perto.get)
        k, largura = (1, q.h) if face in "vh" else (2, q.b)
        n = n / np.linalg.norm(n)
        if perto[face] > 1.0 or abs(float(n[k])) < px.DE_FRENTE or not q.tw < a[k] - largo / 2 < a[k] + largo / 2 < largura - q.tw:
            raise SemNC("a chapa de nó não chega de frente à parede do tubo: marque o rasgo na peça")
        x0, x1 = sorted((float(a[0]), float(b[0])))
        saida.setdefault(face, []).append(box(x0 if x0 > 1.0 else -1.0, a[k] - largo / 2, x1 if x1 < comprimento - 1.0 else comprimento + 1.0, a[k] + largo / 2))
    return saida


def _na_parede(c, d, onde, w: _Parede, irmas) -> bool:
    """O furo é desta parede: pelas faces que ele fura, se o detalhe as traz; senão, a parede mais perto do ponto dado."""
    v = float(c[w.eixo])
    if onde:
        return any(w.a - NA_PAREDE < v + k * float(d[w.eixo]) < w.b + NA_PAREDE for k in onde)

    def longe(x: _Parede) -> float:
        return max(x.a - v, v - x.b, 0.0)
    return w is min(irmas, key=longe)


def _medidas(q: pf.Perfil) -> tuple:
    if q.forma == "Ue":
        return q.h, q.b, q.enrijecedor, q.tw, 0.0
    if q.familia in (pf.W_HP, pf.T_LAMINADO):
        from estructo.aco.secoes import secao
        return *_na_maquina(q), q.tf, q.tw, round(1000.0 * secao(q.nome).raio, 2)
    return *_na_maquina(q), q.tf, q.tw, 0.0


def _tubo_redondo(marca: str, q: pf.Perfil, aco: str, corpo, furos, rasgos=()) -> tuple[PecaCNC, list[str]]:
    """O desenvolvimento do tubo: só com as pontas em esquadro e os rasgos das chapas de nó. Os furos ficam fora do arquivo, como no Tekla."""
    pontos = np.concatenate([f[0] for f in corpo])
    e = px.eixo_do_perfil([f[0] for f in corpo])
    s = pontos @ e
    if np.any((s > s.min() + 0.1) & (s < s.max() - 0.1)):
        raise SemNC("tubo redondo com recorte ou ponta inclinada")
    comprimento = float(np.ptp(s))
    p = PecaCNC(marca, aco, q.nome, "RO", comprimento, (q.h, q.b, q.tf, q.tw, 0.0), q.massa, _perimetro(q))
    volta = math.pi * q.h
    avisos = ["tubo redondo com furos, que não vão no arquivo"] if len(furos) else []
    if not rasgos:
        p.contornos.append(_contorno([(0, 0), (comprimento, 0), (comprimento, volta), (0, volta)], "v", EXTERNO, None))
        return p, avisos
    from shapely.geometry import box
    folha = box(0, 0, comprimento, volta)
    for r in _na_volta(q, pontos, e, rasgos, comprimento):
        folha = folha.difference(r)
    if folha.geom_type != "Polygon":
        raise SemNC("os rasgos das chapas de nó separam o tubo em partes")
    p.contornos.append(_contorno(folha.exterior.coords, "v", EXTERNO, None))
    p.contornos += sorted((_contorno(a.coords, "v", INTERNO, None) for a in folha.interiors), key=lambda c: (c.pontos[0].x, c.pontos[0].y))
    return p, [*avisos, "rasgos no desenvolvimento do tubo: confira na máquina o sentido e o zero da volta"]


def _na_volta(q: pf.Perfil, pontos, e, rasgos, comprimento: float) -> list:
    """D-3750: os rasgos no tubo aberto, visto de fora, com x no sentido da peça e y pela face de fora. O zero da volta fica no meio do maior trecho
    sem rasgo, longe do corte."""
    from shapely.geometry import box
    e = e if e[int(np.argmax(np.abs(e)))] > 0 else -e
    c0 = (pontos.min(0) + pontos.max(0)) / 2
    c0 = c0 + (float((pontos @ e).min()) - float(c0 @ e)) * e                      # no eixo, no começo da peça
    raio, lidos = q.h / 2, []
    u = np.asarray(rasgos[0][0], float) - c0
    u -= float(u @ e) * e
    u /= np.linalg.norm(u)
    v = np.cross(u, e)                                                             # para fora = x × y
    for a, b, n, largo in rasgos:
        (x0, *p), (x1, *_p) = ([float((np.asarray(z, float) - c0) @ d) for d in (e, u, v)] for z in (a, b))
        fora = np.array(p) / np.linalg.norm(p)
        no_eixo = abs(float(np.asarray(n, float) @ (fora[0] * u + fora[1] * v)))
        if abs(float(np.linalg.norm(p)) - raio) > 1.0 or no_eixo > 0.05:
            raise SemNC("a chapa de nó não passa pelo eixo do tubo: marque o rasgo na peça")
        lidos.append((*sorted((x0, x1)), math.atan2(p[1], p[0]) % (2 * math.pi), raio * math.asin(largo / 2 / raio)))
    angulos = sorted({round(x[2], 4) for x in lidos})
    vaos = [((b - a) % (2 * math.pi) or 2 * math.pi, a) for a, b in zip(angulos, (*angulos[1:], angulos[0]))]
    maior = max(v for v, _a in vaos)
    vao, de = next(x for x in vaos if x[0] > maior - 1e-3)
    zero = de + vao / 2
    saida = []
    for x0, x1, g, meia in lidos:
        y = ((g - zero) % (2 * math.pi)) * raio
        saida.append(box(x0 if x0 > 1.0 else -1.0, y - meia, x1 if x1 < comprimento - 1.0 else comprimento + 1.0, y + meia))
    return saida


# --- chapas -------------------------------------------------------------------------------------------------------------
def da_chapa(marca: str, c, parte=None) -> tuple[PecaCNC, list[str]]:
    """(a peça, o que não coube no arquivo). `c`: `pecas_exatas.ChapaExata` ou `fabricacao.Chapa`; `parte`: o corpo dela, quando há, de onde saem
    os chanfros de solda. A dobrada sai desenvolvida."""
    from shapely.geometry import Polygon
    marca_do_aco, dobrada = c.aco, bool(getattr(c, "dobra", ()) or getattr(c, "dobras", ()))
    do_modelo = bool(getattr(c, "dobras", ()) or getattr(c, "bordas", ()))      # AS.7: já diz as dobras e os chanfros
    chanfrada = parte is not None and not dobrada and not do_modelo and (_tem_chanfro(parte) or bool(getattr(c, "biseis", ())))      # o bisel pequeno, só a chapa do modelo o diz
    if chanfrada:                                            # contorno, furos e chanfros do mesmo corpo: a chapa igual pode estar virada
        c = px.chapa(parte)
    g = Polygon(c.contorno, getattr(c, "vazios", ()))
    if not g.is_valid:
        raise SemNC("o contorno da chapa se cruza")
    avisos, chanfro = [], None
    furos = [(x, y, d) for x, y, d in c.furos]
    if getattr(c, "calandrada", 0.0):
        avisos.append(f"calandrada com {c.calandrada:.0f} mm de raio externo: sai desenvolvida, plana")
    elif dobrada and not do_modelo:
        if parte is None or not _dobra_cheia(parte):
            raise SemNC("chapa dobrada com rasgo ou recorte: o desenvolvimento não os traz")
        if not c.linhas_de_dobra:
            avisos.append("dobrada: sai desenvolvida, sem as linhas de dobra, que não se leram no corpo dela")
    if parte is not None and len(parte.furos) > len(furos):
        avisos.append("furo fora do esquadro, que não vai no arquivo")
    if chanfrada:
        chanfro = _chanfros(parte)
    elif getattr(c, "bordas", ()):
        chanfro = _chanfros_do_modelo(c)
    p = _plana(marca, marca_do_aco, c.t, g, furos, chanfro)
    p.dobras = [Dobra(*x) for x in getattr(c, "linhas_de_dobra", ())]
    bocas = {e[:2]: e for e in getattr(c, "escareados", ())}
    if any(e[4] == ps.CHANFRO_ATRAS for e in bocas.values()):
        avisos.append("furo escareado pela face de trás, que vai no arquivo como furo reto")
    x0, y0, *_r = g.bounds
    da_frente = {(round(x - x0, 2) + 0.0, round(y - y0, 2) + 0.0): e for (x, y), e in bocas.items() if e[4] == ps.CHANFRO_NA_FRENTE}
    p.furos = [replace(f, escareado=(e[2], round(min(ps.fundo_do_escareado(f.d, e[2], e[3]), c.t), 2), e[3]))
               if not f.alongado and (e := da_frente.get((f.x, f.y))) else f for f in p.furos]
    return p, avisos


def _plana(marca: str, aco: str, t: float, g, furos, chanfro) -> PecaCNC:
    from shapely.affinity import translate
    x0, y0, x1, y1 = g.bounds
    p = PecaCNC(marca, aco, f"CH{_medida(t)}X{_medida(y1 - y0)}", "B", x1 - x0, (y1 - y0, t, t, t, 0.0), t * 7.85,
                (2 * g.area + g.exterior.length * t) / ((x1 - x0) * (y1 - y0)))
    _da_face(p, "v", translate(g, -x0, -y0), [(x - x0, y - y0, d) for x, y, d in furos], 0.0,
             chanfro and (lambda a, b: chanfro((a[0] + x0, a[1] + y0), (b[0] + x0, b[1] + y0))))
    return p


ALMA_DO_VARIAVEL, MESAS_DO_VARIAVEL = "ALMA", ("MESA1", "MESA2")


def do_variavel(marca: str, nome: str, aco: str, faces, furos=(), vazios=()) -> list[tuple[str, PecaCNC, list[str]]]:
    """AS.4e: o I soldado de altura variável nas três chapas de que se faz: [(qual delas, a peça, o que não coube no arquivo)]. O DSTV só descreve o I de altura
    constante. A alma vai de face a face das mesas; a ponta cortada fora do esquadro da chapa sai com o ângulo dela."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    q = perfil_pelo_nome(nome)
    dentro: dict[int, list] = {}
    for k, anel in vazios:
        dentro.setdefault(k, []).append(np.asarray(anel, float))
    corpo = [[np.asarray(f, float), *dentro.get(k, ())] for k, f in enumerate(faces)]
    pontos = np.concatenate([f[0] for f in corpo])
    e = px.eixo_do_perfil([f[0] for f in corpo])
    z = _normal_da_alma(q, corpo, pontos, e)
    x = e - float(e @ z) * z
    x /= np.linalg.norm(x)
    R = np.column_stack([x, np.cross(z, x), z])
    corpo, meio = [[a @ R for a in f] for f in corpo], float((pontos @ z).max() + (pontos @ z).min()) / 2
    livres = [(np.asarray(f[0], float) @ R, np.asarray(f[1], float) @ R, f[2], f[3:]) for f in furos]
    # de lado, fora da alma, as mesas são duas faixas
    faixas = sorted(_poligonos(cortar(corpo, 2, meio + 0.3 * q.b)), key=lambda g: -g.area)
    mesas = []                                               # (direção, normal para fora, face de dentro, face de fora)
    for g in faixas:
        p = _limpo(g.exterior.coords)
        lados = np.roll(p, -1, 0) - p
        d = lados[int(np.argmax(np.linalg.norm(lados, axis=1)))]
        d = d / np.linalg.norm(d) * (1.0 if d[0] > 0 else -1.0)
        n = np.array([-d[1], d[0]])
        a, b = float((p @ n).min()), float((p @ n).max())
        if any(abs((a + b) / 2 - (o[2] + o[3]) / 2 * float(n @ o[1])) < q.tf and abs(float(n @ o[1])) > 0.9999 for o in mesas):
            continue                                         # outro pedaço da mesma mesa
        if abs(b - a - q.tf) > 0.3 + 0.035 * q.tf:          # o corpo tem a espessura no esquadro do eixo, até 3,5 % maior que a da chapa a 15°
            raise SemNC("as mesas não são as do perfil, ou o corpo não fecha")
        mesas.append((d, n, a, b))
    if len(mesas) != 2:
        raise SemNC("não se acham as duas mesas do perfil")
    centro = (pontos @ R)[:, :2].mean(0)
    mesas = [(d, n, a, b) if float(centro @ n) < a else (d, -n, -b, -a) for d, n, a, b in mesas]
    usados: set[int] = set()

    def chapa(sufixo: str, eixos: np.ndarray, a: float, b: float, t: float, onde) -> tuple[str, PecaCNC, list[str]]:
        """A chapa entre os níveis `a` e `b` da terceira coluna de `eixos`; `onde`: o que dela é da peça, nas duas primeiras."""
        c = [[v @ eixos for v in f] for f in corpo]
        niveis = [a + RENTE, b - RENTE]
        cortes = [g if onde is None else g.intersection(onde) for g in (cortar(c, 2, v) for v in niveis)]
        junto = unary_union(cortes).buffer(1e-3, join_style="mitre").buffer(-1e-3, join_style="mitre")
        if len(_poligonos(junto)) != 1:
            raise SemNC("a chapa do perfil sai em mais de um pedaço, ou o corpo não fecha")
        redondos = []
        for i, (p, d, n, faces_furadas) in enumerate(livres):
            v, k = p @ eixos, float(d @ eixos[:, 2])
            if i in usados or abs(k) < px.DE_FRENTE or not any(a - NA_PAREDE < v[2] + s * k < b + NA_PAREDE for s in faces_furadas or (0.0,)):
                continue
            usados.add(i)
            redondos.append((float(v[0]), float(v[1]), n))
        g = max(_poligonos(junto), key=lambda g: g.area)
        medir = _medidor(cortes, [0.0, b - a], t, 0.2)
        return sufixo, _plana(f"{marca}-{sufixo}", aco, t, g, redondos, medir), []
    grande = 1e6
    alma = Polygon([(-grande, -grande), (grande, -grande), (grande, grande), (-grande, grande)])
    for d, n, a, _b in mesas:                                # aquém da face de dentro de cada mesa
        o = a * n
        alma = alma.intersection(Polygon([o - grande * d, o + grande * d, o + grande * d - grande * n, o - grande * d - grande * n]))
    planos = np.concatenate([f[0] for f in corpo])[:, :2]
    d = min((m[0] for m in mesas), key=lambda d: float(np.ptp(planos @ d)))              # ao longo da mesa que está no esquadro das pontas
    gira = np.array([[d[0], -d[1], 0.0], [d[1], d[0], 0.0], [0.0, 0.0, 1.0]])
    from shapely.affinity import affine_transform
    saida = [chapa(ALMA_DO_VARIAVEL, gira, meio - q.tw / 2, meio + q.tw / 2, q.tw, affine_transform(alma, [d[0], d[1], -d[1], d[0], 0, 0]))]
    for sufixo, (d, n, a, b) in zip(MESAS_DO_VARIAVEL, sorted(mesas, key=lambda m: -m[1][1])):
        x3, n3 = np.array([*d, 0.0]), np.array([*n, 0.0])
        saida.append(chapa(sufixo, np.column_stack([x3, np.cross(n3, x3), n3]), a, b, q.tf, None))
    if len(usados) < len(livres):
        saida[0][2].append("furo fora do esquadro ou fora das faces do perfil, que não vai no arquivo")
    return saida


def _normal_da_alma(q: pf.Perfil, corpo, pontos, e) -> np.ndarray:
    """A perpendicular ao eixo em que o corpo tem a largura da mesa e há faces a meia espessura da alma do meio dele."""
    vetores = sorted(((px._normal(f[0]), f[0]) for f in corpo), key=lambda v: -np.linalg.norm(v[0]))
    for v, f in vetores:
        n = v / (np.linalg.norm(v) or 1.0)
        s = pontos @ n
        if abs(float(n @ e)) < 0.01 and abs(np.ptp(s) - q.b) < 1.0 and abs(abs(float(f[0] @ n) - (s.max() + s.min()) / 2) - q.tw / 2) < 0.3:
            return n
    raise SemNC("não se acha a alma do perfil, ou o corpo não fecha")


def _tem_chanfro(parte) -> bool:
    vetores = [px._normal(np.asarray(f, float)) for f in parte.faces]
    n = max(vetores, key=np.linalg.norm)
    n = n / np.linalg.norm(n)
    return any(0.1 < abs(float(v @ n)) / a < 0.99 for v in vetores if (a := float(np.linalg.norm(v))) > 20.0)


def _chanfros(parte):
    """O chanfro de cada lado do contorno de `pecas_exatas.chapa`, da frente, de trás ou dos dois, medido em cortes nas alturas em que ele começa."""
    faces = [np.asarray(f, float) for f in parte.faces]
    vetores = [px._normal(f) for f in faces]
    k = int(np.argmax([np.linalg.norm(v) for v in vetores]))
    n = vetores[k] / np.linalg.norm(vetores[k])
    # os mesmos eixos de `pecas_exatas.chapa`
    e = min((np.eye(3)[j] for j in range(3)), key=lambda v: abs(float(v @ n)))
    x = np.cross(e, n)
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    q = px._silhueta(faces, vetores, n, x, y)
    ex = px._deitada(q)
    R = np.column_stack([ex[0] * x + ex[1] * y, -ex[1] * x + ex[0] * y, n])
    canto = np.array([*(q @ np.array([ex, (-ex[1], ex[0])]).T).min(0), min(float((f @ n).min()) for f in faces)])
    corpo = [[f @ R - canto] for f in faces]
    z = np.concatenate([f[0][:, 2] for f in corpo])
    t = float(z.max())
    niveis = _niveis(z, 0.0, t)
    return _medidor([cortar(corpo, 2, v) for v in niveis], niveis, round(t, 1), 0.2)


def _chanfros_do_modelo(c):
    """O mesmo que `_medidor`, dos chanfros que a chapa do modelo já traz lado a lado (AS.7)."""
    from shapely.geometry import LineString, Point
    lados = [LineString([p, q]) for p, q in zip(c.contorno, (*c.contorno[1:], c.contorno[0]))]
    x0, y0 = (min(p[j] for p in c.contorno) for j in (0, 1))
    por_lado = {k: r for k, *r in c.bordas}

    def medir(p, q) -> tuple[float, ...]:
        m = Point((p[0] + q[0]) / 2 + x0, (p[1] + q[1]) / 2 + y0)
        k = min(range(len(lados)), key=lambda i: lados[i].distance(m))
        if k not in por_lado:
            return 0.0, 0.0
        angulo, nariz, face = por_lado[k]
        fundo = (c.t - nariz) / (1 if face in (ps.CHANFRO_NA_FRENTE, ps.CHANFRO_ATRAS) else 2)
        return (*((angulo, round(c.t - fundo, 2)) if face != ps.CHANFRO_ATRAS else ()), *((-angulo, round(fundo, 2)) if face != ps.CHANFRO_NA_FRENTE else ()))
    return medir


def _dobra_cheia(parte) -> bool:
    """A seção da chapa dobrada é a mesma de ponta a ponta: o desenvolvimento é um retângulo só com furos."""
    if parte.vazios:
        return False
    faces = [np.asarray(f, float) for f in parte.faces]
    e = px.eixo_do_perfil(faces)
    a = np.cross(e, np.eye(3)[int(np.argmin(np.abs(e)))])
    a /= np.linalg.norm(a)
    M = np.column_stack([e, a, np.cross(e, a)])
    corpo = [[f @ M] for f in faces]
    s = np.concatenate([f[0][:, 0] for f in corpo])
    # um corte entre cada dois vértices seguidos: nenhum recorte fica no meio
    marcos = np.unique(np.round(s, 1))
    areas = [cortar(corpo, 0, float(x)).area for x in (marcos[:-1] + marcos[1:]) / 2]
    return max(areas) - min(areas) < 0.01 * max(areas)


def _medida(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


# --- a marca gravada ----------------------------------------------------------------------------------------------------
def gravar_marca(p: PecaCNC, altura: float = 10.0) -> bool:
    """Põe a marca, para o punção ou a tinta, no primeiro lugar livre e plano da alma ou da chapa. Falso quando não cabe."""
    from shapely.geometry import Point, Polygon, box
    from shapely.ops import unary_union
    face = {"C": "h", "T": "o"}.get(p.codigo, "v")           # de frente, o Ue só tem os enrijecedores e o T tem a alma no meio da mesa
    fora, cheios = [], [Point(f.x, f.y).buffer(f.d / 2 + f.alongado) for f in p.furos if f.face == face]
    for c in p.contornos:
        if c.face != face:
            continue
        if len(c.pontos) == 3:                               # o furo grande, em dois arcos
            a, b = c.pontos[:2]
            cheios.append(Point((a.x + b.x) / 2, (a.y + b.y) / 2).buffer(abs(a.raio)))
        else:
            (fora if c.bloco == EXTERNO else cheios).append(Polygon([(q.x, q.y) for q in c.pontos]).buffer(0))
    if not fora:
        return False
    # longe das mesas e do raio de concordância delas
    pe, topo = {"I": (1, 1), "U": (1, 1), "L": (1, 0), "T": (1, 0)}.get(p.codigo, (0, 0))
    mesa, h = p.medidas[2] + p.medidas[4], p.medidas[1 if face == "o" else 0]
    livre = unary_union(fora).difference(unary_union(cheios)).intersection(box(0, pe * mesa, p.comprimento, 1e4 if p.codigo == "RO" else h - topo * mesa))
    livre = livre.buffer(-5.0)
    if livre.is_empty:
        return False
    largura = 0.9 * altura * len(p.marca)
    a, b, c, d = livre.bounds
    for x in np.arange(a, c - largura + 1e-6, max(altura, (c - a) / 60)):
        for y in np.arange(b, d - altura + 1e-6, altura):
            if livre.contains(box(x, y, x + largura, y + altura).buffer(-0.01)):
                p.gravacoes.append(Gravacao(face, round(float(x), 2), round(float(y), 2), altura, p.marca))
                return True
    return False
