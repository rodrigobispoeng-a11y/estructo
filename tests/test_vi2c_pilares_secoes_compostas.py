"""VI.2c — pilares, 3ª parte da camada C3 do plano de validação independente: seções vazada, em I, octogonal, L e U,
o pilar de extremidade do Carvalho e Pinheiro 5.10 e as fronteiras da 15.8.4 (fluência) e do pilar-padrão acoplado a
N-M-1/r (15.8.3.3.4), conferidos contra a NBR 6118:2023 com a Emenda 1:2026.

Fontes (cópia de trabalho na pasta privada do projeto, nunca no repositório; os dois livros são da época da
NBR 6118:2003):
- [A3] Araújo, J. M., *Curso de concreto armado*, v. 3, 3ª ed., Rio Grande: Dunas, 2010. §5.4 (p. 76 a 79): exemplo 2
  (octógono 100 × 45, Tabela 5.4.2), exemplo 3 (seção I 50 × 70, Tabela 5.4.3) e exemplo 4 (caixão 50 × 50 com vazio
  26 × 26, Tabela 5.4.4); programa do autor (cap. 4): bloco retangular 0,8·x com σcd = 0,80·fcd, Es = 200 GPa, barras
  iguais (Ai = As/n, eq. 4.2.1), áreas brutas.
- [CP] Carvalho, R. C. e Pinheiro, L. M., *Cálculo e detalhamento de estruturas usuais de concreto armado*, v. 2,
  São Paulo: Pini, 2009. Exemplo 5.10 (pilar de extremidade 20 × 40, p. 393 a 398).
- L e U: nenhum dos dois livros traz exemplo resolvido. Oráculo = conta à mão no teste (propriedades por retângulos,
  compressão e tração uniformes) + cálculo independente por células (N versões) + relações metamórficas (simetria da
  L de abas iguais; vazado = cheio − miolo).

Leitura das figuras do [A3] (posições sem cota, D-662): a fig. 5.4.3 só cota o cobrimento de 4 cm das barras de canto;
as barras internas das mesas e as duas da alma ficam em x = ±2,8 cm (medido na figura, na escala entre as barras de
canto) e a segunda fiada de cada mesa a 4 cm da face interna da mesa (y = ±27). Na fig. 5.4.4 as barras
intermediárias ficam em ±13,5 cm (mesma medição) e no eixo. A compressão centrada não depende dessas leituras (todas as
barras com a mesma deformação); com momento, a sensibilidade foi medida (±2 a ±3 cm na I e ±10,5 a ±14 cm no caixão
mudam a área do bloco retangular em até 0,3 cm² na I e 0,8 cm² no caixão) e fica dentro da tolerância abaixo.

Tolerâncias fixadas antes de rodar (não mudam para o código passar):
- compressão centrada ([A3], linha M = 0): conta à mão As = (Nd − Ac·σcd)/(Es·0,002) igual ao livro a 0,01 cm²
  (duas casas do livro); motor igual à conta à mão a 1e-6 relativo;
- linhas com momento ([A3]): o cálculo independente com o bloco retangular do livro e as posições lidas reproduz a
  área do livro dentro de 3 %·Ac·σcd/fyd (a tolerância do [A3] no VI.2 e no VI.2b); motor (parábola-retângulo) e
  cálculo independente com o mesmo diagrama: 1 % do momento resistente na área do motor;
- [CP] 5.10, ábaco 5: 7 %·Ac·fcd/fyd (leitura de ábaco, como no VI.2); excentricidades: 0,02 cm.

Convenção do núcleo de seção: Mx gira em torno do eixo x e comprime o lado +y; My em torno de y e comprime +x.
O [A3] chama de Mxd = Nd·ex o momento de braço x (é o My do núcleo).
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.optimize import brentq
from test_vi2_pilares_livros import ES_ARAUJO, FYD, GAMA_C, _normal_independente

from estructo.concreto.secao import (
    Barra,
    Concreto,
    PlanoDeformacao,
    SecaoConcreto,
    esforcos,
)
from estructo.concreto.secao.elu import aproveitamento_n_constante, limites_normal
from estructo.concreto.secao.materiais import PERFIL_2014, Aco
from estructo.pilares.calculadora import DadosPilar, lance_e_esforcos
from estructo.pilares.esbeltez import (
    analisar_direcao,
    comprimento_equivalente,
    momento_minimo,
)
from estructo.pilares.fluencia import (
    carga_euler_fluencia,
    excentricidade_fluencia,
    theta1_local,
)
from estructo.pilares.obliqua import METODO_CURVATURA
from estructo.pilares.pilar_padrao import (
    ForaDoDominio,
    acoplado_nm1r,
    curvatura_aproximada,
)
from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
from estructo.pilares.secoes_lance import analisar_lance_pilar_padrao

FCD = 20_000.0 / GAMA_C            # kPa, fck = 20 nos dois livros
TOL_E = 0.0002                     # m (0,02 cm), excentricidades do [CP]


# ------------------------------------------------------------------------------------------------ ferramentas
def _bitola(area_m2: float) -> float:
    return math.sqrt(4.0 * area_m2 / math.pi) * 1000.0


def _secao_poligonal(contornos, furos, posicoes, as_total, *, sigma_frac=0.80, es=ES_ARAUJO, descontar=False,
                     fck=20.0, norma=PERFIL_2014):
    """Seção qualquer do núcleo com barras iguais nas `posicoes` (m) e área total `as_total` (m²). σcd =
    sigma_frac·fcd pelo γc equivalente (como no VI.2); áreas grandes viram k barras coincidentes ≤ 32 mm."""
    gc = GAMA_C * 0.85 / sigma_frac
    por_posicao = as_total / len(posicoes)
    k = max(1, math.ceil(por_posicao / (math.pi * 0.032 ** 2 / 4.0)))
    bar = _bitola(por_posicao / k)
    aco = Aco(es=es)
    return SecaoConcreto(Concreto(fck, gama_c=gc, norma=norma), contornos, furos,
                         [Barra(x, y, bar, aco) for x, y in posicoes for _ in range(k)],
                         descontar_concreto_nas_barras=descontar)


def _as_motor(fabrica, n_barras, nd, mx, my, as_max=0.02) -> float:
    """Menor área total com aproveitamento ≤ 1 no núcleo (bisseção). 0 se barras de 3 mm já bastam."""
    def u(a):
        s = fabrica(a)
        if mx == 0.0 and my == 0.0:
            return nd / limites_normal(s)[1]
        return aproveitamento_n_constante(s, nd, mx, my)
    lo = n_barras * math.pi * 0.003 ** 2 / 4.0
    if u(lo) <= 1.0:
        return 0.0
    hi = as_max
    assert u(hi) <= 1.0, "área máxima da busca não basta"
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if u(mid) <= 1.0:
            hi = mid
        else:
            lo = mid
    return hi


# Cálculo independente do núcleo de seção (N versões, plano C5 item 4): flexo-compressão oblíqua de uma seção dada
# como UNIÃO DE RETÂNGULOS (I, caixão, L, U), escrito a partir da NBR 6118:2023, 17.2.2, sem o integrador por Green do
# Estructo nem o contorno poligonal: concreto em células quadradas, pivôs medidos na normal à linha neutra (10 ‰ na
# barra mais tracionada, εcu = 3,5 ‰ na borda, 2 ‰ a 3h/7 da borda com a seção toda comprimida), bloco 0,8·x0
# ("retangulo") ou parábola-retângulo ("parabola"), aço bilinear, áreas brutas, fck ≤ 50.
def _obliqua_retangulos(a_s, nd, mx, my, diagrama, retangulos, posicoes, *, sigma_frac=0.80, es_mpa=ES_ARAUJO,
                        fcd=FCD, passo=0.005):
    gx, gy, da = [], [], []
    for x0, y0, x1, y1 in retangulos:
        nx, ny = max(1, round((x1 - x0) / passo)), max(1, round((y1 - y0) / passo))
        X, Y = np.meshgrid(x0 + (np.arange(nx) + 0.5) * (x1 - x0) / nx, y0 + (np.arange(ny) + 0.5) * (y1 - y0) / ny)
        gx.append(X.ravel())
        gy.append(Y.ravel())
        da.append(np.full(X.size, (x1 - x0) * (y1 - y0) / X.size))
    gx, gy, da = np.concatenate(gx), np.concatenate(gy), np.concatenate(da)
    cantos = [(x, y) for r in retangulos for x in (r[0], r[2]) for y in (r[1], r[3])]
    sc = sigma_frac * fcd
    es = es_mpa * 1000.0

    def esf(alfa, x0):
        c, s_ = math.cos(alfa), math.sin(alfa)
        proj = [x * c + y * s_ for x, y in cantos]
        topo, altura = max(proj), max(proj) - min(proj)
        prof = topo - (gx * c + gy * s_)
        pb = [topo - (x * c + y * s_) for x, y in posicoes]
        dbar = max(pb)
        if x0 <= 0.0035 / 0.0135 * dbar:
            k = 0.010 / (dbar - x0)
        elif x0 <= altura:
            k = 0.0035 / x0
        else:
            k = 0.002 / (x0 - 3.0 * altura / 7.0)
        if diagrama == "retangulo":
            sig = np.where(prof <= 0.8 * x0, sc, 0.0)
        else:
            e = k * (x0 - prof) * 1000.0
            sig = np.where(e <= 0.0, 0.0, np.where(e >= 2.0, sc, sc * (1.0 - (1.0 - e / 2.0) ** 2)))
        n_, mx_, my_ = float((sig * da).sum()), float((sig * da * gy).sum()), float((sig * da * gx).sum())
        for (bx, by), p in zip(posicoes, pb):
            f = max(-FYD, min(FYD, k * (x0 - p) * es)) * a_s / len(posicoes)
            n_, mx_, my_ = n_ + f, mx_ + f * by, my_ + f * bx
        return n_, mx_, my_

    def ponto(alfa):
        x0 = brentq(lambda x: esf(alfa, x)[0] - nd, 1e-5, 20.0, xtol=1e-12)
        return esf(alfa, x0)

    beta = math.atan2(mx, my)

    def dif(alfa):
        _, mx_, my_ = ponto(alfa)
        return math.remainder(math.atan2(mx_, my_) - beta, 2.0 * math.pi)

    alfas = np.linspace(0.0, 2.0 * math.pi, 73)
    ds = [dif(a) for a in alfas]
    for k in range(len(alfas) - 1):
        if abs(ds[k]) < 1e-12 or (ds[k] * ds[k + 1] < 0.0 and abs(ds[k] - ds[k + 1]) < math.pi):
            alfa = alfas[k] if abs(ds[k]) < 1e-12 else brentq(dif, alfas[k], alfas[k + 1], xtol=1e-12)
            _, mx_, my_ = ponto(alfa)
            return math.hypot(mx_, my_)
    raise AssertionError("direção não encontrada")


def _resiste(a_s, nd, mx, my, diagrama, retangulos, posicoes, **kw) -> bool:
    try:
        return _obliqua_retangulos(a_s, nd, mx, my, diagrama, retangulos, posicoes, **kw) >= math.hypot(mx, my)
    except ValueError:                       # N fora do alcance da seção com essa área
        return False


# ============================================================================ [A3] §5.4: geometrias
def _ret(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# ex. 2, fig. 5.4.2: octógono 100 (x) × 45 (y), cantos chanfrados 20 × 15; área 100·45 − 4·(20·15/2) = 3 900 cm²
OCTOGONO = [[(-0.30, -0.225), (0.30, -0.225), (0.50, -0.075), (0.50, 0.075), (0.30, 0.225), (-0.30, 0.225),
             (-0.50, 0.075), (-0.50, -0.075)]]
POS_OCTOGONO = [(x, y) for y in (-0.185, 0.185) for x in (-0.26, 0.0, 0.26)] + \
               [(x, y) for x in (-0.46, 0.46) for y in (-0.04, 0.04)]          # 10 barras (só compressão centrada)

# ex. 3, fig. 5.4.3: mesas 50 × 12 e alma 12 × 46 (altura 70); área 2·600 + 552 = 1 752 cm²
RET_I = [(-0.25, 0.23, 0.25, 0.35), (-0.25, -0.35, 0.25, -0.23), (-0.06, -0.23, 0.06, 0.23)]
CONTORNO_I = [[(-0.25, -0.35), (0.25, -0.35), (0.25, -0.23), (0.06, -0.23), (0.06, 0.23), (0.25, 0.23),
               (0.25, 0.35), (-0.25, 0.35), (-0.25, 0.23), (-0.06, 0.23), (-0.06, -0.23), (-0.25, -0.23)]]
XI = 0.028                                                     # leitura da figura (D-662)
POS_I = [(x, y) for y in (0.31, 0.27, -0.27, -0.31) for x in (-0.21, -XI, XI, 0.21)] + [(-XI, 0.0), (XI, 0.0)]

# ex. 4, fig. 5.4.4: caixão 50 × 50, paredes de 12 cm; área 2 500 − 676 = 1 824 cm²
RET_CAIXAO = [(-0.25, 0.13, 0.25, 0.25), (-0.25, -0.25, 0.25, -0.13), (-0.25, -0.13, -0.13, 0.13),
              (0.13, -0.13, 0.25, 0.13)]
XB = 0.135                                                     # leitura da figura (D-662)
POS_CAIXAO = [(x, y) for y in (-0.21, 0.21) for x in (-0.21, -XB, 0.0, XB, 0.21)] + \
             [(x, y) for x in (-0.21, 0.21) for y in (-XB, 0.0, XB)]


def _caixao_do_motor():
    """O caixão pelo caminho das seções vazadas do motor (`contorno_poligonal`, U.10b2c)."""
    return contorno_poligonal(DadosSecaoAvulsa(forma="vazada", b=0.50, h=0.50, esp_x=0.12, esp_y=0.12))


SECOES_A3 = {
    "octogono": (lambda: (OCTOGONO, []), POS_OCTOGONO, 0.39),
    "I": (lambda: (CONTORNO_I, []), POS_I, 0.1752),
    "caixao": (_caixao_do_motor, POS_CAIXAO, 0.1824),
}


def _fabrica(nome):
    geo, pos, _ = SECOES_A3[nome]
    cont, furos = geo()
    return lambda a: _secao_poligonal(cont, furos, pos, a), len(pos)


# ============================================================================ [A3] §5.4: compressão centrada
@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.parametrize("nome, nk, as_cm2", [
    ("octogono", 2500.0, 0.0), ("octogono", 4000.0, 28.57),       # Tabela 5.4.2
    ("I", 1000.0, 0.0), ("I", 2000.0, 19.94),                     # Tabela 5.4.3
    ("caixao", 1000.0, 0.0), ("caixao", 2000.0, 17.89),           # Tabela 5.4.4
])
def test_araujo_5_4_compressao_centrada(nome, nk, as_cm2):
    """Compressão centrada (todas as fibras a 2 ‰): Nd = Ac·σcd + As·Es·0,002, σcd = 0,80·fcd, Es = 200 GPa
    (σs = 400 MPa < fyd), áreas brutas. À mão (caixão): Nd = 2 800 kN, Ac·σcd = 0,1824·11 428,6 = 2 084,6 kN,
    As = 715,4/400 000 = 17,89 cm². I: (2 800 − 0,1752·11 428,6)/400 000 = 19,94 cm². Octógono: (5 600 −
    0,39·11 428,6)/400 000 = 28,57 cm². Linhas com As = 0: Ac·σcd ≥ Nd. A conta não depende das posições das barras;
    confere a área do contorno poligonal e do vazio no núcleo (o caixão passa pelo `contorno_poligonal` do motor)."""
    _, _, ac = SECOES_A3[nome]
    nd = 1.4 * nk
    sc = 0.80 * FCD
    mao = max(0.0, (nd - ac * sc) / (ES_ARAUJO * 1000.0 * 0.002))
    assert mao == pytest.approx(as_cm2 * 1e-4, abs=0.01e-4)
    fab, n = _fabrica(nome)
    assert fab(1e-3).area == pytest.approx(ac, rel=1e-12)
    motor = _as_motor(fab, n, nd, 0.0, 0.0)
    if as_cm2 == 0.0:
        assert motor == 0.0
    else:
        assert motor == pytest.approx(mao, rel=1e-6)


# ============================================================================ [A3] §5.4: flexo-compressão oblíqua
# (nome, Nk kN, Mxk kN·cm, Myk kN·cm, As cm²) das Tabelas 5.4.3 e 5.4.4; Mxk do livro = My do núcleo
LINHAS_COM_MOMENTO = [
    ("I", 2000.0, 8000.0, 0.0, 34.41),
    ("I", 2000.0, 0.0, 8000.0, 27.52),
    ("I", 2000.0, 8000.0, 8000.0, 37.23),
    ("caixao", 2000.0, 16000.0, 0.0, 42.76),
    ("caixao", 2000.0, 8000.0, 12000.0, 39.92),
    ("caixao", 2000.0, 16000.0, 16000.0, 58.14),
]
RETANGULOS = {"I": RET_I, "caixao": RET_CAIXAO}


@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.norma("NBR 6118", "17.2.5")
@pytest.mark.parametrize("nome, nk, mxk, myk, as_cm2", LINHAS_COM_MOMENTO)
def test_araujo_5_4_vazado_e_seccao_i_com_momento(nome, nk, mxk, myk, as_cm2):
    """a) O livro, refeito pelo cálculo independente com as hipóteses do autor (bloco 0,8·x, 0,80·fcd) e as posições
    lidas: a área do livro fica dentro de 3 %·Ac·σcd/fyd (a seção resiste com As + tol e não resiste com As − tol).
    b) N versões: o motor (parábola-retângulo, mesmas hipóteses de material) e o cálculo independente com o mesmo
    diagrama concordam a 1 % do momento na área achada pelo motor.
    c) Sentido da diferença de diagrama (D-660, D-662): com o parábola-retângulo o motor pede pelo menos a área do
    livro (o bloco 0,8·x com 0,80·fcd do autor é mais favorável nessas seções; a diferença chega a 5 %·Ac·σcd/fyd
    no caixão, como no retângulo do VI.2)."""
    nd, my, mx = 1.4 * nk, 1.4 * mxk / 100.0, 1.4 * myk / 100.0
    _, pos, ac = SECOES_A3[nome]
    rets = RETANGULOS[nome]
    tol = 0.03 * ac * 0.80 * FCD / FYD
    livro = as_cm2 * 1e-4
    assert _resiste(livro + tol, nd, mx, my, "retangulo", rets, pos)
    assert not _resiste(livro - tol, nd, mx, my, "retangulo", rets, pos)
    fab, n = _fabrica(nome)
    motor = _as_motor(fab, n, nd, mx, my)
    m_indep = _obliqua_retangulos(motor, nd, mx, my, "parabola", rets, pos)
    assert m_indep == pytest.approx(math.hypot(mx, my), rel=0.01)
    assert motor >= livro


# ============================================================================ L e U: contas à mão e N versões
# L da caixa 60 (x) × 40 (y), pernas de 20 cm (perna ao longo de x embaixo, ao longo de y à esquerda).
# À mão, pelos retângulos R1 = 60 × 20 (centro em (30; 10)) e R2 = 20 × 20 (centro em (10; 30)), em cm a partir do canto:
#   A = 1 200 + 400 = 1 600 cm²; x̄ = (1 200·30 + 400·10)/1 600 = 25; ȳ = (1 200·10 + 400·30)/1 600 = 15;
#   Ixx = 60·20³/12 + 1 200·5² + 20·20³/12 + 400·15² = 40 000 + 30 000 + 13 333 + 90 000 = 173 333 cm⁴;
#   Iyy = 20·60³/12 + 1 200·5² + 20·20³/12 + 400·15² = 360 000 + 30 000 + 13 333 + 90 000 = 493 333 cm⁴;
#   Ixy = 1 200·(5)(−5) + 400·(−15)(15) = −30 000 − 90 000 = −120 000 cm⁴ (eixos no centroide).
# U da caixa 60 × 40, alma embaixo de 20 cm, abas de 15 × 20 (aberta para cima):
#   A = 1 200 + 2·300 = 1 800 cm²; x̄ = 30 (simetria); ȳ = (1 200·10 + 600·30)/1 800 = 16,667;
#   Ixx = 40 000 + 1 200·6,667² + 2·(15·20³/12 + 300·13,333²) = 93 333 + 2·63 333 = 220 000 cm⁴;
#   Iyy = 20·60³/12 + 2·(20·15³/12 + 300·22,5²) = 360 000 + 2·157 500 = 675 000 cm⁴; Ixy = 0.
@pytest.mark.norma("NBR 6118", "15.8.2")
@pytest.mark.parametrize("forma, esp_x, a, xc, yc, ixx, iyy, ixy", [
    ("L", 0.20, 0.16, 0.25, 0.15, 173_333.33e-8, 493_333.33e-8, -120_000e-8),
    ("U", 0.15, 0.18, 0.30, 0.16667, 220_000e-8, 675_000e-8, 0.0),
])
def test_l_e_u_propriedades_a_mao(forma, esp_x, a, xc, yc, ixx, iyy, ixy):
    """Contorno da L e da U do motor (`contorno_poligonal`): área, centroide na origem e momentos de inércia
    (usados no raio de giração da 15.8.2) iguais às contas por retângulos acima."""
    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma=forma, b=0.60, h=0.40, esp_x=esp_x, esp_y=0.20))
    s = SecaoConcreto(Concreto(30.0), cont, furos)
    A, Sx, Sy, Ixx, Iyy, Ixy = s.momentos_de_area()
    assert A == pytest.approx(a, rel=1e-12)
    assert (Sx, Sy) == pytest.approx((0.0, 0.0), abs=1e-14)
    assert (Ixx, Iyy, Ixy) == pytest.approx((ixx, iyy, ixy), rel=1e-5, abs=1e-12)
    # o deslocamento aplicado ao contorno é o centroide do canto: o canto inferior esquerdo da caixa vai a (−x̄, −ȳ)
    pts = np.vstack(cont)
    assert (pts[:, 0].min(), pts[:, 1].min()) == pytest.approx((-xc, -yc), abs=1e-5)


# Barras a 4 cm das faces, em cada vértice externo e reentrante, como na L e na U do motor (D-301; em cm a partir do
# canto da caixa, convertidas para o centroide no teste).
POS_L_CANTO = [(4, 4), (56, 4), (56, 16), (16, 16), (16, 36), (4, 36), (30, 4), (4, 20)]
POS_U_CANTO = [(4, 4), (30, 4), (56, 4), (56, 36), (49, 36), (49, 16), (11, 16), (11, 36), (4, 36)]


def _l_u(forma, esp_x):
    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma=forma, b=0.60, h=0.40, esp_x=esp_x, esp_y=0.20))
    xc, yc = (0.25, 0.15) if forma == "L" else (0.30, (0.12 * 0.10 + 0.06 * 0.30) / 0.18)     # à mão, acima
    canto = POS_L_CANTO if forma == "L" else POS_U_CANTO
    pos = [(x / 100.0 - xc, y / 100.0 - yc) for x, y in canto]
    if forma == "L":
        rets = [(0 - xc, 0 - yc, 0.60 - xc, 0.20 - yc), (0 - xc, 0.20 - yc, 0.20 - xc, 0.40 - yc)]
    else:
        rets = [(0 - xc, 0 - yc, 0.60 - xc, 0.20 - yc), (0 - xc, 0.20 - yc, esp_x - xc, 0.40 - yc),
                (0.60 - esp_x - xc, 0.20 - yc, 0.60 - xc, 0.40 - yc)]
    return cont, furos, pos, rets


@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.parametrize("forma, esp_x", [("L", 0.20), ("U", 0.15)])
def test_l_e_u_compressao_e_tracao_uniformes_a_mao(forma, esp_x):
    """NBR 6118:2023, 17.2.2, fck = 30 (εc2 = 2 ‰), σcd = 0,85·fcd, Es = 210 GPa, com o desconto do concreto nas
    barras (padrão do motor): Nmáx = Ac·0,85·fcd + As·(0,002·Es − 0,85·fcd); Nmín = −As·fyd (concreto sem tração).
    À mão para a L com 8 barras de 16 mm (As = 16,08 cm²): Nmáx = 0,16·18 214,3 + 0,001608·(420 000 − 18 214,3) =
    2 914,3 + 646,2 = 3 560,5 kN; Nmín = −0,001608·434 782,6 = −699,3 kN."""
    cont, furos, pos, _ = _l_u(forma, esp_x)
    secao = SecaoConcreto(Concreto(30.0), cont, furos, [Barra(x, y, 16.0) for x, y in pos])
    ac = 0.16 if forma == "L" else 0.18
    a_s = len(pos) * math.pi * 0.016 ** 2 / 4.0
    sc = 0.85 * 30_000.0 / 1.4
    n_min, n_max = limites_normal(secao)
    assert n_max == pytest.approx(ac * sc + a_s * (0.002 * 210e6 - sc), rel=1e-9)
    assert n_min == pytest.approx(-a_s * FYD, rel=1e-9)
    if forma == "L":
        assert n_max == pytest.approx(3560.5, abs=0.1)
        assert n_min == pytest.approx(-699.3, abs=0.1)


# Direções (Mx, My) em kN·m: eixos, a que comprime o canto reentrante da L (Mx < 0 e My < 0 comprimem o canto
# externo; (+, +) comprime as pontas das pernas e o canto reentrante) e uma oblíqua qualquer.
@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.norma("NBR 6118", "17.2.5")
@pytest.mark.parametrize("forma, esp_x, nd, mx, my", [
    ("L", 0.20, 1500.0, 120.0, 0.0),
    ("L", 0.20, 1500.0, 0.0, -200.0),
    ("L", 0.20, 1500.0, 90.0, 90.0),
    ("L", 0.20, 800.0, -80.0, -60.0),
    ("U", 0.15, 1500.0, 150.0, 0.0),
    ("U", 0.15, 1500.0, -120.0, 0.0),
    ("U", 0.15, 1500.0, 60.0, 150.0),
])
def test_l_e_u_motor_igual_ao_calculo_independente(forma, esp_x, nd, mx, my):
    """N versões na L e na U (o plano do VI.2 pedia L, U e vazadas, que não têm exemplo de livro): a área achada
    pelo núcleo (parábola-retângulo, σcd = 0,85·fcd, Es = 210 GPa, áreas brutas, fck = 20) resiste, no cálculo
    independente por células, ao momento pedido a 1 %. As direções cobrem a linha neutra cortando as duas pernas,
    o canto reentrante e a aba solta da U (Mx < 0 comprime a alma)."""
    cont, furos, pos, rets = _l_u(forma, esp_x)
    fab = lambda a: _secao_poligonal(cont, furos, pos, a, sigma_frac=0.85, es=210_000.0)
    motor = _as_motor(fab, len(pos), nd, mx, my, as_max=0.03)
    assert motor > 0.0
    m_indep = _obliqua_retangulos(motor, nd, mx, my, "parabola", rets, pos, sigma_frac=0.85, es_mpa=210_000.0)
    assert m_indep == pytest.approx(math.hypot(mx, my), rel=0.01)


@pytest.mark.norma("NBR 6118", "17.2.5")
def test_l_de_abas_iguais_simetria_da_diagonal():
    """Relação metamórfica: a L de abas iguais (40 × 40, pernas de 15) com barras simétricas em relação à diagonal
    x = y é a mesma seção trocando x por y; trocar Mx por My não muda o aproveitamento (o sinal de cada momento
    acompanha o lado comprimido). Tolerância: a do laço do núcleo (1e-6)."""
    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma="L", b=0.40, h=0.40, esp_x=0.15, esp_y=0.15))
    # centroide à mão: x̄ = ȳ = (40·15·7,5 + 15·25·(15 + 12,5))/(600 + 375) = (4 500 + 10 312,5)/975 = 15,19 cm
    c = (40 * 15 * 7.5 + 15 * 25 * 27.5) / 975.0 / 100.0
    canto = [(0.04, 0.04), (0.36, 0.04), (0.36, 0.11), (0.11, 0.11), (0.11, 0.36), (0.04, 0.36), (0.20, 0.04),
             (0.04, 0.20)]
    pos = [(x - c, y - c) for x, y in canto]
    espelho = sorted((y, x) for x, y in pos)
    assert all(abs(a - b) < 1e-12 for p, q in zip(sorted(pos), espelho) for a, b in zip(p, q))
    s = SecaoConcreto(Concreto(25.0), cont, furos, [Barra(x, y, 12.5) for x, y in pos])
    for nd, mx, my in ((700.0, 40.0, 10.0), (700.0, -30.0, 25.0), (400.0, 35.0, 35.0), (1200.0, -20.0, -45.0)):
        assert aproveitamento_n_constante(s, nd, mx, my) == pytest.approx(aproveitamento_n_constante(s, nd, my, mx),
                                                                          rel=1e-6)


@pytest.mark.norma("NBR 6118", "17.2.2")
def test_vazado_e_o_cheio_menos_o_miolo():
    """Relação metamórfica do integrador com vazio: para o mesmo plano de deformação, os esforços do concreto do
    caixão (contorno com furo, pelo `contorno_poligonal` da vazada) somados aos do miolo maciço dão os do quadrado
    cheio (a tensão só depende da deformação no ponto). Planos nos domínios 2 a 5, com a linha neutra cortando o
    vazio e as paredes. Tolerância 1e-9 relativo (integração exata por Green dos dois lados)."""
    conc = Concreto(30.0)
    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma="vazada", b=0.50, h=0.50, esp_x=0.12, esp_y=0.12))
    caixao = SecaoConcreto(conc, cont, furos)
    cheio = SecaoConcreto.retangular(conc, 0.50, 0.50)
    miolo = SecaoConcreto.retangular(conc, 0.26, 0.26)
    for plano in (PlanoDeformacao(0.001, 0.010, 0.0), PlanoDeformacao(0.0005, 0.006, -0.004),
                  PlanoDeformacao(0.0018, 0.002, 0.003), PlanoDeformacao(-0.002, 0.0, 0.015)):
        a, b, c = esforcos(caixao, plano), esforcos(miolo, plano), esforcos(cheio, plano)
        for k in ("n", "mx", "my"):
            assert getattr(a, k) + getattr(b, k) == pytest.approx(getattr(c, k), rel=1e-9, abs=1e-9)


# ============================================================================ [CP] 5.10: pilar de extremidade
NK_CP = 816.0
ND_CP = 1.4 * NK_CP
FCD_CP = 20_000.0 / 1.4


@pytest.mark.norma("NBR 6118", "15.6")
@pytest.mark.norma("NBR 6118", "15.8.2")
@pytest.mark.norma("NBR 6118", "11.3.3.4.1")
def test_carvalho_pinheiro_5_10_excentricidades():
    """Ex. 5.10 (p. 393 a 398): P1 20 (x) × 40 (y), viga V101 12 × 30 na direção x, vão 4 m, p = 22,2 kN/m,
    ℓ0 = 3,20 m, ℓ = 3,50 m, Nk = 816 kN.
    - M1 pelo modelo simplificado da 14.6.7.1 (conta do livro, conferida à mão): Meng = 22,2·4²/12 = 29,6 kN·m;
      rviga = (0,12·0,30³/12)/4 = 6,75·10⁻⁵ m³; rinf = rsup = (0,40·0,20³/12)/1,75 = 1,52·10⁻⁴ m³;
      M = 1,52/(0,675 + 2·1,52)·29,6 = 12,11 kN·m; e1x = 12,11/816 = 1,48 cm. (O Estructo não usa o modelo
      simplificado: os momentos vêm do pórtico; a conferência do pórtico contra a 14.6.7.1 fica para o VI.4.)
    - y (h = 40): ℓey = mín(3,20 + 0,40; 3,50) = 3,50 m, λy = 30 < 35 (αb = 1): dispensa;
    - x (h = 20): ℓex = mín(3,40; 3,50) = 3,40 m, λx = 59; o livro usa αb = 0,40 e λ1x = (25 + 12,5·1,48/20)/0,4 =
      65 > 59 e dispensa a 2ª ordem;
    - θ1 = 1/(100·√3,5) = 1/187 > 1/200 → 1/200; ea no extremo 1,75 cm, no meio 0,875 cm;
    - e1x,mín = 2,1 cm, e1y,mín = 2,7 cm; situação 1 (extremo): ex = 1,48 + 1,75 = 3,23 cm; situação 3 (meio):
      0,59 + 0,875 = 1,465 < 2,1 → 2,1 cm.
    DIVERGÊNCIA DO LIVRO (a mesma do 5.12, D-661 item 2): e1x = 1,48 < e1x,mín = 2,1 cm, logo a 15.8.2 d) dá αb = 1,
    λ1x = 35 < 59 e a 2ª ordem na direção x é obrigatória (e2x = 3,4²/10·0,005/(1,5·0,20) = 1,93 cm)."""
    m_eng = 22.2 * 4.0 ** 2 / 12.0
    r_viga = 0.12 * 0.30 ** 3 / 12.0 / 4.0
    r_pil = 0.40 * 0.20 ** 3 / 12.0 / (3.5 / 2.0)
    assert m_eng == pytest.approx(29.6, rel=1e-12)
    assert (r_viga, r_pil) == pytest.approx((6.75e-5, 1.52e-4), rel=0.005)
    m1 = r_pil / (r_viga + 2.0 * r_pil) * m_eng
    assert m1 == pytest.approx(12.11, abs=0.01)
    e1 = 12.11 / NK_CP
    assert e1 == pytest.approx(0.0148, abs=TOL_E)
    assert comprimento_equivalente(3.20, 0.40, 3.50) == pytest.approx(3.50)
    assert comprimento_equivalente(3.20, 0.20, 3.50) == pytest.approx(3.40)
    ry = analisar_direcao(nd=ND_CP, m_topo=0.0, m_base=0.0, h=0.40, inercia=0.20 * 0.40 ** 3 / 12, area=0.08,
                          le=3.50, fcd=FCD_CP)
    assert ry.lam == pytest.approx(30.0, abs=0.5) and ry.lambda_1 == 35.0 and ry.dispensa
    rx = analisar_direcao(nd=ND_CP, m_topo=1.4 * 12.11, m_base=-1.4 * 12.11, h=0.20, inercia=0.40 * 0.20 ** 3 / 12,
                          area=0.08, le=3.40, fcd=FCD_CP)
    assert rx.lam == pytest.approx(59.0, abs=0.5)
    assert (25 + 12.5 * 0.0148 / 0.20) / 0.4 == pytest.approx(65.0, abs=0.5)           # λ1x do livro
    assert rx.alfa_b == 1.0 and rx.lambda_1 == 35.0 and not rx.dispensa               # norma: caso d)
    assert theta1_local(3.5) == pytest.approx(1 / 200, rel=1e-12)
    assert theta1_local(3.5) * 3.5 == pytest.approx(0.0175, rel=1e-12)
    assert momento_minimo(ND_CP, 0.20) / ND_CP == pytest.approx(0.021, rel=1e-12)
    assert momento_minimo(ND_CP, 0.40) / ND_CP == pytest.approx(0.027, rel=1e-12)
    assert e1 + 0.0175 == pytest.approx(0.0323, abs=TOL_E)                              # situação 1 do livro
    cx = curvatura_aproximada(nd=ND_CP, h=0.20, ac=0.08, fcd=FCD_CP, le=3.40, lam=rx.lam, m1d_a=rx.m1d_a,
                              alfa_b=rx.alfa_b)
    assert cx.nu == pytest.approx(1.0, abs=0.005)
    assert cx.m2 / ND_CP == pytest.approx(0.0193, abs=TOL_E)
    assert cx.md_tot / ND_CP == pytest.approx(0.021 + 0.0193, abs=TOL_E)



@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.norma("NBR 6118", "15.8.3.3.2")
@pytest.mark.norma("NBR 6118", "11.3.3.4.3")
def test_carvalho_pinheiro_5_10_armadura_e_norma_atual():
    """Armadura do livro (situação 1, ábaco 5 de flexão normal, d'/h = 5/20 = 0,25, As/2 em cada face de 40 cm):
    ν = 1,0, μ = 1,0·3,23/20 = 0,161 → ω = 0,70 → As = 0,70·800·1,4286/43,48 = 18,4 cm². A situação 2 (oblíqua,
    ábaco 8, ω = 0,50) não governa; o ábaco 8 não está no escaneado.
    a) Leitura do ábaco: o cálculo independente do VI.2 com o bloco retangular dá a área do livro dentro de
       7 %·Ac·fcd/fyd.
    b) Pela NBR 6118:2023 (motor, `analisar_lance_pilar_padrao`): extremo com M1d,A = máx(1,4·12,11; Nd·0,021) =
       23,99 kN·m (o desaprumo não se soma: o M1d,mín o substitui, 11.3.3.4.3); seção intermediária com o caso d)
       do αb: Md,tot = 23,99 + Nd·0,0193 = Nd·0,0403 = 46,0 kN·m. A norma atual pede MAIS aço que o livro (o livro
       deixa a 2ª ordem de fora): o cálculo independente com o parábola-retângulo dá ≈ 23,5 cm² > 18,4 cm²."""
    tol = 0.07 * 0.08 * FCD_CP / FYD
    livro = 0.70 * 0.08 * FCD_CP / FYD
    assert livro == pytest.approx(18.4e-4, abs=0.05e-4)
    indep = _normal_independente(ND_CP, ND_CP * 0.0323, 0.40, 0.20, 0.05, 20, diagrama="retangulo")
    assert indep == pytest.approx(18.4e-4, abs=tol)
    d = DadosPilar(b=0.20, h=0.40, comprimento=3.50, le_x=3.50, le_y=3.40, fck=20, n=ND_CP,
                   my_topo=1.4 * 12.11, my_base=-1.4 * 12.11)
    lance, esf = lance_e_esforcos(d)
    secoes, _ = analisar_lance_pilar_padrao(lance, esf, 0.0, metodo=METODO_CURVATURA, verificar=False)
    m2 = ND_CP * 3.40 ** 2 / 10.0 * 0.005 / (0.20 * (ND_CP / (0.08 * FCD_CP) + 0.5))
    inter = [s for s in secoes if s.estacao == "intermediaria"]
    assert inter
    assert max(abs(s.my) for s in inter) == pytest.approx(ND_CP * 0.021 + m2, rel=1e-6)
    # no extremo o motor guarda o momento real (1,4·12,11 = 16,95 kN·m) e cobre o mínimo pela envoltória da
    # 11.3.3.4.3 (estação própria), sem somar o desaprumo
    topo = [s for s in secoes if s.estacao == "topo"]
    assert max(abs(s.my) for s in topo) == pytest.approx(1.4 * 12.11, rel=1e-9)
    env = [s for s in secoes if s.estacao == "envoltoria_minima"]
    assert max(abs(s.my) for s in env) >= ND_CP * 0.021 * (1 - 1e-9)
    norma = _normal_independente(ND_CP, ND_CP * 0.021 + m2, 0.40, 0.20, 0.05, 20, diagrama="parabola")
    assert norma > 18.4e-4 + tol


# ============================================================================ fronteiras da 15.8.4
@pytest.mark.norma("NBR 6118", "15.8.4")
def test_fluencia_fronteira_nsg_igual_a_ne():
    """15.8.4: ecc = (Msg/Nsg + ea)·(2,718^(φ·Nsg/(Ne − Nsg)) − 1), Ne = 10·Eci·Ic/ℓe². A expressão só vale com
    Nsg < Ne: em Nsg = Ne a função recusa (instabilidade por fluência); logo abaixo, ecc cresce sem limite.
    À mão: Eci = 25 GPa, Ic = 0,4·0,2³/12 = 2,6667·10⁻⁴ m⁴, ℓe = 4 m: Ne = 10·25·10⁶·2,6667·10⁻⁴/16 = 4 166,7 kN."""
    eci, ic, le = 25e6, 0.40 * 0.20 ** 3 / 12.0, 4.0
    ne = carga_euler_fluencia(eci, ic, le)
    assert ne == pytest.approx(4166.667, rel=1e-6)
    kw = {"phi": 2.0, "eci": eci, "ic": ic, "le": le, "ea": 0.01}
    with pytest.raises(ForaDoDominio):
        excentricidade_fluencia(nsg=ne, msg=10.0, **kw)
    with pytest.raises(ForaDoDominio):
        excentricidade_fluencia(nsg=ne * 1.01, msg=10.0, **kw)
    perto = excentricidade_fluencia(nsg=ne * (1 - 1e-2), msg=0.0, **kw)
    assert perto.ecc > 1.0                    # 1 m: a expressão explode na fronteira (expoente 198)
    # ACHADO do VI.2c (D-662): mais perto ainda o expoente passa de ~700 e a potência estourava com OverflowError
    # (fora da família de recusas do pilar); agora recusa como instabilidade por fluência
    with pytest.raises(ForaDoDominio, match="fluência"):
        excentricidade_fluencia(nsg=ne * (1 - 1e-4), msg=0.0, **kw)
    with pytest.raises(ForaDoDominio):
        excentricidade_fluencia(nsg=0.0, msg=0.0, **kw)


@pytest.mark.norma("NBR 6118", "15.8.4")
def test_fluencia_valores_a_mao():
    """À mão: φ = 2, Nsg = Ne/3 → expoente 2·(1/3)/(2/3) = 1, ecc = (Msg/Nsg + ea)·1,718; φ = 0 → ecc = 0;
    Msg negativo: ea entra com o sinal de Msg (mesmo lado), ecc negativo e simétrico."""
    eci, ic, le = 25e6, 0.40 * 0.20 ** 3 / 12.0, 4.0
    ne = carga_euler_fluencia(eci, ic, le)
    nsg = ne / 3.0
    r = excentricidade_fluencia(phi=2.0, eci=eci, ic=ic, le=le, ea=0.01, nsg=nsg, msg=nsg * 0.02)
    assert r.ecc == pytest.approx(0.03 * 1.718, rel=1e-12)
    assert excentricidade_fluencia(phi=0.0, eci=eci, ic=ic, le=le, ea=0.01, nsg=nsg, msg=nsg * 0.02).ecc == 0.0
    neg = excentricidade_fluencia(phi=2.0, eci=eci, ic=ic, le=le, ea=0.01, nsg=nsg, msg=-nsg * 0.02)
    assert neg.ecc == pytest.approx(-r.ecc, rel=1e-12)
    # sem combinação quase permanente: Nsg = Nd/1,4 e Msg = M1d/1,4 (D-229), mesma ecc
    d229 = excentricidade_fluencia(phi=2.0, eci=eci, ic=ic, le=le, ea=0.01, nd=1.4 * nsg, m1d=1.4 * nsg * 0.02)
    assert d229.ecc == pytest.approx(r.ecc, rel=1e-12) and d229.hipotese_conservadora


# ============================================================================ fronteiras do N-M-1/r (15.8.3.3.4)
def _secao_cp():
    return SecaoConcreto.retangular(Concreto(30), 0.20, 0.50,
                                    [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.21, 0.21)])


@pytest.mark.norma("NBR 6118", "15.8.3.3.4")
@pytest.mark.norma("NBR 6118", "15.8.3.2")
def test_nm1r_fronteiras_de_lambda_90_e_140():
    """O pilar-padrão acoplado a N-M-1/r vale até λ = 140 (15.8.3.2: acima, método geral); acima de 90 exige a
    fluência da 15.8.4 já incluída (15.8.3.1). Os limites são inclusivos: λ = 90 exato não exige fluência e λ = 140
    exato ainda é aceito. O valor de λ passado é o que governa a recusa (ℓe fica o mesmo)."""
    s = _secao_cp()
    kw = {"nd": 220.0, "beta": math.pi / 2, "le": 4.0, "m1d_a": 40.0, "alfa_b": 1.0}
    acoplado_nm1r(s, lam=90.0, **kw)
    with pytest.raises(ForaDoDominio, match="fluência"):
        acoplado_nm1r(s, lam=90.0 * (1 + 1e-9), **kw)
    acoplado_nm1r(s, lam=90.0 * (1 + 1e-9), fluencia_incluida=True, **kw)
    acoplado_nm1r(s, lam=140.0, fluencia_incluida=True, **kw)
    with pytest.raises(ForaDoDominio, match="140"):
        acoplado_nm1r(s, lam=140.0 * (1 + 1e-9), fluencia_incluida=True, **kw)
    with pytest.raises(ForaDoDominio):
        acoplado_nm1r(s, lam=60.0, **{**kw, "nd": 0.0})


@pytest.mark.norma("NBR 6118", "15.8.3.3.4")
def test_nm1r_monotono_e_limite_curto():
    """Propriedades do pilar-padrão acoplado: com ℓe → 0 a 2ª ordem some e Md,tot → M1d,A (αb = 1); Md,tot cresce
    com ℓe; com αb = 0,4 e pilar curto vale o piso Md,tot ≥ M1d,A."""
    s = _secao_cp()
    base = {"nd": 600.0, "beta": math.pi / 2, "m1d_a": 50.0}
    curto = acoplado_nm1r(s, le=0.05, lam=0.05 * math.sqrt(12) / 0.50, alfa_b=1.0, **base)
    assert curto.md_tot == pytest.approx(50.0, rel=1e-3)
    anterior = curto.md_tot
    for le in (2.0, 4.0, 6.0, 8.0):
        r = acoplado_nm1r(s, le=le, lam=le * math.sqrt(12) / 0.50, alfa_b=1.0, **base)
        assert r.md_tot > anterior
        anterior = r.md_tot
    piso = acoplado_nm1r(s, le=2.0, lam=2.0 * math.sqrt(12) / 0.50, alfa_b=0.4, **base)
    assert piso.md_tot == pytest.approx(50.0, rel=1e-12)
