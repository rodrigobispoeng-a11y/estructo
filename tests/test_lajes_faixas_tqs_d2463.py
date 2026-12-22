"""D-2463 (VI.11e3c): aço das maciças como as faixas FAP/FAN do TQS, três critérios (desligados por padrão).

Oráculos: contas à mão abaixo (NBR 6118:2023 17.2.2, seção retangular de 1 m, λ = 0,8, αc = 0,85; 17.3.5.2.1) e os
valores que o TQS V25 grava nas faixas da EST-OP-LAJES (Cobertura, maciça de h = 10 cm, c = 2,5 cm, C30, CA-50, com a
conversão em kgf/cm² da D-2430):

1. Altura útil (`lajes_altura_util_camadas_tqs`): nas 165 faixas maciças d em x = h − c − φ/2 e d em y = h − c − 1,0 −
   φ/2, positivos e negativos: ø6,3 → 7,185 / 6,185 cm; ø8 → 7,1 / 6,1 cm (faixa negativa L1–L4 do TQS, d = 6,1).
2. Mínima (`lajes_minima_md_min_tqs`): Md,mín = 0,8·W0·fctk,sup; W0 = 100 × 10²/6 = 1666,67 cm³; fctk,sup = 37,654
   kgf/cm² nos critérios do TQS (1,3 × 0,3 × 30^(2/3) × 10) → Md,mín = 50 205 kgf·cm/m = 4,9234 kN·m/m.
   Com d = 7,185: 0,68 × 2,101425 × 100 × x × (7,185 − 0,4x) = 492,34 kN·cm → 0,4x² − 7,185x + 3,4454 = 0 →
   x = 0,4934 cm; z = 6,9876 cm; As = 492,34 / (6,9876 × 42,6376) = 1,6525 cm²/m (o TQS grava 1,652 na borda da L1);
   com d = 6,185: x = 0,5799; z = 5,953; As = 1,9396 (o TQS grava 1,940). Maior que ρmín·h = 0,15 % × 100 × 10 = 1,50.
3. Faixa única (`lajes_faixa_unica_media_tqs`): com todas as faixas até Mlim = M̄·(1 + %M2), Md = M̄ = maior(%M1·Mmáx;
   média ponderada), como a faixa de 485 cm do TQS nas lajes de canto (Mk = 0,85 × Mmáx).
"""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fx


def _par(**kw):
    return dm.ParametrosLaje(fck=30.0, cobrimento=0.025, materiais_kgf_tqs=True, **kw)


def test_altura_util_pela_direcao_como_o_tqs():
    par = _par(camadas_tqs=True)
    assert par.altura_util(0.10, 6.3, "x") == pytest.approx(0.07185)
    assert par.altura_util(0.10, 6.3, "y") == pytest.approx(0.06185)
    assert par.altura_util(0.10, 8.0, "y") == pytest.approx(0.061)
    assert par.altura_util(0.26, 12.5, "y") == pytest.approx(0.21875)     # capitel do Tipo (h 26): 21,875 no TQS


def test_md_minimo_e_minima_como_o_tqs():
    par = _par(minima_md_min_tqs=True)
    assert dm.md_minimo(0.10, par) == pytest.approx(0.8 * 1666.667e-6 * 37.654 * 98.0665, rel=1e-4)
    assert dm.md_minimo(0.10, par) == pytest.approx(4.9234, abs=1e-3)
    cx = dm._camada(dm.POSITIVA_2D, "x", dm.INFERIOR, 1.0, 0.10, 0.07185, 1.005, "Tabela 19.1", 0.20, 12.5, par)
    cy = dm._camada(dm.NEGATIVA_BORDA, "y", dm.SUPERIOR, 1.0, 0.10, 0.06185, 1.005, "Tabela 19.1", 0.20, 12.5, par)
    assert cx.as_min == pytest.approx(1.6525, abs=1e-3) and "D-2463" in cx.regra_min
    assert cy.as_min == pytest.approx(1.9396, abs=1e-3)
    # h = 16 (Tipo): em x manda ρmín·h = 2,40 (o TQS grava 2,400); em y o Md,mín com d = 12,185 (o TQS grava 2,487)
    c16x = dm._camada(dm.POSITIVA_2D, "x", dm.INFERIOR, 1.0, 0.16, 0.13185, 1.608, "", 0.20, 20.0, par)
    c16y = dm._camada(dm.POSITIVA_2D, "y", dm.INFERIOR, 1.0, 0.16, 0.12185, 1.608, "", 0.20, 20.0, par)
    assert c16x.as_min == pytest.approx(2.40, abs=1e-3)
    assert c16y.as_min == pytest.approx(2.487, abs=2e-3)
    # secundária de laje em uma direção: fica a Tabela 19.1
    sec = dm._camada(dm.SECUNDARIA, "y", dm.INFERIOR, 1.0, 0.10, 0.06185, 0.9, "x", 0.33, 12.5, par)
    assert sec.as_min == pytest.approx(0.9)
    # desligado: a mínima que veio
    sem = dm._camada(dm.POSITIVA_2D, "x", dm.INFERIOR, 1.0, 0.10, 0.07185, 1.005, "x", 0.20, 12.5, _par())
    assert sem.as_min == pytest.approx(1.005)


def _painel():
    from estructo.lajes import painel as pn
    apoios = {lado: pn.Apoio(lado, "v", "V", 0.20, 0.025) for lado in ("x0", "x1", "y0", "y1")}
    return pn.Painel("l", "L1", 0.0, 0.0, 5.0, 5.0, 0.10, apoios, 2.0)


def test_dimensionar_com_as_camadas_do_tqs():
    from estructo.lajes import esforcos as es
    p = _painel()
    mom = es.MomentosLaje(positivo={"x": 5.437, "y": 5.361}, negativo={k: 8.735 for k in p.apoios}, barras=1)
    dim = dm.dimensionar(p, mom, _par(camadas_tqs=True))
    x = next(c for c in dim.camadas if c.face == dm.INFERIOR and c.direcao == "x")
    y = next(c for c in dim.camadas if c.face == dm.INFERIOR and c.direcao == "y")
    assert x.d == pytest.approx(0.10 - 0.025 - x.bitola / 2000)
    assert y.d == pytest.approx(0.10 - 0.025 - 0.010 - y.bitola / 2000)          # 6,185 com ø6,3 (TQS)
    neg_y = dim.camada(dm.NEGATIVA_BORDA, "y0")
    neg_x = dim.camada(dm.NEGATIVA_BORDA, "x0")
    # Md 8,735 kN·m/m em y: ø8 (6,3 daria s < 10 cm), d = 6,1 cm como a faixa L1–L4 do TQS (As 3,621)
    assert neg_y.bitola == 8.0 and neg_y.d == pytest.approx(0.061)
    assert neg_y.as_calc == pytest.approx(3.621, abs=0.01)
    assert neg_x.d == pytest.approx(0.10 - 0.025 - neg_x.bitola / 2000)
    # desligado: principal embaixo (d1), secundária por cima (d2 = h − c − φp − φs/2), negativos d = h − c − φ/2
    dim0 = dm.dimensionar(p, mom, _par())
    neg0 = dim0.camada(dm.NEGATIVA_BORDA, "y0")
    assert neg0.d == pytest.approx(0.10 - 0.025 - neg0.bitola / 2000)


def test_continuidade_com_d_da_direcao():
    p = _painel()
    cam = dm.dimensionar_continuidade(p, "y1", 8.735, p, "y0", 8.0, _par(camadas_tqs=True))
    assert cam.d == pytest.approx(0.061) and cam.as_calc == pytest.approx(3.621, abs=0.01)


def _faixas(ms, b=0.35):
    return [fx.Faixa("x", 0.35 * (k + 1), b, m) for k, m in enumerate(ms)]


def test_faixa_unica_com_a_media_como_o_tqs():
    # Mmáx 6,0; média 4,4; %M1 = 0,85 → M̄ = 5,1; Mlim = 5,1 × 1,3 = 6,63 > 6,0: uma faixa só, Md = M̄
    g = fx.agrupar(_faixas([3.0, 5.0, 6.0, 5.0, 3.0]), 0.85, 0.30)
    assert g.unica and g.md_zona_max == pytest.approx(6.0)           # desligado: Mmáx
    g.media_na_unica()
    assert g.md_zona_max == pytest.approx(5.1)
    assert len(g.zona_max) == 5 and g.demais == []
    # com uma faixa acima de Mlim (%M2 = 5 %: Mlim = 8,4 < 10) não muda: zona do máximo com Mmáx
    g2 = fx.agrupar(_faixas([1.0, 1.0, 10.0, 1.0, 1.0]), 0.80, 0.05)
    g2.media_na_unica()
    assert not g2.unica and g2.md_zona_max == pytest.approx(10.0)


def test_media_com_o_piso_do_md_minimo():
    # D-2464, à mão: m = 1, 2, 5, 6, 4 e Md,mín = 4 → 4, 4, 5, 6, 4: média 23/5 = 4,6; sem piso 18/5 = 3,6; 0,70·6 = 4,2
    ms = [1.0, 2.0, 5.0, 6.0, 4.0]
    assert fx.agrupar(_faixas(ms), 0.70, 0.50).m_barra_media == pytest.approx(4.2)
    g = fx.agrupar(_faixas(ms), 0.70, 0.50, piso=4.0)
    assert g.media == pytest.approx(4.6) and g.m_barra_media == pytest.approx(4.6)
    # larguras diferentes: (4·0,175 + 6·0,35)/0,525 = 5,3333; o Mmáx e os momentos das faixas não mudam
    fs = [fx.Faixa("x", 0.1, 0.175, 1.0), fx.Faixa("x", 0.4, 0.35, 6.0)]
    g = fx.agrupar(fs, 0.80, 0.30, piso=4.0)
    assert g.media == pytest.approx(5.3333, abs=1e-4) and g.m_max == 6.0 and g.faixas[0].m == 1.0


def test_media_dentro_das_faixas_entre_capiteis_e_furos():
    # D-2465, à mão: linhas a 0,35 m; capitel de 1,05 a 1,75 (linhas 3, 4 e 5). M̄ (%M1 = 0,80):
    # antes (2, 4): maior(3,2; 3,0) = 3,2; capitel (9, 10, 9): maior(8,0; 28/3) = 9,333; depois (4, 2): 3,2
    ms = [2.0, 4.0, 9.0, 10.0, 9.0, 4.0, 2.0]
    g = fx.agrupar(_faixas(ms), 0.80, 0.30)
    g.media_na_unica(((1.05, 1.75),))
    assert g.unica and [round(m, 3) for _a, _b, m in g.divisoes] == [3.2, 9.333, 3.2]
    assert g.md_zona_max == pytest.approx(28 / 3)
    assert g.divisoes[1][:2] == pytest.approx((0.875, 1.925))
    # sem furo nem capitel, a média da laje inteira (D-2463): maior(8,0; 40/7) = 8,0
    g = fx.agrupar(_faixas(ms), 0.80, 0.30)
    g.media_na_unica()
    assert g.divisoes == [] and g.md_zona_max == pytest.approx(8.0)


def test_linha_curta_do_capitel_fora_da_media():
    # as linhas 9, 10 e 9 têm 5 m; a de m = 0 só existe no capitel (1,6 m): média 28/3, não 28/4
    import dataclasses
    fs = [dataclasses.replace(f, comprimento=5.0) for f in _faixas([2.0, 9.0, 10.0, 9.0, 2.0])]
    fs.append(fx.Faixa("x", 0.875, 0.175, 0.0, comprimento=1.6))
    g = fx.agrupar(fs, 0.80, 0.30)
    g.media_na_unica(((0.70, 1.40),))
    assert g.md_zona_max == pytest.approx(28 / 3)


def test_retangulos_dos_capiteis():
    from types import SimpleNamespace

    from estructo.lajes import processamento as pl
    laje = SimpleNamespace(espessura_capitel=0.26, capiteis_macica=[[(4.2, 4.2), (5.8, 4.2), (5.8, 5.8), (4.2, 5.8)]])
    assert pl._retangulos_dos_capiteis(laje) == [(4.2, 4.2, 5.8, 5.8)]
    laje.espessura_capitel = 0.0
    assert pl._retangulos_dos_capiteis(laje) == []


def test_criterios_ligados_por_padrao(lajes_padrao_tqs_d2463):
    # Eng. Rodrigo, 22/12/2026: os três ligados (cartão da D-2463); o piso ligado e %M1 = 80 % (cartão da D-2465)
    for chave in ("lajes_altura_util_camadas_tqs", "lajes_faixa_unica_media_tqs", "lajes_minima_md_min_tqs",
                  "lajes_faixas_media_md_min_tqs"):
        d = cr.POR_CHAVE[chave]
        assert d.tipo == "sim/não" and d.padrao is True
    assert cr.POR_CHAVE["lajes_faixas_pm1"].padrao == pytest.approx(0.80)


def test_padrao_novo_chega_ao_valor_efetivo(lajes_padrao_tqs_d2463):
    assert cr.valor_efetivo("lajes_minima_md_min_tqs", [], "NBR 6118:2023").valor is True
    assert cr.valor_efetivo("lajes_faixas_media_md_min_tqs", [], "NBR 6118:2023").valor is True
    assert cr.valor_efetivo("lajes_faixas_pm1", [], "NBR 6118:2023").valor == pytest.approx(0.80)
