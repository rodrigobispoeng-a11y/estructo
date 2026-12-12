"""Assinatura rasa de objetos do modelo, para guardar contas pelo valor entre comandos (MS.3, 11/12/2026, modelador
sem travar). Sem Qt.

A assinatura de um objeto é a tupla dos valores dos campos (menos `revisao`, que `marcar_revisao` troca a cada comando)
mais uma cópia rasa de cada lista e de cada dicionário que é valor de campo. Duas assinaturas iguais (`==`) = mesmos
valores para quem lê o objeto, com a mesma premissa do `comandos._retrato` (I4): toda alteração do modelo passa pelos
comandos de domínio, e `comandos.aplicar` grava no elemento alterado uma cópia funda de cada campo (lista nova), de modo
que uma mudança lá dentro aparece como lista diferente. Uma conta guardada pela assinatura dá o mesmo resultado que
refazê-la, porque a comparação é pelo valor (não pela identidade): o resultado guardado só volta quando os valores lidos
são iguais."""
from __future__ import annotations

from dataclasses import fields
from operator import attrgetter
from typing import Any, Callable

_LEITORES: dict[type, Callable[[Any], tuple]] = {}


def leitor(classe: type) -> Callable[[Any], tuple]:
    """Os valores dos campos (menos `revisao`) de um objeto da classe, numa tupla, lidos em C (`attrgetter`)."""
    ler = _LEITORES.get(classe)
    if ler is None:
        nomes = tuple(f.name for f in fields(classe) if f.name != "revisao")
        if len(nomes) > 1:
            ler = attrgetter(*nomes)
        elif nomes:
            um = attrgetter(nomes[0])
            ler = lambda obj: (um(obj),)        # noqa: E731
        else:
            ler = lambda obj: ()                # noqa: E731
        _LEITORES[classe] = ler
    return ler


# MS.5b (12/12/2026, modelador sem travar): dentro de `consistencia_planta.memorizado` (uma validação, com o modelo
# parado) a assinatura de cada objeto sai uma vez: as chaves das plantas pediam a dos mesmos pilares em cada planta
# (7,4 mil assinaturas por validação no OBRA-7 para ~3 mil objetos). {id(obj): (obj, assinatura)}; o objeto guardado
# impede que o endereço seja reaproveitado por outro enquanto a rodada vale.
_RODADA: dict | None = None


def assinatura(obj) -> tuple:
    """(classe, valores dos campos, cópias rasas das listas e dicionários dos campos)."""
    rodada = _RODADA
    if rodada is not None:
        guardada = rodada.get(id(obj))
        if guardada is not None and guardada[0] is obj:
            return guardada[1]
    classe = type(obj)
    valores = (_LEITORES.get(classe) or leitor(classe))(obj)
    saida = classe, valores, tuple([tuple(v) if type(v) is list else tuple(v.items()) for v in valores
                                    if type(v) is list or type(v) is dict])
    fundos = _FUNDOS.get(classe.__name__)
    if fundos:                       # os valores dos objetos dessas listas, que a tela muda no lugar
        saida = (*saida, tuple(tuple(map(assinatura, getattr(obj, campo, None) or ())) for campo in fundos))
    if rodada is not None:
        anterior = _ULTIMAS.get(id(obj))
        if anterior is not None and anterior[0] is obj and anterior[1] == saida:
            saida = anterior[1]
        else:
            if len(_ULTIMAS) >= _MAXIMO_ULTIMAS:
                _ULTIMAS.clear()
            _ULTIMAS[id(obj)] = (obj, saida)
        rodada[id(obj)] = (obj, saida)
    return saida


# MS.5c (12/12/2026): listas cujos objetos a tela muda no lugar, fora do `Historico` (Propriedades › seção do pilar
# por planta: `elementos.alterar_secao` troca `b`/`h` do lance e registra a alteração do projeto). A cópia rasa da
# lista guarda os mesmos objetos e não via a mudança (a cota paramétrica do P1 ficava com a medida antiga); a
# assinatura desses elementos leva também a de cada objeto da lista
_FUNDOS = {"Pilar": ("lances",)}


# MS.5b: a assinatura igual à da rodada anterior volta como o MESMO objeto (a tupla antiga), para as memórias pelo valor
# compararem pela identidade (`==` de tuplas confere a identidade antes, em C) em vez de campo a campo, em cada planta
# por onde o objeto passa. A tupla devolvida é igual (`==`) à que sairia: o resultado de quem compara é o mesmo.
_ULTIMAS: dict = {}
_MAXIMO_ULTIMAS = 200_000


def escalares_das_plantas(edificio) -> tuple:
    """`escalares` de cada pavimento do edifício, numa tupla; dentro de uma rodada, a mesma tupla para todos que pedem e
    a da rodada anterior quando os valores são os mesmos (comparações pela identidade, ver `_ULTIMAS`)."""
    rodada = _RODADA
    chave = ("plantas", id(edificio))
    if rodada is not None:
        guardada = rodada.get(chave)
        if guardada is not None and guardada[0] is edificio:
            return guardada[1]
    saida = tuple(map(escalares, edificio.pavimentos))
    if rodada is not None:
        anterior = _ULTIMAS.get(chave)
        if anterior is not None and anterior[0] is edificio and anterior[1] == saida:
            saida = anterior[1]
        else:
            _ULTIMAS[chave] = (edificio, saida)
        rodada[chave] = (edificio, saida)
    return saida


def assinaturas(objetos) -> tuple:
    return tuple(map(assinatura, objetos))


def escalares(obj) -> tuple:
    """Os valores dos campos que não são lista nem dicionário (os do próprio objeto, sem os elementos de dentro)."""
    classe = type(obj)
    return (classe, tuple(v for v in (_LEITORES.get(classe) or leitor(classe))(obj)
                          if type(v) is not list and type(v) is not dict))


class MemoPeloValor:
    """Resultados guardados por lugar (ex.: o id da planta) e pela chave de valor do que a conta leu: os dois últimos
    valores de cada lugar, para o desfazer e o refazer (que voltam ao valor de antes) acharem a conta pronta. A chave
    é conferida por `==`: o resultado só volta para os mesmos valores."""

    def __init__(self, por_lugar: int = 2, maximo: int = 200_000) -> None:
        self._dados: dict = {}
        self._por_lugar = por_lugar
        self._maximo = maximo

    def achar(self, lugar, chave):
        """(True, resultado) se a chave já foi vista neste lugar; senão (False, None)."""
        guardados = self._dados.get(lugar, ())
        for k, (guardada, resultado) in enumerate(guardados):
            if guardada == chave:
                if k:                       # o achado passa à frente: o mais antigo é o que sai
                    self._dados[lugar] = (guardados[k],) + guardados[:k] + guardados[k + 1:]
                return True, resultado
        return False, None

    def guardar(self, lugar, chave, resultado) -> None:
        if len(self._dados) >= self._maximo:
            self._dados.clear()
        anteriores = self._dados.get(lugar, ())
        self._dados[lugar] = ((chave, resultado),) + anteriores[: self._por_lugar - 1]

    def esquecer(self, manter=None) -> None:
        """Esvazia (ou só tira os lugares fora de `manter`)."""
        if manter is None:
            self._dados.clear()
        else:
            for lugar in [x for x in self._dados if x not in manter]:
                del self._dados[lugar]

    def __len__(self) -> int:
        return len(self._dados)
