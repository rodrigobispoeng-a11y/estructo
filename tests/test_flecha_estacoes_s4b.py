"""S.4b: deslocamento nas estações da barra (pedido da frente de vigas, D-287), para a flecha das vigas pela grelha.

Oráculos independentes, contas à mão (Timoshenko & Gere, *Mecânica dos Sólidos*, cap. 7, linha elástica):
- viga biapoiada, carga uniforme q, vão L: w(x) = q·x·(L³ − 2·L·x² + x³)/(24·E·I);
- balanço de comprimento L com força P a uma distância a da base: w(x) = P·x²·(3a − x)/(6EI) para x ≤ a e
  w(x) = P·a²·(3x − a)/(6EI) para x ≥ a.
"""
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.fundacoes.blocos import cargas as cb
from test_solver_snapshot import E_C30, E_POR, _grelha_v1, _pilar_isolado


def _global(loc, eixos):
    return tuple(sum(loc[k] * eixos[k][g] for k in range(3)) for g in range(3))


def test_flecha_da_viga_biapoiada_da_grelha_entre_os_nos():
    """q = 5 kN/m (caso Permanente), L = 4 m, I = 0,20·0,50³/12, E = Ecs do C30; barras de 1 m."""
    s = _grelha_v1()
    r = cm.resolver_casos(s)
    ei = E_C30 * 0.20 * 0.50 ** 3 / 12
    vigas = sorted((b for b in s.barras if b.tipo == "grelha_viga"), key=lambda b: s.no(b.no_i).x)
    c = cm.CombinacaoAnalise("G", cb.ELU, (("Permanente", 1.0),))
    for b in vigas:
        x0 = s.no(b.no_i).x
        for t in (0.0, 0.25, 0.5, 0.8, 1.0):
            x = x0 + t
            esperado = -5.0 * x * (4.0 ** 3 - 2 * 4.0 * x * x + x ** 3) / (24 * ei)
            loc = cm.deslocamento_combinado(s, r, c, cm.Estacao(b.id, t, "esq"))
            assert _global(loc, r["Permanente"].eixos[b.id])[2] == pytest.approx(esperado, rel=1e-9, abs=1e-15)


@pytest.mark.parametrize("x", [0.5, 1.0, 2.0, 3.0])
def test_balanco_com_forca_no_vao(x):
    """Pilar 20 × 60 de 3 m engastado, P = 10 kN em +Y a 1,0 m da base (flexão pela dimensão de 0,60)."""
    s = _pilar_isolado()
    b = s.barras[0]
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),), cargas=(), cargas_concentradas=(
        ct.CargaConcentrada("P1", "Lateral", b.id, 1.0, (0.0, 10.0, 0.0), (0.0, 0.0, 0.0), ()),)))
    r = cm.resolver_casos(s)
    ei = E_POR * 0.20 * 0.60 ** 3 / 12
    a, p = 1.0, 10.0
    esperado = p * x * x * (3 * a - x) / (6 * ei) if x <= a else p * a * a * (3 * x - a) / (6 * ei)
    loc = cm.deslocamento_na_estacao(s, r["Lateral"], cm.Estacao(b.id, x, "esq"))
    g = _global(loc, r["Lateral"].eixos[b.id])
    assert g[1] == pytest.approx(esperado, rel=1e-9) and abs(g[0]) < 1e-15


def test_momento_concentrado_e_p1_recusados():
    s = _pilar_isolado()
    b = s.barras[0]
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),), cargas=(), cargas_concentradas=(
        ct.CargaConcentrada("M1", "Lateral", b.id, 1.0, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), ()),)))
    r = cm.resolver_casos(s)
    with pytest.raises(ValueError, match="S4-FLECHA-MOMENTO"):
        cm.deslocamento_na_estacao(s, r["Lateral"], cm.Estacao(b.id, 2.0, "esq"))
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=0.1, inercia=1e-4)
    s2 = ct.com_hash(replace(s, barras=(replace(b, mola_i=mola),), cargas_concentradas=()))
    with pytest.raises(ValueError, match="S4-FLECHA-BARRA"):
        cm.deslocamento_na_estacao(s2, replace(r["Lateral"], hash_snapshot=s2.hash), cm.Estacao(b.id, 2.0, "esq"))
