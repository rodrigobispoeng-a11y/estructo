"""Q.6c: efeito de grupo das estacas do bloco (G3) e espaçamento (E13). Sem Qt; kN, m.

Eficiência de Converse-Labarre (origem: FundaCalc, família EstructoCalc, `calculo.efeito_grupo`): na malha de m filas
de n estacas a s, η = 1 − θ·[(n−1)·m + (m−1)·n]/(90·m·n), θ = arctg(D/s) em graus; o termo entre colchetes é o
número de pares de estacas adjacentes da malha. Para posições livres (espaçamentos diferentes em x e y, estaca
central), a forma por par: η = 1 − Σ θij/(90·N), θij = arctg(D/sij), somando os pares adjacentes, que são os do grafo
de vizinhança relativa: i e j são adjacentes se nenhuma outra estaca k fica mais perto de i e de j do que i de j
(max(dik, djk) < dij exclui o par). Na malha uniforme as duas formas coincidem; as diagonais e as estacas
alinhadas além da vizinha não contam. D é o maior diâmetro (hipótese conservadora, D-242).
A capacidade do grupo é η·Σ(admissíveis); a verificação compara Σ max(R, 0) de cada combinação característica com ela
(tração não alivia o grupo, hipótese conservadora, D-242). A NBR 6122:2022 não fixa a fórmula.
Espaçamento: aviso abaixo de 3·D (o FundaCalc avisa abaixo de 3·D em estaca moldada in loco; os arranjos padrão
do FundaCalc e do Nokkentved usam 2,5·D) (D-242). O η de Converse-Labarre vale em qualquer espaçamento. Borda:
aviso quando o eixo da estaca fica a menos de D/2 + 0,15 m do contorno, a regra dos mesmos apps (D-242). Estaca cuja
seção sai do contorno do bloco também gera aviso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.blocos.contrato import Bloco
from estructo.geometria.poligonos import FORA, distancia_ponto_segmento, ponto_no_poligono

ESPACAMENTO_MIN_D = 3.0     # aviso (D-242; o FundaCalc avisa abaixo de 3·D em estaca moldada in loco)
FOLGA_BORDA = 0.15          # m além de D/2, do eixo da estaca à borda (FundaCalc/Nokkentved, `arranjos.distancia_borda`)
# Q.6f (E13 da proposta), hipóteses da D-653 até a resposta: embutimento mínimo da cabeça da estaca no bloco de 5 cm
# (o das pranchas do escritório, D-249) e altura mínima do bloco de 0,40 m (a menor que o lançamento propõe, D-245)
EMBUTIMENTO_MIN = 0.05      # m
ALTURA_MIN = 0.40           # m


@dataclass(frozen=True)
class EfeitoGrupo:
    n: int
    s: float               # m, menor distância entre eixos
    diametro: float        # m
    pares: int             # pares de estacas adjacentes
    theta: float           # graus, arctg(D/s) com o menor s
    eta: float             # eficiência de Converse-Labarre (1 com uma estaca)
    avisos: tuple[str, ...]


def efeito_grupo(bloco: Bloco, espacamento_min_d: float = ESPACAMENTO_MIN_D,
                 folga_borda: float = FOLGA_BORDA, embutimento_min: float = EMBUTIMENTO_MIN,
                 altura_min: float = ALTURA_MIN) -> EfeitoGrupo:
    est = bloco.estacas
    pts = [(e.x, e.y) for e in est]
    d = max(2 * e.raio_circunscrito for e in est)   # φ; poligonal: diagonal, hipótese conservadora (D-251, item 7)
    avisos = []
    if bloco.embutimento < embutimento_min - 1e-9:      # E13 (D-653): a cabeça da estaca entra no bloco
        avisos.append(f"embutimento das estacas de {bloco.embutimento * 100:.0f} cm, abaixo de "
                      f"{embutimento_min * 100:.0f} cm (D-653)")
    if bloco.altura < altura_min - 1e-9:                # E13 (D-653): altura mínima construtiva
        avisos.append(f"altura do bloco de {bloco.altura:.2f} m, abaixo de {altura_min:.2f} m (D-653)")
    if any(e.secao is not None for e in est):
        avisos.append("estaca poligonal: borda pelo raio circunscrito e espaçamento pela diagonal (hipóteses "
                      "conservadoras da D-251)")
    for e in est:
        borda = e.contorno_secao(16)
        nb = len(bloco.contorno)
        dmin = min(distancia_ponto_segmento((e.x, e.y), bloco.contorno[k], bloco.contorno[(k + 1) % nb])
                   for k in range(nb))
        if any(ponto_no_poligono(q, bloco.contorno) == FORA for q in borda):
            avisos.append(f"estaca {e.id}: a seção sai do contorno do bloco")
        elif dmin < e.raio_circunscrito + folga_borda - 1e-9:        # poligonal: raio circunscrito (D-251)
            raio = "D/2" if e.secao is None else "R"
            avisos.append(f"estaca {e.id}: eixo a {dmin:.3f} m da borda, menos que {raio} + {folga_borda:.2f} = "
                          f"{e.raio_circunscrito + folga_borda:.3f} m (D-242)")
    n = len(est)
    if n < 2:
        return EfeitoGrupo(n, 0.0, d, 0, 0.0, 1.0, tuple(avisos))
    dist = {(i, j): math.dist(pts[i], pts[j]) for i in range(n) for j in range(i + 1, n)}
    dd = lambda i, j: dist[(min(i, j), max(i, j))]
    s = min(dist.values())
    if s <= d:
        avisos.append(f"estacas com eixos a {s:.3f} m, sem folga para o diâmetro {d:.3f} m")
    adj = [(i, j) for (i, j), dij in dist.items()
           if not any(max(dd(i, k), dd(j, k)) < dij * (1 - 1e-9) for k in range(n) if k not in (i, j))]
    pares = len(adj)
    soma = sum(math.degrees(math.atan(d / dist[p])) for p in adj)
    theta = math.degrees(math.atan(d / s))
    eta = 1.0 - soma / (90.0 * n)
    if s < espacamento_min_d * d - 1e-9:
        avisos.append(f"espaçamento entre eixos {s / d:.2f}·D, abaixo de {espacamento_min_d:g}·D (D-242)")
    return EfeitoGrupo(n, s, d, pares, theta, eta, tuple(avisos))


def verificar_grupo(bloco: Bloco, reacoes_por_comb: dict[str, list[float]], espacamento_min_d: float = ESPACAMENTO_MIN_D,
                    folga_borda: float = FOLGA_BORDA, eficiencia: bool = True) -> tuple[float | None, str, list[str]]:
    """(maior taxa Σmax(R,0)/(η·Σadm), combinação, avisos) sobre as combinações características dadas (nome -> reações).
    `eficiencia` False (critério `blocos_eficiencia_grupo`) deixa só os avisos de espaçamento e borda."""
    g = efeito_grupo(bloco, espacamento_min_d, folga_borda)
    adms = [e.adm_compressao for e in bloco.estacas]
    if not eficiencia or g.n < 2 or any(a is None for a in adms) or not reacoes_por_comb:
        return None, "", list(g.avisos)
    cap = g.eta * sum(adms)
    taxa, comb = None, ""
    for nome, rs in reacoes_por_comb.items():            # a primeira na ordem desempata
        t = sum(max(r, 0.0) for r in rs) / cap
        if taxa is None or t > taxa + 1e-12:
            taxa, comb = t, nome
    avisos = list(g.avisos)
    if taxa > 1.0 + 1e-9:
        avisos.append(f"grupo de estacas: ΣR = {taxa * cap:.0f} kN > η·Σadm = {cap:.0f} kN (η = {g.eta:.3f}, "
                      f"Converse-Labarre) em {comb}")
    return taxa, comb, avisos
