"""Q.6c: efeito de grupo das estacas do bloco (G3) e espaçamento (E13). Sem Qt; kN, m.

Eficiência de Converse-Labarre (forma usada no FundaCalc, família EstructoCalc, `calculo.efeito_grupo`):
η = 1 − θ·[(n−1)·m + (m−1)·n]/(90·m·n), θ = arctg(D/s) em graus, para m filas de n estacas. O termo entre colchetes
dividido por m·n é o número P de pares de estacas vizinhas (à distância s) sobre o número N de estacas, então
η = 1 − (θ/90)·P/N vale para qualquer arranjo. Aqui s é a menor distância entre eixos e são vizinhas as estacas a
s (tolerância de 1 %); D é o maior diâmetro.
A capacidade do grupo é η·Σ(admissíveis); a verificação compara a soma das reações de cada combinação característica
com ela (verificação de conferência, como no FundaCalc; a NBR 6122:2022 não fixa a fórmula, D-242).
Espaçamento: aviso abaixo de 2,5·D, faixa usual de 2,5·D a 3·D (prática corrente; a NBR 6122:2022 deixa o
espaçamento ao projeto, D-242). Estaca cuja seção sai do contorno do bloco também gera aviso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.blocos.contrato import Bloco
from estructo.geometria.poligonos import FORA, ponto_no_poligono

TOL_VIZINHA = 0.01
ESPACAMENTO_MIN_D = 2.5


@dataclass(frozen=True)
class EfeitoGrupo:
    n: int
    s: float               # m, menor distância entre eixos
    diametro: float        # m
    pares: int             # pares de estacas vizinhas (à distância s)
    theta: float           # graus, arctg(D/s)
    eta: float             # eficiência de Converse-Labarre (1 com uma estaca)
    avisos: tuple[str, ...]


def efeito_grupo(bloco: Bloco) -> EfeitoGrupo:
    est = bloco.estacas
    pts = [(e.x, e.y) for e in est]
    d = max(e.diametro for e in est)
    avisos = []
    for e in est:
        borda = [(e.x + e.diametro / 2 * math.cos(2 * math.pi * k / 16), e.y + e.diametro / 2 * math.sin(2 * math.pi * k / 16))
                 for k in range(16)]
        if any(ponto_no_poligono(q, bloco.contorno) == FORA for q in borda):
            avisos.append(f"estaca {e.id}: a seção sai do contorno do bloco")
    n = len(est)
    if n < 2:
        return EfeitoGrupo(n, 0.0, d, 0, 0.0, 1.0, tuple(avisos))
    dist = [(i, j, math.dist(pts[i], pts[j])) for i in range(n) for j in range(i + 1, n)]
    s = min(x for _, _, x in dist)
    if s <= d:
        raise ValueError(f"estacas com eixos a {s:.3f} m, sem folga para o diâmetro {d:.3f} m")
    pares = sum(1 for _, _, x in dist if x <= s * (1 + TOL_VIZINHA))
    theta = math.degrees(math.atan(d / s))
    eta = 1.0 - theta / 90.0 * pares / n
    if s < ESPACAMENTO_MIN_D * d - 1e-9:
        avisos.append(f"espaçamento entre eixos {s / d:.2f}·D, abaixo de 2,5·D usual (D-242)")
    return EfeitoGrupo(n, s, d, pares, theta, eta, tuple(avisos))


def verificar_grupo(bloco: Bloco, reacoes_por_comb: dict[str, list[float]]) -> tuple[float | None, str, list[str]]:
    """(maior taxa ΣR/(η·Σadm), combinação, avisos) sobre as combinações características dadas (nome -> reações)."""
    g = efeito_grupo(bloco)
    adms = [e.adm_compressao for e in bloco.estacas]
    if g.n < 2 or any(a is None for a in adms) or not reacoes_por_comb:
        return None, "", list(g.avisos)
    cap = g.eta * sum(adms)
    taxa, comb = max((sum(rs) / cap, nome) for nome, rs in reacoes_por_comb.items())
    avisos = list(g.avisos)
    if taxa > 1.0 + 1e-9:
        avisos.append(f"grupo de estacas: ΣR = {taxa * cap:.0f} kN > η·Σadm = {cap:.0f} kN (η = {g.eta:.3f}, "
                      f"Converse-Labarre) em {comb}")
    return taxa, comb, avisos
