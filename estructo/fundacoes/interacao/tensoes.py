"""SE.8b: as tensões que a estaca passa ao solo e as do concreto dela, com os esforços do modelo conjunto. Sem Qt.

O nó de baixo de cada trecho do fuste leva o atrito do trecho inteiro (`profundas.estacas_do_grupo`): a força que o trecho passa ao solo é a
diferença das normais, n[k] − n[k+1], e o atrito unitário é ela ÷ (U·h). O último nó junta o atrito do último trecho e a ponta: como em toda a
interação, primeiro o atrito, até a ruptura dele, e o resto na ponta, qp = resto ÷ Ap (D-2796). A ruptura é a das molas, pelo método da
capacidade no perfil médio com uma leitura por metro contado da cabeça, que pode diferir alguns por cento da usada na carga admissível; na tração,
com o fator do atrito negativo da capacidade. A segurança é a da carga admissível (NBR 6122:2022, 8.2.1.2): a parcela mobilizada só mostra como o
solo trabalha.

Concreto: seção cheia, elástica e sem fissura, σ = N/Ac ± M/W, com a resultante dos momentos dos dois planos.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Trecho:
    """O atrito num trecho do fuste."""
    de: float                             # m abaixo da cabeça
    ate: float
    atrito: float                         # kPa, o mais mobilizado; positivo segura a estaca comprimida
    ruptura: float                        # kPa; na tração, já com o fator do atrito
    combinacao: str
    modelo: str

    @property
    def mobilizado(self) -> float:
        return abs(self.atrito) / self.ruptura if self.ruptura > 0.0 else 0.0


@dataclass(frozen=True)
class Extremo:
    valor: float                          # kPa, compressão positiva
    z: float                              # m abaixo da cabeça
    combinacao: str
    modelo: str


@dataclass(frozen=True)
class Tensoes:
    trechos: tuple[Trecho, ...]
    ponta: Extremo                        # sob a ponta
    ponta_ruptura: float                  # kPa
    concreto_max: Extremo                 # na borda mais comprimida
    concreto_min: Extremo                 # na menos comprimida; negativa: tração

    @property
    def ponta_mobilizada(self) -> float:
        return self.ponta.valor / self.ponta_ruptura if self.ponta_ruptura > 0.0 else 0.0


def ruptura_do_atrito(fonte, z) -> np.ndarray:
    """kPa em cada trecho entre as profundidades `z` (m, da cabeça)."""
    acima = np.array([fonte.acumulado(v) for v in z])
    return fonte.lateral * np.diff(acima) / (fonte.res.geometria.u * np.diff(z))


def no_solo(fonte, esforcos) -> tuple[np.ndarray, float]:
    """(atrito unitário por trecho, tensão sob a ponta) em kPa, num `EsforcosFuste`."""
    z, geo = esforcos.z, fonte.res.geometria
    passa = -np.diff(np.append(esforcos.n, 0.0))                   # kN que cada trecho deixa no solo; o último, com a ponta
    ultimo = ruptura_do_atrito(fonte, z[-2:])[0] * geo.u * (z[-1] - z[-2])
    ponta = max(float(passa[-1]) - ultimo, 0.0)
    passa[-1] -= ponta
    return passa / (geo.u * np.diff(z)), ponta / geo.ap


def no_concreto(fonte, esforcos) -> tuple[np.ndarray, np.ndarray]:
    """(maior, menor) tensão da seção em cada nó, em kPa, com a normal do trecho vizinho que dá a maior e a menor."""
    geo, n, m = fonte.res.geometria, esforcos.n, np.hypot(esforcos.mx, esforcos.my)
    w = fonte.ei / fonte.ea * geo.ac / (geo.d / 2.0)               # I ÷ (d/2), com o mesmo I da rigidez do fuste
    acima, abaixo = np.append(n[:1], n), np.append(n, n[-1:])
    return np.maximum(acima, abaixo) / geo.ac + m / w, np.minimum(acima, abaixo) / geo.ac - m / w


def envoltoria(fonte, casos) -> Tensoes:
    """`casos`: [(combinação, modelo de molas, `EsforcosFuste`)] característicos da estaca."""
    casos = list(casos)
    if not casos:
        raise ValueError("Sem combinações para as tensões da estaca.")
    z = casos[0][2].z
    atritos, pontas = zip(*(no_solo(fonte, e) for _c, _m, e in casos))
    maiores, menores = (np.array(v) for v in zip(*(no_concreto(fonte, e) for _c, _m, e in casos)))
    atritos, ruptura = np.array(atritos), ruptura_do_atrito(fonte, z)
    trechos = []
    for k in range(len(z) - 1):
        v = atritos[:, k]
        limite = ruptura[k] * np.where(v < 0.0, fonte.par.fator_atrito_tracao, 1.0)
        i = int(np.argmax(np.abs(v) / limite if ruptura[k] > 0.0 else np.abs(v)))
        trechos.append(Trecho(float(z[k]), float(z[k + 1]), float(v[i]), float(limite[i]), *casos[i][:2]))

    def extremo(v, qual) -> Extremo:
        i, k = np.unravel_index(int(qual(v)), v.shape)
        return Extremo(float(v[i, k]), float(z[k]), *casos[i][:2])
    i = int(np.argmax(pontas))
    return Tensoes(tuple(trechos), Extremo(float(pontas[i]), float(z[-1]), *casos[i][:2]),
                   (fonte.resistencia - fonte.lateral) / fonte.res.geometria.ap, extremo(maiores, np.argmax), extremo(menores, np.argmin))


def da_estaca(modelo, bloco: str, estaca: int, combinacao: str | None = None, molas: str | None = None) -> Tensoes:
    """A de uma combinação ou a envoltória das características do `ModeloConjunto`; `molas` None: os dois modelos."""
    from estructo.fundacoes.blocos.cargas import CARACTERISTICA
    casos = modelo._casos(bloco, estaca, (CARACTERISTICA,), molas) if combinacao is None else modelo._da_combinacao(bloco, estaca, combinacao, molas)
    return envoltoria(modelo.lugares[bloco].fonte, casos)


__all__ = ["Extremo", "Tensoes", "Trecho", "da_estaca", "envoltoria", "no_concreto", "no_solo", "ruptura_do_atrito"]
