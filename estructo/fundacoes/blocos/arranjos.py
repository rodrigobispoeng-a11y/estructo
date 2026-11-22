"""P.12c: arranjos padrão de estacas e bloco padrão para a calculadora de bloco isolado. Sem Qt; m, kN, MPa.

Origem: FundaCalc (família EstructoCalc), `blocos/arranjos.py` (catálogo de arranjos e contorno do bloco), trazido
sem mudança de regra; só o fator do espaçamento entre eixos passou a parâmetro (critério `blocos_espacamento_min_d`,
padrão 3·D pela D-242; o FundaCalc usa 2,5·D) e a folga de borda vem do critério `blocos_folga_borda` (0,15 m).

Tipos de arranjo (coordenadas em relação ao centro do estaqueamento, x horizontal e y vertical na planta):
  filas       filas de cima para baixo, centradas em y; filas com o mesmo número de estacas ficam a e uma da
              outra (malha retangular); diferença ímpar, defasadas de e/2 a e·√3/2 (malha triangular, ex.: 1-2);
  defasadas   como filas, mas sempre a e (ex.: 2-3-2);
  quinconcio  colunas alternadas de 1 e 2 estacas a 45° (ex.: 2-1-2 = quadrado com estaca central);
  hexagono    6 estacas nos vértices de um hexágono regular de lado e;
  poligono    n = forma[0] estacas nos vértices de um polígono regular de lado e, um vértice em cima (D-481: o
              pentagonal de 5 estacas).
Contorno: sempre a D/2 + folga dos eixos; 3 estacas em triângulo com lados paralelos e cantos cortados pela bissetriz;
envoltória assimétrica (3-2) com o lado inclinado chanfrado; demais, retângulo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.geotecnia import ESPACAMENTO_MIN_D, FOLGA_BORDA

FILAS, DEFASADAS, QUINCONCIO, HEXAGONO, POLIGONO = "filas", "defasadas", "quinconcio", "hexagono", "poligono"


@dataclass(frozen=True)
class Arranjo:
    nome: str
    tipo: str
    forma: tuple[int, ...] = ()

    @property
    def n(self) -> int:
        return 6 if self.tipo == HEXAGONO else sum(self.forma)

    def coordenadas(self, diametro: float, fator: float = ESPACAMENTO_MIN_D) -> list[tuple[float, float]]:
        """Eixos das estacas (m) em relação ao centro, numerados de cima para baixo e da esquerda para a direita."""
        e = fator * diametro
        if self.tipo in (FILAS, DEFASADAS):
            pontos, y = [], 0.0
            for i, k in enumerate(self.forma):
                if i:
                    triangular = self.tipo == FILAS and (k - self.forma[i - 1]) % 2
                    y -= e * math.sqrt(3) / 2 if triangular else e
                pontos += [((j - (k - 1) / 2) * e, y) for j in range(k)]
        elif self.tipo == QUINCONCIO:
            a = e / math.sqrt(2)
            pontos = [(i * a, y) for i, k in enumerate(self.forma) for y in ((a, -a) if k == 2 else (0.0,))]
        elif self.tipo == POLIGONO:
            n = self.forma[0]
            r = e / (2 * math.sin(math.pi / n))
            pontos = [(r * math.cos(math.pi / 2 + 2 * math.pi * k / n), r * math.sin(math.pi / 2 + 2 * math.pi * k / n))
                      for k in range(n)]
        else:
            pontos = [(e * math.cos(math.radians(g)), e * math.sin(math.radians(g))) for g in range(0, 360, 60)]
        return sorted(_centrar(pontos), key=lambda p: (-p[1], p[0]))


CATALOGO: dict[int, tuple[Arranjo, ...]] = {
    1: (Arranjo("1 estaca", FILAS, (1,)),),
    2: (Arranjo("2 em linha", FILAS, (2,)),),
    3: (Arranjo("Triangular", FILAS, (1, 2)), Arranjo("3 em linha", FILAS, (3,))),
    4: (Arranjo("Quadrado 2 × 2", FILAS, (2, 2)),),
    5: (Arranjo("Quadrado com estaca central", QUINCONCIO, (2, 1, 2)), Arranjo("3-2", FILAS, (3, 2)),
        Arranjo("Pentágono", POLIGONO, (5,))),
    6: (Arranjo("2 × 3", FILAS, (3, 3)), Arranjo("Hexágono", HEXAGONO)),
    7: (Arranjo("2-3-2", DEFASADAS, (2, 3, 2)),),
    8: (Arranjo("3-2-3", DEFASADAS, (3, 2, 3)), Arranjo("2-1-2-1-2", QUINCONCIO, (2, 1, 2, 1, 2))),
    9: (Arranjo("3 × 3", FILAS, (3, 3, 3)),),
    10: (Arranjo("3-4-3", DEFASADAS, (3, 4, 3)),),
    11: (Arranjo("4-3-4", DEFASADAS, (4, 3, 4)),),
    12: (Arranjo("3 × 4", FILAS, (4, 4, 4)),),
    # 13 a 24 (Eng. Rodrigo, 22/11/2026: catálogo do TQS até 24 estacas). Com modelo do escritório: 20 (B8+B9 da
    # 006, 5-5-5-5) e 24 (B6, 6-6-6-6). Os demais sem modelo, D-482 (hipótese): o TQS chama os de 7 a 24 de blocos
    # retangulares; grade quando o número fecha num retângulo de 3 ou 4 filas, senão filas alternadas a e de n e
    # n ± 1 estacas, como o 3-4-3 e o 4-3-4 (B13 da 007). O 3-4-5-4-3 «não é usual, não é padrão do TQS» (Eng.
    # Rodrigo, 22/11/2026): 19 = 6-7-6.
    13: (Arranjo("4-5-4", DEFASADAS, (4, 5, 4)),),
    14: (Arranjo("5-4-5", DEFASADAS, (5, 4, 5)),),
    15: (Arranjo("3 × 5", FILAS, (5, 5, 5)),),
    16: (Arranjo("4 × 4", FILAS, (4, 4, 4, 4)),),
    17: (Arranjo("3-4-3-4-3", DEFASADAS, (3, 4, 3, 4, 3)),),
    18: (Arranjo("3 × 6", FILAS, (6, 6, 6)),),
    19: (Arranjo("6-7-6", DEFASADAS, (6, 7, 6)),),
    20: (Arranjo("4 × 5", FILAS, (5, 5, 5, 5)),),
    21: (Arranjo("3 × 7", FILAS, (7, 7, 7)),),
    22: (Arranjo("4-5-4-5-4", DEFASADAS, (4, 5, 4, 5, 4)),),
    23: (Arranjo("5-4-5-4-5", DEFASADAS, (5, 4, 5, 4, 5)),),
    24: (Arranjo("4 × 6", FILAS, (6, 6, 6, 6)),),
}

def contorno(pontos, diametro: float, folga: float = FOLGA_BORDA) -> list[tuple[float, float]]:
    """Contorno do bloco (anti-horário) a D/2 + folga dos eixos (regras no cabeçalho)."""
    c = diametro / 2 + folga
    env = _envoltoria(pontos)
    if len(env) == 3:
        retas = []                                   # nx·x + ny·y = d, normal para fora
        gx, gy = sum(p[0] for p in env) / 3, sum(p[1] for p in env) / 3
        for i in range(3):
            (ax, ay), (bx, by) = env[i], env[(i + 1) % 3]
            comp = math.hypot(bx - ax, by - ay)
            nx, ny = (by - ay) / comp, -(bx - ax) / comp
            retas.append((nx, ny, nx * ax + ny * ay + c))
            ux, uy = bx - gx, by - gy
            cu = math.hypot(ux, uy)
            retas.append((ux / cu, uy / cu, ux / cu * bx + uy / cu * by + c))
        vert = []
        for (a1, b1, d1), (a2, b2, d2) in zip(retas, retas[1:] + retas[:1]):
            det = a1 * b2 - a2 * b1
            vert.append(((d1 * b2 - d2 * b1) / det, (a1 * d2 - a2 * d1) / det))
        return vert
    xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
    poli = [(min(xs) - c, min(ys) - c), (max(xs) + c, min(ys) - c), (max(xs) + c, max(ys) + c),
            (min(xs) - c, max(ys) + c)]
    gx, gy = sum(p[0] for p in env) / len(env), sum(p[1] for p in env) / len(env)
    simetrica = all(any(math.hypot(2 * gx - x - u, 2 * gy - y - v) < 1e-6 for u, v in env) for x, y in env)
    lados = [math.hypot(env[(i + 1) % len(env)][0] - env[i][0], env[(i + 1) % len(env)][1] - env[i][1])
             for i in range(len(env))]
    if len(env) >= 5 and len(env) == len(set(pontos)) and not simetrica and max(lados) - min(lados) < 1e-6:
        # polígono regular de estacas sem simetria central (pentágono): faces regulares, cada lado paralelo ao das
        # estacas a D/2 + folga (pedido do Eng. Rodrigo, 22/11/2026, D-481); os cantos ficam mais longe que a folga
        retas = []
        for i in range(len(env)):
            (ax, ay), (bx, by) = env[i], env[(i + 1) % len(env)]
            nx, ny = (by - ay) / lados[i], -(bx - ax) / lados[i]
            retas.append((nx, ny, nx * ax + ny * ay + c))
        vert = []
        for (a1, b1, d1), (a2, b2, d2) in zip(retas[-1:] + retas[:-1], retas):
            det = a1 * b2 - a2 * b1
            vert.append(((d1 * b2 - d2 * b1) / det, (a1 * d2 - a2 * d1) / det))
        return vert
    for i in range(len(env) if len(env) > 3 and not simetrica else 0):
        (ax, ay), (bx, by) = env[i], env[(i + 1) % len(env)]
        comp = math.hypot(bx - ax, by - ay)
        nx, ny = (by - ay) / comp, -(bx - ax) / comp
        if abs(nx) > 1e-9 and abs(ny) > 1e-9:
            poli = _cortar(poli, nx, ny, nx * ax + ny * ay + c)
    return poli


def bloco_padrao(arranjo: Arranjo, diametro: float, altura: float, pilar_bx: float, pilar_by: float,
                 fator: float = ESPACAMENTO_MIN_D, folga: float = FOLGA_BORDA, embutimento: float = 0.05,
                 fck: float = 25.0, fyk: float = 500.0, cobrimento: float = 0.05,
                 adm_compressao: float | None = None, adm_tracao: float | None = None, id_: str = "B1") -> Bloco:
    """Bloco do arranjo com um pilar retangular no centro do estaqueamento (origem do bloco)."""
    pts = arranjo.coordenadas(diametro, fator)
    est = tuple(Estaca(f"E{i}", x, y, diametro, adm_compressao=adm_compressao, adm_tracao=adm_tracao)
                for i, (x, y) in enumerate(pts, 1))
    return Bloco(id_, tuple(contorno(pts, diametro, folga)), altura, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(pilar_bx, pilar_by)),), embutimento=embutimento, fck=fck,
                 fyk=fyk, cobrimento=cobrimento)


def _envoltoria(pontos):
    pts = sorted(set(pontos))
    if len(pts) < 3:
        return pts
    giro = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    baixo, cima = [], []
    for p in pts:
        while len(baixo) >= 2 and giro(baixo[-2], baixo[-1], p) <= 1e-9:
            baixo.pop()
        baixo.append(p)
    for p in reversed(pts):
        while len(cima) >= 2 and giro(cima[-2], cima[-1], p) <= 1e-9:
            cima.pop()
        cima.append(p)
    return baixo[:-1] + cima[:-1]


def _cortar(poli, nx, ny, d):
    saida = []
    for i, p in enumerate(poli):
        q = poli[(i + 1) % len(poli)]
        fp, fq = nx * p[0] + ny * p[1] - d, nx * q[0] + ny * q[1] - d
        if fp <= 1e-12:
            saida.append(p)
        if (fp < -1e-12 < fq) or (fq < -1e-12 < fp):
            t = fp / (fp - fq)
            saida.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return saida


def _centrar(pontos):
    xc = sum(p[0] for p in pontos) / len(pontos)
    yc = sum(p[1] for p in pontos) / len(pontos)
    limpar = lambda v: 0.0 if round(v, 9) == 0 else round(v, 9)
    return [(limpar(x - xc), limpar(y - yc)) for x, y in pontos]
