"""D-1423 (BOT.2, hipótese): o desaprumo das cargas de uma barra com as duas pontas no mesmo nó vai ao nó, sem torçor.

Caso do Botanique: a viga que fecha a abertura do pilar em U (V620 do P13) liga pelos offsets as duas pontas ao nó do
pilar. O desaprumo carga a carga (D-191) punha θ·q na viga, a 1,48 m do centro do pilar: um torçor que só o J simbólico
do pilar poligonal (D-180) resistia, e o pórtico ficava quase singular nas direções 90° e 270°. O TQS aplica as forças
horizontais nos nós (casos de vento do .POR do Botanique, sem momento).

Oráculo à mão: pilar 20 × 60 em balanço de 3 m (fixture `_pilar_isolado`) e, no nó do topo, uma viga 20 × 50 com os
offsets (−1,5; −1; 0) e (−1,5; +1; 0): trecho deformável de 2,0 m, paralelo a Y, a 1,5 m do eixo do pilar.
Cargas no caso Permanente: q = 10 kN/m na viga inteira e P = 6 kN concentrada a 0,5 m. θ = 0,005.
- Força no nó do topo, em cada direção: θ·(q·L + P) = 0,005·(10·2 + 6) = 0,13 kN; momento nulo.
- Nenhuma carga horizontal fica na viga.
- Momento de tombamento (base em z = 0): 0,13·3 = 0,39 kN·m.
- Direção 90°: com a força no nó, o topo não gira em torno de Z (RZ = 0).
"""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico.solver import snapshot as ss
from test_solver_snapshot import _pilar_isolado

THETA = 0.005


def _com_viga_no_mesmo_no():
    s = _pilar_isolado()
    topo = next(n.id for n in s.nos if abs(n.z - 3.0) < 1e-9)
    sec = ct.SecaoAnalitica("SV", "Retangular", 0.10, 0.2 * 0.5 ** 3 / 12, 0.5 * 0.2 ** 3 / 12, 0.0, 0.0, 1.0e-3,
                            True, (("b", 0.2), ("h", 0.5)))
    oi = ct.Offset("OI", topo, (-1.5, -1.0, 0.0), "altura_viga", (-1.5, -1.0, 3.0), "ligacao_viga_pilar")
    oj = ct.Offset("OJ", topo, (-1.5, 1.0, 0.0), "altura_viga", (-1.5, 1.0, 3.0), "ligacao_viga_pilar")
    pil = s.barras[0]
    viga = replace(pil, id="BV", no_i=topo, no_j=topo, v_ref=(0.0, 0.0, 1.0), secao_id="SV", offset_i="OI",
                   offset_j="OJ", origem=())
    s = replace(s, secoes=tuple(s.secoes) + (sec,), offsets=tuple(s.offsets) + (oi, oj),
                barras=tuple(s.barras) + (viga,),
                casos=(ct.CasoAnalise("Permanente", "ELU_vertical", "teste"),),
                cargas=(ct.CargaBarra("Q", "Permanente", "BV", (0.0, 0.0, -10.0), ()),),
                cargas_concentradas=(ct.CargaConcentrada("P", "Permanente", "BV", 0.5, (0.0, 0.0, -6.0),
                                                         (0.0, 0.0, 0.0), ()),))
    return ct.com_hash(s), topo


def test_desaprumo_vai_ao_no():
    s, topo = _com_viga_no_mesmo_no()
    d, mapa = dp.com_desaprumo(s, THETA)
    assert set(mapa) == {"Desaprumo 0°", "Desaprumo 90°", "Desaprumo 180°", "Desaprumo 270°"}
    assert not [x for x in d.cargas if x.caso in mapa]
    assert not [x for x in d.cargas_concentradas if x.caso in mapa]
    for caso, (cx, cy) in (("Desaprumo 0°", (1, 0)), ("Desaprumo 90°", (0, 1)), ("Desaprumo 270°", (0, -1))):
        nod = [x for x in d.cargas_nodais if x.caso == caso]
        assert {x.no for x in nod} == {topo}
        fx = sum(x.forca[0] for x in nod)
        fy = sum(x.forca[1] for x in nod)
        assert (fx, fy) == pytest.approx((0.13 * cx, 0.13 * cy), abs=1e-12)
        assert all(x.momento == (0.0, 0.0, 0.0) and x.forca[2] == 0.0 for x in nod)
        assert dp.momento_de_tombamento(d, caso, mapa[caso], 0.0) == pytest.approx(0.39)


def test_topo_nao_gira_em_z():
    s, topo = _com_viga_no_mesmo_no()
    d, _mapa = dp.com_desaprumo(s, THETA)
    r = ss.resolver_snapshot(d, "Desaprumo 90°")
    ux, uy, _uz, _rx, _ry, rz = r.deslocamentos[topo]
    assert rz == pytest.approx(0.0, abs=1e-12)
    assert uy > 0.0 and ux == pytest.approx(0.0, abs=1e-12)
