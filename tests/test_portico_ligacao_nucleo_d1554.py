"""D-1554: viga desenhada até a face (ou pouco dentro) de um pilar poligonal (núcleo em U/L): o trecho deformável vai
até a face menos 0,3·h (`portico_trecho_rigido_fracao_h`), entrando no pilar além do ponto desenhado, sem passar do
eixo da parede em que a viga entra.

Conferido no .POR do TQS V26 da OBRA-4 (núcleos P8/P9, 05-TIPO_03): V409 (h = 1,00, colinear com a aba, desenhada até a
ponta x = 23,358) começa em 23,058 = 23,358 − 0,30; V411 (h = 0,60, perpendicular à alma 22,558..22,788, desenhada até
22,743) começa no eixo da alma, 22,673 (a face menos 0,18 daria 22,608, além do eixo).

Oráculo à mão no U do D-1421 (alma x 1,95..2,20, eixo 2,075; aba de cima y 4,11..4,36, eixo 4,235, ponta em x = 0):
- VC (h 0,60) no y = 2,00, desenhada de x 2,15 (dentro da alma) a 6,00: face 2,20 − 0,18 = 2,02 passa do eixo → 2,075;
- VD (h 0,60) no y = 4,235, colinear com a aba, desenhada da ponta x = 0 até −4,00: 0 + 0,18 → x = 0,18 (o meio da
  corda dentro do U, x = 1,10, não limita).
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Pavimento
from estructo.modelo import elementos as el
from tests.test_portico_espacial import _pilar, _pilar_poligonal, _projeto
from tests.test_portico_pilar_u_duas_abas_d1421 import U


def _pontos(fracao=None):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    p1 = _pilar_poligonal(ed, "P1", 0.0, 0.0, U, fund, fund)
    _pilar(ed, "P3", 6.0, 2.0, 0.20, 0.20, fund, fund)
    _pilar(ed, "P4", -4.0, 4.235, 0.20, 0.20, fund, fund)
    vc = el.Viga("VC", b=0.19, h=0.60, pontos=[(2.15, 2.0), (6.0, 2.0)])
    vd = el.Viga("VD", b=0.19, h=0.60, pontos=[(0.0, 4.235), (-4.0, 4.235)])
    cob.vigas += [vc, vd]
    if fracao is not None:
        from estructo.modelo import Criterio
        proj.criterios.append(Criterio("portico_trecho_rigido_fracao_h", fracao, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert [d.codigo for d in s.diagnosticos if d.gravidade == "erro"] == []
    offs = {o.id: o for o in s.offsets}
    no_p1 = {n for b in s.barras if any(o.elemento_id == p1.id for o in b.origem) for n in (b.no_i, b.no_j)}

    def ponto(v):
        (p,) = [offs[o].ponto_fisico for b in s.barras_de(v.id) for n, o in ((b.no_i, b.offset_i), (b.no_j, b.offset_j))
                if n in no_p1 and o and offs[o].motivo == "ligacao_viga_pilar"]
        return p[:2]
    return ponto(vc), ponto(vd)


def test_perpendicular_para_no_eixo_da_parede_e_colinear_entra_03h():
    pc, pd = _pontos()
    assert pc == pytest.approx((2.075, 2.0))
    assert pd == pytest.approx((0.18, 4.235))


def test_fracao_pequena_nao_chega_ao_eixo():
    # fração 0,1: VC 2,20 − 0,06 = 2,14 (antes do ponto desenhado 2,15, fica 2,14); VD 0,06
    pc, pd = _pontos(0.1)
    assert pc == pytest.approx((2.14, 2.0))
    assert pd == pytest.approx((0.06, 4.235))
