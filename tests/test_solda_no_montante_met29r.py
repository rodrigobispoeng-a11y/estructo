"""MET.29r: a solda do degrau e do braço no montante da escada marinheiro pela NBR 16239:2013, 6.1.5 e A.3 (D-3712). Contas à mão."""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import marinheiro as am
from estructo.aco import no_de_tubos as nt
from estructo.aco.secoes import secao
from estructo.modelo import macros_marinheiro as mm
from tests.test_escada_marinheiro_as10 import GAMAS, P5000, _escada, _galpao

NO = nt.NoT(100.0, 100.0, 3.0, 290.0, 50.0, 50.0, 3.0, 290.0)


def test_quanto_do_filete_conta():
    """Punção de 0,6·3·290/1,1 = 474,5 N/mm; a parede que chega, 290·3/1,1 = 790,9. O filete de 474 ainda não basta: vale o menor entre bef = 10·3/100·50 = 15 mm e 4·t0 = 12 mm."""
    assert nt.largura_da_solda(NO, 475.0) == 50.0
    assert nt.largura_da_solda(NO, 474.0) == pytest.approx(12.0)
    assert nt.largura_da_solda(nt.NoT(150.0, 100.0, 3.0, 290.0, 50.0, 50.0, 3.0, 290.0), 474.0) == pytest.approx(10.0)


@pytest.mark.parametrize("t0,t1,perna", [(2.0, 3.0, 3.0), (3.0, 3.0, 4.0), (3.0, 1.5, 4.0), (4.75, 3.0, 6.0), (6.3, 3.0, 7.0)])
def test_perna_que_conta_inteira(t0, t1, perna):
    """E70: 0,6·485/1,35·0,7071 = 152,4 N/mm por mm de perna; a parede, no máximo com aço de 350 MPa, 0,6·350/1,1 = 190,9·t0 ou 318,2·t1. Para 3 mm, 572,7/152,4 = 3,76, que sobe a 4."""
    assert nt.perna_no_tubo(t0, t1) == perna
    por_mm = 0.6 * 485 / 1.35 * math.sqrt(0.5)
    assert perna * por_mm >= min(0.6 * 350 / 1.1 * t0, 350 / 1.1 * t1)


def test_tubo_retangular_com_o_que_conta():
    """TQ 50 × 3,00, dos filetes de cima e de baixo valem 6 mm em cada quina. N = 10 kN: 2·(12 + 50) = 124 mm, 80,6 N/mm. My = 0,1 kN·m: 12·50 + 50²/3 = 1.433 mm², 69,8 N/mm.
    Mz = 0,1: os de lado, 50·50; os de través, o módulo dos dois segmentos de 6 mm nas pontas, 2·2·(25³ − 19³)/3/25 = 467,5: 2.967 mm², 33,7 N/mm."""
    s = secao("TQ 50 × 3,00")
    for q, certo in (((10, 0, 0, 0, 0, 0), 1e4 / 124), ((0, 0, 0, 0, 0.1, 0), 1e5 / 1433.33), ((0, 0, 0, 0, 0, 0.1), 1e5 / 2967.47)):
        assert am.solda_do_tubo("", np.array(q, float), s, 3.0, 485.0, 12.0).sd == pytest.approx(certo, rel=1e-3)


def test_so_os_filetes_de_traves_com_o_que_conta():
    """O tubo passa da parte plana, de 40 mm: dois filetes a 50 mm um do outro, com 6 mm em cada ponta. N = 10 kN em 24 mm; Mz = 0,1 kN·m em 2·2·(20³ − 14³)/3/20 = 350,4 mm²."""
    s = secao("TQ 50 × 3,00")
    n, mz = (am.solda_no_montante("", np.array(q, float), s, 40.0, 3.0, 485.0, 12.0) for q in ((10, 0, 0, 0, 0, 0), (0, 0, 0, 0, 0, 0.1)))
    assert n.sd / mz.sd == pytest.approx((1e4 / 24) / (1e5 / 350.4), rel=1e-3)


def test_degrau_redondo_com_o_que_conta():
    """TC 33,70: a fração que conta, 12/33,7 = 0,3561. Comprimento π·33,7·(1 + 0,3561)/2 = 71,79 mm; o módulo, π·33,7²/4 = 891,97 mm² vezes o menor entre (3·0,3561 + 1)/4 = 0,5171 e
    (4 − 0,6439³)/4 = 0,9333: 461,2 mm². N = 10 kN: 139,3 N/mm; M = 0,1 kN·m: 216,8; T = 0,1: 0,1e6/(2·461,2) = 108,4."""
    s, poste = secao("TC 33,70 × 3,00"), secao("TQ 60 × 3,75")
    sd = [am._solda_do_degrau(np.array([q], float), s, poste, 3.0, 485.0, 12.0).sd                # noqa: SLF001
          for q in ((10, 0, 0, 0, 0, 0), (0, 0, 0, 0, 0.1, 0), (0, 0, 0, 0.1, 0, 0))]
    assert sd == [pytest.approx(139.3, rel=1e-3), pytest.approx(216.8, rel=1e-3), pytest.approx(108.4, rel=1e-3)]


def test_torcao_so_no_que_conta():
    """TQ 50 × 3,00, T = 0,1 kN·m com 12 mm: 0,1e6/(2·12·50) = 83,3 N/mm."""
    assert am.solda_do_tubo("", np.array((0, 0, 0, 0.1, 0, 0), float), secao("TQ 50 × 3,00"), 3.0, 485.0, 12.0).sd == pytest.approx(83.3, rel=1e-3)


def test_macro_solda_com_a_perna_que_conta():
    _p, e = _galpao(2)
    c = _escada(e)
    pernas = {k: next(q.perna for q in e.soldas_metalicas if q.id == c.criadas[k]) for k in ("SDE", "SDD", "SME", "SMD")}
    assert set(pernas.values()) == {5.0}                                                 # 1,253 · 3,75 = 4,70
    faltas: dict = {}
    novo = {q.nome: q.aproveitamento for x in am.verificar(e, c, P5000, GAMAS, faltas) for q in x.verificacoes if q.nome in ("Solda do degrau", "Solda do braço no montante")}
    assert max(novo.values()) < 1.0 and any("sob os arcos da gaiola" in k[1] for k in faltas)
    # o eletrodo também vem do modelo
    for q in e.soldas_metalicas:
        q.eletrodo = "E60XX"
    fraca = {q.nome: q.aproveitamento for x in am.verificar(e, c, P5000, GAMAS, {}) for q in x.verificacoes if q.nome == "Solda do degrau"}
    assert fraca["Solda do degrau"] > 1.1 * novo["Solda do degrau"]
    for q in e.soldas_metalicas:
        q.eletrodo = "E70XX"
    # a escada lançada antes tem a perna mínima, de 3 mm, e reprova: a macro de novo resolve
    for q in e.soldas_metalicas:
        if q.id in c.criadas.values():
            q.perna = 0.0
    velho = {q.nome: q.aproveitamento for x in am.verificar(e, c, P5000, GAMAS, {}) for q in x.verificacoes if q.nome in novo}
    assert min(velho.values()) > 1.0


def test_perna_menor_no_degrau_redondo_que_quase_nao_cabe():
    """Montante de 60 × 60 × 4,75: parte plana de 41 mm. O tubo de 33,7 deixa 3,65 de cada lado: cabe a perna de 3, e não a de 6."""
    poste = SimpleNamespace(h=60.0, tw=4.75)
    assert mm.perna_do_degrau(SimpleNamespace(forma="TC", h=33.7, tw=3.0), poste) == 3.0
    assert mm.perna_do_degrau(SimpleNamespace(forma="TC", h=38.1, tw=3.0), poste) is None
    assert mm.perna_do_degrau(SimpleNamespace(forma="TR", h=40.0, tw=3.0), poste) == 6.0
