"""A peça calandrada na fabricação (AS.4c): o arco do eixo do perfil nos eixos da peça (s ao longo da corda, u na largura, v na altura), em mm.
Sem Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.modelo import barras_metalicas as bm

PEDACOS, MAIS_PEDACOS = 16, 64    # nos desenhos
DESVIO = 1.0                      # mm: do trecho reto ao arco


@dataclass(frozen=True)
class CurvaDaPeca:
    raio: float                                  # do eixo do perfil
    abertura: float                              # rad
    centro: tuple[float, float, float]           # (s, u, v) do centro do arco
    n: tuple[float, float]                       # (u, v): do centro para o meio do arco

    @property
    def desenvolvimento(self) -> float:
        """mm, do eixo do perfil: o comprimento da barra reta que se calandra."""
        return self.raio * self.abertura

    @property
    def flecha(self) -> float:
        return self.raio * (1.0 - math.cos(self.abertura / 2))

    @property
    def corda(self) -> float:
        return 2.0 * self.raio * math.sin(self.abertura / 2)

    @property
    def pedacos(self) -> int:
        n = math.ceil(self.abertura / (4 * math.acos(max(0.0, 1.0 - DESVIO / self.raio))))
        return min(MAIS_PEDACOS, max(PEDACOS, 2 * n))        # par, com um vértice no meio do arco

    def no_raio(self, secao) -> np.ndarray:
        """De cada ponto (u, v) da seção, quanto ele se afasta do centro além do eixo."""
        return np.asarray(secao, float) @ np.array(self.n)

    def seccao(self, secao, t: float) -> np.ndarray:
        """Os pontos (u, v) da seção na fração `t` do desenvolvimento, nos eixos da peça."""
        a = (t - 0.5) * self.abertura
        q, w, (nu, nv) = np.asarray(secao, float), self.no_raio(secao), self.n
        fora = q - np.outer(w, self.n)                       # paralelo ao eixo da calandra: não muda
        r = self.raio + w
        return np.column_stack([r * math.sin(a), fora[:, 0] + r * math.cos(a) * nu, fora[:, 1] + r * math.cos(a) * nv]) + self.centro

    def linha(self, ponto=(0.0, 0.0)) -> np.ndarray:
        """Os vértices da linha que o ponto (u, v) da seção percorre."""
        return np.concatenate([self.seccao([ponto], k / self.pedacos) for k in range(self.pedacos + 1)])

    def extremos(self, secao) -> tuple[float, float]:
        """O primeiro e o último s da peça: a seção da ponta fica no esquadro do eixo e passa da corda."""
        s = [self.seccao(secao, t)[:, 0] for t in (0.0, 1.0)]
        return float(s[0].min()), float(s[1].max())

    def faces(self, secao, vazio=()) -> tuple[list[np.ndarray], list[tuple[int, np.ndarray]]]:
        """(faces, [(índice da face, contorno vazado nela)]), como em `conjuntos_soldados.corpo_do_perfil`."""
        n = self.pedacos

        def lados(q) -> list[np.ndarray]:
            aneis = [self.seccao(q, k / n) for k in range(n + 1)]
            m = len(q)
            return [np.array([a[i], a[(i + 1) % m], b[(i + 1) % m], b[i]]) for a, b in zip(aneis, aneis[1:]) for i in range(m)]
        faces = [self.seccao(secao, 0.0), self.seccao(secao, 1.0), *lados(secao)]
        if not len(vazio):
            return faces, []
        return faces + lados(vazio), [(0, self.seccao(vazio, 0.0)), (1, self.seccao(vazio, 1.0))]

    def noutros_eixos(self, origem, R, nova_origem, novo_R) -> CurvaDaPeca:
        """A mesma curva nos eixos (colunas de `novo_R`) com a origem em `nova_origem`, os dois em mm no edifício."""
        T = np.asarray(R).T @ np.asarray(novo_R)
        centro = (np.asarray(R) @ np.array(self.centro) + origem - nova_origem) @ novo_R
        return replace(self, centro=tuple(centro.tolist()), n=tuple((np.array([0.0, *self.n]) @ T)[1:].tolist()))


def da_barra(barra) -> tuple[CurvaDaPeca, tuple]:
    """(a curva, (ponto, es, eu, ev) dos eixos da peça no edifício); a origem é o começo do eixo do perfil."""
    arco = bm.arco_montado(barra)
    es, eu, ev = bm.eixos_locais(barra.inicio, barra.fim, barra.angulo)
    o = arco.ponto(arco.a0)

    def nos_eixos(v) -> tuple:
        return tuple(sum(p * q for p, q in zip(v, e)) for e in (es, eu, ev))
    centro = tuple(1000.0 * x for x in nos_eixos([c - p for c, p in zip(arco.centro, o)]))
    return CurvaDaPeca(1000.0 * arco.raio, arco.abertura, centro, nos_eixos(arco.n)[1:]), (tuple(1000.0 * c for c in o), es, eu, ev)
