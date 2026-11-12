"""Armadura de pele (faces laterais e topo) do bloco por fissuração térmica de hidratação: procedimento de projeto de
ARAÚJO, J. M. "Armaduras de pele para blocos de concreto armado". Engenharia Estudo e Pesquisa, Santa Maria, v. 12,
n. 2, p. 28-38, jul./dez. 2012, seção 7 (decisão do Eng. Rodrigo, 12/11/2026, D-241). Sem Qt; kN, m, kPa (φ e wk em mm).

Passos (numeração das equações do artigo):
- largura equivalente L = √(4·A/π) (1), com A a área do bloco em planta;
- espessura equivalente He = L·H / ((1 + δ)·L + 2·δ·H), δ = 0,365 (14);
- ΔT = (4760 + 90·Mc)/1000·He − (1840 + 9,8·Mc)/1000·He² (15), Mc em kg/m³; ΔTcr = 20 − 2·He (fig. 12);
- ΔT < ΔTcr: sem risco de fissuração térmica; malha construtiva de 2 cm²/m nas laterais e no topo (ACI 318M-11, como
  recomenda o artigo);
- senão: ho/He = 0,50 − 0,20·He ≥ 0,20 (fig. 10); tr = 1,0 − 0,5·ln(He) ≥ 0,5 dia (fig. 9);
  fctm28 = 1,40·(fck/10)^(2/3) MPa (20); βcc(t) = exp{s·[1 − (28/t)^(1/2)]} (21), s = 0,25 (cimento normal);
  Nr = ho·βcc(tr)·fctm28 (23); As,min = Nr/fyd;
  ρse = φ·R·εcn / (3,6·wk) (CEB/90), εcn = α·ΔT, α = 1e-5/°C, R = 0,5; he = min(2,5·(c + φ/2), ho); As = ρse·he;
  As,face = max(As, As,min, 2 cm²/m), por metro de face.
Validade: o artigo testou He < 1,5 m (fora disso, aviso).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

DELTA = 0.365               # h2/h1, formas de madeira (artigo, seção 2)
S_CIMENTO = 0.25            # cimento de endurecimento normal (CEB/90, eq. 21)
R_RESTRICAO = 0.5           # fator de restrição (artigo, seção 6)
ALFA_TERMICO = 1e-5         # /°C
AS_CONSTRUTIVA = 2.0e-4     # m²/m (2 cm²/m, ACI 318M-11, citado no artigo)
HE_MAX_VALIDADE = 1.5       # m


@dataclass(frozen=True)
class ArmaduraPele:
    L: float                 # m, largura equivalente
    He: float                # m, espessura equivalente
    dT: float                # °C, diferença máxima núcleo-topo
    dT_cr: float             # °C, diferença crítica
    risco: bool              # ΔT ≥ ΔTcr
    ho: float = 0.0          # m, camada superficial da armadura mínima
    tr: float = 0.0          # dias, idade de fissuração
    fctm_tr: float = 0.0     # kPa
    Nr: float = 0.0          # kN/m
    as_min: float = 0.0      # m²/m
    rho: float = 0.0         # ρse
    he: float = 0.0          # m, camada para a abertura das fissuras
    as_fissuras: float = 0.0  # m²/m
    as_face: float = AS_CONSTRUTIVA   # m²/m em cada face lateral e no topo
    avisos: tuple[str, ...] = ()


def beta_cc(t: float, s: float = S_CIMENTO) -> float:
    return math.exp(s * (1.0 - math.sqrt(28.0 / t)))


def calcular(area: float, H: float, fck: float, consumo_cimento: float, fyd: float, phi_mm: float = 10.0,
             cobrimento: float = 0.05, wk_mm: float = 0.2, delta: float = DELTA, s: float = S_CIMENTO,
             R: float = R_RESTRICAO) -> ArmaduraPele:
    if min(area, H, fyd, wk_mm, fck, consumo_cimento, phi_mm) <= 0:
        raise ValueError("área, altura, fyd, wk, fck, consumo de cimento e φ precisam ser positivos")
    L = math.sqrt(4.0 * area / math.pi)
    He = L * H / ((1.0 + delta) * L + 2.0 * delta * H)
    Mc = consumo_cimento
    dT = (4760.0 + 90.0 * Mc) / 1000.0 * He - (1840.0 + 9.8 * Mc) / 1000.0 * He ** 2
    dT_cr = 20.0 - 2.0 * He
    avisos = []
    if He >= HE_MAX_VALIDADE:
        avisos.append(f"armadura de pele: espessura equivalente {He:.2f} m ≥ 1,5 m, fora da faixa testada por Araújo "
                      "(2012); fazer estudo térmico específico")
    if not 300.0 <= Mc <= 400.0:
        avisos.append(f"armadura de pele: consumo de cimento {Mc:.0f} kg/m³ fora da faixa 300–400 do artigo")
    if dT < dT_cr:
        return ArmaduraPele(L, He, dT, dT_cr, False, avisos=tuple(avisos))
    ho = max(0.50 - 0.20 * He, 0.20) * He
    tr = max(1.0 - 0.5 * math.log(He), 0.5)
    fctm28 = 1.40 * (fck / 10.0) ** (2.0 / 3.0) * 1000.0
    fctm_tr = beta_cc(tr, s) * fctm28
    Nr = ho * fctm_tr
    as_min = Nr / fyd
    rho = phi_mm * R * ALFA_TERMICO * dT / (3.6 * wk_mm)
    he = min(2.5 * (cobrimento + 0.5 * phi_mm / 1000.0), ho)
    as_f = rho * he
    return ArmaduraPele(L, He, dT, dT_cr, True, ho, tr, fctm_tr, Nr, as_min, rho, he, as_f, max(as_f, as_min, AS_CONSTRUTIVA),
                        tuple(avisos))
