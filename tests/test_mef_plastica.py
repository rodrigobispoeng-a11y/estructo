"""MET.11: casca elastoplástica em camadas. Oráculos independentes: retorno radial em 3D, soluções exatas da flexão plástica de barras
(Chen e Han, *Plasticity for Structural Engineers*, 1988) e a placa circular apoiada de von Mises (Hopkins e Wang, 1954), integrada aqui."""
from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from estructo.mef import analise as an
from estructo.mef import cascas_lote as cl
from estructo.mef import modelo as mo
from estructo.mef import nao_linear as nl
from estructo.mef import plasticidade as pl

E, NU, FY = 200000.0, 0.3, 250.0                       # MPa
ET = E / 1000
H = E * ET / (E - ET)
ACO = {"Aço": pl.AcoPlastico(FY, ET)}


def _radial_3d(eps, ep, alfa):
    """Oráculo: retorno radial de von Mises em 3D (Simo e Hughes, 1998, quadro 3.2), com ε33 achado por σ33 = 0. Tensores 3 × 3."""
    lam, mi = E * NU / ((1 + NU) * (1 - 2 * NU)), E / (2 * (1 + NU))

    def tensao(e33):
        e = np.array([[eps[0], eps[2] / 2, 0], [eps[2] / 2, eps[1], 0], [0, 0, e33]]) - ep
        s = lam * np.trace(e) * np.eye(3) + 2 * mi * e
        d = s - np.trace(s) / 3 * np.eye(3)
        q = math.sqrt(1.5 * (d * d).sum())
        dp = max(0.0, (q - FY - H * alfa) / (3 * mi + H))
        n = 1.5 * d / q if q else d
        return s - 2 * mi * dp * n, ep + dp * n, alfa + dp

    return tensao(brentq(lambda x: tensao(x)[0][2, 2], -0.2, 0.2, xtol=1e-16, rtol=1e-15))


def test_ponto_igual_ao_retorno_radial_3d():
    """Caminho não proporcional, com descarga: tensão, deformação plástica e encruamento a cada passo."""
    lei = pl.LeiPlana(np.array([E]), np.array([NU]), np.array([FY]), np.array([H]))
    estado = lei.inicial((1,))
    ep, alfa = np.zeros((3, 3)), 0.0
    for eps in ([1e-3, 0, 0], [3e-3, 1e-3, 2e-3], [2e-2, -5e-3, 1e-2], [1.8e-2, -5e-3, 1e-2], [0.0, 2e-2, -3e-2]):
        s, _, estado = lei(np.array([eps]), estado)
        s3, ep, alfa = _radial_3d(eps, ep, alfa)
        assert s[0] == pytest.approx([s3[0, 0], s3[1, 1], s3[0, 1]], abs=1e-6)
        assert estado.alfa[0] == pytest.approx(alfa, abs=1e-12)
        assert estado.ep[0] == pytest.approx([ep[0, 0], ep[1, 1], 2 * ep[0, 1]], abs=1e-12)
    assert alfa > 0.05


def test_tangente_do_ponto_e_a_derivada():
    lei = pl.LeiPlana(np.array([E]), np.array([NU]), np.array([FY]), np.array([H]))
    est = lei(np.array([[3e-3, 1e-3, 2e-3]]), lei.inicial((1,)))[2]
    e0 = np.array([5e-3, -1e-3, 6e-3])
    D = lei(e0[None], est)[1][0]
    for j in range(3):
        d = np.eye(3)[j] * 1e-8
        num = (lei((e0 + d)[None], est)[0] - lei((e0 - d)[None], est)[0])[0] / 2e-8
        assert D[:, j] == pytest.approx(num, abs=E * 1e-5)


def _modelo(espessuras: dict[str, float], malha: float) -> mo.Modelo:
    return mo.Modelo(tipo=mo.ESPACIAL, materiais=[mo.aco()], secoes=[], espessuras=[mo.Espessura(k, "Aço", t) for k, t in espessuras.items()],
                     casos=[mo.Caso("Q")], malha=mo.Malha(malha))


def _momento(kappa: float, b: float, t: float) -> float:
    """Oráculo: momento (kN·m) de um retângulo b × t na curvatura κ, tensão uniaxial bilinear, integral fechada."""
    ze = FY / E / kappa
    if ze >= t / 2:
        return E * 1e3 * kappa * b * t ** 3 / 12
    c = t / 2
    return 2 * b * 1e3 * (E * kappa * ze ** 3 / 3 + FY * (c ** 2 - ze ** 2) / 2
                          + ET * (kappa * (c ** 3 - ze ** 3) / 3 - FY / E * (c ** 2 - ze ** 2) / 2))


@pytest.mark.parametrize("fator", (0.6, 1.2, 1.4, 1.45))
def test_tira_em_flexao_pura(fator):
    """Balanço de chapa com momento na ponta, M = fator × My: o par momento e curvatura fica na curva exata."""
    b, t, L = 0.02, 0.01, 0.2
    My = FY * 1e3 * b * t ** 2 / 6
    m = _modelo({"T": t}, 0.02)
    m.nova_area([(0, 0, 0), (L, 0, 0), (L, b, 0), (0, b, 0)])
    m.ponto(1).vinculo = mo.ENGASTE
    m.ponto(4).vinculo = (True, False, True, True, True, True)                # livre para o efeito de Poisson
    m.cargas_ponto = [mo.CargaPonto("Q", k, (0, 0, 0, 0, fator * My / 2, 0)) for k in (2, 3)]
    r = nl.calcular(m, "Q", ACO, limite=1.0)
    assert r.fator == pytest.approx(1.0)
    x = r.malha.nos[:, 0]                                                     # o trecho central, longe das forças nos cantos
    kappa = (r.u[np.isclose(x, 0.14), 4].mean() - r.u[np.isclose(x, 0.06), 4].mean()) / 0.08
    assert _momento(kappa, b, t) == pytest.approx(fator * My, rel=0.025)     # o da integração em seis camadas


def test_abaixo_do_escoamento_e_a_analise_linear():
    m = _modelo({"T": 0.01}, 0.05)
    m.nova_area([(0, 0, 0), (0.4, 0, 0), (0.4, 0.3, 0.1), (0, 0.3, 0.1)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    m.cargas_ponto = [mo.CargaPonto("Q", 3, (0.2, 0.1, -0.05, 0, 0, 0))]
    r = nl.calcular(m, "Q", ACO)
    lin = an.calcular(m)
    assert r.fator == 1.0 and r.deformacao_plastica.max() == 0.0
    assert r.u == pytest.approx(lin.u[:, :, 0], rel=1e-8, abs=1e-12)
    assert r.reacoes == pytest.approx(lin.reacoes[:, :, 0], abs=1e-8)


def _q_placa_circular() -> float:
    """Oráculo: carga de colapso q·R²/mp da placa circular apoiada, von Mises. Equilíbrio (r·Mr)′ = Mθ − q·r²/2 com Mr² − Mr·Mθ + Mθ² = mp²,
    de Mr = Mθ = mp no centro a Mr = 0 na borda. Hopkins e Wang (1954) dão 6,51."""
    def borda(q):
        def f(r, y):
            M = min(y[0], 1.0)
            return [((M + math.sqrt(max(4 - 3 * M * M, 0.0))) / 2 - q * r * r / 2 - M) / r]
        return solve_ivp(f, (1e-4, 1.0), [1.0 - 1e-9], rtol=1e-9, atol=1e-11).y[0, -1]
    return brentq(borda, 6.0, 7.0, xtol=1e-6)


def test_placa_circular_ate_o_colapso():
    assert _q_placa_circular() == pytest.approx(6.51, abs=0.01)
    R, t, n = 0.2, 0.01, 32
    m = _modelo({"T": t}, 0.025)
    ang = 2 * math.pi * np.arange(n) / n
    m.nova_area([(R * math.cos(a), R * math.sin(a), 0) for a in ang])
    for p in m.pontos:
        p.vinculo = (True, True, True, False, False, False)
    m.vinculos_linha = [mo.VinculoLinha(k + 1, (k + 1) % n + 1, (True, True, True, False, False, False)) for k in range(n)]
    m.cargas_area = [mo.CargaArea("Q", 1, (0, 0, -1.0))]
    m.materiais[0].gama = 0.0
    q = nl.calcular(m, "Q", {"Aço": pl.AcoPlastico(FY, ET)}, ate=1e6, limite=0.01).fator
    area = n / 2 * math.sin(2 * math.pi / n) / math.pi                       # o polígono é um pouco menor que o círculo
    exata = _q_placa_circular() * FY * 1e3 * t ** 2 / 4 / R ** 2 / area
    assert 0.97 * exata < q < 1.04 * exata


def test_viga_i_em_flexao_pura_plastifica_inteira():
    """Viga I biapoiada com duas cargas nos terços, na altura toda da alma: colapso com P·L/3 = Z·fy no trecho central, Z das linhas médias
    das chapas. Até 5 % de deformação, o patamar E/1000 acrescenta no máximo 4 % à tensão."""
    d, bf, tf, tw, L = 0.2, 0.1, 0.01, 0.006, 1.8
    h, xs = d - tf, (0, L / 3, 2 * L / 3, L)
    m = _modelo({"mesa": tf, "alma": tw}, 0.05)
    for x0, x1 in zip(xs, xs[1:]):
        m.nova_area([(x0, 0, 0), (x1, 0, 0), (x1, 0, h), (x0, 0, h)], "alma")
        for z in (0, h):
            for s in (-1, 1):
                m.nova_area([(x0, 0, z), (x1, 0, z), (x1, s * bf / 2, z), (x0, s * bf / 2, z)], "mesa")
    Z = bf * tf * h + tw * h ** 2 / 4
    for x in xs:
        a, b = m.ponto_em((x, 0, 0)), m.ponto_em((x, 0, h))
        apoio = x in (0, L)
        m.vinculos_linha.append(mo.VinculoLinha(a, b, (False, True, apoio, apoio, False, False)))
        if not apoio:
            m.cargas_linha.append(mo.CargaLinha("Q", a, b, (0, 0, -1 / h), (0, 0, -1 / h)))
    m.ponto(m.ponto_em((0, 0, 0))).vinculo = (True, False, False, False, False, False)
    r = nl.calcular(m, "Q", ACO, ate=1e6)
    exata = 3 * Z * FY * 1e3 / L
    assert exata < r.fator < 1.04 * exata
    assert r.parada == nl.LIMITE and 0.048 < r.deformacao_plastica.max() <= 0.05
    assert r.reacoes[:, 2].sum() == pytest.approx(2 * r.fator, rel=1e-4)


def test_modelo_que_nao_serve_diz_o_motivo():
    m = _modelo({"T": 0.01}, 0.1)
    m.nova_area([(0, 0, 0), (0.2, 0, 0), (0.2, 0.2, 0), (0, 0.2, 0)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    with pytest.raises(mo.ModeloInvalido, match="não tem carga"):
        nl.calcular(m, "Q", ACO)
    m.cargas_ponto = [mo.CargaPonto("Q", 3, (1, 0, 0, 0, 0, 0))]
    with pytest.raises(mo.ModeloInvalido, match="nenhuma área"):
        nl.calcular(m, "Q", {})
    with pytest.raises(mo.ModeloInvalido, match="escoamento"):
        nl.calcular(m, "Q", {"Aço": pl.AcoPlastico(0.0)})
    m.espessuras[0].espessa = True
    with pytest.raises(mo.ModeloInvalido, match="placa espessa"):
        nl.calcular(m, "Q", ACO)


def _chapas(n: int):
    """Uma chapa em balanço de `n` elementos de aço ao lado de outra de material elástico."""
    m = _modelo({"T": 0.01, "R": 0.01}, 0.1)
    m.materiais.append(mo.Material("Rígido", e=E, nu=NU, gama=77.0))
    m.espessuras[1].material = "Rígido"
    m.nova_area([(0, 0, 0), (0.1 * n, 0, 0), (0.1 * n, 0.1, 0), (0, 0.1, 0)], "T")
    m.nova_area([(0, 0.1, 0), (0.1 * n, 0.1, 0), (0.1 * n, 0.2, 0), (0, 0.2, 0)], "R")
    m.vinculos_linha = [mo.VinculoLinha(m.ponto_em((0, y, 0)), m.ponto_em((0, y + 0.1, 0)), mo.ENGASTE) for y in (0, 0.1)]
    m.cargas_ponto = [mo.CargaPonto("Q", m.ponto_em((0.1 * n, 0, 0)), (0, 0, -0.01, 0, 0, 0))]
    return m


@pytest.mark.parametrize("n", (3, 4))
def test_aco_ao_lado_de_outro_material(n):
    """Quatro elementos de aço no meio de oito já confundiram as funções de forma com os elementos."""
    m = _chapas(n)
    r, lin = nl.calcular(m, "Q", ACO), an.calcular(m)
    assert r.fator == 1.0 and r.u == pytest.approx(lin.u[:, :, 0], rel=1e-6, abs=1e-12)


def test_recusa_o_que_nao_sabe_calcular():
    m = _chapas(4)
    with pytest.raises(mo.ModeloInvalido, match="patamar"):
        nl.calcular(m, "Q", {"Aço": pl.AcoPlastico(FY, 0.0)})
    m.vinculos_linha = [mo.VinculoLinha(v.a, v.b, (True, True, True, False, False, False)) for v in m.vinculos_linha]
    with pytest.raises(mo.ModeloInvalido):                                 # chapa só articulada numa borda: gira solta
        nl.calcular(m, "Q", ACO)
    m.tipo, m.deformacao_plana = mo.PLANO, True
    with pytest.raises(mo.ModeloInvalido, match="deformação plana"):
        nl.calcular(m, "Q", ACO)


@pytest.mark.parametrize("tamanho", [0.002, 0.01, 0.05])
def test_equilibrio_da_bolha_no_patamar_nao_diverge(tamanho):
    """Sem busca, o Newton da bolha passava do mínimo e devolvia 200 % de deformação plástica num elemento quase sem deformação. Oráculo:
    a energia é convexa, o mínimo existe, a força da bolha é nula nele e a deformação fica da ordem da imposta."""
    n, t, fy = 400, 0.0058, 313.6e3
    xy = np.tile([[0.0, 0], [0.012, 0.001], [0.011, 0.011], [-0.001, 0.009]], (n, 1, 1))
    um = np.ones(n)
    lote = cl.Lote(xy, 2e8 * um, 0.3 * um, t * um, 0 * um, 2e8 * um, 0.3 * um, um > 0)
    casca = pl.CascaPlastica(lote, np.tile(np.eye(3), (n, 1, 1)), np.arange(4 * n).reshape(n, 4), fy * um, 2e5 * um, np.arange(n))
    a = np.random.default_rng(7)
    em, eb = a.uniform(-tamanho, tamanho, (n, 4, 3)), a.uniform(-tamanho, tamanho, (n, 4, 3)) / t
    x = casca._equilibrar_bolha(em, eb)
    _, _, est, _, r = casca._integrar(em, eb, x, False)
    escala = fy * t * np.einsum("mg,mgij->mj", casca.w, np.abs(casca.bi))
    assert (np.abs(r) <= 1e-8 * escala).all()
    assert est.alfa.max() < 10 * tamanho


@pytest.mark.parametrize("residual", [0.0, 60e3])
def test_atalho_do_elemento_elastico_da_o_mesmo_que_as_camadas(residual):
    """MET.24f: quem não escoou usa a rigidez pronta. Oráculo: a integração nas camadas de todos os elementos, com metade deles escoando."""
    n, t, fy = 40, 0.006, 300e3
    um, a = np.ones(n), np.random.default_rng(3)
    xy = np.tile([[0.0, 0], [0.012, 0.001], [0.011, 0.011], [-0.001, 0.009]], (n, 1, 1))
    lote = cl.Lote(xy, 2e8 * um, 0.3 * um, t * um, 0 * um, 2e8 * um, 0.3 * um, um > 0)
    eixos = np.linalg.qr(a.standard_normal((n, 3, 3)))[0]
    com, sem = (pl.CascaPlastica(lote, eixos, np.arange(4 * n).reshape(n, 4), fy * um, 2e5 * um, np.arange(n)) for _ in range(2))
    sem.atalho = False
    for c in (com, sem):
        c.aceito.ep[..., 0] = -residual / 2e8 * np.array([1.0, 0.5, -0.5, -1.0])[:, None]
    u = a.uniform(-1, 1, (n, 24)) * np.where(np.arange(n) % 2, 1e-7, 3e-5)[:, None]
    for _ in range(2):                                                                # e com o que já escoou no passo anterior
        (f1, k1), (f2, k2) = (c._avaliar(u, True) for c in (com, sem))
        assert np.abs(f1 - f2).max() < 1e-9 * np.abs(f2).max() and np.abs(k1 - k2).max() < 1e-9 * np.abs(k2).max()
        assert np.abs(com.tentativa[2] - sem.tentativa[2]).max() < 1e-9 * fy
        assert com.tentativa[0].alfa == pytest.approx(sem.tentativa[0].alfa, abs=1e-12) and 0 < (com.tentativa[0].alfa.max(axis=(1, 2)) > 0).sum() < n
        assert com.convergiu
        for c in (com, sem):
            c.aceitar()
        u = -0.7 * u
