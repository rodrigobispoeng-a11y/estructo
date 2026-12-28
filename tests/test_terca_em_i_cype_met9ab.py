"""MET.9ab: o apoio da terça em perfil I pela mesa de baixo (D-4073 e D-4075) comparado com o CYPE Connect v2026.a, lido na tela em 28/12/2026 (D-4076).

IPE A 200 contínua sobre IPE 300, S275, quatro M12 8.8 a ±40 ao longo da terça e ±30 através dela, furo de 13,5 mm, sem enrijecedor, NBR 8800:2024. Cada ponta da terça leva Vy, Vz e
Mx iguais aos da outra, com a força atravessada na mesa de cima. Deformação em % do limite de 5 %."""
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


def _ligacao():
    return tv.montar(lt.Barra("V1", IPEA200, S275), lt.Barra("P1", IPE300, S275), 12.0, "8.8", False, True, tv.SEM, S275, 13.5)


def _conta(p, t):
    return max(v.aproveitamento for v in tv.verificar(_ligacao(), [[p]], [[t]], [[0.0]], ["C1"], tv.NoApoio((None,))).values())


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
    s = _ligacao()
    s.parametros.casos = {"A": (0.0,) * 9}
    g = lt.montar(s.parametros)
    g.e = 210000.0
    for x in g.extremos:
        if not x.preso:
            r = np.asarray(x.eixos, float)
            x.aplicacao = np.zeros(3)
            x.esforcos = {"A": (*(r @ np.array([0.0, vy, vz])), *(r @ np.array([-mx, 0.0, 0.0])))}
    r = lm.calcular(g, rigidez=False)
    assert r.casos[0].fator == pytest.approx(1.0)
    ler = lambda titulo, peca="": [100 * v.conferencia.aproveitamento for v in r.verificacoes  # noqa: E731
                                   if v.conferencia.titulo == titulo and v.elemento.startswith(peca)]
    assert sorted(ler("Cisalhamento no parafuso"), reverse=True) == pytest.approx(corte, rel=folga)
    assert all(a > b for a, b in zip(sorted(ler("Tração no parafuso"), reverse=True), tracao, strict=True))
    assert ler("Deformação da chapa", "V1 mesa inferior")[0] > mesa and ler("Deformação da chapa", "V1 alma")[0] > alma
