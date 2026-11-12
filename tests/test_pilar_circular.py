"""K.2e1 (pedido de 11/11/2026 22h07, "continue no K.2e"): pilar circular. O diâmetro é o b do lance (o h não vale).

Oráculos à mão, d = 0,40 m:
- A = π·d²/4 = π·0,04 = 0,1256637 m²;
- I = π·d⁴/64 = π·0,0256/64 = 1,256637e-3 m⁴ (nos dois eixos, Iyz = 0);
- J = π·d⁴/32 = 2,513274e-3 m⁴ (exata para o círculo; Timoshenko & Goodier, Theory of Elasticity, 3.ª ed., torção do
  eixo circular).
Contorno em planta: polígono regular de N lados com a área do círculo (D-81): a área é a mesma A acima e todos os
vértices ficam à mesma distância do centro."""
from __future__ import annotations

import math

import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import contorno_do_pilar
from estructo.modelo import Pavimento
from estructo.modelo import elementos as el
from tests.test_portico_espacial import _pilar, _projeto

D = 0.40
A = math.pi * D ** 2 / 4
I = math.pi * D ** 4 / 64
J = math.pi * D ** 4 / 32


def _ed_circular(insercao="Centro"):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P1", 1.0, 2.0, D, 0.90, fund, fund, forma="Circular", insercao=insercao)   # h = 0,90 não vale
    return proj, ed, p


def test_contorno_do_pilar_circular():
    _proj, ed, p = _ed_circular()
    poli = contorno_do_pilar(p, p.lances[0])
    assert len(poli) >= 32
    assert abs(pg.area_assinada(list(poli))) == pytest.approx(A, rel=1e-12)
    assert pg.centroide(list(poli)) == pytest.approx((1.0, 2.0), abs=1e-12)
    raios = {round(math.dist(q, (1.0, 2.0)), 12) for q in poli}
    assert len(raios) == 1 and D / 2 < raios.pop() < D / 2 * 1.01      # pouco maior que o raio (mesma área)


def test_insercao_no_canto_encosta_o_circulo_nas_retas_do_canto():
    """Inserção no canto: o centro fica a d/2 do ponto em x e em y, como o quadrado d × d circunscrito."""
    _proj, ed, p = _ed_circular()
    centro = el.INSERCOES_PILAR[1]
    p.insercao = centro
    from estructo.geometria.solidos import retangulo_pilar
    quadrado = retangulo_pilar(p.x, p.y, D, D, 0.0, centro)
    esperado = pg.centroide(list(quadrado))
    assert pg.centroide(list(contorno_do_pilar(p, p.lances[0]))) == pytest.approx(esperado, abs=1e-12)


def test_portico_usa_a_secao_circular_exata():
    from estructo.analitico import portico
    proj, ed, p = _ed_circular()
    s = portico.gerar(proj, ed)
    assert not any(d.codigo == "K2-SECAO" for d in s.erros)
    (b,) = s.barras_de(p.id)
    sec = next(x for x in s.secoes if x.id == b.secao_id)
    assert sec.forma == "Circular" and not sec.j_aproximado
    assert (sec.area, sec.iy, sec.iz, sec.iyz, sec.j) == pytest.approx((A, I, I, 0.0, J), rel=1e-12, abs=1e-15)
    assert (s.no(b.no_i).x, s.no(b.no_i).y) == pytest.approx((1.0, 2.0), abs=1e-12)


def test_titulo_da_planta_mostra_o_diametro():
    from estructo import planta as pl
    _proj, ed, p = _ed_circular()
    fig = next(f for f in pl._figuras_pilares(ed, ed.pavimentos[0]) if f.elemento_id == p.id)
    assert fig.dimensao == "Ø40"


def test_em_l_sem_contorno_continua_recusado():
    from estructo.analitico import portico
    proj, ed, p = _ed_circular()
    p.forma = "Em L"
    assert "K2-SECAO" in {d.codigo for d in portico.gerar(proj, ed).erros}


def test_painel_poligonal_para_circular_sai_do_poligono():
    from estructo_ui.janelas.elementos import AtributosPilar
    _proj, ed, p = _ed_circular()
    p.forma = "Poligonal"
    for lc in p.lances:
        lc.poligono = [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)]
    a = AtributosPilar(ed, p, ed.pavimentos[0].id)
    a["forma"] = "Circular"
    assert p.forma == "Circular" and all(lc.poligono is None for lc in p.lances)
    assert len(contorno_do_pilar(p, p.lances[0])) >= 32
