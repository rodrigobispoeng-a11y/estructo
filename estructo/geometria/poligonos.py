"""Polígonos e polilinhas em planta (H.1). Unidades: m e m². Sem Qt e sem dependência nova.

Usado na validação da geometria dos elementos físicos (contorno e furos de laje, aberturas,
eixo das vigas). As fórmulas são as da geometria computacional clássica:
- área assinada pela fórmula do laço (shoelace, teorema de Green): A = ½·Σ(xᵢ·yᵢ₊₁ − xᵢ₊₁·yᵢ),
  positiva no sentido anti-horário (O'Rourke, Computational Geometry in C, 2ª ed., seção 1.3);
- interseção de segmentos pelo sinal do produto vetorial (orientação), com o caso colinear tratado
  pela projeção (Cormen et al., Introduction to Algorithms, 3ª ed., seção 33.1);
- ponto em polígono pelo cruzamento de raio, com o ponto na borda tratado à parte (O'Rourke, 7.4).

Tolerância: `TOL` (1 µm) para comprimentos e coincidências; áreas abaixo de `TOL_AREA` são nulas.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

Ponto = tuple[float, float]

TOL = 1e-6           # m
TOL_AREA = 1e-9      # m²

DENTRO, BORDA, FORA = "dentro", "borda", "fora"


def normalizar(pontos: Iterable[Sequence[float]]) -> list[Ponto]:
    """Lista de pares (x, y) lidos do JSON viram tuplas. Só aceita exatamente dois números (int ou
    float, nunca bool ou texto); qualquer outra coisa levanta ValueError, sem corrigir o dado."""
    saida = []
    for p in pontos:
        if not (isinstance(p, (list, tuple)) and len(p) == 2
                and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in p)):
            raise ValueError(f"ponto inválido: {p!r}")
        saida.append((float(p[0]), float(p[1])))
    return saida


def area_assinada(poligono: Sequence[Ponto]) -> float:
    n = len(poligono)
    if n < 3:
        return 0.0
    soma = 0.0
    for i in range(n):
        x1, y1 = poligono[i]
        x2, y2 = poligono[(i + 1) % n]
        soma += x1 * y2 - x2 * y1
    return soma / 2.0


def area(poligono: Sequence[Ponto]) -> float:
    return abs(area_assinada(poligono))


def centroide(poligono: Sequence[Ponto]) -> Ponto:
    """Centroide da área do polígono simples (teorema de Green; O'Rourke, seção 1.3):
    Cx = Σ(xᵢ + xᵢ₊₁)·(xᵢ·yᵢ₊₁ − xᵢ₊₁·yᵢ) / (6·A), Cy análogo, com A assinada (vale nos dois sentidos)."""
    a = area_assinada(poligono)
    if abs(a) <= TOL_AREA:
        raise ValueError("polígono sem área: centroide indefinido")
    cx = cy = 0.0
    n = len(poligono)
    for i in range(n):
        x1, y1 = poligono[i]
        x2, y2 = poligono[(i + 1) % n]
        cruz = x1 * y2 - x2 * y1
        cx += (x1 + x2) * cruz
        cy += (y1 + y2) * cruz
    return cx / (6 * a), cy / (6 * a)


def _vetorial(o: Ponto, a: Ponto, b: Ponto) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _lado(o: Ponto, a: Ponto, p: Ponto) -> int:
    """Lado de p em relação à reta oa, com a tolerância em DISTÂNCIA (TOL): o produto vetorial
    é |oa| × distância de p à reta, por isso é dividido por |oa| (revisão do H.1: a tolerância
    não pode crescer com a razão entre os comprimentos dos lados)."""
    comp = math.hypot(a[0] - o[0], a[1] - o[1])
    if comp == 0.0:
        return 0
    dist = _vetorial(o, a, p) / comp
    if abs(dist) <= TOL:
        return 0
    return 1 if dist > 0 else -1


def _no_segmento(p: Ponto, a: Ponto, b: Ponto) -> bool:
    """p (já colinear com ab) está entre a e b, com tolerância."""
    return (min(a[0], b[0]) - TOL <= p[0] <= max(a[0], b[0]) + TOL
            and min(a[1], b[1]) - TOL <= p[1] <= max(a[1], b[1]) + TOL)


def distancia_ponto_segmento(p: Ponto, a: Ponto, b: Ponto) -> float:
    # PG.23 (10/12/2026): as mesmas contas, com as coordenadas em variáveis locais e o t preso por comparação (a função
    # mais chamada do global da OBRA-4); o valor é o mesmo, bit a bit
    ax = a[0]
    ay = a[1]
    px = p[0]
    py = p[1]
    dx = b[0] - ax
    dy = b[1] - ay
    comp2 = dx * dx + dy * dy
    if comp2 == 0.0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / comp2
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


# I4/I8 (11/12/2026, desempenho): folga da triagem pelas caixas. Dois segmentos cujas caixas ficam a mais de FOLGA_CAIXA
# uma da outra (em x ou em y) não se cruzam (o cruzamento é um ponto comum, dentro das duas caixas) e ficam a mais de
# TOL um do outro (a distância entre os segmentos é ao menos o afastamento das caixas), logo `segmentos_se_tocam` daria
# False: a triagem só corta contas cujo resultado já se sabe. 2·TOL para não depender do arredondamento das contas.
# Coordenada não finita (NaN, infinito) não entra na triagem e segue para a conta completa, como antes.
FOLGA_CAIXA = 2.0 * TOL


def _caixas_longe(a: Ponto, b: Ponto, c: Ponto, d: Ponto) -> bool:
    f = FOLGA_CAIXA
    ax, bx, cx, dx = a[0], b[0], c[0], d[0]
    soma = ax + bx + cx + dx + a[1] + b[1] + c[1] + d[1]
    if soma - soma != 0.0:          # NaN ou infinito: sem triagem (a conta completa decide, como antes)
        return False
    if (ax if ax > bx else bx) + f < (cx if cx < dx else dx) or (cx if cx > dx else dx) + f < (ax if ax < bx else bx):
        return True
    ay, by, cy, dy = a[1], b[1], c[1], d[1]
    return ((ay if ay > by else by) + f < (cy if cy < dy else dy)
            or (cy if cy > dy else dy) + f < (ay if ay < by else by))


_SEM_CAIXA = (-math.inf, math.inf, -math.inf, math.inf)   # lado com coordenada não finita: nunca descartado


def _caixa(a: Ponto, b: Ponto) -> tuple[float, float, float, float]:
    soma = a[0] + b[0] + a[1] + b[1]
    if soma - soma != 0.0:
        return _SEM_CAIXA
    return ((a[0] if a[0] < b[0] else b[0]) - FOLGA_CAIXA, (a[0] if a[0] > b[0] else b[0]) + FOLGA_CAIXA,
            (a[1] if a[1] < b[1] else b[1]) - FOLGA_CAIXA, (a[1] if a[1] > b[1] else b[1]) + FOLGA_CAIXA)


def _caixas_das_arestas(arestas) -> list[tuple[float, float, float, float]]:
    return [_caixa(a, b) for a, b in arestas]


def _pares_proximos(arestas_1, arestas_2):
    """Pares (lado de 1, lado de 2), na ordem do laço duplo, que a triagem das caixas não descarta (FOLGA_CAIXA nas
    duas caixas: só pula pares afastados de mais de 2·FOLGA_CAIXA, que `segmentos_se_tocam` daria False)."""
    caixas_2 = _caixas_das_arestas(arestas_2)
    for (a, b), (x0, x1, y0, y1) in zip(arestas_1, _caixas_das_arestas(arestas_1)):
        for (c, d), (u0, u1, v0, v1) in zip(arestas_2, caixas_2):
            if x1 < u0 or u1 < x0 or y1 < v0 or v1 < y0:
                continue
            yield a, b, c, d


def segmentos_se_tocam(a: Ponto, b: Ponto, c: Ponto, d: Ponto) -> bool:
    """Os segmentos fechados ab e cd têm algum ponto em comum (cruzam, encostam ou se sobrepõem)."""
    if _caixas_longe(a, b, c, d):
        return False
    o1, o2 = _lado(a, b, c), _lado(a, b, d)
    o3, o4 = _lado(c, d, a), _lado(c, d, b)
    if o1 != o2 and o3 != o4 and 0 not in (o1, o2, o3, o4):
        return True
    return ((o1 == 0 and _no_segmento(c, a, b)) or (o2 == 0 and _no_segmento(d, a, b))
            or (o3 == 0 and _no_segmento(a, c, d)) or (o4 == 0 and _no_segmento(b, c, d))
            or min(distancia_ponto_segmento(c, a, b), distancia_ponto_segmento(d, a, b),
                   distancia_ponto_segmento(a, c, d), distancia_ponto_segmento(b, c, d)) <= TOL)


def _arestas(poligono: Sequence[Ponto]) -> list[tuple[Ponto, Ponto]]:
    n = len(poligono)
    return [(poligono[i], poligono[(i + 1) % n]) for i in range(n)]


def problemas_poligono(poligono: Sequence[Ponto]) -> list[str]:
    """Vazio se o polígono é simples: 3 vértices ou mais, sem vértice repetido, sem lado nulo,
    sem lados que se cruzam ou encostam (fora dos vizinhos no vértice comum) e área não nula."""
    if len(poligono) < 3:
        return ["contorno precisa de pelo menos 3 vértices"]
    if not all(math.isfinite(c) for p in poligono for c in p):
        return ["coordenada inválida"]
    for i, p in enumerate(poligono):
        px, py = p[0], p[1]
        for q in poligono[i + 1:]:
            # I4 (11/12/2026): hypot ≤ TOL exige |dx| ≤ TOL e |dy| ≤ TOL; a triagem só pula pares que dariam False
            if abs(px - q[0]) <= TOL and abs(py - q[1]) <= TOL and math.hypot(px - q[0], py - q[1]) <= TOL:
                return ["vértice repetido"]
    arestas = _arestas(poligono)
    n = len(arestas)
    caixas = _caixas_das_arestas(arestas)     # I4: triagem pelas caixas (FOLGA_CAIXA), mesma ordem do laço
    for i in range(n):
        x0, x1, y0, y1 = caixas[i]
        for j in range(i + 1, n):
            vizinhos = j == i + 1 or (i == 0 and j == n - 1)
            if not vizinhos:
                u0, u1, v0, v1 = caixas[j]
                if x1 < u0 or u1 < x0 or y1 < v0 or v1 < y0:      # caixas com folga dos dois lados
                    continue
            a, b = arestas[i]
            c, d = arestas[j]
            if vizinhos:
                # lados vizinhos só podem ter o vértice comum: não podem voltar um sobre o outro
                comum, outro_i, outro_j = (b, a, d) if j == i + 1 else (a, b, c)
                if (distancia_ponto_segmento(outro_j, outro_i, comum) <= TOL
                        or distancia_ponto_segmento(outro_i, comum, outro_j) <= TOL):
                    return ["lados vizinhos sobrepostos"]
            elif segmentos_se_tocam(a, b, c, d):
                return ["lados se cruzam ou se encostam"]
    if area(poligono) <= TOL_AREA:
        return ["área nula"]
    return []


def ponto_no_poligono(p: Ponto, poligono: Sequence[Ponto]) -> str:
    """DENTRO, BORDA ou FORA (cruzamento de raio horizontal para a direita). PG.23 (10/12/2026): o ponto a mais de
    2·TOL fora da caixa do polígono sai FORA sem percorrer as arestas (a distância a todas passa de TOL e o raio cruza
    um número par de lados, ou nenhum): a mesma resposta da conta completa."""
    x, y = p
    if not poligono:
        return FORA
    xmin = xmax = poligono[0][0]
    ymin = ymax = poligono[0][1]
    for q in poligono:
        qx = q[0]
        qy = q[1]
        if qx < xmin:
            xmin = qx
        elif qx > xmax:
            xmax = qx
        if qy < ymin:
            ymin = qy
        elif qy > ymax:
            ymax = qy
    folga = 2.0 * TOL
    if x < xmin - folga or x > xmax + folga or y < ymin - folga or y > ymax + folga:
        return FORA
    arestas = _arestas(poligono)
    for a, b in arestas:
        # I4 (11/12/2026): o lado cuja caixa fica a mais de 2·TOL do ponto está a mais de TOL dele (o ponto mais perto
        # do lado está na caixa): pula a conta, que daria falso. Coordenada NaN nunca é pulada (comparação falsa)
        ax = a[0]
        bx = b[0]
        if (x < ax - folga and x < bx - folga) or (x > ax + folga and x > bx + folga):
            continue
        ay = a[1]
        by = b[1]
        if (y < ay - folga and y < by - folga) or (y > ay + folga and y > by + folga):
            continue
        if distancia_ponto_segmento(p, a, b) <= TOL:
            return BORDA
    dentro = False
    for (x1, y1), (x2, y2) in arestas:
        if (y1 > y) != (y2 > y):
            x_corte = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x_corte > x:
                dentro = not dentro
    return DENTRO if dentro else FORA


def preparar_poligono(poligono: Sequence[Ponto]) -> tuple:
    """M3 (13/12/2026): a caixa e os lados de `ponto_no_poligono`, feitos uma vez para muitos pontos no mesmo polígono
    (`ponto_no_poligono_preparado`): as mesmas contas, na mesma ordem. O polígono não pode ser vazio."""
    xmin = xmax = poligono[0][0]
    ymin = ymax = poligono[0][1]
    for q in poligono:
        qx = q[0]
        qy = q[1]
        if qx < xmin:
            xmin = qx
        elif qx > xmax:
            xmax = qx
        if qy < ymin:
            ymin = qy
        elif qy > ymax:
            ymax = qy
    return xmin, xmax, ymin, ymax, _arestas(poligono)


def ponto_no_poligono_preparado(p: Ponto, preparado: tuple) -> str:
    """`ponto_no_poligono` com a caixa e os lados de `preparar_poligono` (o corpo é o de lá, copiado: a função
    original fica sem a chamada a mais, que pesa no processamento global)."""
    x, y = p
    xmin, xmax, ymin, ymax, arestas = preparado
    folga = 2.0 * TOL
    if x < xmin - folga or x > xmax + folga or y < ymin - folga or y > ymax + folga:
        return FORA
    for a, b in arestas:
        # I4 (11/12/2026): o lado cuja caixa fica a mais de 2·TOL do ponto está a mais de TOL dele (o ponto mais perto
        # do lado está na caixa): pula a conta, que daria falso. Coordenada NaN nunca é pulada (comparação falsa)
        ax = a[0]
        bx = b[0]
        if (x < ax - folga and x < bx - folga) or (x > ax + folga and x > bx + folga):
            continue
        ay = a[1]
        by = b[1]
        if (y < ay - folga and y < by - folga) or (y > ay + folga and y > by + folga):
            continue
        if distancia_ponto_segmento(p, a, b) <= TOL:
            return BORDA
    dentro = False
    for (x1, y1), (x2, y2) in arestas:
        if (y1 > y) != (y2 > y):
            x_corte = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x_corte > x:
                dentro = not dentro
    return DENTRO if dentro else FORA


def caixa_do_poligono(poligono: Sequence[Ponto]) -> tuple[float, float, float, float] | None:
    """I4 (11/12/2026): (xmin, xmax, ymin, ymax) com a folga de 2·TOL de `ponto_no_poligono`: o ponto fora desta caixa
    sai FORA lá sem olhar as arestas. None para polígono vazio ou com coordenada não finita (sem triagem)."""
    if not poligono:
        return None
    xs = [q[0] for q in poligono]
    ys = [q[1] for q in poligono]
    if not all(math.isfinite(c) for c in (*xs, *ys)):
        return None
    folga = 2.0 * TOL
    return min(xs) - folga, max(xs) + folga, min(ys) - folga, max(ys) + folga


def fora_da_caixa(p: Ponto, caixa) -> bool:
    """O ponto está fora da `caixa_do_poligono` (então `ponto_no_poligono` dá FORA)."""
    return caixa is not None and (p[0] < caixa[0] or p[0] > caixa[1] or p[1] < caixa[2] or p[1] > caixa[3])


def contido_estritamente(interno: Sequence[Ponto], externo: Sequence[Ponto]) -> bool:
    """O polígono simples `interno` fica no interior de `externo`, sem encostar na borda.
    Basta: todos os vértices dentro e nenhum lado de um toca lado do outro."""
    if any(ponto_no_poligono(p, externo) != DENTRO for p in interno):
        return False
    return not any(segmentos_se_tocam(a, b, c, d)          # I4: só os pares que a triagem das caixas não descarta
                   for a, b, c, d in _pares_proximos(_arestas(interno), _arestas(externo)))


def se_sobrepoem(p1: Sequence[Ponto], p2: Sequence[Ponto]) -> bool:
    """Os dois polígonos simples têm interior ou borda em comum."""
    x1, y1 = [q[0] for q in p1], [q[1] for q in p1]
    x2, y2 = [q[0] for q in p2], [q[1] for q in p2]
    if min(x1) > max(x2) + TOL or min(x2) > max(x1) + TOL or min(y1) > max(y2) + TOL or min(y2) > max(y1) + TOL:
        return False                  # caixas separadas (mais de TOL): nada em comum (J.7, latência)
    if any(segmentos_se_tocam(a, b, c, d) for a, b, c, d in _pares_proximos(_arestas(p1), _arestas(p2))):
        return True
    return (ponto_no_poligono(p1[0], p2) != FORA) or (ponto_no_poligono(p2[0], p1) != FORA)


def area_comum(p1: Sequence[Ponto], p2: Sequence[Ponto]) -> float:
    """Área (m²) do interior comum aos dois polígonos simples (interseção booleana, shapely); 0 quando só se tocam
    na borda ou não se tocam."""
    if not se_sobrepoem(p1, p2):
        return 0.0
    from shapely.geometry import Polygon
    a, b = Polygon([tuple(q) for q in p1]), Polygon([tuple(q) for q in p2])
    if not (a.is_valid and b.is_valid):
        a, b = a.buffer(0), b.buffer(0)
    return float(a.intersection(b).area)


def problemas_polilinha(pontos: Sequence[Ponto]) -> list[str]:
    """Eixo de viga: 2 pontos ou mais, sem trecho nulo, sem voltar sobre si e sem se cruzar."""
    if len(pontos) < 2:
        return ["eixo precisa de pelo menos 2 pontos"]
    if not all(math.isfinite(c) for p in pontos for c in p):
        return ["coordenada inválida"]
    for a, b in zip(pontos, pontos[1:]):
        if math.hypot(b[0] - a[0], b[1] - a[1]) <= TOL:
            return ["trecho de comprimento nulo"]
    for a, b, c in zip(pontos, pontos[1:], pontos[2:]):
        if distancia_ponto_segmento(c, a, b) <= TOL or distancia_ponto_segmento(a, b, c) <= TOL:
            return ["eixo volta sobre si mesmo"]
    trechos = list(zip(pontos, pontos[1:]))
    for i in range(len(trechos)):
        for j in range(i + 2, len(trechos)):
            if segmentos_se_tocam(*trechos[i], *trechos[j]):
                return ["eixo se cruza ou se encosta"]
    return []


def comprimento(pontos: Sequence[Ponto]) -> float:
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pontos, pontos[1:]))
