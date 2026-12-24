"""P.12e3: conversor de unidades de engenharia. Sem Qt.

Tabela própria, separada das GRANDEZAS do projeto (`unidades`): aqui entram todas as unidades que aparecem em catálogos,
livros e listagens, e o projeto continua a oferecer só as dele. Cada fator sai das unidades de força e de comprimento
(força/comprimentoⁿ), com o tf e o kgf de `unidades` (g = 9,80665 m/s²); nada é digitado pronto, fora a polegada
(25,4 mm) e a libra-força (4,4482216152605 N), exatas por definição.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo import unidades as un

FORCA = {"N": 1e-3, "kN": 1.0, "MN": 1e3, "kgf": un.KN_POR_KGF, "tf": un.KN_POR_TF, "lbf": 4.4482216152605e-3}      # kN
COMPRIMENTO = {"mm": 1e-3, "cm": 1e-2, "m": 1.0, "km": 1e3, "pol": 0.0254, "pé": 0.3048}                             # m
ALGARISMOS = 7                    # algarismos significativos na tela


def _razao(forca: str, comprimento: str, expoente: int) -> float:
    return FORCA[forca] / COMPRIMENTO[comprimento] ** expoente


@dataclass(frozen=True)
class Categoria:
    nome: str
    fatores: dict[str, float]     # unidade → valor de 1 unidade na base (kN e m)
    padrao: str                   # unidade em que a tela abre
    exemplo: float


CATEGORIAS: tuple[Categoria, ...] = (
    Categoria("Força", {u: FORCA[u] for u in ("tf", "kgf", "kN", "N", "MN", "lbf")}, "tf", 1.0),
    Categoria("Momento", {f"{f}·{c}": FORCA[f] * COMPRIMENTO[c] for f, c in (
        ("tf", "m"), ("tf", "cm"), ("kgf", "m"), ("kgf", "cm"), ("kN", "m"), ("kN", "cm"), ("N", "m"), ("N", "mm"))},
        "tf·m", 1.0),
    Categoria("Pressão e tensão", {
        "tf/m²": _razao("tf", "m", 2), "kgf/m²": _razao("kgf", "m", 2), "kgf/cm²": _razao("kgf", "cm", 2),
        "kN/m²": 1.0, "kPa": 1.0, "MPa": _razao("N", "mm", 2), "N/mm²": _razao("N", "mm", 2), "GPa": _razao("kN", "mm", 2),
        "kN/cm²": _razao("kN", "cm", 2), "bar": 100.0, "psi": _razao("lbf", "pol", 2)}, "kgf/cm²", 1.0),
    Categoria("Carga por metro", {f"{f}/{c}": _razao(f, c, 1) for f, c in (
        ("tf", "m"), ("kgf", "m"), ("kgf", "cm"), ("kN", "m"), ("kN", "cm"), ("N", "m"), ("N", "mm"))}, "tf/m", 1.0),
    Categoria("Peso específico", {f"{f}/{c}³": _razao(f, c, 3) for f, c in (
        ("tf", "m"), ("kgf", "m"), ("kN", "m"), ("N", "m"))}, "tf/m³", 2.5),
    Categoria("Coeficiente de reação", {f"{f}/{c}³": _razao(f, c, 3) for f, c in (
        ("kgf", "cm"), ("tf", "m"), ("kN", "m"), ("N", "cm"))} | {"MPa/m": 1e3}, "kgf/cm³", 1.0),
    Categoria("Comprimento", {u: COMPRIMENTO[u] for u in ("m", "cm", "mm", "km", "pol", "pé")}, "m", 1.0),
    Categoria("Área", {f"{u}²": COMPRIMENTO[u] ** 2 for u in ("m", "cm", "mm", "pol", "pé")}, "m²", 1.0),
    Categoria("Área de aço", {f"{u}²": COMPRIMENTO[u] ** 2 for u in ("cm", "mm", "m", "pol")}, "cm²", 1.0),
    Categoria("Área de aço por metro", {"cm²/m": 1e-4, "mm²/m": 1e-6, "cm²/cm": 1e-2, "mm²/mm": 1e-3, "m²/m": 1.0},
              "cm²/m", 1.0),
    Categoria("Inércia", {f"{u}⁴": COMPRIMENTO[u] ** 4 for u in ("m", "cm", "mm", "pol")}, "cm⁴", 1e5),
)


def categoria(nome: str) -> Categoria:
    c = next((c for c in CATEGORIAS if c.nome == nome), None)
    if c is None:
        raise ValueError(f"grandeza desconhecida: {nome}")
    return c


def converter(valor: float, nome: str, de: str) -> dict[str, float]:
    """O valor em todas as unidades da grandeza, na ordem da tabela."""
    fatores = categoria(nome).fatores
    if de not in fatores:
        raise ValueError(f"unidade '{de}' não serve para {nome}")
    if not math.isfinite(valor):
        raise ValueError("número inválido")
    return {u: valor if u == de else valor * fatores[de] / f for u, f in fatores.items()}


def escrever(valor: float) -> str:
    """Número brasileiro com 7 algarismos significativos, sem zeros sobrando; muito grande ou muito pequeno em potência
    de dez."""
    if valor == 0:
        return "0"
    ordem = math.floor(math.log10(abs(valor)))
    if ordem >= 12 or ordem < -6:
        mantissa, expoente = f"{valor:.{ALGARISMOS - 1}e}".split("e")
        return f"{mantissa.rstrip('0').rstrip('.').replace('.', ',')} × 10^{int(expoente)}"
    casas = max(0, ALGARISMOS - 1 - ordem)
    texto = un.formatar_numero(valor, casas)
    return texto.rstrip("0").rstrip(",") if casas else texto
