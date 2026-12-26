"""AS.4s: o canto da treliça de banzo em perfil I, com a chapa de topo e a chapa de nó na mesma análise (D-4063), em peças, parafusos e soldas de `ligacao_mef`. Sem Qt.

O banzo chega inclinado à mesa do montante ou pilar e se prende nela com a chapa de topo parafusada, como no joelho sem mísula. No canto embaixo dele, a chapa de nó no
plano das almas se solda nos dois perfis e recebe as barras. Como o joelho, o apoio fica no eixo Z, com a mesa ligada para +X.

Em `Parametros`: `viga` é o banzo; `pilar`, o apoio; `t_chapa` e `furos`, os da chapa de topo; `t_tala`, `furos_mesa`, `entre_furos`, `ponta`, `cobre` e `folga`, os da chapa
de nó; `altura_chapa`, o menor pé dela em cada perfil. Cada caso traz os seis esforços do banzo e, depois deles, o N de cada uma das `diagonais`."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca
from estructo.aco.ligacao_tipos import CHAPA_DE_NO, MESAS_DO_PILAR, Barra, Diagonal, Parametros, X, Y, Z

FRESTA = 0.002                                              # m, da chapa de topo à chapa de nó, como na macro do 3D (D-4060)
ALEM_DA_CHAPA = 0.060                                       # m, quanto a chapa de nó segue no apoio além da de topo
DO_BANZO = 6                                                # os primeiros valores de cada caso


def _joelho(p: Parametros) -> Parametros:
    return replace(p, tipo=lt.JOELHO, diagonais=[], casos={c: tuple(v[:DO_BANZO]) for c, v in p.casos.items()})


def _no(p: Parametros) -> Parametros:
    """A parte da chapa de nó, como as funções da treliça a leem."""
    return replace(p, viga=None, portico=None, t_chapa=p.t_tala, furos=p.furos_mesa, casos={c: tuple(v[DO_BANZO:]) for c, v in p.casos.items()})


def _embaixo(c: po._Chega) -> tuple[np.ndarray, np.ndarray]:
    """(ponto, direção) da face de baixo do banzo, no plano das almas."""
    face = po._fora(c.barra.secao)[3]
    return c.em(c.x0, face), c.u


def _conferir(p: Parametros) -> None:
    q = p.portico
    if q is None:
        raise LigacaoInvalida("falta a inclinação do banzo")
    if q.chapa != po.VERTICAL or not q.parafusada or q.misula != po.NENHUMA or q.fim != po.RETO:
        raise LigacaoInvalida("no canto da treliça, o banzo chega à mesa do apoio com a chapa de topo parafusada, sem mísula, e o apoio termina reto acima dela")
    if q.nervura > 0:
        raise LigacaoInvalida("no canto da treliça, a chapa de nó ocupa o lugar da nervura da chapa de topo")
    if iguais := {d.barra.nome for d in p.diagonais} & {p.viga.nome, p.pilar.nome}:
        raise LigacaoInvalida(f"dê outro nome à barra «{iguais.pop()}»: é o do banzo ou o do apoio")
    if not p.diagonais:
        raise LigacaoInvalida("o canto não tem barras na chapa de nó: sem elas, use o joelho de pórtico")
    for d in p.diagonais:
        if d.angulo > q.angulo:
            raise LigacaoInvalida(f"a barra «{d.barra.nome}» fica acima do banzo: a chapa de nó é a do canto embaixo dele")
    if any(len(v) != DO_BANZO + len(p.diagonais) for v in p.casos.values()):
        raise LigacaoInvalida("cada caso tem os seis esforços do banzo e a força de cada barra")


def _barras(p: Parametros, c: po._Chega) -> list[lt._NaChapa]:
    """Cada barra começa no primeiro ponto do eixo em que fica à `folga` da mesa do apoio, do banzo, da chapa de topo e das barras já postas. Os eixos de todas se
    encontram no cruzamento dos eixos do banzo e do apoio."""
    from shapely.geometry import LineString, Polygon
    (e, u), folga, baixo = _embaixo(c), p.folga / 1000, po.limites_da_chapa(_joelho(p), c)[0]
    no = c.z(0.0, 0.0) * Z
    banzo = LineString([tuple((e + k * u)[[0, 2]]) for k in (-lt.VAO, lt.VAO)])
    lado = lambda q: all((np.array(v) - e[[0, 2]]) @ np.array([-u[2], u[0]]) < 0 for v in q.exterior.coords)  # noqa: E731
    topo = Polygon([(c.xf, baixo), (c.x0, baixo), (c.x0, e[2]), (c.xf, e[2])])
    # os limites que não dependem do banzo são os da treliça, com o nó no lugar dele
    soltas = [replace(q, no=q.no - q.no[2] * Z + no) for q in lt._barras_na_chapa(replace(_no(p), no_x=1000 * c.xf), c.xf)]
    postas: list[lt._NaChapa] = []
    borda = lt._borda(p)
    for q in soltas:
        while True:
            corpo, longe = q.contorno(), q.contorno(lt.VAO)
            if lado(corpo) and corpo.distance(banzo) >= folga - 1e-9 and corpo.distance(topo) >= folga - 1e-9 and (not borda or q.contorno(borda=borda).distance(banzo) >= lt.BORDA_ATE_A_FACE) \
                    and all(longe.distance(o.contorno(lt.VAO)) >= folga - 1e-9 for o in postas):
                break
            q.r += 0.0025
            if q.r > lt.VAO / 2:
                raise LigacaoInvalida(f"a barra «{q.diagonal.barra.nome}» não cabe entre o banzo, o apoio e as outras barras: mude o ângulo dela")
        postas.append(q)
    return postas


def _contorno(p: Parametros, c: po._Chega, barras: list[lt._NaChapa]):
    """A chapa de nó no plano (x, z) e os pés dela no apoio e no banzo, em m."""
    from shapely.geometry import MultiPoint, Point, Polygon, box
    (e, u), baixo, pe = _embaixo(c), po.limites_da_chapa(_joelho(p), c)[0], p.altura_chapa / 1000
    comecos = [q.no + q.r * q.u for q in barras]
    zc, ac = float(np.mean([v[2] for v in comecos])), float(np.mean([(v - e) @ u for v in comecos]))
    pontos = [v for q in lt._contorno_da_chapa(_no(p), barras) for v in q.exterior.coords]
    pontos += [(c.xf, zc + k * pe / 2) for k in (-1, 1)] + [tuple((e + (ac + k * pe / 2) * u)[[0, 2]]) for k in (-1, 1)]
    canto = e + (c.xf - e[0]) / u[0] * u
    pontos += [(canto[0], canto[2]), (c.xf, baixo - FRESTA - ALEM_DA_CHAPA), tuple((e + (FRESTA / u[0] + ALEM_DA_CHAPA) * u)[[0, 2]])]
    fora, longe = np.array([-u[2], u[0]]), 10.0
    a, b = (canto + k * longe * u for k in (-1, 1))
    embaixo = Polygon([tuple(a[[0, 2]]), tuple(b[[0, 2]]), tuple(b[[0, 2]] - longe * fora), tuple(a[[0, 2]] - longe * fora)])
    chapa = MultiPoint(pontos).convex_hull.intersection(embaixo).intersection(box(c.xf, -longe, longe, longe))
    chapa = chapa.difference(box(c.xf - 1.0, baixo - FRESTA, c.x0 + FRESTA, longe))
    chapa = max(getattr(chapa, "geoms", [chapa]), key=lambda q: q.area).simplify(1e-4)
    vs = [np.array([x, 0.0, z]) for x, z in chapa.exterior.coords[:-1]]
    no_apoio = sorted((v for v in vs if abs(v[0] - c.xf) < 2e-4), key=lambda v: v[2])
    no_banzo = sorted((v for v in vs if abs(float((v - e)[[0, 2]] @ fora)) < 2e-4), key=lambda v: v[0])
    if len(no_apoio) < 2 or len(no_banzo) < 2 or not chapa.buffer(1e-6).contains(Point(*np.mean(vs, axis=0)[[0, 2]])):
        raise LigacaoInvalida("a chapa de nó não chega ao banzo e ao apoio: mude o ângulo das barras")
    return vs, (no_apoio[0], no_apoio[-1]), (no_banzo[0], no_banzo[-1])


def montar(p: Parametros, g: Ligacao) -> None:
    _conferir(p)
    j, n = _joelho(p), _no(p)
    po._conferir(j)
    c, mesa, embaixo = po.barra_na_chapa(j), f"{p.pilar.nome} {MESAS_DO_PILAR[0]}", f"{p.viga.nome} mesa inferior"
    if c.barra.cone or p.pilar.cone:
        raise LigacaoInvalida("o canto da treliça não aceita perfil de altura variável")
    barras = _barras(p, c)
    vs, no_apoio, no_banzo = _contorno(p, c, barras)
    lim, t = po.limites_da_chapa(j, c), p.t_chapa / 1000
    pontas = po._barra_portante(j, g, p.pilar, c, (min(lim[0], float(no_apoio[0][2])), lim[1]))
    larg = max(b for b, _ in lt._mesas(p.viga.secao)) + 2 * p.sobra_lat / 1000
    po._chapas_de_ligacao(j, g, lim, larg, (po.CHAPA_DE_TOPO,), (c.xf + t / 2,))
    g.contatos.append((mesa, po.CHAPA_DE_TOPO))
    lt._parafusos(p.furos, g, np.zeros(3), Y, Z, -X, (po.CHAPA_DE_TOPO, mesa))
    g.encontro = (p.viga.nome, po.CHAPA_DE_TOPO)
    po._barra_que_chega(j, g, c, po.CHAPA_DE_TOPO, {"aplicacao": c.ao_longo((p.distancia or 0.0) / 1000, 0.0), "esforcos": dict(j.casos)}, ate=float(no_banzo[1][0]))
    g.extremos += pontas
    g.pecas.append(Peca(CHAPA_DE_NO, [np.array(vs)], n.t_chapa / 1000, p.aco_chapa))
    for nome, na, (a, b) in (("no apoio", mesa, no_apoio), ("no banzo", embaixo, no_banzo)):
        po._soldar(p, g, f"{CHAPA_DE_NO}, {nome}", CHAPA_DE_NO, na, a, b, (("esquerda", -Y), ("direita", Y)), p.solda_alma)
    if lt.com_tubos(n):
        lt._tubos_da_trelica(n, g, barras, (no_apoio, no_banzo))
    else:
        lt._barras_da_trelica(n, g, barras)


def comeco_das_barras(p: Parametros) -> list[float]:
    """mm, do encontro dos eixos ao começo de cada barra."""
    return [1000 * q.r for q in _barras(p, po.barra_na_chapa(_joelho(p)))]


def sugerir(banzo: Barra, apoio: Barra, diagonais: list[Diagonal], angulo: float = 0.0) -> Parametros:
    """As medidas usuais do joelho sem mísula, na chapa de topo, e as do nó de treliça, na de nó. Não é dimensionamento."""
    p = po.sugerir(lt.JOELHO, banzo, apoio, po.Portico(angulo=angulo, misula=po.NENHUMA, tampa=0.0, sobra_pilar=0.0))
    p.enrijecedores = 0.0
    no = lt._sugerir_trelica(apoio, diagonais)
    p = replace(p, tipo=lt.CANTO, diagonais=diagonais, t_tala=no.t_chapa, furos_mesa=no.furos, entre_furos=no.entre_furos, ponta=no.ponta, cobre=no.cobre, folga=no.folga,
                solda_alma=max(p.solda_alma, no.solda_alma))
    p.altura_chapa = 100.0
    return p
