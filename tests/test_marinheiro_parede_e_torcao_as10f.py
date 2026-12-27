"""AS.10f: parede do pilar em tubo ou U sob a travessa da escada marinheiro e torção dos perfis que a seguram. Oráculos em cada teste."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import apoio_marinheiro as ap
from estructo.aco import torcao_barras as tb
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import GAMA_A1, E, G, aco
from estructo.aco.secoes import secao, secao_tubo_retangular, secao_u
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_escada_marinheiro_apoio_as10c import _galpao, _nas_longarinas, _no_pilar, _verificador

A572 = aco("ASTM A572 Gr. 50")


# --- torção -----------------------------------------------------------------------------------------------------------
def test_limite_do_bimomento_para_qualquer_ponta():
    """u − a²·u″ = T/(G·J) por diferenças finitas, com T qualquer entre −1 e 1 e cada ponta livre, presa ou com mola ao empenamento: a²·u′, o bimomento, não passa de a, e
    u não passa de 1."""
    sorteio, n = np.random.default_rng(7), 1200
    for caso in range(60):
        L, a = 5.0, sorteio.choice([0.3, 1.0, 2.5])
        x = np.linspace(0.0, L, n + 1)
        d = L / n
        cortes = np.sort(sorteio.uniform(0, L, 4))
        T = sorteio.choice([-1.0, 1.0], 5)[np.searchsorted(cortes, x)] if caso % 2 else sorteio.uniform(-1, 1, 5)[np.searchsorted(cortes, x)]
        A = np.zeros((n + 1, n + 1))
        i = np.arange(1, n)
        A[i, i - 1] = A[i, i + 1] = -(a / d) ** 2
        A[i, i] = 1 + 2 * (a / d) ** 2
        b = T.copy()
        b[0] = b[n] = 0.0
        for no, viz in ((0, 1), (n, n - 1)):
            mola = sorteio.choice([0.0, 1.0, 1e9]) / a       # a²·u′ = mola·a²·u; zero, livre; enorme, presa
            A[no, no], A[no, viz] = 1 / d + mola, -1 / d
        u = np.linalg.solve(A, b)
        assert np.abs(u).max() <= 1.0 + 1e-6
        assert a * a * np.abs(np.diff(u) / d).max() <= a * (1 + 0.01)


def test_bimomento_da_viga_com_torque_no_meio():
    """Pontas presas ao giro e livres para empenar, com 1 kN·m no meio de 5 m: B = a/2·tanh(L/2a), da solução fechada de Vlasov. O limite usa a, com uma ponta só segurando."""
    s = secao("W 200 × 15,0")
    a = tb.na_aberta(s).a
    assert a == pytest.approx(math.sqrt(E * s.cw / (G * s.j)))
    exato = a / 2 * math.tanh(5.0 / (2 * a))
    # tensão na ponta da mesa: a mesa flete com B/h0, W = tf·b²/6
    na_mesa = lambda bim: bim / (s.h - s.tf) / (s.tf * s.b ** 2 / 6) / 1e3  # noqa: E731
    assert tb.na_aberta(s).normal == pytest.approx(na_mesa(a), rel=0.02) and tb.na_aberta(s).normal > 2 * na_mesa(exato)


def test_secao_u_a_mao():
    """U de 200 × 80, alma 6 e mesas 10 mm. b = 77, h0 = 190: e = 3·77²·10/(6·77·10 + 190·6) = 30,88 mm do meio da alma; ω na ponta da mesa = 95·(77 − 30,88) = 4381 mm²."""
    s = secao_u(0.200, 0.080, 0.006, 0.010)
    assert 1000 * tb.centro_de_torcao(s) == pytest.approx(3 - 30.88 - 40, abs=0.01)
    q = tb.na_aberta(s)
    assert q.normal == pytest.approx(q.a * 4381e-6 / s.cw / 1e3, rel=1e-3)
    # S_ω/t na mesa, onde ω se anula: 95·46,12²/2 = 101 040 mm³; na alma ela é menor
    assert q.corte == pytest.approx((0.010 / s.j + 2 * 101.04e-6 / s.cw) / 1e3, rel=5e-3)


def test_maior_torcao():
    """Dois torques de 1 num perfil preso nas duas pontas: ±1 no pórtico; com uma ponta só, 2. Uma corrente no meio que segure um deles não conta nos aplicados."""
    t = np.array([[1.0, 1.0, 0.0, 0.0, -1.0, -1.0]])
    assert tb.maior_torcao(t, (0, 5)) == 2.0
    preso = np.array([[0.5, 0.5, -0.5, -0.5, 0.5, 0.5, -0.5, -0.5]])
    um = np.array([1.0])
    assert tb.maior_torcao(preso, (0, 7)) == 1.0 and tb.maior_torcao(preso, (0, 7), [(3.0, um), (1.0, um)]) == 2.0


def test_soma_no_tubo_e_na_aberta():
    """Tubo, 5.5.2.2: 0,10 + 0,40 + (0,10 + 0,50)² = 0,86; com 20 % de TRd a torção sai. Aberta, 5.5.2.3: 0,50 + 0,20/(1 − 0,50) = 0,90 nas tensões normais e
    0,10 + 0,30 = 0,40 nas de cisalhamento."""
    tubo, i = secao("TQ 100 × 3,00"), secao("W 200 × 15,0")
    assert float(tb.com_flexao(tubo, 1.0, (0.0, 0.5), 0.1, 0.4, 0.1)) == pytest.approx(0.86)
    assert float(tb.com_flexao(tubo, 1.0, (0.0, 0.2), 0.1, 0.4, 0.1)) == 0.0
    assert float(tb.com_flexao(i, 1.0, (0.2, 0.3), 0.1, 0.4, 0.1)) == pytest.approx(0.90)
    assert float(tb.com_flexao(i, 1.0, (0.0, 0.9), 0.1, 0.4, 0.3)) == pytest.approx(1.2)


def test_flexao_do_i_no_regime_elastico():
    """Com a torção, o módulo plástico não conta: num HP 250 × 62 com My = 0,9·Wy·fy/γa1 a flexão entra com 0,90, e o bimomento amplia por 1/(1 − 0,90). Na linha da
    flexão, MRd/(W·fy/γa1) = 1,53 − (1,53 − 0,70)·(11,96 − 9,15)/(23,9 − 9,15) = 1,372, pela mesa semicompacta, e 0,90/1,372 = 0,656. No tubo vale MRd."""
    from types import SimpleNamespace
    s, fyd = secao("HP 250 × 62,0"), 345e3 / 1.10
    x, esf = np.linspace(0.0, 6.0, 9), np.zeros((1, 9, 6))
    esf[..., 5], esf[..., 3] = 0.9 * s.wy * fyd, 0.05
    peca = ve._Peca(SimpleNamespace(), "Viga", "HP 250 × 62,0", [], [0.0, 6.0], lx=6.0, ly=6.0, trechos=[(0.0, 6.0)])
    pior = ve._verificar_peca(peca, A572, ["ELU" + ap.SOMA], x, esf)[0]
    assert pior[ve.MY].aproveitamento == pytest.approx(0.656, rel=0.01)
    assert pior[ve.TORCAO].aproveitamento == pytest.approx(0.90 + 10 * 0.05 * tb.na_aberta(s).normal / (fyd / 1e3), rel=1e-3)
    tubo = secao("TQ 100 × 3,00")
    assert tb.flexoes(tubo, A572, 0.3, 1e3, 0.2, 1e3) == pytest.approx(0.5)


def _aproveitamento(v, nome):
    (k,) = [k for k, p in enumerate(v.pecas) if p.rotulo == nome]
    return next((q for q in v.peca(k).verificacoes if q.nome == ve.TORCAO), None)


def test_longarina_fina_nao_passa_e_viga_de_alma_de_frente_passa():
    """Na longarina Ue, a força entra a 100 mm do centro de torção; na W com a alma de frente, a 2 mm."""
    p, e = _galpao(2)
    c = _nas_longarinas(e)
    v = _verificador(p, e)
    fina, viga = _aproveitamento(v, "FE1-L2.1"), _aproveitamento(v, "V1")
    assert fina.aproveitamento > 2.0 and fina.item == "5.5.2.3" and viga.aproveitamento < 1.0
    # os dois braços inteiros numa ponta: a soma das forças verticais por 0,100 e das horizontais por 0,0708
    x = v.marinheiros.resolvidas[c.id]
    n = len(x.nomes) // 2
    nos = [q for q, (i, _l) in x.m.presos.items() if i == 1]
    fx, fz = (sum(x.reacoes[q][n:, g] for q in nos) for g in (0, 2))
    assert next(q.valor for q in fina.passos if q.simbolo == "TSd") == pytest.approx(max(np.abs(0.1 * fz + sinal * 0.0708 * fx).max() for sinal in (1, -1)), rel=0.05)


def test_escada_no_pilar_torce_menos_que_o_hp_aguenta():
    p, e = _galpao(2)
    _no_pilar(e)
    v = _verificador(p, e)
    q = _aproveitamento(v, "P1")
    assert 0.1 < q.aproveitamento < 0.5 and q.combinacao.endswith(ap.SOMA)
    # sem escada, nem a linha
    p, e = _galpao(2)
    assert _aproveitamento(_verificador(p, e), "P1") is None


def test_torcao_sem_conta_avisa():
    """Cantoneira e pilar que muda de perfil: a torção segue em aviso."""
    from types import SimpleNamespace
    peca = lambda nome, perfil: SimpleNamespace(elemento=SimpleNamespace(id=nome, nome=nome), tipo="Pilar", perfil=perfil, barras=[SimpleNamespace(id=nome + perfil)])  # noqa: E731
    for perfis in (["L 2\" × 1/4\""], ["W 200 × 15,0", "W 200 × 26,6"], ["W 200 × 15,0"]):
        m = object.__new__(ap.NoPortico)
        m.elementos, m.somados, m.sem_torcao, m._torques = set(), set(), {}, [{}]
        m.por_caso = lambda _g, n=len(perfis): [np.ones((1, 2 * n, 6))]
        pecas = [peca("P", q) for q in perfis]
        m.envoltorias(pecas, [(b.id, [0, 1]) for q in pecas for b in q.barras], {}, set())
        assert bool(m.sem_torcao) == (perfis != ["W 200 × 15,0"])


# --- parede do pilar --------------------------------------------------------------------------------------------------
def _passo(c, nome):
    return next(q.valor for q in c.passos if q.simbolo == nome)


def test_parede_do_tubo_com_exemplo_publicado():
    """Steel Tube Institute, «HSS Moment Connection Design Example» (2025): HSS 12 × 8 × 1/2 (t = 0,465 in, Fy = 50 ksi) e chapa de través de 6 1/2 × 3/8 in, tensão
    no pilar de 0,78: plastificação 96,7 kips, punção 115,9 e paredes de lado 179,6, com φ = 1. Aqui divididos por γa1."""
    pol, kip = 25.4, 4.44822
    s = secao_tubo_retangular(12 * pol / 1000, 8 * pol / 1000, 0.465 * pol / 1000)
    c = {q.titulo: q for q in ap.parede_do_tubo((10.0, 0, 0), (0, 0, 0), s, replace(A572, fy=50 * 6.89476), A572, True, 6.5 * pol, 0.375 * pol, 100.0, 5000.0, 0.78)}
    em_kips = lambda nome: c[nome].rd * GAMA_A1 / kip  # noqa: E731
    assert em_kips("Flexão da parede do pilar") == pytest.approx(96.7, rel=5e-3)
    assert em_kips("Punção na parede do pilar") == pytest.approx(115.9, rel=2e-3)
    assert em_kips("Escoamento das paredes de lado do pilar") == pytest.approx(179.6, rel=5e-3)


def test_forca_em_cada_filete_e_ponta_do_pilar():
    """2 kN, 0,3 kN·m entre filetes a 100 mm e 0,044 de lado em 88 mm: 1 + 3 + 3·0,044/0,088 = 5,5 kN. A 60 mm da ponta, meia plastificação e meia punção."""
    s = secao("TQ 100 × 3,00")
    longe, perto = (ap.parede_do_tubo((2.0, 0, 0), (0, -0.3, 0.044), s, A572, A572, True, 88.0, 3.0, 100.0, d, 0.5) for d in (3000.0, 60.0))
    assert longe[0].sd == pytest.approx(5.5)
    assert perto[0].rd == pytest.approx(longe[0].rd / 2) and perto[3].rd == pytest.approx(longe[3].rd / 2)


def test_o_que_a_nbr_16239_pede_a_mais_no_tubo():
    """TQ 100 × 3 e filetes de 88 mm numa travessa de 3 mm, 345 MPa. Largura eficaz: 10·3/100·88 = 26,4 mm; 26,4·3·345/1,10 = 24,84 kN. Os dois filetes juntos, com 10 kN de
    frente: β = 0,88, η = 1: N = 345·9·(2/0,12 + 4/√0,12)/1e3 = 87,60 kN, com o 1,1 da norma cancelando o γa1, e 10/87,60 = 0,1142."""
    c = {q.titulo: q for q in ap.parede_do_tubo((10.0, 0, 0), (0, 0, 0), secao("TQ 100 × 3,00"), A572, A572, True, 88.0, 3.0, 100.0, 3000.0, 0.0)}
    assert c["Largura eficaz da travessa na parede do pilar"].rd == pytest.approx(24.84, rel=1e-3)
    # as duas paredes de lado: 345·3·(2·3 + 10·3) = 37,26 kN
    assert c["Esmagamento das paredes de lado do pilar"].rd == pytest.approx(37.26, rel=1e-3)
    assert c["Flexão da parede do pilar, os dois filetes juntos"].sd == pytest.approx(0.1142, rel=1e-3)


def test_parede_do_u_a_mao():
    """U 200 × 75 × 4,75. Mesa: balanço 32,75 mm, faixa 50 + 57,31 = 107,31; (1 + 1)·0,03275 + 0,02/2 = 0,0755 kN·m contra 107,31·4,75²/4·345/1,10 = 0,1898.
    Alma: vão 200, faixa 50 + 100 = 150; 2·0,200/4 + 0,02/4 = 0,105 contra 0,2654."""
    s = secao("U 200 × 75 × 4,75")
    mesa, alma = (ap.parede_do_u((2.0, 0, 0), (0, 0.1, 0.02), s, A572, q, 100.0, 3000.0, 0.0) for q in (True, False))
    assert mesa.sd == pytest.approx(0.0755) and mesa.rd == pytest.approx(0.1898, rel=1e-3)
    assert alma.sd == pytest.approx(0.105) and alma.rd == pytest.approx(0.2654, rel=1e-3)


def test_tensao_do_pilar_na_parede_do_u():
    """Faixa em fibras, com a tensão n·fy/γa1 ao longo do pilar na espessura toda: a de través, em cada face, é a raiz de σ² − nσ + n² = 1, e a linha neutra é a que zera a força."""
    s = secao("U 200 × 75 × 4,75")
    rd = lambda n: ap.parede_do_u((2.0, 0, 0), (0, 0.1, 0.02), s, A572, True, 100.0, 3000.0, n / GAMA_A1).rd  # noqa: E731
    for n in (0.3, 0.5, 0.8, 0.95):
        puxada, apertada = max(np.roots([1, -n, n * n - 1])), min(np.roots([1, -n, n * n - 1]))
        z = np.linspace(-1, 1, 200001)
        neutra = (puxada + apertada) / (puxada - apertada)
        momento = np.mean(np.where(z > neutra, puxada, apertada) * z) * 2          # sobre o de n = 0
        assert abs(np.mean(np.where(z > neutra, puxada, apertada))) < 1e-4 and rd(n) / rd(0.0) == pytest.approx(momento, rel=1e-3)
    assert rd(1.0) == 0.0


def test_tensao_do_pilar_em_u_leva_o_bimomento():
    """N/A + Mx/Wx + My/Wy mais o do bimomento a·T*·ω/Cw, só nas combinações com a escada."""
    p, e = _galpao(2)
    for q in e.pilares:
        q.lances[0].perfil = "U 200 × 75 × 4,75"
    _no_pilar(e)
    v = _verificador(p, e)
    ident = next(q.elemento.id for q in v.pecas if q.rotulo == "P1")
    (k,), s = v.da_peca(ident), secao("U 200 × 75 × 4,75")
    esf, fy = np.abs(v._esforcos(k)), v._com(k, "")[1].fy
    sem = (esf[..., 0] / s.area + esf[..., 4] / s.wx + esf[..., 5] / s.wy) / (1e3 * fy)
    com = np.array([n.endswith(ap.SOMA) for n in v._nomes_da(k)])
    t = v._da_escada[k][1][0, 3]
    assert t > 0.05 and v.tensao(ident) == pytest.approx(max(sem[~com].max(), sem[com].max() + t * tb.na_aberta(s).normal / fy), rel=1e-3)


def test_filetes_no_u():
    """Na mesa do dobrado de 75, do fim da dobra (2t = 9,5) à borda; nas costas de 200, entre as duas dobras; do lado aberto, nada."""
    onde = lambda *a: ap.filetes_da_travessa("U 200 × 75 × 4,75", *a)  # noqa: E731
    larga = (-295.0, 295.0)
    assert [q[0] for q in onde(True, "U 100 × 50 × 3,00", larga)[0]] == pytest.approx([-28.0, 37.5])
    assert [q[0] for q in onde(False, "U 100 × 50 × 3,00", larga, True)[0]] == pytest.approx([-90.5, 90.5])
    assert onde(False, "U 100 × 50 × 3,00", larga) is None


@pytest.mark.parametrize("perfil, lado, tem", [("TQ 100 × 3,00", cj.ATRAS, True), ("U 200 × 75 × 4,75", cj.ATRAS, True), ("U 200 × 75 × 4,75", cj.A_ESQUERDA, True),
                                               ("U 200 × 75 × 4,75", cj.A_DIREITA, False)])
def test_no_edificio(perfil, lado, tem):
    p, e = _galpao(2)
    for q in e.pilares:
        q.lances[0].perfil = perfil
    _no_pilar(e, lado)
    r = _verificador(p, e).resultado()
    apoio = [x for x in r.perfis if x.nome == "EM1-apoio P1"]
    if perfil[0] == "T":
        assert len(apoio[0].verificacoes) >= 5 and "Punção na parede do pilar" in {q.nome for q in apoio[0].verificacoes}
    assert bool(apoio) == tem and any("parede do pilar" in a for a in r.avisos) != tem
    assert any("solda da travessa no pilar" in a for a in r.avisos) != tem
