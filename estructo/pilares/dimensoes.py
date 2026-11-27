"""Dimensões mínimas do pilar e coeficiente adicional γn (13.2.3, Tabela 13.1) (U.10d).

NBR 6118:2023 com a Emenda 1:2026. Sem Qt. Unidades: m e m².
- menor dimensão b ≥ 19 cm: γn = 1;
- 14 cm ≤ b < 19 cm: γn = 1,95 − 0,05·b (b em cm), que majora os esforços solicitantes finais de cálculo (NOTA da
  13.2.3); a fórmula vale também entre os inteiros da Tabela 13.1;
- b < 14 cm ou área < 360 cm²: recusado.
A NOTA manda majorar os esforços solicitantes finais. Como não diz se a 2ª ordem local entra antes ou depois, a busca
do arranjo verifica a envoltória das duas leituras: N e Md,tot finais × γn e a 2ª ordem com a entrada × γn
(CONSERVADOR, D-300). Cortantes, torção e o N do Vc também são majorados.
Matriz normativa (VI.2): NBR 6118:2023, item 13.2.3.
"""
from __future__ import annotations

from dataclasses import dataclass

B_MIN_SEM_GAMA_N = 0.19         # m
B_MIN_ABSOLUTO = 0.14           # m
AREA_MIN = 0.036                # m² (360 cm²)


class DimensaoInsuficiente(ValueError):
    """Seção abaixo do mínimo da 13.2.3."""


@dataclass(frozen=True)
class DimensoesPilar:
    b_min: float                # m
    area: float                 # m²
    gama_n: float
    porque: str


def gama_n(b_min: float) -> float:
    """γn da Tabela 13.1: 1 para b ≥ 19 cm; 1,95 − 0,05·b (cm) até 14 cm. Abaixo de 14 cm: DimensaoInsuficiente."""
    if b_min < B_MIN_ABSOLUTO - 1e-9:
        raise DimensaoInsuficiente(f"menor dimensão {b_min * 100:.1f} cm < 14 cm (13.2.3)")
    if b_min >= B_MIN_SEM_GAMA_N - 1e-9:
        return 1.0
    return 1.95 - 0.05 * b_min * 100.0


def verificar_dimensoes(b_min: float, area: float) -> DimensoesPilar:
    """Menor dimensão e área da seção do pilar (13.2.3); recusa com DimensaoInsuficiente."""
    if area < AREA_MIN - 1e-12:
        raise DimensaoInsuficiente(f"área {area * 1e4:.0f} cm² < 360 cm² (13.2.3)")
    g = gama_n(b_min)
    b_cm = f"{b_min * 100:.1f}".replace(".", ",")
    txt = (f"b = {b_cm} cm ≥ 19 cm: γn = 1" if g == 1.0 else
           f"b = {b_cm} cm entre 14 e 19 cm: γn = 1,95 − 0,05·b = {g:.3f} (Tabela 13.1)".replace(f"{g:.3f}",
                                                                                         f"{g:.3f}".replace(".", ",")))
    return DimensoesPilar(b_min, area, g, txt)
