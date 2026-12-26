"""AS.9l3: viga mista contínua ou de ponta rígida, com a laje só no momento positivo (D-4126 a D-4128). Contas à mão no próprio teste; a mudança dos
momentos com a laje contra uma linha de vigas resolvida inteira por elementos de barra, aqui no teste."""
import math

import numpy as np
import pytest

from estructo.aco import barras as ba
from estructo.aco import viga_mista as vm
from estructo.aco import viga_mista_continua as vc
from tests.test_viga_mista_as9g import GR350, PINOS, PS, X, _de, _em_areas, _laje, _resultado

N = 40                                                        # elementos por vão


def _linha(vaos, cargas, inercia, mola, pontas):
    """(momentos, descidas) por vão da linha contínua com EI = 1 junto dos apoios com momento e `inercia` no resto; `mola` nos apoios do meio e
    `pontas` nos extremos, ao giro."""
    nos, ultimo = N * len(vaos) + 1, len(vaos) - 1
    K, F, partes = np.zeros((2 * nos, 2 * nos)), np.zeros(2 * nos), []
    for v, (L, q) in enumerate(zip(vaos, cargas)):
        h = L / N
        for i in range(N):
            xi = (i + 0.5) / N
            fissurada = ((v > 0 or pontas[0]) and xi < 0.15) or ((v < ultimo or pontas[1]) and xi > 0.85)
            k = (1.0 if fissurada else inercia) / h ** 3 * np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                                                                    [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
            f, d = q * h / 2 * np.array([1, h / 6, 1, -h / 6]), 2 * (v * N + i) + np.arange(4)
            K[np.ix_(d, d)] += k
            F[d] += f
            partes.append((d, k, f))
    for j in range(len(vaos) + 1):
        K[2 * j * N, 2 * j * N] += 1e9
        K[2 * j * N + 1, 2 * j * N + 1] += pontas[0] if j == 0 else pontas[1] if j > ultimo else mola
    u, saida = np.linalg.solve(K, F), []
    for v in range(len(vaos)):
        forcas = [k @ u[d] - f for d, k, f in partes[v * N:(v + 1) * N]]
        saida.append((np.array([f[1] for f in forcas] + [-forcas[-1][3]]), u[2 * v * N:2 * (v + 1) * N + 1:2]))
    return saida


def test_a_linha_do_teste_contra_as_formulas():
    (m, w), = _linha([2.0], [3.0], 1.0, 0.0, (0.0, 0.0))
    assert m[N // 2] == pytest.approx(3 * 4 / 8) and w[N // 2] == pytest.approx(5 * 3 * 16 / 384, rel=1e-4)
    (m, _w), _ = _linha([1.0, 1.0], [1.0, 1.0], 1.0, 0.0, (0.0, 0.0))
    assert m[-1] == pytest.approx(-1 / 8, rel=1e-4)


def test_momento_e_flecha_com_a_laje_contra_a_linha_inteira():
    """400 linhas de 2 a 4 vãos desiguais, com cargas alternadas e pilares moles e rígidos: o momento do vão e a flecha não ficam abaixo dos da linha
    resolvida com a laje, a menos de 1 % de qL²/8 e de 0,5 % da flecha biapoiada (D-4127)."""
    rng, dos_momentos, das_flechas = np.random.default_rng(7), [], []
    for _ in range(400):
        n = int(rng.integers(2, 5))
        vaos, cargas = rng.uniform(0.7, 1.3, n), np.where(rng.random(n) < 0.3, 0.4, 1.0)
        razao, mola, pontas = rng.uniform(1.3, 5.0), rng.choice([0.0, 2.0, 10.0]), rng.choice([0.0, 4.0], 2)
        so_perfil, com = _linha(vaos, cargas, 1.0, mola, pontas), _linha(vaos, cargas, razao, mola, pontas)
        for v, L in enumerate(vaos):
            if cargas[v] < 1.0:
                continue
            presas = bool(v > 0 or pontas[0]), bool(v < n - 1 or pontas[1])
            m, mais = vc.com_a_laje(np.linspace(0.0, L, N + 1), so_perfil[v][0], L, 1.0, razao, presas)
            dos_momentos.append((m.max() - com[v][0].max()) / (L * L / 8))
            das_flechas.append(((so_perfil[v][1] + mais * vc.E * 1000).max() - com[v][1].max()) / (5 * L ** 4 / 384))
    assert min(dos_momentos) > -0.01 and np.median(dos_momentos) < 0.06
    assert min(das_flechas) > -0.005 and np.median(das_flechas) < 0.03


def test_momento_das_pontas_a_mao():
    """Biengastada, inércia 3 vezes maior entre 0,15L e 0,85L. O engastamento é ∫M0/I ÷ ∫1/I: com M0 = 4ξ(1−ξ), ∫ de 0 a 0,15 é 2·0,15² − 4·0,15³/3 = 0,0405,
    e o do vão, 2/3. Com a laje (0,081 + 0,585667/3)/(0,3 + 0,7/3) = 0,517917; sem ela 0,666667; a razão, 0,776875."""
    x = np.linspace(0.0, 8.0, 33)
    m0 = 10 * x * (8 - x) / 2
    novo, _w = vc.com_a_laje(x, m0 - 10 * 64 / 12, 8.0, 1.0, 3.0, (True, True))
    assert novo[0] == pytest.approx(-10 * 64 / 12 * 0.776875 * vc.FOLGA, rel=2e-3) and novo[16] - novo[0] == pytest.approx(80.0)
    # articulada: o momento não muda e a flecha é a da inércia nova
    novo, mais = vc.com_a_laje(x, m0, 8.0, PS.ix, 3 * PS.ix, (False, False))
    assert novo == pytest.approx(m0) and mais[16] == pytest.approx(-2 / 3 * 5 * 10 * 8 ** 4 / (384 * vc.E * 1000 * PS.ix), rel=1e-3)
    # o momento que traciona embaixo, na ponta, não baixa
    assert vc.com_a_laje(x, m0 + 20.0, 8.0, 1.0, 3.0, (True, True))[0][0] == pytest.approx(20.0)


def test_regiao_positiva():
    """Apoiada e engastada: M = 3qLx/8 − qx²/2, nulo em 0,75L."""
    x = np.linspace(0.0, 8.0, 81)
    a, b = vc.entre_nulos(x, 3 * 80 * x / 8 - 10 * x * x / 2)
    assert a == pytest.approx(0.0) and b == pytest.approx(6.0, abs=0.01)
    assert [vc.regiao_positiva(p) for p in ((False, False), (True, False), (True, True))] == [1.0, 0.8, 0.7]


def test_cb_com_a_mesa_de_cima_presa_na_laje():
    """5.4.2.4-a, à mão: biengastada (−2, +1, −2): 3 − 2/3 + 8/3·1/4 = 3,0; uma ponta (−8, +4, 0): 3 + 8/3·4/8 = 4,333; momento igual: 1,0."""
    x = np.array([0.0, 0.5, 1.0])
    assert vc.cb_sob_a_laje(x, np.array([-2.0, 1.0, -2.0]), 0.0, 1.0) == pytest.approx(3.0)
    assert vc.cb_sob_a_laje(x, np.array([-8.0, 4.0, 0.0]), 0.0, 1.0) == pytest.approx(3 + 8 / 3 * 4 / 8)
    assert vc.cb_sob_a_laje(x, np.array([-1.0, -1.0, -1.0]), 0.0, 1.0) == pytest.approx(1.0)
    assert vc.cb_sob_a_laje(x, np.array([4.0, 6.0, -8.0]), 0.0, 1.0) == pytest.approx(3 + 2 / 3 * 4 / 8 + 8 / 3 * 6 / 8)
    assert vc.cb_sob_a_laje(x, np.array([-1.0, -3.0, -1.0]), 0.0, 1.0) is None                 # a carga para cima
    assert vc.cb_sob_a_laje(x, np.array([0.0, 3.0, 0.0]), 0.0, 1.0) is None


def test_armadura_da_fissura_a_mao():
    """tc = 8,5 cm, C30, ø10: σ = 416·0,3^0,6·√3 = 349,9 MPa; 0,8·0,9·3,0·85000/349,9 = 524,7 mm²/m."""
    assert vc.armadura_da_fissura(0.085, 30.0) == pytest.approx(524.7, rel=1e-3)


# --- a viga inteira -------------------------------------------------------------------------------------------------
def _engastada(antes=8.0, depois=10.0, pinos=PINOS, sinal=1.0, **k):
    """8 m, engastada nos dois lados, com `antes` kN/m de concreto antes da cura e `depois` de sobrecarga."""
    para = X * (8.0 - X) / 2 - 64 / 12
    flecha = X ** 2 * (8 - X) ** 2 / (24 * 200e6 * PS.ix)
    momentos = [para * (1.35 * antes + 1.5 * depois), *([-0.2 * para] if sinal < 0 else [])]
    return vc.verificar(PS, GR350, _laje(), 8.0, pinos, [vm.Obra(0.0, 8.0, 0.0, antes, 3.0)], X, ["C1", "C2"][:len(momentos)], np.array(momentos), ["R1"],
                        [vm.Rara(para * antes, para * depois, flecha * antes, flecha * depois)], 0.4, 350.0, (True, True), [(0.0, 8.0)], **k)


def test_viga_engastada_a_mao():
    r, qd = _engastada(), 1.35 * 8 + 1.5 * 10
    curta = vm.homogeneizada(PS, _laje(), False).inercia / PS.ix
    # a razão dos engastamentos, como na conta de cima, com a inércia curta
    ponta = qd * 64 / 12 * (0.081 + (2 / 3 - 0.081) / curta) / (0.3 + 0.7 / curta) * 1.5 * vc.FOLGA
    meio = qd * 8 - ponta
    livre = math.sqrt(2 * meio / qd)                                                # do meio ao momento nulo
    lado = sum(4 - livre < p < 4 for p in PINOS)
    eta = lado * 0.8 * 70.97 / 1438.47                                              # os pinos e a interação completa do exemplo publicado
    g = _de(r, vm.INTERACAO)
    assert g.resistente == pytest.approx(eta, rel=2e-3)
    m = _de(r, vm.MOMENTO)
    dos_pinos = {x: min(sum(4 - livre < p < x for p in PINOS), sum(x < p < 4 + livre for p in PINOS)) * 0.8 * 70.97 for x in X[8:25]}
    razoes = {x: (meio - qd * (x - 4) ** 2 / 2) / vm.plastica(PS, GR350, _laje(), c).mrd for x, c in dos_pinos.items() if c}
    assert m.aproveitamento == pytest.approx(max(razoes.values()), rel=3e-3)
    # no apoio, em serviço, só o perfil
    assert _de(r, vc.TENSAO_NO_APOIO).solicitante == pytest.approx(18 * 64 / 12 / (PS.ix / 0.175) / 1000, rel=1e-3)
    # na concretagem: 1,30·(8 + 3)·8²/12 no apoio, com Cb = 12,5/(2,5 + 3·0,125 + 4·0,5 + 3·0,125) = 2,381
    obra = _de(r, vc.OBRA_NO_APOIO)
    assert obra.solicitante == pytest.approx(1.30 * 11 * 64 / 12, rel=1e-3)
    assert obra.resistente == pytest.approx(ba.flexao_x(PS, GR350, 8.0, 12.5 / 5.25).rd, rel=1e-3)
    assert len(r.notas) == 2 and "5,2 cm²/m" in r.notas[0]


def test_flecha_da_engastada_entre_a_do_perfil_e_a_da_mista():
    f, do_perfil = _de(_engastada(), vm.FLECHA).solicitante, 1000 * 18 * 8 ** 4 / (384 * 200e6 * PS.ix)
    concreto = 1000 * 8 * 8 ** 4 / (384 * 200e6 * PS.ix)                                          # esse fica no perfil
    toda = 10 / 18 * do_perfil * PS.ix / vm.homogeneizada(PS, _laje(), False).inercia
    assert concreto + toda < f < do_perfil


def test_o_vento_para_cima_nao_muda_a_concretagem():
    """A combinação de sucção tem momento de vão quase nulo; a parte do apoio na concretagem sai das permanentes."""
    com, sem = _engastada(sinal=-1.0), _engastada()
    assert _de(com, vc.OBRA_NO_APOIO).solicitante == pytest.approx(_de(sem, vc.OBRA_NO_APOIO).solicitante)
    assert _de(com, vm.MOMENTO).aproveitamento == pytest.approx(_de(sem, vm.MOMENTO).aproveitamento)


def test_escorada_nao_tem_concretagem():
    nomes = {v.nome for v in _engastada(escorada=True).verificacoes}
    assert not nomes & {vm.OBRA, vc.OBRA_NO_APOIO} and {vm.MOMENTO, vc.TENSAO_NO_APOIO, vm.FLECHA} <= nomes


def test_sem_pinos_nao_passa_calada():
    assert not _de(_engastada(pinos=()), vm.INTERACAO).ok


# --- no edifício ----------------------------------------------------------------------------------------------------
def test_viga_rigida_nos_pilares_sai_mista():
    p, e = _em_areas((-0.2, 12.2, {}))                       # a laje passa da V1, rígida nos pilares, de 5 m
    v1 = next(q for q in _resultado(p, e).perfis if q.nome == "V1")
    assert not v1.sem_laje and any("L.1.1.2 d" in a for a in v1.avisos)
    m = _de(v1, vm.MOMENTO)
    assert m.passos[0].valor == pytest.approx(0.2 + 0.7 * 5 / 8)                                  # a borda de um lado, 0,7L/8 do outro (L.2.2.2)
    apoio = _de(v1, "Flexão no plano da alma (Mx)")
    assert apoio.x in (0.0, pytest.approx(5.0)) and apoio.solicitante > 1.0
    assert 0 < _de(v1, vc.OBRA_NO_APOIO).solicitante < _de(v1, vm.OBRA).solicitante
    area = e.conjuntos_metalicos[-1]
    area.parametros["viga_mista"] = False
    sem = next(q for q in _resultado(p, e).perfis if q.nome == "V1")
    assert _de(sem, "Flexão no plano da alma (Mx)").solicitante == pytest.approx(apoio.solicitante, rel=1e-3)
    assert _de(sem, "Flexão no plano da alma (Mx)").resistente <= apoio.resistente


def test_viga_em_balanco_continua_so_com_o_perfil():
    from estructo.aco import verificacao_edificio as ve
    from estructo.analitico import cargas, portico
    from estructo.analitico import combinacoes as cm
    p, e = _em_areas((-0.2, 12.2, {}))
    s = cargas.carregar_portico(p, e, portico.gerar(p, e))
    v = ve.Verificador(p, e, (s, cm.resolver_casos(s)))
    k = next(k for k, q in enumerate(v.pecas) if q.rotulo == "V1")
    assert v._presas(k) == (True, True) and v._mista(k, *v._com(k, "")[:2])[0] is not None        # noqa: SLF001
    v.pecas[k].livre = "j"
    assert "balanço" in v._mista(k, *v._com(k, "")[:2])[1]                                        # noqa: SLF001
