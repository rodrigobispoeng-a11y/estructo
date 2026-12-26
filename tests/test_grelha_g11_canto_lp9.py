"""LP.9 (D-1272, estende a D-504): apoio G11 com a laje rente à face do pilar e a linha da malha na face LATERAL: a
barra corre sobre a face e TERMINA no canto do pilar (o P8 do EST-LAJE-PROT travava a grelha com K3-G11-SEM-REGRA).

Oráculo à mão (a mola da D-186 com a corda medida ao longo da face, como no item 2 de test_laje_lisa_sem_viga):
laje maciça h = 20 cm, rente à face de cima dos pilares da fila y = 5 (faces em y = 5,1); P6 20 × 20 centrado em
(12; 5), a linha da malha em x = 11,9 (face esquerda) chega ao canto (11,9; 5,1). A barra vem de baixo (t = (0, +1))
e a face fica ATRÁS do nó: corda d = mín(0,20; 1,5·0,20 = 0,30) = 0,20 m, para −y.
- RX,RX / UZ,UZ = (d²/3)·(g_z/g_rot) + d²/4 = 7·d²/12 = 0,023333 m² (só o lance de baixo, divisores 4 e 4);
- o meio do trecho rígido fica d/2 = 0,10 m abaixo do canto: UZ,RX / UZ,UZ = r_y = −0,10 m.
"""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.analitico import grelha as gr
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_fatia_laje_nervurada import _pilar, _retangulo


def caso():
    ed = Edificio("Canto", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    k = 1
    for j in range(2):
        for i in range(3):
            _pilar(ed, f"P{k}", i * 6.0, j * 5.0, fund, fund)
            k += 1
    laje = el.Laje("L1", tipo="Maciça", contorno=_retangulo(-0.5, -0.5, 12.5, 5.1), espessura=0.20)
    laje.cargas.append(el.CargaAplicada(valor=3.0, descricao="revestimento"))
    cob.lajes.append(laje)
    return proj, ed, cob


@pytest.mark.usefixtures("bordo_livre_antes_d2739")    # a linha sobre a face passava até o canto de cima
def test_barra_sobre_a_face_ate_o_canto_do_pilar():
    proj, ed, cob = caso()
    s = gr.gerar(proj, ed, cob.id)
    assert not [d for d in s.diagnosticos if d.codigo == "K3-G11-SEM-REGRA"]
    p6 = next(p for p in ed.pilares if p.nome == "P6")
    rot = cr.POR_CHAVE["grelha_g11_divisor_rotacao"].padrao
    gz = cr.POR_CHAVE["grelha_g11_divisor_z"].padrao
    d = 0.20
    achou = False
    for v in s.vinculos:
        if v.origem[0].elemento_id != p6.id or v.mola_regra is None:
            continue
        no = next(n for n in s.nos if n.id == v.no)
        if (round(no.x, 3), round(no.y, 3)) != (11.9, 5.1):
            continue
        k = {(a, b): kk for a, b, kk in v.mola_regra.coeficientes}
        assert k[("RX", "RX")] / k[("UZ", "UZ")] == pytest.approx(d * d / 3.0 * gz / rot + d * d / 4.0)
        assert k[("UZ", "RX")] / k[("UZ", "UZ")] == pytest.approx(-d / 2.0)
        achou = True
    assert achou
