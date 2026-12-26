"""MET.20k: o concreto da fundação lançada sob a placa de base do pilar metálico (D-3551). Sem Qt.

A calculadora confere a base sobre um bloco retangular alinhado com o pilar. Aqui sai o retângulo que cabe no topo plano da sapata, do bloco ou do
tubulão em volta do pé, com o pilar fora do centro quando ele está fora, mais a altura e o fck.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import ligacao_tipos as lt

LONGE = 5000.0                   # mm: a face mais longe que isto não muda a conta
PASSOS = 40
MESMO_LUGAR = 1.0                # mm
MESMO_NIVEL = 5.0                # mm
SOBRA = 100.0                    # mm de concreto embaixo do chumbador que se sugere
CAMPOS = ("bloco_x", "bloco_y", "bloco_dx", "bloco_dy", "bloco_h", "fck")


@dataclass(frozen=True)
class Concreto:
    """`margens`: do eixo do pilar às faces, na direção da alma (+x e −x da calculadora) e na das mesas (+y e −y), em mm. `abaixo`: do pé do pilar ao
    topo do concreto."""
    nomes: tuple[str, ...]
    margens: tuple[float, float, float, float]
    altura: float
    fck: float
    abaixo: float = 0.0
    fundacao: str = ""                                      # o id dela; vazio no que junta várias

    def campos(self) -> dict[str, float]:
        """Como a calculadora os recebe."""
        a, b, c, d = self.margens
        return dict(zip(CAMPOS, (a + b, c + d, (a - b) / 2, (c - d) / 2, self.altura, self.fck)))


# --- a leitura ----------------------------------------------------------------------------------------------------------
def sob_o_pe(edificio, ident: str, pe, alma) -> tuple[Concreto | None, str]:
    """(o concreto sob a peça `ident`, por que não serve). `pe` em m; `alma`: a direção da alma do perfil. (None, "") sem fundação lançada."""
    from estructo.modelo.conjuntos_metalicos import banzos_na_fundacao
    from estructo.modelo import sapatas as sm
    dono = banzos_na_fundacao(edificio).get(ident, ident)
    achado = next(((pav, f) for pav in edificio.pavimentos if (f := sm.fundacao_do_pilar(pav, dono)) is not None), None)
    if achado is None:
        return None, ""
    pav, f = achado
    if (va := sm.viga_por_cima(pav, f)) is not None:
        contorno, altura, abaixo = _topo_da_viga(edificio, pav, va, f), float(va.h), float(va.desnivel_topo)
    else:
        contorno, altura, abaixo = _topo(edificio, pav.id, f), float(getattr(f, "altura", None) or f.comprimento), float(f.desnivel_topo)
    nome = f.nome if va is None else va.nome
    x = np.array(alma, float)[:2]
    x = x / np.linalg.norm(x)
    y = np.array([-x[1], x[0]])                                                          # Z × X, com Z para cima
    topo = [(1000 * float(w @ x), 1000 * float(w @ y)) for w in (np.array(q, float)[:2] - np.array(pe, float)[:2] for q in contorno)]
    margens = _margens(topo)
    if margens is None:
        return None, f"o pilar não está sobre o topo de {nome}"
    # o detalhe da viga alavanca tem um fck só, o da sapata de divisa: vale o menor
    fck = min(float(x.fck if x.fck is not None else edificio.fck_fundacoes) for x in (f, va and sm.sapata_do(pav, va.sapata_divisa)) if x is not None)
    return Concreto((nome,), margens, math.floor(1000 * altura + 1e-6), fck, 1000 * abaixo, f.id), ""


def _topo_da_viga(edificio, pav, va, f) -> list[tuple[float, float]]:
    """m, na planta: a faixa da viga, da borda de trás da sapata de divisa à borda de fora da fundação do equilíbrio. Na viga inclinada em relação a elas, as bordas
    cortam a faixa em diagonal: não há concreto além da divisa."""
    from shapely.geometry import Polygon

    from estructo.modelo import sapatas as sm
    eixo = sm.eixo_da_viga_alavanca(edificio, pav, va)
    if eixo is None:
        return _topo(edificio, pav.id, f)
    a, b = np.array(eixo[0], float), np.array(eixo[1], float)
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array([-d[1], d[0]])
    longe = LONGE / 1000
    p0, p1, m = a - longe * d, b + longe * d, n * float(va.b) / 2
    topo = Polygon([p0 - m, p1 - m, p1 + m, p0 + m])
    for ponta, sentido, s in ((a, -1.0, sm.sapata_do(pav, va.sapata_divisa)), (b, 1.0, sm.fundacao_do_equilibrio(pav, va))):
        # cada borda da fundação voltada para fora da viga corta o que passa dela; sem fundação, a viga acaba no eixo do pilar
        bordas = [(ponta, sentido * d)] if s is None else _bordas(_contorno(s), sentido * d)
        for q, fora in bordas:
            t = np.array([-fora[1], fora[0]])
            topo = topo.difference(Polygon([q - 9 * longe * t, q + 9 * longe * t, q + 9 * longe * (t + fora), q + 9 * longe * (fora - t)]))
    return [tuple(q) for q in topo.exterior.coords[:-1]]


def _bordas(contorno, sentido) -> list[tuple[np.ndarray, np.ndarray]]:
    """[(ponto, normal para fora)] dos lados do contorno que olham para `sentido`."""
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    q = np.array(orient(Polygon(contorno)).exterior.coords)
    lados = [(p, np.array([v[1], -v[0]]) / np.linalg.norm(v)) for p, v in zip(q, np.diff(q, axis=0)) if np.linalg.norm(v) > 1e-9]
    return [(p, fora) for p, fora in lados if fora @ sentido > 1e-6]


def _contorno(f) -> list[tuple[float, float]]:
    from estructo.modelo import blocos, tubuloes
    from estructo.modelo.elementos import Tubulao
    return tubuloes.contorno_na_planta(f) if isinstance(f, Tubulao) else blocos.contorno_na_planta(f)


def _topo(edificio, pavimento_id: str, f) -> list[tuple[float, float]]:
    """m, na planta: na sapata chanfrada, só a parte plana."""
    from estructo.modelo import blocos, sapatas, tubuloes
    from estructo.modelo.elementos import Sapata, Tubulao
    if isinstance(f, Tubulao):
        return tubuloes.contorno_na_planta(f)
    if isinstance(f, Sapata) and (plano := sapatas.plataforma(edificio, pavimento_id, f)) is not None:
        u0, u1, v0, v1 = plano
        return [blocos.para_planta(f, q) for q in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
    return blocos.contorno_na_planta(f)


def _margens(topo) -> tuple[float, float, float, float] | None:
    """O retângulo em volta da origem, com os lados nos eixos, que cabe em `topo`: primeiro cresce por igual em direção às faces, depois cada lado."""
    from shapely.geometry import LineString, Point, Polygon, box
    poli = Polygon(topo).buffer(0)
    if not poli.contains(Point(0.0, 0.0)):
        return None
    fora = poli.buffer(0.01)
    ate = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        raio = poli.intersection(LineString([(0, 0), (LONGE * dx, LONGE * dy)]))
        partes = [q for q in getattr(raio, "geoms", (raio,)) if q.length > 0 and q.distance(Point(0, 0)) < 1e-6]
        ate.append(max((q.length for q in partes), default=0.0))
    cabe = lambda m: fora.contains(box(-m[1], -m[3], m[0], m[2]))  # noqa: E731

    def maior(com) -> list[float]:
        if cabe(com(1.0)):
            return com(1.0)
        a, b = 0.0, 1.0
        for _ in range(PASSOS):
            k = (a + b) / 2
            a, b = (k, b) if cabe(com(k)) else (a, k)
        return com(a)
    m = maior(lambda k: [k * v for v in ate])
    for i in range(4):
        m = maior(lambda k, m=m, i=i: [v + k * (ate[i] - v) if j == i else v for j, v in enumerate(m)])
    m = [float(math.floor(v + 1e-3)) for v in m]
    return tuple(m) if min(m) > 0 else None


def juntos(concretos) -> Concreto | None:
    """O que vale para todas as bases do grupo: de cada medida, a menor. Os pés sem fundação lançada não contam."""
    dos = [c for c in concretos if c is not None]
    if not dos:
        return None
    return Concreto(tuple(sorted({n for c in dos for n in c.nomes})), tuple(min(v) for v in zip(*(c.margens for c in dos))),
                    min(c.altura for c in dos), min(c.fck for c in dos), max((c.abaixo for c in dos), key=abs))


# --- na calculadora -----------------------------------------------------------------------------------------------------
def sugerir(p: lt.Parametros, c: Concreto) -> lt.Parametros:
    """`p` sobre o concreto `c`, com o chumbador da Tabela 18 se ele cabe na altura; senão, o químico, que é o mais curto."""
    for tipo in (anc.NBR8800, anc.QUIMICO):
        q = replace(p, furos=replace(p.furos))
        lt.ancorar(q, tipo)
        if q.embutimento + (150.0 if tipo == anc.NBR8800 else SOBRA) <= c.altura:
            return replace(q, **c.campos())
    return replace(p, **c.campos())


def por_na_entrada(entrada: dict, c: Concreto) -> None:
    """Os campos do bloco na entrada guardada; só mexe no que mudou, para o resultado continuar valendo."""
    for campo, v in c.campos().items():
        if abs(entrada.get(campo, 0.0) - v) > 1e-6:
            entrada[campo] = v


def mudou(entrada: dict, c: Concreto) -> str:
    """O que a fundação tem de menos que o concreto da conta; vazio quando o resultado ainda serve."""
    nome = " e ".join(c.nomes)
    if abs(c.abaixo) > MESMO_NIVEL:
        return f"o topo de {nome} está a {abs(c.abaixo) / 10:.0f} cm {'abaixo' if c.abaixo > 0 else 'acima'} do pé do pilar"
    v = {k: float(entrada.get(k, 0.0)) for k in CAMPOS}
    usadas = [v[lado] / 2 + s * v[d] for lado, d in (("bloco_x", "bloco_dx"), ("bloco_y", "bloco_dy")) for s in (1, -1)]
    if any(m < u - MESMO_LUGAR for m, u in zip(c.margens, usadas)):
        return f"o topo de {nome} é menor que o concreto do cálculo"
    if c.altura < v["bloco_h"] - MESMO_LUGAR:
        return f"{nome} tem {c.altura / 10:.0f} cm de altura, e o cálculo usou {v['bloco_h'] / 10:.0f} cm"
    if c.fck < v["fck"] - 0.01:
        return f"{nome} tem fck de {c.fck:g} MPa, e o cálculo usou {v['fck']:g} MPa"
    return ""
