"""MET.24: a barra de aço em elementos de casca: linha média da seção, malha, apoios, travamentos e cargas. Sem Qt; numpy.

Eixos globais: X ao longo da barra, Y no plano das mesas e Z no plano da alma, para cima. m, kN e kN/m².

A seção é a linha média das chapas. No perfil laminado os raios de concordância ficam de fora; no soldado e no laminado a alma vai de eixo a
eixo das mesas (D-3190). Todas as seções transversais têm os mesmos nós, `ns` por seção: o nó k da seção i é i·ns + k.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

import numpy as np

from estructo.aco import caixao_dobrado as cx
from estructo.aco import dobrados as do
from estructo.aco import perfis_dobrados as pd
from estructo.aco.barras import NaoPrevisto
from estructo.aco.parede_fina import propriedades_linha_media
from estructo.aco.secoes import SecaoAco

NO_CENTRO, SOBRE_A_ALMA, NO_MEIO_DA_MESA, NA_MESA_DE_BAIXO = PONTOS_DA_CARGA = (
    "Centro de cisalhamento", "Mesa de cima, sobre a alma", "Mesa de cima, no meio da largura", "Mesa de baixo, sob a alma")
AS_DUAS_MESAS, SO_EM_CIMA, SO_EM_BAIXO = TRAVADAS = ("As duas mesas", "Só a mesa de cima", "Só a mesa de baixo")
MAXIMO_ELEMENTOS = 4000
LADOS_DO_TUBO = 24
INCLINACAO_U = 1 / 6                                        # face interna da mesa do U laminado (perfil americano padrão)


@dataclass(frozen=True)
class Chapa:
    """Trecho reto da linha média entre dois vértices, com a espessura e o nome que aparece no resultado. `afina`: quanto a espessura cai de `i`
    até `j`, com a média em `t`."""
    i: int
    j: int
    t: float
    nome: str
    afina: float = 0.0


@dataclass(frozen=True)
class Contorno:
    """Linha média da seção: `xy` (m) dos vértices e as chapas entre eles. `almas`: pares (vértice de baixo, vértice de cima)."""
    xy: tuple[tuple[float, float], ...]
    chapas: tuple[Chapa, ...]
    almas: tuple[tuple[int, int], ...]
    meio_da_mesa: tuple[float, float]                       # onde a carga assenta na mesa de cima, no meio da largura
    fechado: bool = False


def contorno(s: SecaoAco) -> Contorno:
    if do.e_dobrada(s):
        return _dobrado(s)
    h, b, tw, tf = s.h, s.b, s.tw, s.tf
    if s.forma == "I":
        (bs, ts), (bi, ti) = s.mesas or ((b, tf), (b, tf))
        y0, y1 = ti / 2, h - ts / 2
        xy = ((0.0, y0), (0.0, y1), (-bi / 2, y0), (bi / 2, y0), (-bs / 2, y1), (bs / 2, y1))
        return Contorno(xy, (Chapa(0, 1, tw, "Alma"), Chapa(2, 0, ti, "Mesa de baixo"), Chapa(0, 3, ti, "Mesa de baixo"),
                             Chapa(4, 1, ts, "Mesa de cima"), Chapa(1, 5, ts, "Mesa de cima")), ((0, 1),), (0.0, y1))
    if s.forma == "U":
        y0, y1, x = tf / 2, h - tf / 2, b - tw / 2
        return Contorno(((0.0, y0), (0.0, y1), (x, y0), (x, y1)),
                        (Chapa(0, 1, tw, "Alma"), Chapa(0, 2, tf, "Mesa de baixo", x * INCLINACAO_U),
                         Chapa(1, 3, tf, "Mesa de cima", x * INCLINACAO_U)), ((0, 1),), (x / 2, y1))
    if s.forma == "T":
        y1 = h - tf / 2
        return Contorno(((0.0, 0.0), (0.0, y1), (-b / 2, y1), (b / 2, y1)),
                        (Chapa(0, 1, tw, "Alma"), Chapa(2, 1, tf, "Mesa de cima"), Chapa(1, 3, tf, "Mesa de cima")), ((0, 1),), (0.0, y1))
    if s.forma == "L":
        y0 = tf / 2
        return Contorno(((0.0, y0), (0.0, h), (b - tw / 2, y0)), (Chapa(0, 1, tw, "Aba vertical"), Chapa(0, 2, tf, "Aba horizontal")),
                        ((0, 1),), (0.0, h))
    if s.forma == "TR":
        r, x, y = max(s.raio - tw / 2, 0.0), (b - tw) / 2, (h - tw) / 2
        xy = [(-x, -y + r), (-x, y - r), (-x + r, y), (x - r, y), (x, y - r), (x, -y + r), (x - r, -y), (-x + r, -y)]
        nomes = ("Alma", "Canto", "Mesa de cima", "Canto", "Alma", "Canto", "Mesa de baixo", "Canto")
        return Contorno(tuple(xy), tuple(Chapa(k, (k + 1) % 8, tw, n) for k, n in enumerate(nomes)), ((0, 1), (5, 4)), (0.0, y), True)
    if s.forma == "TC":
        n, r = LADOS_DO_TUBO, (h - tw) / 2
        a = math.pi / 2 - 2 * math.pi * np.arange(n) / n
        return Contorno(tuple((r * math.cos(k), r * math.sin(k)) for k in a), tuple(Chapa(k, (k + 1) % n, tw, "Parede") for k in range(n)),
                        ((n // 2, 0),), (0.0, r), True)
    raise NaoPrevisto(f"a verificação por elementos finitos ainda não cobre a seção {s.nome or s.forma}")


def _dobrado(s) -> Contorno:
    caixao = s.forma in do.CAIXAS
    mm = [1000 * v for v in (s.h, s.b_perfil if caixao else s.b, s.tw, s.enrijecedor, s.raio - s.tw)]
    if caixao:
        if not s.solda_continua:
            raise NaoPrevisto("caixão com solda intermitente: a verificação por elementos finitos só cobre a solda contínua")
        linha = cx.linha_fechada(s.forma, *mm, por_face=2, por_dobra=1)
    else:
        linha = pd.perfil_dobrado(s.forma, *mm, por_face=2, por_dobra=1)
    xy = np.array(linha.nos) / 1000
    nos, paredes = _juntar_retos(xy, linha.paredes)
    y0, y1 = xy[:, 1].min(), xy[:, 1].max()
    chapas, almas = [], []
    for i, j, t in paredes:
        a, b = nos[i], nos[j]
        d = np.abs(b - a)
        if d.min() > 1e-9:
            nome = "Dobra"
        elif d[0] < 1e-9 and d[1] > 0.5 * (y1 - y0):
            nome = "Alma"
            almas.append((i, j) if a[1] < b[1] else (j, i))
        elif d[0] < 1e-9:
            nome = "Enrijecedor"
        else:
            nome = "Mesa de cima" if a[1] > (y0 + y1) / 2 else "Mesa de baixo"
        if s.forma == pd.CARTOLA and nome == "Mesa de baixo":
            nome = "Aba"
        chapas.append(Chapa(i, j, t / 1000, nome))
    if s.forma == pd.L:
        chapas = [Chapa(c.i, c.j, c.t, {"Alma": "Aba vertical", "Enrijecedor": "Aba vertical", "Mesa de baixo": "Aba horizontal"}.get(c.nome, c.nome))
                  for c in chapas]
        almas = [(c.i, c.j) if nos[c.i][1] < nos[c.j][1] else (c.j, c.i) for c in chapas if c.nome == "Aba vertical"]
    em_cima = [k for k in range(len(nos)) if abs(nos[k][1] - y1) < 1e-9]
    meio = (float(np.mean([nos[k][0] for k in (min(em_cima, key=lambda k: nos[k][0]), max(em_cima, key=lambda k: nos[k][0]))])), float(y1))
    return Contorno(tuple(map(tuple, nos)), tuple(chapas), tuple(almas), meio, caixao)


def _juntar_retos(xy: np.ndarray, paredes) -> tuple[list[np.ndarray], list[tuple[int, int, float]]]:
    """Tira os nós de passagem: os de duas paredes alinhadas."""
    paredes = [tuple(p) for p in paredes]
    while True:
        viz: dict[int, list[int]] = {}
        for k, (i, j, _) in enumerate(paredes):
            viz.setdefault(i, []).append(k)
            viz.setdefault(j, []).append(k)
        for no, ks in viz.items():
            if len(ks) != 2:
                continue
            (a, b, t), (c, d, _) = (paredes[k] for k in ks)
            p, q = a if b == no else b, c if d == no else d
            u, v = xy[no] - xy[p], xy[q] - xy[no]
            if abs(u[0] * v[1] - u[1] * v[0]) < 1e-9 * np.hypot(*u) * np.hypot(*v) and u @ v > 0:
                paredes = [w for k, w in enumerate(paredes) if k not in ks] + [(p, q, t)]
                break
        else:
            break
    usados = sorted({k for i, j, _ in paredes for k in (i, j)})
    novo = {k: n for n, k in enumerate(usados)}
    return [xy[k] for k in usados], [(novo[i], novo[j], t) for i, j, t in paredes]


@dataclass
class Malha:
    contorno: Contorno
    sec: np.ndarray                                         # (ns, 2): nós da seção
    x: np.ndarray                                           # posições das seções ao longo da barra
    tiras: np.ndarray                                       # (nt, 2): nós da seção de cada tira de elementos
    chapa: np.ndarray                                       # (nt,): índice da chapa de cada tira
    t: np.ndarray                                           # (nt,)
    nos: np.ndarray                                         # (n, 3)
    quads: np.ndarray                                       # (m, 4)
    tira: np.ndarray                                        # (m,)
    eixos: np.ndarray                                       # (m, 3, 3): linhas e1 (ao longo da barra), e2, e3 (normal)
    avisos: list[str] = field(default_factory=list)

    @property
    def ns(self) -> int:
        return len(self.sec)

    @property
    def espessura(self) -> np.ndarray:
        return self.t[self.tira]

    @property
    def area(self) -> float:
        return float((self.larguras * self.t).sum())

    @property
    def larguras(self) -> np.ndarray:
        return np.linalg.norm(self.sec[self.tiras[:, 1]] - self.sec[self.tiras[:, 0]], axis=1)

    def secao(self, x: float) -> int:
        return int(np.argmin(np.abs(self.x - x)))

    def nos_da_secao(self, i: int) -> np.ndarray:
        return i * self.ns + np.arange(self.ns)

    def tributaria(self) -> np.ndarray:
        """Comprimento da barra que cabe a cada seção."""
        d = np.diff(self.x)
        return (np.append(d, 0.0) + np.insert(d, 0, 0.0)) / 2


def gerar(c: Contorno, comprimento: float, marcas=(), finura: float = 8.0, maximo: int = MAXIMO_ELEMENTOS) -> Malha:
    """`finura`: elementos na maior chapa. As outras seguem o mesmo tamanho, com no mínimo dois (um nas dobras e nos cantos)."""
    xy = np.array(c.xy, float)
    L = np.array([np.linalg.norm(xy[p.j] - xy[p.i]) for p in c.chapas])
    lado = float(L.max()) / finura
    ao_longo = 1.25 * max(lado, float(np.ptp(xy, axis=0).max()) / finura)
    sec, tiras, dona, esp = [*xy], [], [], []
    for k, p in enumerate(c.chapas):
        curta = p.nome in ("Dobra", "Canto") or c.fechado and p.nome == "Parede"
        n = 1 if curta else max(2, math.ceil(L[k] / lado - 1e-6))
        ids = [p.i, *range(len(sec), len(sec) + n - 1), p.j]
        sec += [xy[p.i] + (xy[p.j] - xy[p.i]) * i / n for i in range(1, n)]
        tiras += itertools.pairwise(ids)
        dona += [k] * n
        esp += [p.t + p.afina * (0.5 - (i + 0.5) / n) for i in range(n)]
    avisos = []
    passo = ao_longo
    if comprimento / passo * len(tiras) > maximo:
        passo = comprimento * len(tiras) / maximo
        if passo > 2.5 * ao_longo:
            avisos.append("Barra muito comprida para a seção: a malha ficou alongada e a flambagem local pode sair um pouco alta.")
    cortes = sorted({0.0, float(comprimento), *(float(round(m, 9)) for m in marcas if 1e-6 < m < comprimento - 1e-6)})
    x = np.concatenate([*(np.linspace(a, b, max(2, math.ceil((b - a) / passo - 1e-6)) + 1)[:-1] for a, b in itertools.pairwise(cortes)),
                        [comprimento]])
    sec, tiras = np.array(sec), np.array(tiras)
    ns, nx, nt = len(sec), len(x), len(tiras)
    nos = np.column_stack([np.repeat(x, ns), np.tile(sec, (nx, 1))])
    i = np.repeat(np.arange(nx - 1), nt) * ns
    a, b = np.tile(tiras, (nx - 1, 1)).T
    quads = np.column_stack([i + a, i + ns + a, i + ns + b, i + b])
    tira = np.tile(np.arange(nt), nx - 1)
    e2 = np.zeros((nt, 3))
    e2[:, 1:] = sec[tiras[:, 1]] - sec[tiras[:, 0]]
    e2 /= np.linalg.norm(e2, axis=1)[:, None]
    e1 = np.tile([1.0, 0.0, 0.0], (nt, 1))
    eixos = np.stack([e1, e2, np.cross(e1, e2)], axis=1)[tira]
    return Malha(c, sec, x, tiras, np.array(dona), np.array(esp), nos, quads, tira, eixos, avisos)


# ------------------------------------------------------------------------------------------------ forças na seção
def centro_de_cisalhamento(c: Contorno) -> tuple[float, float]:
    if c.fechado:                                                                 # as fechadas daqui são duplamente simétricas
        p = np.array(c.xy)
        return tuple(((p.min(axis=0) + p.max(axis=0)) / 2).tolist())
    xy, paredes = list(c.xy), []
    for q in c.chapas:                                                            # a mesa que afina entra em degraus: puxa o centro para a alma
        n, nos = (12 if q.afina else 1), [q.i]
        a, b = np.array(c.xy[q.i]), np.array(c.xy[q.j])
        for k in range(1, n):
            xy.append(tuple((a + (b - a) * k / n).tolist()))
            nos.append(len(xy) - 1)
        nos.append(q.j)
        paredes += [(i, j, q.t + q.afina * (0.5 - (k + 0.5) / n)) for k, (i, j) in enumerate(zip(nos, nos[1:]))]
    p = propriedades_linha_media(xy, paredes)
    return p.xc, p.yc


def centroide(m: Malha) -> np.ndarray:
    a = m.larguras * m.t
    return (a[:, None] * (m.sec[m.tiras[:, 0]] + m.sec[m.tiras[:, 1]]) / 2).sum(axis=0) / a.sum()


def nas_chapas(m: Malha, ponto, fy: float, fz: float) -> np.ndarray:
    """Forças nos nós da seção (ns, 2) equivalentes a (fy, fz) em `ponto`, só tangentes às chapas: não as dobram. Entre as
    distribuições que equilibram, a de menor Σ F²/L."""
    c = m.contorno
    xy = np.array(c.xy)
    a, b = xy[[p.i for p in c.chapas]], xy[[p.j for p in c.chapas]]
    L = np.linalg.norm(b - a, axis=1)
    t = (b - a) / L[:, None]
    r = a - np.asarray(ponto)
    A = np.stack([t[:, 0], t[:, 1], (r[:, 0] * t[:, 1] - r[:, 1] * t[:, 0]) / L.max()]) * np.sqrt(L)
    alvo = np.array([fy, fz, 0.0])
    F = np.linalg.lstsq(A, alvo, rcond=1e-9)[0]
    if np.abs(A @ F - alvo).max() > 1e-6 * max(abs(fy), abs(fz)):
        raise NaoPrevisto("a carga não se equilibra no plano das chapas desta seção")
    F *= np.sqrt(L)
    saida, n = np.zeros((m.ns, 2)), np.bincount(m.chapa)
    for (i, j), k in zip(m.tiras, m.chapa):
        saida[[i, j]] += F[k] * t[k] / n[k] / 2                                   # tiras iguais dentro da chapa
    return saida


def carga_na_secao(m: Malha, onde: str, fy: float, fz: float) -> np.ndarray:
    """(ns, 2) de uma força (fy, fz) no ponto escolhido da seção."""
    if onde == NO_CENTRO:
        return nas_chapas(m, centro_de_cisalhamento(m.contorno), fy, fz)
    saida = np.zeros((m.ns, 2))
    if onde == NO_MEIO_DA_MESA:
        nos = [int(np.argmin(np.linalg.norm(m.sec - m.contorno.meio_da_mesa, axis=1)))]
    elif onde in (SOBRE_A_ALMA, NA_MESA_DE_BAIXO):
        nos = [par[onde == SOBRE_A_ALMA] for par in m.contorno.almas]
    else:
        raise ValueError(f"ponto da carga desconhecido: {onde}")
    saida[nos] += np.array([fy, fz]) / len(nos)
    return saida


def nos_travados(c: Contorno, quais: str) -> list[int]:
    if quais not in TRAVADAS:
        raise ValueError(f"travamento desconhecido: {quais}")
    baixo, cima = c.almas[0]
    return {AS_DUAS_MESAS: [baixo, cima], SO_EM_CIMA: [cima], SO_EM_BAIXO: [baixo]}[quais]
