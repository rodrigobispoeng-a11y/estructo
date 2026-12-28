"""D-2365 (20/12/2026, obra-padrão VI.11): tirantes principais dos blocos de 2 a 6 estacas pelo MBT do TQS. Sem Qt; kN,
m, cm².

Leitura do BLOCO.LST do TQS V26.8.42 da obra-padrão (B1 a B3: 4 estacas ø30 a 90 cm, bloco 150 × 150 × 60, estaca
5 cm no bloco, pilar 30 × 60; B4: 6 estacas 3 × 2, 240 × 230 × 110, pilar-parede 20 × 200) e o roteiro da rodada de
29/11 (`tqs-rodadas/R-blocos/mbt-trelica/RELATORIO.md`), método «Ibracon-MBT» (padrão do TQS de 2 a 6 estacas):

- a reação de cálculo é a MESMA em todas as estacas: Rd = 1,4·Fmx, Fmx = FEq/n, FEq = n·Rmáx do bloco rígido com o peso
  próprio (BLOCO.LST: «Fmx: FEq/Estacas»; critério «Considerar Peso Próprio no dimensionamento: SIM»). No Estructo,
  Rmáx = a maior reação do bloco rígido (`reacoes.rigido_6gl`) na combinação ELU, com o peso próprio;
- tirante por estaca na direção x: Rsx = Rd·cx/z, cx = distância em x do centro da estaca ao ponto a ap/4 do eixo do
  pilar (ap/3 com três colunas de estacas em x na grade 3 × 2, D-2447 e D-3860; nunca negativa; idem em y com bp/4); o tirante de uma linha de estacas é o maior Rs dela;
- z = COEFRED·(h − altura da estaca no bloco − x/2), COEFRED 0,90 (`bielas.braco_tqs` com `coef_d`), x pela tensão
  do pilar espraiada a 45° (D-706), sem passar de 0,85 da largura do bloco em cada direção (`largura_no`, D-2446);
- As = γn·Rs/fyd (o TQS multiplica a armadura por γn = 1,2, D-704).

Conferência (cm², BLOCO.LST): B1 Rd = 1,4·182,5/4 = 63,88 tf, x 10,1, z = 0,9·(55 − 5,05) = 44,96, cx = 45 − 7,5 =
37,5: As = 1,2·63,88·37,5/44,96/4,348 = 14,70 (TQS 14,7); B2 14,06 (14,1); B3 15,43 (15,4); B4 em y: Rd = 1,4·30,2,
cy = 85 − 50 = 35, z = 0,9·105 = 94,5: 4,32 (4,3); em x, cx = 90 − 20/3 = 83,3: 10,29 (TQS 10,3; três colunas, D-2447).

Vale para o pilar único com as estacas em grade completa. Pilar fora do centro (D-3122, BLOCO.LST da OBRA-8, 20 blocos de
duas estacas): o TQS faz a mesma conta com o pilar no centro das estacas e a excentricidade como momento, já dentro da FEq
(`centrado`); sobre a estaca, a treliça com a posição real daria tirante zero. O tirante com a posição e as reações reais fica como
piso (D-710).

Vários pilares (D-3786, BLOCO.LST da EST-OP-FUNDACOES, B6 sob o P9 e o P17): o TQS troca os pilares por um só, o menor retângulo
centrado nas estacas que os contém (`envolvente`, 180 × 30), com a resultante das cargas; o resto é a conta de cima. B6, 6 estacas,
FEq 115,0 tf, z 63,0: em x, c = 90 − 180/3 = 30 → 3,5 (TQS 3,5); em y, c = 45 − 30/4 = 37,5 → 4,4 (4,4). A treliça com cada pilar na
posição real (D-709) fica como piso.

Três estacas em triângulo equilátero, um pilar no centro (D-3787): a biela vai do centro da estaca ao ponto a 0,30·am do eixo do
pilar, na reta da estaca, am = (menor lado + maior lado)/2 com o maior limitado a 2 vezes o menor; o tirante de cada lado é
Rs = Rd·c/(z·√3), igual nos três. Lido em cinco blocos de três pilares diferentes (ver `docs/duvidas/D-3787.md`).

Cinco estacas (D-3861): em pentágono regular, a conta do triângulo com o nó a 0,25·am do eixo e a decomposição da força radial nos dois
lados, Rs = Rd·c/(z·2·sen 36°); no quadrado com uma estaca no centro, a conta da grade, Rd = 1,4·FEq/5 (a central não dá tirante); em malha
distribuída o TQS multiplica a soma por 1,25 (D-705).
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, retangulo

GAMA_S = 1.15                 # NBR 6118:2023, 12.4.1
ESTACAS_MBT = (2, 6)          # «Método de cálculo (2 a 6 est.): Ibracon-MBT» (BLOCO.LST)
TOL_CENTRO = 1e-3             # m, pilar no centroide das estacas
TOL_LADOS = 0.01              # m, diferença dos lados do polígono de estacas ainda regular
RECUO_POLIGONO = {3: 0.30, 5: 0.25}      # nó da biela, fração de am a partir do eixo do pilar (D-3787 e D-3861)


def aplica(bloco: Bloco, excentrico: bool = False) -> bool:
    """MBT do TQS: um pilar, centrado no centroide das estacas (ou fora dele, com `excentrico`, D-3122), 2 a 6 estacas
    verticais em grade completa."""
    return grade_com_pilar_centrado(bloco, ESTACAS_MBT, excentrico)


def grade_com_pilar_centrado(bloco: Bloco, limites: tuple[int, int], excentrico: bool = False) -> bool:
    """Um pilar no centroide das estacas, verticais, em grade completa e com o número dentro de `limites` (D-2444)."""
    from estructo.fundacoes.blocos.armacao import em_grade
    n = len(bloco.estacas)
    if len(bloco.pilares) != 1 or not limites[0] <= n <= limites[1] or not em_grade(bloco):
        return False
    if any(abs(e.inclinacao) > 1e-9 for e in bloco.estacas):
        return False
    return excentrico or _fora_do_centro(bloco) <= TOL_CENTRO


def _centro_das_estacas(bloco: Bloco) -> tuple[float, float]:
    n = len(bloco.estacas)
    return sum(e.x for e in bloco.estacas) / n, sum(e.y for e in bloco.estacas) / n


def _fora_do_centro(bloco: Bloco) -> float:
    p, (cx, cy) = bloco.pilares[0], _centro_das_estacas(bloco)
    return math.hypot(p.x - cx, p.y - cy)


def centrado(bloco: Bloco, carga: Carregamento) -> tuple[Bloco, Carregamento]:
    """D-3122: o bloco com o pilar no centro das estacas e os esforços dele transportados para lá (estática: M' = M + r × F),
    com as mesmas reações de estaca. É o modelo do TQS no pilar excêntrico."""
    p, (cx, cy) = bloco.pilares[0], _centro_das_estacas(bloco)
    pts = p.contorno()
    meio = [(min(q[k] for q in pts) + max(q[k] for q in pts)) / 2 for k in (0, 1)]
    dx, dy = meio[0] - cx, meio[1] - cy                       # do centro das estacas ao centro da seção
    e = carga.esforcos.get(p.id)
    novo = replace(p, x=p.x - dx, y=p.y - dy)
    if e is None:
        return replace(bloco, pilares=(novo,)), carga
    e2 = replace(e, Mx=e.Mx - dy * e.N, My=e.My + dx * e.N, T=e.T + dx * e.Vy - dy * e.Vx)
    return replace(bloco, pilares=(novo,)), replace(carga, esforcos={**carga.esforcos, p.id: e2})


def envolvente(bloco: Bloco, carga: Carregamento) -> tuple[Bloco, Carregamento]:
    """D-3786: o bloco com um pilar só, o menor retângulo centrado nas estacas que contém todos, e a resultante dos esforços levada
    para lá (estática: M' = M + r × F), com as mesmas reações de estaca."""
    cx, cy = _centro_das_estacas(bloco)
    pts = [q for p in bloco.pilares for q in p.contorno()]
    a, b = 2.0 * max(abs(q[0] - cx) for q in pts), 2.0 * max(abs(q[1] - cy) for q in pts)
    soma = Esforcos()
    for p in bloco.pilares:
        e = carga.esforcos.get(p.id)
        if e is not None:
            dx, dy = p.x - cx, p.y - cy
            soma = soma + replace(e, Mx=e.Mx - dy * e.N, My=e.My + dx * e.N, T=e.T + dx * e.Vy - dy * e.Vx)
    um = replace(bloco.pilares[0], x=cx, y=cy, poligono=retangulo(a, b), rotacao=0.0, perfis=())
    return replace(bloco, pilares=(um,)), replace(carga, esforcos={um.id: soma})


def triangular(bloco: Bloco) -> float | None:
    """D-3787: o lado (m) do triângulo equilátero das três estacas verticais com um pilar no centro delas; senão None."""
    es = bloco.estacas
    if len(es) != 3 or len(bloco.pilares) != 1 or any(abs(e.inclinacao) > 1e-9 for e in es) or _fora_do_centro(bloco) > TOL_CENTRO:
        return None
    lados = [math.dist((a.x, a.y), (b.x, b.y)) for a, b in ((es[0], es[1]), (es[1], es[2]), (es[2], es[0]))]
    return sum(lados) / 3.0 if max(lados) - min(lados) <= TOL_LADOS else None


def pentagono(bloco: Bloco) -> float | None:
    """D-3861: o lado (m) do pentágono regular das cinco estacas verticais com um pilar no centro delas; senão None."""
    es = bloco.estacas
    if len(es) != 5 or len(bloco.pilares) != 1 or any(abs(e.inclinacao) > 1e-9 for e in es) or _fora_do_centro(bloco) > TOL_CENTRO:
        return None
    return lado_do_pentagono(es)


def lado_do_pentagono(es) -> float | None:
    """O lado (m) do pentágono regular formado por cinco estacas; None se não formam um."""
    if len(es) != 5:
        return None
    cx, cy = sum(e.x for e in es) / 5.0, sum(e.y for e in es) / 5.0
    if min(math.dist((e.x, e.y), (cx, cy)) for e in es) <= TOL_LADOS:                  # uma no centro: não é polígono
        return None
    volta = sorted(es, key=lambda e: math.atan2(e.y - cy, e.x - cx))
    lados = [math.dist((a.x, a.y), (b.x, b.y)) for a, b in zip(volta, volta[1:] + volta[:1])]
    raios = [math.dist((e.x, e.y), (cx, cy)) for e in es]
    regular = max(lados) - min(lados) <= TOL_LADOS and max(raios) - min(raios) <= TOL_LADOS
    return sum(lados) / 5.0 if regular else None


def quadrado_com_centro(estacas) -> bool:
    """D-3861: cinco estacas verticais, quatro nos cantos de um quadrado de lados nos eixos e uma no centro dele."""
    if len(estacas) != 5 or any(abs(e.inclinacao) > 1e-9 for e in estacas):
        return False
    cx, cy = sum(e.x for e in estacas) / 5.0, sum(e.y for e in estacas) / 5.0
    dist = sorted((abs(e.x - cx), abs(e.y - cy)) for e in estacas)
    meio = dist[-1][0]
    cantos = {(e.x > cx, e.y > cy) for e in estacas if max(abs(e.x - cx), abs(e.y - cy)) > TOL_LADOS}
    return (max(dist[0]) <= TOL_CENTRO and len(cantos) == 4 and meio > TOL_LADOS
            and all(abs(v - meio) <= TOL_LADOS for q in dist[1:] for v in q))


def tirante_poligonal(bloco: Bloco, combinacoes, gama_n: float, coef_d: float, d: float, largura_no: float = 0.0,
                      estacas: tuple[int, ...] = (3, 5)) -> float | None:
    """D-3787 e D-3861: As (cm²) do tirante de cada lado do bloco de três estacas em triângulo ou de cinco em pentágono (`estacas`: os
    casos aceitos), envoltória das combinações ELU; None fora do domínio do método."""
    from estructo.fundacoes.blocos.bielas import braco_tqs
    from estructo.fundacoes.blocos.calculo import com_gama_n
    from estructo.fundacoes.blocos.cargas import ELU
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio, rigido_6gl
    n = len(bloco.estacas)
    lado = None if n not in estacas else triangular(bloco) if n == 3 else pentagono(bloco)
    if lado is None:
        return None
    s = 2.0 * math.sin(math.pi / n)                            # raio = lado/s; força radial = s·tirante do lado
    a, b = _lados_do_pilar(bloco.pilares[0])
    menor, maior = min(a, b), max(a, b)
    c = lado / s - RECUO_POLIGONO[n] * (menor + min(maior, 2.0 * menor)) / 2.0
    if c <= 1e-9:
        return None
    pior = 0.0
    for comb in combinacoes:
        if comb.finalidade != ELU:
            continue
        carga = comb.carregamento
        try:
            rmax = max(r.normal for r in rigido_6gl(bloco, carga).estacas)
        except ForaDoDominio:
            return None
        if rmax <= 0.0:
            continue
        _x, z = braco_tqs(bloco, com_gama_n(replace(carga, com_peso_proprio=False), gama_n), d, coef_d, largura_no, c_biela=c)
        pior = max(pior, 1e4 * gama_n * rmax * c / (z * s) / (bloco.fyk / GAMA_S * 1000.0))
    return pior or None


def _lados_do_pilar(p) -> tuple[float, float]:
    """Os lados da seção do pilar nos eixos dela (o menor retângulo que a contém sem o giro)."""
    xs, ys = [q[0] for q in p.poligono], [q[1] for q in p.poligono]
    return max(xs) - min(xs), max(ys) - min(ys)


def tirantes(bloco: Bloco, carga: Carregamento, gama_n: float, coef_d: float, d: float,
             largura_no: float = 0.0) -> dict[tuple[str, float], float]:
    """{("x", y) ou ("y", x): As (cm²)} de uma combinação ELU (`carga` com o peso próprio), sem a envoltória."""
    from estructo.fundacoes.blocos.bielas import braco_tqs, recuo_no_tqs
    from estructo.fundacoes.blocos.calculo import com_gama_n
    from estructo.fundacoes.blocos.reacoes import rigido_6gl
    reais = {r.id: r.normal for r in rigido_6gl(bloco, carga).estacas}
    rmax = max(reais.values())
    if rmax <= 0:
        return {}
    excentrico = _fora_do_centro(bloco) > TOL_CENTRO
    real = bloco.pilares[0].contorno()
    if excentrico:                                                      # D-3122
        bloco, carga = centrado(bloco, carga)
    so_pilares = com_gama_n(replace(carga, com_peso_proprio=False), gama_n)
    _x, z = braco_tqs(bloco, so_pilares, d, coef_d, largura_no)
    p = bloco.pilares[0]
    xs = [q[0] for q in p.contorno()]
    ys = [q[1] for q in p.contorno()]
    rx, ry = recuo_no_tqs(bloco)
    recuo_x, recuo_y = rx * (max(xs) - min(xs)), ry * (max(ys) - min(ys))
    fyd = bloco.fyk / GAMA_S * 1000.0                                   # kPa
    saida: dict[tuple[str, float], float] = {}
    if excentrico:                    # piso: a reação de cada estaca no braço até o pilar na posição real (D-710)
        mx, my = ((min(q[k] for q in real) + max(q[k] for q in real)) / 2 for k in (0, 1))
        for est in bloco.estacas:
            for direcao, c, pos in (("x", abs(est.x - mx) - recuo_x, est.y), ("y", abs(est.y - my) - recuo_y, est.x)):
                if c > 1e-9 and reais[est.id] > 0:
                    chave = (direcao, round(pos, 6))
                    saida[chave] = max(saida.get(chave, 0.0), 1e4 * gama_n * reais[est.id] * c / z / fyd)
    for est in bloco.estacas:
        for direcao, c, pos in (("x", max(abs(est.x - p.x) - recuo_x, 0.0), est.y),
                                ("y", max(abs(est.y - p.y) - recuo_y, 0.0), est.x)):
            if c <= 1e-9:
                continue
            chave = (direcao, round(pos, 6))
            saida[chave] = max(saida.get(chave, 0.0), 1e4 * gama_n * rmax * c / z / fyd)
    return saida


def faixas(bloco: Bloco, combinacoes, gama_n: float, coef_d: float, d: float, largura_no: float = 0.0,
           excentrico: bool = False, varios: bool = False, cinco: bool = False):
    """Envoltória das combinações ELU: tupla de `armacao.Faixa` (ordenada) ou None se o MBT não se aplica."""
    from estructo.fundacoes.blocos.armacao import Faixa
    from estructo.fundacoes.blocos.cargas import ELU
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    unir = varios and len(bloco.pilares) > 1                            # D-3786
    centro = cinco and len(bloco.pilares) == 1 and quadrado_com_centro(bloco.estacas) and _fora_do_centro(bloco) <= TOL_CENTRO
    if not centro and not aplica(replace(bloco, pilares=bloco.pilares[:1]) if unir else bloco, excentrico or unir):
        return None
    linhas: dict[tuple[str, float], float] = {}
    for c in combinacoes:
        if c.finalidade != ELU:
            continue
        try:
            b2, carga = envolvente(bloco, c.carregamento) if unir else (bloco, c.carregamento)
            t = tirantes(b2, carga, gama_n, coef_d, d, largura_no)
        except ForaDoDominio:
            return None
        for k, a in t.items():
            linhas[k] = max(linhas.get(k, 0.0), a)
    if not linhas:
        return None
    return tuple(Faixa(dd, pos, a) for (dd, pos), a in sorted(linhas.items()))


def com_piso(fx, piso):
    """As faixas `fx` com o maior As entre elas e as de `piso` na mesma linha; a linha que só o piso tem entra."""
    chave = lambda f: (f.direcao, round(f.posicao, 4))                                      # noqa: E731
    saida = {chave(f): f for f in piso}
    for f in fx:
        k = chave(f)
        saida[k] = replace(f, as_cm2=max(f.as_cm2, saida[k].as_cm2 if k in saida else 0.0))
    return tuple(saida[k] for k in sorted(saida))


def nos_lados(bloco: Bloco, nec, a_s: float):
    """D-3787 e D-3861: `Necessidades` com pelo menos `a_s` (cm²) no tirante de cada lado do triângulo ou do pentágono de estacas: a
    treliça, com as reações reais, fica como piso."""
    from estructo.fundacoes.blocos.armacao import Faixa, lado_entre
    cx, cy = _centro_das_estacas(bloco)
    es = sorted(bloco.estacas, key=lambda e: math.atan2(e.y - cy, e.x - cx))
    novos = dict(lado_entre((a.x, a.y), (b.x, b.y), a_s) for a, b in zip(es, es[1:] + es[:1]))
    for v in nec.lados:
        k, v = lado_entre((v.xa, v.ya), (v.xb, v.yb), v.as_cm2)
        novos[k] = replace(v, as_cm2=max(v.as_cm2, novos[k].as_cm2)) if k in novos else v
    dos_eixos = [Faixa("x", v.ya, a_s) if ang < 0.01 or ang > 179.99 else Faixa("y", v.xa, a_s)
                 for (ang, _d), v in novos.items() if min(ang % 90.0, 90.0 - ang % 90.0) < 0.01]
    # a malha uniforme (reserva da D-437) leva a mesma soma dos tirantes cortados: dois lados em qualquer seção
    fator = max([a_s / f.as_cm2 for f in nec.faixas if f.as_cm2 > 0.0] + [a_s / v.as_cm2 for v in nec.lados if v.as_cm2 > 0.0] + [1.0])
    return replace(nec, faixas=com_piso(dos_eixos, nec.faixas), lados=tuple(novos[k] for k in sorted(novos)),
                   as_uniforme_x=nec.as_uniforme_x * fator, as_uniforme_y=nec.as_uniforme_y * fator,
                   avisos=tuple(nec.avisos) + ("tirantes dos lados pelo MBT do TQS: a mesma reação em todas as estacas (n·Rmáx "
                                               "com o peso próprio), Rs = Rd·c/(z·2·sen(180°/n)) (D-3787, D-3861)",))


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
