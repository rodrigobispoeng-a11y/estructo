"""Estilo «Unifilar» do 3D (IU.EX3, pedido do Eng. Rodrigo de 29/12/2026): cada peça de aço pela linha dela, com os nós e os apoios. Sem Qt e sem VTK.

A linha é a do cálculo, a mesma da vista de trabalho (`aplicacoes.vista_de_trabalho.pecas`). O concreto, as chapas e os parafusos ficam como são.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.aplicacoes import estrutura_3d as e3
from estructo.estilo3d import TIPOS_DE_BARRA
from estructo.geometria.solidos import e_de_aco
from estructo.modelo import nos_metalicos as nm

Ponto3 = tuple[float, float, float]
APOIO = 0.20                                         # m: meia largura do símbolo


@dataclass(frozen=True)
class Unifilar:
    linhas: tuple[tuple[object, tuple[Ponto3, ...]], ...] = ()     # (sólido da peça, vértices da linha)
    nos: tuple[tuple[Ponto3, frozenset[str]], ...] = ()            # (ponto, ids das peças que chegam)
    apoios: tuple[tuple[Ponto3, str, frozenset[str]], ...] = ()    # (ponto, vínculo, ids)

    @property
    def ids(self) -> frozenset[str]:
        return frozenset(s.elemento_id for s, _linha in self.linhas)


def vira_linha(solido) -> bool:
    """O sólido de perfil de aço: num pilar misto, só os lances em perfil."""
    return solido.tipo in TIPOS_DE_BARRA and (solido.tipo == "Barra metálica" or e_de_aco(solido))


def do_edificio(edificio, solidos: dict[str, list], com_nos: bool = True) -> Unifilar:
    """`solidos`: elemento → sólidos dele na cena. Cada trecho fica com o sólido mais perto do meio dele, que dá o pavimento, a cor e o que está oculto."""
    from estructo.modelo.layers_modelo import do_aco
    aco = do_aco(edificio)
    if not aco:
        return Unifilar()
    e = e3.estrutura(edificio, com_perfis=False)
    linhas = []
    for x in e.pecas:
        candidatos = [s for s in solidos.get(x.peca.id, ()) if vira_linha(s)] if x.peca.id in aco and x.peca.barra_de_aco else ()
        if candidatos:
            meio = x.peca.em(0.5)
            linhas.append((min(candidatos, key=lambda s: _distancia(meio, s.caixa)), x.peca.linha))
    if not com_nos:
        return Unifilar(tuple(linhas))
    ids, nos, apoios = {s.elemento_id for s, _linha in linhas}, [], []
    for k, n in enumerate(e.nos):
        chegam = frozenset(n.pecas)
        if chegam and not chegam & ids or not chegam and n.guardado is None:
            continue
        nos.append((n.ponto, chegam))
        vinculo = n.guardado.vinculo if n.guardado is not None else nm.AUTOMATICO
        if vinculo == nm.AUTOMATICO and k in e.apoiam:
            vinculo = nm.ENGASTADO
        if vinculo not in (nm.AUTOMATICO, nm.LIVRE):
            apoios.append((n.ponto, vinculo, chegam))
    return Unifilar(tuple(linhas), tuple(nos), tuple(apoios))


def _distancia(p, caixa) -> float:
    return sum(max(caixa[i] - p[i], p[i] - caixa[i + 3], 0.0) ** 2 for i in range(3))


def simbolo(ponto, vinculo: str) -> list[tuple[Ponto3, Ponto3]]:
    """As linhas do apoio, abaixo do nó: placa hachurada no engaste, pirâmide na articulação, octaedro no personalizado."""
    x, y, z = ponto
    r = APOIO
    cantos = [(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)]

    def quadro(cota):
        return [((*cantos[i], cota), (*cantos[(i + 1) % 4], cota)) for i in range(4)]
    if vinculo == nm.ARTICULADO:
        return [*quadro(z - 1.5 * r), *(((x, y, z), (*c, z - 1.5 * r)) for c in cantos)]
    if vinculo == nm.OUTRO:
        return [*quadro(z - r), *((topo, (*c, z - r)) for topo in ((x, y, z), (x, y, z - 2 * r)) for c in cantos)]
    passos = np.linspace(-r, r, 5).tolist()
    return [*quadro(z), *(((x + d, y + s, z), (x + d - r / 2, y + s, z - r / 2)) for s in (-r, r) for d in passos),
            *(((x + s, y + d, z), (x + s, y + d - r / 2, z - r / 2)) for s in (-r, r) for d in passos)]
