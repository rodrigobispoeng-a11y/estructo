"""Catálogo de reservatórios (D.2L, MOD-16): caixas d'água, boilers e afins. Só dados, sem Qt.

Cada item tem a forma em planta e o valor da carga **informado pelo usuário** com a origem
(fabricante, catálogo, cálculo próprio). Nenhum valor de carga é gerado aqui: lançar a carga na
planta com origem rastreável fica para o G05 (ROADMAP G.4).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

TIPOS_RESERVATORIO = ("Caixa d'água", "Boiler", "Reservatório de incêndio", "Outro")
FORMAS_RESERVATORIO = ("Circular", "Retangular")


@dataclass
class ItemReservatorio:
    nome: str
    tipo: str = "Caixa d'água"
    forma: str = "Circular"
    diametro: float | None = None     # m, forma circular
    largura: float | None = None      # m, forma retangular
    comprimento: float | None = None  # m, forma retangular
    capacidade: float | None = None   # L, informativo
    carga: float | None = None        # kN, total cheio, informada
    origem: str = ""                  # de onde veio a carga

    def area_em_planta(self) -> float | None:
        """Área ocupada em planta, m² (geometria: πd²/4 ou b·c)."""
        if self.forma == "Circular" and self.diametro:
            return math.pi * self.diametro ** 2 / 4.0
        if self.forma == "Retangular" and self.largura and self.comprimento:
            return self.largura * self.comprimento
        return None

    def validar(self) -> list[str]:
        erros = []
        n = self.nome or "Reservatório"
        if not self.nome.strip():
            erros.append("Reservatório sem nome.")
        if self.tipo not in TIPOS_RESERVATORIO:
            erros.append(f"{n}: tipo '{self.tipo}' desconhecido.")
        if self.forma not in FORMAS_RESERVATORIO:
            erros.append(f"{n}: forma '{self.forma}' desconhecida.")
        elif self.forma == "Circular" and not (self.diametro and self.diametro > 0):
            erros.append(f"{n}: informe o diâmetro.")
        elif self.forma == "Retangular" and not (self.largura and self.largura > 0
                                                 and self.comprimento and self.comprimento > 0):
            erros.append(f"{n}: informe largura e comprimento.")
        if self.capacidade is not None and self.capacidade <= 0:
            erros.append(f"{n}: capacidade deve ser positiva.")
        if self.carga is not None and self.carga <= 0:
            erros.append(f"{n}: carga deve ser positiva.")
        if self.carga is not None and not self.origem.strip():
            erros.append(f"{n}: informe a origem da carga.")
        return erros


def validar_catalogo(itens: list[ItemReservatorio]) -> list[str]:
    erros = [e for item in itens for e in item.validar()]
    nomes = [i.nome for i in itens]
    erros += [f"Reservatório '{x}' repetido no catálogo." for x in sorted({x for x in nomes if nomes.count(x) > 1})]
    return erros
