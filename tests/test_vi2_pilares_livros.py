"""VI.2 — pilares, camada C3 do plano de validação independente: exemplos publicados (classe A) de flexo-compressão
normal e oblíqua e de 2ª ordem local, conferidos contra a NBR 6118:2023 com a Emenda 1:2026.

Fontes (cópia de trabalho na pasta privada do projeto, nunca no repositório; os dois livros são da época da
NBR 6118:2003):
- [A3] Araújo, J. M., *Curso de concreto armado*, v. 3, 3ª ed., Rio Grande: Dunas, 2010.
  §2.9 (p. 36 a 40): exemplos 1 a 3 e Tabela 2.9.1 (flexo-compressão normal, 2 e 4 camadas);
  §5.4 (p. 76 a 79): exemplo 1 e Tabela 5.4.1 (flexo-compressão oblíqua, seção 20 × 40 com 6 barras).
- [CP] Carvalho, R. C. e Pinheiro, L. M., *Cálculo e detalhamento de estruturas usuais de concreto armado*, v. 2, São Paulo:
  Pini, 2009 (ISBN 978-85-7266-188-1). Exemplos 4.7 e 4.8 (p. 288 a 291, ábacos 2 e 5 de flexão normal), 4.11 (p. 294 a 296,
  flexão oblíqua, 8 barras), 5.1 a 5.3 (p. 356 a 367, pilar central curto e medianamente esbelto).

Como o teste compara (decidido antes de rodar, plano C3 e CLAUDE.md: oráculo e tolerância nunca mudam para o código
passar):
1. **Hipóteses do livro reproduzidas no motor**, onde o motor deixa: σcd, Es e o desconto do concreto na área das
   barras (os dois livros usam áreas brutas). O que não dá para reproduzir é a forma do diagrama: os dois livros usam
   o bloco retangular de altura 0,8·x; o motor usa só o parábola-retângulo (NBR 6118:2023, 17.2.2). A tolerância da
   área de aço é uma fração da capacidade do concreto convertida em aço, Ac·σcd/fyd, fixada antes de rodar:
   - [A3] §2.9, programa do autor: 2 % (forma do diagrama, estimada pela resultante 0,8095·x·σ contra 0,8·x·σ) + 1 %
     (ω da Tabela A1 interpolado a 0,01 no exemplo 1) = **3 %·Ac·σcd/fyd**;
   - [CP], leitura de ábaco (ω lido com uma ou duas casas): 2 % + 5 % (meia divisão de 0,1 do ábaco) =
     **7 %·Ac·fcd/fyd** (o ω dos ábacos do [CP] é referido a fcd).
   A estimativa de 2 % da forma do diagrama valeu na flexão normal do [A3] (as 10 linhas da Tabela 2.9.1 passam), mas
   não na oblíqua com 0,80·fcd, onde a diferença chega a 6 %. Ali a tolerância NÃO foi alargada: o teste usa um
   cálculo independente por células, que reproduz o livro com o bloco retangular e o motor com o parábola-retângulo,
   e a diferença fica classificada (D-660). O mesmo cálculo independente (flexão normal) classifica a leitura do
   ábaco do [CP] ex. 5.3.
2. **Diferença de norma** (2003 → 2023 com a Emenda 1:2026) explicada no próprio teste, com o valor do motor no perfil
   atual e o sentido esperado da diferença.

Convenção do núcleo de seção: Mx gira em torno do eixo x e comprime o lado +y; My em torno de y e comprime +x.
[A3] cap. 4 e 5 chama de Mxd = Nd·ex o momento de braço x (é o My do núcleo); [CP] 4.11 idem (μx = ν·ex/hx).
"""
from __future__ import annotations

import math

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.concreto.secao.elu import aproveitamento_n_constante, limites_normal
from estructo.concreto.secao.materiais import PERFIL_2014, PERFIL_2023, Aco
from estructo.pilares.dimensoes import DimensaoInsuficiente, gama_n
from estructo.pilares.esbeltez import analisar_direcao, momento_minimo
from estructo.pilares.pilar_padrao import curvatura_aproximada
from estructo.pilares.verificacao import verificar_arranjo

ES_ARAUJO = 200_000.0           # MPa: [A3] p. 14 usa Es = 20 000 kN/cm²; a NBR 6118 (8.3.5) usa 210 GPa
GAMA_C = 1.4
FYD = 500_000 / 1.15            # kPa


# ------------------------------------------------------------------------------------------------ ferramentas
def _bitola(area_m2: float) -> float:
    return math.sqrt(4.0 * area_m2 / math.pi) * 1000.0


def _secao(b, h, fck, posicoes, as_total, *, sigma_frac=0.85, es=210_000.0, descontar=True, norma=PERFIL_2023):
    """Retângulo b (x) × h (y) com barras de mesma área nas `posicoes` (m) e área total `as_total` (m²).
    `sigma_frac`: σcd = sigma_frac·fcd na hipótese do livro, obtido pelo γc equivalente (σpico = 0,85·fck/γc'),
    sem mudar mais nada para fck ≤ 50 MPa (εc2, εcu e n não dependem de fcd)."""
    gc = GAMA_C * 0.85 / sigma_frac
    aco = Aco(es=es)
    por_posicao = as_total / len(posicoes)
    k = max(1, math.ceil(por_posicao / (math.pi * 0.032 ** 2 / 4.0)))   # áreas grandes: k barras coincidentes ≤ 32 mm
    bar = _bitola(por_posicao / k)
    return SecaoConcreto.retangular(Concreto(fck, gama_c=gc, norma=norma), b, h,
                                    [Barra(x, y, bar, aco) for x, y in posicoes for _ in range(k)],
                                    descontar_concreto_nas_barras=descontar)


def _as_necessaria(fabrica, nd, mx, my, as_max=0.01) -> float:
    """Menor área total (m²) com aproveitamento ≤ 1 (bisseção; o aproveitamento cai com a área de aço).
    `fabrica(as_total)` monta a seção. Devolve 0 se a menor área representável (barras de 3 mm) já basta."""
    def u(a):
        s = fabrica(a)
        if mx == 0.0 and my == 0.0:
            n_min, n_max = limites_normal(s)
            return nd / n_max if nd > 0 else nd / n_min
        return aproveitamento_n_constante(s, nd, mx, my)
    n_barras = len(fabrica(1e-4).barras)
    lo = n_barras * math.pi * 0.003 ** 2 / 4.0
    if u(lo) <= 1.0:
        return 0.0
    hi = as_max
    assert u(hi) <= 1.0, "área máxima da busca não basta"
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if u(mid) <= 1.0:
            hi = mid
        else:
            lo = mid
    return hi


def _camadas(b, h, d_linha, n_camadas, barras_por_camada=2):
    """Camadas igualmente espaçadas entre y = ±(h/2 − d'); barras da camada nos cantos x = ±(b/2 − d')."""
    ys = [h / 2 - d_linha - k * (h - 2 * d_linha) / (n_camadas - 1) for k in range(n_camadas)]
    xs = [-(b / 2 - d_linha), b / 2 - d_linha] if barras_por_camada == 2 else [0.0]
    return [(x, y) for y in ys for x in xs]


# Cálculo independente do motor (N versões, plano C5 item 4, e conferência das divergências com os livros): flexão
# composta normal de seção retangular com duas camadas simétricas (As/2 a d' de cada face), escrito aqui a partir da
# NBR 6118:2023, 17.2.2, sem usar o núcleo de seção do Estructo. Domínios pelos pivôs: 10 ‰ na barra tracionada
# (x ≤ 0,259·d), εcu = 3,5 ‰ na borda (x ≤ h) e 2 ‰ a 3h/7 da borda (x > h); aço bilinear. Concreto: bloco
# retangular 0,8·x (o dos ábacos) ou parábola-retângulo integrada em faixas (o do motor). Áreas brutas. fck ≤ 50.
def _normal_independente(nd, md, base, altura, d_linha, fck, *, es=210_000.0, diagrama="retangulo", faixas=400):
    import numpy as np
    from scipy.optimize import brentq

    sc = 0.85 * fck * 1000.0 / GAMA_C
    d = altura - d_linha
    z = (np.arange(faixas) + 0.5) * altura / faixas          # profundidade das faixas a partir da borda comprimida

    def esforcos(x, a_s):
        if x <= 0.0035 / 0.0135 * d:
            k = 0.010 / (d - x)
        elif x <= altura:
            k = 0.0035 / x
        else:
            k = 0.002 / (x - 3.0 * altura / 7.0)
        if diagrama == "retangulo":
            y = min(0.8 * x, altura)
            fc, mc = sc * base * y, sc * base * y * (altura / 2 - y / 2)
        else:
            e = k * (x - z) * 1000.0
            sig = np.where(e <= 0.0, 0.0, np.where(e >= 2.0, sc, sc * (1.0 - (1.0 - e / 2.0) ** 2)))
            fc = float(np.sum(sig)) * base * altura / faixas
            mc = float(np.sum(sig * (altura / 2 - z))) * base * altura / faixas
        s1 = max(-FYD, min(FYD, k * (x - d_linha) * es * 1000.0))
        s2 = max(-FYD, min(FYD, k * (x - d) * es * 1000.0))
        return fc + a_s / 2 * (s1 + s2), mc + a_s / 2 * (s1 - s2) * (altura / 2 - d_linha)

    def m_resistente(a_s):
        try:
            x = brentq(lambda x: esforcos(x, a_s)[0] - nd, 1e-6, 100.0 * altura, xtol=1e-12)
        except ValueError:
            return -math.inf
        return esforcos(x, a_s)[1]

    if m_resistente(0.0) >= md:
        return 0.0
    lo, hi = 0.0, 0.02
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if m_resistente(mid) >= md:
            hi = mid
        else:
            lo = mid
    return hi


@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.parametrize("d_linha, n, m", [(0.03, 367.0, 110.0), (0.03, 643.0, 55.0), (0.03, 1010.0, 55.0),
                                           (0.03, 0.0, 110.0), (0.075, 918.0, 28.0), (0.075, 918.0, 56.0)])
def test_normal_motor_igual_ao_calculo_independente(d_linha, n, m):
    """N versões: o motor (parábola-retângulo, áreas brutas) e o cálculo independente acima, com o mesmo diagrama,
    dão a mesma área de aço nos domínios 2 a 5 (casos do [CP] 4.7 e 4.8). Tolerância fixada antes de rodar: 0,5 %
    da capacidade do concreto em aço (0,5 %·Ac·σcd/fyd), folga para as 400 faixas da integração independente."""
    b, h = 0.20, 0.30
    motor = _cp_normal(d_linha, n, m)
    indep = _normal_independente(1.4 * n, 1.4 * m, b, h, d_linha, 30, diagrama="parabola")
    tol = 0.005 * b * h * 0.85 * 30_000 / GAMA_C / FYD
    assert motor == pytest.approx(indep, abs=tol), (motor * 1e4, indep * 1e4, tol * 1e4)


# ======================================================================== [A3] §2.9: flexo-compressão normal
# Tabela 2.9.1 (p. 40): Nk = 410 kN, e = 25 cm, seção 20 × 40, d' = 4 cm, CA-50, γf = 1,4. Exemplo 1: 2 camadas;
# exemplo 2: 4 camadas. Hipóteses do livro: σcd = 0,85·fcd (p. 14 e 37), Es = 200 GPa, sem desconto do concreto
# nas barras (eq. 2.5.x, áreas brutas). As (cm²) por fck (MPa):
ARAUJO_2_9_1 = {
    2: {20: 15.70, 25: 12.41, 30: 10.63, 40: 9.00, 50: 8.03},
    4: {20: 24.95, 25: 21.31, 30: 18.53, 40: 13.86, 50: 10.93},
}


@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.norma("NBR 6118", "8.2.10.1")
@pytest.mark.parametrize("camadas", (2, 4))
@pytest.mark.parametrize("fck", (20, 25, 30, 40, 50))
def test_araujo_tabela_2_9_1_flexo_compressao_normal(camadas, fck):
    b, h, dl = 0.20, 0.40, 0.04
    nd, md = 1.4 * 410.0, 1.4 * 410.0 * 0.25
    pos = _camadas(b, h, dl, camadas)
    # perfil 2014: sem ηc, como a 2003 (para fck ≤ 50 MPa as duas têm o mesmo diagrama)
    livro = _as_necessaria(lambda a: _secao(b, h, fck, pos, a, es=ES_ARAUJO, descontar=False, norma=PERFIL_2014),
                           nd, md, 0.0)
    esperado = ARAUJO_2_9_1[camadas][fck] * 1e-4
    tol = 0.03 * b * h * 0.85 * fck * 1000 / GAMA_C / FYD
    assert livro == pytest.approx(esperado, abs=tol), (livro * 1e4, esperado * 1e4, tol * 1e4)


@pytest.mark.norma("NBR 6118", "8.2.10.1")
def test_araujo_tabela_2_9_1_diferenca_de_norma_no_fck_50():
    """Diferença 2003 → 2023: a NBR 6118:2023 (8.2.10.1) reduz o pico do diagrama por ηc = (40/fck)^(1/3) acima de
    40 MPa; a 2003 não tinha ηc. No fck = 50: ηc = 0,8^(1/3) = 0,9283, σcd 7,2 % menor e mais aço. Conferência
    independente: o perfil 2023 dá a mesma área que o perfil 2014 com γc = 1,4/ηc (mesmo σpico)."""
    b, h = 0.20, 0.40
    nd, md = 1.4 * 410.0, 1.4 * 410.0 * 0.25
    pos = _camadas(b, h, 0.04, 2)
    eta = (40.0 / 50.0) ** (1.0 / 3.0)
    as_2003 = _as_necessaria(lambda a: _secao(b, h, 50, pos, a, es=ES_ARAUJO, descontar=False, norma=PERFIL_2014),
                             nd, md, 0.0)
    as_2023 = _as_necessaria(lambda a: _secao(b, h, 50, pos, a, es=ES_ARAUJO, descontar=False, norma=PERFIL_2023),
                             nd, md, 0.0)
    eq = _as_necessaria(lambda a: _secao(b, h, 50, pos, a, sigma_frac=0.85 * eta, es=ES_ARAUJO, descontar=False,
                                         norma=PERFIL_2014), nd, md, 0.0)
    assert as_2023 > as_2003
    assert as_2023 == pytest.approx(eq, rel=1e-6)
    # no fck ≤ 40 os dois perfis coincidem (ηc = 1)
    a14 = _as_necessaria(lambda a: _secao(b, h, 40, pos, a, es=ES_ARAUJO, descontar=False, norma=PERFIL_2014),
                         nd, md, 0.0)
    a23 = _as_necessaria(lambda a: _secao(b, h, 40, pos, a, es=ES_ARAUJO, descontar=False, norma=PERFIL_2023),
                         nd, md, 0.0)
    assert a23 == pytest.approx(a14, rel=1e-9)


def test_araujo_exemplo_1_solucao_adotada_no_perfil_atual():
    """[A3] p. 37: 4φ16 em cada camada (16,08 cm²) para As,nec = 15,70 cm² (folga de 2,4 %). Barras de 16 mm em
    x = −6, −2, 2, 6 cm, camadas a 4 cm das faces, Nd = 574 kN, Md = 143,5 kN·m.
    Sem o desconto do concreto na área das barras (como o livro), a solução resiste no motor com a norma atual
    (parábola-retângulo, Es = 210 GPa): aproveitamento ≤ 1. Com o desconto (padrão do motor, a favor da segurança:
    a barra ocupa o lugar do concreto), a camada comprimida perde As·σcd = 8,04·1,214 = 9,8 kN e o aproveitamento
    sobe; a folga de 2,4 % do livro não cobre isso. Achado registrado no diário do VI.2: não é erro, é a hipótese
    das áreas brutas do livro, que a NBR 6118 não fixa (D-660)."""
    b, h = 0.20, 0.40
    xs = (-0.06, -0.02, 0.02, 0.06)
    barras = [Barra(x, y, 16.0) for x in xs for y in (-0.16, 0.16)]
    nd, md = 1.4 * 410.0, 1.4 * 410.0 * 0.25
    bruto = SecaoConcreto.retangular(Concreto(20), b, h, barras, descontar_concreto_nas_barras=False)
    liquido = SecaoConcreto.retangular(Concreto(20), b, h, barras)
    u_bruto = aproveitamento_n_constante(bruto, nd, md, 0.0)
    u_liquido = aproveitamento_n_constante(liquido, nd, md, 0.0)
    assert u_bruto <= 1.0
    assert u_liquido > u_bruto


# ======================================================================== [A3] §5.4: flexo-compressão oblíqua
# Exemplo 1 (p. 76, fig. 5.4.1): 20 × 40 cm, 6 barras (3 por face de 40 cm) a 4 cm das faces, fck = 20, CA-50.
# Hipóteses do cap. 4 (p. 54): bloco retangular 0,8·x0 com σcd = 0,80·fcd em qualquer caso (a favor da segurança),
# Es = 200 GPa, áreas brutas. Tabela 5.4.1 (p. 78): Nk (kN), Mxk e Myk (kN·cm, Mxk de braço x), As (cm²).
ARAUJO_5_4_1 = [
    (500.0, 0.0, 0.0, 0.0),
    (800.0, 0.0, 0.0, 5.14),
    (800.0, 2000.0, 0.0, 14.08),
    (800.0, 0.0, 4000.0, 13.69),
    (800.0, 2000.0, 2000.0, 15.90),
    (800.0, 2000.0, 4000.0, 20.48),
]
POS_5_4_1 = [(x, y) for x in (-0.06, 0.06) for y in (-0.16, 0.0, 0.16)]


def _obliqua_independente(a_s, nd, mx, my, diagrama, *, celulas=(100, 200)):
    """Cálculo independente do núcleo (N versões): |M| resistente da seção do [A3] fig. 5.4.1 na direção do momento
    (Mx, My), com N = nd e área total a_s, nas hipóteses do [A3] cap. 4 (σcd = 0,80·fcd, Es = 200 GPa, áreas
    brutas). Concreto em células de 2 mm; `diagrama` = "retangulo" (bloco 0,8·x0 a partir do canto mais comprimido,
    o do livro) ou "parabola" (parábola-retângulo, o do motor). Domínios pelos pivôs da NBR 6118, 17.2.2, medidos
    na direção normal à linha neutra (inclinação α)."""
    import numpy as np
    from scipy.optimize import brentq

    b, h = 0.20, 0.40
    nxc, nyc = celulas
    xs = (np.arange(nxc) + 0.5) / nxc * b - b / 2
    ys = (np.arange(nyc) + 0.5) / nyc * h - h / 2
    gx, gy = np.meshgrid(xs, ys)
    da = b * h / gx.size
    sc = 0.80 * 20_000 / GAMA_C
    es = ES_ARAUJO * 1000.0

    def esforcos(alfa, x0):
        c, s_ = math.cos(alfa), math.sin(alfa)
        cantos = [px * b / 2 * c + py * h / 2 * s_ for px in (-1, 1) for py in (-1, 1)]
        topo, altura = max(cantos), max(cantos) - min(cantos)
        prof = topo - (gx * c + gy * s_)
        pb = [topo - (x * c + y * s_) for x, y in POS_5_4_1]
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
        n_, mx_, my_ = float(sig.sum()) * da, float((sig * gy).sum()) * da, float((sig * gx).sum()) * da
        for (bx, by), p in zip(POS_5_4_1, pb):
            ss = max(-FYD, min(FYD, k * (x0 - p) * es))
            n_ += ss * a_s / 6
            mx_ += ss * a_s / 6 * by
            my_ += ss * a_s / 6 * bx
        return n_, mx_, my_

    def ponto(alfa):
        x0 = brentq(lambda x: esforcos(alfa, x)[0] - nd, 1e-5, 20.0, xtol=1e-12)
        return esforcos(alfa, x0)

    beta = math.atan2(mx, my)

    def dif(alfa):
        _, mx_, my_ = ponto(alfa)
        return math.remainder(math.atan2(mx_, my_) - beta, 2.0 * math.pi)

    alfas = np.linspace(0.0, 2.0 * math.pi, 73)
    ds = [dif(a) for a in alfas]
    for k in range(len(alfas) - 1):
        if ds[k] == 0.0 or (ds[k] * ds[k + 1] < 0.0 and abs(ds[k] - ds[k + 1]) < math.pi):
            alfa = alfas[k] if ds[k] == 0.0 else brentq(dif, alfas[k], alfas[k + 1], xtol=1e-12)
            _, mx_, my_ = ponto(alfa)
            return math.hypot(mx_, my_)
    raise AssertionError("direção não encontrada")


@pytest.mark.norma("NBR 6118", "17.2.5")
@pytest.mark.parametrize("nk, mxk, myk, as_cm2", [r for r in ARAUJO_5_4_1 if r[1] or r[2]])
def test_araujo_tabela_5_4_1_flexo_compressao_obliqua(nk, mxk, myk, as_cm2):
    """Três conferências por linha da Tabela 5.4.1 (tolerâncias fixadas antes de rodar: 1 % do momento, folga para
    as células de 2 mm da integração independente):
    a) o cálculo independente com o bloco retangular do livro, com a área do livro, resiste exatamente ao momento
       solicitante (reproduz o livro: valida o cálculo independente contra a fonte A);
    b) o mesmo cálculo com o parábola-retângulo, com a área do motor, resiste exatamente ao momento (N versões:
       valida o núcleo do motor);
    c) a diferença entre a área do motor e a do livro é, portanto, só do diagrama do concreto. DIVERGÊNCIA
       CLASSIFICADA (D-660): na oblíqua desta seção o parábola-retângulo (17.2.2, diagrama de referência da norma)
       pede de 4 % a 6 % mais aço que o bloco 0,8·x0 com 0,80·fcd do livro (o bloco retangular é a simplificação
       admitida pela norma). O motor fica do lado da segurança."""
    nd = 1.4 * nk
    my_n = 1.4 * mxk / 100.0             # braço x no livro → My no núcleo
    mx_n = 1.4 * myk / 100.0
    m = math.hypot(mx_n, my_n)
    livro = as_cm2 * 1e-4
    assert _obliqua_independente(livro, nd, mx_n, my_n, "retangulo") == pytest.approx(m, rel=0.01)
    motor = _as_necessaria(lambda a: _secao(0.20, 0.40, 20, POS_5_4_1, a, sigma_frac=0.80, es=ES_ARAUJO,
                                            descontar=False, norma=PERFIL_2014), nd, mx_n, my_n)
    assert _obliqua_independente(motor, nd, mx_n, my_n, "parabola") == pytest.approx(m, rel=0.01)
    assert motor >= livro


def test_araujo_5_4_1_sem_momento_nk_500_dispensa_armadura():
    """Linha Nk = 500 kN, M = 0: Nd = 700 kN < 0,80·fcd·Ac = 914 kN, As = 0 (o livro e o motor)."""
    calc = _as_necessaria(lambda a: _secao(0.20, 0.40, 20, POS_5_4_1, a, sigma_frac=0.80, es=ES_ARAUJO,
                                           descontar=False, norma=PERFIL_2014), 700.0, 0.0, 0.0)
    assert calc == 0.0


def test_araujo_5_4_1_compressao_centrada_a_mao():
    """Linha Nk = 800, M = 0, conferida em forma fechada (camada C2) nas hipóteses do livro e na norma atual.
    Livro: Nd = σcd·Ac + As·σs(2 ‰), σcd = 0,80·fcd = 1,1429 kN/cm², σs = 2 ‰·200 GPa = 40 kN/cm²:
    As = (1 120 − 1,1429·800)/40 = 5,14 cm² (o valor da tabela).
    Norma atual (NBR 6118:2023, 17.2.2 e 8.3.5): σcd = 0,85·fcd = 1,2143 kN/cm², Es = 210 GPa (σs = 42 kN/cm²) e
    desconto do concreto nas barras: As = (1 120 − 1,2143·800)/(42 − 1,2143) = 3,64 cm². A diferença (−29 %) é só de
    hipótese: 0,80·fcd é o redutor que a 17.2.2 dá ao bloco retangular quando a largura diminui para a fibra mais
    comprimida, e o livro o usa sempre na oblíqua por simplicidade; o parábola-retângulo usa 0,85."""
    nd, ac = 1120.0, 0.08
    s_livro = 0.80 * 20_000 / 1.4
    as_livro = (nd - s_livro * ac) / (0.002 * ES_ARAUJO * 1000)
    assert as_livro * 1e4 == pytest.approx(5.14, abs=0.005)
    sec = _secao(0.20, 0.40, 20, POS_5_4_1, as_livro, sigma_frac=0.80, es=ES_ARAUJO, descontar=False,
                 norma=PERFIL_2014)
    assert limites_normal(sec)[1] == pytest.approx(nd, rel=1e-9)
    s_atual = 0.85 * 20_000 / 1.4
    as_atual = (nd - s_atual * ac) / (0.002 * 210_000_000 - s_atual)
    assert as_atual * 1e4 == pytest.approx(3.64, abs=0.01)
    sec = _secao(0.20, 0.40, 20, POS_5_4_1, as_atual)
    assert limites_normal(sec)[1] == pytest.approx(nd, rel=1e-9)


# ======================================================================== [CP] ex. 4.7 e 4.8: ábacos de flexão normal
# Hipóteses do [CP] (§4.4.1 e eq. 4.12 a 4.14, p. 276 a 278): σcd = 0,85·fcd, áreas brutas (o concreto não é
# descontado no lugar das barras), Es da NBR 6118 (210 GPa).
# Ex. 4.4/4.7 (p. 287 a 289): seção 20 × 30 cm (h = 30 no plano do momento), d' = 3 cm (d'/h = 0,10, ábaco 2),
# As/2 em cada face, fck = 30 MPa, CA-50, γf = 1,4. Tabela 4.3: N (kN, característico), M (kN·m), ω, As (cm²).
# Situação 1 é tração (N < 0). Ex. 4.8 (p. 290 e 291): mesma seção, d' = 3 cm (A, ábaco 2) e 7,5 cm (B, ábaco 5).
# ERRATA anotada: o texto do 4.8 b) diz M = 41 kN·m, mas a Tabela 4.4 e o μ = 0,20 usam M = 56 kN·m
# (μ = 1,4·56/(0,20·0,30²·21 429) = 0,203); o teste usa 56, que é o valor coerente com o ω do livro.
CP_4_7 = [
    (1, -276.0, 0.0, 8.9),
    (2, 0.0, 110.0, 29.6),
    (3, 367.0, 110.0, 21.9),
    (4, 643.0, 55.0, 11.8),
    (5, 367.0, 28.0, 0.0),
    (6, 1010.0, 55.0, 23.7),
    (7, 937.0, 0.0, 5.9),
]
CP_4_8 = [
    ("a-A", 0.03, 918.0, 28.0, 12.4),
    ("b-A", 0.03, 918.0, 56.0, 20.7),
    ("a-B", 0.075, 918.0, 28.0, 12.4),
    ("b-B", 0.075, 918.0, 56.0, 26.6),
]


def _cp_normal(d_linha, n, m):
    b, h, fck = 0.20, 0.30, 30
    pos = [(x, y) for x in (-(b / 2 - d_linha), b / 2 - d_linha) for y in (-(h / 2 - d_linha), h / 2 - d_linha)]
    nd, md = 1.4 * n, 1.4 * m

    def fab(a):
        return _secao(b, h, fck, pos, a, descontar=False, norma=PERFIL_2014)
    if nd < 0.0 and md == 0.0:
        return -nd / FYD                        # tração pura: só o aço (forma fechada)
    return _as_necessaria(fab, nd, md, 0.0)


@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.parametrize("sit, n, m, as_cm2", CP_4_7)
def test_carvalho_pinheiro_exemplo_4_7(sit, n, m, as_cm2):
    tol = 0.07 * 0.20 * 0.30 * 30_000 / GAMA_C / FYD
    calc = _cp_normal(0.03, n, m)
    assert calc == pytest.approx(as_cm2 * 1e-4, abs=tol), (sit, calc * 1e4, as_cm2, tol * 1e4)


@pytest.mark.norma("NBR 6118", "17.2.2")
@pytest.mark.parametrize("caso, d_linha, n, m, as_cm2", CP_4_8)
def test_carvalho_pinheiro_exemplo_4_8(caso, d_linha, n, m, as_cm2):
    tol = 0.07 * 0.20 * 0.30 * 30_000 / GAMA_C / FYD
    calc = _cp_normal(d_linha, n, m)
    assert calc == pytest.approx(as_cm2 * 1e-4, abs=tol), (caso, calc * 1e4, as_cm2, tol * 1e4)


def test_carvalho_pinheiro_4_8_cobrimento_maior_pede_mais_aco():
    """Conclusão do livro (p. 291): com M grande (b), d' de 3 → 7,5 cm aumenta a armadura (20,7 → 26,6 cm²); com M
    pequeno (a), praticamente não muda. O motor tem de reproduzir os dois sentidos."""
    a_a, a_b = _cp_normal(0.03, 918.0, 28.0), _cp_normal(0.075, 918.0, 28.0)
    b_a, b_b = _cp_normal(0.03, 918.0, 56.0), _cp_normal(0.075, 918.0, 56.0)
    assert b_b - b_a > 3e-4
    assert abs(a_b - a_a) < abs(b_b - b_a)


# ======================================================================== [CP] ex. 4.11: flexão oblíqua
# P. 294 a 296: seção 30 (x) × 60 (y) cm, Nd = 1 550 kN, ex = 7,5 cm e ey = 20 cm, fck = 20, CA-50, d' = 3 cm.
# Alternativa adotada: 8 barras (uma em cada canto e uma no meio de cada face), ω = 0,67 → As = 39,6 cm²; 8φ25
# (40 cm²). Momentos no núcleo: My = Nd·ex = 116,25 kN·m (braço x), Mx = Nd·ey = 310 kN·m.
POS_CP_4_11 = [(-0.12, -0.27), (0.0, -0.27), (0.12, -0.27), (-0.12, 0.0), (0.12, 0.0), (-0.12, 0.27), (0.0, 0.27),
               (0.12, 0.27)]


@pytest.mark.norma("NBR 6118", "17.2.5")
def test_carvalho_pinheiro_exemplo_4_11_obliqua():
    nd = 1550.0
    mx, my = nd * 0.20, nd * 0.075
    tol = 0.07 * 0.30 * 0.60 * 20_000 / GAMA_C / FYD
    calc = _as_necessaria(lambda a: _secao(0.30, 0.60, 20, POS_CP_4_11, a, descontar=False, norma=PERFIL_2014),
                          nd, mx, my)
    assert calc == pytest.approx(39.6e-4, abs=tol), (calc * 1e4, tol * 1e4)
    # Norma atual (perfil 2023, desconto do concreto nas barras, padrão do motor): a área pedida pode passar dos
    # 40 cm² do 8φ25 adotado pelo livro (folga de 1 % sobre os 39,6 cm² lidos no ábaco), mas não além da
    # tolerância de leitura do ábaco.
    atual = _as_necessaria(lambda a: _secao(0.30, 0.60, 20, POS_CP_4_11, a), nd, mx, my)
    assert atual <= 40.0e-4 + tol, (atual * 1e4, tol * 1e4)


# ======================================================================== [CP] ex. 5.1 a 5.3: pilar central
@pytest.mark.norma("NBR 6118", "17.3.5.3.1")
def test_carvalho_pinheiro_exemplo_5_1_armadura_minima():
    """Ex. 5.1 (p. 356 a 360): pilar central curto 30 × 30, Nk = 200 kN, fck = 20, CA-50. ω = 0 no ábaco, então
    vale a armadura mínima: 0,15·Nd/fyd = 0,15·280/43,48 = 0,97 cm² < 0,4 %·Ac = 3,6 cm² → As,mín = 3,6 cm².
    O livro adota 4φ10 (3,2 cm², "11 % menor que As,mín, o que foi considerado razoável"). A NBR 6118:2023
    (17.3.5.3.1) não admite essa tolerância: o motor tem de recusar 4φ10 e aceitar 4φ12,5 (4,9 cm²)."""
    nd = 1.4 * 200.0
    assert 0.15 * nd / FYD * 1e4 == pytest.approx(0.966, abs=0.001)
    def sec(phi):
        return SecaoConcreto.retangular(Concreto(20), 0.30, 0.30,
                                        [Barra(sx * 0.12, sy * 0.12, phi) for sx in (-1, 1) for sy in (-1, 1)])
    v10 = next(v for v in verificar_arranjo(sec(10.0), [("c", nd, 0.0, 0.0)], aproveitamento=False)
               if v.item == "17.3.5.3.1")
    assert v10.limite * 1e4 == pytest.approx(3.6, rel=1e-9)
    assert not v10.ok
    v125 = next(v for v in verificar_arranjo(sec(12.5), [("c", nd, 0.0, 0.0)], aproveitamento=False)
                if v.item == "17.3.5.3.1")
    assert v125.ok
    # e1,mín do livro (p. 358): 0,015 + 0,03·0,30 = 0,024 m → M = 200·0,024 = 4,8 kN·m (característico)
    assert momento_minimo(200.0, 0.30) == pytest.approx(4.8, rel=1e-12)


@pytest.mark.norma("NBR 6118", "15.8.3.3.2")
def test_carvalho_pinheiro_exemplo_5_2_medianamente_esbelto():
    """Ex. 5.2 (p. 361 a 363): pilar central 20 × 20, Nk = 200 kN, fck = 20, ℓe = 2,98 m (livro).
    λ = 3,46·2,98/0,20 = 52 (> 35: 2ª ordem); e1,mín = 0,015 + 0,03·0,20 = 0,021 m; ν = 1,4·200/(0,04·14 286) = 0,49;
    e2 = ℓe²/10·0,005/[(ν + 0,5)·h] = 0,888·0,005/0,198 = 0,022 m. Mesma conta na NBR 6118:2023 (15.8.2,
    15.8.3.3.2 e 11.3.3.4.3 sem mudança desde 2003)."""
    nd, h, le = 280.0, 0.20, 2.98
    fcd = 20_000 / 1.4
    r = analisar_direcao(nd=nd, m_topo=0.0, m_base=0.0, h=h, inercia=h ** 4 / 12, area=h * h, le=le, fcd=fcd)
    assert r.lam == pytest.approx(52.0, abs=0.5)
    assert not r.dispensa
    assert r.m1d_a / nd == pytest.approx(0.021, rel=1e-9)
    c = curvatura_aproximada(nd=nd, h=h, ac=h * h, fcd=fcd, le=le, lam=r.lam, m1d_a=r.m1d_a, alfa_b=r.alfa_b)
    assert c.nu == pytest.approx(0.49, abs=0.005)
    assert c.m2 / nd == pytest.approx(0.022, abs=0.0005)
    # μ do livro: (0,021 + 0,022)/0,20·0,49 = 0,105 → ω = 0 no ábaco 3 → armadura mínima 0,4 %·Ac = 1,6 cm²
    assert c.md_tot / (h * h * h * fcd) == pytest.approx(0.105, abs=0.002)


@pytest.mark.norma("NBR 6118", "13.2.3")
def test_carvalho_pinheiro_exemplo_5_3_b_12_cm_nao_e_mais_permitido():
    """Ex. 5.3 (p. 364 a 367): pilar central 12 × 30 cm, γn = 1,35 pela Tabela 13.1 da NBR 6118:2003 (que ia até
    12 cm: 1,95 − 0,05·12). Diferença de norma: desde a 2014 a menor dimensão é 14 cm (13.2.3), e a 2023 manteve;
    o motor recusa b = 12 cm. As contas de 2ª ordem do livro seguem conferidas no teste seguinte, com o γn dado."""
    with pytest.raises(DimensaoInsuficiente):
        gama_n(0.12)
    assert 1.95 - 0.05 * 12 == pytest.approx(1.35)


@pytest.mark.norma("NBR 6118", "15.8.3.3.2")
def test_carvalho_pinheiro_exemplo_5_3_segunda_ordem_e_armadura():
    """Ex. 5.3, com o γn = 1,35 do livro aplicado à mão: Nd = 1,35·1,4·200 = 378 kN, fck = 20, ℓex = 2,90 m (h = 12),
    ℓey = 3,08 m (h = 30). λx = 84 e λy = 35,5 (> 35, as duas direções com 2ª ordem); e1,mín,x = 0,018 m,
    e1,mín,y = 0,024 m; ν = 0,735; e2x = 2,9²/10·0,005/(1,235·0,12) = 0,028 m; e2y = 0,013 m.
    Armadura (ábaco 5, d'/h = 0,25: As/2 em cada face de 30 cm, a 3 cm da face; 6 barras por face): direção x com
    μ = (0,018 + 0,028)/0,12·0,735 = 0,28 (com 0,0186 sem arredondar: 0,285) → ω = 1,17 → As = 13,84 cm²; a direção y (ω = 0,25) não governa.
    Diferença de norma: a 2003 verificava cada direção à parte (fig. 5.24); a 2023 (11.3.3.4.3) pede também a
    envoltória mínima elíptica com a 2ª ordem, que fica fora do segmento entre os dois pontos dos eixos. Logo a área
    pela 2023 não pode ser menor que a do livro; o teste confere o sentido."""
    nd, fcd = 378.0, 20_000 / 1.4
    b, h = 0.12, 0.30
    rx = analisar_direcao(nd=nd, m_topo=0.0, m_base=0.0, h=b, inercia=h * b ** 3 / 12, area=b * h, le=2.90, fcd=fcd)
    ry = analisar_direcao(nd=nd, m_topo=0.0, m_base=0.0, h=h, inercia=b * h ** 3 / 12, area=b * h, le=3.08, fcd=fcd)
    assert rx.lam == pytest.approx(84.0, abs=0.5) and not rx.dispensa
    assert ry.lam == pytest.approx(35.5, abs=0.1) and ry.lambda_1 == 35.0 and not ry.dispensa
    # e1,mín,x = 0,015 + 0,03·0,12 = 0,0186 m (o livro arredonda para 0,018); e1,mín,y = 0,024 m
    assert rx.m1d_a / nd == pytest.approx(0.0186, rel=1e-9)
    assert ry.m1d_a / nd == pytest.approx(0.024, rel=1e-9)
    cx = curvatura_aproximada(nd=nd, h=b, ac=b * h, fcd=fcd, le=2.90, lam=rx.lam, m1d_a=rx.m1d_a, alfa_b=1.0)
    cy = curvatura_aproximada(nd=nd, h=h, ac=b * h, fcd=fcd, le=3.08, lam=ry.lam, m1d_a=ry.m1d_a, alfa_b=1.0)
    assert cx.nu == pytest.approx(0.735, abs=0.001)
    assert cx.m2 / nd == pytest.approx(0.028, abs=0.0005)
    assert cy.m2 / nd == pytest.approx(0.013, abs=0.0005)
    # armadura da direção x (momento de braço x → My no núcleo; seção 12 em x por 30 em y), hipóteses do [CP]
    pos = [(sx * 0.03, -0.12 + k * 0.048) for sx in (-1, 1) for k in range(6)]
    def fab(a, norma=PERFIL_2014, descontar=False):
        return _secao(b, h, 20, pos, a, descontar=descontar, norma=norma)
    tol = 0.07 * b * h * fcd / FYD
    # DIVERGÊNCIA CLASSIFICADA (D-660): o ω = 1,17 lido pelo livro no ábaco 5 (ν = 0,735, μ = 0,28) não é reproduzido.
    # O cálculo independente com o bloco retangular dos ábacos e o μ do livro (e = 0,018 + 0,028 m) dá ω ≈ 1,02,
    # As ≈ 12,1 cm², fora da tolerância de leitura em relação aos 13,84 cm² do livro. O livro fica a favor da
    # segurança; o motor concorda com o cálculo independente, não com a leitura do ábaco.
    md_livro = nd * (0.018 + 0.028)
    indep_livro = _normal_independente(nd, md_livro, h, b, 0.03, 20, diagrama="retangulo")
    assert abs(indep_livro - 13.84e-4) > tol, (indep_livro * 1e4, tol * 1e4)
    assert indep_livro < 13.84e-4
    as_x = _as_necessaria(fab, nd, 0.0, cx.md_tot)
    indep = _normal_independente(nd, cx.md_tot, h, b, 0.03, 20, diagrama="parabola")
    assert as_x == pytest.approx(indep, abs=0.005 * b * h * 0.85 * fcd / FYD), (as_x * 1e4, indep * 1e4)
    assert as_x < 13.84e-4
    # 2023: envoltória mínima elíptica com a 2ª ordem (eixos Md,tot,x e Md,tot,y): área ≥ a do livro por direção
    pontos = [(cy.md_tot * math.sin(t), cx.md_tot * math.cos(t)) for t in (k * math.pi / 12 for k in range(7))]
    def u_env(a):
        s = fab(a, PERFIL_2023, descontar=True)
        return max(aproveitamento_n_constante(s, nd, mx, my) for mx, my in pontos)
    lo, hi = 1e-4, 0.01
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if u_env(mid) <= 1.0:
            hi = mid
        else:
            lo = mid
    assert hi >= as_x * (1 - 1e-6)
