"""SE.6b2: os tubulões no modelo conjunto: carga no fundo com o peso próprio, tensões na base e recalque em cada combinação característica. Sem Qt.

O recalque é o da bacia (D-2843), com todas as fundações do edifício carregadas na mesma combinação (`com_as_vizinhas`, D-2864) e o fator do CRV do
modelo de molas. A tensão
admissível sobe 15 % com o vento como ação principal (NBR 6122:2022, 6.3.2)."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace

import numpy as np

from estructo.fundacoes import tubuloes as tb
from estructo.fundacoes.interacao import bases
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao


@dataclass(frozen=True)
class CasoDaBase:
    """A base numa combinação característica e num modelo de molas."""
    combinacao: str
    modelo: str
    vento: bool
    n: float                              # kN no fundo, compressão positiva, com o peso do tubulão
    mx: float                             # kN·m no fundo, flexão no plano xz
    my: float                             # no plano yz
    verificacao: bases.Verificacao

    @property
    def m(self) -> float:
        return math.hypot(self.mx, self.my)

    @property
    def aproveitamento(self) -> float:
        """Da tensão; infinito com tração ou com a resultante fora da base."""
        t = self.verificacao.tensoes
        return t.maxima / self.verificacao.admissivel if t else math.inf


@dataclass(frozen=True)
class ElementoTubulao:
    id: str
    nome: str
    pavimento: str
    pilares: tuple[str, ...]
    geometria: tb.Tubulao
    x: float                              # m, no edifício
    y: float
    cota: float                           # m, do topo
    boca: float                           # m, cota do terreno no furo mais próximo
    camadas: tuple                        # desse furo, em profundidade a partir da `boca`
    nivel_agua: float | None
    sondagem: str
    peso: float                           # kN
    base: bases.Base
    solo: bases.SoloDaBase
    casos: tuple[CasoDaBase, ...]
    faltas: tuple[tb.Falta, ...] = ()     # da geometria
    avisos: tuple[str, ...] = ()
    tipo: str = "Tubulão"
    sem_armadura: str = ""                # por que o fuste não se dimensiona
    topo: object = None                   # SE.6d: `topo_tubulao.Topo`; None sem a carga do pilar

    @property
    def diametro(self) -> float:
        return self.geometria.fuste

    @property
    def comprimento(self) -> float:
        return self.geometria.comprimento

    @property
    def pior(self) -> CasoDaBase:
        """O de maior tensão em relação à admissível e, entre os que tombam, o de menor carga."""
        return max(self.casos, key=lambda c: (c.aproveitamento, -c.n))

    @property
    def nk_max(self) -> float:
        return max(c.n for c in self.casos)

    @property
    def nk_min(self) -> float:
        return min(c.n for c in self.casos)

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
        if self.faltas:
            faltas.append("geometria")
        if self.topo is not None and not self.topo.atende:
            faltas.append("contato do pilar no topo")
        if self.sem_armadura:
            faltas.append("armadura do fuste")
        return ATENDE if not faltas else "Não atende: " + (", ".join(faltas[:-1]) + " e " if len(faltas) > 1 else "") + faltas[-1]


def _numero_natural(nome: str) -> tuple:
    return tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", nome) if p)


def elementos(edificio, modelo, tubuloes, dados, com_vento, fatores) -> list[ElementoTubulao]:
    """`tubuloes`: [(pavimento, tubulão)] com molas no pórtico. `dados`: {id: `DadosTubulao`}. `com_vento(combinação)`. `fatores`: {modelo: fator do CRV}."""
    from estructo.fundacoes.blocos import cargas as cb
    suas = {t.id: {c.nome: c for c in modelo.combinacoes_de(t.id) if c.finalidade == cb.CARACTERISTICA} for _pav, t in tubuloes}
    combinacoes = list({nome: c for por_nome in suas.values() for nome, c in por_nome.items()}.values())
    if not combinacoes:
        return []
    ds = [dados[t.id] for _pav, t in tubuloes]
    casos: dict[str, list[CasoDaBase]] = {t.id: [] for _pav, t in tubuloes}
    for m in modelo.modelos:
        fundos = [[modelo.no_fundo(t.id, c.nome, m) for _pav, t in tubuloes] for c in combinacoes]
        solos = [replace(d.solo, kv=d.solo.kv * fatores[m]) for d in ds]
        recalques = bases.recalques([d.base for d in ds], solos, np.array([[f[0] for f in linha] for linha in fundos]))
        for c, linha, ws in zip(combinacoes, fundos, recalques):
            vento = com_vento(c)
            for (_pav, t), d, (n, mx, my), w in zip(tubuloes, ds, linha, ws):
                if c.nome not in suas[t.id]:
                    continue
                casos[t.id].append(CasoDaBase(c.nome, m, vento, n, mx, my, bases.verificar(d.base, d.solo, n, mx, my, float(w), modelo.recalque_limite,
                                                                                         vento=vento)))
    nomes, saida = {p.id: p.nome for p in pilares_da_fundacao(edificio)}, []
    for (pav, t), d in zip(tubuloes, ds):
        perto = d.perfis[0][0]
        faltas = tb.conferir(d.geometria, manual=t.escavacao == "Manual", cabeca=max(float(t.desnivel_topo), 0.0))
        saida.append(ElementoTubulao(t.id, t.nome, pav.nome, tuple(nomes[p] for p in t.pilares if p in nomes), d.geometria, *d.planta, d.z, perto.cota_boca,
                                     tuple(perto.camadas), perto.nivel_agua, d.sondagem, d.geometria.peso, d.base, d.solo, tuple(casos[t.id]),
                                     tuple(faltas), tuple(dict.fromkeys(d.avisos))))
    return sorted(saida, key=lambda e: _numero_natural(e.nome))


def na_bacia(edificio, modelo, tubuloes) -> list:
    """SE.10b: cada tubulão como `fundacoes_rasas.Apoio` da bacia do edifício. A carga vem de `ModeloConjunto.no_fundo`, por combinação e modelo de
    molas; os avisos já saem com o tubulão."""
    from estructo.fundacoes.interacao import fundacoes_rasas as fr
    from estructo.modelo.tubuloes import circulo
    saida = []
    for pav, t in tubuloes:
        d = modelo._dados_tubuloes[t.id]
        saida.append(fr.Apoio(t.id, t.nome, fr.TUBULAO, pav.id, d.base, d.solo, {}, tuple(tuple(map(float, q)) for q in circulo(t, d.geometria.base)),
                              *fr._pilares(edificio, pav.id, t.pilares)))
    return saida


def com_as_vizinhas(modelo) -> tuple[ElementoTubulao, ...]:
    """Os tubulões do `modelo` com o recalque da bacia do edifício, que soma o que estacas, sapatas e radiers causam na base deles."""
    from estructo.analitico.carga_concentrada_piso import sem_a_posicao
    from estructo.fundacoes.interacao import bacia
    w = bacia.recalques_das_bases(modelo)

    def casos(e):
        so_tubuloes = {(c.combinacao, c.modelo): c.verificacao.recalque for c in e.casos}
        for c in e.casos:
            onde, sem = (e.id, c.combinacao, c.modelo), (sem_a_posicao(c.combinacao), c.modelo)
            r = w[onde] if onde in w else w[(e.id, *sem)] + c.verificacao.recalque - so_tubuloes[sem]      # a posição que não está na bacia
            yield replace(c, verificacao=replace(c.verificacao, recalque=r))
    return tuple(replace(e, casos=tuple(casos(e))) for e in modelo.tubuloes)


__all__ = ["CasoDaBase", "ElementoTubulao", "com_as_vizinhas", "elementos", "na_bacia"]
