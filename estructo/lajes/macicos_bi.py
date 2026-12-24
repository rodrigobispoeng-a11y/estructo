"""Moldura maciça em volta do furo da nervurada bidirecional, como o TQS V25 (VI.11e3n, D-2616).

Lido no FOR0003M.GRE do Piso 1 do modelo-padrão `python -m tools.obra_padrao_lajes_tqs` (L5, furo de 1,00 × 1,00 m no meio da laje,
3 × 3 cubetas a menos). As cubetas que faltam deixam concreto maciço entre o furo e a nervura inteira mais perto de cada lado:
- em cada lado do furo, uma barra no meio da tira maciça, b = da face da nervura (largura média) à borda do furo, altura inteira,
  de eixo a eixo das nervuras inteiras da outra direção;
- a nervura que o furo corta para no eixo da tira do lado dele;
- as nervuras inteiras em volta seguem como são, e as células sem cubeta da moldura não têm linha própria.

Direções como na grelha: "y" = linha x = c (a barra corre em y); "x" = linha y = c. Coordenadas em m. Módulo puro.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

TOL = 1e-3
BARRA_INVADE = 0.30      # m: até isso a barra que passa da borda de um furo oblíquo é parada antes dele
JUNTO_DO_FURO = 0.05     # m: a barra que acaba a menos disso da parada no furo é dobrada nele
B_LINHA = 0.01           # m: tira mais fina que isso não vira barra (a nervura cortada segue até a inteira)
DIRECOES = ("y", "x")


def caixa(contorno) -> tuple[float, float, float, float]:
    """(x0, x1, y0, y1) do contorno."""
    xs, ys = [float(q[0]) for q in contorno], [float(q[1]) for q in contorno]
    return min(xs), max(xs), min(ys), max(ys)


def _retangulo(contorno) -> bool:
    x0, x1, y0, y1 = caixa(contorno)
    pts = [(float(q[0]), float(q[1])) for q in contorno]
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2
    return abs(area - (x1 - x0) * (y1 - y0)) < 1e-6


@dataclass
class Moldura:
    """`limites`: direção → as duas nervuras inteiras em volta do furo; `tiras`: [(direção, eixo, de, até, b)]; `cortadas`:
    [(direção, eixo da nervura, de, até sem barra)]."""
    furo: tuple                                     # (x0, x1, y0, y1)
    limites: dict = field(default_factory=dict)
    tiras: list = field(default_factory=list)
    cortadas: list = field(default_factory=list)

    @property
    def caixa(self) -> tuple[float, float, float, float]:
        return (*self.limites["y"], *self.limites["x"])


def _limites(nervuras: dict, bw: dict, f: tuple) -> dict | None:
    """Direção → (nervura inteira antes, nervura inteira depois) do furo `f`; None se falta de um lado."""
    lim = {}
    for d, (a, b) in zip(DIRECOES, (f[:2], f[2:])):
        antes = [c for c in nervuras[d] if c + bw[d] / 2 <= a + TOL]
        depois = [c for c in nervuras[d] if c - bw[d] / 2 >= b - TOL]
        if not antes or not depois:
            return None
        lim[d] = (max(antes), min(depois))
    return lim


def moldura(contorno, nervuras: dict, bw: dict, cubetas) -> Moldura | None:
    """A moldura do furo. `nervuras`: direção → eixos das nervuras T da laje; `bw`: direção → largura média; `cubetas`: caixas
    (x0, x1, y0, y1). None fora do caso lido: furo que não é retângulo, sem nervura inteira de um lado (furo na borda da laje),
    nervura cortada só em parte na largura ou cubeta dentro da moldura."""
    if not _retangulo(contorno):
        return None
    f = caixa(contorno)
    lim = _limites(nervuras, bw, f)
    if lim is None:
        return None
    m = Moldura(f, lim)
    eixos = {}
    for d, (a, b) in zip(DIRECOES, (f[:2], f[2:])):
        c0, c1 = lim[d]
        if any(c0 + TOL < c < c1 - TOL and (c - bw[d] / 2 < a - TOL or c + bw[d] / 2 > b + TOL) for c in nervuras[d]):
            return None                             # a borda do furo cai dentro da largura da nervura
        larguras = a - (c0 + bw[d] / 2), (c1 - bw[d] / 2) - b
        eixos[d] = [round(a - w / 2 if i == 0 else b + w / 2, 6) if w > B_LINHA else None for i, w in enumerate(larguras)]
        outra = "x" if d == "y" else "y"
        m.tiras += [(d, c, *lim[outra], round(w, 6)) for c, w in zip(eixos[d], larguras) if c is not None]
    x0, x1, y0, y1 = m.caixa
    if any(q[0] < x1 - TOL and q[1] > x0 + TOL and q[2] < y1 - TOL and q[3] > y0 + TOL for q in cubetas):
        return None
    for d in DIRECOES:
        outra = "x" if d == "y" else "y"
        de, ate = (e if e is not None else c for e, c in zip(eixos[outra], lim[outra]))
        m.cortadas += [(d, c, de, ate) for c in nervuras[d] if lim[d][0] + TOL < c < lim[d][1] - TOL]
    return m


def molduras(furos, nervuras: dict, bw: dict, cubetas, macicos=()) -> tuple[list[Moldura], list]:
    """(molduras, furos sem moldura). Duas molduras que se sobrepõem, ou a que encosta numa região maciça de capitel
    (`macicos`: caixas), não são caso lido: os furos delas ficam sem."""
    achadas = [(c, moldura(c, nervuras, bw, cubetas)) for c in furos]

    def sobrepoe(p, q):
        return p[0] < q[1] - TOL and p[1] > q[0] + TOL and p[2] < q[3] - TOL and p[3] > q[2] + TOL
    boas = [m for _c, m in achadas if m is not None and not any(sobrepoe(m.caixa, q) for q in macicos)
            and not any(sobrepoe(m.caixa, o.caixa) for _k, o in achadas if o is not None and o is not m)]
    return boas, [c for c, m in achadas if not any(m is b for b in boas)]


# --- leitura na grelha resolvida, para o dimensionamento -----------------------------------------------------------
@dataclass
class FurosDaLaje:
    """O que os furos mudam no dimensionamento, com os `trechos_uni.Trecho` da malha: `tiras` (as linhas maciças em volta deles),
    `cortadas` {(direção, eixo): [trechos]} das nervuras que param neles, `extra` {(direção, eixo): (Md, V)} do que a tira
    estreita demais passa para a nervura inteira ao lado, `linhas` {direção: eixos que só existem junto do furo}, `apoios` (todos os
    trechos, para achar onde cada barra termina), `fora` (contornos fora do caso lido no TQS) e `bordas` {(direção, eixo): [trechos]}
    das faixas junto da viga que um furo interrompe (a nervura da borda está dentro delas); `finas`: [(tira estreita demais para uma
    barra, linha que recebeu os esforços dela)]; `perdidas`: trechos com esforço que nenhuma barra recebe."""
    tiras: list = field(default_factory=list)
    cortadas: dict = field(default_factory=dict)
    extra: dict = field(default_factory=dict)
    linhas: dict = field(default_factory=dict)
    apoios: list = field(default_factory=list)
    fora: list = field(default_factory=list)
    bordas: dict = field(default_factory=dict)
    finas: list = field(default_factory=list)
    perdidas: list = field(default_factory=list)


def ler(trechos: list, contornos, cubetas, b_minima: float, macicos=()) -> FurosDaLaje:
    """`trechos`: `trechos_uni.ler` da laje; `contornos`: os furos; `cubetas` e `macicos` (capitéis): caixas (x0, x1, y0, y1);
    Vale também para o furo fora do caso lido: a linha maciça das células sem cubeta (D-1941) é uma tira própria, só com a largura de
    concreto que existe ao lado do furo."""
    linhas: dict = {}
    for t in trechos:
        linhas.setdefault((t.direcao, t.coord), []).append(t)
    nervuras = {d: sorted(c for (e, c), ts in linhas.items() if e == d and any(t.nervura for t in ts)) for d in DIRECOES}
    bw = {d: max((t.b for t in trechos if t.nervura and t.direcao == d), default=0.0) for d in DIRECOES}
    saida = FurosDaLaje(fora=molduras(contornos, nervuras, bw, cubetas, macicos)[1])
    furos = [caixa(c) for c in contornos]
    # D-2640: a faixa junto da viga é a linha de fora; a que fica entre ela e a 1ª nervura (cubetas tiradas pelo furo) também é tira
    fora = {d: (min(cs), max(cs)) for d in DIRECOES if (cs := [c for e, c in linhas if e == d])}
    do_furo: set = set()                             # id dos trechos maciços que viram tira
    for t in trechos:
        ns = nervuras[t.direcao]
        if t.nervura or not ns or not fora[t.direcao][0] < t.coord < fora[t.direcao][1] or any(_dentro(t, c) for c in macicos):
            continue                                 # a faixa junto da viga e o capitel têm a regra deles
        do_furo.add(id(t))
        t0, t1 = t.coord - t.b / 2, t.coord + t.b / 2
        for contorno in contornos:
            faixa = _larguras_no_trecho(contorno, t.direcao, t.u0 + TOL, t.u1 - TOL)
            if faixa is None:
                continue
            a, b = faixa
            if b <= t.coord + TOL:
                t0 = max(t0, b)
            elif a >= t.coord - TOL:
                t1 = min(t1, a)
            else:                                    # furo dos dois lados da linha (contorno reentrante): sem tira definida
                t0 = t1 = t.coord
        if t1 - t0 > TOL:
            saida.tiras.append(replace(t, coord=round((t0 + t1) / 2, 6), b=round(t1 - t0, 6)))
        else:
            saida.perdidas.append(t)
    estreitas: set = set()
    for (d, c), ts in linhas.items():
        if c in nervuras[d] and any(a - bw[d] / 2 + TOL < c < b + bw[d] / 2 - TOL
                                    for f in furos for a, b in [f[:2] if d == "y" else f[2:]]):
            saida.cortadas[(d, c)] = _juntar_seguidos(ts)
        elif nervuras[d] and not nervuras[d][0] < c < nervuras[d][-1] and not any(id(t) in do_furo for t in ts):
            if any(vaos(q, d, c) for q in contornos):
                saida.bordas[(d, c)] = _juntar_seguidos(ts)
                continue
            b = max(t.b for t in ts)
            t0, t1 = c - b / 2, c + b / 2
            for f in furos:                      # o furo que só estreita a faixa junto da viga: a tira que sobra
                p, q = f[:2] if d == "y" else f[2:]
                t0, t1 = (max(t0, q), t1) if t0 < q <= c else (t0, min(t1, p)) if c <= p < t1 else (t0, t1)
            if t1 - t0 < b - TOL:
                estreitas.add((d, c))
                saida.tiras += [replace(t, coord=round((t0 + t1) / 2, 6), b=round(t1 - t0, 6)) for t in _juntar_seguidos(ts)]
    saida.linhas = {d: {c for (e, c), ts in linhas.items() if e == d and ((d, c) in estreitas or all(id(t) in do_furo for t in ts))}
                    for d in DIRECOES}
    finas = [t for t in saida.tiras if t.b < b_minima]
    saida.tiras = [t for t in saida.tiras if t.b >= b_minima]
    for t in finas:                                  # D-2558: não cabe barra na tira; o momento vai para a linha encostada
        meio = (t.u0 + t.u1) / 2
        lados = [q for q in saida.tiras + [n for (e, c), ts in linhas.items() for n in saida.cortadas.get((e, c), ts)
                                           if n.nervura] if q.direcao == t.direcao and q.u0 <= meio <= q.u1]
        if not lados:
            saida.perdidas.append(t)
            continue
        q = min(lados, key=lambda q: abs(q.coord - t.coord) - q.b / 2)
        if any(q is x for x in saida.tiras) or (q.direcao, q.coord) in saida.cortadas:
            q.md += t.md
            q.md_neg += t.md_neg
            q.v += t.v
            q.cortantes = [(u, v + t.v) for u, v in q.cortantes]
        else:
            m, v = saida.extra.get((q.direcao, q.coord), (0.0, 0.0))
            saida.extra[(q.direcao, q.coord)] = (m + t.md, v + t.v)
        saida.finas.append((t, q))
    saida.apoios = saida.tiras + [t for (e, c), ts in linhas.items() if c in nervuras[e] for t in saida.cortadas.get((e, c), ts)]
    return saida


def vaos(contorno, direcao: str, c: float) -> list[tuple[float, float]]:
    """Os intervalos, ao longo da `direcao`, em que a linha de coordenada `c` passa dentro do contorno."""
    k = DIRECOES.index(direcao)                      # 0: a linha é x = c; 1: y = c
    pts = [(float(q[k]), float(q[1 - k])) for q in contorno]
    cortes = sorted(u0 + (c - t0) / (t1 - t0) * (u1 - u0) for (t0, u0), (t1, u1) in zip(pts, pts[1:] + pts[:1])
                    if (t0 <= c) != (t1 <= c))
    return list(zip(cortes[::2], cortes[1::2]))


def fora_dos_furos(contornos, direcao: str, coord: float, meia: float, de: float, ate: float,
                   cobrimento: float) -> tuple[float, float, bool, bool] | None:
    """(início, fim, início no furo?, fim no furo?) da barra que corre de `de` a `ate`, parada a um cobrimento de qualquer furo na
    largura coord ± `meia`; None quando o furo fica no meio dela, ou não sobra barra."""
    no_i = no_f = False
    for q in contornos:
        for c in (coord - meia, coord, coord + meia):
            for a, b in vaos(q, direcao, c):
                a, b = a - cobrimento, b + cobrimento
                if b < de - JUNTO_DO_FURO or a > ate + JUNTO_DO_FURO:
                    continue
                if a <= de + TOL:
                    de, no_i = max(de, b), True
                elif b >= ate - TOL:
                    ate, no_f = min(ate, a), True
                elif de < a and b < ate and min(a - de, ate - b) < BARRA_INVADE:
                    de, ate, no_i, no_f = (b, ate, True, no_f) if a - de < ate - b else (de, a, no_i, True)
                else:
                    return None
    return (de, ate, no_i, no_f) if ate - de > TOL else None


def _dentro(t, c: tuple) -> bool:
    """O meio do trecho está na caixa (x0, x1, y0, y1)?"""
    u = (t.u0 + t.u1) / 2
    x, y = (t.coord, u) if t.direcao == "y" else (u, t.coord)
    return c[0] - TOL <= x <= c[1] + TOL and c[2] - TOL <= y <= c[3] + TOL


def _larguras_no_trecho(contorno, direcao: str, u0: float, u1: float) -> tuple[float, float] | None:
    """(menor, maior) coordenada transversal do contorno entre `u0` e `u1` ao longo da `direcao`; None se ele não passa ali."""
    k = DIRECOES.index(direcao)
    pts = [(float(q[k]), float(q[1 - k])) for q in contorno]
    achadas = [t for t, u in pts if u0 <= u <= u1]
    for (t0, a), (t1, b) in zip(pts, pts[1:] + pts[:1]):
        achadas += [t0 + (u - a) / (b - a) * (t1 - t0) for u in (u0, u1) if (a <= u) != (b <= u)]
    return (min(achadas), max(achadas)) if achadas else None


def _juntar_seguidos(trechos: list) -> list:
    """Os trechos encostados de uma nervura num só (a seção pode mudar num capitel): a barra é a mesma."""
    saida: list = []
    for t in sorted(trechos, key=lambda t: t.u0):
        q = saida[-1] if saida else None
        if q is None or t.u0 - q.u1 > TOL:
            saida.append(replace(t))
            continue
        cortantes = dict(q.cortantes)
        for u, v in t.cortantes:
            cortantes[u] = max(cortantes.get(u, 0.0), v)
        saida[-1] = replace(q, u1=max(q.u1, t.u1), nervura=q.nervura or t.nervura, b=min(q.b, t.b), md=max(q.md, t.md),
                            combinacao=q.combinacao if q.md >= t.md else t.combinacao, md_neg=max(q.md_neg, t.md_neg),
                            v=max(q.v, t.v), cortantes=sorted(cortantes.items()))
    return saida
