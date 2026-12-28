"""MET.13d: enrijecedores, aberturas e recortes livres, postos em cima de qualquer ligação já montada (`ligacao_tipos.montar`). Sem Qt.

O enrijecedor liga as duas mesas de uma barra, reto, inclinado ou dobrado (o Morris: um trecho na perpendicular à mesa e o resto inclinado até a outra), ou
sai de uma mesa e para antes da outra. O corte tira um retângulo ou um círculo de uma peça e encurta as soldas que passam por ele. Hipóteses na D-3351.

Medidas em mm. Ao longo da barra conta-se da ponta dela ou, na que recebe a ligação, do meio da ligação (`referencia`); na altura, do meio da alma, com a
primeira mesa para cima. Nas chapas, do meio delas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from shapely.geometry import LineString, MultiPoint, Point, Polygon

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import CHAPA, PERFIL, Ligacao, LigacaoInvalida, Peca, Solda

X, Y, Z = np.eye(3)
AS_DUAS, PRIMEIRA, SEGUNDA = "duas", "primeira", "segunda"  # as mesas em que o enrijecedor encosta
DOIS, ESQUERDA, DIREITA = "dois", "esquerda", "direita"
LADOS = {DOIS: "Dos dois lados da alma", ESQUERDA: "Só à esquerda", DIREITA: "Só à direita"}
REDONDA, RETANGULAR = "redonda", "retangular"
FORMAS = {RETANGULAR: "Retangular", REDONDA: "Redonda"}
FACES_DO_CIRCULO = 24
SOBRA_MINIMA = 0.010                                        # m, de chapa entre a abertura e a borda, e do cordão que fica
LONGE_DO_FIM = 0.030                                        # m, do que se acrescenta ao fim do trecho analisado
MENOR_ANGULO = 30.0                                         # graus, do enrijecedor com a mesa
NOME = "Enrijecedor livre"


@dataclass
class Enrijecedor:
    barra: str                                              # nome dela na ligação
    x1: float                                               # onde encosta na primeira mesa e na segunda
    x2: float
    t: float = 9.5
    lado: str = DOIS
    reto: float = 0.0                                       # trecho perpendicular à primeira mesa, antes da dobra; 0 = sem dobra
    mesas: str = AS_DUAS
    altura: float = 0.0                                     # do que encosta numa mesa só
    largura: float = 0.0                                    # 0 = até a borda da mesa mais estreita


@dataclass
class Corte:
    peca: str
    x: float = 0.0
    y: float = 0.0
    forma: str = RETANGULAR
    largura: float = 100.0                                  # ou o diâmetro
    altura: float = 100.0


@dataclass
class Alma:
    """A barra vista de lado: `o` na origem das medidas e no meio da altura, `d` ao longo dela, `w` para a primeira mesa e `n` para a direita."""
    peca: Peca
    mesas: tuple[Peca, Peca]
    o: np.ndarray
    d: np.ndarray
    w: np.ndarray
    n: np.ndarray
    faces: tuple[tuple[float, float], tuple[float, float]]  # (altura na origem, quanto sobe por metro) da face de dentro de cada mesa: na altura variável uma é inclinada
    largura: float                                          # da alma à borda da mesa mais estreita

    def em(self, x: float, h: float) -> np.ndarray:
        return self.o + x * self.d + h * self.w

    def cima(self, x: float) -> float:
        return self.faces[0][0] + self.faces[0][1] * x

    def baixo(self, x: float) -> float:
        return self.faces[1][0] + self.faces[1][1] * x

    def vao(self, x: float) -> float:
        return self.cima(x) - self.baixo(x)

    def no_plano(self, v: np.ndarray) -> np.ndarray:
        v = np.atleast_2d(v) - self.o
        return np.column_stack([v @ self.d, v @ self.w])


def barras(g: Ligacao) -> list[str]:
    """As de perfil I, que recebem enrijecedor."""
    r = []
    for e in g.extremos:
        dela = [p for p in g.pecas if p.barra == e.barra and p.grupo == PERFIL]
        if e.barra not in r and len(dela) == 3 and any(p.nome == f"{e.barra} alma" for p in dela):
            r.append(e.barra)
    return r


def pecas_de_corte(g: Ligacao) -> list[str]:
    """As mesas e almas das barras I e as chapas planas; ficam de fora cantoneiras, mísulas cortadas e enrijecedores dobrados."""
    com = barras(g)
    return [p.nome for p in g.pecas if (p.barra in com if p.barra else p.grupo == CHAPA)]


def do_meio(p: lt.Parametros, barra: str) -> bool:
    """A barra que recebe a ligação é medida do meio dela; as outras, da ponta."""
    deitada = p.portico is not None and p.portico.chapa != "vertical"
    return p.pilar is not None and barra == p.pilar.nome and p.tipo != lt.BASE and not deitada


def alma(p: lt.Parametros, g: Ligacao, barra: str) -> Alma:
    if barra not in barras(g):
        raise LigacaoInvalida(f"esta ligação não tem a barra «{barra}», de perfil I, em que há um enrijecedor ou um corte: troque-a ou tire-o")
    peca = g.peca(f"{barra} alma")
    m1, m2 = (q for q in g.pecas if q.barra == barra and q is not peca)
    d = np.asarray(next(e for e in g.extremos if e.barra == barra).eixos[0], float)
    if do_meio(p, barra) and (d[2] if abs(d[2]) > 0.01 else d[1]) < 0:
        d = -d
    c1, c2 = m1.poligonos[0][0], m2.poligonos[0][0]
    w = (c1 - c2) - ((c1 - c2) @ d) * d
    w = w - (w @ peca.normal) * peca.normal
    w = w / np.linalg.norm(w)
    plano = peca.poligonos[0][0]

    def linha(m: Peca, o: np.ndarray, desvio: float) -> tuple[float, float]:              # a face de uma mesa, a `desvio` do plano médio dela, vista de `o`
        fora = m.normal * (1 if m.normal @ w > 0 else -1)
        return (float((m.poligonos[0][0] - o) @ fora) + desvio) / float(w @ fora), -float(d @ fora) / float(w @ fora)

    def no_meio(o: np.ndarray) -> np.ndarray:
        return o + (linha(m1, o, m1.t / 2)[0] + linha(m2, o, -m2.t / 2)[0]) / 2 * w

    if do_meio(p, barra):
        o = no_meio(plano - float(d @ plano) * d)
    else:                                                   # na ponta: onde o meio da altura encontra a borda da alma
        o = no_meio(plano)
        for _ in range(4):
            eixo = LineString([(-50.0, 0.0), (50.0, 0.0)])
            corta = Polygon(np.column_stack([(peca.poligonos[0] - o) @ d, (peca.poligonos[0] - o) @ w])).intersection(eixo)
            o = no_meio(o + corta.bounds[0] * d)
    n = np.cross(w, d)
    n = n if (n[1] if abs(n[1]) > 0.01 else n[0]) > 0 else -n
    larg = min(np.ptp(np.concatenate(m.poligonos) @ n) for m in (m1, m2))
    return Alma(peca, (m1, m2), o, d, w, n, (linha(m1, o, -m1.t / 2), linha(m2, o, m2.t / 2)), float(larg - peca.t) / 2)


# ------------------------------------------------------------------------------------------------ enrijecedores
def caminho(a: Alma, e: Enrijecedor, qual: str) -> list[tuple[float, float]]:
    """(x, altura) dos cantos do enrijecedor na alma, em m."""
    x1, x2, reto, alt = (v / 1000 for v in (e.x1, e.x2, e.reto, e.altura))
    if e.mesas != AS_DUAS:
        x = x1 if e.mesas == PRIMEIRA else x2
        if not 0.02 <= alt <= a.vao(x) - 0.005:
            raise LigacaoInvalida(f"{qual}: a altura tem de ficar entre 20 mm e {1000 * a.vao(x) - 5:.0f} mm; para ir de mesa a mesa, escolha as duas mesas")
        return [(x, a.cima(x)), (x, a.cima(x) - alt)] if e.mesas == PRIMEIRA else [(x, a.baixo(x) + alt), (x, a.baixo(x))]
    if reto <= 0 or abs(x1 - x2) < 1e-6:
        r = [(x1, a.cima(x1)), (x2, a.baixo(x2))]
    elif reto < 0.02 or reto > a.vao(x1) - 0.02:
        raise LigacaoInvalida(f"{qual}: a dobra tem de ficar entre 20 mm e {1000 * a.vao(x1) - 20:.0f} mm da mesa")
    else:
        r = [(x1, a.cima(x1)), (x1, a.cima(x1) - reto), (x2, a.baixo(x2))]
    (xa, ha), (xb, hb) = r[-2:]
    if math.degrees(math.atan2(ha - hb, abs(xb - xa))) < MENOR_ANGULO:
        raise LigacaoInvalida(f"{qual}: ele faz menos de {MENOR_ANGULO:.0f}° com a mesa, e a solda não entra no canto: aproxime as duas pontas")
    return r


def _enrijecer(p: lt.Parametros, g: Ligacao, e: Enrijecedor, k: int) -> None:
    nome = f"{NOME} {k}"
    a = alma(p, g, e.barra)
    qual = f"enrijecedor livre {k}"
    if e.t <= 0:
        raise LigacaoInvalida(f"{qual}: dê a espessura dele")
    if e.largura / 1000 > a.largura + 1e-6 or 0 < e.largura < 20:
        raise LigacaoInvalida(f"{qual}: a largura tem de ficar entre 20 mm e a borda da mesa, a {1000 * a.largura:.0f} mm da alma")
    larg = e.largura / 1000 or a.largura
    c = caminho(a, e, qual)
    dentro = Polygon(a.no_plano(a.peca.poligonos[0])).buffer(1e-6)
    fins = [float(a.d @ (x.origem - a.o)) for x in g.extremos if x.barra == e.barra]
    if not dentro.contains(LineString(c)) or any(abs(x - f) < LONGE_DO_FIM for x, _ in c for f in fins):
        lo, _, hi, _ = dentro.bounds
        if all(lo <= x <= hi for x, _ in c) and not any(abs(x - f) < LONGE_DO_FIM for x, _ in c for f in fins):
            raise LigacaoInvalida(f"{qual}: ele passa pela ponta inclinada ou pelo recorte de «{e.barra}»: afaste-o da ponta")
        raise LigacaoInvalida(f"{qual}: ele sai do trecho de «{e.barra}» que entra na análise, de {1000 * lo:.0f} a {1000 * hi:.0f} mm da origem das medidas")
    for s, txt in ((-1, "esquerdo"), (1, "direito")):
        if e.lado == (DIREITA if s < 0 else ESQUERDA):
            continue
        base, v = s * a.peca.t / 2 * a.n, s * larg * a.n
        _sem_bater(g, a, e, c, s, larg, qual)
        peca = f"{nome} {txt}"
        partes = list(zip(c, c[1:]))
        nomes = [peca] if len(partes) == 1 else [f"{peca}, trecho reto", f"{peca}, trecho inclinado"]
        for q, (de, ate) in zip(nomes, partes):
            i, f = a.em(*de) + base, a.em(*ate) + base
            fora = np.cross(f - i, a.n)
            faces = (("por fora", fora / np.linalg.norm(fora)), ("por dentro", -fora / np.linalg.norm(fora)))
            q0, comp = p.chanfro / 1000, float(np.linalg.norm(f - i))                       # o canto entre a alma e a mesa, livre do raio do perfil
            corre, sai = (f - i) / comp, v / larg
            em_i, em_f = abs(de[1] - a.cima(de[0])) < 1e-9, abs(ate[1] - a.baixo(ate[0])) < 1e-9
            if q0 and (q0 > larg - 0.020 or q0 * (em_i + em_f) > comp - 0.020):
                raise LigacaoInvalida(f"{qual}: o chanfro de {p.chanfro:.0f} mm dos cantos não deixa lugar para a solda: diminua-o ou aumente a chapa")
            qi, qf = q0 * em_i, q0 * em_f
            pol = [i + qi * corre, f - qf * corre, *([f + qf * sai] if qf else []), f + v, i + v, *([i + qi * sai] if qi else [])]
            g.pecas.append(Peca(q, [np.array(pol)], e.t / 1000, p.aco_chapa, CHAPA, peca if len(partes) > 1 else ""))
            pontas = [(x + z * sai, x + v, m) for x, m, z, encosta in ((i, a.mesas[0], qi, em_i), (f, a.mesas[1], qf, em_f)) if encosta]
            for face, lado in faces:
                g.soldas.append(Solda(f"{q}, na alma, {face}", q, a.peca.nome, i + qi * corre, f - qf * corre, lado, p.solda_alma, p.fw))
                g.soldas += [Solda(f"{q}, na {m.nome.removeprefix(e.barra).strip()}, {face}", q, m.nome, x, y, lado, p.solda_alma, p.fw) for x, y, m in pontas]


def _sem_bater(g: Ligacao, a: Alma, e: Enrijecedor, c: list, s: int, larg: float, qual: str) -> None:
    """Recusa o que ocupa o lugar de outra peça do mesmo lado da alma."""
    linha = LineString(c)
    for o in g.pecas:
        if o.barra == e.barra:
            continue
        pontos = np.concatenate(o.poligonos)
        n = s * ((pontos - a.o) @ a.n)
        meia = abs(float(o.normal @ a.n)) * o.t / 2
        if n.max() + meia < a.peca.t / 2 + 1e-4 or n.min() - meia > a.peca.t / 2 + larg - 1e-4:
            continue
        de_topo = o.t / 2 * math.sqrt(max(0.0, 1 - float(o.normal @ a.n) ** 2))
        if MultiPoint(a.no_plano(pontos)).convex_hull.distance(linha) < e.t / 2000 + de_topo - 1e-4:
            raise LigacaoInvalida(f"{qual}: ele bate na peça «{o.nome}»: mude a posição dele ou tire-a")


# ------------------------------------------------------------------------------------------------ cortes
def eixos_da_peca(p: lt.Parametros, g: Ligacao, nome: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(origem, eixo de x, eixo de y) das medidas do corte."""
    peca = g.peca(nome)
    if peca.barra:
        a = alma(p, g, peca.barra)
        if peca is a.peca:
            return a.o, a.d, a.w
        corre = np.cross(a.n, peca.normal)                  # na mesa inclinada, ao longo dela
        return peca.projetar(a.o, a.w), corre / np.linalg.norm(corre) * (1 if corre @ a.d > 0 else -1), a.n
    n = peca.normal
    u = np.cross(Z, n) if abs(n[2]) < 0.99 else X
    u = u - (u @ n) * n
    u = u / np.linalg.norm(u)
    u = -u if (u[0] if abs(u[0]) > 0.01 else u[1]) < 0 else u
    v = np.cross(n, u)
    v = -v if (v[2] if abs(v[2]) > 0.01 else v[1]) < 0 else v
    pts = np.concatenate(peca.poligonos)
    o = pts[0]
    return o + sum((float((pts @ k).min() + (pts @ k).max()) / 2 - o @ k) * k for k in (u, v)), u, v


def _contorno(c: Corte) -> np.ndarray:
    if c.forma == REDONDA:
        ang = 2 * np.pi * (np.arange(FACES_DO_CIRCULO) + 0.5) / FACES_DO_CIRCULO
        r = c.largura / 2000 * math.sqrt(2 * np.pi / FACES_DO_CIRCULO / math.sin(2 * np.pi / FACES_DO_CIRCULO))      # o polígono com a área do círculo
        q = r * np.column_stack([np.cos(ang), np.sin(ang)])
    else:
        q = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * [c.largura / 2000, c.altura / 2000]
    return q + [c.x / 1000, c.y / 1000]


def _cortar(p: lt.Parametros, g: Ligacao, c: Corte, k: int, eixos=None) -> None:
    qual = f"corte {k}"
    if c.peca not in pecas_de_corte(g):
        raise LigacaoInvalida(f"{qual}: esta ligação não tem a peça «{c.peca}», ou ela não aceita cortes: troque a peça ou tire o corte")
    if c.largura < 10 or c.forma == RETANGULAR and c.altura < 10:
        raise LigacaoInvalida(f"{qual}: as medidas têm de ser de 10 mm ou mais")
    peca = g.peca(c.peca)
    o, u, v = eixos or eixos_da_peca(p, g, c.peca)
    cantos = np.array([o + x * u + y * v for x, y in _contorno(c)])
    plano = lambda x: np.column_stack([(np.atleast_2d(x) - o) @ u, (np.atleast_2d(x) - o) @ v])  # noqa: E731
    tira = Polygon(plano(cantos))
    inteira, e, oo = lm._regiao(peca)
    inteira = Polygon(plano(np.array([oo + a * e[0] + b * e[1] for a, b in inteira.exterior.coords])),
                      [plano(np.array([oo + a * e[0] + b * e[1] for a, b in i.coords])) for i in inteira.interiors])
    if not tira.intersects(inteira.buffer(-1e-4)):
        raise LigacaoInvalida(f"{qual}: ele cai fora da peça «{c.peca}»")
    solto = inteira.contains(tira)
    if solto and inteira.boundary.distance(tira) < SOBRA_MINIMA - 1e-6:
        raise LigacaoInvalida(f"{qual}: sobram menos de {1000 * SOBRA_MINIMA:.0f} mm entre ele e a borda ou outro corte de «{c.peca}»: afaste-o ou leve-o até a borda")
    if not solto and any(Polygon(plano(a)).intersects(tira) for a in peca.aberturas):
        raise LigacaoInvalida(f"{qual}: ele encontra outra abertura de «{c.peca}»: junte os dois num corte só")
    if inteira.difference(tira).geom_type != "Polygon":
        raise LigacaoInvalida(f"{qual}: ele parte a peça «{c.peca}» em duas")
    for x in g.extremos:
        if x.barra == peca.barra and np.max((cantos - x.origem) @ x.eixos[0]) > -LONGE_DO_FIM:
            raise LigacaoInvalida(f"{qual}: ele chega ao fim do trecho de «{x.barra}» que entra na análise")
    novos = []
    for pol in peca.poligonos:
        q = Polygon(plano(pol))
        if q.contains(tira) and q.exterior.distance(tira) > 1e-6:
            peca.aberturas.append(cantos)
            novos.append(pol)
            continue
        resto = q.difference(tira)
        if abs(resto.area - q.area) < 1e-10:
            novos.append(pol)
            continue
        for r in getattr(resto, "geoms", [resto]):
            if r.area > 1e-8:
                novos.append(np.array([o + a * u + b * v for a, b in r.simplify(1e-7).exterior.coords[:-1]]))
    peca.poligonos, peca.recortada = novos, True
    _encurtar_soldas(g, peca, tira, plano, qual)


def _encurtar_soldas(g: Ligacao, peca: Peca, tira: Polygon, plano, qual: str) -> None:
    """Os cordões param no corte; os trechos curtos demais saem. A peça que perde todos fica solta."""
    r, perderam = [], set()
    for s in g.soldas:
        if peca.nome not in (s.de, s.na):
            r.append(s)
            continue
        a, b = np.asarray(s.a, float), np.asarray(s.b, float)
        folga = 0.0005 if peca.nome == s.de else g.peca(s.de).t / 2 + 1.5 * s.garganta / 1000
        linha = LineString(np.concatenate([plano(a), plano(b)]))
        resto = linha.difference(tira.buffer(folga, join_style="mitre"))
        if abs(resto.length - linha.length) < 1e-9:
            r.append(s)
            continue
        perderam.add(s.de)
        ini, partes = Point(linha.coords[0]), [q for q in getattr(resto, "geoms", [resto]) if q.length >= SOBRA_MINIMA]
        for j, q in enumerate(partes, 1):
            t0, t1 = (ini.distance(Point(x)) / linha.length for x in (q.coords[0], q.coords[-1]))
            r.append(replace(s, nome=s.nome if j == 1 else f"{s.nome}, trecho {j}", a=a + t0 * (b - a), b=a + t1 * (b - a)))
    for nome in perderam:
        if not any(nome in (s.de, s.na) for s in r) and not any(nome in x.pecas for x in g.parafusos):
            raise LigacaoInvalida(f"{qual}: ele tira toda a solda da peça «{nome}», que fica solta")
    g.soldas = r


def eixos_dos_cortes(p: lt.Parametros, g: Ligacao) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """De onde se medem os cortes de cada peça, com ela ainda inteira: um corte não muda o lugar dos outros."""
    aceitas = set(pecas_de_corte(g))
    return {nome: eixos_da_peca(p, g, nome) for nome in dict.fromkeys(c.peca for c in p.cortes) if nome in aceitas}


def aplicar(p: lt.Parametros, g: Ligacao) -> None:
    """Primeiro os enrijecedores, para que os cortes também os alcancem."""
    for k, e in enumerate(p.livres, 1):
        _enrijecer(p, g, e, k)
    onde = eixos_dos_cortes(p, g)
    for k, c in enumerate(p.cortes, 1):
        _cortar(p, g, c, k, onde.get(c.peca))


# ------------------------------------------------------------------------------------------------ medidas de partida
def enrijecedor_de_partida(p: lt.Parametros, g: Ligacao, morris: bool = False) -> Enrijecedor:
    """Um que monta na ligação `g`: na barra que recebe a ligação ou, sem ela, na que chega. Não é dimensionamento."""
    g = lt.montar(replace(p, cortes=[])) if p.cortes else g                                       # os enrijecedores entram antes dos cortes
    com = barras(g)
    if not com:
        raise LigacaoInvalida("esta ligação não tem barra de perfil I que receba enrijecedor")
    ordem = sorted(com, key=lambda b: not do_meio(p, b))
    if morris and not do_meio(p, ordem[0]):
        raise LigacaoInvalida("o enrijecedor Morris fica na barra que recebe a outra, e nesta ligação nenhuma recebe")
    ordem = [b for b in ordem if do_meio(p, b)] if morris else ordem
    for barra in ordem:
        a = alma(p, g, barra)
        t = lt._chapa(max(0.6 * 1000 * a.peca.t, 8.0))
        lo, _, hi, _ = (1000 * v for v in Polygon(a.no_plano(a.peca.poligonos[0])).bounds)
        lugares = sorted(range(10 * math.ceil(lo / 10), int(hi), 10), key=(lambda x: -x) if morris else abs)
        if morris:                                          # do nível dos parafusos tracionados para baixo
            de_cima = [b.centro for b in g.parafusos] or [q for s in g.soldas if s.na == a.mesas[0].nome and not s.de.startswith(NOME) for q in (s.a, s.b)]    # ou da mesa soldada
            alto = max((1000 * float(a.no_plano(q)[0, 0]) for q in de_cima), default=0.0)
            lugares = [x for x in lugares if x <= alto]
        for x in lugares:
            vao = 1000 * a.vao(x / 1000)
            reto = 5.0 * round(vao / 15) if morris else 0.0
            e = Enrijecedor(barra, float(x), float(x) - (5.0 * round((vao - reto) / 5) if morris else 0.0), t, reto=reto)
            h = replace(g, pecas=list(g.pecas), soldas=list(g.soldas))
            try:
                _enrijecer(p, h, e, 99)
                for b in h.parafusos:
                    lm.pontas_do_parafuso(h, b)
                if p.cortes:
                    lt.montar(replace(p, livres=[*p.livres, e]))
            except LigacaoInvalida:
                continue
            return e
    raise LigacaoInvalida("não há lugar livre para " + ("o enrijecedor Morris: tire os outros enrijecedores ou use um perfil mais alto" if morris else "outro enrijecedor"))


def corte_de_partida(p: lt.Parametros, g: Ligacao) -> Corte:
    """Uma abertura redonda no meio da alma da primeira barra que a aceite."""
    inteira = lt.montar(replace(p, cortes=[])) if p.cortes else g
    for barra in barras(g):
        a = alma(p, inteira, barra)
        lo, _, hi, _ = (1000 * v for v in Polygon(a.no_plano(a.peca.poligonos[0])).bounds)
        for x in sorted(range(10 * math.ceil(lo / 10), int(hi), 10), key=lambda x: abs(x - (lo + hi) / 2)):  # noqa: B023
            d = 10.0 * round(35 * a.vao(x / 1000))
            c = Corte(a.peca.nome, float(x), 5.0 * round(100 * (a.cima(x / 1000) + a.baixo(x / 1000))), REDONDA, d, d)
            h = replace(g, pecas=[replace(q, aberturas=list(q.aberturas)) for q in g.pecas])
            antes = len(h.soldas), sum(float(np.linalg.norm(s.b - s.a)) for s in h.soldas)
            try:
                _cortar(p, h, c, 99, (a.o, a.d, a.w))
                for b in h.parafusos:
                    lm.furos(h, h.peca(a.peca.nome))
            except LigacaoInvalida:
                continue
            if antes == (len(h.soldas), sum(float(np.linalg.norm(s.b - s.a)) for s in h.soldas)) and all(
                    lm._livre_ate_a_borda(h.peca(a.peca.nome), q) > d_ / 2 + 0.02 for q, d_, _ in lm.furos(h, h.peca(a.peca.nome))):
                return c
    raise LigacaoInvalida("não há lugar livre para uma abertura na alma")
