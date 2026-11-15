"""P.6i3d3b (parte 1, Q.9g4): flexão longitudinal da sapata associada. Sem Qt; kN, m, kPa (armaduras em m²).

A base é tratada como viga invertida ao longo do eixo que liga os pilares (Bastos, «Sapatas de fundação», 2019, cap. 3,
sapata associada; Alonso, «Exercícios de fundações», viga de fundação): a reação líquida do solo q − g (o contato rígido
do P.6i3d1 menos o peso próprio, que não flete a base apoiada no solo) sobe, e cada pilar desce com a sua força,
distribuída por igual na largura dele ao longo do eixo. O momento num corte s vem da parte de coordenadas menores
que s (positivo: tração embaixo):

    M(s) = [momento da reação líquida da parte] − Σ Ni·(fração do pilar i antes de s)·(braço da parte dele até s)

Entre os pilares o momento é negativo e pede armadura em cima; sob os pilares e nos balanços, positivo.

Armadura (NBR 6118:2023, 17.2.2, flexão simples com bloco retangular, por `flexao.armadura_retangular`):
- superior, para o menor momento (negativo): a compressão fica embaixo, na largura toda da base (a face de baixo é
  plana mesmo na chanfrada); d = h1 − c − ø/2, com as barras sobre a plataforma (na chanfrada, as barras de cima ficam
  dentro da largura da plataforma, onde a altura é h1);
- inferior, para o maior momento positivo: compressão em cima; na reta, b = largura toda; na chanfrada, pela seção real
  do corte (`flexao.armadura_secao_real`).
As,mín pela taxa da Tabela 17.3 (17.3.5.2.1) sobre a área da seção (retângulo B × h1 na reta; seção real na chanfrada,
hipótese conservadora de usar a área real também para a superior).

Fica para a parte 2 do P.6i3d3b: faixa transversal sob cada pilar, cortante, punção e contorno conjunto.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.sapatas import contato as ct
from estructo.fundacoes.sapatas import flexao as fx


def _parte_do_pilar(caixa, eixo: int, s: float) -> tuple[float, float]:
    """(fração da largura do pilar antes do corte, centro dessa fração) ao longo do eixo."""
    a0, a1 = (caixa[0], caixa[1]) if eixo == 0 else (caixa[2], caixa[3])
    if s <= a0:
        return 0.0, a0
    fim = min(s, a1)
    return (fim - a0) / (a1 - a0), (a0 + fim) / 2


def momento_no_corte(forma: fx.Forma, contato: ct.Contato, P: float, pilares, eixo: int, s: float) -> float:
    """M (kN·m) no corte s perpendicular ao eixo (0: x, 1: y), pela parte de coordenadas menores que s. `pilares`:
    [(caixa (x0, x1, y0, y1) no sistema do centro da base, N em kN)]; `P` o peso próprio da combinação."""
    _F, M = fx.esforcos_no_corte(forma, contato, P, eixo, s, -1)
    for caixa, N in pilares:
        frac, centro = _parte_do_pilar(caixa, eixo, s)
        M -= N * frac * (s - centro)
    return M


@dataclass(frozen=True)
class Diagrama:
    s: tuple[float, ...]
    M: tuple[float, ...]
    minimo: tuple[float, float]          # (s, M) do menor momento (o mais negativo)
    maximo: tuple[float, float]          # (s, M) do maior momento


def diagrama(forma: fx.Forma, contato: ct.Contato, P: float, pilares, eixo: int, n: int = 801) -> Diagrama:
    meia = (forma.B, forma.L)[eixo] / 2
    cortes = sorted(set(np.linspace(-meia, meia, n).tolist())
                    | {v for caixa, _N in pilares for v in ((caixa[0], caixa[1]) if eixo == 0 else (caixa[2], caixa[3]))})
    Ms = [momento_no_corte(forma, contato, P, pilares, eixo, s) for s in cortes]
    i_min, i_max = int(np.argmin(Ms)), int(np.argmax(Ms))
    return Diagrama(tuple(cortes), tuple(Ms), (cortes[i_min], Ms[i_min]), (cortes[i_max], Ms[i_max]))


@dataclass(frozen=True)
class ArmaduraLongitudinal:
    diagrama: Diagrama
    Md_superior: float                   # kN·m, |menor momento| (0 se não há momento negativo)
    superior: fx.Armadura
    Md_inferior: float
    inferior: fx.Armadura


def armadura_longitudinal(forma: fx.Forma, contato: ct.Contato, P: float, pilares, eixo: int, mat: fx.Materiais,
                          cobrimento: float, phi_mm: float, n: int = 801) -> ArmaduraLongitudinal:
    """Armaduras longitudinais (ao longo do eixo dos pilares) da associada numa combinação de cálculo: `contato` com o
    peso próprio na resultante e `P` o peso com o fator da combinação; as forças dos pilares já de cálculo."""
    d_ = diagrama(forma, contato, P, pilares, eixo, n)
    largura = (forma.L, forma.B)[eixo]            # a largura da seção é a da outra direção
    m_sup = max(-d_.minimo[1], 0.0)
    m_inf = max(d_.maximo[1], 0.0)
    if forma.reta:
        d = forma.h1 - cobrimento - phi_mm / 2000
        sup = fx.armadura_retangular(m_sup, largura, d, forma.h1, mat)
        inf = fx.armadura_retangular(m_inf, largura, d, forma.h1, mat)
    else:
        # chanfrada: d pela maior espessura do próprio corte (h1 só se o corte cai na plataforma; revisão do Q.9g4a)
        def _d(s):
            return float(np.max(forma.perfil(eixo, s)[1])) - cobrimento - phi_mm / 2000
        sup = fx.armadura_retangular(m_sup, largura, _d(d_.minimo[0]), forma.h1, mat)
        sup = fx.Armadura(sup.Md, sup.As, mat.rho_min() * forma.area_secao(eixo, d_.minimo[0]), sup.x_d, sup.ok)
        inf = fx.armadura_secao_real(m_inf, *forma.perfil(eixo, d_.maximo[0]), _d(d_.maximo[0]), mat)
    return ArmaduraLongitudinal(d_, m_sup, sup, m_inf, inf)
