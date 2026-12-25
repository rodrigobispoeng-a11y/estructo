"""MF.2: análise linear da calculadora de elementos finitos. Oráculos independentes, de livro ou à mão:

1. Barras (Timoshenko e Gere, *Mechanics of Materials*, tabelas de vigas): biapoiada 5·q·L⁴/(384·E·I) + q·L²/(8·G·Av)
   (parcela do cortante, tab. do cap. 12), engastada q·L²/12 e q·L²/24, triângulo de bielas por equilíbrio do nó.
2. Viga-parede de MacNeal e Harder (1985): 0,1081; telhado de Scordelis-Lo: 0,3024 (casca espessa e fina).
3. Placa quadrada apoiada e engastada (Timoshenko e Woinowsky-Krieger, tabelas 8 e 35): w = 0,00406·q·a⁴/D e
   0,00126·q·a⁴/D; M no centro 0,0479·q·a² e 0,0231·q·a²; no meio do engaste −0,0513·q·a² (ν = 0,3); força cortante no
   meio do lado apoiado 0,338·q·a.
4. Furo circular em chapa tracionada (Kirsch): 3·σ na borda, na chapa infinita; com d/W = 0,1, a chapa finita de
   Howland dá Kt = 2,7288 na seção líquida (Peterson, *Stress Concentration Factors*, gráfico 4.1: 3 − 3,14·d/W + 3,667·(d/W)² −
   1,527·(d/W)³ = 2,7212), isto é, 2,7212/0,9 = 3,024 da tensão bruta.
5. Tubo de parede grossa em estado plano de deformação (Lamé): σθ = p·a²/(b² − a²)·(1 + b²/r²) e
   u(a) = p·a·(1 + ν)/E·a²/(b² − a²)·(1 − 2ν + b²/a²).
6. Laje rígida sobre apoio elástico com carga centrada: recalque P/(kv·A), pressão P/A.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from estructo.analitico.solver import casca as ca
from estructo.analitico.solver import nucleo as nu
from estructo.mef import analise as an
from estructo.mef import barras_lote as bl
from estructo.mef import cascas_lote as cl
from estructo.mef import malha as mm
from estructo.mef import modelo as mo


def _modelo(tipo, e=30000.0, nu_=0.2, t=0.2, b=0.2, h=0.5, **k) -> mo.Modelo:
    m = mo.Modelo(tipo=tipo, materiais=[mo.Material("M", e, nu_, 25.0)],
                  secoes=[mo.SecaoBarra("S", "M", "retangular", {"b": b, "h": h})],
                  espessuras=[mo.Espessura("T", "M", t)], casos=[mo.Caso("Q")], **k)
    return m


def _equilibrado(r: an.Resultado) -> None:
    assert np.abs(r.equilibrio).max() <= 1e-6 * max(1.0, np.abs(r.carga_total).max())


# ---------------------------------------------------------------------------------------------- elementos em lote

SAP = np.load(Path(__file__).parent / "dados" / "sap2000_elemento.npz")


@pytest.mark.parametrize("k", range(len(SAP["nu"])), ids=[f"{f}-{v}" for f, v in zip(SAP["forma"], SAP["nu"])])
def test_elemento_igual_ao_do_sap2000(k):
    """Um elemento «Shell-Thin» do SAP2000 v24 com o nó 0 engastado e uma força unitária em cada um dos outros 18 graus de
    liberdade (`tools/bench/sap2000_elemento.py`): os mesmos deslocamentos, esforços e cortantes nos cantos."""
    um = np.ones(1)
    e, nu_, t, u = SAP["e"][k], SAP["nu"][k], SAP["t"][k], SAP["u"][k]
    lote = cl.Lote(SAP["xy"][k][None], um * e, um * nu_, um * t, um * 0, um * e, um * nu_, np.array([True]))
    meu = np.linalg.inv(lote.rigidez()[0][6:, 6:])
    assert np.abs(meu - u[6:]).max() <= 1e-9 * np.abs(u).max()
    s = np.einsum("ng,mgcs->mncs", cl.EXTRAPOLAR, lote.esforcos(u[None]))
    q = np.einsum("ng,mgcs->mncs", cl.EXTRAPOLAR, lote.cortantes(s[:, :, 3:], u[None]))
    assert np.abs(np.concatenate([s, q], axis=2)[0] - SAP["esf"][k]).max() <= 1e-9 * np.abs(SAP["esf"][k]).max()


ESPESSA = np.load(Path(__file__).parent / "dados" / "sap2000_placa_espessa.npz")


@pytest.mark.parametrize("k", range(len(ESPESSA["nu"])),
                         ids=[f"{f}-{v}-{t}" for f, v, t in zip(ESPESSA["forma"], ESPESSA["nu"], ESPESSA["t"])])
def test_placa_espessa_igual_a_do_sap2000(k):
    """O mesmo para um elemento «Shell-Thick» (`sap2000_elemento.py --espessa`): D-2651."""
    um = np.ones(1)
    e, nu_, t, u = (ESPESSA[c][k] for c in ("e", "nu", "t", "u"))
    lote = cl.Lote(ESPESSA["xy"][k][None], um * e, um * nu_, um * t, um * 0, um * e, um * nu_, np.array([False]))
    meu = np.linalg.inv(lote.rigidez()[0][6:, 6:])
    assert np.abs(meu - u[6:]).max() <= 1e-9 * np.abs(u).max()
    s = np.einsum("ng,mgcs->mncs", cl.EXTRAPOLAR, lote.esforcos(u[None]))
    q = np.einsum("ng,mgcs->mncs", cl.EXTRAPOLAR, lote.cortantes(s[:, :, 3:], u[None]))
    assert np.abs(np.concatenate([s, q], axis=2)[0] - ESPESSA["esf"][k]).max() <= 1e-9 * np.abs(ESPESSA["esf"][k]).max()


def test_apoio_elastico_em_lote_nos_nos():
    """Nos nós, como o SAP2000 (D-2658): em cada nó, a soma da linha da matriz consistente do solver."""
    x = np.array([[0, 0, 0], [1.1, 0.1, 0], [1.3, 0.9, 0], [-0.1, 1.0, 0]], float)
    um = np.ones(1)

    def k(kv):
        lote = cl.Lote(x[None, :, :2], um * 3e7, um * 0.2, um * 0.15, um * kv, um * 3e7, um * 0.2, np.array([False]))
        loc = ca._Local(ca.Casca((0, 1, 2, 3), 3e7, 0.2, 0.15, kv=kv), x)
        return lote.rigidez()[0], loc.t.T @ loc.k @ loc.t
    (meu, kc), (com, ck) = k(0.0), k(5e6)
    w, solo = 6 * np.arange(4) + 2, np.zeros((24, 24))
    solo[w, w] = (ck - kc)[np.ix_(w, w)].sum(axis=1)
    assert np.allclose(com - meu, solo, rtol=0, atol=1e-7 * np.abs(kc).max())


@pytest.mark.parametrize("fina", (True, False))
def test_remendo_de_membrana(fina):
    """MacNeal e Harder, remendo de membrana: ε = 1e-3·(1, 1, 1) dá σ = 1333, 1333 e 400 com qualquer forma de elemento."""
    p = np.array([[0, 0], [.24, 0], [.24, .12], [0, .12], [.04, .02], [.18, .03], [.16, .08], [.08, .08]])
    q = np.array([[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7]])
    um = np.ones(5)
    lote = cl.Lote(p[q], um * 1e6, um * .25, um * .001, um * 0, um * 1e6, um * .25, np.full(5, fina))
    K, U, gl = np.zeros((48, 48)), np.zeros(48), an._gls(q)
    for e, k in enumerate(lote.rigidez()):
        K[np.ix_(gl[e], gl[e])] += k
    U[0::6], U[1::6] = 1e-3 * (p[:, 0] + p[:, 1] / 2), 1e-3 * (p[:, 1] + p[:, 0] / 2)
    dentro = np.array([6 * n + g for n in range(8) for g in ((5,) if n < 4 else (0, 1, 5))])
    fora = np.array([6 * n + g for n in range(4) for g in (0, 1)])
    U[dentro] = np.linalg.solve(K[np.ix_(dentro, dentro)], -K[np.ix_(dentro, fora)] @ U[fora])
    s = lote.esforcos(U[gl][:, :, None])[..., 0] / .001
    assert np.allclose(s[:, :, :2], 4000 / 3, rtol=1e-6) and np.allclose(s[:, :, 2], 400, rtol=1e-6)


def test_barra_em_lote_igual_a_do_solver_sem_cortante():
    p = np.array([[0.0, 0, 0], [2.0, 1.0, 1.5]])
    lib_i, lib_j = (False,) * 4 + (True, True), nu.SEM
    d = nu._Dados(nu.Elemento(0, 1, 3e7, 1.2e7, 0.1, 2e-3, 3e-4, 9e-4, lib_i=lib_i, lib_j=lib_j, q=(1.0, 2.0, -3.0)), p)
    g = {k: np.array([v]) for k, v in dict(e=3e7, g=1.2e7, a=0.1, ay=0.0, az=0.0, iy=2e-3, iz=3e-4, j=9e-4).items()}
    b = bl.LoteBarras(p[:1], p[1:], g, np.array([lib_i + lib_j]))
    assert np.allclose(b.kc[0], d.kc, atol=1e-6)
    ql = (b.r[0] @ np.array([1.0, 2.0, -3.0]))[None, :, None]
    assert np.allclose(b.engastamento(ql)[0, :, 0], d.fc, atol=1e-10)
    u = np.random.default_rng(2).normal(size=12) * 1e-3
    assert np.allclose(b.forcas((d.t @ u)[None, :, None], ql)[0, :, 0], d.k @ d.locais(u) - d.f, atol=1e-6)


@pytest.mark.parametrize("fina", (True, False))
def test_remendo_de_flexao(fina):
    """MacNeal e Harder, remendo de flexão com nós internos fora da grade: mx = my = −1,111e-7 e mxy = −3,333e-8."""
    p = np.array([[0, 0], [.24, 0], [.24, .12], [0, .12], [.04, .02], [.18, .03], [.16, .08], [.08, .08]])
    q = np.array([[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7]])
    xy = p[q] - p[q].mean(axis=1, keepdims=True)
    um = np.ones(5)
    lote = cl.Lote(xy, um * 1e6, um * .25, um * .001, um * 0, um * 1e6, um * .25, np.full(5, fina))
    k = lote.rigidez()
    K, U = np.zeros((48, 48)), np.zeros(48)
    gl = an._gls(q)
    for e in range(5):
        K[np.ix_(gl[e], gl[e])] += k[e]
    x, y = p.T
    U[2::6] = 1e-3 * (x * x + x * y + y * y) / 2
    U[3::6], U[4::6] = 1e-3 * (x / 2 + y), -1e-3 * (x + y / 2)
    dentro = np.array([6 * n + g for n in range(4, 8) for g in (2, 3, 4)])
    fora = np.array([6 * n + g for n in range(4) for g in (2, 3, 4)])
    U[dentro] = np.linalg.solve(K[np.ix_(dentro, dentro)], -K[np.ix_(dentro, fora)] @ U[fora])
    s = lote.esforcos(U[gl][:, :, None])[..., 0]
    assert np.allclose(s[:, :, 3:5], 1.1111e-7, rtol=1e-4) and np.allclose(s[:, :, 5], 3.3333e-8, rtol=1e-4)


# ---------------------------------------------------------------------------------------------- barras

@pytest.mark.parametrize("cortante", (True, False))
def test_viga_biapoiada(cortante):
    m = _modelo(mo.PLANO, cortante_barras=cortante)
    b = m.nova_barra((0, 0, 0), (6, 0, 0))
    m.pontos[0].vinculo = mo.ARTICULADO
    m.pontos[1].vinculo = (False, True, True, False, False, False)
    m.cargas_barra = [mo.CargaBarra("Q", b.id, (0, 0, -20.0))]
    r = an.calcular(m)
    ei, ga = 3e7 * 0.2 * 0.5 ** 3 / 12, 3e7 / 2.4 * 5 / 6 * 0.1
    flecha = 5 * 20 * 6 ** 4 / (384 * ei) + cortante * 20 * 36 / (8 * ga)
    assert r.deslocamentos("Q")[:, 2].min() == pytest.approx(-flecha, rel=1e-9)
    s, d = r.diagrama(b.id, "Q")
    assert d["My"].max() == pytest.approx(20 * 36 / 8) and s[d["My"].argmax()] == pytest.approx(3.0)
    assert d["Vz"][0] == pytest.approx(60.0) and d["Vz"][-1] == pytest.approx(-60.0)
    assert r.reacao("Q")[r.apoiados, 2] == pytest.approx([60.0, 60.0])
    _equilibrado(r)


def test_viga_engastada_com_rotula():
    """Engastada e apoiada pela rótula na ponta j: M do engaste = q·L²/8 (sem cortante), 5/8·q·L no engaste."""
    m = _modelo(mo.ESPACIAL, cortante_barras=False)
    b = m.nova_barra((0, 0, 0), (0, 5, 0))
    b.rotula_j = True
    m.pontos[0].vinculo = m.pontos[1].vinculo = mo.ENGASTE
    m.cargas_barra = [mo.CargaBarra("Q", b.id, (3.0, 0, -8.0))]
    r = an.calcular(m)
    _s, d = r.diagrama(b.id, "Q")
    assert d["My"][0] == pytest.approx(-8 * 25 / 8) and d["My"][-1] == pytest.approx(0, abs=1e-9)
    assert abs(d["Mz"][0]) == pytest.approx(3 * 25 / 8) and d["Vz"][0] == pytest.approx(25.0)
    _equilibrado(r)


def test_trelica_espacial_de_bielas():
    """Tripé simétrico com P vertical: N = −P/(3·cos α), cos α = 4/5."""
    m = _modelo(mo.ESPACIAL)
    for k in range(3):
        a = 2 * math.pi * k / 3
        b = m.nova_barra((3 * math.cos(a), 3 * math.sin(a), 0), (0, 0, 4))
        b.rotula_i = b.rotula_j = True
    topo = m.ponto_em((0, 0, 4))
    for p in m.pontos:
        if p.id != topo:
            p.vinculo = mo.ARTICULADO
    m.cargas_ponto = [mo.CargaPonto("Q", topo, (0, 0, -90.0, 0, 0, 0))]
    m.malha.divisoes_barra = 1
    r = an.calcular(m)
    for b in m.barras:
        assert r.diagrama(b.id, "Q")[1]["N"] == pytest.approx(-90 / (3 * 0.8))
    _equilibrado(r)


def test_combinacao_e_envoltoria():
    m = _modelo(mo.PLANO)
    m.casos = [mo.Caso("G"), mo.Caso("Q", mo.VARIAVEL)]
    b = m.nova_barra((0, 0, 0), (4, 0, 0))
    m.pontos[0].vinculo = mo.ARTICULADO
    m.pontos[1].vinculo = (False, False, True, False, False, False)
    m.cargas_barra = [mo.CargaBarra("G", b.id, (0, 0, -10.0)), mo.CargaBarra("Q", b.id, (0, 0, 5.0))]
    m.combinacoes = mo.combinacoes_nbr8681(m.casos)
    r = an.calcular(m)
    assert r.diagrama(b.id, "ELU 1")[1]["My"].max() == pytest.approx((1.4 * 10 - 1.4 * 5) * 2)
    env = r.diagrama(b.id, an.ENVOLTORIA_ELU)[1]["My"]
    # a variável que alivia não entra (NBR 8681:2003, 5.1.3.1): o máximo é o da permanente sozinha, 1,4·10·4²/8
    assert env[0].max() == pytest.approx((10 - 7) * 2) and env[1].max() == pytest.approx(14 * 2)


def test_combinacoes_com_e_sem_cada_variavel():
    """Viga contínua de 2 × 6 m, G = 10 e uma variável de 20 kN/m em cada vão. Equação dos três momentos:
    MB = (q1 + q2)·L²/16; R = q1·L/2 − MB/L; M⁺ = R²/(2·q1), com q1 = 1,4·(10 + 20) e q2 = 1,4·10."""
    m = _modelo(mo.PLANO, cortante_barras=False)
    m.casos = [mo.Caso("G"), mo.Caso("Q1", mo.VARIAVEL), mo.Caso("Q2", mo.VARIAVEL)]
    b1, b2 = m.nova_barra((0, 0, 0), (6, 0, 0)), m.nova_barra((6, 0, 0), (12, 0, 0))
    for p in m.pontos:
        p.vinculo = mo.ARTICULADO if p.x == 0 else (False, False, True, False, False, False)
    m.cargas_barra = [mo.CargaBarra("G", b1.id, (0, 0, -10.0)), mo.CargaBarra("G", b2.id, (0, 0, -10.0)),
                      mo.CargaBarra("Q1", b1.id, (0, 0, -20.0)), mo.CargaBarra("Q2", b2.id, (0, 0, -20.0))]
    m.malha.divisoes_barra = 40
    m.combinacoes = mo.combinacoes_nbr8681(m.casos)
    q1, q2 = 42.0, 14.0
    reacao = q1 * 3 - (q1 + q2) * 36 / 16 / 6
    env = an.calcular(m).diagrama(b1.id, an.ENVOLTORIA_ELU)[1]["My"]
    assert env[1].max() == pytest.approx(reacao ** 2 / (2 * q1), rel=1e-4)              # 131,25
    um = mo.combinacoes_nbr8681(m.casos[:2])
    assert [c.fatores for c in um if c.tipo == mo.ELU] == [{"G": 1.4, "Q1": 1.4}, {"G": 1.4}, {"G": 1.0, "Q1": 1.4}, {"G": 1.0}]
    assert [c.nome for c in um if c.tipo == mo.ELS] == ["ELS quase permanente", "ELS frequente (Q1)", "ELS rara (Q1)",
                                                        "ELS só permanentes"]


@pytest.mark.parametrize("divisoes", (1, 8))
def test_carga_linear_sobre_barra(divisoes):
    """Triângulo de 0 a q numa viga biengastada: q·L²/30 e q·L²/20, reações 3·q·L/20 e 7·q·L/20 (Timoshenko e Gere); na
    biapoiada, q·L/6 e q·L/3 e M = q·L²/(9·√3). Um trecho só já dá o valor exato."""
    q, L = 20.0, 6.0
    m = _modelo(mo.PLANO, cortante_barras=False)
    b = m.nova_barra((0, 0, 0), (L, 0, 0))
    m.cargas_linha = [mo.CargaLinha("Q", b.i, b.j, (0, 0, 0), (0, 0, -q))]
    m.malha.divisoes_barra = divisoes
    for p in m.pontos:
        p.vinculo = mo.ENGASTE
    r = an.calcular(m)
    v = r.diagrama(b.id, "Q")[1]
    assert v["My"][[0, -1]] == pytest.approx([-q * L ** 2 / 30, -q * L ** 2 / 20])
    assert [r.reacao("Q")[r.malha.no_do_ponto[k], 2] for k in (b.i, b.j)] == pytest.approx([0.15 * q * L, 0.35 * q * L])
    _equilibrado(r)
    m.cortante_barras = True
    m.pontos[0].vinculo = m.pontos[1].vinculo = mo.ARTICULADO
    r = an.calcular(m)
    s, v = r.diagrama(b.id, "Q")
    assert v["Vz"][[0, -1]] == pytest.approx([q * L / 6, -q * L / 3])
    if divisoes > 1:                                          # com 5 seções na barra o pico cai entre duas delas
        assert v["My"].max() == pytest.approx(q * L ** 2 / (9 * math.sqrt(3)), rel=0.01)
    assert np.allclose(v["My"], q * L * s / 6 - q * s ** 3 / (6 * L), atol=1e-9)


def test_carga_linear_com_cortante_nao_depende_dos_trechos():
    """Engastamento de Timoshenko da carga trapezoidal, com a rótula numa ponta: um trecho = vinte e quatro trechos."""
    saida = []
    for n in (1, 24):
        m = _modelo(mo.ESPACIAL, h=1.2)
        b = m.nova_barra((0, 0, 0), (2, 1, 1.5))
        b.rotula_j = True
        for p in m.pontos:
            p.vinculo = mo.ENGASTE
        m.cargas_linha = [mo.CargaLinha("Q", b.j, b.i, (3, -4, -20.0), (0, 9, -5.0))]
        m.malha.divisoes_barra = n
        r = an.calcular(m)
        _equilibrado(r)
        saida.append(r.reacao("Q")[[r.malha.no_do_ponto[k] for k in (b.i, b.j)]])
    assert np.allclose(*saida, atol=1e-6)


def test_carga_e_apoio_fora_da_estrutura_sao_recusados():
    m = _modelo(mo.PLACA)
    m.nova_area([(0, 0, 0), (4, 0, 0), (4, 4, 0), (0, 4, 0)])
    for p in m.pontos:
        p.vinculo = mo.ARTICULADO
    a, b, c, d = (m.ponto_em(x) for x in ((-1, 2, 0), (6, 2, 0), (0, 2, 0), (4, 2, 0)))
    m.cargas_linha = [mo.CargaLinha("Q", a, b, (0, 0, -10.0), (0, 0, -10.0))]
    with pytest.raises(mo.ModeloInvalido, match="por fora da estrutura"):
        an.calcular(m)
    m.cargas_linha = [mo.CargaLinha("Q", c, d, (0, 0, -10.0), (0, 0, -10.0))]
    assert an.calcular(m).carga_total[2, 0] == pytest.approx(-40.0)
    m.nova_area([(1, 1, 0), (3, 1, 0), (3, 3, 0), (1, 3, 0)]).abertura = True
    with pytest.raises(mo.ModeloInvalido, match="abertura"):
        an.calcular(m)
    m.areas[-1:] = []
    e = m.ponto_em((8, 8, 0))
    m.vinculos_linha = [mo.VinculoLinha(b, e, mo.ENGASTE)]
    with pytest.raises(mo.ModeloInvalido, match="apoio em linha"):
        an.calcular(m)


def test_estrutura_fora_do_plano_2d_e_recusada():
    m = _modelo(mo.PLANO)
    m.nova_barra((0, 0, 0), (0, 0, 3))
    m.nova_barra((0, 0, 3), (4, 2, 3))
    with pytest.raises(mo.ModeloInvalido, match="análise 3D"):
        an.calcular(m)


@pytest.mark.parametrize("fim", ((4, 0, 3), (-4, 0, 3), (0, 4, 3), (0, -4, 3)))
def test_face_superior_da_rampa_e_a_de_cima(fim):
    """Rampa biapoiada com carga para baixo: no meio do vão, a face de cima fica comprimida, qualquer que seja o rumo e a
    ordem dos pontos. σ = 6·M/t², M = q·cos²(α)·L²/8 (carga por área inclinada, com L inclinado e cos α = 0,8)."""
    f = np.array(fim, float)
    lado = np.array([0, 2, 0]) if f[0] else np.array([2, 0, 0])
    m = _modelo(mo.ESPACIAL, nu_=0.0)
    m.nova_area([(0, 0, 0), tuple(f), tuple(f + lado), tuple(lado)])
    p = [m.ponto_em(tuple(x)) for x in (np.zeros(3), lado, f, f + lado)]
    m.vinculos_linha = [mo.VinculoLinha(p[0], p[1], mo.ARTICULADO), mo.VinculoLinha(p[2], p[3], (False, True, True, False, False, False)
                                                                                 if f[0] else (True, False, True, False, False, False))]
    m.cargas_area = [mo.CargaArea("Q", 1, (0, 0, -8.0))]
    r = an.calcular(m)
    meio = int(np.linalg.norm(r.malha.nos[r.no] - (f + lado) / 2, axis=1).argmin())
    sup, inf = (r.campo("s2", "Q", k)[meio] for k in (an.SUPERIOR, an.INFERIOR))
    assert (inf - sup) / 2 == pytest.approx(6 * 8.0 * 0.8 * 25 / 8 / 0.2 ** 2, rel=0.01)


# ---------------------------------------------------------------------------------------------- áreas

def test_viga_parede_em_balanco():
    m = _modelo(mo.PLANO, e=1e4, nu_=0.3, t=0.1)                 # 1e7 kN/m²
    m.nova_area([(0, 0, 0), (6, 0, 0), (6, 0, 0.2), (0, 0, 0.2)])
    p = [m.ponto_em(x) for x in ((0, 0, 0), (0, 0, 0.2), (6, 0, 0), (6, 0, 0.2))]
    m.vinculos_linha = [mo.VinculoLinha(p[0], p[1], mo.ENGASTE)]
    m.cargas_linha = [mo.CargaLinha("Q", p[2], p[3], (0, 0, 5.0), (0, 0, 5.0))]
    m.malha.tamanho = 0.01
    r = an.calcular(m)
    assert r.deslocamentos("Q")[r.malha.no_do_ponto[p[2]], 2] == pytest.approx(0.1081, rel=0.005)
    # σ = 6·M/(t·h²) a 1 m do engaste: M = 1·5
    k = np.flatnonzero((np.abs(r.malha.nos[r.no] - (1.0, 0, 0)) < 1e-6).all(axis=1))
    assert r.campo("s1", "Q")[k] == pytest.approx(6 * 5 / (0.1 * 0.04), rel=0.005)
    _equilibrado(r)


@pytest.mark.parametrize("engastada,w,mc,mb", ((False, 0.00406, 0.0479, 0.0), (True, 0.00126, 0.0231, -0.0513)))
@pytest.mark.parametrize("espessa", (False, True))
def test_placa_quadrada(engastada, w, mc, mb, espessa):
    a, t, q = 4.0, 0.04, 10.0
    m = _modelo(mo.PLACA, nu_=0.3, t=t)
    m.espessuras[0].espessa = espessa
    ar = m.nova_area([(0, 0, 0), (a, 0, 0), (a, a, 0), (0, a, 0)])
    gl = mo.ENGASTE if engastada else (False, False, True, False, False, False)
    pts = ar.pontos
    m.vinculos_linha = [mo.VinculoLinha(pts[k], pts[(k + 1) % 4],
                                        gl if engastada else (False, False, True, k % 2 == 1, k % 2 == 0, False))
                        for k in range(4)]
    m.cargas_area = [mo.CargaArea("Q", ar.id, (0, 0, -q))]
    m.malha.tamanho = 0.125
    r = an.calcular(m)
    D = 3e7 * t ** 3 / (12 * 0.91)
    u = r.deslocamentos("Q")[:, 2]
    assert u.min() == pytest.approx(-w * q * a ** 4 / D, rel=0.01)

    def em(x, y, qual):
        k = np.flatnonzero((np.abs(r.malha.nos[r.no] - (x, y, 0)) < 1e-6).all(axis=1))[0]
        return r.campo(qual, "Q")[k]
    # carga para baixo traciona a face de baixo: M positivo, como no SAP2000
    assert em(a / 2, a / 2, "m1") == pytest.approx(mc * q * a * a, rel=0.01)
    assert em(a / 2, 0, "m2") == pytest.approx(mb * q * a * a, rel=0.03, abs=0.002 * q * a * a)
    if not engastada:                                        # D-2652: o do SAP2000 dá 0,28 a 0,29 na borda
        sap = abs(em(0, a / 2, "q1"))
        m.cortante_dos_medios = True
        r = an.calcular(m)
        assert abs(em(0, a / 2, "q1")) == pytest.approx(0.338 * q * a, rel=0.05) and sap < 0.32 * q * a
    _equilibrado(r)


def test_scordelis_lo():
    """Quarto da casca em 16 × 16 facetas."""
    n, R, L = 16, 25.0, 50.0
    for espessa in (False, True):
        m = _modelo(mo.ESPACIAL, e=4.32e5, nu_=0.0, t=0.25)
        m.espessuras[0].espessa = espessa
        th = np.radians(40.0) * np.arange(n + 1) / n
        arco = [(R * math.sin(a), R * math.cos(a)) for a in th]
        for (x0, z0), (x1, z1) in zip(arco, arco[1:]):
            m.nova_area([(x0, 0, z0), (x1, 0, z1), (x1, L / 2, z1), (x0, L / 2, z0)])
        m.materiais[0].gama = 90 / 0.25
        m.casos = [mo.Caso("Q", peso_proprio=1.0)]
        m.malha.tamanho = 25 / 16 + 1e-6
        ids = {k: m.ponto_em(p) for k, p in {"a": (*arco[0][:1], 0, arco[0][1]), "b": (arco[0][0], L / 2, arco[0][1])}.items()}
        m.vinculos_linha = [mo.VinculoLinha(ids["a"], ids["b"], (True, False, False, False, True, True))]
        for (x0, z0), (x1, z1) in zip(arco, arco[1:]):
            m.vinculos_linha.append(mo.VinculoLinha(m.ponto_em((x0, 0, z0)), m.ponto_em((x1, 0, z1)),
                                                    (True, False, True, False, False, False)))
            m.vinculos_linha.append(mo.VinculoLinha(m.ponto_em((x0, L / 2, z0)), m.ponto_em((x1, L / 2, z1)),
                                                    (False, True, False, True, False, True)))
        r = an.calcular(m)
        k = r.malha.no_do_ponto[m.ponto_em((arco[-1][0], L / 2, arco[-1][1]))]
        assert r.deslocamentos("Q")[k, 2] == pytest.approx(-0.3024, rel=0.02)
        _equilibrado(r)


def test_furo_de_kirsch():
    W, d = 4.0, 0.4
    m = _modelo(mo.PLANO, t=0.1)
    m.nova_area([(-3, 0, -W / 2), (3, 0, -W / 2), (3, 0, W / 2), (-3, 0, W / 2)])
    n = 48
    m.nova_area([(d / 2 * math.cos(2 * math.pi * k / n), 0, d / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)],
                abertura=True)
    p = {k: m.ponto_em(v) for k, v in {"a": (-3, 0, -W / 2), "b": (-3, 0, W / 2), "c": (3, 0, -W / 2),
                                        "d": (3, 0, W / 2)}.items()}
    m.cargas_linha = [mo.CargaLinha("Q", p["c"], p["d"], (100.0, 0, 0), (100.0, 0, 0)),
                      mo.CargaLinha("Q", p["a"], p["b"], (-100.0, 0, 0), (-100.0, 0, 0))]
    m.ponto(p["a"]).vinculo = (True, False, True, False, False, False)
    m.ponto(p["b"]).vinculo = (True, False, False, False, False, False)
    m.malha.tamanho = 0.1
    r = an.calcular(m)
    assert r.campo("smax", "Q").max() == pytest.approx(3.024 * 1000.0, rel=0.04)
    _equilibrado(r)


def test_tubo_de_lame_em_deformacao_plana():
    a, b, p, n = 1.0, 2.0, 1000.0, 48
    m = _modelo(mo.PLANO, nu_=0.3, t=1.0, deformacao_plana=True)
    ang = [math.pi / 2 * k / n for k in range(n + 1)]
    for t0, t1 in zip(ang, ang[1:]):
        m.nova_area([(a * math.cos(t0), 0, a * math.sin(t0)), (b * math.cos(t0), 0, b * math.sin(t0)),
                     (b * math.cos(t1), 0, b * math.sin(t1)), (a * math.cos(t1), 0, a * math.sin(t1))])
        q = (p * math.cos((t0 + t1) / 2), 0.0, p * math.sin((t0 + t1) / 2))
        m.cargas_linha.append(mo.CargaLinha("Q", m.ponto_em((a * math.cos(t0), 0, a * math.sin(t0))),
                                            m.ponto_em((a * math.cos(t1), 0, a * math.sin(t1))), q, q))
    m.vinculos_linha = [mo.VinculoLinha(m.ponto_em((a, 0, 0)), m.ponto_em((b, 0, 0)), (False, False, True) + (False,) * 3),
                        mo.VinculoLinha(m.ponto_em((a * math.cos(ang[-1]), 0, a)), m.ponto_em((b * math.cos(ang[-1]), 0, b)),
                                        (True,) + (False,) * 5)]
    m.malha.tamanho = 0.035
    r = an.calcular(m)
    k = r.malha.no_do_ponto[m.ponto_em((a, 0, 0))]
    e, v = 3e7, 0.3
    c = a * a / (b * b - a * a)
    assert r.deslocamentos("Q")[k, 0] == pytest.approx(p * a * (1 + v) / e * c * (1 - 2 * v + b * b / a / a), rel=0.005)
    g = np.flatnonzero(r.no == k)[0]
    st, sr = p * c * (1 + b * b / a / a), -p
    assert r.campo("s2", "Q")[g] == pytest.approx(st, rel=0.02)
    sz = v * (st + sr)
    vm = math.sqrt(((st - sr) ** 2 + (st - sz) ** 2 + (sz - sr) ** 2) / 2)
    assert r.campo("vm", "Q")[g] == pytest.approx(vm, rel=0.02)
    _equilibrado(r)


def test_apoio_elastico():
    m = _modelo(mo.PLACA, t=2.0)
    ar = m.nova_area([(0, 0, 0), (2, 0, 0), (2, 1, 0), (0, 1, 0)])
    ar.mola = 1000.0
    c = m.ponto_em((1, 0.5, 0))
    m.cargas_ponto = [mo.CargaPonto("Q", c, (0, 0, -50.0, 0, 0, 0))]
    r = an.calcular(m)
    assert r.deslocamentos("Q")[:, 2] == pytest.approx(-50 / 2000, rel=0.002)
    assert r.campo("solo", "Q") == pytest.approx(25.0, rel=0.002)
    _equilibrado(r)


def test_malhas_de_areas_vizinhas_casam():
    """Laje sobre três paredes: a borda comum tem os mesmos nós dos dois lados (cada aresta interna é de 2 elementos)."""
    m = _modelo(mo.ESPACIAL)
    m.nova_area([(0, 0, 3), (6, 0, 3), (6, 5, 3), (0, 5, 3)])
    m.nova_area([(0, 0, 0), (6, 0, 0), (6, 0, 3), (0, 0, 3)])
    m.nova_area([(2, 0.0, 0), (2, 5, 0), (2, 5, 3), (2, 0, 3)])
    g = mm.gerar(m)
    ar = {}
    for q in g.quads:
        for k in range(4):
            e = tuple(sorted((int(q[k]), int(q[(k + 1) % 4]))))
            ar[e] = ar.get(e, 0) + 1
    # linha x = 2 no topo: laje dos dois lados mais a parede
    linha = set(g.nos_no_segmento((2, 0, 3), (2, 5, 3)).tolist())
    assert {v for e, v in ar.items() if set(e) <= linha} == {3}
    borda = set(g.nos_no_segmento((0, 0, 3), (6, 0, 3)).tolist())
    assert {v for e, v in ar.items() if set(e) <= borda} == {2}


# ---------------------------------------------------------------------------------------------- recusas e avisos

def test_recusas():
    m = _modelo(mo.PLANO)
    with pytest.raises(mo.ModeloInvalido, match="desenhe"):
        an.calcular(m)
    m.nova_barra((0, 0, 0), (4, 0, 0))
    with pytest.raises(mo.ModeloInvalido, match="nenhum apoio"):
        an.calcular(m)
    m.pontos[0].vinculo = mo.ARTICULADO
    m.cargas_ponto = [mo.CargaPonto("Q", 2, (0, 0, -1.0, 0, 0, 0))]
    with pytest.raises(mo.ModeloInvalido, match="hipostática"):
        an.calcular(m)
    m.pontos[0].vinculo = mo.ENGASTE
    an.calcular(m)
    m.nova_barra((0, 0, 5), (4, 0, 5))
    with pytest.raises(mo.ModeloInvalido, match="solta do resto"):
        an.calcular(m)


def test_aviso_de_barra_no_plano_da_parede():
    m = _modelo(mo.PLANO)
    m.nova_area([(0, 0, 0), (2, 0, 0), (2, 0, 2), (0, 0, 2)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    m.nova_barra((2, 0, 2), (5, 0, 2))
    m.pontos[-1].vinculo = mo.ENGASTE
    m.cargas_barra = [mo.CargaBarra("Q", 1, (0, 0, -1.0))]
    assert "só parte do momento" in an.calcular(m).avisos[-1]


def test_carga_que_o_2d_nao_calcula_vira_aviso():
    """Um modelo 3D passado a 2D: o balanço de 2 m com 10 kN em Y e 5 kN em Z responde só pelo Z (M = 5·2 = 10 kN·m)."""
    m = _modelo(mo.ESPACIAL)
    b = m.nova_barra((0, 0, 0), (2, 0, 0))
    m.ponto(b.i).vinculo = mo.ENGASTE
    m.cargas_ponto = [mo.CargaPonto("Q", b.j, (0, 10.0, -5.0, 0, 0, 0))]
    r = an.calcular(m)
    assert not r.avisos and r.carga_total[1, 0] == pytest.approx(10.0)
    m.tipo = mo.PLANO
    r = an.calcular(m)
    assert r.carga_total[1, 0] == 0.0 and abs(r.reacoes[0, 4, 0]) == pytest.approx(10.0)
    assert len(r.avisos) == 1 and "Caso Q" in r.avisos[0] and "força em Y das cargas" in r.avisos[0]


def test_arquivo_ida_e_volta():
    m = _modelo(mo.PLANO)
    m.nova_barra((0, 0, 0), (4, 0, 0))
    m.combinacoes = mo.combinacoes_nbr8681(m.casos)
    assert mo.Modelo.de_texto(m.para_texto()) == m
    with pytest.raises(mo.ModeloInvalido):
        mo.Modelo.de_texto("{}")
