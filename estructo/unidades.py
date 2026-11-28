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
MM_POR_M = 1000.0           # ADR-0001: armadura em mm, estrutura em m


def mm_para_m(valor_mm: float) -> float:
    """Conversão única mm → m entre armadura e estrutura (ADR-0001)."""
    return valor_mm / MM_POR_M


def m_para_mm(valor_m: float) -> float:
    """Conversão única m → mm entre estrutura e armadura (ADR-0001)."""
    return valor_m * MM_POR_M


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
    # pedido de 10/11/2026 00h15: distâncias digitadas e coordenadas do modelador, em cm por padrão
    Grandeza("coordenada", "m", {"cm": 0.01, "m": 1.0, "mm": 0.001}),
    Grandeza("dimensao_secao", "m", {"cm": 0.01, "m": 1.0, "mm": 0.001}),
    # pedido de 27/11/2026 (thread «Visualizador 3D»): medição da vista 3D em m, cm ou mm, cm por padrão
    Grandeza("medicao", "m", {"cm": 0.01, "m": 1.0, "mm": 0.001}),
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
    "TQS": {"comprimento": "m", "coordenada": "cm", "medicao": "cm", "dimensao_secao": "cm", "comprimento_armadura": "mm", "forca": "tf",
            "momento": "tf·m", "forca_por_comprimento": "tf/m", "pressao": "tf/m²", "resistencia": "MPa",
            "peso_especifico": "tf/m³", "area_secao": "cm²", "inercia": "cm⁴", "angulo": "°", "adimensional": ""},
    "SI": {"comprimento": "m", "coordenada": "cm", "medicao": "cm", "dimensao_secao": "cm", "comprimento_armadura": "mm", "forca": "kN",
           "momento": "kN·m", "forca_por_comprimento": "kN/m", "pressao": "kN/m²", "resistencia": "MPa",
           "peso_especifico": "kN/m³", "area_secao": "cm²", "inercia": "cm⁴", "angulo": "°", "adimensional": ""},
}
PERFIL_PADRAO = "TQS"

# Janela "Unidades do projeto" (D.2G, pedido de 07/11/2026): grandezas por categoria, como as
# Unidades de projeto do TQS. (grandeza, descrição, casas decimais padrão)
CATEGORIAS_UNIDADES: tuple[tuple[str, tuple[tuple[str, str, int], ...]], ...] = (
    ("Geometria", (("comprimento", "Comprimento, vão, cota", 3),
                   ("coordenada", "Distância digitada e coordenada no modelador", 1),
                   ("dimensao_secao", "Dimensão de seção", 1),
                   ("medicao", "Medição na vista 3D", 1),
                   ("area_secao", "Área de seção", 2),
                   ("inercia", "Momento de inércia", 0),
                   ("angulo", "Ângulo", 2))),
    ("Armadura", (("comprimento_armadura", "Bitola e cobrimento", 1),)),
    ("Força", (("forca", "Força", 2),
               ("momento", "Momento", 2))),
    ("Cargas", (("forca_por_comprimento", "Carga distribuída por comprimento", 2),
                ("pressao", "Carga por área, pressão", 2),
                ("peso_especifico", "Peso específico", 2))),
    ("Material", (("resistencia", "Resistência e módulo", 1),)),
    ("Adimensionais", (("adimensional", "Coeficientes e razões", 3),)),
)
CASAS_PADRAO = {g: casas for _, itens in CATEGORIAS_UNIDADES for g, _, casas in itens}
# casas da medição quando o projeto não escolheu: as que dão o milímetro em cada unidade
CASAS_MEDICAO = {"m": 3, "cm": 1, "mm": 0}
MAX_CASAS = 6

# Apresentação ativa (a do projeto aberto). A janela principal troca ao abrir o projeto ou ao
# mudar as unidades; sem projeto, perfil TQS e casas de cada campo.
_ATIVA: dict[str, str] = dict(PERFIS[PERFIL_PADRAO])
_CASAS_ATIVAS: dict[str, int] = {}


def tabela_de_unidades(perfil: str, unidades: dict[str, str] | None = None) -> dict[str, str]:
    """Unidade de cada grandeza: a do perfil base, trocada pelas escolhas do projeto válidas."""
    tabela = dict(PERFIS.get(perfil, PERFIS[PERFIL_PADRAO]))
    for nome, unidade in (unidades or {}).items():
        if nome in GRANDEZAS and unidade in GRANDEZAS[nome].fatores:
            tabela[nome] = unidade
    return tabela


def definir_apresentacao(tabela: dict[str, str] | None = None, casas: dict[str, int] | None = None) -> None:
    global _ATIVA, _CASAS_ATIVAS
    _ATIVA = dict(tabela or PERFIS[PERFIL_PADRAO])
    _CASAS_ATIVAS = {k: int(v) for k, v in (casas or {}).items() if 0 <= int(v) <= MAX_CASAS}


def casas_de_apresentacao(nome_grandeza: str | None, padrao: int) -> int:
    """Casas decimais do projeto para a grandeza; sem escolha, as do campo."""
    return _CASAS_ATIVAS.get(nome_grandeza, padrao) if nome_grandeza else padrao


def grandeza(nome: str) -> Grandeza:
    try:
        return GRANDEZAS[nome]
    except KeyError:
        raise ValueError(f"grandeza desconhecida: {nome}") from None


def para_interna(valor: float, nome_grandeza: str, unidade: str) -> float:
    return valor * grandeza(nome_grandeza).fator(unidade)


def de_interna(valor: float, nome_grandeza: str, unidade: str) -> float:
    return valor / grandeza(nome_grandeza).fator(unidade)


def unidade_de_apresentacao(nome_grandeza: str, perfil: str | None = None) -> str:
    """Unidade na tela. Sem perfil: a apresentação ativa (a do projeto aberto)."""
    if perfil is None:
        return _ATIVA.get(nome_grandeza, PERFIS[PERFIL_PADRAO][nome_grandeza])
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


def em_apresentacao(valor: float, nome_grandeza: str) -> float:
    """Valor interno na unidade da tela (a do projeto aberto): kN → tf no perfil TQS (item 11 da revisão de
    otimização, 27/11/2026: tf na tela, kN no cálculo)."""
    return de_interna(valor, nome_grandeza, unidade_de_apresentacao(nome_grandeza))


def formatar_grandeza(valor: float, nome_grandeza: str, casas: int = 1, com_unidade: bool = False) -> str:
    """Valor interno escrito na unidade da tela, com vírgula decimal (`formatar_numero`); `com_unidade` acrescenta a
    unidade depois de um espaço."""
    texto = formatar_numero(em_apresentacao(valor, nome_grandeza), casas)
    return f"{texto} {unidade_de_apresentacao(nome_grandeza)}" if com_unidade else texto
