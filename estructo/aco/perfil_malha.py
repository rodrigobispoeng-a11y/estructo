"""MET.24: a barra de aço em elementos de casca: linha média da seção, malha, apoios, travamentos e cargas. Sem Qt; numpy.

Eixos globais: X ao longo da barra, Y no plano das mesas e Z no plano da alma, para cima. m, kN e kN/m².

A seção é a linha média das chapas. No perfil laminado os raios de concordância ficam de fora; no soldado e no laminado a alma vai de eixo a
eixo das mesas (D-3190). Todas as seções transversais têm os mesmos nós, `ns` por seção: o nó k da seção i é i·ns + k.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import dobrados as do
from estructo.aco import perfis_dobrados as pd
from estructo.aco.barras import NaoPrevisto
from estructo.aco.parede_fina import propriedades_linha_media
from estructo.aco.secoes import SecaoAco
from estructo.modelo import perfis_metalicos as pf

NO_CENTRO, SOBRE_A_ALMA, NO_MEIO_DA_MESA, NA_MESA_DE_BAIXO = PONTOS_DA_CARGA = (
    "Centro de cisalhamento", "Mesa de cima, sobre a alma", "Mesa de cima, no meio da largura", "Mesa de baixo, sob a alma")
AS_DUAS_MESAS, SO_EM_CIMA, SO_EM_BAIXO = TRAVADAS = ("As duas mesas", "Só a mesa de cima", "Só a mesa de baixo")
MAXIMO_ELEMENTOS = 4000
LADOS_DO_TUBO = 24


@dataclass(frozen=True)
class Chapa:
    """Trecho reto da linha média entre dois vértices, com a espessura e o nome que aparece no resultado. `afina`: quanto a espessura cai de `i`
    até `j`, com a média em `t`. `ligacao`: junta dois perfis (chapa de ligação, solda) e só existe nos trechos ligados da malha."""
    i: int
    j: int
    t: float
    nome: str
    afina: float = 0.0
    ligacao: bool = False


@dataclass(frozen=True)
class Contorno:
    """Linha média da seção: `xy` (m) dos vértices e as chapas entre eles. `almas`: pares (vértice de baixo, vértice de cima). `assentos`: idem,
    onde a mesa assenta quando a força entra por ela: no dobrado, o fim da dobra. Nos perfis duplos, `pontes` são pares de chapas ligadas pelo
    meio (com a espessura da ligação), `lacos` os pares de vértices no mesmo lugar que a solda une, e `partes` os vértices de cada perfil."""
    xy: tuple[tuple[float, float], ...]
    chapas: tuple[Chapa, ...]
    almas: tuple[tuple[int, int], ...]
    meio_da_mesa: tuple[float, float]                       # onde a carga assenta na mesa de cima, no meio da largura
    fechado: bool = False
    assentos: tuple[tuple[int, int], ...] = ()
    pontes: tuple[tuple[int, int, float], ...] = ()
    lacos: tuple[tuple[int, int], ...] = ()
    partes: tuple[tuple[int, ...], ...] = ()

    @property
    def paredes(self) -> tuple[Chapa, ...]:
        return tuple(p for p in self.chapas if not p.ligacao)

    @property
    def maior_chapa(self) -> float:
        return max(math.dist(self.xy[p.i], self.xy[p.j]) for p in self.paredes)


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
        x = b - tw / 2
        p = pf.catalogo().get(s.nome)
        if p is not None and p.mesa:                         # BP.2a: a espessura no meio da chapa e a inclinação da UPN ou da UPE
            tf, inclinacao = pf.espessura_da_mesa(p, (b + tw / 2) / 2), pf.inclinacao_da_mesa(p)
        else:
            inclinacao = pf.INCLINACAO_DA_MESA_U
        y0, y1 = tf / 2, h - tf / 2
        return Contorno(((0.0, y0), (0.0, y1), (x, y0), (x, y1)),
                        (Chapa(0, 1, tw, "Alma"), Chapa(0, 2, tf, "Mesa de baixo", x * inclinacao),
                         Chapa(1, 3, tf, "Mesa de cima", x * inclinacao)), ((0, 1),), (x / 2, y1))
    if s.forma == "T":
        y1 = h - tf / 2
        return Contorno(((0.0, 0.0), (0.0, y1), (-b / 2, y1), (b / 2, y1)),
                        (Chapa(0, 1, tw, "Alma"), Chapa(2, 1, tf, "Mesa de cima"), Chapa(1, 3, tf, "Mesa de cima")), ((0, 1),), (0.0, y1))
    if s.forma == "L":
        y0 = tf / 2
        return Contorno(((0.0, y0), (0.0, h), (b - tw / 2, y0)), (Chapa(0, 1, tw, "Aba vertical"), Chapa(0, 2, tf, "Aba horizontal")),
                        ((0, 1),), (0.0, h))
    if s.forma == "2L":
        x, y1, ponta = (s.folga + tw) / 2, h - tf / 2, b / 2
        xy = ((-x, 0.0), (-x, y1), (-ponta, y1), (x, 0.0), (x, y1), (ponta, y1))
        return Contorno(xy, tuple(Chapa(i, j, t, n) for k in (0, 3) for i, j, t, n in ((k, k + 1, tw, "Aba vertical"), (k + 1, k + 2, tf, "Aba horizontal"))),
                        ((0, 1), (3, 4)), (0.0, y1), pontes=((0, 2, h / 2),), partes=((0, 1, 2), (3, 4, 5)))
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
    forma = pd.METADE[s.forma] if caixao else s.forma
    linha = pd.perfil_dobrado(forma, *mm, por_face=2, por_dobra=1)
    um = _um_dobrado(forma, linha)
    if not caixao:
        return um
    n, junta = len(um.xy), (mm[1] - mm[2] / 2) / 1000                               # o outro perfil é o espelho, com as pontas na junta
    xy = (*um.xy, *((2 * junta - x, y) for x, y in um.xy))
    chapas = (*um.chapas, *(replace(p, i=p.i + n, j=p.j + n) for p in um.chapas))
    almas, assentos = ((*k, *((i + n, j + n) for i, j in k)) for k in (um.almas, um.assentos))
    no_meio = [k for k, (x, _) in enumerate(um.xy) if abs(x - (junta if s.forma == pd.CAIXA_U else junta - s.tw / 2)) < 1e-9]
    pares = tuple((k, k + n) for k in (min(no_meio, key=lambda k: um.xy[k][1]), max(no_meio, key=lambda k: um.xy[k][1])))
    if s.forma == pd.CAIXA_UE:                                                      # a solda liga as costas dos enrijecedores no fim da dobra
        chapas += tuple(Chapa(i, j, s.tw, "Solda", ligacao=True) for i, j in pares)
        pares = ()
    return Contorno(xy, chapas, almas, (junta, um.meio_da_mesa[1]), True, assentos, lacos=pares, partes=(tuple(range(n)), tuple(range(n, 2 * n))))


def _um_dobrado(forma: str, linha: pd.LinhaMedia) -> Contorno:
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
        if forma == pd.CARTOLA and nome == "Mesa de baixo":
            nome = "Aba"
        chapas.append(Chapa(i, j, t / 1000, nome))
    if forma == pd.L:
        chapas = [Chapa(c.i, c.j, c.t, {"Alma": "Aba vertical", "Enrijecedor": "Aba vertical", "Mesa de baixo": "Aba horizontal"}.get(c.nome, c.nome))
                  for c in chapas]
        almas = [(c.i, c.j) if nos[c.i][1] < nos[c.j][1] else (c.j, c.i) for c in chapas if c.nome == "Aba vertical"]
    em_cima = [k for k in range(len(nos)) if abs(nos[k][1] - y1) < 1e-9]
    meio = (float(np.mean([nos[k][0] for k in (min(em_cima, key=lambda k: nos[k][0]), max(em_cima, key=lambda k: nos[k][0]))])), float(y1))

    def na_mesa(no: int) -> int:
        """O outro lado da dobra que sai de `no`."""
        return next((c.j if c.i == no else c.i for c in chapas if c.nome == "Dobra" and no in (c.i, c.j)), no)
    return Contorno(tuple(map(tuple, nos)), tuple(chapas), tuple(almas), meio, assentos=tuple((na_mesa(i), na_mesa(j)) for i, j in almas))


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
    espessura: np.ndarray                                   # (m,)
    camada: np.ndarray                                      # (m,): 1 no segundo perfil do transpasse, sobre os mesmos nós do primeiro
    ligados: tuple[tuple[float, float], ...] = ()           # trechos em que os dois perfis estão ligados
    avisos: list[str] = field(default_factory=list)

    @property
    def ns(self) -> int:
        return len(self.sec)

    @property
    def areas(self) -> np.ndarray:
        """(nt,): a área de cada tira na seção; zero nas que só ligam."""
        return self.larguras * self.t * ~self.de_ligacao

    @property
    def de_ligacao(self) -> np.ndarray:
        return np.array([p.ligacao for p in self.contorno.chapas])[self.chapa]

    @property
    def partes(self) -> np.ndarray:
        """(ns,): a que perfil pertence cada nó da seção, nos perfis duplos."""
        saida = np.zeros(self.ns, int)
        for (i, j), k in zip(self.tiras, self.chapa):
            p = self.contorno.chapas[k]
            if not p.ligacao:
                saida[[i, j]] = next(n for n, vertices in enumerate(self.contorno.partes) if p.i in vertices)
        return saida

    @property
    def area(self) -> float:
        return float(self.areas.sum())

    @property
    def larguras(self) -> np.ndarray:
        return np.linalg.norm(self.sec[self.tiras[:, 1]] - self.sec[self.tiras[:, 0]], axis=1)

    def secao(self, x: float) -> int:
        return int(np.argmin(np.abs(self.x - x)))

    def nos_da_secao(self, i: int) -> np.ndarray:
        return i * self.ns + np.arange(self.ns)

    def tributaria(self, a: float = -math.inf, b: float = math.inf) -> np.ndarray:
        """Comprimento da barra que cabe a cada seção, contado de `a` até `b`."""
        d = np.diff(np.clip(self.x, a, b))
        return (np.append(d, 0.0) + np.insert(d, 0, 0.0)) / 2


def gerar(c: Contorno, comprimento: float, marcas=(), finura: float = 8.0, maximo: int = MAXIMO_ELEMENTOS, sobra: tuple[float, float] = (0.0, 0.0),
          ligados: tuple[tuple[float, float], ...] | None = None, finos: tuple[tuple[float, float, float], ...] = ()) -> Malha:
    """`finura`: elementos na maior chapa. As outras seguem o mesmo tamanho, com no mínimo dois (um nas dobras e nos cantos). `sobra`: quanto a
    barra passa de cada ponta. `ligados`: trechos em que os perfis duplos estão ligados (None: em toda a barra). `finos`: (de, até, passo)."""
    xy = np.array(c.xy, float)
    paredes = c.paredes
    L = {p: math.dist(c.xy[p.i], c.xy[p.j]) for p in c.chapas}
    lado = max(L[p] for p in paredes) / finura
    ao_longo = 1.25 * max(lado, float(np.ptp(xy, axis=0).max()) / finura)
    sec, tiras, dona, esp, meio = [*xy], [], [], [], {}
    for k, p in enumerate(c.chapas):
        curta = p.nome in ("Dobra", "Canto") or p.ligacao or c.fechado and p.nome == "Parede"
        n = 1 if curta else max(2, math.ceil(L[p] / lado - 1e-6))
        ids = [p.i, *range(len(sec), len(sec) + n - 1), p.j]
        meio[k] = ids[(n + 1) // 2]
        sec += [xy[p.i] + (xy[p.j] - xy[p.i]) * i / n for i in range(1, n)]
        tiras += itertools.pairwise(ids)
        dona += [k] * n
        esp += [p.t + p.afina * (0.5 - (i + 0.5) / n) for i in range(n)]
    for a, b, t in c.pontes:
        ponte = Chapa(meio[a], meio[b], t, "Chapa de ligação", ligacao=True)
        c = replace(c, chapas=(*c.chapas, ponte))
        tiras.append((ponte.i, ponte.j))
        dona.append(len(c.chapas) - 1)
        esp.append(t)
    inicio, fim = -sobra[0], comprimento + sobra[1]
    ligados = ((inicio, fim),) if ligados is None else tuple(ligados)
    avisos = []
    cortes = sorted({inicio, fim, *(float(round(m, 9)) for m in (*marcas, 0.0, comprimento, *itertools.chain(*ligados), *itertools.chain(*(f[:2] for f in finos)))
                                    if inicio + 1e-6 < m < fim - 1e-6)})
    tramos = list(itertools.pairwise(cortes))

    def divisoes(passo: float) -> list[int]:
        """Em cada tramo entre cortes. O curto fica com um elemento só."""
        return [max(1 if b - a < passo else 2, math.ceil((b - a) / min([passo, *(q for i, j, q in finos if i - 1e-9 <= a and b <= j + 1e-9)]) - 1e-6))
                for a, b in tramos]
    passo = ao_longo
    n = divisoes(passo)
    if sum(n) * len(tiras) > maximo:
        fixo = sum(k for k, (a, b) in zip(n, tramos) if any(i - 1e-9 <= a and b <= j + 1e-9 for i, j, _ in finos))
        livre = fim - inicio - sum(j - i for i, j, _ in finos)
        passo = max(ao_longo, livre / max(maximo / len(tiras) - fixo, 4))
        n = divisoes(passo)
        if passo > 2.5 * ao_longo:
            avisos.append("Barra muito comprida para a seção: a malha ficou alongada e a flambagem local pode sair um pouco alta.")
    x = np.concatenate([*(np.linspace(a, b, k + 1)[:-1] for (a, b), k in zip(tramos, n)), [fim]])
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
    eixos = np.stack([e1, e2, np.cross(e1, e2)], axis=1)
    de_ligacao, centro = np.array([p.ligacao for p in c.chapas])[dona][tira], np.repeat((x[1:] + x[:-1]) / 2, nt)
    ha = ~de_ligacao | np.any([(centro > a) & (centro < b) for a, b in ligados], axis=0)
    tira, esp = tira[ha], np.array(esp)
    return Malha(c, sec, x, tiras, np.array(dona), esp, nos, quads[ha], tira, eixos[tira], esp[tira], np.zeros(len(tira), int), ligados, avisos)


def sobrepor(m: Malha, espessuras, transpasses) -> Malha:
    """Terça contínua: `espessuras` são (de, até, t) de cada vão e `transpasses`, (de, até, t do primeiro, t do segundo). No transpasse os dois
    perfis ocupam as mesmas chapas, cada um com os seus elementos, presos nó a nó."""
    x = m.nos[m.quads[:, :2], 0].mean(axis=1)
    esp, dupla, outra = m.espessura.copy(), np.zeros(len(x), bool), np.zeros(len(x))
    for a, b, t in espessuras:
        esp[(x > a) & (x < b)] = t
    for a, b, t1, t2 in transpasses:
        k = (x > a) & (x < b)
        esp[k], dupla[k], outra[k] = t1, True, t2
    return replace(m, quads=np.vstack([m.quads, m.quads[dupla]]), tira=np.append(m.tira, m.tira[dupla]), eixos=np.concatenate([m.eixos, m.eixos[dupla]]),
                   espessura=np.append(esp, outra[dupla]), camada=np.append(m.camada, np.ones(dupla.sum(), int)))


# ------------------------------------------------------------------------------------------------ forças na seção
def centro_de_cisalhamento(c: Contorno) -> tuple[float, float]:
    if c.fechado:                                                                 # as fechadas daqui são duplamente simétricas
        p = np.array(c.xy)
        return tuple(((p.min(axis=0) + p.max(axis=0)) / 2).tolist())
    if c.partes:                                                                  # dupla cantoneira: no encontro das abas, como em cada uma
        return c.meio_da_mesa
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
    a = m.areas
    return (a[:, None] * (m.sec[m.tiras[:, 0]] + m.sec[m.tiras[:, 1]]) / 2).sum(axis=0) / a.sum()


def nas_chapas(m: Malha, ponto, fy: float, fz: float) -> np.ndarray:
    """Forças nos nós da seção (ns, 2) equivalentes a (fy, fz) em `ponto`, só tangentes às chapas: não as dobram. Entre as
    distribuições que equilibram, a de menor Σ F²/L."""
    c = m.contorno
    xy = np.array(c.xy)
    a, b = xy[[p.i for p in c.paredes]], xy[[p.j for p in c.paredes]]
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
    onde = {i: k for k, i in enumerate(i for i, p in enumerate(c.chapas) if not p.ligacao)}
    for (i, j), dona in zip(m.tiras, m.chapa):
        if (k := onde.get(int(dona))) is None:
            continue
        saida[[i, j]] += F[k] * t[k] / n[dona] / 2                                   # tiras iguais dentro da chapa
    return saida


def carga_na_secao(m: Malha, onde: str, fy: float, fz: float, assentada: bool = False) -> np.ndarray:
    """(ns, 2) de uma força (fy, fz) no ponto escolhido da seção. `assentada`: entra pela mesa, e no dobrado a dobra a deixa excêntrica da alma."""
    c = m.contorno
    if onde == NO_CENTRO and not assentada:
        return nas_chapas(m, centro_de_cisalhamento(c), fy, fz)
    saida = np.zeros((m.ns, 2))
    if onde == NO_MEIO_DA_MESA:
        d = np.linalg.norm(m.sec - c.meio_da_mesa, axis=1)
        nos = np.flatnonzero(d < d.min() + 1e-9)                                  # nos perfis duplos, os dois lados da junta
    elif onde in (NO_CENTRO, SOBRE_A_ALMA, NA_MESA_DE_BAIXO):
        nos = [par[onde != NA_MESA_DE_BAIXO] for par in (c.assentos if assentada and c.assentos else c.almas)]
    else:
        raise ValueError(f"ponto da carga desconhecido: {onde}")
    saida[nos] += np.array([fy, fz]) / len(nos)
    return saida


def nos_travados(c: Contorno, quais: str) -> list[int]:
    if quais not in TRAVADAS:
        raise ValueError(f"travamento desconhecido: {quais}")
    almas = c.almas if c.partes else c.almas[:1]
    return [no for baixo, cima in almas for no in {AS_DUAS_MESAS: (baixo, cima), SO_EM_CIMA: (cima,), SO_EM_BAIXO: (baixo,)}[quais]]
