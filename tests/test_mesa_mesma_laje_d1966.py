"""D-1966 (VI.10d8f, OBRA-4, FOR0001.POR do TQS V26 em Modelo IV): a viga com a MESMA laje dos dois lados (viga que
corre por dentro de uma laje, sem a dividir) sai retangular no pórtico do TQS: V514, V522 e V523 em todos os pisos
tipo e 7 vigas a 6,43 m, sem nenhuma viga assim com mesa. Critério `portico_mesa_mesma_laje_retangular`, padrão 1.

Caso de teste: viga 15 × 50 de 5 m (y = 0) e uma laje maciça de 12 cm de y = −3 a y = 3 que a envolve. Esperado:
I = 0,15·0,5³/12 = 0,0015625 (retangular) com o aviso K2-MESA-MESMA-LAJE. Contraprova: duas lajes, uma de cada lado
(L1 de y = 0 a 3 e L2 de y = −3 a 0), mesa dos dois lados (b = 0,1·a = 0,50 cada); e com o critério desligado a laje
única também dá mesa dos dois lados."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_portico_espacial import _portico_simples, _secao


def _caso(contornos, criterio=None):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    for k, c in enumerate(contornos):
        ed.pavimentos[1].lajes.append(el.Laje(f"L{k + 1}", contorno=c, espessura=0.12))
    if criterio is not None:
        proj.criterios.append(Criterio("portico_mesa_mesma_laje_retangular", criterio, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    return s, _secao(s, bv)


UMA = [[(0.0, -3.0), (5.0, -3.0), (5.0, 3.0), (0.0, 3.0)]]
DUAS = [[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)], [(0.0, -3.0), (5.0, -3.0), (5.0, 0.0), (0.0, 0.0)]]


def test_viga_dentro_da_mesma_laje_fica_retangular():
    s, sec = _caso(UMA)
    assert sec.forma != "T"
    assert sec.iy == pytest.approx(0.15 * 0.5 ** 3 / 12, rel=1e-12)
    assert "K2-MESA-MESMA-LAJE" in {d.codigo for d in s.diagnosticos}


def test_lajes_diferentes_dos_dois_lados_dao_mesa():
    _s, sec = _caso(DUAS)
    dims = dict(sec.dimensoes)
    assert sec.forma == "T"
    assert (dims["b_esq"], dims["b_dir"]) == pytest.approx((0.50, 0.50))


def test_criterio_desligado_da_mesa_na_mesma_laje():
    _s, sec = _caso(UMA, criterio=0.0)
    dims = dict(sec.dimensoes)
    assert (dims["b_esq"], dims["b_dir"]) == pytest.approx((0.50, 0.50))


def test_viga_no_contorno_da_laje_que_da_a_volta_tem_as_duas_abas():
    """D-3910 (FOR0001.POR e FOR0005M.GRE da OBRA-6, V208: bf 0,66 com a L201 dos dois lados; V210, que a atravessa, retangular): a laje
    única passa em volta da ponta da viga e o contorno dela vem e volta pelo eixo. À mão: b = 0,1·a = 0,50 de cada lado."""
    volta = [(-1.0, -3.0), (6.0, -3.0), (6.0, 3.0), (-1.0, 3.0), (-1.0, 0.0), (5.0, 0.0), (-1.0, 0.0)]
    _s, sec = _caso([volta])
    dims = dict(sec.dimensoes)
    assert (dims["b_esq"], dims["b_dir"]) == pytest.approx((0.50, 0.50))
