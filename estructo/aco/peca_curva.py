"""A peça calandrada na fabricação (AS.4c): o arco do eixo do perfil nos eixos da peça (s ao longo da corda, u na largura, v na altura), em mm. Com
as ligações da AS.4f, cada ponta pode terminar num plano de corte fora do esquadro. Sem Qt."""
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
    cortes: tuple = ((), ())                     # AS.4f: a normal (s, u, v) do corte em cada ponta, pelo eixo do perfil; vazia no esquadro
    sobras: tuple[float, float] = (0.0, 0.0)     # rad: do eixo até a fibra mais comprida em cada corte

    @property
    def desenvolvimento(self) -> float:
        """mm, do eixo do perfil: o comprimento da barra reta que se calandra, até a ponta mais comprida dos cortes. A calandra conserva as seções
        planas: o que está no ângulo `a` do arco vem de `raio · a` na barra reta."""
        return self.raio * (self.abertura + sum(self.sobras))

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

    def angulos(self, secao, ponta: int) -> np.ndarray:
        """rad, do meio do arco: onde o arco de cada ponto (u, v) da seção termina na ponta 0 ou 1. No corte fora do esquadro, onde ele fura o
        plano: com p(a) = centro + fora + r (sen a · s + cos a · n) e o plano N · (p − P) = 0, P no eixo, A sen a + B cos a = C."""
        fim, q = (ponta - 0.5) * self.abertura, np.asarray(secao, float)
        if not len(self.cortes[ponta]):
            return np.full(len(q), fim)
        N, w = np.array(self.cortes[ponta], float), self.no_raio(q)
        A0, B0 = N[0], float(N[1:] @ np.array(self.n))
        r = self.raio + w
        C = self.raio * (A0 * math.sin(fim) + B0 * math.cos(fim)) - (q - np.outer(w, self.n)) @ N[1:]
        meio, abre = math.atan2(A0, B0), np.arccos(np.clip(C / (r * math.hypot(A0, B0)), -1.0, 1.0))
        voltas = (np.stack([meio + abre, meio - abre]) - fim + math.pi) % (2 * math.pi) - math.pi          # a mais perto da ponta
        return fim + np.take_along_axis(voltas, np.abs(voltas).argmin(0)[None], 0)[0]

    def seccao(self, secao, t: float) -> np.ndarray:
        """Os pontos (u, v) da seção na fração `t` do desenvolvimento, nos eixos da peça: entre dois cortes, cada um na fração do arco dele."""
        a0, a1 = self.angulos(secao, 0), self.angulos(secao, 1)
        a = a0 + t * (a1 - a0)
        q, w, (nu, nv) = np.asarray(secao, float), self.no_raio(secao), self.n
        fora = q - np.outer(w, self.n)                       # paralelo ao eixo da calandra: não muda
        r = self.raio + w
        return np.column_stack([r * np.sin(a), fora[:, 0] + r * np.cos(a) * nu, fora[:, 1] + r * np.cos(a) * nv]) + self.centro

    def linha(self, ponto=(0.0, 0.0)) -> np.ndarray:
        """Os vértices da linha que o ponto (u, v) da seção percorre."""
        return np.concatenate([self.seccao([ponto], k / self.pedacos) for k in range(self.pedacos + 1)])

    def extremos(self, secao) -> tuple[float, float]:
        """O primeiro e o último s da peça: a seção da ponta, no esquadro do eixo ou no corte, passa da corda."""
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

    def na_reta(self, pontos, direcoes=None):
        """Os pontos (s, u, v) da peça na barra reta de antes da calandra, com a origem no meio do eixo; com `direcoes`, também elas. O que está no
        ângulo `a` e a `w` do eixo, para fora, vai para (raio · a, w): a seção gira e não muda de forma."""
        p, n = np.asarray(pontos, float).reshape(-1, 3) - self.centro, np.array(self.n)
        sobe = p[:, 1:] @ n
        a, w = np.arctan2(p[:, 0], sobe), np.hypot(p[:, 0], sobe) - self.raio
        reta = np.column_stack([self.raio * a, p[:, 1:] + (w - sobe)[:, None] * n])
        if direcoes is None:
            return reta
        d = np.asarray(direcoes, float).reshape(-1, 3)
        dn, sen, cos = d[:, 1:] @ n, np.sin(a), np.cos(a)
        return reta, np.column_stack([d[:, 0] * cos - dn * sen, d[:, 1:] + (d[:, 0] * sen + dn * cos - dn)[:, None] * n])

    def noutros_eixos(self, origem, R, nova_origem, novo_R) -> CurvaDaPeca:
        """A mesma curva nos eixos (colunas de `novo_R`) com a origem em `nova_origem`, os dois em mm no edifício."""
        T = np.asarray(R).T @ np.asarray(novo_R)
        centro = (np.asarray(R) @ np.array(self.centro) + origem - nova_origem) @ novo_R
        cortes, sobras = tuple(tuple((np.array(c) @ T).tolist()) if len(c) else () for c in self.cortes), self.sobras
        if T[0, 0] < 0:                                      # vista do outro lado, a peça começa na outra ponta
            cortes, sobras = cortes[::-1], sobras[::-1]
        return replace(self, centro=tuple(centro.tolist()), n=tuple((np.array([0.0, *self.n]) @ T)[1:].tolist()), cortes=cortes, sobras=sobras)


def da_barra(barra, ligada=None) -> tuple[CurvaDaPeca, tuple]:
    """(a curva, (ponto, es, eu, ev) dos eixos da peça no edifício); a origem é o começo do eixo do perfil. `ligada`: o `NoPerfil` da barra, com o
    que as ligações cortam (AS.4f)."""
    from estructo.geometria.solidos_metalicos import arco_cortado, eixos_no_arco
    from estructo.modelo.perfis_metalicos import contorno, perfil
    arco, normais = arco_cortado(barra, ligada)
    meio = (arco.a0 + arco.a1) / 2
    es, eu, ev = eixos_no_arco(barra, arco, meio)            # a corda da peça é paralela à tangente do meio
    o = arco.ponto(arco.a0)

    def nos_eixos(v) -> tuple:
        return tuple(sum(p * q for p, q in zip(v, e)) for e in (es, eu, ev))
    centro = tuple(1000.0 * x for x in nos_eixos([c - p for c, p in zip(arco.centro, o)]))
    curva = CurvaDaPeca(1000.0 * arco.raio, arco.abertura, centro, nos_eixos(arco.girar(arco.n, meio))[1:],
                        tuple(nos_eixos(n) if n else () for n in normais))
    if any(normais):
        secao = [(1000 * u, 1000 * v) for u, v in contorno(perfil(barra.perfil))]
        curva = replace(curva, sobras=(max(0.0, -arco.abertura / 2 - float(curva.angulos(secao, 0).min())),
                                       max(0.0, float(curva.angulos(secao, 1).max()) - arco.abertura / 2)))
    return curva, (tuple(1000.0 * c for c in o), es, eu, ev)
