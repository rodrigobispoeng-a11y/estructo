"""V.5: redistribuição (14.6.4.3), seções de cálculo, cortante por vão e envoltória decalada (18.3.2.3.1).

Oráculos à mão (estática da viga contínua e fórmulas da NBR 6118:2023 escritas no próprio teste) e o 1º exemplo do
Bastos (Flexão normal simples, Unesp, 2015, p. 18: bw = 20, h = 50, d = 47 cm, C20, Md = 140 kN·m → As = 8,10 cm²).
Os diagramas são amostrados a cada 1/32 m, passo que acerta os picos de cada caso (3L/8 = 1,875 m e 1,96875 m)."""
from __future__ import annotations

import math

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, SOLVER, DiagramaViga, EsforcoViga

PASSO = 1.0 / 32.0


def _pilar(nome: str, centro: float, t: float = 0.20) -> ApoioViga:
    return ApoioViga(nome, PILAR, centro - t / 2, centro + t / 2)


def _viga(centros: list[float], b: float = 0.20, h: float = 0.50, t: float = 0.20) -> VigaEntrada:
    apoios = tuple(_pilar(f"P{i + 1}", c, t) for i, c in enumerate(centros))
    vaos = tuple(VaoViga(i + 1, a.s1, b_.s0, a, b_) for i, (a, b_) in enumerate(zip(apoios, apoios[1:])))
    return VigaEntrada("V1", "V1", b, h, centros[-1] - centros[0], apoios, vaos)


def _amostras(fim: float) -> list[float]:
    return [i * PASSO for i in range(int(round(fim / PASSO)) + 1)]


def _biapoiada(q: float, L: float, nome: str = "ELU1") -> DiagramaViga:
    xs = _amostras(L)
    return DiagramaViga(nome, ELU, tuple(xs), tuple(q * x * (L - x) / 2 for x in xs),
                        tuple(q * (L / 2 - x) for x in xs))


def _dois_vaos(q: float, L: float) -> DiagramaViga:
    """Viga contínua de dois vãos iguais com carga uniforme: M do apoio central = −qL²/8, RA = 3qL/8."""
    xs = _amostras(2 * L)
    ra = 3 * q * L / 8
    ms, vs = [], []
    for x in xs:
        u = x if x <= L else 2 * L - x
        m = ra * u - q * u * u / 2
        v = ra - q * u
        ms.append(m)
        vs.append(v if x <= L else -v)
    # salto de V no apoio central: os dois lados
    i = xs.index(L)
    xs.insert(i + 1, L)
    ms.insert(i + 1, ms[i])
    vs[i] = ra - q * L
    vs.insert(i + 1, -(ra - q * L))
    return DiagramaViga("ELU1", ELU, tuple(xs), tuple(ms), tuple(vs))


def test_redistribuicao_dois_vaos_pela_estatica():
    """q = 10 kN/m, L = 5 m: Mapoio = −31,25 kN·m. Com δ = 0,85: Mapoio = −26,5625; o vão extremo, com momentos 0 e
    −26,5625 nas pontas, tem RA = qL/2 − 26,5625/L = 19,6875 kN e Mmáx = RA²/(2q) = 19,3799 kN·m em x = RA/q."""
    q, L, delta = 10.0, 5.0, 0.85
    viga = _viga([0.0, L, 2 * L])
    d = dm.redistribuir(_dois_vaos(q, L), viga, delta)
    m_apoio = delta * (-q * L ** 2 / 8)
    assert d.valor("m", L) == pytest.approx(m_apoio, abs=1e-9)
    ra = q * L / 2 + m_apoio / L
    assert d.valor("v", 0.0) == pytest.approx(ra, abs=1e-9)
    assert d.valor("m", ra / q) == pytest.approx(ra ** 2 / (2 * q), abs=1e-9)
    assert d.valor("v", L, "esq") == pytest.approx(ra - q * L, abs=1e-9)
    assert d.valor("v", L, "dir") == pytest.approx(-(ra - q * L), abs=1e-9)
    # o apoio da ponta (momento nulo) não muda; δ = 1 devolve o mesmo diagrama
    assert d.valor("m", 0.0) == pytest.approx(0.0, abs=1e-12)
    original = _dois_vaos(q, L)
    assert dm.redistribuir(original, viga, 1.0) is original


def test_balanco_nao_redistribui_e_limites_de_delta():
    """O apoio vizinho de balanço tem momento isostático (14.6.4.3); δ mínimo 0,75 (nós fixos) e 0,90 (móveis);
    x/d ≤ (δ − 0,44)/1,25 até C50 e (δ − 0,56)/1,25 acima."""
    p1, p2 = _pilar("P1", 0.0), _pilar("P2", 4.0)
    vaos = (VaoViga(1, p1.s1, p2.s0, p1, p2), VaoViga(2, p2.s1, 5.5, p2, None))
    viga = VigaEntrada("V1", "V1", 0.2, 0.5, 5.5, (p1, p2), vaos)
    assert dm.redistribuivel(viga, p1) and not dm.redistribuivel(viga, p2)
    assert dm.delta_minimo(False) == 0.75 and dm.delta_minimo(True) == 0.90
    assert dm.xd_redistribuicao(0.85, 30) == pytest.approx((0.85 - 0.44) / 1.25)
    assert dm.xd_redistribuicao(0.90, 60) == pytest.approx((0.90 - 0.56) / 1.25)


def test_envoltoria_decalada_parabola():
    """M = q·x(L − x)/2, q = 44,8 kN/m, L = 5 m, aℓ = 0,5 m: Mdec(x) = M(x + aℓ) antes do pico deslocado,
    Mmáx = qL²/8 = 140 kN·m em |x − L/2| ≤ aℓ e M(x − aℓ) depois (18.3.2.3.1)."""
    q, L, al = 44.8, 5.0, 0.5
    viga = _viga([0.0, L])
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(q, L),))
    env = esf.envoltoria(ELU)
    dec = dm.envoltoria_decalada(env, viga, {1: al})

    def m(x):
        return q * x * (L - x) / 2

    def em(x):
        return dm.extremo(dec.x, dec.m_max, x, x, maior=True)[1]

    assert em(1.0) == pytest.approx(m(1.5), abs=1e-9)
    assert em(2.25) == pytest.approx(q * L ** 2 / 8, abs=1e-9)
    assert em(2.95) == pytest.approx(q * L ** 2 / 8, abs=1e-9)
    assert em(4.0) == pytest.approx(m(3.5), abs=1e-9)
    assert em(0.0) == pytest.approx(m(0.5), abs=1e-9)


def test_decalagem_com_al_diferente_nos_dois_vaos():
    """Dois vãos (q = 10, L = 5), aℓ = 0,3125 m no vão 1 e 0,5 m no vão 2 (múltiplos do passo, para o oráculo cair
    nos pontos amostrados). O pico negativo no centro do apoio pertence aos dois vãos e anda o maior aℓ: em
    x = 4,625 e 5,375 o mínimo decalado ainda é −31,25. Em x = 5,625 só entram pontos do vão 2 (ξ ≥ 5,125):
    Mdec = M(5,125). Em x = 4,4375 entram ξ do vão 1 até 4,75 e nada do vão 2 (que só alcança 4,9375): M(4,75)."""
    q, L = 10.0, 5.0
    viga = _viga([0.0, L, 2 * L])
    env = EsforcoViga("V1", DIGITADO, (_dois_vaos(q, L),)).envoltoria(ELU)
    dec = dm.envoltoria_decalada(env, viga, {1: 0.3125, 2: 0.5})
    ra = 3 * q * L / 8

    def m(x):
        u = x if x <= L else 2 * L - x
        return ra * u - q * u * u / 2

    def emin(x):
        return dm.extremo(dec.x, dec.m_min, x, x, maior=False)[1]

    assert emin(4.625) == pytest.approx(-q * L ** 2 / 8, abs=1e-9)
    assert emin(5.375) == pytest.approx(-q * L ** 2 / 8, abs=1e-9)
    assert emin(5.625) == pytest.approx(m(5.125), abs=1e-9)
    assert emin(4.4375) == pytest.approx(m(4.75), abs=1e-9)


def test_dimensionar_biapoiada_bastos_e_cortante_a_mao():
    """bw = 0,20, h = 0,50, d′ = 0,02 + 0,005 + 0,010/2 = 0,03 m (d = 47 cm), C20. q = 44,8 kN/m em L = 5 m entre
    centros de pilares de 0,20 m: Md = 140 kN·m → As = 8,10 cm² (Bastos p. 18).
    Cortante na face (x = 0,1 m): Vsd = 44,8·2,4 = 107,52 kN. Modelo I (17.4.2.2): fctd = 0,7·0,3·20^(2/3)/1,4 MPa,
    Vc0 = 0,6·fctd·bw·d, Asw/s = (Vsd − Vc0)/(0,9·d·fywd). aℓ = d·Vsd/(2(Vsd − Vc)) limitado a d: 0,47 m."""
    q, L = 44.8, 5.0
    viga = _viga([0.0, L])
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(q, L),))
    par = dm.ParametrosViga(fck=20, cobrimento=0.02, phi_estribo=5.0, phi_long=10.0)
    r = dm.dimensionar_viga(viga, esf, par)
    assert par.d_linha == pytest.approx(0.03)
    [vao] = [s for s in r.flexao if s.rotulo == "Vão 1"]
    assert vao.md == pytest.approx(140.0) and vao.s == pytest.approx(2.5)
    assert vao.resultado.as_calc == pytest.approx(8.10, abs=0.005)
    assert not [s for s in r.flexao if s.rotulo.startswith("Apoio")]       # biapoiada: sem negativo

    [tr] = r.cortante
    vsd = q * (L / 2 - 0.1)
    fctd = 0.7 * 0.3 * 20 ** (2 / 3) / 1.4 / 10            # kN/cm²
    vc0 = 0.6 * fctd * 20 * 47
    asw = (vsd - vc0) / (0.9 * 47 * 50 / 1.15)              # cm²/cm
    assert tr.vsd == pytest.approx(vsd)
    assert tr.cortante.asw_calc == pytest.approx(asw, rel=1e-9)
    assert tr.a_l == pytest.approx(min(0.47 * vsd / (2 * (vsd - vc0)), 0.47))
    assert tr.torcao is None and r.ok


def test_al_menor_que_d_e_negativo_do_apoio_com_redistribuicao():
    """Dois vãos de 5 m, q = 60 kN/m, C25, d = 0,47 m. Apoio central: Md = −qL²/8 = −187,5 kN·m; com δ = 0,90,
    −168,75 kN·m e x/d ≤ (0,90 − 0,44)/1,25 = 0,368 na seção do apoio. Cortante do vão 1 na face do apoio central
    (x = 4,9 m) com RA = qL/2 − 168,75/L: Vsd = |RA − 4,9·q|. aℓ = d·Vsd/(2(Vsd − Vc0)) (modelo I, α = 90°)."""
    q, L, delta = 60.0, 5.0, 0.90
    viga = _viga([0.0, L, 2 * L])
    esf = EsforcoViga("V1", DIGITADO, (_dois_vaos(q, L),))
    par = dm.ParametrosViga(fck=25, cobrimento=0.02, phi_estribo=5.0, phi_long=10.0, delta=delta)
    r = dm.dimensionar_viga(viga, esf, par)
    [ap] = [s for s in r.flexao if s.rotulo == "Apoio P2"]
    assert ap.md == pytest.approx(delta * -q * L ** 2 / 8, abs=1e-9)
    assert ap.xd_lim == pytest.approx((0.90 - 0.44) / 1.25)
    assert ap.resultado.conc.xd_lim == pytest.approx((0.90 - 0.44) / 1.25)
    vao1 = [s for s in r.flexao if s.rotulo == "Vão 1"][0]
    assert vao1.xd_lim is None
    ra = q * L / 2 + ap.md / L
    assert vao1.md == pytest.approx(ra ** 2 / (2 * q), abs=1e-9)        # pico em RA/q = 62/32 m, amostrado

    tr1 = r.cortante[0]
    vsd = abs(ra - q * 4.9)
    fctd = 0.7 * 0.3 * 25 ** (2 / 3) / 1.4 / 10
    vc0 = 0.6 * fctd * 20 * 47
    assert tr1.vsd == pytest.approx(vsd, abs=1e-9)
    al = 0.47 * vsd / (2 * (vsd - vc0))
    assert 0.5 * 0.47 < al < 0.47
    assert tr1.a_l == pytest.approx(al, rel=1e-9)


def test_torcao_entra_no_estribo():
    """Com T constante de 10 kN·m no vão, a torção entra nos estribos (17.7.2.3): A90/s = TSd·tg θ/(2·Ae·fywd) por
    ramo externo, θ = 45°; parede equivalente de 17.5.1.4.1 com he = A/u = 20·50/140 cm e Ae = (bw − he)(h − he)."""
    q, L = 20.0, 5.0
    d0 = _biapoiada(q, L)
    d = DiagramaViga(d0.nome, ELU, d0.x, d0.m, d0.v, tuple(10.0 for _ in d0.x))
    viga = _viga([0.0, L])
    par = dm.ParametrosViga(fck=25, cobrimento=0.02, phi_estribo=5.0, phi_long=10.0)   # c1 = 3 cm < he/2
    r = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (d,)), par)
    [tr] = r.cortante
    he = 20 * 50 / 140
    ae = (20 - he) * (50 - he)
    assert tr.tsd == pytest.approx(10.0)
    assert tr.torcao.a90 == pytest.approx(1000 * 1.0 / (2 * ae * 50 / 1.15), rel=1e-9)
    assert tr.estribos.por_ramo == pytest.approx(tr.cortante.asw / 2 + tr.torcao.a90, rel=1e-12)


def test_solver_dimensiona_d401_e_delta_fora_da_faixa():
    """D-401 (17/11/2026): o solver dimensiona como o digitado (a D-282 o recusava até as combinações do S.4a)."""
    viga = _viga([0.0, 5.0])
    solver = dm.dimensionar_viga(viga, EsforcoViga("V1", SOLVER, (_biapoiada(10.0, 5.0),)), dm.ParametrosViga(fck=25))
    digitado = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_biapoiada(10.0, 5.0),)),
                                   dm.ParametrosViga(fck=25))
    assert solver.flexao[0].md == pytest.approx(digitado.flexao[0].md, rel=1e-12)
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(10.0, 5.0),))
    with pytest.raises(dm.ErroDimensionamento, match="14.6.4.3"):
        dm.dimensionar_viga(viga, esf, dm.ParametrosViga(fck=25, delta=0.70))
    with pytest.raises(dm.ErroDimensionamento, match="14.6.4.3"):
        dm.dimensionar_viga(viga, esf, dm.ParametrosViga(fck=25, delta=0.85, nos_moveis=True))
    assert math.isfinite(dm.dimensionar_viga(viga, esf, dm.ParametrosViga(fck=25, delta=0.75)).flexao[0].md)


def test_pilar_largo_na_ponta_redistribui_e_decala_desde_a_ponta_do_diagrama():
    """Biengastada entre centros de pilares de 1,25 m (P1 de 0 a 1,25, P2 de 5,0 a 6,25), L = 5 m, q = 10 kN/m; o
    diagrama começa na face externa (x = 0) e, dentro do pilar, M fica constante = −qL²/12 e V = 0 (salto de V no
    centro). Com δ = 0,80 os dois nós vão a 0,80·(−20,833) = −16,667 kN·m, constante dentro dos pilares (sem salto
    de M), e o vão fica qu(L − u)/2 − 16,667: no meio, 31,25 − 16,667 = 14,583 kN·m. A decalada nunca fica menos
    desfavorável que a envoltória."""
    q, L, delta = 10.0, 5.0, 0.80
    ce, cd = 0.625, 5.625
    p1, p2 = ApoioViga("P1", PILAR, 0.0, 1.25), ApoioViga("P2", PILAR, 5.0, 6.25)
    viga = VigaEntrada("V1", "V1", 0.20, 0.50, 6.25, (p1, p2), (VaoViga(1, 1.25, 5.0, p1, p2),))
    me = -q * L ** 2 / 12
    xs, ms, vs = [0.0], [me], [0.0]
    for k in range(int(L / PASSO) + 1):
        u = k * PASSO
        xs.append(ce + u)
        ms.append(q * u * (L - u) / 2 + me)
        vs.append(q * (L / 2 - u))
    vs[1] = 0.0
    xs.insert(2, ce)
    ms.insert(2, me)
    vs.insert(2, q * L / 2)
    xs += [cd, 6.25]
    ms += [me, me]
    vs += [0.0, 0.0]
    d = DiagramaViga("ELU1", ELU, tuple(xs), tuple(ms), tuple(vs))
    r = dm.redistribuir(d, viga, delta)
    m_no = delta * me
    for x in (0.0, 0.3, ce, cd, 6.0, 6.25):
        assert r.valor("m", x, "esq") == pytest.approx(m_no, abs=1e-9)
        assert r.valor("m", x, "dir") == pytest.approx(m_no, abs=1e-9)
    assert r.valor("m", ce + L / 2) == pytest.approx(q * L ** 2 / 8 + m_no, abs=1e-9)
    assert r.valor("v", 0.3) == pytest.approx(0.0) and r.valor("v", ce, "dir") == pytest.approx(q * L / 2)

    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (d,)),
                              dm.ParametrosViga(fck=25, cobrimento=0.02, phi_estribo=5.0, phi_long=10.0, delta=delta))
    apoios = {s.rotulo: s for s in res.flexao}
    assert apoios["Apoio P1"].md == pytest.approx(m_no, abs=1e-9)
    assert apoios["Apoio P2"].md == pytest.approx(m_no, abs=1e-9)
    assert apoios["Vão 1"].md == pytest.approx(q * L ** 2 / 8 + m_no, abs=1e-9)
    env, dec = res.envoltoria, res.decalada
    for x, mx, mn in zip(env.x, env.m_max, env.m_min):
        assert dm.extremo(dec.x, dec.m_max, x, x, maior=True)[1] >= mx - 1e-9
        assert dm.extremo(dec.x, dec.m_min, x, x, maior=False)[1] <= mn + 1e-9
