"""Malha da nervurada bidirecional com furos fora do caso da moldura, como o TQS (VI.11f3, D-2934).

Lido nos superelementos do Modelo VI da OBRA-7 (V22, FOR0008/0010/0014MSE.GRE, 143 furos): a laje é uma partição retangular só. Em cada
direção os cortes são as faces de todas as cubetas (largura média), as bordas de todos os furos, também as de um furo longe dali, e a
face de fora da laje. Entre dois cortes seguidos corre uma linha, no meio da tira, com b = largura dela e a altura inteira, onde não há
cubeta nem furo:
- a tira entre duas cubetas vizinhas que nenhum furo divide é a nervura T; a que tem a borda de um furo dentro dela vira duas tiras
  retangulares no comprimento todo;
- a faixa maciça da ponta da laje, antes da primeira cubeta, vai em tiras de 0,60 m a partir da face quando é larga (0,84 e 1,19 m
  divididas; 0,65 m inteira);
- junto do furo e da cubeta a linha acaba no eixo da última tira que a cruza; na viga e no pilar segue as regras de sempre;
- não existe a linha com menos de 0,30 m entre furos ou cubetas (0,294 não tem barra; 0,306 tem), nem a que vai da cubeta à viga com
  uma tira só no caminho;
- o furo pelos nós da planta («buraco fictício», laje dentro de laje) e o que não encosta na laje (vigas, pilares ou outros furos em
  toda a volta) interrompem as linhas mas não cortam a malha.

Direções como na grelha: "y" = linha x = c; "x" = linha y = c. Coordenadas em m. Módulo puro.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.geometria import poligonos as pg
from estructo.lajes.macicos_bi import caixa

L_MINIMO = 0.30          # m: a linha mais curta que isso entre furos ou cubetas não existe
B_MINIMO = 0.002         # m: dois cortes a menos disso são um só (o TQS guarda tiras de 3 mm)
TIRA_DA_PONTA = 0.60     # m: largura das tiras da faixa maciça larga da ponta da laje
PONTA_LARGA = 0.70       # m: a faixa da ponta mais larga que isso é dividida (hipótese entre os casos lidos, 0,66 e 0,84)
AO_LADO = (0.01, 0.03)   # m da borda do furo: com concreto da laje nos dois pontos ele encosta nela (não conta a fresta de desenho)
VIGA_FINA = 0.20         # m: na viga até esta largura chega também a faixa maciça que só cruza uma tira (15 e 20 cm sim; 25 e 35 não)
ALCANCE = 1.0            # m do eixo da única tira até o apoio da linha
PASSO_DA_VIGA = 0.02     # m, para medir a extensão da viga nas duas direções
VIGA_AO_LONGO = 0.50     # m de viga para um lado e outro do ponto: o toco de viga (V615, 33 cm) não tira a linha
DIRECOES = ("y", "x")


@dataclass(frozen=True)
class Tira:
    """`nervura`: a tira entre duas cubetas vizinhas que nenhum furo dividiu; `trechos`: [(de, até)] ao longo dela, ±inf onde segue até
    a viga, o pilar ou o contorno."""
    eixo: float
    b: float
    nervura: bool
    trechos: tuple = ()


def furos_na_laje(furos, na_laje) -> list:
    """Os furos com algum pedaço de borda encostado na laje: `na_laje(ponto)` diz se há concreto da laje ali."""
    saida = []
    for f in furos:
        s = 1.0 if pg.area_assinada(f) > 0.0 else -1.0
        for (xa, ya), (xb, yb) in zip(f, [*f[1:], f[0]]):
            L = math.dist((xa, ya), (xb, yb))
            if L < 1e-6:
                continue
            nx, ny = s * (yb - ya) / L, s * (xa - xb) / L             # para fora do furo
            n = max(1, math.ceil(L / 0.05))
            if any(all(na_laje((xa + (xb - xa) * (i + 0.5) / n + v * nx, ya + (yb - ya) * (i + 0.5) / n + v * ny)) for v in AO_LADO)
                   for i in range(n)):
                saida.append(f)
                break
    return saida


def dividir(pontas, cubetas, furos, d: str, bw: float) -> list[Tira]:
    """As tiras da direção `d` entre as `pontas` (faces de fora da laje, nessa direção): cortes nas faces das `cubetas` e nas bordas dos
    `furos`. `bw`: largura média da nervura."""
    k = 0 if d == "y" else 2
    faces = sorted({round(float(v), 5) for q in cubetas for v in q[k:k + 2]})
    cortes = sorted({*faces, *(round(float(v), 5) for f in furos for v in caixa(f)[k:k + 2])})
    ini, fim = pontas
    cortes = [ini, *(c for c in cortes if ini + B_MINIMO <= c <= fim - B_MINIMO), fim]
    for sentido in (1, -1):                                            # a faixa larga da ponta, a partir da face
        borda, vizinho = (cortes[0], cortes[1]) if sentido > 0 else (cortes[-1], cortes[-2])
        w = abs(vizinho - borda)
        if len(cortes) > 2 and w > PONTA_LARGA:
            novos = [borda + sentido * TIRA_DA_PONTA * i for i in range(1, math.ceil(w / TIRA_DA_PONTA))]
            cortes = sorted([*cortes, *(c for c in novos if abs(vizinho - c) > B_MINIMO)])
    unicos = [cortes[0]]
    for c in cortes[1:]:
        if c - unicos[-1] >= B_MINIMO:
            unicos.append(c)
    entre = {(a, b) for a, b in zip(faces, faces[1:]) if abs(b - a - bw) < B_MINIMO}
    return [Tira(round((a + b) / 2, 6), round(b - a, 6), (a, b) in entre) for a, b in zip(unicos, unicos[1:])]


def _ate_o_apoio(apoio, d: str, eixo: float, t: float, lado: int, folga: float) -> str | None:
    """De `t` para o `lado`, o primeiro apoio a menos de `folga`: "viga", "pilar" ou None."""
    for i in range(1, int(folga / 0.01 + 1e-9) + 1):
        v = t + lado * 0.01 * i
        achado = apoio((eixo, v) if d == "y" else (v, eixo))
        if achado:
            return achado
    return None


def tiras(pontas: dict, bw: dict, cubetas, furos, contorno, apoio=lambda ponto: None, outros=(),
          vazio=lambda ponto: False) -> dict[str, list[Tira]]:
    """Direção → tiras com os trechos em que correm. `pontas`: direção → faces de fora da laje; `bw`: direção → largura média da
    nervura; `cubetas`: caixas (x0, x1, y0, y1) na largura média; `apoio(ponto)`: "viga", "viga fina" (até `VIGA_FINA`), "pilar" ou None; `outros`:
    furos que interrompem as linhas mas não cortam a malha (`furos_na_laje`); `vazio(ponto)`: sem laje nenhuma ali (`_viga_do_poco`)."""
    ts = {d: dividir(pontas[d], cubetas, furos, d, bw[d]) for d in DIRECOES}
    xs, ys = (np.array([t.eixo for t in ts[d]]) for d in DIRECOES)
    cheia, fora, na_viga = (np.zeros((len(xs), len(ys)), bool) for _ in range(3))
    cubeta = np.zeros_like(cheia)
    for x0, x1, y0, y1 in cubetas:
        cubeta[np.ix_((xs > x0) & (xs < x1), (ys > y0) & (ys < y1))] = True
    cheia |= cubeta
    todos = [(caixa(f), f) for f in (*furos, *outros)]

    def no_furo(p):
        return any(q[0] <= p[0] <= q[1] and q[2] <= p[1] <= q[3] and pg.ponto_no_poligono(p, f) != pg.FORA for q, f in todos)
    for (x0, x1, y0, y1), f in todos:
        for i in np.nonzero((xs > x0) & (xs < x1))[0]:
            for j in np.nonzero((ys > y0) & (ys < y1))[0]:
                cheia[i, j] = cheia[i, j] or pg.ponto_no_poligono((float(xs[i]), float(ys[j])), f) != pg.FORA
    for i, j in zip(*np.nonzero(~cheia)):
        p = (float(xs[i]), float(ys[j]))
        fora[i, j] = pg.ponto_no_poligono(p, contorno) == pg.FORA
        na_viga[i, j] = not fora[i, j] and bool(apoio(p))
    do_poco = {d: np.zeros_like(cheia) for d in DIRECOES}
    for i, j in zip(*np.nonzero(na_viga)):
        d = _viga_do_poco(apoio, vazio, (float(xs[i]), float(ys[j])))
        k, n = (i, len(xs)) if d == "y" else (j, len(ys))
        if d and 0 < k < n - 1:                            # a primeira e a última tira, na borda da laje, seguem inteiras
            do_poco[d][i, j] = True
    saida = {}
    for d, outra, m, vazia, sem, viga, longo in (("y", "x", cheia | do_poco["y"], cubeta, fora, na_viga, do_poco["y"]),
                                                 ("x", "y", (cheia | do_poco["x"]).T, cubeta.T, fora.T, na_viga.T, do_poco["x"].T)):
        eixos = [t.eixo for t in ts[outra]]
        meias = [t.b / 2 for t in ts[outra]]
        saida[d] = [Tira(t.eixo, t.b, t.nervura, tuple(_trechos(d, t.eixo, eixos, meias, m[i], vazia[i], sem[i], viga[i], longo[i], apoio, no_furo)))
                    for i, t in enumerate(ts[d])]
    return saida


def _viga_do_poco(apoio, vazio, p) -> str | None:
    """A direção da viga que contém o ponto `p`, quando de um lado dela não há laje nenhuma (`vazio`); senão None. Lido no TQS V22
    (OBRA-7): a tira cujo eixo cai dentro da viga do poço (V605, V608, V610) não tem linha ao longo dela, porque a viga já é a barra; dentro
    da viga com outra laje do outro lado (V618, junto do patamar) ou só com um furo pequeno encostado (V611), tem."""
    if (apoio(p) or "pilar") == "pilar":
        return None

    def ate_sair(dx, dy):
        """Quanto falta para sair da viga (até ALCANCE / 2) e o primeiro ponto fora dela."""
        k = 1
        while True:
            q = p[0] + k * PASSO_DA_VIGA * dx, p[1] + k * PASSO_DA_VIGA * dy
            if k * PASSO_DA_VIGA > ALCANCE / 2 or not apoio(q):
                return (k - 1) * PASSO_DA_VIGA, q
            k += 1
    a, b, c, e = ate_sair(1, 0), ate_sair(-1, 0), ate_sair(0, 1), ate_sair(0, -1)
    em_x, em_y = a[0] + b[0], c[0] + e[0]
    if abs(em_x - em_y) < 1.5 * PASSO_DA_VIGA or max(em_x, em_y) < VIGA_AO_LONGO:
        return None
    d, lados = ("x", (c, e)) if em_x > em_y else ("y", (a, b))
    return d if any(vazio(q) for _n, q in lados) else None


def _trechos(d, eixo, eixos, meias, cheia, cubeta, fora, na_viga, longo, apoio, no_furo) -> list:
    """Os trechos da linha `eixo` da direção `d`; `eixos` e `meias`: das tiras que a cruzam, com o que há em cada cruzamento."""
    def na_reta(t):
        return apoio((eixo, t) if d == "y" else (t, eixo))

    def apoiado(t):
        return bool(na_reta(t))

    def ate_o_furo(t, lado, vizinha):
        """De `t` até a borda do furo, o ponto em que a linha entra numa viga ou num pilar, ou None."""
        if cubeta[vizinha]:
            return None
        for k in range(1, int(abs(eixos[vizinha] - t) / 0.01) + 1):
            v = t + lado * 0.01 * k
            if no_furo((eixo, v) if d == "y" else (v, eixo)):
                return None
            if apoiado(v):
                return v
        return None
    n, saida, ini = len(eixos), [], None
    for j in range(n + 1):
        livre = j < n and not cheia[j]
        if livre and ini is None:
            ini = j
        if livre or ini is None:
            continue
        i, u = ini, j - 1
        ini = None
        dentro = [q for q in range(i, u + 1) if not fora[q] and not na_viga[q]]
        if all(fora[i:u + 1]) or not dentro and (i > 0 and longo[i - 1] or u < n - 1 and longo[u + 1]):    # só o apoio da viga do poço
            continue
        preso = i > 0, u < n - 1
        if all(preso) and len(dentro) == u - i + 1 and eixos[u] - eixos[i] < L_MINIMO and not any(
                cubeta[c] and (t := ate_o_furo(eixos[q], lado, v)) is not None and na_reta(t) == "viga fina"
                for q, lado, v, c in ((i, -1, i - 1, u + 1), (u, 1, u + 1, i - 1))):
            continue
        if len(dentro) == 1 and not na_viga[i:u + 1].any() and not any(
                _ate_o_apoio(apoio, d, eixo, eixos[dentro[0]], lado, ALCANCE) for lado in (-1, 1)):
            continue                                                   # uma tira só cruza, sem viga nem pilar em ponta nenhuma
        # da cubeta à viga do outro lado, com uma tira só no caminho: só com a viga fina
        if preso[0] != preso[1] and len(dentro) == 1:
            na_ponta, lado, vizinha = (i, 1, i - 1) if preso[0] else (u, -1, u + 1)
            if dentro[0] == na_ponta and cubeta[vizinha] and \
                    _ate_o_apoio(apoio, d, eixo, eixos[na_ponta], lado, ALCANCE) == "viga":
                continue
        # a viga ou o pilar no resto da última tira antes do furo: a linha chega neles
        bordas = eixos[i] - meias[i], eixos[u] + meias[u]
        de = -math.inf if not preso[0] else bordas[0] if apoiado(bordas[0] + 1e-3) and not longo[i - 1] else ate_o_furo(eixos[i], -1, i - 1)
        ate = math.inf if not preso[1] else bordas[1] if apoiado(bordas[1] - 1e-3) and not longo[u + 1] else ate_o_furo(eixos[u], 1, u + 1)
        de, ate = eixos[i] if de is None else de, eixos[u] if ate is None else ate
        saida.append((de, ate))
    return saida
