"""U.12f1: seção avulsa à flexão composta oblíqua (calculadora de seção, pedido do Eng. Rodrigo de 13/11/2026).

Sem Qt. Seção retangular (b em x, h em y) ou circular (diâmetro), centrada na origem; barras por número (retangular:
nx por face em x e ny por face em y, como o arranjo do U.10b1; circular: n barras iguais num círculo) ou por tabela de
coordenadas (x, y em m; φ em mm). O ELU sai do núcleo de seção (`estructo.concreto.secao`), já validado (U.3 a U.6):
superfície, curvas e limites de N (17.2.2 e 17.2.5).

- Eixo das barras a c + φt + φ/2 da face (18.4.2.2; cobrimento 7.4.7.6).
- Circular: raio das barras R − c − φt − φ/2, a 1ª em ângulo 0 e as demais no sentido anti-horário; seis barras no
  mínimo (18.4.2.2).
Unidades: m, mm (bitolas), MPa, kN e kN·m; N > 0 compressão.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

FORMAS = ("retangular", "circular")


@dataclass(frozen=True)
class DadosSecaoAvulsa:
    forma: str = "retangular"
    b: float = 0.20                 # m, retangular (em x)
    h: float = 0.50                 # m, retangular (em y)
    diametro: float = 0.40          # m, circular
    cobrimento: float = 0.03        # m
    estribo_mm: float = 5.0
    bitola_mm: float = 12.5
    nx: int = 2                     # retangular: barras por face em x (contando os cantos)
    ny: int = 3                     # retangular: barras por face em y
    n_barras: int = 6               # circular
    tabela: tuple | None = None     # ((x, y, φ mm), ...): substitui as barras por número
    fck: float = 30.0               # MPa
    gama_c: float = 1.4
    fyk: float = 500.0              # MPa
    gama_s: float = 1.15
    es: float = 210_000.0           # MPa (8.3.5)


@dataclass(frozen=True)
class ResumoSecao:
    area_concreto: float            # m²
    area_aco: float                 # m²
    taxa: float                     # As/Ac
    n_min: float                    # kN, tração uniforme (17.2.2)
    n_max: float                    # kN, compressão uniforme
    aproveitamento: float | None    # |M|/|MRd| no N da solicitação (D-224); None sem solicitação


def _dentro(d: DadosSecaoAvulsa, x: float, y: float) -> bool:
    if d.forma == "circular":
        return math.hypot(x, y) < d.diametro / 2.0
    return abs(x) < d.b / 2.0 and abs(y) < d.h / 2.0


def _barras_circulares(d: DadosSecaoAvulsa, aco):
    from estructo.concreto.secao import Barra
    if d.n_barras < 6:
        raise ValueError(f"seção circular com {d.n_barras} barras: no mínimo 6 barras (18.4.2.2)")
    r = d.diametro / 2.0 - d.cobrimento - d.estribo_mm / 1000.0 - d.bitola_mm / 2000.0
    if r <= 0.0:
        raise ValueError("a seção não comporta o cobrimento, o estribo e a barra")
    return [Barra(r * math.cos(2 * math.pi * k / d.n_barras), r * math.sin(2 * math.pi * k / d.n_barras),
                  d.bitola_mm, aco) for k in range(d.n_barras)]


def montar_secao(d: DadosSecaoAvulsa):
    """`SecaoConcreto` da seção avulsa (ValueError com o motivo quando os dados não fecham)."""
    from estructo.concreto.secao import Aco, Barra, Concreto, SecaoConcreto
    from estructo.pilares.arranjos import ArranjoRetangular
    if d.forma not in FORMAS:
        raise ValueError(f"forma de seção desconhecida: {d.forma!r} (use {' ou '.join(FORMAS)})")
    concreto = Concreto(d.fck, gama_c=d.gama_c)
    aco = Aco(fyk=d.fyk, gama_s=d.gama_s, es=d.es)
    if d.tabela is not None:
        barras = []
        for x, y, phi in d.tabela:
            if not _dentro(d, float(x), float(y)):
                raise ValueError(f"barra em ({x:.3f}; {y:.3f}) fora da seção".replace(".", ","))
            barras.append(Barra(float(x), float(y), float(phi), aco))
    elif d.forma == "circular":
        barras = _barras_circulares(d, aco)
    else:
        barras = ArranjoRetangular(d.nx, d.ny, d.bitola_mm).barras(d.b, d.h, cobrimento=d.cobrimento,
                                                                    estribo_mm=d.estribo_mm, aco=aco)
    if d.forma == "circular":
        return SecaoConcreto.circular(concreto, d.diametro, barras)
    return SecaoConcreto.retangular(concreto, d.b, d.h, barras)


def resumo(secao, solicitacao: tuple[float, float, float] | None = None) -> ResumoSecao:
    """Áreas, taxa, limites de N e, com (N, Mx, My) dado, o aproveitamento com N constante (D-224)."""
    from estructo.concreto.secao.elu import aproveitamento_n_constante, limites_normal
    a_s = sum(b.area for b in secao.barras)
    n_min, n_max = limites_normal(secao)
    ap = None if solicitacao is None else aproveitamento_n_constante(secao, *solicitacao)
    return ResumoSecao(secao.area, a_s, a_s / secao.area, n_min, n_max, ap)
