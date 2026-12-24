"""RS.2: a fôrma do reservatório no arranjo do programa de referência do escritório (pedido do Eng. Rodrigo,
23/12/2026; D-2686). Sem Qt. Um desenho só, em 1:50, com três partes:

- «FÔRMA DO FUNDO»: as paredes em planta com as mísulas, o nome e a seção de cada uma (20/250), as cotas em cadeia em cima
  e dos dois lados, as totais e as mísulas de um canto;
- «FÔRMA DA TAMPA»: a mesma planta com as aberturas, cotadas no tamanho e na posição;
- «CORTE A-A»: ao longo de x, pela primeira abertura, com o nível d'água, a folga, as espessuras e as alturas; no
  enterrado, a linha do terreno.

Coordenadas em m, com a origem no canto inferior esquerdo da planta do fundo. Reaproveita a planta de fôrmas das piscinas
(`piscina_forma_desenho`): união das paredes e marca de nível.
"""
from __future__ import annotations

import itertools
import math

from estructo.aplicacoes import piscina_forma_desenho as fm
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.sapata_desenho import N_COTA, N_SECAO, N_TITULO, TITULO_MM
from estructo.desenho import documento as dd
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.piscinas import armacao_reservatorio as ar

ESCALA = 50
N_ABERTURA, N_AGUA, N_TERRENO, N_ALEM = 234, 235, 236, 237
NIVEIS = ((N_SECAO, "Paredes e lajes"), (N_ALEM, "Além do corte"), (N_ABERTURA, "Aberturas da tampa"),
          (N_AGUA, "Nível d'água"), (N_TERRENO, "Terreno"), (N_COTA, "Cotas e títulos"), (fm.N_NIVEL, "Níveis"),
          (sd.N_CORTE, "Corte"), (N_TITULO, "Título"))
CADEIA, TOTAL, MARCA = 3.4, 6.2, 8.2        # afastamentos das cotas e da marca do corte, em t (2 mm de papel)
MINIMO = 1e-3


def _chanfrar(q: list, m: float) -> list:
    """O contorno interno da célula com as mísulas verticais: cada canto reto trocado por um chanfro de cateto m."""
    n, saida = len(q), []
    for i, p in enumerate(q):
        a, b = q[i - 1], q[(i + 1) % n]
        for v in (a, b):
            d = math.dist(p, v)
            saida.append((p[0] + (v[0] - p[0]) * m / d, p[1] + (v[1] - p[1]) * m / d))
    return saida


def _area(q) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, q[1:] + q[:1])) / 2


class _Planta:
    """O que as duas plantas e o corte leem do cálculo, com a origem no canto do reservatório."""

    def __init__(self, calc):
        self.calc, self.ent = calc, calc.entrada
        ent = self.ent
        self.g = {p.nome: ar.geometria(ent, p) for p in ent.paredes}
        self.tampa = ent.tampas[0] if ent.tampas else None
        aneis = fm._uniao_paredes(calc)
        xs, ys = [p[0] for q in aneis for p in q], [p[1] for q in aneis for p in q]
        self.x0, self.y0 = min(xs), min(ys)
        self.L, self.B = max(xs) - self.x0, max(ys) - self.y0
        externo = max(aneis, key=lambda q: abs(_area(q)))
        m = ent.misula
        self.externo = self.local(externo)
        self.celulas = [_chanfrar(self.local(q), m) if m > 0 else self.local(q) for q in aneis if q is not externo]
        self.fx = [v - self.x0 for v in fm._faces(calc, "x")]
        self.fy = [v - self.y0 for v in fm._faces(calc, "y")]
        self.aberturas = [(x - self.x0, y - self.y0, lx, ly) for x, y, lx, ly in (self.tampa.aberturas if self.tampa else ())]
        self.yc = self.aberturas[0][1] if self.aberturas else self.fy[1] + 0.35 * (self.fy[2] - self.fy[1])
        self.base = min(lj.z_fundo for lj in ent.lajes)

    def local(self, q) -> list:
        return [(round(x - self.x0, 6), round(y - self.y0, 6)) for x, y in q]


def _planta(f: sd._Folha, pl: _Planta, ox: float, titulo: str, espessura: float, com_aberturas: bool) -> None:
    t, L, B = f.t, pl.L, pl.B

    def P(x, y):
        return ox + x, y
    for q in [pl.externo, *pl.celulas]:
        f.prim(N_SECAO, "Polilinha", [P(*p) for p in q], fechada=True)
    # nomes e seções: do lado de fora no contorno; a divisória, à esquerda ou em cima dela
    for p in pl.ent.paredes:
        g = pl.g[p.nome]
        a, b = sorted(((p.p0[0] - pl.x0, p.p0[1] - pl.y0), (p.p1[0] - pl.x0, p.p1[1] - pl.y0)))
        e = p.espessura / 2
        secao = f"{round(g.t * 100)}/{round(g.H * 100)}"
        if g.paralela_a_x:
            s = 1.0 if a[1] > B / 2 or not g.contorno else -1.0
            y = a[1] + s * (e + 1.15 * t)
            v = b[0] - a[0]
            f.texto(N_COTA, p.nome, P(a[0] + 0.14 * v, y), altura_mm=TITULO_MM)
            f.texto(N_COTA, secao, P(a[0] + 0.28 * v, y))
        else:
            s = 1.0 if a[0] > L - e - MINIMO else -1.0
            x = a[0] + s * (e + 1.15 * t)
            v = b[1] - a[1]
            f.texto(N_COTA, p.nome, P(x, a[1] + 0.24 * v), altura_mm=TITULO_MM, angulo=math.pi / 2)
            f.texto(N_COTA, secao, P(x, a[1] + 0.58 * v), angulo=math.pi / 2)
    for a, b in itertools.pairwise(pl.fx):
        if b - a > MINIMO:
            f.cota(P(a, B), P(b, B), (0.0, 1.0), CADEIA * t, b - a)
    f.cota(P(0, B), P(L, B), (0.0, 1.0), TOTAL * t, L)
    for a, b in itertools.pairwise(pl.fy):
        if b - a > MINIMO:
            f.cota(P(0, a), P(0, b), (-1.0, 0.0), CADEIA * t, b - a)
            f.cota(P(L, a), P(L, b), (1.0, 0.0), CADEIA * t, b - a)
    f.cota(P(0, 0), P(0, B), (-1.0, 0.0), TOTAL * t, B)
    # as mísulas de um canto: o da direita da primeira célula, em cima
    m = pl.ent.misula
    if m > 0:
        xd, yt = pl.fx[2], pl.fy[-2]
        f.cota(P(xd - m, yt - m), P(xd, yt - m), (0.0, -1.0), 1.4 * t, m)
        f.cota(P(xd - m, yt - m), P(xd - m, yt), (-1.0, 0.0), 1.4 * t, m)
    if com_aberturas:
        for x, y, lx, ly in pl.aberturas:
            c = [(x - lx / 2, y - ly / 2), (x + lx / 2, y - ly / 2), (x + lx / 2, y + ly / 2), (x - lx / 2, y + ly / 2)]
            f.prim(N_ABERTURA, "Polilinha", [P(*p) for p in c], fechada=True)
            for i in (0, 1):
                f.prim(N_ABERTURA, "Linha", [P(*c[i]), P(*c[i + 2])])
            f.cota(P(*c[0]), P(*c[1]), (0.0, -1.0), 1.6 * t, lx)
            f.cota(P(*c[0]), P(*c[3]), (-1.0, 0.0), 1.6 * t, ly)
            # posição: da abertura à face da parede mais perto, em x, e à de baixo, em y
            xe, xd = max(v for v in pl.fx if v <= c[0][0] + MINIMO), min(v for v in pl.fx if v >= c[1][0] - MINIMO)
            if c[0][0] - xe <= xd - c[1][0]:
                p, q = (xe, c[3][1]), c[3]
            else:
                p, q = c[2], (xd, c[2][1])
            if q[0] - p[0] > MINIMO:
                f.cota(P(*p), P(*q), (0.0, 1.0), 1.6 * t, q[0] - p[0])
            yb = max(v for v in pl.fy if v <= c[0][1] + MINIMO)
            if c[1][1] - yb > MINIMO:
                f.cota(P(c[1][0], yb), P(*c[1]), (1.0, 0.0), 1.6 * t, c[1][1] - yb)
    for x, u in ((-MARCA * t, -1.0), (L + MARCA * t, 1.0)):
        sd.simbolo_corte(f, P(x, pl.yc), (u, 0.0), (0.0, 1.0), "A")
    for ap in pl.ent.apoios:
        if ap.tipo == "pilar":
            (x, y), r = ap.pontos[0], 0.5 * t
            x, y = x - pl.x0, y - pl.y0
            f.prim(N_ALEM, "Linha", [P(x - r, y), P(x + r, y)])
            f.prim(N_ALEM, "Linha", [P(x, y - r), P(x, y + r)])
    _titulo(f, ox, B + (TOTAL + 2.4) * t, titulo, f"LAJE h={round(espessura * 100)} cm")


def _titulo(f: sd._Folha, x: float, y: float, titulo: str, linha: str = "") -> None:
    t = f.t
    if linha:
        f.texto(N_COTA, linha, (x, y), alinhar="esquerda")
        y += 1.7 * t
    f.texto(N_COTA, f"(ESCALA 1:{ESCALA})", (x, y), alinhar="esquerda")
    f.texto(N_TITULO, titulo, (x, y + 2.4 * t), altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")


def _corte(f: sd._Folha, pl: _Planta, ox: float, oy: float) -> None:
    """CORTE A-A, com a face inferior do fundo em y = oy."""
    t, ent = f.t, pl.ent
    m = ent.misula
    lj = min(ent.lajes, key=lambda q: q.z_fundo)

    def P(x, z):
        return ox + x, oy + z
    cortadas = sorted(((p.p0[0] - pl.x0, p, pl.g[p.nome]) for p in ent.paredes if not pl.g[p.nome].paralela_a_x
                       and min(p.p0[1], p.p1[1]) - pl.y0 < pl.yc < max(p.p0[1], p.p1[1]) - pl.y0), key=lambda q: q[0])
    e = lj.espessura
    H, teto = cortadas[0][2].H, cortadas[0][2].teto
    zt = teto + (pl.tampa.espessura if pl.tampa else 0.0)
    na = ent.nivel_agua - pl.base
    xe, xd = cortadas[0][0] + cortadas[0][1].espessura / 2, cortadas[-1][0] - cortadas[-1][1].espessura / 2
    if pl.tampa and H - zt > MINIMO:
        topo = [(0, H), (xe, H), (xe, zt), (xd, zt), (xd, H), (pl.L, H)]
    else:
        topo = [(0, H), (pl.L, H)]
    f.prim(N_SECAO, "Polilinha", [P(0, 0), *[P(*p) for p in topo], P(pl.L, 0)], fechada=True)
    for (xa, pa, _ga), (xb, pb, _gb) in itertools.pairwise(cortadas):
        a, b = xa + pa.espessura / 2, xb - pb.espessura / 2
        if m > 0:
            f.prim(N_SECAO, "Polilinha", [P(a, teto), P(a, e + m), P(a + m, e), P(b - m, e), P(b, e + m), P(b, teto)],
                   fechada=pl.tampa is not None)
            f.prim(N_ALEM, "Linha", [P(a, e + m), P(b, e + m)])
            for x in (a + m, b - m):
                f.prim(N_ALEM, "Linha", [P(x, e), P(x, teto)])
        else:
            f.prim(N_SECAO, "Polilinha", [P(a, teto), P(a, e), P(b, e), P(b, teto)], fechada=pl.tampa is not None)
        f.prim(N_AGUA, "Linha", [P(a, na), P(b, na)])
        xm = (a + b) / 2
        for k, w in enumerate((1.5, 0.8, 0.3)):
            f.prim(N_AGUA, "Linha", [P(xm - w * t, na - (k + 1) * 0.5 * t), P(xm + w * t, na - (k + 1) * 0.5 * t)])
        f.texto(N_COTA, "N.A.", (P(xm, 0)[0] + 3.2 * t, P(0, na)[1] - 1.1 * t))
        fundo = [p for p in ent.paredes if pl.g[p.nome].paralela_a_x and p.p0[1] - pl.y0 > pl.yc
                 and min(p.p0[0], p.p1[0]) - pl.x0 < xm < max(p.p0[0], p.p1[0]) - pl.x0]
        if fundo:
            f.texto(N_COTA, min(fundo, key=lambda p: p.p0[1]).nome, P(xm, e + 0.45 * (teto - e)), altura_mm=TITULO_MM)
        if m > 0:
            f.cota(P(xm, e), P(xm, e + m), (-1.0, 0.0), 0.8 * t, m)
        for x, y, lx, ly in pl.aberturas:
            if abs(y - pl.yc) < ly / 2 and a < x < b:
                for u in (x - lx / 2, x + lx / 2):
                    f.prim(N_ABERTURA, "Linha", [P(u, teto), P(u, zt)])
    for x, p, _g in cortadas:
        esq = p.espessura / 2 + 1.15 * t
        x = x + esq if x > pl.L - p.espessura and x + esq > pl.L else x - esq
        f.texto(N_COTA, p.nome, P(x, e + 0.45 * (teto - e)), altura_mm=TITULO_MM, angulo=math.pi / 2)
    # alturas: lâmina e folga por dentro; a borda também; fundo, livre e tampa por fora; total à esquerda
    zs = sorted({round(z, 6) for z in (0.0, e, teto, zt)})
    for x, s in ((0.0, -1.0), (pl.L, 1.0)):
        for a, b in ((e, na), (na, teto), (zt, H)):
            if b - a > MINIMO:
                f.cota(P(x, a), P(x, b), (s, 0.0), CADEIA * t, b - a)
        for a, b in itertools.pairwise(zs):
            if b - a > MINIMO:
                f.cota(P(x, a), P(x, b), (s, 0.0), TOTAL * t, b - a)
    f.cota(P(0, 0), P(0, H), (-1.0, 0.0), (TOTAL + 2.8) * t, H)
    if not ent.elevada:
        z = ent.solo.cota_terreno - pl.base
        for x, s in ((0.0, -1.0), (pl.L, 1.0)):
            f.prim(N_TERRENO, "Linha", [P(x, z), P(x + s * 2.6 * t, z)])
            for k in range(4):
                u = x + s * (0.5 + 0.6 * k) * t
                f.prim(N_TERRENO, "Linha", [P(u, z), P(u - 0.5 * t, z - 0.5 * t)])
    _titulo(f, P(0, 0)[0], P(0, max(H, 0.0))[1] + 2.6 * t, "CORTE A-A")


def documento(calc) -> dd.DocumentoDesenho:
    """A fôrma do reservatório calculado (`processamento.CalculoPiscina`)."""
    f = sd._Folha(ESCALA)
    t = f.t
    pl = _Planta(calc)
    lj = min(calc.entrada.lajes, key=lambda q: q.z_fundo)
    _planta(f, pl, 0.0, f"FÔRMA DO FUNDO DO RESERVATÓRIO {calc.nome}", lj.espessura, False)
    largura = max(pl.L, 26 * t) + (2 * MARCA + 12.0) * t
    if pl.tampa is not None:
        _planta(f, pl, largura, f"FÔRMA DA TAMPA DO RESERVATÓRIO {calc.nome}", pl.tampa.espessura, True)
        ox = largura
    else:
        ox = 0.0
    H = max(g.H for g in pl.g.values())
    _corte(f, pl, ox, -(H + 11.0 * t))
    doc = dd.DocumentoDesenho(tipo="forma_piscina", nome=f"{calc.nome} - Fôrma", escala=ESCALA,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=list(f.objetos))
    doc.pasta = "contencoes"
    doc.aplicacao = {"tipo": "piscina", "piscina": calc.nome, "forma": True, "escala": ESCALA,
                     "objetos": [o.id for o in doc.objetos]}
    return doc


