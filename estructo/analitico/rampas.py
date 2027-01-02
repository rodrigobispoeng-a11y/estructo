"""Rampa de escada sem vigas inclinadas (laje «INC» sem «LANCE» do TQS) ligada aos patamares dela. Sem Qt.

D-2910 (24/12/2026, OBRA-7, L8001 'R1' e L8003 'R3' do 03-TOPO-FUND2). A D-1673 pôs a rampa como laje plana na grelha da
planta, o que vale quando ela tem vigas inclinadas nos lados (OBRA-4). Com os lados livres, a rampa do TQS desce do
patamar ao pé: no FOR0003M.GRE as barras dela são inclinadas e chegam aos mesmos nós dos patamares («PAX» 3 e 1), e o
pé apoia na viga fictícia. No Estructo os patamares são níveis auxiliares, cada um com a sua grelha (K.9a2), e a rampa
ficava solta deles, pendurada na quina de um pilar (−65 mm na grelha, −1,79 m no pórtico, só com o peso próprio).

Aqui: os patamares encostados nas pontas da rampa, na cota da ponta, e as vigas e lajes do mesmo nível ligadas a eles
passam à grelha da planta (`grupo`), com a rampa em projeção horizontal; a ponta sobre viga fictícia é apoio em Z
(`pontas_apoiadas`); no pórtico em Modelo VI os nós vão à cota de verdade (`cotas`) e as barras ficam inclinadas."""
from __future__ import annotations

import math
from collections import defaultdict
from itertools import combinations

from estructo.geometria import poligonos as pg
from estructo.modelo import desnivel_do_nivel
from estructo.modelo import pavimento_tipo as pt

MOTIVO_APOIO_RAMPA = "apoio_rampa_grelha"       # a ponta da rampa sobre a viga fictícia do TQS
MOTIVO_APOIO_VIGA_INCLINADA = "apoio_viga_inclinada_grelha"   # D-3127: a ponta da viga inclinada no patamar do nível auxiliar
TOL_COTA = 0.05           # m, entre a ponta da rampa e o nível do patamar (a tolerância das pontas de escada, D-1428)
TOL_PLANTA = 0.05         # m, entre os contornos encostados
TOL_VERTICE = 1e-3        # m, vértices da mesma ponta
TOL_PLANO = 0.05          # m, vértice fora do plano da rampa (o canto cortado da L8001 fica a 4 mm)
AREA_COMUM = 0.01         # m²: acima disso o patamar está por baixo ou por cima de outra laje da planta


def _contorno(r) -> list[tuple[float, float]]:
    return [tuple(map(float, q[:2])) for q in r.contorno]


def _nivel(r) -> int:
    n = getattr(r, "nivel_auxiliar", 0)
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 0


def pontas(contorno, desniveis) -> list[tuple[tuple[float, float], float]]:
    """[(ponto no meio da ponta, desnível)] do pé e do topo, pelos vértices mais baixos e mais altos do contorno; [] quando
    eles não formam uma ponta de cada lado ou os outros vértices não estão no plano das duas (`TOL_PLANO`)."""
    if len(contorno) < 3 or len(desniveis) != len(contorno):
        return []
    baixo, alto = max(desniveis), min(desniveis)
    if baixo - alto <= TOL_VERTICE:
        return []
    saida = []
    for d in (baixo, alto):
        pts = [q for q, x in zip(contorno, desniveis) if abs(x - d) <= TOL_VERTICE]
        a, b = max(((p, q) for p in pts for q in pts), key=lambda c: math.dist(*c))
        if math.dist(a, b) <= TOL_VERTICE:
            return []
        saida.append((((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), d))
    if math.dist(saida[0][0], saida[1][0]) <= pg.TOL or \
            any(abs(_no_plano(saida, *q) - x) > TOL_PLANO for q, x in zip(contorno, desniveis)):
        return []
    return saida


def extremos(r) -> list[tuple[tuple[float, float], float]]:
    """`pontas` da laje já resolvida na ocorrência; [] se ela não é rampa."""
    desniveis = [float(x) for x in getattr(r, "rampa", None) or ()]
    return [] if not desniveis or _nivel(r) else pontas(_contorno(r), desniveis)


def extremos_no_desenho(pav, r, ocorrencia: int = 1) -> list[tuple[tuple[float, float], float]]:
    """`extremos` com a ponta que chega num patamar rebaixado no topo dele. No TQS da OBRA-7 o patamar L103 (PAX 3, 166 cm)
    tem DFS 44: os vértices das rampas ficam a 166, na cota da análise, mas o INC delas termina a 210 = 166 + 44, que é o
    topo do concreto. A análise segue nos vértices, como o TQS (D-2910); o desenho segue o INC (D-2913)."""
    lidas = extremos(r)
    if not lidas:
        return []
    from estructo.analitico.escadas import _dist_poligono
    patamares = [p for p in (pt.ler(x, pav.id, ocorrencia) for x in pav.lajes) if _nivel(p) and len(p.contorno) >= 3]
    saida = []
    for ponto, d in lidas:
        topos = [desnivel_do_nivel(pav, _nivel(p)) + float(p.rebaixo) for p in patamares
                 if abs(desnivel_do_nivel(pav, _nivel(p)) - d) <= TOL_COTA and _dist_poligono(_contorno(p), [ponto]) <= TOL_PLANTA]
        saida.append((ponto, min(topos, key=lambda t: abs(t - d)) if topos else d))
    return saida


def desnivel_no_ponto(r, x: float, y: float) -> float:
    """Desnível da rampa no ponto da planta (plano pelas duas pontas), positivo para baixo como o DFS."""
    return _no_plano(extremos(r), x, y)


def _no_plano(e, x: float, y: float) -> float:
    (a, da), (b, db) = e
    ux, uy = b[0] - a[0], b[1] - a[1]
    return da + (db - da) * ((x - a[0]) * ux + (y - a[1]) * uy) / (ux * ux + uy * uy)


def lajes_sobre_vigas_inclinadas(vigas_eixos, lajes) -> set:
    """D-2019: ids das lajes com aresta do contorno sobre o eixo de duas ou mais vigas inclinadas diferentes (a laje plana
    vizinha encosta numa só) e com laje entre elas (D-2935: a laje plana recortada pela rampa encosta nas duas por
    fora). `vigas_eixos`: [(viga resolvida, eixo)] das inclinadas; `lajes`: [(id, contorno)]."""
    saida = set()
    for ident, contorno in lajes:
        usadas = defaultdict(list)                      # viga inclinada → meios das arestas inteiras do contorno que ela leva
        for a, b in zip(contorno, contorno[1:] + contorno[:1]):
            if math.dist(a, b) <= 0.05:
                continue
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            for k, (r, eixo) in enumerate(vigas_eixos):
                if all(any(pg.distancia_ponto_segmento(q, e0, e1) <= r.b / 2 + 0.02
                           for e0, e1 in zip(eixo, eixo[1:]) if math.dist(e0, e1) > pg.TOL) for q in (a, m, b)):
                    usadas[k].append(m)
        meios = [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for ps, qs in combinations(usadas.values(), 2) for p in ps for q in qs]
        if any(pg.ponto_no_poligono(q, contorno) == pg.DENTRO for q in meios):
            saida.add(ident)
    return saida


def _faixa(pontos, b: float) -> list[list[tuple[float, float]]]:
    saida = []
    for p, q in zip(pontos, pontos[1:]):
        comp = math.dist(p, q)
        if comp > pg.TOL:
            nx, ny = -(q[1] - p[1]) / comp * b / 2, (q[0] - p[0]) / comp * b / 2
            saida.append([(p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny), (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny)])
    return saida


def _perto(partes_a, partes_b) -> bool:
    """Alguma parte de `a` a menos de `TOL_PLANTA` de alguma de `b` (listas de polígonos)."""
    from estructo.analitico.escadas import _dist_poligono
    return any(_dist_poligono(p, [*q, q[0]]) <= TOL_PLANTA or _dist_poligono(q, [p[0]]) <= 0.0 for p in partes_a for q in partes_b)


def _partes(r) -> list[list[tuple[float, float]]]:
    """Os polígonos da laje ou da viga em planta."""
    return [_contorno(r)] if hasattr(r, "contorno") else _faixa([tuple(map(float, q[:2])) for q in r.pontos], float(r.b))


def _pilares_na_planta(edificio, pavimento_id: str) -> list:
    from estructo.geometria.solidos import caixa_do_pilar
    return [list(caixa_do_pilar(p, lance)) for p in edificio.pilares if (lance := p.lance(pavimento_id)) is not None]


def _cruza(partes, outras, pilares, chega=None) -> bool:
    """As duas peças ocupam a mesma área em planta fora dos pilares (vigas de cotas diferentes se encontram no pilar).
    `chega(área em comum)` verdadeiro tira da conta a área em que as duas estão na mesma cota."""
    juntas_ = [(p, q) for p in partes for q in outras if pg.area_comum(p, q) > AREA_COMUM]
    if not juntas_:
        return False
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    secoes = unary_union([Polygon(s) for s in pilares if len(s) >= 3])
    areas = (Polygon(p).intersection(Polygon(q)).difference(secoes) for p, q in juntas_)
    return any(a.area > AREA_COMUM and not (chega and chega(a)) for a in areas)


def _na_cota(r, desnivel: float):
    """Teste da área em comum com a rampa `r`: ela passa pela cota ali dentro. É a rampa que chega na viga da borda do
    patamar (o contorno vai ao eixo da viga) ou que sai dela, e não a que passa por cima ou por baixo."""
    if not extremos(r):
        return None

    def chega(area) -> bool:
        d = [desnivel_no_ponto(r, *q[:2]) - desnivel for q in area.convex_hull.exterior.coords]
        return min(d) <= TOL_COTA and max(d) >= -TOL_COTA
    return chega


def _ler_grupo(edificio, pavimento_id: str, ocorrencia: int) -> tuple[dict[str, int], dict[str, str]]:
    """({id: nível} do grupo, {id da rampa: por que o patamar dela não se junta})."""
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    if not any(getattr(x, "rampa", None) for x in pav.lajes) or not pav.niveis_auxiliares:
        return {}, {}
    from estructo.analitico import escadas as ae
    soltos = ae.patamares_soltos(edificio, pavimento_id, ocorrencia)
    lajes = [r for r in (pt.ler(x, pavimento_id, ocorrencia) for x in pav.lajes) if len(r.contorno) >= 3 and r.id not in soltos]
    vigas = [r for r in (pt.ler(x, pavimento_id, ocorrencia) for x in pav.vigas) if len(r.pontos) >= 2]
    partes: dict[int, dict[str, list]] = {}
    for r in (*lajes, *vigas):
        partes.setdefault(_nivel(r), {})[r.id] = _partes(r)
    nomes, da_planta = {r.id: r.nome for r in (*lajes, *vigas)}, partes.pop(0, {})
    rampas_ = {r.id: r for r in lajes if extremos(r)}
    patamares = {n: {r.id for r in lajes if r.id in d} for n, d in partes.items()}
    pilares = _pilares_na_planta(edificio, pavimento_id)
    saida: dict[str, int] = {}
    recusadas: dict[str, str] = {}
    for r in lajes:
        for ponto, desnivel in extremos(r):
            for n in sorted(patamares):
                if abs(desnivel_do_nivel(pav, n) - desnivel) > TOL_COTA:
                    continue
                novos = {i for i in patamares[n] if i not in saida and ae._dist_poligono(partes[n][i][0], [ponto]) <= TOL_PLANTA}
                ligados = set(novos)
                while novos:
                    novos = {i for i, p in partes[n].items() if i not in ligados and any(_perto(p, partes[n][j]) for j in novos)}
                    ligados |= novos
                chega = {j: _na_cota(x, desnivel_do_nivel(pav, n)) for j, x in rampas_.items()}
                cruzam = sorted((nomes[i], nomes[j]) for i in ligados for j, q in da_planta.items()
                                if _cruza(partes[n][i], q, pilares, chega.get(j)))
                if cruzam:
                    recusadas[r.id] = f"{cruzam[0][1]}, da planta, passa por cima ou por baixo de {cruzam[0][0]}"
                    continue
                saida.update(dict.fromkeys(ligados, n))
    return saida, recusadas


def grupo(edificio, pavimento_id: str, ocorrencia: int = 1) -> dict[str, int]:
    """{id: nível auxiliar} das lajes e vigas de nível auxiliar que entram na grelha da planta com as rampas dela. O
    grupo que fica por cima ou por baixo de uma laje ou viga da planta não entra (uma grelha só não separa as duas cotas)."""
    return _ler_grupo(edificio, pavimento_id, ocorrencia)[0]


def rampas_no_patamar(pav, patamar, menos=()) -> int:
    """Quantas rampas da planta, sem as de id em `menos`, têm uma ponta encostada no patamar, na cota dele."""
    from estructo.analitico.escadas import _dist_poligono
    d0 = desnivel_do_nivel(pav, _nivel(patamar)) if _nivel(patamar) else 0.0
    return sum(any(abs(d - d0) <= TOL_COTA and _dist_poligono(_contorno(patamar), [q]) <= TOL_PLANTA for q, d in extremos(r)) for r in pav.lajes if r.id != patamar.id and r.id not in menos)


def ligacoes_perdidas(edificio, pavimento_id: str, ocorrencia: int = 1) -> dict[str, str]:
    """{id da rampa: motivo} da rampa que a grelha não representa: o patamar que não se junta ou a viga da planta que cruza a
    rampa noutra cota (na grelha plana a rampa apoia nela), e da que tem uma ponta no ar (VI.10e7)."""
    do_grupo, saida = _ler_grupo(edificio, pavimento_id, ocorrencia)
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    for x in pav.lajes:
        r = pt.ler(x, pavimento_id, ocorrencia)
        if not extremos(r):
            continue
        for v in (pt.ler(y, pavimento_id, ocorrencia) for y in pav.vigas):
            if _nivel(v) or len(v.pontos) < 2:
                continue
            for q in _partes(v):
                if pg.area_comum(_contorno(r), q) <= AREA_COMUM:
                    continue
                from shapely.geometry import Polygon
                c = Polygon(_contorno(r)).intersection(Polygon(q)).centroid
                if abs(desnivel_no_ponto(r, c.x, c.y) - float(getattr(v, "dfs", 0.0) or 0.0)) > float(v.h):
                    saida.setdefault(r.id, f"{v.nome} cruza a rampa noutra cota e, na grelha, a rampa apoia nela")
        soltas = _pontas_no_ar(edificio, pav, r, ocorrencia, do_grupo) if r.id not in saida else []
        if soltas:
            saida[r.id] = f"o {' e o '.join(soltas)} não {'encostam' if len(soltas) > 1 else 'encosta'} em viga, laje ou pilar do nível dele"
    return saida


def _pontas_no_ar(edificio, pav, r, ocorrencia: int, do_grupo: dict[str, int]) -> list[str]:
    """["pé", "topo"] das pontas sem apoio em linha que não encostam em nada do que está na grelha da rampa."""
    from estructo.analitico.escadas import _dist_poligono
    e = extremos(r)
    apoiadas = list(getattr(r, "rampa_apoiada", None) or ()) + [False, False]
    livres = [(nome, ponto) for nome, (ponto, _d), ap in zip(("pé", "topo"), e, apoiadas) if not ap]
    if not livres:
        return []
    vizinhos = [q for x in (pt.ler(y, pav.id, ocorrencia) for y in (*pav.lajes, *pav.vigas)) if x.id != r.id
                and (not _nivel(x) or x.id in do_grupo) for q in _partes(x) if len(q) >= 3]
    vizinhos += [q for q in _pilares_na_planta(edificio, pav.id) if len(q) >= 3]
    return [nome for nome, ponto in livres if not any(_dist_poligono(q, [ponto]) <= TOL_PLANTA for q in vizinhos)]


def juntas(edificio, pavimento_id: str, ocorrencia: int = 1) -> frozenset:
    """Os pares {rampa, patamar} que se encontram na ponta da rampa, sem desnível entre os topos."""
    do_grupo = grupo(edificio, pavimento_id, ocorrencia)
    if not do_grupo:
        return frozenset()
    from estructo.analitico.escadas import _dist_poligono
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    lidas = [pt.ler(x, pavimento_id, ocorrencia) for x in pav.lajes]
    return frozenset(frozenset((r.id, p.id)) for r in lidas for ponto, desnivel in extremos(r) for p in lidas
                     if p.id in do_grupo and abs(desnivel_do_nivel(pav, do_grupo[p.id]) - desnivel) <= TOL_COTA
                     and _dist_poligono(_contorno(p), [ponto]) <= TOL_PLANTA)


def nivel_na_grelha(r, do_grupo: dict[str, int]) -> int:
    """O nível da grelha em que o elemento (já resolvido na ocorrência) entra."""
    return 0 if r.id in do_grupo else getattr(r, "nivel_auxiliar", 0)


def grelha_da_ponta(edificio, ponta):
    """A grelha (planta, ocorrência, nível) que leva a carga da ponta de escada (`escadas.PontaEscada`): a da planta quando
    ela chega num elemento do grupo ou quando o nível dela passou inteiro à planta. `ponta.grelha` segue com o nível de
    verdade, que o empuxo da escada especial usa."""
    alvo = ponta.grelha
    if alvo is None or not alvo[2]:
        return alvo
    do_grupo = grupo(edificio, alvo[0], alvo[1])
    if alvo[2] not in do_grupo.values():
        return alvo
    from estructo.analitico.escadas import _dist_poligono, patamares_soltos
    pav = next(p for p in edificio.pavimentos if p.id == alvo[0])
    soltos = patamares_soltos(edificio, alvo[0], alvo[1])
    sobra = False
    for x in (*pav.lajes, *pav.vigas):
        r = pt.ler(x, alvo[0], alvo[1])
        if _nivel(r) != alvo[2] or x.id in soltos:
            continue
        if x.id not in do_grupo:
            sobra = True
        elif any(_dist_poligono(p, list(ponta.pontos)) <= TOL_PLANTA for p in _partes(r)):
            return (alvo[0], alvo[1], 0)
    return alvo if sobra else (alvo[0], alvo[1], 0)


def pontas_apoiadas(r) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """[(ponto no meio da ponta, direção da rampa)] das pontas sobre viga fictícia."""
    e = extremos(r)
    if not e:
        return []
    comp = math.dist(e[0][0], e[1][0])
    d = ((e[1][0][0] - e[0][0][0]) / comp, (e[1][0][1] - e[0][0][1]) / comp)
    return [(p, d) for (p, _z), apoiada in zip(e, getattr(r, "rampa_apoiada", None) or ()) if apoiada]


def pontas_das_vigas_no_patamar(edificio, pavimento_id: str, ocorrencia: int = 1) -> dict[str, list[tuple[float, float]]]:
    """D-3127: {id da viga inclinada da planta: [ponta que chega a uma viga ou laje de nível auxiliar, na cota dela]}."""
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    if not pav.niveis_auxiliares or not any(getattr(v, "dfs_fim", None) is not None for v in pav.vigas):
        return {}
    from estructo.analitico.escadas import _dist_poligono
    lidos = [pt.ler(x, pavimento_id, ocorrencia) for x in (*pav.vigas, *pav.lajes)]
    do_nivel = [(desnivel_do_nivel(pav, _nivel(r)), _partes(r)) for r in lidos
                if _nivel(r) and len(r.contorno if hasattr(r, "contorno") else r.pontos) >= (3 if hasattr(r, "contorno") else 2)]
    saida: dict[str, list[tuple[float, float]]] = {}
    for r in lidos:
        fim = getattr(r, "dfs_fim", None)
        if hasattr(r, "contorno") or fim is None or _nivel(r) or len(r.pontos) < 2 or abs(float(fim) - float(r.dfs)) <= TOL_COTA:
            continue
        for q, d in ((r.pontos[0], float(r.dfs)), (r.pontos[-1], float(fim))):
            ponto = tuple(map(float, q[:2]))
            if any(abs(z - d) <= TOL_COTA and any(_dist_poligono(p, [ponto]) <= TOL_PLANTA for p in partes) for z, partes in do_nivel):
                saida.setdefault(r.id, []).append(ponto)
    return saida


def pes(projeto, edificio) -> list:
    """`pes_do_edificio`, ou [] com o critério `rampa_carga_do_pe` em «Não» (a carga do pé fica fora, como no TQS)."""
    from estructo import criterios as cr
    saida = pes_do_edificio(edificio)
    return saida if saida and cr.valor_efetivo("rampa_carga_do_pe", projeto.criterios, edificio.norma,
                                               edificio=edificio.id).valor == "Sim" else []


def pes_do_edificio(edificio) -> list:
    """D-2912: as pontas sobre viga fictícia como `escadas.PontaEscada`, com metade da rampa cada uma (a leitura dos lances
    de escada, D-114), para a grelha na cota delas."""
    from estructo.analitico import escadas as ae
    com_rampa = [(pav, x) for pav in edificio.pavimentos for x in pav.lajes if getattr(x, "rampa", None)]
    if not com_rampa:
        return []
    grelhas, saida = ae._grelhas(edificio), []
    for pav, laje in com_rampa:
        for inst in edificio.instancias_de(pav.id):
            r = pt.ler(laje, pav.id, inst.indice)
            e = extremos(r)
            for nome, (_meio, d), apoiada in zip(("pé", "topo"), e, getattr(r, "rampa_apoiada", None) or ()):
                if not apoiada:
                    continue
                pts = [q for q, x in zip(_contorno(r), r.rampa) if abs(float(x) - d) <= TOL_VERTICE]
                linha = max(((a, b) for a in pts for b in pts), key=lambda c: math.dist(*c))
                comp = math.dist(e[0][0], e[1][0])
                direcao = ((e[1][0][0] - e[0][0][0]) / comp, (e[1][0][1] - e[0][0][1]) / comp)
                z = inst.cota - d
                p = ae.PontaEscada(laje.id, r.nome, laje.revisao, pav.id, inst.indice, nome, linha, z,
                                   ae._grelha_na_cota(grelhas, z), direcao=direcao, rampa=True)
                if grelha_da_ponta(edificio, p) != (pav.id, inst.indice, 0):       # na própria planta, o apoio já é o dela
                    saida.append(p)
    return saida


def cotas(edificio, pavimento_id: str, ocorrencia: int, g) -> dict[str, float]:
    """{nó da grelha da planta: cota} dos nós da rampa e do grupo dela, para o pórtico em Modelo VI: o plano da rampa, o
    nível do patamar e, no nó de uma viga, a cota da viga. O nó só da planta não sai."""
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    rampas = {r.id: r for r in (pt.ler(x, pavimento_id, ocorrencia) for x in pav.lajes if getattr(x, "rampa", None))
              if extremos(r)}
    if not rampas:
        return {}
    do_grupo = grupo(edificio, pavimento_id, ocorrencia)
    vigas = {v.id for v in pav.vigas}
    donos: dict[str, set] = {}
    for b in g.barras:
        if b.tipo in ("grelha_laje", "grelha_viga") and b.origem:
            for no in (b.no_i, b.no_j):
                donos.setdefault(no, set()).add(b.origem[0].elemento_id)
    saida = {}
    for n in g.nos:
        ids = donos.get(n.id, set())
        if not ids or (ids & vigas) - do_grupo.keys():      # a viga da planta manda no nó
            continue
        patamar = min((do_grupo[i] for i in ids if i in do_grupo), default=None)
        if patamar is not None:
            saida[n.id] = n.z - desnivel_do_nivel(pav, patamar)
        elif ids <= rampas.keys():
            saida[n.id] = n.z - desnivel_no_ponto(rampas[min(ids)], n.x, n.y)
    return saida
