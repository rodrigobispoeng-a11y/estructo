"""As ações nas fundações com os tirantes frouxos (MET.39d, D-4301). Sem Qt.

O pórtico é elástico e comprime as barras «só à tração». As fundações leem as reações dele, e aqui cada combinação leva antes o encurtamento livre
dos tirantes que afrouxam nela, como a verificação dos perfis (`tirantes_flexiveis`, D-4300). No X (D-3077) o pórtico tem as duas diagonais com
metade da área: o mesmo encurtamento nas duas aumenta igualmente a tração delas, sem deslocar o painel, até a comprimida chegar a zero. A que puxa
fica com a força inteira e a leva a um apoio só. Com Na e Nb as forças das duas, a condição é Na + Nb ≥ |Na − Nb|.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from estructo.aco import tirantes_flexiveis as tf
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.aco import MEIA_AREA
from estructo.modelo import barras_metalicas as bm

VOLTAS = 20                      # a diferença entre as duas do X quase não muda com o encurtamento, que não desloca o painel
IGUAL = 1e-6                     # kN


class _Tirantes(tf.Tirantes):
    """Os tirantes sozinhos e os pares em X. A incógnita do par é o encurtamento das duas diagonais, e a força dele, a soma das duas."""

    def __init__(self, snap: ct.AnalysisSnapshot, resultados: dict, barras: dict[str, tuple]) -> None:
        self._grupos = list(barras.values())
        self._D: dict[int, np.ndarray] = {}                      # tirante → a diferença nos pares com o encurtamento unitário dele
        super().__init__(snap, resultados, {i: g[0] for i, g in barras.items()})
        self._EA = self._EA * [len(g) for g in self._grupos]
        self._dif = {caso: self._diferencas(r) for caso, r in resultados.items()}

    def _das_barras(self, r) -> list[list[float]]:
        return [[(r.esforcos[b.id][6] - r.esforcos[b.id][0]) / 2 for b in g] for g in self._grupos]

    def _normais(self, r) -> np.ndarray:
        return np.array([sum(n) for n in self._das_barras(r)])

    def _diferencas(self, r) -> np.ndarray:
        return np.array([n[0] - n[1] if len(n) == 2 else 0.0 for n in self._das_barras(r)])

    def _deformacoes(self, k: int, caso: str) -> tuple:
        return tuple(d for b in self._grupos[k] for d in self._encurtar(b, caso))

    def _resolver(self, quais) -> None:
        super()._resolver(quais)
        for k in quais:
            if k not in self._D:
                self._D[k] = self._diferencas(self.resultados[tf.PREFIXO + self.ids[k]])

    def _da_combinacao(self, parcelas) -> dict[int, float]:
        soma, dif0 = (sum((f * v[n] for n, f in parcelas), np.zeros(len(self.ids))) for v in (self._N, self._dif))
        dif, achado = dif0, {}
        for _ in range(VOLTAS):
            achado = self._encurtamentos(soma - np.abs(dif))
            nova = dif0 + sum((v * self._D[k] for k, v in achado.items()), np.zeros(len(self.ids)))
            if np.abs(nova - dif).max() <= IGUAL:
                break
            dif = nova
        return achado


def do_portico(edificio, snap, resultados) -> _Tirantes | None:
    """None sem barra «só à tração» que afrouxe. A que tem outra peça ligada no meio continua como o pórtico a resolve."""
    so_tracao = {b.id for b in getattr(edificio, "barras_metalicas", None) or () if b.so_tracao}
    if not so_tracao:
        return None
    trechos = defaultdict(list)
    for b in snap.barras:
        if b.tipo != "elo_rigido" and b.origem and b.origem[0].elemento_id in so_tracao:
            trechos[b.origem[0].elemento_id].append(b)
    sos = {i: bs[0] for i, bs in trechos.items() if len(bs) == 1}
    em_x = {i: j for i, j in bm.pares_em_x(edificio).items() if all(k in sos and sos[k].modificadores == MEIA_AREA for k in (i, j))}
    barras = {i: (b, sos[em_x[i]]) if i in em_x else (b,) for i, b in sos.items() if i not in em_x or i < em_x[i]}
    return _Tirantes(snap, resultados, barras) if barras else None


def no_portico(edificio, snap, resultados, combs: list, segunda_ordem: dict | None = None) -> tuple[dict, list, dict | None]:
    """(resultados com os casos dos tirantes frouxos, combinações, mapa da 2ª ordem global) para quem soma os casos do pórtico: cada combinação, e a
    majorada dela, leva as parcelas dos tirantes que afrouxam nela. Sem tirante, o que entrou. ValueError com a 2ª ordem recusada."""
    combs = list(combs)
    t = do_portico(edificio, snap, resultados) if combs else None
    if t is None:
        return resultados, combs, segunda_ordem
    mapa = cm._segunda_ordem_valida(segunda_ordem, combs)
    nomes = [c.nome for c in combs if c.nome in mapa]
    novas = t.somar([*combs, *(mapa[n][0] for n in nomes)])
    da_segunda = {n: (c, *mapa[n][1:]) for n, c in zip(nomes, novas[len(combs):])}
    return t.resultados, novas[:len(combs)], None if segunda_ordem is None else {**mapa, **da_segunda}


def acoes(edificio, snap, resultados, combs: list, segunda_ordem: dict | None = None) -> dict:
    """`combinacoes.acoes_na_fundacao` com os tirantes frouxos em cada combinação, também na que leva a 2ª ordem global."""
    return cm.acoes_na_fundacao(snap, *no_portico(edificio, snap, resultados, combs, segunda_ordem))


def como_a_base(c, da_base) -> tuple:
    """As parcelas da combinação `c`, que repete outra com a carga concentrada do piso (D-4123), com os tirantes que afrouxam nessa outra. `da_base`: as parcelas dela."""
    return (*c.parcelas, *(q for q in da_base if q[0].startswith(tf.PREFIXO)))


__all__ = ["acoes", "como_a_base", "do_portico", "no_portico"]
