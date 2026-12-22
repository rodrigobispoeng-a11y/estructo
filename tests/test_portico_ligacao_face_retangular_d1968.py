"""D-1968 (11/12/2026, OBRA-4): a viga desenhada até a face de um pilar RETANGULAR também começa o trecho deformável na
face menos 0,3·h (`portico_trecho_rigido_fracao_h`), entrando no pilar além do ponto desenhado, sem passar do eixo do
pilar: a regra da D-1554, que valia só no pilar poligonal.

Oráculo: o pórtico do TQS V26 da OBRA-4 (ESPACIAL/FOR0001.POR, pasta privada). P13 28 × 150 (150 em y, faces em
y = 46,33 e 47,83): a V523 (19/50) desenhada a partir da face y = 47,83 começa a barra deformável em 47,68 = 47,83 − 0,15
(0,3 × 0,50); o Estructo parava na face. Nas 666 pontas de viga da torre (z ≥ 12 m) o Estructo passa de 98 a 3 pontas
a mais de 5 cm das do .POR.

Oráculo à mão: P1 (0; 0) 30 (x) × 100 (y), faces em y = ±0,50; P2 (0; 6) 30 × 30. V1 (h 0,50) desenhada de (0; 0,50),
a face do P1, até (0; 6): ponta no P1 em y = 0,50 − 0,3 × 0,50 = 0,35. Regra antiga (0): fica no ponto desenhado, 0,50.
Fração 0,1: 0,50 − 0,05 = 0,45.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Pavimento
from estructo.modelo import elementos as el
from tests.test_portico_espacial import _pilar, _projeto


def _ponta_no_p1(regra=None, fracao=None):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.0, 0.0, 0.30, 1.00, fund, fund)
    _pilar(ed, "P2", 0.0, 6.0, 0.30, 0.30, fund, fund)
    v1 = el.Viga("V1", b=0.19, h=0.50, pontos=[(0.0, 0.50), (0.0, 6.0)])
    cob.vigas.append(v1)
    for chave, valor in (("portico_trecho_rigido_face_retangular", regra), ("portico_trecho_rigido_fracao_h", fracao)):
        if valor is not None:
            proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert [d.codigo for d in s.diagnosticos if d.gravidade == "erro"] == []
    offs = {o.id: o for o in s.offsets}
    no_p1 = {n for b in s.barras if any(o.elemento_id == p1.id for o in b.origem) for n in (b.no_i, b.no_j)}
    (p,) = [offs[o].ponto_fisico for b in s.barras_de(v1.id) for n, o in ((b.no_i, b.offset_i), (b.no_j, b.offset_j))
            if n in no_p1 and o and offs[o].motivo == "ligacao_viga_pilar"]
    return p[:2]


def test_viga_na_face_do_retangular_entra_03h():
    assert _ponta_no_p1() == pytest.approx((0.0, 0.35))


def test_regra_antiga_fica_no_ponto_desenhado():
    assert _ponta_no_p1(regra=0.0) == pytest.approx((0.0, 0.50))


def test_fracao_dos_criterios():
    assert _ponta_no_p1(fracao=0.1) == pytest.approx((0.0, 0.45))
