"""Recorte e encontro de chapas de aço (MET.42b, pedido do Eng. Rodrigo de 27/12/2026, «o Advance Steel tem ferramentas desse tipo»): recorte
retangular, redondo, por contorno ou em volta de outra peça, e o lado da chapa em bisel no encontro com outra peça ou em meia-esquadria com outra
chapa. Sem Qt.

O recorte que chega à borda muda o contorno; o que fica no meio vira abertura (`ChapaMetalica.aberturas`). Medidas em m, nos eixos da chapa
aberta; o bisel é o da MET.25m (D-4001), até 60°.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np

from estructo.geometria import chapa_dobrada as cd
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.ajuste_de_pecas import RASANTE, _ate_a_peca, _face, _lado_ate, _para_dentro, _peca, _trechos_ou_chapa, _uni
from estructo.modelo.trabalho_em_chapas import _anel, _bordas_no, _chapa, _mudar, _pronta

CONTORNO_REAL, RETANGULAR = "Contorno da peça", "Retangular"
FORMAS_EM_VOLTA = (CONTORNO_REAL, RETANGULAR)
RENTE, NO_ESQUADRO, MEIA_ESQUADRIA = "Em bisel, rente à peça", "No esquadro", "Meia-esquadria com a outra chapa"
ENCONTROS = (RENTE, NO_ESQUADRO, MEIA_ESQUADRIA)
SEM_BISEL = 0.05                 # °
PONTA_DE_BRACO = math.radians(135)                        # o canto, mesmo chanfrado ou em cordas, vira menos que isso; a ponta de um braço vira 180°
NADA = 1e-7                      # m²: o recorte que não tira nada, e a lasca que não é peça


# --- as formas ----------------------------------------------------------------------------------------------------------
def retangulo(x: float, y: float, largura: float, altura: float, angulo: float = 0.0) -> list[tuple[float, float]]:
    """O retângulo de centro (x, y); `angulo` em graus."""
    if largura <= 0 or altura <= 0:
        raise cm.ComandoRecusado("diga a largura e a altura do recorte")
    c, s = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((-largura / 2, -altura / 2), (largura / 2, -altura / 2), (largura / 2, altura / 2), (-largura / 2, altura / 2))]


def circulo(x: float, y: float, diametro: float, n: int = 48) -> list[tuple[float, float]]:
    if diametro <= 0:
        raise cm.ComandoRecusado("diga o diâmetro do recorte")
    return [(x + diametro / 2 * math.cos(2 * math.pi * k / n), y + diametro / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _com_raio(forma, raio: float, chapa):
    """A forma com os cantos arredondados. O canto que cai fora da chapa, ou na borda dela, fica vivo: ali não há o que arredondar. O raio maior que meia
    largura de um braço do recorte é recusado: sem isso, o braço sumiria."""
    from shapely.geometry import Point
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    if raio <= 0:
        return forma
    saida, raio = [], raio - 1e-6                            # o raio de meia largura certa ainda cabe
    for g in getattr(forma, "geoms", [forma]):
        redonda, p = g.buffer(-raio, join_style="mitre").buffer(raio, quad_segs=9), [np.array(q) for q in orient(g).exterior.coords[:-1]]
        lados = [(p[k] - p[k - 1], p[(k + 1) % len(p)] - p[k]) for k in range(len(p))]
        giros = [math.atan2(u[0] * v[1] - u[1] * v[0], float(u @ v)) for u, v in lados]
        saida.append(redonda)
        tirado = g.difference(redonda.buffer(2e-6))
        for x in getattr(tirado, "geoms", [tirado]):
            if x.is_empty or x.area < 1e-10:
                continue
            perto = [(q, giro) for q, giro in zip(p, giros) if giro > 0.01 and x.distance(Point(q)) < 1e-7]
            ponta = len(perto) > 1 and sum(giro for _q, giro in perto) > PONTA_DE_BRACO
            if ponta or not any(x.hausdorff_distance(Point(q)) <= 1.05 * raio * max(1.0, math.tan(giro / 2)) for q, giro in perto):
                raise cm.ComandoRecusado("o raio não cabe na parte mais estreita do recorte")
            if not any(chapa.contains(Point(q)) and chapa.exterior.distance(Point(q)) > 1e-6 for q, _giro in perto):
                saida.append(x.buffer(5e-6).intersection(g))
    return unary_union(saida)


# --- recortar -----------------------------------------------------------------------------------------------------------
def recortar(edificio, ident: str, contorno, raio: float = 0.0) -> cm.Diferenca:
    """Tira da chapa o que está dentro do `contorno`, nos eixos dela aberta; `raio` (m) nos cantos do recorte."""
    from shapely.geometry import Polygon
    if len(contorno) < 3 or not (g := Polygon(contorno)).is_valid or g.area < NADA:
        raise cm.ComandoRecusado("o contorno do recorte precisa de três pontos ou mais e não pode se cruzar")
    antes = _chapa(edificio, ident)
    return _mudar(edificio, antes, _tirar(edificio, antes, _com_raio(g, raio, Polygon(antes.contorno))), "Recortar")


def recortar_em_volta(edificio, ident: str, outras, folga: float = 0.0, forma: str = CONTORNO_REAL, raio: float = 0.0) -> cm.Diferenca:
    """O recorte para as peças `outras` passarem pela chapa, com `folga` (m) em toda a volta."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    antes = _chapa(edificio, ident)
    if antes.dobras:
        raise cm.ComandoRecusado(f"{antes.nome} é dobrada: recorte antes de dobrar, ou pela medida")
    if forma not in FORMAS_EM_VOLTA:
        raise cm.ComandoRecusado(f"forma: use {', '.join(FORMAS_EM_VOLTA)}")
    if folga < 0:
        raise cm.ComandoRecusado("a folga não pode ser negativa")
    outras = [i for i in dict.fromkeys(outras) if i != ident]
    if not outras:
        raise cm.ComandoRecusado("escolha a peça que passa pela chapa")
    partes, chapa = [], Polygon(antes.contorno, antes.aberturas)
    for i in outras:
        g = silhueta(edificio, antes, i)
        if g.intersection(chapa).area < NADA:
            raise cm.ComandoRecusado(f"{_peca(edificio, i)[1].nome} não passa por {antes.nome}")
        g = g.minimum_rotated_rectangle if forma == RETANGULAR else g
        partes.append(_com_raio(g.buffer(folga, join_style="mitre", mitre_limit=3.0) if folga else g, raio, chapa))
        if raio and g.intersection(chapa).difference(partes[-1]).area > NADA:
            raise cm.ComandoRecusado(f"com esse raio, {_peca(edificio, i)[1].nome} não passa nos cantos: aumente a folga ou diminua o raio")
    return _mudar(edificio, antes, _tirar(edificio, antes, unary_union(partes)), "Recortar")


def _tirar(edificio, antes: ps.ChapaMetalica, forma) -> ps.ChapaMetalica:
    from estructo.geometria.pecas_de_aco import furos_da_chapa
    from shapely.geometry import Polygon
    c, inteira = copy.deepcopy(antes), Polygon(antes.contorno, antes.aberturas)
    if inteira.intersection(forma).area < NADA:
        raise cm.ComandoRecusado(f"o recorte não pega {c.nome}")
    resto = inteira.difference(forma)
    partes = [g for g in getattr(resto, "geoms", [resto]) if g.geom_type == "Polygon" and g.area > NADA]
    if not partes:
        raise cm.ComandoRecusado(f"o recorte tira {c.nome} inteira")
    if len(partes) > 1:
        raise cm.ComandoRecusado(f"o recorte parte {c.nome} em {len(partes)}: divida a chapa antes")
    [g] = partes
    if any(forma.intersects(f.poligono) for f in (cd.aberta(c).faixas if c.dobras else ())):
        raise cm.ComandoRecusado(f"o recorte pega uma dobra de {c.nome}")
    lancados = {tuple(map(float, f[:2])) for f in c.furos}
    for f in furos_da_chapa(edificio, antes):
        d = ps._disco(f)  # noqa: SLF001
        if forma.intersects(d) and (tuple(f[:2]) not in lancados or not forma.contains(d)):
            raise cm.ComandoRecusado(f"o recorte passa por um furo de {c.nome}")
    for o in c.oblongos:
        d = Polygon(cd.oblongo(*o))
        if forma.intersects(d) and not forma.contains(d):
            raise cm.ComandoRecusado(f"o recorte passa por um furo de {c.nome}")
    c.furos = [f for f in c.furos if not forma.contains(ps._disco(f))]  # noqa: SLF001
    c.oblongos = [o for o in c.oblongos if not forma.contains(Polygon(cd.oblongo(*o)))]
    c.escareados = [f for f in c.escareados if not forma.contains(ps._disco(f))]  # noqa: SLF001
    c.contorno, c.aberturas = _anel(Polygon(g.exterior)), [_anel(Polygon(a)) for a in g.interiors if Polygon(a).area > NADA]
    c.bordas, c.biseis = (_bordas_no(antes.contorno, c.contorno, x) for x in (c.bordas, c.biseis))
    return _pronta(c)


def silhueta(edificio, c: ps.ChapaMetalica, ident: str):
    """O que a peça ocupa na espessura da chapa, visto na perpendicular a ela: as arestas da peça entre as duas faces, e o que fica dentro delas."""
    from estructo.geometria.pecas_de_aco import prismas
    from shapely.geometry import LineString
    from shapely.ops import polygonize, unary_union
    R, o, (z0, z1) = np.column_stack([c.u, c.v, c.normal]).astype(float), np.array(c.origem, float), c.faixa
    saida = []
    for w in prismas(edificio, {ident}):
        w = replace(w, vazio=())                             # o tubo passa inteiro, com o que está dentro dele
        linhas = []
        aneis = [np.column_stack([np.full(len(a), s), np.array(a, float)]) @ w.R.T + w.origem for a in w.aberturas for s in (w.s0, w.s1)]          # a chapa com vazio
        dentro = [np.array([a[k - 1], a[k], b[k], b[k - 1]]) for a, b in zip(aneis[::2], aneis[1::2]) for k in range(len(a))]
        for f in (*w.faces, *dentro):
            q = _entre((f - o) @ R, z0, z1)
            linhas += [LineString([a[:2], b[:2]]) for a, b in zip(q, (*q[1:], *q[:1])) if math.dist(a[:2], b[:2]) > 1e-9]
        for g in polygonize(unary_union([x.segmentize(1.0) for x in linhas])) if linhas else ():
            p = g.representative_point()
            if any(b > z0 + 1e-7 and a < z1 - 1e-7 for a, b in w.trechos(c.ponto(p.x, p.y), c.normal)):
                saida.append(g.buffer(1e-7, join_style="mitre"))
    return unary_union(saida).simplify(2e-6) if saida else unary_union([])


def _entre(p: np.ndarray, z0: float, z1: float) -> list[np.ndarray]:
    """O polígono do espaço entre os dois níveis (Sutherland e Hodgman)."""
    q = list(p)
    for nivel, sinal in ((z0, 1.0), (z1, -1.0)):
        novo = []
        for a, b in zip(q, (*q[1:], *q[:1])):
            da, db = sinal * (a[2] - nivel), sinal * (b[2] - nivel)
            if da >= 0:
                novo.append(a)
            if da * db < 0:
                novo.append(a + da / (da - db) * (b - a))
        q = novo
    return q


# --- o encontro ---------------------------------------------------------------------------------------------------------
def encontrar(edificio, ident: str, alvo: str, modo: str = RENTE, lado: int | None = None, folga: float = 0.0) -> cm.Diferenca:
    """Leva um lado da chapa à peça `alvo`: em bisel, rente à face dela, ou no esquadro, com a quina que chega primeiro encostada; ou leva as duas
    chapas à meia-esquadria. `lado`: o da primeira; sem ele, o que está mais perto. `folga` em m, entre as duas faces."""
    if modo not in ENCONTROS:
        raise cm.ComandoRecusado(f"encontro: use {', '.join(ENCONTROS)}")
    if ident == alvo:
        raise cm.ComandoRecusado("escolha duas peças diferentes")
    c = _serve(_chapa(edificio, ident))
    if modo == MEIA_ESQUADRIA:
        if _peca(edificio, alvo)[0] != ps.CHAPA:
            raise cm.ComandoRecusado("a meia-esquadria é entre duas chapas")
        d = _serve(_chapa(edificio, alvo))
        mudadas = [(c, _levado(c, k, p, n, folga / 2)) for c, k, p, n in _meia_esquadria(c, d, lado)]
    else:
        k, ponto, normal = _face_do_alvo(edificio, c, alvo, lado)
        mudadas = [(c, _levado(c, k, ponto, normal, folga, modo == RENTE))]
    alteradas, motivo = [], None
    for antes, depois in mudadas:                            # na meia-esquadria, a que já está no lugar fica como está
        depois = _pronta(depois)
        try:
            alteradas += _mudar(edificio, antes, depois, "Ajustar").alterados
        except cm.ComandoRecusado as recusa:
            motivo = motivo or recusa
    if not alteradas:
        raise motivo
    return cm.Diferenca(f"Ajustar {' e '.join(a.nome for a, _d in mudadas)} no encontro", edificio.id, alterados=tuple(alteradas))


def _serve(c: ps.ChapaMetalica) -> ps.ChapaMetalica:
    if c.dobras:
        raise cm.ComandoRecusado(f"{c.nome} é dobrada: o lado dela não se leva ao encontro")
    if ps._area(c.contorno) < 0:  # noqa: SLF001
        raise cm.ComandoRecusado("o contorno da chapa está invertido")
    return c


def _fora(c, k: int) -> np.ndarray:
    a, b = (np.array(c.contorno[j % len(c.contorno)], float) for j in (k, k + 1))
    return _uni((b[1] - a[1], a[0] - b[0]))


def _no_espaco(c, d) -> np.ndarray:
    return d[0] * np.array(c.u) + d[1] * np.array(c.v)


def _face_do_alvo(edificio, c, alvo: str, lado: int | None) -> tuple[int, np.ndarray, np.ndarray]:
    """(o lado, um ponto e a normal da face a que ele chega, no meio da espessura)."""
    zm, pts, achadas, motivo = sum(c.faixa) / 2, [np.array(p, float) for p in c.contorno], [], None
    for k in range(len(pts)) if lado is None else [lado % len(pts)]:
        a, b, fora = pts[k], pts[(k + 1) % len(pts)], _fora(c, k)
        dentro = _para_dentro(pts, (a + b) / 2, fora)
        de, rumo = np.array(c.ponto(*((a + b) / 2 - dentro * fora), zm)), _no_espaco(c, fora)
        try:
            anda = _ate_a_peca(edificio, de, rumo, alvo, dentro)
        except cm.ComandoRecusado as recusa:
            motivo = motivo or recusa
            continue
        ponto = de + (dentro + anda) * rumo
        w = min(_trechos_ou_chapa(edificio, alvo), key=lambda w: min((abs(t[0] - dentro - anda) for t in w.trechos(de, rumo)), default=1e9))
        achadas.append((abs(anda), k, ponto, _face(w, ponto, rumo)))
    if not achadas:
        raise motivo
    return min(achadas, key=lambda x: x[:2])[1:]


def _levado(c, k: int, ponto, normal, folga: float, bisel: bool = True) -> ps.ChapaMetalica:
    """A chapa com o lado `k` cortado pelo plano: o contorno, que é o do meio da espessura, vai à reta do plano ali, e o bisel leva as duas faces."""
    fora = _fora(c, k)
    n = np.array([float(normal @ np.array(e)) for e in (c.u, c.v, c.normal)])
    if n[:2] @ fora < 0:
        n, normal = -n, -np.array(normal)
    no_plano = float(np.linalg.norm(n[:2]))
    if no_plano < RASANTE or float(n[:2] @ fora) / no_plano < RASANTE:
        raise cm.ComandoRecusado(f"esse lado de {c.nome} corre ao longo da peça e não chega a ela")
    if no_plano < math.cos(math.radians(ps.BISEL_MAXIMO)) - 1e-9:
        raise cm.ComandoRecusado(f"{c.nome} chega inclinada demais: o bisel passaria de {ps.BISEL_MAXIMO:.0f}°")
    zm, reta = sum(c.faixa) / 2, n[:2] / no_plano
    onde = (float((np.array(ponto) - np.array(c.origem)) @ normal) - folga - zm * n[2]) / no_plano
    graus = math.degrees(math.atan(-n[2] / no_plano))        # positivo: a borda avança na frente
    c = copy.deepcopy(c)
    c.biseis = [b for b in c.biseis if b[0] != k]
    if abs(graus) > SEM_BISEL:
        if bisel:
            c.biseis = sorted([*c.biseis, (k, max(-ps.BISEL_MAXIMO, min(ps.BISEL_MAXIMO, round(graus, 6))))])
        else:
            onde -= c.espessura / 2000.0 * math.tan(math.radians(abs(graus)))
    c.contorno = _lado_ate(c.contorno, k, fora, reta, onde)
    c.bordas = [b for b in c.bordas if b[0] != k or not c.biseis]
    return c


def _meia_esquadria(a, b, lado: int | None) -> list[tuple]:
    """[(chapa, lado, ponto, normal)]: o plano que passa pela quina de dentro e pela de fora das duas chapas, também com espessuras diferentes."""
    na, nb = np.array(a.normal, float), np.array(b.normal, float)
    e = np.cross(na, nb)
    if float(np.linalg.norm(e)) < math.sin(math.radians(5.0)):
        raise cm.ComandoRecusado(f"{a.nome} e {b.nome} são paralelas: não há quina entre elas")
    e = _uni(e)
    ma, mb = (np.array(c.origem, float) + sum(c.faixa) / 2 * n for c, n in ((a, na), (b, nb)))
    P = np.linalg.solve(np.array([na, nb, e]), [float(na @ ma), float(nb @ mb), float(e @ ma)])
    fa, fb = (_para_a_quina(c, n, e, P) for c, n in ((a, na), (b, nb)))
    # a quina de dentro: a face de cada uma que olha para a outra
    sa, sb = -math.copysign(1.0, float(na @ fb)), -math.copysign(1.0, float(nb @ fa))
    dentro = np.linalg.solve(np.array([na, nb, e]), [sa * a.espessura / 2000.0, sb * b.espessura / 2000.0, 0.0])
    normal = _uni(np.cross(e, dentro))
    return [(a, _lado_da_quina(a, fa, P, e) if lado is None else lado % len(a.contorno), P, normal), (b, _lado_da_quina(b, fb, P, e), P, normal)]


def _para_a_quina(c, n, e, P) -> np.ndarray:
    from shapely.geometry import Polygon
    p = Polygon(c.contorno).centroid
    f = np.cross(n, e)
    return f * math.copysign(1.0, float((P - np.array(c.ponto(p.x, p.y))) @ f))


def _lado_da_quina(c, f, P, e) -> int:
    """O lado de frente para a quina, o mais perto dela."""
    def longe(k: int) -> float:
        meio = np.array(c.ponto(*((np.array(c.contorno[k]) + np.array(c.contorno[(k + 1) % len(c.contorno)])) / 2)))
        return abs(float((P - meio) @ f))
    servem = [k for k in range(len(c.contorno)) if float(_no_espaco(c, _fora(c, k)) @ f) > math.cos(math.radians(30.0))]
    if not servem:
        raise cm.ComandoRecusado(f"{c.nome} não tem um lado de frente para a quina")
    return min(servem, key=longe)
