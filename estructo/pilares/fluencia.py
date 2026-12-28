"""Fluência e imperfeição local do lance (U.7b; NBR 6118:2023, 15.8.4 e 11.3.3.4.2; D-229, D-236).

15.8.4 (obrigatória para λ > 90): excentricidade adicional
    ecc = (Msg/Nsg + ea)·(e^(φ·Nsg/(Ne − Nsg)) − 1),   Ne = 10·Eci·Ic/ℓe²,
somada à excentricidade de 1ª ordem, e a 2ª ordem calculada como efeito imediato (15.8.3). Msg e Nsg da combinação
quase permanente. Sem ela, hipótese da D-229: Nsg = Nd/γf e Msg = M1d/γf (γf = 1,4), parcela quase permanente igual
à carga total de serviço, marcada no memorial. A favor da segurança só nos casos usuais (γ = 1,4 em tudo): com γg <
1,4 e pouca carga variável, ou excentricidade quase permanente maior que a de cálculo, fica abaixo do real; use a
combinação quase permanente sempre que existir. Eci é o da 8.2.8 com o αE do agregado (não o Ecs).

11.3.3.4.2 (falta de retilineidade, Figura 11.2-b): ea = θ1·Hi/2, θ1 = 1/(100·√H) entre 1/300 e 1/200 (11.3.3.4.1).
Hipótese conservadora (D-236): H = altura do lance Hi (θ1 maior que com a altura total do edifício).
Unidades: kN, m, kN·m; Eci em kPa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.pilares.pilar_padrao import ForaDoDominio

THETA1_MIN_LOCAL = 1.0 / 300.0
THETA1_MAX = 1.0 / 200.0
GAMA_F_QUASE_PERMANENTE = 1.4     # hipótese da D-229


def theta1_local(h_lance: float) -> float:
    """θ1 = 1/(100·√H) limitado a [1/300, 1/200] (11.3.3.4.1), com H = altura do lance (D-236)."""
    if h_lance <= 0.0:
        raise ValueError("altura do lance tem de ser positiva")
    return min(max(1.0 / (100.0 * math.sqrt(h_lance)), THETA1_MIN_LOCAL), THETA1_MAX)


def excentricidade_imperfeicao(h_lance: float) -> float:
    """ea = θ1·Hi/2 (falta de retilineidade, 11.3.3.4.2, Figura 11.2-b)."""
    return theta1_local(h_lance) * h_lance / 2.0


def carga_euler_fluencia(eci: float, ic: float, le: float) -> float:
    """Ne = 10·Eci·Ic/ℓe² (15.8.4)."""
    return 10.0 * eci * ic / (le * le)


@dataclass(frozen=True)
class ResultadoFluencia:
    ne: float           # kN
    ecc: float          # m, com o sinal de Msg/Nsg + ea
    nsg: float
    msg: float
    hipotese_conservadora: bool   # Nsg e Msg da D-229 (sem combinação quase permanente)


def excentricidade_fluencia(*, phi: float, eci: float, ic: float, le: float, ea: float,
                            nsg: float | None = None, msg: float | None = None,
                            nd: float | None = None, m1d: float | None = None,
                            gama_f: float = GAMA_F_QUASE_PERMANENTE) -> ResultadoFluencia:
    """ecc da 15.8.4. Dê `nsg` e `msg` (combinação quase permanente) ou, na falta, `nd` e `m1d` para a hipótese
    conservadora da D-229 (Nsg = Nd/γf, Msg = M1d/γf). `ea` entra com o sinal de Msg (mesmo lado). Recusa Nsg ≥ Ne
    (a expressão perde o sentido: instabilidade por fluência) e Nsg tão perto de Ne que a potência estoura
    (VI.2c, D-662)."""
    if phi < 0.0:
        raise ValueError("φ não pode ser negativo")
    hip = nsg is None
    if hip:
        if nd is None or m1d is None:
            raise ValueError("dê Nsg e Msg ou, na falta, Nd e M1d (hipótese da D-229)")
        nsg, msg = nd / gama_f, m1d / gama_f
    elif msg is None:
        raise ValueError("Msg é obrigatório com Nsg")
    if nsg <= 0.0:
        raise ForaDoDominio("a fluência do pilar exige Nsg de compressão (Nsg > 0)")
    ne = carga_euler_fluencia(eci, ic, le)
    if nsg >= ne:
        raise ForaDoDominio(f"Nsg = {nsg:.1f} kN ≥ Ne = {ne:.1f} kN: expressão da 15.8.4 sem sentido")
    sinal = -1.0 if msg < 0.0 else 1.0
    e_base = msg / nsg + sinal * abs(ea)
    try:
        ecc = e_base * (2.718 ** (phi * nsg / (ne - nsg)) - 1.0)      # 2,718 como na 15.8.4
    except OverflowError as erro:                                     # Nsg colado em Ne (VI.2c, D-662)
        raise ForaDoDominio(f"Nsg = {nsg:.1f} kN quase igual a Ne = {ne:.1f} kN: instabilidade por fluência "
                            "(15.8.4)") from erro
    return ResultadoFluencia(ne, ecc, nsg, msg, hip)


def momento_com_fluencia(*, m1: float, nd: float, n_qp: float | None, phi: float, fck: float, ic: float,
                         le: float) -> float:
    """VI.11g4 (D-3511): |αb·M1d,A| + Nd·ecc da combinação para o pilar-padrão N-M-1/r com λ > 90, como o TQS Pilar:
    - Nsg = N da combinação quase permanente (`n_qp`); sem ela, Nd/1,4 (hipótese da D-229);
    - Msg/Nsg = a excentricidade de 1ª ordem da própria combinação de ELU (αb·M1d,A/Nd);
    - ea = θ1·ℓe/2 com θ1 = 1/300, o mínimo local da 11.3.3.4.1, que vale com a altura total da edificação a partir de 9 m;
    - Eci = 5600·√fck (8.2.8, αE = 1), com o fck da classe mesmo quando a conta usa o valor em kgf/cm² (D-2431).
    Sem compressão quase permanente não há fluência. fck em MPa."""
    m1 = abs(m1)
    nsg = nd / GAMA_F_QUASE_PERMANENTE if n_qp is None else n_qp
    if nsg <= 0.0 or phi <= 0.0:
        return m1
    from estructo.normas.materiais_6118 import eci, fck_da_classe
    r = excentricidade_fluencia(phi=phi, eci=eci(fck_da_classe(fck)) * 1000.0, ic=ic, le=le, ea=THETA1_MIN_LOCAL * le / 2.0,
                                nsg=nsg, msg=m1 / nd * nsg)
    return m1 + nd * r.ecc
