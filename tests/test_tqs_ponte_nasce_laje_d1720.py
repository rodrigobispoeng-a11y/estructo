"""D-1720 (VI.5, rodada EST-VI5-MACICA no TQS V26, 10/12/2026): o pilar «nasce em laje» sobre uma laje que não é plana
derruba o FXEXTME (extração de fôrmas) da planta, sem mensagem; com a laje de apoio marcada como plana
(`slabDetailing.flatSlab` 1) a planta processa. Conferido nos dois sentidos na mesma rodada (0 → para, 1 → processa,
RSX idêntico byte a byte entre duas passadas com 1).

Caso: o edifício da VI.5 sem a V6 no Piso 1, com uma laje maciça só (L1, 8 × 8 m) e o P5 nascendo nela em (4; 4) m.
Oráculo: a montagem marca como plana só a L1 do Piso 1 (onde o P5 nasce), não a L1/L2 da Cobertura."""
from __future__ import annotations

from estructo.modelo import elementos as el
from estructo.tqs import ida
from tests.test_tqs_ponte_fundacoes_pb2 import mt
from tests.test_vi5b_mesa_macica import _edificio


def _variante(nasce_em="Laje"):
    _, ed = _edificio("VI")
    piso = ed.pavimentos[1]
    piso.vigas = [v for v in piso.vigas if v.nome != "V6"]
    piso.lajes = [el.Laje("L1", contorno=[(0., 0.), (8., 0.), (8., 8.), (0., 8.)], espessura=0.12)]
    for p in ed.pilares:
        if p.nome == "P5":
            p.nasce_em = nasce_em
    return ed


def test_laje_de_apoio_do_pilar_que_nasce_em_laje_vai_plana():
    ops, _ = mt.plano(ida.pacote(_variante()))
    assert [op for op in ops if op[0] == "pilar" and op[2] == "P5"][0][16] == "Laje"
    planas = [op[1:3] for op in ops if op[0] == "laje_plana"]
    assert planas == [("Piso 1", "L1")]
    assert [op[3] for op in ops if op[0] == "laje_plana"] == [("P5",)]
    # a ordem: a marca vem depois da criação da laje
    i_laje = next(i for i, op in enumerate(ops) if op[0] == "laje" and op[1:3] == ("Piso 1", "L1"))
    assert next(i for i, op in enumerate(ops) if op[0] == "laje_plana") > i_laje


def test_pilar_que_nasce_em_viga_nao_mexe_na_laje():
    proj, ed = _edificio("VI")
    ops, _ = mt.plano(ida.pacote(ed))
    assert not [op for op in ops if op[0] == "laje_plana"]
