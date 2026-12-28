"""AS.2n: a marca de fábrica das peças de aço escolhidas, para o painel Propriedades e o 3D. Sem Qt.

As marcas são as de `aco.fabricacao`, as mesmas das pranchas e das listas. Ler a obra inteira leva perto de um segundo numa obra grande: quem mostra lê
uma vez por estado do modelo e, a cada clique, só procura no índice.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import listas_aco as li
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.marcas_fixas import PECA
from estructo.unidades import formatar_numero

DO_ARQUIVO, PROVISORIA = "do arquivo IFC", "provisória"
SITUACAO = {nu.FIXA: "numerada", nu.MUDOU: "mudou depois de numerada", nu.SEM_MARCA: "nova, ainda sem marca guardada"}
A_REVER = (SITUACAO[nu.MUDOU], SITUACAO[nu.SEM_MARCA])
SEM_DETALHE = "sem detalhe de fabricação"
NO_TITULO = 4                                        # marcas diferentes que cabem no painel


@dataclass(frozen=True)
class Escolha:
    """O que dizer das peças que levam os elementos escolhidos."""
    marcas: tuple[tuple[str, int], ...] = ()         # (marca, quantas das escolhidas)
    detalhe: str = ""
    a_rever: bool = False
    pecas: tuple[li.Peca, ...] = ()

    @property
    def titulo(self) -> str:
        if not self.marcas:
            return "sem marca"
        textos = [m if n == 1 else f"{m} ({n})" for m, n in self.marcas[:NO_TITULO]]
        return ", ".join(textos) + (f" e mais {n}" if (n := len(self.marcas) - NO_TITULO) > 0 else "")


def _tipo(p: li.Peca) -> tuple[str, bool]:
    """(marca, é chapa solta): a chapa solta do arquivo pode ter a mesma marca de um conjunto."""
    return p.marca, p.funcao == ps.CHAPA


@dataclass(frozen=True)
class MarcasDaObra:
    por_id: dict[str, tuple[li.Peca, ...]] = field(default_factory=dict)      # elemento do modelo → as peças que o levam
    das_chapas: dict[str, str] = field(default_factory=dict)                  # chapa lançada → a marca dela, que não é a do conjunto
    iguais: Counter = field(default_factory=Counter)                          # as três por `_tipo`
    situacao: dict[tuple[str, bool], str] = field(default_factory=dict)

    def das(self, ids: Iterable[str]) -> Escolha:
        ids = sorted(ids)
        pecas = tuple({id(p): p for i in ids for p in self.por_id.get(i, ())}.values())
        if not pecas:
            return Escolha(detalhe=SEM_DETALHE)
        marcas = sorted(Counter(p.marca for p in pecas).items(), key=lambda x: nu.ordem_da_marca(x[0]))
        situacoes = list(dict.fromkeys(self.situacao.get(t, "") for t in sorted({_tipo(p) for p in pecas})))
        peso = formatar_numero(sum(p.peso for p in pecas), 1) + " kg"
        if len(pecas) == 1:
            p, n = pecas[0], self.iguais[_tipo(pecas[0])]
            partes = [f"{n} iguais na obra" if n > 1 else "única na obra", peso]
            if len(p.ids) > 1:
                partes.insert(0, f"conjunto de {p.nome}")
            if len(ids) == 1 and (chapa := self.das_chapas.get(ids[0])) and chapa != p.marca:
                partes.insert(0, f"chapa {chapa}")
        else:
            partes = [f"{len(pecas)} peças" + (", uma por trecho" if len(ids) == 1 else ""), peso + " no total"]
        a_rever = [s for s in situacoes if s in A_REVER]
        if a_rever or len(situacoes) == 1:
            partes.append((a_rever or situacoes)[0] if len(pecas) == 1 or not a_rever else "há marca a rever")
        return Escolha(tuple(marcas), " · ".join(partes), bool(a_rever), pecas)

    def iguais_a(self, pecas: Iterable[li.Peca]) -> frozenset[str]:
        """Os elementos do modelo das peças com a marca de alguma destas."""
        tipos = {_tipo(p) for p in pecas}
        return frozenset(i for i, da_barra in self.por_id.items() if any(_tipo(p) in tipos for p in da_barra))


def ler(edificio, criterios=(), f: fb.Fabricacao | None = None) -> MarcasDaObra:
    """`f`: a fabricação, se quem chama já a tem."""
    f = f or fb.fabricacao(edificio, criterios)
    todas = li.pecas(edificio, criterios, f)
    por_id: dict[str, list[li.Peca]] = {}
    for p in todas:
        for i in p.ids:
            por_id.setdefault(i, []).append(p)
    for d in edificio.detalhamentos_metalicos:       # a peça do arquivo que virou várias barras (AS.2i) está na lista só com a primeira
        for x in (x for p in d.pecas for x in p.lugares if x.outros and x.elemento_id in por_id):
            for i in x.outros:
                por_id.setdefault(i, por_id[x.elemento_id])
    n = f.numeracao
    do_modelo = {x.marca: SITUACAO[x.situacao] if n.numerada else PROVISORIA for x in n.linhas if x.classe == PECA} if n is not None else {}
    das_chapas = {i: f.chapas[c] for i, c in f.formas_do_modelo.items() if c in f.chapas}
    das_soltas = {x.marca: SITUACAO[x.situacao] if n.numerada else PROVISORIA for x in n.linhas if x.classe != PECA} if n is not None else {}
    iguais = Counter(_tipo(p) for p in todas)
    situacao = {(m, solta): (das_soltas if solta else do_modelo).get(m, DO_ARQUIVO) for m, solta in iguais}
    return MarcasDaObra({i: tuple(x) for i, x in por_id.items()}, das_chapas, iguais, situacao)
