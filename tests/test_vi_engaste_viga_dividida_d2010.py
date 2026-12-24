"""PRE.6a em obra moldada no local (24/12/2026): no Modelo VI a viga com engaste parcial («ARE ENG f» do TQS, D-2010)
dividida pelos nós da laje guarda a mola só na barra do apoio; os pedaços de dentro são contínuos.

Oráculo do TQS: OBRA-7 (12 vigas com «ARE ENG 0.85»), malha de cada planta (FOR<n>MSE.GRE) lida por
`tools/bench/engaste_ponta_tqs.py`: o fator está em uma barra por viga, a do apoio, de 16 a 36 em que ela se divide.

Oráculo à mão (o de `test_engaste_parcial_d2010`): barra de L = 4 m engastada em j, momento M0 no nó i, que só gira;
com a mola K = f/(1 − f)·3EI/L em série, θ = M0·(L/(4EI) + 1/K). Dividir a barra não muda θ. Com a mola repetida em
cada pedaço (como até o #2144) θ crescia a cada nó da laje.
"""
from dataclasses import replace

import pytest
from test_engaste_parcial_d2010 import ENGASTE, L, M0, SO_RY, I, _ei, _org

from estructo.analitico import contrato as ct
from estructo.analitico import modelo_vi
from estructo.analitico.solver import snapshot as ss


def _dividida(cortes, **campos):
    """(barras depois da divisão, giro do nó A) da barra A–B com nós de laje nas abscissas `cortes` (m)."""
    nos = [ct.NoAnalitico(n, x, 0.0, 0.0, ct.TODOS_GL, "1", "P", 1, _org(n, "no")) for n, x in (("A", 0.0), ("B", L))]
    barra = ct.BarraAnalitica("B1", "portico", "A", "B", (0.0, 0.0, 1.0), "S", "M", "euler_bernoulli", (False,) * 6,
                              (False,) * 6, None, None, None, None, (("ELS", (1.0, 1.0, 1.0, 1.0)),), "Viga",
                              _org("B1", "trecho_viga"), **campos)
    vinc = (ct.Vinculo("VA", "A", SO_RY, (), "", False, _org("VA", "apoio")),
            ct.Vinculo("VB", "B", ENGASTE, (), "", False, _org("VB", "apoio")))
    snap = ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "VI", "teste", (), tuple(nos), (barra,),
                               (ct.SecaoAnalitica("S", "Retangular", 0.1, I, I, 0.0, 0.0, I, False, ()),),
                               (ct.MaterialAnalitico("M", 30.0),), (), vinc, (ct.ConjuntoRigidez("ELS", "teste"),), (),
                               casos=(ct.CasoAnalise("C", "ELS"),),
                               cargas_nodais=(ct.CargaNodal("N1", "C", "A", (0.0, 0.0, 0.0), (0.0, M0, 0.0),
                                                            _org("N1", "carga")),))
    m = modelo_vi._Montagem(snap, 1.0)
    for x in cortes:
        no = m.no_novo(ct.NoAnalitico(f"G{x}", x, 0.0, 0.0, ct.TODOS_GL, "1", "P", 1, _org(f"G{x}", "no")), "laje")
        m.cortes.setdefault("B1", []).append((x / L, no))
    m.dividir_vigas()
    novo = replace(snap, nos=tuple(m.nos.values()), barras=tuple(m.barras), offsets=tuple(m.offsets.values()))
    return m.barras, ss.resolver_snapshot(ct.com_hash(novo), "C").deslocamentos["A"][4]


@pytest.mark.parametrize("cortes", [(), (2.0,), (0.31, 0.62, 1.7, 3.1)])
@pytest.mark.parametrize("f", [0.5, 0.85])
@pytest.mark.parametrize("campo", ["fixidez", "articulacao"])
def test_giro_do_apoio_nao_depende_dos_nos_da_laje(campo, f, cortes):
    valor = (f, L) if campo == "fixidez" else (f, 1.0, 1.0, 1.0, L)
    barras, giro = _dividida(cortes, **{f"{campo}_i": valor})
    k = f / (1.0 - f) * 3.0 * _ei() / L
    assert giro == pytest.approx(M0 * (L / (4.0 * _ei()) + 1.0 / k), rel=1e-7)
    assert len(barras) == len(cortes) + 1
    assert [getattr(b, f"{campo}_i") for b in barras] == [valor] + [()] * len(cortes)


def test_mola_do_fim_fica_so_no_ultimo_pedaco():
    barras, _giro = _dividida((1.0, 2.5), fixidez_j=(0.5, L))
    assert [b.fixidez_j for b in barras] == [(), (), (0.5, L)]
    assert not any(b.fixidez_i for b in barras)
