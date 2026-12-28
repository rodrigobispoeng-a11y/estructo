"""MET.40: a caixa cinza que representa a ligação no 3D, como no Advance Steel (pedido do Eng. Rodrigo de 27/12/2026). Sem Qt.

A caixa envolve as chapas, os parafusos e os chumbadores que a macro criou, com uma folga, e acompanha a inclinação deles. Não é peça do modelo: sai da
geometria a cada consulta e não vai para pranchas, listas, IFC nem DXF.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product

import numpy as np

from estructo.aplicacoes import soldas_no_desenho as sd
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria.guardados import Guardados
from estructo.modelo import ligacoes_modelo as lm

FOLGA = 0.03                     # m, das peças às arestas
MINIMO_PX = 36.0                 # tamanho da caixa na tela a partir do qual o clique a pega: de longe, ele é do perfil
CABECA_E_PORCA = 0.05            # m, do lugar do parafuso à ponta dele, para cada lado
_FEITAS = Guardados(1 << 13)      # MET.40b: a cada comando só a ligação que mudou se refaz
_CANTOS = np.array(list(product((0, 1), repeat=3)))
_ARESTAS = [(i, j) for i in range(8) for j in range(i + 1, 8) if np.abs(_CANTOS[i] - _CANTOS[j]).sum() == 1]


@dataclass(frozen=True)
class Caixa:
    ligacao: str                 # o id
    nome: str
    pecas: tuple[str, ...]       # as chapas e os grupos de parafusos da ligação
    arestas: tuple               # m: as 12, ((a, b), ...); as três primeiras saem do mesmo canto

    def perto(self, ponto, folga: float) -> bool:
        """O ponto do edifício dentro da caixa, ou a até `folga` (m) das faces dela."""
        canto, *pontas = np.array([self.arestas[0][0], *(b for _a, b in self.arestas[:3])], float)
        for eixo in pontas - canto:
            medida = float(np.linalg.norm(eixo))
            if not -folga <= float((np.array(ponto, float) - canto) @ eixo) / medida <= medida + folga:
                return False
        return True


def das_pecas(edificio, ids) -> list[Caixa]:
    """As caixas das ligações a que pertence alguma das chapas, parafusos ou soldas de `ids`. `ids` também aceita o id da própria ligação."""
    ids = frozenset(ids)
    alvo = [x for x in edificio.ligacoes_metalicas if x.id in ids or not ids.isdisjoint(x.criadas.values())] if ids else []
    if not alvo:
        return []
    chapas = {c.id: c for c in edificio.chapas_metalicas}
    parafusos = {g.id: g for g in edificio.parafusos_metalicos}
    return [c for x in alvo if (c := _caixa(edificio, x, chapas, parafusos)) is not None]


def _caixa(edificio, x: lm.LigacaoMetalica, chapas: dict, parafusos: dict) -> Caixa | None:
    minhas = [chapas[i] for i in x.criadas.values() if i in chapas]
    grupos = [parafusos[i] for i in x.criadas.values() if i in parafusos]
    if minhas or grupos:
        return _FEITAS((x.id, x.nome, repr((minhas, grupos))), lambda: _em_volta(x, minhas, grupos, []))
    return _em_volta(x, [], [], [np.array(s.linhas, float).reshape(-1, 3) for s in sd.da_ligacao(edificio, x)])       # a viga soldada direto: só tem solda


def _em_volta(x: lm.LigacaoMetalica, minhas: list, grupos: list, pontos: list) -> Caixa | None:
    prismas = [q for c in minhas for q in pa.trechos_da_chapa(c)]
    pontos = pontos + [f for q in prismas for f in q.faces]
    grossa = max((c.espessura for c in minhas), default=0.0) / 1000.0
    for g in grupos:
        lugares, d = np.array(g.lugares, float).reshape(-1, 3), np.array(g.direcao, float)
        antes = depois = CABECA_E_PORCA
        if g.chumbador:                                      # o lugar é na chapa; a haste desce no concreto e a rosca sobra em cima
            antes, depois = (pa.rosca_do_chumbador(g, 0.0) - g.graute) / 1000.0, grossa + (g.graute + g.embutimento) / 1000.0
        pontos += [lugares - antes * d, lugares + depois * d]
    if not pontos:
        return None
    p = np.vstack(pontos)
    caixas = []
    for R in (*(q.R for q in prismas), np.eye(3)):           # a menor, nos eixos de alguma das chapas: a do joelho inclinado sai inclinada
        local = p @ R
        lo, hi = local.min(0) - FOLGA, local.max(0) + FOLGA
        caixas.append((round(float(np.prod(hi - lo)), 6), len(caixas), (lo + _CANTOS * (hi - lo)) @ R.T))
    cantos = [tuple(c) for c in min(caixas, key=lambda c: c[:2])[2].tolist()]
    return Caixa(x.id, x.nome, tuple(c.id for c in (*minhas, *grupos)), tuple((cantos[i], cantos[j]) for i, j in _ARESTAS))


def no_ponto(caixas, na_tela, q, raio: float) -> Caixa | None:
    """A caixa com uma aresta a até `raio` do ponto `q` da tela. `na_tela`: ponto do edifício → (x, y). A que só tem solda não tem o que escolher."""
    from estructo.aplicacoes.vista_de_trabalho import _distancia_ao_segmento
    achados = []
    for k, c in enumerate(caixas):
        arestas = [(na_tela(a), na_tela(b)) for a, b in c.arestas]
        if c.pecas and np.ptp(np.array(arestas).reshape(-1, 2), axis=0).max() >= MINIMO_PX:
            achados.append((min(_distancia_ao_segmento(q, a, b)[0] for a, b in arestas), k))
    return caixas[min(achados)[1]] if achados and min(achados)[0] <= raio else None


class SobOCursor:
    """As caixas de todas as ligações, para o mouse que passa. Montadas no primeiro uso; `esquecer` a cada mudança do modelo."""

    def __init__(self) -> None:
        self.esquecer()

    def esquecer(self) -> None:
        self._de = self._caixas = None

    def achar(self, edificio, projetar, q, raio: float) -> list[Caixa]:
        """As que cobrem o ponto `q` da tela, a menor primeiro. `projetar`: matriz n × 3 do edifício → n × 2 da tela (NaN atrás do olho)."""
        if self._de is not edificio:
            self._de, self._caixas = edificio, das_pecas(edificio, [x.id for x in edificio.ligacoes_metalicas])
            self._pontos = np.array([c.arestas for c in self._caixas], float).reshape(-1, 3)
        if not self._caixas:
            return []
        from shapely.geometry import MultiPoint, Point
        tela, q = np.asarray(projetar(self._pontos)).reshape(len(self._caixas), -1, 2), np.array(q, float)
        lo, hi = tela.min(1), tela.max(1)
        achadas = np.flatnonzero(((lo - raio <= q) & (q <= hi + raio)).all(1))
        achadas = [k for k in achadas if MultiPoint(tela[k]).convex_hull.distance(Point(q)) <= raio]
        return [self._caixas[k] for k in sorted(achadas, key=lambda k: float(np.prod(hi[k] - lo[k])))]
