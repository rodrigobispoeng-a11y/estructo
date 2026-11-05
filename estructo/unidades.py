"""Unidades canônicas e conversões de apresentação (ADR-0001). Sem Qt.

O domínio guarda sempre a unidade interna da grandeza. A tela converte na borda com
`para_interna` e `de_interna`. Fator tf→kN com g = 9,80665 m/s² (gravidade padrão, 3ª CGPM, 1901).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

G_PADRAO = 9.80665          # m/s²
KN_POR_TF = G_PADRAO        # 1 tf = 1000 kg × 9,80665 m/s² = 9,80665 kN
KN_POR_KGF = G_PADRAO / 1000


@dataclass(frozen=True)
class Grandeza:
    nome: str
    interna: str
    fatores: dict[str, float]   # unidade → quanto vale 1 unidade em unidade interna

    def fator(self, unidade: str) -> float:
        try:
            return self.fatores[unidade]
        except KeyError:
            raise ValueError(f"unidade '{unidade}' não serve para {self.nome}") from None


GRANDEZAS: dict[str, Grandeza] = {g.nome: g for g in (
    Grandeza("comprimento", "m", {"m": 1.0, "cm": 0.01, "mm": 0.001}),
    Grandeza("dimensao_secao", "m", {"cm": 0.01, "m": 1.0, "mm": 0.001}),
    Grandeza("comprimento_armadura", "mm", {"mm": 1.0, "cm": 10.0}),
    Grandeza("forca", "kN", {"kN": 1.0, "tf": KN_POR_TF, "kgf": KN_POR_KGF, "N": 0.001}),
    Grandeza("momento", "kN·m", {"kN·m": 1.0, "tf·m": KN_POR_TF, "kgf·m": KN_POR_KGF, "kN·cm": 0.01}),
    Grandeza("forca_por_comprimento", "kN/m", {"kN/m": 1.0, "tf/m": KN_POR_TF, "N/m": 0.001}),
    Grandeza("pressao", "kPa", {"kPa": 1.0, "kN/m²": 1.0, "tf/m²": KN_POR_TF, "kgf/cm²": KN_POR_KGF * 1e4}),
    Grandeza("resistencia", "MPa", {"MPa": 1.0, "kgf/cm²": KN_POR_KGF * 1e4 / 1000, "kN/cm²": 10.0}),
    Grandeza("peso_especifico", "kN/m³", {"kN/m³": 1.0, "tf/m³": KN_POR_TF}),
    Grandeza("area_secao", "m²", {"m²": 1.0, "cm²": 1e-4, "mm²": 1e-6}),
    Grandeza("inercia", "m⁴", {"m⁴": 1.0, "cm⁴": 1e-8, "mm⁴": 1e-12}),
    Grandeza("angulo", "rad", {"rad": 1.0, "°": math.pi / 180}),
    Grandeza("adimensional", "", {"": 1.0, "%": 0.01}),
)}

# Perfis de apresentação. "TQS" é o padrão (pedido do Eng. Rodrigo, ADR-0001).
PERFIS: dict[str, dict[str, str]] = {
    "TQS": {"comprimento": "m", "dimensao_secao": "cm", "comprimento_armadura": "mm", "forca": "tf",
            "momento": "tf·m", "forca_por_comprimento": "tf/m", "pressao": "tf/m²", "resistencia": "MPa",
            "peso_especifico": "tf/m³", "area_secao": "cm²", "inercia": "cm⁴", "angulo": "°", "adimensional": ""},
    "SI": {"comprimento": "m", "dimensao_secao": "cm", "comprimento_armadura": "mm", "forca": "kN",
           "momento": "kN·m", "forca_por_comprimento": "kN/m", "pressao": "kN/m²", "resistencia": "MPa",
           "peso_especifico": "kN/m³", "area_secao": "cm²", "inercia": "cm⁴", "angulo": "°", "adimensional": ""},
}
PERFIL_PADRAO = "TQS"


def grandeza(nome: str) -> Grandeza:
    try:
        return GRANDEZAS[nome]
    except KeyError:
        raise ValueError(f"grandeza desconhecida: {nome}") from None


def para_interna(valor: float, nome_grandeza: str, unidade: str) -> float:
    return valor * grandeza(nome_grandeza).fator(unidade)


def de_interna(valor: float, nome_grandeza: str, unidade: str) -> float:
    return valor / grandeza(nome_grandeza).fator(unidade)


def unidade_de_apresentacao(nome_grandeza: str, perfil: str = PERFIL_PADRAO) -> str:
    return PERFIS[perfil][nome_grandeza]


class NumeroAmbiguo(ValueError):
    pass


_MILHAR = re.compile(r"^-?\d{1,3}(\.\d{3})+$")


def ler_numero(texto: str) -> float:
    """Número digitado no padrão brasileiro: vírgula decimal; ponto ou espaço de milhar opcionais.

    Sem vírgula, um ponto só é decimal ("2.5", "0.125"). Formas que poderiam valer mil vezes
    mais ou menos ("1.500": 1,5 ou 1500?) são recusadas com pedido de esclarecimento.
    """
    t = texto.strip().replace("\u00a0", "").replace(" ", "")
    if not t:
        raise ValueError("vazio")
    if "_" in t or not re.fullmatch(r"-?[\d.,]+", t):
        raise ValueError("número inválido")
    if "," in t:
        inteira, _, decimal = t.partition(",")
        if "," in decimal or "." in decimal:
            raise ValueError("número inválido")
        if "." in inteira:
            if not _MILHAR.match(inteira):
                raise ValueError("separador de milhar fora do lugar")
            inteira = inteira.replace(".", "")
        t = f"{inteira}.{decimal}"
    elif t.count(".") > 1:
        if not _MILHAR.match(t):
            raise ValueError("número inválido")
        t = t.replace(".", "")
    elif t.count(".") == 1:
        inteira, decimal = t.split(".")
        if len(decimal) == 3 and inteira.lstrip("-") not in ("", "0"):
            raise NumeroAmbiguo(f"'{texto.strip()}' é ambíguo: use vírgula para decimal "
                                f"({inteira},{decimal}) ou escreva sem ponto ({inteira}{decimal}).")
    valor = float(t)
    if not math.isfinite(valor):
        raise ValueError("número inválido")
    return valor


def formatar_numero(valor: float, casas: int = 2) -> str:
    """Formato brasileiro: vírgula decimal, ponto de milhar."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "\u0000").replace(".", ",").replace("\u0000", ".")
