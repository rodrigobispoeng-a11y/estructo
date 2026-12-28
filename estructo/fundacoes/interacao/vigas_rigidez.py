"""SE.3f2: as vigas de rigidez da sapata no modelo conjunto: envoltória dos esforços de ELU e a armadura necessária em cada uma. Sem Qt.

A viga é seção retangular cheia, do fundo da sapata ao topo dela, sem a contribuição da base como mesa (D-2883): flexão simples (NBR 6118:2023, 17.2 e
17.3.5) e força cortante pelo modelo I (17.4.2.2). Os esforços são os das barras dela na malha; na sapata rígida a malha não se deforma e não há esforço.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.interacao.sapata_malha import EsforcosDaViga
from estructo.vigas import cortante, flexao

D_LINHA_ALEM_DO_COBRIMENTO = 0.02         # m, estribo e meia barra longitudinal, uma camada
SEM_ESFORCO = 0.05                        # kN·m: a segunda casa em tf·m na tela


@dataclass(frozen=True)
class MomentoDaViga:
    valor: float                          # kN·m, positivo com tração embaixo; zero quando ela não traciona
    s: float                              # m, do começo da viga
    combinacao: str
    armadura: float                       # cm², a tracionada, com a mínima; zero sem tração nessa face
    comprimida: float                     # cm²


@dataclass(frozen=True)
class VigaDeRigidez:
    nome: str
    b: float                              # m
    h: float
    comprimento: float
    d: float
    inferior: MomentoDaViga
    superior: MomentoDaViga
    v: float                              # kN, em módulo
    combinacao_v: str
    vrd2: float                           # kN
    asw: float                            # cm²/m, todos os ramos, com a mínima; zero sem esforço
    s: np.ndarray                         # m, as pontas dos trechos, duas por trecho
    m_min: np.ndarray                     # kN·m, a envoltória nelas
    m_max: np.ndarray
    v_min: np.ndarray                     # kN
    v_max: np.ndarray
    faltas: tuple[str, ...]

    @property
    def tem_esforco(self) -> bool:
        return max(self.inferior.valor, -self.superior.valor) > SEM_ESFORCO

    @property
    def situacao(self) -> str:
        if not self.tem_esforco:
            return "Sem esforço"
        return "Não atende: " + " e ".join(self.faltas) if self.faltas else "Atende"


def _momento(m: np.ndarray, s: np.ndarray, nomes, sinal: float, b: float, h: float, d_linha: float, dados, faltas: list) -> MomentoDaViga:
    k, i = np.unravel_index(int(np.argmax(sinal * m)), m.shape)
    if sinal * m[k, i] <= SEM_ESFORCO:
        return MomentoDaViga(0.0, float(s[i]), "", 0.0, 0.0)
    face = "inferior" if sinal > 0 else "superior"
    try:
        r = flexao.dimensionar_md(b, h, d_linha, dados.fck, float(m[k, i]), dados.fyk)
        if not (np.isfinite(r.as_adotada) and r.ok):
            faltas.append(f"flexão com tração na face {face}")
        aco = float(r.as_adotada), float(r.as_comp)
    except (flexao.ErroEntrada, ZeroDivisionError):
        faltas.append(f"flexão com tração na face {face}")
        aco = float("inf"), 0.0
    return MomentoDaViga(float(m[k, i]), float(s[i]), nomes[k], *aco)


def dimensionar(modelo, sapata: str) -> tuple[VigaDeRigidez, ...]:
    """Das vigas da `sapata` (id), com todas as combinações de ELU nos modelos de molas."""
    from estructo.fundacoes.blocos import cargas as cb
    dados = modelo.dados_da_sapata(sapata)
    nomes = [(c.nome, m) for m in modelo.modelos for c in modelo.combinacoes_de(sapata) if c.finalidade == cb.ELU]
    if not dados.vigas or not nomes:
        return ()
    todos, saida = [(modelo.malha_da_sapata(sapata, m), modelo.deslocamentos_da_sapata(sapata, c, m)) for c, m in nomes], []
    for i, viga in enumerate(dados.vigas):
        casos = [malha.esforcos_da_viga(i, u) for malha, u in todos]
        primeiro = todos[0][0].nos[todos[0][0].barras[todos[0][0].vigas[i][0]].i, :2]
        if math.dist(primeiro, viga.inicio) > math.dist(primeiro, viga.fim):       # a malha corre no outro sentido: conta do começo da viga
            total = casos[0].s[-1, 1]
            casos = [EsforcosDaViga(total - e.s[::-1, ::-1], e.m[::-1, ::-1], -e.v[::-1]) for e in casos]
        s, m = casos[0].s.ravel(), np.array([e.m.ravel() for e in casos])
        v = np.repeat(np.array([e.v for e in casos]), 2, axis=1)
        d_linha, faltas, combs = dados.cobrimento + D_LINHA_ALEM_DO_COBRIMENTO, [], [c for c, _m in nomes]
        d = viga.h - d_linha
        inferior, superior = (_momento(m, s, combs, sinal, viga.b, viga.h, d_linha, dados, faltas) for sinal in (1.0, -1.0))
        k, j = np.unravel_index(int(np.argmax(np.abs(v))), v.shape)
        r = cortante.dimensionar(100.0 * viga.b, 100.0 * d, flexao.concreto(dados.fck), float(v[k, j]), fywk=dados.fyk)
        if not r.bielas_ok:
            faltas.append("biela comprimida")
        com = max(inferior.valor, -superior.valor) > SEM_ESFORCO
        saida.append(VigaDeRigidez(viga.nome, viga.b, viga.h, float(s[-1]), d, inferior, superior, abs(float(v[k, j])), combs[k], r.vrd2,
                                   100.0 * r.asw if com else 0.0, s, m.min(axis=0), m.max(axis=0), v.min(axis=0), v.max(axis=0), tuple(faltas)))
    return tuple(saida)


__all__ = ["MomentoDaViga", "VigaDeRigidez", "dimensionar"]
