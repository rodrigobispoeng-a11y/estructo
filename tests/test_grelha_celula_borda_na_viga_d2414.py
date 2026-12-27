"""D-2414 (20/12/2026, FOR0004M.GRE do TQS da obra-padrão, Piso 2, laje L9 Atex; dados só no material privado).

Com as células sem fôrma como o TQS (D-1941, `grelha_nervurada_celulas_tqs`), a fileira de ponta sem fôrma junto da viga
de borda da L9 tem o centro das «células» em y = 0,062 e x = 15,062, 1,3 cm DENTRO da face das vigas de borda (0,075 e
15,075). O .GRE do TQS não tem linha atravessando essa faixa (nem x = 15,671, 16,281… de y = 0 a 0,367, nem
y = 0,671, 1,281… de x = 15,0 a 15,367): só a linha da faixa maciça (x = 15,261) e as nervuras. O Estructo criava as
linhas e a obra-padrão caía de 1596 para 1554 esforços na meta com o critério ligado. Na OBRA-8 (D-1941) a célula da
faixa de borda com o centro FORA da viga dá a linha (x = 28,186); a coluna de células de dentro que corre na viga
(V325, D-2121) também. Critério `grelha_nervurada_celula_borda_sem_linha` (1, como o TQS; 0 cria a linha).

Caso montado à mão (oráculo pela geometria): a laje do teste da D-1941 (vigas no contorno 0 ≤ x ≤ 3,90,
0 ≤ y ≤ 2,60; fôrmas C65 com centros em 0,325 + 0,65k; a coluna x = 1,625 tem fôrma em y = 0,975 e a célula da faixa
de borda de baixo em (1,625; 0,325)), com a V1 de 0,70 (face y = 0,35): o centro 0,325 da célula de borda cai dentro
da V1. Sem a linha x = 1,625 abaixo da fôrma (y < 0,65); a de cima (1,30 a 2,60, célula de dentro) fica. Com a V1 de
0,20 (face 0,10, teste da D-1941) a linha de baixo fica; com o critério desligado também.

A linha da faixa maciça de borda ao lado dessas células também segue o retângulo da faixa: na L9 a y = 0,261 e a
x = 19,739 são a seção 23 do .GRE (retângulo 0,372 × 0,30), e com as células o Estructo dava a T da nervura. No caso
montado, a linha da faixa de baixo (entre a face da V1, 0,35, e a primeira fileira de fôrmas) fica em y = 0,5175:
retangular com o critério, T da nervura sem ele.
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from tests.test_grelha_nervurada_celulas_tqs_d1941 import _barras, _caso, _extensao
from tests.test_grelha_pavimento import _gerar

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo")   # o caso-base da D-1941


def _com_v1_larga(*criterios, b=0.70):
    proj, ed, cob = _caso(True)
    next(v for v in cob.vigas if v.nome == "V1").b = b
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in criterios]
    return _gerar(proj, ed, cob)


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_nervurada_celula_borda_sem_linha"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_celula_de_borda_dentro_da_viga_sem_linha():
    s = _com_v1_larga()
    assert s.erros == []
    x = _barras(s, "y", 1.625)
    assert not [b for b in x if b[0] < 0.6]
    assert _extensao([b for b in x if b[0] > 1.0]) == (1.30, 2.60)


def test_celula_de_borda_fora_da_viga_guarda_a_linha():
    # com a D-3896 desligada: a cubeta de 0,475 não cabe entre a face (0,10) e a nervura, e no TQS só a que cabe dá linha
    s = _com_v1_larga(("grelha_nervurada_celula_inteira_na_borda", 0.0), b=0.20)
    assert _extensao([b for b in _barras(s, "y", 1.625) if b[0] < 1.0]) == (0.0, 0.65)


def test_com_o_criterio_desligado_a_linha_fica():
    s = _com_v1_larga(("grelha_nervurada_celula_borda_sem_linha", 0.0))
    assert [b for b in _barras(s, "y", 1.625) if b[0] < 0.6]


@pytest.mark.usefixtures("malha_da_nervurada_antes_d2995")
def test_faixa_de_borda_ao_lado_da_celula_retangular():
    ligado = _barras(_com_v1_larga(), "x", 0.5175)
    assert ligado and all(b[3] == "Retangular" for b in ligado)
    desligado = _barras(_com_v1_larga(("grelha_nervurada_celula_borda_sem_linha", 0.0)), "x", 0.5175)
    assert desligado and all(b[3] == "T_nervura" for b in desligado)
