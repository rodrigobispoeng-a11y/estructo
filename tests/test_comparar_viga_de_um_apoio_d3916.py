"""D-3916 (VI.11j5, 26/12/2026): na comparação, a viga de um apoio só que o TQS lista com ele à direita.

Oráculo: VGESFS do TQS V25 e V26 em 56 vigas de um apoio de 11 obras (só no material privado): o apoio sai sempre à direita, com
um vão curto depois dele, de cortante zero, e o nome repetido com reação zero, seja qual for o sentido do lançamento.

À mão: balanço de 2 m com 10 kN/m lançado com o apoio em x = 0. Do apoio à ponta, V = 20 a 0 e M = −20 a 0; o TQS lista da ponta
ao apoio, V = 0 a 20 e M = 0 a −20. Espelhado, V e M voltam à ordem do lançamento."""
from types import SimpleNamespace as NS

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.tqs.resultados_vigas import PONTOS, ReacaoTQS, VaoEsforcosTQS

XS = [2.0 * i / (PONTOS - 1) for i in range(PONTOS)]          # da ponta ao apoio
V, M = tuple(10.0 * x for x in XS), tuple(-10.0 * x * x / 2 for x in XS)
ZERO = (0.0,) * PONTOS
VAOS = [VaoEsforcosTQS(1, 2.0, 0.2, 0.4, V, V, M, M), VaoEsforcosTQS(2, 0.1, 0.2, 0.4, ZERO, ZERO, ZERO, ZERO)]
REACOES = [ReacaoTQS(1, 20.0, 20.0, 0.2, 0.0, "P1"), ReacaoTQS(2, 0.0, 0.0, 0.2, 0.0, "P1")]


def _apoio(x, nome="P1"):
    return NS(nome=nome, s0=x - 0.1, s1=x + 0.1)


def test_apoio_no_comeco_do_lancamento_espelha():
    assert cv._espelhada_de_um_apoio(VAOS, REACOES, [_apoio(0.0)], 2.0)
    e = cv._espelhar_vao(VAOS[0])
    assert e.q_max[0] == pytest.approx(20.0) and e.q_max[-1] == pytest.approx(0.0)
    assert e.m_min[0] == pytest.approx(-20.0) and e.m_min[-1] == pytest.approx(0.0)
    assert (e.comprimento, e.b, e.h) == (2.0, 0.2, 0.4)


@pytest.mark.parametrize("vaos, reacoes, apoios", [
    (VAOS, REACOES, [_apoio(2.0)]),                                  # apoio já no fim do lançamento
    (VAOS, REACOES, [_apoio(0.0, "P2")]),                            # outro apoio
    (VAOS, REACOES, [_apoio(0.0), _apoio(2.0, "P2")]),               # dois apoios no Estructo
    (VAOS[:1], REACOES, [_apoio(0.0)]),                              # sem o vão curto
    ([VAOS[0], VAOS[0]], REACOES, [_apoio(0.0)]),                    # segundo vão com cortante
    (VAOS, [REACOES[0], REACOES[0]], [_apoio(0.0)]),                 # segunda reação não é zero
    (VAOS, REACOES, []),
])
def test_fora_do_caso_nao_espelha(vaos, reacoes, apoios):
    assert not cv._espelhada_de_um_apoio(vaos, reacoes, apoios, 2.0)
