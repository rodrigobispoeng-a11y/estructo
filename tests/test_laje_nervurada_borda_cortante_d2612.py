"""VI.11e3k (D-2612): VRd1 da nervura de borda com a largura maciça até a viga, como o TQS (FOR0003.FAT do EST-OP-LAJES, sem faixas)."""
from __future__ import annotations

import pytest

from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from tools.obra_padrao_lajes_tqs import projeto_lajes


@pytest.fixture(scope="module")
def lajes():
    proj = projeto_lajes()
    ed = proj.edificios[0]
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
    assert len(lajes) == 5
    for lp, _n in lajes.values():
        assert not [e for d in "xy" for n in lp.nervurada.nervuras[d] for e in n.estribos], lp.nome


def test_so_a_borda_tem_a_largura_macica_e_o_furo_desconta(lajes):
    lp, n = lajes["L1"]
    p = lp.painel
    eixos = [x.coord for x in lp.nervurada.nervuras["x"]]
    larg = [nv.largura_macica_na_borda(n, p, "x", c) for c in eixos]
    assert larg[0] == pytest.approx(0.35425, abs=1e-4) == pytest.approx(larg[-1], abs=1e-4) and not any(larg[1:-1])
    # furo de y = 0,10 a 0,30: a nervura de borda (0,367) fica entre ele e a cubeta, sem faixa maciça até a viga
    assert nv.largura_macica_na_borda(n, p, "x", eixos[0], [[(1, 0.1), (2, 0.1), (2, 0.3), (1, 0.3)]]) == 0.0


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
