"""Catálogo de reservatórios (D.2L, MOD-16) e reservatórios circulares lançados na planta (D-470). Só dados, sem Qt.

D.2L: cada `ItemReservatorio` tem a forma em planta e o valor da carga **informado pelo usuário** com a origem.

22/11/2026 (pedido do Eng. Rodrigo; D-470): reservatórios circulares (caixa d'água de polietileno)
com dimensões pré-definidas.

Dimensões do catálogo do fabricante (Fortlev, «Modelos e dimensões» da caixa d'água de polietileno, catálogo de
novembro de 2021; o catálogo diz que são aproximadas): diâmetro da base (apoio, E), diâmetro com tampa (C) e altura com
tampa (A), em metros. O catálogo não traz o peso do reservatório vazio: a carga é só a da água.

Carga da água: γw = 10 kN/m³ (NBR 6120:2019, tabela 1: água) × volume nominal (litros / 1000). A carga se espalha
uniforme no círculo da base (diâmetro E), que é o que se apoia na laje.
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


# --- D-470: caixa d'água circular do catálogo Fortlev ------------------------------------------------------------

GAMA_AGUA = 10.0         # kN/m³, NBR 6120:2019, tabela 1
FONTE = "Fortlev, catálogo da caixa d'água de polietileno (nov. 2021), dimensões aproximadas"


@dataclass(frozen=True)
class Reservatorio:
    codigo: str
    capacidade: float        # L
    diametro_base: float     # m (E)
    diametro_tampa: float    # m (C), o maior
    altura: float            # m (A), com tampa

    @property
    def descricao(self) -> str:
        return f"Caixa d'água {formatar_litros(self.capacidade)} L (Fortlev)"


def formatar_litros(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


RESERVATORIOS = tuple(Reservatorio(f"FTL{int(cap)}", cap, e, c, a) for cap, e, c, a in (
    (100, 0.54, 0.75, 0.51), (150, 0.61, 0.88, 0.55), (250, 0.75, 1.04, 0.66), (310, 0.75, 1.04, 0.69),
    (500, 0.95, 1.24, 0.72), (750, 1.00, 1.37, 0.86), (1000, 1.16, 1.52, 0.97), (1500, 1.43, 1.77, 1.05),
    (2000, 1.55, 1.89, 1.10), (3000, 1.72, 2.28, 1.49), (5000, 1.85, 2.45, 2.00), (7500, 2.26, 2.81, 2.37),
    (10000, 2.41, 2.95, 2.57), (15000, 2.67, 3.17, 3.13)))
POR_CODIGO = {r.codigo: r for r in RESERVATORIOS}


def peso_agua(capacidade_litros: float) -> float:
    """kN: γw × V, V = L / 1000 m³ (NBR 6120:2019, tabela 1)."""
    return GAMA_AGUA * float(capacidade_litros) / 1000.0


def pressao_na_base(capacidade_litros: float, diametro_base: float) -> float:
    """kN/m²: peso da água / (π·D²/4), uniforme no círculo da base."""
    return peso_agua(capacidade_litros) / (math.pi * float(diametro_base) ** 2 / 4.0)
