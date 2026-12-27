"""Q.5a e Q.5c: bielas e tirantes do bloco rígido (proposta, seção 3; ADR-0010, C). Sem Qt; kN, m, MPa.

B1 — Blévot e Frémy (1967), fórmulas fechadas para 2, 3 e 4 estacas com um pilar centrado (como apresentadas na
literatura brasileira; o oráculo de bibliografia robusta com página é o Q.5a2, D-208). Nó superior a ap/4
do centro do pilar (cada metade ou quarto do pilar leva a sua parcela), nó inferior na altura útil d:
  2 estacas:  tg θ = d/(e/2 − ap/4);            tirante  R = 1,15·Nd·(2e − ap)/(8d) (IBRACON eq. 14.67)
  3 estacas:  tg θ = d/(e·√3/3 − 0,3·ap);       radial   R' = Nd·(e·√3 − 0,9·ap)/(9d); nos lados R = R'·√3/3
  4 estacas:  tg θ = d/(e·√2/2 − ap·√2/4);      nos lados R = Nd·(2e − ap)/(16d) (diagonal R·√2)
Tensões nas bielas (Blévot): junto ao pilar Nd/(Ap·sen²θ); junto à estaca Nd/(n·Ae·sen²θ). Limites da NBR 6118:2023,
22.3.2: fcd1 = 0,85·αv2·fcd nos nós CCC (pilar) e fcd3 = 0,72·αv2·fcd nos nós CCT (estaca), αv2 = 1 − fck/250.

B3 — treliça espacial gerada (NBR 6118:2023, 22.3.1 e 22.7.3: modelo biela-tirante tridimensional com as reações
obtidas antes):
1. a seção de cada pilar, de qualquer forma, é cortada pela linha neutra da tensão linear σ = c0 + c1·x + c2·y da
   flexão composta elástica (∫σ = N, ∫xσ = My, ∫yσ = −Mx); a parte comprimida e a tracionada são divididas em
   sub-regiões (`geometria.dividir_secao`, D-204) e cada uma recebe a resultante de σ; o nó superior fica
   no ponto de aplicação dessa resultante, na cota d' + β·d (β = 1 é Blévot; β = 0,85 é Montoya, D-202);
2. nós inferiores no eixo de cada estaca, na cota d' do tirante; as reações das estacas (do método de reações, só
   com as cargas dos pilares) entram como forças nesses nós, e a treliça fica autoequilibrada (22.3.1);
   O cortante e a torção vão aos nós do pilar de modo que Σf = (Vx, Vy) e Σ r × f = (Mx, My, T) no ponto do pilar; a
   mudança de cota dos cortantes e das forças horizontais das estacas volta aos pilares, repartida por N (equilíbrio
   conferido antes de resolver);
3. bielas de cada nó superior às estacas com tg θ entre 0,57 e 2 (22.3.1; D-200), ou à estaca mais próxima com a
   violação apontada; estaca comprimida sem biela na faixa liga ao nó superior mais próximo; barras horizontais entre os nós do mesmo pilar (região nodal) e entre pilares diferentes;
   tirantes inferiores pelo contorno convexo das estacas e pelas arestas de Delaunay das estacas internas;
   Q.5d: a estaca tracionada recebe uma barra de suspensão vertical até um nó na cota do topo, ligado aos nós do pilar
   (tirante superior) e com bielas até as estacas comprimidas; nenhuma biela chega à estaca tracionada. A sub-região
   tracionada do pilar recebe uma barra de arranque vertical até um nó na cota do tirante, ligado por tirantes às
   estacas e com bielas de todos os nós comprimidos do topo (a ancoragem do arranque é verificada no Q.5f);
4. solução elástica pelo método das forças: mínimo de Σ t²·L/(EA) com B·t = −f (equilíbrio dos nós) e bielas só
   comprimidas (programa quadrático no espaço nulo de B, SLSQP); EA das bielas = Ec·Ae, dos tirantes = Es·As com
   As = |T|/fyd iterado (começa em 1 cm²); tirante superior comprimido também com EA do aço (D-214);
5. alternativa por mínimo volume de aço: programação linear (scipy `linprog`, HiGHS) com bielas só comprimidas e
   custo L só na tração de tirantes, tirantes superiores e região nodal (Schlaich, Schäfer e Jennewein, 1987, caminho
   de carga); tirante inferior comprimido é o concreto entre as estacas (D-214).
Recusa com motivo: topologia sem solução só com bielas comprimidas ou mecanismo (resíduo), que ficam para a edição da
treliça (Q.5e). A estaca inclinada entra com o nó no eixo, na cota do tirante, e a força ao longo do eixo.
As = T/fyd (22.3.3).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np
from scipy.linalg import null_space
from scipy.optimize import linprog, minimize, nnls
from scipy.spatial import ConvexHull, Delaunay

from estructo.fundacoes.blocos.contrato import Bloco, Carregamento
from estructo.normas import materiais_6118 as mt
from estructo.fundacoes.blocos.geometria import dividir_secao, integrais, recortar
from estructo.fundacoes.blocos.reacoes import ForaDoDominio, ResultadoReacoes, rigido_6gl

TG_MIN, TG_MAX = 0.57, 2.0          # NBR 6118:2023, 22.3.1 (tangente da inclinação das bielas)
GAMA_C, GAMA_S = 1.4, 1.15          # NBR 6118:2023, 12.4.1 (combinações normais)
ES = 210_000.0                       # MPa, NBR 6118:2023, 8.3.5
ACO = ("tirante", "superior", "arranque", "suspensao")     # barras de aço (EA do aço e As = T/fyd)


def alpha_v2(fck: float) -> float:
    """NBR 6118:2023, 22.3.2 (com 17.4.2.2): αv2 = 1 − fck/250, fck em MPa, o da classe (D-2434; TensLimP do BLOCO.LST)."""
    return 1.0 - mt.fck_da_classe(fck) / 250.0


def limites_nos(fck: float, gama_c: float = GAMA_C) -> dict:
    """fcd1, fcd2, fcd3 em kPa (NBR 6118:2023, 22.3.2)."""
    fcd = fck / gama_c * 1000.0
    a = alpha_v2(fck)
    return {"CCC": 0.85 * a * fcd, "CTT": 0.60 * a * fcd, "CCT": 0.72 * a * fcd}


def modulo_ecs(fck: float) -> float:
    """Ecs em kPa (NBR 6118:2023, 8.2.8, agregado granítico αE = 1,0): Eci = 5600·√fck; αi = 0,8 + 0,2·fck/80 ≤ 1."""
    return mt.ecs(fck) * 1000.0                     # `normas.materiais_6118` (otimização, item 5)


# ----------------------------------------------------------------------------------------------------- B1 Blévot
@dataclass(frozen=True)
class ResultadoBlevot:
    n: int
    theta: float                    # graus, em relação à horizontal
    tirante_lado: float             # kN, tirante entre estacas vizinhas (lado)
    tirante_radial: float           # kN, componente horizontal da biela na estaca (radial)
    sigma_pilar: float              # kPa
    sigma_estaca: float             # kPa
    limite_pilar: float             # kPa (fcd1)
    limite_estaca: float            # kPa (fcd3)
    avisos: tuple[str, ...] = ()


FATOR_BLEVOT_2 = 1.15     # IBRACON v. 2 (2023), eq. 14.67, p. 398: ajuste de Blévot e Frémy (1967) aos ensaios


def blevot(n: int, Nd: float, e: float, ap: float, d: float, Ap: float, Ae: float, fck: float,
           ap_y: float | None = None, fator_2: float = FATOR_BLEVOT_2) -> ResultadoBlevot:
    """B1 para n = 2, 3 ou 4 estacas (fórmulas no cabeçalho); e = distância entre eixos de estacas vizinhas,
    ap = lado do pilar na direção do tirante, Ap e Ae áreas do pilar e de uma estaca.

    Q.5k8 (rodada F4 a F7 da ponte TQS de 30/11/2026, conferida na listagem):
    - 2 estacas: o tirante leva o fator 1,15 de Blévot e Frémy (IBRACON v. 2, 2023, eq. 14.67, p. 398; o exemplo
      numérico da p. 408 do mesmo livro o omite: passar `fator_2=1.0` para reproduzi-lo). O TQS aplica o 1,15.
    - 4 estacas, pilar retangular: `ap_y` é o lado na outra direção; a biela vai do ponto (ap/4, ap_y/4) do pilar ao
      centro da estaca, tg θ = d/√((e/2 − ap/4)² + (e/2 − ap_y/4)²) (o TQS dá um θ só para as duas direções); o tirante
      do lado paralelo a ap continua Nd·(2e − ap)/(16d). Com ap_y = ap é a eq. 14.88."""
    if n == 2:
        horiz = e / 2 - ap / 4
        radial = fator_2 * Nd * (2 * e - ap) / (8 * d)
        lado = radial
    elif n == 3:
        horiz = e * math.sqrt(3) / 3 - 0.3 * ap
        radial = Nd * (e * math.sqrt(3) - 0.9 * ap) / (9 * d)
        lado = radial * math.sqrt(3) / 3
    elif n == 4:
        apy = ap if ap_y is None else ap_y
        horiz = math.hypot(e / 2 - ap / 4, e / 2 - apy / 4)
        lado = Nd * (2 * e - ap) / (16 * d)
        radial = lado * math.sqrt(2)
    else:
        raise ForaDoDominio("Blévot: só 2, 3 ou 4 estacas com um pilar centrado")
    theta = math.atan2(d, horiz)
    s2 = math.sin(theta) ** 2
    lim = limites_nos(fck)
    avisos = []
    if not 45.0 <= math.degrees(theta) <= 55.0:
        avisos.append(f"θ = {math.degrees(theta):.1f}° fora da faixa ensaiada por Blévot (45° a 55°)")
    return ResultadoBlevot(n, math.degrees(theta), lado, radial, Nd / (Ap * s2), Nd / (n * Ae * s2),
                           lim["CCC"], lim["CCT"], tuple(avisos))


# ----------------------------------------------------------------------------------------------------- B3 treliça
@dataclass(frozen=True)
class No:
    id: str
    xyz: tuple[float, float, float]
    tipo: str                        # "pilar" (superior), "estaca" (inferior), "suspensao" (topo sobre estaca
                                     # tracionada) ou "arranque" (base sob a parte tracionada do pilar)
    dono: str                        # id do pilar ou da estaca
    forca: tuple[float, float, float] = (0.0, 0.0, 0.0)   # força externa (kN)
    area: float = 0.0                # m², área da sub-região do pilar ou da estaca (ou da barra do arranque)
    bitola: float = 0.0              # mm, barra do arranque vinda do pilar (Q.5d3); 0 = tensão linear provisória
    fyk: float = 0.0                 # MPa, aço dessa barra


@dataclass(frozen=True)
class Barra:
    i: int
    j: int
    tipo: str                        # "biela", "tirante" (inferior), "nodal" (compressão na região do pilar) ou
                                     # "superior" (entre pilares: tirante superior se tracionada, biela se comprimida),
                                     # "suspensao" (estaca tracionada até o topo) ou "arranque" (pilar até a base)
    ativa: bool = True


@dataclass(frozen=True)
class BarraResultado:
    barra: Barra
    forca: float                     # kN, tração > 0
    comprimento: float
    theta: float | None = None       # graus em relação à horizontal (bielas)
    as_nec: float = 0.0              # m², tirantes: |T|/fyd
    sigma_topo: float | None = None  # kPa, biela junto ao pilar (None nos nós de arranque e suspensão, sem área)
    sigma_base: float | None = None  # kPa, biela junto à estaca


@dataclass(frozen=True)
class ModeloBT:
    nos: tuple[No, ...]
    barras: tuple[Barra, ...]
    d_linha: float
    braco: float                     # m, z = β·d
    avisos: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResultadoBT:
    modelo: ModeloBT
    solucao: str                     # "elástica" ou "mínimo aço"
    barras: tuple[BarraResultado, ...]
    residuo: float                   # kN, |B·t + f| (0 = equilíbrio)
    avisos: tuple[str, ...] = ()


def _sigma_linear(poligono, N, Mx, My) -> tuple[float, float, float, float, float]:
    """(c0, c1, c2) de σ = c0 + c1·x + c2·y (compressão > 0) com ∫σ = N, ∫xσ = My, ∫yσ = −Mx (x, y em relação ao
    ponto de referência do pilar, que não precisa ser o centroide), mais o centroide."""
    g = integrais(poligono)
    A = np.array([[g.a, g.sx, g.sy], [g.sx, g.ixx, g.ixy], [g.sy, g.ixy, g.iyy]])
    c = np.linalg.solve(A, np.array([N, My, -Mx]))
    return c[0], c[1], c[2], *g.centroide


def _resultante(sub, c0, c1, c2) -> tuple[float, float, float, float]:
    """(F, x, y, área) da resultante de σ linear sobre a sub-região."""
    g = integrais(sub)
    F = c0 * g.a + c1 * g.sx + c2 * g.sy
    mx = c0 * g.sx + c1 * g.ixx + c2 * g.ixy
    my = c0 * g.sy + c1 * g.ixy + c2 * g.iyy
    if abs(F) <= 1e-12:
        return F, *g.centroide, g.a
    return F, mx / F, my / F, g.a


def _dentro(poli, x: float, y: float, tol: float = 1e-6) -> bool:
    """Ponto no polígono simples (paridade de cruzamentos) ou a menos de `tol` do contorno."""
    n, dentro = len(poli), False
    for k in range(n):
        (x0, y0), (x1, y1) = poli[k], poli[(k + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else min(1.0, max(0.0, ((x - x0) * dx + (y - y0) * dy) / L2))
        if math.hypot(x - x0 - t * dx, y - y0 - t * dy) <= tol:
            return True
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * dx / dy:
            dentro = not dentro
    return dentro


def _partes_com_aco(pid, poli, ref, N, Mx, My, arr, comb) -> tuple[list, dict]:
    """Q.5d3: partes da seção do pilar com o arranque vindo do dimensionamento do pilar. Cada barra tracionada vira uma
    parte com a força do aço (negativa, na posição da barra); a compressão (concreto e barras comprimidas) é o resto,
    por estática: Nc = N − ΣFt, ∫x·σc = My − ΣFt·x, ∫y·σc = −Mx − ΣFt·y (convenção do cabeçalho).
    Hipótese D-244 (conservadora no sentido de não inventar a zona comprimida do ELU, que o contrato não traz): a
    compressão é repartida pelas sub-regiões comprimidas da tensão linear desse resto (`dividir_secao`), com as forças
    corrigidas pelo menor ajuste (mínimos quadrados) que reproduz exatamente (Nc, ∫x·σc, ∫y·σc); se o ajuste deixar
    alguma parte sem compressão, um nó só na resultante. Devolve as partes (F, x, y, área) e {índice: barra}."""
    fs = arr.forcas[comb]
    if len(fs) != len(arr.barras):
        raise ValueError(f"pilar {pid}: arranque com {len(fs)} forças para {len(arr.barras)} barras ({comb})")
    rel = [(b.x - ref[0], b.y - ref[1]) for b in arr.barras]
    fora = [k + 1 for k, (x, y) in enumerate(rel) if not _dentro(poli, x, y)]
    if fora:
        raise ValueError(f"pilar {pid}: barra(s) {fora} do arranque fora da seção; conferir a origem do bloco "
                         "(`arranque.no_bloco`)")
    trac = arr.tracionadas(comb)
    Nc = N - sum(fs[i] for i in trac)
    Sx = My - sum(fs[i] * rel[i][0] for i in trac)
    Sy = -Mx - sum(fs[i] * rel[i][1] for i in trac)
    if Nc <= 1e-9:
        raise ForaDoDominio(f"pilar {pid}: sem compressão na seção com o arranque de {comb}")
    xr, yr = Sx / Nc, Sy / Nc
    if not _dentro(poli, xr, yr, 1e-4):
        raise ForaDoDominio(f"pilar {pid}: a resultante de compressão com o arranque de {comb} cai fora da seção "
                            f"({xr:.3f}; {yr:.3f}); os esforços do bloco e os da base do pilar não conferem")
    c0, c1, c2, _, _ = _sigma_linear(poli, Nc, -Sy, Sx)
    comp = poli if abs(c1) + abs(c2) < 1e-12 else recortar(poli, -c1, -c2, c0)
    regioes = ([s_ for s_ in dividir_secao(comp, secao=poli)] if len(comp) >= 3 and integrais(comp).a > 1e-12
               else [])                                          # D-1890
    base = [pt for pt in (_resultante(s_, c0, c1, c2) for s_ in regioes) if pt[0] > 1e-9]
    zona = getattr(arr, "zonas", {}).get(comb)
    # Q.5d4 (D-244 decidida): zona comprimida do ELU do pilar; seção vazada (furos) fica na hipótese da D-244 até o
    # PilarNoBloco ter furos (a integral por sub-região contaria concreto no furo)
    if zona is not None and zona.poligonos and not zona.furos:
        base_zona = _partes_da_zona(zona, ref, arr, fs)
        if base_zona:
            base = base_zona
    partes = [(Nc, xr, yr, integrais(comp).a if regioes else integrais(poli).a)]
    if len(base) > 1:
        A = np.array([[1.0] * len(base), [x for _, x, _, _ in base], [y for _, _, y, _ in base]])
        f0 = np.array([F for F, *_ in base])
        alvo = np.array([Nc, Sx, Sy])
        F = f0 + np.linalg.lstsq(A, alvo - A @ f0, rcond=None)[0]
        if F.min() < 0:                                   # mínimo de |F − f0|² com A·F = alvo e F ≥ 0 (programa
            r = minimize(lambda v: float((v - f0) @ (v - f0)), np.clip(F, 0, None), jac=lambda v: 2 * (v - f0),
                         method="SLSQP", bounds=[(0, None)] * len(f0),        # quadrático pequeno)
                         constraints=[{"type": "eq", "fun": lambda v: A @ v - alvo, "jac": lambda v: A}],
                         options={"ftol": 1e-14, "maxiter": 200})
            F = np.where(r.x < 1e-9 * Nc, 0.0, r.x)
        if np.linalg.norm(A @ F - alvo) <= 1e-7 * (1 + Nc) and F.max() > 0:
            usados = [(float(Fk), x, y, a) for Fk, (_, x, y, a) in zip(F, base) if Fk > 0.05 * Nc]
            # parte com menos de 5 % de Nc sai (nó quase sem compressão não leva o cortante pelas bielas); refaz o
            # ajuste exato só nos nós que ficaram
            if len(usados) > 1:
                A2 = np.array([[1.0] * len(usados), [u[1] for u in usados], [u[2] for u in usados]])
                F2 = np.array([u[0] for u in usados])
                F2 = F2 + np.linalg.lstsq(A2, alvo - A2 @ F2, rcond=None)[0]
                if F2.min() > 0 and np.linalg.norm(A2 @ F2 - alvo) <= 1e-9 * (1 + Nc):
                    partes = [(float(Fk), x, y, a) for Fk, (_, x, y, a) in zip(F2, usados)]
        if len(partes) == 1:                              # resultante fora do alcance das sub-regiões: o mesmo
            # arranjo, com as forças da tensão linear na proporção, transladado para a resultante e encolhido em
            # torno dela até caber na seção (Σ F·(p − r) = 0 se mantém, então a resultante fica exata)
            Fb = f0 * Nc / f0.sum()
            c = (Fb @ A[1:].T) / Nc
            for t in (1.0 / 2 ** k for k in range(30)):
                pos = [(xr + t * (x - c[0]), yr + t * (y - c[1])) for _, x, y, _ in base]
                if all(_dentro(poli, *q) for q in pos):
                    partes = [(float(Fk), q[0], q[1], a * t * t) for Fk, q, (_, _, _, a) in zip(Fb, pos, base)]
                    break
    barras = {}
    for i in trac:
        b = arr.barras[i]
        barras[len(partes)] = b
        partes.append((fs[i], rel[i][0], rel[i][1], math.pi * (b.bitola_mm / 1000) ** 2 / 4))
    return partes, barras


def _dentro_varios(poli, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """PG.61: `_dentro(poli, x, y, 0.0)` de muitos pontos: as mesmas contas por aresta, em vetores."""
    dentro, no_contorno = np.zeros(len(x), dtype=bool), np.zeros(len(x), dtype=bool)
    n = len(poli)
    for k in range(n):
        (x0, y0), (x1, y1) = poli[k], poli[(k + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = np.zeros(len(x)) if L2 == 0 else np.minimum(1.0, np.maximum(0.0, ((x - x0) * dx + (y - y0) * dy) / L2))
        no_contorno |= (x - x0 - t * dx == 0.0) & (y - y0 - t * dy == 0.0)
        if dy != 0.0:                       # aresta horizontal não cruza
            dentro ^= ((y0 > y) != (y1 > y)) & (x < x0 + (y - y0) * dx / dy)
    return dentro | no_contorno


def _integrar(sub, sigma, n: int = 24) -> tuple[float, float, float]:
    """(F, ∫x·σ, ∫y·σ) de σ(x, y) sobre o polígono pela regra do ponto médio numa grade n × n da caixa envolvente
    (exata para σ constante em polígono de lados alinhados à grade; o ajuste final da treliça fecha o equilíbrio).
    PG.61 (24/12/2026, blocos da OBRA-7): `sigma` recebe os vetores de x e y dos pontos de dentro; as somas seguem na
    ordem da grade, uma parcela por vez (iguais bit a bit às do laço)."""
    xs, ys = [p[0] for p in sub], [p[1] for p in sub]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    hx, hy = (x1 - x0) / n, (y1 - y0) / n
    meio = np.arange(n) + 0.5
    x, y = np.repeat(x0 + meio * hx, n), np.tile(y0 + meio * hy, n)
    m = _dentro_varios(sub, x, y)
    if not m.any():
        return 0.0, 0.0, 0.0
    x, y = x[m], y[m]
    f = sigma(x, y) * hx * hy
    return tuple(float(np.add.accumulate(np.concatenate(([0.0], v)))[-1]) for v in (f, f * x, f * y))


def _tensoes_da_zona(zona, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """`zona.concreto.tensao(zona.eps(x, y))` de muitos pontos; a potência da parábola-retângulo ponto a ponto, pelo
    `**` do Python (o `**` do numpy em vetor não dá sempre o mesmo último algarismo)."""
    c = zona.concreto
    t = np.clip(np.asarray(zona.eps(x, y), dtype=float) / c.eps_c2, 0.0, 1.0)
    return c.alfa_c * c.fcd * (1.0 - np.array([v ** c.n for v in (1.0 - t).tolist()]))


def _partes_da_zona(zona, ref, arr, fs) -> list[tuple[float, float, float, float]]:
    """Q.5d4: partes comprimidas pela zona do ELU (`ZonaComprimidaBase`, eixos do bloco): cada polígono comprimido é
    dividido (`dividir_secao`) e cada sub-região recebe a integral da parábola-retângulo (17.2.2) no plano de
    deformação, menos As·σc nas barras dentro dela (o concreto que a barra ocupa, como no equilíbrio do pilar) e mais
    a força das barras comprimidas dela (As·σs). Coordenadas relativas ao ponto de referência do pilar."""
    sig = lambda x, y: float(zona.concreto.tensao(zona.eps(x + ref[0], y + ref[1])))
    partes = []
    usadas = set()
    for poli_z in zona.poligonos:
        rel = [(x - ref[0], y - ref[1]) for x, y in poli_z]
        if len(rel) < 3 or integrais(rel).a < 1e-12:
            continue
        for sub in dividir_secao(rel):
            F, Sx, Sy = _integrar(sub, lambda x, y: _tensoes_da_zona(zona, x + ref[0], y + ref[1]))
            for k, (b, f) in enumerate(zip(arr.barras, fs)):
                if f <= 0 or k in usadas:
                    continue
                bx, by = b.x - ref[0], b.y - ref[1]
                if _dentro(sub, bx, by):
                    usadas.add(k)
                    liquida = f - math.pi * (b.bitola_mm / 1000) ** 2 / 4 * sig(bx, by)
                    F, Sx, Sy = F + liquida, Sx + liquida * bx, Sy + liquida * by
            if F > 1e-9:
                partes.append((F, Sx / F, Sy / F, integrais(sub).a))
    return partes


def d_linha_padrao(bloco: Bloco, phi: float = 0.025) -> float:
    """Cota do eixo do tirante (D-202 e PADRAO-DESENHO-BLOCOS: barras apoiadas sobre as cabeças das estacas):
    max(cobrimento, embutimento) + φ/2 (hipótese, φ = 25 mm)."""
    return max(bloco.cobrimento, bloco.embutimento) + phi / 2


BRACOS = ("β·d", "TQS")             # D-706: braço da treliça (β·d da D-202 ou z = d − x/2 do MBT do TQS)
PASSO_X_TQS = 1e-5                  # m (0,001 cm, o passo do TQS)


def _forca_equivalente(bloco: Bloco, carga: Carregamento, pid: str, e) -> float:
    """FEq − PP do TQS (BLOCO.LST: «FEq = força normal máxima na estaca mais solicitada × número de estacas»; o MBT e a
    tensão no pilar do Blévot usam FEq − PP): n·Rmáx do bloco rígido só com os esforços do pilar `pid`. Nunca menor
    que N. Bloco que tomba sem as estacas tracionadas fica com N (a treliça acusa depois).

    Só no caso que o oráculo do TQS cobre: um pilar, centrado no centroide das estacas (tolerância de 1 mm). Com vários
    pilares ou pilar excêntrico, a excentricidade da própria normal inflaria o n·Rmáx (pilar sobre um par de estacas
    num bloco de 4 daria 2N): fica N até a rodada do TQS desses casos (D-709)."""
    if len(bloco.pilares) != 1 or not bloco.estacas:
        return e.N
    p = bloco.pilares[0]
    cx = sum(est.x for est in bloco.estacas) / len(bloco.estacas)
    cy = sum(est.y for est in bloco.estacas) / len(bloco.estacas)
    if math.hypot(p.x - cx, p.y - cy) > 1e-3:
        return e.N
    so_pilar = Carregamento(carga.nome, {pid: e}, com_peso_proprio=False)
    try:
        rmax = max(r.normal for r in rigido_6gl(bloco, so_pilar).estacas)
    except ForaDoDominio:
        return e.N
    return max(e.N, len(bloco.estacas) * rmax)


def recuo_no_tqs(bloco: Bloco) -> tuple[float, float]:
    """Fração do lado do pilar (em x, em y) do eixo dele ao nó da biela no MBT do TQS: 1/4 com duas colunas de estacas na
    direção; 1/3 com três, nos blocos de 6 estacas em grade 3 × 2 (D-2447: a coluna de fora leva 1/3 da carga e o nó fica no
    centro do terço de fora do pilar, ap/2 − ap/6). Fora disso, 1/4, também nas três estacas em linha (D-3860)."""
    n = len(bloco.estacas)
    nx, ny = len({round(e.x, 4) for e in bloco.estacas}), len({round(e.y, 4) for e in bloco.estacas})
    grade = n <= 6 and nx * ny == n and min(nx, ny) > 1
    return (1 / 3 if grade and nx == 3 else 0.25), (1 / 3 if grade and ny == 3 else 0.25)


@lru_cache(maxsize=8)
def _passos_do_x(n: int) -> np.ndarray:
    """0, p, p + p, … (n valores), com p = `PASSO_X_TQS`: a mesma soma repetida do laço `x += p`."""
    v = np.full(n, PASSO_X_TQS)
    v[0] = 0.0
    v = np.add.accumulate(v)
    v.setflags(write=False)
    return v


def _primeiro_x(n_eq, a, b, c, lado_x, lado_y, braco, lim, x_max) -> float:
    """O primeiro x (0, p, 2p, …) em que n_eq / [(a + 2x)(b + 2x)·sen²θ] ≤ lim, ou o primeiro ≥ x_max. PG.61: o laço
    dava até 70 mil passos por pilar e combinação; a conta em vetor (que pode diferir no último algarismo) só salta os
    passos em que a tensão está claramente acima do limite, e quem decide é a mesma conta de antes, ponto a ponto."""
    xs = _passos_do_x(int(x_max / PASSO_X_TQS) + 8)
    if c > 1e-9:
        sen2 = np.sin(np.arctan2(braco(xs), c)) ** 2
        with np.errstate(divide="ignore", invalid="ignore"):
            sigma = n_eq / (np.minimum(a + 2 * xs, lado_x) * np.minimum(b + 2 * xs, lado_y) * sen2)
    else:
        sigma = n_eq / (np.minimum(a + 2 * xs, lado_x) * np.minimum(b + 2 * xs, lado_y))
    k = int(np.argmax(~(sigma > lim * (1.0 + 1e-9)) | (xs >= x_max)))
    x = float(xs[k])
    while x < x_max:
        z = braco(x)
        sen2 = math.sin(math.atan2(z, c)) ** 2 if c > 1e-9 else 1.0
        if n_eq / (min(a + 2 * x, lado_x) * min(b + 2 * x, lado_y) * sen2) <= lim:
            break
        x += PASSO_X_TQS
    return x


def braco_tqs(bloco: Bloco, carga: Carregamento, d: float, coef_d: float = 0.0,
              largura_no: float = 0.0, c_biela: float | None = None) -> tuple[float, float]:
    """(x, z) do MBT do TQS (D-706, rodada da ponte de 30/11/2026 no TQS V26, critérios L112/L115/L116/L121/L123 do
    INB): o nó superior fica x/2 abaixo do topo, z = d − x/2, com x o menor valor (passo de 0,001 cm, até 0,5·h) em que
    a força do pilar, espraiada a 45° a partir da seção a × b e projetada na direção da biela, cabe na tensão limite do
    nó: Nd / [(a + 2x)(b + 2x)·sen²θ] ≤ 0,85·αv2·fcd, αv2 = 1 − fck/250 (NBR 6118:2023, 22.3.2), θ = atan(z/c) e c a
    maior distância em planta do centro de uma estaca ao nó (`recuo_no_tqs`: ap/4 ou ap/3 do eixo do pilar). Nd já
    vem de cálculo (com γn,
    D-704). Vale o maior x entre os pilares (o menor braço).

    Com momento (Q.5k8, rodadas F0 a F2 da ponte de 30/11/2026): no lugar de Nd entra a força equivalente do TQS sem o
    peso próprio, FEq − PP = n·Rmáx, com Rmáx a maior reação de estaca do bloco rígido (`reacoes.rigido_6gl`) só com
    os esforços desse pilar (N, cortantes e momentos). Sem momento, n·Rmáx = Nd.

    `coef_d` > 0 (D-2365, INB padrão do TQS, «Coef. redução de altura útil (COEFRED)» 0,90 do BLOCO.LST da obra-padrão):
    z = coef_d·(h − altura da estaca no bloco − x/2) no lugar de d − x/2 (B1: 0,9·(60 − 5 − 10,1/2) = 44,96 cm, TQS
    44,97).

    `largura_no` > 0 (D-2446, critério `blocos_largura_no_superior`): a área espraiada não passa dessa fração da largura
    do bloco em cada direção, (a + 2x) ≤ f·Lx e (b + 2x) ≤ f·Ly; f = 0,85 no TQS (13 blocos de 2 e 6 estacas).

    `c_biela` (D-3787): a distância c já calculada, no lugar da de grade (bloco de três estacas em triângulo)."""
    def braco(x):
        return coef_d * (bloco.altura - bloco.embutimento - x / 2) if coef_d > 0 else d - x / 2
    fcd = bloco.fck / 1.4 * 1000.0                                       # kPa
    lim = 0.85 * alpha_v2(bloco.fck) * fcd
    x_max = 0.5 * bloco.altura
    lado_x = lado_y = math.inf
    if largura_no > 0:
        cxs, cys = [q[0] for q in bloco.contorno], [q[1] for q in bloco.contorno]
        lado_x, lado_y = largura_no * (max(cxs) - min(cxs)), largura_no * (max(cys) - min(cys))
    rx, ry = recuo_no_tqs(bloco)
    pior = 0.0
    for p in bloco.pilares:
        e = carga.esforcos.get(p.id)
        if e is None or e.N <= 0:
            continue
        n_eq = _forca_equivalente(bloco, carga, p.id, e)
        xs = [q[0] for q in p.contorno()]
        ys = [q[1] for q in p.contorno()]
        a, b = max(xs) - min(xs), max(ys) - min(ys)
        c = max((math.hypot(max(abs(est.x - p.x) - rx * a, 0.0), max(abs(est.y - p.y) - ry * b, 0.0))
                 for est in bloco.estacas), default=0.0) if c_biela is None else c_biela
        x = _primeiro_x(n_eq, a, b, c, lado_x, lado_y, braco, lim, x_max)
        pior = max(pior, min(x, x_max))
    return pior, braco(pior)


def montar(bloco: Bloco, carga: Carregamento, reacoes: ResultadoReacoes, beta: float = 0.85,
           d_linha: float | None = None, tirantes: str = "contorno", tg_min: float = TG_MIN,
           arranques: dict | None = None, momento_nao_absorvido: str = "travamento", braco: str = "β·d",
           diretas: bool = False) -> ModeloBT:
    """B3, passos 1 a 3 do cabeçalho. `reacoes` deve vir do mesmo carregamento sem o peso próprio (o peso próprio vai
    direto às estacas e não passa pelas bielas, D-206). `arranques`: id do pilar → `ArranquePilar` no sistema do bloco
    (`arranque.no_bloco`); com a combinação `carga.nome`, a parte tracionada do pilar vem das barras (Q.5d3)."""
    if carga.com_peso_proprio:
        raise ValueError("a treliça usa só as cargas dos pilares: passe o carregamento sem o peso próprio")
    dl = d_linha_padrao(bloco) if d_linha is None else d_linha
    d = bloco.altura - dl
    if braco not in BRACOS:
        raise ValueError(f"braço da treliça {braco!r} ({' ou '.join(BRACOS)})")
    # D-202: z = β·d; D-706: z = d − x/2 como o MBT do TQS
    z_top = dl + (beta * d if braco == "β·d" else braco_tqs(bloco, carga, d)[1])
    avisos = list(reacoes.avisos)
    for r in reacoes.estacas:                            # Q.5d2b: momento da cabeça engastada por binário (D-252)
        e_ = next(e for e in bloco.estacas if e.id == r.id)
        if any(r.momento) and abs(e_.inclinacao) > 1e-9:
            raise ForaDoDominio(f"estaca {r.id} inclinada com a cabeça engastada: o binário da D-252 vale só para "
                                "estaca vertical")
    pilares = {p.id: p for p in bloco.pilares}
    m_nao = np.array(reacoes.nao_absorvido_momento, dtype=float)
    if np.any(m_nao):
        # D-210 (hipótese, critério `blocos_momento_nao_absorvido`): o momento que as estacas não absorvem sai da
        # treliça e vai às vigas de travamento; com vários pilares, cada um devolve a sua contribuição ao momento em O
        # (`_rateio_nao_absorvido`, D-246; a soma das parcelas é o total e o equilíbrio com as estacas se mantém)
        if momento_nao_absorvido == "recusar":
            raise ForaDoDominio("momento não absorvido pelas estacas: prever travamento (D-210)")
        if momento_nao_absorvido != "travamento":
            raise ValueError(f"momento não absorvido: opção desconhecida ({momento_nao_absorvido})")
        avisos.append(f"momento não absorvido pelas estacas (Mx = {m_nao[0]:.1f}, My = {m_nao[1]:.1f}, T = "
                      f"{m_nao[2]:.1f} kN·m) levado às vigas de travamento, fora da treliça (D-210)"
                      + (", rateado entre os pilares pela parcela de cada um" if len(carga.esforcos) > 1 else ""))
    parcela_nao = _rateio_nao_absorvido(bloco, carga, reacoes, m_nao)
    # nós das estacas: no eixo da estaca, na cota do tirante; a normal passa pelo nó (sem braço novo)
    fh = np.array(reacoes.nao_absorvido_forca)
    n_est = len(bloco.estacas)
    nos_est: list[No] = []
    for est in bloco.estacas:
        r = reacoes.reacao(est.id)
        d_eixo = np.array(est.eixo())
        f = -r.normal * d_eixo - np.array(r.transversal)                   # força da estaca no bloco
        if np.linalg.norm(fh) > 1e-9:
            f = f - fh / n_est
        xyz = np.array([est.x, est.y, bloco.z_cabeca]) - (dl - bloco.z_cabeca) / (-d_eixo[2]) * d_eixo
        nos_est.append(No(est.id, tuple(float(v) for v in xyz), "estaca", est.id, tuple(float(v) for v in f), est.area))
    if np.linalg.norm(fh) > 1e-9:
        avisos.append("força horizontal não absorvida levada às cabeças das estacas em partes iguais na treliça")
    # Q.5d2b (D-252, hipótese): o momento que a cabeça engastada aplica no bloco, m (= −momento da reação), entra como
    # binário de forças verticais ±F em dois nós da estaca, na cota do tirante, afastados de z (braço interno pelo
    # diagrama retangular, z = 4S/A; círculo: 4D/(3π)), na direção w = ẑ × m/|m|; F = |m|/z. Os nós do binário se ligam por barras
    # da região nodal ao nó da estaca e às estacas vizinhas; o lado tracionado ganha a suspensão do Q.5d. A torção da
    # estaca (componente vertical de m) não tem binário vertical e volta aos pilares com o erro de cota (abaixo).
    nos_bin: list[No] = []
    torcao = np.zeros(3)
    for est, no in zip(bloco.estacas, nos_est):
        m = -np.array(reacoes.reacao(est.id).momento, dtype=float)
        mp = np.array([m[0], m[1], 0.0])
        torcao += m - mp
        if np.linalg.norm(mp) < 1e-9:
            continue
        w = np.array([-mp[1], mp[0], 0.0]) / np.linalg.norm(mp)
        z = braco_interno(est, (float(w[0]), float(w[1])))
        F = float(np.linalg.norm(mp)) / z
        for sinal, nome in ((1.0, "+"), (-1.0, "−")):
            xyz = np.array(no.xyz) + sinal * z / 2 * w
            nos_bin.append(No(f"{est.id}.M{nome}", tuple(float(v) for v in xyz), "estaca", est.id,
                              (0.0, 0.0, sinal * F), est.area / 2))
    if nos_bin:
        avisos.append("estaca de cabeça engastada: momento da cabeça como binário de forças verticais no nó da estaca, "
                      "braço interno pelo diagrama retangular (hipótese conservadora da D-252)")
    if np.linalg.norm(torcao) > 1e-9:
        avisos.append(f"torção nas cabeças das estacas ({torcao[2]:.1f} kN·m) fora da treliça, devolvida aos pilares "
                      "(D-252)")
    # as reações vêm com as forças horizontais na cabeça (z_cabeca) e os cortantes do pilar no topo (h); na treliça
    # eles agem nos nós (dl e z_top). O momento dessa mudança de cota volta aos pilares, repartido por N, para a
    # treliça fechar o equilíbrio de momentos (estática dos corpos rígidos; o braço é de poucos centímetros nas estacas)
    erro = np.zeros(3)
    for no, est in zip(nos_est, bloco.estacas):
        cabeca = np.array([est.x, est.y, bloco.z_cabeca])
        erro += np.cross(np.array(no.xyz) - cabeca, np.array(no.forca))
    erro -= torcao                                      # o binário fecha mp; a torção não entra (D-252)
    # pesos |N|/Σ|N| (somam 1 mesmo com pilar tracionado; iguais se todos os N forem nulos)
    n_abs = sum(abs(e.N) for e in carga.esforcos.values())
    pesos = {pid: (abs(e.N) / n_abs if n_abs > 0 else 1.0 / len(carga.esforcos)) for pid, e in carga.esforcos.items()}
    nos: list[No] = []
    provisorio = False
    for pid, e in carga.esforcos.items():
        p = pilares[pid]
        poli = [(x - p.x, y - p.y) for x, y in p.contorno()]
        Mx = e.Mx - e.Vy * (bloco.altura - z_top)       # cortante do topo (h) levado à cota z_top dos nós
        My = e.My + e.Vx * (bloco.altura - z_top)
        T = e.T
        w = pesos[pid]
        Mx, My, T = Mx - erro[0] * w, My - erro[1] * w, T - erro[2] * w
        if np.any(m_nao):                               # o que vai ao travamento sai da treliça (D-210)
            Mx -= parcela_nao[pid][0]
            My -= parcela_nao[pid][1]
            T -= parcela_nao[pid][2]
        arr_p = (arranques or {}).get(pid)
        if arr_p is not None and carga.nome not in arr_p.forcas and getattr(arr_p, "secao", None) is not None:
            # D-2070: as forças do arranque pelos esforços desta combinação (os que a treliça usa), na seção do pilar
            from estructo.pilares.contrato import SemEquilibrioNaBase
            try:
                arr_p = arr_p.com_esforcos(carga.nome, e.N, Mx, My)
            except SemEquilibrioNaBase as recusa:           # nunca `erro`: é o momento da mudança de cota, usado no próximo pilar
                avisos.append(f"pilar {pid}: a seção dimensionada não equilibra os esforços do bloco em {carga.nome} "
                              f"({recusa}); tensão linear provisória")
                arr_p = None
        if arr_p is not None and carga.nome not in arr_p.forcas:
            avisos.append(f"pilar {pid}: o arranque não tem a combinação {carga.nome}; tensão linear provisória")
            arr_p = None
        barras_aco: dict = {}
        if arr_p is not None:
            partes, barras_aco = _partes_com_aco(pid, poli, (p.x, p.y), e.N, Mx, My, arr_p, carga.nome)
        else:
            partes = _partes_lineares(poli, e.N, Mx, My)
            provisorio = provisorio or any(F < -1e-9 for F, *_ in partes)
        if not partes:
            raise ForaDoDominio(f"pilar {pid} sem carga axial na seção")
        portadoras = [pt for pt in partes if pt[0] > 0] or partes
        Ftot = sum(abs(F) for F, *_ in portadoras)
        # cortantes repartidos pela força de cada sub-região comprimida: a resultante passa pelo centro das forças
        # (xc, yc) e não pelo ponto do pilar, o que cria a torção Vy·xc − Vx·yc; o binário tangencial em torno de
        # (xc, yc), de força líquida nula, leva o que falta para que Σ r × f = T no ponto do pilar (estática)
        xc = sum(x * abs(F) for F, x, _, _ in portadoras) / Ftot
        yc = sum(y * abs(F) for F, _, y, _ in portadoras) / Ftot
        T_bin = T - (e.Vy * xc - e.Vx * yc)
        # o binário tem força líquida nula, logo o mesmo momento em torno de qualquer ponto: com uma portadora só
        # (sem braço), ele vai a todos os nós do pilar com pesos iguais, em torno do centro deles (região nodal)
        bin_ = [(pt, abs(pt[0]) / Ftot) for pt in portadoras]
        r2 = sum(((x - xc) ** 2 + (y - yc) ** 2) * w for (F, x, y, _), w in bin_)
        xb, yb = xc, yc
        if abs(T_bin) > 1e-12 and r2 < 1e-12 and len(partes) > 1:
            bin_ = [(pt, 1.0 / len(partes)) for pt in partes]
            xb = sum(pt[1] for pt in partes) / len(partes)
            yb = sum(pt[2] for pt in partes) / len(partes)
            r2 = sum(((x - xb) ** 2 + (y - yb) ** 2) * w for (F, x, y, _), w in bin_)
        for k, (F, x, y, a) in enumerate(partes):
            fx = fy = 0.0
            if any(pt is partes[k] for pt in portadoras):
                w = abs(F) / Ftot
                fx, fy = e.Vx * w, e.Vy * w
            wb = next((w for pt, w in bin_ if pt is partes[k]), None)
            if wb is not None and abs(T_bin) > 1e-12:
                if r2 < 1e-12:
                    raise ForaDoDominio(f"pilar {pid}: torção sem braço na seção")
                fx += -T_bin * (y - yb) * wb / r2
                fy += T_bin * (x - xb) * wb / r2
            b_ = barras_aco.get(k)
            nos.append(No(f"{pid}.{k + 1}", (p.x + x, p.y + y, z_top), "pilar", pid, (fx, fy, -F), abs(a),
                          b_.bitola_mm if b_ else 0.0, b_.fyk if b_ else 0.0))
    n_sup = len(nos)
    nos += nos_est + nos_bin
    n_base = len(nos)
    n_princ = n_sup + len(nos_est)                     # nós das estacas no eixo (sem os do binário)
    _conferir_equilibrio(nos)
    # Q.5d: estaca tracionada recebe barra de suspensão até um nó na cota z_top acima dela; nó de pilar tracionado
    # recebe barra de arranque até um nó na cota do tirante abaixo dele (D-204)
    susp, arr = [], []
    for j in range(n_sup, n_base):
        if nos[j].forca[2] < -1e-9:
            x, y, _ = nos[j].xyz
            susp.append((len(nos), j))
            nos.append(No(f"S.{nos[j].id}", (x, y, z_top), "suspensao", nos[j].dono))
    for i in range(n_sup):
        if nos[i].forca[2] > 1e-9:
            x, y, _ = nos[i].xyz
            arr.append((len(nos), i))
            nos.append(No(f"A.{nos[i].id}", (x, y, dl), "arranque", nos[i].dono, bitola=nos[i].bitola, fyk=nos[i].fyk))
    if susp:
        avisos.append("estaca tracionada: suspensão por barra vertical até o topo do bloco (Q.5d)")
    if provisorio:
        avisos.append("pilar com parte da seção tracionada: arranque ancorado até a cota do tirante; força pela tensão "
                      "linear da seção não fissurada, PROVISÓRIA até vir do dimensionamento do pilar (D-204, Q.5d3)")
    if barras_dim := sum(1 for i in range(n_sup) if nos[i].bitola > 0):
        avisos.append(f"{barras_dim} barra(s) de arranque com a força do dimensionamento do pilar (Q.5d3); compressão "
                      "repartida pela hipótese D-244")
    comprimidas = [j for j in range(n_sup, n_base) if nos[j].forca[2] > 1e-9]
    if not comprimidas:
        # Q.5d2: bloco todo tracionado. Caminho espelhado do bloco comprimido: o arranque do pilar desce até a cota do
        # tirante e as bielas sobem da base dos arranques ao topo das suspensões das estacas, com o tirante superior
        # entre os topos (estática do modelo de bielas e tirantes, 22.3; mesmas barras do Q.5d com o sentido trocado)
        if not arr or not susp:
            raise ForaDoDominio("nenhuma estaca comprimida e sem arranque tracionado no pilar ou sem estaca tracionada: "
                                "carga sem caminho")
        avisos.append("bloco todo tracionado: arranque do pilar até a cota do tirante, bielas até o topo das "
                      "suspensões das estacas e tirante superior entre elas (Q.5d2)")
    topos = [i for i in range(n_sup) if nos[i].forca[2] < -1e-9] + [k for k, _ in susp]
    barras: list[Barra] = []
    fora_arr = 0
    diretos_d2073: set = set()
    for i in topos:                                            # bielas dentro da faixa de ângulos (22.3.1)
        xi = np.array(nos[i].xyz)
        cand = []
        for j in comprimidas:
            dv = np.array(nos[j].xyz) - xi
            h = math.hypot(dv[0], dv[1])
            tg = math.inf if h < 1e-9 else -dv[2] / h
            cand.append((h, j, tg))
        ok = [j for h, j, tg in cand if tg_min - 1e-9 <= tg <= TG_MAX + 1e-9]
        if not ok and cand:
            h, j, tg = min(cand)
            ok = [j]
            avisos.append(f"nó {nos[i].id}: nenhuma estaca com a biela dentro de 0,57 ≤ tg θ ≤ 2 (22.3.1); "
                          f"ligado à mais próxima (tg θ = {tg:.2f})")
        if diretas and nos[i].tipo == "pilar" and cand:
            # D-2073 (OBRA-7, BE27): a estaca mais próxima do nó do pilar, quase sob ele (tg θ > 2), fica fora da
            # faixa de ângulos e o nó só tinha bielas cruzadas até as estacas do outro lado: o momento passava com o
            # sinal trocado e a treliça virava mecanismo. Na segunda tentativa (`diretas`), o nó recebe também a
            # carga direta até essa estaca, como a D-247 (compressão localizada, verificada pelo `nos.verificar`)
            h, j, tg = min(cand)
            if j not in ok and tg > TG_MAX:
                ok.append(j)
                diretos_d2073.add(nos[j].id)
        barras += [Barra(i, j, "biela") for j in ok]
        for k, _ in arr:                                       # base dos arranques: bielas de todos os topos
            dv = np.array(nos[k].xyz) - xi
            h = math.hypot(dv[0], dv[1])
            tg = math.inf if h < 1e-9 else -dv[2] / h
            if tg > TG_MAX + 1e-9 or tg < tg_min - 1e-9:
                fora_arr += 1
            barras.append(Barra(i, k, "biela"))
    if diretos_d2073:
        avisos.append(f"estaca(s) {', '.join(sorted(diretos_d2073))} quase sob o pilar: carga direta do nó do pilar "
                      "mais próximo (tg θ > 2) além das bielas, para a treliça não virar mecanismo (D-2073)")
    if fora_arr:
        avisos.append(f"{fora_arr} biela(s) até a base dos arranques fora de 0,57 ≤ tg θ ≤ 2 (22.3.1): a ancoragem do "
                      "arranque é verificada no Q.5f")
    for j in comprimidas:                                      # estaca sem biela: liga ao nó comprimido mais próximo
        if not any(b.j == j for b in barras):
            # D-247 (opção C2 do estudo, provisória até a rodada de testes): estaca sob o pilar, com tg θ > 2 até nós
            # do pilar, recebe a carga direta de todos esses nós (CRSI 2015, cap. 5: continuação do pilar). Não é
            # biela inclinada da 22.3.1; a tensão é a da compressão localizada no nó (fcd1 junto ao pilar, 22.3.2;
            # pressão de contato, 21.2), verificada pelo `nos.verificar` como nas bielas
            diretos = []
            for i in topos:
                if nos[i].tipo != "pilar":
                    continue
                h = math.hypot(nos[j].xyz[0] - nos[i].xyz[0], nos[j].xyz[1] - nos[i].xyz[1])
                if h < 1e-9 or (nos[i].xyz[2] - nos[j].xyz[2]) / h > TG_MAX + 1e-9:
                    diretos.append(i)
            if diretos:
                barras += [Barra(i, j, "biela") for i in diretos]
                donos = sorted({nos[i].dono for i in diretos})
                avisos.append(f"estaca {nos[j].id} sob o pilar {', '.join(donos)}: carga direta de {len(diretos)} "
                              "nó(s) do pilar (tg θ > 2), verificada como compressão localizada, não como biela da "
                              "22.3.1 (D-247)")
                continue
            dist = [(float(np.linalg.norm(np.array(nos[i].xyz[:2]) - np.array(nos[j].xyz[:2]))), i)
                    for i in topos]
            h, i = min(dist)
            barras.append(Barra(i, j, "biela"))
            dz = nos[i].xyz[2] - nos[j].xyz[2]
            tg = math.inf if h < 1e-9 else dz / h
            avisos.append(f"estaca {nos[j].id}: nenhuma biela dentro de 0,57 ≤ tg θ ≤ 2 (22.3.1); ligada ao nó "
                          f"{nos[i].id} (tg θ = {tg:.2f})" + (", carga quase direta sob o pilar" if tg > TG_MAX else ""))
    sup = list(range(n_sup)) + [k for k, _ in susp]
    for a, i in enumerate(sup):                                # região nodal (mesmo pilar) e tirante superior
        for j in sup[a + 1:]:
            mesmo = nos[i].tipo == nos[j].tipo == "pilar" and nos[i].dono == nos[j].dono
            barras.append(Barra(i, j, "nodal" if mesmo else "superior"))
    arestas = _arestas_estacas(nos[n_sup:n_princ], n_sup, tirantes)
    barras += [Barra(i, j, "tirante") for i, j in arestas]
    if tirantes == "contorno":                                 # D-480: escoras horizontais nos painéis da grade
        barras += [Barra(i, j, "biela") for i, j in _diagonais_grade(nos[n_sup:n_princ], n_sup)]
        barras += [Barra(i, j, "biela") for i, j in _diagonais_poligono(nos[n_sup:n_princ], n_sup)]
    for k in range(n_princ, n_base):                           # binário (D-252): região nodal até a estaca e às vizinhas
        dono = next(j for j in range(n_sup, n_princ) if nos[j].dono == nos[k].dono)
        viz = {j for a_, b_ in arestas for j in (a_, b_) if dono in (a_, b_)} | {dono}
        barras += [Barra(k, j, "nodal") for j in sorted(viz)]
    for a, (k, _) in enumerate(arr):                           # base dos arranques ligada às estacas e entre si
        barras += [Barra(k, j, "tirante") for j in range(n_sup, n_princ)]
        barras += [Barra(k, k2, "tirante") for k2, _ in arr[a + 1:]]
    barras += [Barra(k, j, "suspensao") for k, j in susp] + [Barra(i, k, "arranque") for k, i in arr]
    modelo = ModeloBT(tuple(nos), tuple(barras), dl, beta * d, tuple(avisos))
    if bloco.edicao_trelica:                                   # Q.5e: barras ligadas, desligadas e acrescentadas
        from estructo.fundacoes.blocos import edicao_trelica
        modelo = edicao_trelica.aplicar(modelo, bloco.edicao_trelica)
    return modelo


def braco_interno(est, w) -> float:
    """D-252: braço interno da seção da estaca na flexão em torno do eixo normal a w (m), pelo diagrama retangular de
    tensões (resultante de cada meia seção no centroide dela): z = 4·S/A, com S o momento estático da meia seção em
    relação ao eixo da estaca (média dos dois lados) e A a área. Círculo: 4·(D³/12)/(πD²/4) = 4D/(3π); quadrado de lado
    b com w normal a um lado: 4·(b³/8)/b² = b/2. É o menor braço entre os diagramas usuais (o elástico, I/S, dá
    3πD/16 no círculo): hipótese conservadora, forças maiores."""
    if est.secao is None:
        return 4.0 * est.diametro / (3.0 * math.pi)
    wx, wy = w
    poli = [(x * wx + y * wy, -x * wy + y * wx) for x, y in est.secao]     # s ao longo de w no primeiro eixo
    mais = recortar(poli, -1.0, 0.0, 0.0)                                  # s ≥ 0
    menos = recortar(poli, 1.0, 0.0, 0.0)                                  # s ≤ 0
    S = (integrais(mais).sx if len(mais) >= 3 else 0.0) - (integrais(menos).sx if len(menos) >= 3 else 0.0)
    return 4.0 * (S / 2.0) / integrais(poli).a


def _rateio_nao_absorvido(bloco: Bloco, carga: Carregamento, reacoes: ResultadoReacoes, m_nao) -> dict:
    """D-210: parcela do momento não absorvido que sai de cada pilar. Em cada eixo k com momento não absorvido, cada
    pilar entrega a sua contribuição ao momento em O nesse eixo, M_O,i = M_i + (P_i − O) × F_i (estática), na
    proporção m_nao[k]·M_O,i[k]/Σ M_O,i[k] (a soma das parcelas é m_nao[k], então o equilíbrio se mantém). Com estacas
    verticais as direções sem rigidez são os próprios eixos e cada pilar devolve só o que ele causou; se Σ M_O,i[k]
    for nulo, o rateio é pelo peso |N|/Σ|N|."""
    O = np.array(reacoes.origem)
    pilares = {p.id: p for p in bloco.pilares}
    contrib = {}
    for pid, e in carga.esforcos.items():
        p = pilares[pid]
        r = np.array([p.x, p.y, bloco.altura]) - O
        contrib[pid] = np.array([e.Mx, e.My, e.T]) + np.cross(r, np.array([e.Vx, e.Vy, -e.N]))
    n_abs = sum(abs(e.N) for e in carga.esforcos.values())
    pesos = {pid: (abs(e.N) / n_abs if n_abs > 0 else 1.0 / len(carga.esforcos)) for pid, e in carga.esforcos.items()}
    saida = {pid: np.zeros(3) for pid in carga.esforcos}
    for k in range(3):
        if abs(m_nao[k]) < 1e-12:
            continue
        soma = sum(c[k] for c in contrib.values())
        escala = max(abs(m_nao[k]), max(abs(c[k]) for c in contrib.values()), 1e-12)
        for pid in saida:
            saida[pid][k] = (m_nao[k] * contrib[pid][k] / soma if abs(soma) > 1e-9 * escala
                             else m_nao[k] * pesos[pid])
    return saida


def _partes_lineares(poli, N, Mx, My) -> list:
    """D-204 (sem o arranque do pilar): a parte comprimida (σ ≥ 0) e a tracionada da seção são divididas
    separadamente; a tracionada vira nós de arranque (força para cima), ancorados por barras verticais até a cota do
    tirante (Q.5d)."""
    c0, c1, c2, _, _ = _sigma_linear(poli, N, Mx, My)
    if abs(c1) + abs(c2) < 1e-12:
        comp, trac = (poli, []) if c0 >= 0 else ([], poli)
    else:
        comp = recortar(poli, -c1, -c2, c0)               # c0 + c1·x + c2·y ≥ 0
        trac = recortar(poli, c1, c2, -c0)
    regioes = [s for p_ in (comp, trac) if len(p_) >= 3 and integrais(p_).a > 1e-12
               for s in dividir_secao(p_, secao=poli)]          # D-1890: parede pela seção inteira
    partes = [_resultante(s_, c0, c1, c2) for s_ in regioes]
    return [pt for pt in partes if abs(pt[0]) > 1e-9]


def _conferir_equilibrio(nos) -> None:
    """ΣF = 0 e ΣM = 0 das forças nos nós: sem isso nenhuma treliça fecha, e a recusa por topologia seria falsa."""
    X = np.array([n.xyz for n in nos])
    F = np.array([n.forca for n in nos])
    escala = 1.0 + float(np.abs(F).sum())
    if np.linalg.norm(F.sum(0)) > 1e-9 * escala or np.linalg.norm(np.cross(X, F).sum(0)) > 1e-9 * escala * (
            1.0 + float(np.abs(X).max())):
        raise RuntimeError("erro interno: as forças nos nós da treliça não estão em equilíbrio")


def _arestas_estacas(nos_est, base: int, modo: str) -> list[tuple[int, int]]:
    pts = np.array([n.xyz[:2] for n in nos_est])
    n = len(pts)
    if n < 2:
        return []
    if modo == "todas" or n <= 3:
        return [(base + i, base + j) for i in range(n) for j in range(i + 1, n)]
    if modo == "contorno":
        grade = _arestas_grade(pts)
        if grade is not None:
            return [(base + a, base + b) for a, b in grade]
    try:
        casco = ConvexHull(pts)
    except Exception:                                          # colineares: liga em sequência ao longo da linha
        ordem = np.argsort(pts[:, 0] + 1e-6 * pts[:, 1])
        return [(base + int(a), base + int(b)) for a, b in zip(ordem, ordem[1:])]
    ares = set()
    vs = list(casco.vertices)
    for a, b in zip(vs, vs[1:] + vs[:1]):
        ares.add(tuple(sorted((int(a), int(b)))))
    internas = set(range(n)) - set(int(v) for v in vs)
    if internas or modo == "delaunay":
        for s in Delaunay(pts).simplices:
            for a, b in ((s[0], s[1]), (s[1], s[2]), (s[0], s[2])):
                if modo == "delaunay" or int(a) in internas or int(b) in internas:
                    ares.add(tuple(sorted((int(a), int(b)))))
    return [(base + a, base + b) for a, b in sorted(ares)]


def _arestas_grade(pts) -> list[tuple[int, int]] | None:
    """D-480 (hipótese): estacas numa grade retangular completa (cada x com cada y, 2 × 2 ou mais): um tirante entre
    cada par de estacas vizinhas na mesma linha em x e na mesma linha em y, sem diagonais. É o arranjo dos blocos em
    grade do escritório (B10 3-3 da prancha 006, B6 6 × 4: faixas sobre as linhas de estacas) e o da NBR 6118:2023
    22.7.4.1.1 (armadura dos tirantes nas faixas sobre as estacas); com estacas internas o casco convexo mais Delaunay
    criava tirantes diagonais que o detalhe não arma. None se as estacas não estão em grade completa."""
    xs = sorted({round(float(p[0]), 4) for p in pts})
    ys = sorted({round(float(p[1]), 4) for p in pts})
    if len(xs) < 2 or len(ys) < 2 or len(xs) * len(ys) != len(pts):
        return None
    idx = {(round(float(p[0]), 4), round(float(p[1]), 4)): k for k, p in enumerate(pts)}
    if len(idx) != len(pts):
        return None
    ares = []
    for y in ys:
        ares += [tuple(sorted((idx[(a, y)], idx[(b, y)]))) for a, b in zip(xs, xs[1:])]
    for x in xs:
        ares += [tuple(sorted((idx[(x, a)], idx[(x, b)]))) for a, b in zip(ys, ys[1:])]
    return sorted(ares)


def _diagonais_grade(nos_est, base: int) -> list[tuple[int, int]]:
    """D-480 (hipótese): as duas diagonais de cada painel da grade de estacas como escoras horizontais de concreto
    entre as cabeças das estacas (biela, só compressão; o concreto do fundo do bloco, como o tirante comprimido da
    D-214). Sem elas a grade de tirantes ortogonais é um mecanismo para as forças horizontais no plano (cortante e
    momento que pedem cisalhamento entre as linhas de estacas); como só comprimem, não criam armadura diagonal."""
    pts = np.array([n.xyz[:2] for n in nos_est])
    if len(pts) <= 4 or _arestas_grade(pts) is None:          # 2 × 2: o casco já fecha (resultados aprovados)
        return []
    xs = sorted({round(float(p[0]), 4) for p in pts})
    ys = sorted({round(float(p[1]), 4) for p in pts})
    idx = {(round(float(p[0]), 4), round(float(p[1]), 4)): k for k, p in enumerate(pts)}
    out = []
    for xa, xb in zip(xs, xs[1:]):
        for ya, yb in zip(ys, ys[1:]):
            out += [(base + idx[(xa, ya)], base + idx[(xb, yb)]), (base + idx[(xb, ya)], base + idx[(xa, yb)])]
    return out


def _diagonais_poligono(nos_est, base: int) -> list[tuple[int, int]]:
    """D-481 (hipótese, como a D-480): 5 ou mais estacas todas no contorno convexo e fora de grade (pentágono,
    hexágono): o anel de tirantes dos lados é um mecanismo no plano; as diagonais entre as cabeças das estacas entram
    como escoras horizontais de concreto (biela, só compressão), sem armadura diagonal."""
    pts = np.array([n.xyz[:2] for n in nos_est])
    if len(pts) < 5 or _arestas_grade(pts) is not None:
        return []
    try:
        casco = ConvexHull(pts)
    except Exception:
        return []
    vs = [int(v) for v in casco.vertices]
    if len(vs) != len(pts):                                    # estacas internas: Delaunay já trava
        return []
    lados = {tuple(sorted((a, b))) for a, b in zip(vs, vs[1:] + vs[:1])}
    return [(base + i, base + j) for i in range(len(pts)) for j in range(i + 1, len(pts)) if (i, j) not in lados]


def _equilibrio(modelo: ModeloBT, barras) -> tuple[np.ndarray, np.ndarray, list[float], list[np.ndarray]]:
    nn = len(modelo.nos)
    B = np.zeros((3 * nn, len(barras)))
    L, U = [], []
    for k, b in enumerate(barras):
        xi, xj = np.array(modelo.nos[b.i].xyz), np.array(modelo.nos[b.j].xyz)
        v = xj - xi
        l = float(np.linalg.norm(v))
        u = v / l
        B[3 * b.i:3 * b.i + 3, k] = u         # tração puxa o nó i para j
        B[3 * b.j:3 * b.j + 3, k] = -u
        L.append(l)
        U.append(u)
    f = np.concatenate([np.array(n.forca) for n in modelo.nos])
    return B, f, L, U


def resolver(modelo: ModeloBT, bloco: Bloco, solucao: str = "elástica", iteracoes: int = 6) -> ResultadoBT:
    barras = [b for b in modelo.barras if b.ativa]
    B, f, L, U = _equilibrio(modelo, barras)
    fyd = bloco.fyk / GAMA_S * 1000.0
    avisos = list(modelo.avisos)
    if solucao == "elástica":
        ec = modulo_ecs(bloco.fck)
        area_b = []
        for b in barras:
            ests = [modelo.nos[k] for k in (b.i, b.j) if modelo.nos[k].tipo == "estaca"]
            area_b.append(ests[0].area if ests else max(modelo.nos[b.i].area, 1e-4))
        # biela não resiste à tração: energia complementar mínima com a restrição t ≤ 0 nas bielas (análise sem tração
        # do concreto, como nos campos de tensão); a biela que ficaria tracionada sai com força nula
        t, convergiu = _elastica(B, f, L, barras, area_b, ec, fyd, iteracoes)
        if not convergiu:
            avisos.append("solução elástica: o SLSQP não convergiu; as forças estão em equilíbrio, mas podem não ser as "
                          "de energia mínima")
    elif solucao == "mínimo aço":
        # biela: t ≤ 0 sem custo; tirante, superior e nodal: t = p − q, custo L só na tração p. A tração na região
        # nodal é a de fendilhamento sob o pilar (22.7.3 remete a 21.2); a compressão num tirante é o concreto entre as
        # cabeças das estacas trabalhando como biela horizontal (cargas horizontais), hipótese da D-214
        cols, bounds, cst, mapa = [], [], [], []
        for k, b in enumerate(barras):
            if b.tipo in ("tirante", "superior", "nodal", "arranque", "suspensao"):
                cols += [B[:, k], -B[:, k]]
                bounds += [(0, None), (0, None)]
                cst += [L[k], 0.0]
                mapa.append((len(cols) - 2, len(cols) - 1))
            else:
                cols.append(B[:, k])                      # biela
                bounds.append((None, 0))
                cst.append(0.0)
                mapa.append((len(cols) - 1, None))
        res = linprog(cst, A_eq=np.column_stack(cols), b_eq=-f, bounds=bounds, method="highs")
        if res.status != 0:
            raise ForaDoDominio("treliça sem solução só com bielas comprimidas: rever o ângulo das bielas ou editar a "
                                f"treliça (Q.5e) ({res.message})")
        t = np.array([res.x[p] - (res.x[q] if q is not None else 0.0) for p, q in mapa])
    else:
        raise ValueError(f"solução desconhecida: {solucao!r}")
    residuo = float(np.linalg.norm(B @ t + f))
    if residuo > 1e-6 * (1.0 + float(np.linalg.norm(f))):
        raise ForaDoDominio(f"treliça sem equilíbrio (resíduo {residuo:.3g} kN): a topologia é um mecanismo para "
                            "estas cargas; editar a treliça (Q.5e)")
    saida = []
    for k, b in enumerate(barras):
        theta = s_top = s_base = None
        if b.tipo == "biela":
            u = U[k]
            theta = math.degrees(math.atan2(abs(u[2]), math.hypot(u[0], u[1])))
            if t[k] > 1e-6:
                avisos.append(f"biela {modelo.nos[b.i].id}–{modelo.nos[b.j].id} tracionada ({t[k]:.1f} kN): "
                              "revisar a topologia")
            s_top, s_base = _tensoes_biela(modelo, barras, t, U, k)
        as_nec = abs(t[k]) / fyd if b.tipo in ACO and t[k] > 0 else 0.0
        if b.tipo in ("arranque", "suspensao") and t[k] < -1e-6:
            avisos.append(f"barra de {b.tipo} {modelo.nos[b.i].id}–{modelo.nos[b.j].id} comprimida ({t[k]:.1f} kN): "
                          "revisar a topologia")
        if b.tipo == "nodal" and t[k] > 1e-6:
            junto = ("junto à estaca (binário da cabeça engastada, D-252)" if modelo.nos[b.i].tipo == "estaca"
                     else "sob o pilar")
            avisos.append(f"região nodal {modelo.nos[b.i].id}–{modelo.nos[b.j].id} tracionada ({t[k]:.1f} kN): "
                          f"fendilhamento {junto}, verificar pela 21.2 (22.7.3)")
        if b.tipo == "tirante" and t[k] < -1e-6:
            avisos.append(f"tirante {modelo.nos[b.i].id}–{modelo.nos[b.j].id} comprimido ({t[k]:.1f} kN): o concreto entre "
                          "as estacas trabalha como biela horizontal (D-214)")
        saida.append(BarraResultado(b, float(t[k]), L[k], theta, as_nec, s_top, s_base))
    # a verificação das tensões contra fcd1/fcd2/fcd3 pela classe de cada nó é a do Q.5f (`nos.verificar`)
    return ResultadoBT(modelo, solucao, tuple(saida), residuo, tuple(avisos))


def _elastica(B, f, L, barras, area_b, ec, fyd, iteracoes) -> tuple[np.ndarray, bool]:
    """Método das forças: min Σ t²·L/(2EA) com B·t = −f e t ≤ 0 nas bielas, no espaço nulo do equilíbrio
    (t = t0 + Z·y, o que mantém o equilíbrio exato). Programa quadrático convexo resolvido por SLSQP a partir de um ponto
    viável dado por programação linear. Os tirantes têm EA do aço com As = |T|/fyd, recalculado algumas vezes; bielas e
    região nodal têm EA do concreto (Ecs, 8.2.8)."""
    t0 = np.linalg.lstsq(B, -f, rcond=None)[0]
    Z = null_space(B)
    bi = np.array([k for k, b in enumerate(barras) if b.tipo == "biela"], dtype=int)
    escala = 1.0 + float(np.abs(f).max())
    if Z.shape[1] == 0:
        if bi.size and t0[bi].max() > 1e-6 * escala:
            raise ForaDoDominio("treliça sem solução só com bielas comprimidas: rever o ângulo das bielas ou editar a "
                                "treliça (Q.5e)")
        return t0, True
    A, lim = Z[bi], -t0[bi]                                      # restrição A·y ≤ lim
    viavel = linprog(np.zeros(Z.shape[1]), A_ub=A if bi.size else None, b_ub=lim if bi.size else None,
                     bounds=[(None, None)] * Z.shape[1], method="highs")
    if viavel.status != 0:
        raise ForaDoDominio("treliça sem solução só com bielas comprimidas: rever o ângulo das bielas ou editar a "
                            f"treliça (Q.5e) ({viavel.message})")
    y = viavel.x
    convergiu = True
    As = np.full(len(barras), 1e-4)
    for _ in range(iteracoes):
        ea = np.array([ES * 1000.0 * As[k] if b.tipo in ACO else ec * area_b[k]
                       for k, b in enumerate(barras)])
        w = np.array(L) / ea
        w = w / w.mean()                                         # só a proporção entre as flexibilidades importa
        H = Z.T @ (w[:, None] * Z)
        g = Z.T @ (w * t0)
        if bi.size:
            exato = _qp_por_distancia_minima(H, g, A, lim)
            if exato is not None:
                y, convergiu = _voltar_ao_viavel(exato, A, lim), True
            else:                                                # H não fatorável: o caminho antigo (SLSQP)
                res = minimize(lambda y: 0.5 * y @ H @ y + g @ y, y, jac=lambda y: H @ y + g, method="SLSQP",
                               constraints=[{"type": "ineq", "fun": lambda y: lim - A @ y, "jac": lambda y: -A}],
                               options={"ftol": 1e-14, "maxiter": 1000})
                y = _voltar_ao_viavel(res.x, A, lim)
                convergiu = bool(res.success)
        else:
            y = np.linalg.solve(H, -g)
        t = t0 + Z @ y
        novo = np.array([max(abs(t[k]) / fyd, 1e-5) if b.tipo in ACO else As[k]
                         for k, b in enumerate(barras)])
        if np.allclose(novo, As, rtol=1e-6):
            break
        As = novo
    return t0 + Z @ y, convergiu


def _qp_por_distancia_minima(H, g, A, lim) -> np.ndarray | None:
    """Mínimo exato de ½·yᵀHy + gᵀy com A·y ≤ lim (H simétrica positiva definida), pela distância mínima (LDP) e
    mínimos quadrados não negativos: Lawson e Hanson, «Solving Least Squares Problems» (1974), cap. 23. Com H = L·Lᵀ
    e u = Lᵀy + L⁻¹g, o problema vira min ½|u|² com G·u ≥ h (G = −A·L⁻ᵀ, h = −lim − A·L⁻ᵀ·L⁻¹g); o NNLS de
    [Gᵀ; hᵀ]·v ≈ (0, …, 0, 1) dá u = −r[:n]/r[n], r = resíduo. Diferente do SLSQP, não depende do ponto de partida
    (no Windows o SLSQP parava antes do mínimo e o bloco simétrico de 4 estacas saía com tirantes de 398,8 a 410,2 kN,
    24/11/2026). Devolve None se H não for fatorável ou o NNLS não achar solução (aí fica o SLSQP)."""
    escala = max(float(np.abs(g).max(initial=0.0)), float(np.abs(lim).max(initial=0.0)), 1.0)
    g, lim = g / escala, lim / escala                           # forças da ordem de 1: a tolerância do NNLS é absoluta
    try:
        L = np.linalg.cholesky(H)
    except np.linalg.LinAlgError:
        return None
    Li = np.linalg.solve(L, np.eye(len(H)))                     # L⁻¹
    c = Li @ g
    G = -A @ Li.T
    h = -lim - A @ (Li.T @ c)
    n = G.shape[1]
    E = np.vstack([G.T, h[None, :]])
    f = np.zeros(n + 1)
    f[n] = 1.0
    try:
        v, _ = nnls(E, f, maxiter=50 * (E.shape[1] + 10))
    except RuntimeError:
        return None
    r = E @ v - f
    if abs(r[n]) < 1e-12:                                       # restrições incompatíveis (não ocorre: há ponto viável)
        return None
    u = -r[:n] / r[n]
    return escala * (Li.T @ (u - c))


def _voltar_ao_viavel(y, A, lim) -> np.ndarray:
    """O SLSQP deixa a restrição das bielas violada na ordem da tolerância dele (biela com +1e-6 kN de tração numa
    escora quase nula, D-481). Correção de norma mínima só nas linhas violadas (acima do ruído numérico), levando-as
    ao limite: o passo fica no espaço nulo (equilíbrio exato) e tem a ordem da violação."""
    ativas = np.zeros(len(lim), dtype=bool)
    for _ in range(20):
        ativas |= A @ y > lim + 1e-9
        v = np.nonzero(ativas)[0]
        if not v.size or (A @ y <= lim + 1e-9).all():
            break
        y = y + np.linalg.pinv(A[v]) @ (lim[v] - A[v] @ y)
    return y


def _tensoes_biela(modelo, barras, t, U, k) -> tuple[float | None, float | None]:
    """σ = V/(A·sen²θ) com a área do nó repartida entre as bielas dele pela componente vertical (Blévot)."""
    b = barras[k]
    V = abs(t[k] * U[k][2])
    if V < 1e-9:
        return 0.0, 0.0
    s2 = U[k][2] ** 2
    res = []
    for no in (b.i, b.j):
        Vtot = sum(abs(t[m] * U[m][2]) for m, bb in enumerate(barras)
                   if bb.tipo == "biela" and no in (bb.i, bb.j) and t[m] < 0)
        area = modelo.nos[no].area * (V / Vtot if Vtot > 0 else 1.0)
        res.append(V / (area * s2) if area > 0 else None)
    topo, base = (res[0], res[1]) if modelo.nos[b.i].xyz[2] > modelo.nos[b.j].xyz[2] else (res[1], res[0])
    return topo, base


def calcular(bloco: Bloco, carga: Carregamento, solucao: str = "elástica", beta: float = 0.85,
             d_linha: float | None = None, tirantes: str = "contorno", tg_min: float = TG_MIN,
             arranques: dict | None = None, momento_nao_absorvido: str = "travamento") -> ResultadoBT:
    """Atalho: reações pelo R2 (só cargas dos pilares), montagem e solução."""
    so_pilares = replace(carga, com_peso_proprio=False)
    reac = rigido_6gl(bloco, so_pilares)
    return resolver(montar(bloco, so_pilares, reac, beta, d_linha, tirantes, tg_min, arranques,
                           momento_nao_absorvido), bloco, solucao)
