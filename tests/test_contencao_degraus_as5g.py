"""AS.5g: os degraus como contenção lateral das longarinas (NBR 8800:2024, 4.12; D-3721 e D-3722). Oráculos: contas à mão, um pórtico plano e uma
viga com molas resolvidos à parte por autovalores e o degrau em elementos de casca."""
from __future__ import annotations

import copy
import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.linalg import eig, eigh

from estructo.aco import contencao_degraus as cg
from estructo.aco import escadas as ed
from estructo.aco import ligacoes as lg
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_escada_metalica_as5 import _com_viga, _escada

# U 10" × 22,77: 254 × 66, tw 6,1, tf 11,1; Ix 2800 cm⁴, Iy 95,1 cm⁴, A 29 cm²
U10 = SimpleNamespace(forma="U", h=0.254, b=0.066, tw=0.0061, tf=0.0111, area=29.0e-4, ix=2800e-8, iy=95.1e-8, j=7.58e-8, cw=0.0, xg=0.0159, x0=-0.0361)
CHAPA = cg.Degrau(1.0, 280.0, 4.75, 50.0, 4.75, 1.0e-7, 6.35, 190.0, 12.7)
A36 = aco("ASTM A36")


def _por_nome(casos):
    return {c.titulo: c for c in casos}


def _par(**k):
    return cg.Par(**({"secao": U10, "fy": 250.0, "comprimento": 6.0, "entre": 1.07, "passo": 0.33, "degraus": 15, "m": 20.0, "soma": 40.0, "n": 10.0, "esmaga": 659.0,
                      "flexao": 0.35, "basta": 3.0} | k))


# ------------------------------------------------------------------------------------------------ contas à mão
def test_torcao_a_mao():
    """Mbr = 0,024·20·6/(15·3) = 0,064 kN·m; a reação de 4 kN a 36,1 − 15,9 = 20,2 mm soma 0,0808.
    ST = 2,4·1,35·6·20²/(15·200·10⁶·95,1·10⁻⁸) = 7776/2853 = 2,7255; Ssec = 3,3·200·1,5·6,1³/12 = 18726 kN·mm; pede 2,7255/(1 − 2,7255/18,726) = 3,1898."""
    c = _por_nome(cg.conferir(_par(), CHAPA, 4.0, A36))
    r = c["Rigidez à torção"]
    assert r.sd == pytest.approx(3.1898, rel=1e-3)
    # lateral: faixa 2 · min(1,75 · 22,625; 45) = 79,19 mm; I = 2 · 79,19 · 6,35³/12 = 3379 mm⁴; 22,625/(200 · 3379) = 3,348e-5 rad por kN·mm
    # piso: 35/(200 · 280 · 4,75³/12) = 6,998e-5; soma 1,0346e-4 → 9,666 kN·m/rad; degrau 2 · 2e8 · 1e-7/1 = 40; em série 7,785
    assert cg.rigidez_da_ligacao(CHAPA) == pytest.approx(9.666, rel=1e-3)
    assert r.rd == pytest.approx(7.785, rel=1e-3)
    p = {x.simbolo: x.valor for x in c["Flexão do piso na ligação"].passos}
    assert p["Mbr"] == pytest.approx(0.064) and p["da reação fora do centro"] == pytest.approx(0.0808)
    # 280 · 4,75²/4 · 250/1,1 = 358,9 kN·mm
    assert c["Flexão do piso na ligação"].rd == pytest.approx(0.3589, rel=1e-3)


def test_ligacao_parafusada_a_mao():
    """M = 0,2 kN·m e 0,019 de lado: em cada parafuso 200/22,625/2 + 19/190 = 4,520 kN; na lateral 4,520 · 22,625 = 102,3 kN·mm contra
    79,19 · 6,35²/4 · 250/1,1 = 181,4; na alma 2π · 6,1²/4 · 250/1,1 = 13,28 kN; na solda 200000/(280 · 4,75) + 3 · 19000/280² = 151,1 N/mm.
    Com a reação de 4 kN: na solda mais 4 · 4000/280 = 57,1 em esquadro, 161,5; no parafuso 4 · (0,5 + 140/190) = 4,947 kN de corte."""
    c = _por_nome(cg.da_ligacao(CHAPA, 0.2, 0.019, A36, 6.1, 250.0))
    com = _por_nome(cg.da_ligacao(CHAPA, 0.2, 0.019, A36, 6.1, 250.0, 4.0))
    assert com["Parafuso do degrau"].sd == pytest.approx(lg.combinados(4.520, 4.947, 12.7, lg.classe("ASTM A325")).sd, rel=2e-3)
    assert com["Solda do degrau"].sd == pytest.approx(161.5, rel=1e-3)
    assert (c["Flexão da chapa lateral"].sd, c["Flexão da chapa lateral"].rd) == (pytest.approx(0.1023, rel=1e-3), pytest.approx(0.1814, rel=1e-3))
    assert c["Flexão da alma da longarina"].rd == pytest.approx(13.28, rel=1e-3)
    assert c["Solda do degrau"].sd == pytest.approx(151.1, rel=1e-3)


def test_ligacao_da_grade_a_mao():
    """Grade 25 × 5 / 30 × 100 de 280 mm: 9 portantes, e só elas chegam à lateral ou à alma. Solda: 3 · 200000/(9 · 25²) = 106,7 N/mm.
    Na alma, o degrau soldado: 200 contra 280 · 6,1²/4 · 250/1,1 = 592 kN·mm."""
    g = replace(CHAPA, piso=25.0, frente=70.0, grade="25 × 5 / 30 × 100")
    assert _por_nome(cg.da_ligacao(g, 0.2, 0.0, A36, 6.1, 250.0))["Solda do degrau"].sd == pytest.approx(106.7, rel=1e-3)
    s = _por_nome(cg.da_ligacao(replace(g, lateral=0.0, entre=0.0, parafuso=0.0), 0.2, 0.0, A36, 6.1, 250.0))
    assert s["Solda do degrau"].sd == pytest.approx(106.7, rel=1e-3)
    assert (s["Flexão da alma da longarina"].sd, s["Flexão da alma da longarina"].rd) == (pytest.approx(0.2), pytest.approx(0.592, rel=1e-3))
    # 9 · 5 · 25³/12 = 58 594 mm⁴
    assert cg.inercia_da_grade(280.0, g.grade) == pytest.approx(5.8594e-8, rel=1e-4)


def test_rigidez_de_lado_a_mao():
    """Grade: 100²/(12 · 200 · 9 · 25 · 5³/12) + 100 · 30/(12 · 200 · 8 · 6⁴/12) = 1,7778e-3 + 1,4468e-3 → 310,1 kN; · 1,0/2 = 155,1 kN·m/rad.
    Alma: D = 200 · 6,1³/10,92 = 4157; 0,01695 · 242,9²/4157 = 0,2406 mm/kN; lateral: 22,5³/(3 · 200 · 78,75 · 6,35³/12) = 0,0113;
    190²/(2 · 0,2519) = 71 656 kN·mm; em série 49,01. Chapa: 6 · 2·10⁸ · 4,75 · 280³/12 → 10 427; o piso soma
    22,625² · 35/(200 · 79,19 · 4,75³/12) = 0,1267 e a lateral 0,0114: 190²/(2 · 0,3787) = 47 663; em série 47,45."""
    g = replace(CHAPA, piso=25.0, frente=70.0, grade="25 × 5 / 30 × 100")
    assert cg.rigidez_de_lado(g, 242.9, 6.1) == pytest.approx(49.01, rel=2e-3)
    assert cg.rigidez_de_lado(CHAPA, 242.9, 6.1) == pytest.approx(47.45, rel=2e-3)


@pytest.mark.parametrize("vao", [1.0, 1.5, 2.0])
def test_grade_so_com_as_portantes_fica_abaixo_da_grelha(vao):
    """Grelha com as portantes, as duas frentes e as barras de ligação de 6 mm a cada 100 mm, à flexão: o giro contrário entra só nas pontas das
    portantes, com as frentes soltas da ligação."""
    n, e, div = 9, 2e8, round(vao / 0.05)
    inercias = [4.75e-3 * 0.07 ** 3 / 12, *[5e-3 * 0.025 ** 3 / 12] * n, 4.75e-3 * 0.07 ** 3 / 12]
    m = 2 * (div + 1)
    K = np.zeros((m * (n + 2),) * 2)
    for j, i in enumerate(inercias):
        K[m * j:m * (j + 1), m * j:m * (j + 1)] += _viga(e * i, div, vao)[0]
    ligacao = _viga(e * 0.006 ** 4 / 12, n + 1, 0.280)[0]
    w, g = np.arange(0, 2 * n + 4, 2), np.arange(1, 2 * n + 4, 2)                    # os giros dela saem por condensação
    so_w = ligacao[np.ix_(w, w)] - ligacao[np.ix_(w, g)] @ np.linalg.solve(ligacao[np.ix_(g, g)], ligacao[np.ix_(g, w)])
    for no in range(1, div, 2):
        ks = [m * j + 2 * no for j in range(n + 2)]
        K[np.ix_(ks, ks)] += so_w
    presos = [m * j + 2 * no for j in range(n + 2) for no in (0, div)]
    giros = [m * j + 2 * no + 1 for j in range(1, n + 1) for no in (0, div)]
    u = np.zeros(len(K))
    u[giros] = [1.0, -1.0] * n
    livres = np.setdiff1d(np.arange(len(K)), presos + giros)
    u[livres] = np.linalg.solve(K[np.ix_(livres, livres)], -K[np.ix_(livres, giros)] @ u[giros])
    achado = float((K @ u)[giros[::2]].sum())
    conta = 2 * e * cg.inercia_da_grade(280.0, "25 × 5 / 30 × 100") / vao
    assert conta <= achado * 1.0001 and achado < 4 * conta


def test_o_par_a_mao():
    """Mcr = π/6 · √(2·10⁸ · 190,2·10⁻⁸ · (77·10⁶ · 15,16·10⁻⁸ + π² · 2·10⁸ · 5600·10⁻⁸ · 0,535²/36)) = 0,5236 · √(380,4 · (11,67 + 878,9)) = 304,8 kN·m."""
    assert cg.momento_critico_do_par(U10, 6.0, 1.07) == pytest.approx(304.8, rel=1e-3)
    c = _por_nome(cg.conferir(_par(), CHAPA, 4.0, A36))
    assert c["Tombamento das duas longarinas"].rd == pytest.approx(0.7 * 304.8, rel=1e-3)
    # a 5.5.1.2 com o χ de λ0² = 58 cm² · 250 MPa/Ncr
    ncr = cg.flambagem_do_par(U10, 6.0, 1.07, 0.33, cg.rigidez_de_lado(CHAPA, 242.9, 6.1))
    chi = 0.658 ** (1450.0 / ncr) if 1450.0 / ncr <= 2.25 else 0.877 * ncr / 1450.0
    assert c["Flambagem das duas de lado"].sd == pytest.approx(10.0 / (chi * 659.0) / 2 + 0.35)


# ------------------------------------------------------------------------------------------------ autovalores à parte
def _viga(ei, n, comp):
    """Rigidez e rigidez geométrica (N = 1) da linha de vigas de Hermite, 2 GL por nó."""
    h = comp / n
    k = ei / h ** 3 * np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h], [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
    g = 1 / (30 * h) * np.array([[36, 3 * h, -36, 3 * h], [3 * h, 4 * h * h, -3 * h, -h * h], [-36, -3 * h, 36, -3 * h], [3 * h, -h * h, -3 * h, 4 * h * h]])
    m = h / 420 * np.array([[156, 22 * h, 54, -13 * h], [22 * h, 4 * h * h, 13 * h, -3 * h * h], [54, 13 * h, 156, -22 * h], [-13 * h, -3 * h * h, -22 * h, 4 * h * h]])
    saida = [np.zeros((2 * n + 2,) * 2) for _ in range(3)]
    for i in range(n):
        for S, x in zip(saida, (k, g, m)):
            S[2 * i:2 * i + 4, 2 * i:2 * i + 4] += x
    return saida


@pytest.mark.parametrize("comprimento, passo, k", [(6.0, 0.33333333, 80.0), (4.0, 0.33333333, 80.0), (9.0, 0.3, 40.0)])
def test_flambagem_do_par_contra_a_escada_de_vierendeel(comprimento, passo, k):
    """As duas longarinas com os degraus em molas de giro: v e o encurtamento u antissimétrico de cada uma. O degrau, rígido no eixo, impõe à longarina
    M = k·(v' − 2u/S) e a força axial correspondente. A fórmula não pode passar do autovalor nem ficar muito abaixo."""
    n, S, ea = round(comprimento / passo), 1.07, 2e8 * U10.area
    K, G, _m = (2 * x for x in _viga(2e8 * U10.iy, n, comprimento))
    N = 2 * (n + 1)
    T = np.zeros((N + n + 1,) * 2)
    T[:N, :N] = K
    for i in range(n):                                       # as duas em sentidos contrários
        T[np.ix_([N + i, N + i + 1], [N + i, N + i + 1])] += 2 * ea / passo * np.array([[1, -1], [-1, 1]])
    for i in range(n + 1):                                   # nas pontas, meio degrau
        c = np.zeros(N + n + 1)
        c[2 * i + 1], c[N + i] = 1.0, 2 / S
        T += 2 * k * (0.5 if i in (0, n) else 1.0) * np.outer(c, c)
    Gt = np.zeros_like(T)
    Gt[:N, :N] = G / 2                                       # N é a soma das duas
    livres = np.setdiff1d(np.arange(N + n + 1), [0, N - 2])
    w = eig(Gt[np.ix_(livres, livres)], T[np.ix_(livres, livres)], right=False).real
    achado = 1 / w.max()
    formula = cg.flambagem_do_par(U10, comprimento, S, passo, k)
    assert 0.80 * achado <= formula <= 1.02 * achado


@pytest.mark.parametrize("m", [15.0, 25.0, 40.0])
def test_a_rigidez_pedida_leva_o_momento_critico_acima_do_solicitante(m):
    """Uma longarina com momento constante e molas de torção com a rigidez que a norma pede, sem a parcela da alma: v e φ por autovalores. O
    momento crítico tem de passar do solicitante; o passo é de 0,40 m e o vão, de 6 m, em que sem os degraus o crítico é de uns 15 kN·m."""
    n, comp = 45, 6.0
    e = 2e8
    K, G, _m = _viga(e * U10.iy, n, comp)
    kt = _viga(1.0, n, comp)[1] * 77e6 * U10.j                                     # GJ·∫φ'²
    st = 2.4 * 1.35 * comp * m ** 2 / (14 * e * U10.iy)
    for i in range(3, n, 3):
        kt[2 * i, 2 * i] += st
    acopla = G                                                                    # M·∫v'·φ'
    livres = np.setdiff1d(np.arange(2 * n + 2), [0, 2 * n])

    def critico(torcao):
        z = np.zeros((len(livres),) * 2)
        A = np.block([[K[np.ix_(livres, livres)], z], [z, torcao[np.ix_(livres, livres)]]])
        B = np.block([[z, acopla[np.ix_(livres, livres)]], [acopla[np.ix_(livres, livres)].T, z]])
        return 1 / eigh(B, A, eigvals_only=True).max()
    solta = critico(_viga(1.0, n, comp)[1] * 77e6 * U10.j)
    assert solta == pytest.approx(math.pi / comp * math.sqrt(e * U10.iy * 77e6 * U10.j), rel=1e-3)            # 17,4 kN·m
    assert critico(kt) >= m


# ------------------------------------------------------------------------------------------------ cascas
@pytest.mark.parametrize("lateral, embaixo", [(6.35, True), (6.35, False), (0.0, False)])
def test_ligacao_em_cascas_e_mais_rigida_que_a_conta(lateral, embaixo):
    from tools.bench.cascas_do_degrau import rigidez
    d = replace(CHAPA, lateral=lateral)
    achado = rigidez(280.0, 50.0, 4.75, lateral, vao=200.0, passo=10.0, puxa_embaixo=embaixo)
    assert cg.rigidez_da_ligacao(d) < achado < 4 * cg.rigidez_da_ligacao(d)


# ------------------------------------------------------------------------------------------------ no edifício
def _travamento(p, e):
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    return next((x for x in r.perfis if x.tipo == ed.TRAVAMENTO), None), r.avisos


@pytest.mark.parametrize("v", [{}, {"degrau": cj.DE_GRADE}, {"prender": cj.SOLDADO}, {"prender": cj.SOLDADO, "degrau": cj.DE_GRADE}])
def test_no_processamento(v):
    p, e = _com_viga()
    c = _escada(e, longarina='U 12" × 30,80', **v)
    x, avisos = _travamento(p, e)
    nomes = {y.nome for y in x.verificacoes}
    assert x.nome == f"{c.nome}-travamento" and {"Rigidez à torção", "Tombamento das duas longarinas", "Solda do degrau", "Flexão da alma da longarina"} <= nomes
    assert ("Flexão da chapa lateral" in nomes) == ("prender" not in v)
    assert not [a for a in avisos if "contenção lateral" in a]
    # Msd é o maior momento das longarinas no pórtico
    r = next(y for y in x.verificacoes if y.nome == "Rigidez à torção")
    V = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    maior = max(np.abs(V._esforcos(k)[..., 4]).max() for ch, i in c.barras.items() if ch[0] == "L" for k in V.da_peca(i))
    assert next(q.valor for q in r.passos if q.simbolo == "Msd") == pytest.approx(maior)


def test_a_solda_na_longarina_so_pega_a_grade():
    """A premissa da conta do degrau de grade soldado: as frentes ficam fora da solda da longarina."""
    _p, e = _com_viga()
    c = _escada(e, prender=cj.SOLDADO, degrau=cj.DE_GRADE)
    chave = {i: k for k, i in c.criadas.items()}
    solda = next(x for x in e.soldas_metalicas if x.id == c.criadas["SDE1"])
    assert solda.secundarias and all(chave[i][:2] == "DG" and chave[i][2:].isdigit() for i in solda.secundarias)


@pytest.mark.parametrize("prender, some", [(cj.PARAFUSADO, "DG3E"), (cj.PARAFUSADO, "DG3F"), (cj.PARAFUSADO, "PD4"), (cj.PARAFUSADO, "SDG3"), (cj.SOLDADO, "SDE1")])
def test_peca_do_degrau_que_falta_avisa(prender, some):
    p, e = _com_viga()
    c = _escada(e, prender=prender)
    for lista in ("chapas_metalicas", "parafusos_metalicos", "soldas_metalicas"):
        setattr(e, lista, [x for x in getattr(e, lista) if x.id != c.criadas[some]])
    x, avisos = _travamento(p, e)
    assert x is None and [a for a in avisos if "contenção lateral" in a and c.nome in a]


def test_degrau_fora_da_solda_da_longarina_avisa():
    p, e = _com_viga()
    c = _escada(e, prender=cj.SOLDADO)
    solda = next(x for x in e.soldas_metalicas if c.criadas["DG3"] in x.secundarias)
    solda.secundarias = type(solda.secundarias)(i for i in solda.secundarias if i != c.criadas["DG3"])
    x, avisos = _travamento(p, e)
    assert x is None and [a for a in avisos if "contenção lateral" in a and c.nome in a]


def test_sem_travar_nao_ha_o_que_conferir_e_degrau_que_falta_avisa():
    p, e = _com_viga()
    c = _escada(e)
    m = copy.deepcopy(c)
    m.parametros["travam"] = False
    cm.aplicar(e, cj.lancar(e, m))
    assert _travamento(p, e)[0] is None
    p, e = _com_viga()
    c = _escada(e)
    e.chapas_metalicas = [x for x in e.chapas_metalicas if x.id != c.criadas["DG5"]]
    x, avisos = _travamento(p, e)
    assert x is None and [a for a in avisos if "contenção lateral" in a and c.nome in a]


def test_lqb_e_a_maior_fracao_do_comprimento_que_resiste():
    p, e = _com_viga()
    c = _escada(e, longarina='U 12" × 30,80')
    V = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    ks = [k for ch, i in c.barras.items() if ch[0] == "L" for k in V.da_peca(i)]
    comp = 10.0
    lq = V.destravada_ate(ks, comp, 0.3)
    n = round(comp / lq)
    assert lq == pytest.approx(comp / n) and n >= 1
    maior = max(np.abs(V._esforcos(k)[..., 4]).max() for k in ks)
    from estructo.aco import barras as ba
    from estructo.aco.secoes import secao
    s, do_aco = secao(V.pecas[ks[0]].perfil), V.sem_flambar(ks[0])[0]
    assert ba.flexao_x(s, do_aco, lq).rd >= maior
    assert n == 1 or ba.flexao_x(s, do_aco, comp / (n - 1)).rd < 1.15 * maior


def test_momento_pequeno_no_relatorio_mostra_o_valor():
    """0,03 kN·m = 0,03/9,80665 = 0,0031 tf·m."""
    from estructo.aco.relatorio import _valor
    assert _valor(0.03, "kN·m") == "0,0031 tf·m" and _valor(0.0, "kN·m") == "0,00 tf·m" and _valor(9.80665, "kN·m") == "1,00 tf·m"
