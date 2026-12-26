"""D-4085 (VI.11j6, 26/12/2026): a reação da viga apoiada em outra viga é o salto do cortante no nó do cruzamento.

Oráculo do TQS V25 (OBRA-6, só no material privado): a V102, que começa na V112, tem no nó da ponta o cortante de −56,8 kN no FOR0001.POR/.RSX e, 8 cm
adiante, ainda dentro da largura da V112, chega uma linha da laje que o leva a +3,6 kN. O TQS lista a reação de −46,6 a −56,8 kN: só o nó.

À mão, viga de 6 m apoiada em outras de 20 cm (faces a 10 cm do eixo), com linhas da laje a 8 cm dos eixos:
- ponta em x = 0: V salta de 0 para −56,8 no nó e de −56,8 para 3,6 a 8 cm (a laje entrega 60,4 kN); reação −56,8, e não 3,6;
- meio, x = 3: V vai de −20 a 30 no nó, e de 29 a 45 na linha da laje a 8 cm; reação 50, e não 66;
- num pilar com o mesmo diagrama vale a regra da D-1227, a soma dos saltos."""
from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.vigas import diagramas as dg, processamento as pr
from estructo.vigas.entrada import ApoioViga
from estructo.vigas.esforcos import ELU, SOLVER, DiagramaViga, EsforcoViga, reacao_dentro_do_apoio

PONTA = ((0.0, 0.08, 0.08, 1.0), (-56.8, -56.8, 3.6, 3.0))
MEIO = ((2.0, 3.0, 3.0, 3.08, 3.08, 4.0), (-19.0, -20.0, 30.0, 29.0, 45.0, 40.0))


@pytest.mark.parametrize("diagrama, s0, s1, no_no, somados", [(PONTA, -0.10, 0.10, -56.8, 3.6), (MEIO, 2.90, 3.10, 50.0, 66.0)])
def test_so_o_salto_do_no_quando_o_apoio_e_viga(diagrama, s0, s1, no_no, somados):
    assert reacao_dentro_do_apoio(*diagrama, s0, s1, no_eixo=True) == pytest.approx(no_no)
    assert reacao_dentro_do_apoio(*diagrama, s0, s1) == pytest.approx(somados)


def test_ponta_final_e_espelho_da_inicial():
    xs, vs = PONTA
    assert reacao_dentro_do_apoio([6.0 - x for x in reversed(xs)], [-v for v in reversed(vs)], 5.90, 6.10, no_eixo=True) == pytest.approx(-56.8)


def test_carga_pontual_no_no_nao_e_reacao():
    """D-3125 no mesmo nó: dos dois saltos em x = 3, o de 12 kN é da carga aplicada na viga."""
    assert reacao_dentro_do_apoio((2.0, 3.0, 3.0, 3.0, 4.0), (-19.0, -20.0, 30.0, 18.0, 17.0), 2.90, 3.10, cargas=(2,), no_eixo=True) == pytest.approx(50.0)


def test_sem_estacao_no_no_vale_a_soma_dos_saltos():
    """Trecho rígido: as barras acabam a 5 cm do eixo, de −40 para 45."""
    assert reacao_dentro_do_apoio((2.0, 2.95, 3.05, 4.0), (-39.0, -40.0, 45.0, 44.0), 2.90, 3.10, no_eixo=True) == pytest.approx(85.0)


def _viga(tipo):
    d = DiagramaViga("ELU1", ELU, MEIO[0], (0.0,) * 6, MEIO[1])
    apoio = ApoioViga("V9", tipo, 2.90, 3.10)
    return apoio, EsforcoViga("v", SOLVER, (d,))


@pytest.mark.parametrize("tipo, r", [("viga", 50.0), ("pilar", 66.0)])
def test_comparacao_com_o_tqs_e_tela_dos_diagramas(tipo, r):
    apoio, esforco = _viga(tipo)
    vp = SimpleNamespace(entrada=SimpleNamespace(apoios=[apoio]), esforco=esforco)
    assert cv.reacoes_por_apoio(vp, 1.0) == [pytest.approx((r, r))]
    grandezas = {k: dg.Grandeza(k) for k in dg.ORDEM}
    grandezas["V"].curvas.append(dg.Curva("ELU1", ELU, *MEIO))
    d = dg.DiagramasViga("v", "V1", 6.0, 0.2, 0.5, [dg.Apoio("V9", tipo, 2.90, 3.10)], [("ELU1", ELU)], grandezas, [], [])
    ((_a, maxima, _minima),) = d.reacoes()
    assert maxima.valor == pytest.approx(r)


def test_suspensao_usa_a_reacao_do_no():
    """NBR 6118, 18.3.6: a armadura de suspensão da viga que recebe é a da força entregue no cruzamento."""
    apoio, esforco = _viga("viga")
    vp = SimpleNamespace(ok=True, nome="V1", viga_id="1", esforco=esforco,
                         entrada=SimpleNamespace(apoios=[apoio], eixo=[(0.0, 0.0), (6.0, 0.0)], b=0.2, h=0.5))
    recebe = SimpleNamespace(ok=True, nome="V9", viga_id="9", entrada=SimpleNamespace(apoios=[], eixo=[(3.0, -2.0), (3.0, 2.0)]))
    (carga,) = pr.cargas_indiretas(SimpleNamespace(vigas={"1": vp, "9": recebe}))["9"]
    assert (carga.nome, carga.s, carga.rd) == ("V1", pytest.approx(2.0), pytest.approx(50.0))
