"""AS.2g: os perfis das peças já detalhadas que não são pilar, viga nem barra do modelo (treliças, terças, U e cantoneiras lidos do IFC), no 3D da tela.

Saem do detalhamento como estão no arquivo, um sólido por pavimento, à parte dos elementos: não se escolhem, não se editam e não entram na análise. A
peça do elemento apagado no programa não volta por aqui, porque o lugar dela guarda o id dele."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from threading import Lock

import numpy as np

from estructo.geometria.solidos import COR_ACO, SolidoMalha
from estructo.modelo import pecas_detalhadas as pd
from estructo.prioridade import ceder

TIPO = "Peça do IFC"
_GUARDADAS: list = []                     # [(chave, as faces da chave, os sólidos)], as duas últimas
_TRAVA = Lock()


@dataclass(frozen=True, eq=False)
class PecasSoltas(SolidoMalha):
    """`vertices`, `triangulos` e `arestas` em arrays: são milhões de números numa obra, e a igualdade é a do objeto."""
    pecas: int = field(default=0, kw_only=True)
    __eq__, __hash__ = object.__eq__, object.__hash__

    @cached_property
    def caixa(self) -> tuple[float, float, float, float, float, float]:
        return (*self.vertices.min(0).tolist(), *self.vertices.max(0).tolist())


def id_das_soltas(detalhamento) -> str:
    return f"soltas-{detalhamento.id}"


def _lugares(peca) -> list:
    return [x for x in peca.lugares if not x.elemento_id] if peca.partes and peca.partes[0].tipo == pd.PERFIL else []


def tem_soltas(edificio) -> bool:
    return any(_lugares(p) for d in getattr(edificio, "detalhamentos_metalicos", ()) for p in d.pecas)


def solidos(edificio) -> tuple[PecasSoltas, ...]:
    """Um por detalhamento e pavimento, guardados enquanto as peças e as cotas forem as mesmas."""
    listas = [(d, [(p, xs) for p in d.pecas if (xs := _lugares(p))]) for d in getattr(edificio, "detalhamentos_metalicos", ())]
    if not any(ps for _d, ps in listas):
        return ()
    niveis = sorted((p.cota, p.id) for p in edificio.pavimentos)
    faces = [x.faces for _d, ps in listas for p, _xs in ps for x in p.partes]
    chave = (tuple(niveis), tuple(map(id, faces)), tuple((d.id, tuple((x.origem, x.es, x.eu) for x in xs)) for d, ps in listas for _p, xs in ps))
    with _TRAVA:
        for guardada, _faces, saida in _GUARDADAS:
            if guardada == chave:
                return saida
    saida = tuple(s for d, ps in listas if ps for s in _montar(d, ps, niveis))              # fora da trava: a linha de fundo cede a vez à tela
    with _TRAVA:
        _GUARDADAS[:] = [*_GUARDADAS[-1:], (chave, faces, saida)]
    return saida


def _molde(peca) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """(pontos em mm, triângulos, arestas) da peça nos eixos dela, com cada ponto uma vez."""
    from estructo.aplicacoes import metalica_3d as m3
    from estructo.aplicacoes import metalica_cena as mc
    malha = m3._Malha()
    for x in peca.partes:
        if x.faces:
            c = mc.corpo_detalhado(x)
            malha.corpo(c, m3._triangulos(c))
    if not malha.t:
        return None
    pontos, onde = np.unique(np.round(np.vstack(malha.v), 2), axis=0, return_inverse=True)
    onde = onde.reshape(-1)
    arestas = np.unique(np.sort(onde[np.vstack(malha.a)], 1), axis=0) if malha.a else np.zeros((0, 2), int)
    return pontos, onde[np.vstack(malha.t)], arestas[arestas[:, 0] != arestas[:, 1]]


def _montar(d, pecas, niveis) -> list[PecasSoltas]:
    cotas = np.array([z for z, _i in niveis]) * 1000.0
    grupos: dict[str, list] = {}
    for p, lugares in pecas:
        ceder()
        molde = _molde(p)
        if molde is None:
            continue
        for x in lugares:
            v = molde[0] @ np.column_stack([x.es, x.eu, x.ev]).T + np.array(x.origem, float)
            meio = (v[:, 2].min() + v[:, 2].max()) / 2
            k = min(int(np.searchsorted(cotas, meio)), len(cotas) - 1)            # a treliça e a terça são do nível que elas seguram
            grupos.setdefault(niveis[k][1] if niveis else "", []).append((v, molde[1], molde[2]))
    saida = []
    for pavimento, copias in grupos.items():
        inicio = np.cumsum([0] + [len(v) for v, _t, _a in copias])
        v = np.vstack([v for v, _t, _a in copias]) / 1000.0
        (x0, y0, z0), (x1, y1, z1) = v.min(0).tolist(), v.max(0).tolist()
        ident = id_das_soltas(d)
        saida.append(PecasSoltas(f"{ident}:{pavimento}:1", ident, TIPO, pavimento, 1, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), (), z0, z1, vertices=v,
                                 triangulos=np.vstack([t + i for (_v, t, _a), i in zip(copias, inicio)]),
                                 arestas=np.vstack([a + i for (_v, _t, a), i in zip(copias, inicio)]), cor=COR_ACO, pecas=len(copias)))
    return saida
