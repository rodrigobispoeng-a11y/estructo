"""A numeração das peças de aço, guardada no projeto (AS.2, pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

Enquanto a obra não é numerada, `aco.fabricacao` dá as marcas pela geometria a cada geração. O comando «Numerar» guarda a marca, a forma e as
peças de cada uma: dali em diante, mudar, criar ou apagar uma peça não troca a marca das outras, e número que já saiu numa prancha não volta
para outra peça (D-3490). Quem resolve as marcas guardadas contra o modelo de agora é `aco.numeracao`.
"""
from __future__ import annotations

import copy
from collections.abc import Iterable
from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id

PECA, CHAPA = "Peça", "Chapa"
CLASSES = (PECA, CHAPA)
SEPARADOR = "#"                  # «id#2»: o segundo trecho do pilar ou da viga; «id#2/TP1»: a primeira chapa de topo dele


@dataclass
class MarcaFixa:
    marca: str = ""
    classe: str = PECA                                # peça que sai da fábrica, ou chapa
    forma: str = ""                                   # o resumo da geometria ao numerar
    pecas: list[str] = field(default_factory=list)    # onde a marca estava; vazia: a marca saiu do modelo e o número não se usa de novo
    ficha: dict = field(default_factory=dict)         # `aco.comparar_pecas.ficha` ao numerar, para dizer o que mudou


@dataclass
class NumeracaoMetalica:
    """Uma por edifício (`Edificio.numeracao_metalica` tem zero ou uma)."""
    marcas: list[MarcaFixa] = field(default_factory=list)
    principais: list[str] = field(default_factory=list)       # as peças escolhidas como principal do conjunto delas
    revisao: int = 0
    id: str = field(default_factory=_novo_id)

    @property
    def nome(self) -> str:
        return "Marcas das peças"


def da(edificio) -> NumeracaoMetalica | None:
    lista = getattr(edificio, "numeracao_metalica", None)
    return lista[0] if lista else None


def principais(edificio) -> frozenset[str]:
    n = da(edificio)
    return frozenset(n.principais) if n is not None else frozenset()


# --- comandos -----------------------------------------------------------------------------------------------------------
def guardar(edificio, descricao: str, **campos):
    """A diferença que muda a numeração do edifício, criando-a se ainda não há."""
    from estructo.modelo import comandos as cm
    antes = da(edificio)
    nova = copy.deepcopy(antes) if antes is not None else NumeracaoMetalica()
    for nome, valor in campos.items():
        setattr(nova, nome, valor)
    if antes is None:
        return cm.Diferenca(descricao, edificio.id, criados=(cm.Entrada(nova.id, "NumeracaoMetalica", "", 0, nova),))
    if nova == antes:
        raise cm.ComandoRecusado("nada mudou")
    return cm.Diferenca(descricao, edificio.id, alterados=(cm.Entrada(nova.id, "NumeracaoMetalica", "", antes=copy.deepcopy(antes), depois=nova),))


def escolher_principal(edificio, *ids: str):
    """Cada peça passa a mandar no conjunto dela: dá a função, a marca e os eixos do desenho (D-3492)."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import pecas_soldadas as ps
    pecas, n = ps.pecas(edificio), da(edificio)
    escolhidas = list(n.principais) if n is not None else []
    nomes = []
    for ident in ids:
        conjunto = ps.conjunto_da(edificio, ident)
        if conjunto is None:
            raise cm.ComandoRecusado("a peça não está soldada em nenhum conjunto de fábrica")
        if conjunto.principal != ident:
            escolhidas = [*(i for i in escolhidas if i not in conjunto.ids), ident]
            nomes.append(pecas[ident][1].nome)
    if not nomes:
        raise cm.ComandoRecusado(", ".join(pecas[i][1].nome for i in ids) + " já é a peça principal do conjunto")
    return guardar(edificio, f"Peça principal: {', '.join(nomes[:3])}{f' e mais {len(nomes) - 3}' if len(nomes) > 3 else ''}", principais=escolhidas)


# --- arquivo, cópia e validação -----------------------------------------------------------------------------------------
def trocar_ids(n: NumeracaoMetalica, mapa: dict[str, str]) -> None:
    def nova(chave: str) -> str:
        fim = min((k for k in (chave.find(SEPARADOR), chave.find("/")) if k >= 0), default=len(chave))
        return mapa.get(chave[:fim], chave[:fim]) + chave[fim:]
    n.principais = [mapa.get(i, i) for i in n.principais]
    for m in n.marcas:
        m.pecas = [nova(c) for c in m.pecas]


def construir_numeracao(dados: dict, construir) -> NumeracaoMetalica:
    dados = dict(dados)
    if isinstance(dados.get("marcas"), list):
        dados["marcas"] = [construir(MarcaFixa, m, "marca") for m in dados["marcas"]]
    return construir(NumeracaoMetalica, dados, "numeração das peças")


def _textos(x) -> bool:
    return isinstance(x, list) and all(isinstance(i, str) and i for i in x)


def validar_numeracao(lista: Iterable[NumeracaoMetalica]) -> list[str]:
    lista = list(lista)
    erros = ["mais de uma numeração das peças de aço."] if len(lista) > 1 else []
    for n in lista:
        vistas = set()
        if not _textos(n.principais):
            erros.append("numeração das peças: peça principal inválida.")
        for m in n.marcas:
            if not isinstance(m.marca, str) or not m.marca.strip() or m.classe not in CLASSES or not _textos(m.pecas) or not isinstance(m.ficha, dict):
                erros.append(f"numeração das peças: marca inválida ({m.marca or 'sem nome'}).")
            elif (m.classe, m.marca) in vistas:
                erros.append(f"numeração das peças: marca repetida ({m.marca}).")
            vistas.add((m.classe, m.marca))
    return erros
