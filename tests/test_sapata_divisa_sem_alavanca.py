"""Sapata isolada de divisa sem viga alavanca: pilar com a face rente à borda da sapata (20/11/2026).

Oráculo manual. Pilar P1 de 50 × 20 cm (x × y) centrado em (0, 0); sapata de x = −0,25 a 0,80 m e y = ±0,70 m,
h = 30 cm. No sistema da sapata (centro em x = 0,275 m), B = 1,05 m, o pilar vai de −0,525 a −0,025 m:
- lado da divisa: balanço c = 0 (face do pilar na borda); lado oposto: c = 0,525 − 0,025 = 0,550 m;
- S1 do CEB-70 a 0,15·a_p para dentro da face com balanço: −0,275 + 0,25 − 0,15 × 0,50 = −0,100 m;
- a ancoragem conta no lado com balanço (c = 0,550 m); do lado da divisa não há balanço a ancorar.
Antes, o lado sem balanço entrava com c = 0: d = min(d, 1,5·c) = 0 e a malha em x ficava sem arranjo.
"""
import pytest
from test_fatia_pilar_2 import caso

from estructo.fundacoes.sapatas import processamento as ps
from estructo.modelo import Criterio

pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430",
                                      "fundacoes_materiais_classe_antes_d2430")   # D-2430: C30/CA-50 da classe


def _processar():
    proj, ed = caso()
    # D-1662: a sapata foi dimensionada com os momentos do pórtico com a viga no centroide (base do pilar 4,6 kN·m;
    # com o eixo no plano do piso, 6,9 e o solo não passa); o teste confere a S1 e a ancoragem, não o pórtico
    proj.criterios.insert(0, Criterio("portico_viga_no_plano_do_piso", 0.0, "edifício", ed.id))
    for pav in ed.pavimentos[1:]:
        for v in pav.vigas:
            v.cargas[0].valor = 15.0
    s1 = ed.pavimentos[0].sapatas[0]
    s1.contorno = [(-0.25, -0.7), (0.8, -0.7), (0.8, 0.7), (-0.25, 0.7)]
    s1.altura = s1.altura_borda = 0.3
    s1.profundidade = 0.6
    s1.tensao_admissivel = 300.0
    ed.pavimentos[0].sapatas = [s1]
    return ps.processar(proj, ed).ordenadas()[0]


def test_divisa_sem_alavanca_secao_s1_e_ancoragem_no_lado_com_balanco():
    x = _processar()
    m = x.resultado.motor
    notas = [r["design"]["armaduras"]["inferior_x"]["nota"] for r in m["analise"]["results"] if r.get("design")]
    assert notas and all(n.startswith("S1 em x = -0.100 m") for n in notas)
    chk = {(c, item): (a, d) for c, item, _e, a, d, _f in m["verificacoes"]}
    assert chk[("ELU1", "Flexão e armaduras")][0] is True
    anc_ok, anc = chk[("ELU1", "Ancoragem das armaduras")]
    assert anc_ok is True and "c = 0.550 m" in anc
    assert x.ok and x.armadura["falhas"] == []
