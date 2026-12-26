"""VI.10 9ª rodada (OBRA-2, V104): a armação da viga nunca põe na tabela uma bitola que não existe no aço escolhido.

Oráculo: diâmetros nominais da NBR 7480:2022 (tabelas de barras CA-50 e de fios CA-60): ø6,3 só existe como barra
CA-50; ø5 só como fio CA-60; ø8 e ø10 existem nos dois (fica o aço da armação). A viga tinha estribos de ø5 num vão e
de ø6,3 noutro; o aço dos estribos era um só, tirado da bitola do pórtico (ø5 → 60A), e o Detalhar parava com
«V104 N3: ø 6.3 não é bitola nominal do 60A (NBR 7480)».
"""
from __future__ import annotations

from estructo.vigas import armacao as am


def _estribo(vao: int, phi: float, s0: float, s1: float) -> am.EstriboViga:
    return am.EstriboViga(vao=vao, qtd=10, phi=phi, ramos=2, s=15.0, b=15.0, h=45.0, gancho=6.0, s0=s0, s1=s1)


def _armacao(aco_estribo: str, *estribos: am.EstriboViga) -> am.ArmacaoViga:
    arm = am.ArmacaoViga("V104", [], list(estribos), [], [], [], "50A", aco_estribo)
    arm.numerar()
    return arm


def test_estribos_de_duas_bitolas_cada_um_com_o_seu_aco():
    arm = _armacao("60A", _estribo(0, 5.0, 0.0, 3.0), _estribo(1, 6.3, 3.2, 7.0))
    acos = {p.bitola_mm: p.aco for p in arm.posicoes()}
    assert acos == {5.0: "60A", 6.3: "50A"}


def test_estribo_63_com_aco_60_escolhido_vira_ca50():
    arm = _armacao("60A", _estribo(0, 6.3, 0.0, 3.0))
    assert [p.aco for p in arm.posicoes()] == ["50A"]


def test_estribo_5_com_aco_50_escolhido_vira_ca60():
    arm = _armacao("50A", _estribo(0, 5.0, 0.0, 3.0))
    assert [p.aco for p in arm.posicoes()] == ["60A"]


def test_bitola_dos_dois_acos_mantem_o_escolhido():
    for aco in ("50A", "60A"):
        arm = _armacao(aco, _estribo(0, 8.0, 0.0, 3.0))
        assert [p.aco for p in arm.posicoes()] == [aco]
