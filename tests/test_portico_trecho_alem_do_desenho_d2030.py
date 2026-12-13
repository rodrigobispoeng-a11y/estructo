"""D-2030 (VI.10b3o3, 11/12/2026): viga desenhada só até dentro de um pilar RETANGULAR deforma até a face menos 0,3·h,
sem passar do eixo do pilar, como no pilar poligonal (D-1554).

Conferido no .POR do TQS V26 da OBRA-2 (Cobertura, P1 19 × 94 com o lado de 94 em y, centro y = 26,367, face de baixo
26,367 − 0,47 = 25,897): a V135 (14 × 96) desenhada até y = 25,992 tem a barra 488 até 26,185 = 25,897 + 0,3 × 0,96,
ligada ao centro pela P1 (489); a V102 (h 0,50) entra pela face x = 11,624 do lado de 19 e vai até o eixo 11,529
(11,624 − 0,15 passaria do eixo). Ligações de viga em pilar casadas com o .POR a menos de 5 mm: OBRA-2 124 → 140 de
150, OBRA-1 136 → 146 de 149, OBRA-9 (TQS V22) 78 → 84 de 121.

Oráculo à mão (pilar 0,20 × 0,94 no centro (0; 0), lado de 0,94 em y, faces y = ±0,47 e x = ±0,10):
- VA (h 0,96) no x = 0, de y = −6 até y = −0,375 (desenhada dentro do pilar): face −0,47 + 0,288 = −0,182;
- VB (h 0,50) no y = 0,375, de x = 6 até x = 0,10 (desenhada até a face de 0,20): 0,10 − 0,15 passa do eixo → x = 0.
A regra é a da D-2043 (ponta dentro, `portico_trecho_rigido_ponta_dentro_retangular`) e da D-1968 (na face,
`portico_trecho_rigido_face_retangular`); com os dois critérios em 0, as duas param no ponto desenhado.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Pavimento
from estructo.modelo import elementos as el
from tests.test_portico_espacial import _pilar, _projeto


def _pontos(criterio=None):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.94, fund, fund)
    _pilar(ed, "P2", 0.0, -6.0, 0.20, 0.20, fund, fund)
    _pilar(ed, "P3", 6.0, 0.375, 0.20, 0.20, fund, fund)
    va = el.Viga("VA", b=0.14, h=0.96, pontos=[(0.0, -6.0), (0.0, -0.375)])
    vb = el.Viga("VB", b=0.19, h=0.50, pontos=[(6.0, 0.375), (0.10, 0.375)])
    cob.vigas += [va, vb]
    if criterio is not None:
        for chave in ("portico_trecho_rigido_ponta_dentro_retangular", "portico_trecho_rigido_face_retangular"):
            proj.criterios.append(Criterio(chave, criterio, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert [d.codigo for d in s.diagnosticos if d.gravidade == "erro"] == []
    offs = {o.id: o for o in s.offsets}
    no_p1 = {n for b in s.barras if any(o.elemento_id == p1.id for o in b.origem) for n in (b.no_i, b.no_j)}

    def ponto(v):
        (p,) = [offs[o].ponto_fisico for b in s.barras_de(v.id) for n, o in ((b.no_i, b.offset_i), (b.no_j, b.offset_j))
                if n in no_p1 and o and offs[o].motivo == "ligacao_viga_pilar"]
        return p[:2]
    return ponto(va), ponto(vb), s


def test_retangular_entra_ate_a_face_menos_03h_sem_passar_do_eixo():
    pa, pb, s = _pontos()
    assert pa == pytest.approx((0.0, -0.47 + 0.3 * 0.96))
    assert pb == pytest.approx((0.0, 0.375))
    assert {p.chave: p.valor for p in s.parametros}["portico_trecho_rigido_ponta_dentro_retangular"] == pytest.approx(1.0)


def test_criterio_zero_para_no_ponto_desenhado():
    pa, pb, _s = _pontos(0.0)
    assert pa == pytest.approx((0.0, -0.375))
    assert pb == pytest.approx((0.10, 0.375))
