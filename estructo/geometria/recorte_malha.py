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
5. volume pelo teorema da divergência sobre a malha fechada (`modelo.muros.volume_da_malha`), com a origem no centro
   do sólido (as frestas de µm do arredondamento pesam pela distância à origem).
"""
from __future__ import annotations

import math
import threading
from collections import OrderedDict
from dataclasses import dataclass, field

import numpy as np
import pyclipper

from estructo.geometria import poligonos as pg
from estructo.geometria.nucleo import modulo as _modulo_nucleo
from estructo.geometria.secao_corte import base_do_plano, secoes_da_malha
from estructo.geometria.triangulacao import _area_triangulos, trapezios, triangular, triangular_tela

_rs = _modulo_nucleo()

_rs = _modulo_nucleo()

TOL = 1e-6                    # m: ponto a menos que isso da face de C conta como dentro
ESCALA = 1_000_000            # m → µm no Clipper
ANGULO_QUINA = 20.0           # graus: aresta vertical do prisma só onde o contorno dobra mais que isso (malha.py)


@dataclass
class Face:
    normal: np.ndarray        # unitária, para fora de C
    ponto: np.ndarray         # um ponto do plano
    contorno: list            # polígono 3D (lista de pontos) no plano
    furos: list = field(default_factory=list)


class Cortador:
    """`pecas`: cada peça convexa, array (k, 4) com a·x + d ≤ 0 dentro (a unitário); `faces`: Face; `caixa`: x0, y0,
    z0, x1, y1, z1.

    11/12/2026 (abrir o OBRA-7, item (b) da fila de fluidez): as peças podem vir de `fazer_pecas`, feitas só na
    primeira leitura de `pecas`. As do prisma são a triangulação da planta (meio segundo numa laje de mil cubetas) e
    o recorte só as lê quando um triângulo do sólido toca a caixa do cortador; a laje que a escada não alcança deixa
    de ser triangulada. As peças, quando feitas, são as mesmas."""

    def __init__(self, pecas: list | None, faces: list, caixa: tuple, fazer_pecas=None) -> None:
        self._pecas = pecas
        self._fazer_pecas = fazer_pecas
        self.faces = faces
        self.caixa = caixa

    @property
    def pecas(self) -> list:
        if self._pecas is None:
            self._pecas = self._fazer_pecas()
            self._fazer_pecas = None
        return self._pecas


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
_CORTADORES: OrderedDict = OrderedDict()     # 11/12/2026: o mesmo prisma (pelo valor) dá o mesmo cortador
_CORTADORES_MAX = 256
_TRAVA_CORTADORES = threading.Lock()   # MS.4 (11/12/2026): a vista 3D na tela recorta noutra linha


def cortador_do_prisma(p) -> Cortador:
    """Prisma reto de contorno qualquer (com furos): peças = triângulos da planta extrudados; faces = fundo, topo
    (com os furos) e um retângulo por lado dos anéis.

    11/12/2026 (abrir o OBRA-7): o cortador fica guardado pelo valor do prisma (contorno, furos, z0, z1), as únicas
    coisas que ele lê; o recorte das escadas pedia o da mesma laje de 914 cubetas para cada lance. Quem recebe não
    altera o cortador (peças e faces só são lidas)."""
    chave = (_bits(p.contorno), tuple(_bits(f) for f in p.furos), repr(p.z0), repr(p.z1))
    with _TRAVA_CORTADORES:
        guardado = _CORTADORES.get(chave)
        if guardado is not None:
            _CORTADORES.move_to_end(chave)
            return guardado
    c = _cortador_do_prisma(p)
    with _TRAVA_CORTADORES:
        _CORTADORES[chave] = c
        if len(_CORTADORES) > _CORTADORES_MAX:
            _CORTADORES.popitem(last=False)
    return c


def _bits(anel) -> tuple:
    """O anel pelos bits de cada número (0.0 e -0.0 não se confundem): a chave do cortador guardado."""
    return tuple((float(x).hex(), float(y).hex()) for x, y in anel)


_FOLGA_PECA = 1e-7      # m: além da caixa exata da peça com a tolerância (erro de arredondamento ~1e-14 m)


def _caixa_da_peca(planos: np.ndarray, tol: float = TOL) -> tuple | None:
    """Caixa da região {x: a·x + d ≤ TOL} de uma peça de prisma (fundo, topo e três lados verticais), com a folga
    `_FOLGA_PECA`; None se a peça não tem essa forma (a caixa fica sem uso e a peça é sempre testada). Os lados com a
    tolerância são as retas afastadas de TOL para fora; os cantos do triângulo afastado (pontudos num triângulo
    estreito) são as interseções delas duas a duas."""
    if len(planos) != 5:
        return None
    fundo, topo, lados = planos[0], planos[1], planos[2:]
    if tuple(fundo[:3]) != (0.0, 0.0, -1.0) or tuple(topo[:3]) != (0.0, 0.0, 1.0) or np.any(lados[:, 2] != 0.0):
        return None
    xs, ys = [], []
    for k in range(3):
        a1, b1, _c1, d1 = lados[k]
        a2, b2, _c2, d2 = lados[(k + 1) % 3]
        det = a1 * b2 - a2 * b1
        if abs(det) < 1e-9:
            return None
        r1, r2 = tol - d1, tol - d2                        # a·x + b·y = tol − d
        xs.append((r1 * b2 - r2 * b1) / det)
        ys.append((a1 * r2 - a2 * r1) / det)
    z0, z1 = fundo[3] - tol, -topo[3] + tol                # −z + z0 ≤ tol; z − z1 ≤ tol
    f = _FOLGA_PECA
    return (min(xs) - f, min(ys) - f, z0 - f, max(xs) + f, max(ys) + f, z1 + f)


def _caixas_das_pecas(c: Cortador, tol: float = TOL) -> np.ndarray:
    """(n, 6) com a caixa de cada peça de `c` para a tolerância `tol` (`_caixa_da_peca`, a mesma conta em vetor) e
    ±inf na peça sem caixa; guardada no cortador por tolerância.

    11/12/2026 (abrir o OBRA-7, item (b) da fila de fluidez): as 8 mil caixas da laje de 1.272 cubetas, peça a peça em
    Python, levavam ~0,5 s por cortador; em vetor, ~10 ms. Os números são os mesmos: cada operação é a mesma, na
    mesma ordem, em ponto flutuante de 64 bits (conferido contra `_caixa_da_peca` em `test_recorte_malha_rapido`)."""
    guardadas = c.__dict__.setdefault("_caixas_pecas_por_tol", {})
    caixas = guardadas.get(tol)
    if caixas is not None:
        return caixas
    n = len(c.pecas)
    caixas = np.empty((n, 6), dtype=np.float64)
    caixas[:, :3], caixas[:, 3:] = -np.inf, np.inf
    cinco = [j for j, pl in enumerate(c.pecas) if len(pl) == 5]
    if cinco:
        pl = np.stack([c.pecas[j] for j in cinco])                     # (m, 5, 4)
        fundo, topo, lados = pl[:, 0], pl[:, 1], pl[:, 2:]
        ok = ((fundo[:, 0] == 0.0) & (fundo[:, 1] == 0.0) & (fundo[:, 2] == -1.0)
              & (topo[:, 0] == 0.0) & (topo[:, 1] == 0.0) & (topo[:, 2] == 1.0) & np.all(lados[:, :, 2] == 0.0, axis=1))
        a1, b1, d1 = lados[:, :, 0], lados[:, :, 1], lados[:, :, 3]
        a2, b2, d2 = np.roll(a1, -1, axis=1), np.roll(b1, -1, axis=1), np.roll(d1, -1, axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            det = a1 * b2 - a2 * b1
            ok &= np.all(np.abs(det) >= 1e-9, axis=1)
            r1, r2 = tol - d1, tol - d2                                # a·x + b·y = tol − d
            xs = (r1 * b2 - r2 * b1) / det
            ys = (a1 * r2 - a2 * r1) / det
        z0, z1 = fundo[:, 3] - tol, -topo[:, 3] + tol                  # −z + z0 ≤ tol; z − z1 ≤ tol
        f = _FOLGA_PECA
        calc = np.stack([xs.min(axis=1) - f, ys.min(axis=1) - f, z0 - f,
                         xs.max(axis=1) + f, ys.max(axis=1) + f, z1 + f], axis=1)
        idx = np.asarray(cinco)[ok]
        caixas[idx] = calc[ok]
    guardadas[tol] = caixas
    return caixas


def _pecas_perto(c: Cortador, caixa_t: tuple) -> list:
    """As peças de `c` que podem cortar o triângulo de caixa `caixa_t`, na ordem de `c.pecas` (11/12/2026: a laje de
    914 cubetas tem 5,5 mil peças e cada triângulo do lance de escada era recortado por todas). Uma peça cuja caixa
    com a tolerância não toca a do triângulo não tem ponto em comum com ele: `_recortar_poligono` daria menos de 3
    pontos e a peça não entraria; ela só deixa de ser contada. Peça sem caixa (`_caixa_da_peca` None) entra sempre."""
    if len(c.pecas) < 16:
        return c.pecas
    caixas = _caixas_das_pecas(c)
    perto = np.ones(len(caixas), dtype=bool)
    for i in range(3):
        perto &= (caixas[:, i] <= caixa_t[i + 3]) & (caixa_t[i] <= caixas[:, i + 3])
    return [c.pecas[j] for j in np.flatnonzero(perto).tolist()]


_FOLGA_FACE = 1e-5      # m: 10 µm, folga da caixa de M no teste das faces (o Clipper trabalha em µm)
_FOLGA_PLANO = 1e-9     # m: além da caixa da peça (já com tolerância e `_FOLGA_PECA`) no teste peça × plano


def _pecas_no_plano(c: Cortador, o: np.ndarray, n: np.ndarray) -> list:
    """As peças de `c` que podem cortar o plano (o, n) em `_em_plano` com tolerância até 2·TOL, na ordem de
    `c.pecas`. A peça fica de fora só se a caixa dela para 2·TOL (que contém a peça com tolerância 0 ou 2·TOL) está
    inteira de um lado do plano: aí `_em_plano` não acha polígono e a peça não entraria (11/12/2026: cada face de
    viga ou pilar cortava a laje de 8 mil peças uma a uma)."""
    if len(c.pecas) < 16:
        return c.pecas
    caixas = _caixas_das_pecas(c, 2 * TOL)
    finitas = np.all(np.isfinite(caixas), axis=1)
    centro = np.where(finitas[:, None], (caixas[:, :3] + caixas[:, 3:]) / 2, 0.0)
    meia = np.where(finitas[:, None], (caixas[:, 3:] - caixas[:, :3]) / 2, 0.0)
    dist = (centro - o) @ n
    raio = meia @ np.abs(n)
    perto = ~finitas | (np.abs(dist) <= raio + _FOLGA_PLANO)
    return [c.pecas[j] for j in np.flatnonzero(perto).tolist()]


def _caixa_da_face(f: Face) -> tuple:
    pts = [*f.contorno, *(q for furo in f.furos for q in furo)]
    return (*np.min(pts, axis=0), *np.max(pts, axis=0))


def _pecas_do_prisma(contorno: list, furos: list, z0: float, z1: float) -> list:
    """As peças convexas do prisma: os triângulos da planta extrudados.

    IU.F46 (11/12/2026, OBRA-7: 7,2 s triangulando as lajes com cubetas que as escadas alcançam): a planta sai pelo
    Delaunay conferido do GEOS (`triangular_tela`, a mesma da malha da vista e guardada com ela), não pelo corte de
    orelhas. Qualquer triangulação da planta serve: as peças cobrem a mesma região, e o sólido recortado é o mesmo
    (mesmas arestas vivas, mesma área; o volume muda no último bit e a ordem dos triângulos das faces cortadas muda).
    Decisão do Eng. Rodrigo no cartão de 11/12/2026."""
    planta, tris = triangular_tela(contorno, furos)
    if not tris:
        return []
    xy = np.asarray(planta, dtype=np.float64).reshape(-1, 2)
    t = np.asarray(tris, dtype=np.int64).reshape(-1, 3)
    a, b, c = xy[t[:, 0]], xy[t[:, 1]], xy[t[:, 2]]
    horario = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]) < 0
    b, c = np.where(horario[:, None], c, b), np.where(horario[:, None], b, c)
    cantos = np.stack((a, b, c), axis=1)                   # (n, 3, 2), anti-horário
    p0, p1 = cantos, np.roll(cantos, -1, axis=1)
    nx, ny = p1[..., 1] - p0[..., 1], -(p1[..., 0] - p0[..., 0])   # à direita da aresta anti-horária: para fora
    nn = np.hypot(nx, ny)
    nx, ny = nx / nn, ny / nn
    lados = np.stack((nx, ny, np.zeros_like(nx), -(nx * p0[..., 0] + ny * p0[..., 1])), axis=2)   # (n, 3, 4)
    tampas = np.array(((0.0, 0.0, -1.0, z0), (0.0, 0.0, 1.0, -z1)))
    curtos = (nn < 1e-12).any(axis=1)
    pecas = []
    for k in range(len(t)):
        ls = lados[k][nn[k] >= 1e-12] if curtos[k] else lados[k]   # aresta nula (pontos repetidos): sem plano
        pecas.append(np.concatenate((tampas, ls)))
    return pecas


def _cortador_do_prisma(p) -> Cortador:
    contorno = _anel(p.contorno, True)
    furos = [_anel(f, False) for f in p.furos]
    z0, z1 = p.z0, p.z1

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
    return Cortador(None, faces, (min(xs), min(ys), p.z0, max(xs), max(ys), p.z1),
                    fazer_pecas=lambda: _pecas_do_prisma(contorno, furos, z0, z1))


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


def _cortador_guardado(q, memo: dict | None) -> Cortador | None:
    if memo is None:
        return cortador_de(q)
    guardado = memo.get(id(q))
    if guardado is not None and guardado[0] is q:
        return guardado[1]
    c = cortador_de(q)
    memo[id(q)] = (q, c)
    return c


# --- recorte --------------------------------------------------------------------------------------------------------
def _int(poligono) -> list[tuple[int, int]]:
    return [(round(x * ESCALA), round(y * ESCALA)) for x, y in poligono]


def _real(poligono) -> list[tuple[float, float]]:
    return [(x / ESCALA, y / ESCALA) for x, y in poligono]


def _limpo(contorno) -> list:
    """Sem pontos repetidos, colineares e espinhos de largura zero (resto do Clipper em µm)."""
    return _real(pyclipper.CleanPolygon(contorno, 2.0))


def _pedacos(arvore, limpar: bool = True, brutos: bool = False) -> list[tuple]:
    """(contorno, furos) de cada pedaço da árvore do Clipper, limpos (`_limpo`). Com `brutos`, cada pedaço leva
    também os anéis como o Clipper os deu (em m, sem limpar): (contorno, furos, [contorno bruto, furos brutos])."""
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
            if brutos:
                saida.append((contorno, furos, [_real(no.Contour), *(_real(f.Contour) for f in no.Childs)]))
            else:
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


def _triangular_pedaco(contorno, furos, brutos=None) -> list[tuple[list, list]]:
    """(planta, triângulos) de um resto do Clipper. Primeiro o corte de orelhas sobre o pedaço limpo, aceito só se a
    soma das áreas dos triângulos dá a área do pedaço (`triangular_robusto`, tolerância relativa 1e-9).

    05/12/2026 (recorte 3D das escadas): o `CleanPolygon` de `_limpo` tira vértices a menos de 2 µm da reta dos
    vizinhos; num pedaço com arestas a menos de 1 µm uma da outra (ponta de um corte quase rasante: tampa da escada na
    viga de apoio, lance de 17 cm da P.12c-escada5, E1 da OBRA-5) isso cruza duas arestas e o corte de orelhas
    devolvia, sem erro, triângulos sobrepostos (área a mais: o lance do Tipo do edifício-modelo saía com 1,43107 m³
    contra 1,43512 m³ à mão) ou recusava o pedaço. Nesses casos o pedaço sai pela decomposição em trapézios dos
    anéis `brutos` do Clipper (sem limpar, nunca cruzados), que é exata; o pedaço que já triangulava certo fica bit
    a bit como antes."""
    try:
        planta, tris = triangular(contorno, furos)
        alvo = pg.area(contorno) - sum(pg.area(f) for f in furos)
        if abs(_area_triangulos(planta, tris) - alvo) <= 1e-9 * alvo + 1e-12:
            return [(planta, tris)]
    except ValueError:
        pass
    aneis = brutos if brutos else [contorno, *furos]
    externo = [tuple(p) for p in aneis[0]]
    if pg.area_assinada(externo) < 0:
        externo = externo[::-1]
    internos = []
    for f in aneis[1:]:
        f = [tuple(p) for p in f]
        internos.append(f[::-1] if pg.area_assinada(f) > 0 else f)
    planta, tris = trapezios([externo, *internos])
    return [(planta, tris)] if tris else []


def subtrair(pontos: np.ndarray, triangulos: np.ndarray, arestas: np.ndarray, cortadores: list
             ) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """`M − (C1 ∪ C2 ∪ …)` de uma vez; None se nenhum cortador toca `M` (nada muda). As tampas saem da seção de `M`
    original (fechada) por cada face; a parte dela dentro de outro cortador some.

    Faces coincidentes (a tampa fica a TOL = 1 µm para fora da face do seu cortador j): contra um cortador i de índice
    menor o teste é com folga de 2 µm (a tampa no mesmo plano e do mesmo lado de uma face de i some: fica a de i);
    contra um de índice maior, sem folga (05/12/2026). Assim duas faces do mesmo lado deixam uma tampa só, e duas
    faces opostas de cortadores encostados de topo (vigas em sequência que a escada atravessa, E1 da OBRA-5)
    não deixam nenhuma: a face comum fica dentro da união. Antes a folga de −2 µm deixava a tampa do menor índice ali
    e a malha saía aberta."""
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
    from estructo.prioridade import ceder     # IU.F89 (14/12/2026): noutra linha (3D), cede a vez à tela no meio da conta
    for k_tri, tri in enumerate(triangulos):
        if not k_tri % 16:
            ceder()
        p3 = [pontos[int(i)] for i in tri]
        caixa_t = (*np.min(p3, axis=0), *np.max(p3, axis=0))
        dentro = []
        for c in cortadores:
            if _toca(caixa_t, c.caixa):
                for planos in _pecas_perto(c, caixa_t):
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
            resto = _pedacos(pc.Execute2(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO),
                             brutos=True)
        except pyclipper.ClipperException:
            resto = []
        mudou = True
        for contorno, furos, brutos in resto:
            if _fiapo(contorno, furos):
                continue
            for planta, tris in _triangular_pedaco(contorno, furos, brutos):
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
    # 11/12/2026 (item (b) da fila de fluidez): face cuja caixa não chega perto da de M não tem tampa (a seção de M
    # fica na caixa de M, a tampa é a parte dela dentro da face); antes cada uma das 5 mil faces das cubetas da laje
    # fazia a seção de M e a interseção, vazia, no Clipper
    perto_m = tuple(x - _FOLGA_FACE for x in caixa_m[:3]) + tuple(x + _FOLGA_FACE for x in caixa_m[3:])
    for j, c in enumerate(cortadores):
        for f in c.faces:
            if not _toca(perto_m, _caixa_da_face(f)):
                continue
            ceder()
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
                tampas = _pedacos(pc.Execute2(pyclipper.CT_INTERSECTION, pyclipper.PFT_EVENODD, pyclipper.PFT_EVENODD),
                                  brutos=True)
            except pyclipper.ClipperException:
                continue
            outros = []
            for i, ci in enumerate(cortadores):
                if i == j or not tampas:                        # sem tampa, `outros` não é usado
                    continue
                tol = 2 * TOL if i < j else 0.0                 # ver a nota «faces coincidentes» de `subtrair`
                for planos in _pecas_no_plano(ci, o, f.normal):
                    sec = _em_plano(planos, o, u, w, tol)
                    if len(sec) >= 3:
                        outros.append(sec)
            if outros and tampas:
                pc = pyclipper.Pyclipper()
                for contorno, furos, _brutos in tampas:
                    for anel in (contorno, *furos):
                        _somar(pc, _int(anel), pyclipper.PT_SUBJECT)
                for sec in outros:
                    _somar(pc, _int(sec), pyclipper.PT_CLIP)
                try:
                    tampas = _pedacos(pc.Execute2(pyclipper.CT_DIFFERENCE, pyclipper.PFT_EVENODD,
                                                  pyclipper.PFT_NONZERO), brutos=True)
                except pyclipper.ClipperException:
                    pass
            for contorno, furos, brutos in tampas:
                if _fiapo(contorno, furos):
                    continue
                for planta, tris in _triangular_pedaco(contorno, furos, brutos):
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
    for k_ar, (i, j) in enumerate(arestas):
        if not k_ar % 32:
            ceder()
        a, b = pontos[int(i)], pontos[int(j)]
        for s0, s1 in _fora(a, b, cortadores):
            novas_ares.append((ponto(a + (b - a) * s0), ponto(a + (b - a) * s1)))
    return (np.asarray(novos_pts, dtype=np.float64).reshape(-1, 3),
            np.asarray(novos_tris, dtype=np.int64).reshape(-1, 3),
            np.asarray(novas_ares, dtype=np.int64).reshape(-1, 2))


def _fora(a: np.ndarray, b: np.ndarray, cortadores: list) -> list[tuple[float, float]]:
    """Trechos [s0, s1] do segmento a → b fora dos cortadores.

    ADR-0017 (11/12/2026): o laço das peças roda no núcleo compilado quando ele existe (igual bit a bit; 10 s de tempo
    próprio ao abrir a OBRA-7). O produto escalar é escrito como fma(a2, z, fma(a1, y, a0·x)) + d: é o que o
    `a @ n` do numpy fazia no OpenBLAS com FMA (conferido em 200 mil casos, nenhuma diferença), agora sem depender da
    biblioteca nem do processador, e é a conta que o Rust repete."""
    # 11/12/2026: só as peças cuja caixa (com a tolerância) toca a do segmento; as outras não têm ponto em comum com
    # ele e não dariam trecho (ver `_pecas_perto`)
    caixa_ab = (*np.minimum(a, b), *np.maximum(a, b))
    pecas = [pl for c in cortadores for pl in _pecas_perto(c, caixa_ab)]
    if _rs is not None:
        return _rs.fora(a, b, pecas)
    return _fora_referencia(a, b, pecas)


def _fora_referencia(a, b, pecas: list) -> list[tuple[float, float]]:
    """A referência em Python de `_fora` (depois da triagem das peças)."""
    fma = math.fma
    a0, a1, a2 = float(a[0]), float(a[1]), float(a[2])
    b0, b1, b2 = float(b[0]), float(b[1]), float(b[2])
    dentro = []
    for planos in pecas:
        s0, s1 = 0.0, 1.0
        for x, y, z, d in planos:
            x, y, z, d = float(x), float(y), float(z), float(d)
            da = fma(a2, z, fma(a1, y, a0 * x)) + d
            db = fma(b2, z, fma(b1, y, b0 * x)) + d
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


def recortar_solido(p, cortadores: list, memo: dict | None = None):
    """O sólido `p` menos os cortadores (prismas ou malhas convexas), como `SolidoMalha` com o volume da malha
    recortada; o próprio `p` se nenhum cortador o toca.

    `memo` (IU.F48, 11/12/2026): os cortadores já feitos, por prisma (o mesmo objeto), para quem recorta vários
    sólidos pelos mesmos cortadores numa passada (`encontros._recortar_em_3d`: na OBRA-7, 15 lajes de cubetas
    cortam 38 lances e cada lance refazia o cortador e a chave da triangulação da laje inteira). O cortador não muda
    depois de feito (as peças e as caixas delas são guardadas nele): o recorte é o mesmo."""
    from estructo.geometria.solidos import SolidoMalha
    from estructo.modelo.muros import volume_da_malha
    malha = malha_do_solido(p)
    # PRE.14b: a fundação com cálice não é convexa; corta pelo maciço e pelos colarinhos
    r = subtrair(*malha, [_cortador_guardado(parte, memo) for q in cortadores for parte in getattr(q, "cheios", ()) or (q,)])
    if r is None:
        return p
    malha = r
    v, t, a = malha
    if len(t) == 0:
        return None
    vert = tuple(tuple(float(x) for x in q) for q in v)
    tris = tuple(tuple(int(x) for x in q) for q in t)
    # 05/12/2026: volume com a origem no centro da caixa do sólido. A malha recortada tem frestas de até 1 µm nas
    # linhas de corte (arredondamento do Clipper em µm, cada face no seu plano); pelo teorema da divergência o erro
    # de uma fresta é a área dela vezes a distância à origem: com a origem do edifício a 10 m saíam ~1e-5 m³ por lance
    # de escada, com a origem no próprio sólido fica ~1e-6.
    centro = (v.min(axis=0) + v.max(axis=0)) / 2
    volume = abs(volume_da_malha([tuple(float(x) for x in q) for q in v - centro], tris))
    return SolidoMalha(p.id, p.elemento_id, p.tipo, p.pavimento_id, p.ocorrencia, p.contorno, p.furos,
                       float(v[:, 2].min()), float(v[:, 2].max()), p.simplificado,
                       vertices=vert, triangulos=tris, arestas=tuple(tuple(int(x) for x in q) for q in a),
                       cor=getattr(p, "cor", None), opacidade=getattr(p, "opacidade", 1.0),
                       volume_exato=volume)
