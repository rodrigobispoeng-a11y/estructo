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
from tests.test_mesa_do_suporte_met9o import U75, W15, W26, _colapso
from tests.test_suporte_da_terca_met9m import _resultado

TUBO = ms.do_perfil("TQ 100 × 3,00", 0.0, 250.0)
TUBO_LARGO, BAIXO = (ms.Apoio(0.150, 0.003, 0.003, (-0.0735, 0.0735), 250.0, h) for h in (0.147, 0.097))
W28 = ms.do_perfil("W 310 × 28,3", 0.0, 345.0)
W31 = ms.Apoio(0.165, 0.0097, 0.0058, (0.0,), 345.0)


@pytest.mark.parametrize(("apoio", "largura", "mrd"), [(W15, 0.100, 0.56135), (U75, 0.075, 0.10682), (TUBO, 0.100, 1.52539), (TUBO_LARGO, 0.100, 0.27490)],
                         ids=["I", "U", "tubo", "tubo largo"])
def test_resistencia_da_mesa(apoio, largura, mrd):
    """Chapa de 6,3 com filetes de 5: 16,3 mm no sentido da viga.
    I (5,2 × 4,3 mm, 345 MPa): torção 2·0,6·345·5,2²/2·(100 − 1,733) = 550.022 N·mm; alma 345·4,3²/4·(16,3 + 26) = 67.458.
    U (3 mm, 250 MPa): 2·0,6·250·4,5·74 = 99.900; alma 562,5·31,3 = 17.606.
    Tubo de 100: duas paredes com 3·250·31,3 = 23.475 N a 48,5 mm do meio: 2.277.075. Sair do esquadro: 8·√(562,5 · 97·3·97²/4·250) = 2.482.042; juntos, 2.277.075/√(1 + 0,91742²) = 1.677.934.
    Tubo de 150, com 23,5 mm da chapa à parede: 2·562,5·(16,3 + 47)/23,5 = 3.030,3 N em cada borda da chapa, a 50 mm: 303.032; com o
    esquadro, 4.630.497, 302.385. Tudo por 1,1."""
    assert ms.no_plano(apoio, largura, 0.0163) == pytest.approx(mrd, rel=1e-4)


def test_perto_da_ponta_livre():
    """I a 12,5 mm da ponta: de um lado a torção inteira, 275.011; do outro, só o que a alma dali descarrega, 1.594,76·12,5 = 19.935; embaixo da chapa,
    1.594,76·(16,3 + 13 + 12,5) = 66.661. Soma 361.607. A 137,5 mm a alma já leva 219.280. Tubo a 100 mm: 4·562,5·(100 + √(100² + 171.126.188/1.125)) =
    1.130.921, e 2.277.075/√(1 + 2,01347²) = 1.012.883."""
    assert ms.no_plano(W15, 0.100, 0.0163, atras=0.0125) == pytest.approx(0.328734, rel=1e-4)
    assert ms.no_plano(W15, 0.100, 0.0163, adiante=0.1375) == pytest.approx((275.011 + 219.280 + 67.458) / 1100, rel=1e-4)
    assert ms.no_plano(TUBO, 0.100, 0.0163, atras=0.100) == pytest.approx(0.920803, rel=1e-4)


def test_vao_curto_da_chapa_a_parede():
    """Tubo de 150 × 100 e chapa de 135: 6 mm até o eixo da parede. A mesa leva 2·562,5·(16,3 + 12)/6 = 5.306 N, menos que os 23.475 da parede."""
    n = ms.resistencias(BAIXO, 0.135, 0.0163)[1]
    assert n == pytest.approx(2 * 5.30625 / 1.1, rel=1e-4)


def _um(a, reserva=None, parafusos=2):
    ponta = st.Ponta((secao("Ue 200 × 75 × 25 × 2,65"),), 0.0127, "ASTM A307", parafusos, 0.08 if parafusos == 2 else 0.04, reserva=reserva)
    s = st.Suporte(aco("ASTM A36"), 0.0063, 0.075, 0.18)
    return st.verificar(s, (ponta,), [[0.0]], [[0.0]], [[a]], ["C1"], mesa=0.075, faces=(U75,))


def test_a_mesa_leva_o_que_a_terca_nao_aguenta():
    """0,4 kN ao longo da terça, a 10 + 100 mm da solda: 0,044 kN·m sobre 0,10682. A terça já toda usada não o recebe; com folga, recebe tudo (D-3777)."""
    v = _um(0.4, (1.0, 6.0, 5.0))
    assert v[st.FACE].aproveitamento == pytest.approx(0.044 / 0.106824, rel=1e-4)
    assert st.NA_TERCA not in v
    v = _um(0.4, (0.5, 6.0, 5.0))
    assert st.FACE not in v and v[st.NA_TERCA].aproveitamento == pytest.approx(0.5 + 0.044 / 6.0)


def test_a_mesa_fina_devolve_a_terca():
    """2 kN: 0,22 kN·m, o dobro do que a mesa aguenta. A terça, com 0,5 usado e Mrd de 6 kN·m, vai a 0,5 + 0,22/6; cada parafuso, a 80 mm do outro, leva
    1 + 0,22/0,08 = 3,75 kN. Com três a 40 mm: 2/3 + 0,22·0,04/(2·0,04²) = 3,4167."""
    v = _um(2.0, (0.5, 6.0, 5.0))
    assert st.FACE not in v and v[st.NA_TERCA].aproveitamento == pytest.approx(0.5 + 0.22 / 6.0)
    assert v[st.FUROS].solicitante == pytest.approx(3.75)
    assert _um(2.0, (0.5, 6.0, 5.0), 3)[st.FUROS].solicitante == pytest.approx(3.4167, rel=1e-4)


def test_duas_tercas_dividem_pela_rigidez():
    """1 kN em cada uma: 0,22 kN·m. Vãos de 3 e 6 m: 2/3 e 1/3; a curta vai a 0,5 + 0,14667/6 e a outra a 0,2 + 0,07333/6."""
    pontas = tuple(st.Ponta((secao("Ue 200 × 75 × 25 × 2,65"),), 0.0127, "ASTM A307", 2, 0.08, x=x, reserva=q)
                   for x, q in ((-0.045, (0.5, 6.0, 3.0)), (0.045, (0.2, 6.0, 6.0))))
    v = st.verificar(st.Suporte(aco("ASTM A36"), 0.0063, 0.150, 0.18), pontas, [[0.0, 0.0]], [[0.0, 0.0]], [[1.0, 1.0]], ["C1"], mesa=0.075, faces=(U75,))
    assert v[st.NA_TERCA].aproveitamento == pytest.approx(0.5 + 0.22 * 2 / 3 / 6.0)
    assert v[st.FUROS].solicitante == pytest.approx(0.5 + 0.22 * 2 / 3 / 0.08)


def test_sem_binario_ou_sem_a_conta_da_terca_a_mesa_fica_com_tudo():
    for v in (_um(2.0), _um(2.0, (0.5, 6.0, 5.0), 1)):
        assert v[st.FACE].aproveitamento == pytest.approx(0.22 / 0.106824, rel=1e-4) and st.NA_TERCA not in v


L = pytest.mark.lento


@pytest.mark.parametrize(("apoio", "h", "larg", "ponta", "sinal"), [
    (W15, 0.195, 0.100, None, 1), (U75, 0.197, 0.075, None, 1), pytest.param(U75, 0.197, 0.075, None, -1, marks=L), (TUBO, 0.097, 0.100, None, 1),
    pytest.param(TUBO_LARGO, 0.147, 0.100, None, 1, marks=L), (BAIXO, 0.097, 0.135, None, 1), pytest.param(W26, 0.199, 0.130, None, 1, marks=L),
    (W15, 0.195, 0.100, 0.0125, 1), (W15, 0.195, 0.100, 0.1125, 1), (W26, 0.199, 0.130, 0.1375, 1), pytest.param(W31, 0.300, 0.160, 0.175, 1, marks=L),
    (W28, 0.300, 0.100, 0.200, 1),
    pytest.param(U75, 0.197, 0.075, 0.0125, 1, marks=L), (U75, 0.197, 0.075, 0.0875, 1), (TUBO, 0.097, 0.100, 0.1125, 1)])
def test_a_conta_fica_abaixo_do_colapso(apoio, h, larg, ponta, sinal):
    """Na linha média das chapas (frente zero) e sem o γa1, no meio da viga e a `ponta` metros da ponta livre."""
    mrd = sinal * 1.1 * ms.no_plano(apoio, larg, 0.0, float("inf") if ponta is None else ponta)
    assert 1.0 < _colapso(apoio, h, larg, (), 0.0, 0.0, 0.0, ponta=ponta, no_plano=mrd) < 4.0


@pytest.mark.parametrize(("m", "p"), [(1.0, 0.0), (0.0, 1.0)], ids=["momento", "força"])
def test_vao_curto_ate_a_parede_no_colapso(m, p):
    """A chapa a 6 mm do eixo da parede não entrega direto nela: a regra da MET.9o passava do colapso."""
    mrd, nrd = (1.1 * v for v in ms.resistencias(BAIXO, 0.135, 0.0))
    assert _colapso(BAIXO, 0.097, 0.135, (), 0.0, m * mrd, p * nrd) > 1.0


@pytest.mark.parametrize(("apoio", "h", "larg", "m", "p"), [
    (U75, 0.197, 0.075, 0.0, -0.5), pytest.param(W15, 0.195, 0.100, 0.5, 0.0, marks=L),
    pytest.param(TUBO, 0.097, 0.100, 0.5, 0.0, marks=L)], ids=["U com a terça puxando", "I com os dois momentos", "tubo com os dois"])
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
    maior = max(v.aproveitamento ** (0.5 if v.item == "9.8.4" else 1.0) for q in das_tercas for v in q.verificacoes if v.unidade != "mm" and v.nome != "Esbeltez")
    contas = [v for s in r.suportes for v in s.verificacoes if v.nome == st.NA_TERCA]
    assert contas and all(v.ok for v in contas)
    for v in contas:
        usado, m, mrd = (x.valor for x in v.passos)
        assert 0 < usado <= maior + 1e-9 and m > 0 and v.aproveitamento == pytest.approx(usado + m / mrd)
