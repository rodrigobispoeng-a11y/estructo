"""VI.10e7 (pedido do Eng. Rodrigo, 24/12/2026): a rampa lançada no modelador e os níveis dela. Sem Qt.

A rampa é uma laje com desnível por vértice (`Laje.rampa`, D-2910) e lados livres. Ela pertence à planta onde o topo
chega, como a escada (K.10h); o primeiro lado do contorno é o pé. A ponta cujo nível é da própria planta (a planta ou
um nível auxiliar dela) liga-se ao patamar ou à viga de lá; a que fica noutro pavimento é apoio em linha
(`rampa_apoiada`), e a carga dela vai ao pavimento de baixo pela D-2912.

- D-2916: a ponta a até b/2 + 5 cm do eixo de uma viga do nível dela, ou a até 20 cm da borda de uma laje do nível dela,
  corre pelos lados da rampa até esse eixo ou essa borda; sem isso a rampa desenhada até a face da viga ficava solta.
- D-2917: os níveis do pé e do topo ficam vinculados (`Laje.nivel_inicio` e `nivel_fim`, K.10a): mudou a cota do
  pavimento ou do nível auxiliar, os desníveis dos vértices acompanham, na mesma proporção entre as duas pontas.
- D-2918: a rampa é dona do contorno dela: as vigas vizinhas não a abrem, não a dividem e não a prendem."""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.geometria import poligonos as pg

FOLGA_VIGA = 0.05         # m, além da face da viga (D-2916)
ALCANCE_LAJE = 0.20       # m, da ponta à borda da laje do nível dela (D-2916)
SENO_PARALELO = math.sin(math.radians(5.0))
AREA_SOBREPOSTA = 0.01    # m², a mesma folga de `analitico.rampas.AREA_COMUM`
CASAS = 9


def em_rampa(laje) -> bool:
    """A laje tem desnível por vértice (e um por vértice do contorno)."""
    r = getattr(laje, "rampa", None)
    return bool(r) and len(r) == len(laje.contorno)


# ------------------------------------------------------------------------------------------------- geometria


def retangulo(a, b, alvo) -> list[tuple[float, float]]:
    """Contorno da rampa retangular: o lado do pé a→b e o lado oposto na altura de `alvo` (projetado na normal ao pé)."""
    a, b, alvo = (tuple(map(float, q[:2])) for q in (a, b, alvo))
    largura = math.dist(a, b)
    if largura <= 1e-6:
        raise ValueError("os dois pontos do pé precisam ser distintos")
    nx, ny = -(b[1] - a[1]) / largura, (b[0] - a[0]) / largura
    t = (alvo[0] - a[0]) * nx + (alvo[1] - a[1]) * ny
    if abs(t) <= 1e-6:
        raise ValueError("o topo precisa ficar fora da linha do pé")
    return [a, b, (b[0] + t * nx, b[1] + t * ny), (a[0] + t * nx, a[1] + t * ny)]


def _lado_do_topo(contorno) -> int:
    """Índice k do lado (k, k + 1) do topo: o de meio mais longe da linha do pé (o lado 0), entre os que não o tocam."""
    n = len(contorno)
    a, b = contorno[0], contorno[1]
    largura = math.dist(a, b)
    if n < 4 or largura <= 1e-6:
        raise ValueError("a rampa precisa de pelo menos quatro vértices, com o lado do pé primeiro")

    def longe(k):
        p, q = contorno[k], contorno[(k + 1) % n]
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        return abs((mx - a[0]) * (b[1] - a[1]) - (my - a[1]) * (b[0] - a[0])) / largura
    return max(range(2, n - 1), key=longe)


def desniveis(contorno, d_pe: float, d_topo: float) -> list[float]:
    """Desnível (m, positivo para baixo da planta) de cada vértice: o primeiro lado no pé, o lado mais longe dele no topo e
    os outros no plano que passa pela linha do pé e pelo meio do topo. `ValueError` quando o contorno não serve a um plano só."""
    from estructo.analitico import rampas as ra
    contorno = [tuple(map(float, q[:2])) for q in contorno]
    if d_pe <= d_topo + ra.TOL_VERTICE:
        raise ValueError("o pé da rampa tem de ficar abaixo do topo")
    k, a, b = _lado_do_topo(contorno), contorno[0], contorno[1]

    def longe(x, y):
        return (y - a[1]) * (b[0] - a[0]) - (x - a[0]) * (b[1] - a[1])
    todo = longe((contorno[k][0] + contorno[k + 1][0]) / 2, (contorno[k][1] + contorno[k + 1][1]) / 2)
    if abs(todo) <= 1e-6 * math.dist(a, b):
        raise ValueError("o pé e o topo da rampa estão no mesmo lugar")
    fixos = {0: d_pe, 1: d_pe, k: d_topo, k + 1: d_topo}
    saida = [round(fixos.get(i, d_pe + (d_topo - d_pe) * longe(*q) / todo), CASAS) for i, q in enumerate(contorno)]
    if not ra.pontas(contorno, saida):
        raise ValueError("o contorno não fecha um plano só: o topo tem de ser o lado mais alto, paralelo ao pé")
    return saida


def novos_desniveis(laje, d_pe: float, d_topo: float) -> list[float]:
    """Os desníveis da rampa com as pontas em `d_pe` e `d_topo`, na mesma proporção de antes (D-2917)."""
    baixo, alto = max(laje.rampa), min(laje.rampa)
    if d_pe <= d_topo + 1e-3:
        raise ValueError("o pé da rampa tem de ficar abaixo do topo")
    if baixo - alto <= 1e-9:
        raise ValueError(f"{laje.nome}: a rampa não tem pé e topo")
    return [round(d_topo + (d - alto) / (baixo - alto) * (d_pe - d_topo), CASAS) for d in laje.rampa]


def comprimento(laje) -> float:
    """m, em planta, entre os meios do pé e do topo; 0 sem as duas pontas."""
    from estructo.analitico import rampas as ra
    e = ra.pontas([tuple(q[:2]) for q in laje.contorno], list(laje.rampa))
    return math.dist(e[0][0], e[1][0]) if e else 0.0


# ------------------------------------------------------------------------------------------------- ligação das pontas


def _reta_perto(a, b, p, q, alcance: float) -> float | None:
    """Distância do meio de a–b à reta p–q quando os dois são quase paralelos, a reta está no alcance e os dois têm trecho
    em comum; senão None."""
    la, lp = math.dist(a, b), math.dist(p, q)
    if la <= 1e-6 or lp <= 1e-6:
        return None
    ux, uy = (q[0] - p[0]) / lp, (q[1] - p[1]) / lp
    if abs(((b[0] - a[0]) * uy - (b[1] - a[1]) * ux) / la) > SENO_PARALELO:
        return None
    mx, my = (a[0] + b[0]) / 2 - p[0], (a[1] + b[1]) / 2 - p[1]
    d = abs(mx * uy - my * ux)
    ta, tb = sorted((c[0] - p[0]) * ux + (c[1] - p[1]) * uy for c in (a, b))
    comum = min(tb, lp) - max(ta, 0.0)
    return d if d <= alcance and comum > min(la, lp) / 2 - 1e-6 else None


def _correr(canto, vizinho, p, q):
    """O canto levado, pelo lado da rampa que chega nele, até a reta p–q (fica onde está se o lado é paralelo a ela)."""
    dx, dy = canto[0] - vizinho[0], canto[1] - vizinho[1]
    rx, ry = q[0] - p[0], q[1] - p[1]
    det = dx * ry - dy * rx
    if abs(det) <= 1e-9 * max(1.0, math.hypot(dx, dy) * math.hypot(rx, ry)):
        return canto
    t = ((p[0] - vizinho[0]) * ry - (p[1] - vizinho[1]) * rx) / det
    return (round(vizinho[0] + t * dx, 6), round(vizinho[1] + t * dy, 6)) if t > 1e-6 else canto


def _retas_do_nivel(pav, desnivel: float):
    """[(p, q, alcance, viga ou laje)] dos eixos das vigas e das bordas das lajes planas cujo nível é o da ponta."""
    from estructo.analitico import rampas as ra
    from estructo.modelo import desnivel_do_nivel
    from estructo.modelo import pavimento_tipo as pt

    def no_nivel(x):
        n = ra._nivel(x)
        return abs((desnivel_do_nivel(pav, n) if n else 0.0) - desnivel) <= ra.TOL_COTA
    vigas = [v for v in (pt.ler(x, pav.id, 1) for x in pav.vigas) if no_nivel(v) and len(v.pontos) >= 2]
    lajes = [x for x in (pt.ler(y, pav.id, 1) for y in pav.lajes) if len(x.contorno) >= 3 and not x.rampa and no_nivel(x)]
    saida = [(p, q, float(v.b) / 2 + FOLGA_VIGA, v) for v in vigas for p, q in zip(v.pontos, v.pontos[1:])]
    saida += [(p, q, ALCANCE_LAJE, x) for x in lajes for p, q in zip(x.contorno, [*x.contorno[1:], x.contorno[0]])]
    return saida


def ligar_pontas(pav, contorno, d_pe: float | None, d_topo: float | None):
    """D-2916: (contorno com as pontas levadas à viga ou à laje do nível delas, [nome do elemento do pé, do topo]). A ponta
    com desnível None (apoiada noutro pavimento) não corre. A laje de contorno já na linha conta como ligada; a viga tem
    preferência, porque a laje do patamar vai ao eixo dela."""
    contorno = [tuple(map(float, q[:2])) for q in contorno]
    n, nomes = len(contorno), [None, None]
    k = _lado_do_topo(contorno)
    for i, d, lado in ((0, d_pe, 0), (1, d_topo, k)):
        if d is None:
            continue
        a, b = contorno[lado], contorno[(lado + 1) % n]
        achadas = []
        for p, q, alcance, dono in _retas_do_nivel(pav, d):
            dist = _reta_perto(a, b, p, q, alcance)
            if dist is not None:
                achadas.append((hasattr(dono, "contorno"), dist, p, q, dono.nome))
        if not achadas:
            continue
        _laje, _dist, p, q, nomes[i] = min(achadas, key=lambda x: x[:2])
        antes, depois = contorno[lado - 1], contorno[(lado + 2) % n]
        contorno[lado], contorno[(lado + 1) % n] = _correr(a, antes, p, q), _correr(b, depois, p, q)
    return contorno, nomes


def tem_apoio(pav, laje) -> bool:
    """Alguma ponta da rampa é apoio em linha ou encosta numa viga ou laje do nível dela (C-03)."""
    from estructo.analitico import rampas as ra
    from estructo.analitico.escadas import _dist_poligono
    from estructo.modelo import desnivel_do_nivel
    pontas = ra.extremos(laje)
    if pontas and any(laje.rampa_apoiada or ()):
        return True
    for ponto, d in pontas:
        for x in (*pav.lajes, *pav.vigas):
            n = ra._nivel(x)
            if x.id != laje.id and abs((desnivel_do_nivel(pav, n) if n else 0.0) - d) <= ra.TOL_COTA \
                    and any(_dist_poligono(q, [ponto]) <= ra.TOL_PLANTA for q in ra._partes(x) if len(q) >= 3):
                return True
    return False


def _conferir_lados(pav, laje) -> None:
    """`ValueError` quando os lados da rampa caem em vigas inclinadas: ali a laje acompanha as vigas (D-1673) e o comando é o
    da laje."""
    n, k = len(laje.contorno), _lado_do_topo(laje.contorno)
    lados = [(q, laje.contorno[(i + 1) % n]) for i, q in enumerate(laje.contorno) if i not in (0, k)]
    nomes = [v.nome for v in pav.vigas if getattr(v, "dfs_fim", None) is not None and any(
        _reta_perto(a, b, p, q, float(v.b) / 2 + FOLGA_VIGA) is not None
        for a, b in lados for p, q in zip(v.pontos, v.pontos[1:]))]
    if nomes:
        raise ValueError(f"os lados ficam sobre viga inclinada ({', '.join(nomes)}); use o comando Laje, que acompanha as vigas")


def _conferir_lugar(pav, laje) -> None:
    """`ValueError` quando a rampa ocupa o lugar de outra laje: a da planta (a grelha é uma só) ou, na mesma cota, a de um
    nível auxiliar."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from estructo.analitico import rampas as ra
    from estructo.modelo import desnivel_do_nivel
    dela = Polygon(laje.contorno)
    if not dela.is_valid:
        raise ValueError("contorno inválido (lados cruzados ou repetidos)")
    for x in pav.lajes:
        if len(x.contorno) < 3 or x.id == laje.id or not pg.area_comum(laje.contorno, x.contorno) > AREA_SOBREPOSTA:
            continue
        vazios = [Polygon(f) for f in (*x.furos, *(a.contorno for a in pav.aberturas if a.laje_id == x.id)) if len(f) >= 3]
        area = dela.intersection(Polygon(x.contorno)).difference(unary_union(vazios))
        if area.area <= AREA_SOBREPOSTA:
            continue
        n = ra._nivel(x)
        if not n:
            raise ValueError(f"a rampa entra na {x.nome}, que é da mesma planta; abra o vão da rampa na laje ou acerte o contorno")
        d = desnivel_do_nivel(pav, n)
        cotas = [ra.desnivel_no_ponto(laje, *q[:2]) for q in area.convex_hull.exterior.coords]
        if min(cotas) < d + float(x.espessura) and max(cotas) + float(laje.espessura) > d:
            raise ValueError(f"a rampa entra na {x.nome}, na cota dela; termine a rampa na borda do patamar")


# ------------------------------------------------------------------------------------------------- lançamento


def niveis_do_lancamento(edificio, nivel_inicio, nivel_fim) -> tuple[str, float, float, bool]:
    """(planta da rampa, desnível do pé, desnível do topo, pé noutro pavimento). `nivel_inicio` None = a planta de baixo, como
    na escada (K.10h). `ValueError` se o pé não fica abaixo do topo ou se o desnível muda entre as repetições da planta."""
    from estructo.modelo import escadas as esc
    from estructo.modelo import niveis as nv
    try:
        esc.subidas_do_lancamento(edificio, nivel_inicio, nivel_fim)
    except ValueError as erro:
        raise ValueError(str(erro).replace("a escada nasce", "fica o pé da rampa").replace("onde ela morre", "do topo")
                         .replace("a escada morre", "chega o topo da rampa").replace("escada", "rampa")) from None
    dono = nivel_fim.pavimento
    plano = nv.cota_da_planta(edificio, dono, 1)
    c_pe = plano - esc.desnivel_da_planta_abaixo(edificio, dono) if nivel_inicio is None else nv.cota(nivel_inicio, edificio, dono)
    d_topo = round(plano - nv.cota(replace(nivel_fim, pavimento=None), edificio, dono), nv.CASAS)
    return dono, round(plano - c_pe, nv.CASAS), d_topo, nivel_inicio is None or nivel_inicio.pavimento not in (None, dono)


def montar(edificio, nivel_inicio, nivel_fim, contorno, espessura: float, nome: str = "", cargas=()):
    """(planta, laje em rampa, [elemento do pé, do topo]) pelo contorno (o lado do pé primeiro) e pelos níveis (`NivelVinculado`;
    o de início None = planta de baixo). Nome vazio: o próximo título de laje da planta. `ValueError` com o motivo da recusa."""
    from estructo.modelo import elementos as el
    from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
    dono, d_pe, d_topo, pe_fora = niveis_do_lancamento(edificio, nivel_inicio, nivel_fim)
    pav = next(p for p in edificio.pavimentos if p.id == dono)
    if not espessura or espessura <= 0:
        raise ValueError("informe a espessura da rampa")
    contorno = [tuple(map(float, q[:2])) for q in contorno]
    if pg.problemas_poligono(contorno):
        raise ValueError("contorno inválido (lados cruzados ou repetidos)")
    contorno, ligadas = ligar_pontas(pav, contorno, None if pe_fora else d_pe, d_topo)
    inicio = None if nivel_inicio is None else nivel_inicio if pe_fora else replace(nivel_inicio, pavimento=None)
    laje = el.Laje(nome=nome or proximo_titulo(padrao_do_tipo([], "Laje"), [x.nome for x in pav.lajes]), contorno=contorno,
                   espessura=float(espessura), rampa=desniveis(contorno, d_pe, d_topo), rampa_apoiada=[pe_fora, False],
                   nivel_inicio=inicio, nivel_fim=replace(nivel_fim, pavimento=None), cargas=list(cargas))
    _conferir_lados(pav, laje)
    _conferir_lugar(pav, laje)
    return pav, laje, ligadas


# ------------------------------------------------------------------------------------------------- edição


def mudar(edificio, ident: str, desnivel_pe: float | None = None, desnivel_topo: float | None = None, **campos):
    """`Diferenca` da rampa com o desnível do pé ou do topo trocado (m em relação à planta, positivo para baixo). O valor
    digitado solta o nível vinculado daquela ponta; `nivel_inicio` e `nivel_fim` nos `campos` mandam no valor."""
    from estructo.modelo import comandos as cmd
    tipo, _pav, _k, laje = cmd.localizar(edificio, ident)
    if tipo != "Laje" or not em_rampa(laje):
        raise cmd.ComandoRecusado(f"{getattr(laje, 'nome', ident)} não é uma rampa")
    if desnivel_pe is not None or desnivel_topo is not None:
        d_pe = max(laje.rampa) if desnivel_pe is None else float(desnivel_pe)
        d_topo = min(laje.rampa) if desnivel_topo is None else float(desnivel_topo)
        try:
            campos["rampa"] = novos_desniveis(laje, d_pe, d_topo)
        except ValueError as erro:
            raise cmd.ComandoRecusado(str(erro)) from None
        if desnivel_pe is not None:
            campos.setdefault("nivel_inicio", None)
        if desnivel_topo is not None:
            campos.setdefault("nivel_fim", None)
    return cmd.alterar(edificio, ident, **campos)
