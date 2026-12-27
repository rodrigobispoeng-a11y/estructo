"""D-3919 (VI.11j5, 26/12/2026): no edifício lido do TQS, o canto em L de pontas que não se tocam não liga as vigas.

Oráculo do TQS V25: LDF e .GRE da OBRA-6 (só no material privado): as vigas ligadas têm o mesmo nó no LDF; as que acabam em «B» (balanço) a
poucos centímetros uma da outra saem soltas no .GRE e no .POR. No lançamento do Estructo o canto desenhado face a face liga (K.2c).

À mão: VA 20 em y = 0, acabando em x = 3,90, e VB 20 em x = 4,00, começando em y = 0,10: os eixos se cortam em (4,00; 0), a 0,10
de cada ponta, meia largura da outra. Com as duas pontas em (4,00; 0) o canto é um nó só, nos dois casos."""
from types import SimpleNamespace as NS

import pytest

from estructo import criterios as cr
from estructo.analitico import portico
from estructo.tqs.edificio_pasta import criterios_do_tqs

VA, VB = NS(id="a", b=0.20, pontos=[(0.0, 0.0), (3.90, 0.0)]), NS(id="b", b=0.20, pontos=[(4.0, 0.10), (4.0, 3.0)])
JA, JB = NS(id="a", b=0.20, pontos=[(0.0, 0.0), (4.0, 0.0)]), NS(id="b", b=0.20, pontos=[(4.0, 0.0), (4.0, 3.0)])


def test_no_estructo_o_canto_desenhado_liga():
    assert cr.POR_CHAVE["vigas_canto_desenhado_liga"].padrao == 1.0
    ((ponto, forma, _ponta),) = portico._encontros_de_vigas(VA, VB)
    assert forma == "L" and ponto == pytest.approx((4.0, 0.0))


def test_no_edificio_do_tqs_so_o_no_comum_liga():
    assert portico._encontros_de_vigas(VA, VB, canto_desenhado=False) == []
    assert [e[1] for e in portico._encontros_de_vigas(JA, JB, canto_desenhado=False)] == ["L"]


def test_a_leitura_da_pasta_do_tqs_desliga_o_canto(tmp_path):
    lidos = criterios_do_tqs(NS(pasta=tmp_path, criterios_modelo=None), NS(id="e"))
    assert [(c.valor, c.alvo) for c in lidos if c.chave == "vigas_canto_desenhado_liga"] == [(0.0, "e")]
