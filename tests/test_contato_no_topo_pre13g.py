"""PRE.13g (D-3626): a tensão na almofada da viga que assenta no topo do pilar pré-moldado (NBR 9062:2017, 7.2.1.6)."""
import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import ligacoes_do_pilar as lp
from estructo.aplicacoes import memorias
from estructo.aplicacoes import peca_pre_moldada_armadura as pa
from estructo.pilares import peca_ligacoes as plg
from tests.test_ligacoes_do_pilar_pre13b import _criterio, com_vigas_no_topo  # noqa: F401


def test_tensao_a_mao():
    """Encontro de 40 × 30 e cobrimento de 3 cm: recuo de 1,5·3 = 4,5 cm, almofada de 31 × 21 cm = 651 cm². Fd = 300 kN: Fk = 214,29 kN e
    σ = 214,29/0,0651 = 3 291,6 kPa = 3,29 MPa. Com 700 kN, 500/0,0651 = 7,68 MPa, mais que 7."""
    a, b = plg.contatos([plg.VigaNoTopo("V1", 300.0, "x", 0.40, 0.30), plg.VigaNoTopo("V2", 700.0, "x", 0.40, 0.30)], 0.03, 7.0)
    assert (a.a, a.b) == pytest.approx((0.31, 0.21))
    assert a.tensao == pytest.approx(3.2916, abs=1e-3) and a.atende
    assert b.tensao == pytest.approx(7.6805, abs=1e-3) and not b.atende
    assert replace(b, limite=8.0).atende


def test_recuo_minimo_de_3_cm_sem_lugar_e_desligado():
    """Cobrimento de 1,5 cm: 2,25 < 3, e a almofada de um encontro de 19 fica com 13 cm. Num encontro de 6 cm não sobra nada."""
    v = plg.VigaNoTopo("V1", 100.0, "x", 0.19, 0.30)
    [c] = plg.contatos([v], 0.015, 7.0)
    assert c.a == pytest.approx(0.13)
    [sem] = plg.contatos([replace(v, contato=0.06)], 0.015, 7.0)
    assert math.isinf(sem.tensao) and not sem.atende
    assert plg.contatos([v], 0.015, 0.0) == [] == plg.contatos([replace(v, fd=0.0)], 0.015, 7.0)


def _p2(e, proc, ligacoes, criterios=()):
    pilar = next(q for q in e.pilares if q.nome == "P2")
    [a] = pa.pecas_da_memoria(e, proc.esforcos, criterios, None, {pilar.id}, ligacoes)[pilar.id]
    return a


def test_aviso_no_pilar_e_criterio(com_vigas_no_topo):  # noqa: F811
    _p, e, proc, ligacoes, _g = com_vigas_no_topo
    leve = _p2(e, proc, ligacoes)
    assert len(leve.contatos) == 2 and all(c.atende for c in leve.contatos) and not any("almofada" in x for x in leve.avisos)
    k = max(8.0 / c.tensao for c in leve.contatos)                     # a menos carregada passa a 8 MPa: as duas acima de 7
    pesadas = {i: replace(x, topo=tuple(replace(v, fd=v.fd * k) for v in x.topo)) for i, x in ligacoes.items()}
    assert sum("MPa em serviço na almofada" in x for x in _p2(e, proc, pesadas).avisos) == 2
    assert not any("almofada" in x for x in _p2(e, proc, pesadas, _criterio(e, "pre_moldados_tensao_almofada_topo", 0.0)).avisos)


def test_memorial_traz_a_almofada(com_vigas_no_topo):  # noqa: F811
    p, e, proc, _l, grelhas = com_vigas_no_topo
    lp.do_modelo(p, e, grelhas)
    texto = repr(memorias.memorias_de_pilares(e, {"pilares": proc, "vigas": grelhas}, ["P2"], p))
    assert "Almofada da V" in texto and "7.2.1.6" in texto
