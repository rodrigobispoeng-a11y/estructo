"""Digitaliza as Figuras 20 a 25 da NBR 6123:2023 (fator dinâmico ξ e coeficiente C2; D-2760). Ver o README.

Uso: python digitalizar.py <pasta das imagens> <saida.json> [pasta das conferências]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.interpolate import LSQUnivariateSpline, PchipInterpolator

H = (25, 50, 100, 200)
X0, X1 = 0.01, 0.15
ESCURO = 110
# imagem do pdfimages (páginas 78 a 83 do PDF): (categoria, ζ %, valor da 1ª linha de grade, passo, ξ em Vp/(fL) = 0,15
# lido a olho, só para dar a partida: por altura, as três larguras: cheia, tracejada, pontilhada)
FIGURAS = {
    "im-002": ("I", 1, 3.5, 0.5, (3.24, 3.16, 3.03, 2.97, 2.90, 2.71, 2.585, 2.515, 2.29, 2.125, 2.08, 1.855)),
    "im-006": ("I", 2, 2.5, 0.5, (2.33, 2.28, 2.19, 2.145, 2.095, 1.965, 1.875, 1.825, 1.68, 1.565, 1.53, 1.37)),
    "im-010": ("II", 1, 5.0, 0.5, (4.63, 4.49, 4.28, 4.22, 4.10, 3.79, 3.66, 3.54, 3.20, 3.03, 2.96, 2.60)),
    "im-012": ("II", 2, 4.0, 0.5, (3.34, 3.24, 3.09, 3.05, 2.97, 2.76, 2.67, 2.59, 2.36, 2.24, 2.18, 1.95)),
    "im-015": ("III", 1, 7.0, 0.5, (6.22, 6.00, 5.68, 5.64, 5.46, 5.01, 4.89, 4.72, 4.22, 4.06, 3.96, 3.46)),
    "im-017": ("III", 2, 5.0, 0.5, (4.50, 4.35, 4.13, 4.10, 3.97, 3.67, 3.59, 3.47, 3.13, 3.02, 2.94, 2.61)),
    "im-020": ("IV", 1, 9.5, 0.5, (8.84, 8.43, 7.93, 7.96, 7.66, 6.94, 6.89, 6.62, 5.86, 5.76, 5.60, 4.86)),
    "im-022": ("IV", 2, 7.0, 0.5, (6.39, 6.13, 5.79, 5.81, 5.61, 5.13, 5.08, 4.89, 4.40, 4.37, 4.20, 3.72)),
    "im-025": ("V", 1, 14.0, 1.0, (12.77, 11.98, 11.05, 11.44, 10.83, 9.63, 9.93, 9.42, 8.23, 8.44, 8.13, 7.00)),
    "im-027": ("V", 2, 10.0, 1.0, (9.34, 8.82, 8.22, 8.46, 8.06, 7.26, 7.44, 7.12, 6.33, 6.43, 6.23, 5.70)),
}
# ξ em Vp/(fL) = 0,01 lido a olho nas figuras ampliadas: por altura, tracejada e pontilhada
ESQUERDA = {
    "im-002": ((1.05, 0.965), (0.96, 0.885), (0.86, 0.80), (0.765, 0.72)),
    "im-006": ((0.96, 0.91), (0.90, 0.84), (0.81, 0.76), (0.73, 0.68)),
    "im-010": ((1.52, 1.45), (1.42, 1.33), (1.28, 1.21), (1.16, 1.10)),
    "im-012": ((1.42, 1.35), (1.33, 1.25), (1.22, 1.15), (1.11, 1.05)),
    "im-015": ((2.09, 2.00), (1.97, 1.86), (1.81, 1.71), (1.65, 1.58)),
    "im-017": ((1.96, 1.87), (1.87, 1.76), (1.72, 1.63), (1.57, 1.49)),
    "im-020": ((3.05, 2.93), (2.93, 2.79), (2.70, 2.59), (2.50, 2.40)),
    "im-022": ((2.91, 2.80), (2.78, 2.65), (2.58, 2.46), (2.39, 2.28)),
    "im-025": ((4.90, 4.75), (4.74, 4.56), (4.42, 4.27), (4.18, 4.01)),
    "im-027": ((4.67, 4.53), (4.50, 4.33), (4.22, 4.08), (3.98, 4.04)),
}
# curvas pontilhadas que correm sob uma cheia ou uma tracejada: pontos do meio lidos a olho, {(imagem, curva): (x, ξ)...}
MEIO = {
    ("im-022", 5): ((0.02, 2.70), (0.04, 3.01), (0.06, 3.42)),
    ("im-025", 2): ((0.03, 5.28), (0.045, 6.05), (0.06, 6.90), (0.08, 7.95)),
    ("im-027", 2): ((0.02, 4.58), (0.03, 4.76), (0.05, 5.35), (0.08, 6.30)),
    ("im-027", 5): ((0.02, 4.33), (0.03, 4.41), (0.04, 4.61), (0.06, 5.05)),
}
C2 = ("im-030", 2.0, 0.25, (1.86, 1.67, 1.46, 1.285))       # Figura 25: h = 200, 100, 50, 25 m
NOS_X = np.round(np.linspace(X0, X1, 57), 6)                # abscissas da tabela, a cada 0,0025


def _grupos(v):
    saida = []
    for x in v:
        if saida and x - saida[-1][-1] <= 2:
            saida[-1].append(x)
        else:
            saida.append([x])
    return [sum(s) / len(s) for s in saida]


def _regua(pos):
    """As posições da maior sequência igualmente espaçada (as linhas de grade), sem as molduras."""
    pos = np.asarray(pos)
    passo = np.median(np.diff(pos))
    bons = [k for k in range(len(pos)) if any(abs(abs(pos[k] - q) - passo) <= 2.0 for q in pos)]
    return pos[bons], passo


def calibrar(g, topo, passo_y):
    """(a, b, c, d): x = a + b·coluna e y = c + d·linha, por mínimos quadrados nas linhas de grade."""
    claro = (g > 190) & (g < 242)
    colunas, dx = _regua(_grupos([c for c in range(g.shape[1]) if claro[:, c].sum() > 0.45 * g.shape[0]]))
    linhas, dy = _regua(_grupos([r for r in range(g.shape[0]) if claro[r].sum() > 0.45 * g.shape[1]]))
    kx = np.round((colunas - colunas[-1]) / dx)
    ky = np.round((linhas - linhas[0]) / dy)
    b, a = np.polyfit(colunas, X1 + 0.01 * kx, 1)
    d, c = np.polyfit(linhas, topo - passo_y * ky, 1)
    residuo = max(np.abs(a + b * colunas - X1 - 0.01 * kx).max() / b, np.abs(c + d * linhas - topo + passo_y * ky).max() / -d)
    return a, b, c, d, float(residuo)


def corridas(coluna):
    r = np.flatnonzero(coluna < ESCURO)
    return [] if not r.size else [(s[0], s[-1]) for s in np.split(r, np.flatnonzero(np.diff(r) > 1) + 1)]


def seguir(g, col0, col1, linha0):
    """Segue uma curva da direita para a esquerda: a cada coluna, a corrida escura mais perto da previsão (reta ajustada
    aos últimos pontos, com a curvatura dos 160 anteriores); fora de 2,2 pixels, falha de tracejado ou pontilhado."""
    xs, ys = [], []
    for c in range(col1, col0 - 1, -1):
        if len(xs) < 12:
            prev, folga = (linha0 if not xs else ys[-1]), 6.0 if not xs else 2.5
        else:
            j = [k for k in range(len(xs)) if xs[k] - c <= 170]
            grau = 2 if xs[j[0]] - xs[j[-1]] > 90 else 1
            u = (np.array([xs[k] for k in j]) - c) / 100.0
            prev = float(np.polyval(np.polyfit(u, [ys[k] for k in j], grau, w=np.exp(-u / 0.8)), 0.0))
            folga = 2.2
        melhor = None
        for lo, hi in corridas(g[:, c]):
            meio = 0.5 * (lo + hi)
            if hi - lo > 5:                                       # duas curvas encostadas: a borda mais perto
                meio = min(max(prev, lo + 1.5), hi - 1.5)
            if abs(meio - prev) <= folga and (melhor is None or abs(meio - prev) < abs(melhor - prev)):
                melhor = meio
        if melhor is not None:
            xs.append(c)
            ys.append(melhor)
    return np.array(xs[::-1], float), np.array(ys[::-1], float)


def _spline(x, y, nos, px):
    """Spline cúbica de mínimos quadrados nos pontos, sem os que se afastam mais de 2 pixels (duas voltas)."""
    for _ in range(3):
        t = [k for k in nos if (x < k).sum() > 8 and (x > k).sum() > 8]
        s = LSQUnivariateSpline(x, y, t, k=3)
        fora = np.abs(s(x) - y) > 2.0 * px
        if not fora.any():
            break
        x, y = x[~fora], y[~fora]
    return s, x, y


def _pontos_por_traco(g, eixo, cheias):
    """Depois de apagar as curvas cheias (e 1 pixel em volta), os pontos dos traços (peças com 8 pixels ou mais de
    comprimento) e dos pontilhados (até 5 pixels): dois pares (x, y). As curvas do mesmo traço não se cruzam."""
    a, b, c, d = eixo
    col0, col1 = int(round((X0 - a) / b)) + 2, int(round((X1 - a) / b)) - 1
    m = g < ESCURO
    m[:, :col0] = m[:, col1:] = False
    for col in range(col0, col1):
        for s in cheias:
            r = (float(s(a + b * col)) - c) / d
            m[int(round(r)) - 3:int(round(r)) + 4, col] = False
    topo = min((float(s(a + b * k)) - c) / d for s in cheias for k in (col0, col1))
    m[:max(int(topo) - 3, 0)] = False
    pecas, n = ndimage.label(m, np.ones((3, 3)))
    tracos, pontos = [], []
    for k, fatia in enumerate(ndimage.find_objects(pecas), 1):
        dono = pecas[fatia] == k
        alt, larg = dono.shape
        if alt > 14 or larg > 40:
            continue                                                 # a tabela da legenda e as linhas de chamada
        if larg >= 8:
            for j in range(1, larg - 1):
                r = np.flatnonzero(dono[:, j])
                if r[-1] - r[0] <= 5:
                    tracos.append((a + b * (fatia[1].start + j), c + d * (fatia[0].start + 0.5 * (r[0] + r[-1]))))
        elif larg <= 5 and alt <= 6 and dono.sum() >= 4:
            rr, cc = np.nonzero(dono)
            pontos.append((a + b * (fatia[1].start + cc.mean()), c + d * (fatia[0].start + rr.mean())))
    return np.array(tracos), np.array(pontos)


def _pela_razao(cheia, pts, y0, y1, nos, px, meio=()):
    """A curva de largura finita como fração da de largura zero da mesma altura (a fração varia devagar com Vp/(fL)).
    Procura a fração (as pontas lidas a olho, com folga, e três valores no meio) que mais pontos do mesmo traço explica
    e ajusta a spline neles. Onde a ponta fica escondida sob outra curva, vale a leitura a olho."""
    x, y = pts[:, 0], pts[:, 1]
    base = cheia(x)
    kx = np.array([X0, 0.025, 0.05, 0.09, X1])
    r0, r1 = y0 / float(cheia(X0)), y1 / float(cheia(X1))
    if meio:
        kx = np.array([X0, *(q for q, _ in meio), X1])
        v = np.array([[r0, *(u / float(cheia(q)) for q, u in meio), r1]])
    else:
        v = np.array([[r0 + d0, a, b, c, r1] for d0 in (-0.012, 0.0, 0.012)
                      for a in np.arange(r0 - 0.16, r0 + 0.08, 0.015) for b in np.arange(a - 0.07, a + 0.14, 0.015)
                      for c in np.arange(max(b - 0.03, r1 - 0.2), r1 + 0.01, 0.015)])
    curvas = PchipInterpolator(kx, v, axis=1)(x) * base
    notas = np.maximum(0.0, 1.0 - ((curvas - y) / (4.0 * px)) ** 2).sum(axis=1)
    prev = curvas[int(np.argmax(notas))]
    melhor = PchipInterpolator(kx, v[int(np.argmax(notas))])
    for folga in (4.0, 3.0, 2.0):
        dentro = np.abs(prev - y) <= folga * px
        xs, ys, w = x[dentro], y[dentro], np.ones(int(dentro.sum()))
        # trecho sem ponto lido (sob uma curva cheia ou um traço): a curva procurada, com peso baixo, segura a spline
        vazio = np.arange(X0, X1 + 1e-9, 0.001)
        vazio = vazio[np.array([q == vazio[0] or np.abs(xs - q).min() > 0.003 for q in vazio])]
        xt = np.concatenate([xs, vazio])
        yt = np.concatenate([ys, melhor(vazio) * cheia(vazio)])
        wt = np.concatenate([w, np.full(len(vazio), 0.3)])
        o = np.argsort(xt, kind="stable")
        s = LSQUnivariateSpline(xt[o], yt[o], nos, w=wt[o], k=3, bbox=[X0 - 1e-6, X1 + 1e-6])
        prev = s(x)
    return s, xs, ys


def digitalizar(g, topo, passo_y, partidas, esquerda, meio=None):
    a, b, c, d, residuo = calibrar(g, topo, passo_y)
    col0, col1 = int(round((X0 - a) / b)) + 2, int(round((X1 - a) / b)) - 2
    px, nos = abs(d), (0.02, 0.035, 0.055, 0.08, 0.11)
    curvas = [None] * len(partidas)

    def guardar(k, s, x, y):
        curvas[k] = (s, len(x), float(np.abs(s(x) - y).max() / px), float(x[0]), float(x[-1]))
    cheias = {}
    for k in range(0, len(partidas), 3):
        xs, ys = seguir(g, col0, col1, (partidas[k] - c) / d)
        s, x, y = _spline(a + b * xs, c + d * ys, nos, px)
        cheias[k] = s
        guardar(k, s, x, y)
    classes = list(_pontos_por_traco(g, (a, b, c, d), list(cheias.values())))
    # de baixo para cima: os pontos de uma curva achada saem da conta das outras do mesmo traço
    for k in reversed(range(len(partidas))):
        if k % 3:
            pts = _ordenados(classes[k % 3 - 1])
            achada = _pela_razao(cheias[k - k % 3], pts, esquerda[k // 3][k % 3 - 1], partidas[k], nos, px,
                                 (meio or {}).get(k, ()))
            guardar(k, *achada)
            classes[k % 3 - 1] = pts[np.abs(achada[0](pts[:, 0]) - pts[:, 1]) > 2.0 * px]
    return (a, b, c, d), residuo, curvas


def _ordenados(p):
    return p[np.argsort(p[:, 0], kind="stable")] + np.column_stack([np.arange(len(p)) * 1e-12, np.zeros(len(p))])


def digitalizar_c2(g, topo, passo_y, partidas):
    """Figura 25: as quatro curvas saem juntas à esquerda; cada uma é seguida da direita até encontrar a de cima."""
    a, b, c, d, residuo = calibrar(g, topo, passo_y)
    col0, col1 = int(round((X0 - a) / b)) + 2, int(round((X1 - a) / b)) - 2
    curvas = []
    for y1 in partidas:
        xs, ys = seguir(g, col0, col1, (y1 - c) / d)
        s, x, y = _spline(a + b * xs, c + d * ys, (0.02, 0.035, 0.055, 0.08, 0.11), abs(d))
        curvas.append((s, len(x), float(np.abs(s(x) - y).max() / abs(d)), float(x[0]), float(x[-1])))
    return (a, b, c, d), residuo, curvas


def main(argv) -> int:
    pasta, destino = Path(argv[0]), Path(argv[1])
    conferir = Path(argv[2]) if len(argv) > 2 else None
    dados = {"x": NOS_X.tolist(), "xi": {}, "c2": {}}
    figuras = [(n, f"{cat} ζ {z} %", topo, p, ini) for n, (cat, z, topo, p, ini) in FIGURAS.items()]
    for nome, rotulo, topo, p, ini in figuras + [(C2[0], "C2", *C2[1:])]:
        g = np.asarray(Image.open(pasta / f"{nome}.png").convert("L")).astype(int)
        eixo, residuo, curvas = (digitalizar_c2(g, topo, p, ini) if nome == C2[0] else
                                  digitalizar(g, topo, p, ini, ESQUERDA[nome],
                                              {k: v for (im, k), v in MEIO.items() if im == nome}))
        print(rotulo, f"grade {residuo:.2f} px;", " ".join(f"{q[1]}/{q[2]:.1f}/{q[3]:.3f}-{q[4]:.3f}" for q in curvas))
        tabela = [np.round(s(NOS_X), 4).tolist() for s, *_ in curvas]
        if nome == C2[0]:
            tabela = np.minimum.accumulate(tabela, axis=0).tolist()        # à esquerda as quatro coincidem
            dados["c2"] = {str(h): t for h, t in zip((200, 100, 50, 25), tabela)}
        else:
            cat, z = FIGURAS[nome][:2]
            dados["xi"].setdefault(cat, {})[str(z)] = {str(h): tabela[3 * k:3 * k + 3] for k, h in enumerate(H)}
        if conferir:
            a, b, c, d = eixo
            im = Image.open(pasta / f"{nome}.png").convert("RGB").resize((g.shape[1] * 2, g.shape[0] * 2))
            dr = ImageDraw.Draw(im)
            for (s, *_), cor in zip(curvas, ("red", "blue", "#00aa00") * 4):
                xx = np.linspace(X0, X1, 400)
                dr.line([(2 * (q - a) / b + 1, 2 * (v - c) / d + 1) for q, v in zip(xx, s(xx))], fill=cor, width=1)
            im.save(conferir / f"conf-{nome}.png")
    destino.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
