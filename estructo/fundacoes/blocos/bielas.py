"""Q.5a e Q.5c: bielas e tirantes do bloco rígido (proposta, seção 3; ADR-0010, C). Sem Qt; kN, m, MPa.

B1 — Blévot e Frémy (1967), fórmulas fechadas para 2, 3 e 4 estacas com um pilar centrado (como apresentadas na
literatura brasileira; o oráculo de bibliografia robusta com página é o Q.5a2, D-208). Nó superior a ap/4
do centro do pilar (cada metade ou quarto do pilar leva a sua parcela), nó inferior na altura útil d:
  2 estacas:  tg θ = d/(e/2 − ap/4);            tirante  R = Nd·(2e − ap)/(8d)
  3 estacas:  tg θ = d/(e·√3/3 − 0,3·ap);       radial   R' = Nd·(e·√3 − 0,9·ap)/(9d); nos lados R = R'·√3/3
  4 estacas:  tg θ = d/(e·√2/2 − ap·√2/4);      nos lados R = Nd·(2e − ap)/(16d) (diagonal R·√2)
Tensões nas bielas (Blévot): junto ao pilar Nd/(Ap·sen²θ); junto à estaca Nd/(n·Ae·sen²θ). Limites da NBR 6118:2023,
22.3.2: fcd1 = 0,85·αv2·fcd nos nós CCC (pilar) e fcd3 = 0,72·αv2·fcd nos nós CCT (estaca), αv2 = 1 − fck/250.

B3 — treliça espacial gerada (NBR 6118:2023, 22.3.1 e 22.7.3: modelo biela-tirante tridimensional com as reações
obtidas antes):
1. a seção de cada pilar é dividida em sub-regiões (`geometria.dividir_secao`, D-204) e cada uma recebe a resultante
   da tensão linear σ = c0 + c1·x + c2·y da flexão composta elástica (∫σ = N, ∫xσ = My, ∫yσ = −Mx); o nó superior fica
   no ponto de aplicação dessa resultante, na cota d' + β·d (β = 1 é Blévot; β = 0,85 é Montoya, D-202);
2. nós inferiores no eixo de cada estaca, na cota d' do tirante; as reações das estacas (do método de reações, só
   com as cargas dos pilares) entram como forças nesses nós, e a treliça fica autoequilibrada (22.3.1);
   O cortante e a torção vão aos nós do pilar de modo que Σf = (Vx, Vy) e Σ r × f = (Mx, My, T) no ponto do pilar; a
   mudança de cota dos cortantes e das forças horizontais das estacas volta aos pilares, repartida por N (equilíbrio
   conferido antes de resolver);
3. bielas de cada nó superior às estacas com tg θ entre 0,57 e 2 (22.3.1; D-200), ou à estaca mais próxima com a
   violação apontada; estaca comprimida sem biela na faixa liga ao nó superior mais próximo; barras horizontais entre os nós do mesmo pilar (região nodal) e entre pilares diferentes;
   tirantes inferiores pelo contorno convexo das estacas e pelas arestas de Delaunay das estacas internas;
4. solução elástica pelo método das forças: mínimo de Σ t²·L/(EA) com B·t = −f (equilíbrio dos nós) e bielas só
   comprimidas (programa quadrático no espaço nulo de B, SLSQP); EA das bielas = Ec·Ae, dos tirantes = Es·As com
   As = |T|/fyd iterado (começa em 1 cm²); tirante superior comprimido também com EA do aço (D-214);
5. alternativa por mínimo volume de aço: programação linear (scipy `linprog`, HiGHS) com bielas só comprimidas e
   custo L só na tração de tirantes, tirantes superiores e região nodal (Schlaich, Schäfer e Jennewein, 1987, caminho
   de carga); tirante inferior comprimido é o concreto entre as estacas (D-214).
Recusa com motivo: estaca tracionada, sub-região do pilar tracionada, topologia sem solução só com bielas comprimidas
ou mecanismo (resíduo); estes casos ficam para o Q.5d e o Q.5e.
As = T/fyd (22.3.3).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np
from scipy.linalg import null_space
from scipy.optimize import linprog, minimize
from scipy.spatial import ConvexHull, Delaunay

from estructo.fundacoes.blocos.contrato import Bloco, Carregamento
from estructo.fundacoes.blocos.geometria import dividir_secao, integrais
from estructo.fundacoes.blocos.reacoes import ForaDoDominio, ResultadoReacoes, rigido_6gl

TG_MIN, TG_MAX = 0.57, 2.0          # NBR 6118:2023, 22.3.1 (tangente da inclinação das bielas)
GAMA_C, GAMA_S = 1.4, 1.15          # NBR 6118:2023, 12.4.1 (combinações normais)
ES = 210_000.0                       # MPa, NBR 6118:2023, 8.3.5


def alpha_v2(fck: float) -> float:
    """NBR 6118:2023, 22.3.2 (com 17.4.2.2): αv2 = 1 − fck/250, fck em MPa."""
    return 1.0 - fck / 250.0


def limites_nos(fck: float, gama_c: float = GAMA_C) -> dict:
    """fcd1, fcd2, fcd3 em kPa (NBR 6118:2023, 22.3.2)."""
    fcd = fck / gama_c * 1000.0
    a = alpha_v2(fck)
    return {"CCC": 0.85 * a * fcd, "CTT": 0.60 * a * fcd, "CCT": 0.72 * a * fcd}


def modulo_ecs(fck: float) -> float:
    """Ecs em kPa (NBR 6118:2023, 8.2.8, agregado granítico αE = 1,0): Eci = 5600·√fck; αi = 0,8 + 0,2·fck/80 ≤ 1."""
    return min(1.0, 0.8 + 0.2 * fck / 80.0) * 5600.0 * math.sqrt(fck) * 1000.0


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


def blevot(n: int, Nd: float, e: float, ap: float, d: float, Ap: float, Ae: float, fck: float) -> ResultadoBlevot:
    """B1 para n = 2, 3 ou 4 estacas (fórmulas no cabeçalho); e = distância entre eixos de estacas vizinhas,
    ap = lado do pilar quadrado equivalente, Ap e Ae áreas do pilar e de uma estaca."""
    if n == 2:
        horiz = e / 2 - ap / 4
        radial = Nd * (2 * e - ap) / (8 * d)
        lado = radial
    elif n == 3:
        horiz = e * math.sqrt(3) / 3 - 0.3 * ap
        radial = Nd * (e * math.sqrt(3) - 0.9 * ap) / (9 * d)
        lado = radial * math.sqrt(3) / 3
    elif n == 4:
        horiz = e * math.sqrt(2) / 2 - ap * math.sqrt(2) / 4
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
    tipo: str                        # "pilar" (superior) ou "estaca" (inferior)
    dono: str                        # id do pilar ou da estaca
    forca: tuple[float, float, float] = (0.0, 0.0, 0.0)   # força externa (kN)
    area: float = 0.0                # m², área da sub-região do pilar ou da estaca


@dataclass(frozen=True)
class Barra:
    i: int
    j: int
    tipo: str                        # "biela", "tirante" (inferior), "nodal" (compressão na região do pilar) ou
                                     # "superior" (entre pilares: tirante superior se tracionada, biela se comprimida)
    ativa: bool = True


@dataclass(frozen=True)
class BarraResultado:
    barra: Barra
    forca: float                     # kN, tração > 0
    comprimento: float
    theta: float | None = None       # graus em relação à horizontal (bielas)
    as_nec: float = 0.0              # m², tirantes: |T|/fyd
    sigma_topo: float | None = None  # kPa, biela junto ao pilar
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
    if F <= 1e-9:
        return F, *g.centroide, g.a
    return F, mx / F, my / F, g.a


def d_linha_padrao(bloco: Bloco, phi: float = 0.025) -> float:
    """Cota do eixo do tirante (D-202 e PADRAO-DESENHO-BLOCOS: barras apoiadas sobre as cabeças das estacas):
    max(cobrimento, embutimento) + φ/2 (hipótese, φ = 25 mm)."""
    return max(bloco.cobrimento, bloco.embutimento) + phi / 2


def montar(bloco: Bloco, carga: Carregamento, reacoes: ResultadoReacoes, beta: float = 0.85,
           d_linha: float | None = None, tirantes: str = "contorno", tg_min: float = TG_MIN) -> ModeloBT:
    """B3, passos 1 a 3 do cabeçalho. `reacoes` deve vir do mesmo carregamento sem o peso próprio (o peso próprio vai
    direto às estacas e não passa pelas bielas, D-206)."""
    if carga.com_peso_proprio:
        raise ValueError("a treliça usa só as cargas dos pilares: passe o carregamento sem o peso próprio")
    dl = d_linha_padrao(bloco) if d_linha is None else d_linha
    d = bloco.altura - dl
    z_top = dl + beta * d
    avisos = list(reacoes.avisos)
    pilares = {p.id: p for p in bloco.pilares}
    if any(reacoes.nao_absorvido_momento) and len(carga.esforcos) > 1:
        raise ForaDoDominio("momento não absorvido pelas estacas com mais de um pilar: prever travamento antes")
    # nós das estacas: no eixo da estaca, na cota do tirante; a normal passa pelo nó (sem braço novo)
    fh = np.array(reacoes.nao_absorvido_forca)
    n_est = len(bloco.estacas)
    nos_est: list[No] = []
    for est in bloco.estacas:
        r = reacoes.reacao(est.id)
        if r.normal < -1e-9:
            raise ForaDoDominio(f"estaca {est.id} tracionada ({r.normal:.1f} kN): a treliça com tirante de suspensão "
                                "até o topo é o Q.5d")
        d_eixo = np.array(est.eixo())
        f = -r.normal * d_eixo - np.array(r.transversal)                   # força da estaca no bloco
        if np.linalg.norm(fh) > 1e-9:
            f = f - fh / n_est
        xyz = np.array([est.x, est.y, bloco.z_cabeca]) - (dl - bloco.z_cabeca) / (-d_eixo[2]) * d_eixo
        nos_est.append(No(est.id, tuple(float(v) for v in xyz), "estaca", est.id, tuple(float(v) for v in f), est.area))
    if np.linalg.norm(fh) > 1e-9:
        avisos.append("força horizontal não absorvida levada às cabeças das estacas em partes iguais na treliça")
    # as reações vêm com as forças horizontais na cabeça (z_cabeca) e os cortantes do pilar no topo (h); na treliça
    # eles agem nos nós (dl e z_top). O momento dessa mudança de cota volta aos pilares, repartido por N, para a
    # treliça fechar o equilíbrio de momentos (estática dos corpos rígidos; o braço é de poucos centímetros nas estacas)
    erro = np.zeros(3)
    for no, est in zip(nos_est, bloco.estacas):
        cabeca = np.array([est.x, est.y, bloco.z_cabeca])
        erro += np.cross(np.array(no.xyz) - cabeca, np.array(no.forca))
    n_tot = sum(max(e.N, 0.0) for e in carga.esforcos.values())
    nos: list[No] = []
    for pid, e in carga.esforcos.items():
        p = pilares[pid]
        poli = [(x - p.x, y - p.y) for x, y in p.contorno()]
        Mx = e.Mx - e.Vy * (bloco.altura - z_top)       # cortante do topo (h) levado à cota z_top dos nós
        My = e.My + e.Vx * (bloco.altura - z_top)
        T = e.T
        if n_tot > 0:
            Mx, My, T = Mx - erro[0] * e.N / n_tot, My - erro[1] * e.N / n_tot, T - erro[2] * e.N / n_tot
        if any(reacoes.nao_absorvido_momento):          # um pilar: o que vai ao travamento sai da treliça (D-210)
            Mx -= reacoes.nao_absorvido_momento[0]
            My -= reacoes.nao_absorvido_momento[1]
            T -= reacoes.nao_absorvido_momento[2]
        c0, c1, c2, _, _ = _sigma_linear(poli, e.N, Mx, My)
        partes = [_resultante(s, c0, c1, c2) for s in dividir_secao(poli)]
        if any(F <= 1e-9 for F, *_ in partes):
            raise ForaDoDominio(f"pilar {pid} com sub-região tracionada: a treliça com arranque tracionado é o Q.5d")
        Ftot = sum(F for F, *_ in partes)
        # cortantes repartidos pela força de cada sub-região: a resultante passa pelo centro das forças (xc, yc) e não
        # pelo ponto do pilar, o que cria a torção Vy·xc − Vx·yc; o binário tangencial em torno de (xc, yc), de força
        # líquida nula, leva o que falta para que Σ r × f = T no ponto do pilar (estática dos corpos rígidos)
        xc = sum(x * F for F, x, _, _ in partes) / Ftot
        yc = sum(y * F for F, _, y, _ in partes) / Ftot
        T_bin = T - (e.Vy * xc - e.Vx * yc)
        r2 = sum(((x - xc) ** 2 + (y - yc) ** 2) * F / Ftot for F, x, y, _ in partes)
        for k, (F, x, y, a) in enumerate(partes):
            fx, fy = e.Vx * F / Ftot, e.Vy * F / Ftot
            if abs(T_bin) > 1e-12:
                if r2 < 1e-12:
                    raise ForaDoDominio(f"pilar {pid}: torção sem braço na seção")
                fx += -T_bin * (y - yc) * (F / Ftot) / r2
                fy += T_bin * (x - xc) * (F / Ftot) / r2
            nos.append(No(f"{pid}.{k + 1}", (p.x + x, p.y + y, z_top), "pilar", pid, (fx, fy, -F), a))
    n_sup = len(nos)
    nos += nos_est
    _conferir_equilibrio(nos)
    barras: list[Barra] = []
    for i in range(n_sup):                                     # bielas dentro da faixa de ângulos (22.3.1)
        xi = np.array(nos[i].xyz)
        cand = []
        for j in range(n_sup, len(nos)):
            dv = np.array(nos[j].xyz) - xi
            h = math.hypot(dv[0], dv[1])
            tg = math.inf if h < 1e-9 else -dv[2] / h
            cand.append((h, j, tg))
        ok = [j for h, j, tg in cand if tg_min - 1e-9 <= tg <= TG_MAX + 1e-9]
        if not ok:
            h, j, tg = min(cand)
            ok = [j]
            avisos.append(f"nó {nos[i].id}: nenhuma estaca com a biela dentro de 0,57 ≤ tg θ ≤ 2 (22.3.1); "
                          f"ligado à mais próxima (tg θ = {tg:.2f})")
        barras += [Barra(i, j, "biela") for j in ok]
    for j in range(n_sup, len(nos)):                           # estaca sem biela: liga ao nó mais próximo do topo
        if nos[j].forca[2] > 1e-9 and not any(b.j == j for b in barras):
            dist = [(float(np.linalg.norm(np.array(nos[i].xyz[:2]) - np.array(nos[j].xyz[:2]))), i)
                    for i in range(n_sup)]
            h, i = min(dist)
            barras.append(Barra(i, j, "biela"))
            dz = nos[i].xyz[2] - nos[j].xyz[2]
            tg = math.inf if h < 1e-9 else dz / h
            avisos.append(f"estaca {nos[j].id}: nenhuma biela dentro de 0,57 ≤ tg θ ≤ 2 (22.3.1); ligada ao nó "
                          f"{nos[i].id} (tg θ = {tg:.2f})" + (", carga quase direta sob o pilar" if tg > TG_MAX else ""))
    for i in range(n_sup):                                     # região nodal (mesmo pilar) e tirante superior
        for j in range(i + 1, n_sup):
            barras.append(Barra(i, j, "nodal" if nos[i].dono == nos[j].dono else "superior"))
    barras += [Barra(i, j, "tirante") for i, j in _arestas_estacas(nos[n_sup:], n_sup, tirantes)]
    return ModeloBT(tuple(nos), tuple(barras), dl, beta * d, tuple(avisos))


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
            if b.tipo in ("tirante", "superior", "nodal"):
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
    lim = limites_nos(bloco.fck)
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
        as_nec = abs(t[k]) / fyd if b.tipo in ("tirante", "superior") and t[k] > 0 else 0.0
        if b.tipo == "nodal" and t[k] > 1e-6:
            avisos.append(f"região nodal {modelo.nos[b.i].id}–{modelo.nos[b.j].id} tracionada ({t[k]:.1f} kN): "
                          "fendilhamento sob o pilar, verificar pela 21.2 (22.7.3)")
        if b.tipo == "tirante" and t[k] < -1e-6:
            avisos.append(f"tirante {modelo.nos[b.i].id}–{modelo.nos[b.j].id} comprimido ({t[k]:.1f} kN): o concreto entre "
                          "as estacas trabalha como biela horizontal (D-214)")
        saida.append(BarraResultado(b, float(t[k]), L[k], theta, as_nec, s_top, s_base))
    for r in saida:
        if r.sigma_topo is not None and r.sigma_topo > lim["CCC"] * (1 + 1e-9):
            avisos.append(f"biela {modelo.nos[r.barra.i].id}–{modelo.nos[r.barra.j].id}: σ junto ao pilar "
                          f"{r.sigma_topo:.0f} kPa > fcd1 = {lim['CCC']:.0f} kPa (22.3.2)")
        if r.sigma_base is not None and r.sigma_base > lim["CCT"] * (1 + 1e-9):
            avisos.append(f"biela {modelo.nos[r.barra.i].id}–{modelo.nos[r.barra.j].id}: σ junto à estaca "
                          f"{r.sigma_base:.0f} kPa > fcd3 = {lim['CCT']:.0f} kPa (22.3.2)")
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
        ea = np.array([ES * 1000.0 * As[k] if b.tipo in ("tirante", "superior") else ec * area_b[k]
                       for k, b in enumerate(barras)])
        w = np.array(L) / ea
        w = w / w.mean()                                         # só a proporção entre as flexibilidades importa
        H = Z.T @ (w[:, None] * Z)
        g = Z.T @ (w * t0)
        if bi.size:
            res = minimize(lambda y: 0.5 * y @ H @ y + g @ y, y, jac=lambda y: H @ y + g, method="SLSQP",
                           constraints=[{"type": "ineq", "fun": lambda y: lim - A @ y, "jac": lambda y: -A}],
                           options={"ftol": 1e-14, "maxiter": 1000})
            y = res.x
            convergiu = bool(res.success)
        else:
            y = np.linalg.solve(H, -g)
        t = t0 + Z @ y
        novo = np.array([max(abs(t[k]) / fyd, 1e-5) if b.tipo in ("tirante", "superior") else As[k]
                         for k, b in enumerate(barras)])
        if np.allclose(novo, As, rtol=1e-6):
            break
        As = novo
    return t0 + Z @ y, convergiu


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
    topo, base = (res[0], res[1]) if modelo.nos[b.i].tipo == "pilar" else (res[1], res[0])
    return topo, base


def calcular(bloco: Bloco, carga: Carregamento, solucao: str = "elástica", beta: float = 0.85,
             d_linha: float | None = None, tirantes: str = "contorno", tg_min: float = TG_MIN) -> ResultadoBT:
    """Atalho: reações pelo R2 (só cargas dos pilares), montagem e solução."""
    so_pilares = replace(carga, com_peso_proprio=False)
    reac = rigido_6gl(bloco, so_pilares)
    return resolver(montar(bloco, so_pilares, reac, beta, d_linha, tirantes, tg_min), bloco, solucao)
