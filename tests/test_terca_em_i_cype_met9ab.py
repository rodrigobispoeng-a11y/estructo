"""MET.9ab e MET.9ab2: o apoio da terça em perfil I pela mesa de baixo (D-4073 e D-4075) comparado com o CYPE Connect v2026.a, lido na tela em 28/12/2026 (D-4076).

IPE A 200 contínua sobre IPE 300, S275, quatro M12 8.8 a ±40 ao longo da terça e ±30 através dela, furo de 13,5 mm, sem enrijecedor, NBR 8800:2024. Cada ponta da terça leva Vy, Vz e
Mx iguais aos da outra, com a força atravessada na mesa de cima. Deformação em % do limite de 5 %. Os outros casos (com enrijecedor, terça alta, terça que acaba no apoio e duas no apoio) são
da MET.9ab2, com o que muda escrito em cada um."""
import numpy as np
import pytest

pytest.importorskip("scipy")
from estructo.aco import ligacao_mef as lm  # noqa: E402
from estructo.aco import ligacao_tipos as lt  # noqa: E402
from estructo.aco import terca_sobre_viga as tv  # noqa: E402
from estructo.aco.materiais import Aco  # noqa: E402
from estructo.aco.secoes import secao_i  # noqa: E402

S275 = Aco("S275", 275.0, 430.0)
IPEA200, IPE300 = secao_i(0.197, 0.100, 0.0045, 0.0070, 0.012), secao_i(0.300, 0.150, 0.0071, 0.0107, 0.015)
# kN e kN·m em cada ponta; tração e corte dos parafusos, deformação da mesa de baixo e da alma da terça, em %
TOMBAMENTO = (1.73, 0.0, 0.17040), (6.43, 6.41, 1.48, 0.50), (3.28, 3.28, 3.19, 3.18), 1.16, 2.56
COM_A_TELHA = (1.42, -4.26, 0.13987), (5.73, 5.59, 1.46, 0.40), (2.88, 2.88, 2.45, 2.45), 1.06, 2.36
SUCCAO = (0.0, 43.77, 0.0), (59.33, 58.78, 58.75, 58.64), (7.35, 7.29, 7.27, 7.22), 12.51, 1.58
SUCCAO_LIMITE = 52.52                                       # kN em cada ponta: a mesa de baixo da terça chega a 99,13 % na referência


IPEA240, IPEA300 = secao_i(0.237, 0.120, 0.0052, 0.0083, 0.015), secao_i(0.297, 0.150, 0.0061, 0.0092, 0.015)
IPE400 = secao_i(0.400, 0.180, 0.0086, 0.0135, 0.021)
# (terça, viga, duas, segue, enrijecedor), (Vy, Mx) em cada ponta, tração e corte dos parafusos, deformação da mesa de baixo e da alma da terça, folga do corte
COM_ENRIJECEDOR = (IPEA200, IPE300, False, True, tv.NA_DE_CIMA), (2.90, 0.28565), (14.38, 14.38, 4.91, 4.91), (5.68, 5.68, 5.28, 5.28), 1.82, 0.43, 0.02
ALTA = (IPEA300, IPE400, False, True, tv.SEM), (3.03, 0.44996), (12.73, 12.21, 4.81, 3.79), (5.84, 5.77, 5.60, 5.59), 1.31, 2.65, 0.04
ACABA_NO_APOIO = (IPEA240, IPE400, False, False, tv.SEM), (2.97, 0.35195), (9.13, 3.21, 2.84, 0.20), (3.05, 2.88, 2.65, 2.62), 1.37, 2.04, 0.05
DUAS = (IPEA200, IPE400, True, True, tv.SEM), (1.81, 0.178285), (9.46, 8.85, 3.34, 1.96), (3.49, 3.45, 3.32, 3.27), 1.21, 2.70, 0.03
OUTROS = COM_ENRIJECEDOR, ALTA, ACABA_NO_APOIO, DUAS
NOMES = "com enrijecedor", "terça alta", "acaba no apoio", "duas no apoio"
SOLDAS = 38.90, 17.37, 9.35, 8.50, 7.89, 7.39               # filetes de perna 5 do enrijecedor de 6,3 mm nas mesas e na alma da terça; a referência lê os dois lados iguais
FW_DA_REFERENCIA = 427.62                                              # MPa, a resistência do metal da solda que a referência usa


def _ligacao(terca=IPEA200, viga=IPE300, duas=False, segue=True, enrijecedor=tv.SEM):
    return tv.montar(lt.Barra("V1", terca, S275), lt.Barra("P1", viga, S275), 12.0, "8.8", duas, segue, enrijecedor, S275, 13.5)


def _conta(p, t, *caso):
    s = _ligacao(*caso)
    s.parametros.fw = FW_DA_REFERENCIA
    n = 2 if s.duas else 1
    return max(v.aproveitamento for v in tv.verificar(s, [[p / n] * n], [[t / n] * n], [[0.0] * n], ["C1"], tv.NoApoio((None,) * n)).values())


def _casca(s, vy, vz, mx):
    """A mesma força e o mesmo momento em cada ponta da terça, no eixo da viga; com duas terças no apoio, no meio de cada apoio, como a calculadora monta."""
    s.parametros.fw = FW_DA_REFERENCIA
    s.parametros.casos = {"A": (0.0,) * 9}
    g = lt.montar(s.parametros)
    g.e = 210000.0
    for x in g.extremos:
        if not x.preso:
            r = np.asarray(x.eixos, float)
            if not s.duas:
                x.aplicacao = np.zeros(3)
            x.esforcos = {"A": (*(r @ np.array([0.0, vy, vz])), *(r @ np.array([-mx, 0.0, 0.0])))}
    r = lm.calcular(g, rigidez=False)
    assert r.casos[0].fator == pytest.approx(1.0)
    return lambda titulo, peca="", fim="": sorted((100 * v.conferencia.aproveitamento for v in r.verificacoes
                                                   if v.conferencia.titulo == titulo and v.elemento.startswith(peca) and v.elemento.endswith(fim)), reverse=True)


@pytest.mark.parametrize("carga", [TOMBAMENTO[0], COM_A_TELHA[0], SUCCAO[0]])
def test_no_limite_da_conta_a_referencia_aceita(carga):
    """As cargas rodadas são o limite da conta, onde a referência mostra até 59 %."""
    assert _conta(-2 * carga[1], 2 * carga[0]) == pytest.approx(1.0, abs=0.015)


def test_a_conta_recusa_a_succao_antes_da_referencia():
    assert _conta(-2 * SUCCAO_LIMITE, 0.0) == pytest.approx(1.20, abs=0.01)


@pytest.mark.parametrize("caso, folga", [(TOMBAMENTO, 0.04), (COM_A_TELHA, 0.03), (SUCCAO, 0.14)])
def test_a_casca_contra_a_referencia(caso, folga):
    """O corte no tombamento é a força atravessada; na sucção vem da mesa que dobra. A tração e a deformação da terça saem maiores aqui, a favor da segurança (D-4076)."""
    (vy, vz, mx), tracao, corte, mesa, alma = caso
    _compara(_casca(_ligacao(), vy, vz, mx), tracao, corte, mesa, alma, folga)


def _compara(ler, tracao, corte, mesa, alma, folga):
    assert ler("Cisalhamento no parafuso") == pytest.approx(corte, rel=folga)
    assert all(a > b for a, b in zip(ler("Tração no parafuso"), tracao, strict=True))
    assert ler("Deformação da chapa", "V1", "mesa inferior")[0] > mesa and ler("Deformação da chapa", "V1", "alma")[0] > alma


@pytest.mark.parametrize("caso", OUTROS, ids=NOMES)
def test_no_limite_da_conta_a_referencia_aceita_os_outros_casos(caso):
    """As cargas são o limite da conta, onde a referência mostra até 39 %, na solda do enrijecedor."""
    n = 1 if caso is ACABA_NO_APOIO else 2
    assert _conta(0.0, n * caso[1][0], *caso[0]) == pytest.approx(1.0, abs=0.015)


@pytest.mark.parametrize("caso", OUTROS, ids=NOMES)
def test_a_casca_contra_a_referencia_nos_outros_casos(caso):
    ligacao, (vy, mx), tracao, corte, mesa, alma, folga = caso
    ler = _casca(_ligacao(*ligacao), vy, 0.0, mx)
    _compara(ler, tracao, corte, mesa, alma, folga)
    if caso is COM_ENRIJECEDOR:
        soldas = ler("Solda de filete")
        assert soldas[0] == pytest.approx(SOLDAS[0], rel=0.03)
        assert soldas[::2] == pytest.approx(SOLDAS, rel=0.13) and all(a > 0.99 * b for a, b in zip(soldas[::2], SOLDAS, strict=True))
