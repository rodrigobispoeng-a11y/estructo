"""D-2365 (20/12/2026, obra-padrão VI.11): tirantes principais dos blocos de 2 a 6 estacas pelo MBT do TQS. Sem Qt; kN,
m, cm².

Leitura do BLOCO.LST do TQS V26.8.42 da obra-padrão (B1 a B3: 4 estacas ø30 a 90 cm, bloco 150 × 150 × 60, estaca
5 cm no bloco, pilar 30 × 60; B4: 6 estacas 3 × 2, 240 × 230 × 110, pilar-parede 20 × 200) e o roteiro da rodada de
29/11 (`tqs-rodadas/R-blocos/mbt-trelica/RELATORIO.md`), método «Ibracon-MBT» (padrão do TQS de 2 a 6 estacas):

- a reação de cálculo é a MESMA em todas as estacas: Rd = 1,4·Fmx, Fmx = FEq/n, FEq = n·Rmáx do bloco rígido com o peso
  próprio (BLOCO.LST: «Fmx: FEq/Estacas»; critério «Considerar Peso Próprio no dimensionamento: SIM»). No Estructo,
  Rmáx = a maior reação do bloco rígido (`reacoes.rigido_6gl`) na combinação ELU, com o peso próprio;
- tirante por estaca na direção x: Rsx = Rd·cx/z, cx = distância em x do centro da estaca ao ponto a ap/4 do eixo do
  pilar (ap/3 com três colunas de estacas em x, D-2447; nunca negativa; idem em y com bp/4); o tirante de uma linha de estacas é o maior Rs dela;
- z = COEFRED·(h − altura da estaca no bloco − x/2), COEFRED 0,90 (`bielas.braco_tqs` com `coef_d`), x pela tensão
  do pilar espraiada a 45° (D-706), sem passar de 0,85 da largura do bloco em cada direção (`largura_no`, D-2446);
- As = γn·Rs/fyd (o TQS multiplica a armadura por γn = 1,2, D-704).

Conferência (cm², BLOCO.LST): B1 Rd = 1,4·182,5/4 = 63,88 tf, x 10,1, z = 0,9·(55 − 5,05) = 44,96, cx = 45 − 7,5 =
37,5: As = 1,2·63,88·37,5/44,96/4,348 = 14,70 (TQS 14,7); B2 14,06 (14,1); B3 15,43 (15,4); B4 em y: Rd = 1,4·30,2,
cy = 85 − 50 = 35, z = 0,9·105 = 94,5: 4,32 (4,3); em x, cx = 90 − 20/3 = 83,3: 10,29 (TQS 10,3; três colunas, D-2447).

Vale só para o pilar único centrado nas estacas em grade completa (D-709: com vários pilares ou pilar excêntrico o
TQS usa um pilar fictício envolvente, que o Estructo não copia); nos demais, fica a treliça (B3).
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.fundacoes.blocos.contrato import Bloco, Carregamento

GAMA_S = 1.15                 # NBR 6118:2023, 12.4.1
ESTACAS_MBT = (2, 6)          # «Método de cálculo (2 a 6 est.): Ibracon-MBT» (BLOCO.LST)
TOL_CENTRO = 1e-3             # m, pilar no centroide das estacas


def aplica(bloco: Bloco) -> bool:
    """MBT do TQS: um pilar, centrado no centroide das estacas, 2 a 6 estacas verticais em grade completa."""
    return grade_com_pilar_centrado(bloco, ESTACAS_MBT)


def grade_com_pilar_centrado(bloco: Bloco, limites: tuple[int, int]) -> bool:
    """Um pilar no centroide das estacas, verticais, em grade completa e com o número dentro de `limites` (D-2444)."""
    from estructo.fundacoes.blocos.armacao import em_grade
    n = len(bloco.estacas)
    if len(bloco.pilares) != 1 or not limites[0] <= n <= limites[1] or not em_grade(bloco):
        return False
    if any(abs(e.inclinacao) > 1e-9 for e in bloco.estacas):
        return False
    p = bloco.pilares[0]
    cx = sum(e.x for e in bloco.estacas) / n
    cy = sum(e.y for e in bloco.estacas) / n
    return math.hypot(p.x - cx, p.y - cy) <= TOL_CENTRO


def tirantes(bloco: Bloco, carga: Carregamento, gama_n: float, coef_d: float, d: float,
             largura_no: float = 0.0) -> dict[tuple[str, float], float]:
    """{("x", y) ou ("y", x): As (cm²)} de uma combinação ELU (`carga` com o peso próprio), sem a envoltória."""
    from estructo.fundacoes.blocos.bielas import braco_tqs, recuo_no_tqs
    from estructo.fundacoes.blocos.calculo import com_gama_n
    from estructo.fundacoes.blocos.reacoes import rigido_6gl
    rmax = max(r.normal for r in rigido_6gl(bloco, carga).estacas)
    if rmax <= 0:
        return {}
    so_pilares = com_gama_n(replace(carga, com_peso_proprio=False), gama_n)
    _x, z = braco_tqs(bloco, so_pilares, d, coef_d, largura_no)
    p = bloco.pilares[0]
    xs = [q[0] for q in p.contorno()]
    ys = [q[1] for q in p.contorno()]
    rx, ry = recuo_no_tqs(bloco)
    recuo_x, recuo_y = rx * (max(xs) - min(xs)), ry * (max(ys) - min(ys))
    fyd = bloco.fyk / GAMA_S * 1000.0                                   # kPa
    saida: dict[tuple[str, float], float] = {}
    for est in bloco.estacas:
        for direcao, c, pos in (("x", max(abs(est.x - p.x) - recuo_x, 0.0), est.y),
                                ("y", max(abs(est.y - p.y) - recuo_y, 0.0), est.x)):
            if c <= 1e-9:
                continue
            chave = (direcao, round(pos, 6))
            saida[chave] = max(saida.get(chave, 0.0), 1e4 * gama_n * rmax * c / z / fyd)
    return saida


def faixas(bloco: Bloco, combinacoes, gama_n: float, coef_d: float, d: float, largura_no: float = 0.0):
    """Envoltória das combinações ELU: tupla de `armacao.Faixa` (ordenada) ou None se o MBT não se aplica."""
    from estructo.fundacoes.blocos.armacao import Faixa
    from estructo.fundacoes.blocos.cargas import ELU
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    if not aplica(bloco):
        return None
    linhas: dict[tuple[str, float], float] = {}
    for c in combinacoes:
        if c.finalidade != ELU:
            continue
        try:
            t = tirantes(bloco, c.carregamento, gama_n, coef_d, d, largura_no)
        except ForaDoDominio:
            return None
        for k, a in t.items():
            linhas[k] = max(linhas.get(k, 0.0), a)
    if not linhas:
        return None
    return tuple(Faixa(dd, pos, a) for (dd, pos), a in sorted(linhas.items()))


def quadrado(bloco: Bloco, tolerancia: float) -> bool:
    """Bloco retangular de lados alinhados aos eixos com |Lx − Ly| ≤ tolerância (m): o TQS o considera «Quadrado» e
    iguala as armaduras X e Y pela maior (BLOCO.LST: «diferença de dimensões 0.0 <= 9.0 cm (critério de projeto).
    Armaduras igualadas (X,Y), pela maior»)."""
    pts = bloco.contorno
    if len(pts) != 4:
        return False
    xs = sorted({round(q[0], 6) for q in pts})
    ys = sorted({round(q[1], 6) for q in pts})
    if len(xs) != 2 or len(ys) != 2:
        return False
    return abs((xs[1] - xs[0]) - (ys[1] - ys[0])) <= tolerancia + 1e-9


def igualar_quadrado(bloco: Bloco, nec, tolerancia: float):
    """`Necessidades` com as faixas, a distribuição e a malha uniforme de x e y igualadas pela maior, no bloco
    «quadrado» (tolerância < 0 desliga)."""
    if tolerancia < 0 or not quadrado(bloco, tolerancia):
        return nec
    dirs = {f.direcao for f in nec.faixas}
    if not {"x", "y"} <= dirs:
        return nec
    amax = max(f.as_cm2 for f in nec.faixas if f.direcao in ("x", "y"))
    fx = tuple(replace(f, as_cm2=amax) if f.direcao in ("x", "y") else f for f in nec.faixas)
    dist = max(nec.as_dist_x, nec.as_dist_y)
    uni = max(nec.as_uniforme_x, nec.as_uniforme_y)
    return replace(nec, faixas=fx, as_dist_x=dist, as_dist_y=dist, as_uniforme_x=uni, as_uniforme_y=uni,
                   avisos=tuple(nec.avisos) + ("bloco quadrado (diferença dos lados dentro da tolerância do critério): "
                                               "armaduras de x e y igualadas pela maior, como o TQS (D-2365)",))
