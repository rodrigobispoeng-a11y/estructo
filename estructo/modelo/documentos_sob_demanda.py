"""Documentos de desenho montados sob demanda (M10, D-1950, 13/12/2026). Sem Qt.

Os documentos de desenho (`estructo.desenho.documento.DocumentoDesenho`) são a maior parte de uma obra grande (OBRA-7:
509 documentos, 66 MB depois de montados, 72 % do tempo de abrir) e o modelador não os usa. Decisão do Eng. Rodrigo
na D-1950 («Sim, sob demanda»): ao abrir, cada documento fica guardado como o dicionário lido do arquivo e só é
montado (e conferido, `documento.de_dict`) quando alguém o pede: a folha, o editor, a emissão. Um documento corrompido
não recusa mais o arquivo inteiro: o erro aparece quando ele é pedido.

`ListaDocumentos` é uma `list` (o resto do programa não muda): indexar, percorrer, `in`, `index`, fatias, `pop`,
`sort` e a comparação entregam documentos montados; quem só precisa de saber se está montado, do id, ou do dicionário
para gravar usa as funções deste módulo (`itens_crus`, `id_do_item`, `montado`), que não montam nada.

O dicionário lido nunca é mudado: a montagem copia (só quando ele está dividido entre duas listas, depois de um
`deepcopy`) e solta a referência. A cópia rasa, a cópia profunda e o pickle (processos do global) levam os pendentes
sem montar.
"""
from __future__ import annotations

import copy
import threading
import weakref
from typing import Any, Iterable

_TRAVA = threading.RLock()       # a linha de leitura do arquivo e a tela podem pedir o mesmo documento

# Item 8 do 3º ranking (13/12/2026): de que `Pendente` veio cada documento montado ({id(doc): (ref fraca, pendente)}).
# A preparação das folhas (EM.9) monta os 509 documentos da OBRA-7 logo depois de abrir; sem isto o Ctrl+S e a cópia
# de recuperação seguintes refaziam o texto de todos pelo `asdict` (2,4 s), embora nenhum tenha mudado.
_ORIGENS: dict[int, tuple] = {}


class Pendente:
    """Documento lido do arquivo e ainda não montado: o dicionário como veio do JSON e o caminho para as mensagens."""
    __slots__ = ("dados", "caminho", "dividido")

    def __init__(self, dados: dict, caminho: str, dividido: bool = False) -> None:
        self.dados, self.caminho, self.dividido = dados, caminho, dividido

    @property
    def revisao(self):
        return self.dados.get("revisao") if isinstance(self.dados, dict) else None

    @property
    def id(self):
        return self.dados.get("id") if isinstance(self.dados, dict) else None

    def montar(self):
        from estructo.modelo.arquivo_provisorio import _documento
        dados = copy.deepcopy(self.dados) if self.dividido else self.dados
        return _documento(dados, self.caminho)

    def __getstate__(self):
        return (self.dados, self.caminho)

    def __setstate__(self, estado) -> None:
        self.dados, self.caminho = estado
        self.dividido = False

    def __repr__(self) -> str:
        return f"Pendente({self.caminho}, id={self.id!r})"


def _restaurar(itens: list) -> "ListaDocumentos":
    lista = ListaDocumentos()
    list.extend(lista, itens)
    return lista


class ListaDocumentos(list):
    """Lista de documentos em que os lidos do arquivo só se montam quando pedidos (ver o módulo)."""
    __slots__ = ()

    @classmethod
    def lidos(cls, dados: Iterable, caminho_base: str) -> "ListaDocumentos":
        lista = cls()
        list.extend(lista, (Pendente(d, f"{caminho_base}[{k}]") for k, d in enumerate(dados)))
        return lista

    # --- montagem ---------------------------------------------------------------------------------------------------
    def _montar(self, k: int):
        item = list.__getitem__(self, k)
        if type(item) is not Pendente:
            return item
        with _TRAVA:
            item = list.__getitem__(self, k)            # outra linha pode ter montado enquanto esta esperava
            if type(item) is Pendente:
                doc = item.montar()
                _lembrar_origem(doc, item)
                list.__setitem__(self, k, doc)
                item = doc
        return item

    def pendentes(self) -> int:
        return sum(1 for x in list.__iter__(self) if type(x) is Pendente)

    def montar_todos(self) -> None:
        for k in range(len(self)):
            self._montar(k)

    # --- leitura ----------------------------------------------------------------------------------------------------
    def __getitem__(self, i):
        if isinstance(i, slice):
            return [self._montar(k) for k in range(*i.indices(len(self)))]
        n = len(self)
        if i < 0:
            i += n
        if not 0 <= i < n:
            raise IndexError("list index out of range")
        return self._montar(i)

    def __iter__(self):
        k = 0
        while k < len(self):
            yield self._montar(k)
            k += 1

    def __reversed__(self):
        k = len(self) - 1
        while k >= 0:
            if k < len(self):
                yield self._montar(k)
            k -= 1

    def __contains__(self, valor) -> bool:
        if list.__contains__(self, valor):
            return True
        if not self.pendentes():
            return False
        self.montar_todos()
        return list.__contains__(self, valor)

    def index(self, valor, *args):
        try:
            return list.index(self, valor, *args)
        except ValueError:
            if not self.pendentes():
                raise
        self.montar_todos()
        return list.index(self, valor, *args)

    def count(self, valor) -> int:
        self.montar_todos()
        return list.count(self, valor)

    def remove(self, valor) -> None:
        del self[self.index(valor)]

    def pop(self, i: int = -1):
        self[i]                                           # monta antes de tirar
        return list.pop(self, i)

    def sort(self, *args, **kwargs) -> None:
        self.montar_todos()
        list.sort(self, *args, **kwargs)

    def __eq__(self, outro) -> bool:
        if not isinstance(outro, list):
            return NotImplemented
        if len(self) != len(outro):
            return False
        for k in range(len(self)):
            a, b = list.__getitem__(self, k), list.__getitem__(outro, k)
            if a is b:
                continue
            if self[k] != outro[k]:
                return False
        return True

    def __ne__(self, outro) -> bool:
        igual = self.__eq__(outro)
        return igual if igual is NotImplemented else not igual

    __hash__ = None

    def __add__(self, outro):
        return list(self) + list(outro)

    def __radd__(self, outro):
        return list(outro) + list(self)

    def __mul__(self, n):
        return list(self) * n

    __rmul__ = __mul__

    def __repr__(self) -> str:
        return f"ListaDocumentos({list.__repr__(self)})"

    # --- cópias -----------------------------------------------------------------------------------------------------
    def copy(self) -> "ListaDocumentos":
        return _restaurar(list(list.__iter__(self)))

    __copy__ = copy

    def __deepcopy__(self, memo: dict) -> "ListaDocumentos":
        nova = ListaDocumentos()
        memo[id(self)] = nova
        for item in list.__iter__(self):
            if type(item) is Pendente:
                item.dividido = True                      # o mesmo dicionário nas duas listas: montar copia antes
                list.append(nova, item)
            else:
                list.append(nova, copy.deepcopy(item, memo))
        return nova

    def __reduce_ex__(self, protocolo):
        return (_restaurar, (list(list.__iter__(self)),))


def _lembrar_origem(doc, pendente: Pendente) -> None:
    chave = id(doc)
    try:
        ref = weakref.ref(doc, lambda _r: _ORIGENS.pop(chave, None))
    except TypeError:                                     # objeto sem referência fraca: fica sem origem
        return
    _ORIGENS[chave] = (ref, pendente)


def lido_igual(doc) -> Pendente | None:
    """O `Pendente` de que `doc` foi montado, se `doc` ainda tem a revisão com que foi lido (nenhum comando mexeu nele:
    todo comando que altera um documento lhe dá revisão nova, IU.F37); None caso contrário. O texto do dicionário lido
    é então o que se grava, como se ele não tivesse sido montado (M10)."""
    origem = _ORIGENS.get(id(doc))
    if origem is None or origem[0]() is not doc:
        return None
    lida = origem[1].revisao
    if getattr(doc, "revisao", None) != (0 if lida is None else lida):     # sem a chave no arquivo: a do padrão, 0
        return None
    return origem[1]


# --- acesso sem montar ----------------------------------------------------------------------------------------------
def itens_crus(documentos: Iterable) -> list:
    """Os itens da lista como estão: documentos montados e `Pendente`s (lista comum: a própria lista)."""
    if isinstance(documentos, ListaDocumentos):
        return list(list.__iter__(documentos))
    return list(documentos)


def montado(item: Any) -> bool:
    return type(item) is not Pendente


def id_do_item(item: Any):
    return getattr(item, "id", None)


def campos(documentos: Iterable, *nomes: str) -> list[tuple]:
    """Os campos simples de cada documento, sem montar os pendentes (MET.22f: a conta da metálica montava os 227 da obra para ler a escala)."""
    return [tuple(x.dados.get(n) for n in nomes) if type(x) is Pendente else tuple(getattr(x, n) for n in nomes) for x in itens_crus(documentos)]


class _PorId:
    """EM.15 (14/12/2026): `{d.id: d for d in documentos}` sem montar os pendentes: só o documento pedido se monta.
    A 1ª folha montada (tela ou processo da emissão) montava os 509 documentos da OBRA-7 para achar os dela."""
    __slots__ = ("_lista", "_lugar")

    def __init__(self, lista) -> None:
        self._lista = lista
        self._lugar = {}
        for k, item in enumerate(itens_crus(lista)):
            self._lugar[id_do_item(item)] = k            # como o dicionário: o último do mesmo id vale

    def __contains__(self, chave) -> bool:
        return chave in self._lugar

    def __getitem__(self, chave):
        return self._lista[self._lugar[chave]]

    def get(self, chave, padrao=None):
        k = self._lugar.get(chave)
        return padrao if k is None else self._lista[k]

    def __len__(self) -> int:
        return len(self._lugar)

    def __iter__(self):
        return iter(self._lugar)

    def keys(self):
        return self._lugar.keys()

    def values(self):
        return [self._lista[k] for k in self._lugar.values()]

    def items(self):
        return [(i, self._lista[k]) for i, k in self._lugar.items()]


def por_id(documentos):
    """Os documentos pelo id, montando só os pedidos (`_PorId`); numa lista comum, o dicionário."""
    if isinstance(documentos, ListaDocumentos):
        return _PorId(documentos)
    return {d.id: d for d in documentos}


def ids_dos_documentos(documentos: Iterable) -> set:
    """Os ids dos documentos sem montar os pendentes."""
    return {id_do_item(x) for x in itens_crus(documentos)}


def pendentes_no_projeto(projeto) -> int:
    return sum(e.documentos.pendentes() for e in getattr(projeto, "edificios", ())
               if isinstance(e.documentos, ListaDocumentos))



def campo_do_item(item: Any, nome: str, padrao=None):
    """Um campo do documento sem montá-lo (o pendente lê do dicionário lido)."""
    if type(item) is Pendente:
        return item.dados.get(nome, padrao) if isinstance(item.dados, dict) else padrao
    return getattr(item, nome, padrao)


def documentos_onde(documentos, nome: str, teste) -> list:
    """Os documentos cujo campo `nome` passa no `teste`, montando só esses (os outros pendentes continuam pendentes)."""
    crus = itens_crus(documentos)
    return [documentos[k] for k, x in enumerate(crus) if teste(campo_do_item(x, nome))]
