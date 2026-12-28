"""MET.9z: a alma da viga dobrada por suportes de terça que se repetem ao longo dela (D-4074). Cada suporte só conta com a alma até o meio do caminho ao
vizinho. Oráculos: contas à mão nas docstrings e o colapso, com a casca elastoplástica do `mef`, do pedaço de viga entre dois meios de vão."""
import math

import pytest

from estructo.aco import mesa_do_suporte as ms
from estructo.aco import suporte_terca as st
from estructo.aco import suportes_do_edificio as sd
from estructo.aco import terca_sobre_viga as tv
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.modelo import barras_metalicas as bm
from tests.test_mesa_do_suporte_met9o import _colapso
from tests.test_nos_e_barras_met20g import _b, _vazio
from tests.test_suporte_no_edificio_met9l import _nos
from tests.test_terca_continua_edificio_met9g import UE

L = pytest.mark.lento
VS300, VS450, CS200, W31 = "VS 300 × 46", "VS 450 × 80", "CS 200 × 61", "W 310 × 38,7"


def _face(nome):
    return ms.do_perfil(nome, 0.0, 345.0)


def test_a_alma_entre_as_vizinhas_a_mao():
    """VS 300 × 46 (alma 4,8 e mesa 180 × 12,5, 345 MPa), chapa de 150 com 16,3 mm no sentido da viga. A alma aguenta 345·4,8²/4 = 1.987,2 N·mm/mm.
    Sozinha: torção 2·0,6·345·12,5²/2·(150 − 4,167) = 4.716.797 N·mm e alma 1.987,2·(16,3 + 62,5) = 156.591; soma/1,1 = 4,43035 kN·m. Com as vizinhas a 1,5 m, a torção para em
    750 mm de alma de cada lado, e a alma toda do trecho é 1.987,2·(1500 + 16,3)/1,1 = 2,73923. Só de um lado: (2.358.398 + 1.490.400 + 1.987,2·(16,3 + 31,25))/1,1 = 3,58481: a do lado
    da vizinha conta uma vez."""
    a = _face(VS300)
    assert ms.no_plano(a, 0.150, 0.0163) == pytest.approx(4.43035, rel=1e-4)
    assert ms.no_plano(a, 0.150, 0.0163, vizinhas=(0.75, 0.75)) == pytest.approx(2.73923, rel=1e-4)
    assert ms.no_plano(a, 0.150, 0.0163, vizinhas=(0.75, math.inf)) == pytest.approx(3.58481, rel=1e-4)
    # a ponta livre mais perto que o meio do caminho continua valendo
    assert ms.no_plano(a, 0.150, 0.0163, atras=0.2, vizinhas=(0.75, math.inf)) == ms.no_plano(a, 0.150, 0.0163, atras=0.2)


def test_vizinhas_longe_nao_mudam_nada():
    """W 200 × 15,0: a torção de um lado, 275.011 N·mm, cabe em 275.011/1.594,8 = 172 mm de alma."""
    a = _face("W 200 × 15,0")
    assert ms.no_plano(a, 0.100, 0.0163, vizinhas=(0.75, 0.75)) == ms.no_plano(a, 0.100, 0.0163)


@pytest.mark.parametrize(("nome", "passo"), [(VS300, 1.0), pytest.param(VS300, 1.5, marks=L), pytest.param(VS450, 1.5, marks=L), (CS200, 1.0),
                                             pytest.param(CS200, 2.0, marks=L), pytest.param(W31, 1.0, marks=L)])
def test_a_conta_fica_abaixo_do_colapso(nome, passo):
    """Suportes iguais a cada `passo` metros, com o momento no mesmo sentido: o colapso fica logo acima da conta nova, e abaixo da conta de um suporte só nas
    vigas de alma fina."""
    a, h = _face(nome), secao(nome).h
    larg = min(a.largura, 0.200)
    um, varios = (1.1 * ms.no_plano(a, larg, 0.0, vizinhas=v) for v in (st.LONGE_DAS_VIZINHAS, (passo / 2, passo / 2)))
    fator = _colapso(a, h - a.espessura, larg, (), 0.0, 0.0, 0.0, malha=0.025, no_plano=varios, passo=passo)
    assert 1.0 < fator < 1.5
    if nome != W31 and passo < 2.0:                                  # a conta antiga passava do colapso
        assert fator * varios < um


@pytest.mark.parametrize("p", [0.5, pytest.param(-0.5, marks=L)])
def test_com_a_forca_da_terca_abaixo_do_colapso(p):
    a, h = _face(VS300), secao(VS300).h
    m, n = 1.1 * ms.no_plano(a, 0.180, 0.0, vizinhas=(0.5, 0.5)), 1.1 * ms.resistencias(a, 0.180, 0.0)[1]
    assert _colapso(a, h - a.espessura, 0.180, (), 0.0, 0.0, p * n, malha=0.025, no_plano=0.5 * m, passo=1.0) > 1.0


@pytest.mark.parametrize(("largura", "t", "passo"), [(0.2, 0.005, 0.6), pytest.param(0.2, 0.005, 1.2, marks=L), pytest.param(0.1, 0.003, 0.6, marks=L)])
def test_o_tubo_nao_precisa(largura, t, passo):
    """Tubo de 200 mm de altura: a conta de um suporte só já fica abaixo do colapso com eles repetidos."""
    a = ms.Apoio(largura, t, t, (-(largura - t) / 2, (largura - t) / 2), 250.0, 0.2 - t)
    assert _colapso(a, 0.2 - t, round(largura - t, 5), (), 0.0, 0.0, 0.0, no_plano=1.1 * ms.no_plano(a, largura - t, 0.0), passo=passo) > 1.0


def test_na_verificacao_do_suporte():
    """2 kN ao longo da terça, a 10 + 100 mm da solda, com um parafuso só: 0,22 kN·m sobre a mesa, e a memória diz o trecho de alma."""
    ponta = st.Ponta((secao("Ue 200 × 75 × 25 × 2,65"),), 0.0127, "ASTM A307", 1, 0.04)
    s = st.Suporte(aco("ASTM A36"), 0.0063, 0.150, 0.18)

    def face(**k):
        return st.verificar(s, (ponta,), [[0.0]], [[0.0]], [[2.0]], ["C1"], faces=(_face(VS300),), **k)[st.FACE]
    so, varios = face(), face(vizinhas=(0.75, 0.75))
    assert so.aproveitamento == pytest.approx(0.22 / 4.43035, rel=1e-4) and varios.aproveitamento == pytest.approx(0.22 / 2.73923, rel=1e-4)
    assert varios.passos[-1].valor == pytest.approx(0.75) and len(so.passos) == len(varios.passos) - 1


def test_terca_de_perfil_i_perto_das_vizinhas():
    """VS 600 × 152 (alma 8), terça de 100 mm: a 45°, 100 + 2·600 = 1.300 mm de alma, 345·8²/4 = 5.520 N·mm/mm. Com as vizinhas a 1 m, só 1.000 mm. A mesa torcida
    e a alma embaixo da terça passam disso."""
    s, gr50 = secao("VS 600 × 152"), aco("ASTM A572 Gr. 50")
    longe, perto = (tv.alma_da_viga_ao_dobrar(s, gr50, 100.0, math.inf, v) for v in (st.LONGE_DAS_VIZINHAS, (500.0, 500.0)))
    assert longe == pytest.approx(5.52 * 1300 / 1.1, rel=1e-3) and perto == pytest.approx(5.52 * 1000 / 1.1, rel=1e-3)
    # W 250 × 17,9 (alma 4,8 e mesa 101 × 5,3) com o meio do caminho a 100 mm do eixo da terça, só de um lado: 50 mm de alma ali e a torção inteira do outro
    fina = secao("W 250 × 17,9")
    torce, alma = 345 / math.sqrt(3) * 101 * 5.3 ** 2 / 2 / 1.1, 345 * 4.8 ** 2 / 4 / 1.1
    assert tv.alma_da_viga_ao_dobrar(fina, gr50, 100.0, math.inf, (100.0, math.inf)) == pytest.approx((alma * (100 + 50) + torce) / 1e3, rel=1e-3)
    # a ponta da viga a 200 mm e a vizinha a 1 m do outro lado: 100 + 450, seja qual for a ordem; para a ponta a mesa não leva nada (D-4073)
    for v in ((500.0, math.inf), (math.inf, 500.0)):
        assert tv.alma_da_viga_ao_dobrar(s, gr50, 100.0, 200.0, v) == pytest.approx(5.52 * 550 / 1.1, rel=1e-3)


@pytest.mark.parametrize(("nome", "passo", "ponta"), [(VS450, 1.0, 1.0), pytest.param(VS300, 1.0, 1.0, marks=L), pytest.param("VS 600 × 152", 1.5, 1.05, marks=L)])
def test_a_primeira_terca_com_a_ponta_da_viga_do_outro_lado(nome, passo, ponta):
    """A vizinha de um lado e a ponta livre do outro, longe mas não o bastante para a torção da mesa. Contada como infinita, a alma dela passava do colapso."""
    a, h = _face(nome), secao(nome).h
    real, infinita = (1.1 * ms.no_plano(a, 0.200 if nome != VS300 else 0.180, 0.0, adiante=x, vizinhas=(passo / 2, math.inf)) for x in (ponta, math.inf))
    larg = min(a.largura, 0.200)
    fator = _colapso(a, h - a.espessura, larg, (), 0.0, 0.0, 0.0, malha=0.025, no_plano=real, passo=passo, ponta=ponta)
    assert 1.0 < fator < 1.5 and fator * real < infinita


@pytest.mark.parametrize(("tubo", "passo"), [(0.200, 0.8), pytest.param(0.100, 0.6, marks=L)])
def test_duas_chapas_do_tubo_e_as_vizinhas(tubo, passo):
    """Duas chapas a `tubo` metros uma da outra, repetidas a cada `passo`: a de fora só tem (passo − tubo)/2 de alma até o meio do caminho."""
    a = _face(VS300)
    m = 1.1 * ms.no_plano(a, 0.180, 0.0, adiante=tubo / 2, vizinhas=((passo - tubo) / 2, math.inf))
    assert 1.0 < _colapso(a, 0.2875, 0.180, (), 0.0, 0.0, 0.0, malha=0.025, no_plano=m, passo=passo, outra=tubo) < 1.5
    s = st.Suporte(aco("ASTM A36"), 0.0063, 0.150, 0.18)
    r = st._da_face(a, s, math.inf, math.inf, (passo / 2, passo / 2), tubo)
    assert r[3] == 1 and r[1] == pytest.approx(ms.no_plano(a, 0.150, 0.0163, adiante=tubo / 2, vizinhas=((passo - tubo - 0.0063) / 2, math.inf)))


# --- no edifício ------------------------------------------------------------------------------------------------------
def _galpao(xs, viga=VS300, vento=0.0):
    """Duas vigas de 6 m a 4 m de altura e terças biapoiadas em `xs`."""
    p, e = _vazio()
    for y in (0.0, 6.0):
        for x in (0.0, 6.0):
            _b(e, (x, y, 0.0), (x, y, 4.0), perfil="HP 250 × 62,0", funcao=bm.PILAR)
        _b(e, (0.0, y, 4.0), (6.0, y, 4.0), perfil=viga, funcao="Viga de cobertura")
    for k, x in enumerate(xs):
        _b(e, (x, 0.0, 4.0), (x, 6.0, 4.0), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True, carga_permanente=0.4).nome = f"T{k + 1}"
    return p, e


def test_o_meio_do_caminho_ate_a_vizinha():
    """Terças a 1, 2 e 4 m: a do meio tem 0,5 m para um lado e 1 m para o outro; as de fora, só um vizinho."""
    nos = _nos(*_galpao((1.0, 2.0, 4.0)))[1]
    meios = {"T1": [0.5, math.inf], "T2": [0.5, 1.0], "T3": [1.0, math.inf]}
    assert len(nos) == 6
    for n in nos:
        assert sorted(n.vizinhas) == [pytest.approx(x) for x in meios[n.tercas[0].nome]]
        assert sorted(n.ate_a_ponta) == [pytest.approx(x) for x in {"T1": [1.0, math.inf], "T2": [2.0, 4.0], "T3": [2.0, 4.0]}[n.tercas[0].nome]]
        # nos sentidos de `ate_a_ponta`: `n.eixos[1]` é a largura da terça, das costas da alma para o outro lado
        if n.tercas[0].nome == "T1":
            assert (n.vizinhas[1] < math.inf) == (n.eixos[1][0] > 0)


def test_no_edificio_a_mesa_usa_o_trecho():
    n = next(n for n in _nos(*_galpao((1.0, 2.0, 3.0)))[1] if n.tercas[0].nome == "T2")
    n.forcas[..., 2] = 3.0                                          # kN ao longo da terça
    n.pontas = tuple(sd.replace(q, reserva=None) for q in n.pontas)
    mrd = {q.simbolo: q.valor for q in sd._verificar(n, 0.0063, 0.010)[st.FACE].passos}["Mrd da mesa no plano"]
    assert mrd == pytest.approx(345 * 4.8 ** 2 / 4 * 1016.3 / 1.1e6, rel=1e-3)
