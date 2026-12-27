"""D-3788 (26/12/2026, FOR0004M.GRE do TQS da EST-OP-VAOS, Tipo, nervurada Atex 610; dados só no material privado).

A primeira fôrma fica a 0,73 m do eixo da viga de borda: sobra uma faixa maciça de 0,41 m e a célula sem fôrma da ponta tem o centro 2,2 cm
FORA da face da viga (y = 0,122 com a face em 0,10). O .GRE do TQS não tem linha atravessando a faixa por ela (as x = 0,734, 1,342… que o
Estructo criava de y = 0 a 0,427), como já não tinha com o centro dentro da viga (D-2414).

Oráculo pela geometria, no caso da D-1941 (fôrmas C65, centros em 0,325 + 0,65k; faixa de baixo com o centro da célula em (1,625; 0,325)):
- V1 de 0,60: face em 0,30, o centro fica 2,5 cm fora da viga, com pouco mais da metade do vazio livre: sem a linha x = 1,625 na faixa;
- V1 de 0,20: face em 0,10, o centro fica 22,5 cm fora, com mais de 3/4 do vazio livre: a linha fica.
"""
import pytest

from tests.test_grelha_celula_borda_na_viga_d2414 import _com_v1_larga
from tests.test_grelha_nervurada_celulas_tqs_d1941 import _barras, _extensao

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo")   # o caso-base da D-1941


def test_centro_pouco_fora_da_viga_sem_linha():
    s = _com_v1_larga(b=0.60)
    assert s.erros == []
    x = _barras(s, "y", 1.625)
    assert not [b for b in x if b[0] < 0.6]
    assert _extensao([b for b in x if b[0] > 1.0]) == (1.30, 2.60)          # a célula de dentro não muda


def test_celula_quase_toda_livre_guarda_a_linha():
    s = _com_v1_larga(b=0.20)
    assert _extensao([b for b in _barras(s, "y", 1.625) if b[0] < 1.0]) == (0.0, 0.65)


def test_criterio_desligado_volta_a_linha():
    s = _com_v1_larga(("grelha_nervurada_celula_borda_sem_linha", 0.0), b=0.60)
    assert [b for b in _barras(s, "y", 1.625) if b[0] < 0.6]
