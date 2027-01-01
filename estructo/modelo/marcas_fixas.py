"""A numeração das peças de aço, guardada no projeto (AS.2, pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

Enquanto a obra não é numerada, `aco.fabricacao` dá as marcas pela geometria a cada geração. O comando «Numerar» guarda a marca, a forma e as
peças de cada uma: dali em diante, mudar, criar ou apagar uma peça não troca a marca das outras, e número que já saiu numa prancha não volta
para outra peça (D-3490). Quem resolve as marcas guardadas contra o modelo de agora é `aco.numeracao`.
"""
from __future__ import annotations

import copy
import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id

PECA, CHAPA = "Peça", "Chapa"
PERFIL = "Perfil"                                 # AS.2w: o perfil principal de um conjunto soldado, sem o que se solda nele
NO, BASE, TORRE = "Nó", "Base", "Torre"           # AS.2b: os nomes dos detalhes típicos: «DET. 03», «BASE 01», «DETALHE 01»
CLASSES = (PECA, PERFIL, CHAPA, NO, BASE, TORRE)
_IDENT = re.compile(r"[^#/+]+")
SEPARADOR = "#"                  # «id#2»: o segundo trecho do pilar ou da viga; «id#2/TP1»: a primeira chapa de topo dele


@dataclass
class MarcaFixa:
    marca: str = ""
    classe: str = PECA                                # peça que sai da fábrica, perfil de conjunto ou chapa
    forma: str = ""                                   # o resumo da geometria ao numerar
    pecas: list[str] = field(default_factory=list)    # onde a marca estava (do nó, «id+id», em ordem); vazia: a marca saiu do modelo e o número não se usa de novo
    ficha: dict = field(default_factory=dict)         # `aco.comparar_pecas.ficha` ao numerar, para dizer o que mudou


@dataclass
class NumeracaoMetalica:
    """Uma por edifício (`Edificio.numeracao_metalica` tem zero ou uma)."""
    marcas: list[MarcaFixa] = field(default_factory=list)
    revisao: int = 0
    id: str = field(default_factory=_novo_id)

    @property
    def nome(self) -> str:
        return "Marcas das peças"


def da(edificio) -> NumeracaoMetalica | None:
    lista = getattr(edificio, "numeracao_metalica", None)
    return lista[0] if lista else None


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


# --- arquivo, cópia e validação -----------------------------------------------------------------------------------------
def trocar_ids(n: NumeracaoMetalica, mapa: dict[str, str]) -> None:
    def nova(chave: str) -> str:
        trocada = _IDENT.sub(lambda m: mapa.get(m[0], m[0]), chave)
        if "+" not in trocada:
            return trocada
        pecas, separador, vez = trocada.partition(SEPARADOR)          # o encontro de várias peças: os ids em ordem
        return "+".join(sorted(pecas.split("+"))) + separador + vez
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
        for m in n.marcas:
            if not isinstance(m.marca, str) or not m.marca.strip() or m.classe not in CLASSES or not _textos(m.pecas) or not isinstance(m.ficha, dict):
                erros.append(f"numeração das peças: marca inválida ({m.marca or 'sem nome'}).")
            elif (m.classe, m.marca) in vistas:
                erros.append(f"numeração das peças: marca repetida ({m.marca}).")
            vistas.add((m.classe, m.marca))
    return erros
