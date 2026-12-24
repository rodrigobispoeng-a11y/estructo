"""SE.8b: a bacia de recalques do edifício sobre blocos com estacas, com os esforços do modelo conjunto. Sem Qt.

Terreno: em cada ponto de uma malha de 31 × 31 sobre o retângulo que envolve os blocos, a soma do recalque que cada estaca causa com a carga
da combinação, pela equação de Mindlin com o artifício de Steinbrenner (`Fonte.recalques_ao_longe`), primeiro pelo atrito e o resto pela ponta,
como nas molas (D-2796). O plano é o da cota média das pontas. A estaca tracionada não levanta as vizinhas, como nas molas (D-2795).

Pilares: o recalque do bloco rígido no eixo do pilar, com as molas do modelo; ele soma ao do terreno o encurtamento do fuste e o efeito dos fatores
das molas. A distorção angular entre vizinhos é a dessa mesma combinação e do mesmo modelo, contra o critério `fundacoes_distorcao_limite`.

O programa de referência ajusta uma superfície do 3º grau em x e y, que não reproduz os recalques dele próprio (D-2799): aqui é a soma física.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.blocos.campo import MapaPlanta, isolinhas
from estructo.fundacoes.recalques import Distorcao, RecalquePilar, distorcoes

DIVISOES = 30                             # da malha, em cada direção, como a referência
MARGEM = 1.0                              # m além dos blocos


@dataclass(frozen=True)
class PilarDaBacia:
    ponto: RecalquePilar                  # `w`: o maior
    combinacao: str
    modelo: str


@dataclass(frozen=True)
class PiorDistorcao:
    a: str                                # nomes dos pilares
    b: str
    distorcao: Distorcao
    combinacao: str
    modelo: str


@dataclass(frozen=True)
class Bacia:
    xs: np.ndarray                        # m, no edifício
    ys: np.ndarray
    w: np.ndarray                         # m, [linha de `ys`, coluna de `xs`]: o maior recalque do terreno em cada ponto
    cota: float                           # m, do plano
    pilares: tuple[PilarDaBacia, ...]
    distorcoes: tuple[PiorDistorcao, ...]                           # da maior para a menor
    limite: float                         # da distorção angular
    combinacao: str | None                # None: a envoltória das características
    servico: bool = True                  # False: combinação de ELU, que não se compara com o limite da distorção

    @property
    def maximo(self) -> float:
        return float(self.w.max())


def cargas(modelo, casos) -> np.ndarray:
    """kN na cabeça, [caso, estaca], compressão positiva, com as estacas na ordem dos `elementos`. `casos`: [(combinação, modelo de molas)]."""
    return np.array([[float(v.n[0] + modelo.fuste(e.id, i, m).nos[0].kz * v.recalque[0]) for e in modelo.elementos
                      for i, v in enumerate(modelo.esforcos(e.id, c, m))] for c, m in casos])


def do_terreno(modelo, pontos, cargas_: np.ndarray, cota: float) -> np.ndarray:
    """Recalque (m) do terreno na `cota`, [caso, ponto], com as cargas de `cargas`. A menos de meio diâmetro do eixo vale o da borda do fuste."""
    pontos = np.asarray(pontos, dtype=float)
    saida, j = np.zeros((len(cargas_), len(pontos))), 0
    for e in modelo.elementos:
        fonte = modelo.lugares[e.id].fonte
        for s in e.estacas:
            q = np.maximum(cargas_[:, j], 0.0)
            na_ponta = q * fonte.pela_ponta(q)
            d = np.maximum(np.hypot(pontos[:, 0] - s.x, pontos[:, 1] - s.y), e.diametro / 2.0)
            pelo_atrito, pela_ponta = fonte.recalques_ao_longe(d, cota)
            saida += np.outer(q - na_ponta, pelo_atrito) + np.outer(na_ponta, pela_ponta)
            j += 1
    return saida


def cota_das_pontas(modelo) -> float:
    cotas = [e.cota - e.comprimento for e in modelo.elementos for _s in e.estacas]
    return sum(cotas) / len(cotas)


def _malha(modelo) -> tuple[np.ndarray, np.ndarray]:
    pts = np.array([p for e in modelo.elementos for p in modelo.lugares[e.id].contorno])
    (x0, y0), (x1, y1) = pts.min(axis=0) - MARGEM, pts.max(axis=0) + MARGEM
    return np.linspace(x0, x1, DIVISOES + 1), np.linspace(y0, y1, DIVISOES + 1)


def _pilares(modelo, combinacao: str, molas: str) -> list[RecalquePilar]:
    return [RecalquePilar(i, nome, x, y, e.cota, modelo.recalque_em(e.id, (x, y), combinacao, molas), e.id, e.nome, "bloco")
            for e in modelo.elementos for i, nome, x, y in modelo.lugares[e.id].pilares]


def calcular(modelo, combinacao: str | None = None, molas: str | None = None) -> Bacia:
    """Do `ModeloConjunto`, numa combinação (pelo nome) ou na envoltória das características; `molas` None: os dois modelos."""
    from estructo.fundacoes.blocos.cargas import CARACTERISTICA, ELU
    if not modelo.elementos:
        raise ValueError("Nenhum bloco ficou com as molas do solo: não há bacia de recalques.")
    nomes = [combinacao] if combinacao is not None else [c.nome for c in modelo.combinacoes if c.finalidade == CARACTERISTICA]
    casos = [(c, m) for m in (modelo.modelos if molas is None else (molas,)) for c in nomes]
    if not casos:
        raise ValueError("O edifício não tem combinações características.")
    chave = ("bacia", combinacao, molas)
    if chave not in modelo._guardados:
        xs, ys = _malha(modelo)
        cota = cota_das_pontas(modelo)
        w = do_terreno(modelo, [(x, y) for y in ys for x in xs], cargas(modelo, casos), cota).max(axis=0).reshape(len(ys), len(xs))
        maiores: dict[str, PilarDaBacia] = {}
        piores: dict[tuple, PiorDistorcao] = {}
        for c, m in casos:
            pilares = _pilares(modelo, c, m)
            nome = {p.pilar_id: p.nome for p in pilares}
            for p in pilares:
                if p.pilar_id not in maiores or p.w > maiores[p.pilar_id].ponto.w:
                    maiores[p.pilar_id] = PilarDaBacia(p, c, m)
            for d in distorcoes(pilares, modelo.distorcao_limite):
                if (d.a, d.b) not in piores or d.beta > piores[(d.a, d.b)].distorcao.beta:
                    piores[(d.a, d.b)] = PiorDistorcao(nome[d.a], nome[d.b], d, c, m)
        modelo._guardados[chave] = Bacia(xs, ys, w, cota, tuple(maiores.values()), tuple(sorted(piores.values(), key=lambda p: -p.distorcao.beta)),
                                         modelo.distorcao_limite, combinacao,
                                         all(c.finalidade != ELU for c in modelo.combinacoes if c.nome == combinacao))
    return modelo._guardados[chave]


def passo_das_curvas(faixa: float, n: int = 6) -> float:
    """O passo redondo (1, 2 ou 5 vezes uma potência de 10) que dá no máximo `n` curvas na `faixa`."""
    if faixa <= 0.0:
        return 1.0
    base = 10.0 ** math.floor(math.log10(faixa / n))
    return next(k * base for k in (1, 2, 5, 10) if faixa / (k * base) <= n)


def curvas(b: Bacia) -> tuple[dict, int]:
    """({recalque em mm: segmentos da curva, em m}, casas decimais do passo) das curvas de igual recalque do terreno."""
    w = 1000.0 * b.w
    menor, maior = float(w.min()), float(w.max())
    passo = passo_das_curvas(maior - menor)
    niveis = [k * passo for k in range(math.floor(menor / passo) + 1, math.ceil(maior / passo))]
    return isolinhas(MapaPlanta("w", b.cota, b.xs, b.ys, w), niveis), max(0, -math.floor(math.log10(passo) + 1e-9))


__all__ = ["Bacia", "PilarDaBacia", "PiorDistorcao", "calcular", "cargas", "cota_das_pontas", "curvas", "do_terreno", "passo_das_curvas"]
