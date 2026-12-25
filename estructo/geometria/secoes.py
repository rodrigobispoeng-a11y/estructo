"""Propriedades geométricas de seções paramétricas (C.5). Unidades: m, m², m⁴. Sem Qt.

Eixos locais: y horizontal (largura), z vertical (altura), origem no canto superior esquerdo do
retângulo envolvente; z cresce para baixo. Iy é o momento de inércia em relação ao eixo
horizontal que passa pelo centroide (flexão no plano vertical, "inércia da viga"), Iz em relação
ao eixo vertical, Iyz o produto de inércia.

Área, centroide e inércias: fórmulas de polígono (teorema de Green), exatas para contornos
retos (Gere & Goodno, Mecânica dos Materiais, apêndice de propriedades de áreas planas).
Torção (constante de Saint-Venant J):
- retângulo: J = a·b³·[1/3 − 0,21·(b/a)·(1 − b⁴/(12·a⁴))], a ≥ b (Young & Budynas, Roark's
  Formulas for Stress and Strain, 7ª ed., tabela 10.7, caso 4), erro < 1 % frente à solução exata;
- círculo: J = π·d⁴/32 (exata);
- T e L: soma dos retângulos componentes (aproximação usual para seções abertas compostas,
  Roark tabela 10.7, caso 26), marcada como aproximada na origem.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

FORMAS = ("retangular", "T", "L", "circular")
PARAMETROS = {
    "retangular": ("b", "h"),
    "T": ("bw", "h", "bf", "hf"),
    "L": ("bw", "h", "bf", "hf"),
    "circular": ("d",),
}
ROTULOS = {"b": "Largura b", "h": "Altura h", "bw": "Largura da alma bw", "bf": "Largura da mesa bf",
           "hf": "Espessura da mesa hf", "d": "Diâmetro d"}
PADROES = {
    "retangular": {"b": 0.20, "h": 0.60},
    "T": {"bw": 0.20, "h": 0.60, "bf": 0.80, "hf": 0.10},
    "L": {"bw": 0.20, "h": 0.60, "bf": 0.50, "hf": 0.10},
    "circular": {"d": 0.40},
}


class SecaoInvalida(ValueError):
    def __init__(self, mensagem: str, parametro: str = "") -> None:
        super().__init__(mensagem)
        self.parametro = parametro


@dataclass(frozen=True)
class Propriedades:
    area: float          # m²
    yc: float            # m, centroide a partir da esquerda
    zc: float            # m, centroide a partir do topo
    iy: float            # m⁴
    iz: float            # m⁴
    iyz: float           # m⁴
    j: float             # m⁴
    j_aproximado: bool


def j_retangulo(lado1: float, lado2: float) -> float:
    a, b = max(lado1, lado2), min(lado1, lado2)
    return a * b ** 3 * (1.0 / 3.0 - 0.21 * (b / a) * (1.0 - b ** 4 / (12.0 * a ** 4)))


def contorno(forma: str, p: dict[str, float]) -> list[tuple[float, float]]:
    """Vértices (y, z) no sentido horário visto com z para baixo; None para círculo."""
    validar_parametros(forma, p)
    if forma == "retangular":
        b, h = p["b"], p["h"]
        return [(0, 0), (b, 0), (b, h), (0, h)]
    if forma == "T":
        bw, h, bf, hf = p["bw"], p["h"], p["bf"], p["hf"]
        e = (bf - bw) / 2.0
        return [(0, 0), (bf, 0), (bf, hf), (e + bw, hf), (e + bw, h), (e, h), (e, hf), (0, hf)]
    if forma == "L":
        bw, h, bf, hf = p["bw"], p["h"], p["bf"], p["hf"]
        return [(0, 0), (bf, 0), (bf, hf), (bw, hf), (bw, h), (0, h)]
    raise SecaoInvalida(f"forma sem contorno poligonal: {forma}")


def validar_parametros(forma: str, p: dict[str, float]) -> None:
    if forma not in FORMAS:
        raise SecaoInvalida(f"forma desconhecida: {forma}")
    faltando = [k for k in PARAMETROS[forma] if k not in p]
    if faltando:
        raise SecaoInvalida(f"faltam parâmetros: {', '.join(faltando)}")
    for k in PARAMETROS[forma]:
        if not (isinstance(p[k], (int, float)) and math.isfinite(p[k]) and p[k] > 0):
            raise SecaoInvalida(f"{ROTULOS[k]} deve ser maior que zero", k)
    if forma in ("T", "L"):
        if p["bf"] <= p["bw"]:
            raise SecaoInvalida("a mesa (bf) deve ser mais larga que a alma (bw)", "bf")
        if p["hf"] >= p["h"]:
            raise SecaoInvalida("a mesa (hf) deve ser mais fina que a altura total (h)", "hf")


def _poligono(v: list[tuple[float, float]]) -> tuple[float, float, float, float, float, float]:
    """A, yc, zc e inércias centroidais de um polígono simples (fórmulas de Green)."""
    a = sy = sz = iyy = izz = iyz = 0.0
    n = len(v)
    for i in range(n):
        y0, z0 = v[i]
        y1, z1 = v[(i + 1) % n]
        c = y0 * z1 - y1 * z0
        a += c
        sy += (y0 + y1) * c
        sz += (z0 + z1) * c
        izz += (y0 * y0 + y0 * y1 + y1 * y1) * c      # ∫ y² dA
        iyy += (z0 * z0 + z0 * z1 + z1 * z1) * c      # ∫ z² dA
        iyz += (y0 * z1 + 2 * y0 * z0 + 2 * y1 * z1 + y1 * z0) * c
    a /= 2.0
    sinal = 1.0 if a > 0 else -1.0
    a = abs(a)
    yc, zc = sinal * sy / (6.0 * a), sinal * sz / (6.0 * a)
    iyy, izz, iyz = sinal * iyy / 12.0, sinal * izz / 12.0, sinal * iyz / 24.0
    return a, yc, zc, iyy - a * zc * zc, izz - a * yc * yc, iyz - a * yc * zc


def propriedades(forma: str, p: dict[str, float]) -> Propriedades:
    validar_parametros(forma, p)
    if forma == "circular":
        d = p["d"]
        i = math.pi * d ** 4 / 64.0
        return Propriedades(math.pi * d * d / 4.0, d / 2.0, d / 2.0, i, i, 0.0, math.pi * d ** 4 / 32.0, False)
    a, yc, zc, iy, iz, iyz = _poligono(contorno(forma, p))
    if forma == "retangular":
        j, aproximado = j_retangulo(p["b"], p["h"]), False
    else:
        j = j_retangulo(p["bf"], p["hf"]) + j_retangulo(p["bw"], p["h"] - p["hf"])
        aproximado = True
    return Propriedades(a, yc, zc, iy, iz, 0.0 if abs(iyz) < 1e-15 else iyz, j, aproximado)


def viga_com_mesas(bw: float, h: float, b_esq: float, hf_esq: float, b_dir: float, hf_dir: float,
                   b_esq_inf: float = 0.0, b_dir_inf: float = 0.0, hf_inf: float = 0.0) -> Propriedades:
    """Viga com mesa colaborante de cada lado (P11, K.2b): alma bw × h e abas de largura b_esq e b_dir (fora da alma)
    e espessuras hf_esq e hf_dir, todas com o topo no topo da alma. Aba de largura 0 não existe. yc a partir da ponta da
    aba esquerda mais larga. D-3151: abas de baixo b_esq_inf e b_dir_inf, de espessura hf_inf, com o fundo no fundo da
    alma (viga invertida). Área e inércias pelo polígono (Green, como `propriedades`); J pela soma dos retângulos (alma inteira
    e cada aba fora dela; Roark, tabela 10.7, caso 26), aproximado."""
    for nome, v in (("bw", bw), ("h", h)):
        if not (math.isfinite(v) and v > 0):
            raise SecaoInvalida(f"{ROTULOS[nome]} deve ser maior que zero", nome)
    abas = []
    for b, hf in ((b_esq, hf_esq), (b_dir, hf_dir)):
        if b < 0 or hf < 0 or (b > 0 and not 0 < hf < h):
            raise SecaoInvalida("aba da mesa inválida (largura ≥ 0 e espessura entre 0 e h)", "hf")
        abas.append((b, hf) if b > 0 else (0.0, 0.0))
    (be, he), (bd, hd) = abas
    inferiores = [(b, hf_inf) for b in (b_esq_inf, b_dir_inf) if b > 0]
    if inferiores and not (0 < hf_inf and hf_inf + max(he, hd) < h) or min(b_esq_inf, b_dir_inf) < 0:
        raise SecaoInvalida("mesa inferior inválida (não cabe na altura com a de cima)", "hf")
    if be == 0 and bd == 0 and not inferiores:
        p = propriedades("retangular", {"b": bw, "h": h})
        return p
    x0 = max(be, b_esq_inf)                             # face esquerda da alma
    x1, zi = x0 + bw, h - hf_inf
    v = [(x0 - be, 0.0), (x1 + bd, 0.0), (x1 + bd, hd), (x1, hd), (x1, zi), (x1 + b_dir_inf, zi), (x1 + b_dir_inf, h),
         (x0 - b_esq_inf, h), (x0 - b_esq_inf, zi), (x0, zi), (x0, he), (x0 - be, he)]
    v = [q for k, q in enumerate(v) if k == 0 or q != v[k - 1]]
    a, yc, zc, iy, iz, iyz = _poligono(v)
    j = j_retangulo(bw, h) + sum(j_retangulo(b, hf) for b, hf in [*abas, *inferiores] if b > 0)
    return Propriedades(a, yc, zc, iy, iz, 0.0 if abs(iyz) < 1e-15 else iyz, j, True)



def retangulos_ortogonais(vertices: list[tuple[float, float]], direcao: str) -> list[tuple[float, float]] | None:
    """Decomposição de um polígono ortogonal (lados paralelos aos eixos y e z) em retângulos por faixas na direção
    dada ("y": faixas horizontais, cortes em z; "z": faixas verticais, cortes em y), juntando os de mesma faixa
    transversal que se sucedem. Devolve [(lado1, lado2)] ou None se algum lado for inclinado."""
    v = [tuple(map(float, q)) for q in vertices]
    escala = max(max(abs(a) for q in v for a in q), 1e-9)
    for (y0, z0), (y1, z1) in zip(v, v[1:] + v[:1]):
        if abs(y1 - y0) > 1e-9 * escala and abs(z1 - z0) > 1e-9 * escala:
            return None
    k_corte, k_faixa = (1, 0) if direcao == "y" else (0, 1)
    cortes = sorted({round(q[k_corte], 12) for q in v})
    abertos: dict[tuple[float, float], list[float]] = {}     # intervalo na faixa → [início, fim] no corte
    saida = []
    for c0, c1 in zip(cortes, cortes[1:]):
        meio = (c0 + c1) / 2
        xs = []
        for a, b in zip(v, v[1:] + v[:1]):
            if (a[k_corte] - meio) * (b[k_corte] - meio) < 0 and abs(a[k_faixa] - b[k_faixa]) <= 1e-9 * escala:
                xs.append(a[k_faixa])
        xs.sort()
        intervalos = {(round(xs[i], 12), round(xs[i + 1], 12)) for i in range(0, len(xs) - 1, 2)}
        for chave in list(abertos):
            if chave not in intervalos:
                ini, fim = abertos.pop(chave)
                saida.append((chave[1] - chave[0], fim - ini))
        for chave in intervalos:
            if chave in abertos:
                abertos[chave][1] = c1
            else:
                abertos[chave] = [c0, c1]
    for chave, (ini, fim) in abertos.items():
        saida.append((chave[1] - chave[0], fim - ini))
    return saida


def propriedades_poligono(vertices: list[tuple[float, float]]) -> Propriedades:
    """Seção poligonal (pilar poligonal, K.2c), vértices (y, z) em eixos locais. Área, centroide e inércias exatas pelo
    polígono (Green). J pela regra da especificação (MODELO-ANALITICO 4.2): soma dos retângulos, cada um com o
    coeficiente de Saint-Venant da sua relação de lados (`j_retangulo`); o polígono tem de ser ortogonal, decomposto em
    faixas nas duas direções, e vale o menor dos dois J. Polígono com lado inclinado: J por integração numérica
    (`j_integracao_numerica`, K.2e5a, D-180), não aproximado."""
    if len(vertices) < 3:
        raise SecaoInvalida("polígono com menos de 3 vértices")
    a, yc, zc, iy, iz, iyz = _poligono([tuple(map(float, v)) for v in vertices])
    if a <= 1e-12:
        raise SecaoInvalida("polígono sem área")
    decomposicoes = [retangulos_ortogonais(vertices, d) for d in ("y", "z")]
    if decomposicoes[0] is None:                 # K.2e5a: lado inclinado, J por integração numérica (D-180)
        j = j_integracao_numerica(vertices)
        return Propriedades(a, yc, zc, iy, iz, 0.0 if abs(iyz) <= 1e-12 * (iy + iz) else iyz, j, False)
    j = min(sum(j_retangulo(l1, l2) for l1, l2 in r) for r in decomposicoes)
    unico = len(decomposicoes[0]) == 1
    return Propriedades(a, yc, zc, iy, iz, 0.0 if abs(iyz) <= 1e-12 * (iy + iz) else iyz, j, not unico)


# --- K.2e5a: torção de seção poligonal qualquer por integração numérica ------------------------------------------------
def _triangular(v: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Triangulação de polígono simples por remoção de orelhas (vértices em sentido anti-horário)."""
    idx = list(range(len(v)))
    tri = []

    def cruz(a, b, c):
        return (v[b][0] - v[a][0]) * (v[c][1] - v[a][1]) - (v[b][1] - v[a][1]) * (v[c][0] - v[a][0])

    def dentro(p, a, b, c):
        return cruz(a, b, p) >= -1e-15 and cruz(b, c, p) >= -1e-15 and cruz(c, a, p) >= -1e-15

    guarda = 0
    while len(idx) > 3:
        n = len(idx)
        for k in range(n):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % n]
            if cruz(a, b, c) <= 1e-15:
                continue                                    # vértice reflexo ou alinhado
            if any(dentro(p, a, b, c) for p in idx if p not in (a, b, c)):
                continue
            tri.append((a, b, c))
            idx.pop(k)
            break
        else:
            guarda += 1
            if guarda > 1:
                raise SecaoInvalida("polígono não simples: triangulação impossível")
            idx = [i for k, i in enumerate(idx) if abs(cruz(idx[k - 1], i, idx[(k + 1) % len(idx)])) > 1e-15]
    tri.append(tuple(idx))
    return tri


def _refinar(nos: list[tuple[float, float]], tri: list[tuple[int, int, int]]):
    """Cada triângulo em quatro, pelos pontos médios dos lados (a malha segue o contorno exato)."""
    meio: dict[tuple[int, int], int] = {}

    def m(a, b):
        chave = (a, b) if a < b else (b, a)
        if chave not in meio:
            nos.append(((nos[a][0] + nos[b][0]) / 2, (nos[a][1] + nos[b][1]) / 2))
            meio[chave] = len(nos) - 1
        return meio[chave]

    novos = []
    for a, b, c in tri:
        ab, bc, ca = m(a, b), m(b, c), m(c, a)
        novos += [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
    return nos, novos


def _j_malha(nos, tri) -> float:
    """J = 2·∫φ dA, com −∇²φ = 2 na seção e φ = 0 no contorno (função de tensão de Prandtl; Timoshenko & Goodier,
    Theory of Elasticity, 3.ª ed., cap. 10), por elementos triangulares lineares e gradientes conjugados."""
    import numpy as np
    xy = np.asarray(nos)
    t = np.asarray(tri)
    x, y = xy[t, 0], xy[t, 1]
    b = np.stack([y[:, 1] - y[:, 2], y[:, 2] - y[:, 0], y[:, 0] - y[:, 1]], axis=1)
    c = np.stack([x[:, 2] - x[:, 1], x[:, 0] - x[:, 2], x[:, 1] - x[:, 0]], axis=1)
    area = 0.5 * (b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0])
    k = (b[:, :, None] * b[:, None, :] + c[:, :, None] * c[:, None, :]) / (4.0 * area[:, None, None])
    linhas = np.repeat(t, 3, axis=1).ravel()
    colunas = np.tile(t, (1, 3)).ravel()
    valores = k.ravel()
    n = len(nos)
    f = np.bincount(t.ravel(), weights=np.repeat(2.0 * area / 3.0, 3), minlength=n)
    arestas: dict[tuple[int, int], int] = {}
    for a_, b_, c_ in tri:
        for p, q in ((a_, b_), (b_, c_), (c_, a_)):
            chave = (p, q) if p < q else (q, p)
            arestas[chave] = arestas.get(chave, 0) + 1
    livre = np.ones(n, dtype=bool)
    for (p, q), cont in arestas.items():
        if cont == 1:
            livre[p] = livre[q] = False                     # nó do contorno: φ = 0
    mascara = livre[linhas] & livre[colunas]
    linhas, colunas, valores = linhas[mascara], colunas[mascara], valores[mascara]
    diag = np.bincount(linhas[linhas == colunas], weights=valores[linhas == colunas], minlength=n)

    def mult(u):
        return np.bincount(linhas, weights=valores * u[colunas], minlength=n)

    phi = np.zeros(n)
    r = np.where(livre, f, 0.0)
    m_inv = np.where(livre & (diag > 0), 1.0 / np.where(diag > 0, diag, 1.0), 0.0)
    z = m_inv * r
    p = z.copy()
    rz = r @ z
    alvo = 1e-24 * max(f @ f, 1e-300)
    for _ in range(10 * n):
        if r @ r <= alvo:
            break
        ap = mult(p)
        pap = p @ ap
        if not pap > 0.0:                                   # matriz não positiva: polígono inválido
            break
        alfa = rz / pap
        phi += alfa * p
        r -= alfa * ap
        z = m_inv * r
        rz_novo = r @ z
        p = z + (rz_novo / rz) * p
        rz = rz_novo
    j = float(f @ phi)
    if not math.isfinite(j) or r @ r > 1e-12 * max(f @ f, 1e-300) or j <= 0.0:
        raise SecaoInvalida("torção numérica sem convergência (polígono com lados cruzados?)")
    return j                                   # f = ∫2·N dA, logo f·φ = 2·∫φ dA


# Desempenho do processamento global (28/11/2026): o J de um mesmo polígono era refeito a cada geração do pórtico e de
# cada grelha (mola P1 e mesas do pórtico), 26 % do pórtico e vigas da OBRA-5. A conta é determinística, então
# o valor guardado é o mesmo, bit a bit; a chave são os vértices exatos (floats) e o número de triângulos.
_J_CALCULADOS: dict[tuple, float] = {}
_J_LIMITE = 4096                                  # polígonos distintos guardados (um edifício tem dezenas)


def j_integracao_numerica(vertices: list[tuple[float, float]], triangulos: int = 4000) -> float:
    """Constante de torção de Saint-Venant de um polígono simples qualquer (ver `_j_integracao_numerica`), guardada
    por polígono: o mesmo polígono devolve o mesmo float sem refazer a malha."""
    chave = (tuple((float(q[0]), float(q[1])) for q in vertices), int(triangulos))
    j = _J_CALCULADOS.get(chave)
    if j is None:
        j = _j_integracao_numerica(vertices, triangulos)
        if len(_J_CALCULADOS) >= _J_LIMITE:
            _J_CALCULADOS.clear()
        _J_CALCULADOS[chave] = j
    return j


def _j_integracao_numerica(vertices: list[tuple[float, float]], triangulos: int = 4000) -> float:
    """Constante de torção de Saint-Venant de um polígono simples qualquer (K.2e5a, MODELO-ANALITICO 4.2, fonte
    "integracao_numerica"). Malha: triangulação do polígono refinada até ter ao menos `triangulos` triângulos;
    extrapolação de Richardson entre
    os dois últimos níveis (o erro de J dos elementos lineares cai com h², Strang & Fix, An Analysis of the Finite
    Element Method, cap. 3): J ≈ (4·J_fino − J_grosso) / 3. Em polígono côncavo o canto reentrante baixa a convergência
    (≈ h^(4/3)) e o erro sobe para cerca de 0,3 % (D-180). Polígono com lados cruzados: SecaoInvalida."""
    v = [tuple(map(float, q)) for q in vertices]
    if len(v) > 1 and math.dist(v[0], v[-1]) < 1e-12:
        v = v[:-1]
    if len(v) < 3:
        raise SecaoInvalida("polígono com menos de 3 vértices")
    if _poligono(v)[0] <= 1e-12:
        raise SecaoInvalida("polígono sem área")
    soma = sum(v[i][0] * v[(i + 1) % len(v)][1] - v[(i + 1) % len(v)][0] * v[i][1] for i in range(len(v)))
    if soma < 0:
        v = v[::-1]
    escala = max(max(abs(q[0]), abs(q[1])) for q in v)
    cx, cy = sum(q[0] for q in v) / len(v), sum(q[1] for q in v) / len(v)
    nos = [((q[0] - cx) / escala, (q[1] - cy) / escala) for q in v]      # adimensional: J escala com L⁴
    tri = _triangular(nos)
    while 4 * len(tri) < triangulos or len(tri) < 64:
        nos, tri = _refinar(nos, tri)
    grosso = _j_malha(list(nos), tri)
    nos, tri = _refinar(nos, tri)
    return (4.0 * _j_malha(nos, tri) - grosso) / 3.0 * escala ** 4
