"""Q.6e (S1 da proposta): abertura de fissuras nos tirantes inferiores do bloco, com as forças das combinações
frequentes. Sem Qt; kN, m na entrada; φ e wk em mm, tensões em kN/cm² nas fórmulas (como `vigas.els.aberturas`).

Força de serviço: a treliça (B3) da combinação frequente (NBR 6118:2023, 11.8.3.1, ψ1), montada e resolvida como a
do ELU (`bielas.montar` + `resolver`, mesmos critérios, só as cargas dos pilares, D-206); em cada linha de tirantes
(`armacao.linhas_tirantes`: paralelos a x por y, paralelos a y por x, diagonais juntas) vale a maior tração.

Tensão no aço: o tirante é uma barra tracionada, σs = T/As,ef (sem estádio II: a força já é a do aço).

Abertura (17.3.3.2), por barra da faixa:
- wk1 = φ/(12,5·η1)·σs/Es·(4/ρri + 45), wk2 = φ/(12,5·η1)·σs/Es·3σs/fctm, wk = mín(wk1; wk2);
- ρri = Aφ/Acri; Acri = largura × altura da região de envolvimento da barra (7,5φ para cada lado do centro, figura
  17.3), largura = mín(s; 15φ) entre barras vizinhas, altura = c + φ/2 + 7,5φ (do fundo à barra, mais 7,5φ acima).
  Hipótese: a barra da ponta da faixa sobre a estaca tem concreto dos dois lados (a faixa fica dentro do bloco), então a
  largura é a das barras internas;
- η1 da tabela 8.2 pelo aço (2,25 no CA-50), Es = 210 GPa (8.3.5), fctm de 8.2.5;
- limite da Tabela 13.4 pela classe de agressividade: padrão 0,3 mm (CAA II e III; bloco em contato com o solo),
  hipótese até o critério do edifício chegar aqui.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.concreto import ancoragem as anc

ES_KN_CM2 = 21000.0           # kN/cm², Es = 210 GPa (8.3.5)
WK_LIM_PADRAO = 0.3           # mm, Tabela 13.4, CAA II e III (hipótese do cabeçalho)


@dataclass(frozen=True)
class FissuracaoTirante:
    linha: tuple                  # chave de `armacao.linhas_tirantes`
    combinacao: str
    t: float                      # kN, tração de serviço
    n: int
    phi: float                    # mm
    s: float                      # cm, entre eixos
    sigma_s: float                # kN/cm²
    acri: float                   # cm², por barra
    rho_r: float
    wk1: float                    # mm
    wk2: float
    wk_lim: float

    @property
    def wk(self) -> float:
        return min(self.wk1, self.wk2)

    @property
    def ok(self) -> bool:
        return self.wk <= self.wk_lim + 1e-9


def _area(phi: float) -> float:
    return math.pi * (phi / 10.0) ** 2 / 4.0        # cm²


def abertura(t: float, n: int, phi: float, s: float, cobrimento: float, fck: float, fyk: float = 500.0,
             wk_lim: float = WK_LIM_PADRAO, linha: tuple = (), combinacao: str = "") -> FissuracaoTirante:
    """Abertura das fissuras de um tirante de `n` barras de φ (mm) a `s` (cm) com tração de serviço `t` (kN);
    `cobrimento` em cm (até a face da barra)."""
    if n < 1 or phi <= 0:
        raise ValueError("fissuração do tirante: diga as barras (n ≥ 1 e φ > 0)")
    eta1 = anc.eta1(fyk)
    if eta1 is None:
        raise ValueError(f"fissuração do tirante: aço de fyk {fyk:g} MPa sem η1 na tabela 8.2")
    a = _area(phi)
    sigma = max(t, 0.0) / (n * a)
    f = phi / 10.0
    largura = min(s, 15.0 * f) if n > 1 else 15.0 * f
    acri = largura * (cobrimento + f / 2.0 + 7.5 * f)
    rho = a / acri
    base = phi / (12.5 * eta1) * sigma / ES_KN_CM2
    wk1 = base * (4.0 / rho + 45.0)
    wk2 = base * 3.0 * sigma / (anc.fctm(fck) / 10.0)
    return FissuracaoTirante(linha, combinacao, t, n, phi, s, sigma, acri, rho, wk1, wk2, wk_lim)


def tracoes_frequentes(bloco, combinacoes, criterios=None) -> dict[tuple, tuple[float, str]]:
    """{linha: (T máxima de serviço em kN, combinação)} das combinações frequentes, pela treliça do ELU."""
    from estructo.fundacoes.blocos import bielas as bt
    from estructo.fundacoes.blocos.cargas import FREQUENTE
    from estructo.fundacoes.blocos.criterios import parametros
    crit = parametros() if criterios is None else criterios
    saida: dict[tuple, tuple[float, str]] = {}
    for c in combinacoes:
        if c.finalidade != FREQUENTE:
            continue
        so_pilares = replace(c.carregamento, com_peso_proprio=False)
        reac = crit.reacoes()(bloco, so_pilares)
        res = bt.resolver(bt.montar(bloco, so_pilares, reac, **crit.trelica(bloco)), bloco, crit.solucao_trelica)
        nos = res.modelo.nos
        for b in res.barras:
            if b.barra.tipo != "tirante" or b.forca <= 1e-9:
                continue
            (xi, yi, _), (xj, yj, _) = nos[b.barra.i].xyz, nos[b.barra.j].xyz
            if abs(yi - yj) < 1e-6:
                chave = ("x", round(yi, 6))
            elif abs(xi - xj) < 1e-6:
                chave = ("y", round(xi, 6))
            else:
                chave = ("diagonal", 0.0)
            if b.forca > saida.get(chave, (0.0, ""))[0]:
                saida[chave] = (b.forca, c.nome)
    return saida
