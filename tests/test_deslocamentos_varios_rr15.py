"""RR.15: os casos unitários da mola da laje (IP.2c) com a rigidez montada e reduzida uma vez
(`nucleo.deslocamentos_varios`, `snapshot.deslocamentos_varios`). Os números têm de ser os MESMOS (bit a bit) do
`resolver` / `resolver_snapshot` caso a caso; o oráculo independente é o balanço de Euler-Bernoulli."""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import grelha, mola_laje
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from tests.test_pilar_nasce_laje_ip2 import _caso

E, G, A, IY, IZ, JT, L = 25e6, 10e6, 0.12, 2.5e-3, 1.6e-3, 1e-3, 3.0


def _balanco(cargas):
    nos = [(0.0, 0.0, 0.0), (L / 2, 0.0, 0.0), (L, 0.0, 0.0)]
    els = [nu.Elemento(0, 1, E, G, A, IY, IZ, JT), nu.Elemento(1, 2, E, G, A, IY, IZ, JT)]
    return nu.Problema(nos, els, restricoes={0: (True,) * 6}, cargas=cargas)


def test_balanco_igual_ao_resolver_e_a_formula():
    """Oráculo: balanço engastado (Timoshenko & Gere, *Mechanics of Materials*, tabela de flechas): carga P na ponta,
    δ = P·L³/(3·E·I); momento M na ponta, θ = M·L/(E·I). E cada vetor igual, bit a bit, ao do `resolver`."""
    p_carga = _balanco({2: (0.0, 0.0, -10.0, 0.0, 0.0, 0.0)})
    p_momento = replace(p_carga, cargas={2: (0.0, 0.0, 0.0, 0.0, 5.0, 0.0)})
    p_lado = replace(p_carga, cargas={2: (0.0, 4.0, 0.0, 0.0, 0.0, 0.0)})
    us = nu.deslocamentos_varios([p_carga, p_momento, p_lado])
    for p, u in zip((p_carga, p_momento, p_lado), us):
        esperado = nu.resolver(p).deslocamentos
        assert [tuple(u[6 * k:6 * k + 6]) for k in range(3)] == esperado
    assert us[0][6 * 2 + 2] == pytest.approx(-10.0 * L ** 3 / (3 * E * IY), rel=1e-6)
    assert abs(us[1][6 * 2 + 4]) == pytest.approx(5.0 * L / (E * IY), rel=1e-6)
    assert us[2][6 * 2 + 1] == pytest.approx(4.0 * L ** 3 / (3 * E * IZ), rel=1e-6)


def test_balanco_solto_da_o_mesmo_mecanismo():
    p = replace(_balanco({2: (0.0, 0.0, -10.0, 0.0, 0.0, 0.0)}), restricoes={})
    with pytest.raises(nu.Mecanismo):
        nu.resolver(p)
    with pytest.raises(nu.Mecanismo):
        nu.deslocamentos_varios([p, p])


def _unitarios(proj, ed, piso):
    snap = mola_laje.reduzida(grelha.gerar(proj, ed, piso.id, 1), *mola_laje.reducoes(proj, ed))
    no = mola_laje._no_mais_perto(snap, (3.0, 3.0))
    conjunto = snap.casos[0].conjunto_id if snap.casos else "grelha"
    origem = (ct.OrigemAnalitica(piso.id, 0, "carga", None, 1, 1, "mola_da_laje"),)
    casos = tuple(ct.CasoAnalise(c, conjunto, "teste") for c, _f, _m in mola_laje.CASOS)
    nodais = tuple(ct.CargaNodal(ct.id_curto("U", c, no), c, no, f, m, origem) for c, f, m in mola_laje.CASOS)
    s = ct.com_hash(replace(snap, casos=casos, cargas=(), cargas_concentradas=(), cargas_nodais=nodais))
    return s, no, [c for c, _f, _m in mola_laje.CASOS]


def test_grelha_da_laje_igual_ao_resolver_snapshot_caso_a_caso():
    proj, ed, piso, _cob, _p3 = _caso()
    s, no, casos = _unitarios(proj, ed, piso)
    juntos = ss.deslocamentos_varios(s, casos, (no,))
    for caso, d in zip(casos, juntos):
        assert d[no] == ss.resolver_snapshot(s, caso).deslocamentos[no]


def test_caso_com_carga_de_barra_vai_caso_a_caso(monkeypatch):
    proj, ed, piso, _cob, _p3 = _caso()
    s, no, casos = _unitarios(proj, ed, piso)
    barra = next(b for b in s.barras if b.tipo == "grelha_laje")
    origem = (ct.OrigemAnalitica(piso.id, 0, "carga", None, 1, 1, "teste"),)
    s2 = ct.com_hash(replace(s, cargas=(ct.CargaBarra("Q1", casos[0], barra.id, (0.0, 0.0, -1.0), origem),)))
    chamadas = []
    original = nu.deslocamentos_varios
    monkeypatch.setattr(nu, "deslocamentos_varios", lambda *a, **k: chamadas.append(1) or original(*a, **k))
    juntos = ss.deslocamentos_varios(s2, casos, (no,))
    assert not chamadas
    for caso, d in zip(casos, juntos):
        assert d[no] == ss.resolver_snapshot(s2, caso).deslocamentos[no]
