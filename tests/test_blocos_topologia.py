"""Q.5g3 B5: otimização topológica (SIMP) do bloco sobre a malha do sólido, só para comparar.

Oráculos independentes do código da otimização:
- com densidade 1, a rigidez reduzida é exatamente a do R5 (`solido.preparar`), que tem testes próprios;
- densidade uniforme ρ0 com apoios rígidos (penalidade): o concreto todo fica com E·(Emin + ρ0³(1 − Emin)), e a
  flexibilidade é a do bloco cheio dividida por esse fator (escala linear da elasticidade, à mão);
- a sensibilidade ∂c/∂ρ̃e confere com a diferença central (c(ρ + h) − c(ρ − h))/2h;
- a solução ótima do bloco de 4 estacas com pilar central (Bendsøe e Sigmund, 2003, cap. 1; o mesmo caminho de carga
  do modelo de Blévot, bielas do pilar às estacas e tirantes no fundo): material nas bielas do pilar às estacas e no
  fundo entre as estacas, nada nos cantos do topo, e a flexibilidade final menor que a do bloco de densidade uniforme
  de mesmo volume.
"""
from __future__ import annotations

import numpy as np
import pytest

from estructo.fundacoes.blocos import topologia as tp
from tests.test_blocos_bielas import bloco_quatro, so_n

PASSO = 0.35


@pytest.fixture(scope="module")
def problema():
    return tp.preparar(bloco_quatro(), PASSO)


def test_densidade_um_e_o_solido_do_r5(problema):
    K1 = problema.matriz(np.ones(len(problema.volumes)))
    assert abs(K1 - problema.sistema.Kr).max() == pytest.approx(0.0, abs=1e-6 * problema.sistema.modulo)


def test_densidade_uniforme_escala_a_flexibilidade(problema):
    F = tp.cargas(problema, so_n(2000))
    c1, _, _ = tp.flexibilidade(problema, np.ones(len(problema.volumes)), F)
    rho0 = 0.5
    c05, _, _ = tp.flexibilidade(problema, np.full(len(problema.volumes), rho0), F)
    fator = tp.E_MIN + rho0 ** 3 * (1 - tp.E_MIN)            # 0,125 (à mão)
    assert c05 == pytest.approx(c1 / fator, rel=1e-4)


def test_sensibilidade_igual_a_diferenca_central(problema):
    F = tp.cargas(problema, so_n(2000))
    rng = np.random.default_rng(7)
    rho = rng.uniform(0.3, 0.9, len(problema.volumes))
    _, dc, _ = tp.flexibilidade(problema, rho, F)
    h = 1e-4
    for e in np.flatnonzero(~problema.passivos)[[0, 10, 40]]:
        mais, menos = rho.copy(), rho.copy()
        mais[e] += h
        menos[e] -= h
        cm, _, _ = tp.flexibilidade(problema, mais, F)
        cn, _, _ = tp.flexibilidade(problema, menos, F)
        assert dc[e] == pytest.approx((cm - cn) / (2 * h), rel=1e-3)


def test_filtro_conserva_densidade_uniforme():
    c = np.array([[0.0, 0, 0], [0.1, 0, 0], [0.5, 0, 0]])
    H = tp.filtro(c, 0.2)
    assert np.allclose(H @ np.full(3, 0.4), 0.4)               # cada linha soma 1
    # elemento 0: pesos r − 0 = 0,2 (ele) e r − 0,1 = 0,1 (o vizinho); o de 0,5 m fica fora → 2/3 e 1/3
    assert H[0, 0] == pytest.approx(2 / 3) and H[0, 1] == pytest.approx(1 / 3) and H[0, 2] == 0


def test_bloco_de_quatro_estacas_acha_bielas_e_tirantes(problema):
    b = bloco_quatro()
    r = tp.otimizar(b, so_n(2000), fracao=0.3, passo=PASSO, problema=problema, max_iter=40)
    v, d, c = problema.volumes, r.densidade, problema.centros
    assert float(v @ d) / v.sum() == pytest.approx(0.3, rel=2e-3)        # volume pedido
    assert r.historico[-1] < 0.8 * r.historico[0]       # 1.ª iteração: densidade uniforme no volume pedido
    # biela: segmento da estaca (±0,75; ±0,75; 0) ao pilar (±0,10; ±0,10; 1,10), elementos a menos de 0,2 m
    a, bb = np.array([0.75, 0.75, 0.0]), np.array([0.10, 0.10, 1.10])
    q = np.abs(c)
    t = np.clip(((q - a) @ (bb - a)) / ((bb - a) @ (bb - a)), 0, 1)
    dist = np.linalg.norm(q - (a + t[:, None] * (bb - a)), axis=1)
    biela = (dist < 0.2) & ~problema.passivos
    canto_topo = (c[:, 2] > 0.8) & (q[:, 0] > 0.9) & (q[:, 1] > 0.9)
    assert biela.any() and canto_topo.any()
    media = float(v[~problema.passivos] @ d[~problema.passivos]) / v[~problema.passivos].sum()   # ≈ 0,17
    assert d[biela].mean() > 2 * media                   # malha grossa (0,35 m): a biela sai borrada, mas concentrada
    assert d[canto_topo].max() < 0.05
    tirante = (c[:, 2] < 0.35) & (np.abs(q[:, 1] - 0.75) < 0.2) & (q[:, 0] < 0.4) & ~problema.passivos
    assert tirante.any() and d[tirante].mean() > media    # fundo entre duas estacas, na linha delas
    assert any("só para comparar" in a_ for a_ in r.avisos)


def test_entradas_recusadas():
    with pytest.raises(ValueError, match="fração"):
        tp.otimizar(bloco_quatro(), so_n(2000), fracao=1.0)
    from estructo.fundacoes.blocos.contrato import Carregamento
    with pytest.raises(ValueError, match="nada a otimizar"):
        tp.otimizar(bloco_quatro(), Carregamento("C", {}, com_peso_proprio=True), passo=PASSO)


def test_densidade_ao_longo_das_barras_da_trelica(problema):
    """As bielas do B3 do mesmo bloco passam por onde a otimização pôs material: densidade média ao longo delas acima
    da média do bloco; as barras sem força ficam de fora."""
    from estructo.fundacoes.blocos import bielas as bt
    b = bloco_quatro()
    r = tp.otimizar(b, so_n(2000), fracao=0.3, passo=PASSO, problema=problema, max_iter=40)
    tre = bt.calcular(b, so_n(2000), beta=1.0, d_linha=0.1, tg_min=1.0)
    linhas = tp.densidade_nas_barras(r, tre)
    v = problema.volumes
    media = float(v @ r.densidade) / v.sum()
    bielas = [x for x in linhas if x.tipo == "biela"]
    assert bielas and all(x.forca < 0 for x in bielas)
    assert np.mean([x.densidade for x in bielas]) > media
    assert len(linhas) == sum(1 for x in tre.barras if abs(x.forca) >= 1e-6 and x.barra.ativa)


def test_aba_topologia_na_janela_do_solido(qtbot):
    """Q.5g3b: a aba «Topologia (B5)» otimiza a combinação mostrada, desenha só os elementos com ρ ≥ limite e lista a
    densidade ao longo das barras da treliça; o limite muda o desenho sem recalcular."""
    from estructo_ui.blocos.campo_tensoes import JanelaBlocoFlexivel
    j = JanelaBlocoFlexivel(bloco_quatro(), so_n(2000), passo=PASSO)
    qtbot.addWidget(j)
    j.otimizar_topologia()
    r = j.topologia
    assert r is not None and r.fracao == pytest.approx(0.30)
    assert j.tab_b5.rowCount() == len(j.barras_b5) > 0
    assert "Só compara" in j.resumo_b5.text()
    img = j.vista_topologia.imagem(480, 360)
    cores = {img.pixel(x, y) for x in range(0, 480, 12) for y in range(0, 360, 12)}
    assert len(cores) > 8
    j.limite_b5.setValue(0.9)                                  # só redesenha
    assert j.topologia is r and j.vista_topologia.opcoes["limite"] == pytest.approx(0.9)
