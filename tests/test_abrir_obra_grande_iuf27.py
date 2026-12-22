"""IU.F27 (11/12/2026, «lentidão em arquivos grandes»): abrir a OBRA-7 (lajes com até 1.644 cubetas) passava de
15 min no 3D. As otimizações não mudam nenhum número: o oráculo de cada teste é o algoritmo de antes, escrito aqui como
estava (corte de orelhas com pontes de Eberly, «Triangulation by Ear Clipping», Geometric Tools, 2002–2015; recorte
peça a peça; emendas lado a lado), e o resultado novo tem de sair idêntico (igualdade exata, não aproximada)."""
from __future__ import annotations

import math
import random

import pytest

from estructo.geometria import encontros, recorte_malha, triangulacao
from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import Prisma

EPS = triangulacao.EPS
_cruz = triangulacao._cruz


# --- o algoritmo de antes (main 348c8ee), só para comparar ----------------------------------------------------------
def _ponte_antes(anel, furo, pts, arestas):
    candidatos = []
    for i in furo:
        a = pts[i]
        for pos, j in enumerate(anel):
            b = pts[j]
            candidatos.append(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2, len(candidatos), i, pos, j))
    candidatos.sort()
    n_anel = len(anel)
    for _d, _ordem, i, pos, j in candidatos:
        a, b = pts[i], pts[j]
        ant, prox = pts[anel[pos - 1]], pts[anel[(pos + 1) % n_anel]]
        if _cruz(ant, b, prox) >= 0:
            dentro = _cruz(b, prox, a) >= -EPS and _cruz(ant, b, a) >= -EPS
        else:
            dentro = not (_cruz(b, prox, a) < -EPS and _cruz(ant, b, a) < -EPS)
        if not dentro:
            continue
        if any(triangulacao._cruzam_propriamente(a, b, pts[u], pts[v]) for u, v in arestas):
            continue
        if any(triangulacao._no_meio(pts[m], a, b) for m in range(len(pts)) if m not in (i, j)):
            continue
        k = furo.index(i)
        volta = furo[k:] + furo[:k] + [i]
        return anel[:pos + 1] + volta + anel[pos:], (i, anel[pos])
    raise ValueError("furo sem ponte visível até o contorno")


def _orelhas_antes(anel, pts):
    tri = []
    lista = list(anel)
    guarda = 0
    while len(lista) > 3:
        n = len(lista)
        cortou = False
        for k in range(n):
            ia, ib, ic = lista[k - 1], lista[k], lista[(k + 1) % n]
            a, b, c = pts[ia], pts[ib], pts[ic]
            if _cruz(a, b, c) <= EPS:
                continue
            orelha = True
            for m in lista:
                if m in (ia, ib, ic):
                    continue
                p = pts[m]
                if p in (a, b, c):
                    continue
                if triangulacao._dentro_do_triangulo(p, a, b, c):
                    orelha = False
                    break
            if orelha:
                tri.append((ia, ib, ic))
                del lista[k]
                cortou = True
                break
        if not cortou:
            for k in range(len(lista)):
                a, b, c = pts[lista[k - 1]], pts[lista[k]], pts[lista[(k + 1) % len(lista)]]
                if abs(_cruz(a, b, c)) <= EPS:
                    del lista[k]
                    cortou = True
                    break
        guarda += 1
        if not cortou or guarda > 10 * len(anel) + 10:
            raise ValueError("polígono não triangulável (auto-interseção?)")
    if len(lista) == 3 and _cruz(pts[lista[0]], pts[lista[1]], pts[lista[2]]) > EPS:
        tri.append(tuple(lista))
    return tri


def _triangular_antes(contorno, furos=()):
    externo = triangulacao._aberto(contorno)
    pts = list(externo)
    anel = list(range(len(externo)))
    if pg.area_assinada(externo) < 0:
        anel.reverse()
    arestas = [(anel[k], anel[(k + 1) % len(anel)]) for k in range(len(anel))]
    aneis_furos = []
    for f in furos:
        base = len(pts)
        f = triangulacao._aberto(f)
        pts.extend(f)
        idx = list(range(base, base + len(f)))
        if pg.area_assinada([pts[i] for i in idx]) > 0:
            idx.reverse()
        aneis_furos.append(idx)
        arestas += [(idx[k], idx[(k + 1) % len(idx)]) for k in range(len(idx))]
    for idx in sorted(aneis_furos, key=lambda ix: -max(pts[i][0] for i in ix)):
        anel, ponte = _ponte_antes(anel, idx, pts, arestas)
        arestas.append(ponte)
    return pts, _orelhas_antes(anel, pts)


def _ou_erro(f, *args):
    try:
        return f(*args)
    except ValueError as erro:
        return ("erro", str(erro))


def _poligono(sorteio: random.Random):
    """Contorno estrelado (simples) e furos quadrados numa grade de passo `g` (vértices colineares, empates de
    distância e cantos que caem em cima de lados, os casos em que a ordem dos testes decide)."""
    n = sorteio.randint(3, 40)
    angulos = sorted(sorteio.uniform(0, 2 * math.pi) for _ in range(n))
    g = sorteio.choice([0.05, 0.5, 1e-3])
    contorno = [(round(10 * sorteio.uniform(0.6, 1) * math.cos(a) / g) * g,
                 round(10 * sorteio.uniform(0.6, 1) * math.sin(a) / g) * g) for a in angulos]
    if sorteio.random() < 0.3:
        contorno = contorno[::-1]
    furos = []
    for _ in range(sorteio.randint(0, 25)):
        x, y = round(sorteio.uniform(-4, 4) / g) * g, round(sorteio.uniform(-4, 4) / g) * g
        w = sorteio.uniform(0.05, 0.4)
        q = [(x, y), (x + w, y), (x + w, y + w), (x, y + w)]
        if sorteio.random() < 0.5:
            q = q[::-1]
        if all(abs(x - f[0][0]) > 0.5 or abs(y - f[0][1]) > 0.5 for f in furos):
            furos.append(q)
    return contorno, furos


def _laje_com_cubetas(nx: int, ny: int, girada: float = 0.0):
    """Laje 0,8·nx × 0,8·ny com uma cubeta 0,6 × 0,6 em cada módulo de 0,8 m (como a nervurada do OBRA-7), o contorno
    com um recorte em L; `girada` gira tudo (graus)."""
    c, s = math.cos(math.radians(girada)), math.sin(math.radians(girada))

    def gira(p):
        return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)
    lx, ly = 0.8 * nx, 0.8 * ny
    contorno = [(0, 0), (lx, 0), (lx, ly * 0.6), (lx * 0.6, ly * 0.6), (lx * 0.6, ly), (0, ly)]
    furos = []
    for i in range(nx):
        for j in range(ny):
            x0, y0 = 0.1 + 0.8 * i, 0.1 + 0.8 * j
            if x0 + 0.6 > lx * 0.6 and y0 + 0.6 > ly * 0.6 - 0.05:
                continue
            furos.append([(x0, y0), (x0 + 0.6, y0), (x0 + 0.6, y0 + 0.6), (x0, y0 + 0.6)])
    return [gira(p) for p in contorno], [[gira(p) for p in f] for f in furos]


def _sem_guardar(monkeypatch):
    monkeypatch.setattr(triangulacao, "_GUARDADAS", type(triangulacao._GUARDADAS)())


def test_triangulacao_igual_a_de_antes_em_poligonos_sorteados(monkeypatch):
    _sem_guardar(monkeypatch)
    sorteio = random.Random(7)
    for _ in range(600):
        contorno, furos = _poligono(sorteio)
        assert _ou_erro(triangulacao.triangular, contorno, furos) == _ou_erro(_triangular_antes, contorno, furos)


@pytest.mark.parametrize("girada", [0.0, 17.0, 90.0])
def test_triangulacao_igual_a_de_antes_na_laje_com_cubetas(monkeypatch, girada):
    """Laje de 12 × 10 módulos (cerca de 110 cubetas): a grade dos nós, a ordem das pontes em lotes e a memória dos
    cantos entram todas; com o giro de 17° as distâncias deixam de ser exatas na grade."""
    _sem_guardar(monkeypatch)
    contorno, furos = _laje_com_cubetas(12, 10, girada)
    novo = triangulacao.triangular(contorno, furos)
    assert novo == _triangular_antes(contorno, furos)
    area = pg.area(contorno) - sum(pg.area(f) for f in furos)
    assert triangulacao._area_triangulos(*novo) == pytest.approx(area, rel=1e-12)


def test_triangulacao_guardada_devolve_listas_novas_iguais(monkeypatch):
    _sem_guardar(monkeypatch)
    contorno, furos = _laje_com_cubetas(8, 8)
    a = triangulacao.triangular(contorno, furos)
    b = triangulacao.triangular([tuple(p) for p in contorno], [list(f) for f in furos])
    assert a == b and a[0] is not b[0] and a[1] is not b[1]
    b[1].clear()
    assert triangulacao.triangular(contorno, furos) == a


def test_ordem_em_lotes_igual_ao_argsort_estavel():
    import numpy as np
    sorteio = np.random.default_rng(3)
    for tamanho in (5, 300, 5000):
        v = np.round(sorteio.uniform(0, 50, tamanho), 1)          # muitos empates
        v[sorteio.integers(0, tamanho, 3)] = np.nan
        assert list(triangulacao._em_ordem(v)) == np.argsort(v, kind="stable").tolist()


def test_folga_do_triangulo_cobre_os_pontos_aceitos():
    """Todo ponto que `_dentro_do_triangulo` aceita fica na caixa do triângulo com a folga (inclusive em triângulos
    finos, onde a tolerância de 1e-12 no produto vira mais de 1 µm)."""
    sorteio = random.Random(11)
    for _ in range(400):
        a = (sorteio.uniform(-50, 50), sorteio.uniform(-50, 50))
        b = (a[0] + sorteio.uniform(-5, 5), a[1] + sorteio.uniform(-5, 5))
        t = sorteio.choice([1e-13, 1e-9, 1e-4, 0.3])
        c = (a[0] + (b[0] - a[0]) * 0.5 - (b[1] - a[1]) * t, a[1] + (b[1] - a[1]) * 0.5 + (b[0] - a[0]) * t)
        if _cruz(a, b, c) <= EPS:
            continue
        folga = triangulacao._folga_do_triangulo(a, b, c)
        assert folga is not None
        fx, fy = folga
        for _k in range(200):
            p = (sorteio.uniform(min(a[0], b[0], c[0]) - 3 * fx, max(a[0], b[0], c[0]) + 3 * fx),
                 sorteio.uniform(min(a[1], b[1], c[1]) - 3 * fy, max(a[1], b[1], c[1]) + 3 * fy))
            if triangulacao._dentro_do_triangulo(p, a, b, c):
                assert min(a[0], b[0], c[0]) - fx <= p[0] <= max(a[0], b[0], c[0]) + fx
                assert min(a[1], b[1], c[1]) - fy <= p[1] <= max(a[1], b[1], c[1]) + fy


# --- recorte: o cortador guardado e só as peças perto do triângulo -----------------------------------------------
def _laje_prisma(contorno, furos, z0=2.88, z1=3.0):
    return Prisma("l", "l", "Laje", "pav", 1, tuple(map(tuple, contorno)), tuple(tuple(map(tuple, f)) for f in furos),
                  z0, z1)


def _lance(x0, x1, y0, y1, z0, z1):
    return Prisma("e", "e", "Escada", "pav", 1, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), (), z0, z1)


def test_recorte_pelas_pecas_perto_igual_ao_de_todas(monkeypatch):
    """O lance atravessa a laje com cubetas: o recorte só com as peças cuja caixa toca a do triângulo sai idêntico ao
    recorte com todas as peças (a peça longe daria um pedaço vazio)."""
    contorno, furos = _laje_com_cubetas(10, 8)
    laje = _laje_prisma(contorno, furos)
    lance = _lance(1.05, 3.33, 1.0, 4.7, 2.5, 3.3)
    novo = recorte_malha.recortar_solido(lance, [laje])
    recorte_malha._CORTADORES.clear()
    monkeypatch.setattr(recorte_malha, "_pecas_perto", lambda c, caixa: c.pecas)
    antes = recorte_malha.recortar_solido(lance, [laje])
    assert novo.vertices == antes.vertices and novo.triangulos == antes.triangulos and novo.volume == antes.volume


def test_caixa_da_peca_cobre_o_triangulo_afastado_de_tol():
    """A caixa da peça (triângulo fino, de canto pontudo) contém os cantos do triângulo com os lados afastados de TOL
    (a região que o recorte aceita), conferidos pelo próprio teste dos planos."""
    contorno = [(0.0, 0.0), (5.0, 0.0), (5.0, 1e-4)]
    laje = _laje_prisma(contorno, [], 0.0, 0.2)
    c = recorte_malha._cortador_do_prisma(laje)
    (peca,) = c.pecas
    caixa = recorte_malha._caixa_da_peca(peca)
    assert caixa is not None
    import numpy as np
    for x in np.linspace(-1e-2, 5.01, 2001):
        for y in np.linspace(-1e-2, 1e-2, 201):
            if all(a * x + b * y + d <= recorte_malha.TOL for a, b, _c, d in peca[2:]):
                assert caixa[0] <= x <= caixa[3] and caixa[1] <= y <= caixa[4]


def test_cortador_guardado_pelo_valor_do_prisma():
    recorte_malha._CORTADORES.clear()
    contorno, furos = _laje_com_cubetas(4, 4)
    a = recorte_malha.cortador_do_prisma(_laje_prisma(contorno, furos))
    b = recorte_malha.cortador_do_prisma(_laje_prisma([tuple(p) for p in contorno], furos))
    assert a is b
    c = recorte_malha.cortador_do_prisma(_laje_prisma(contorno, furos, z1=3.01))
    assert c is not a
    d = recorte_malha.cortador_do_prisma(_laje_prisma([(-0.0 if x == 0 else x, y) for x, y in contorno], furos))
    assert d is not a                     # −0,0 e 0,0 não se confundem


# --- emendas: os lados de q uma vez, pela caixa --------------------------------------------------------------------
def _emendas_antes(saida):
    """`marcar_emendas` de antes, sem a busca pelos lados perto (resultado: {id do prisma: emendas})."""
    grupos = {}
    for lista in saida.values():
        for p in lista:
            if not getattr(p, "vertices", ()) and p.tipo not in ("Cubeta", "Enchimento"):
                grupos.setdefault(p.elemento_id, []).append(p)
    resultado = {}
    for lista in saida.values():
        for p in lista:
            outros = grupos.get(p.elemento_id, [])
            if len(outros) < 2 or p.tipo in ("Cubeta", "Enchimento"):
                continue
            acima = [q for q in outros if q is not p and abs(q.z0 - p.z1) <= encontros.TOL_Z]
            abaixo = [q for q in outros if q is not p and abs(q.z1 - p.z0) <= encontros.TOL_Z]
            marcas = set()
            for ia, anel in enumerate(encontros._aneis_da_malha(p)):
                m = len(anel)
                for i in range(m):
                    a, b = anel[i], anel[(i + 1) % m]
                    comp = math.dist(a, b)
                    if comp < 1e-9:
                        continue
                    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                    dentro = (meio[0] - (b[1] - a[1]) / comp * 1e-3, meio[1] + (b[0] - a[0]) / comp * 1e-3)
                    for cota, vizinhos in (("z1", acima), ("z0", abaixo)):
                        for q in vizinhos:
                            if not encontros._dentro(dentro, q):
                                continue
                            if any(encontros._contido(a, b, an[j], an[(j + 1) % len(an)])
                                   for an in encontros._aneis_da_malha(q) for j in range(len(an))):
                                marcas.add((ia, i, cota))
                                break
            resultado[p.id] = frozenset(marcas)
    return resultado


def test_emendas_iguais_as_de_antes():
    """Dois trechos empilhados da mesma laje com cubetas (lados coincidentes em todos os furos), um pilar em dois
    lances com a seção mudando e uma viga com trechos de contornos diferentes."""
    contorno, furos = _laje_com_cubetas(5, 4)
    sorteio = random.Random(5)
    saida = {
        "laje": [Prisma("l1", "L", "Laje", "pav", 1, tuple(contorno), tuple(map(tuple, furos)), 2.8, 2.9),
                 Prisma("l2", "L", "Laje", "pav", 1, tuple(contorno), tuple(map(tuple, furos[:-3])), 2.9, 3.0)],
        "pilar": [Prisma("p1", "P", "Pilar", "pav", 1, ((0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)), (), 0, 2.8),
                  Prisma("p2", "P", "Pilar", "pav", 1, ((0, 0), (0.2, 0), (0.2, 0.4), (0, 0.4)), (), 2.8, 5.6)],
        "viga": [Prisma(f"v{k}", "V", "Viga", "pav", 1,
                        ((0, 0), (4, 0), (4, 0.2 + sorteio.choice([0, 0.05])), (0, 0.2)), (), 2.4 + 0.3 * k,
                        2.7 + 0.3 * k) for k in range(3)],
    }
    antes = _emendas_antes(saida)
    encontros.marcar_emendas(saida, [p for lista in saida.values() for p in lista])
    novo = {p.id: frozenset(getattr(p, "emendas", frozenset())) for lista in saida.values() for p in lista}
    assert any(antes.values())
    for ident, marcas in antes.items():
        assert novo[ident] == marcas
