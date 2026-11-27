"""Lance isolado: comprimento equivalente, esbeltez, dispensa da 2ª ordem local e momentos mínimos (U.5).

NBR 6118:2023 com a Emenda 1:2026: 15.6 (ℓe), 15.8.1 (λ ≤ 200 e γn1), 15.8.2 (λ1 e αb), 15.8.3 (fluência
para λ > 90 e método geral para λ > 140) e 11.3.3.4.3 (M1d,mín e envoltória mínima de 1ª ordem).

Direção: tudo é por direção de flexão. Para o momento Mx (vetor ao longo de x, compressão do lado +y, mesma
convenção do núcleo de seção), a altura h é a dimensão da seção ao longo de y e o raio de giração vem de Ixx.
Unidades: kN, m, kN·m, kPa.
Matriz normativa (VI.2): NBR 6118:2023, itens 11.3.3.4.3, 15.8.1, 15.8.2, 15.8.3.1 e 15.8.3.2.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

LAMBDA_MAX = 200.0              # 15.8.1 (Emenda 1:2026)
LAMBDA_FLUENCIA = 90.0          # 15.8.3.1: fluência obrigatória acima
LAMBDA_METODO_GERAL = 140.0     # 15.8.3.2: método geral obrigatório acima; γn1 acima (15.8.1)


def comprimento_equivalente(l0: float, h: float, l_eixos: float, balanco: bool = False) -> float:
    """ℓe (15.6): menor entre ℓ0 + h e ℓ; pilar engastado na base e livre no topo: 2ℓ (15.8.2), com ℓ do eixo
    do elemento da base até o topo livre do pilar."""
    if balanco:
        return 2.0 * l_eixos
    return min(l0 + h, l_eixos)


def raio_de_giracao(inercia: float, area: float) -> float:
    """i = √(I/A), com I em relação ao eixo centroidal da flexão considerada."""
    return math.sqrt(inercia / area)


M1D_MIN_COEF = (0.015, 0.03)    # 11.3.3.4.3: a (m) e b; os critérios só permitem valores maiores (U.10e)


def momento_minimo(nd: float, h: float, coef: tuple[float, float] = M1D_MIN_COEF) -> float:
    """M1d,mín = Nd·(a + b·h), h em m (11.3.3.4.3: a = 0,015 m e b = 0,03; `coef` maiores vêm dos critérios)."""
    a, b = coef
    if a < M1D_MIN_COEF[0] - 1e-12 or b < M1D_MIN_COEF[1] - 1e-12:
        raise ValueError("M1d,mín abaixo do da 11.3.3.4.3 (a ≥ 0,015 m e b ≥ 0,03)")
    return abs(nd) * (a + b * h)


def envoltoria_minima(m_xx: float, m_yy: float, n_pontos: int = 72) -> list[tuple[float, float]]:
    """Envoltória mínima elíptica de 1ª ordem da seção retangular (11.3.3.4.3, Figura 11.3):
    (Mx/M1d,mín,xx)² + (My/M1d,mín,yy)² = 1. Devolve pontos (Mx, My)."""
    return [(m_xx * math.cos(t), m_yy * math.sin(t))
            for t in (2.0 * math.pi * k / n_pontos for k in range(n_pontos))]


CASO_D_QUALQUER_EXTREMO = "qualquer_extremo"   # opção conservadora: um extremo abaixo do mínimo basta (D-227)
CASO_D_MAIOR_EXTREMO = "maior_extremo"         # padrão (D-227, leitura do TQS): só M_A abaixo do mínimo


def alfa_b(m_a: float, m_b: float, *, cargas_transversais: bool = False, balanco: bool = False,
           m_minimo: float = 0.0, caso_d: str = CASO_D_MAIOR_EXTREMO, altera_mb_tqs: bool = False) -> float:
    """αb da 15.8.2.

    `m_a` e `m_b` são os momentos de 1ª ordem nos extremos, com sinal no sentido do diagrama: mesmo sinal quando
    tracionam a mesma face (atenção: na convenção de extremidade de barra do solver a curvatura simples dá sinais
    opostos; a borda converte). M_A é o de maior valor absoluto (a função ordena). Casos b), c) e d) dão 1,0.
    Caso d), momentos menores que o mínimo da 11.3.3.4.3: o padrão é αb = 1 só quando o maior extremo (M_A) fica
    abaixo do mínimo, como o TQS V22 faz (D-227, respondida pelo caso D1-3 dos roteiros CT-D: com M_B abaixo e
    M_A acima do mínimo, αb sai da fórmula e o limite 0,40 se aplica); a leitura mais conservadora (qualquer
    extremo abaixo do mínimo) fica como opção.
    `altera_mb_tqs` (critério opcional de paridade com o TQS, "M1d,mín altera MB", D-227, caso D1-3b; o padrão é não
    alterar): antes da fórmula, o mínimo entra no M_B no sentido do M_A. Com sinais opostos, M_B' = M_B + M1d,mín
    (no sentido de M_A), qualquer que seja |M_B|; com o mesmo sinal e |M_B| < mínimo, M_B' = M1d,mín; senão M_B.
    Com `caso_d=qualquer_extremo`, o αb = 1 por |M_B| < mínimo vem antes desse ajuste.
    """
    if caso_d not in (CASO_D_QUALQUER_EXTREMO, CASO_D_MAIOR_EXTREMO):
        raise ValueError(f"caso_d desconhecido: {caso_d}")
    if cargas_transversais or balanco:
        return 1.0
    if abs(m_b) > abs(m_a):
        m_a, m_b = m_b, m_a
    abaixo = abs(m_b) < m_minimo if caso_d == CASO_D_QUALQUER_EXTREMO else abs(m_a) < m_minimo
    if abaixo or m_a == 0.0:
        return 1.0
    if altera_mb_tqs:
        s_a = math.copysign(1.0, m_a)
        if m_b * m_a < 0.0:
            m_b = m_b + s_a * m_minimo
        elif abs(m_b) < m_minimo:
            m_b = s_a * m_minimo
    razao = m_b / m_a                            # positivo se tracionam a mesma face
    return min(1.0, max(0.4, 0.60 + 0.40 * razao))


def lambda_1(e1_sobre_h: float, ab: float) -> float:
    """λ1 = (25 + 12,5·e1/h)/αb, com 35 ≤ λ1 ≤ 90 (15.8.2)."""
    return min(90.0, max(35.0, (25.0 + 12.5 * abs(e1_sobre_h)) / ab))


def gama_n1(lam: float) -> float:
    """Majorador adicional dos efeitos locais de 2ª ordem para λ > 140 (15.8.1): 1 + (λ − 140)/140 ≥ 1."""
    return max(1.0, 1.0 + (lam - LAMBDA_METODO_GERAL) / LAMBDA_METODO_GERAL)


@dataclass(frozen=True)
class EsbeltezDirecao:
    le: float
    i: float
    lam: float
    alfa_b: float
    e1_sobre_h: float
    lambda_1: float
    m1d_min: float
    m1d_a: float               # maior momento de 1ª ordem nos extremos, em valor absoluto, já com o mínimo
    dispensa: bool             # λ < λ1: 2ª ordem local desprezada (15.8.2)
    gama_n1: float
    exige_fluencia: bool       # λ > 90 (15.8.3.1)
    exige_metodo_geral: bool   # λ > 140 (15.8.3.2)
    esbeltez_admissivel: bool  # λ ≤ 200 ou Nd < 0,10·fcd·Ac (15.8.1, Emenda 1:2026)


def analisar_direcao(*, nd: float, m_topo: float, m_base: float, h: float, inercia: float, area: float,
                     le: float, fcd: float, cargas_transversais: bool = False, balanco: bool = False,
                     caso_d: str = CASO_D_MAIOR_EXTREMO, altera_mb_tqs: bool = False,
                     m1d_min_coef: tuple[float, float] = M1D_MIN_COEF) -> EsbeltezDirecao:
    """Esbeltez e dispensa numa direção. `m_topo` e `m_base` de 1ª ordem, sinal no sentido do diagrama (mesmo
    sinal = mesma face tracionada); `nd` positivo na compressão; `fcd` em kPa.

    e1 = M1d,A/Nd com o momento de 1ª ordem real do extremo de maior momento (15.8.2): usar o mínimo em e1
    aumentaria λ1 (menos conservador). Caso d) do αb conforme `caso_d` (ver `alfa_b`, D-227). A dispensa exige
    λ < λ1 (estrito, 15.8.2). Só para compressão (Nd > 0).
    `m1d_a` do resultado já é o maior entre o real e o mínimo, para o cálculo de 2ª ordem."""
    if nd <= 0.0:
        raise ValueError("a análise de esbeltez é para Nd de compressão (Nd > 0)")
    i = raio_de_giracao(inercia, area)
    lam = le / i
    m_min = momento_minimo(nd, h, m1d_min_coef)
    m_a = max(abs(m_topo), abs(m_base))
    ab = alfa_b(m_topo, m_base, cargas_transversais=cargas_transversais, balanco=balanco, m_minimo=m_min,
                caso_d=caso_d, altera_mb_tqs=altera_mb_tqs)
    m_a_ef = max(m_a, m_min)
    e1_h = (m_a / nd) / h
    l1 = lambda_1(e1_h, ab)
    pouco_comprimido = abs(nd) < 0.10 * fcd * area
    return EsbeltezDirecao(
        le=le, i=i, lam=lam, alfa_b=ab, e1_sobre_h=e1_h, lambda_1=l1, m1d_min=m_min, m1d_a=m_a_ef,
        dispensa=lam < l1, gama_n1=gama_n1(lam), exige_fluencia=lam > LAMBDA_FLUENCIA,
        exige_metodo_geral=lam > LAMBDA_METODO_GERAL,
        esbeltez_admissivel=lam <= LAMBDA_MAX or pouco_comprimido)
