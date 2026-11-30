"""Validação geométrica do alinhamento em planta (item 2.5) — funções puras, sem Streamlit e sem
importar o resto do pacote (é chamado por murocalc.project.validate).

ERRO (o projeto é rejeitado por `project.validate`, inclusive ao abrir arquivo antigo):
- dois trechos que se cruzam, se tocam ou se sobrepõem — o muro não pode se atravessar.
  Pares NÃO adjacentes (na polilinha fechada o último e o primeiro são adjacentes) são testados
  com SEGMENTS-INTERSECT (Cormen, Leiserson, Rivest e Stein, "Introduction to Algorithms", 3ª ed.,
  seção 33.1): orientação pelo produto vetorial, com os casos colineares (sobreposição e toque
  em ponto) resolvidos por ON-SEGMENT. Pares adjacentes compartilham o vértice comum, o que é
  normal; só contam se um trecho volta por cima do outro (colineares e com ângulo de 0° no
  vértice — sobreposição);
- comprimento nulo: já tratado em project.validate (MIN_SEGMENT_LENGTH).

AVISOS (não impedem nada; ver murocalc.planta.avisos_planta e docs/DUVIDAS.md D-21):
- ângulo do canto menor que o limite do projeto (critério `acute_angle_min` dos trechos, padrão
  ANGULO_AGUDO_MIN = 30°, editável em Critérios — decisão do engenheiro em 2026-10-22, D-21):
  emenda em meia-esquadria longa e frágil;
- trecho mais curto que a largura B da base.

Ângulo do canto (`angulo_canto`): ângulo entre os dois trechos que chegam ao vértice, de 0° a
180°. Na polilinha aberta é o próprio ângulo mostrado (D-18); na fechada o ângulo mostrado é o
interno do polígono, que passa de 180° no vértice côncavo, e o canto é min(interno, 360° −
interno) — o canto agudo pode estar do lado de fora do polígono.
"""
from __future__ import annotations

# Tolerância de distância (m) para colinearidade/ponto sobre segmento: as coordenadas vêm com
# 1 mm (ímã) ou digitadas; 1e-9 m só absorve o arredondamento do ponto flutuante.
TOL = 1e-9

# Limite PADRÃO do aviso de ângulo agudo (graus) — docs/DUVIDAS.md D-21. O valor usado é o
# critério `acute_angle_min` dos trechos (murocalc.project.new_criteria; editável em Critérios,
# decisão do engenheiro em 2026-10-22); esta constante é o padrão e o valor quando nenhum limite
# é passado. Com θ = 30° a emenda em meia-esquadria tem 1/sen(θ/2) = 3,9 vezes a espessura.
ANGULO_AGUDO_MIN = 30.


def _cruz(p, q, r):
    """(q − p) × (r − p): > 0 se r está à esquerda de p→q (giro anti-horário)."""
    return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])


def orientacao(p, q, r):
    """+1 se p, q, r giram no sentido anti-horário, −1 se horário, 0 se colineares (distância de r
    à reta pq até TOL). Cormen et al., seção 33.1 (produto vetorial)."""
    d = _cruz(p, q, r)
    escala = max(abs(q[0] - p[0]), abs(q[1] - p[1]), abs(r[0] - p[0]), abs(r[1] - p[1]), 1.)
    if abs(d) <= TOL * escala:
        return 0
    return 1 if d > 0 else -1


def no_segmento(p, q, r):
    """r (colinear com pq) está dentro do retângulo de p e q — ON-SEGMENT de Cormen et al."""
    return (min(p[0], q[0]) - TOL <= r[0] <= max(p[0], q[0]) + TOL
            and min(p[1], q[1]) - TOL <= r[1] <= max(p[1], q[1]) + TOL)


def segmentos_se_intersectam(p1, p2, p3, p4) -> bool:
    """SEGMENTS-INTERSECT (Cormen et al., 3ª ed., seção 33.1): True se os segmentos fechados p1p2 e
    p3p4 têm algum ponto comum (cruzamento, toque em ponto ou sobreposição colinear)."""
    d1 = orientacao(p3, p4, p1)
    d2 = orientacao(p3, p4, p2)
    d3 = orientacao(p1, p2, p3)
    d4 = orientacao(p1, p2, p4)
    if d1 * d2 < 0 and d3 * d4 < 0:
        return True
    return ((d1 == 0 and no_segmento(p3, p4, p1)) or (d2 == 0 and no_segmento(p3, p4, p2))
            or (d3 == 0 and no_segmento(p1, p2, p3)) or (d4 == 0 and no_segmento(p1, p2, p4)))


def _dobra(a, b, c) -> bool:
    """Trechos adjacentes a→b e b→c se sobrepõem: colineares e c volta para o lado de a (ângulo
    de 0° em b; produto escalar (a − b)·(c − b) > 0)."""
    if orientacao(a, b, c) != 0:
        return False
    return (a[0] - b[0]) * (c[0] - b[0]) + (a[1] - b[1]) * (c[1] - b[1]) > 0


def cruzamentos(vertices, fechada) -> list[tuple[int, int]]:
    """Pares (i, j), i < j, de trechos que se cruzam/tocam/sobrepõem (índices dos trechos; o trecho
    i liga o vértice i ao i+1, e o último da fechada liga V(n−1) a V0). `vertices` = [(x, y), ...]
    ou [{'x', 'y'}, ...]. Pares adjacentes só contam na sobreposição (ângulo de 0°).
    Os segmentos são ordenados pelo x mínimo e só pares com faixas de x sobrepostas são testados
    (varredura simples; n ≤ 500)."""
    v = [(q['x'], q['y']) if isinstance(q, dict) else (q[0], q[1]) for q in vertices]
    n = len(v)
    m = n if fechada else n - 1
    if m < 2:
        return []
    seg = [(v[i], v[(i + 1) % n]) for i in range(m)]

    def adjacentes(i, j):
        return j == i + 1 or (fechada and i == 0 and j == m - 1)

    saida = set()
    for i in range(m - 1 if not fechada else m):     # sobreposição de adjacentes (dobra em 0°)
        j = i + 1
        if j >= m:
            if not fechada or m < 3:
                continue
            j = 0
        a, b = seg[i]
        c = seg[j][1]
        if _dobra(a, b, c):
            saida.add((min(i, j), max(i, j)))
    ordem = sorted(range(m), key=lambda k: min(seg[k][0][0], seg[k][1][0]))
    for pos, i in enumerate(ordem):
        (ax, ay), (bx, by) = seg[i]
        x1 = max(ax, bx) + TOL
        y0, y1 = min(ay, by) - TOL, max(ay, by) + TOL
        for j in ordem[pos + 1:]:
            (cx, cy), (dx, dy) = seg[j]
            if min(cx, dx) > x1:
                break
            if max(cy, dy) < y0 or min(cy, dy) > y1:
                continue
            a, b = (i, j) if i < j else (j, i)
            if adjacentes(a, b) or (a, b) in saida:
                continue
            if segmentos_se_intersectam(seg[i][0], seg[i][1], seg[j][0], seg[j][1]):
                saida.add((a, b))
    return sorted(saida)


def mensagem_cruzamentos(pares, nomes, fechada=False, vertices=None) -> str:
    """Mensagem de erro em português que nomeia os trechos do primeiro par (e quantos mais). Na
    aberta com a última ponta sobre a primeira, sugere fechar a polilinha."""
    m = len(nomes)
    i, j = pares[0]
    adj = j == i + 1 or (fechada and i == 0 and j == m - 1)
    if adj:
        texto = (f'Os trechos {nomes[i]} e {nomes[j]} se sobrepõem (um volta por cima do outro, '
                 f'ângulo de 0°): o muro não pode se atravessar.')
    else:
        texto = (f'Os trechos {nomes[i]} e {nomes[j]} se cruzam ou se tocam: o muro não pode se '
                 f'atravessar. Mova um vértice para desfazer o cruzamento')
        v = [(q['x'], q['y']) if isinstance(q, dict) else tuple(q) for q in (vertices or [])]
        if (not fechada and i == 0 and j == m - 1 and len(v) > 2
                and abs(v[0][0] - v[-1][0]) <= TOL and abs(v[0][1] - v[-1][1]) <= TOL):
            texto += ' (se a intenção é ligar as pontas, use "Fechar polilinha")'
        texto += '.'
    if len(pares) > 1:
        resto = len(pares) - 1
        texto += f' Há mais {resto} {"par" if resto == 1 else "pares"} de trechos nessa situação.'
    return texto


def validar_cruzamentos(vertices, fechada, nomes) -> None:
    """ValueError com a mensagem se algum par de trechos se cruza/toca/sobrepõe."""
    pares = cruzamentos(vertices, fechada)
    if pares:
        raise ValueError(mensagem_cruzamentos(pares, nomes, fechada, vertices))


def angulo_canto(angulo):
    """Ângulo do canto (0° a 180°) a partir do ângulo mostrado no vértice (D-18): na fechada o
    interno pode passar de 180°; o canto é min(a, 360° − a). None (ponta da aberta) -> None."""
    if angulo is None:
        return None
    return min(angulo, 360. - angulo)


def angulo_agudo(angulo, limite=ANGULO_AGUDO_MIN) -> bool:
    """True se o canto é mais agudo que `limite` (graus; estritamente menor). Padrão:
    ANGULO_AGUDO_MIN; o projeto usa o limite do vértice (murocalc.planta.limites_agudos)."""
    c = angulo_canto(angulo)
    return c is not None and limite is not None and c < limite
