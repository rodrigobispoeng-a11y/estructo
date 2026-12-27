"""D-3911 (VI.11j5, 26/12/2026): as faces da laje que vão ao centro do pilar só se ligam ao nó da viga que passa por ele.

Oráculo do TQS V25: FOR0005MSE.GRE da OBRA-9 (só no material privado), P26 Ø 40: a V207 e a V211 passam a 22 e 23 cm do centro e
têm os nós delas no próprio eixo (49 e 73); as faces da laje que vão ao centro (88) têm ligação própria ao pilar.

À mão: pilar em (0; 0) e viga paralela a x em y = 0,22, de x = 0 a 3, presa ao pilar por offset (0; 0,22) e mola P1 de 0,10 m. A
distância do centro ao eixo é 0,22 m. Com y = 0 a face liga ao nó da viga a 0,10 + 0,01 = 0,11 m do centro (D-1976)."""
from types import SimpleNamespace as NS

import pytest

from estructo import criterios as cr
from estructo.analitico import contrato as ct
from estructo.analitico import modelo_vi as mv
from test_vi_face_no_apoio_da_viga_d3018 import _barra, _no, _origem


def _montagem(y, ligado):
    m = object.__new__(mv._Montagem)
    m.nos = {n.id: n for n in (_no("P", 0.0, 0.0), _no("Q", 3.0, y), _no("f", 0.15, 0.05))}
    m.offsets = {"o": ct.Offset("o", "P", (0.0, y, 0.0), "eixo_pilar", (0.0, y, 0.0), "")}
    b = _barra("V", "portico", "P", "Q", "o")
    b = mv.replace(b, mola_i=NS(comprimento=0.10))
    m.barras, m.novas, m.cortes, m.central_so_no_centro = [b], [], {}, ligado
    m.barra_da_viga = lambda *_a: (b, 0.0)
    elos = []
    m.elo = lambda a, c, origem, motivo: elos.append((a, c))
    return m, b, elos


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["portico_vi_central_so_no_centro_do_pilar"].padrao == 1.0


def test_afastamento_do_centro_ao_eixo_da_viga():
    m, b, _elos = _montagem(0.22, True)
    assert m._afastamento(b, m.nos["P"]) == pytest.approx(0.22)
    assert m._afastamento(b, m.nos["Q"]) == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize("y, ligado, liga", [(0.22, True, False), (0.22, False, True), (0.0, True, True), (0.004, True, True)])
def test_face_liga_ao_no_da_viga_so_com_o_eixo_no_centro(y, ligado, liga):
    m, _b, elos = _montagem(y, ligado)
    assert m.elo_alem_da_p1("f", "V", m.nos["P"], _origem("L1", "malha_x_pilar")) is liga
    assert len(elos) == int(liga)
    if liga:
        no = m.nos[elos[0][0]]
        assert (no.x, no.y) == pytest.approx((0.11, y), abs=1e-4)


def test_no_central_da_viga_ao_lado_nao_recebe_a_face():
    m, _b, elos = _montagem(0.22, True)
    assert not m.elo_no_central_da_viga("f", "V", m.nos["P"], _origem("L1", "malha_x_pilar"), (0.15, 0.22, 0.0))
    assert elos == [] and len(m.nos) == 3
