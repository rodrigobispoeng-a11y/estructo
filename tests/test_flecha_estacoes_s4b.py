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


@pytest.mark.parametrize("x", [0.0, 0.6, 1.0, 1.7, 3.0])
@pytest.mark.parametrize("momento", [(5.0, 0.0, 0.0), (0.0, -3.0, 0.0)])
def test_momento_concentrado_no_vao_do_balanco(x, momento):
    """MET.21a: pilar 20 × 60 de 3 m engastado com momento M a a = 1,0 m da base: a parte até a gira com curvatura M/EI e o resto
    segue reto: y = M·x²/(2EI) até a e y = M·a·(2x − a)/(2EI) depois (Timoshenko & Gere, *Mecânica dos Sólidos*, ap. G). Regra da mão
    direita: +Mx leva o topo a −Y; +My, a +X."""
    s = _pilar_isolado()
    b = s.barras[0]
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),), cargas=(), cargas_concentradas=(
        ct.CargaConcentrada("M1", "Lateral", b.id, 1.0, (0.0, 0.0, 0.0), momento, ()),)))
    r = cm.resolver_casos(s)["Lateral"]
    g = _global(cm.deslocamento_na_estacao(s, r, cm.Estacao(b.id, x, "esq"), com_momento=True), r.eixos[b.id])
    forma = x * x / 2 if x <= 1.0 else (2 * x - 1.0) / 2
    esperado = [momento[1] * forma / (E_POR * 0.60 * 0.20 ** 3 / 12), -momento[0] * forma / (E_POR * 0.20 * 0.60 ** 3 / 12)]
    assert list(g[:2]) == pytest.approx(esperado, rel=1e-9, abs=1e-15)


def test_ponta_liberada_usa_o_giro_proprio():
    """Revisão do S.4b: RY preso nos dois apoios da viga da grelha e RY liberado na ponta i da 1.ª barra = viga
    apoiada em x = 0 e engastada em x = 4 (q = 5): w(x) = q·x·(L³ − 3·L·x² + 2·x³)/(48·E·I) (Timoshenko & Gere)."""
    s = _grelha_v1()
    s = replace(s, vinculos=tuple(replace(v, restricoes=(False, False, True, True, True, False)) for v in s.vinculos))
    vigas = sorted((b for b in s.barras if b.tipo == "grelha_viga"), key=lambda b: s.no(b.no_i).x)
    lib = list(vigas[0].liberacoes_i)
    lib[4] = True
    s = ct.com_hash(replace(s, barras=tuple(replace(b, liberacoes_i=tuple(lib)) if b.id == vigas[0].id else b
                                            for b in s.barras)))
    r = cm.resolver_casos(s)["Permanente"]
    ei, L, q = E_C30 * 0.20 * 0.50 ** 3 / 12, 4.0, 5.0
    for b in vigas:
        x0 = s.no(b.no_i).x
        for t in (0.25, 0.5, 0.75):
            x = x0 + t
            g = _global(cm.deslocamento_na_estacao(s, r, cm.Estacao(b.id, t, "esq")), r.eixos[b.id])
            assert g[2] == pytest.approx(-q * x * (L ** 3 - 3 * L * x * x + 2 * x ** 3) / (48 * ei), rel=1e-9)


def test_offset_nas_pontas():
    """Offset (0; 0,3; 0) nas duas pontas do balanço: o trecho deformável é paralelo ao eixo; P = 10 kN em +Y a 1,0 m.
    A flecha em Y e o u axial nulo seguem a linha elástica do balanço."""
    s = _pilar_isolado()
    b = s.barras[0]
    oi = ct.Offset("OI", b.no_i, (0.0, 0.3, 0.0), "eixo_pilar", (0.0, 0.0, 0.0), "teste")
    oj = ct.Offset("OJ", b.no_j, (0.0, 0.3, 0.0), "eixo_pilar", (0.0, 0.0, 0.0), "teste")
    s = ct.com_hash(replace(s, barras=(replace(b, offset_i="OI", offset_j="OJ"),), offsets=tuple(s.offsets) + (oi, oj),
                            casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),), cargas=(), cargas_concentradas=(
                                ct.CargaConcentrada("P1", "Lateral", b.id, 1.0, (0.0, 10.0, 0.0), (0.0, 0.0, 0.0), ()),)))
    r = cm.resolver_casos(s)["Lateral"]
    ei, a, p = E_POR * 0.20 * 0.60 ** 3 / 12, 1.0, 10.0
    for x in (0.5, 2.0, 3.0):
        g = _global(cm.deslocamento_na_estacao(s, r, cm.Estacao(b.id, x, "esq")), r.eixos[b.id])
        esperado = p * x * x * (3 * a - x) / (6 * ei) if x <= a else p * a * a * (3 * x - a) / (6 * ei)
        assert g[1] == pytest.approx(esperado, rel=1e-9) and abs(g[2]) < 1e-15


@pytest.mark.parametrize("x", [0.6, 1.2, 2.5])
def test_carga_uniforme_parcial_no_balanco(x):
    """q = 2 kN/m em +Y de 0 a c = 1,2 m a partir da base engastada (Roark, balanço com carga parcial junto ao engaste):
    x ≤ c: w = q·x²·(6c² − 4c·x + x²)/(24EI); x ≥ c: w = q·c³·(4x − c)/(24EI)."""
    s = _pilar_isolado()
    b = s.barras[0]
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),), cargas_concentradas=(), cargas=(
        ct.CargaBarra("Q1", "Lateral", b.id, (0.0, 2.0, 0.0), (), (0.0, 1.2)),)))
    r = cm.resolver_casos(s)["Lateral"]
    ei, q, c = E_POR * 0.20 * 0.60 ** 3 / 12, 2.0, 1.2
    esperado = q * x * x * (6 * c * c - 4 * c * x + x * x) / (24 * ei) if x <= c else q * c ** 3 * (4 * x - c) / (24 * ei)
    g = _global(cm.deslocamento_na_estacao(s, r, cm.Estacao(b.id, x, "esq")), r.eixos[b.id])
    assert g[1] == pytest.approx(esperado, rel=1e-9)
