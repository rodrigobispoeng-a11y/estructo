"""D-3918 (VI.11j5, 26/12/2026): no Modelo VI o nó da viga que termina no pilar fica no apoio dela, e o braço rígido no pilar.

Oráculo do TQS V25: FOR0006MSE.GRE e FOR0001.POR da OBRA-6 (só no material privado): a V301 termina no P202 com o nó 380 no apoio
dela, a 3,5 cm do centro, e a P1 vai desse ponto ao nó do pilar com o vetor rígido do lado do pilar. A viga contínua segue com o
nó no centro (D-1938).

À mão, na montagem da D-3018 (pilar em (0; 0), viga de (0; 0,675) a (3; 0,675)): o nó sai de (0; 0) para (0; 0,675), a viga fica
sem offset, e a P1 ganha no pilar o vetor (0; 0,675). A ponta da viga e o eixo da P1 não mudam de lugar."""
import pytest

from estructo import criterios as cr
from estructo.analitico import modelo_vi as mv
from test_vi_face_no_apoio_da_viga_d3018 import Y_VIGA, _barra, _montagem


def _p1(m):
    return next(b for b in m.novas if b.id == "L")


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["portico_vi_no_da_viga_no_apoio"].padrao == 1.0


@pytest.mark.parametrize("termina", [False, True])
def test_no_vai_ao_apoio_e_o_braco_ao_pilar(termina):
    m, _novos = _montagem(viga_termina=termina)
    antes = m.ponta("C", _p1(m).offset_j)
    assert m.nos_centrais_no_apoio() == 1
    viga, p1 = m.barras[0], _p1(m)
    assert m.xyz("C") == pytest.approx((0.0, Y_VIGA, 0.0))
    assert viga.offset_i is None and viga.offset_j is None
    assert m.offsets[p1.offset_i].vetor == pytest.approx((0.0, Y_VIGA, 0.0))
    fim = m.ponta("C", p1.offset_j)
    assert fim == pytest.approx((antes[0], antes[1] + Y_VIGA, antes[2]))
    assert m.offsets[p1.offset_j].ponto_fisico == pytest.approx(fim)


def test_desnivel_continua_na_viga():
    m, _novos = _montagem()
    m.offsets["ov"] = mv.replace(m.offsets["ov"], vetor=(0.0, Y_VIGA, -0.20))
    m.nos_centrais_no_apoio()
    assert m.offsets[m.barras[0].offset_i].vetor == pytest.approx((0.0, 0.0, -0.20))
    assert m.offsets[_p1(m).offset_i].vetor == pytest.approx((0.0, Y_VIGA, 0.0))


def test_viga_continua_fica_com_o_no_no_centro():
    m, _novos = _montagem()
    m.barras.append(_barra("V2", "portico", "Q", "C", None, "ov"))
    assert m.nos_centrais_no_apoio() == 0
    assert m.xyz("C") == (0.0, 0.0, 0.0) and _p1(m).offset_i is None and m.barras[0].offset_i == "ov"


def test_viga_com_o_eixo_no_centro_nao_muda():
    m, _novos = _montagem()
    m.offsets["ov"] = mv.replace(m.offsets["ov"], vetor=(0.0, 0.0, 0.0))
    assert m.nos_centrais_no_apoio() == 0
