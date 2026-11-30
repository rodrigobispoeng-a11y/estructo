"""Inserir ferro pela face do elemento (pedido do Eng. Rodrigo, 22/11/2026). Sem Qt.

Ao aproximar o cursor de uma face do elemento (as linhas do contorno do documento), a ferramenta mostra a linha da
face deslocada para dentro pelo cobrimento: c + φt (estribo, quando o elemento tem) + φ/2 da barra, no lado em que
está o cursor (o lado do concreto). O clique cai sobre essa linha; o clique seguinte perto de OUTRA face acrescenta a
dobra no encontro das duas linhas (o canto do eixo da barra) e o ponto sobre a face nova.

As faces são as linhas e polilinhas dos níveis do contorno: os da `aplicacao["insercao"]["niveis_faces"]` ou, sem
eles, os níveis cujo nome começa por «Contorno». Os afastamentos estão em m do objeto; `unidades_por_m` converte para
o documento (1 quando o documento está em m do objeto, como as elevações).
"""
from __future__ import annotations

import math

from estructo.desenho import documento as dd

COBRIMENTO_PADRAO = 0.03            # m, quando a aplicação não informa (hipótese; a opção do ferro decide)
Segmento = tuple[tuple[float, float], tuple[float, float]]


def dados(doc: dd.DocumentoDesenho) -> dict:
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    ins = ap.get("insercao")
    return ins if isinstance(ins, dict) else {}


def niveis_das_faces(doc: dd.DocumentoDesenho) -> set[int]:
    ins = dados(doc)
    if ins.get("niveis_faces"):
        return {int(n) for n in ins["niveis_faces"]}
    return {n.numero for n in doc.niveis if n.nome.strip().lower().startswith("contorno")}


def faces(doc: dd.DocumentoDesenho) -> list[Segmento]:
    """Os trechos retos do contorno (linhas e lados das polilinhas) nos níveis visíveis das faces."""
    niveis = niveis_das_faces(doc)
    visiveis = {n.numero for n in doc.niveis if n.visivel} if doc.niveis else None
    saida: list[Segmento] = []
    for o in doc.objetos:
        p = o.primitiva
        if p is None or o.nivel not in niveis or (visiveis is not None and o.nivel not in visiveis):
            continue
        if p.tipo not in ("Linha", "Polilinha"):
            continue
        pts = [tuple(map(float, q)) for q in p.pontos]
        pares = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if p.fechada and len(pts) > 2 else [])
        saida += [(a, b) for a, b in pares if math.dist(a, b) > 1e-9]
    return saida


def afastamento(doc: dd.DocumentoDesenho, bitola_mm: float) -> float:
    """Distância da face ao eixo da barra, em unidades do documento: c + φt + φ/2 (NBR 6118:2023, 7.4.7.2: o
    cobrimento nominal vale até a face da armadura mais externa, o estribo quando há)."""
    ins = dados(doc)
    c = float(ins.get("cobrimento", COBRIMENTO_PADRAO))
    t = float(ins.get("estribo", 0.0))
    return (c + t + bitola_mm / 2000.0) * float(ins.get("unidades_por_m", 1.0))


def _projecao(seg: Segmento, p) -> tuple[float, tuple[float, float]]:
    (ax, ay), (bx, by) = seg
    dx, dy = bx - ax, by - ay
    t = ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)
    return t, (ax + t * dx, ay + t * dy)


def face_perto(segmentos: list[Segmento], cursor, raio: float) -> Segmento | None:
    """A face cujo trecho passa a até `raio` do cursor (a mais perto); None se nenhuma."""
    melhor = None
    for s in segmentos:
        t, q = _projecao(s, cursor)
        if not -1e-9 <= t <= 1 + 1e-9:
            continue
        d = math.dist(q, cursor)
        if d <= raio and (melhor is None or d < melhor[0]):
            melhor = (d, s)
    return None if melhor is None else melhor[1]


def linha_da_face(seg: Segmento, cursor, afast: float) -> Segmento:
    """A face deslocada de `afast` para o lado do cursor (o lado do concreto onde vai a barra)."""
    (ax, ay), (bx, by) = seg
    m = math.dist(seg[0], seg[1])
    nx, ny = -(by - ay) / m, (bx - ax) / m
    if (cursor[0] - ax) * nx + (cursor[1] - ay) * ny < 0:
        nx, ny = -nx, -ny
    return (ax + nx * afast, ay + ny * afast), (bx + nx * afast, by + ny * afast)


def sobre_a_linha(linha: Segmento, p) -> tuple[float, float]:
    """O ponto da reta da linha mais perto de p (a barra pode passar além do trecho, até o encontro com outra face)."""
    return _projecao(linha, p)[1]


def encontro(l1: Segmento, l2: Segmento) -> tuple[float, float] | None:
    """Encontro das retas das duas linhas; None se paralelas."""
    (x1, y1), (x2, y2) = l1
    (x3, y3), (x4, y4) = l2
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(den) < 1e-12:
        return None
    a = x1 * y2 - y1 * x2
    b = x3 * y4 - y3 * x4
    return ((a * (x3 - x4) - (x1 - x2) * b) / den, (a * (y3 - y4) - (y1 - y2) * b) / den)


def sem_alinhados(pontos: list) -> list:
    """Tira os pontos repetidos e os do meio de trechos alinhados (o eixo só guarda as dobras)."""
    pts = []
    for p in pontos:
        if not pts or math.dist(pts[-1], p) > 1e-9:
            pts.append(tuple(p))
    k = 1
    while k < len(pts) - 1:
        a, b, c = pts[k - 1], pts[k], pts[k + 1]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) < 1e-12 \
                and (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]) > 0:
            pts.pop(k)
        else:
            k += 1
    return pts
