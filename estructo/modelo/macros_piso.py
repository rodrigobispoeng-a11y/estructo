"""Macro do piso de grade ou de chapa xadrez sobre as vigas (AS.6, D-3660 a D-3663): painel dividido em peças, aberturas, fixação e peso.
Sem Qt.

O painel é o retângulo marcado na planta. Ele assenta nas vigas e nas barras que têm a face de cima no mesmo nível e atravessam a direção em
que ele vence o vão, com emenda só em cima delas. Os pontos além dos quatro primeiros são as aberturas, de quatro em quatro cantos. A macro não
cria barra a não ser a nervura de cantoneira e o requadro das aberturas (`requadro_piso`): o resto é chapa, parafuso e solda. A carga chega às
vigas em `cargas.pisos_metalicos` e o vão se verifica em `aco.pisos`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras

Z = np.array([0.0, 0.0, 1.0])
NIVEL = 0.003                    # m entre as faces de cima das vigas em que o mesmo painel assenta
PERTO_DO_NIVEL = 0.60            # m entre o plano marcado e a face de cima das vigas
PARALELA = 0.02                  # seno
ASSENTO = 0.020                  # m de peça em cima da mesa para contar como apoio
FALTA = 0.15                     # m: a viga que para na face da outra ainda apoia a peça até o eixo dela
FAIXA = 0.10                     # m: a largura das faixas em que se partem as bordas inclinadas
SOBRA_MINIMA = 0.15              # m: a sobra mais estreita que isto se reparte com a peça vizinha
RETALHO = 0.05                   # m: pedaço mais estreito que isto não vira peça
RECORTE = 0.30                   # m de largura do recorte que a peça vence pendurando-se em igual largura de cada lado (D-3662)
SOBRA_DA_MESA = 0.10             # m: a tira em cima de uma viga ao longo do vão pode passar até isto da mesa dela e continuar deitada
NO_CANTO = 0.12                  # m: o pedaço até aqui que os recortes de dois montantes isolaram no canto não vira peça
CLIPE = (0.060, 0.040, 4.75)     # m, m e mm: a chapinha sobre duas barras portantes, com o parafuso no meio delas; a altura cresce com ele (`_chapinha`)
FIO = 0.004                      # m: a tira que não se corta na chapa
ENCOSTADA = 1e-9                 # m
DO_OUTRO = 0.15                  # m, da borda da abertura ao rodapé do guarda-corpo que a cerca
DA_BORDA = 0.060                 # m, do lado da peça à primeira fixação
ENTRE_FUROS = 2.7                # diâmetros do parafuso, de centro a centro (NBR 8800, 6.3.9)
CABECA_LIVRE = 0.015             # m em cima do piso, a chapinha e a cabeça do parafuso
RENTE = 0.02                     # m, da mesa à borda da abertura que o guarda-corpo ainda cerca por cima desta viga


# --- as vigas e as barras em que ele pode assentar --------------------------------------------------------------------------------
@dataclass(frozen=True)
class Viga:
    """Um trecho reto de viga ou de barra em nível, pela linha do meio da face de cima."""
    id: str
    ocorrencia: int
    a: tuple[float, float]
    b: tuple[float, float]
    topo: float
    meia: float                  # m, meia mesa
    perfil: str = ""             # vazio: concreto
    requadro: bool = False       # AS.6c: para na mesa das barras em que se liga


@dataclass(frozen=True)
class Apoio:
    """A viga no plano da peça: `s` ao longo do vão, `t` atravessado."""
    viga: Viga
    s: float
    t0: float
    t1: float

    def cobre(self, t: float) -> bool:
        return self.t0 - FALTA <= t <= self.t1 + FALTA


def vigas(edificio) -> list[Viga]:
    from estructo.geometria.solidos import solidos_da_viga
    from estructo.modelo.perfis_metalicos import catalogo
    cat, saida = catalogo(), []
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            for q in solidos_da_viga(edificio, v, pav.id):
                p = np.array(q.contorno, float)
                if len(p) == 4:
                    a, b = ((p[i] + p[j]) / 2 for i, j in ((0, 3), (1, 2)))
                    aco = v.perfil in cat
                    saida.append(Viga(v.id, q.ocorrencia, tuple(a), tuple(b), q.z1, cat[v.perfil].b / 2000 if aco else float(np.linalg.norm(p[0] - p[3])) / 2,
                                      v.perfil if aco else ""))
    for b in edificio.barras_metalicas:
        if b.funcao not in bm.FORA_DO_PORTICO and b.perfil in cat and b.comprimento > 0.05 and abs(b.inicio[2] - b.fim[2]) <= NIVEL and abs(math.sin(b.angulo)) < PARALELA:
            saida.append(Viga(b.id, 1, b.inicio[:2], b.fim[:2], (b.inicio[2] + b.fim[2]) / 2 + cat[b.perfil].h / 2000, cat[b.perfil].b / 2000, b.perfil, b.funcao == bm.REQUADRO))
    return saida


def apoios(todas, O, d, w, z: float, forma=None, outras=None) -> list[Apoio]:
    """As que passam por baixo do plano `z`, atravessadas em relação a `d`, nos eixos (O, d, w); com `forma`, só as que ela pisa. A travessa do
    requadro conta só entre as mesas em que chega, procuradas em `outras` (ou nas próprias): em cima delas a peça já está deitada."""
    from shapely.geometry import box
    saida = []
    for v in todas:
        if abs(v.topo - z) > NIVEL:
            continue
        a, b = (np.array(p) - O[:2] for p in (v.a, v.b))
        (s0, t0), (s1, t1) = ((float(p @ d[:2]), float(p @ w[:2])) for p in (a, b))
        if abs(s1 - s0) > PARALELA * math.dist(v.a, v.b):
            continue
        s, t0, t1 = (s0 + s1) / 2, min(t0, t1), max(t0, t1)
        if v.requadro:
            em = todas if outras is None else outras
            t0, t1 = t0 + _mesa_na_ponta(v, s, t0, em, O, d, w), t1 - _mesa_na_ponta(v, s, t1, em, O, d, w)
        x = Apoio(v, s, t0, t1)
        if forma is None or forma.intersection(box(x.s - v.meia, x.t0, x.s + v.meia, x.t1)).area > 1e-6:
            saida.append(x)
    return sorted(saida, key=lambda x: (x.s, x.t0, x.viga.id))


def _mesa_na_ponta(v: Viga, s: float, t: float, outras, O, d, w) -> float:
    """Meia mesa da barra ao longo do vão em que a ponta (s, t) da travessa chega; zero se não há nenhuma."""
    for x in outras:
        if x is not v and abs(x.topo - v.topo) <= NIVEL:
            (s0, t0), (s1, t1) = ((float(p @ d[:2]), float(p @ w[:2])) for p in (np.array(x.a) - O[:2], np.array(x.b) - O[:2]))
            if abs(t1 - t0) <= PARALELA * math.dist(x.a, x.b) and abs((t0 + t1) / 2 - t) < 0.02 and min(s0, s1) <= s <= max(s0, s1):
                return x.meia
    return 0.0


# --- a peça em faixas, para o vão e para a carga ----------------------------------------------------------------------------------
@dataclass
class Faixa:
    """Um pedaço reto da peça, de `a` a `b` ao longo do vão, com os apoios que pisa em ordem."""
    t0: float
    t1: float
    a: float
    b: float
    apoios: list[Apoio] = field(default_factory=list)
    pende: list[bool] = field(default_factory=lambda: [False, False])         # em cada ponta: um recorte estreito a tirou do apoio
    deitada: list[tuple[float, float]] = field(default_factory=list)          # de onde até onde ela está inteira sobre a mesa de uma viga ao longo do vão
    quase: list[tuple[float, float]] = field(default_factory=list)            # o mesmo, com até `SOBRA_DA_MESA` para fora da mesa de cada lado
    pisa: list[tuple[float, float]] = field(default_factory=list)             # das de cima, as que têm ao menos metade da largura na mesa
    recortes: list[tuple[float, float, float, float]] = field(default_factory=list)      # (s0, s1, t0, t1) dos montantes que a cortam em cima de uma viga

    @property
    def largura(self) -> float:
        return self.t1 - self.t0

    @property
    def firme(self) -> bool:
        """Assenta em dois apoios ou mais, ou inteira na mesa de uma viga ao longo do vão."""
        return len(self.apoios) > 1 or self.na_mesa

    @property
    def na_mesa(self) -> bool:
        return _dentro(self.a, self.b, self.pisa)

    @property
    def vaos(self) -> list[tuple[float, float]]:
        s = [min(max(x.s, self.a), self.b) for x in self.apoios]
        return list(zip(s, s[1:]))

    @property
    def vaos_livres(self) -> list[tuple[float, float]]:
        """Sem os que a faixa vence deitada na mesa de uma viga."""
        return [(a, b) for a, b in self.vaos if not any(s0 - 1e-4 <= a and b <= s1 + 1e-4 for s0, s1 in self.deitada)]

    @property
    def balancos(self) -> list[tuple[float, float]]:
        """[(balanço, vão ao lado)] das duas pontas, sem a que se pendura nem a que fica em cima de uma viga ao longo do vão."""
        v = self.vaos
        pontas = [(v[0][0] - self.a, v[0][1] - v[0][0]), (self.b - v[-1][1], v[-1][1] - v[-1][0])] if v else []
        return [x for x, livre in zip(pontas, self.em_balanco) if livre]

    @property
    def em_balanco(self) -> list[bool]:
        """Em cada ponta: se o que passa do último apoio fica mesmo em balanço, sem se pendurar nem se deitar em cima de uma viga ao longo do vão."""
        return [livre and not pende for livre, pende in zip(self.no_ar, self.pende)]

    @property
    def no_ar(self) -> list[bool]:
        """Em cada ponta: se o que passa do último apoio não se deita em cima de uma viga ao longo do vão."""
        v = [] if self.na_mesa else self.vaos
        if not v:
            return [False, False]
        return [not _dentro(a, b, self.pisa) for a, b in ((self.a, v[0][0]), (v[-1][1], self.b))]


def _dentro(a: float, b: float, trechos) -> bool:
    """Se de `a` a `b` está tudo nos `trechos`; duas vigas ponta com ponta são uma só."""
    ate = a
    for s0, s1 in sorted(trechos):
        if s0 - 1e-4 <= ate:
            ate = max(ate, s1)
    return any(s0 - 1e-4 <= a for s0, _s1 in trechos) and b <= ate + 1e-4


def ao_longo(todas, O, d, w, z: float) -> list[tuple[float, float, float, float]]:
    """[(s0, s1, t0, t1)]: as mesas das que correm ao longo do vão, no plano `z`."""
    saida = []
    for v in todas:
        (s0, t0), (s1, t1) = ((float(p @ d[:2]), float(p @ w[:2])) for p in (np.array(v.a) - O[:2], np.array(v.b) - O[:2]))
        if abs(v.topo - z) <= NIVEL and abs(t1 - t0) <= PARALELA * math.dist(v.a, v.b):
            saida.append((min(s0, s1), max(s0, s1), max(t0, t1) - v.meia, min(t0, t1) + v.meia))
    return saida


def _so_retas(forma) -> bool:
    """Se os lados todos são ao longo do vão ou atravessados."""
    return all(min(abs(p[0] - q[0]), abs(p[1] - q[1])) < 1e-6 for anel in (forma.exterior, *forma.interiors) for p, q in zip(anel.coords, anel.coords[1:]))


def faixas(forma, os_apoios, deitam=(), recortes=()) -> list[Faixa]:
    """`deitam`: as mesas de `ao_longo`. `recortes`: os dos montantes, que `lisa` tirou de `forma`; entram só como carga na vizinha."""
    from shapely.geometry import LineString
    x0, y0, x1, y1 = forma.bounds
    pontos = [p for anel in (forma.exterior, *forma.interiors) for p in anel.coords]
    # a viga que acaba no meio da largura só apoia o que está em cima dela
    ts = sorted({round(t, 6) for t in (*(p[1] for p in pontos), *(t for x in os_apoios for t in (x.t0, x.t1) if y0 + 1e-5 < t < y1 - 1e-5))})
    if not _so_retas(forma):
        ts = sorted({*ts, *(t0 + (t1 - t0) * k / n for t0, t1 in zip(ts, ts[1:]) for n in [math.ceil((t1 - t0) / FAIXA)] for k in range(n))})
    saida = []
    for t0, t1 in zip(ts, ts[1:]):
        if t1 - t0 < 1e-5:
            continue
        t = (t0 + t1) / 2
        corte = forma.intersection(LineString([(x0 - 1, t), (x1 + 1, t)]))
        for g in getattr(corte, "geoms", [corte]):
            if g.geom_type != "LineString" or g.length < 1e-5:
                continue
            a, b = sorted(p[0] for p in (g.coords[0], g.coords[-1]))
            pisa = [x for x in os_apoios if x.cobre(t0) and x.cobre(t1) and min(b, x.s + x.viga.meia) - max(a, x.s - x.viga.meia) >= min(ASSENTO, x.viga.meia) - 1e-6]
            juntos: list[Apoio] = []
            for x in pisa:                                   # duas vigas ponta com ponta são o mesmo apoio
                if juntos and x.s - juntos[-1].s < 0.01:
                    if not juntos[-1].t0 <= t <= juntos[-1].t1:
                        juntos[-1] = x
                else:
                    juntos.append(x)
            quase = [x for x in deitam if x[2] <= t0 + SOBRA_DA_MESA + 1e-4 and t1 <= x[3] + SOBRA_DA_MESA + 1e-4]
            saida.append(Faixa(t0, t1, a, b, juntos, deitada=[(s0, s1) for s0, s1, m0, m1 in deitam if m0 <= t0 + 1e-4 and t1 <= m1 + 1e-4],
                               quase=[x[:2] for x in quase], pisa=[x[:2] for x in quase if min(t1, x[3]) - max(t0, x[2]) >= (t1 - t0) / 2 - 1e-6]))
    for _ in range(2):                                       # a tira ao lado da que está em cima da viga fica em cima dela também
        for f in saida:
            if not f.pisa and any(min(abs(f.t0 - g.t1), abs(f.t1 - g.t0)) < 1e-5 and g.a <= f.a + 1e-4 and f.b <= g.b + 1e-4 for g in saida if g.pisa):
                f.pisa = f.quase
    if saida:
        _pendurar(saida)
    for s0, s1, t0, t1 in recortes:
        s, t = (s0 + s1) / 2, (t0 + t1) / 2
        deitada = lambda x: any(a <= x <= b and m0 <= t <= m1 for a, b, m0, m1 in deitam)
        for f in saida:                                      # a borda pode passar do eixo da viga, que é o meio do recorte
            if min(f.b, s1) - max(f.a, s0) > 1e-6 and min(f.t1, t1) - max(f.t0, t0) > 1e-6:
                # em cima da viga da borda ao longo do vão a peça continua deitada, se a viga segue de cada lado do recorte em que a faixa segue
                if not all(map(deitada, [x for x in (s0, s1) if f.a + 1e-3 < x < f.b - 1e-3] or [s])):
                    f.recortes.append((s0, s1, max(t0, y0), min(t1, y1)))
    return saida


def lisa(forma, recortes, aberturas=()) -> tuple[object, list]:
    """(a peça sem os recortes dos montantes do guarda-corpo, os cantos que eles isolaram e que também voltam a ela)."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    caixa, fora = box(*forma.bounds), unary_union(list(aberturas))
    falta = unary_union(list(recortes)).intersection(caixa).difference(fora)
    if falta.is_empty:
        return forma, []
    partes = lambda g: [x for x in getattr(g, "geoms", [g]) if x.geom_type == "Polygon" and not x.is_empty]
    fino = lambda g: g.buffer(-1e-5, join_style=2).buffer(1e-5, join_style=2)               # sem os fios que o arredondamento deixa
    inteira = unary_union([forma, falta])
    resto, perto = fino(caixa.difference(inteira).difference(fora)), falta.buffer(2e-5)
    cantos = [g for g in partes(resto) if _no_canto(g) and g.intersects(perto)]
    inteira = max(partes(unary_union([inteira, *cantos]).buffer(2e-5, join_style=2).buffer(-2e-5, join_style=2)), key=lambda g: g.area)
    if inteira.area < forma.area - 1e-6:
        return forma, []
    return inteira.simplify(2e-5), [g for g in cantos if g.area > 1e-6]


def _no_canto(g) -> bool:
    x0, y0, x1, y1 = g.bounds
    return max(x1 - x0, y1 - y0) <= NO_CANTO


def deitada_em(fs: list[Faixa], todas, O, d, w, z: float) -> list[tuple[Viga, float, float]]:
    """[(viga ao longo do vão, de, até)]: em cima de quem está a peça sem dois apoios; vazio quando ela está solta."""
    if fator_do_recorte(fs)[0] == math.inf:
        return []
    a, b, meio = min(f.a for f in fs), max(f.b for f in fs), (min(f.t0 for f in fs) + max(f.t1 for f in fs)) / 2
    ali = [(abs(_ao_eixo(v, O, w) - meio), v.id, v, max(a, s0), min(b, s1)) for v in todas for s0, s1, m0, m1 in ao_longo([v], O, d, w, z)
           if min(b, s1) - max(a, s0) > 1e-4 and m0 - SOBRA_DA_MESA <= meio <= m1 + SOBRA_DA_MESA]
    perto = min(x[0] for x in ali) if ali else 0.0
    return [x[2:] for x in sorted(ali, key=lambda x: (x[3], x[1])) if x[0] <= perto + 0.01]


def _ao_eixo(v: Viga, O, w) -> float:
    return float((np.array(v.a) - O[:2]) @ w[:2])


def dos_montantes(edificio, z0: float, z1: float) -> list:
    """Em planta, o que as peças dos guarda-corpos ocupam no piso que vai de `z0` a `z1`."""
    from estructo.modelo.guarda_corpo_no_piso import pecas_do_edificio
    meus = pecas_do_edificio(edificio)
    return [q for i, q in _obstaculos(edificio, set(), z0, z1) if i in meus] if meus else []


def em_volta(forma, local, folga: float, aberturas):
    """O recorte, nos eixos do piso, que a peça de guarda-corpo `forma` pede."""
    from shapely.geometry import Polygon

    from estructo.modelo.guarda_corpo_no_piso import abrir_ate_a_abertura
    return abrir_ate_a_abertura(Polygon([local(p) for p in forma.exterior.coords]).buffer(folga, join_style=2), aberturas, RETALHO)


def _mesa(f: Faixa, lado: int) -> float:
    """Até onde vai, para fora do vão, a mesa do último apoio da faixa: a ponta em cima dela não perdeu o apoio."""
    x = f.apoios[-lado]
    return x.s + x.viga.meia * (2 * lado - 1)


def _pendurar(fs: list[Faixa]) -> None:
    """Marca as pontas em que um recorte de até `RECORTE` de largura tirou a faixa do apoio: ali ela se pendura nas vizinhas da mesma peça, pelas
    barras de ligação ou pela própria chapa (D-3662). No recorte mais largo a faixa vai em balanço, se tiver com quê."""
    inicio, fim = min(f.a for f in fs), max(f.b for f in fs)
    for lado in (0, 1):
        moles = [f for f in fs if not f.na_mesa and (not f.firme or (f.a > inicio + 1e-6 and _mesa(f, 0) > f.a + 0.001 if lado == 0 else
                                                                     f.b < fim - 1e-6 and _mesa(f, 1) < f.b - 0.001))]
        for grupo in _seguidas(moles):
            if grupo[-1].t1 - grupo[0].t0 <= RECORTE + 1e-6:
                for f in grupo:
                    f.pende[lado] = True


def _seguidas(fs: list[Faixa]) -> list[list[Faixa]]:
    """As faixas encostadas umas nas outras, de lado."""
    grupos: list[list[Faixa]] = []
    for f in sorted(fs, key=lambda f: (f.t0, f.a)):
        g = next((g for g in grupos if abs(g[-1].t1 - f.t0) < 1e-5 and min(g[-1].b, f.b) > max(g[-1].a, f.a)), None)
        if g is None:
            grupos.append([f])
        else:
            g.append(f)
    return grupos


def _onde_recebe(f: Faixa, lado: int, aqui: float, s0: float, s1: float) -> tuple[float, float, float] | None:
    """(de, até, x = a/L) do vão em que a faixa `f` recebe a reação que o recorte de `s0` a `s1` tirou do apoio `aqui`: junto dele, se ela assenta na
    mesma viga, ou no meio do vão dela. None: não ajuda."""
    em = [x.s for x in f.apoios]
    if any(abs(x - aqui) < 1e-6 for x in em):
        depois = [x for x in em if (x > aqui + 1e-6 if lado == 0 else x < aqui - 1e-6)]
        if not depois:                                                     # só tem este apoio: vai direto a ele
            return min(aqui, f.a if lado else f.b), max(aqui, f.a if lado else f.b) + 1e-9, 0.0
        outro = min(depois) if lado == 0 else max(depois)
        return min(aqui, outro), max(aqui, outro), max(0.0, s1 - aqui if lado == 0 else aqui - s0) / abs(outro - aqui)
    s = (s0 + s1) / 2
    vao = next(((a, b) for a, b in f.vaos if a <= s <= b), None)
    return None if vao is None else (*vao, min(s - vao[0], vao[1] - s) / (vao[1] - vao[0]))


def _atravessada_na_viga(fs: list[Faixa]) -> bool:
    """Se a peça curta está inteira em cima de uma viga que a cruza, com até `SOBRA_DA_MESA` para fora da mesa e o meio dela dentro."""
    if any(len(f.apoios) != 1 or f.apoios[0].viga is not fs[0].apoios[0].viga for f in fs):
        return False
    x, a, b = fs[0].apoios[0], min(f.a for f in fs), max(f.b for f in fs)
    return a >= x.s - x.viga.meia - SOBRA_DA_MESA and b <= x.s + x.viga.meia + SOBRA_DA_MESA and abs((a + b) / 2 - x.s) <= x.viga.meia + 0.001


def _pela_ponta(r: float, x: float) -> float:
    """Quanto cresce o vão que recebe, a x = a/L do apoio, a reação q·w·L/2 da faixa cortada, com r = w/B. O momento somado é q·B·L²/8 vezes
    4ξ(1 − ξ) + 4r·x(1 − ξ), com ξ ≥ x: o máximo passa de 1 em 2k + 2k², com k = r·x, ou está no próprio ponto. A flecha cresce de 2,4k."""
    k = r * x
    return min(max(r, 0.0), max(2.4 * k, 2 * k + 2 * k * k if (1 - k) / 2 >= x else 4 * (1 - x) * (x + k) - 1))


def fator_do_recorte(fs: list[Faixa], so_o_vao: tuple[float, float] | None = None, na_ponta: bool = False) -> tuple[float, float]:
    """(quanto a carga cresce na faixa vizinha do recorte, a maior borda seguida sem apoio em m). A carga da faixa pendurada vai para até 30 cm de
    cada lado dela que assentem; infinito quando não há nenhum. O recorte do montante tira a peça de uma viga só: à vizinha passa a
    reação daquela ponta (D-3744). `so_o_vao`: o fator só desse vão, com a carga dele. `na_ponta`: quanto crescem o cortante
    e o momento junto do apoio, em que a reação conta inteira."""
    fator, borda = 1.0, max((g[-1].t1 - g[0].t0 for g in _seguidas([f for f in fs if not f.firme])), default=0.0)
    if not any(len(f.apoios) > 1 for f in fs):                             # solta, a não ser que esteja inteira em cima de uma viga
        ao_longo_da_viga = any(f.na_mesa for f in fs) and all(_dentro(f.a, f.b, f.quase) for f in fs)
        return 1.0 if ao_longo_da_viga or _atravessada_na_viga(fs) else math.inf, borda
    dos_montantes: list[tuple] = []                                        # como `a_mais`, das duas pontas
    for lado, (s0, s1, t0, t1) in ((lado, x) for lado in (0, 1) for x in sorted({r for f in fs for r in f.recortes})):
        s, ajudam = (s0 + s1) / 2, []
        # os apoios das faixas que ele corta: sem dois, é a borda sem apoio, que já sai no aviso
        em = sorted({x.s for f in fs if len(f.apoios) > 1 and f.a <= s1 and f.b >= s0 and min(f.t1, t1) - max(f.t0, t0) > 1e-6 for x in f.apoios})
        aqui = max((x for x in em if x <= s + 0.10), default=None) if lado == 0 else min((x for x in em if x >= s - 0.10), default=None)
        depois = [x for x in em if aqui is not None and (x > aqui + 1e-6 if lado == 0 else x < aqui - 1e-6)]
        if not depois:
            continue
        perdeu = abs((min(depois) if lado == 0 else max(depois)) - aqui)    # o vão que perdeu esta ponta
        for de, para in ((t0 - RECORTE, t0), (t1, t1 + RECORTE)):          # a faixa cortada continua no resto da largura
            for k, f in enumerate(fs):
                m, n = max(f.t0, de), min(f.t1, para)
                if n - m > 1e-6 and (onde := _onde_recebe(f, lado, aqui, s0, s1)) is not None:
                    ajudam.append((k, m, n, *onde))
        if not ajudam:
            return math.inf, borda
        quanto = (t1 - t0) / sum(x[2] - x[1] for x in ajudam)
        for k, m, n, a, b, x in ajudam:
            r = quanto * perdeu / (b - a) if x > 0.0 else 0.0               # a força que cai no apoio vai direto a ele
            dos_montantes.append((k, m, n, r if na_ponta else _pela_ponta(r, x), a, b))
    maior = max((b - a for f in fs for a, b in f.vaos_livres), default=0.0)
    for lado in (0, 1):
        # (faixa que ajuda, de, até, quanto a mais, de onde até onde no vão)
        a_mais = [x for x in dos_montantes if not fs[x[0]].pende[lado] and (so_o_vao is None or min(x[5], so_o_vao[1]) - max(x[4], so_o_vao[0]) > 1e-4)]
        for g in _seguidas([f for f in fs if f.pende[lado]]):
            t0, t1, a, b = g[0].t0, g[-1].t1, min(f.a for f in g), max(f.b for f in g)
            ajudam = [(k, max(f.t0, de), min(f.t1, para)) for de, para in ((t0 - RECORTE, t0), (t1, t1 + RECORTE)) for k, f in enumerate(fs)
                      if f.firme and not f.pende[lado] and min(f.b, b) > max(f.a, a) and min(f.t1, para) - max(f.t0, de) > 1e-6]
            if not ajudam:
                return math.inf, borda
            a_mais += [(k, m, n, (t1 - t0) / sum(y - x for _k, x, y in ajudam), -math.inf, math.inf) for k, m, n in ajudam]
        # o máximo está logo depois do começo de algum trecho, na largura e no vão
        for k, m, s in {(x[0], x[1], y[4]) for x in a_mais for y in a_mais if x[0] == y[0]}:
            ali = [x for x in a_mais if x[0] == k and x[1] <= m + 1e-9 and x[2] > m + 1e-6 and x[4] <= s + 1e-6 and x[5] > s + 1e-6]
            # o fator vale para a peça toda: num vão curto ele conta na proporção do maior dela, a do cortante (o momento vai com o quadrado)
            vao = math.inf if so_o_vao else max((x[5] - x[4] for x in ali if x[5] < math.inf), default=math.inf)
            fator = max(fator, (1.0 + sum(x[3] for x in ali)) * (vao / maior if vao < maior else 1.0))
    return fator, borda


# --- o painel -----------------------------------------------------------------------------------------------------------------------
@dataclass
class Peca:
    chave: str
    forma: object                # shapely, em (s, t)
    faixas: list[Faixa]
    lisa: object = None          # a mesma sem os recortes dos montantes (AS.6d): é dela que saem as faixas
    recortes: list = field(default_factory=list)


@dataclass
class Piso:
    O: np.ndarray                # o canto, na face de cima das vigas
    d: np.ndarray                # ao longo do vão da peça
    w: np.ndarray
    S: float
    T: float
    t: float                     # m, a altura da grade ou da chapa
    aberturas: list = field(default_factory=list)
    circulos: list = field(default_factory=list)              # AS.6e: de cada abertura, (centro em (s, t), raio), ou None
    apoios: list[Apoio] = field(default_factory=list)
    pecas: list[Peca] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    requadro: list = field(default_factory=list)              # AS.6c: `requadro_piso.BarraDoRequadro`
    todas: list = field(default_factory=list)                 # as vigas e barras do edifício, sem as desta macro

    def ponto(self, s: float, t: float, z: float = 0.0) -> np.ndarray:
        return self.O + s * self.d + t * self.w + z * Z

    def local(self, p) -> tuple[float, float]:
        q = np.array(p[:2], float) - self.O[:2]
        return float(q @ self.d[:2]), float(q @ self.w[:2])


def espessura(v: dict) -> float:
    """mm."""
    return ps.altura_da_grade(v["grade"]) if v["piso"] == cj.DE_GRADE else float(v["chapa"].split(" ")[0].replace(",", "."))


def _retangulo(c) -> tuple[np.ndarray, np.ndarray, float, float]:
    """(canto, primeiro lado unitário, comprimento dos dois lados)."""
    if len(c.pontos) < 4 or len(c.pontos) != 4 + sum(cj.quantos_por_abertura(c)):
        raise ConjuntoInvalido("faltam pontos")
    p = np.array(c.pontos[:4], float)
    if np.ptp(p[:, 2]) > 0.01:
        raise ConjuntoInvalido("marque os dois cantos do piso numa planta")
    a, b = p[1] - p[0], p[3] - p[0]
    A, B = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    if min(A, B) < 0.20:
        raise ConjuntoInvalido("o piso tem de ter 20 cm ou mais de cada lado")
    return p[0], a / A, A, B


def _eixos(c, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """O canto e o eixo atravessado para `d`, com a normal para cima; o canto é o de menor s e t."""
    w, p = np.cross(Z, d), np.array(c.pontos[:4], float)
    s, t = (p[:, :2] @ d[:2]).min(), (p[:, :2] @ w[:2]).min()
    return s * d + t * w, w


def _nivel(todas, O, u, A: float, B: float, z: float) -> float:
    """A face de cima em que o painel assenta: a que tem mais metros de viga dentro dele, perto do plano marcado."""
    from shapely.geometry import LineString, box
    n, dentro = np.cross(Z, u), box(-0.02, -0.02, A + 0.02, B + 0.02)
    soma: dict[float, float] = {}
    for v in todas:
        if abs(v.topo - z) <= PERTO_DO_NIVEL:
            pts = [(float((np.array(p) - O[:2]) @ u[:2]), float((np.array(p) - O[:2]) @ n[:2])) for p in (v.a, v.b)]
            metros = LineString(pts).intersection(dentro).length
            if metros > 0.05:
                nivel = next((k for k in soma if abs(k - v.topo) <= NIVEL), v.topo)
                soma[nivel] = soma.get(nivel, 0.0) + metros
    if not soma:
        raise ConjuntoInvalido("nenhuma viga em nível embaixo do piso: marque dois cantos sobre as vigas em que ele se apoia")
    return max(soma, key=lambda k: (round(soma[k], 3), k))


def _maior_vao(os_apoios: list[Apoio], S: float, T: float) -> float:
    """m entre as linhas de apoio que atravessam a maior parte do painel; o balanço da ponta conta em dobro. Infinito sem duas linhas."""
    linhas: dict[float, float] = {}
    for x in os_apoios:
        k = next((k for k in linhas if abs(k - x.s) < 0.01), x.s)
        linhas[k] = linhas.get(k, 0.0) + max(0.0, min(x.t1, T) - max(x.t0, 0.0))
    s = sorted(k for k, m in linhas.items() if m >= 0.5 * T - FALTA and -0.10 <= k <= S + 0.10)
    return max(2 * max(0.0, s[0]), 2 * max(0.0, S - s[-1]), *(b - a for a, b in zip(s, s[1:]))) if len(s) > 1 else math.inf


def _partir(total: float, maior: float, folga: float, iguais: bool) -> list[tuple[float, float]]:
    """As tiras na largura do painel."""
    n = max(1, math.ceil((total + folga) / (maior + folga) - 1e-6))
    if iguais or n == 1:
        larguras = [(total - (n - 1) * folga) / n] * n
    else:
        larguras = [maior] * (n - 1)
        resta = total - (n - 1) * (maior + folga)
        if resta < SOBRA_MINIMA:
            larguras[-1] = resta = (maior + resta) / 2
        larguras.append(resta)
    saida, t = [], 0.0
    for x in larguras:
        saida.append((t, t + x))
        t += x + folga
    return saida


def _emendas(os_apoios, S: float, faixa: tuple[float, float], maior: float) -> list[float]:
    """Onde a tira se emenda: a viga mais longe que a peça de até `maior` alcança, sempre atravessando a tira toda (D-3747)."""
    ss = sorted({round(x.s, 4) for x in os_apoios if x.cobre(faixa[0]) and x.cobre(faixa[1]) and 0.05 < x.s < S - 0.05})
    saida, de = [], 0.0
    while S - de > maior + 1e-6:
        ate = [s for s in ss if de + 0.05 < s <= de + maior + 1e-6]
        if not ate:
            raise ConjuntoInvalido(f"a peça de até {maior:.2f} m não alcança viga em que se emendar: aumente o comprimento ou ponha uma viga".replace(".", ","))
        de = ate[-1]
        saida.append(de)
    if not saida:
        return saida
    # emendada na última viga, a peça da ponta só teria esse apoio: ela recua para a viga anterior e passa por cima da última, em balanço
    pisadas = [x.s for x in os_apoios if x.cobre(faixa[0]) and x.cobre(faixa[1]) and min(S, x.s + x.viga.meia) - max(0.0, x.s - x.viga.meia) >= min(ASSENTO, x.viga.meia) - 1e-6]
    if not any(s > saida[-1] + 0.05 for s in pisadas):
        # a peça de trás também fica com dois apoios
        antes = [s for s in ss if S - maior - 1e-6 <= s < saida[-1] - 0.05 and any(q < s - 0.05 for q in pisadas)]
        saida[-1] = antes[-1] if antes else saida[-1]
    return saida


def _obstaculos(edificio, minhas: set, z0: float, z1: float) -> list[tuple[str, object]]:
    """[(id, contorno em planta)] dos pilares, das vigas mais altas, das barras e das chapas que atravessam a espessura do piso."""
    from shapely import multipoints
    from shapely.geometry import Polygon

    from estructo.geometria.pecas_de_aco import prismas
    from estructo.geometria.solidos import PilarDeAco, solidos_da_viga, solidos_do_pilar
    from estructo.modelo.perfis_metalicos import catalogo
    pisos = {i for x in edificio.conjuntos_metalicos if x.tipo == cj.PISO for i in x.criadas.values()} | minhas
    saida = []
    for p in edificio.pilares:
        for q in solidos_do_pilar(edificio, p):
            if q.z0 < z1 - 0.001 and q.z1 > z0 + 0.010 and len(q.contorno) > 2:
                forma = Polygon(q.contorno)
                saida.append((p.id, forma.minimum_rotated_rectangle if isinstance(q, PilarDeAco) else forma))
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            saida += [(v.id, Polygon(q.contorno)) for q in solidos_da_viga(edificio, v, pav.id) if q.z0 < z1 - 0.001 and q.z1 > z0 + 0.010 and len(q.contorno) > 2]
    cat = catalogo()
    meia = lambda b: cat[b.perfil].h / 2000 if b.perfil in cat else 0.0
    ids = {b.id: b for b in edificio.barras_metalicas if b.id not in minhas and max(b.inicio[2], b.fim[2]) + meia(b) > z0 + 0.010 and min(b.inicio[2], b.fim[2]) - meia(b) < z1 - 0.001}
    chapas = {c.id: c for c in edificio.chapas_metalicas if c.id not in pisos and max(c.ponto(x, y)[2] for x, y in c.contorno) > z0 - 0.05}
    for q in prismas(edificio, {*ids, *chapas}) if ids or chapas else ():
        faces = q.faces
        dentro = _das_arestas(np.vstack(faces), np.vstack([np.roll(f, -1, 0) for f in faces]), z0 + 0.002, z1 - 0.002)
        if len(dentro) > 2:
            forma = multipoints(dentro[:, :2]).minimum_rotated_rectangle
            if forma.geom_type == "Polygon":
                saida.append((q.id, forma))
    return saida


def _na_espessura(a, b, z0: float, z1: float) -> list:
    """O pedaço da aresta entre as duas cotas."""
    dz = float(b[2] - a[2])
    if abs(dz) < 1e-9:
        return [a, b] if z0 <= a[2] <= z1 else []
    k0, k1 = sorted(((z0 - a[2]) / dz, (z1 - a[2]) / dz))
    k0, k1 = max(k0, 0.0), min(k1, 1.0)
    return [a + k0 * (b - a), a + k1 * (b - a)] if k1 >= k0 else []


def _das_arestas(a, b, z0: float, z1: float) -> np.ndarray:
    """`_na_espessura` de muitas arestas de uma vez: os pontos (n, 3), na ordem delas."""
    dz = b[:, 2] - a[:, 2]
    reta = abs(dz) < 1e-9
    with np.errstate(divide="ignore", invalid="ignore"):
        k = np.sort(np.stack([(z0 - a[:, 2]) / dz, (z1 - a[:, 2]) / dz]), 0)
    k0, k1 = np.where(reta, 0.0, np.maximum(k[0], 0.0)), np.where(reta, 1.0, np.minimum(k[1], 1.0))
    passa = np.where(reta, (z0 <= a[:, 2]) & (a[:, 2] <= z1), k1 >= k0)
    return np.stack([a + k0[:, None] * (b - a), a + k1[:, None] * (b - a)], 1)[passa].reshape(-1, 3)


def resolver(c, v: dict, edificio) -> Piso:
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union

    from estructo.modelo import guarda_corpo_no_piso as gcp
    if edificio is None:
        raise ConjuntoInvalido("o piso precisa das vigas do edifício")
    canto, u, A, B = _retangulo(c)
    todas = [x for x in vigas(edificio) if x.id not in set(c.barras.values())]
    z = _nivel(todas, _eixos(c, u)[0], u, A, B, float(canto[2]))
    outro = np.cross(Z, u)
    escolhas = []
    for nome, d, S, T in ((cj.NA_HORIZONTAL, u, A, B), (cj.NA_VERTICAL, outro, B, A)):
        O, w = _eixos(c, d)
        O = np.array([O[0], O[1], z])
        ap = apoios(todas, O, d, w, z, box(0.0, 0.0, S, T))
        escolhas.append((nome, O, d, w, S, T, ap, _maior_vao(ap, S, T)))
    if v["direcao"] == cj.AUTOMATICO:
        _nome, O, d, w, S, T, ap, vao = min(escolhas, key=lambda x: round(x[-1], 3))
    else:
        _nome, O, d, w, S, T, ap, vao = next(x for x in escolhas if x[0] == v["direcao"])
    if vao == math.inf:
        raise ConjuntoInvalido("o piso precisa de duas vigas que o atravessem no mesmo nível" + ("" if v["direcao"] == cj.AUTOMATICO else " nesta direção"))
    s = Piso(O, d, w, S, T, espessura(v) / 1000.0, apoios=ap, todas=todas)
    folga = v["folga"] / 1000.0
    for contorno, circulo in cj.aberturas(c):
        q = Polygon([s.local(p) for p in contorno])
        if q.convex_hull.area <= 1e-6:
            continue
        if not q.is_valid:
            raise ConjuntoInvalido("o contorno da abertura se cruza")
        s.aberturas.append(q)
        s.circulos.append((s.local(circulo[0]), circulo[1]) if circulo else None)
    tiras = _partir(T, v["largura"], folga, v["divisao"] == cj.PECAS_IGUAIS)
    emendas = [_emendas(ap, S, tira, v["comprimento"]) for tira in tiras]
    ao_longo_da_junta = [(a[1], b[0], 0.0, S) for a, b in zip(tiras, tiras[1:])]
    atravessadas = [(x - folga / 2, x + folga / 2, *tira) for tira, xs in zip(tiras, emendas) for x in xs]
    for k, circulo in enumerate(s.circulos):
        if circulo is None:
            s.aberturas[k], passou = ate_a_junta(s.aberturas[k], atravessadas, ao_longo_da_junta)
            if passou > folga + 1e-3:
                s.avisos.append(f"a borda da abertura {k + 1} foi até a junta das peças, {1000 * passou:.0f} mm além do marcado: a tira que sobraria entre as duas é estreita demais.")
    # a abertura encostada na borda do piso ou na junta: sem a folga, o arredondamento deixaria um fio de largura zero entre as duas
    furos, montantes = [q.buffer(ENCOSTADA, join_style=2) for q in s.aberturas], []
    minhas = {*c.criadas.values(), *c.barras.values()}      # o requadro de antes: no piso que desce ele ainda está na altura das peças (AS.6j)
    dos_guarda_corpos = gcp.pecas_do_edificio(edificio)
    for ident, forma in _obstaculos(edificio, minhas, z, z + s.t):
        q = em_volta(forma, s.local, v["folga_pilar"] / 1000.0, s.aberturas if ident in dos_guarda_corpos else ())
        if q.intersects(box(0.0, 0.0, S, T)):
            (montantes if ident in dos_guarda_corpos else furos).append(q)
    deitam = ao_longo(todas, O, d, w, z)

    def dividir(postes) -> tuple[list[Peca], int]:
        fora, pecas, retalhos = unary_union(furos) if furos else None, [], 0
        todos = unary_union(postes).buffer(ENCOSTADA, join_style=2) if postes else None
        for i, (tira, cortes) in enumerate(zip(tiras, emendas), 1):
            limites, n = [0.0, *cortes, S], 0
            for a, b in zip(limites, limites[1:]):
                forma = box(a + (folga / 2 if a > 0 else 0.0), tira[0], b - (folga / 2 if b < S else 0.0), tira[1])
                inteiras = [q for g in _sem_miolo(forma.difference(fora) if fora is not None else forma, folga) for q in _sem_fio(g)]
                for g in _sem_postes(inteiras, todos, folga) if postes else inteiras:
                    x0, y0, x1, y1 = g.bounds
                    if _no_canto(g) and any(q.distance(g) < 1e-6 for q in postes):
                        continue
                    if min(x1 - x0, y1 - y0) < RETALHO or g.buffer(-RETALHO / 2).is_empty:
                        retalhos += 1
                        continue
                    n += 1
                    pecas.append(peca(f"PL{i}.{n}", g, postes, furos, ap, deitam))
        return pecas, retalhos
    s.pecas, retalhos = dividir(montantes)
    if not s.pecas:
        raise ConjuntoInvalido("as aberturas tomam o piso inteiro")
    from estructo.modelo import requadro_piso
    requadro_piso.por(s, v, todas, dividir([])[0] if montantes and s.aberturas else s.pecas, lambda altura: requadro_piso.no_caminho(s, edificio, set(c.barras.values()), altura))
    _avisar(s, edificio, z, retalhos)
    return s


def ate_a_junta(q, em_s, em_t) -> tuple[object, float]:
    """AS.6j (D-4433): (a abertura `q` com os lados retos que caem na junta das peças, ou a menos de `RETALHO` antes dela, levados até a peça do outro lado dela,
    quantos m o lado que mais andou andou). As juntas: [(de, até, começo, fim)], as de `em_s` atravessadas ao vão e as de `em_t` ao longo dele."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    maior = 0.0
    for eixo, juntas in ((1, em_t), (0, em_s)):
        mais = []
        for a, b in _lados_da_abertura(q):
            onde, (de, ate) = a[eixo], sorted((a[1 - eixo], b[1 - eixo]))
            if abs(b[eixo] - onde) > 1e-6 or ate - de < 1e-6:
                continue
            adiante = (b[0] > a[0]) if eixo else (b[1] < a[1])         # a peça fica à esquerda de quem percorre o lado
            for m0, m1, n0, n1 in juntas:
                if min(ate, n1) - max(de, n0) < 1e-6:
                    continue
                if (m0 - RETALHO + 1e-6 < onde < m1 - 1e-6) if adiante else (m0 + 1e-6 < onde < m1 + RETALHO - 1e-6):
                    x0, x1 = sorted((onde, m1 if adiante else m0))
                    mais.append(box(de, x0, ate, x1) if eixo else box(x0, de, x1, ate))
                    maior = max(maior, x1 - x0)
                    break
        if mais:
            q = unary_union([q, *mais]).simplify(1e-7)
    return q, maior


def abertura_na_peca(q, forma):
    """A abertura `q`, como foi marcada, até a borda da peça pronta `forma` em que `ate_a_junta` a levou; os dois nos eixos da peça."""
    x0, y0, x1, y1 = forma.bounds
    levada, passou = ate_a_junta(q, [(x, x, y0, y1) for x in (x0, x1)], [(y, y, x0, x1) for y in (y0, y1)])
    return levada if passou and levada.intersection(forma).area < q.intersection(forma).area + 1e-6 else q


def peca(chave: str, forma, montantes, aberturas, os_apoios, deitam) -> Peca:
    from shapely.geometry import box
    caixa = box(*forma.bounds)
    cortes = sorted((q for q in (x.intersection(caixa) for x in montantes) if q.area > 1e-6), key=lambda q: -q.area)
    recortes = [q for k, q in enumerate(cortes) if not any(m.buffer(1e-6).contains(q) for m in cortes[:k])]          # o do montante dentro do da placa dele
    inteira, cantos = lisa(forma, recortes, aberturas)
    for canto in cantos:                                       # o que saiu junto com um recorte é um recorte só, mais largo
        k = next((k for k, q in enumerate(recortes) if (u := q.union(canto).envelope).area <= 1.05 * (q.area + canto.area) and q.distance(canto) < 1e-5), None)
        if k is None:
            recortes.append(canto)
        else:
            recortes[k] = u
    p = Peca(chave, forma, [], inteira, [(q.bounds[0], q.bounds[2], q.bounds[1], q.bounds[3]) for q in recortes])
    p.faixas = faixas(p.lisa, os_apoios, deitam, p.recortes)
    return p


def _sem_miolo(forma, folga: float) -> list:
    """Os pedaços, cada um com um contorno só: o que ficaria com um vazio no meio se divide em dois ao longo do vão, pelo meio do vazio."""
    from shapely.geometry import box
    saida = []
    for g in getattr(forma, "geoms", [forma]):
        if g.geom_type != "Polygon" or g.area < 1e-6:
            continue
        g = g.simplify(1e-5)
        if g.interiors:
            x0, y0, x1, y1 = g.bounds
            meio = (min(p[1] for p in g.interiors[0].coords) + max(p[1] for p in g.interiors[0].coords)) / 2
            for parte in (box(x0 - 1, y0 - 1, x1 + 1, meio - folga / 2), box(x0 - 1, meio + folga / 2, x1 + 1, y1 + 1)):
                saida += _sem_miolo(g.intersection(parte), folga)
        else:
            saida.append(g)
    return sorted(saida, key=lambda g: (round(g.bounds[0], 3), round(g.bounds[1], 3)))


def _sem_fio(g) -> list:
    """AS.6e: a peça que o círculo ou o vértice da abertura, encostado na borda, deixa presa por um fio se divide nele."""
    if _so_retas(g):
        return [g]
    miolo = g.buffer(-FIO / 2, join_style=2)
    if miolo.geom_type == "Polygon" and not miolo.is_empty:
        return [_sem_fenda(g)]
    partes = [x.buffer(FIO / 2 + 1e-7, join_style=2).intersection(g) for x in getattr(miolo, "geoms", [miolo]) if not x.is_empty]
    saida = []
    for x in partes:                                         # no ponto em que se tocam, a quina de uma não passa por cima da outra
        for y in saida:
            x = x.difference(y)
        saida.append(max(getattr(x, "geoms", [x]), key=lambda y: y.area))
    return [_sem_fenda(x.simplify(1e-5)) for x in saida]


def _sem_fenda(g):
    """A peça que dá a volta na abertura e se encontra num ponto da borda abre ali `FIO`, em vez de se tocar."""
    from shapely.geometry import Point, Polygon
    from shapely.validation import explain_validity
    for _k in range(8):
        lido = explain_validity(Polygon([(round(x, 5), round(y, 5)) for x, y in g.exterior.coords]))
        if "[" not in lido:
            break
        onde = Point(*map(float, lido.split("[")[1].rstrip("]").split()))
        g = g.difference(onde.buffer(FIO / 2, cap_style=3))
        g = max(getattr(g, "geoms", [g]), key=lambda x: x.area)
    return g


def _sem_postes(pecas, todos, folga: float) -> list:
    """As peças com os recortes dos montantes, `todos` juntos. A lingueta mais estreita que `RETALHO` que sobraria ao lado de um recorte sai com ele."""
    from shapely.ops import unary_union
    meia, saida, perto = RETALHO / 2 - 1e-4, [], None
    for p in pecas:
        if not p.intersects(todos):
            saida.append(p)
            continue
        perto = perto or todos.buffer(1e-5)
        for g in _sem_miolo(p.difference(todos), folga):
            # na borda oblíqua (AS.6e) a ponta da cunha ao lado do recorte sai até o fim; o canto em esquadro fica inteiro nos dois casos
            bico = {} if _so_retas(g) else {"mitre_limit": 1.5}
            linguas = g.difference(g.buffer(-meia, join_style=2).buffer(meia + 1e-6, join_style=2, **bico))
            linguas = [x for x in getattr(linguas, "geoms", [linguas]) if x.area > 1e-6 and x.intersects(perto)]
            resto = g.difference(unary_union([x.buffer(1e-6, join_style=2) for x in linguas])) if linguas else g
            saida += _sem_miolo(resto, folga) if not resto.is_empty and resto.area > 0.05 * g.area else [g]
    return saida


def _avisar(s: Piso, edificio, z: float, retalhos: int) -> None:
    from estructo.modelo import pavimento_tipo as pt
    from estructo.unidades import formatar_numero
    from shapely.geometry import Polygon
    sem, soltas = [], []
    for p in s.pecas:
        fator, borda = fator_do_recorte(p.faixas)
        if fator == math.inf:
            soltas.append(p.chave)
        elif borda > RECORTE:
            sem.append((borda, p.chave))
    if soltas:
        s.avisos.append(f"sem dois apoios: {', '.join(soltas)}. Ponha uma viga ou uma barra na borda.")
    if sem:
        s.avisos.append(f"borda sem apoio de até {formatar_numero(max(sem)[0], 2)} m em {', '.join(k for _b, k in sem)}. Ponha uma viga ou uma barra junto da abertura.")
    if retalhos:
        s.avisos.append(f"{retalhos} retalhos com menos de {1000 * RETALHO:.0f} mm ficaram de fora.")
    piso = Polygon([tuple(s.ponto(x, y)[:2]) for x, y in ((0, 0), (s.S, 0), (s.S, s.T), (0, s.T))])
    cobrem = []
    for inst in edificio.instancias():
        if abs(inst.cota - z) <= PERTO_DO_NIVEL:
            pav = next(p for p in edificio.pavimentos if p.id == inst.pavimento_id)
            for laje in pav.lajes:
                q = pt.ler(laje, pav.id, inst.indice).contorno
                if len(q) > 2 and Polygon(q).buffer(0).intersection(piso).area > 0.05:
                    cobrem.append(laje.nome)
    if cobrem:
        s.avisos.append(f"a laje {', '.join(dict.fromkeys(cobrem))} cobre a mesma área: as cargas das duas se somam nas vigas.")


# --- a macro -----------------------------------------------------------------------------------------------------------------------
def _chapa_da_peca(f, s: Piso, p: Peca, v: dict) -> None:
    x0, y0, _x1, _y1 = p.forma.bounds
    f.chapa(p.chave, s.ponto(x0, y0, s.t / 2), s.d, s.w, [(1000 * (x - x0), 1000 * (y - y0)) for x, y in _aberto(p.forma)], 1000 * s.t, v["aco"])


def so_as_pecas(c, edificio) -> dict:
    """Chave → a chapa de cada peça do piso como a macro a dá neste edifício, sem fixações, rodapés nem requadro; vazio se ela não se refaz nele."""
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    v, f = cj.conferir(c.tipo, c.parametros), Feito()
    try:
        s = resolver(c, v, edificio)
        for p in s.pecas:
            _chapa_da_peca(f, s, p, v)
    except (ConjuntoInvalido, LigacaoInvalida):
        return {}
    return f.chapas


def piso(c, v: dict, edificio) -> _Barras:
    from estructo.geometria.ligacoes_metalicas import Feito
    from estructo.modelo import requadro_piso
    from estructo.modelo.guarda_corpo_no_piso import rodapes
    from estructo.modelo.ligacoes_modelo import LigacaoInvalida
    s, saida = resolver(c, v, edificio), _Barras()
    do_guarda_corpo = rodapes(s, edificio) if v["rodape"] else []
    saida.feito = f = Feito()
    f.de_fora = set()
    postas = []                                              # os rodapés vistos de cima
    grade = v["piso"] == cj.DE_GRADE
    try:
        for p in s.pecas:
            _chapa_da_peca(f, s, p, v)
            f.chapas[p.chave].grade = v["grade"] if grade else ""
            f.chapas[p.chave].xadrez = not grade
            if v["rodape"]:
                _rodapes(s, v, f, p, do_guarda_corpo, postas)
        requadro = requadro_piso.criar(s, v, f, saida, edificio, c)
        fixacoes = _fixar(s, v, f, saida, edificio, {*c.criadas.values(), *c.barras.values()}, [x.buffer(v["t_rodape"] / 2000.0, cap_style=2) for x in rodapes(s, edificio)] + postas)
        nervuras = "" if grade or v["nervura"] == cj.SEM_NERVURA else _nervurar(s, v, f, saida, edificio)
    except LigacaoInvalida as erro:
        raise ConjuntoInvalido(str(erro)) from None
    saida.avisos = s.avisos
    from estructo.unidades import formatar_numero
    vaos = [b - a for p in s.pecas for q in p.faixas for a, b in q.vaos]
    n = len({(x.viga.id, x.viga.ocorrencia) for x in s.apoios})
    saida.resumo = (f"{len(s.pecas)} {'painéis' if len(s.pecas) > 1 else 'painel'}, {formatar_numero(sum(p.forma.area for p in s.pecas), 2)} m². " +
                    (f"Maior vão {formatar_numero(max(vaos), 2)} m, em {n} apoios. " if vaos else "") + requadro + nervuras + fixacoes)
    return saida


def _aberto(forma) -> list:
    pts = list(forma.exterior.coords)[:-1]
    return pts if forma.exterior.is_ccw else pts[::-1]


def _recuos(antes, a, b, t: float) -> tuple[float, float]:
    """(quanto a chapa que chega em `a` para antes do canto, quanto a que sai dele começa depois), as duas com a ponta em esquadro e do lado da
    abertura. A que chega passa e a que sai encosta nela; no canto agudo a que chega também recua, para a ponta não entrar no piso."""
    x, y, u, v = a[0] - antes[0], a[1] - antes[1], b[0] - a[0], b[1] - a[1]
    canto = math.pi + math.atan2(x * v - y * u, x * u + y * v)        # o ângulo da abertura no canto; a peça fica à esquerda da borda
    if canto < math.radians(1.0) or math.pi <= canto < 1.5 * math.pi - 1e-6:
        return 0.0, 0.0                                              # no canto que avança para dentro da abertura, a solda fecha a cunha
    if canto < math.pi / 2 - 1e-6:
        return t / math.tan(canto), t / math.tan(canto / 2)
    return 0.0, t * math.sin(canto) if canto < math.pi else max(t / math.tan(canto / 2), -3 * t)


def _lados_da_abertura(q) -> list[tuple]:
    """Os lados do contorno, sem vértice no meio de um, com o piso à esquerda de quem os percorre."""
    pts = list(q.exterior.coords)[:-1]
    pts = pts[::-1] if q.exterior.is_ccw else pts
    cantos = [p for k, p in enumerate(pts)
              if abs((p[0] - pts[k - 1][0]) * (pts[(k + 1) % len(pts)][1] - p[1]) - (p[1] - pts[k - 1][1]) * (pts[(k + 1) % len(pts)][0] - p[0])) > 1e-7]
    return list(zip(cantos, (*cantos[1:], cantos[0])))


def _junto_da_abertura(a, b, aberturas) -> tuple:
    """O lado da peça sem as pontas que o corte de um fio (`_sem_fio`) deixou passar do canto da abertura."""
    from shapely.geometry import LineString, Point
    L, lado = math.dist(a, b), LineString([a, b])
    for q in aberturas if L >= 0.03 else ():
        if q.exterior.distance(lado) > 1e-4 or max(q.exterior.distance(Point(x)) for x in (a, b)) < 1e-4:
            continue
        junto = lado.intersection(q.exterior.buffer(1e-5))
        junto = max(getattr(junto, "geoms", [junto]), key=lambda g: g.length)
        if junto.length > L - 3 * FIO and junto.length > 0.02:
            c, d = junto.coords[0], junto.coords[-1]
            return (c, d) if math.dist(a, c) < math.dist(a, d) else (d, c)
    return a, b


def _partido(a, b, aberturas) -> list[tuple]:
    """O lado reto da peça partido onde começa e onde acaba o lado de uma abertura que corre só num pedaço dele, na junta das peças (AS.6j)."""
    L = math.dist(a, b)
    if L < 1e-6:
        return [(a, b)]
    e, cortes = np.subtract(b, a) / L, {0.0, L}
    for q in aberturas:
        for p0, p1 in _lados_da_abertura(q):
            u, w = np.subtract(p0, a), np.subtract(p1, a)
            if max(abs(u[0] * e[1] - u[1] * e[0]), abs(w[0] * e[1] - w[1] * e[0])) < 1e-5:
                m, n = float(u @ e), float(w @ e)
                if n - m > 0.02 and min(n, L) - max(m, 0.0) > 0.02:
                    cortes |= {x for x in (m, n) if 3 * FIO < x < L - 3 * FIO}
    xs = sorted(cortes)
    onde = [a, *((a[0] + x * e[0], a[1] + x * e[1]) for x in xs[1:-1]), b]
    return list(zip(onde, onde[1:]))


def _tira(a, e, de: float, ate: float, t: float):
    """A chapa em pé vista de cima, do lado da abertura."""
    from shapely.geometry import Polygon
    return Polygon([(a[0] + x * e[0] + y * e[1], a[1] + x * e[1] - y * e[0]) for x, y in ((de, 0.0), (ate, 0.0), (ate, t), (de, t))])


def _livre(a, e, L: float, t: float, de: float, ate: float, abertura, postas) -> tuple[float, float]:
    """Os recuos das duas pontas aumentados até a chapa não entrar no piso nem nas outras: perto de um lado curto, o canto seguinte também alcança."""
    from shapely.ops import unary_union
    tira = _tira(a, e, de, L - ate, t)
    choca = unary_union([tira.difference(abertura.buffer(1e-5)), *(tira.intersection(x.buffer(-1e-5)) for x in postas if x.intersects(tira))])
    for g in getattr(choca, "geoms", [choca]):
        if g.area > 1e-7:
            xs = [(p[0] - a[0]) * e[0] + (p[1] - a[1]) * e[1] for p in g.exterior.coords]
            if min(xs) + max(xs) < L + de - ate:
                de = max(de, max(xs))
            else:
                ate = max(ate, L - min(xs))
    return de, ate


def _rodapes(s: Piso, v: dict, f, p: Peca, do_guarda_corpo=(), postas=None) -> None:
    """Uma chapa em pé em cada lado da peça que dá para uma abertura, da face de baixo do piso até a altura pedida acima dele; na borda circular, uma
    chapa curvada só (AS.6e). Onde corre o rodapé de um guarda-corpo (AS.6d) não entra outro."""
    from shapely.geometry import LineString, Point
    t, alto, pts = v["t_rodape"] / 1000.0, 1000 * s.t + v["rodape"], _aberto(p.forma)
    sem_circulo = [q for q, circulo in zip(s.aberturas, s.circulos) if circulo is None]
    lados = [_junto_da_abertura(m, n, s.aberturas) for a, b in zip(pts, (*pts[1:], pts[0])) for m, n in _partido(a, b, sem_circulo)]
    caixas = [q.bounds for q in s.aberturas]

    def na_abertura(a, b) -> int | None:
        meio = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        return next((k for k, (x0, y0, x1, y1) in enumerate(caixas) if x0 - 1e-4 < meio.x < x1 + 1e-4 and y0 - 1e-4 < meio.y < y1 + 1e-4
                     and all(s.aberturas[k].exterior.distance(x) < 1e-4 for x in (meio, Point(a), Point(b)))), None)

    def guardada(k: int, a, b) -> bool:
        """Se há rodapé de guarda-corpo do lado de que se chega a esta borda. O guarda-corpo corre em volta do retângulo da abertura: o lado oblíquo
        precisa dos dois lados dele."""
        x0, y0, x1, y1 = s.aberturas[k].bounds
        ds, dt = b[1] - a[1], a[0] - b[0]                            # da peça para dentro da abertura, em (s, t)
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        vistos = (meio,) if min(abs(ds), abs(dt)) < 1e-6 else (a, meio, b)
        onde = [Point(x0 if ds > 0 else x1, y) for _x, y in vistos if abs(ds) > 1e-6]
        onde += [Point(x, y0 if dt > 0 else y1) for x, _y in vistos if abs(dt) > 1e-6]
        return all(any(x.distance(p) < DO_OUTRO for x in do_guarda_corpo) for p in onde)
    marcas, feitas, postas = [na_abertura(a, b) for a, b in lados], [], [] if postas is None else postas
    if do_guarda_corpo:
        tem = [k is not None and guardada(k, a, b) for k, (a, b) in zip(marcas, lados)]
        # a borda circular tem a tira inteira ou nenhuma
        inteiras = {k for k in marcas if k is not None and s.circulos[k] and not all(x for x, m in zip(tem, marcas) if m == k)}
        marcas = [None if x and k not in inteiras else k for k, x in zip(marcas, tem)]
    retas = [k is not None and s.circulos[k] is None for k in marcas]

    def nova() -> str:
        feitas.append(f"{p.chave}R{len(feitas) + 1}")
        return feitas[-1]
    n, aneis = len(lados), {k: _lados_da_abertura(s.aberturas[k]) for k in {*marcas} - {None} if s.circulos[k] is None}
    for k, (a, b) in enumerate(lados):
        L = math.dist(a, b)
        if not retas[k]:
            if marcas[k] is not None and marcas[k - 1] != marcas[k]:
                arco = [a]
                for j in range(k, k + n):
                    if marcas[j % n] != marcas[k]:
                        break
                    arco.append(lados[j % n][1])
                if sum(map(math.dist, arco, arco[1:])) >= 0.03:
                    _rodape_curvo(s, v, f, nova(), arco, *s.circulos[marcas[k]], alto)
            continue
        if L < 0.03:
            continue
        e = np.array([(b[0] - a[0]) / L, (b[1] - a[1]) / L])
        de, ate = 0.0, 0.0
        for j, (p0, p1) in enumerate(anel := aneis[marcas[k]]):       # os cantos são os da abertura: a junta das peças pode cair em cima de um
            x0, x1, lado = float(np.subtract(a, p0) @ e), float(np.subtract(p1, b) @ e), LineString([p0, p1])
            if lado.distance(Point(a)) > 1e-4 or lado.distance(Point(b)) > 1e-4 or min(x0, x1) < -1e-4:
                continue
            piso, sai = _recuos(anel[j - 1][0], p0, p1, t)
            if guardada(marcas[k], *anel[j - 1]):
                sai = piso                                           # sem chapa ao lado, só a ponta que entraria no piso
            if L > 3 * t:
                de = max(0.0, sai - x0) if sai >= 0 else sai if x0 < 1e-4 else 0.0
            ate = max(0.0, _recuos(p0, p1, anel[(j + 1) % len(anel)][1], t)[0] - x1)
            break
        de, ate = _livre(a, e, L, t, de, ate, s.aberturas[marcas[k]], postas)
        if L - de - ate < 0.02:
            continue
        fora = (e[1] * t / 2, -e[0] * t / 2)
        postas.append(_tira(a, e, de, L - ate, t))
        comp = 1000 * (L - de - ate)
        f.chapa(nova(), s.ponto(a[0] + de * e[0] + fora[0], a[1] + de * e[1] + fora[1]), e[0] * s.d + e[1] * s.w, Z,
                [(0.0, 0.0), (comp, 0.0), (comp, alto), (0.0, alto)], v["t_rodape"], v["aco"])
    if feitas:
        f.soldar(f"S{p.chave}", p.chave, feitas, {"perna": 0.0, "lados": ps.UM_LADO})


def _rodape_curvo(s: Piso, v: dict, f, chave: str, arco, centro, raio: float, alto: float) -> None:
    """AS.6e: a tira calandrada encostada na borda circular: o contorno é o arco visto de cima e a espessura, a altura do rodapé."""
    lado = math.dist(arco[len(arco) // 2 - 1], arco[len(arco) // 2])
    dentro = 1.0 - v["t_rodape"] / 1000.0 / (raio * math.sqrt(1.0 - (lado / 2 / raio) ** 2))
    if dentro <= 0.0:
        raise ConjuntoInvalido("a abertura circular é pequena demais para o rodapé")
    x0, y0 = arco[0]
    faces = [*arco, *((centro[0] + dentro * (x - centro[0]), centro[1] + dentro * (y - centro[1])) for x, y in reversed(arco))]
    f.chapa(chave, s.ponto(x0, y0, alto / 2000.0), s.d, s.w, [(1000 * (x - x0), 1000 * (y - y0)) for x, y in faces], alto, v["aco"],
            calandrada=v["t_rodape"])


# --- as nervuras da chapa xadrez (AS.6b, D-3665) ----------------------------------------------------------------------------------------
ENTRE_NERVURAS = 0.03            # m livres entre duas, para o filete dos dois lados
DA_MESA = 0.010                  # m, da mesa da viga ou do pilar à ponta da nervura
NA_BORDA = 0.10                  # m, da borda livre da peça à primeira nervura
ESTREITA = 0.25                  # m: a tira até aqui leva uma nervura só, no meio
CURTA = 0.15                     # m: a nervura mais curta que isto não se põe
PASSOS = (0.80, 0.70, 0.60, 0.50, 0.45, 0.40, 0.35, 0.30, 0.25, 0.20)          # m, do mais leve ao mais pesado


@dataclass(frozen=True)
class NoPiso:
    """Uma nervura no plano da peça: a posição da alma e as pontas ao longo do vão."""
    t: float
    s0: float
    s1: float
    secao: object                # `aco.nervuras.Nervura`


def celulas(fs: list[Faixa]) -> list[tuple[Apoio, Apoio, float, float, float, float]]:
    """[(apoio, apoio, a, b, t0, t1)]: os vãos entre dois apoios seguidos e o pedaço da largura em que a peça os vence inteiros."""
    saida: list[list] = []
    for f in sorted(fs, key=lambda f: f.t0):
        for (a, b), x, y in zip(f.vaos, f.apoios, f.apoios[1:]):
            c = next((c for c in saida if abs(c[5] - f.t0) < 1e-5 and abs(c[2] - a) < 1e-4 and abs(c[3] - b) < 1e-4), None)
            if c is None:
                saida.append([x, y, a, b, f.t0, f.t1])
            else:                                                  # a viga pode mudar no meio da largura: manda a de mesa mais larga
                c[0], c[1], c[5] = max(c[0], x, key=lambda q: q.s + q.viga.meia), min(c[1], y, key=lambda q: q.s - q.viga.meia), f.t1
    return [tuple(c) for c in saida]


def trechos(fs: list[Faixa], nervuras: list[NoPiso], guardados: dict | None = None) -> list[tuple[object, object]]:
    """[(`aco.nervuras.Trecho`, `Nervura`)] dos vãos que têm nervura de viga a viga. `guardados`: os fatores dos vãos destas faixas, que não mudam com as
    nervuras."""
    from estructo.aco.nervuras import Trecho
    saida, recortes, guardados = [], sorted({r for f in fs for r in f.recortes}), {} if guardados is None else guardados

    def vezes(a: float, b: float, na_ponta: bool = False, recortes: bool = True) -> float:
        chave = (a, b, na_ponta, recortes)
        if chave not in guardados:
            f = fator_do_recorte(fs if recortes else [replace(f, recortes=[]) for f in fs], (a, b), na_ponta)[0]
            guardados[chave] = f if math.isfinite(f) else 1.0
        return guardados[chave]
    for de, ate, a, b, t0, t1 in celulas(fs):
        minhas = sorted((n for n in nervuras if t0 < n.t < t1 and max(n.s0 - a, b - n.s1) <= 0.25 * (b - a) and n.s0 < b and n.s1 > a), key=lambda n: n.t)
        if minhas:
            recuo = max(max(n.s0 - a, b - n.s1) for n in minhas)
            f = vezes(a, b)
            x = Trecho(round(b - a, 4), round(t0, 5), round(t1, 5), tuple(round(n.t, 5) for n in minhas), round(recuo, 5), *[round(f, 6)] * 4)
            if recortes:
                sem_chapa = _sem_chapa(recortes, a, b, *_entre_mesas(de, ate, a, b))
                sem = [{k for k, n in enumerate(minhas) for la, _s, ta, tb in sem_chapa if la == lado and _cortada(n.t, n.secao, ta, tb)} for lado in (0, 1)]
                meio, ponta = _com_as_cortadas(x, sem)
                inteira, da_abertura = vezes(a, b, na_ponta=True), vezes(a, b, recortes=False) - 1.0
                x = replace(x, meio=round(max(meio + da_abertura, f), 6), ponta=round(max(ponta + da_abertura, inteira), 6), junto=round(inteira, 6))
            saida.append((x, min((n.secao for n in minhas), key=lambda n: n.inercia)))
    return saida


def _com_as_cortadas(x, sem) -> tuple[float, float]:
    """(quanto crescem o momento e a flecha, quanto cresce o cortante) da nervura mais carregada do trecho, sobre o quinhão da maior, com a reação das que
    acabam num recorte, `sem[ponta]`, passada às vizinhas que chegam à viga: na proporção da distância às dos dois lados ou, na borda, toda à mais próxima."""
    quinhoes, chegam_a = x.quinhoes, []
    for cortadas in sem:
        a_mais = [0.0] * len(x.ts)
        chegam = [k for k in range(len(x.ts)) if k not in cortadas]
        for k in cortadas if chegam else ():
            antes, depois = max((j for j in chegam if j < k), default=None), min((j for j in chegam if j > k), default=None)
            if antes is None or depois is None:
                a_mais[depois if antes is None else antes] += quinhoes[k]
            else:
                parte = (x.ts[k] - x.ts[antes]) / (x.ts[depois] - x.ts[antes])
                a_mais[antes] += (1 - parte) * quinhoes[k]
                a_mais[depois] += parte * quinhoes[k]
        chegam_a.append(a_mais)
    ponta = max(q + max(a[k] for a in chegam_a) for k, q in enumerate(quinhoes))
    meio = max(q * (1 + sum(_pela_ponta(a[k] / q, x.recuo / x.vao) for a in chegam_a)) for k, q in enumerate(quinhoes))
    return meio / x.quinhao, ponta / x.quinhao


def _posicoes(t0: float, t1: float, passo: float, vigas_ao_longo, n) -> list[float]:
    """Onde fica a alma da nervura `n` na largura de `t0` a `t1`: a `NA_BORDA` das bordas, encostada nas vigas que correm ao longo dela e a `passo` ou
    menos. Na tira estreita entra uma só, com a caixa do perfil no meio; onde a caixa não cabe, nenhuma (D-3748)."""
    livres, de, largura = [], t0, n.largura
    for a, b in sorted(vigas_ao_longo):
        if b > t0 and a < t1:
            livres.append((de, a))
            de = max(de, b)
    livres.append((de, t1))
    saida = []
    for a, b in livres:
        if b - a < 0.06:
            continue
        x0, x1 = a + (NA_BORDA if a == t0 else largura), b - (NA_BORDA if b == t1 else largura)
        if b - a <= ESTREITA or x1 - x0 < 0.05:
            if largura <= b - a + 1e-6:
                saida.append((a + b) / 2 - (largura - n.t) / 2)
            continue
        vezes = max(1, math.ceil((x1 - x0) / passo - 1e-6))
        saida += [x0 + (x1 - x0) * k / vezes for k in range(vezes + 1)]
    return saida


def _entre_mesas(x: Apoio, y: Apoio, a: float, b: float) -> tuple[float, float]:
    """De onde até onde a nervura vai entre dois apoios quando não esbarra em nada."""
    return max(a, x.s + x.viga.meia + DA_MESA), min(b, y.s - y.viga.meia - DA_MESA)


def _sem_chapa(recortes, a: float, b: float, s0: float, s1: float) -> list[tuple[int, float, float, float]]:
    """[(ponta, até onde, t0, t1)] dos recortes que tiram a chapa entre a mesa da viga, em `a` ou em `b`, e a nervura de `s0` a `s1` (`_entre_mesas`)."""
    return [(0, m1, ta, tb) for m0, m1, ta, tb in recortes if m0 < s0 - 1e-4 and m1 > s0 - DA_MESA + 0.001 and m0 < a + 0.25 * (b - a)] + [
        (1, m0, ta, tb) for m0, m1, ta, tb in recortes if m1 > s1 + 1e-4 and m0 < s1 + DA_MESA - 0.001 and m1 > b - 0.25 * (b - a)]


def _cortada(t: float, n, ta: float, tb: float) -> bool:
    return ta - n.t / 2 < t < tb + n.t / 2


def _ao_lado(posicoes: list[float], sem_chapa, t0: float, t1: float, zonas, n) -> list[float]:
    """As posições das nervuras e mais uma de cada lado do recorte em que uma delas acaba, onde houver chapa: é por elas que a ponta da que ficou no
    recorte chega à viga. A que ficaria perto demais da nova vai para o lugar dela."""
    juntas, saida = n.largura + ENTRE_NERVURAS, list(posicoes)
    for lado, _s, ta, tb in (*sem_chapa, *sem_chapa):                      # a nova pode acabar no recorte da outra ponta do vão
        livre = lambda t: t0 + n.t / 2 + DA_MESA <= t <= t1 - n.largura - DA_MESA + n.t / 2 and not any(t + n.largura > x and t - n.t / 2 < y for x, y in zonas) \
            and not any(la == lado and t + n.largura > x and t - n.t / 2 < y for la, _z, x, y in sem_chapa)
        for nova in filter(livre, (ta - n.largura - DA_MESA, tb + n.t / 2 + DA_MESA)):
            cortadas = [t for t in saida if _cortada(t, n, ta, tb)]
            perto = [t for t in saida if abs(t - nova) < juntas]
            if cortadas and all(t in cortadas for t in perto):
                saida = [t for t in saida if t not in perto] + [nova]
    return sorted(saida)


class _EmbaixoDoPiso:
    """O que a nervura encontra embaixo da chapa: as vigas que correm ao longo dela, as que a cruzam mais baixo e os pilares que param no piso."""

    def __init__(self, s: Piso, edificio, z: float) -> None:
        from shapely.geometry import LineString, Polygon, box

        from estructo.geometria.solidos import solidos_do_pilar
        from estructo.modelo import requadro_piso
        dentro, apoiam = box(0.0, 0.0, s.S, s.T), {(x.viga.id, x.viga.ocorrencia, x.viga.a) for x in s.apoios}
        self.ao_longo, self.cruzam = [], []
        for v in [*s.todas, *(requadro_piso.viga(s, b) for b in s.requadro)]:
            if z - 0.15 < v.topo <= z + NIVEL and (v.id, v.ocorrencia, v.a) not in apoiam:
                (s0, t0), (s1, t1) = s.local(v.a), s.local(v.b)
                eixo = LineString([(s0, t0), (s1, t1)])
                if not eixo.buffer(v.meia, cap_style=2).intersects(dentro):
                    continue
                if abs(t1 - t0) <= PARALELA * eixo.length:
                    self.ao_longo.append((min(s0, s1), max(s0, s1), (t0 + t1) / 2 - v.meia - DA_MESA, (t0 + t1) / 2 + v.meia + DA_MESA, z - v.topo))
                else:
                    self.cruzam.append((eixo.buffer(v.meia + DA_MESA, cap_style=2), z - v.topo))
        self.pilares = [Polygon([s.local(p) for p in q.contorno]).buffer(DA_MESA, join_style=2) for p in edificio.pilares for q in solidos_do_pilar(edificio, p)
                        if q.z0 < z - 0.001 and q.z1 > z - 0.15 and len(q.contorno) > 2]

    def nervuras(self, fs: list[Faixa], n, passo: float) -> list[NoPiso]:
        from shapely.geometry import box
        saida, recortes = [], sorted({r for f in fs for r in f.recortes})
        for x, y, a, b, t0, t1 in celulas(fs):
            s0, s1 = _entre_mesas(x, y, a, b)
            if s1 - s0 < CURTA:
                continue
            zonas = [(ta, tb) for m0, m1, ta, tb, baixo in self.ao_longo if m0 < s1 and m1 > s0 and baixo < n.h]
            # no recorte que passa da mesa não há chapa que leve a ponta da nervura à viga: ela começa depois dele e ganha companhia dos lados
            pontas = _sem_chapa(recortes, a, b, s0, s1)
            for t in _ao_lado(_posicoes(t0, t1, passo, zonas, n), pontas, t0, t1, zonas, n):
                de, ate = s0, s1
                corpo = box(s0, t - n.t / 2, s1, t - n.t / 2 + n.largura)
                if any(folga < n.h + 0.005 and q.intersects(corpo) for q, folga in self.cruzam):
                    continue                                        # sem lugar: o vão fica sem esta nervura e a conta diz se passa
                for q in self.pilares:                              # a que esbarra num pilar começa depois dele
                    if q.intersects(corpo):
                        q0, _t0, q1, _t1 = q.intersection(corpo).bounds
                        if (q0 + q1) / 2 < (a + b) / 2:
                            de = max(de, q1)
                        else:
                            ate = min(ate, q0)
                for lado, ate_onde, ta, tb in pontas:
                    if _cortada(t, n, ta, tb):
                        de, ate = (max(de, ate_onde), ate) if lado == 0 else (de, min(ate, ate_onde))
                if ate - de >= CURTA:
                    saida.append(NoPiso(t, de, ate, n))
        return saida


def _nervurar(s: Piso, v: dict, f, saida: _Barras, edificio) -> str:
    """Escolhe a seção e o espaçamento mais leves que atendem e põe as nervuras de cada peça; devolve a conta para o painel. A escolha usa os
    coeficientes de partida; o relatório confere com os critérios do projeto."""
    from estructo.aco import nervuras as nv
    from estructo.aco import pisos as ap
    from estructo.aco.escadas import CRITERIOS
    from estructo.aco.materiais import aco as buscar_aco
    from estructo.modelo.perfis_metalicos import perfil
    from estructo.unidades import formatar_numero
    fy, z = buscar_aco(v["aco"]).fy, float(s.O[2])
    pecas = [p for p in s.pecas if any(len(q.apoios) > 1 for q in p.faixas)]
    ponta = max((ap.pior_com_nervuras(p.faixas, (), v, CRITERIOS, balanco=True) for p in pecas), default=0.0)
    if ponta > 1.0 + 1e-6:
        s.avisos.append(f"a chapa em balanço, na borda ou na abertura, fica a {100 * ponta:.0f} % do que resiste ou do limite de flecha, e a nervura não ajuda ali. "
                        "Ponha uma viga ou uma barra na borda ou diminua o balanço.")
    if v["nervura"] == cj.AUTOMATICO:
        casos = [x for p in pecas for x in ap.da_peca(p.faixas, v, v["permanente"], ap.peso_do_piso(v), CRITERIOS)[1] if not x.combinacao.startswith("Balanço")]
        if all(x.ok for x in casos):
            return ""
    if v["nervura"] == cj.CANTONEIRA:
        nomes = cj.CANTONEIRAS if v["cantoneira"] == cj.AUTOMATICO else (v["cantoneira"],)
        secoes = [nv.Nervura(perfil(n).h / 1000, perfil(n).tw / 1000, n, ap.aco_de_partida(n)) for n in nomes]
    else:
        nomes = cj.CHATAS if v["chata"] == cj.AUTOMATICO else (v["chata"],)
        secoes = [nv.Nervura(h / 1000, t / 1000) for h, t in map(cj.medidas_da_chata, nomes)]
    embaixo = _EmbaixoDoPiso(s, edificio, z)
    melhor, fatores = None, {}
    for nome, n in zip(nomes, secoes):
        postas, piores = {}, []
        for p in pecas:                                            # cada peça com o espaçamento dela: a da abertura não adensa as outras
            da_peca, guardados = None, fatores.setdefault(p.chave, {})
            for passo in (v["passo_nervura"],) if v["passo_nervura"] else PASSOS:
                xs = embaixo.nervuras(p.faixas, n, passo)
                if not xs:
                    break
                pior = ap.pior_com_nervuras(p.faixas, xs, v, CRITERIOS, guardados=guardados)
                if da_peca is None or pior < da_peca[0]:
                    da_peca = (pior, xs)
                if pior <= 1.0 + 1e-6:
                    break
            postas[p.chave] = da_peca[1] if da_peca else []
            piores.append(da_peca[0] if da_peca else ap.pior_com_nervuras(p.faixas, (), v, CRITERIOS))
        if not any(postas.values()):
            continue
        pior, peso = max(piores), sum((x.s1 - x.s0) * n.area for xs in postas.values() for x in xs)
        nota = (0, peso, pior) if pior <= 1.0 + 1e-6 else (1, pior, peso)
        if melhor is None or nota < melhor[0]:
            melhor = (nota, nome, n, postas)
    if melhor is None:
        if embaixo.cruzam:
            s.avisos.append("a nervura esbarra numa peça logo abaixo do piso: use uma mais baixa ou desça essa peça.")
        return ""
    nota, nome, n, postas = melhor
    if nota[0]:
        s.avisos.append(f"com {nome} o piso fica a {100 * nota[1]:.0f} % do que resiste ou do limite de flecha. Engrosse a chapa ou a nervura, "
                        + ("diminua o espaçamento das nervuras ou aproxime as vigas." if v["passo_nervura"] else "ou aproxime as vigas."))
    perna, trecho = nv.solda(n, s.t)
    for chave, xs in postas.items():
        for k, x in enumerate(xs, 1):
            minha = f"{chave}N{k}"
            if n.perfil:
                centro = x.t + (n.largura - n.t) / 2                    # a barra corre no meio da caixa do perfil
                saida.por(minha, s.ponto(x.s0, centro, -n.h / 2), s.ponto(x.s1, centro, -n.h / 2), n.perfil, bm.NERVURA, (False, False), Z)
            else:
                f.chapa(minha, s.ponto(x.s0, x.t), s.d, Z, [(0.0, -1000 * n.h), (1000 * (x.s1 - x.s0), -1000 * n.h), (1000 * (x.s1 - x.s0), 0.0), (0.0, 0.0)],
                        1000 * n.t, v["aco"])
        if xs:
            f.soldar(f"N{chave}", chave, [f"{chave}N{k}" for k in range(1, len(xs) + 1)], {"perna": perna, "lados": ps.DOIS_LADOS}, trecho=trecho, passo=nv.PASSO_DA_SOLDA)
    espacos = [x.espaco for p in pecas for x, _n in trechos(p.faixas, postas[p.chave]) if x.espaco]
    quantas = sum(map(len, postas.values()))
    return f"{quantas} nervuras de {nome}" + (f", a cada até {formatar_numero(max(espacos), 2)} m. " if espacos else ". ")


def _fixar(s: Piso, v: dict, f, saida: _Barras, edificio, meus: set, dos_rodapes) -> str:
    """Grampo, parafuso, chumbador ou solda em cada apoio de cada peça; devolve a conta para o painel."""
    from shapely.geometry import LineString

    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.aco.ligacoes import borda_minima
    from estructo.modelo.embaixo_do_piso import PORCA, do_piso
    from estructo.modelo.macros_escada import _chumbar
    from estructo.modelo.perfis_metalicos import perfil
    from estructo.modelo.requadro_piso import DA_LIGACAO
    grade = v["piso"] == cj.DE_GRADE
    pede = (cj.PARAFUSADO if grade else cj.SOLDADO) if v["fixacao"] == cj.AUTOMATICO else v["fixacao"]
    parafusos = chumbadores = 0
    soldadas: dict[str, list[str]] = {}
    sem_mesa, sem_grampo = set(), set()
    por_peca: list[dict[bool, list]] = []
    todos: dict[tuple[int, int], list] = {}                    # os grampos do piso inteiro: o da peça ao lado também ocupa lugar
    mudam = []
    db, larg, alt = PARAFUSOS[v["diametro"]][0], *_chapinha(v["diametro"])
    embaixo = do_piso(s, edificio, meus, f)
    # onde a chapinha não entra: a abertura e, na altura dela, o montante soldado, o pilar que segue ou outra barra
    chapas = {x.id for x in edificio.chapas_metalicas}         # o rodapé tem a folga dele, em `_no_rodape`
    em_cima = _obstaculos(edificio, meus | chapas, s.O[2] + s.t, s.O[2] + s.t + CABECA_LIVRE) if grade else []
    ocupado = [(q.bounds, q) for q in (*s.aberturas, *(em_volta(q, s.local, 0.001, ()) for _i, q in em_cima))]
    das_aberturas = [q.buffer(borda_minima(db) / 1000) for q in s.aberturas]
    ja_com_folga: dict[float, list] = {}                           # folga → os rodapés com ela em volta

    def por(postos: list, q) -> None:
        postos.append(q)
        if grade:
            todos.setdefault(_quadra(q, larg, alt), []).append(q)

    def com_folga(formas, livre: float) -> list:
        if livre not in ja_com_folga:
            ja_com_folga[livre] = [q.buffer(livre) for q in formas]
        return ja_com_folga[livre]

    def impede(x, aco: bool, lado: float, d: float, livre: float) -> list:
        """[(de, até)] em t em que o parafuso a `d` do eixo do apoio não entra, a menos de `livre` do rodapé ou na ligação de quem chega por baixo."""
        return [*(_nas_ligacoes(s, embaixo, x, lado, v["diametro"]) if aco else ()), *_no_rodape(x.s + lado * d, com_folga(dos_rodapes, livre))]
    for p in s.pecas:
        lugares: dict[bool, list] = {}
        por_peca.append(lugares)
        x0, y0, x1, y1 = p.forma.bounds
        for x in s.apoios:
            aco, meia = bool(x.viga.perfil), x.viga.meia
            fora = DA_LIGACAO if x.viga.requadro else 0.0          # a ponta da travessa tem a mesa recortada
            t0, t1 = max(y0, x.t0 + fora), min(y1, x.t1 - fora)
            if min(x1, x.s + meia) - max(x0, x.s - meia) < min(ASSENTO, meia) - 1e-6 or t1 - t0 < RETALHO:
                continue
            parafusa = pede == cj.PARAFUSADO
            if aco and parafusa and perfil(x.viga.perfil).forma != "I":
                parafusa = False
                sem_mesa.add(x.viga.perfil)
            if aco and not parafusa:
                soldadas.setdefault(x.viga.id, []).append(p.chave)
                continue
            for lado, g in [(lado, g) for lado, corte in _lados(s, p.forma, x, t0, t1) for g in getattr(corte, "geoms", [corte])]:
                if g.geom_type != "LineString" or g.length < RETALHO:
                    continue
                linha = x.s + lado * meia / 2
                ligacoes = impede(x, aco, lado, meia / 2, raio_da_chave(db) / 1000)
                a, b = sorted(q[1] for q in (g.coords[0], g.coords[-1]))
                da_borda = min(DA_BORDA, (b - a) / 2)
                n = max(2, math.ceil((b - a - 2 * da_borda) / v["passo_fixacao"] - 1e-6) + 1) if b - a > 3 * DA_BORDA else 1
                ts = [a + da_borda + (b - a - 2 * da_borda) * k / (n - 1) for k in range(n)] if n > 1 else [(a + b) / 2]
                if not grade:                                    # a borda da abertura circular ou de viés chega mais perto do furo do que a ponta do trecho
                    ligacoes += _no_rodape(linha, das_aberturas)
                if ligacoes and not grade:
                    ts = _ao_lado_das_ligacoes(ts, a, b, ligacoes, v["diametro"])
                postos = lugares.setdefault(aco, [])
                antes, fora = len(postos), []
                for t in ts:
                    q = (linha, _entre_barras(v["grade"], y0, y1, t) if grade else t)
                    if q in postos:
                        continue
                    if grade and not _grampo_cabe(q, ocupado, todos, ligacoes, (larg, alt)):
                        fora.append(q[1])
                    else:
                        por(postos, q)
                if not ts:
                    sem_grampo.add(p.chave)
                if fora:                                         # a chapinha pode chegar até 1 cm para o lado, sem o parafuso sair da mesa
                    da_alma = max(0.018, PORCA * db / 1000 + 0.004) if aco else 0.018
                    ao_lado = [d for d in (meia / 2 + k for k in (0.0, -0.003, 0.003, -0.005, 0.005, -0.010, 0.010))
                               if da_alma <= d <= meia - (borda_minima(db) / 1000 if aco else 0.018) + 1e-6] or [meia / 2]
                    # se falta lugar, basta a chave girar por baixo e a cabeça ficar livre do rodapé; por fim, a outra meia mesa
                    tentar = [(sinal, d, livre) for sinal in (lado, -lado) for livre in (raio_da_chave(db) / 1000, PORCA * db / 1000 + 0.003) for d in ao_lado]
                    mudam.append((p, x, aco, postos, len(postos) == antes, tentar, fora, a, b))
    for p, x, aco, postos, vazio, tentar, fora, a, b in mudam:     # só depois de todas as peças, para não tomar o lugar da vizinha
        for t in fora:
            for sinal, d, livre in tentar:
                linha = x.s + sinal * d
                if sinal != tentar[0][0] and not p.forma.covers(LineString([(linha, a), (linha, b)])):
                    continue
                q = _onde_o_grampo_cabe(ocupado, [linha], t, a, b, v["grade"], todos, impede(x, aco, sinal, d, livre), (larg, alt))
                if q:
                    por(postos, q)
                    vazio = False
                    break
        if vazio:
            sem_grampo.add(p.chave)
    for p, lugares in zip(s.pecas, por_peca):
        n = 0
        alto = s.t
        for (sx, t) in [q for qs in lugares.values() for q in qs] if grade else ():
            n += 1
            e = CLIPE[2]
            f.chapa(f"{p.chave}G{n}", s.ponto(sx, t, s.t + e / 2000), s.w, -s.d, [(1000 * i * larg / 2, 1000 * j * alt / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                    e, v["aco"])
            alto = s.t + e / 1000
        for aco, qs in lugares.items():
            pontos = [s.ponto(sx, t, alto) for sx, t in qs]
            if aco:
                f.parafusar(f"{p.chave}PF", pontos, -Z, {"diametro": v["diametro"], "classe": "ASTM A325"})
                parafusos += len(qs)
            else:
                _chumbar(f, f"{p.chave}CB", pontos, -Z, {"chumbador": v["diametro"]})
                chumbadores += len(qs)
    for k, (ident, chaves) in enumerate(soldadas.items(), 1):
        if ident not in saida:                                 # a barra do requadro é da própria macro
            f.de_fora.add(ident)
        f.soldar(f"SV{k}", ident, list(dict.fromkeys(chaves)), {"perna": 0.0, "lados": ps.DOIS_LADOS}, ps.OBRA)
    if sem_mesa:
        s.avisos.append(f"no {', '.join(sorted(sem_mesa))} não há mesa dos dois lados para parafusar: ali o piso vai soldado.")
    saida.sem_lugar = sem_grampo
    if sem_grampo:
        s.avisos.append(f"sem lugar para um {'grampo' if grade else 'parafuso'}{' ao lado da abertura' if s.aberturas else ''} em {', '.join(sorted(sem_grampo))}: prenda essa ponta na obra.")
    nome = "grampos com parafuso" if grade else "parafusos"
    partes = [f"{parafusos} {nome}" if parafusos else "", f"{chumbadores} {'grampos com chumbador' if grade else 'chumbadores'}" if chumbadores else "",
              f"solda na obra em {len(soldadas)} apoios" if soldadas else ""]
    texto = ", ".join(x for x in partes if x)
    return texto[:1].upper() + texto[1:] + "." if texto else ""


def _chapinha(diametro: str) -> tuple[float, float]:
    """(m ao longo da viga, m atravessada): do furo à borda, o mínimo da NBR 8800, 6.3.11, em medida de 5 em 5 mm (D-3668)."""
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.aco.ligacoes import borda_minima
    minimo = 2 * borda_minima(PARAFUSOS[diametro][0])
    return tuple(max(x, math.ceil(minimo / 5.0 - 1e-6) * 0.005) for x in CLIPE[:2])


def _quadra(q, larg: float, alt: float) -> tuple[int, int]:
    """O quadrado do tamanho da chapinha em que o grampo está: só os vizinhos dele podem encostar nela."""
    return math.floor(q[0] / alt), math.floor(q[1] / larg)


def _nas_ligacoes(s: Piso, embaixo, x: Apoio, lado: float, diametro: str) -> list[tuple[float, float]]:
    """[(de, até)] em t, na meia mesa `lado` do apoio, em que o parafuso do piso não entra: ali chega uma barra do requadro ou uma viga do pavimento, e a
    porca e a chave dele esbarrariam na alma, na chapa ou nos parafusos da ligação dela (D-3749 e D-3669)."""
    return embaixo.faixas(s.ponto(x.s, 0.0), s.w, lado * s.d, x.viga.meia, x.viga.meia / 2, diametro)


def _lados(s: Piso, forma, x: Apoio, t0: float, t1: float) -> list[tuple[float, object]]:
    """[(lado, trechos em t)]: a meia mesa em que a peça se prende. É a de dentro da peça, menos ao longo da abertura rente à viga: ali corre o rodapé, e o
    parafuso vai para a outra meia mesa, se a peça também está em cima dela (D-3668)."""
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union
    x0, _y0, x1, _y1 = forma.bounds
    lado, rente = 1.0 if x1 - x.s >= x.s - x0 else -1.0, x.viga.meia + RENTE
    na_linha = lambda sinal: forma.intersection(LineString([(x.s + sinal * x.viga.meia / 2, t0), (x.s + sinal * x.viga.meia / 2, t1)]))
    perto = {sinal: unary_union([box(-1e4, n0 - rente - CLIPE[0] / 2, 1e4, n1 + rente + CLIPE[0] / 2) for m0, n0, m1, n1 in (q.bounds for q in s.aberturas)
                                 if abs((m0 if sinal > 0 else m1) - x.s) <= rente]) for sinal in (lado, -lado)}
    vira = perto[lado].difference(perto[-lado])
    do_outro = na_linha(-lado).intersection(vira) if not vira.is_empty else vira
    if do_outro.length < RETALHO:
        return [(lado, na_linha(lado))]
    return [(lado, na_linha(lado).difference(vira)), (-lado, do_outro)]


def _no_rodape(linha: float, em_volta) -> list[tuple[float, float]]:
    """[(de, até)] em t em que a `linha` passa por dentro das formas `em_volta`, os rodapés já com a folga do parafuso."""
    from shapely.geometry import LineString
    saida = []
    for q in em_volta:
        if not q.bounds[0] < linha < q.bounds[2]:
            continue
        corte = q.intersection(LineString([(linha, -1e4), (linha, 1e4)]))
        if not corte.is_empty:
            saida.append((corte.bounds[1], corte.bounds[3]))
    return saida


def _livre_das_ligacoes(t: float, ligacoes) -> bool:
    return not any(m + 1e-6 < t < n - 1e-6 for m, n in ligacoes)


def _ao_lado_das_ligacoes(ts: list[float], a: float, b: float, ligacoes, diametro: str) -> list[float]:
    """Os parafusos da chapa entre as bordas `a` e `b`, com os que cairiam numa ligação no lugar livre mais perto: longe da borda e dos vizinhos o que o
    diâmetro pede. O que não tem lugar sai."""
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.aco.ligacoes import borda_minima
    d = PARAFUSOS[diametro][0]
    borda, entre = borda_minima(d) / 1000, ENTRE_FUROS * d / 1000
    saida = [t for t in ts if _livre_das_ligacoes(t, ligacoes)]
    for t in ts:
        if not _livre_das_ligacoes(t, ligacoes):
            tentar = [*(x for faixa in ligacoes for x in faixa), *(y + lado * entre for y in saida for lado in (-1, 1))]
            cabem = [x for x in tentar if a + borda <= x <= b - borda and _livre_das_ligacoes(x, ligacoes) and all(abs(x - y) >= entre - 1e-9 for y in saida)]
            if cabem:
                saida.append(min(cabem, key=lambda x: abs(x - t)))
    return sorted(saida)


def _grampo_cabe(q, ocupado, postos, ligacoes=(), chapinha=CLIPE[:2]) -> bool:
    """Se a chapinha do grampo em `q` = (s, t) não avança no que está `ocupado` [(caixa, contorno)] nem na dos que já estão em `postos`, por `_quadra`, e o parafuso dele
    fica fora das `ligacoes`."""
    from shapely.geometry import box
    if not _livre_das_ligacoes(q[1], ligacoes):
        return False
    larg, alt = chapinha
    m, n = _quadra(q, larg, alt)
    perto = (x for i in (m - 1, m, m + 1) for j in (n - 1, n, n + 1) for x in postos.get((i, j), ()))
    if any(abs(q[0] - s) < alt - 1e-6 and abs(q[1] - t) < larg - 1e-6 for s, t in perto):
        return False
    forma = box(q[0] - alt / 2, q[1] - larg / 2, q[0] + alt / 2, q[1] + larg / 2)
    s0, t0, s1, t1 = forma.bounds
    return not any(b[0] < s1 and s0 < b[2] and b[1] < t1 and t0 < b[3] and forma.intersection(y).area > 1e-6 for b, y in ocupado)


def _onde_o_grampo_cabe(ocupado, linhas, t: float, a: float, b: float, grade: str, postos, ligacoes=(), chapinha=CLIPE[:2]) -> tuple[float, float] | None:
    """(s, t) do vão entre as barras mais perto de `t` em que o grampo cabe, na primeira das `linhas` que serve."""
    passo = ps.medidas_da_grade(grade)[2] / 1000.0
    for x in linhas:
        for k in range(math.ceil((b - a) / passo) + 1):
            for q in (t + k * passo, t - k * passo):
                if a <= q <= b and _grampo_cabe((x, q), ocupado, postos, ligacoes, chapinha):
                    return x, q
    return None


def _entre_barras(grade: str, y0: float, y1: float, t: float) -> float:
    """O meio do vão entre duas portantes mais perto de `t`, com as barras onde `pecas_de_aco` as desenha."""
    passo = ps.medidas_da_grade(grade)[2] / 1000.0
    n = max(1, math.floor((y1 - y0) / passo + 1e-6))
    primeira = y0 + (y1 - y0 - n * passo) / 2
    k = min(max(math.floor((t - primeira) / passo), 0), n - 1)
    return primeira + (k + 0.5) * passo
