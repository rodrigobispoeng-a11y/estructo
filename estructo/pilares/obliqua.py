"""Pilar-padrão em flexão composta oblíqua (U.6d; NBR 6118:2023, 15.8.3.3.5 e 17.2.5; D-222).

15.8.3.3.5: seção retangular com λ ≤ 90 nas duas direções principais; o pilar-padrão (curvatura aproximada, κ
aproximado ou acoplado a N-M-1/r) é aplicado em cada direção, com a esbeltez e a rigidez dela, e a composição dos
momentos totais é verificada contra a envoltória resistente em três seções: topo, base e uma seção intermediária
em que os Md,tot das duas direções atuam juntos.

Convenção do núcleo de seção: Mx é o momento em torno do eixo x (comprime o lado +y), My em torno de y (comprime o
lado +x); a "direção x" deste módulo é a do momento Mx, logo a altura dela é a dimensão da seção em y. β (direção do
vetor momento no núcleo) vale π/2 para +Mx e 0 para +My.

Verificação da seção (D-222): superfície exata do núcleo (`aproveitamento_n_constante`); a expressão de interação
da 17.2.5 fica só como comparação (`interacao_17_2_5`).

Hipótese conservadora (D-227): o M1d,A de cada direção já vem com o momento mínimo da
11.3.3.4.3 (como `analisar_direcao` entrega; a marcar no memorial), de modo que na seção intermediária os mínimos das duas direções podem
atuar juntos; a envoltória mínima elíptica (com 2ª ordem) é verificada à parte. Nas seções de extremidade entram os
momentos de 1ª ordem reais.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.pilares.pilar_padrao import (
    LAMBDA_MAX_APROXIMADOS,
    ForaDoDominio,
    acoplado_nm1r,
    curvatura_aproximada,
    kappa_aproximado_direto,
    kappa_aproximado_iterativo,
)

METODO_CURVATURA = "curvatura"
METODO_KAPPA_ITERATIVO = "kappa_iterativo"
METODO_KAPPA_DIRETO = "kappa_direto"
METODO_NM1R = "nm1r"
METODOS = (METODO_CURVATURA, METODO_KAPPA_ITERATIVO, METODO_KAPPA_DIRETO, METODO_NM1R)


@dataclass(frozen=True)
class DirecaoPilar:
    """Dados de uma direção. `h` é a altura da seção no plano de flexão; `m_topo` e `m_base` são os momentos de 1ª
    ordem (componente Mx ou My) nos extremos, com sinal; `m1d_a` é o M1d,A já com o mínimo (U.5)."""
    h: float
    le: float
    lam: float
    alfa_b: float
    m1d_a: float
    m_topo: float
    m_base: float


@dataclass(frozen=True)
class SecaoVerificacao:
    nome: str            # "topo", "base" ou "intermediária"
    mx: float            # kN·m
    my: float            # kN·m


@dataclass(frozen=True)
class ResultadoObliqua:
    md_tot_x: float      # |Md,tot| na direção x (momento Mx)
    md_tot_y: float
    secoes: tuple[SecaoVerificacao, ...]


def _sinal_dominante(d: DirecaoPilar) -> float:
    """Sinal do momento do extremo de maior valor absoluto (o lado tracionado do M1d,A); positivo sem momento."""
    m = d.m_topo if abs(d.m_topo) >= abs(d.m_base) else d.m_base
    return -1.0 if m < 0.0 else 1.0


def md_tot_direcao(metodo: str, d: DirecaoPilar, *, nd: float, ac: float, fcd: float, secao, beta: float,
                   gama_f3: float = 1.1, retangular: bool = True, piso_m1d_a: bool = True) -> float:
    """|Md,tot| de uma direção pelo `metodo` do pilar-padrão (também usado pelas seções do lance, U.9c).
    `piso_m1d_a` = False (D-1760): αb·M1d,A + M2 sem o «≥ M1d,A», para a seção intermediária."""
    if metodo == METODO_CURVATURA:
        return curvatura_aproximada(nd=nd, h=d.h, ac=ac, fcd=fcd, le=d.le, lam=d.lam, m1d_a=d.m1d_a,
                                    alfa_b=d.alfa_b, piso_m1d_a=piso_m1d_a).md_tot
    if metodo == METODO_KAPPA_ITERATIVO:
        return kappa_aproximado_iterativo(nd=nd, h=d.h, ac=ac, fcd=fcd, lam=d.lam, m1d_a=d.m1d_a,
                                          alfa_b=d.alfa_b, retangular=retangular, piso_m1d_a=piso_m1d_a).md_tot
    if metodo == METODO_KAPPA_DIRETO:
        return kappa_aproximado_direto(nd=nd, h=d.h, ac=ac, fcd=fcd, le=d.le, lam=d.lam, m1d_a=d.m1d_a,
                                       alfa_b=d.alfa_b, retangular=retangular, piso_m1d_a=piso_m1d_a).md_tot
    if secao is None:
        raise ValueError("o método N-M-1/r precisa da seção armada")
    return acoplado_nm1r(secao, nd=nd, beta=beta, le=d.le, lam=d.lam, m1d_a=d.m1d_a, alfa_b=d.alfa_b,
                         gama_f3=gama_f3, piso_m1d_a=piso_m1d_a).md_tot


def segunda_ordem_obliqua(*, nd: float, ac: float, fcd: float, dir_x: DirecaoPilar, dir_y: DirecaoPilar,
                          metodo: str = METODO_KAPPA_ITERATIVO, retangular: bool = True, secao=None,
                          gama_f3: float = 1.1, secao_constante: bool = True, armadura_simetrica: bool = True
                          ) -> ResultadoObliqua:
    """Md,tot em cada direção pelo `metodo` e as três seções de verificação da 15.8.3.3.5.

    Recusa (ForaDoDominio) seção não retangular, seção ou armadura variável, armadura não simétrica (o sinal único
    da seção intermediária só é indiferente com simetria nos dois eixos) e λ > 90 em qualquer direção. Na seção intermediária cada
    componente leva o sinal do M1d,A da sua direção. `secao` (com origem no centroide) só é usada pelo N-M-1/r."""
    if metodo not in METODOS:
        raise ValueError(f"método desconhecido: {metodo}")
    if not retangular:
        raise ForaDoDominio("15.8.3.3.5 só para seção retangular")
    if not secao_constante:
        raise ForaDoDominio("seção ou armadura variável no lance")
    if not armadura_simetrica:
        raise ForaDoDominio("armadura não simétrica")
    for nome, d in (("x", dir_x), ("y", dir_y)):
        if d.lam > LAMBDA_MAX_APROXIMADOS:
            raise ForaDoDominio(f"λ{nome} = {d.lam:.1f} > 90: 15.8.3.3.5 exige λ ≤ 90 nas duas direções")
    sx, sy = _sinal_dominante(dir_x), _sinal_dominante(dir_y)
    mx = md_tot_direcao(metodo, dir_x, nd=nd, ac=ac, fcd=fcd, secao=secao, beta=sx * math.pi / 2.0, gama_f3=gama_f3)
    my = md_tot_direcao(metodo, dir_y, nd=nd, ac=ac, fcd=fcd, secao=secao, beta=0.0 if sy > 0 else math.pi,
                 gama_f3=gama_f3)
    secoes = (
        SecaoVerificacao("topo", dir_x.m_topo, dir_y.m_topo),
        SecaoVerificacao("base", dir_x.m_base, dir_y.m_base),
        SecaoVerificacao("intermediária", sx * mx, sy * my),
    )
    return ResultadoObliqua(mx, my, secoes)


@dataclass(frozen=True)
class VerificacaoSecao:
    secao: SecaoVerificacao
    aproveitamento: float          # superfície exata, N constante (D-224)


def verificar_secoes(secao, nd: float, secoes) -> tuple[VerificacaoSecao, ...]:
    """Aproveitamento de cada seção de verificação na superfície exata (N = Nd constante)."""
    from estructo.concreto.secao.elu import aproveitamento_n_constante

    return tuple(VerificacaoSecao(s, aproveitamento_n_constante(secao, nd, s.mx, s.my)) for s in secoes)


def momentos_resistentes_eixos(secao, nd: float, sinal_x: float = 1.0, sinal_y: float = 1.0
                               ) -> tuple[float, float]:
    """MRd,xx e MRd,yy (17.2.5): momentos resistentes em flexão composta normal em torno de x e de y com
    NRd = Nd, no sentido dos sinais dados (valores absolutos)."""
    from estructo.concreto.secao.elu import momento_resistente

    rx = momento_resistente(secao, nd, math.pi / 2.0 if sinal_x >= 0.0 else -math.pi / 2.0)
    ry = momento_resistente(secao, nd, 0.0 if sinal_y >= 0.0 else math.pi)
    return abs(rx.mx), abs(ry.my)


def interacao_17_2_5(mx: float, my: float, mrd_xx: float, mrd_yy: float, alfa: float = 1.0) -> float:
    """Expressão de interação da 17.2.5 com os momentos solicitantes: (|Mx|/MRd,xx)^α + (|My|/MRd,yy)^α (≤ 1 passa).
    α = 1 a favor da segurança; 1,2 permitido em seção retangular. Só comparação (D-222)."""
    if mrd_xx <= 0.0 or mrd_yy <= 0.0:
        raise ValueError("momentos resistentes têm de ser positivos")
    return (abs(mx) / mrd_xx) ** alfa + (abs(my) / mrd_yy) ** alfa
