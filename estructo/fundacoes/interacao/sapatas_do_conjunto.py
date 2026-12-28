"""SE.3f: as sapatas em malha no modelo conjunto: tensões no solo em cada nó, com o peso da sapata e do reaterro, e recalque em cada combinação
característica. Sem Qt.

A malha dá a distribuição da tensão com molas que também tracionam. Quando parte da base levanta, a tensão da borda comprimida é maior: vale a maior entre a
da malha e a da base rígida sobre o solo que só comprime (`bases.verificar`), com a força e os momentos que a malha passa ao solo. O recalque é o da bacia
do edifício, com as vizinhas. A tensão admissível sobe 15 % com o vento como ação principal (NBR 6122:2022, 6.3.2)."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.interacao import bases, vigas_rigidez
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao


@dataclass(frozen=True)
class CasoDaSapata:
    """A sapata numa combinação característica e num modelo de molas."""
    combinacao: str
    modelo: str
    vento: bool
    n: float                              # kN no fundo, compressão positiva, com o peso da sapata e do reaterro
    mx: float                             # kN·m: ∫q·x dA e ∫q·y dA, nos eixos da base
    my: float
    maxima: float                         # kPa, nos nós da malha
    minima: float
    tracionada: float                     # fração da área com a mola tracionada
    verificacao: bases.Verificacao        # da base rígida com o solo que só comprime

    @property
    def tensao(self) -> float | None:
        """A que se compara com a admissível; None: a base não se equilibra."""
        t = self.verificacao.tensoes
        return None if t is None else max(self.maxima, t.maxima)

    @property
    def aproveitamento(self) -> float:
        return math.inf if self.tensao is None else self.tensao / self.verificacao.admissivel

    @property
    def atende(self) -> bool:
        return self.verificacao.atende and self.aproveitamento <= 1.0 + 1e-9


@dataclass(frozen=True)
class ElementoSapata:
    id: str
    nome: str
    pavimento: str
    pilares: tuple[str, ...]
    rigida: bool
    altura: float                         # m
    altura_borda: float
    peso: float                           # kN
    reaterro: float | None                # kN; None: sem a cota de apoio Df
    sondagem: str
    base: bases.Base
    solo: bases.SoloDaBase
    divisoes: tuple[int, int]
    casos: tuple[CasoDaSapata, ...]
    avisos: tuple[str, ...] = ()
    tipo: str = "Sapata"
    vigas: tuple[vigas_rigidez.VigaDeRigidez, ...] = ()

    @property
    def x(self) -> float:
        return self.base.x

    @property
    def y(self) -> float:
        return self.base.y

    @property
    def pior(self) -> CasoDaSapata:
        """O de maior tensão em relação à admissível e, entre os que tombam, o de menor carga."""
        return max(self.casos, key=lambda c: (c.aproveitamento, -c.n))

    @property
    def recalque(self) -> float:
        return max(c.verificacao.recalque for c in self.casos)

    @property
    def comprimida(self) -> float:
        """A menor fração da base comprimida; zero com tração ou com a resultante fora."""
        return min(c.verificacao.tensoes.comprimida if c.verificacao.tensoes else 0.0 for c in self.casos)

    @property
    def situacao(self) -> str:
        from estructo.fundacoes.interacao.modelo_conjunto import ATENDE
        from estructo.fundacoes.sapatas.contato import AREA_MINIMA
        faltas = []
        if self.comprimida <= 0.0:
            faltas.append("equilíbrio da base")
        else:
            if self.pior.aproveitamento > 1.0 + 1e-9:
                faltas.append("tensão no solo")
            if self.comprimida < AREA_MINIMA["característica"] - 1e-9:
                faltas.append("área comprimida")
        if any(c.verificacao.recalque > c.verificacao.limite + 1e-9 for c in self.casos):
            faltas.append("recalque")
        faltas += [f"viga {v.nome}" for v in self.vigas if v.faltas]
        return ATENDE if not faltas else "Não atende: " + (", ".join(faltas[:-1]) + " e " if len(faltas) > 1 else "") + faltas[-1]


def elementos(edificio, modelo, sapatas, com_vento) -> list[ElementoSapata]:
    """`sapatas`: [(pavimento, sapata)] com molas no pórtico. `com_vento(combinação)`."""
    from estructo.analitico.carga_concentrada_piso import sem_a_posicao
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.fundacoes.interacao import bacia
    from estructo.fundacoes.interacao.tubuloes_do_conjunto import _numero_natural
    if not sapatas or not any(c.finalidade == cb.CARACTERISTICA for c in modelo.combinacoes):
        return []
    recalques, nomes, saida = bacia.recalques_das_bases(modelo), {p.id: p.nome for p in pilares_da_fundacao(edificio)}, []
    for pav, s in sapatas:
        d, casos = next(iter(modelo._sapatas.values()))[s.id][0].dados, []
        for m in modelo.modelos:
            malha = modelo.malha_da_sapata(s.id, m)
            u, v = d.base.locais(malha.nos[malha.pilares:, :2]).T         # os eixos da malha são os do 1º lado do contorno
            sozinha = {}
            for c in (c for c in modelo.combinacoes_de(s.id) if c.finalidade == cb.CARACTERISTICA):
                q = modelo.tensoes_na_sapata(s.id, c.nome, m)
                forcas = q * malha.areas
                n, mx, my, vento = float(forcas.sum()), float(forcas @ u), float(forcas @ v), com_vento(c)
                w = sozinha[c.nome] = max(n, 0.0) / (d.base.area * malha.crv)
                sem = sem_a_posicao(c.nome)
                if (s.id, sem, m) in recalques:                            # a posição da carga concentrada que não está na bacia soma o que a base sente
                    w = recalques.get((s.id, c.nome, m), recalques[s.id, sem, m] + w - sozinha[sem])
                casos.append(CasoDaSapata(c.nome, m, vento, n, mx, my, float(q.max()), float(q.min()), float(malha.areas[q < 0.0].sum() / malha.areas.sum()),
                                          bases.verificar(d.base, d.solo, n, mx, my, w, modelo.recalque_limite, vento=vento)))
        divisoes = malha.divisoes if abs(u[1] - u[0]) > abs(v[1] - v[0]) else malha.divisoes[::-1]
        avisos = d.avisos if d.reaterro is not None else ("sem a cota de apoio Df: as tensões não contam o peso do reaterro", *d.avisos)
        if d.vigas and d.rigida:
            avisos = (*avisos, "a sapata está como rígida: as vigas de rigidez só entram com o peso; para que trabalhem, use a sapata flexível no critério da "
                               "sapata no solo")
        saida.append(ElementoSapata(s.id, s.nome, pav.nome, tuple(nomes[p] for p in d.pilares), d.rigida, float(s.altura), float(s.altura_borda), d.peso,
                                    d.reaterro, d.sondagem, d.base, d.solo, divisoes, tuple(casos), tuple(dict.fromkeys(avisos)),
                                    vigas=vigas_rigidez.dimensionar(modelo, s.id)))
    return sorted(saida, key=lambda e: _numero_natural(e.nome))


def envoltoria_dos_nos(modelo, sapata: str, combinacao: str | None = None, molas: str | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(mínima, máxima) tensão em cada nó da malha (kPa) na `combinacao` ou em todas as características, com as das etapas de montagem,
    no modelo de `molas` ou nos dois."""
    from estructo.aplicacoes import etapas_no_calculo as ec
    from estructo.fundacoes.blocos import cargas as cb
    nomes = [combinacao] if combinacao else [c.nome for c in modelo.combinacoes_de(sapata) if c.finalidade == cb.CARACTERISTICA] + [
        ec.marcada(c.nome, nome) for nome, x in modelo.etapas if any(e.id == sapata for e in x.sapatas_no_solo)
        for c in x.combinacoes_de(sapata) if c.finalidade == cb.CARACTERISTICA]
    pares = [_na_malha_final(modelo, sapata, c, m) for m in ((molas,) if molas else modelo.modelos) for c in nomes]
    return np.min([a for a, _b in pares], axis=0), np.max([b for _a, b in pares], axis=0)


def _na_malha_final(modelo, sapata: str, combinacao: str, molas: str) -> tuple[np.ndarray, np.ndarray]:
    """(mínima, máxima) da combinação nos nós da malha da estrutura acabada. A da etapa de montagem pode ser outra, porque sai dos pilares de pé: vale a
    interpolação dela no nó, com os extremos dos nós dela mais perto dele, para o pico não sumir."""
    q, da_etapa = modelo.tensoes_na_sapata(sapata, combinacao, molas), modelo._onde(combinacao)[0]
    a, b = da_etapa.malha_da_sapata(sapata, molas).locais, modelo.malha_da_sapata(sapata, molas).locais
    if a.shape == b.shape and np.allclose(a, b):
        return q, q
    us, vs = np.unique(a[:, 0]), np.unique(a[:, 1])                      # a malha é um produto de retas, varrida em u dentro de v
    por_v = np.array([np.interp(b[:, 0], us, linha) for linha in q.reshape(len(vs), len(us))])
    k = np.clip(np.searchsorted(vs, b[:, 1]) - 1, 0, len(vs) - 2)
    t, i = np.clip((b[:, 1] - vs[k]) / (vs[k + 1] - vs[k]), 0.0, 1.0), np.arange(len(b))
    minima = por_v[k, i] * (1.0 - t) + por_v[k + 1, i] * t
    maxima = minima.copy()
    perto = np.argmin(((a[:, None, :] - b[None, :, :]) ** 2).sum(axis=2), axis=1)
    np.minimum.at(minima, perto, q)
    np.maximum.at(maxima, perto, q)
    return minima, maxima


__all__ = ["CasoDaSapata", "ElementoSapata", "elementos", "envoltoria_dos_nos"]
