"""Tirante flexível no pórtico (MET.39, D-4300): a barra «só à tração» que não forma par em X afrouxa quando a combinação a comprimiria. Sem Qt.

O pórtico é elástico e soma os casos. O tirante frouxo é o mesmo pórtico com um encurtamento livre x ≥ 0 no tirante, o bastante para a força dele
chegar a zero. Em cada combinação procura-se o conjunto de encurtamentos em que cada tirante ou está esticado (N ≥ 0 e x = 0) ou frouxo (N = 0 e
x ≥ 0):

    N = N0 + F·x,  N ≥ 0,  x ≥ 0,  N·x = 0

N0 são as forças da combinação e F, as dos casos de encurtamento unitário de cada tirante. Pela energia, F com as linhas multiplicadas pelos
comprimentos é simétrica e não negativa (Betti), e o problema é o mínimo de uma forma quadrática com x ≥ 0 (contato unilateral). O resultado é o do
pórtico refeito sem os tirantes frouxos, com esforços, flechas e reações que se equilibram.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.fundacoes.blocos import cargas as cb

UNIDADE = 1e-3                   # encurtamento de cada caso (m/m)
LIMITE = 0.05                    # m/m: acima disto não há estrutura que segure sem o tirante
PRENDE = 1e-9                    # parte de EA somada à diagonal de F: o mecanismo aparece como encurtamento enorme, e não como divisão por zero
SEM_FORCA = 1e-6                 # kN
PREFIXO = "Tirante frouxo "


def _minimo(m: np.ndarray, c: np.ndarray) -> np.ndarray:
    """O x ≥ 0 que faz mínimo ½·xᵀ·m·x + cᵀ·x, com `m` simétrica e positiva: m = Bᵀ·B, e o mínimo de |B·x + d| com Bᵀ·d = c."""
    from scipy.optimize import nnls
    b = np.linalg.cholesky(m).T
    return nnls(b, -np.linalg.solve(b.T, c), maxiter=30 * len(c) + 100)[0]


class Tirantes:
    """`barras`: elemento → barra do pórtico de cada tirante flexível. `resultados` são os casos do pórtico mais os de encurtamento já usados."""

    def __init__(self, snap: ct.AnalysisSnapshot, resultados: dict, barras: dict[str, object]) -> None:
        self.snap, self.resultados, self.ids = snap, dict(resultados), list(barras)
        self._barras = [barras[i] for i in self.ids]
        self._L = np.array([cm._comprimento(snap, b) for b in self._barras])  # noqa: SLF001
        areas, modulos = {s.id: s.area for s in snap.secoes}, next(iter(resultados.values())).modulos
        self._EA = np.array([areas[b.secao_id] * modulos[b.material_id][0] for b in self._barras])                # kN
        self._N = {caso: self._normais(r) for caso, r in resultados.items()}
        self._F: dict[int, np.ndarray] = {}                      # tirante → N de todos com o encurtamento unitário dele
        self.presos: set[int] = set()                            # sem eles a estrutura não se sustenta
        self.frouxos: set[int] = set()

    def _normais(self, r) -> np.ndarray:
        """A força média (kN, tração positiva) de cada tirante: o peso próprio da barra inclinada muda de uma ponta à outra."""
        return np.array([(r.esforcos[b.id][6] - r.esforcos[b.id][0]) / 2 for b in self._barras])

    def _resolver(self, quais) -> None:
        faltam = sorted(k for k in quais if k not in self._F)
        if not faltam:
            return
        conjunto = next((c.conjunto_id for c in self.snap.casos if c.tipo == cb.VENTO), self.snap.casos[0].conjunto_id)
        nomes = {PREFIXO + self.ids[k]: k for k in faltam}
        # fica o hash do pórtico: a estrutura é a mesma, e os casos se somam com os dela
        meu = replace(self.snap, casos=tuple(ct.CasoAnalise(n, conjunto, "encurtamento livre do tirante", cb.VENTO) for n in nomes), cargas=(),
                      cargas_concentradas=(), cargas_nodais=(), cargas_de_superficie=(), engastamentos=(), deformacoes_impostas=tuple(
                          ct.DeformacaoImposta(ct.id_curto("DI", n), n, self._barras[k].id, -UNIDADE, (0.0, 0.0, 0.0),
                                               (replace(self._barras[k].origem[0], papel="carga", motivo="tirante_frouxo"),)) for n, k in nomes.items()))
        for n, r in cm.resolver_casos(meu).items():
            self.resultados[n], self._F[nomes[n]] = r, self._normais(r)

    def _encurtamentos(self, n0: np.ndarray) -> dict[int, float]:
        """Os tirantes frouxos da combinação e o encurtamento de cada um, em `UNIDADE`."""
        usados = {k for k in np.flatnonzero(n0 < -SEM_FORCA) if k not in self.presos}
        while usados:
            ks = sorted(usados)
            self._resolver(ks)
            f = np.column_stack([self._F[k] for k in ks])        # tirante × encurtamento
            L = self._L[ks]
            m = f[ks] * L[:, None]
            m = (m + m.T) / 2 + np.diag(PRENDE * UNIDADE * self._EA[ks] * L)
            x = _minimo(m, n0[ks] * L)
            soltos = {k for k, v in zip(ks, x) if v * UNIDADE > LIMITE}
            if soltos:                                           # eles voltam à compressão do pórtico elástico, e a verificação os reprova
                self.presos |= soltos
                usados -= soltos
                continue
            n = n0 + f @ x
            novos = {k for k in np.flatnonzero(n < -SEM_FORCA) if k not in usados and k not in self.presos}
            if not novos:
                return {k: float(v) for k, v in zip(ks, x) if v > 0.0}
            usados |= novos
        return {}

    def somar(self, combs: list) -> list:
        """As combinações com as parcelas dos tirantes frouxos, que substituem as que já houver."""
        limpas = [tuple((n, f) for n, f in c.parcelas if not n.startswith(PREFIXO)) for c in combs]
        forcas = [sum((f * self._N[n] for n, f in p), np.zeros(len(self.ids))) for p in limpas]
        while True:                                              # um que não pode afrouxar vale para todas as combinações
            antes = len(self.presos)
            achados = [self._encurtamentos(n0) for n0 in forcas]
            if len(self.presos) == antes:
                break
        self.frouxos |= {k for a in achados for k in a}
        return [replace(c, parcelas=(*p, *((PREFIXO + self.ids[k], v) for k, v in sorted(a.items())))) for c, p, a in zip(combs, limpas, achados)]


def maior_acrescimo(resultados: dict, combs) -> float:
    """O maior acréscimo (kN) que os tirantes frouxos dão a uma componente de reação de apoio, entre as combinações."""
    maior = 0.0
    for c in combs:
        soma: dict = {}
        for n, f in c.parcelas:
            if n.startswith(PREFIXO):
                for no, r in resultados[n].reacoes.items():
                    soma[no] = soma.get(no, 0.0) + f * np.array(r[:3])
        maior = max(maior, max((float(np.abs(v).max()) for v in soma.values()), default=0.0))
    return maior if math.isfinite(maior) else 0.0
