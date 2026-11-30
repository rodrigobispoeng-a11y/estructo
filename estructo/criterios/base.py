"""Critérios: tipos, validação e formatação de uma definição (núcleo do pacote `estructo.criterios`). Sem Qt.

Item 8 da revisão de otimização (24/11/2026): o núcleo saiu de `criterios.py` sem mudança; os arquivos de
`catalogo/` (um por categoria) importam daqui a `DefinicaoCriterio` e as tuplas de escopos e resultados comuns.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

ESCOPOS = ("padrão", "escritório", "edifício", "pavimento", "elemento")
ESCOPOS_SOBRESCRITA = ESCOPOS[1:]


# P.8a (regra geral do Eng. Rodrigo, 13/11/2026; PLANEJAMENTO 7.2 [v0.17]): todo valor configurável é critério, e o
# critério tem tipo. "número" usa mínimo, máximo e grandeza; "escolha" e "lista" usam `opcoes`; "sim/não" é booleano;
# "texto", "cor" (#RRGGBB) e "fonte" são textos. Os de tipo diferente de número ignoram mínimo, máximo e grandeza.
TIPOS = ("número", "escolha", "sim/não", "lista", "texto", "cor", "fonte")
_COR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


@dataclass(frozen=True)
class DefinicaoCriterio:
    chave: str
    rotulo: str
    grupo: str
    padrao: object           # float no tipo número; str, bool ou tupla nos demais
    minimo: float
    maximo: float
    grandeza: str            # grandeza de estructo.unidades
    item: str                # só o número do item/tabela, nunca o texto da norma
    escopos: tuple[str, ...]
    afeta: tuple[str, ...]   # resultados invalidados quando o critério muda
    elementos: tuple[str, ...] = ()   # categorias da Central (CATEGORIAS) em que o critério aparece
    tipo: str = "número"
    opcoes: tuple = ()                # escolha: textos; lista: valores permitidos (vazia = qualquer número ou texto)

    def __post_init__(self) -> None:
        if self.tipo not in TIPOS:
            raise ValueError(f"tipo de critério desconhecido: {self.tipo}")

    def valido(self, valor) -> bool:
        t = self.tipo
        if t == "número":
            return _numero(valor) and self.minimo <= valor <= self.maximo
        if t == "escolha":
            return isinstance(valor, str) and valor in self.opcoes
        if t == "sim/não":
            return isinstance(valor, bool)
        if t == "lista":
            if not isinstance(valor, (list, tuple)) or not valor or len(set(valor)) != len(valor):
                return False
            if self.opcoes:
                return all(any(_iguais_item(x, o) for o in self.opcoes) for x in valor)
            return all(_numero(x) or (isinstance(x, str) and x.strip()) for x in valor)
        if t == "cor":
            return isinstance(valor, str) and bool(_COR.match(valor))
        if t == "texto":
            # M.2: texto com padrão vazio é opcional (vazio = a seção não entra no memorial)
            return isinstance(valor, str) and (bool(valor.strip()) or self.padrao == "")
        return isinstance(valor, str) and bool(valor.strip())     # fonte


def _iguais_item(a, b) -> bool:
    if _numero(a) and _numero(b):
        return math.isclose(a, b, rel_tol=0, abs_tol=1e-9)
    return type(a) is type(b) and a == b


def normalizar(definicao: DefinicaoCriterio, valor):
    """Valor na forma canônica: float no número, tupla na lista; os demais como estão."""
    if definicao.tipo == "número" and _numero(valor):
        return float(valor)
    if definicao.tipo == "lista" and isinstance(valor, (list, tuple)):
        return tuple(float(x) if _numero(x) else x for x in valor)
    return valor


def iguais(definicao: DefinicaoCriterio, a, b) -> bool:
    a, b = normalizar(definicao, a), normalizar(definicao, b)
    if definicao.tipo == "número":
        return _numero(a) and _numero(b) and math.isclose(a, b, rel_tol=0, abs_tol=1e-12)
    if definicao.tipo == "lista":
        return (isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b)
                and all(_iguais_item(x, y) for x, y in zip(a, b)))
    return type(a) is type(b) and a == b


def formatar_valor(definicao: DefinicaoCriterio, valor) -> str:
    """Texto do valor na tela (vírgula decimal; listas separadas por "; ")."""
    if definicao.tipo == "sim/não":
        return "sim" if valor is True else "não" if valor is False else str(valor)
    if definicao.tipo == "lista" and isinstance(valor, (list, tuple)):
        return "; ".join(_fmt_item(x) for x in valor)
    if definicao.tipo == "número" and _numero(valor):
        from estructo.unidades import formatar_numero
        return formatar_numero(valor, 3 if valor < 10 else 0)
    return str(valor)


def _fmt_item(x) -> str:
    if _numero(x):
        from estructo.unidades import formatar_numero
        texto = formatar_numero(float(x), 3)
        return texto.rstrip("0").rstrip(",") if "," in texto else texto
    return str(x)


def ler_valor(definicao: DefinicaoCriterio, texto: str):
    """Valor a partir do texto digitado na tela; ValueError quando não serve para o critério."""
    from estructo.unidades import ler_numero
    texto = str(texto).strip()
    t = definicao.tipo
    if t == "número":
        valor = ler_numero(texto)
    elif t == "sim/não":
        if texto.lower() not in ("sim", "não", "nao"):
            raise ValueError("responda sim ou não")
        valor = texto.lower() == "sim"
    elif t == "lista":
        partes = [x.strip() for x in texto.split(";") if x.strip()]
        numericas = not definicao.opcoes or all(_numero(o) for o in definicao.opcoes)
        valor = tuple(float(ler_numero(x)) if numericas else x for x in partes)
    else:
        valor = texto
    if not definicao.valido(valor):
        raise ValueError(mensagem_invalida(definicao))
    return normalizar(definicao, valor)


def faixa_texto(definicao: DefinicaoCriterio) -> str:
    """O que o critério aceita, para a coluna Faixa da Central."""
    t = definicao.tipo
    if t == "número":
        return f"{formatar_valor(definicao, definicao.minimo)} a {formatar_valor(definicao, definicao.maximo)}"
    if t in ("escolha", "lista") and definicao.opcoes:
        return ", ".join(_fmt_item(o) for o in definicao.opcoes)
    return {"sim/não": "sim ou não", "cor": "#RRGGBB", "fonte": "nome da fonte", "lista": "lista", "texto": "texto"}[t]


def mensagem_invalida(definicao: DefinicaoCriterio) -> str:
    t = definicao.tipo
    if t == "número":
        return f"{definicao.rotulo}: valor fora da faixa {definicao.minimo:g} a {definicao.maximo:g}."
    if t == "lista":
        return (f"{definicao.rotulo}: lista vazia, com repetição ou com valor fora de {faixa_texto(definicao)}.")
    return f"{definicao.rotulo}: valor inválido (aceita {faixa_texto(definicao)})."


_TODOS = ESCOPOS_SOBRESCRITA
_DIM = ("dimensionamento de vigas", "dimensionamento de pilares", "dimensionamento de lajes")
_GLOBAL = ("análise global (esforços)", "estabilidade global (γz)")
_GRELHA = ("análise global (esforços)", "dimensionamento de lajes", "verificação de flechas")
_BLOCOS = ("dimensionamento de blocos",)
_B_ESC = ("escritório", "edifício", "elemento")
# P.6c7c: o empuxo de terra é um caso permanente montado pela Análise (D-193) e entra no dimensionamento do muro
_MUROS = ("análise global (esforços)", "dimensionamento de muros")
_ESCADAS = ("verificação de conforto das escadas",)
_ENCH_ESC = ("escritório", "edifício", "pavimento", "elemento")   # P.14: por laje, se preciso
