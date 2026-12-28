"""Materiais do núcleo de seção: concreto (NBR 6118, 8.2.10.1) e aço passivo (8.3.6). Sem Qt.

Unidades: tensões em kPa (kN/m²), deformações adimensionais (positivas na compressão no concreto e no aço, como o
resto do núcleo). Os parâmetros entram em MPa, como nos critérios.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

PERFIL_2023 = "NBR 6118:2023"
PERFIL_2014 = "NBR 6118:2014"

# Diagramas do concreto
DIAGRAMA_ELU = "elu"                    # 0,85·ηc·fcd (8.2.10.1; 17.2.2 e)
DIAGRAMA_SEGUNDA_ORDEM = "segunda_ordem"  # 15.3.1: curva com 1,10·fcd; hipótese D-223 (ver abaixo)
DIAGRAMA_ESTADIO_II = "estadio_ii"      # serviço, estádio II: σc = Ec·εc na compressão, zero na tração (17.3.3.2)


def eps_c2(fck: float) -> float:
    """NBR 6118:2023, 8.2.10.1: εc2 = 2,0 ‰ até C50; 2,0 ‰ + 0,085 ‰·(fck − 50)^0,53 de C55 a C90."""
    if fck <= 50.0:
        return 2.0e-3
    return 2.0e-3 + 0.085e-3 * (fck - 50.0) ** 0.53


def eps_cu(fck: float) -> float:
    """NBR 6118:2023, 8.2.10.1: εcu = 3,5 ‰ até C50; 2,6 ‰ + 35 ‰·[(90 − fck)/100]^4 de C55 a C90."""
    if fck <= 50.0:
        return 3.5e-3
    return 2.6e-3 + 35.0e-3 * ((90.0 - fck) / 100.0) ** 4


def expoente_n(fck: float) -> float:
    """NBR 6118:2023, 8.2.10.1: n = 2 até C50; n = 1,4 + 23,4·[(90 − fck)/100]^4 acima."""
    if fck <= 50.0:
        return 2.0
    return 1.4 + 23.4 * ((90.0 - fck) / 100.0) ** 4


def eta_c(fck: float, norma: str = PERFIL_2023) -> float:
    """NBR 6118:2023, 8.2.10.1: ηc = 1 até 40 MPa e (40/fck)^(1/3) acima. A edição 2014 não tem ηc (vale 1)."""
    if norma.startswith(PERFIL_2014) or fck <= 40.0:
        return 1.0
    return (40.0 / fck) ** (1.0 / 3.0)


@dataclass(frozen=True)
class Concreto:
    """Diagrama parábola-retângulo de cálculo.

    σc = σpico·[1 − (1 − εc/εc2)^n] para 0 ≤ εc ≤ εc2 e σpico de εc2 em diante; zero na tração (17.2.2).
    σpico = 0,85·ηc·fcd no ELU (8.2.10.1). No diagrama de segunda ordem (15.3.1, Figura 15.1, "1,10·fcd") a
    hipótese adotada é σpico = 1,10·0,85·ηc·fcd (D-223, aberta; leitura usual do pilar-padrão com N-M-1/r).
    HIPÓTESE CONSERVADORA: a leitura literal "pico = 1,10·fcd" daria seção mais rígida e 2ª ordem menor; a
    adotada dá menor rigidez e efeitos de 2ª ordem maiores. Pode mudar quando a D-223 for decidida.
    `pico_1_10_fcd` (D-2021, decidida pelo Eng. Rodrigo em 12/12/2026 para o método geral do lance esbelto): pico
    1,10·ηc·fcd, a leitura literal da Figura 15.1.

    Fluência no método geral (U.7b2, alternativa ao ecc da 15.8.4; D-229): `fluencia` = φef alonga o diagrama de 2ª
    ordem inteiro na direção das deformações, σ(ε) = σ0(ε/(1 + φef)) com εc2 e εcu multiplicados por (1 + φef)
    (procedimento da literatura, p. ex. EN 1992-1-1, 5.8.6(4); não é dispositivo da NBR 6118). Só com o diagrama de
    2ª ordem.
    """
    fck: float                    # MPa
    gama_c: float = 1.4
    norma: str = PERFIL_2023
    diagrama: str = DIAGRAMA_ELU
    fluencia: float = 0.0         # φef: só no diagrama de 2ª ordem, alonga as deformações por (1 + φef) (U.7b2)
    modulo_linear: float = 0.0    # MPa: Ec do diagrama linear do estádio II (U.12f3; 17.3.3.2: Es/αe, αe = Es/Ecs pela D-291)
    # D-2021: no diagrama de 2ª ordem, pico 1,10·ηc·fcd (Figura 15.1 literal) em vez do 1,10·0,85·ηc·fcd da D-223
    pico_1_10_fcd: bool = False
    # D-2431 (rev. 26/12/2026): a classe que dá εc2, εcu, n e ηc quando `fck` é o valor convertido de kgf/cm² do TQS (C70 =
    # 68,65 MPa no fcd, coeficientes de 70); 0 = o próprio fck
    fck_classe: float = 0.0

    def __post_init__(self) -> None:
        if not 20.0 <= self.fck <= 90.0:
            raise ValueError(f"fck fora das classes C20 a C90 da NBR 6118 (8.2.1): {self.fck} MPa")
        if self.diagrama not in (DIAGRAMA_ELU, DIAGRAMA_SEGUNDA_ORDEM, DIAGRAMA_ESTADIO_II):
            raise ValueError(f"diagrama desconhecido: {self.diagrama}")
        if self.diagrama == DIAGRAMA_ESTADIO_II and self.modulo_linear <= 0.0:
            raise ValueError("o diagrama do estádio II precisa do módulo do concreto (modulo_linear > 0)")
        if self.fluencia < 0.0:
            raise ValueError("φef não pode ser negativo")
        if self.fluencia > 0.0 and self.diagrama != DIAGRAMA_SEGUNDA_ORDEM:
            raise ValueError("o diagrama alongado pela fluência só vale na análise de 2ª ordem")

    @property
    def fck_dos_coeficientes(self) -> float:
        """MPa: o fck das expressões de εc2, εcu, n e ηc (8.2.10.1, escritas para a classe)."""
        return self.fck_classe or self.fck

    @property
    def fcd(self) -> float:
        """kPa; 12.3.3: fcd = fck/γc."""
        return self.fck * 1000.0 / self.gama_c

    @property
    def eps_c2(self) -> float:
        return eps_c2(self.fck_dos_coeficientes) * (1.0 + self.fluencia)

    @property
    def eps_cu(self) -> float:
        return eps_cu(self.fck_dos_coeficientes) * (1.0 + self.fluencia)

    @property
    def n(self) -> float:
        return expoente_n(self.fck_dos_coeficientes)

    @property
    def eta_c(self) -> float:
        return eta_c(self.fck_dos_coeficientes, self.norma)

    @property
    def sigma_pico(self) -> float:
        """kPa."""
        if self.diagrama == DIAGRAMA_SEGUNDA_ORDEM and self.pico_1_10_fcd:
            return 1.10 * self.eta_c * self.fcd             # D-2021: Figura 15.1 literal, 1,10·fcd
        s = 0.85 * self.eta_c * self.fcd
        return 1.10 * s if self.diagrama == DIAGRAMA_SEGUNDA_ORDEM else s

    def quebras(self) -> tuple[float, ...]:
        """Deformações em que a expressão da tensão muda (para integrar por trechos)."""
        if self.diagrama == DIAGRAMA_ESTADIO_II:
            return (0.0,)
        return (0.0, self.eps_c2)

    def tensao(self, eps):
        e = np.asarray(eps, dtype=float)
        if self.diagrama == DIAGRAMA_ESTADIO_II:          # linear na compressão, sem tração (estádio II)
            return self.modulo_linear * 1000.0 * np.maximum(e, 0.0)
        t = np.clip(e / self.eps_c2, 0.0, 1.0)
        return self.sigma_pico * (1.0 - (1.0 - t) ** self.n)

    def tangente(self, eps):
        e = np.asarray(eps, dtype=float)
        if self.diagrama == DIAGRAMA_ESTADIO_II:
            return np.where(e > 0.0, self.modulo_linear * 1000.0, 0.0)
        dentro = (e > 0.0) & (e < self.eps_c2)
        t = np.clip(e / self.eps_c2, 0.0, 1.0)
        return np.where(dentro, self.sigma_pico * self.n / self.eps_c2 * (1.0 - t) ** (self.n - 1.0), 0.0)


@dataclass(frozen=True)
class Aco:
    """Aço passivo, diagrama bilinear de cálculo, igual na tração e na compressão (NBR 6118, 8.3.6)."""
    fyk: float = 500.0            # MPa (CA-50)
    gama_s: float = 1.15
    es: float = 210_000.0         # MPa, 8.3.5

    @property
    def fyd(self) -> float:
        """kPa."""
        return self.fyk * 1000.0 / self.gama_s

    @property
    def eps_yd(self) -> float:
        return self.fyd / (self.es * 1000.0)

    def tensao(self, eps):
        e = np.asarray(eps, dtype=float)
        return np.clip(e * self.es * 1000.0, -self.fyd, self.fyd)

    def tangente(self, eps):
        e = np.asarray(eps, dtype=float)
        return np.where(np.abs(e) < self.eps_yd, self.es * 1000.0, 0.0)
