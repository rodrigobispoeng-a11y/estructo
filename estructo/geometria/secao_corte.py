"""Seção cortada dos sólidos por um plano (I.6c, VIS-06): a face cheia que aparece no plano ou na caixa de corte.

Entrada: a malha fechada dos prismas (pontos, triângulos e o índice do prisma de cada triângulo), como sai de
`estructo_ui.vista3d.malha.malha_de_prismas`; cada prisma tem vértices próprios, então as arestas de um não tocam as
de outro. Só numpy e a triangulação do I.3: sem VTK e sem Qt.

Método (interseção de malha fechada com plano, como em Botsch et al., "Polygon Mesh Processing", 2010, cap. 1):
1. distância com sinal de cada vértice ao plano; vértice sobre o plano é empurrado para o lado mantido (distância
   +ε), o que evita os casos degenerados (face inteira no plano, plano passando por um vértice) sem mudar a seção
   em mais que ε;
2. cada triângulo com vértices dos dois lados corta duas arestas; o ponto de cada aresta é identificado pela
   aresta (par de índices), o que liga os segmentos vizinhos sem comparar coordenadas;
3. os segmentos se encadeiam em anéis fechados (em malha fechada cada ponto tem exatamente dois vizinhos);
4. os anéis vão para coordenadas (u, v) do plano; o anel contido num número ímpar de outros do mesmo prisma é furo;
5. cada contorno com os furos dele é triangulado (`triangular`).

A área sai pela fórmula do polígono (contorno menos furos), que os testes comparam com o cálculo à mão (b × h da
seção do pilar, da viga e da laje).
"""
from __future__ import annotations

from dataclasses import dataclass

import math

import numpy as np

from estructo.geometria import poligonos as pg
from estructo.geometria.triangulacao import triangular

EPS = 1e-9          # m: vértice a menos que isso do plano conta como do lado mantido

Ponto2 = tuple[float, float]


@dataclass
class SecaoCortada:
    prisma: int                        # índice do prisma na lista da malha
    contorno: list[Ponto2]             # (u, v) no plano, anti-horário visto do lado mantido
    furos: list[list[Ponto2]]          # (u, v), horários
    pontos: np.ndarray                 # (V, 3) os vértices da triangulação no espaço
    uv: np.ndarray                     # (V, 2) os mesmos em coordenadas do plano (m), para a hachura
    triangulos: np.ndarray             # (T, 3) índices em `pontos`

    @property
    def area(self) -> float:
        return pg.area(self.contorno) - sum(pg.area(f) for f in self.furos)


def base_do_plano(normal) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(u, v, n) ortonormais com u × v = n. Plano horizontal: u = x, v = y (com n para cima) ou v = −y (n para
    baixo). Plano inclinado ou vertical: u horizontal, v para cima, como a elevação do plano visto de frente."""
    n = np.asarray(normal, dtype=np.float64)
    n = n / np.linalg.norm(n)
    if abs(n[2]) > 0.999:
        u = np.array([1.0, 0.0, 0.0])
    else:
        u = np.cross((0.0, 0.0, 1.0), n)
        u /= np.linalg.norm(u)
    v = np.cross(n, u)
    return u, v, n


def secoes_da_malha(pontos: np.ndarray, triangulos: np.ndarray, elemento: np.ndarray, ponto, normal
                    ) -> list[SecaoCortada]:
    """Seções da malha fechada pelo plano (ponto, normal); a normal aponta para o lado mantido do corte."""
    u, v, n = base_do_plano(normal)
    origem = np.asarray(ponto, dtype=np.float64)
    if len(triangulos) == 0:
        return []
    d = (np.asarray(pontos, dtype=np.float64) - origem) @ n
    d = np.where(np.abs(d) < EPS, EPS, d)
    lado = d[triangulos] > 0                                   # (T, 3)
    cortados = np.nonzero(lado.any(axis=1) & ~lado.all(axis=1))[0]
    if len(cortados) == 0:
        return []
    # vizinhos de cada ponto de corte (aresta → as duas arestas ligadas a ela pelos triângulos cortados)
    vizinhos: dict[tuple[int, int], list[tuple[int, int]]] = {}
    prisma_da_aresta: dict[tuple[int, int], int] = {}
    for t in cortados:
        a, b, c = (int(i) for i in triangulos[t])
        arestas = [tuple(sorted(par)) for par in ((a, b), (b, c), (c, a)) if (d[par[0]] > 0) != (d[par[1]] > 0)]
        if len(arestas) != 2:
            continue
        e0, e1 = arestas
        vizinhos.setdefault(e0, []).append(e1)
        vizinhos.setdefault(e1, []).append(e0)
        prisma_da_aresta[e0] = prisma_da_aresta[e1] = int(elemento[t])
    # anéis
    aneis_por_prisma: dict[int, list[list[Ponto2]]] = {}
    vistos: set[tuple[int, int]] = set()
    for inicio in vizinhos:
        if inicio in vistos:
            continue
        anel, anterior, atual = [], None, inicio
        while atual not in vistos:
            vistos.add(atual)
            anel.append(atual)
            proximos = [e for e in vizinhos[atual] if e != anterior]
            if not proximos:
                break
            anterior, atual = atual, proximos[0]
        if len(anel) < 3:
            continue
        i, j = np.array([e[0] for e in anel]), np.array([e[1] for e in anel])
        t = d[i] / (d[i] - d[j])
        p3 = pontos[i] + (pontos[j] - pontos[i]) * t[:, None]
        rel = p3 - origem
        uv = [(float(x), float(y)) for x, y in zip(rel @ u, rel @ v)]
        aneis_por_prisma.setdefault(prisma_da_aresta[inicio], []).append(uv)
    saida = []
    for prisma, aneis in aneis_por_prisma.items():
        saida += _montar(prisma, aneis, origem, u, v)
    return saida


def _montar(prisma: int, aneis: list[list[Ponto2]], origem, u, v) -> list[SecaoCortada]:
    aneis = [a for a in aneis if pg.area(a) > EPS * EPS]
    profundidade = []
    for k, a in enumerate(aneis):
        teste = _ponto_interno(a)
        profundidade.append(sum(1 for j, b in enumerate(aneis) if j != k and pg.ponto_no_poligono(teste, b) == pg.DENTRO))
    secoes = []
    for k, a in enumerate(aneis):
        if profundidade[k] % 2:
            continue
        contorno = a if pg.area_assinada(a) > 0 else a[::-1]
        furos = []
        for j, b in enumerate(aneis):
            if profundidade[j] == profundidade[k] + 1 and pg.ponto_no_poligono(_ponto_interno(b), a) == pg.DENTRO:
                furos.append(b if pg.area_assinada(b) < 0 else b[::-1])
        planta, tris = triangular(contorno, furos)
        uv = np.asarray(planta, dtype=np.float64)
        p3 = origem + uv[:, :1] * u + uv[:, 1:] * v
        secoes.append(SecaoCortada(prisma, contorno, furos, p3, uv, np.asarray(tris, dtype=np.int64).reshape(-1, 3)))
    return secoes


def _ponto_interno(anel: list[Ponto2]) -> Ponto2:
    """Ponto no meio da primeira aresta, um pouco para dentro (o anel é simples): basta para a contenção entre anéis
    que não se cruzam."""
    sinal = 1.0 if pg.area_assinada(anel) > 0 else -1.0
    (x0, y0), (x1, y1) = anel[0], anel[1]
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = x1 - x0, y1 - y0
    comp = (dx * dx + dy * dy) ** 0.5 or 1.0
    passo = 1e-4
    return (mx - sinal * dy / comp * passo, my + sinal * dx / comp * passo)


def poligono_do_plano_na_caixa(ponto, normal, caixa) -> list[tuple[float, float, float]]:
    """Contorno do plano (ponto, normal) dentro da caixa (xmin, ymin, zmin, xmax, ymax, zmax): o polígono convexo dos
    cruzamentos do plano com as 12 arestas da caixa, em ordem em volta do centro (pedido de 10/11/2026: o plano de
    corte concluído fica só com o contorno). Vazio se o plano não passa pela caixa. Interseção reta–plano:
    t = n·(p − a) / n·(b − a) (O'Rourke, Computational Geometry in C, 2ª ed., seção 7.2)."""
    n = np.asarray(normal, dtype=np.float64)
    n = n / np.linalg.norm(n)
    p0 = np.asarray(ponto, dtype=np.float64)
    x0, y0, z0, x1, y1, z1 = (float(c) for c in caixa)
    cantos = [np.array((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    arestas = [(i, j) for i in range(8) for j in range(i + 1, 8)
               if sum(cantos[i][k] != cantos[j][k] for k in range(3)) == 1]
    pts: list[np.ndarray] = []
    for i, j in arestas:
        a, b = cantos[i], cantos[j]
        da, db = float(n @ (a - p0)), float(n @ (b - p0))
        if abs(da) < 1e-12:
            pts.append(a)
        if abs(db) < 1e-12:
            pts.append(b)
        if da * db < 0:
            pts.append(a + (b - a) * (da / (da - db)))
    unicos: list[np.ndarray] = []
    for q in pts:
        if all(np.linalg.norm(q - u) > 1e-9 for u in unicos):
            unicos.append(q)
    if len(unicos) < 3:
        return []
    u, v, _ = base_do_plano(n)
    c = sum(unicos) / len(unicos)
    unicos.sort(key=lambda q: math.atan2(float((q - c) @ v), float((q - c) @ u)))
    return [tuple(float(x) for x in q) for q in unicos]


def alinhar_ao_eixo(normal, graus: float = 10.0) -> tuple[float, float, float]:
    """A normal unitária da face, levada ao eixo X, Y ou Z mais perto quando o ângulo até ele não passa de `graus`
    (pedido do Eng. Rodrigo de 22/12/2026: plano de corte em qualquer direção, de preferência paralelo a X, Y ou Z)."""
    n = np.asarray(normal, dtype=np.float64)
    comprimento = float(np.linalg.norm(n))
    if comprimento <= 0.0:
        raise ValueError("normal nula")
    n = n / comprimento
    k = int(np.argmax(np.abs(n)))
    if abs(n[k]) < np.cos(np.radians(graus)) - 1e-12:
        return tuple(float(c) for c in n)
    eixo = [0.0, 0.0, 0.0]
    eixo[k] = -1.0 if n[k] < 0 else 1.0
    return tuple(eixo)


def distancia_ao_longo(ponto, normal, origem, direcao) -> float | None:
    """A que distância de `ponto`, ao longo da normal unitária, passa o raio de visão (os pontos mais próximos de duas
    retas; O'Rourke, Computational Geometry in C, 2ª ed., cap. 7). None com o raio a menos de ~10° da normal: visto de
    frente, o plano não tem direção de arrasto na tela."""
    n = np.asarray(normal, dtype=np.float64)
    d = np.asarray(direcao, dtype=np.float64)
    d = d / np.linalg.norm(d)
    b = float(n @ d)
    den = 1.0 - b * b
    if den < 0.03:
        return None
    w = np.asarray(ponto, dtype=np.float64) - np.asarray(origem, dtype=np.float64)
    return float((b * (w @ d) - w @ n) / den)
