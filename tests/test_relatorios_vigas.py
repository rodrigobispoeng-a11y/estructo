"""R.2 (28/11/2026): relatório de vigas da janela de Relatórios (grupo por pavimento, página da viga por seção e vão).

Pedido do Eng. Rodrigo (28/11/2026, 11h29 a 11h39 Cuiabá): relatório por grupo com indicação visual do aproveitamento e
das taxas, objetivo, com clique para descer ao detalhe.

Caso: `test_fatia_viga_grelha.caso(q=20)` — V1 20 × 50 biapoiada em P1 e P2 (20 × 20), L = 5,00 m entre eixos, C30,
CA-50, 20 kN/m permanentes, sem peso próprio. Oráculos à mão (sem o código):
- Md do vão = 1,4·2·M_MEIO (M_MEIO da fatia, com as molas G7 do apoio; conferido em test_fatia_viga_grelha);
- VRd2 = 0,27·αv2·fcd·bw·d, αv2 = 1 − fck/250 = 0,88, fcd = 30/1,4 MPa (NBR 6118:2023, 17.4.2.2, modelo I), com o d
  da seção (o próprio resultado: d depende do arranjo);
- ρ = (As + As′)/Ac, Ac = 20·50 = 1000 cm² (17.3.5.2.4);
- limite de flecha ℓ/250 com ℓ o vão efetivo: ℓ0 = 5,00 − 0,20 = 4,80 m, a = mín(0,20/2; 0,3·0,50) = 0,10 m de cada
  lado, ℓef = 5,00 m (14.6.2.4), limite = 5,00/250 = 0,020 m (13.3, Tabela 13.3).
"""
from __future__ import annotations

import pytest

from estructo import execucao_global as eg
from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp
from estructo.vigas import processamento as pr

from test_fatia_viga_grelha import M_MEIO, caso

pytestmark = pytest.mark.usefixtures("vigas_materiais_classe_antes_d2429")   # D-2429


@pytest.fixture(scope="module")
def global_vigas():
    proj, ed, ter, v = caso(q=20.0)
    r = eg.ResultadoGlobal((eg.VIGAS,))
    r.vigas = {ter.id: pr.processar_pavimento(proj, ed, ter.id)}
    return ed, ter, v, r


def test_resumo_da_viga_contra_a_conta_a_mao(global_vigas):
    _ed, _ter, v, r = global_vigas
    vp = next(iter(r.vigas.values())).vigas[v.id]
    rv = rgp.resumo_da_viga(vp)
    assert rv.secao == "20X50" and rv.comprimento == pytest.approx(5.0) and len(rv.vaos) == 1
    vao = next(s for s in rv.secoes if s.rotulo.startswith("Vão"))
    assert vao.md == pytest.approx(1.4 * 2 * M_MEIO, rel=1e-6)
    assert vao.rho == pytest.approx((vao.as_adot + vao.as_comp) / (20 * 50), rel=1e-9)
    assert vao.as_adot == pytest.approx(max(vao.as_calc, vao.as_min))
    (v1,) = rv.vaos
    d = vp.dimensionamento.cortante[0].cortante.d                    # cm
    vrd2 = 0.27 * (1 - 30 / 250) * (30 / 1.4 / 10) * 20 * d           # kN (fcd em kN/cm²)
    assert v1.vrd2 == pytest.approx(vrd2, rel=1e-6)
    assert v1.livre == pytest.approx(4.80) and v1.vao_ef == pytest.approx(5.00)
    assert v1.flecha_den == 250 and v1.flecha_lim == pytest.approx(5.00 / 250)
    assert v1.flecha_rel == pytest.approx(v1.flecha / 0.020)
    assert rv.vsd_vrd2_max == pytest.approx(v1.vsd / vrd2, rel=1e-6)
    assert v1.estribo.startswith("2 ramos") and v1.asw > 0
    assert rv.rho_max == max(s.rho for s in rv.secoes)


def test_paginas_de_vigas(global_vigas):
    ed, ter, v, r = global_vigas
    ctx = rr.Contexto(ed, r)
    grupo = rr.pagina("grupo/vigas", ctx)
    assert f"estructo:viga/{v.id}" in grupo and ter.nome in grupo and "VSd/VRd2 máx" in grupo
    viga = rr.pagina(f"viga/{v.id}", ctx)
    for t in ("Flexão (seções de cálculo)", "Cortante e torção por vão", "Flechas (ELS-DEF)", "ℓ/250", "2 ramos"):
        assert t in viga, t
    assert [t for t, _a in rr.trilha(f"viga/{v.id}", ctx)] == ["Relatórios", "Vigas", "Viga V1"]
    # atalhos (28/11/2026, «faça o mesmo para os outros elementos»): 3D com os apoios, Diagramas da viga, pórtico
    assert f"acao:3d/{v.id}" in viga and f"acao:diagramas/{v.id}" in viga and f"acao:esforcos/{v.id}" in viga


def test_viga_sem_dimensionamento_na_pagina():
    from types import SimpleNamespace as NS
    vp = NS(viga_id="v9", nome="V9", entrada=None, dimensionamento=None, ok=False, erro="sem apoio", flechas=())
    rv = rgp.resumo_da_viga(vp)
    assert rv.erro == "sem apoio" and rv.rho_max is None and rv.vsd_vrd2_max is None
