"""Conferência de sobreposições no detalhe de punção (pedido do Eng. Rodrigo, 22/11/2026: «verifique a disposição de
armaduras, textos e linhas de chamada, para evitar sobreposições»). Sem Qt.

Trabalha no modelo do desenho do CalcPunc (`detalhamento.Desenho`, cm). Cada texto (os textos soltos e os das cotas)
vira um retângulo orientado com a largura da Romans e a altura das maiúsculas (os parênteses e as descendentes ficam de
fora: tocam a linha da chamada de propósito); o retângulo encolhe uma folga de 0,1·altura para que um texto rente a uma
linha não conte. Colisão: texto sobre qualquer linha do desenho (armadura, pilar, cotas e chamadas), menos as linhas da
própria cota, e texto sobre texto.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.puncao.calcpunc import detalhamento as cdt

FOLGA = 0.1                    # fração da altura do texto descontada de cada lado do retângulo
AFASTAMENTO = 1.0              # vão mínimo entre dois textos lado a lado, em alturas de texto (encostados leem
#                                como um só)
ENTRE_COTAS = 0.3              # vão mínimo entre dois textos vizinhos de uma cadeia de cotas, em alturas
ENTRELINHA = 0.25              # vão mínimo entre dois textos um sobre o outro, em alturas de texto


@dataclass
class Retangulo:
    """Retângulo orientado: origem (canto da base à esquerda), direção u (ângulo) e medidas ao longo de u e de v."""
    x: float
    y: float
    angulo: float
    largura: float
    altura: float
    texto: str
    origem: int                # índice do item no desenho
    cota: bool = False         # texto de cota (numa cadeia, os vizinhos ficam a menos de um texto)

    def eixos(self):
        a = math.radians(self.angulo)
        return (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))

    def local(self, px: float, py: float) -> tuple[float, float]:
        (ux, uy), (vx, vy) = self.eixos()
        dx, dy = px - self.x, py - self.y
        return dx * ux + dy * uy, dx * vx + dy * vy

    def cantos(self) -> list[tuple[float, float]]:
        (ux, uy), (vx, vy) = self.eixos()
        return [(self.x + a * ux + b * vx, self.y + a * uy + b * vy)
                for a, b in ((0, 0), (self.largura, 0), (self.largura, self.altura), (0, self.altura))]


def _retangulo(texto: str, altura: float, x: float, y: float, alinhar: str, vertical: str, angulo: float,
               origem: int) -> Retangulo | None:
    from estructo.desenho.fonte_romans import largura_do_texto
    if not texto.strip():
        return None
    w = largura_do_texto(texto, altura)
    ao_longo = {"esquerda": 0.0, "centro": -w / 2.0, "direita": -w}.get(alinhar, 0.0)
    acima = {"base": 0.0, "meio": -altura / 2.0, "topo": -altura}.get(vertical, 0.0)
    f = FOLGA * altura
    a = math.radians(angulo)
    c, s = math.cos(a), math.sin(a)
    a0, b0 = ao_longo + f, acima + f
    return Retangulo(x + a0 * c - b0 * s, y + a0 * s + b0 * c, angulo, max(w - 2 * f, 0.0),
                     max(altura - 2 * f, 0.0), texto, origem)


def _segmentos_cota(c: cdt.Cota, t: float) -> list[tuple[float, float, float, float]]:
    a, b, _centro, _ang = cdt.pontos_cota(c, t)
    seg = [(a[0], a[1], b[0], b[1]), (c.x1, c.y1, a[0], a[1]), (c.x2, c.y2, b[0], b[1])]
    return seg


def _segmentos(item, t: float) -> list[tuple[float, float, float, float]]:
    if isinstance(item, cdt.Linha):
        return [(item.x1, item.y1, item.x2, item.y2)]
    if isinstance(item, cdt.Polilinha):
        pts = list(item.pontos) + ([item.pontos[0]] if item.fechada else [])
        return [(p[0], p[1], q[0], q[1]) for p, q in zip(pts, pts[1:])]
    if isinstance(item, (cdt.Circulo, cdt.Arco)):
        cx, cy = (item.x, item.y) if isinstance(item, cdt.Circulo) else (item.cx, item.cy)
        a0, a1 = (0.0, 360.0) if isinstance(item, cdt.Circulo) else (item.a0, item.a1)
        n = 24
        pts = [(cx + item.r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                cy + item.r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
        return [(p[0], p[1], q[0], q[1]) for p, q in zip(pts, pts[1:])]
    if isinstance(item, cdt.Cota):
        return _segmentos_cota(item, t)
    return []


def _corta(r: Retangulo, seg) -> bool:
    """Liang–Barsky do segmento no retângulo (no sistema do retângulo)."""
    x0, y0 = r.local(seg[0], seg[1])
    x1, y1 = r.local(seg[2], seg[3])
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0), (dx, r.largura - x0), (-dy, y0), (dy, r.altura - y0)):
        if abs(p) < 1e-12:
            if q < 0:
                return False
            continue
        k = q / p
        if p < 0:
            t0 = max(t0, k)
        else:
            t1 = min(t1, k)
        if t0 > t1:
            return False
    return True


def _sobrepoe(a: Retangulo, b: Retangulo) -> bool:
    """Separação por eixos (SAT) entre dois retângulos orientados."""
    for r in (a, b):
        for eixo in r.eixos():
            pa = [x * eixo[0] + y * eixo[1] for x, y in a.cantos()]
            pb = [x * eixo[0] + y * eixo[1] for x, y in b.cantos()]
            if max(pa) <= min(pb) or max(pb) <= min(pa):
                return False
    return True


def _crescer(r: Retangulo, du: float, dv: float) -> Retangulo:
    """O retângulo com du/2 a mais em cada ponta e dv/2 em cima e embaixo (o vão entre dois crescidos é du ou dv)."""
    (ux, uy), (vx, vy) = r.eixos()
    a, b = du / 2.0, dv / 2.0
    return Retangulo(r.x - a * ux - b * vx, r.y - a * uy - b * vy, r.angulo, r.largura + du, r.altura + dv, r.texto,
                     r.origem, r.cota)


def retangulos(des: cdt.Desenho) -> list[Retangulo]:
    t = des.altura_texto
    saida = []
    for i, item in enumerate(des.itens):
        if isinstance(item, cdt.Texto):
            r = _retangulo(item.texto, item.altura, item.x, item.y, item.alinhar, item.vertical, item.angulo, i)
        elif isinstance(item, cdt.Cota) and item.texto:
            _a, _b, centro, ang = cdt.pontos_cota(item, t)
            r = _retangulo(item.texto, t, centro[0], centro[1], "centro", "meio", ang, i)
            if r is not None:
                r.cota = True
        else:
            r = None
        if r is not None:
            saida.append(r)
    return saida


def colisoes(des: cdt.Desenho, camadas_ignoradas=(cdt.CONTORNOS,)) -> list[str]:
    """Descrição de cada sobreposição (vazia: desenho limpo)."""
    t = des.altura_texto
    rets = retangulos(des)
    saida = []
    for r in rets:
        for j, item in enumerate(des.itens):
            if j == r.origem or getattr(item, "camada", None) in camadas_ignoradas:
                continue
            if any(_corta(r, s) for s in _segmentos(item, t)):
                saida.append(f"«{r.texto}» sobre {type(item).__name__} {getattr(item, 'camada', '')}"
                             + (f" «{item.texto}»" if isinstance(item, cdt.Cota) else ""))
    # entre textos, um vão mínimo de AFASTAMENTO·altura (textos encostados leem como um só)
    def vao(a: Retangulo, b: Retangulo) -> tuple[float, float]:
        lado = ENTRE_COTAS if a.cota and b.cota else AFASTAMENTO
        h = max(a.altura, b.altura) / (1.0 - 2.0 * FOLGA)
        return 2.0 * lado * h, 2.0 * ENTRELINHA * h      # só `a` cresce: metade de cada lado é o vão

    for i, a in enumerate(rets):
        for b in rets[i + 1:]:
            du, dv = vao(a, b)
            if _sobrepoe(_crescer(a, du, dv), b):
                saida.append(f"«{a.texto}» sobre o texto «{b.texto}»")
    return saida
