"""VI.11d3 (D-2450): modelo-padrão de cargas especiais (redutor de sobrecarga, empuxo no subsolo, vento forte) e a
ida do redutor de sobrecarga por piso ao TQS."""
from __future__ import annotations

import pytest

from estructo.modelo import ERRO, validar
from estructo.tqs import ida
from tools.obra_padrao_cargas_tqs import projeto_cargas
from tools.tqs_ponte import montar_no_tqs as m


@pytest.fixture(scope="module")
def alto():
    proj = projeto_cargas(16)
    return proj, ida.pacote(proj.edificios[0], proj)


def test_modelo_valido_e_alto():
    proj = projeto_cargas(16)
    e = proj.edificios[0]
    assert not [p for p in validar(proj) if p.severidade == ERRO]
    # 20 pavimentos no TQS (Fundação + 19 acima): o limite do SaveAs do TQS do notebook (D-2400)
    assert sum(p.repeticoes for p in e.pavimentos) == 20
    topo = max(p.cota + 3.0 * (p.repeticoes - 1) for p in e.pavimentos)
    assert topo == pytest.approx(3.0 * 19)                         # 57 m


def test_empuxo_em_repouso_no_subsolo():
    # oráculo manual: K0·γ·z = 0,5 × 18 kN/m³ × 6 m = 54 kN/m² na base; K0·q = 0,5 × 10 = 5 kN/m² constante
    e = projeto_cargas(5).edificios[0]
    terreo = next(p for p in e.pavimentos if p.nome == "Térreo")
    fund = next(p for p in e.pavimentos if p.nome == "Fundação")
    assert len(terreo.cargas_empuxo) == 3
    for c in terreo.cargas_empuxo:
        assert c.pavimento_base_id == fund.id
        assert (c.g_base, c.g_topo, c.q_base, c.q_topo) == pytest.approx((54.0, 0.0, 5.0, 5.0))


def test_vento_forte_a_partir_do_terreo():
    e = projeto_cargas(16).edificios[0]
    assert (e.vento.v0, e.vento.categoria, e.vento.classe) == (45.0, "II", "C")
    assert {c.cota_inicial for c in e.vento.casos} == {6.0}


def test_redutor_vai_a_cada_piso(alto):
    _, dados = alto
    # oráculo manual: pisos do TQS contados de 0 na Fundação, uma repetição por piso: Subsolo 1, Térreo 2,
    # Tipo 1 (6×) 3–8, Tipo 2 (5×) 9–13, Tipo 3 (5×) 14–18, Cobertura 19 (sem redução)
    esperado = ((1, 0.6), (2, 0.6), *((k, 0.6) for k in range(3, 9)), *((k, 0.4) for k in range(9, 14)),
                *((k, 0.2) for k in range(14, 19)))
    assert m.redutores_por_piso(dados) == esperado
    ops, _ = m.plano(dados)
    assert ("redutores", esperado) in ops


def test_redutor_nao_vai_com_o_criterio_desligado():
    from estructo.modelo import Criterio
    proj = projeto_cargas(5)
    e = proj.edificios[0]
    proj.criterios.append(Criterio("cargas_reducao_sobrecarga", 0.0, "edifício", e.id))
    dados = ida.pacote(e, proj)
    assert not any(p.get("redutor_sobrecarga") for p in dados["plantas"])
    assert not any(op[0] == "redutores" for op in m.plano(dados)[0])


def test_montador_liga_a_reducao_e_grava_os_pisos():
    class Loads:
        def __init__(self):
            self.r = {}

        def SetLiveLoadReduction(self, piso, r):
            self.r[piso] = r

        def GetLiveLoadReduction(self, piso):
            return self.r.get(piso, 0.0)

    class Ed:
        def __init__(self):
            self.loads, self.vars = Loads(), {}

        def _SetVarInt(self, nome, v):
            self.vars[nome] = v

        def _GetVarInt(self, nome):
            return self.vars.get(nome, 0)

    class B:
        EDL_V_IREDACID = "iredacid"

    mont = m.Montador.__new__(m.Montador)
    mont.B, mont.log = B, lambda *_: None
    ed = Ed()
    mont._redutores(ed, ("redutores", ((1, 0.6), (5, 0.2))))
    assert ed.vars == {"iredacid": 1}
    assert ed.loads.r == {1: 0.6, 5: 0.2}
