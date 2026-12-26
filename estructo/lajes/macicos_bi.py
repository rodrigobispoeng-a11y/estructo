"""Moldura maciça em volta do furo da nervurada bidirecional, como o TQS V25 (VI.11e3n, D-2616).

Lido no FOR0003M.GRE do Piso 1 do modelo-padrão `python -m tools.obra_padrao_lajes_tqs` (L5, furo de 1,00 × 1,00 m no meio da laje,
3 × 3 cubetas a menos). As cubetas que faltam deixam concreto maciço entre o furo e a nervura inteira mais perto de cada lado:
- em cada lado do furo, uma barra no meio da tira maciça, b = da face da nervura (largura média) à borda do furo, altura inteira,
  de eixo a eixo das nervuras inteiras da outra direção;
- a nervura que o furo corta para no eixo da tira do lado dele;
- as nervuras inteiras em volta seguem como são, e as células sem cubeta da moldura não têm linha própria.

Furo junto da viga (D-2733), lido no FOR0003M.GRE do Piso 1 do modelo-padrão com `--furo-borda` (L1 a L6). Do lado sem nervura inteira
entre o furo e a viga:
- furo encostado: a moldura não tem tira desse lado, as tiras dos lados vizinhos vão até a viga e a faixa maciça junto dela para no
  eixo delas;
- furo afastado: a faixa junto da viga se divide na borda do furo. A parte da viga corre inteira; a outra para no eixo das tiras;
- furo encostado nas duas vigas do canto, com o recorte do pilar (D-3372): a faixa também se divide no vértice do recorte, de ponta a ponta
  da laje, e as duas partes param no eixo das tiras. A de fora pode chegar de topo no pilar da outra ponta e se apoiar direto nele.
Onde falta cubeta também ao lado da moldura, a tira segue até a nervura que tem cubeta do outro lado.

Coluna sem cubeta com um ou mais furos (D-3013), lida no FOR0014M.GRE da OBRA-7 (TQS V26): a largura entre as faces das duas nervuras se
divide em tiras nas bordas dos furos (0,47 = 0,058 + 0,100 + 0,312, furos de 10 cm), cada uma lançada uma vez ao longo da coluna toda; a que
passa pelo furo para nas tiras dele, e a linha do centro da célula não existe.

Direções como na grelha: "y" = linha x = c (a barra corre em y); "x" = linha y = c. Coordenadas em m. Módulo puro.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

TOL = 1e-3
BARRA_INVADE = 0.30      # m: até isso a barra que passa da borda de um furo oblíquo é parada antes dele
JUNTO_DO_FURO = 0.05     # m: a barra que acaba a menos disso da parada no furo é dobrada nele
NA_FACE = 5e-3           # m: o furo a menos disso da face da viga está encostado nela
B_LINHA = 0.01           # m: tira mais fina que isso não vira barra (a nervura cortada segue até a inteira)
DIRECOES = ("y", "x")


def caixa(contorno) -> tuple[float, float, float, float]:
    """(x0, x1, y0, y1) do contorno."""
    xs, ys = [float(q[0]) for q in contorno], [float(q[1]) for q in contorno]
    return min(xs), max(xs), min(ys), max(ys)


def _area(contorno) -> float:
    pts = [(float(q[0]), float(q[1])) for q in contorno]
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2


def _retangulo(contorno, na_viga: dict) -> tuple[bool, tuple[float, float] | None]:
    """O contorno é um retângulo, ou só perde o canto que fica entre duas vigas (o pilar delas, D-2733)? Devolve se é e o vértice de dentro
    do recorte (None no retângulo)."""
    x0, x1, y0, y1 = caixa(contorno)
    falta = (x1 - x0) * (y1 - y0) - _area(contorno)
    if falta < 1e-6:
        return True, None
    dentro = [(float(q[0]), float(q[1])) for q in contorno if x0 + TOL < q[0] < x1 - TOL and y0 + TOL < q[1] < y1 - TOL]
    if len(contorno) != 6 or len(dentro) != 1:
        return False, None
    (x, y), cantos = dentro[0], {(round(float(q[0]), 6), round(float(q[1]), 6)) for q in contorno}
    for i, cx in enumerate((x0, x1)):
        for k, cy in enumerate((y0, y1)):
            if (round(cx, 6), round(cy, 6)) not in cantos:
                return na_viga["y"][i] and na_viga["x"][k] and abs(abs(cx - x) * abs(cy - y) - falta) < 1e-6, (x, y)
    return False, None


@dataclass
class Moldura:
    """`limites`: direção → as duas nervuras inteiras em volta do furo (±inf do lado da viga); `tiras`: [(direção, eixo, de, até,
    b)]; `cortadas`: [(direção, eixo da nervura, de, até sem barra)]; `bordas` (D-2733): [(direção, 0 ou 1 o lado, largura da parte
    da viga, de, até sem barra)] das faixas junto da viga que o furo corta; `recortes` (D-3372): [(direção, lado, distância da face da viga)] do vértice de
    dentro do furo de canto que contorna o pilar, em que a faixa se divide; `paradas`: direção → (de, até) sem barra na largura do
    furo; `colunas` (D-3013): [(direção, de face a face, de, até)] das colunas sem cubeta que as tiras já cobrem."""
    furo: tuple                                     # (x0, x1, y0, y1)
    limites: dict = field(default_factory=dict)
    tiras: list = field(default_factory=list)
    cortadas: list = field(default_factory=list)
    bordas: list = field(default_factory=list)
    recortes: list = field(default_factory=list)
    paradas: dict = field(default_factory=dict)
    colunas: list = field(default_factory=list)

    @property
    def caixa(self) -> tuple[float, float, float, float]:
        return (*self.limites["y"], *self.limites["x"])


def _limites(nervuras: dict, bw: dict, f: tuple, faces: dict) -> dict | None:
    """Direção → (nervura inteira antes, nervura inteira depois) do furo `f`; ±inf do lado em que ele fica junto da viga; None se
    falta a nervura num lado sem viga."""
    lim = {}
    for d, (a, b) in zip(DIRECOES, (f[:2], f[2:])):
        antes = [c for c in nervuras[d] if c + bw[d] / 2 <= a + TOL]
        depois = [c for c in nervuras[d] if c - bw[d] / 2 >= b - TOL]
        face = faces.get(d, (None, None))
        if (not antes and face[0] is None) or (not depois and face[1] is None) or not (antes or depois):
            return None
        lim[d] = (max(antes, default=-math.inf), min(depois, default=math.inf))
    return lim


def moldura(contorno, nervuras: dict, bw: dict, cubetas, faces: dict | None = None, macicos=()) -> Moldura | None:
    """A moldura do furo. `nervuras`: direção → eixos das nervuras T da laje; `bw`: direção → largura média; `cubetas`: caixas
    (x0, x1, y0, y1); `faces` (D-2733): direção → coordenadas das faces das duas vigas paralelas a ela, None no lado sem viga. None
    fora do caso lido: furo que não é retângulo, sem nervura inteira nem viga de um lado, de viga a viga, nervura cortada só em parte na
    largura ou cubeta dentro da moldura."""
    f = caixa(contorno)
    lim = _limites(nervuras, bw, f, faces or {})
    if lim is None:
        return None
    boa, recorte = _retangulo(contorno, {d: tuple(math.isinf(v) for v in lim[d]) for d in DIRECOES})
    if not boa:
        return None
    m = Moldura(f, lim)
    x0, x1, y0, y1 = m.caixa
    if _com_cubeta(cubetas, x0, x1, y0, y1):
        return None
    eixos, larguras, folga = {}, {}, {}
    for d, (a, b) in zip(DIRECOES, (f[:2], f[2:])):
        c0, c1 = lim[d]
        if any(c0 + TOL < c < c1 - TOL and (c - bw[d] / 2 < a - TOL or c + bw[d] / 2 > b + TOL) for c in nervuras[d]):
            return None                             # a borda do furo cai dentro da largura da nervura
        folga[d] = [None if not math.isinf(c0) else a - faces[d][0], None if not math.isinf(c1) else faces[d][1] - b]
        if any(g is not None and g < -NA_FACE for g in folga[d]):
            return None                             # o furo entra na viga
        larguras[d] = [0.0 if math.isinf(c0) else a - (c0 + bw[d] / 2), 0.0 if math.isinf(c1) else (c1 - bw[d] / 2) - b]
        eixos[d] = [round(a - w / 2 if i == 0 else b + w / 2, 6) if w > B_LINHA else None for i, w in enumerate(larguras[d])]
    for d in DIRECOES:
        outra = "x" if d == "y" else "y"
        de, ate = (e if e is not None else c for e, c in zip(eixos[outra], lim[outra]))
        m.paradas[d] = (de, ate)
        m.cortadas += [(d, c, de, ate) for c in nervuras[d] if lim[d][0] + TOL < c < lim[d][1] - TOL]
        for i, g in enumerate(folga[d]):
            if g is None:
                continue
            m.bordas.append((d, i, max(g, 0.0), de, ate))
            if recorte is not None:
                m.recortes.append((d, i, abs(recorte[DIRECOES.index(d)] - faces[d][i])))
        for i, (c, w) in enumerate(zip(eixos[d], larguras[d])):
            if c is None:
                continue
            faixa = (c - w / 2, c + w / 2)          # segue pelas células sem cubeta ao lado da moldura
            m.tiras.append((d, c, _ate_a_cubeta(nervuras[outra], cubetas, d, faixa, lim[outra][0], -1, macicos),
                            _ate_a_cubeta(nervuras[outra], cubetas, d, faixa, lim[outra][1], 1, macicos), round(w, 6)))
    return m


def _com_cubeta(cubetas, x0: float, x1: float, y0: float, y1: float) -> bool:
    return any(q[0] < x1 - TOL and q[1] > x0 + TOL and q[2] < y1 - TOL and q[3] > y0 + TOL for q in cubetas)


def _ate_a_cubeta(nervuras: list, cubetas, d: str, faixa: tuple, c: float, lado: int, macicos=()) -> float:
    """O fim da tira da direção `d` que chega à nervura `c`: ela, ou a seguinte se entre as duas não há cubeta ao lado da tira.
    A célula em volta do capitel (até um intereixo dele) já tem as linhas da malha do capitel (D-1082), e a tira para antes dela."""
    while cubetas and not math.isinf(c):
        seguintes = [n for n in nervuras if (n - c) * lado > TOL]
        if not seguintes:
            return c                                # a célula que sobra é da faixa junto da viga
        n = min(seguintes) if lado > 0 else max(seguintes)
        vao = sorted((c, n))
        cel = (*vao, *faixa) if d == "x" else (*faixa, *vao)
        e = vao[1] - vao[0]
        em_volta = [(q[0] - e, q[1] + e, q[2] - e, q[3] + e) for q in macicos]
        if _com_cubeta(cubetas, *cel) or _com_cubeta(em_volta, *cel):
            return c
        c = n
    return c


def molduras(furos, nervuras: dict, bw: dict, cubetas, macicos=(), faces: dict | None = None) -> tuple[list[Moldura], list]:
    """(molduras, furos sem moldura). Duas molduras que se sobrepõem, ou a que encosta numa região maciça de capitel
    (`macicos`: caixas), não são caso lido: os furos delas ficam sem."""
    achadas = [(c, moldura(c, nervuras, bw, cubetas, faces, macicos)) for c in furos]

    def sobrepoe(p, q):
        return p[0] < q[1] - TOL and p[1] > q[0] + TOL and p[2] < q[3] - TOL and p[3] > q[2] + TOL
    boas = [m for _c, m in achadas if m is not None and not any(sobrepoe(m.caixa, q) for q in macicos)
            and not any(sobrepoe(m.caixa, o.caixa) for _k, o in achadas if o is not None and o is not m)]
    _tiras_das_colunas(boas, bw)
    return boas, [c for c, m in achadas if not any(m is b for b in boas)]


def _tiras_das_colunas(boas: list[Moldura], bw: dict) -> None:
    """D-3013: troca as tiras que passam da moldura pelas da coluna sem cubeta inteira. Com as de cada furo à parte, dois furos na mesma coluna
    lançavam as mesmas tiras duas vezes, e o concreto na largura do furo, além dele, ficava sem barra ou com a linha do centro da célula por
    cima das tiras. Do lado da viga (sem nervura) fica a regra da D-2733: não há caso lido."""
    for d in DIRECOES:
        k, outra = 2 * DIRECOES.index(d), "x" if d == "y" else "y"
        grupos: list[tuple] = []                     # [(limites da coluna, de, até, molduras)]
        for m in boas:
            ts = [t for t in m.tiras if t[0] == d]
            if not ts or any(map(math.isinf, m.limites[d])):
                continue
            de, ate, juntas = min(t[2] for t in ts), max(t[3] for t in ts), [m]
            for g in [g for g in grupos if all(abs(p - q) <= TOL for p, q in zip(g[0], m.limites[d])) and g[1] < ate - TOL and g[2] > de + TOL]:
                grupos.remove(g)
                de, ate, juntas = min(de, g[1]), max(ate, g[2]), g[3] + juntas
            grupos.append((m.limites[d], de, ate, juntas))
        for lim, de, ate, juntas in grupos:
            if all(de >= m.limites[outra][0] - TOL and ate <= m.limites[outra][1] + TOL for m in juntas):
                continue                             # a tira fica na moldura
            faces = lim[0] + bw[d] / 2, lim[1] - bw[d] / 2
            cortes = sorted({round(min(max(v, faces[0]), faces[1]), 6) for m in juntas for v in m.furo[k:k + 2]} | {round(v, 6) for v in faces})
            tiras = []
            for a, b in zip(cortes, cortes[1:]):
                if b - a <= B_LINHA:
                    continue
                u = de
                for p, q in sorted(m.paradas[d] for m in juntas if m.furo[k] < (a + b) / 2 < m.furo[k + 1]):
                    if p - u > TOL:
                        tiras.append((d, round((a + b) / 2, 6), u, p, round(b - a, 6)))
                    u = max(u, q)
                if ate - u > TOL:
                    tiras.append((d, round((a + b) / 2, 6), u, ate, round(b - a, 6)))
            for m in juntas:
                m.tiras = [t for t in m.tiras if t[0] != d]
            juntas[0].tiras += tiras
            juntas[0].colunas.append((d, *faces, de, ate))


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


def ler(trechos: list, contornos, cubetas, b_minima: float, macicos=(), faces: dict | None = None) -> FurosDaLaje:
    """`trechos`: `trechos_uni.ler` da laje; `contornos`: os furos; `cubetas` e `macicos` (capitéis): caixas (x0, x1, y0, y1);
    `faces`: as das vigas, como na `moldura`.
    Vale também para o furo fora do caso lido: a linha maciça das células sem cubeta (D-1941) é uma tira própria, só com a largura de
    concreto que existe ao lado do furo."""
    linhas: dict = {}
    for t in trechos:
        linhas.setdefault((t.direcao, t.coord), []).append(t)
    nervuras = {d: sorted(c for (e, c), ts in linhas.items() if e == d and any(t.nervura for t in ts)) for d in DIRECOES}
    bw = {d: max((t.b for t in trechos if t.nervura and t.direcao == d), default=0.0) for d in DIRECOES}
    eixos = _com_as_divididas(nervuras, bw, cubetas)      # também na direção em que os furos dividem todas as nervuras
    saida = FurosDaLaje(fora=molduras(contornos, eixos, bw, cubetas, macicos, faces)[1])
    furos = [caixa(c) for c in contornos]
    # D-2640: a faixa junto da viga é a linha de fora; a que fica entre ela e a 1ª nervura (cubetas tiradas pelo furo) também é tira
    fora = {d: (min(cs), max(cs)) for d in DIRECOES if (cs := [c for e, c in linhas if e == d])}
    do_furo: set = set()                             # id dos trechos maciços que viram tira
    for t in trechos:
        if t.nervura or not eixos[t.direcao] or not fora[t.direcao][0] < t.coord < fora[t.direcao][1] or any(_dentro(t, c) for c in macicos):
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
        elif eixos[d] and not eixos[d][0] < c < eixos[d][-1] and not any(id(t) in do_furo for t in ts):
            b = max(t.b for t in ts)
            dividida = _dividida(d, c, b, [q for q in trechos if id(q) in do_furo], cubetas)
            if any(vaos(q, d, c) for q in contornos) and not dividida:
                saida.bordas[(d, c)] = _juntar_seguidos(ts)
                continue
            t0, t1 = c - b / 2, c + b / 2
            for f in furos:                      # o furo que só estreita a faixa junto da viga: a tira que sobra
                p, q = f[:2] if d == "y" else f[2:]
                t0, t1 = (max(t0, q), t1) if t0 < q <= c else (t0, min(t1, p)) if c <= p < t1 else (t0, t1)
            if t1 - t0 < b - TOL or dividida and c not in nervuras[d]:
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


def _com_as_divididas(nervuras: dict, bw: dict, cubetas) -> dict:
    """D-2934: direção → eixos das nervuras T e das que a borda de um furo dividiu em duas tiras maciças (o vão estreito entre duas
    fileiras vizinhas de cubetas, sem a T na malha). Sem T nenhuma na direção, a largura é a do vão mais estreito."""
    saida = {}
    for d in DIRECOES:
        k = 2 * DIRECOES.index(d)
        fileiras = sorted({(round(q[k], 4), round(q[k + 1], 4)) for q in cubetas})
        vaos_ = [(a[1], b[0]) for a, b in zip(fileiras, fileiras[1:]) if b[0] - a[1] > TOL]
        largura = bw[d] or min((b - a for a, b in vaos_), default=0.0)
        meios = [(a + b) / 2 for a, b in vaos_ if b - a < 2 * largura]
        saida[d] = sorted([*nervuras[d], *(m for m in meios if all(abs(m - c) > largura / 2 for c in nervuras[d]))])
    return saida


def _dividida(d: str, c: float, b: float, do_furo: list, cubetas) -> bool:
    """D-2733: a linha `c`, de largura `b`, é a parte da faixa junto da viga que passa atrás do furo afastado? A outra parte, cortada,
    está encostada nela e acaba na primeira fileira de cubetas (a linha das cubetas que faltam passa dela)."""
    k = 2 * DIRECOES.index(d)
    ini, fim = min((q[k] for q in cubetas), default=0.0), max((q[k + 1] for q in cubetas), default=0.0)
    return any(q.direcao == d and abs(abs(q.coord - c) - (q.b + b) / 2) < 2 * TOL
               and (q.coord + q.b / 2 < ini + 0.05 if q.coord > c else q.coord - q.b / 2 > fim - 0.05) for q in do_furo)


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
