"""Rampa de escada sem vigas inclinadas (laje «INC» sem «LANCE» do TQS) ligada aos patamares dela. Sem Qt.

D-2880 (24/12/2026, OBRA-7, L8001 'R1' e L8003 'R3' do 03-TOPO-FUND2). A D-1673 pôs a rampa como laje plana na grelha da
planta, o que vale quando ela tem vigas inclinadas nos lados (OBRA-4). Com os lados livres, a rampa do TQS desce do
patamar ao pé: no FOR0003M.GRE as barras dela são inclinadas e chegam aos mesmos nós dos patamares («PAX» 3 e 1), e o
pé apoia na viga fictícia. No Estructo os patamares são níveis auxiliares, cada um com a sua grelha (K.9a2), e a rampa
ficava solta deles, pendurada na quina de um pilar (−65 mm na grelha, −1,79 m no pórtico, só com o peso próprio).

Aqui: os patamares encostados nas pontas da rampa, na cota da ponta, e as vigas e lajes do mesmo nível ligadas a eles
passam à grelha da planta (`grupo`), com a rampa em projeção horizontal; a ponta sobre viga fictícia é apoio em Z
(`pontas_apoiadas`); no pórtico em Modelo VI os nós vão à cota de verdade (`cotas`) e as barras ficam inclinadas."""
from __future__ import annotations

import math

from estructo.geometria import poligonos as pg
from estructo.modelo import desnivel_do_nivel
from estructo.modelo import pavimento_tipo as pt

MOTIVO_APOIO_RAMPA = "apoio_rampa_grelha"       # a ponta da rampa sobre a viga fictícia do TQS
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


def desnivel_no_ponto(r, x: float, y: float) -> float:
    """Desnível da rampa no ponto da planta (plano pelas duas pontas), positivo para baixo como o DFS."""
    return _no_plano(extremos(r), x, y)


def _no_plano(e, x: float, y: float) -> float:
    (a, da), (b, db) = e
    ux, uy = b[0] - a[0], b[1] - a[1]
    return da + (db - da) * ((x - a[0]) * ux + (y - a[1]) * uy) / (ux * ux + uy * uy)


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


def grupo(edificio, pavimento_id: str, ocorrencia: int = 1) -> dict[str, int]:
    """{id: nível auxiliar} das lajes e vigas de nível auxiliar que entram na grelha da planta com as rampas dela. O
    grupo que fica por cima ou por baixo de outra laje da planta não entra (uma grelha só não separa as duas cotas)."""
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    if not any(getattr(x, "rampa", None) for x in pav.lajes) or not pav.niveis_auxiliares:
        return {}
    from estructo.analitico import escadas as ae
    soltos = ae.patamares_soltos(edificio, pavimento_id, ocorrencia)
    lajes = [r for r in (pt.ler(x, pavimento_id, ocorrencia) for x in pav.lajes) if len(r.contorno) >= 3 and r.id not in soltos]
    da_planta = [_contorno(r) for r in lajes if not _nivel(r)]
    partes: dict[int, dict[str, list]] = {}
    for r in lajes:
        if _nivel(r):
            partes.setdefault(_nivel(r), {})[r.id] = [_contorno(r)]
    patamares = {n: set(d) for n, d in partes.items()}
    for v in pav.vigas:
        r = pt.ler(v, pavimento_id, ocorrencia)
        if _nivel(r) and len(r.pontos) >= 2:
            partes.setdefault(_nivel(r), {})[r.id] = _faixa([tuple(map(float, q[:2])) for q in r.pontos], float(r.b))
    saida: dict[str, int] = {}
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
                if any(pg.area_comum(p, q) > AREA_COMUM for i in ligados & patamares[n] for p in partes[n][i] for q in da_planta):
                    continue
                saida.update(dict.fromkeys(ligados, n))
    return saida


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


def grelha_da_ponta(edificio, alvo, linha):
    """A grelha (planta, ocorrência, nível) da ponta de escada: a da planta quando ela chega num elemento do grupo."""
    if alvo is None or not alvo[2]:
        return alvo
    do_grupo = grupo(edificio, alvo[0], alvo[1])
    if alvo[2] not in do_grupo.values():
        return alvo
    from estructo.analitico.escadas import _dist_poligono
    pav = next(p for p in edificio.pavimentos if p.id == alvo[0])
    for x in (*pav.lajes, *pav.vigas):
        if do_grupo.get(x.id) != alvo[2]:
            continue
        r = pt.ler(x, alvo[0], alvo[1])
        partes = [_contorno(r)] if hasattr(r, "contorno") else _faixa([tuple(map(float, q[:2])) for q in r.pontos], float(r.b))
        if any(_dist_poligono(p, list(linha)) <= TOL_PLANTA for p in partes):
            return (alvo[0], alvo[1], 0)
    return alvo


def pontas_apoiadas(r) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """[(ponto no meio da ponta, direção da rampa)] das pontas sobre viga fictícia."""
    e = extremos(r)
    if not e:
        return []
    comp = math.dist(e[0][0], e[1][0])
    d = ((e[1][0][0] - e[0][0][0]) / comp, (e[1][0][1] - e[0][0][1]) / comp)
    return [(p, d) for (p, _z), apoiada in zip(e, getattr(r, "rampa_apoiada", None) or ()) if apoiada]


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
