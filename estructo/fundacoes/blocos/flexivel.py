"""Q.7: bloco FLEXÍVEL sob um ou vários pilares e sobre um número qualquer de estacas, pelo modelo sólido (R5). Sem
Qt; kN, m; armaduras em m².

Procedimento (pesquisa de 22/11/2026, `docs/blocos/REVISAO-BLOCOCALC-FLEXIVEL.md`; hipóteses em D-438 e D-439):

1. Reações e esforços do modelo sólido elástico (`solido.calcular`) com a rigidez axial das estacas (NBR 6118:2023,
   22.7.2.2: bloco flexível exige análise da distribuição de esforços). As seções de dimensionamento entram como
   linhas da malha, para que as resultantes saiam pelo equilíbrio exato da parte isolada.
2. Flexão, armadura inferior, em cada direção: maior momento positivo (tração no fundo) entre as seções S1 de cada
   lado de cada pilar (CEB-70, Boletim 73, Ap. 4, item 3.1: 0,15·a para dentro da face) e as seções de toda a
   varredura fora do miolo dos pilares (entre pilares e nos balanços), largura toda do bloco no corte (item 3.1).
   Armadura superior: maior momento negativo da mesma varredura (item 3.2, fig. 9), só onde |Md| ≥ Md,mín
   (17.3.5.2.1, D-650 a); abaixo disso, só a pele. As pela flexão simples
   (NBR 17.2.2, `sapatas.flexao.armadura_retangular`), As,mín da Tabela 17.3 na seção b × h; regra de 1/5 entre as
   direções da armadura inferior (CEB-70, 3.2).
3. Cortante de uma direção em cada face de cada pilar (CEB-70, item 6): seção a d/2 da face, ou na face quando uma
   estaca fica a menos de d/2 dela; cortante = resultante do modelo sólido só na faixa b2 = b + d (b = lado do pilar
   paralelo à seção) centrada no pilar e cortada pelo bloco; limites Tm do CEB (D-248, `ceb70.limite_tm`) e VRd1 da
   NBR 19.4.1 com bw = b2 (`sapatas.flexao.cortante_laje`). Os dois têm de atender (hipótese conservadora, D-439).
   Com vários pilares, c e as estacas «além da face» só até o pilar seguinte naquele sentido (o que estiver na faixa
   da largura do pilar ± h), D-439.
4. Punção de cada pilar (NBR 19.5): C na face (τRd2) e C′ a 2d (τRd1 com ρ = √(ρx·ρy)), τSd = FSd/(u·d) +
   Σ K·MSd/(Wp·d), Wp = ∫|e| dℓ e K da Tabela 19.2 (19.5.2.2). C′ só com os trechos dentro do bloco (como o C′
   cortado das sapatas). FSd = N menos a parte das reações das estacas dentro de C′, proporcional à área da seção da
   estaca dentro do contorno (D-439; o BlocoCalc desconta a estaca inteira pelo eixo). Estaca dentro do C′ de mais de
   um pilar: sem desconto (a favor da segurança).
5. Estacas: cortante local do CEB-70, item 6.4 (`ceb70.limite_rm`, mesma hipótese da D-248), e punção na face da
   estaca (contorno C, τRd2). O C′ a 2d da estaca só é verificado quando nenhum pilar cai dentro dele (com o pilar
   dentro, a carga vai direto por biela; D-439).

As cargas são de cálculo (combinação ELU pronta, como no CEB-70 e nas bielas).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from estructo.fundacoes.blocos import ceb70
from estructo.fundacoes.blocos import solido as so
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento
from estructo.fundacoes.sapatas import flexao as fx
from estructo.fundacoes.sapatas import puncao as pc

FRACAO_S1 = ceb70.FRACAO_S1
PHI_PADRAO = 0.020          # m, bitola de partida para d (hipótese, como o d' das bielas)
TOL = 1e-6
PASSOS_ARCO = 16


def _n(v: float, casas: int = 1) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


@dataclass(frozen=True)
class SecaoFlexao:
    eixo: str                   # direção das barras ("x": seção x = posição)
    posicao: float
    origem: str                 # "S1 P1 +x", "varredura"
    M: float                    # kN·m (> 0 traciona o fundo)
    b: float                    # m, largura do bloco no corte
    d: float
    armadura: fx.Armadura


@dataclass(frozen=True)
class Direcao:
    eixo: str
    inferior: SecaoFlexao       # seção que manda na armadura inferior
    superior: SecaoFlexao | None
    as_inf: float               # m², depois do As,mín e da regra de 1/5
    as_sup: float               # m², 0 sem tração no topo
    as_inf_calc: float


@dataclass(frozen=True)
class Cortante:
    pilar: str
    lado: str
    posicao: float
    motivo: str
    V: float                    # kN, na faixa b2
    V_total: float              # kN, no corte inteiro
    b2: float
    h2: float
    c: float
    Tm: float
    VRd1: float

    @property
    def atende(self) -> bool:
        return self.V <= min(self.Tm, self.VRd1) + 1e-9


@dataclass(frozen=True)
class Puncao:
    elemento: str               # id do pilar ou da estaca
    contorno: str               # "C" ou "C′"
    u: float                    # m
    FSd: float                  # kN
    desconto: float             # kN, reações dentro do contorno descontadas
    tau: float                  # kPa
    limite: float               # kPa
    nota: str = ""

    @property
    def atende(self) -> bool:
        return self.tau <= self.limite + 1e-9


@dataclass(frozen=True)
class AncoragemSolido:
    """D-650 b) (Eng. Rodrigo, 27/11/2026: «compare os dois»): a força que a malha inferior ancora numa estaca de
    ponta, pelo sólido. A ancoragem começa na face interna da estaca (22.7.4.1.1, como na treliça); a força nesse ponto
    é a do momento decalado de a_l = d para dentro do bloco (17.4.2.2 c e 18.3.2.3.1, a_l ≤ d; hipótese
    conservadora), Fs = As,calc·fyd com As,calc da flexão simples na largura toda do corte. Disponível = alcance da
    estaca para dentro + distância do eixo à face do bloco − cobrimento (o mesmo comprimento da treliça, `nos`)."""
    estaca: str
    eixo: str                   # direção das barras
    sentido: int                # +1: a face do bloco fica para +eixo
    secao: float                # m, posição da seção decalada
    M: float                    # kN·m na seção decalada (> 0 traciona o fundo)
    as_calc: float              # m², na largura toda do corte
    Fs: float                   # kN
    lb_disp: float              # m


@dataclass
class ResultadoFlexivel:
    carga: str
    d: float
    solido: so.ResultadoSolido
    secoes: list[SecaoFlexao]
    direcoes: dict              # "x"/"y" -> Direcao
    cortantes: list[Cortante]
    puncao: list[Puncao]
    local: list                 # ceb70.CortanteLocal
    avisos: list[str] = field(default_factory=list)
    reacoes: dict = field(default_factory=dict)     # estaca -> (Rx, Ry, Rz) kN, Rz > 0 comprime
    ancoragens: list = field(default_factory=list)  # AncoragemSolido das estacas de ponta (D-650 b)

    @property
    def atende(self) -> bool:
        return (all(c.atende for c in self.cortantes) and all(p.atende for p in self.puncao)
                and all(c.atende for c in self.local)
                and all(d.inferior.armadura.ok and (d.superior is None or d.superior.armadura.ok)
                        for d in self.direcoes.values()))


# ---------------------------------------------------------------------------------------------- geometria
def _faixa_pilar(pilar, a: int) -> tuple[float, float]:
    c = pilar.contorno()
    v = [q[a] for q in c]
    return min(v), max(v)


def _s1(bloco: Bloco) -> list[tuple[str, int, float, str]]:
    """(eixo, a, posição, origem) das S1 de cada lado de cada pilar."""
    out = []
    for p in bloco.pilares:
        for eixo, a in (("x", 0), ("y", 1)):
            lo, hi = _faixa_pilar(p, a)
            lado = hi - lo
            out.append((eixo, a, hi - FRACAO_S1 * lado, f"S1 {p.id} +{eixo}"))
            out.append((eixo, a, lo + FRACAO_S1 * lado, f"S1 {p.id} −{eixo}"))
    return out


def _no_miolo(bloco: Bloco, a: int, s: float) -> bool:
    for p in bloco.pilares:
        lo, hi = _faixa_pilar(p, a)
        lado = hi - lo
        if lo + FRACAO_S1 * lado + TOL < s < hi - FRACAO_S1 * lado - TOL:
            return True
    return False


def _cortes_cortante(bloco: Bloco, d: float):
    """(pilar, lado, a, posição, motivo, b2, faixa, estacas além, c) do item 6.2 do CEB-70 para cada face."""
    cont = list(bloco.contorno)
    out = []
    for p in bloco.pilares:
        for lado, u in ceb70.LADOS:
            a = 0 if u[1] == 0 else 1
            sg = u[a]
            lo, hi = _faixa_pilar(p, a)
            face = hi if sg > 0 else lo
            blo, bhi = _faixa_pilar(p, 1 - a)
            blo0, bhi0 = blo - bloco.altura, bhi + bloco.altura
            b = bhi - blo
            # com vários pilares, só as estacas antes do próximo pilar no sentido do lado (D-439)
            lim = math.inf
            for q in bloco.pilares:
                if q.id == p.id:
                    continue
                qlo, qhi = _faixa_pilar(q, 1 - a)
                if qhi < blo0 - TOL or qlo > bhi0 + TOL:
                    continue                                 # pilar fora da faixa do lado do pilar
                qa, qb = _faixa_pilar(q, a)
                perto_q = min(sg * (qa - face), sg * (qb - face))
                if perto_q > TOL:
                    lim = min(lim, perto_q)
            sp = [(e, sg * ((e.x, e.y)[a] - face)) for e in bloco.estacas]
            sp = [(e, t) for e, t in sp if t < lim - TOL]
            alem = [(e, t) for e, t in sp if t > TOL]
            if not alem:
                continue
            c = max(t for _e, t in alem)
            perto = any(t - e.diametro / 2 < d / 2 - TOL and t + e.diametro / 2 > TOL for e, t in sp)
            largura_face = ceb70._corda(cont, u, sg * face)
            if perto:
                pos, motivo = face, "estaca a menos de d/2 da face"
            elif c > ceb70.ALONGADO * largura_face:
                pos, motivo = face, "bloco alongado"
            else:
                pos, motivo = face + sg * d / 2, "d/2 da face"
            meio = (blo + bhi) / 2
            faixa = (meio - (b + d) / 2, meio + (b + d) / 2)
            out.append((p, lado, a, sg, pos, motivo, faixa, c))
    return out


# ------------------------------------------------------------------------------------------------ punção
def _contorno_c1(pilar, r: float):
    return pc.offset_convexo(pilar.contorno(), r, PASSOS_ARCO)


def _segmentos_dentro(poligono, bloco: Bloco, n: int = 8):
    """Segmentos (p, q) do polígono fechado com o ponto médio dentro do bloco (subdivididos em n)."""
    return _segmentos_no_contorno(_pontos(poligono), _pontos(bloco.contorno), n)


def _pontos(poligono) -> tuple:
    return tuple((q[0], q[1]) for q in poligono)


@lru_cache(maxsize=256)                      # PG.61: a mesma geometria em todas as combinações do bloco
def _segmentos_no_contorno(poligono: tuple, cont: tuple, n: int) -> tuple:
    from estructo.geometria.poligonos import FORA, ponto_no_poligono
    out = []
    m = len(poligono)
    for k in range(m):
        p0, p1 = np.array(poligono[k]), np.array(poligono[(k + 1) % m])
        for i in range(n):
            a, b = p0 + (p1 - p0) * i / n, p0 + (p1 - p0) * (i + 1) / n
            if ponto_no_poligono(tuple((a + b) / 2), cont) != FORA:
                out.append((a, b))
    return tuple(out)


def _wp(segs, cx: float, cy: float) -> tuple[float, float]:
    """Wp (m²) para momento em torno de x (excentricidade em y) e de y (em x): ∫|e| dℓ (19.5.2.2)."""
    wx = wy = 0.0
    for a, b in segs:
        L = float(np.hypot(*(b - a)))
        m = (a + b) / 2
        wx += abs(m[1] - cy) * L
        wy += abs(m[0] - cx) * L
    return wx, wy


def _fracao_circulo_dentro(poligono, x: float, y: float, r: float, n: int = 12) -> float:
    """Fração da área do círculo (x, y, r) dentro do polígono convexo (amostragem polar n × 4n)."""
    return _fracao_no_poligono(_pontos(poligono), x, y, r, n)


@lru_cache(maxsize=4096)                     # PG.61: a mesma geometria em todas as combinações do bloco
def _fracao_no_poligono(poligono: tuple, x: float, y: float, r: float, n: int) -> float:
    from estructo.geometria.poligonos import FORA, ponto_no_poligono
    dentro = tot = 0.0
    for i in range(n):
        rr = r * math.sqrt((i + 0.5) / n)
        for j in range(4 * n):
            t = 2 * math.pi * (j + 0.5) / (4 * n)
            tot += 1
            if ponto_no_poligono((x + rr * math.cos(t), y + rr * math.sin(t)), poligono) != FORA:
                dentro += 1
    return dentro / tot


def _puncao_pilares(bloco: Bloco, carga: Carregamento, reac: dict, d: float, rho: float, mat: fx.Materiais,
                    avisos: list[str]) -> list[Puncao]:
    out = []
    trd1 = pc.tau_rd1(d, rho, mat)
    trd2 = pc.tau_rd2(mat)
    c1s = {p.id: _contorno_c1(p, 2 * d) for p in bloco.pilares}
    fr = {}                                  # (pilar, estaca) -> fração da estaca dentro do C′
    for p in bloco.pilares:
        for e in bloco.estacas:
            f = _fracao_circulo_dentro(c1s[p.id], e.x, e.y, e.diametro / 2)
            if f > 0:
                fr[(p.id, e.id)] = f
    for p in bloco.pilares:
        es = carga.esforcos.get(p.id)
        if es is None or es.N <= 0:
            continue
        c = p.contorno()
        lx0, lx1 = _faixa_pilar(p, 0)
        ly0, ly1 = _faixa_pilar(p, 1)
        cx_, cy_ = p.x, p.y
        # C: perímetro do pilar dentro do bloco
        segs0 = _segmentos_dentro(c, bloco)
        u0 = sum(float(np.hypot(*(b - a))) for a, b in segs0)
        if u0 > 0:
            out.append(Puncao(p.id, "C", u0, es.N, 0.0, es.N / (u0 * d), trd2))
        # C′
        segs = _segmentos_dentro(c1s[p.id], bloco)
        u1 = sum(float(np.hypot(*(b - a))) for a, b in segs)
        if u1 <= 0:
            continue
        desc = 0.0
        for e in bloco.estacas:
            f = fr.get((p.id, e.id), 0.0)
            if f <= 0:
                continue
            outros = [q for q in bloco.pilares if q.id != p.id and (q.id, e.id) in fr]
            if outros:
                continue
            desc += f * max(reac[e.id][2], 0.0)
        fsd = max(es.N - desc, 0.0)
        wx, wy = _wp(segs, cx_, cy_)
        c1x, c1y = lx1 - lx0, ly1 - ly0
        tau = fsd / (u1 * d)
        if abs(es.My) > 0 and wy > 0:                     # My: excentricidade em x, C1 = lado em x
            tau += pc.coef_k(c1x / c1y) * abs(es.My) / (wy * d)
        if abs(es.Mx) > 0 and wx > 0:
            tau += pc.coef_k(c1y / c1x) * abs(es.Mx) / (wx * d)
        cortado = u1 < sum(float(np.hypot(*(np.array(c1s[p.id][(k + 1) % len(c1s[p.id])]) - c1s[p.id][k])))
                           for k in range(len(c1s[p.id]))) - 1e-6
        nota = "C′ cortado pelo bloco: só os trechos dentro" if cortado else ""
        out.append(Puncao(p.id, "C′", u1, fsd, desc, tau, trd1, nota))
    return out


def _puncao_estacas(bloco: Bloco, reac: dict, d: float, rho: float, mat: fx.Materiais) -> list[Puncao]:
    out = []
    trd1 = pc.tau_rd1(d, rho, mat)
    trd2 = pc.tau_rd2(mat)
    for e in bloco.estacas:
        R = max(reac[e.id][2], 0.0)
        if R <= 0:
            continue
        u0 = math.pi * e.diametro
        out.append(Puncao(e.id, "C", u0, R, 0.0, R / (u0 * d), trd2))
        r1 = e.diametro / 2 + 2 * d
        circ = [(e.x + r1 * math.cos(2 * math.pi * k / 64), e.y + r1 * math.sin(2 * math.pi * k / 64))
                for k in range(64)]
        pil = [p for p in bloco.pilares if any(math.hypot(q[0] - e.x, q[1] - e.y) < r1 for q in p.contorno())]
        if pil:
            continue                                     # pilar dentro do C′ da estaca: biela direta (D-439)
        segs = _segmentos_dentro(circ, bloco, 2)
        u1 = sum(float(np.hypot(*(b - a))) for a, b in segs)
        if u1 > 0:
            out.append(Puncao(e.id, "C′", u1, R, 0.0, R / (u1 * d), trd1, "estaca sem pilar dentro do C′"))
    return out


# ------------------------------------------------------------------------------------------------ cálculo
@dataclass(frozen=True)
class _Geometria:
    dl: float
    d: float
    d_sup: float
    mat: object
    cortes_v: list
    s1: list
    extras: tuple
    ancoragem: list = field(default_factory=list)


def md_min(b: float, h: float, fck: float) -> float:
    """Md,mín = 0,8·W0·fctk,sup (NBR 6118:2023, 17.3.5.2.1), W0 = b·h²/6, fctk,sup = 1,3·fctm (8.2.5); kN·m."""
    from estructo.concreto.ancoragem import fctm
    return 0.8 * b * h * h / 6.0 * 1.3 * fctm(fck) * 1000.0


def _geometria(bloco: Bloco, d_linha: float | None) -> _Geometria:
    dl = d_linha if d_linha is not None else max(bloco.cobrimento, bloco.embutimento) + PHI_PADRAO / 2
    h = bloco.altura
    d = h - dl
    d_sup = h - bloco.cobrimento - PHI_PADRAO / 2
    mat = fx.Materiais(bloco.fck, bloco.fyk)
    cortes_v = _cortes_cortante(bloco, d)
    s1 = _s1(bloco)
    ext = ([s for eixo, _a, s, _o in s1 if eixo == "x"] + [pos for _p, _l, a, _s, pos, *_r in cortes_v if a == 0]
           + [f for _p, _l, a, _s, _pos, _m, fx_, _c in cortes_v if a == 1 for f in fx_],
           [s for eixo, _a, s, _o in s1 if eixo == "y"] + [pos for _p, _l, a, _s, pos, *_r in cortes_v if a == 1]
           + [f for _p, _l, a, _s, _pos, _m, fx_, _c in cortes_v if a == 0 for f in fx_])
    anc = _secoes_ancoragem(bloco, d)
    ext = (ext[0] + [q[3] for q in anc if q[1] == "x"], ext[1] + [q[3] for q in anc if q[1] == "y"])
    return _Geometria(dl, d, d_sup, mat, cortes_v, s1, ext, anc)


def _secoes_ancoragem(bloco: Bloco, d: float) -> list[tuple[str, str, int, float, float]]:
    """(estaca, eixo, sentido, seção decalada, ℓb,disp) de cada estaca de ponta em cada direção (D-650 b): a estaca
    sem outra além dela, na faixa da sua largura, até a face do bloco naquele sentido (as barras da malha terminam
    ali). Seção = face interna da estaca − sentido·d (decalagem a_l = d), sem passar do centro das estacas."""
    from estructo.fundacoes.blocos.nos import distancia_ate_face
    saida = []
    for e in bloco.estacas:
        for eixo, a in (("x", 0), ("y", 1)):
            c, t = (e.x, e.y)[a], (e.y, e.x)[a]
            for sg in (1, -1):
                u = (sg, 0.0) if a == 0 else (0.0, sg)
                alem = [o for o in bloco.estacas if o is not e and sg * ((o.x, o.y)[a] - c) > 1e-6
                        and abs((o.y, o.x)[a] - t) < (e.largura_minima + o.largura_minima) / 2]
                if alem:
                    continue
                dist = distancia_ate_face(bloco.contorno, (e.x, e.y), u)
                if not math.isfinite(dist):
                    continue
                r_in = e.alcance((-u[0], -u[1]))
                disp = r_in + dist - bloco.cobrimento
                # sem passar do centro das estacas na direção, onde fica o maior momento do vão
                meio = sum((o.x, o.y)[a] for o in bloco.estacas) / len(bloco.estacas)
                pos = c - sg * (r_in + d)
                pos = max(pos, meio) if sg > 0 else min(pos, meio)
                saida.append((e.id, eixo, sg, pos, disp))
    return saida


def calcular(bloco: Bloco, carga: Carregamento, passo: float | None = None, d_linha: float | None = None,
             modulo: float | None = None) -> ResultadoFlexivel:
    g = _geometria(bloco, d_linha)
    r = so.calcular(bloco, carga, passo=passo, modulo=modulo, extras=g.extras)

    def res(eixo, pos, faixa=None):
        return so.resultantes(r, eixo, pos, faixa)
    return _dimensionar(bloco, carga, g, (r.malha.xs, r.malha.ys), res, r.reacoes, r, list(r.avisos))


def _dimensionar(bloco: Bloco, carga: Carregamento, g: _Geometria, malha_xy, res, reac: dict, solido,
                 avisos: list) -> ResultadoFlexivel:
    """Itens 2 a 5 do cabeçalho com as resultantes de seção `res(eixo, posição, faixa)` → (N, V, Vh, M) e as reações
    {estaca: (Rx, Ry, Rz)} de um carregamento (do sólido resolvido ou da superposição dos unitários)."""
    d, d_sup, mat, cortes_v, s1 = g.d, g.d_sup, g.mat, g.cortes_v, g.s1
    h = bloco.altura
    cont = list(bloco.contorno)

    # flexão
    secoes: list[SecaoFlexao] = []
    for eixo, a, s, origem in s1:
        M_ = res(eixo, s)[3]
        b = ceb70._corda(cont, (1.0, 0.0) if a == 0 else (0.0, 1.0), s)
        secoes.append(SecaoFlexao(eixo, s, origem, M_, b, d, fx.armadura_retangular(max(M_, 0), b,
                                                                                           d, h, mat)))
    for eixo, a in (("x", 0), ("y", 1)):
        linhas = malha_xy[a]
        for s in linhas[1:-1]:                           # varredura nas linhas da malha (equilíbrio exato)
            if _no_miolo(bloco, a, s):
                continue
            b = ceb70._corda(cont, (1.0, 0.0) if a == 0 else (0.0, 1.0), float(s))
            M = res(eixo, float(s))[3]
            dd = d if M >= 0 else d_sup
            secoes.append(SecaoFlexao(eixo, float(s), "varredura", M, b, dd,
                                      fx.armadura_retangular(abs(M), b, dd, h, mat)))
    direcoes = {}
    for eixo in ("x", "y"):
        sx = [s for s in secoes if s.eixo == eixo]
        pos_ = [s for s in sx if s.M >= 0]
        # D-650 a) (Eng. Rodrigo, 27/11/2026): armadura superior de flexão só com |Md| ≥ Md,mín = 0,8·W0·fctk,sup
        # (17.3.5.2.1, W0 = b·h²/6, fctk,sup = 1,3·fctm, 8.2.5); abaixo disso a seção não fissura e fica a pele
        neg_ = [s for s in sx if s.M < -TOL and -s.M >= md_min(s.b, h, bloco.fck)]
        if pos_:
            inf = max(pos_, key=lambda s: (s.armadura.As if s.armadura.As is not None else math.inf, s.M))
        else:                                            # sem tração no fundo: só o As,mín
            m0 = max(sx, key=lambda s: s.M)
            inf = SecaoFlexao(eixo, m0.posicao, m0.origem, 0.0, m0.b, d, fx.armadura_retangular(0.0, m0.b, d, h, mat))
        sup = max(neg_, key=lambda s: (s.armadura.As if s.armadura.As is not None else math.inf, -s.M), default=None)
        direcoes[eixo] = (inf, sup)
    calc = {e: (direcoes[e][0].armadura.As or 0.0) for e in direcoes}
    final = {}
    for eixo in ("x", "y"):
        inf, sup = direcoes[eixo]
        outra = calc["y" if eixo == "x" else "x"]
        as_inf = max(inf.armadura.requerida or 0.0, ceb70.TRANSVERSAL * outra)
        as_sup = 0.0 if sup is None else (sup.armadura.requerida or 0.0)
        final[eixo] = Direcao(eixo, inf, sup, as_inf, as_sup, calc[eixo])
        for s_ in (inf, sup):
            if s_ is not None and not s_.armadura.ok:
                avisos.append(f"{s_.origem} {eixo} = {_n(s_.posicao, 2)} m: x/d acima do limite (14.6.4.3), "
                              "aumentar a altura")
        if sup is not None:
            avisos.append(f"direção {eixo}: momento negativo {_n(sup.M)} kN·m em {eixo} = {_n(sup.posicao, 2)} m, "
                          "armadura superior (CEB-70, 3.2)")

    # cortante
    cortantes = []
    for p, lado, a, sg, pos, motivo, faixa, c in cortes_v:
        eixo = "xy"[a]
        b_cont = ceb70._corda(cont, (1.0, 0.0) if a == 0 else (0.0, 1.0), pos)
        V_t = res(eixo, pos)[1]
        V_b = res(eixo, pos, faixa)[1]
        t_lo = min(q[1 - a] for q in cont)
        t_hi = max(q[1 - a] for q in cont)
        b2 = min(faixa[1], t_hi) - max(faixa[0], t_lo)
        b2 = min(b2, b_cont)
        V = sg * V_b                           # positivo: estacas além da face empurram para cima
        dd1 = max((sg * ((e.x, e.y)[a] - pos) for e in bloco.estacas), default=0.0)
        h2 = min(d, ceb70.LIMITE_D * dd1) if dd1 > 0 else d
        rho1 = final[eixo].as_inf / (b_cont * d)
        cortantes.append(Cortante(p.id, lado, pos, motivo, V, sg * V_t, b2, h2, c,
                                  ceb70.limite_tm(b2, h2, c, d, bloco.fck), fx.cortante_laje(b2, d, rho1, mat)))
    for ct_ in cortantes:
        if not ct_.atende:
            avisos.append(f"cortante {ct_.pilar} {ct_.lado}: V = {_n(ct_.V)} kN > mín(Tm, VRd1) = "
                          f"{_n(min(ct_.Tm, ct_.VRd1))} kN; aumentar a altura")

    # punção e cortante local
    bx = ceb70._corda(cont, (0.0, 1.0), sum(q[1] for q in cont) / len(cont))
    by = ceb70._corda(cont, (1.0, 0.0), sum(q[0] for q in cont) / len(cont))
    rho = math.sqrt(min(final["x"].as_inf / (bx * d), 0.02) * min(final["y"].as_inf / (by * d), 0.02))
    pun = _puncao_pilares(bloco, carga, reac, d, rho, mat, avisos) + _puncao_estacas(bloco, reac, d, rho, mat)
    for p_ in pun:
        if not p_.atende:
            avisos.append(f"punção {p_.elemento} {p_.contorno}: τSd = {_n(p_.tau / 1000, 3)} MPa > "
                          f"{_n(p_.limite / 1000, 3)} MPa")
    local = []
    for e in bloco.estacas:
        R = reac[e.id][2]
        meia = (d + e.largura_minima) / 2
        b2l = meia + min(meia, ceb70._distancia_borda(cont, e.x, e.y))
        cl = ceb70.CortanteLocal(e.id, R, b2l, d, ceb70.limite_rm(b2l, d, bloco.fck))
        local.append(cl)
        if not cl.atende:
            avisos.append(f"estaca {e.id}: R = {_n(R)} kN > Rm = {_n(cl.limite)} kN (CEB-70, 6.4)")
    ancs = []
    for est, eixo, sg, pos, disp in g.ancoragem:
        # a linha da malha mais perto (a malha junta linhas próximas; nela a resultante sai pelo equilíbrio exato)
        linhas = malha_xy[0 if eixo == "x" else 1]
        pos = float(min(linhas, key=lambda v: (abs(v - pos), sg * v)))
        M_ = res(eixo, pos)[3]
        b = ceb70._corda(cont, (1.0, 0.0) if eixo == "x" else (0.0, 1.0), pos)
        arm = fx.armadura_retangular(max(M_, 0.0), b, d, h, mat)
        as_c = arm.As if arm.As is not None else math.inf
        ancs.append(AncoragemSolido(est, eixo, sg, pos, M_, as_c, as_c * mat.fyd, disp))
    return ResultadoFlexivel(carga.nome, d, solido, secoes, final, cortantes, pun, local, avisos, dict(reac),
                             ancs)


# --------------------------------------------------------------------------------- várias combinações
@dataclass
class Envoltoria:
    """O bloco flexível em várias combinações com uma montagem do sólido só (`calcular_varios`): o modelo é linear
    (D-438), as resultantes de seção e as reações de cada combinação saem da superposição dos carregamentos unitários
    (peso próprio e cada esforço de cada pilar). Os `resultados` não guardam o campo de tensões; `solido(nome)` monta o
    de uma combinação para o visualizador."""
    bloco: Bloco
    resultados: list            # ResultadoFlexivel por combinação (solido = None)
    cargas: list
    sistema: object = None
    U: object = None
    chaves: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    passo: float | None = None
    d_linha: float | None = None
    modulo: float | None = None

    def compactar(self) -> "Envoltoria":
        """Solta a matriz e os unitários (dezenas de MB por bloco) para guardar o resultado no processamento; o
        `solido` passa a remontar o sólido da combinação pedida."""
        self.sistema = self.U = None
        self.chaves = []
        return self

    def _maior(self, eixo: str, campo: str) -> tuple[float, str | None]:
        vals = [(getattr(r.direcoes[eixo], campo), r.carga) for r in self.resultados]
        return max(vals, default=(0.0, None))

    def as_inferior(self, eixo: str) -> tuple[float, str | None]:
        """(As em m², combinação) da armadura inferior na direção (barras paralelas ao eixo)."""
        return self._maior(eixo, "as_inf")

    def as_superior(self, eixo: str) -> tuple[float, str | None]:
        return self._maior(eixo, "as_sup")

    @property
    def atende(self) -> bool:
        return all(r.atende for r in self.resultados)

    def falhas(self) -> list[str]:
        """«combinação: aviso» das verificações que não atendem (cortante, punção, cortante local, x/d)."""
        out = []
        for r in self.resultados:
            if r.atende:
                continue
            for a in r.avisos:
                if a.startswith(("cortante", "punção", "estaca ")) or "x/d" in a:
                    out.append(f"{r.carga}: {a}")
        return out

    def ancoragens(self) -> list:
        """A maior força de ancoragem pelo sólido de cada estaca de ponta e direção, entre as combinações:
        [(AncoragemSolido, combinação)]."""
        melhor: dict = {}
        for r in self.resultados:
            for a in r.ancoragens:
                k = (a.estaca, a.eixo, a.sentido)
                if k not in melhor or a.Fs > melhor[k][0].Fs:
                    melhor[k] = (a, r.carga)
        return list(melhor.values())

    def critica(self) -> str | None:
        """A combinação de maior armadura inferior (soma das duas direções), para abrir o visualizador."""
        if not self.resultados:
            return None
        return max(self.resultados, key=lambda r: r.direcoes["x"].as_inf + r.direcoes["y"].as_inf).carga

    def solido(self, nome: str) -> so.ResultadoSolido:
        carga = next(c for c in self.cargas if c.nome == nome)
        if self.sistema is None:                         # compactada: remonta só esta combinação
            g = _geometria(self.bloco, self.d_linha)
            return so.calcular(self.bloco, carga, passo=self.passo, modulo=self.modulo, extras=g.extras)
        return so.resultado(self.sistema, self.U @ so.coeficientes(self.chaves, carga, self.bloco), carga)

    def resultado(self, nome: str) -> ResultadoFlexivel:
        """O resultado da combinação com o campo de tensões (para o visualizador)."""
        from dataclasses import replace
        r = next(x for x in self.resultados if x.carga == nome)
        return replace(r, solido=self.solido(nome))


def calcular_varios(bloco: Bloco, cargas, passo: float | None = None, d_linha: float | None = None,
                    modulo: float | None = None) -> Envoltoria:
    """O bloco flexível em cada carregamento de `cargas` (combinações ELU), montando e resolvendo o sólido uma vez por
    esforço unitário em vez de uma vez por combinação. Mesmo resultado de `calcular` em cada uma (teste
    `test_varios_igual_a_um_por_um`)."""
    cargas = list(cargas)
    g = _geometria(bloco, d_linha)
    s = so.preparar(bloco, passo, modulo, extras=g.extras)
    ids = {p.id for p in bloco.pilares}
    comps = sorted({(p, k) for c in cargas for p, es in c.esforcos.items() if p in ids
                    for k, v in enumerate((es.Vx, es.Vy, es.N, es.Mx, es.My, es.T)) if abs(v) > 0})
    s.K = None                               # PG.66: os carregamentos usam só a reduzida
    U, chaves = so.unitarios(s, comps, any(c.com_peso_proprio for c in cargas))
    s.soltar_rigidez()
    ru = so.resultado_unitarios(s, U, chaves)
    reac_u = so.reacoes_unitarias(s, U)
    cache: dict = {}

    def unit(eixo, pos, faixa):
        chave = (eixo, round(float(pos), 9), None if faixa is None else tuple(round(float(v), 9) for v in faixa))
        if chave not in cache:
            cache[chave] = np.array(so.resultantes(ru, eixo, float(pos), faixa))     # (4, k)
        return cache[chave]
    avisos = ["estacas como apoio rígido (rigidez axial não informada): as reações dependem só da rigidez do bloco "
              "(D-438)"] if s.rigido else []
    resultados = []
    for c in cargas:
        coef = so.coeficientes(chaves, c, bloco)

        def res(eixo, pos, faixa=None, _c=coef):
            return tuple(float(v) for v in unit(eixo, pos, faixa) @ _c)
        reac = {e: tuple(float(v) for v in M @ coef) for e, M in reac_u.items()}
        resultados.append(_dimensionar(bloco, c, g, (s.malha.xs, s.malha.ys), res, reac, None, list(avisos)))
    return Envoltoria(bloco, resultados, cargas, s, U, chaves, avisos, passo, d_linha, modulo)
