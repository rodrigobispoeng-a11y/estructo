"""Botão «Flechas» do visualizador ligado ao motor não linear do #728 (thread TQS × Estructo, 28/11/2026, D-729):
a grelha das flechas do pavimento (`flechas_grelha.calcular`) passa a usar o aço real das lajes (L.6j, D-827), o
método do critério `grelha_nl_metodo` (incremental, D-821), a idade t0 do critério `flecha_idade_t0` no αf e, com o
critério «Fluência na grelha», a grelha do longo prazo pelo módulo efetivo (D-823).

Caso e oráculo independentes do código: a faixa de 1 m da laje 4 × 16 m (h = 10 cm, C30, QP = 6,5 kN/m²) calculada à
mão em `test_flechas_grelha_nl._oraculo` (Branson por trecho da malha + trabalhos virtuais, Timoshenko & Gere), com o
aço detalhado da armadura principal. Tolerância de 5 %, declarada antes da comparação (a mesma do teste do motor).

αf à mão (NBR 6118:2023, 17.3.2.1.2 e Tabela 17.1): αf = (ξ(∞) − ξ(t0))/(1 + 50ρ′) com ρ′ = 0 (a grelha do pavimento
não desconta a armadura comprimida, conservador, D-290); sem t0: αf = 2; t0 = 1 mês: ξ = 0,68·0,996¹·1^0,32 = 0,677280,
αf = 1,322720.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import flechas_grelha as fg
from estructo.lajes import dimensionamento as dm
from estructo.lajes import flecha_diferida as fd
from estructo.lajes import processamento as lp
from estructo.modelo import Criterio
from estructo.vigas import processamento as vp

import test_flechas_grelha_nl as nl
from test_fatia_laje import caso

# D-1396: oráculos escritos com o %M1/%M2 antigo (0,90/0,05)
# AT.2 (D-2241): oráculos do αf da norma (17.3.2.1.2), o padrão de antes da troca ao método do TQS
pytestmark = pytest.mark.usefixtures("faixas_d444", "padroes_antes_da_d2240", "lajes_materiais_classe_antes_d2430", "servico_modulo_norma_antes_d2603",
                                     "grelha_nl_incremental_antes_d2605")


XI_1_MES = 0.68 * 0.996 ** 1 * 1 ** 0.32           # Tabela 17.1, à mão


def _relativa(fl, chave):
    """A flecha do meio (x = 8,05 m) relativa à corda das vigas de borda y = 0 e y = 4, como o oráculo."""
    w = fl.verificacoes[chave].w
    meio = max(w[n] for n, (x, y, _z) in fl.nos.items() if abs(x - nl.X_MEIO) < 1e-3 and 0.5 < y < 3.5)
    bordas = [w[n] for n, (x, y, _z) in fl.nos.items() if abs(x - nl.X_MEIO) < 1e-3 and min(y, 4.0 - y) < 1e-6]
    assert len(bordas) == 2
    return meio - sum(bordas) / 2


@pytest.fixture(scope="module")
def faixa():
    proj, ed, ter, laje = caso(lx=4.0, ly=16.0, hv=3.0, h=0.10, carga=4.0, peso_vigas=False)
    proc = vp.resolver_grelha(proj, ed, ter.id)
    lpr = lp.processar_pavimento(proj, ed, ter.id, proc=proc).lajes[laje.id]
    pr = next(p for p in lpr.armacao.posicoes if p.papel == dm.PRINCIPAL)
    as_m = math.pi * (pr.bitola / 1000) ** 2 / 4 / pr.espacamento
    d = 0.10 - lpr.dimensionamento.parametros.cobrimento - pr.bitola / 2000
    proj.criterios_base = list(proj.criterios)       # os do caso (detalhamento das lajes): o aço do oráculo
    return proj, ed, ter, as_m, d


def test_visual_com_aco_real_das_lajes_bate_com_a_faixa_a_mao(faixa):
    """Visual = (1 + αf)·QP com a rigidez de Branson da QP fixa: a imediata é a visual/(1 + 2) e bate com a faixa."""
    proj, ed, ter, as_m, d = faixa
    proj.criterios = list(proj.criterios_base)
    fl = fg.calcular(proj, ed, ter.id)
    oraculo = nl._oraculo(6.5, 4.0, 0.10, as_m, d)
    assert oraculo == pytest.approx(0.02568, abs=0.0001)
    assert _relativa(fl, "visual") / (1.0 + 2.0) == pytest.approx(oraculo, rel=0.05)


def test_idade_t0_do_criterio_no_alfa_f(faixa):
    """Com t0 = 1 mês, a visual é (1 + 1,322720)/(1 + 2) da visual sem a idade (mesma rigidez fixa: linear)."""
    proj, ed, ter, _as, _d = faixa
    proj.criterios = list(proj.criterios_base)
    sem = _relativa(fg.calcular(proj, ed, ter.id), "visual")
    proj.criterios = proj.criterios_base + [Criterio("flecha_idade_t0", 1.0, "edifício", ed.id)]
    try:
        com = _relativa(fg.calcular(proj, ed, ter.id), "visual")
    finally:
        proj.criterios = list(proj.criterios_base)
    assert XI_1_MES == pytest.approx(0.677280, abs=1e-6)
    assert com / sem == pytest.approx((1.0 + 2.0 - XI_1_MES) / 3.0, rel=1e-6)


def test_fluencia_na_grelha_no_mapa_das_flechas(faixa):
    """«Fluência na grelha»: a visual é a grelha do longo prazo pelo módulo efetivo, Ec,ef = Ecs/(1 + φ),
    φ = 2,25 (U = 75 %, laje de 10 cm, t0 = 30 dias; Tabela 8.2 estendida, D-823): bate com a faixa à mão."""
    proj, ed, ter, as_m, d = faixa
    proj.criterios = proj.criterios_base + [
        Criterio("flecha_diferida_metodo", fd.FLUENCIA_NA_GRELHA, "edifício", ed.id),
                      Criterio("flecha_idade_t0", 1.0, "edifício", ed.id),
                      Criterio("fluencia_umidade", 75.0, "edifício", ed.id)]
    try:
        fl = fg.calcular(proj, ed, ter.id)
    finally:
        proj.criterios = list(proj.criterios_base)
    e0 = nl.E_C30
    try:
        nl.E_C30 = e0 / (1 + 2.25)
        oraculo = nl._oraculo(6.5, 4.0, 0.10, as_m, d)
    finally:
        nl.E_C30 = e0
    assert _relativa(fl, "visual") == pytest.approx(oraculo, rel=0.05)
    assert any("φ = 2,25" in a or "φ = 2.25" in a for a in fl.avisos)
    # alvenaria = visual menos o peso próprio imediato (2,5 de 6,5 kN/m² na QP): fica entre 0 e a visual
    assert 0.0 < _relativa(fl, "alvenaria") < _relativa(fl, "visual")


# ---------------------------------------------------------------- painel «Carga × flecha» (D-729)


def test_passo_redondo_do_eixo():
    from estructo_ui.janelas.curva_carga_flecha import passo_redondo
    # 5 passos de 1, 2, 2,5 ou 5 × 10ⁿ: 7,3 cm → passo 2 (eixo até 10); 0,9 → 0,2; 12 → 2,5
    assert passo_redondo(7.3) == pytest.approx(2.0)
    assert passo_redondo(0.9) == pytest.approx(0.2)
    assert passo_redondo(12.0) == pytest.approx(2.5)


def test_painel_carga_flecha_na_faixa(faixa, qtbot):
    """Botão «Carga × flecha» com a laje escolhida: a janela mostra a curva no ponto de maior flecha dela. Oráculo à
    mão (o mesmo do L.6k): m = p·lx²/8 atinge Mr = 1,5·fct,m·Ic/yt = 7,24 kN·m/m com p = 8·7,24/16 = 3,62 kN/m², fração
    3,62/6,5 = 0,557: a primeira etapa de 10 % acima dela, 0,6, já se afasta da linear."""
    from estructo.analitico import vista as va
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    proj, ed, ter, _as, _d = faixa
    proj.criterios = list(proj.criterios_base)
    ic = 1.0 * 0.10 ** 3 / 12
    mr = 1.5 * 0.3 * 30 ** (2 / 3) * 1000 * ic / 0.05
    assert mr == pytest.approx(7.24, abs=0.01) and 8 * mr / 16 / 6.5 == pytest.approx(0.557, abs=0.001)
    chave = next(k for _r, k in va.modelos_do_edificio(ed) if k and va.chave_da_grelha(k)[0] == ter.id)
    j = VisualizadorEsforcos(proj, ed, chave, "My", em_segundo_plano=False)
    qtbot.addWidget(j)
    assert not j.acao_carga_flecha.isEnabled()
    j.acao_flechas.setChecked(True)
    assert j.acao_carga_flecha.isEnabled() and j.flechas.processamento is not None
    laje = j.flechas.lajes[0]
    j.selecionado = laje.laje_id
    no = j.no_da_carga_flecha()
    x, y, _z = j.flechas.nos[no]
    assert math.hypot(x - laje.ponto[0], y - laje.ponto[1]) < 1e-6
    j.acao_carga_flecha.trigger()
    jan = j.janela_carga_flecha
    c = jan.curva
    assert c.no == no and c.fracao_fissuracao == pytest.approx(0.6)
    assert jan.tabela.rowCount() == len(c.pontos) - 1 == 10
    fim = c.pontos[-1]
    for r, p in enumerate(c.pontos[1:]):             # a coluna linear é a reta: fração × a flecha linear final
        assert float(jan.tabela.item(r, 1).text().replace(",", ".")) == pytest.approx(p.fracao * fim.flecha_linear * 100,
                                                                                      abs=0.0006)
    assert f"laje {laje.nome}" in jan.resumo.text() and "fissuração a partir de 60 %" in jan.resumo.text()
    j.acao_flechas.setChecked(False)
    assert not j.acao_carga_flecha.isEnabled()
