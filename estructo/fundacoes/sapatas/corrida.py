"""Sapata corrida sob parede (sapatas especiais, fatia 3, 27/11/2026): cálculo por metro de faixa. Sem Qt.

O motor do SapataCalc não trata carga linear; aqui fica só o que é próprio da corrida, com as funções dele para o que
é comum (flexão no bloco retangular, ρmín, arranjo, cortante de laje e a regra da armadura de distribuição da sapata
de divisa). Unidades: kN, m, kPa; fck e fyk em MPa; ø em mm. Por metro de comprimento da parede.

Regras (sapata rígida e flexível, NBR 6118:2023, 22.6; CEB-70 como na sapata isolada do SapataCalc):
- largura B: B·σadm ≥ q + γc·B·h + γsolo·(B − bw)·(Df − h) (carga característica, peso próprio e reaterro sobre as
  abas, NBR 6122:2022, 7.6.2 e 5.6); B de 5 em 5 cm para cima;
- rígida se h ≥ (B − bw)/3 (22.6.1);
- flexão: seção S1 a 0,15·bw para dentro da face da parede (CEB-70; Bastos, 2019, 1.6.2), pressão líquida de cálculo
  p = γf·q/B (o peso próprio e o reaterro não fletem a sapata), M = p·x²/2, x = (B − bw)/2 + 0,15·bw;
  As ≥ ρmín·h (Tabela 17.3, `sapatacalc.design.armadura_flexao`); s ≤ 20 cm e ≤ 2h (20.1);
- cortante: rígida, compressão diagonal na face da parede, VSd ≤ 0,27·αv2·fcd·d (19.5.3.1, a mesma da sapata de
  divisa do SapataCalc); flexível, VSd a d da face ≤ VRd1 (19.4.1, `cortante_laje`);
- distribuição (ao longo da parede): ≥ As/5, ≥ 0,9 cm²/m e ≥ 0,5·ρmín·h (Tabela 19.1); s ≤ 33 cm (20.1).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.fundacoes.sapatas.sapatacalc import design as dz
from estructo.fundacoes.sapatas.sapatacalc import rules


def _de_5_em_5(m: float) -> float:
    return math.ceil(round(m / 0.05, 6)) * 0.05


@dataclass(frozen=True)
class DadosCorrida:
    q: float                      # kN/m, carga característica da parede no topo da sapata
    bw: float                     # m, largura da parede
    h: float                      # m, altura da sapata (reta)
    sigma_adm: float              # kPa
    profundidade: float           # m, Df (terreno ao fundo da sapata)
    fck: float = 25.0             # MPa
    fyk: float = 500.0            # MPa
    cobrimento: float = 0.03      # m (Tabela 7.2, em contato com o solo)
    phi: float = 10.0             # mm, a bitola da principal e da distribuição
    gama_c: float = 25.0          # kN/m³
    gama_solo: float = 18.0       # kN/m³, reaterro
    gama_f: float = 1.4           # ELU (NBR 8681, combinação normal)
    B: float | None = None        # m; None = calculada


@dataclass
class ResultadoCorrida:
    B: float
    sigma: float                  # kPa, pressão característica
    rigida: bool
    x_secao: float                # m, da borda à seção S1
    p: float                      # kPa, pressão líquida de cálculo
    Md: float                     # kN·m/m
    d: float
    As: float                     # m²/m, adotada (≥ ρmín)
    As_calc: float | None
    As_min: float
    s_principal: float            # m, espaçamento da principal (por metro)
    VSd: float                    # kN/m
    VRd: float
    As_dist: float                # m²/m
    n_dist: int                   # barras de distribuição na largura B
    s_dist: float                 # m
    falhas: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.falhas


def largura_minima(dados: DadosCorrida) -> float:
    """B (m) de 5 em 5 cm para cima pela pressão característica (peso próprio e reaterro sobre as abas)."""
    reaterro = dados.gama_solo * max(dados.profundidade - dados.h, 0.0)
    liquida = dados.sigma_adm - dados.gama_c * dados.h - reaterro
    if liquida <= 0:
        raise ValueError("σadm não cobre o peso próprio e o reaterro: a corrida não fecha")
    return _de_5_em_5((dados.q - reaterro * dados.bw) / liquida)


def calcular(dados: DadosCorrida) -> ResultadoCorrida:
    if min(dados.q, dados.bw, dados.h, dados.sigma_adm) <= 0:
        raise ValueError("q, bw, h e σadm devem ser positivos")
    B = dados.B if dados.B is not None else max(largura_minima(dados), dados.bw)
    if B < dados.bw - 1e-9:
        raise ValueError("a sapata é mais estreita que a parede")
    reaterro = dados.gama_solo * max(dados.profundidade - dados.h, 0.0)
    sigma = (dados.q + dados.gama_c * B * dados.h + reaterro * (B - dados.bw)) / B
    falhas = []
    if sigma > dados.sigma_adm + 1e-9:
        falhas.append(f"pressão {sigma:.1f} kPa > σadm {dados.sigma_adm:.1f} kPa")
    c = (B - dados.bw) / 2
    rigida = dados.h >= 2 * c / 3 - 1e-12                       # 22.6.1: h ≥ (B − bw)/3
    mat = dz.Materiais(dados.fck, dados.fyk, 1.4, 1.15, dados.phi, 0.0)
    x = c + 0.15 * dados.bw
    p = dados.gama_f * dados.q / B
    Md = p * x * x / 2
    d = dados.h - dados.cobrimento - dados.phi / 2000
    fl = dz.armadura_flexao(Md, 1.0, d, dados.h, mat)
    if fl["As"] is None or not fl["ok"]:
        falhas.append("flexão: seção não atende (x/d além do limite); aumente h")
    As = max(fl["As"] or 0.0, fl["As_min"])
    ab = rules.area_barra(dados.phi)
    smax = min(rules.ESPACAMENTO_MAX, 2 * dados.h)
    s = min(ab / As, smax)
    s = math.floor(round(s * 200, 6)) / 200                    # de 0,5 em 0,5 cm para baixo
    if rigida:
        VSd = p * c
        VRd = 0.27 * rules.alfa_v2(dados.fck) * mat.fcd * d
    else:
        VSd = p * max(c - d, 0.0)
        VRd = dz.cortante_laje(VSd, 1.0, d, (ab / s) / d, mat)
    if VSd > VRd + 1e-9:
        falhas.append(f"cortante: VSd {VSd:.1f} > VRd {VRd:.1f} kN/m")
    rho_min = rules.rho_min_material(dados.fck, dados.fyk, 1.4, 1.15)
    As_dist = max(As / 5, 0.9e-4, 0.5 * rho_min * dados.h)
    util = B - 2 * dados.cobrimento - dados.phi / 1000
    n_dist = max(2, math.ceil(As_dist * B / ab - 1e-9), math.ceil(util / 0.33 - 1e-9) + 1)
    return ResultadoCorrida(B=B, sigma=sigma, rigida=rigida, x_secao=x, p=p, Md=Md, d=d, As=As, As_calc=fl["As"],
                            As_min=fl["As_min"], s_principal=s, VSd=VSd, VRd=VRd, As_dist=As_dist, n_dist=n_dist,
                            s_dist=util / (n_dist - 1), falhas=falhas)


__all__ = ["DadosCorrida", "ResultadoCorrida", "calcular", "largura_minima"]
