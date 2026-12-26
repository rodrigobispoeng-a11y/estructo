"""MET.7: flambagem elástica dos perfis formados a frio por faixas finitas. Oráculos: coeficientes de flambagem de placa (Timoshenko
e Gere, Theory of Elastic Stability, 2ª ed., cap. 9), fórmulas da barra de seção I duplamente simétrica (idem, caps. 5 e 6), Direct
Strength Method (DSM) Design Guide do AISI (Schafer, 2006, figs. 4, 5 e 12) e a curva do CUFSM, pelo pacote pycufsm 0.2.0."""
import math

import numpy as np
import pytest

from estructo.aco import faixas_finitas as ff
from estructo.aco import perfis_dobrados as pd
from estructo.modelo.perfis_metalicos import U_DOBRADO, UE_DOBRADO, catalogo

POL = 25.4
APOIO, ENGASTE = (0, 1, 2), (0, 1, 2, 3)


def _centro(l):
    """(A, yg, Ix) da linha média."""
    p = np.array(l.nos)
    a, b = p[:-1], p[1:]
    da = np.hypot(*(b - a).T) * l.t
    ym = (a[:, 1] + b[:, 1]) / 2
    yg = (da * ym).sum() / da.sum()
    return da.sum(), yg, (da * ((ym - yg) ** 2 + (b[:, 1] - a[:, 1]) ** 2 / 12)).sum()


@pytest.mark.parametrize("esq, dir_, tensao, a, k", [
    (APOIO, (0, 1), ff.Tensao(1), 100, 4.0),
    (APOIO, (0, 1), ff.Tensao(1, -1 / 100), 98, 7.81),                     # compressão numa borda e zero na outra
    (APOIO, (0, 1), ff.Tensao(1, -2 / 100), 66.7, 23.9),                   # flexão pura
    (ENGASTE, (0, 1, 3), ff.Tensao(1), 66.1, 6.97),
    (APOIO, (), ff.Tensao(1), 1000, 0.425 + 0.01),                         # borda livre: 0,425 + (b/a)²
    (ENGASTE, (), ff.Tensao(1), 163.5, 1.277)])
def test_coeficientes_de_placa(esq, dir_, tensao, a, k):
    n = 10
    s = ff.Secao([(100 * i / n, 0) for i in range(n + 1)], [(i, i + 1, 1.0) for i in range(n)], tensao,
                 [(0, g) for g in esq] + [(n, g) for g in dir_])
    assert s.fator(a) / (math.pi ** 2 * ff.E / 12 / (1 - ff.NI ** 2) / 100 ** 2) == pytest.approx(k, rel=5e-3)


def test_barra_longa_igual_as_formulas_da_flambagem_global():
    """I de mesas 100 e altura 200 entre eixos, t = 5, sem a flambagem das chapas: flexão, torção e flambagem lateral."""
    h, b, t, comp = 200.0, 100.0, 5.0, 4000.0
    nos = [(0, h * i / 8) for i in range(9)] + [(b * i / 16, y) for y in (0, h) for i in range(-8, 9) if i]
    paredes = [(i, i + 1, t) for i in range(8)]
    for alma, k in ((0, 9), (8, 25)):                                      # 16 faixas por mesa: a faixa linear enrijece com a largura²
        mesa = [*range(k, k + 8), alma, *range(k + 8, k + 16)]
        paredes += [(i, j, t) for i, j in zip(mesa, mesa[1:])]
    area, iy, ix = (2 * b + h) * t, 2 * t * b ** 3 / 12, t * h ** 3 / 12 + 2 * b * t * (h / 2) ** 2
    j, cw, g = (2 * b + h) * t ** 3 / 3, iy * h ** 2 / 4, ff.E / 2 / (1 + ff.NI)
    ney = math.pi ** 2 * ff.E * iy / comp ** 2
    nez = (g * j + math.pi ** 2 * ff.E * cw / comp ** 2) * area / (ix + iy)
    n = ff.Secao(nos, paredes, ff.Tensao(1)).fator(comp) * area
    assert n == pytest.approx(min(ney, nez), rel=5e-3)
    presa = ff.Secao(nos, paredes, ff.Tensao(1), [(0, 0), (8, 0)]).fator(comp) * area      # sem sair para o lado e sem girar
    nex = math.pi ** 2 * ff.E * ix / comp ** 2
    assert presa == pytest.approx(nex / (1 + nex / (g * h * t)), rel=0.01)                  # com a deformação por cortante da alma
    m = ff.Secao(nos, paredes, ff.Tensao(-1, 0, 2 / h)).fator(comp) * ix / (h / 2)
    assert m == pytest.approx(math.sqrt(ney * (g * j + math.pi ** 2 * ff.E * cw / comp ** 2)), rel=0.02)


@pytest.mark.parametrize("forma, h, b, d, angulo, py, my, nl, nd, ml, md", [
    ("Ue", 9.0, 2.5, 0.773, 90, 48.42, 126.55, 0.12, 0.27, 0.67, 0.85),
    ("Ze", 8.0, 2.25, 0.91, 50, 45.23, 107.53, 0.16, 0.29, 0.85, 0.77)])
def test_guia_do_metodo_da_resistencia_direta(forma, h, b, d, angulo, py, my, nl, nd, ml, md):
    """Perfis 9CS2.5x059 e 8ZS2.25x059, fy = 55 ksi, E = 29500 ksi. O guia dá duas casas e lê a curva sem mínimo a olho: ±0,01."""
    l = pd.perfil_dobrado(forma, h * POL, b * POL, 0.059 * POL, d * POL, 0.1875 * POL, angulo)
    a, yg, ix = _centro(l)
    y = max(p[1] for p in l.nos) - yg
    assert a / POL ** 2 * 55 == pytest.approx(py, rel=2e-3)
    assert ix / y / POL ** 3 * 55 == pytest.approx(my, rel=2e-3)
    n = ff.criticos(l, ff.Tensao(1))
    m = ff.criticos(l, ff.Tensao(-yg / y, 0, 1 / y))
    ksi = 29500 / ff.E                                                     # o fator é proporcional a E
    for c, alvo in ((n.local, nl), (n.distorcional, nd), (m.local, ml), (m.distorcional, md)):
        assert c.fator * ksi / 55 == pytest.approx(alvo, abs=0.01)
    if forma == "Ue":                                                      # meias-ondas de 5 e 25 pol (guia, 2.3.2)
        assert m.local.meia_onda / POL == pytest.approx(5, rel=0.05)
        assert m.distorcional.meia_onda / POL == pytest.approx(25, rel=0.05)
        assert n.distorcional.origem == ff.MODO_PURO


# menor fator em 60, 150, 300, 600, 1500 e 4000 mm, σ = 1 na compressão e ±1 nas fibras dos eixos das mesas na flexão
CUFSM = {
    ("Ue", 200, 75, 2, 20, 90, "N"): (246.015, 103.867, 156.796, 195.426, 342.725, 81.634),
    ("Ue", 200, 75, 2, 20, 90, "M"): (629.856, 555.408, 696.570, 404.554, 791.387, 139.457),
    ("U", 150, 60, 3, 0, 90, "N"): (623.417, 285.493, 348.582, 711.515, 266.973, 41.954),
    ("U", 150, 60, 3, 0, 90, "M"): (702.532, 431.132, 666.550, 1523.604, 428.961, 87.979),
    ("Ze", 200, 75, 2, 20, 50, "N"): (245.997, 103.520, 146.620, 151.442, 333.514, 66.510),
    ("Ze", 200, 75, 2, 20, 50, "M"): (620.658, 544.021, 453.097, 289.278, 790.585, 134.187)}


@pytest.mark.parametrize("caso", CUFSM)
def test_curva_igual_a_do_cufsm(caso):
    forma, h, b, t, d, angulo, esforco = caso
    l = pd.perfil_dobrado(forma, h, b, t, d, angulo=angulo)
    tensao = ff.Tensao(1) if esforco == "N" else ff.Tensao(-1, 0, 2 / (h - t))
    curva = ff.Secao(l.nos, l.paredes, tensao).curva((60, 150, 300, 600, 1500, 4000))
    assert curva == pytest.approx(CUFSM[caso], abs=6e-4)


def test_modos_que_a_secao_nao_tem():
    l = pd.perfil_dobrado("U", 150, 60, 3)
    assert ff.criticos(l, ff.Tensao(1)).distorcional is None               # U sem enrijecedor
    assert ff.criticos(l, ff.Tensao(-1)) == ff.Criticos(None, None)        # só tração
    estreito = pd.perfil_dobrado("Ue", 200, 37.9, 2, 20)                    # alma comprimida e enrijecedores tracionados
    c = ff.criticos(estreito, _flexao_y(estreito, -1))
    assert c.distorcional is None and c.local.origem == ff.MINIMO


def _flexao_y(l, sinal):
    """Flexão em torno do eixo vertical do centroide, 1 MPa na fibra mais longe; `sinal` > 0 comprime o lado de +x."""
    x = np.array(l.nos)[:, 0]
    da = np.hypot(*np.diff(np.array(l.nos), axis=0).T)
    xg = (da * (x[:-1] + x[1:]) / 2).sum() / da.sum()
    y = sinal / np.abs(x - xg).max()
    return ff.Tensao(-xg * y, y)


@pytest.mark.parametrize("fixas, variavel", [((126, 43, 1.4), np.arange(13, 19)), ((100, 2.0, 20), np.arange(65, 81, 3))])
def test_distorcional_varia_sem_saltos(fixas, variavel):
    """Cartola fletida em torno do eixo vertical: o mínimo da curva passa aos poucos para o modo global, e o fator não pode saltar."""
    f = []
    for v in variavel:
        m = (*fixas, v) if len(fixas) == 3 and fixas[2] == 1.4 else (fixas[0], v, *fixas[1:])
        l = pd.perfil_dobrado("Cartola", *m)
        f.append(ff.criticos(l, _flexao_y(l, 1)).distorcional.fator)
    razao = np.array(f[1:]) / f[:-1]
    assert razao.max() / razao.min() < 1.1, f                              # cresce ou cai sempre no mesmo passo


def test_cantoneira_e_placa_em_balanco():
    """Compressão na cantoneira de abas iguais: as duas abas flambam juntas como placas apoiadas no canto, k = 0,425."""
    l = pd.perfil_dobrado("L", 50, 50, 3)
    c = ff.criticos(l, ff.Tensao(1))
    k = c.local.fator / (math.pi ** 2 * ff.E / 12 / (1 - ff.NI ** 2) * (3 / 48.5) ** 2)
    assert c.local.origem == ff.SEM_MINIMO and c.distorcional is None
    assert k == pytest.approx(0.425, rel=0.01)


def test_distorcional_da_cartola_pequena_nao_e_o_modo_global():
    """Na cartola 75 × 50 a flexo-torção já manda no comprimento distorcional: a curva cai a 230 e o fator fica perto do puro."""
    l = pd.perfil_dobrado("Cartola", 75, 50, 2, 25)
    c = ff.criticos(l, ff.Tensao(1)).distorcional
    s = ff.Secao(l.nos, l.paredes, ff.Tensao(1))
    puro = s.modo(c.meia_onda, s.base_sem_globais())[0]
    assert s.fator(c.meia_onda) < 0.5 * puro
    assert c.fator == pytest.approx(0.9 * puro)


def test_nao_depende_da_posicao_nem_do_giro_da_secao():
    l = pd.perfil_dobrado("Ue", 200, 75, 2, 20)
    c, s = math.cos(0.7), math.sin(0.7)
    gira = lambda p: (c * p[0] - s * p[1] + 300, s * p[0] + c * p[1] - 90)
    g = pd.LinhaMedia(tuple(map(gira, l.nos)), l.paredes, tuple(map(gira, l.vertices)), l.t)
    a, b = ff.criticos(l, ff.Tensao(1)), ff.criticos(g, ff.Tensao(1))
    assert (b.local.fator, b.distorcional.fator) == pytest.approx((a.local.fator, a.distorcional.fator), rel=1e-6)


def test_massa_do_catalogo_com_raio_interno_igual_a_espessura():
    """Os 202 perfis dobrados do catálogo (D-3060): massa da linha média contra a publicada, aço de 7850 kg/m³."""
    perfis = [p for p in catalogo().values() if p.familia in (U_DOBRADO, UE_DOBRADO)]
    assert len(perfis) == 202
    for p in perfis:
        area, *_ = _centro(pd.do_catalogo(p, por_dobra=16))
        assert area * 7.85e-3 == pytest.approx(p.massa, rel=5e-3), p.nome


def test_medidas_externas_da_linha_media():
    l = pd.perfil_dobrado("Ze", 200, 75, 2, 20, angulo=50)
    p = np.array(l.nos)
    assert np.ptp(p[:, 1]) == pytest.approx(198)
    ponta = np.hypot(*(np.array(l.vertices[0]) - l.vertices[1])) + math.tan(math.radians(25))
    assert ponta == pytest.approx(20)                                      # enrijecedor até a quina externa
    with pytest.raises(ValueError, match="raio grande demais"):
        pd.perfil_dobrado("Ue", 100, 40, 2, 10, raio=12)
    with pytest.raises(ValueError, match="não é perfil dobrado"):
        pd.do_catalogo(next(p for p in catalogo().values() if p.forma == "I"))
