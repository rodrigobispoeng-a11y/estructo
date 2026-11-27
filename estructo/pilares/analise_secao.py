"""Análise de uma seção do pilar para o visualizador do editor (pedido do Eng. Rodrigo, 22/11/2026, com a tela
«Análise de uma seção» do TQS: diagrama N, M, 1/r e tensão nas armaduras em serviço). Sem Qt.

- Diagrama N, M, 1/r (NBR 6118:2023, 15.3.1, Figura 15.1): a curva com 0,85·fcd (diagrama de ELU, N = NSd) até a
  curvatura última, e a curva com 1,10·fcd (diagrama de 2ª ordem, hipótese da D-223, N = NSd/γf3); o ponto B com
  M = MRd/γf3, a reta secante (EI)sec = (MRd/γf3)/(1/r)B e κsec = (EI)sec/(Ac·h²·fcd)
  (`concreto.secao.momento_curvatura.rigidez_secante`).
- Tensão nas armaduras em serviço (estádio II, 17.3.3.2): concreto linear na compressão com o módulo dado (Ecs da
  8.2.8 como padrão; o TQS pede o valor), sem tração; aço linear (Es); o plano em equilíbrio com (N, Mx, My) de
  serviço; σs = Es·ε na barra, em MPa, tração positiva como no TQS.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.concreto.secao.materiais import DIAGRAMA_ELU, DIAGRAMA_ESTADIO_II, DIAGRAMA_SEGUNDA_ORDEM
from estructo.concreto.secao.momento_curvatura import (
    GAMA_F3,
    SemEquilibrio,
    curva_momento_curvatura,
    rigidez_secante,
)


@dataclass(frozen=True)
class DiagramaNM1r:
    n: float                               # kN, NSd
    beta: float                            # rad, direção do momento (0 = My, π/2 = Mx)
    curva_085: list                        # [(1/r em 1/m, M em kN·m)] com 0,85·fcd
    curva_110: list                        # [(1/r, M)] com 1,10·fcd e N/γf3
    m_rd: float                            # kN·m
    m_b: float                             # MRd/γf3
    curvatura_b: float                     # 1/m
    ei_sec: float                          # kN·m²
    kappa: float


def diagrama_n_m_curvatura(secao, n: float, beta: float, gama_f3: float = GAMA_F3) -> DiagramaNM1r:
    """As duas curvas e a rigidez secante para N e a direção β do momento."""
    elu = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_ELU, fluencia=0.0))
    seg = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_SEGUNDA_ORDEM))
    c085 = [(p.curvatura, p.momento) for p in curva_momento_curvatura(elu, n, beta, n_pontos=40)]
    c110 = [(p.curvatura, p.momento) for p in curva_momento_curvatura(seg, n / gama_f3, beta, n_pontos=40)]
    try:
        r = rigidez_secante(secao, n, beta, gama_f3)
    except SemEquilibrio:
        m_rd = max((m for _k, m in c085), default=0.0)
        return DiagramaNM1r(n, beta, c085, c110, m_rd, m_rd / gama_f3, math.nan, math.nan, math.nan)
    return DiagramaNM1r(n, beta, c085, c110, r.m_rd, r.m_rd / gama_f3, r.curvatura_b, r.ei_sec, r.kappa)


def modulo_padrao(fck: float) -> float:
    """Ecs (MPa) da 8.2.8, o padrão do concreto em serviço."""
    from estructo.normas.materiais_6118 import modulo_secante
    return modulo_secante(fck)


def secao_servico(secao, ecs_mpa: float | None = None):
    """A seção com o concreto no estádio II (linear na compressão com Ecs, sem tração; 17.3.3.2)."""
    ec = ecs_mpa if ecs_mpa else modulo_padrao(secao.concreto.fck)
    return replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_ESTADIO_II, fluencia=0.0,
                                           modulo_linear=float(ec)))


def cena_servico(secao, n: float, mx: float, my: float, ecs_mpa: float | None = None):
    """(cena da seção para o desenho com a escala de cores, como a «Seção no ELU»; tensões nas barras em MPa, tração
    +) em serviço. Sem esforço: (None, zeros)."""
    from estructo.concreto.secao.equilibrio import equilibrio
    from estructo.pilares import vista as vp
    if abs(n) < 1e-12 and abs(mx) < 1e-12 and abs(my) < 1e-12:
        return None, [(b.x, b.y, 0.0) for b in secao.barras]
    s2 = secao_servico(secao, ecs_mpa)
    r = equilibrio(s2, n, mx, my)
    if not r.convergiu:
        raise ValueError("sem equilíbrio em serviço para esses esforços")
    tensoes = [(b.x, b.y, -b.aco.es * float(r.plano.em(b.x, b.y))) for b in secao.barras]
    return vp.cena_secao(s2, r.plano), tensoes


def tensoes_servico(secao, n: float, mx: float, my: float, ecs_mpa: float | None = None) -> list[tuple]:
    """[(x, y, σs em MPa, tração +)] de cada barra no estádio II para (N, Mx, My) de serviço (kN, kN·m, compressão
    positiva). Sem esforço: zeros."""
    from estructo.concreto.secao.equilibrio import equilibrio
    if abs(n) < 1e-12 and abs(mx) < 1e-12 and abs(my) < 1e-12:
        return [(b.x, b.y, 0.0) for b in secao.barras]
    ec = ecs_mpa if ecs_mpa else modulo_padrao(secao.concreto.fck)
    s2 = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_ESTADIO_II, fluencia=0.0,
                                          modulo_linear=float(ec)))
    r = equilibrio(s2, n, mx, my)
    if not r.convergiu:
        raise ValueError("sem equilíbrio em serviço para esses esforços")
    out = []
    for b in secao.barras:
        eps = float(r.plano.em(b.x, b.y))                  # compressão positiva
        out.append((b.x, b.y, -b.aco.es * eps))            # MPa: Es (MPa) · ε, tração positiva
    return out
