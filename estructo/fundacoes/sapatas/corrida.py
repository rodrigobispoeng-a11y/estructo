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

Momento transversal (corrida sob pilar-parede, 27/11/2026): m (kN·m/m, no centro da base, positivo comprimindo o
lado +x) dá a pressão trapezoidal da sapata rígida, σ = V/B·(1 ± 6e/B), e = m/V, com a base toda comprimida
(e ≤ B/6, hipótese conservadora D-622; Bowles, 5.ª ed., 8-4); σmáx ≤ σadm. Na flexão e na cortante, a pressão
líquida de cálculo trapezoidal do lado mais carregado: p1 = qd/B·(1 + 6ed/B), ed = md/qd; na seção a x da borda,
p(x) = p1 − (p1 − p2)·x/B, e M = x²·(2·p1 + p(x))/6 (resultante do trapézio). Várias combinações: `cargas_k`
(característica, a pressão) e `cargas_d` (ELU, flexão e cortante), a envoltória.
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
    m: float = 0.0                # kN·m/m, momento transversal característico no centro da base
    # combinações (corrida sob pilar-parede): [(q, m)] características e [(qd, md)] de cálculo; None = a de q e m
    # acima, com qd = γf·q e md = γf·m
    cargas_k: tuple | None = None
    cargas_d: tuple | None = None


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
    sigma_min: float | None = None   # kPa, na borda menos carregada (= sigma sem momento)

    @property
    def ok(self) -> bool:
        return not self.falhas


def _cargas_k(dados: DadosCorrida):
    return tuple(dados.cargas_k) if dados.cargas_k else ((dados.q, dados.m),)


def _cargas_d(dados: DadosCorrida):
    return tuple(dados.cargas_d) if dados.cargas_d else ((dados.gama_f * dados.q, dados.gama_f * dados.m),)


def pressoes(dados: DadosCorrida, B: float, q: float, m: float) -> tuple[float, float, float]:
    """(σmáx, σmín, e) característicos (kPa, kPa, m) na largura B, com o peso próprio e o reaterro sobre as abas."""
    reaterro = dados.gama_solo * max(dados.profundidade - dados.h, 0.0)
    V = q + dados.gama_c * B * dados.h + reaterro * (B - dados.bw)
    e = abs(m) / V
    return V / B * (1 + 6 * e / B), V / B * (1 - 6 * e / B), e


def largura_minima(dados: DadosCorrida) -> float:
    """B (m) de 5 em 5 cm para cima pela pressão característica (peso próprio e reaterro sobre as abas); com momento,
    também a base toda comprimida (e ≤ B/6)."""
    reaterro = dados.gama_solo * max(dados.profundidade - dados.h, 0.0)
    liquida = dados.sigma_adm - dados.gama_c * dados.h - reaterro
    if liquida <= 0:
        raise ValueError("σadm não cobre o peso próprio e o reaterro: a corrida não fecha")
    B = max(_de_5_em_5(max((q - reaterro * dados.bw) / liquida for q, _m in _cargas_k(dados))), 0.05)
    for _ in range(2000):                                   # até 100 m: com momento, sobe de 5 em 5 cm
        if all(smax <= dados.sigma_adm + 1e-9 and e <= B / 6 + 1e-12
               for smax, _smin, e in (pressoes(dados, B, q, m) for q, m in _cargas_k(dados))):
            return B
        B = round(B + 0.05, 6)
    raise ValueError("a corrida não fecha com a base toda comprimida")


def calcular(dados: DadosCorrida) -> ResultadoCorrida:
    if min(min(q for q, _m in _cargas_k(dados)), dados.bw, dados.h, dados.sigma_adm) <= 0:
        raise ValueError("q, bw, h e σadm devem ser positivos")
    B = dados.B if dados.B is not None else max(largura_minima(dados), dados.bw)
    if B < dados.bw - 1e-9:
        raise ValueError("a sapata é mais estreita que a parede")
    falhas = []
    sigma, sigma_min = 0.0, None
    for q, m in _cargas_k(dados):
        smax, smin, e = pressoes(dados, B, q, m)
        if smax > sigma:
            sigma, sigma_min = smax, smin
        if e > B / 6 + 1e-12:
            falhas.append(f"base com tração: e = {e * 100:.1f} cm > B/6 = {B / 6 * 100:.1f} cm")
    if sigma > dados.sigma_adm + 1e-9:
        falhas.append(f"pressão {sigma:.1f} kPa > σadm {dados.sigma_adm:.1f} kPa")
    c = (B - dados.bw) / 2
    rigida = dados.h >= 2 * c / 3 - 1e-12                       # 22.6.1: h ≥ (B − bw)/3
    mat = dz.Materiais(dados.fck, dados.fyk, 1.4, 1.15, dados.phi, 0.0)
    x = c + 0.15 * dados.bw
    d = dados.h - dados.cobrimento - dados.phi / 2000

    def trapezio(qd, md):
        ed = abs(md) / qd if qd > 0 else 0.0
        p1, p2 = qd / B * (1 + 6 * ed / B), qd / B * (1 - 6 * ed / B)
        return p1, (lambda u: p1 - (p1 - p2) * u / B)
    p, Md, VSd_cargas = 0.0, 0.0, []
    for qd, md in _cargas_d(dados):
        p1, px = trapezio(qd, md)
        p, Md = max(p, p1), max(Md, x * x * (2 * p1 + px(x)) / 6)
        VSd_cargas.append((p1, px))
    fl = dz.armadura_flexao(Md, 1.0, d, dados.h, mat)
    if fl["As"] is None or not fl["ok"]:
        falhas.append("flexão: seção não atende (x/d além do limite); aumente h")
    As = max(fl["As"] or 0.0, fl["As_min"])
    ab = rules.area_barra(dados.phi)
    smax = min(rules.ESPACAMENTO_MAX, 2 * dados.h)
    s = min(ab / As, smax)
    s = math.floor(round(s * 200, 6)) / 200                    # de 0,5 em 0,5 cm para baixo
    if rigida:
        VSd = max(c * (p1 + px(c)) / 2 for p1, px in VSd_cargas)
        VRd = 0.27 * rules.alfa_v2(dados.fck) * mat.fcd * d
    else:
        a = max(c - d, 0.0)
        VSd = max(a * (p1 + px(a)) / 2 for p1, px in VSd_cargas)
        VRd = dz.cortante_laje(VSd, 1.0, d, (ab / s) / d, mat)
    if VSd > VRd + 1e-9:
        falhas.append(f"cortante: VSd {VSd:.1f} > VRd {VRd:.1f} kN/m")
    rho_min = rules.rho_min_material(dados.fck, dados.fyk, 1.4, 1.15)
    As_dist = max(As / 5, 0.9e-4, 0.5 * rho_min * dados.h)
    util = B - 2 * dados.cobrimento - dados.phi / 1000
    n_dist = max(2, math.ceil(As_dist * B / ab - 1e-9), math.ceil(util / 0.33 - 1e-9) + 1)
    return ResultadoCorrida(B=B, sigma=sigma, rigida=rigida, x_secao=x, p=p, Md=Md, d=d, As=As, As_calc=fl["As"],
                            As_min=fl["As_min"], s_principal=s, VSd=VSd, VRd=VRd, As_dist=As_dist, n_dist=n_dist,
                            s_dist=util / (n_dist - 1), falhas=falhas, sigma_min=sigma_min)


__all__ = ["DadosCorrida", "ResultadoCorrida", "calcular", "largura_minima", "pressoes"]
