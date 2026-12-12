"""Triangulação de polígono simples com furos, para a malha 3D das extrusões (I.3, ADR-0006).

Método do corte de orelhas ("ear clipping") com pontes até os furos (Eberly, D. "Triangulation by Ear Clipping",
Geometric Tools, 2002–2015): cada furo é ligado ao contorno pelo segmento mais curto que não cruza nenhuma aresta,
o que transforma contorno + furos num único polígono degenerado; depois se cortam orelhas até sobrar um triângulo.
Para V vértices e H furos saem V + 2H − 2 triângulos (cada ponte duplica dois vértices).

Os índices dos triângulos apontam para a lista `contorno + furo 1 + furo 2 + …` (sem vértices repetidos), na ordem
anti-horária vista de cima. O custo é O(V²) por furo e O(V²) no corte, suficiente para plantas de laje.

`triangular_robusto` (05/12/2026, recorte 3D das escadas): o corte de orelhas confia que o polígono é simples; num
resto de recorte com arestas a menos de 1 µm uma da outra ele devolve, sem erro, triângulos que se sobrepõem (área a
mais) ou levanta erro. A versão robusta confere a soma das áreas e, se não bate, decompõe a região em trapézios
por faixas verticais (decomposição trapezoidal: de Berg et al., «Computational Geometry», 3ª ed., 2008, cap. 6), que
vale para qualquer conjunto de anéis pela regra do número de voltas (contorno anti-horário, furos horários).

`triangular_aneis` (07/12/2026, vista 3D da OBRA-2): `triangular_robusto` com os pontos começando pelos vértices dos
anéis na ordem recebida, como `triangular`, para quem monta as paredes do prisma pelos mesmos índices (malha 3D). A
laje treliçada da OBRA-2 deu um contorno de nervuras ligadas por uma espinha de largura < 1 µm que as pontas das
nervuras atravessam por 0,5 µm (auto-interseção): o corte de orelhas recusava e a vista 3D inteira não abria.
"""
from __future__ import annotations

import math
import threading
from collections import OrderedDict
from typing import Sequence

import numpy as np

from estructo.geometria import poligonos as pg

Ponto = tuple[float, float]
EPS = 1e-12


def _cruz(o: Ponto, a: Ponto, b: Ponto) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _cruzam_propriamente(a: Ponto, b: Ponto, c: Ponto, d: Ponto) -> bool:
    """Os segmentos ab e cd se cruzam num ponto interior aos dois (encostar na ponta não conta)."""
    d1, d2 = _cruz(c, d, a), _cruz(c, d, b)
    d3, d4 = _cruz(a, b, c), _cruz(a, b, d)
    return ((d1 > EPS and d2 < -EPS) or (d1 < -EPS and d2 > EPS)) and \
           ((d3 > EPS and d4 < -EPS) or (d3 < -EPS and d4 > EPS))


def _dentro_do_triangulo(p: Ponto, a: Ponto, b: Ponto, c: Ponto) -> bool:
    """p dentro do triângulo anti-horário abc ou sobre a borda."""
    return _cruz(a, b, p) >= -EPS and _cruz(b, c, p) >= -EPS and _cruz(c, a, p) >= -EPS


def _no_meio(p: Ponto, a: Ponto, b: Ponto) -> bool:
    """p sobre o segmento ab, fora das pontas."""
    if abs(_cruz(a, b, p)) > EPS:
        return False
    t = (p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])
    return EPS < t < (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 - EPS


def _ponte(anel: list[int], furo: list[int], pts: list[Ponto],
           arestas: list[tuple[int, int]], xy: np.ndarray | None = None,
           arestas_np: tuple[np.ndarray, np.ndarray] | None = None) -> tuple[list[int], tuple[int, int]]:
    """Liga o furo ao anel pelo par (vértice do furo, vértice do anel) mais curto que enxerga sem cruzar arestas e
    que entra no polígono pelo lado de dentro do canto do anel.

    Otimização (04/12/2026, travamento ao abrir o projeto: 3,8 s de 4,2 s da malha 3D estavam aqui): os pares são
    testados do mais curto para o mais longo (empate: a ordem da varredura furo × anel) e o primeiro que passa é o
    escolhido. É o mesmo par que a varredura completa guardava (o menor `d` válido; no empate, o primeiro visto), com
    as mesmas contas, só sem testar os pares mais longos. O teste barato do canto vem antes dos de cruzamento.

    11/12/2026 (laje do OBRA-7 com 914 cubetas: 16 s só nas pontes): com `xy` (os pontos em numpy) e `arestas_np`,
    as distâncias, os cruzamentos e o «vértice no meio» são contados em vetor, com as mesmas operações de ponto
    flutuante, uma a uma (subtração, produto, soma; sem `**`, que no Python chama o `pow` da biblioteca C e pode
    diferir do produto no último bit). A ordem dos pares sai da distância em vetor; perto do par escolhido, onde o
    último bit poderia trocar a ordem, os pares são reordenados pela conta exata do Python (`_par_exato`). O par
    escolhido e a ligação saem bit a bit iguais aos do laço."""
    if xy is None:
        xy = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
    if arestas_np is None:
        arr = np.asarray(arestas, dtype=np.int64).reshape(-1, 2)
        arestas_np = (arr[:, 0], arr[:, 1])
    n_anel = len(anel)
    fi = np.asarray(furo, dtype=np.int64)
    ai = np.asarray(anel, dtype=np.int64)
    dx = xy[fi, 0][:, None] - xy[ai, 0][None, :]
    dy = xy[fi, 1][:, None] - xy[ai, 1][None, :]
    aprox = (dx * dx + dy * dy).ravel()       # par (furo k, anel pos) na posição k * n_anel + pos, a ordem da varredura
    eu, ev = arestas_np
    cx, cy = xy[eu, 0], xy[eu, 1]
    dxa, dya = xy[ev, 0], xy[ev, 1]
    mx, my = xy[:, 0], xy[:, 1]

    def passa(i: int, pos: int) -> bool:
        j = anel[pos]
        a, b = pts[i], pts[j]
        ant, prox = pts[anel[pos - 1]], pts[anel[(pos + 1) % n_anel]]
        # o segmento sai de b para dentro do polígono: entre as arestas b→prox e b→ant (canto convexo ou côncavo)
        if _cruz(ant, b, prox) >= 0:           # canto convexo: a precisa ficar dos dois lados internos
            dentro = _cruz(b, prox, a) >= -EPS and _cruz(ant, b, a) >= -EPS
        else:                                   # canto côncavo: basta não estar na fatia externa
            dentro = not (_cruz(b, prox, a) < -EPS and _cruz(ant, b, a) < -EPS)
        if not dentro:
            return False
        # _cruzam_propriamente(a, b, c, d) para todas as arestas cd, nas mesmas contas de `_cruz`
        d1 = (dxa - cx) * (a[1] - cy) - (dya - cy) * (a[0] - cx)
        d2 = (dxa - cx) * (b[1] - cy) - (dya - cy) * (b[0] - cx)
        bax, bay = b[0] - a[0], b[1] - a[1]
        d3 = bax * (cy - a[1]) - bay * (cx - a[0])
        d4 = bax * (dya - a[1]) - bay * (dxa - a[0])
        if np.any((((d1 > EPS) & (d2 < -EPS)) | ((d1 < -EPS) & (d2 > EPS)))
                  & (((d3 > EPS) & (d4 < -EPS)) | ((d3 < -EPS) & (d4 > EPS)))):
            return False
        # _no_meio(pts[m], a, b) para todo m fora de (i, j): a ponte não pode passar por cima de outro vértice
        cr = bax * (my - a[1]) - bay * (mx - a[0])
        t = (mx - a[0]) * bax + (my - a[1]) * bay
        limite = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 - EPS
        sobre = (np.abs(cr) <= EPS) & (EPS < t) & (t < limite)
        sobre[i] = sobre[j] = False
        return not bool(np.any(sobre))

    escolhido = None
    for idx in _em_ordem(aprox):
        k, pos = divmod(idx, n_anel)
        if passa(furo[k], pos):
            escolhido = idx
            break
    if escolhido is None:
        raise ValueError("furo sem ponte visível até o contorno")
    # perto do escolhido, a ordem exata do laço: (d do Python, ordem da varredura); os pares mais curtos que a janela
    # já foram recusados acima, e um par que no Python vem antes do escolhido tem a distância em vetor dentro dela
    alvo = aprox[escolhido]
    janela = np.nonzero(np.abs(aprox - alvo) <= 1e-12 * abs(alvo) + 1e-300)[0]
    if len(janela) > 1:
        exatos = sorted((_par_exato(pts, furo[int(w) // n_anel], anel[int(w) % n_anel]), int(w)) for w in janela)
        for _d, w in exatos:
            if w == escolhido or passa(furo[w // n_anel], w % n_anel):
                escolhido = w
                break
    k, pos = divmod(escolhido, n_anel)
    i = furo[k]
    volta = furo[k:] + furo[:k] + [i]
    return anel[:pos + 1] + volta + anel[pos:], (i, anel[pos])


def _em_ordem(valores: np.ndarray, lote: int = 64):
    """Os índices de `valores` em ordem crescente (empate: o índice menor), em lotes: só os primeiros são ordenados
    (o primeiro par que passa costuma estar entre os mais curtos). Mesma ordem de `argsort(kind="stable")`."""
    total = len(valores)
    if total <= 4 * lote:
        yield from np.argsort(valores, kind="stable").tolist()
        return
    acima = -np.inf
    restantes = valores
    while True:
        resto = restantes[restantes > acima] if acima > -np.inf else restantes[~np.isnan(restantes)]
        if not len(resto):
            yield from np.flatnonzero(np.isnan(valores)).tolist()     # NaN por último, como no argsort
            return
        k = min(lote, len(resto)) - 1
        limite = np.partition(resto, k)[k]
        sel = np.flatnonzero((valores > acima) & (valores <= limite))
        yield from sel[np.argsort(valores[sel], kind="stable")].tolist()
        acima = limite
        lote *= 4


def _par_exato(pts: list[Ponto], i: int, j: int) -> float:
    a, b = pts[i], pts[j]
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _aberto(anel: Sequence[Ponto]) -> list[Ponto]:
    """Anel sem o último ponto repetido (contorno "fechado")."""
    pts = [tuple(map(float, p)) for p in anel]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    return pts


_GUARDADAS: OrderedDict = OrderedDict()
_GUARDADAS_MAX = 64
_GUARDAR_A_PARTIR = 200       # vértices: só os polígonos grandes (as lajes com cubetas) ficam guardados
# MS.4 (11/12/2026): a vista 3D na tela triangula noutra linha (`RendererVTK.malhas_em_segundo_plano`); a memória é
# lida e gravada pelas duas, então cada consulta e gravação passa pela trava (a conta fica fora dela)
_TRAVA = threading.Lock()


def _guardada(memo: OrderedDict, chave, fazer):
    with _TRAVA:
        guardada = memo.get(chave)
        if guardada is not None:
            memo.move_to_end(chave)
    if guardada is None:
        guardada = fazer()
        with _TRAVA:
            memo[chave] = guardada
            if len(memo) > _GUARDADAS_MAX:
                memo.popitem(last=False)
    return list(guardada[0]), list(guardada[1])


def triangular(contorno: Sequence[Ponto], furos: Sequence[Sequence[Ponto]] = ()) -> tuple[list[Ponto], list[tuple[int, int, int]]]:
    """`_triangular` guardada pelos bits dos anéis (11/12/2026: a mesma laje com 914 cubetas era triangulada pela
    malha da vista e por cada cortador do recorte das escadas). Devolve listas novas (quem recebe pode mexer)."""
    tamanho = len(contorno) + sum(len(f) for f in furos)
    if tamanho < _GUARDAR_A_PARTIR:
        return _triangular(contorno, furos)
    chave = (tuple((float(x).hex(), float(y).hex()) for x, y in contorno),
             tuple(tuple((float(x).hex(), float(y).hex()) for x, y in f) for f in furos))
    return _guardada(_GUARDADAS, chave, lambda: _triangular(contorno, furos))


def _triangular(contorno: Sequence[Ponto], furos: Sequence[Sequence[Ponto]] = ()) -> tuple[list[Ponto], list[tuple[int, int, int]]]:
    """Devolve (pontos, triângulos). `pontos` = contorno + furos, cada um na ordem recebida
    (sem o ponto final repetido de um anel fechado); os triângulos saem
    anti-horários. Supõe contorno simples e furos disjuntos dentro dele (a validação da laje garante, H.1)."""
    externo = _aberto(contorno)
    if len(externo) < 3:
        raise ValueError("contorno com menos de 3 vértices")
    pts: list[Ponto] = list(externo)
    anel = list(range(len(externo)))
    if pg.area_assinada(externo) < 0:
        anel.reverse()
    arestas = [(anel[k], anel[(k + 1) % len(anel)]) for k in range(len(anel))]
    aneis_furos = []
    for f in furos:
        base = len(pts)
        f = _aberto(f)
        pts.extend(f)
        idx = list(range(base, base + len(f)))
        if pg.area_assinada([pts[i] for i in idx]) > 0:
            idx.reverse()                       # furos em sentido horário
        aneis_furos.append(idx)
        arestas += [(idx[k], idx[(k + 1) % len(idx)]) for k in range(len(idx))]
    # furos da direita para a esquerda (a ordem de Eberly; aqui só deixa as pontes curtas)
    xy = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
    if aneis_furos:
        arr = np.asarray(arestas, dtype=np.int64).reshape(-1, 2)
        eu, ev = arr[:, 0], arr[:, 1]
    for idx in sorted(aneis_furos, key=lambda ix: -max(pts[i][0] for i in ix)):
        anel, ponte = _ponte(anel, idx, pts, arestas, xy, (eu, ev))
        arestas.append(ponte)                   # a ponte seguinte não pode cruzar esta
        eu, ev = np.append(eu, ponte[0]), np.append(ev, ponte[1])
    return pts, _cortar_orelhas(anel, pts, xy)


_EPS_FOLGA = 1e-9      # tolerância do `_dentro_do_triangulo` (1e-12) com folga para o arredondamento das contas
_COORD_MAX = 1e5       # m: acima disso o arredondamento passa da folga e a grade não é usada


def _folga_do_triangulo(a: Ponto, b: Ponto, c: Ponto) -> tuple[float, float] | None:
    """Quanto um ponto que `_dentro_do_triangulo` aceita pode ficar fora da caixa do triângulo abc (anti-horário).
    Com e1, e2, e3 os três produtos do teste (todos ≥ −EPS), a soma deles é 2A = `_cruz(a, b, c)` para qualquer
    ponto e o ponto é a média dos vértices com pesos e/2A (coordenadas baricêntricas), cada peso ≥ −EPS/2A; então
    x ≤ xmax + 2·(EPS/2A)·largura (e o mesmo para baixo e em y). Usa `_EPS_FOLGA` no lugar de EPS e soma 1e-9 m."""
    dois_a = _cruz(a, b, c)
    if not dois_a > 0 or max(abs(a[0]), abs(a[1]), abs(b[0]), abs(b[1]), abs(c[0]), abs(c[1])) > _COORD_MAX:
        return None
    eps = _EPS_FOLGA / dois_a
    largura = max(a[0], b[0], c[0]) - min(a[0], b[0], c[0])
    altura = max(a[1], b[1], c[1]) - min(a[1], b[1], c[1])
    return 2 * eps * largura + 1e-9, 2 * eps * altura + 1e-9


class _Grade:
    """Nós do corte de orelhas numa grade fixa (os nós não se movem; o cortado só deixa de valer): a busca dos nós
    perto da caixa de um triângulo. `perto` devolve None quando a caixa cobre boa parte da grade (aí a conta vai em
    todos os nós)."""

    def __init__(self, nx: np.ndarray, ny: np.ndarray) -> None:
        self.n = len(nx)
        self.ok = self.n >= 64 and bool(np.all(np.isfinite(nx)) and np.all(np.isfinite(ny)))
        if not self.ok:
            return
        self.x0, self.y0 = float(nx.min()), float(ny.min())
        lx, ly = float(nx.max()) - self.x0, float(ny.max()) - self.y0
        lado = max(math.sqrt(max(lx * ly, 1e-18) / self.n) * 2.0, max(lx, ly) / 2048.0, 1e-9)
        self.lado = lado
        self.cols = int(lx / lado) + 1
        self.lins = int(ly / lado) + 1
        cx = np.minimum((nx - self.x0) // lado, self.cols - 1).astype(np.int64)
        cy = np.minimum((ny - self.y0) // lado, self.lins - 1).astype(np.int64)
        chave = cy * self.cols + cx
        ordem = np.argsort(chave, kind="stable")
        self.ordem = ordem
        self.chaves = chave[ordem]

    def perto(self, a: Ponto, b: Ponto, c: Ponto) -> np.ndarray | None:
        if not self.ok:
            return None
        folga = _folga_do_triangulo(a, b, c)
        if folga is None:
            return None
        fx, fy = folga
        xa, xb = min(a[0], b[0], c[0]) - fx, max(a[0], b[0], c[0]) + fx
        ya, yb = min(a[1], b[1], c[1]) - fy, max(a[1], b[1], c[1]) + fy
        c0 = max(0, int((xa - self.x0) // self.lado))
        c1 = min(self.cols - 1, int((xb - self.x0) // self.lado))
        l0 = max(0, int((ya - self.y0) // self.lado))
        l1 = min(self.lins - 1, int((yb - self.y0) // self.lado))
        if c1 < c0 or l1 < l0:
            return np.zeros(0, dtype=np.int64)
        if (c1 - c0 + 1) * (l1 - l0 + 1) * 8 > self.cols * self.lins:
            return None
        partes = []
        for lin in range(l0, l1 + 1):
            i0 = np.searchsorted(self.chaves, lin * self.cols + c0, side="left")
            i1 = np.searchsorted(self.chaves, lin * self.cols + c1, side="right")
            if i1 > i0:
                partes.append(self.ordem[i0:i1])
        return np.concatenate(partes) if partes else np.zeros(0, dtype=np.int64)


def _cortar_orelhas(anel: list[int], pts: list[Ponto], xy: np.ndarray | None = None) -> list[tuple[int, int, int]]:
    """Corta, a cada volta, a primeira orelha da lista (da posição 0 em diante).

    Otimização (11/12/2026, abrir obra grande: a laje do OBRA-7 com 914 cubetas levava 13 s aqui), com o mesmo
    resultado bit a bit:
    - o canto de cada vértice fica guardado com os vizinhos e o motivo de não ser orelha (côncavo, ou um vértice que
      está dentro dele); o mesmo canto com o mesmo vértice ainda na lista dá a mesma resposta sem refazer a conta;
    - depois de um corte na posição k, as posições antes de k − 1 continuam não sendo orelha (mesmos vizinhos, mesmo
      vértice dentro), salvo as que tinham dentro o vértice cortado e a 0, se o corte mexeu no vizinho dela; a volta
      seguinte começa na menor dessas posições, em vez da 0;
    - «algum vértice dentro do triângulo» é contado em vetor (numpy), com as mesmas contas de `_dentro_do_triangulo`
      e as mesmas exclusões (os três vértices, pelo índice e pela coordenada)."""
    tri: list[tuple[int, int, int]] = []
    lista = list(anel)
    if xy is None:
        xy = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
    # com furos, a ponte repete vértices na lista: o canto guardado é o de cada ocorrência (nó), não o do vértice
    nos = list(range(len(lista)))
    ni = np.asarray(lista, dtype=np.int64)            # vértice de cada nó (fixo; o nó cortado sai de `vivo`)
    nx, ny = xy[ni, 0].copy(), xy[ni, 1].copy()
    vivo = np.ones(len(lista), dtype=bool)
    vivos = set(nos)
    memo: dict[int, tuple[int, int, int]] = {}   # nó → (nó anterior, nó seguinte, nó bloqueador); -1 = côncavo/plano
    bloqueia: dict[int, set[int]] = {}           # nó bloqueador → nós cujo canto ele bloqueia
    grade = _Grade(nx, ny)
    inicio = 0
    guarda = 0

    def bloqueador(ia: int, ib: int, ic: int, a: Ponto, b: Ponto, c: Ponto) -> int:
        """Um nó da lista dentro do triângulo abc (ou na borda), fora dos três vértices; -2 se nenhum. Só os nós da
        grade perto da caixa do triângulo (`_folga_do_triangulo`) entram na conta; a conta é a de sempre. Lista curta:
        o laço em Python, como antes (o vetor só compensa com muitos nós)."""
        if len(lista) <= 48:
            for no, m in zip(nos, lista):
                if m in (ia, ib, ic):
                    continue
                p = pts[m]
                if p in (a, b, c):
                    continue
                if _dentro_do_triangulo(p, a, b, c):
                    return no
            return -2
        cand = grade.perto(a, b, c)
        if cand is None:
            cand = np.flatnonzero(vivo)
        else:
            cand = cand[vivo[cand]]
        if not len(cand):
            return -2
        px, py, pi = nx[cand], ny[cand], ni[cand]
        e1 = (b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0])
        e2 = (c[0] - b[0]) * (py - b[1]) - (c[1] - b[1]) * (px - b[0])
        e3 = (a[0] - c[0]) * (py - c[1]) - (a[1] - c[1]) * (px - c[0])
        dentro = (e1 >= -EPS) & (e2 >= -EPS) & (e3 >= -EPS)
        dentro &= (pi != ia) & (pi != ib) & (pi != ic)
        for q in (a, b, c):
            dentro &= ~((px == q[0]) & (py == q[1]))
        achados = np.flatnonzero(dentro)
        return int(cand[achados[0]]) if len(achados) else -2

    def tirar(k: int) -> None:
        no = nos[k]
        del lista[k], nos[k]
        vivo[no] = False
        vivos.discard(no)
        memo.pop(no, None)

    while len(lista) > 3:
        n = len(lista)
        cortou = False
        for k in range(min(inicio, n - 1), n):
            na, nb, nc = nos[k - 1], nos[k], nos[(k + 1) % n]
            guardado = memo.get(nb)
            if guardado is not None and guardado[0] == na and guardado[1] == nc and \
                    (guardado[2] < 0 or guardado[2] in vivos):
                continue                        # o mesmo canto, ainda côncavo ou com o mesmo nó dentro
            ia, ib, ic = lista[k - 1], lista[k], lista[(k + 1) % n]
            a, b, c = pts[ia], pts[ib], pts[ic]
            if _cruz(a, b, c) <= EPS:
                memo[nb] = (na, nc, -1)
                continue                        # canto côncavo ou plano: não é orelha
            m = bloqueador(ia, ib, ic, a, b, c)
            if m >= 0:
                memo[nb] = (na, nc, m)
                bloqueia.setdefault(m, set()).add(nb)
                continue
            tri.append((ia, ib, ic))
            tirar(k)
            voltar = [k - 1 if k >= 1 else 0]
            if k == 0 or k == n - 1:
                voltar.append(0)                # o vizinho da posição 0 mudou (a lista é circular)
            for v in bloqueia.pop(nb, ()):
                if v in vivos and memo.get(v, (0, 0, -1))[2] == nb:
                    voltar.append(nos.index(v))
            inicio = max(0, min(voltar))
            cortou = True
            break
        if not cortou:
            # sobraram só cantos planos (vértices colineares): remove um deles e segue
            for k in range(len(lista)):
                a, b, c = pts[lista[k - 1]], pts[lista[k]], pts[lista[(k + 1) % len(lista)]]
                if abs(_cruz(a, b, c)) <= EPS:
                    tirar(k)
                    inicio = 0
                    cortou = True
                    break
        guarda += 1
        if not cortou or guarda > 10 * len(anel) + 10:
            raise ValueError("polígono não triangulável (auto-interseção?)")
    if len(lista) == 3 and _cruz(pts[lista[0]], pts[lista[1]], pts[lista[2]]) > EPS:
        tri.append(tuple(lista))
    return tri


def _area_triangulos(pts: list[Ponto], tris: list[tuple[int, int, int]]) -> float:
    return sum(_cruz(pts[a], pts[b], pts[c]) for a, b, c in tris) / 2


def trapezios(aneis: Sequence[Sequence[Ponto]]) -> tuple[list[Ponto], list[tuple[int, int, int]]]:
    """Triângulos (anti-horários) da região de número de voltas > 0 dos anéis, por faixas verticais entre as
    abscissas dos vértices (de Berg et al., 2008, cap. 6). Em cada faixa nenhuma aresta começa nem termina, então as
    arestas que a atravessam ficam ordenadas em y pelo meio da faixa; cruzar uma aresta que anda para +x soma uma
    volta e uma que anda para −x tira uma (contorno anti-horário: a de baixo anda para +x; furo horário: o contrário).
    Entre duas arestas com volta > 0 fica um trapézio, partido em dois triângulos. Os vértices novos ficam sobre as
    arestas dos anéis (junção em T com a face vizinha: a superfície continua fechada, sem fresta)."""
    aneis = [_aberto(a) for a in aneis]
    arestas = [(a[k], a[(k + 1) % len(a)]) for a in aneis for k in range(len(a)) if a[k][0] != a[(k + 1) % len(a)][0]]
    xs = sorted({p[0] for a in aneis for p in a})
    pts: list[Ponto] = []
    indice: dict[Ponto, int] = {}
    tris: list[tuple[int, int, int]] = []

    def no(p: Ponto) -> int:
        if p not in indice:
            indice[p] = len(pts)
            pts.append(p)
        return indice[p]

    def y_em(a: Ponto, b: Ponto, x: float) -> float:
        if x == a[0]:
            return a[1]
        if x == b[0]:
            return b[1]
        return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])

    for x0, x1 in zip(xs, xs[1:]):
        xm = (x0 + x1) / 2
        cortes = []
        for a, b in arestas:
            if min(a[0], b[0]) <= x0 and max(a[0], b[0]) >= x1:
                cortes.append((y_em(a, b, xm), y_em(a, b, x0), y_em(a, b, x1), 1 if b[0] > a[0] else -1))
        cortes.sort()
        voltas = 0
        for k in range(len(cortes) - 1):
            voltas += cortes[k][3]
            if voltas <= 0:
                continue
            _ym, b0, b1, _v = cortes[k]
            _ym, t0, t1, _v = cortes[k + 1]
            p00, p10, p11, p01 = (x0, b0), (x1, b1), (x1, t1), (x0, t0)
            for tri in ((p00, p10, p11), (p00, p11, p01)):
                if _cruz(*tri) > 0:
                    tris.append(tuple(no(q) for q in tri))
    return pts, tris


def triangular_robusto(contorno: Sequence[Ponto], furos: Sequence[Sequence[Ponto]] = (),
                       tolerancia: float = 1e-9) -> tuple[list[Ponto], list[tuple[int, int, int]]]:
    """`triangular` conferido: a soma das áreas dos triângulos tem de dar a área do contorno menos a dos furos (com a
    `tolerancia` relativa, mais 1e-12 m² de arredondamento); se não dá, ou se o corte de orelhas recusa o polígono,
    a região sai pelos `trapezios`. O polígono que o corte de orelhas resolve sai bit a bit igual a `triangular`."""
    externo = _aberto(contorno)
    if pg.area_assinada(externo) < 0:
        externo = externo[::-1]
    internos = []
    for f in furos:
        f = _aberto(f)
        internos.append(f[::-1] if pg.area_assinada(f) > 0 else f)
    alvo = pg.area_assinada(externo) + sum(pg.area_assinada(f) for f in internos)
    try:
        pts, tris = triangular(contorno, furos)
        if abs(_area_triangulos(pts, tris) - alvo) <= tolerancia * abs(alvo) + 1e-12:
            return pts, tris
    except ValueError:
        pass
    return trapezios([externo, *internos])


def triangular_aneis(contorno: Sequence[Ponto], furos: Sequence[Sequence[Ponto]] = ()
                     ) -> tuple[list[Ponto], list[tuple[int, int, int]]]:
    """`triangular_robusto` em que os pontos sempre começam por `contorno + furo 1 + furo 2 + …` (abertos, na ordem
    recebida), como em `triangular`. Quando a região sai pelos trapézios, os pontos deles vêm depois dos dos anéis
    (repetidos onde coincidem) e os triângulos apontam para eles; o polígono que o corte de orelhas resolve sai bit a
    bit igual a `triangular`."""
    base = _aberto(contorno) + [q for f in furos for q in _aberto(f)]
    pts, tris = triangular_robusto(contorno, furos)
    if pts == base:
        return pts, tris
    n = len(base)
    return base + pts, [(a + n, b + n, c + n) for a, b, c in tris]


_TELA_A_PARTIR = 32       # vértices: polígono sem furo e menor que isso fica no corte de orelhas (rápido)


def triangular_tela(contorno: Sequence[Ponto], furos: Sequence[Sequence[Ponto]] = ()
                    ) -> tuple[list[Ponto], list[tuple[int, int, int]]]:
    """Triangulação só para a malha de TELA (vista 3D, viewer): o mesmo contrato de `triangular_aneis` (pontos
    começando por `contorno + furo 1 + …`, abertos, na ordem recebida; triângulos anti-horários), mas o polígono
    grande sai pela triangulação de Delaunay com restrições do GEOS (`shapely.constrained_delaunay_triangles`;
    Shewchuk, «Delaunay refinement algorithms for triangular mesh generation», Comput. Geom. 22, 2002, sem pontos
    novos), em C.

    I1b (fluidez, 11/12/2026): o corte de orelhas em Python levava 25 s ao abrir a OBRA-7 e 10 s a cada pilar movido
    (as lajes vizinhas com cubetas são refeitas). A superfície é a mesma (mesma região, mesmos vértices, mesma área);
    mudam só as diagonais internas da tampa, que a tela não desenha (as arestas vêm dos anéis). O recorte 3D
    (`recorte_malha`), que dá volumes, continua no corte de orelhas. Conferência: a soma das áreas tem de dar a área
    da região e todo vértice tem de ser um dos anéis; senão sai `triangular_aneis`, como antes."""
    base = _aberto(contorno) + [q for f in furos for q in _aberto(f)]
    if len(base) < _TELA_A_PARTIR and not furos:
        return triangular_aneis(contorno, furos)
    if len(base) < _GUARDAR_A_PARTIR:
        return _tela(contorno, furos, base)
    # IU.F46 (11/12/2026): guardada pelos bits dos anéis, como `triangular`: a laje com cubetas que a escada alcança
    # é triangulada pela malha da vista e por cada cortador do recorte 3D (`recorte_malha._pecas_do_prisma`)
    chave = (tuple((float(x).hex(), float(y).hex()) for x, y in contorno),
             tuple(tuple((float(x).hex(), float(y).hex()) for x, y in f) for f in furos))
    return _guardada(_GUARDADAS_TELA, chave, lambda: _tela(contorno, furos, base))


_GUARDADAS_TELA: OrderedDict = OrderedDict()


def _tela(contorno, furos, base: list[Ponto]) -> tuple[list[Ponto], list[tuple[int, int, int]]]:
    """O Delaunay conferido do GEOS ou, se recusado, o caminho de sempre (`triangular_aneis`)."""
    try:
        tris = _delaunay(contorno, furos, base)
    except Exception:                                   # noqa: BLE001 (GEOS recusou: o caminho de sempre)
        tris = None
    if tris is None:
        return triangular_aneis(contorno, furos)
    return base, tris


def _delaunay(contorno, furos, base: list[Ponto]) -> list[tuple[int, int, int]] | None:
    import shapely
    externo = _aberto(contorno)
    internos = [_aberto(f) for f in furos]
    if len(externo) < 3 or any(len(f) < 3 for f in internos):
        return None
    poligono = shapely.Polygon(externo, internos)
    tris = _delaunay_conferido(poligono, externo, internos, base)
    if tris is None and not poligono.is_valid:
        # cubeta encostada no contorno ou noutra cubeta (anel que toca anel): a região pelos anéis unidos; um ponto
        # de cruzamento novo não é vértice dos anéis e a conferência devolve ao caminho de sempre
        tris = _delaunay_conferido(shapely.make_valid(poligono, method="structure"), externo, internos, base)
    return tris


def _delaunay_conferido(poligono, externo, internos, base) -> list[tuple[int, int, int]] | None:
    """Triângulos do GEOS em índices de `base`, anti-horários; None se algum vértice não é dos anéis ou se a soma
    das áreas não dá a da região (o GEOS recebe também o polígono inválido: a conferência decide)."""
    import shapely
    try:
        geo = shapely.constrained_delaunay_triangles(poligono)
    except Exception:                                   # noqa: BLE001
        return None
    coords = shapely.get_coordinates(shapely.get_parts(geo))
    if len(coords) == 0 or len(coords) % 4:
        return None
    tri = coords.reshape(-1, 4, 2)[:, :3, :]
    indice: dict[Ponto, int] = {}
    for k, q in enumerate(base):
        indice.setdefault(q, k)
    try:
        ids = np.asarray([indice[(x, y)] for x, y in tri.reshape(-1, 2).tolist()], dtype=np.int64).reshape(-1, 3)
    except KeyError:
        return None                                      # ponto que não é vértice dos anéis
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    cruz = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    ids = np.where((cruz < 0)[:, None], ids[:, [0, 2, 1]], ids)
    manter = np.abs(cruz) > 0
    ids, cruz = ids[manter], cruz[manter]
    alvo = abs(pg.area_assinada(externo)) - sum(abs(pg.area_assinada(f)) for f in internos)
    if abs(float(np.abs(cruz).sum()) / 2 - alvo) > 1e-9 * abs(alvo) + 1e-12:
        return None
    return [tuple(t) for t in ids.tolist()]
