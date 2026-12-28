"""Calhas e condutores de cobertura (AS.9m, D-3589). Sem Qt.

Chuva, área de contribuição, vazão e calha: NBR 10844:1989. Bocal e condutor vertical: EN 12056-3:2000, no lugar dos ábacos da NBR. Vazões em L/min, chuva em
mm/h, medidas em m."""
from __future__ import annotations

import math
from dataclasses import dataclass

K, RUGOSIDADE = 60000.0, 0.011                # NBR 10844, 5.5.7 e Tabela 2: chapa de aço, plástico e metais não ferrosos
DECLIVIDADE_MINIMA = 0.005                    # 5.5.2
DIAMETRO_MINIMO = 0.070                       # 5.6.3
CHUVA_SEM_DADOS, AREA_SEM_DADOS = 150.0, 100.0               # 5.1.4: mm/h até esta projeção horizontal, em m²
BORDA_LIVRE = 0.02                            # m: manual «Desenho de Estruturas Metálicas» (SENAI, 1979), módulo 8
CARGA_NO_BOCAL = 0.47                         # EN 12056-3, F_h da calha retangular: a água sobre o bocal, da altura de projeto dela
ENCHIMENTO, RUGOSIDADE_DO_TUBO = 0.33, 0.25   # EN 12056-3, 6.1 e Anexo: seção cheia até 1/3; mm


def area_de_contribuicao(a: float, h: float, b: float) -> float:
    """m²: água de projeção `a`, subida `h` e comprimento `b` (NBR 10844, 5.2.1). O h/2 conta a chuva inclinada pelo vento."""
    return (a + h / 2) * b


def vazao(chuva: float, area: float) -> float:
    return chuva * area / 60                  # 5.3.1


@dataclass(frozen=True)
class Secao:
    """Calha de fundo `b`, um lado de pé e o outro que abre `abertura` por metro de altura (0 = de pé)."""
    b: float
    altura: float                             # m, do lado mais baixo
    abertura: float = 0.0

    @property
    def area_cheia(self) -> float:
        return (self.b + self.abertura * self.altura / 2) * self.altura

    def capacidade(self, lamina: float, declividade: float) -> float:
        area = (self.b + self.abertura * lamina / 2) * lamina
        perimetro = self.b + lamina * (1 + math.hypot(1.0, self.abertura))
        return K * area / RUGOSIDADE * (area / perimetro) ** (2 / 3) * math.sqrt(declividade)       # Manning-Strickler, 5.5.7

    def lamina(self, q: float, declividade: float) -> float | None:
        """m de água para `q`; None quando nem a calha cheia até a borda leva."""
        if q > self.capacidade(self.altura, declividade):
            return None
        de, ate = 0.0, self.altura
        for _ in range(50):
            meio = (de + ate) / 2
            de, ate = (meio, ate) if self.capacidade(meio, declividade) < q else (de, meio)
        return ate


def capacidade_do_bocal(d: float, agua: float) -> float:
    """Saída circular sem grelha no fundo plano da calha, para a calha com `agua` m de altura de projeto (EN 12056-3, Tabela 7, k_o = 1): vertedor até d/2, orifício acima."""
    d, h = 1000 * d, 1000 * agua * CARGA_NO_BOCAL
    return 60 * (d * h ** 1.5 / 7500 if h <= d / 2 else d ** 2 * h ** 0.5 / 15000)


def capacidade_do_condutor(d: float) -> float:
    """Tubo vertical pela equação de Wyly-Eaton (EN 12056-3, 6.1), com a água em 1/3 da seção."""
    return 60 * 2.5e-4 * RUGOSIDADE_DO_TUBO ** -0.167 * (1000 * d) ** 2.667 * ENCHIMENTO ** 1.667
