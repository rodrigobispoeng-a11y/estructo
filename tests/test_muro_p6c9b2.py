"""P.6c9b2: Central e janela "Calcular muro" com o muro integrado (esforços do global, estabilidade do S.7f).

Oráculo [C] à mão, no muro do `test_muro_p6c9a` (H = 3,0; h = 0,4; B = 2,0; a = 0,3; t = 0,2; talão 1,5 m; Rankine,
γ = 18 kN/m³, φ' = 30°, Ka = 1/3; q = 10 kPa; δ da base = 20°; topo livre), por metro, pelo plano vertical no fim
do talão (Das, *Principles of Foundation Engineering*, 7.ª ed., cap. 8; os pesos e o empuxo sem q estão no
`test_muro_estabilidade_s7f`: N = 103,2 kN, ΣW·x = 112,95 kN·m, E = 27,0 kN a 1,0 m):
- sobrecarga: empuxo Ka·q·H = 10,0 kN a 1,5 m; peso de q sobre o talão 10·1,5 = 15,0 kN a x = 1,25 m;
- tombamento (isolado em balanço, D-362, sem o peso de q, favorável): FS = 112,95/(27,0 + 15,0) = 2,6893;
- deslizamento no modelo (combinação característica com q inteira; o modelo tem q num caso só, com o peso sobre o
  talão): FS = 118,2·tg 20°/37,0 = 43,0213/37,0 = 1,16274; no isolado (D-34: o peso de q é favorável e sai):
  FS = 103,2·tg 20°/37,0 = 37,5617/37,0 = 1,01518. A envoltória (D-380) é a do isolado, 1,01518;
- e/B no modelo: M = 112,95 + 15·1,25 − 42,0 = 89,70; x = 89,70/118,2 = 0,758883; e = 0,241117; e/B = 0,120558;
  no isolado sem o peso de q: M = 70,95; x = 0,6875; e = 0,3125; e/B = 0,15625 (o pior, D-380);
- σmáx com q: 118,2/2·(1 + 6·0,241117/2) = 59,1·1,723351 = 101,850 kPa (igual nos dois).
"""
from __future__ import annotations

import math

import pytest

from estructo.fundacoes.muros import central as mc
from estructo.fundacoes.muros import dimensionamento as dm
from estructo.fundacoes.muros import integrado as ig

from tests.test_muro_p6c9a import _modelo

TG20 = math.tan(math.radians(20.0))


@pytest.fixture(scope="module")
def caso():
    proj, ed, m, _snap, _res = _modelo(tamanho=0.5)
    m.drenagem_eficaz = True
    return proj, ed, m, mc.calcular_muro(proj, ed, m)


def _checks(r):
    (et,) = r.estabilidade.etapas
    return {c["verificacao"]: c for c in et.checks}


def test_central_calcula_o_integrado_pelo_global(caso):
    _proj, _ed, _m, r = caso
    assert r.erro is None, r.erro
    assert r.origem == mc.GLOBAL
    (et,) = r.estabilidade.etapas
    assert et.etapa == "Obra pronta (modelo global), trecho 1"
    assert [e.etapa for e in r.dimensionamento.etapas] == [dm.ETAPA_GLOBAL]
    assert ig.ESTABILIDADE_INTEGRADO in r.estabilidade.hipoteses
    assert not any(h.startswith("muro isolado") for h in r.estabilidade.hipoteses + tuple(r.dimensionamento.hipoteses))


def test_estabilidade_integrada_a_mao(caso):
    _proj, _ed, _m, r = caso
    c = _checks(r)
    assert c["FS tombamento"]["valor"] == pytest.approx(112.95 / 42.0, rel=1e-6)
    assert "D-362" in c["FS tombamento"]["detalhe"]
    assert c["FS deslizamento"]["valor"] == pytest.approx(103.2 * TG20 / 37.0, rel=1e-4)      # o isolado (D-380)
    assert "D-380" in c["FS deslizamento"]["detalhe"]
    assert c["Excentricidade e/B"]["valor"] == pytest.approx(0.15625, rel=1e-4)               # o isolado (D-380)
    assert c["Tensão na base σmáx"]["valor"] == pytest.approx(101.85, rel=1e-4)


def test_o_modelo_sozinho_da_o_valor_com_q_inteira(caso):
    """Sem a envoltória do isolado (o modelo da etapa, com o topo tratado como travado), o S.7f dá os valores do
    modelo com o peso de q sobre o talão."""
    from estructo.analitico import estabilidade_muro as em
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.analitico import combinacoes as cm
    proj, ed, m, _r = caso
    (md_,) = ig.modelos_do_muro(proj, ed, m)
    c = next(x for x in md_.combinacoes if x.finalidade == cb.CARACTERISTICA
             and dict(x.parcelas).get("Sobrecarga no aterro") == 1.0 and "Variável" not in dict(x.parcelas))
    (t,) = em.verificar(proj, ed, md_.snap, m, c, cm.combinar(md_.resultados, c).deslocamentos, md_.etapa,
                        md_.travadas)
    v = {k["verificacao"]: k["valor"] for k in t.checks}
    assert v["FS deslizamento"] == pytest.approx(118.2 * TG20 / 37.0, rel=1e-4)
    assert v["Excentricidade e/B"] == pytest.approx(0.241117 / 2.0, rel=1e-4)


def test_drenagem_diferente_do_muro_e_erro(caso):
    proj, ed, m, _r = caso
    r = mc.calcular_muro(proj, ed, m, drenagem_eficaz=False)
    assert r.erro is not None and r.origem == mc.GLOBAL


def test_janela_mostra_a_origem_e_as_hipoteses(caso, qtbot):
    from estructo_ui.janelas import calculo_muro as jc
    proj, ed, m, _r = caso
    j = jc.JanelaCalculoMuro(proj, ed, ed.pavimentos[0].id, m)
    qtbot.addWidget(j)
    assert j.resultado is not None and j.resultado.erro is None
    assert f"Esforços e reações do solo: {mc.GLOBAL}." in j.resumo.text()
    hips = [j.hipoteses.item(i).text() for i in range(j.hipoteses.count())]
    assert ig.ESTABILIDADE_INTEGRADO in hips and ig.HIPOTESE in hips and len(hips) == len(set(hips))


def test_o_arranjo_do_global_vai_para_o_detalhamento(caso):
    from estructo.aplicacoes import do_modelo as dmo
    _proj, _ed, m, r = caso
    d = dmo.dados_do_muro(m, r)
    assert d.arranjo == r.dimensionamento.arranjo and d.muro == m
