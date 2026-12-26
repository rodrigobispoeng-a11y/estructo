"""AS.9l3: viga mista contínua ou de ponta rígida, com a laje só no momento positivo (D-4126 a D-4128). Contas à mão no próprio teste; o limite do
momento do vão contra pórticos resolvidos inteiros por elementos de barra, aqui no teste."""
import math

import numpy as np
import pytest

from estructo.aco import barras as ba
from estructo.aco import viga_mista as vm
from estructo.aco import viga_mista_continua as vc
from tests.test_viga_mista_as9g import GR350, PINOS, PS, X, _de, _em_areas, _laje, _resultado

N = 20                                                        # elementos por vão


def _portico(vaos, cargas, inercia, fissurada, pilar, engastado, forca=0.0):
    """(momentos, descidas) por vão de um pórtico de um andar de 0,6 de altura, com EI = `inercia` nas vigas, 1 nos 15 % junto dos apoios se
    `fissurada`, `pilar` nos pilares, e a força horizontal no topo. O último grau de liberdade é o deslocamento lateral."""
    nos, H = N * len(vaos) + 1, 0.6
    K, F, partes = np.zeros((2 * nos + 1, 2 * nos + 1)), np.zeros(2 * nos + 1), []
    for v, (L, q) in enumerate(zip(vaos, cargas)):
        h = L / N
        for i in range(N):
            ei = 1.0 if fissurada and not 0.15 < (i + 0.5) / N < 0.85 else inercia
            k = ei / h ** 3 * np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                                        [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
            f, d = q * h / 2 * np.array([1, h / 6, 1, -h / 6]), 2 * (v * N + i) + np.arange(4)
            K[np.ix_(d, d)] += k
            F[d] += f
            partes.append((d, k, f))
    for j in range(len(vaos) + 1):
        giro = [2 * j * N + 1, 2 * nos]
        K[2 * j * N, 2 * j * N] += 1e9
        K[np.ix_(giro, giro)] += pilar / H ** 3 * np.array([[4 * H * H, 6 * H], [6 * H, 12]] if engastado else [[3 * H * H, 3 * H], [3 * H, 3]])
    F[-1] = forca
    u, saida = np.linalg.solve(K, F), []
    for v in range(len(vaos)):
        forcas = [k @ u[d] - f for d, k, f in partes[v * N:(v + 1) * N]]
        saida.append((np.array([f[1] for f in forcas] + [-forcas[-1][3]]), u[2 * v * N:2 * (v + 1) * N + 1:2]))
    return saida


def test_o_portico_do_teste_contra_as_formulas():
    (m, w), = _portico([2.0], [3.0], 1.0, False, 1e-9, False)
    assert m[N // 2] == pytest.approx(3 * 4 / 8, rel=1e-5) and w[N // 2] == pytest.approx(5 * 3 * 16 / 384, rel=1e-3)
    (m, _w), = _portico([2.0], [3.0], 1.0, False, 1e7, True)
    assert m[0] == pytest.approx(-3 * 4 / 12, rel=1e-3)
    (m, _w), = _portico([2.0], [0.0], 1.0, False, 1.0, False, 5.0)                 # rotulado na base: a força vezes a altura, metade em cada nó
    assert abs(m[0]) == pytest.approx(5 * 0.6 / 2, rel=1e-6) and m[-1] == pytest.approx(-m[0])


def test_o_limite_do_vao_contra_porticos_inteiros():
    """700 pórticos de 1 a 3 vãos desiguais, cargas alternadas, pilares moles e rígidos e força horizontal nos dois sentidos, com a laje fissurada ou não
    junto dos apoios. Onde nenhuma ponta muda de sinal, o momento do vão não passa do limite, o do apoio não passa do pórtico só com o perfil se um vão
    não tem mais que 1,5 vez o vizinho (4.11.7 a), e senão passa até 0,02 de qL²/8; a flecha passa no máximo 5 % da biapoiada do perfil (D-4127)."""
    rng, do_vao, do_apoio, da_flecha = np.random.default_rng(7), [], [], []
    for _ in range(700):
        n = int(rng.integers(1, 4))
        vaos, cargas, razao = rng.uniform(0.7, 1.3, n), np.where(rng.random(n) < 0.3, 0.4, 1.0), rng.uniform(1.3, 5.0)
        pilar, engastado, forca = rng.choice([0.2, 1.0, 3.0, 10.0]), rng.random() < 0.5, rng.choice([0.0, 0.05, 0.1, 0.3])
        so_perfil = [_portico(vaos, cargas, 1.0, False, pilar, engastado, lado * forca) for lado in (1, -1)]
        com = {fissurada: [_portico(vaos, cargas, razao, fissurada, pilar, engastado, lado * forca) for lado in (1, -1)] for fissurada in (True, False)}
        for v, L in enumerate(vaos):
            x, meus = np.linspace(0.0, L, N + 1), [q[v] for q in so_perfil]
            if max(m[k] for m, _w in meus for k in (0, -1)) > 0.02 * max(m.max() for m, _w in meus):
                continue
            exatos = [q[v] for deles in com.values() for q in deles]
            do_vao.append((max(vc.aliviado(x, m, L, 0.0).max() for m, _w in meus) - max(m.max() for m, _w in exatos)) / (L * L / 8))
            negativo = max(-min(m[0], m[-1]) for q in com[True] for m in (q[v][0],))
            if negativo > 0.1 * L * L / 8:
                meu = max(-min(m[0], m[-1]) for m, _w in meus)
                do_apoio.append((meu / negativo, (meu - negativo) / (L * L / 8), all(max(a, b) <= 1.5 * min(a, b) for a, b in zip(vaos, vaos[1:]))))
            limite = max(np.minimum(w, vc.descida(x, vc.aliviado(x, m, L, 0.0), L, razao) * vc.E * 1000).max() for m, w in meus)
            da_flecha.append((limite - max(w.max() for _m, w in exatos)) / (5 * L ** 4 / 384))
    assert len(do_vao) > 700
    assert min(do_vao) > 0.0 and min(da_flecha) > -0.05
    assert min(razao for razao, _falta, parecidos in do_apoio if parecidos) > 1.0 and min(falta for _razao, falta, _p in do_apoio) > -0.02


def test_alivio_e_descida_a_mao():
    x = np.linspace(0.0, 8.0, 33)
    m0 = 10 * x * (8 - x) / 2
    assert vc.aliviado(x, m0 - 10 * 64 / 12, 8.0, 0.0) == pytest.approx(m0)
    assert vc.aliviado(x, m0 - 40.0 * x / 8, 8.0, 0.25) == pytest.approx(m0 - 10.0 * x / 8)
    assert vc.aliviado(x, m0 + 20.0, 8.0, 0.0) == pytest.approx(m0 + 20.0)                     # o que traciona embaixo na ponta fica
    assert vc.descida(x, m0, 8.0, PS.ix)[16] == pytest.approx(5 * 10 * 8 ** 4 / (384 * vc.E * 1000 * PS.ix), rel=1e-3)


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
    # a carga para cima: 2,0 com as pontas sem momento ou tracionando embaixo (alínea b), 1,0 no resto (alínea c)
    assert [vc.cb_sob_a_laje(x, np.array(m), 0.0, 1.0) for m in ([0.0, -3.0, 0.0], [2.0, -1.0, 2.0], [-12.0, -10.0, -1.0], [-1.0, -3.0, -1.0])] == [2.0, 2.0, 1.0, 1.0]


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
    razoes, etas = {}, {}
    for fica in (0.0, 0.25, 0.5, 0.75, 1.0):
        meio = qd * 8 - fica * qd * 64 / 12
        livre = math.sqrt(2 * meio / qd)                                            # do meio ao momento nulo
        for x in X:
            sd = meio - qd * (x - 4) ** 2 / 2
            quantos = min(sum(4 - livre < p < x for p in PINOS), sum(x < p < 4 + livre for p in PINOS))
            if sd > 0:
                razoes[fica, x] = sd / (vm.plastica(PS, GR350, _laje(), quantos * 0.8 * 70.97).mrd if quantos else 185.02)
        etas[fica] = meio, sum(4 - livre < p < 4 for p in PINOS) * 0.8 * 70.97 / 1438.47
    assert _de(r, vm.MOMENTO).aproveitamento == pytest.approx(max(razoes.values()), rel=3e-3)
    # só o vão que passa da resistência do perfil sozinho (185) depende do mínimo de pinos: fica = 0 (206) e não os outros (172 ou menos)
    assert [m > 185.02 for m, _eta in etas.values()] == [True, False, False, False, False]
    g = _de(r, vm.INTERACAO)
    assert g.resistente == pytest.approx(etas[0.0][1], rel=2e-3)
    # no apoio, em serviço, só o perfil
    assert _de(r, vc.TENSAO_NO_APOIO).solicitante == pytest.approx(18 * 64 / 12 / (PS.ix / 0.175) / 1000, rel=1e-3)
    # na concretagem: 1,30·(8 + 3)·8²/12 no apoio, com Cb = 12,5/(2,5 + 3·0,125 + 4·0,5 + 3·0,125) = 2,381
    obra = _de(r, vc.OBRA_NO_APOIO)
    assert obra.solicitante == pytest.approx(1.30 * 11 * 64 / 12, rel=1e-3)
    assert obra.resistente == pytest.approx(ba.flexao_x(PS, GR350, 8.0, 12.5 / 5.25).rd, rel=1e-3)
    assert len(r.notas) == 2 and "5,2 cm²/m" in r.notas[0]


def test_flecha_da_engastada_nao_passa_da_do_perfil_nem_da_mista_apoiada():
    """O concreto fica no perfil engastado, 8·L⁴/384EI; a sobrecarga é a menor entre o perfil engastado e a mista apoiada. Aqui governa o perfil."""
    k = 8 ** 4 / (384 * 200e6)
    r = _engastada()
    assert _de(r, vm.FLECHA).solicitante == pytest.approx(1000 * k * 18 / PS.ix, rel=2e-3)
    # uma ponta quase solta: governa a mista
    x, solta = X, X * (8 - X) / 2
    w = X * (512 - 16 * X ** 2 + X ** 3) / (24 * 200e6 * PS.ix)
    q = vc.verificar(PS, GR350, _laje(), 8.0, PINOS, [vm.Obra(0.0, 8.0, 0.0, 8.0, 3.0)], x, ["C1"], np.array([25 * (solta - 0.1 * x)]), ["R1"],
                     [vm.Rara(solta * 8.0, solta * 10.0, w * 8.0, w * 10.0)], 0.4, 350.0, (False, True), [(0.0, 8.0)])
    eta = 14 * 0.8 * 70.97 / 1438.47
    lon, cur = (vm.inercia_efetiva(PS, vm.homogeneizada(PS, _laje(), longa).inercia, eta) for longa in (True, False))
    assert _de(q, vm.FLECHA).solicitante == pytest.approx(1000 * 5 * k * (8 / PS.ix + 10 * (0.4 / lon + 0.6 / cur)), rel=5e-3)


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


def test_ponta_que_muda_de_sinal_volta_ao_perfil():
    """A viga do pórtico que segura o vento fica mais rígida com a laje e puxa mais momento dele: a conta do pórtico não serve (D-4127)."""
    from estructo.aco import verificacao_edificio as ve
    from estructo.analitico import cargas, portico
    from estructo.analitico import combinacoes as cm
    p, e = _em_areas((-0.2, 12.2, {}))
    s = cargas.carregar_portico(p, e, portico.gerar(p, e))
    v = ve.Verificador(p, e, (s, cm.resolver_casos(s)))
    k = next(k for k, q in enumerate(v.pecas) if q.rotulo == "V1")
    esf = v._esforcos(k)                                                                          # noqa: SLF001
    esf[0, 0, 4] = -0.5 * np.maximum(-esf[..., 4], 0.0).max()
    v._esforcos = lambda _k: esf                                                                  # noqa: SLF001
    assert "muda de sinal" in v._mista(k, *v._com(k, "")[:2])[1]                                  # noqa: SLF001


def test_continua_sobre_outra_viga_volta_ao_perfil():
    """Secundárias em dois lances de 5 m, rígidas sobre a principal de 12 m: com a laje, a principal cede e o momento do apoio pode inverter (D-4127)."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from tests.test_macros_metalicas_met20d import H, _galpao, _por
    p, e = _galpao(porticos=3)
    vigas = e.pavimentos[-1].vigas
    for y in (0.0, 5.0, 10.0):
        vigas.append(el.Viga(nome=f"P{y:g}", pontos=[(0.0, y), (12.0, y)], perfil="W 460 × 52,0"))
    vigas.append(el.Viga(nome="Sa", pontos=[(6.0, 0.0), (6.0, 5.0)], perfil="W 200 × 15,0", articulacoes=[{"s": 0.0, "lado": "inicio", "flexao": 0.0}]))
    vigas.append(el.Viga(nome="Sb", pontos=[(6.0, 5.0), (6.0, 10.0)], perfil="W 200 × 15,0", articulacoes=[{"s": 5.0, "lado": "fim", "flexao": 0.0}]))
    _por(e, cj.AREA, [(0.0, 0.0, H), (12.0, 0.0, H), (12.0, 10.0, H), (0.0, 10.0, H)], normal=(0.0, 0.0, 1.0),
         sentido=cj.HORIZONTAL_DA_VISTA, espessura="0,95 mm", viga_mista=True)
    perfis = {q.nome: q for q in _resultado(p, e).perfis}
    assert all("se apoia em outra viga" in perfis[nome].sem_laje for nome in ("Sa", "Sb"))
    assert not any("mista" in v.nome for v in perfis["Sa"].verificacoes)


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
