"""IU.TM1 (pedido do Eng. Rodrigo, 25/12/2026: «crie ferramentas iguais aos do tekla para modelagem e edição de
propriedades»): conjuntos de propriedades guardados por nome, e as propriedades copiadas de uma peça. Sem Qt.

Um conjunto leva os valores escolhidos no painel (unidades internas) e o tipo da peça de origem. Carregar preenche o
painel da seleção; nada muda no modelo até Aplicar. O título e o lugar da peça nunca entram (`propriedades.DA_PECA`), nem
o que aponta para um pavimento do projeto. Ficam por usuário (`estructo_ui.preferencias`) e valem em todos os projetos.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any, Iterable

from estructo.propriedades import DA_PECA, ESCOLHA, NUMERO, DescricaoObjeto, Propriedade

FORMATO = "estructo-conjuntos-de-propriedades"
VERSAO = 1


class ConjuntosInvalidos(ValueError):
    pass


@dataclass(frozen=True)
class Conjunto:
    nome: str
    tipo: str
    valores: dict[str, Any] = field(default_factory=dict)


def guardavel(p: Propriedade) -> bool:
    """A propriedade serve a outras peças e a outros projetos."""
    return p.editavel and p.chave not in DA_PECA and not p.chave.endswith(("pavimento_id", "_pavimento"))


def recusa(p: Propriedade, valor: Any) -> str:
    """Por que o valor não serve na propriedade («» = serve). Limites e obrigatório como no campo da tela."""
    if valor is None:
        return "" if p.tipo == NUMERO and not p.obrigatorio else "sem valor"
    if p.tipo == NUMERO:
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            return "não é número"
        if p.minimo is not None and (valor < p.minimo or (valor == p.minimo and not p.minimo_inclusivo)):
            return "abaixo do mínimo"
        if p.maximo is not None and valor > p.maximo:
            return "acima do máximo"
        return ""
    if p.tipo == ESCOLHA:
        return "" if any(type(d) is type(valor) and d == valor for _r, d in p.opcoes) else "fora das opções"
    return "" if isinstance(valor, str) and (valor.strip() or not p.obrigatorio) else "sem valor"


def para_descricao(conjunto: Conjunto, descricao: DescricaoObjeto) -> dict[str, Any]:
    """Os valores do conjunto que a seleção tem, na ordem dos campos dela. Noutro tipo de peça, só o que
    `propriedades.descricao_comum` junta (mesmo sentido): a origem é conferida por quem chama."""
    return {p.chave: conjunto.valores[p.chave] for p in descricao.propriedades
            if p.chave in conjunto.valores and guardavel(p)}


def com(conjuntos: Iterable[Conjunto], novo: Conjunto) -> list[Conjunto]:
    """A lista com o conjunto novo no lugar do de mesmo nome e tipo, em ordem de nome."""
    return sorted([*sem(conjuntos, novo.nome, novo.tipo), novo], key=lambda c: (c.tipo, c.nome.casefold()))


def sem(conjuntos: Iterable[Conjunto], nome: str, tipo: str) -> list[Conjunto]:
    return [c for c in conjuntos if (c.nome.casefold(), c.tipo) != (nome.casefold(), tipo)]


def para_texto(conjuntos: Iterable[Conjunto]) -> str:
    return json.dumps({"formato": FORMATO, "versao": VERSAO,
                       "conjuntos": [{"nome": c.nome, "tipo": c.tipo, "valores": c.valores} for c in conjuntos]},
                      ensure_ascii=False, allow_nan=False)


def ler_texto(texto: str) -> list[Conjunto]:
    try:
        dados = json.loads(texto)
        if dados["formato"] != FORMATO or dados["versao"] != VERSAO:
            raise ConjuntosInvalidos("formato desconhecido")
        lidos = [Conjunto(c["nome"], c["tipo"], dict(c["valores"])) for c in dados["conjuntos"]]
    except ConjuntosInvalidos:
        raise
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as erro:
        raise ConjuntosInvalidos(str(erro)) from erro
    for c in lidos:
        if not isinstance(c.nome, str) or not c.nome.strip() or not isinstance(c.tipo, str):
            raise ConjuntosInvalidos("conjunto sem nome ou tipo")
        for chave, v in c.valores.items():
            if not (v is None or isinstance(v, (bool, int, str)) or (isinstance(v, float) and math.isfinite(v))):
                raise ConjuntosInvalidos(f"{c.nome}: valor inválido em {chave}")
    return lidos
