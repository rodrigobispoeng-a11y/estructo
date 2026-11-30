"""Q.8b14: tirante no corte do modelo sólido × Blévot (o painel «Tirante no corte × Blévot» das referências do
All-Block, pasta privada REF-BLOCOS/visual-allblock).

Sólido (R5, análise linear): a força de tração que atravessa a seção vertical abaixo do centro dela,
∫ max(σn, 0) dA (`solido.secao(...).tracao_inferior`), multiplicada por γf para ficar na mesma base do Blévot.

Blévot (B1, `bielas.blevot`, Blévot e Frémy, 1967): com Nd = γf·P,
- 2 estacas: T = Nd·(2e − ap)/(8d), o tirante entre as duas estacas, todo no corte entre elas;
- 4 estacas em quadrado: tirante de lado T = Nd·(2e − ap)/(16d); o corte paralelo a um lado atravessa dois tirantes
  de lado, 2T.

Automático só para um pilar no centro das estacas, 2 estacas ou 4 em quadrado (o domínio do Blévot); fora dele, o
motivo, e os dados (P, e, ap, d) podem ser dados à mão (fórmula de 2 estacas, como nas referências). Não é verificação
do bloco: é um oráculo de ordem de grandeza para o campo do sólido.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import solido as so
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, area_centroide

TOL_CENTRO = 0.01      # m, pilar no centro das estacas
TOL_QUADRADO = 0.01    # relativo, lados e diagonais do quadrado das 4 estacas


@dataclass(frozen=True)
class DadosBlevot:
    n: int          # 2 ou 4 estacas
    P: float        # kN, carga característica do pilar
    e: float        # m, distância entre eixos de estacas vizinhas
    ap: float       # m, lado do pilar quadrado equivalente (√área)
    d: float        # m, altura útil (h − d')


@dataclass(frozen=True)
class TiranteCorte:
    eixo: str
    posicao: float
    gama_f: float
    solido: float               # kN, γf·∫max(σn, 0) dA abaixo do centro da seção
    z_tirante: float            # m, centroide da tração na seção
    blevot: float | None        # kN, tirante(s) do Blévot que o corte atravessa, com Nd = γf·P
    dados: DadosBlevot | None
    motivo: str = ""            # por que não há Blévot automático

    @property
    def razao(self) -> float | None:
        """sólido / Blévot."""
        return None if not self.blevot else self.solido / self.blevot


def dados_automaticos(bloco: Bloco, carga: Carregamento, d_linha: float) -> tuple[DadosBlevot | None, str]:
    est = bloco.estacas
    n = len(est)
    if len(bloco.pilares) != 1:
        return None, f"o Blévot automático é para um pilar (o bloco tem {len(bloco.pilares)})"
    if n not in (2, 4):
        return None, f"o Blévot automático é para 2 ou 4 estacas (o bloco tem {n})"
    p = bloco.pilares[0]
    cx = sum(e.x for e in est) / n
    cy = sum(e.y for e in est) / n
    if math.hypot(p.x - cx, p.y - cy) > TOL_CENTRO:
        return None, "o pilar não está no centro das estacas"
    dist = sorted(math.hypot(a.x - b.x, a.y - b.y) for i, a in enumerate(est) for b in est[i + 1:])
    if n == 2:
        e = dist[0]
    else:
        lado, diag = dist[:4], dist[4:]
        e = sum(lado) / 4
        if (max(lado) - min(lado) > TOL_QUADRADO * e
                or any(abs(x - e * math.sqrt(2)) > TOL_QUADRADO * e for x in diag)):
            return None, "as 4 estacas não formam um quadrado"
    area, _, _ = area_centroide(p.contorno())
    esf = carga.esforcos.get(p.id)
    P = 0.0 if esf is None else float(esf.N)
    return DadosBlevot(n, P, e, math.sqrt(area), bloco.altura - d_linha), ""


def tirante_blevot(dados: DadosBlevot, gama_f: float, fck: float = 25.0) -> float:
    """Tirante(s) do Blévot que o corte paralelo ao lado atravessa (ver cabeçalho)."""
    # equilíbrio puro (sem o 1,15 empírico da eq. 14.67): o painel compara a ordem de grandeza do campo do sólido
    r = bt.blevot(dados.n, gama_f * dados.P, dados.e, dados.ap, dados.d, dados.ap ** 2, 1.0, fck, fator_2=1.0)
    return r.tirante_lado if dados.n == 2 else 2.0 * r.tirante_lado


def calcular(bloco: Bloco, carga: Carregamento, solido: so.ResultadoSolido, eixo: str, posicao: float,
             gama_f: float = 1.4, dados: DadosBlevot | None = None, d_linha: float | None = None) -> TiranteCorte:
    """`dados` None = Blévot automático (quando cabe); dados à mão valem como estão."""
    s = so.secao(solido, eixo, posicao)
    motivo = ""
    if dados is None:
        dl = bt.d_linha_padrao(bloco) if d_linha is None else d_linha
        dados, motivo = dados_automaticos(bloco, carga, dl)
    t = None if dados is None else tirante_blevot(dados, gama_f, bloco.fck)
    return TiranteCorte(eixo, posicao, gama_f, gama_f * s.tracao_inferior, s.z_tracao, t, dados, motivo)
