"""Recorte 3D de um sólido por outro (decisão do Eng. Rodrigo de 28/11/2026, «recorte próprio agora»): a viga alavanca
cortada na superfície da sapata e a escada cortada na laje e na viga em que chega. O recorte em planta de
`encontros.recortar` não serve aqui, porque a sapata é chanfrada (a viga entra pela rampa) e a escada sobe inclinada.
Sem Qt.

Resultado: `M − C`, a malha fechada do sólido `M` menos o cortador `C`. `C` é um prisma reto (contorno qualquer, com
furos) ou uma malha convexa (sapata reta ou chanfrada); malha não convexa não corta (fica como está, a favor de não
apagar o que não se sabe recortar).

Método (Botsch et al., «Polygon Mesh Processing», 2010, cap. 1, recorte por semiespaços):
1. `C` vira peças convexas (o prisma: a triangulação do contorno extrudada; a malha convexa: ela mesma), cada uma
   dada pelos semiespaços a·x + d ≤ 0, e faces de contorno planas (normal para fora, polígono com furos);
2. cada triângulo de `M` perde a parte dentro de `C`: a parte dentro de cada peça convexa sai pelo recorte de
   Sutherland–Hodgman em 3D; a diferença triângulo − união das partes de dentro é feita no plano do triângulo pelo
   Clipper e triangulada (`triangular`). Ponto sobre a face de `C` conta como dentro (TOL): a face de `M` que encosta
   na face de `C` some, porque não separa nada;
3. a tampa: em cada face de `C`, a seção de `M` pelo plano da face (`secao_corte.secoes_da_malha`, com o plano
   afastado TOL para fora de `C`, para que uma face de `M` sobre a face de `C` não gere tampa) intersectada com o
   polígono da face; a tampa fica com a normal para dentro de `C` (para fora de `M − C`);
4. arestas: as de `M` fora de `C` (recorte de segmento por semiespaços) e o contorno das tampas, que é a linha de
   encontro dos dois sólidos (a linha que o Eng. Rodrigo viu no Trimble);
5. volume pelo teorema da divergência sobre a malha fechada (`modelo.muros.volume_da_malha`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pyclipper

from estructo.geometria import poligonos as pg
from estructo.geometria.secao_corte import base_do_plano, secoes_da_malha
from estructo.geometria.triangulacao import triangular

TOL = 1e-6                    # m: ponto a menos que isso da face de C conta como dentro
ESCALA = 1_000_000            # m → µm no Clipper
ANGULO_QUINA = 20.0           # graus: aresta vertical do prisma só onde o contorno dobra mais que isso (malha.py)


@dataclass
class Face:
    normal: np.ndarray        # unitária, para fora de C
    ponto: np.ndarray         # um ponto do plano
    contorno: list            # polígono 3D (lista de pontos) no plano
    furos: list = field(default_factory=list)


@dataclass
class Cortador:
    pecas: list               # cada peça convexa: array (k, 4) com a·x + d ≤ 0 dentro (a unitário)
    faces: list               # Face
    caixa: tuple              # x0, y0, z0, x1, y1, z1


# --- malha de entrada ----------------------------------------------------------------------------------------------
def malha_do_solido(p) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(pontos, triângulos para fora, arestas) do prisma reto ou do sólido de malha."""
    if getattr(p, "vertices", ()):
        return (np.asarray(p.vertices, dtype=np.float64).reshape(-1, 3),
                np.asarray(p.triangulos, dtype=np.int64).reshape(-1, 3),
                np.asarray(p.arestas, dtype=np.int64).reshape(-1, 2))
    aneis = [_anel(p.contorno, True)] + [_anel(f, False) for f in p.furos]
    planta, tampa = triangular(aneis[0], aneis[1:])
    n = len(planta)
    xy = np.asarray(planta, dtype=np.float64)
    v = np.empty((2 * n, 3))
    v[:n, :2], v[:n, 2] = xy, p.z0
    v[n:, :2], v[n:, 2] = xy, p.z1
    t = [(c, b, a) for a, b, c in tampa] + [(n + a, n + b, n + c) for a, b, c in tampa]
    ares = []
    inicio = 0
    for anel in aneis:
        m = len(anel)
        for i in range(m):
            a, b = inicio + i, inicio + (i + 1) % m
            t += [(a, b, b + n), (a, b + n, a + n)]
            ares += [(a, b), (a + n, b + n)]
            if _dobra(anel, i) > ANGULO_QUINA:
                ares.append((a, a + n))
        inicio += m
    return v, np.asarray(t, dtype=np.int64).reshape(-1, 3), np.asarray(ares, dtype=np.int64).reshape(-1, 2)


def _anel(poligono, anti_horario: bool) -> list:
    pts = [(float(x), float(y)) for x, y in poligono]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if (pg.area_assinada(pts) > 0) != anti_horario:
        pts = pts[::-1]
    return pts


def _dobra(anel, i: int) -> float:
    """Ângulo (graus) entre as arestas que chegam ao vértice i."""
    a, b, c = anel[i - 1], anel[i], anel[(i + 1) % len(anel)]
    u, w = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
    nu, nw = math.hypot(*u), math.hypot(*w)
    if nu < 1e-12 or nw < 1e-12:
        return 0.0
    cos = max(-1.0, min(1.0, (u[0] * w[0] + u[1] * w[1]) / (nu * nw)))
    return math.degrees(math.acos(cos))


# --- cortadores ----------------------------------------------------------------------------------------------------
def cortador_do_prisma(p) -> Cortador:
    """Prisma reto de contorno qualquer (com furos): peças = triângulos da planta extrudados; faces = fundo, topo
    (com os furos) e um retângulo por lado dos anéis."""
    contorno = _anel(p.contorno, True)
    furos = [_anel(f, False) for f in p.furos]
    planta, tris = triangular(contorno, furos)
    pecas = []
    for a, b, c in tris:
        pts = [planta[a], planta[b], planta[c]]
        if pg.area_assinada(pts) < 0:
            pts = pts[::-1]
        planos = [(0.0, 0.0, -1.0, p.z0), (0.0, 0.0, 1.0, -p.z1)]
        for k in range(3):
            (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % 3]
            nx, ny = y1 - y0, -(x1 - x0)                    # à direita da aresta anti-horária: para fora
            nn = math.hypot(nx, ny)
            if nn < 1e-12:
                continue
            nx, ny = nx / nn, ny / nn
            planos.append((nx, ny, 0.0, -(nx * x0 + ny * y0)))
        pecas.append(np.asarray(planos, dtype=np.float64))

    def em3d(anel, z):
        return [np.array((x, y, z)) for x, y in anel]

    faces = [Face(np.array((0.0, 0.0, -1.0)), np.array((0.0, 0.0, p.z0)), em3d(contorno, p.z0),
                  [em3d(f, p.z0) for f in furos]),
             Face(np.array((0.0, 0.0, 1.0)), np.array((0.0, 0.0, p.z1)), em3d(contorno, p.z1),
                  [em3d(f, p.z1) for f in furos])]
    for anel in (contorno, *furos):                         # furo horário: a normal à direita aponta para o furo
        for k in range(len(anel)):
            (x0, y0), (x1, y1) = anel[k], anel[(k + 1) % len(anel)]
            nx, ny = y1 - y0, -(x1 - x0)
            nn = math.hypot(nx, ny)
            if nn < 1e-12:
                continue
            faces.append(Face(np.array((nx / nn, ny / nn, 0.0)), np.array((x0, y0, p.z0)),
                              [np.array((x0, y0, p.z0)), np.array((x1, y1, p.z0)),
                               np.array((x1, y1, p.z1)), np.array((x0, y0, p.z1))]))
    xs = [q[0] for q in contorno]
    ys = [q[1] for q in contorno]
    return Cortador(pecas, faces, (min(xs), min(ys), p.z0, max(xs), max(ys), p.z1))


def cortador_da_malha(p) -> Cortador | None:
    """Malha fechada convexa (sapata reta ou chanfrada): uma peça só, com os planos do fecho convexo; faces = os
    triângulos do fecho juntados por plano. None se a malha não é convexa (volume diferente do fecho)."""
    from scipy.spatial import ConvexHull
    from estructo.modelo.muros import volume_da_malha
    v, t, _a = malha_do_solido(p)
    try:
        fecho = ConvexHull(v)
    except Exception:              # noqa: BLE001 (malha degenerada: não corta)
        return None
    vol = abs(volume_da_malha([tuple(q) for q in v], [tuple(int(i) for i in x) for x in t]))
    if abs(fecho.volume - vol) > 1e-6 * max(1.0, fecho.volume):
        return None
    grupos: dict[tuple, list] = {}
    for eq, simp in zip(fecho.equations, fecho.simplices):
        chave = tuple(np.round(eq, 6))
        grupos.setdefault(chave, []).append(simp)
    planos, faces = [], []
    for chave, simps in grupos.items():
        n = np.asarray(chave[:3], dtype=np.float64)
        n /= np.linalg.norm(n)
        d = float(chave[3])
        planos.append((*n, d))
        u, w, _n = base_do_plano(n)
        ponto = -d * n
        uniao = pyclipper.Pyclipper()
        for s in simps:
            tri = [((v[i] - ponto) @ u, (v[i] - ponto) @ w) for i in s]
            if pg.area_assinada(tri) < 0:
                tri = tri[::-1]
            uniao.AddPath(_int(tri), pyclipper.PT_SUBJECT, True)
        for contorno, furos in _pedacos(uniao.Execute2(pyclipper.CT_UNION, pyclipper.PFT_NONZERO,
                                                       pyclipper.PFT_NONZERO)):
            faces.append(Face(n, ponto, [ponto + a * u + b * w for a, b in contorno],
                              [[ponto + a * u + b * w for a, b in f] for f in furos]))
    mn, mx = v.min(axis=0), v.max(axis=0)
    return Cortador([np.asarray(planos, dtype=np.float64)], faces, (*mn, *mx))


def cortador_de(p) -> Cortador | None:
    return cortador_da_malha(p) if getattr(p, "vertices", ()) else cortador_do_prisma(p)


# --- recorte --------------------------------------------------------------------------------------------------------
def _int(poligono) -> list[tuple[int, int]]:
    return [(round(x * ESCALA), round(y * ESCALA)) for x, y in poligono]


def _real(poligono) -> list[tuple[float, float]]:
    return [(x / ESCALA, y / ESCALA) for x, y in poligono]


def _limpo(contorno) -> list:
    """Sem pontos repetidos, colineares e espinhos de largura zero (resto do Clipper em µm)."""
    return _real(pyclipper.CleanPolygon(contorno, 2.0))


def _pedacos(arvore, limpar: bool = True) -> list[tuple[list, list]]:
    limpo = _limpo if limpar else _real
    saida, pilha = [], list(arvore.Childs)
    while pilha:
        no = pilha.pop()
        if no.IsHole:
            continue
        furos = []
        for filho in no.Childs:
            f = limpo(filho.Contour)
            if len(f) >= 3:
                furos.append(f)
            pilha.extend(filho.Childs)
        contorno = limpo(no.Contour)
        if len(contorno) >= 3:
            saida.append((contorno, furos))
    return saida


def _recortar_poligono(poligono: list, planos: np.ndarray) -> list:
    """Parte do polígono convexo 3D dentro de todos os semiespaços (a·x + d ≤ TOL), Sutherland–Hodgman."""
    pts = poligono
    for a, b, c, d in planos:
        if not pts:
            break
        n = np.array((a, b, c))
        dist = [float(q @ n + d) for q in pts]
        novo = []
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            dp, dq = dist[i], dist[(i + 1) % len(pts)]
            if dp <= TOL:
                novo.append(p)
            if (dp <= TOL) != (dq <= TOL):
                s = (dp - TOL) / (dp - dq) if abs(dp - dq) > 1e-15 else 0.0
                novo.append(p + (q - p) * min(1.0, max(0.0, s)))
        pts = novo
    return pts


ESPESSURA_MINIMA = 1e-5       # m: pedaço com área/perímetro menor que isso é resto numérico do Clipper (µm)


def _fiapo(contorno, furos) -> bool:
    area = pg.area(contorno) - sum(pg.area(f) for f in furos)
    perimetro = sum(math.dist(a[i], a[(i + 1) % len(a)]) for a in (contorno, *furos) for i in range(len(a)))
    return area <= 0.0 or area < ESPESSURA_MINIMA * perimetro


def _toca(caixa_a, caixa_b) -> bool:
    return all(caixa_a[i] <= caixa_b[i + 3] + TOL and caixa_b[i] <= caixa_a[i + 3] + TOL for i in range(3))


def _em_plano(planos: np.ndarray, o: np.ndarray, u: np.ndarray, w: np.ndarray, tol: float) -> list:
    """Interseção da peça convexa com o plano (o, u, w), em (s, t) do plano: polígono convexo (vazio se não corta)."""
    grande = 1e4
    pts = [(-grande, -grande), (grande, -grande), (grande, grande), (-grande, grande)]
    for a, b, c, d in planos:
        n = np.array((a, b, c))
        k0, ks, kt = float(o @ n + d) - tol, float(u @ n), float(w @ n)
        if abs(ks) < 1e-12 and abs(kt) < 1e-12:
            if k0 > 0:
                return []
            continue
        novo = []
        for i in range(len(pts)):
            (s0, t0), (s1, t1) = pts[i], pts[(i + 1) % len(pts)]
            d0, d1 = k0 + ks * s0 + kt * t0, k0 + ks * s1 + kt * t1
            if d0 <= 0:
                novo.append((s0, t0))
            if (d0 <= 0) != (d1 <= 0):
                f = d0 / (d0 - d1)
                novo.append((s0 + (s1 - s0) * f, t0 + (t1 - t0) * f))
        pts = novo
        if len(pts) < 3:
            return []
    return pts


def _somar(pc, caminho, papel) -> bool:
    caminho = pyclipper.CleanPolygon(caminho, 1.0)
    if len(caminho) < 3 or pyclipper.Area(caminho) == 0:
        return False
    pc.AddPath(caminho, papel, True)
    return True


def _triangular_pedaco(contorno, furos) -> list[tuple[list, list]]:
    """(planta, triângulos) de cada pedaço simples de um resto do Clipper. O `CleanPolygon` de `_limpo` tira vértices
    a menos de 2 µm da reta dos vizinhos e, num pedaço com espinho de largura ~1 µm (ponta de um corte quase rasante,
    P.12c-escada5: o lance de 17 cm na viga de apoio), deixa um laço de ~0,5 µm que cruza outra aresta: o `triangular`
    recusa. Só então o pedaço é refeito simples pela união do Clipper (NONZERO, StrictlySimple: o laço vira pedaço
    próprio) e os fiapos saem; o pedaço que já triangula fica bit a bit como antes."""
    try:
        return [triangular(contorno, furos)]
    except ValueError:
        pass
    pc = pyclipper.Pyclipper()
    pc.StrictlySimple = True
    for anel in (contorno, *furos):
        _somar(pc, _int(anel), pyclipper.PT_SUBJECT)
    saida = []
    for c, fs in _pedacos(pc.Execute2(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO), limpar=False):
        if not _fiapo(c, fs):
            saida.append(triangular(c, fs))
    return saida


def subtrair(pontos: np.ndarray, triangulos: np.ndarray, arestas: np.ndarray, cortadores: list
             ) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """`M − (C1 ∪ C2 ∪ …)` de uma vez; None se nenhum cortador toca `M` (nada muda). As tampas saem da seção de `M`
    original (fechada) por cada face; a parte dela dentro de outro cortador some. Duas faces coincidentes de dois
    cortadores: fica a tampa de um só (o de índice maior perde para o de índice menor pelo lado fechado)."""
    pontos = np.asarray(pontos, dtype=np.float64)
    if isinstance(cortadores, Cortador):
        cortadores = [cortadores]
    caixa_m = (*pontos.min(axis=0), *pontos.max(axis=0))
    cortadores = [c for c in cortadores if c is not None and _toca(caixa_m, c.caixa)]
    if len(triangulos) == 0 or not cortadores:
        return None
    novos_pts: list[np.ndarray] = []
    novos_tris: list[tuple[int, int, int]] = []
    novas_ares: list[tuple[int, int]] = []
    mudou = False

    def ponto(q) -> int:
        novos_pts.append(np.asarray(q, dtype=np.float64))
        return len(novos_pts) - 1

    # 2. triângulos de M fora dos cortadores
    for tri in triangulos:
        p3 = [pontos[int(i)] for i in tri]
        caixa_t = (*np.min(p3, axis=0), *np.max(p3, axis=0))
        dentro = []
        for c in cortadores:
            if _toca(caixa_t, c.caixa):
                for planos in c.pecas:
                    parte = _recortar_poligono(p3, planos)
                    if len(parte) >= 3:
                        dentro.append(parte)
        if not dentro:
            i0, i1, i2 = (ponto(q) for q in p3)
            novos_tris.append((i0, i1, i2))
            continue
        normal = np.cross(p3[1] - p3[0], p3[2] - p3[0])
        if np.linalg.norm(normal) < 1e-14:
            continue
        u, w, _n = base_do_plano(normal)
        o = p3[0]
        pc = pyclipper.Pyclipper()
        if not _somar(pc, _int([((q - o) @ u, (q - o) @ w) for q in p3]), pyclipper.PT_SUBJECT):
            continue                                        # triângulo de largura < 1 µm: some
        for parte in dentro:
            _somar(pc, _int([((q - o) @ u, (q - o) @ w) for q in parte]), pyclipper.PT_CLIP)
        try:
            resto = _pedacos(pc.Execute2(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO))
        except pyclipper.ClipperException:
            resto = []
        mudou = True
        for contorno, furos in resto:
            if _fiapo(contorno, furos):
                continue
            for planta, tris in _triangular_pedaco(contorno, furos):
                base = len(novos_pts)
                for a, b in planta:
                    ponto(o + a * u + b * w)
                for a, b, cc in tris:                      # anti-horário em (u, w): normal = u × w, a do triângulo
                    novos_tris.append((base + a, base + b, base + cc))
    if not mudou:
        return None
    # 3. tampas nas faces dos cortadores
    elemento = np.zeros(len(triangulos), dtype=np.int64)
    tris_m = np.asarray(triangulos)
    for j, c in enumerate(cortadores):
        for f in c.faces:
            o = f.ponto + f.normal * TOL
            secoes = secoes_da_malha(pontos, tris_m, elemento, o, f.normal)
            if not secoes:
                continue
            u, w, _n = base_do_plano(f.normal)
            pc = pyclipper.Pyclipper()
            tem = [_somar(pc, _int(anel), pyclipper.PT_SUBJECT) for sc in secoes for anel in (sc.contorno, *sc.furos)]
            corta = [_somar(pc, _int([((q - o) @ u, (q - o) @ w) for q in anel]), pyclipper.PT_CLIP)
                     for anel in (f.contorno, *f.furos)]
            if not any(tem) or not any(corta):
                continue
            try:
                tampas = _pedacos(pc.Execute2(pyclipper.CT_INTERSECTION, pyclipper.PFT_EVENODD, pyclipper.PFT_EVENODD))
            except pyclipper.ClipperException:
                continue
            outros = []
            for i, ci in enumerate(cortadores):
                if i == j:
                    continue
                tol = 2 * TOL if i < j else -2 * TOL            # empate na face comum: fica a tampa do menor índice
                for planos in ci.pecas:
                    sec = _em_plano(planos, o, u, w, tol)
                    if len(sec) >= 3:
                        outros.append(sec)
            if outros and tampas:
                pc = pyclipper.Pyclipper()
                for contorno, furos in tampas:
                    for anel in (contorno, *furos):
                        _somar(pc, _int(anel), pyclipper.PT_SUBJECT)
                for sec in outros:
                    _somar(pc, _int(sec), pyclipper.PT_CLIP)
                try:
                    tampas = _pedacos(pc.Execute2(pyclipper.CT_DIFFERENCE, pyclipper.PFT_EVENODD,
                                                  pyclipper.PFT_NONZERO))
                except pyclipper.ClipperException:
                    pass
            for contorno, furos in tampas:
                if _fiapo(contorno, furos):
                    continue
                for planta, tris in _triangular_pedaco(contorno, furos):
                    base = len(novos_pts)
                    for a, b in planta:
                        ponto(f.ponto + a * u + b * w)
                    for a, b, cc in tris:
                        novos_tris.append((base + a, base + cc, base + b))  # normal −n: para dentro de C
                for anel in (contorno, *furos):                              # 4. a linha de encontro
                    ini = len(novos_pts)
                    for a, b in anel:
                        ponto(f.ponto + a * u + b * w)
                    m = len(anel)
                    novas_ares += [(ini + k, ini + (k + 1) % m) for k in range(m)]
    # 4. arestas de M fora dos cortadores
    for i, j in arestas:
        a, b = pontos[int(i)], pontos[int(j)]
        for s0, s1 in _fora(a, b, cortadores):
            novas_ares.append((ponto(a + (b - a) * s0), ponto(a + (b - a) * s1)))
    return (np.asarray(novos_pts, dtype=np.float64).reshape(-1, 3),
            np.asarray(novos_tris, dtype=np.int64).reshape(-1, 3),
            np.asarray(novas_ares, dtype=np.int64).reshape(-1, 2))


def _fora(a: np.ndarray, b: np.ndarray, cortadores: list) -> list[tuple[float, float]]:
    """Trechos [s0, s1] do segmento a → b fora dos cortadores."""
    dentro = []
    for planos in (pl for c in cortadores for pl in c.pecas):
        s0, s1 = 0.0, 1.0
        for x, y, z, d in planos:
            n = np.array((x, y, z))
            da, db = float(a @ n + d), float(b @ n + d)
            if da > TOL and db > TOL:
                s0, s1 = 1.0, 0.0
                break
            if da <= TOL and db <= TOL:
                continue
            s = (da - TOL) / (da - db)
            if da > TOL:
                s0 = max(s0, s)
            else:
                s1 = min(s1, s)
        if s1 - s0 > 1e-9:
            dentro.append((s0, s1))
    dentro.sort()
    saida, atual = [], 0.0
    for s0, s1 in dentro:
        if s0 > atual + 1e-9:
            saida.append((atual, s0))
        atual = max(atual, s1)
    if atual < 1.0 - 1e-9:
        saida.append((atual, 1.0))
    return saida


def recortar_solido(p, cortadores: list):
    """O sólido `p` menos os cortadores (prismas ou malhas convexas), como `SolidoMalha` com o volume da malha
    recortada; o próprio `p` se nenhum cortador o toca."""
    from estructo.geometria.solidos import SolidoMalha
    from estructo.modelo.muros import volume_da_malha
    malha = malha_do_solido(p)
    r = subtrair(*malha, [cortador_de(q) for q in cortadores])
    if r is None:
        return p
    malha = r
    v, t, a = malha
    if len(t) == 0:
        return None
    vert = tuple(tuple(float(x) for x in q) for q in v)
    tris = tuple(tuple(int(x) for x in q) for q in t)
    return SolidoMalha(p.id, p.elemento_id, p.tipo, p.pavimento_id, p.ocorrencia, p.contorno, p.furos,
                       float(v[:, 2].min()), float(v[:, 2].max()), p.simplificado,
                       vertices=vert, triangulos=tris, arestas=tuple(tuple(int(x) for x in q) for q in a),
                       cor=getattr(p, "cor", None), opacidade=getattr(p, "opacidade", 1.0),
                       volume_exato=abs(volume_da_malha(vert, tris)))
