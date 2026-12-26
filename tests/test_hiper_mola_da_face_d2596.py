"""D-2596 (VI.11b2c6): a barra de até 1 cm da face do pilar, paralela a X, sem o P·e da RPU importada, como no TQS.

Lido do TQS (só leitura, «ENGAST» dos FOR000nM.GRE da EST-OP-PROTENDIDAS): na 19V a barra de 7,74 a 7,75, a de 8,25 a 8,26 e a de
15,74 a 15,75 têm zero e a de 16,25 a 16,26 tem o P·e; na 5VI, a de 7,79 a 7,80 tem zero e as de 8,20, 15,79 e 16,20 têm o
P·e. As paralelas a Y (7,19; 7,49; 7,69; 8,30; 8,50; 8,80) têm todas."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl


def _rpu(importada=True):
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 8.0), (24.0, 8.0)], largura=2.0, hiperestatico_calculado=True,
                                   numero_cabos=3)
    r.hiperestatico = {"s": [0.0, 24.0], "m1": [-10.0, -10.0], "por_inercia": True}
    if importada:
        r.forca_tqs = {"p": 200.0, "x": [0.0, 24.0], "pinf": [200.0, 200.0]}
        r.forca_tqs["assinatura"] = pl.assinatura_da_forca(r)
    return r


@pytest.mark.parametrize("a, c, tem_pe", [
    (7.74, 7.75, False), (8.25, 8.26, False), (15.74, 15.75, False), (16.25, 16.26, True),      # 19V
    (7.79, 7.80, False), (8.20, 8.21, True), (15.79, 15.80, True), (16.20, 16.21, True),        # 5VI
    (7.75, 8.05, True),                                                                         # barra comum
])
def test_barra_de_1_cm_em_x_como_lido_no_tqs(a, c, tem_pe):
    assert hp._sem_pe_como_tqs(_rpu(), (a, 8.0), (c, 8.0)) is not tem_pe
    assert hp._sem_pe_como_tqs(_rpu(), (c, 8.0), (a, 8.0)) is not tem_pe                        # o sentido não muda
    assert not hp._sem_pe_como_tqs(_rpu(importada=False), (a, 8.0), (c, 8.0))                   # RPU do Estructo


@pytest.mark.parametrize("y", [7.19, 7.49, 7.69, 8.30, 8.50, 8.80, 7.665, 8.325])
def test_barra_de_1_cm_em_y_sempre_com_pe(y):
    assert not hp._sem_pe_como_tqs(_rpu(), (8.05, y), (8.05, round(y + 0.01, 3)))


@pytest.mark.parametrize("importada", [True, False])
def test_so_a_mola_perde_o_momento(importada):
    """Uma linha só na faixa: M = −10 × 2,00 = −20 kN·m em toda barra, menos na mola de 7,74 a 7,75 da RPU importada."""
    xs = (7.35, 7.74, 7.75, 8.05)
    nos = [NS(id=i, x=x, y=8.0, z=0.0) for i, x in enumerate(xs)]
    barras = [NS(id=i, tipo="grelha_laje", no_i=i, no_j=i + 1, offset_i=None, offset_j=None, secao_id="SL",
                 largura_tributaria=0.35, origem=(NS(elemento_id="LAJE", ocorrencia=0),)) for i in range(3)]
    sec = NS(id="SL", forma="Retangular", iy=0.35 * 0.2 ** 3 / 12, dimensoes=(("b", 0.35), ("h", 0.20)))
    acumulado = {}
    hp._repartir_pela_inercia(NS(barras=barras, nos=nos, offsets=(), secoes=(sec,)), [_rpu(importada)], "m1", {"LAJE"},
                              set(), {n.id: n for n in nos}, {}, acumulado)
    assert set(acumulado) == ({0, 2} if importada else {0, 1, 2})
    assert all(v[:2] == pytest.approx([-20.0, -20.0]) for v in acumulado.values())
