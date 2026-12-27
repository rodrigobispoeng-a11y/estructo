"""A abertura na alma do perfil de aço (MET.42d, pedido do Eng. Rodrigo de 27/12/2026: «ferramentas de recorte de perfis», como no Advance Steel):
onde ela cabe, o contorno dela e a malha furada, os mesmos no 3D, na prancha e no CNC. Sem Qt.

É uma macro de uma peça só. A abertura se guarda como os recortes, (A, B, v0, v1, raio): de A a B no eixo, entre as alturas v0 e v1 contadas dele, com
os quatro cantos no raio; com o raio igual à metade dos dois lados ela é redonda.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

LADOS = 8                        # de cada quarto de volta: cordas de 11,25°, que no CNC voltam a ser arcos
FORMAS = ("I", "U", "Ue")
ENTRE = 10.0                     # mm de alma, pelo menos, entre a abertura e outra, a ponta, um recorte, uma chapa ou um furo
MENOR_RAIO = 16.0                # mm: 5/8", o do AISC Design Guide 2 (Darwin, 1990), que pede também duas vezes a espessura da alma
DA_CURVA = 0.1                   # mm: a abertura para antes da linha em que a concordância começa
NO_PLANO = 1e-6                  # m
NO_EIXO = 5.0                    # mm
NA_ALMA = 1.0                    # mm: a chapa encosta na alma
PEGA = 60.0                      # mm: o parafuso atravessa a alma e o que está preso nela
RESISTENCIA = "A resistência do perfil com a abertura não é calculada aqui: confira a flexão e o cortante na seção dela."


def raio_sugerido(tw: float, largura: float, altura: float) -> float:
    """mm, de 5 em 5 para cima, até a metade do menor lado."""
    return min(5.0 * math.ceil(max(2 * tw, MENOR_RAIO) / 5 - 1e-9), min(largura, altura) / 2)


def contorno(s0: float, s1: float, v0: float, v1: float, raio: float) -> list[tuple[float, float]]:
    """[(s, v)] anti-horário, sem repetir pontos, na unidade dada."""
    r = min(raio, (s1 - s0) / 2, (v1 - v0) / 2)
    if r <= 0.0:
        return [(s0, v0), (s1, v0), (s1, v1), (s0, v1)]
    saida: list[tuple[float, float]] = []
    for q, (cs, cv) in enumerate(((s1 - r, v0 + r), (s1 - r, v1 - r), (s0 + r, v1 - r), (s0 + r, v0 + r))):
        for k in range(LADOS + 1):
            a = math.pi / 2 * (q - 1 + k / LADOS)
            p = (cs + r * math.cos(a), cv + r * math.sin(a))
            if not saida or math.dist(p, saida[-1]) > 1e-6 * r:
                saida.append(p)
    return saida[:-1] if math.dist(saida[0], saida[-1]) <= 1e-6 * r else saida


# --- a macro ------------------------------------------------------------------------------------------------------------
def abrir(obra, v: dict, f) -> None:
    from estructo.geometria import ligacoes_metalicas as gl
    ident = obra.x.pecas[0]
    nome = obra.nome(ident)
    if obra.tipo(ident) == ps.PILAR:
        raise LigacaoInvalida(f"{nome} é um pilar do pavimento: a abertura é da viga e da barra (D-4403)")
    redonda = v["forma"] == lm.CIRCULAR
    largura, altura = (v["diametro"], v["diametro"]) if redonda else (v["largura"], v["altura"])
    for trechos, inicio, eixo in gl._linhas(obra, ident):  # noqa: SLF001
        n, passo = v["quantidade"], v["passo"] / 1000.0
        s0 = primeira(v, gl._posicao(obra, ident, v, f, trechos, inicio, eixo), max(float((q.origem + q.s1 * eixo - inicio) @ eixo) for q in trechos))  # noqa: SLF001
        if n > 1 and v["passo"] < largura + ENTRE:
            raise LigacaoInvalida(f"o espaçamento entre aberturas é de pelo menos {math.ceil(largura + ENTRE)} mm")
        for k in range(n):
            _uma(obra, ident, v, f, trechos, inicio, eixo, s0 + k * passo, largura, altura, redonda)
    f.avisar(RESISTENCIA)


def primeira(v: dict, posicao: float, total: float) -> float:
    """m, do começo da peça de comprimento `total` ao centro da abertura mais perto dele. `posicao`: a dita ou, sem ela, a do meio."""
    todas = (v["quantidade"] - 1) * v["passo"] / 1000.0
    if v["posicao"] is None:
        return posicao - todas / 2
    return total - posicao - todas if v["de"] == lm.NO_FIM else posicao


def _uma(obra, ident: str, v: dict, f, trechos, inicio, eixo, s: float, largura: float, altura: float, redonda: bool) -> None:
    from estructo.geometria.ligacoes_metalicas import _alma, _t
    nome, meia = obra.nome(ident), largura / 2000.0
    q = next((q for q in trechos if float((q.origem + q.s0 * eixo - inicio) @ eixo) <= s <= float((q.origem + q.s1 * eixo - inicio) @ eixo)), None)
    if q is None:
        raise LigacaoInvalida(f"há abertura fora de {nome} ou dentro de um apoio")
    p = pf.perfil(q.nome)
    if p.forma not in FORMAS:
        raise LigacaoInvalida(f"{nome} não é um perfil I ou U: a abertura é da alma deles")
    fundo, topo = alma_reta(q)
    fundo, topo = fundo + DA_CURVA, topo - DA_CURVA
    v0, v1 = v["excentricidade"] - altura / 2, v["excentricidade"] + altura / 2
    if altura > topo - fundo + 1e-6:
        raise LigacaoInvalida(f"na parte reta da alma de {nome} cabem {math.floor(topo - fundo)} mm de altura")
    if v0 < fundo - 1e-6 or v1 > topo + 1e-6:
        raise LigacaoInvalida(f"a abertura entra na mesa de {nome}: o centro dela fica entre {math.ceil(fundo + altura / 2)} e {math.floor(topo - altura / 2)} mm do meio da alma")
    sugerido = raio_sugerido(p.tw, largura, altura)
    if not redonda:
        f.auto["raio"] = sugerido
    raio = min(largura, altura) / 2 if redonda else sugerido if v["raio"] is None else v["raio"]
    if raio > min(largura, altura) / 2 + 1e-6:
        raise LigacaoInvalida(f"o raio de {raio:.0f} mm não cabe: o maior é a metade do menor lado, {min(largura, altura) / 2:.0f} mm")
    _livre(obra, ident, q, inicio + s * eixo, largura, v0, v1)
    a, b = inicio + (s - meia) * eixo, inicio + (s + meia) * eixo
    f.vazios.append((ident, _t(a), _t(b), round(v0 / 1000, 7), round(v1 / 1000, 7), round(raio / 1000, 7)))
    volta = contorno(-largura / 2, largura / 2, v0, v1, raio)
    for u in _alma(q):
        pts = [_t(inicio + s * eixo + (x * q.R[:, 0] + u * q.R[:, 1] + z * q.R[:, 2]) / 1000) for x, z in volta]
        f.linhas += list(zip(pts, (*pts[1:], pts[0])))


def alma_reta(q) -> tuple[float, float]:
    """mm, do meio da altura: de onde a onde as duas faces da alma são planas, sem as mesas e a concordância com elas."""
    lados = [(1000 * a[1], 1000 * b[1]) for a, b in zip(q.secao, (*q.secao[1:], q.secao[0])) if a[1] * b[1] < 0 and abs(a[0] - b[0]) < 1e-7]
    # as da alma são as duas mais juntas da face dela; a borda da mesa e o enrijecedor do U não passam pelo meio
    return max(min(x) for x in lados), min(max(x) for x in lados)


def _livre(obra, ident: str, q, centro, largura: float, v0: float, v1: float) -> None:
    """A abertura não pega a ponta, um corte, um recorte, outra abertura, uma chapa ou um furo da mesma alma."""
    x, u, w = (q.R[:, k] for k in range(3))
    nome, meia = obra.nome(ident), largura / 2 + ENTRE

    def aqui(p) -> tuple[float, float, float]:
        d = 1000 * (np.asarray(p, float) - centro)
        return float(d @ x), float(d @ u), float(d @ w)
    pontas = [aqui(q.origem + s * x)[0] for s in (q.s0, q.s1)]
    if min(pontas) > -meia + 1e-6 or max(pontas) < meia - 1e-6:
        raise LigacaoInvalida(f"a abertura pega a ponta de {nome} ou o apoio dela: deixe pelo menos {ENTRE:.0f} mm de alma")

    def pega(i, a, b) -> bool:
        (sa, ua, wa), (sb, _ub, _wb) = aqui(a), aqui(b)      # a da outra repetição do pavimento está noutra altura
        return i == ident and abs(ua) < NO_EIXO and abs(wa) < NO_EIXO and max(sa, sb) > -meia + 1e-6 and min(sa, sb) < meia - 1e-6

    def na_altura(r0, r1) -> bool:
        return 1000 * max(r0, r1) > v0 - ENTRE + 1e-6 and 1000 * min(r0, r1) < v1 + ENTRE - 1e-6
    for y in (*obra.e.ligacoes_metalicas, *obra.e.conjuntos_metalicos):         # o conjunto: o requadro do piso recorta as mesas dele (AS.6c)
        if y.id == obra.x.id:                                # entre as dela mesma vale o espaçamento
            continue
        if any(pega(i, a, b) for i, a, b, _n in y.cortes) or any(pega(i, a, b) and na_altura(r0, r1) for i, a, b, r0, r1, _raio in y.recortes):
            raise LigacaoInvalida(f"a abertura pega o corte de {y.nome} em {nome}")
        if any(pega(i, a, b) and na_altura(r0, r1) for i, a, b, r0, r1, _raio in y.vazios):
            raise LigacaoInvalida(f"a abertura pega a de {y.nome} em {nome}")
    _sem_chapa_nem_furo(obra.e, q, aqui, nome, meia, v0 - ENTRE, v1 + ENTRE)


def _sem_chapa_nem_furo(e, q, aqui, nome: str, meia: float, v0: float, v1: float) -> None:
    from shapely.geometry import MultiPoint, box

    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.geometria.ligacoes_metalicas import _alma
    a, b = _alma(q)
    lugar = box(-meia, v0, meia, v1)
    for c in e.chapas_metalicas:
        cantos = [aqui(c.ponto(*p, z)) for p in c.contorno for z in c.faixa]
        na_alma = [(s, v) for s, u, v in cantos if a - NA_ALMA < u < b + NA_ALMA]
        # a que atravessa a alma, ou só encosta nela
        if na_alma and MultiPoint(na_alma).convex_hull.intersects(lugar):
            raise LigacaoInvalida(f"a abertura pega a chapa {c.nome} na alma de {nome}")
    for g in e.parafusos_metalicos:
        if abs(float(np.array(g.direcao, float) @ q.R[:, 1])) < 0.9 or g.pecas and q.id not in g.pecas:
            continue
        meio = g.largura_do_furo / 2 if g.furo or g.diametro in PARAFUSOS else 0.0
        for p in g.lugares:
            s, u, v = aqui(p)
            if a - PEGA < u < b + PEGA and -meia - meio < s < meia + meio and v0 - meio < v < v1 + meio:
                raise LigacaoInvalida(f"a abertura pega os parafusos {g.nome} na alma de {nome}")


# --- a malha ------------------------------------------------------------------------------------------------------------
def furar(vertices, triangulos, arestas, aberturas, largura, altura) -> tuple[tuple, tuple, tuple, float]:
    """(vértices, triângulos, arestas, m³ tirados) da malha fechada do perfil com as aberturas (A, B, v0, v1, raio), em m, que estão nela. `largura` e
    `altura`: as direções da seção. Em cada face da alma, os triângulos que a abertura toca dão lugar aos da volta deles com o vazio, que ganha as
    paredes; a malha continua fechada. A que não cabe na malha, por um corte que entrou sem refazer as ligações, fica de fora: a cena não para."""
    P, tris, linhas, tirado = [tuple(map(float, p)) for p in vertices], [tuple(map(int, t)) for t in triangulos], list(arestas), 0.0
    largura, altura = np.array(largura, float), np.array(altura, float)
    prontas = []
    for a, b, v0, v1, raio in aberturas:
        a, b = np.array(a, float), np.array(b, float)
        L = float(np.linalg.norm(b - a))
        eixos = np.column_stack([(b - a) / L, largura, altura])
        if faces := _faces_da_alma((np.array(P) - a) @ eixos, tris, L / 2):
            prontas.append((a, eixos, faces, contorno(0.0, L, v0, v1, raio)))
    for a, eixos, faces, volta in prontas:
        aneis, com, pontos = {}, tris, list(P)
        try:
            for u in faces:
                com, direto, anel = _vazar(pontos, com, a, eixos, u, volta)
                aneis[direto] = anel
        except LigacaoInvalida:
            continue
        if set(aneis) != {True, False}:                      # as duas faces olham para lados opostos
            continue
        P, tris = pontos, com
        f, g, n = aneis[True], aneis[False], len(volta)
        for i in range(n):
            j = (i + 1) % n
            tris += [(f[i], f[j], g[j]), (f[i], g[j], g[i])]
            linhas += [(f[i], f[j]), (g[i], g[j])]
        linhas += [(f[i], g[i]) for i in extremos(volta)]
        tirado += _area(volta) * abs(faces[1] - faces[0])
    return tuple(P), tuple(tris), tuple(linhas), tirado


def _area(volta) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(volta, (*volta[1:], volta[0]))) / 2


def extremos(volta) -> list[int]:
    """Os vértices que têm linha na parede do vazio: os cantos vivos ou o meio de cada lado do redondo."""
    if len(volta) == 4:
        return [0, 1, 2, 3]
    return list(dict.fromkeys(pega(range(len(volta)), key=lambda i, k=k: round(volta[i][k], 9)) for k in (0, 1) for pega in (min, max)))


def _faces_da_alma(q, tris, meio: float) -> list[float]:
    """Os u das duas faces da alma: os planos no esquadro da largura que passam no meio da altura, na abscissa `meio`; vazio fora da peça."""
    saida: list[float] = []
    T = q[np.array(tris)]                                    # (n, 3, 3)
    for t in T[np.ptp(T[:, :, 1], axis=1) < NO_PLANO]:
        x, y = t[:, 0] - meio, t[:, 2]
        giros = [x[k] * y[(k + 1) % 3] - x[(k + 1) % 3] * y[k] for k in range(3)]
        area = sum(giros)
        if abs(area) > NO_PLANO ** 2 and all(g * math.copysign(1.0, area) > -1e-9 for g in giros) and not any(abs(t[0, 1] - u) < 1e-5 for u in saida):
            saida.append(float(t[:, 1].mean()))
    return sorted(saida) if len(saida) == 2 else []


def _vazar(P: list, tris: list, a, eixos, u: float, volta) -> tuple[list, bool, list[int]]:
    """(triângulos, se o anti-horário de (s, v) olha para fora, os vértices do anel) com a face em `u` furada; põe em `P` os vértices novos."""
    from shapely.geometry import Polygon

    from estructo.geometria.triangulacao import triangular_aneis
    q, vazio = (np.array(P) - a) @ eixos, Polygon(volta)
    x0, z0, x1, z1 = vazio.bounds
    saem = []
    for k, t in enumerate(tris):
        c = q[list(t)]
        if np.abs(c[:, 1] - u).max() < 1e-5 and c[:, 0].min() < x1 and c[:, 0].max() > x0 and c[:, 2].min() < z1 and c[:, 2].max() > z0 \
                and Polygon(c[:, [0, 2]]).intersection(vazio).area > 1e-12:
            saem.append(k)
    lados = [(tris[k][i], tris[k][(i + 1) % 3]) for k in saem for i in range(3)]
    borda = set(lados) - {(j, i) for i, j in lados}
    aneis = _aneis(borda)
    plano = lambda r: [(float(q[i, 0]), float(q[i, 2])) for i in r]  # noqa: E731
    areas = [_area(plano(r)) for r in aneis]
    if not aneis or not Polygon(plano(aneis[int(np.argmax(np.abs(areas)))])).buffer(1e-7).contains(vazio):
        raise LigacaoInvalida("a abertura sai da alma do perfil")
    fora = int(np.argmax(np.abs(areas)))
    direto = areas[fora] > 0
    vira = 1.0 if direto else -1.0
    aneis = [aneis[fora], *(r for k, r in enumerate(aneis) if k != fora)]
    n0 = len(P)
    P += [tuple((a + eixos @ np.array([s, u, v])).tolist()) for s, v in volta]
    novo = list(range(n0, n0 + len(volta)))
    ordem = [i for r in aneis for i in r] + (novo[::-1] if direto else novo)
    planos = [[(vira * s, v) for s, v in plano(r)] for r in aneis]
    do_vazio = [(vira * s, v) for s, v in (volta[::-1] if direto else volta)]
    pts, feitos = triangular_aneis(planos[0], [*planos[1:], do_vazio])
    for s, v in pts[len(ordem):]:                            # os que os trapézios repetem voltam aos dos anéis
        ordem.append(min(range(len(ordem)), key=lambda i, p=(s, v): math.dist(pts[i], p)))
    fica = set(saem)
    return [t for k, t in enumerate(tris) if k not in fica] + [tuple(ordem[i] for i in t) for t in feitos], direto, novo


def _aneis(borda: set) -> list[list[int]]:
    segue: dict[int, list[int]] = {}
    for i, j in sorted(borda):
        segue.setdefault(i, []).append(j)
    saida = []
    while segue:
        i = inicio = next(iter(segue))
        anel = []
        while i in segue:
            anel.append(i)
            j = segue[i].pop()
            if not segue[i]:
                del segue[i]
            i = j
            if i == inicio:
                break
        saida.append(anel)
    return saida
