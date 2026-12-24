"""VI.11e3k (D-2612): VRd1 da nervura de borda com a largura maciça até a viga, como o TQS (FOR0003.FAT do EST-OP-LAJES, sem faixas)."""
from __future__ import annotations

import pytest

from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from estructo.lajes.painel import Apoio, Painel
from estructo.modelo import Criterio
from estructo.modelo.elementos import NervuraLaje, VazioLaje
from estructo.modelo.formas_nervura import FormaNervura
from tools.obra_padrao_lajes_tqs import projeto_lajes


@pytest.fixture(scope="module")
def lajes():
    proj = projeto_lajes()
    ed = proj.edificios[0]
    # D-2640: a conta à mão é a da nervura junto da viga em T, com 2 ø 8
    proj.criterios.append(Criterio("lajes_nervurada_borda_retangular", False, "edifício", ed.id))
    r = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()
    nervuras = {x.nome: x.nervura for x in ed.pavimentos[1].lajes}
    return {lp.nome: (lp, nervuras[lp.nome]) for lp in r if lp.nervurada is not None}


def test_vrd1_da_borda_a_mao(lajes):
    """L1, nervura x de baixo: face da viga em 0,075; cubeta de 48,45 cm embaixo, centro em 0,6715: 0,6715 − 0,24225 − 0,075 =
    0,35425 m. fck 30: fctd = 0,21·30^(2/3)/1,4 = 1,4482 MPa; τRd = 0,3621 MPa; d = 0,2710 m: k = 1,329; 2 ø 8 = 1,005 cm²:
    ρ1 = 0,001047; VRd1 = 362,1·1,329·(1,2 + 0,0419)·0,35425·0,2710 = 57,37 kN. Na nervura de 12,5 cm eram 21,5 kN."""
    n = lajes["L1"][0].nervurada.nervuras["x"][0]
    assert n.b_cortante == pytest.approx(0.35425, abs=1e-4) and n.vrd1 == pytest.approx(57.37, rel=1e-3)
    assert 21.5 < n.v < n.vrd1 and n.ok and not n.estribos


def test_sem_estribo_como_o_fat_do_tqs(lajes):
    assert len(lajes) == 6                                             # a L5, com furo, desde a D-2616
    for lp, _n in lajes.values():
        assert not [e for d in "xy" for n in lp.nervurada.nervuras[d] for e in n.estribos], lp.nome


def test_so_a_borda_tem_a_largura_macica(lajes):
    lp, n = lajes["L1"]
    eixos = [x.coord for x in lp.nervurada.nervuras["x"]]
    larg = [nv.largura_macica_na_borda(n, lp.painel, "x", c) for c in eixos]
    assert larg[0] == pytest.approx(0.35425, abs=1e-4) and larg[-1] == pytest.approx(0.35425, abs=1e-4) and not any(larg[1:-1])


# laje de 5 × 5 m entre eixos, vigas de 15 cm (faces em 0,075 e 4,925)
PAINEL = Painel("l", "L", 0, 0, 5, 5, 0.30, {q: Apoio(q, "v", "V", 0.15, 0.03) for q in ("x0", "x1", "y0", "y1")})
# vazio entre as nervuras que correm em x: 48 cm (medido em y); entre as que correm em y: 78 cm (medido em x)
RETANGULAR = FormaNervura("r", "", "bidirecional", 0.25, 0.60, 0.48, 0.42, 0.90, 0.78, 0.72)
UNI = FormaNervura("u", "", "unidirecional", 0.25, 0.60, 0.48, 0.48, comprimento=0.6)


def _nervura(forma, angulo, px, py, x0, y0):
    return NervuraLaje(forma, 0.05, angulo, 0.0, [VazioLaje((x0 + i * px, y0 + j * py)) for i in range(4) for j in range(4)])


@pytest.mark.parametrize("angulo,passo,centro,em_x,em_y", [
    (0, (0.9, 0.6), (0.8, 0.7), 0.7 - 0.24 - 0.075, 0.8 - 0.39 - 0.075),
    (90, (0.6, 0.9), (0.7, 0.8), 0.8 - 0.39 - 0.075, 0.7 - 0.24 - 0.075)])
def test_cubeta_retangular_nas_duas_posicoes(angulo, passo, centro, em_x, em_y):
    n = _nervura(RETANGULAR, angulo, *passo, *centro)
    assert nv.largura_macica_na_borda(n, PAINEL, "x", 0.30) == pytest.approx(em_x)
    assert nv.largura_macica_na_borda(n, PAINEL, "y", 0.30) == pytest.approx(em_y)


def test_unidirecional_fica_com_a_nervura():
    n = _nervura(UNI, 0, 0.6, 0.6, 0.7, 0.7)
    assert nv.largura_macica_na_borda(n, PAINEL, "x", 0.30) == nv.largura_macica_na_borda(n, PAINEL, "y", 0.30) == 0.0


def test_face_real_da_viga_e_aberturas_descontam():
    """V de baixo com a face em 0,175 (excêntrica): 0,46 − 0,175 = 0,285. A viga perpendicular da ponta não conta. Furo de y = 0,10 a
    0,20: sobra de 0,20 a 0,46, mas a borda já não chega à viga: 0 (fica a nervura)."""
    n = _nervura(RETANGULAR, 0, 0.9, 0.6, 0.8, 0.7)
    baixo = [(-0.1, 0.025), (5.1, 0.025), (5.1, 0.175), (-0.1, 0.175)]
    ponta = [(-0.075, -0.1), (0.075, -0.1), (0.075, 5.1), (-0.075, 5.1)]
    assert nv.largura_macica_na_borda(n, PAINEL, "x", 0.30, [baixo, ponta]) == pytest.approx(0.285)
    furo = [(1, 0.1), (2, 0.1), (2, 0.2), (1, 0.2)]
    assert nv.largura_macica_na_borda(n, PAINEL, "x", 0.30, [ponta], [furo]) == 0.0


def test_v_acima_da_faixa_continua_com_os_estribos_da_nervura():
    """Cargas × 5: V da borda passa também do VRd1 da faixa maciça; volta a valer a nervura, com estribos."""
    proj = projeto_lajes()
    ed = proj.edificios[0]
    for laje in ed.pavimentos[1].lajes:
        for c in laje.cargas:
            c.valor *= 5
    lps = [lp for lp in pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values() if lp.nervurada is not None]
    altas = [n for lp in lps for d in "xy" for n in lp.nervurada.nervuras[d] if n.v > n.vrd1]
    assert altas and all(n.estribos and not n.b_cortante for n in altas)
