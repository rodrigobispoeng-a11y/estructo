"""IFC.2: as escadas e as rampas do IFC viram lances, patamares e lajes inclinadas do Estructo. Sem Qt.

Tudo sai da malha, como na IFC.1. Os degraus são as faces horizontais que sobem de uma em uma; a face bem maior que as outras é patamar e separa os
lances; o corte pelo meio da largura diz a espessura e se a laje é lisa ou plissada. Cada lance é uma `Escada` na planta em que o topo dele chega
e cada patamar é uma laje solta (`Laje.patamar`), no nível auxiliar dele quando fica a meia altura: é o arranjo que a análise já trata (D-1428 e
D-3006). A rampa é uma laje com desnível por vértice (D-2910).
"""
from __future__ import annotations

import itertools
import math
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from estructo.bim import edificio_ifc_geometria as gm
from estructo.bim.edificio_ifc_leitura import (
    CONCRETO,
    ESCADA,
    LAJE,
    PATAMAR,
    RAMPA,
    VIGA,
    Peca,
)
from estructo.modelo import NivelAuxiliar, Pavimento
from estructo.modelo import elementos as el

MESMA_COTA = 0.003          # m: as faces do mesmo degrau
SUBIDA = (0.08, 0.25)       # m: entre um degrau e o seguinte
ENCOSTA = 0.03              # m, em planta, de um degrau ao outro e do lance ao patamar
PATAMAR_MAIOR = 1.8         # vezes a área do degrau comum
NO_PISO = 0.08              # m: a ponta do lance chega neste piso; a diferença é o revestimento (D-4595)
RENTE = 0.05                # m: o último degrau já está na cota da chegada
APOIO_Z, APOIO_XY = 0.05, 0.10          # m: as tolerâncias da D-1174 para a viga em que a ponta do lance apoia
FORA_DO_PISO = 0.35         # m: mais perto que isso do andar, a laje é do piso
AREA_DE_PATAMAR = 20.0      # m²: as lajes de um patamar somam menos que isso
VOLUME = 0.05
MAIOR_RAMPA = 0.36          # m/m (20°): acima disso o plano inclinado não é rampa
DIFERENTE = "escadas e rampas com mais de 5 % de diferença de volume para o arquivo; confira a espessura e os patamares"
SEM_APOIO = "lances com uma ponta sem viga, muro, laje ou patamar no nível dela; escolha o apoio na escada"
IRREGULAR = "lances com espelhos ou pisos desiguais no arquivo, lançados com a medida média; confira os degraus"
DUAS_ESPESSURAS = "patamares em mais de uma peça, de espessuras diferentes, lançados com a espessura média"
FACE_SOLTA = "escadas com uma face horizontal separada dos lances, que não entrou; confira se é patamar"
REVESTIDA = "lances em que o primeiro ou o último espelho é diferente dos outros: a diferença entrou como camada de revestimento"
FAIXA = "lances com o último degrau já na cota da chegada: esse degrau entrou como uma faixa de laje"
CHEIA_NO_SOLO = "sem laje embaixo dos degraus, cheia até o chão: não é elemento da estrutura"


@dataclass
class Lance:
    peca: Peca
    pe: tuple[float, float]
    topo: tuple[float, float]
    largura: float
    n: int                                   # espelhos
    espelho: float
    piso: float
    espessura: float
    tipo: str
    z_pe: float
    z_topo: float
    z_primeiro: float                        # o topo do primeiro degrau e o do último
    z_ultimo: float
    de_patamar: bool = False                 # o pé sai de um patamar do mesmo corpo
    a_patamar: bool = False                  # o topo chega num patamar do mesmo corpo
    ultimo: Polygon = field(default_factory=Polygon)
    frente_do_ultimo: tuple[float, float] = (0.0, 0.0)
    irregular: bool = False

    @property
    def direcao(self) -> tuple[float, float]:
        d = math.dist(self.pe, self.topo)
        return (self.topo[0] - self.pe[0]) / d, (self.topo[1] - self.pe[1]) / d


@dataclass
class Plano:
    """Um patamar: a área, a cota de cima e a espessura."""
    pecas: list[Peca]
    area: Polygon
    z: float
    espessura: float


# --- a leitura da escada -------------------------------------------------------------------------------------------------------------
def _faces_de_cima(vertices, triangulos, minimo: float):
    """(triângulos, normais unitárias) das faces que olham para cima, com a normal acima de `minimo`."""
    v, t = np.asarray(vertices, float), np.asarray(triangulos, int)
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    modulo = np.linalg.norm(n, axis=1)
    n = n / np.maximum(modulo, 1e-12)[:, None]
    cima = (modulo > 1e-9) & (n[:, 2] > minimo)
    return t[cima], n[cima]


def _juntas(v, triangulos) -> list[Polygon]:
    partes = [Polygon(np.round(v[t][:, :2], 5)) for t in triangulos]
    return gm._poligonos(gm.limpo(unary_union([p for p in partes if p.area > 1e-8]))) if partes else []


def horizontais(p: Peca) -> list[tuple[Polygon, float]]:
    """(área, cota) das faces horizontais de cima, de baixo para cima."""
    v = np.asarray(p.vertices, float)
    t, _n = _faces_de_cima(v, p.triangulos, 0.9999)
    z = v[t][:, :, 2].mean(axis=1) if len(t) else np.zeros(0)
    saida, ordem = [], np.argsort(z)
    grupos: list[list[int]] = []
    for k in ordem:
        if grupos and z[k] - z[grupos[-1][-1]] <= MESMA_COTA:
            grupos[-1].append(k)
        else:
            grupos.append([k])
    for g in grupos:
        saida += [(a, float(z[g].mean())) for a in _juntas(v, t[g]) if a.area > 0.02]
    return saida


def _cadeias(degraus: list) -> list[list[int]]:
    """As sequências de degraus que sobem encostados um no outro."""
    livres, cadeias = set(range(len(degraus))), []
    for k in range(len(degraus)):
        if k not in livres:
            continue
        livres.discard(k)
        cadeia = [k]
        while True:
            a, z = degraus[cadeia[-1]]
            seguintes = [j for j in livres if SUBIDA[0] < degraus[j][1] - z < SUBIDA[1] and a.distance(degraus[j][0]) < ENCOSTA]
            if not seguintes:
                break
            j = min(seguintes, key=lambda j: (round(degraus[j][1], 2), a.centroid.distance(degraus[j][0].centroid)))
            livres.discard(j)
            cadeia.append(j)
        cadeias.append(cadeia)
    return cadeias


def _no_eixo(u):
    """(função que leva a área para (s ao longo de u, t à esquerda), e a que traz o ponto de volta)."""
    return (lambda g: affine_transform(g, [u[0], u[1], -u[1], u[0], 0, 0])), (lambda s, t: (s * u[0] - t * u[1], s * u[1] + t * u[0]))


def espessura_em(p: Peca, x: float, y: float, z: float) -> float:
    """A altura de concreto logo abaixo do ponto (x, y, z) da face de cima."""
    return _altura_abaixo(gm.corte(p.vertices, p.triangulos, 0, x), y, z)


def _altura_abaixo(corte, s: float, z: float) -> float:
    fio = corte.intersection(LineString([(s, z - 1e-3), (s, z - 50.0)]))
    partes = [g for g in getattr(fio, "geoms", [fio]) if g.geom_type == "LineString" and g.length > 1e-6]
    if not partes:
        return 0.0
    cima = max(partes, key=lambda g: g.bounds[3])
    return z - cima.bounds[1] if cima.bounds[3] > z - 5e-3 else 0.0


def ler_escada(p: Peca) -> tuple[list[Lance], list[Plano], str]:
    """(lances, patamares, motivo de não entrar). O corpo de que um lance não se reconhece fica todo de fora."""
    degraus = horizontais(p)
    cadeias = _cadeias(degraus)
    lances: list[Lance] = []
    planos: list[Plano] = []
    soltas = []
    for c in cadeias:
        areas = [degraus[k] for k in c]
        if len(c) == 1:
            soltas.append(areas[0])
            continue
        comum = float(np.median([a.area for a, _z in areas]))
        grande = [a.area > PATAMAR_MAIOR * comum for a, _z in areas]
        for patamar, grupo in itertools.groupby(range(len(c)), key=lambda k: grande[k]):
            i = list(grupo)
            if patamar:
                for k in i:
                    a, z = areas[k]
                    q = a.representative_point()
                    planos.append(Plano([p], a, z, espessura_em(p, q.x, q.y, z)))
                continue
            lance = _lance(p, [areas[k] for k in i], areas[i[0] - 1] if i[0] else None, areas[i[-1] + 1] if i[-1] + 1 < len(c) else None)
            if isinstance(lance, str):
                return [], [], lance
            lances.append(lance)
    if not lances:
        return [], [], "escada sem os degraus no desenho, ou com um degrau só: lance pelo comando Escada"
    for a, z in soltas:                                          # o patamar num sólido à parte, no mesmo corpo
        q = a.representative_point()
        h = espessura_em(p, q.x, q.y, z)
        if a.area > 0.5 and 0.05 < h < 0.60:
            planos.append(Plano([p], a, z, h))
        else:
            p.medidas["face solta"] = True
    return lances, planos, ""


def _lance(p: Peca, degraus: list, antes, depois) -> Lance | str:
    """Um lance reto, ou o motivo de não ser um. `antes` e `depois`: o patamar em que ele começa e o em que acaba."""
    em_leque = "degraus em leque ou escada curva: lance pelo comando Escada"
    centros = [np.array(a.centroid.coords[0]) for a, _z in degraus]
    if len(degraus) > 1:
        u = centros[-1] - centros[0]
    else:                                                       # um degrau só: pelo patamar vizinho
        vizinho, sentido = (depois, 1.0) if depois is not None else (antes, -1.0)
        _c, ang, b, h = gm._retangulo_minimo(degraus[0][0])
        u = np.array([math.cos(ang), math.sin(ang)] if b < h else [-math.sin(ang), math.cos(ang)])
        q = np.array(degraus[0][0].exterior.interpolate(degraus[0][0].exterior.project(vizinho[0].centroid)).coords[0]) - centros[0]
        u = u * (sentido if u @ q > 0 else -sentido)
    u = u / max(float(np.hypot(*u)), 1e-9)
    ir, voltar = _no_eixo(u)
    locais = [ir(a) for a, _z in degraus]
    caixas = [a.bounds for a in locais]
    de_convite = 1 if len(degraus) > 3 else 0                  # o primeiro degrau pode ser mais largo que os outros
    if any(a.area < 0.95 * (x1 - x0) * (y1 - y0) for a, (x0, y0, x1, y1) in list(zip(locais, caixas))[de_convite:]) \
            or max(abs(q[k] - caixas[-1][k]) for q in caixas[de_convite:] for k in (1, 3)) > ENCOSTA:
        return em_leque
    s = [q[0] for q in caixas]
    t0, t1 = float(np.median([q[1] for q in caixas])), float(np.median([q[3] for q in caixas]))
    meio, largura = (t0 + t1) / 2, t1 - t0
    faixa = box(s[0] - 5.0, t0 + 0.02, s[-1] + 5.0, t1 - 0.02)
    # a frente do patamar é onde ele encontra o lance
    fim = ir(depois[0]).intersection(faixa) if depois is not None else None
    chegada = fim.bounds[0] if fim is not None and not fim.is_empty else None
    passos = [b - a for a, b in itertools.pairwise(s)] + ([chegada - s[-1]] if chegada is not None else [])
    piso = float(np.median(passos)) if passos else caixas[0][2] - s[0]
    if piso < 0.10:
        return em_leque
    z = [q[1] for q in degraus]
    subidas = [b - a for a, b in itertools.pairwise([*([antes[1]] if antes else []), *z, *([depois[1]] if depois else [])])]
    espelho = float(np.median(subidas))
    bocel = max(0.0, float(np.median([a[2] - b[0] for a, b in itertools.pairwise(caixas)]))) if len(caixas) > 1 else 0.0
    topo = chegada if chegada is not None else min(max(caixas[-1][2] - bocel, s[-1] + 0.5 * piso), s[-1] + 1.5 * piso)
    irregular = max([abs(x - piso) for x in [*passos, topo - s[-1]]] + [abs(x - espelho) for x in subidas[1:-1]], default=0.0) > 0.0125 or \
        abs(caixas[0][1] - t0) > ENCOSTA or abs(caixas[0][3] - t1) > ENCOSTA
    if irregular:
        piso = (topo - s[0]) / len(degraus)
    local = np.asarray(p.vertices, float)
    local = np.c_[local[:, 0] * u[0] + local[:, 1] * u[1], -local[:, 0] * u[1] + local[:, 1] * u[0], local[:, 2]]
    perfil = gm.corte(local, p.triangulos, 1, meio + 1e-4)
    tipo, espessura = _laje_do_lance(perfil, [(a.bounds[0], h) for a, h in zip(locais, z)], float(np.median(passos)) if passos else piso, espelho, locais)
    if not espessura:
        return tipo
    return Lance(p, voltar(s[0], meio), voltar(topo, meio), largura, len(degraus) + 1, espelho, piso, espessura, tipo,
                 antes[1] if antes else z[0] - espelho, depois[1] if depois else z[-1] + espelho, z[0], z[-1],
                 antes is not None, depois is not None, degraus[-1][0], voltar(s[-1], meio), irregular)


def _laje_do_lance(perfil, degraus: list[tuple[float, float]], piso: float, espelho: float, areas: list) -> tuple[str, float]:
    """(tipo, espessura) pelo corte no meio da largura; (motivo, 0) quando não há laje."""
    partes = gm._poligonos(perfil.buffer(5e-4, join_style="mitre"))
    if not any(all(q.contains(Point(s + 0.7 * piso, z - 0.01)) for s, z in degraus) for q in partes):
        return "degraus soltos, sem laje embaixo: lance como espinha de peixe ou balanço", 0.0
    tg = espelho / piso
    fundos = []                                                 # (z do fundo a 60 % e a 85 % do piso) de cada degrau
    for s, z in degraus:
        fundos.append(tuple(z - _altura_abaixo(perfil, s + f * piso, z) for f in (0.60, 0.85)))
    ordem = sorted(range(len(degraus)), key=lambda k: abs(k - (len(degraus) - 1) / 2))
    for k in ordem:
        (s, z), (f0, f1) = degraus[k], fundos[k]
        if abs((f1 - f0) / (0.25 * piso) - tg) < 0.15 * tg:
            bocel = areas[k].intersection(areas[k - 1]).area / max(areas[k].bounds[3] - areas[k].bounds[1], 1e-9) if k else 0.0
            quina = z - espelho - (f0 - tg * (0.60 * piso - bocel))
            return ("Lisa", quina * math.cos(math.atan(tg))) if quina > 0.02 else ("sem laje embaixo dos degraus", 0.0)
    planos = [k for k in ordem if abs(fundos[k][1] - fundos[k][0]) < 5e-3]
    if len(planos) > 1 and max(fundos[k][1] for k in planos) - min(fundos[k][1] for k in planos) < 0.02:
        return CHEIA_NO_SOLO, 0.0
    if planos and len(planos) == len(degraus) and len(degraus) > 1:
        return "Plissada", float(np.median([z - f1 for (_s, z), (_f0, f1) in zip(degraus, fundos)]))
    return "fundo que não acompanha os degraus: lance pelo comando Escada", 0.0


# --- a leitura da rampa --------------------------------------------------------------------------------------------------------------
@dataclass
class TrechoDeRampa:
    peca: Peca
    contorno: list[tuple[float, float]]                         # o lado do pé primeiro
    plano: tuple[float, float, float]                           # z = a·x + b·y + c
    espessura: float                                            # m, na perpendicular
    z_pe: float
    z_topo: float


def ler_rampa(p: Peca) -> tuple[list[TrechoDeRampa], list[Plano], str]:
    v = np.asarray(p.vertices, float)
    t, n = _faces_de_cima(v, p.triangulos, math.cos(math.atan(MAIOR_RAMPA)))
    grupos: list[list] = []                                     # [normal, termo, triângulos]
    for tri, normal in zip(t, n):
        d = float(normal @ v[tri[0]])
        g = next((g for g in grupos if float(normal @ g[0]) > 1 - 2e-5 and abs(g[1] - d) < 0.01), None)
        if g is None:
            grupos.append([normal, d, [tri]])
        else:
            g[2].append(tri)
    trechos, planos = [], []
    for normal, d, tris in grupos:
        for area in _juntas(v, np.array(tris)):
            if area.area < 0.10:
                continue
            a, b, c = -normal[0] / normal[2], -normal[1] / normal[2], d / normal[2]
            cota = lambda x, y, a=a, b=b, c=c: a * x + b * y + c
            q = area.representative_point()
            if math.hypot(a, b) < 0.005:
                planos.append(Plano([p], area, cota(q.x, q.y), espessura_em(p, q.x, q.y, cota(q.x, q.y))))
                continue
            from estructo.bim.edificio_ifc_montagem import _sem_alinhados
            pontos = [(float(x), float(y)) for x, y in _sem_alinhados(area)]
            z = [cota(*w) for w in pontos]
            no_lado = lambda alvo, z=z: [k for k in range(len(z)) if abs(z[k] - alvo) < 5e-3 and abs(z[(k + 1) % len(z)] - alvo) < 5e-3]
            if not no_lado(min(z)) or not no_lado(max(z)):
                return [], [], "rampa curva ou sem os lados do pé e do topo: lance pelo comando Rampa"
            k = no_lado(min(z))[0]
            u = np.array([a, b]) / math.hypot(a, b)
            perto = [np.array(q.coords[0]) + f * u for f in (-0.25, 0.25)] if area.area > 0.5 else [np.array(q.coords[0])]
            alturas = [espessura_em(p, *w, cota(*w)) for w in perto if area.contains(Point(w))] or [0.0]
            if max(alturas) - min(alturas) > 0.02 + 0.25 * math.hypot(a, b):
                return [], [], "rampa cheia até o chão, sem espessura constante: não é elemento da estrutura"
            espessura = float(np.mean(alturas)) * math.cos(math.atan(math.hypot(a, b)))
            if espessura < 0.03:
                return [], [], "rampa sem espessura no desenho"
            trechos.append(TrechoDeRampa(p, pontos[k:] + pontos[:k], (a, b, c), espessura, min(z), max(z)))
    if len(trechos) > 8:
        return [], [], "rampa curva ou sem os lados do pé e do topo: lance pelo comando Rampa"
    return trechos, planos, "" if trechos or planos else "rampa sem plano inclinado no desenho"


# --- a montagem ----------------------------------------------------------------------------------------------------------------------
def preparar(m) -> None:
    """Lê as escadas e as rampas e separa, antes dos níveis, as lajes e as vigas de patamar: a meia altura, elas não fazem pavimento."""
    m.lances_lidos, m.rampas_lidas, m.patamares_lidos = [], [], []
    for p in m.do_papel(ESCADA):
        lances, planos, motivo = ler_escada(p)
        if motivo:
            m.relatorio.deixar(p, motivo)
        m.lances_lidos += lances
        m.patamares_lidos += planos
    for p in m.do_papel(RAMPA):
        trechos, planos, motivo = ler_rampa(p)
        if motivo:
            m.relatorio.deixar(p, motivo)
        m.rampas_lidas += trechos
        m.patamares_lidos += planos
    for p in m.do_papel(PATAMAR):
        area = gm.projecao(p.vertices, p.triangulos)
        m.patamares_lidos += [Plano([p], q, p.z[1], p.z[1] - p.z[0]) for q in gm._poligonos(area) if q.area > 0.05]
    pontas = [(Point(q), z) for x in m.lances_lidos for q, z in ((x.pe, x.z_pe), (x.topo, x.z_topo))]
    pontas += [(LineString(x.contorno[:2]).centroid, x.z_pe) for x in m.rampas_lidas]
    if not pontas and not m.patamares_lidos:
        return
    # é piso a cota de um andar do arquivo e a que tem mais laje do que cabe num patamar
    placas = [(p.z[1], gm.projecao(p.vertices, p.triangulos).area) for p in m.do_papel(LAJE)]
    a_meia_altura = lambda z: all(abs(z - c) > FORA_DO_PISO for _n, c in m.lido.plantas) and sum(a for w, a in placas if abs(w - z) <= FORA_DO_PISO) < AREA_DE_PATAMAR
    for p in m.do_papel(LAJE):
        if p.pre or not a_meia_altura(p.z[1]) or not any(abs(z - p.z[1]) <= NO_PISO for _q, z in pontas):
            continue
        area = gm.projecao(p.vertices, p.triangulos)
        if any(abs(z - p.z[1]) <= NO_PISO and area.distance(q) < 0.30 for q, z in pontas):
            m.outro_papel[p.guid] = PATAMAR
            m.patamares_lidos += [Plano([p], q, p.z[1], p.z[1] - p.z[0]) for q in gm._poligonos(area) if q.area > 0.05]
    for p in m.do_papel(VIGA):
        z = p.z[1]
        if not p.pre and (ao_lado := _rampa_ao_lado(m, p)) is not None:
            m.vigas_de_rampa[p.guid] = ao_lado
            continue
        if p.pre or not a_meia_altura(z):
            continue
        sombra = gm.projecao(p.vertices, p.triangulos).buffer(APOIO_XY)
        if any(abs(q.z - z) <= RENTE and q.area.intersects(sombra) for q in m.patamares_lidos) or any(abs(w - z) <= RENTE and sombra.contains(q) for q, w in pontas):
            m.vigas_de_patamar.append(p)
            m.outro_papel[p.guid] = "viga de patamar"


def _rampa_ao_lado(m, p: Peca) -> float | None:
    """A cota de chegada da rampa de que a viga inclinada é o apoio lateral."""
    if not m.rampas_lidas or p.z[1] - p.z[0] < 0.30:
        return None
    trechos = gm.trechos_da_viga(p.vertices, p.triangulos)
    if not trechos or abs(trechos[-1].topo_b - trechos[0].topo_a) < 0.05:
        return None
    eixo, b = LineString([trechos[0].a, trechos[-1].b]), trechos[0].largura
    for x in m.rampas_lidas:
        for a, c in _lados(x):
            if _acompanha(a, c, eixo, b) and abs(x.plano[0] * eixo.centroid.x + x.plano[1] * eixo.centroid.y + x.plano[2] - (trechos[0].topo_a + trechos[-1].topo_b) / 2) < 0.60:
                return x.z_topo
    return None


def _lados(x: TrechoDeRampa) -> list:
    """Os lados da rampa que descem."""
    z = [x.plano[0] * a + x.plano[1] * b + x.plano[2] for a, b in x.contorno]
    n = len(z)
    return [(x.contorno[k], x.contorno[(k + 1) % n]) for k in range(n) if abs(z[k] - z[(k + 1) % n]) > 0.05]


def _acompanha(a, c, eixo: LineString, b: float) -> bool:
    """Se o eixo da viga corre ao longo do lado, a até meia largura mais a folga, em mais da metade dele."""
    lado = LineString([a, c])
    u, w = np.subtract(c, a) / lado.length, np.subtract(eixo.coords[-1], eixo.coords[0]) / eixo.length
    return abs(u[0] * w[1] - u[1] * w[0]) < 0.05 and lado.buffer(b / 2 + APOIO_XY, cap_style="flat").intersection(eixo).length > 0.5 * lado.length


def chegada(m, z: float) -> Pavimento:
    """A planta do lance, da rampa ou do patamar: a primeira de cota igual ou maior."""
    return next((p for p in m.e.pavimentos if p.cota >= z - NO_PISO), m.e.pavimentos[-1])


def nivel_auxiliar(m, pav: Pavimento, z: float) -> int | None:
    """O número do nível auxiliar da planta na cota z; 0 na cota da própria planta e None quando a planta já tem os nove."""
    desnivel = m.sem_zero(pav.cota - z)
    if abs(desnivel) <= RENTE:
        return 0
    for n in pav.niveis_auxiliares:
        if abs(n.desnivel - desnivel) < 2e-3:
            return n.numero
    if len(pav.niveis_auxiliares) >= 9:
        return None
    pav.niveis_auxiliares.append(NivelAuxiliar(len(pav.niveis_auxiliares) + 1, desnivel, f"Patamar {len(pav.niveis_auxiliares) + 1}"))
    return pav.niveis_auxiliares[-1].numero


def criar(m) -> None:
    """Os patamares com as vigas deles, as rampas e os lances, depois das vigas, dos muros e das lajes da planta."""
    _degraus_rentes(m)
    m.patamares_lidos = _reunidos(m)
    _vigas_de_patamar(m)
    volumes: Counter = Counter()                                # GUID → volume lançado
    for x in m.patamares_lidos:
        _patamar(m, x, volumes)
    for x in m.rampas_lidas:
        _rampa(m, x, volumes)
    from estructo.analitico import rampas as ra
    for pav, laje in m.rampas_lancadas:
        if motivo := ra.ligacoes_perdidas(m.e, pav.id).get(laje.id):
            m.relatorio.diferentes["rampas com uma ponta sem viga, laje ou pilar no nível dela; ligue as pontas"].append(f"{pav.nome} {laje.nome} ({motivo})")
    ordem = sorted(m.lances_lidos, key=lambda x: (x.z_topo, x.pe))
    from estructo.bim.edificio_ifc_montagem import _nomes
    for x, (nome, titulo) in zip(ordem, _nomes([(x.peca.nome, x.peca.numero) for x in ordem], "E")):
        _escada(m, x, nome, titulo, volumes)
    for p in m.do_papel(ESCADA, RAMPA):
        if p.medidas.get("face solta"):
            m.relatorio.diferentes[FACE_SOLTA].append(p.nome or p.classe)
        if p.guid in volumes:
            do_arquivo = gm.volume(p.vertices, p.triangulos)
            pontas = sum(x.espessura**2 * x.largura for x in m.lances_lidos if x.peca is p)          # o corte das pontas da laje (D-115)
            if abs(volumes[p.guid] - do_arquivo) > VOLUME * do_arquivo + pontas:
                m.relatorio.diferentes[DIFERENTE].append(p.nome or p.classe)


def _degraus_rentes(m) -> None:
    """O último degrau que já está na cota da chegada é parte dela: sai do lance e vira patamar (D-4596)."""
    for x in m.lances_lidos:
        if x.a_patamar or x.n < 3:
            continue
        rente = any(abs(p.cota - x.z_ultimo) <= RENTE for p in m.e.pavimentos) or any(
            abs(q.z - x.z_ultimo) <= RENTE and q.area.distance(x.ultimo) < ENCOSTA for q in m.patamares_lidos)
        if not rente:
            continue
        c = x.ultimo.representative_point()
        x.topo = x.frente_do_ultimo
        x.n, x.z_topo, x.a_patamar = x.n - 1, x.z_ultimo, True
        x.z_ultimo -= x.espelho
        # no fim do lance a altura de concreto diminui: a faixa tem a espessura do lance
        m.patamares_lidos.append(Plano([x.peca], x.ultimo, x.z_topo, min(x.espessura, espessura_em(x.peca, c.x, c.y, x.z_topo)) or x.espessura))
        m.faixas_de_chegada.append(x)


def _reunidos(m) -> list[Plano]:
    """Os pedaços encostados do mesmo patamar: a faixa do último degrau com o patamar, e o patamar em duas peças."""
    saida: list[Plano] = []
    for x in sorted(m.patamares_lidos, key=lambda x: -x.area.area):
        dono = next((y for y in saida if abs(y.z - x.z) <= RENTE and y.area.distance(x.area) < ENCOSTA), None)
        if dono is None:
            saida.append(Plano(list(x.pecas), x.area, x.z, x.espessura))
            continue
        junto = gm._poligonos(unary_union([dono.area.buffer(ENCOSTA / 2, join_style="mitre"), x.area.buffer(ENCOSTA / 2, join_style="mitre")]).buffer(-ENCOSTA / 2, join_style="mitre"))
        soma = dono.area.area + x.area.area
        faixa = any(x.area is f.ultimo for f in m.faixas_de_chegada)
        if not faixa and abs(dono.espessura - x.espessura) > 0.01:
            m.relatorio.diferentes[DUAS_ESPESSURAS].append(dono.pecas[0].nome or "patamar")
        dono.espessura = (dono.espessura * dono.area.area + x.espessura * x.area.area) / soma if not faixa else dono.espessura
        dono.area = max(junto, key=lambda q: q.area)
        dono.pecas += [p for p in x.pecas if p not in dono.pecas]
    return saida


def _vigas_de_patamar(m) -> None:
    """As vigas a meia altura que apoiam os patamares e as pontas dos lances, no nível auxiliar deles."""
    from estructo.bim.edificio_ifc_montagem import _nomes
    from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
    grupos: dict[tuple, list] = {}
    for p in m.vigas_de_patamar:
        for reta in m._retas([p]):
            z = max(max(t.topo_a, t.topo_b) for t in reta.trechos)
            perto = min((q.z for q in m.patamares_lidos if abs(q.z - z) <= RENTE), key=lambda q: abs(q - z), default=z)
            pav = chegada(m, perto)
            n = nivel_auxiliar(m, pav, perto)
            if n is None:
                m.relatorio.deixar(p, "viga de patamar além dos nove níveis auxiliares da planta")
                continue
            grupos.setdefault((pav.id, n), []).append(reta)
    for (chave, n), retas in grupos.items():
        pav = next(p for p in m.e.pavimentos if p.id == chave)
        desnivel = next((x.desnivel for x in pav.niveis_auxiliares if x.numero == n), 0.0)
        novas = []
        for reta, (nome, titulo) in zip(retas, _nomes([(r.pecas[0].nome, r.pecas[0].numero) for r in retas], "V")):
            if nome in {v.nome for v in pav.vigas}:
                nome = proximo_titulo(padrao_do_tipo([], "Viga"), [v.nome for v in pav.vigas])
            v = m._viga(pav, reta, nome, titulo)
            v.nivel_auxiliar, v.dfs = n, m.sem_zero(v.dfs - desnivel)
            if v.dfs_fim is not None:
                v.dfs_fim = m.sem_zero(v.dfs_fim - desnivel)
            for t in v.secoes_trecho:
                if "dfs" in t:
                    t["dfs"] = m.sem_zero(t["dfs"] - desnivel)
            m.relatorio.usar(*reta.pecas)
            pav.vigas.append(v)
            novas.append(v)
            m.de_viga[v.id] = reta
            m.relatorio.criados[("Viga", CONCRETO)] += 1
        m._pontas(pav, novas)


def _patamar(m, x: Plano, volumes) -> None:
    from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
    pav = chegada(m, x.z)
    n = nivel_auxiliar(m, pav, x.z)
    if n is None:
        for p in x.pecas:
            m.relatorio.deixar(p, "patamar além dos nove níveis auxiliares da planta")
        return
    for p in x.pecas:
        volumes[p.guid] += x.area.area * x.espessura if len(x.pecas) == 1 else sum(
            f.ultimo.area * x.espessura for f in m.faixas_de_chegada if f.peca is p)
    area = x.area
    if not n:                                                    # na cota da planta, o que a laje dela já cobre não se repete
        area = area.difference(unary_union([Polygon(q.contorno).buffer(5e-3) for q in pav.lajes if not q.nivel_auxiliar and not q.rampa]))
    vigas = [v for v in pav.vigas if v.nivel_auxiliar == n]
    for q in gm._poligonos(area):
        if q.area < 0.05:
            continue
        contorno = _ate_as_vigas(q, vigas, m.linhas_dos_muros(pav, x.z), [d for d in m.secoes_no_nivel(pav)] if n == 0 else [])
        usados = [lj.nome for lj in pav.lajes]
        curto = len(x.pecas) == 1 and x.pecas[0].papel not in (ESCADA, RAMPA) and m.nome_curto(x.pecas[0].nome)
        nome = x.pecas[0].nome if curto and x.pecas[0].nome not in usados else proximo_titulo(padrao_do_tipo([], "Laje"), usados)
        pav.lajes.append(el.Laje(nome=nome, contorno=[(round(a, 4), round(b, 4)) for a, b in contorno], espessura=round(x.espessura, 3),
                                 nivel_auxiliar=n, rebaixo=0.0 if n else m.sem_zero(pav.cota - x.z), patamar=True))
        m.relatorio.criados[("Patamar", CONCRETO)] += 1
    m.relatorio.usar(*x.pecas)


def _ate_as_vigas(area: Polygon, vigas, muros, secoes) -> list[tuple[float, float]]:
    """O contorno com cada lado que encosta numa viga, num muro ou num pilar levado até o eixo dela (nos outros, fica a borda do patamar)."""
    from estructo.bim.edificio_ifc_montagem import _sem_alinhados
    pontos = [np.array(q) for q in _sem_alinhados(area)]
    if not Polygon(pontos).exterior.is_ccw:
        pontos.reverse()
    eixos = [(np.array(a), np.array(b), v.b / 2) for v in vigas for a, b in itertools.pairwise(v.pontos)]
    eixos += [(np.array(a), np.array(b), t / 2) for linha, t in muros for a, b in itertools.pairwise(linha.coords)]
    n = len(pontos)
    retas = []
    for k in range(n):
        a, b = pontos[k], pontos[(k + 1) % n]
        u = (b - a) / max(np.hypot(*(b - a)), 1e-9)
        normal = np.array([u[1], -u[0]])                          # para fora
        desloca = 0.0
        for p, q, meia in eixos:
            w = (q - p) / max(np.hypot(*(q - p)), 1e-9)
            if abs(u[0] * w[1] - u[1] * w[0]) > 0.05:
                continue
            d = float(((p + q) / 2 - a) @ normal)
            sa, sb = sorted((float((p - a) @ u), float((q - a) @ u)))
            if -meia - ENCOSTA <= d <= meia + ENCOSTA and min(sb, np.hypot(*(b - a))) - max(sa, 0.0) > 0.5 * np.hypot(*(b - a)) and abs(d) > abs(desloca):
                desloca = d
        retas.append((a + normal * desloca, u))
    saida = []
    for k in range(n):
        (p, u), (q, w) = retas[k - 1], retas[k]
        det = u[0] * w[1] - u[1] * w[0]
        saida.append(tuple(q if abs(det) < 1e-6 else p + u * float(((q - p)[0] * w[1] - (q - p)[1] * w[0]) / det)))
    novo = Polygon(saida)
    return _sem_alinhados(novo) if novo.is_valid and novo.area > 0.5 * area.area else [tuple(q) for q in pontos]


def _no_nivel(m, z: float, perto) -> tuple[float, object]:
    """(cota, o patamar ou o pavimento) do piso em que a ponta do lance ou da rampa chega; a própria cota e None quando não há piso."""
    for q in sorted(m.patamares_lidos, key=lambda q: abs(q.z - z)):
        if abs(q.z - z) <= NO_PISO and q.area.distance(perto) < 0.30:
            pav = chegada(m, q.z)
            return (pav.cota if abs(pav.cota - q.z) <= RENTE else q.z), q
    pav = min(m.e.pavimentos, key=lambda p: abs(p.cota - z))
    return (pav.cota, pav) if abs(pav.cota - z) <= NO_PISO else (z, None)


def _escada(m, x: Lance, nome: str, titulo: str, volumes) -> None:
    from estructo.modelo import escadas as esc
    c_pe, piso_de_baixo = (x.z_pe, x) if x.de_patamar else _no_nivel(m, x.z_pe, Point(x.pe))
    c_topo, piso_de_cima = _no_nivel(m, x.z_topo, Point(x.topo))
    pav = chegada(m, c_topo)
    e = el.Escada(nome=nome, pontos=[tuple(round(float(c), 4) for c in q) for q in (x.pe, x.topo)], largura=round(x.largura, 3), espessura=round(x.espessura, 3),
                  piso=round(x.piso, 4), desnivel_inicio=m.sem_zero(pav.cota - c_pe), desnivel_fim=m.sem_zero(pav.cota - c_topo), tipo=x.tipo)
    primeiro, ultimo = x.z_primeiro - c_pe, c_topo - x.z_ultimo
    espelho = (x.z_ultimo - x.z_primeiro) / (x.n - 2) if x.n > 2 else x.espelho            # o médio dos do meio: a conta fecha com as camadas
    if x.irregular:
        m.relatorio.diferentes[IRREGULAR].append(f"{pav.nome} {nome}")
    if x.n > 2 and max(abs(primeiro - espelho), abs(ultimo - espelho)) > esc.TOL_DESNIVEL:
        # os espelhos dos extremos saem diferentes porque o revestimento do piso não é o dos degraus (D-116)
        e.espelho = round(espelho, 5)
        e.camada_degraus = max(0.0, round(espelho - primeiro, 5), round(ultimo - espelho, 5))
        e.camada_pe = max(0.0, round(primeiro - espelho + e.camada_degraus, 5))
        e.camada_topo = max(0.0, round(espelho - ultimo + e.camada_degraus, 5))
        m.relatorio.diferentes[REVESTIDA].append(f"{pav.nome} {nome}")
    else:
        e.espelho = round((c_topo - c_pe) / x.n, 6)
    volumes[x.peca.guid] += esc.volume(e)
    solto = []
    for extremo, ponto, z, piso in (("Início", x.pe, c_pe, piso_de_baixo), ("Fim", x.topo, c_topo, piso_de_cima)):
        apoio = _apoio(m, pav, ponto, z, extremo)
        if apoio is not None:
            e.apoios.append(apoio)
        elif piso is None or (isinstance(piso, Pavimento) and piso is not m.e.pavimentos[0]):
            solto.append(extremo)
    if solto:
        m.relatorio.diferentes[SEM_APOIO].append(f"{pav.nome} {nome}")
    if x in m.faixas_de_chegada:
        m.relatorio.diferentes[FAIXA].append(f"{pav.nome} {nome}")
    pav.escadas.append(e)
    m.relatorio.usar(x.peca)
    m.relatorio.criados[("Escada", CONCRETO)] += 1


def _apoio(m, pav: Pavimento, ponto, z: float, extremo: str) -> el.ApoioEscada | None:
    """A viga, o muro ou a laje em que a ponta do lance apoia (D-1174). O patamar não conta: a análise o liga sozinha."""
    q, achados = Point(ponto), []
    for p in m.e.pavimentos:
        desnivel = {n.numero: n.desnivel for n in p.niveis_auxiliares}
        for v in p.vigas:
            topo = p.cota - desnivel.get(v.nivel_auxiliar, 0.0) - v.dfs
            d = LineString(v.pontos).distance(q)
            if v.dfs_fim is None and abs(topo - z) <= APOIO_Z and d <= v.b / 2 + APOIO_XY:
                achados.append((d, el.ApoioEscada(v.id, "Viga", extremo)))
        for muro, linha, t in m.muros_de.get(p.id, ()):
            if abs(p.cota - muro.dfs - z) <= APOIO_Z and linha.distance(q) <= t / 2 + APOIO_XY:
                achados.append((linha.distance(q), el.ApoioEscada(muro.id, "Muro", extremo)))
    if achados:
        return min(achados, key=lambda a: a[0])[1]
    if extremo == "Fim" or m.e.modelo_estrutural == "VI":
        for lj in pav.lajes:
            if not lj.patamar and not lj.rampa and abs(pav.cota - lj.rebaixo - z) <= APOIO_Z and Polygon(lj.contorno).distance(q) <= APOIO_Z:
                return el.ApoioEscada(lj.id, "Laje", extremo)
    return None


def _rampa(m, x: TrechoDeRampa, volumes) -> None:
    from estructo.modelo import rampas_lancamento as rl
    from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
    c_topo, _onde = _no_nivel(m, x.z_topo, Polygon(x.contorno))
    c_pe, base = _no_nivel(m, x.z_pe, LineString(x.contorno[:2]))
    pav = chegada(m, c_topo)
    pe_fora = isinstance(base, Pavimento) and base is not pav
    d_pe, d_topo = m.sem_zero(pav.cota - c_pe), m.sem_zero(pav.cota - c_topo)
    contorno = x.contorno
    com_vigas = [v for v in pav.vigas if v.dfs_fim is not None and any(_acompanha(a, c, LineString(v.pontos), v.b) for a, c in _lados(x))]
    try:
        if com_vigas:                                            # D-1673: com vigas inclinadas nos lados, a laje vai até o eixo delas
            raise ValueError
        contorno, _ligadas = rl.ligar_pontas(pav, contorno, None if pe_fora else d_pe, d_topo)
        rampa = rl.desniveis(contorno, d_pe, d_topo)
    except ValueError:                                           # o contorno que não fecha um plano só fica como no arquivo
        nivel = lambda v: pav.cota - next((n.desnivel for n in pav.niveis_auxiliares if n.numero == v.nivel_auxiliar), 0.0) - v.dfs
        das_pontas = [v for v in pav.vigas if v.dfs_fim is None and min(abs(nivel(v) - c_pe), abs(nivel(v) - c_topo)) <= RENTE]
        contorno = _ate_as_vigas(Polygon(x.contorno), [*com_vigas, *das_pontas], [], [])
        rampa = [m.sem_zero(pav.cota - (x.plano[0] * a + x.plano[1] * b + x.plano[2])) for a, b in contorno]
    usados = [lj.nome for lj in pav.lajes]
    nome = x.peca.nome if m.nome_curto(x.peca.nome) and x.peca.nome not in usados else proximo_titulo(padrao_do_tipo([], "Laje"), usados)
    laje = el.Laje(nome=nome, contorno=[(round(a, 4), round(b, 4)) for a, b in contorno], espessura=round(x.espessura, 3), rampa=rampa, rampa_apoiada=[pe_fora, False])
    try:
        rl._conferir_lugar(pav, laje)
    except ValueError as erro:
        m.relatorio.avisos.append(f"{pav.nome} {nome}: {erro}")
    if not com_vigas:
        m.rampas_lancadas.append((pav, laje))
    pav.lajes.append(laje)
    volumes[x.peca.guid] += Polygon(x.contorno).area * x.espessura * math.hypot(1.0, *x.plano[:2])
    m.relatorio.usar(x.peca)
    m.relatorio.criados[("Rampa", CONCRETO)] += 1
