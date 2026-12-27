"""Os símbolos de solda no desenho (MET.25r): um + por conjunto soldado, no ponto clicado. Sem Qt.

As telas pedem as `marcas`, desenham e acham a que está sob o cursor. O símbolo se escolhe pelo id de uma solda, como qualquer peça, e apagá-lo
desfaz todas as soldas dele (`separar`). O `ponto_clicado` leva o clique da tela ao cordão que está debaixo dele.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from estructo.aplicacoes import soldas_no_desenho as sd
from estructo.geometria import simbolo_de_solda as sb
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps

RAIO_PX = 9.0                                         # o clique no símbolo
PRENDE_PX = 16.0                                      # o clique na solda prende no cordão a até tanto
MUITAS = 8                                            # peças: acima disso, os cordões só entre a mais pesada e as outras


@dataclass(frozen=True)
class MarcaDeSolda:
    id: str                                           # a solda que dá o lugar
    ponto: tuple[float, float, float]                 # m
    soldas: frozenset[str]
    pecas: tuple[str, ...]
    obra: bool = False
    nomes: tuple[str, ...] = field(default=(), compare=False)

    @property
    def lista(self) -> str:
        return ", ".join(self.nomes[:4]) + (f" e mais {len(self.nomes) - 4}" if len(self.nomes) > 4 else "")

    @property
    def texto(self) -> str:
        return f"{'Solda de obra' if self.obra else 'Solda do conjunto'}: {self.lista}"


def marcas(edificio) -> list[MarcaDeSolda]:
    if not edificio.soldas_metalicas:
        return []
    grupos = sb.grupos(edificio.soldas_metalicas)
    todas, saida = ps.pecas(edificio), []
    for g, ponto in zip(grupos, sb.lugares(edificio, grupos)):
        pecas = tuple(i for i in dict.fromkeys(i for s in g for i in s.ids) if i in todas)
        if ponto is not None and len(pecas) > 1:
            saida.append(MarcaDeSolda(sb.dona(g).id, ponto, frozenset(s.id for s in g), pecas, all(s.uniao == ps.OBRA for s in g),
                                      tuple(todas[i][1].nome for i in pecas)))
    return saida


def na_tela(simbolos: Iterable[MarcaDeSolda], projetar: Callable, q, raio: float = RAIO_PX) -> MarcaDeSolda | None:
    """O símbolo sob o ponto `q` da tela. `projetar`: ponto do edifício → (x, y), ou None fora da vista."""
    achados = [(math.dist(p, q), k, m) for k, m in enumerate(simbolos) if (p := projetar(m.ponto)) is not None]
    d, _k, m = min(achados, default=(math.inf, 0, None))
    return m if d <= raio else None


def separar(edificio, ids: Iterable[str]):
    """Apaga os símbolos escolhidos: as peças de cada um deixam de estar soldadas e ficam no lugar. None se não há símbolo na escolha."""
    soldas = sb.soldas_do_simbolo(edificio, ids)
    if not soldas:
        return None
    dif = ps.separar(edificio, soldas)
    return cm.Diferenca(f"Apagar solda{'s' if len(soldas) > 1 else ''} e separar as peças", dif.edificio_id, alterados=dif.alterados, apagados=dif.apagados)


# --- o clique -----------------------------------------------------------------------------------------------------------
def linhas_de_contato(edificio, ids) -> list[tuple]:
    """m, os trechos ((a, b), ...) em que as peças escolhidas se tocam: onde a solda pode ficar."""
    todas = ps.pecas(edificio)
    ids = sorted((i for i in dict.fromkeys(ids) if i in todas), key=lambda i: -ps.massa(edificio, *todas[i]))
    soldas = [ps.SoldaMetalica(principal=i, secundarias=ids[k + 1:]) for k, i in enumerate(ids[:-1]) if k == 0 or len(ids) <= MUITAS]
    return [r for v in sd._vistas(edificio, soldas) for r in v.linhas]  # noqa: SLF001


def ponto_clicado(linhas, projetar: Callable, q, no_espaco: Callable, raio: float = PRENDE_PX) -> tuple | None:
    """O ponto do edifício para o clique `q` na tela: em cima do cordão, se ele está a até `raio`; senão, o próprio clique, na profundidade do
    cordão mais próximo. `no_espaco(q, referência)`: o clique levado ao plano da tela que passa pela referência. Sem cordão nenhum, None."""
    from estructo.aplicacoes.vista_de_trabalho import _distancia_ao_segmento
    achados = []
    for a, b in linhas:
        pa, pb = projetar(a), projetar(b)
        if pa is not None and pb is not None:
            d, t = _distancia_ao_segmento(q, pa, pb)
            achados.append((d, tuple(x + t * (y - x) for x, y in zip(a, b))))
    if not achados:
        return None
    d, perto = min(achados)
    return perto if d <= raio else tuple(map(float, no_espaco(q, perto)))


def onde_ficaria(edificio, ids) -> tuple | None:
    """O lugar entre peças que não se encostam: o mesmo do símbolo sem clique."""
    ids = list(ids)
    return sb.lugares(edificio, [[ps.SoldaMetalica(principal=ids[0], secundarias=ids[1:])]])[0]
