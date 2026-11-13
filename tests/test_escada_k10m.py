"""K.10m (pedido do Eng. Rodrigo de 13/11/2026 14h40 Cuiabá): ajuste manual do início e do fim da viga inclinada da
escada (desnível), para pequenos acertos da geometria.

Oráculo à mão (lance do K.9b1, espinha com espelho, viga 20 × 40: topo z = pé + s·e/p, altura vertical
h_v/cos α = 0,40 × 1,179247642 = 0,4716991, L = 1,96): desnível de 5 cm no início e de −3 cm no fim (positivo para
baixo): o topo vira pé − 0,05 em s = 0 e pé + 7 × 0,175 + 0,03 = pé + 1,255 em s = L; o fundo, 0,4716991 abaixo do topo
nas duas pontas. O volume não muda (cisalhamento vertical: b·h_v·L/cos α = 0,1849060 m³).
"""
import pytest

from estructo.geometria import solidos
from estructo.modelo import ERRO
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc

from test_escada_k9b1 import _com_escada

HV = 0.40 * 1.179247642


def test_desnivel_da_viga_nas_pontas():
    proj, ed, tipo, e1 = _com_escada()
    e1.tipo, e1.degraus_com_espelho = "Espinha de peixe", True
    assert (e1.viga_desnivel_inicio, e1.viga_desnivel_fim) == (0.0, 0.0)
    pe = {p.id.split(":")[-1]: p for p in solidos.solidos_do_elemento(ed, e1.id)}["0"].z0
    e1.viga_desnivel_inicio, e1.viga_desnivel_fim = 0.05, -0.03
    viga = {p.id.split(":")[-1]: p for p in solidos.solidos_do_elemento(ed, e1.id)}["viga"]
    no_pe = sorted(round(v[2], 9) for v in viga.vertices if v[0] == pytest.approx(5.0))
    no_topo = sorted(round(v[2], 9) for v in viga.vertices if v[0] == pytest.approx(6.96))
    assert no_pe == pytest.approx([pe - 0.05 - HV] * 2 + [pe - 0.05] * 2)
    assert no_topo == pytest.approx([pe + 1.255 - HV] * 2 + [pe + 1.255] * 2)
    assert viga.volume == pytest.approx(0.20 * 0.40 * 1.96 * 1.179247642, rel=1e-8)
    assert esc.volume_da_viga(e1) == pytest.approx(viga.volume, rel=1e-9)


def test_validacao():
    *_r, e1 = _com_escada()
    e1.tipo, e1.viga_desnivel_fim = "Balanço", float("nan")
    assert any(p.caminho == "e.viga_desnivel_inicio" for p in el.validar_escada(e1, "e") if p.severidade == ERRO)
