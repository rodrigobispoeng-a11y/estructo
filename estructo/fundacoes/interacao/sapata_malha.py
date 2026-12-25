"""SE.3f: a sapata em malha sobre as molas do solo, com um nó de ligação por pilar, condensada na base do pórtico. Sem Qt.

Como no programa de referência (exemplo processado de 24/12/2026, D-2882): sapata retangular dividida em barras nas duas direções, cada uma com a
largura da faixa dela e a altura da sapata, sem deformação por cortante e com a inércia à torção dividida por 4 (`bloco_flexivel`); em cada nó,
CRV × área de influência na vertical e CRH × área nas duas horizontais. A malha fica na cota do fundo. O pilar se liga por braços muito rígidos a
todos os nós, na sapata rígida, ou só aos nós dentro da seção dele, na flexível.

SE.3f2: a viga de rigidez corre de borda a borda numa linha da malha, que passa pelo eixo dela. Tem as próprias barras, com a largura e a altura
inteiras, ao lado das da sapata, que perdem a largura coberta: as inércias somam, cada uma em torno do próprio centro (D-2883).

A malha é condensada nos seis graus do nó de cada pilar (estática, exata no meio linear, ADR-0021). As molas também tracionam, como na referência: a
área levantada sai no resultado e não muda a rigidez.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from estructo.fundacoes.interacao import bloco_flexivel as bf
from estructo.fundacoes.interacao import rasas
from estructo.geometria import poligonos as pg

DIVISOES_DA_RIGIDA = 12                  # em cada direção: a inércia das molas dos nós passa a da base em 2/n², 1,4 %
MAXIMO_DE_DIVISOES = 24                  # na flexível
FAIXA_MINIMA = 0.10                      # da faixa da linha, debaixo da viga de rigidez


@dataclass(frozen=True, eq=False)
class Malha:
    """`nos`: os dos pilares, na ordem de entrada, e os da malha."""
    nos: np.ndarray                      # n × 3, m, no edifício
    locais: np.ndarray                   # os da malha nos eixos da sapata, do canto dela (m)
    barras: tuple[bf.Barra, ...]
    pilares: int
    divisoes: tuple[int, int]
    e: float                             # kPa
    areas: np.ndarray                    # m², de influência de cada nó da malha
    crv: float                           # kN/m³
    crh: float
    k: np.ndarray                        # rigidez nos graus dos nós dos pilares, com o solo
    volumes: np.ndarray                  # m³, da sapata e das vigas em cada nó da malha
    vigas: tuple[tuple[int, ...], ...]   # as barras de cada viga de rigidez, na ordem delas, do começo ao fim
    _t: np.ndarray                       # leva os deslocamentos deles aos da malha
    _do_volume: np.ndarray               # m, de todos os nós com 1 kN/m³ no volume e a sapata solta dos pilares

    def deslocamentos(self, dos_pilares) -> np.ndarray:
        """n × 6 de todos os nós, pelos seis de cada pilar."""
        u = np.asarray(dos_pilares, dtype=float).ravel()
        return np.concatenate((u, self._t @ u)).reshape(-1, 6)

    def do_peso(self, peso: float, sobre: float = 0.0) -> np.ndarray:
        """n × 6 de todos os nós com o `peso` (kN) da sapata, pelo volume de cada faixa, e a carga uniforme `sobre` ela (kN), solta da estrutura."""
        d = self._do_volume * (peso / float(self.volumes.sum()))
        d[:, 2] -= sobre / (self.crv * float(self.areas.sum()))
        return d

    def molas(self) -> np.ndarray:
        """kN/m, [nó da malha, (X, Y, Z)]."""
        return np.outer(self.areas, (self.crh, self.crh, self.crv))

    def tensoes(self, todos) -> np.ndarray:
        """Tensão vertical no solo (kPa, compressão positiva) em cada nó da malha, com os deslocamentos de `todos` os nós."""
        return -self.crv * np.asarray(todos)[self.pilares:, 2]

    def esforcos_da_viga(self, viga: int, todos) -> "EsforcosDaViga":
        """Da viga de rigidez de índice `viga`, com os deslocamentos de `todos` os nós, pela curvatura das barras dela."""
        barras = [self.barras[k] for k in self.vigas[viga]]
        i, j, u = [b.i for b in barras], [b.j for b in barras], np.asarray(todos)
        passo = self.nos[j, :2] - self.nos[i, :2]
        s = np.hypot(*passo.T)
        cx, cy = (passo / s[:, None]).T
        reta = (u[j, 2] - u[i, 2]) / s                                       # giro da corda e os das pontas em relação a ela
        a, b = (u[n, 3] * cy - u[n, 4] * cx - reta for n in (i, j))
        ei = self.e * barras[0].propriedades[1]
        mi, mj = -ei * (4.0 * a + 2.0 * b) / s, ei * (2.0 * a + 4.0 * b) / s
        fim = np.cumsum(s)
        return EsforcosDaViga(np.column_stack((fim - s, fim)), np.column_stack((mi, mj)), (mj - mi) / s)


@dataclass(frozen=True, eq=False)
class EsforcosDaViga:
    s: np.ndarray                        # trecho × 2, m, do começo da viga às duas pontas do trecho
    m: np.ndarray                        # kN·m nelas, positivo com tração embaixo
    v: np.ndarray                        # kN, constante no trecho


def linhas(lado: float, divisoes: int, fixas=()) -> np.ndarray:
    """As da malha, com uma em cada uma das `fixas` e nenhum vão maior que lado/divisões."""
    marcos = [0.0, *sorted(f for f in fixas if 1e-6 < f < lado - 1e-6), lado]
    if len(marcos) == 2:
        return np.linspace(0.0, lado, divisoes + 1)
    trechos = [np.linspace(a, b, max(1, math.ceil((b - a) * divisoes / lado - 1e-6)) + 1)[:-1] for a, b in zip(marcos, marcos[1:])]
    return np.array([*np.concatenate(trechos), lado])


def divisoes(lado: float, menor: float) -> int:
    """`menor`: o menor lado das seções dos pilares (m)."""
    return min(bf.divisoes(lado, menor), MAXIMO_DE_DIVISOES)


def malha(contorno, alturas, e: float, nos, secoes, z: float, crv: float, crh: float | None = None, *, rigida: bool = False,
          numero: tuple[int, int] | None = None, vigas=()) -> Malha:
    """`contorno` (m, no edifício); `alturas`: a altura (m) da sapata ou a função dela no ponto (x, y) do edifício; `e` em kPa; `nos` [(x, y, z)] e
    `secoes` (polígonos) dos pilares; `z`: cota do fundo; `crv` e `crh` em kN/m³ (`crh` None: igual ao CRV); `numero`: divisões em cada direção;
    `vigas` de rigidez: [((x, y), (x, y), largura, altura do fundo ao topo)], o eixo no edifício.
    ValueError com o motivo na sapata que não é retangular ou com pilar fora dela."""
    r = bf.retangulo(contorno)
    if r is None:
        raise ValueError("malha só com contorno retangular")
    crh = crv if crh is None else crh
    if crv <= 0.0 or crh <= 0.0:
        raise ValueError("coeficientes de reação do solo nulos")
    (ox, oy), (cx, cy), lx, ly = r
    secoes = [[tuple(map(float, q)) for q in s] for s in secoes]
    if numero is None:
        caixas = [[max(c) - min(c) for c in zip(*(((x - ox) * cx + (y - oy) * cy, (y - oy) * cx - (x - ox) * cy) for x, y in s))]
                  for s in secoes if len(s) > 2]
        menor = min((min(c) for c in caixas), default=min(lx, ly) / 4.0)
        numero = (DIVISOES_DA_RIGIDA,) * 2 if rigida else (divisoes(lx, menor), divisoes(ly, menor))
    nas_linhas = []                                                         # (direção, posição, largura, altura) nos eixos da malha
    for p, q, b, h in vigas:
        (u0, v0), (u1, v1) = (((x - ox) * cx + (y - oy) * cy, (y - oy) * cx - (x - ox) * cy) for x, y in (p, q))
        nas_linhas.append((0, (v0 + v1) / 2.0, b, h) if abs(u1 - u0) > abs(v1 - v0) else (1, (u0 + u1) / 2.0, b, h))
    xs, ys = (linhas(lado, n, [p for d, p, _b, _h in nas_linhas if d == direcao]) for lado, n, direcao in ((lx, numero[0], 1), (ly, numero[1], 0)))

    def planta(u, v):
        return ox + u * cx - v * cy, oy + u * cy + v * cx

    def meio(u0, v0, u1, v1) -> float:
        return float(alturas(*planta((u0 + u1) / 2.0, (v0 + v1) / 2.0))) if callable(alturas) else float(alturas)
    def livres(v, direcao: int) -> list[float]:
        """A largura da faixa de cada linha, sem o que as vigas cobrem. Fica ao menos um décimo dela: o nó todo debaixo de vigas das duas direções, fora
        do eixo delas, não tem outra barra."""
        return [round(float(max(FAIXA_MINIMA * (b - a), b - a - sum(max(min(b, p + larga / 2.0) - max(a, p - larga / 2.0), 0.0) for d, p, larga, _h in nas_linhas if d == direcao))), 9)
                for a, b in zip(*_faixas(v))]
    faixa_x, faixa_y = livres(xs, 1), livres(ys, 0)
    barras = [(i, j, 0, faixa_y[j], round(meio(xs[i], ys[j], xs[i + 1], ys[j]), 6)) for j in range(len(ys)) for i in range(len(xs) - 1)]
    barras += [(i, j, 1, faixa_x[i], round(meio(xs[i], ys[j], xs[i], ys[j + 1]), 6)) for i in range(len(xs)) for j in range(len(ys) - 1)]
    das_vigas = []
    for d, p, b, h in nas_linhas:
        k, n = int(np.argmin(np.abs((ys if d == 0 else xs) - p))), len(xs if d == 0 else ys) - 1
        das_vigas.append(tuple(range(len(barras), len(barras) + n)))
        barras += [(*((i, k) if d == 0 else (k, i)), d, round(float(b), 6), round(float(h), 6)) for i in range(n)]
    locais = [(float(u), float(v)) for v in ys for u in xs]
    ligados = []
    for no, s in zip(nos, secoes):
        if rigida:
            ligados.append(tuple(range(len(locais))))
            continue
        (a0, a1), (b0, b1) = _faixas(xs), _faixas(ys)
        n = len(xs)
        dentro = [k for k in range(len(locais)) if len(s) > 2 and pg.area_comum(
            [planta(u, v) for u, v in ((a0[k % n], b0[k // n]), (a1[k % n], b0[k // n]), (a1[k % n], b1[k // n]), (a0[k % n], b1[k // n]))], s) > 1e-9]
        if not dentro:
            u, v = (no[0] - ox) * cx + (no[1] - oy) * cy, (no[1] - oy) * cx - (no[0] - ox) * cy
            if not (-1e-6 <= u <= lx + 1e-6 and -1e-6 <= v <= ly + 1e-6):
                raise ValueError("pilar fora da sapata")
            dentro = bf._perto(locais, (u, v))
        ligados.append(tuple(dentro))

    def das_vigas_no_no(u, v, larga_x, larga_y) -> float:
        """m³ das vigas acima da sapata na área do nó, com o cruzamento de duas contado uma vez."""
        aqui = {d: (b, h - meio(u, v, u, v)) for d, p, b, h in nas_linhas if abs((v if d == 0 else u) - p) < 1e-6}
        soma = sum(b * h * (larga_x if d == 0 else larga_y) for d, (b, h) in aqui.items())
        return soma - (aqui[0][0] * aqui[1][0] * min(aqui[0][1], aqui[1][1]) if len(aqui) == 2 else 0.0)
    volumes = tuple(round(float((a1 - a0) * (b1 - b0) * meio(u, v, u, v) + das_vigas_no_no(u, v, a1 - a0, b1 - b0)), 9)
                    for b0, b1, v in zip(*_faixas(ys), ys) for a0, a1, u in zip(*_faixas(xs), xs))
    planos = tuple((round(x, 6), round(y, 6)) for x, y in (planta(u, v) for u, v in locais))
    return _condensar(tuple(tuple(round(float(q), 6) for q in no) for no in nos), planos, round(float(z), 6), tuple(barras), tuple(ligados), tuple(xs),
                      tuple(ys), float(e), float(crv), float(crh), volumes, tuple(das_vigas))


def _faixas(v) -> tuple[np.ndarray, np.ndarray]:
    """(começo, fim) da faixa de cada linha da malha, até o meio das vizinhas."""
    v = np.asarray(v, dtype=float)
    meio = (v[1:] + v[:-1]) / 2.0
    return np.concatenate((v[:1], meio)), np.concatenate((meio, v[-1:]))


@lru_cache(maxsize=128)
def _condensar(nos, planos, z, barras, ligados, xs, ys, e, crv, crh, volumes, vigas) -> Malha:
    n0, nx = len(nos), len(xs)
    todos = np.array([*nos, *((x, y, z) for x, y in planos)])
    lista = [bf.Barra(n0 + j * nx + i, n0 + (j * nx + i + 1 if direcao == 0 else (j + 1) * nx + i), b, h) for i, j, direcao, b, h in barras]
    lista += [bf.Barra(p, n0 + k, 0.0, 0.0) for p, do_pilar in enumerate(ligados) for k in do_pilar]
    lin, col, val = [], [], []
    for b in lista:
        gl = np.concatenate((np.arange(6) + 6 * b.i, np.arange(6) + 6 * b.j))
        lin.append(np.repeat(gl, 12))
        col.append(np.tile(gl, 12))
        val.append(bf._rigidez(b, todos, e).ravel())
    areas = rasas.areas_dos_nos(xs, ys).T.ravel()
    base = 6 * (n0 + np.arange(len(planos)))
    for g, k in enumerate((crh, crh, crv)):
        lin.append(base + g)
        col.append(base + g)
        val.append(k * areas)
    n, r = 6 * len(todos), 6 * n0
    k = sp.csc_matrix((np.concatenate(val), (np.concatenate(lin), np.concatenate(col))), shape=(n, n))
    fator, k_mr = splu(k[r:, r:]), k[r:, :r].toarray()
    t = -fator.solve(k_mr)
    retida = k[:r, :r].toarray() + k_mr.T @ t
    retida = (retida + retida.T) / 2.0
    peso = np.zeros(n - r)
    peso[2::6] = -np.array(volumes)
    livre = fator.solve(peso)
    dos_pilares = np.linalg.solve(retida, t.T @ peso)
    do_volume = np.concatenate((dos_pilares, t @ dos_pilares + livre)).reshape(-1, 6)
    locais = np.array([(u, v) for v in ys for u in xs])
    return Malha(todos, locais, tuple(lista), n0, (nx - 1, len(ys) - 1), e, areas, crv, crh, retida, np.array(volumes), vigas, t, do_volume)


__all__ = ["EsforcosDaViga", "Malha", "divisoes", "malha"]
