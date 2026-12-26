"""MET.9r: o momento no plano da chapa do suporte, na mesa de quem a recebe ou de volta na terça (D-3776). Oráculos: contas à mão nas docstrings e o
colapso da mesma peça com a casca elastoplástica do `mef`."""
import pytest

from estructo.aco import mesa_do_suporte as ms
from estructo.aco import suporte_terca as st
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_macros_metalicas_met20d import _por
from tests.test_macros_metalicas_met20e import LATERAL, OITAO, _com_tercas, _vento
from tests.test_mesa_do_suporte_met9o import TUBO, U75, W15, W26, _colapso
from tests.test_suporte_da_terca_met9m import _resultado

TUBO_LARGO = ms.Apoio(0.150, 0.003, 0.003, (-0.0735, 0.0735), 250.0)


@pytest.mark.parametrize(("apoio", "largura", "mrd"), [(W15, 0.100, 0.56135), (U75, 0.075, 0.10682), (TUBO, 0.100, 2.07007), (TUBO_LARGO, 0.100, 0.27548)],
                         ids=["I", "U", "tubo", "tubo largo"])
def test_resistencia_da_mesa(apoio, largura, mrd):
    """Chapa de 6,3 com filetes de 5: 16,3 mm no sentido da viga.
    I (5,2 × 4,3 mm, 345 MPa): torção 2·0,6·345·5,2²/2·(100 − 1,733) = 550.022 N·mm; alma 345·4,3²/4·(16,3 + 26) = 67.458.
    U (3 mm, 250 MPa): 2·0,6·250·4,5·74 = 99.900; alma 562,5·31,3 = 17.606.
    Tubo de 100: duas paredes com 3·250·31,3 = 23.475 N a 48,5 mm do meio: 2.277.075.
    Tubo de 150, com 23,5 mm da chapa à parede: 2·562,5·(16,3 + 47)/23,5 = 3.030,3 N em cada borda da chapa, a 50 mm: 303.032. Tudo por 1,1."""
    assert ms.no_plano(apoio, largura, 0.0163) == pytest.approx(mrd, rel=1e-4)
    assert ms.no_plano(apoio, largura, 0.0163, na_ponta=True) == pytest.approx(mrd / 2, rel=1e-4)


def _um(a, reserva=None, parafusos=2):
    ponta = st.Ponta((secao("Ue 200 × 75 × 25 × 2,65"),), 0.0127, "ASTM A307", parafusos, 0.08 if parafusos == 2 else 0.04, reserva=reserva)
    s = st.Suporte(aco("ASTM A36"), 0.0063, 0.075, 0.18)
    return st.verificar(s, (ponta,), [[0.0]], [[0.0]], [[a]], ["C1"], mesa=0.075, faces=(U75,))


def test_a_mesa_leva_enquanto_aguenta():
    """0,4 kN ao longo da terça, a 10 + 100 mm da solda: 0,044 kN·m sobre 0,10682."""
    v = _um(0.4, (0.5, 6.0))
    assert v[st.FACE].aproveitamento == pytest.approx(0.044 / 0.106824, rel=1e-4)
    assert st.NA_TERCA not in v


def test_a_mesa_fina_devolve_a_terca():
    """2 kN: 0,22 kN·m, o dobro do que a mesa aguenta. A terça, com 0,5 usado e Mrd de 6 kN·m, vai a 0,5 + 0,22/6; cada parafuso, a 80 mm do outro, leva
    1 + 0,22/0,08 = 3,75 kN. Com três a 40 mm: 2/3 + 0,22·0,04/(2·0,04²) = 3,4167."""
    v = _um(2.0, (0.5, 6.0))
    assert st.FACE not in v and v[st.NA_TERCA].aproveitamento == pytest.approx(0.5 + 0.22 / 6.0)
    assert v[st.FUROS].solicitante == pytest.approx(3.75)
    assert _um(2.0, (0.5, 6.0), 3)[st.FUROS].solicitante == pytest.approx(3.4167, rel=1e-4)


def test_sem_binario_ou_sem_a_conta_da_terca_a_mesa_fica_com_tudo():
    for v in (_um(2.0), _um(2.0, (0.5, 6.0), 1)):
        assert v[st.FACE].aproveitamento == pytest.approx(0.22 / 0.106824, rel=1e-4) and st.NA_TERCA not in v


@pytest.mark.parametrize(("apoio", "h", "larg", "ponta", "sinal"), [
    (W15, 0.195, 0.100, None, 1), (U75, 0.197, 0.075, None, 1), pytest.param(U75, 0.197, 0.075, None, -1, marks=pytest.mark.lento),
    (TUBO, 0.097, 0.100, None, 1), pytest.param(TUBO_LARGO, 0.147, 0.100, None, 1, marks=pytest.mark.lento),
    pytest.param(W26, 0.199, 0.130, None, 1, marks=pytest.mark.lento), (W15, 0.195, 0.100, 0.0125, 1),
    pytest.param(U75, 0.197, 0.075, 0.0125, 1, marks=pytest.mark.lento)],
    ids=["I", "U", "U ao contrário", "tubo", "tubo largo", "I maior", "I na ponta", "U na ponta"])
def test_a_conta_fica_abaixo_do_colapso(apoio, h, larg, ponta, sinal):
    """Na linha média das chapas (frente zero) e sem o γa1."""
    mrd = sinal * 1.1 * ms.no_plano(apoio, larg, 0.0, ponta is not None)
    assert 1.0 < _colapso(apoio, h, larg, (), 0.0, 0.0, 0.0, ponta=ponta, no_plano=mrd) < 3.5


@pytest.mark.parametrize(("apoio", "h", "larg", "m", "p"), [
    (U75, 0.197, 0.075, 0.0, -0.5), pytest.param(W15, 0.195, 0.100, 0.5, 0.0, marks=pytest.mark.lento),
    pytest.param(TUBO, 0.097, 0.100, 0.5, 0.0, marks=pytest.mark.lento)], ids=["U com a terça puxando", "I com os dois momentos", "tubo com os dois"])
def test_a_soma_das_fracoes_fica_abaixo_do_colapso(apoio, h, larg, m, p):
    mrd, nrd = (1.1 * v for v in ms.resistencias(apoio, larg, 0.0))
    assert 1.0 < _colapso(apoio, h, larg, (), 0.0, m * mrd, p * nrd, no_plano=0.55 * ms.no_plano(apoio, larg, 0.0)) < 3.5


def test_no_galpao_com_vento_no_oitao():
    """As terças levam o vento do oitão ao contraventamento, e o banzo em U de 3 mm não aguenta o momento que isso dá na chapa."""
    p, e, *_ = _com_tercas()
    _por(e, cj.FECHAMENTO, **LATERAL)
    _por(e, cj.FECHAMENTO, **OITAO)
    _vento(e)
    r = _resultado(p, e)
    das_tercas = [q for q in r.perfis if q.tipo == "Terça" and q.verificacoes]
    maior = max(v.aproveitamento for q in das_tercas for v in q.verificacoes if v.unidade != "mm" and v.nome != "Esbeltez")
    contas = [v for s in r.suportes for v in s.verificacoes if v.nome == st.NA_TERCA]
    assert contas and all(v.ok for v in contas)
    for v in contas:
        usado, m, mrd = (x.valor for x in v.passos)
        assert 0 < usado <= maior + 1e-9 and m > 0 and v.aproveitamento == pytest.approx(usado + m / mrd)
