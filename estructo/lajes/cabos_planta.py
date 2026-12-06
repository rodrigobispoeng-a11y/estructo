"""Cabos em planta das lajes protendidas (LP.5, aba «Cabos» do editor, como o EAGLPRO do TQS). Sem Qt.

«Gerar todos» do EAGLPRO (levantamento de 05/12/2026): um cabo por feixe ao longo de cada RPU, no espaçamento da
largura, com o número de cabos, a força e o perfil do detalhamento da RPU (modo Elevação), a ancoragem da RPU em cada
ponta e o alongamento medido na ponta ativa. Os cabos recebem a numeração da RPU (Eng. Rodrigo, 05/12/2026 19h42).
O dado do cabo e a geometria em planta estão em `estructo.modelo.protensao_lajes` (`CaboLaje`, `cabos_da_rpu`).

Alongamento (NBR 6118:2023, 9.6.3.3.2.2, atrito P(x) = Pi·e^−(μ·Σα + k·x)): Δℓ = ∫P(x)dx / (Ep·Ap) ao longo do trecho
puxado por aquela ponta, com Σα pela inclinação do perfil, como o `perdas_da_rpu` do modo Perdas. Puxado dos dois
lados, cada ponta puxa até onde os dois diagramas de atrito se cruzam (hipótese D-1232).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from estructo.modelo import protensao_lajes as pl

PONTOS_INTEGRACAO = 2001        # malha fina para o trecho de cada ponta (o cruzamento cai entre estações)


def alongamentos(s: list[float], z_cm: list[float], p0: float, eap: float, mu: float, k: float) -> dict:
    """Alongamentos (mm) de um cabo de perfil (s m, z cm) com força Pi = `p0` (kN) na saída do macaco e rigidez axial
    `eap` = Ep·Ap (kN): {"inicio": puxado só do início, "fim": puxado só do fim, "dupla": (início, fim) puxado dos dois
    lados}."""
    from estructo.protensao.vigacalc import protensao_calculo as pc
    s_ = np.asarray(s, dtype=float)
    x = s_ - s_[0]
    L = float(x[-1])
    alfa = pc._alfa_acumulado(s_, np.asarray(z_cm, dtype=float))
    xf = np.linspace(0.0, L, PONTOS_INTEGRACAO)
    af = np.interp(xf, x, alfa)
    p_esq = p0 * np.exp(-(mu * af + k * xf))
    p_dir = p0 * np.exp(-(mu * (af[-1] - af) + k * (L - xf)))

    def mm(p, a, b) -> float:
        m = (xf >= a - 1e-12) & (xf <= b + 1e-12)
        return float(np.trapezoid(p[m], xf[m])) / eap * 1000.0

    # cruzamento dos dois diagramas: o primeiro ponto em que o puxado do fim passa o puxado do início
    d = p_dir - p_esq
    j = int(np.argmax(d >= 0.0)) if np.any(d >= 0.0) else len(xf) - 1
    if 0 < j < len(xf) and d[j - 1] < 0.0 <= d[j]:
        xc = xf[j - 1] + (xf[j] - xf[j - 1]) * (-d[j - 1]) / (d[j] - d[j - 1])
    else:
        xc = xf[j]
    pc_ = float(np.interp(xc, xf, p_esq))
    xi = np.append(xf[xf < xc], xc)
    pi_ = np.append(p_esq[xf < xc], pc_)
    xd = np.insert(xf[xf > xc], 0, xc)
    pd_ = np.insert(p_dir[xf > xc], 0, float(np.interp(xc, xf, p_dir)))
    dupla = (float(np.trapezoid(pi_, xi)) / eap * 1000.0, float(np.trapezoid(pd_, xd)) / eap * 1000.0)
    return {"inicio": mm(p_esq, 0.0, L), "fim": mm(p_dir, 0.0, L), "dupla": dupla}


def alongamentos_da_rpu(ev, rpu, mu: float, k: float, ep: float) -> dict:
    """Os alongamentos de um cabo da RPU, pelo perfil e pela força da elevação `ev` (`lajes.elevacao_rpu`); Ep em MPa."""
    from estructo.lajes import elevacao_rpu as el
    from estructo.protensao import vpro
    ap = rpu.cordoalhas_por_cabo * vpro.CORDOALHAS[el._cordoalha_da_bitola(rpu.bitola)][0] / 1e4    # m² por cabo
    z = [ev.cabo.z(x * 100.0) for x in ev.estacoes]
    return alongamentos(ev.estacoes, z, ev.p0, ep * 1000.0 * ap, mu, k)


@dataclass
class Geracao:
    """Resultado do «Gerar todos»: os cabos novos (todas as RPUs do pavimento) e os avisos."""
    cabos: list = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    por_rpu: dict[str, int] = field(default_factory=dict)


def gerar_todos(grelha, edificio, pavimento, central: dict) -> Geracao:
    """Os cabos de todas as RPUs do pavimento, nas duas direções (o «Gerar todos» do EAGLPRO regera todos): número de
    cabos, força e perfil pela elevação da RPU (`detalhar_rpus.elevacao_completa`, a mesma do modo Elevação). Sem a
    grelha resolvida, a RPU com número de cabos dado usa esse número, sem força nem alongamento (com aviso); sem ele,
    fica sem cabos."""
    from estructo.lajes import detalhar_rpus as dt
    g = Geracao()
    for rpu in pavimento.rpus:
        if len(rpu.pontos) < 2 or rpu.largura <= 0:
            g.avisos.append(f"{rpu.nome}: linha ou largura inválida, sem cabos")
            continue
        ev = None
        if grelha is not None:
            try:
                _env, ev, c = dt.elevacao_completa(grelha, edificio, pavimento, rpu, central, especiais=False)
            except Exception as erro:       # noqa: BLE001 — RPU sem esforços (fora das lajes): segue com as outras
                g.avisos.append(f"{rpu.nome}: sem elevação ({str(erro)[:80]})")
        if ev is not None:
            al = alongamentos_da_rpu(ev, rpu, float(c["mu"]), float(c["k"]), float(c["ep"]))
            cabos = pl.cabos_da_rpu(rpu, ev.n_adotado, ev.p0, al)
        elif rpu.numero_cabos > 0:
            g.avisos.append(f"{rpu.nome}: {rpu.numero_cabos} cabo(s) dos dados da RPU, sem a elevação (força e "
                            "alongamentos zerados)")
            cabos = pl.cabos_da_rpu(rpu, rpu.numero_cabos)
        else:
            g.avisos.append(f"{rpu.nome}: sem elevação nem número de cabos, sem cabos")
            continue
        if pl.numero_da_rpu(rpu) == 0:
            g.avisos.append(f"{rpu.nome}: o nome não tem número; os cabos ficam com o número 0 (use «Renumerar»)")
        g.cabos.extend(cabos)
        g.por_rpu[rpu.id] = len(cabos)
    return g
