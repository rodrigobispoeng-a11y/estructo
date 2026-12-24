"""D-2900: o negativo sobre o pilar com capitel da laje maciça usa a altura do capitel só nas linhas da malha que passam por
dentro dele; ao lado e logo depois da borda, a da laje. Oráculos à mão, sem o código do Estructo.

Laje de 16 cm, capitel de 1,60 × 1,60 m com 26 cm de altura total centrado em (5; 5): de 4,20 a 5,80. C30, CA-50, c = 2,5 cm.
Flexão por metro (NBR 6118:2023, 17.2.2, retângulo de 0,8x com 0,85·fcd):
  14,571·x·(d − 0,4x) = Md (MN·m/m); As = 14,571·x/434,78.
Mínima (Tabela 19.1, C30): 0,15 % da seção: laje 2,40 cm²/m, capitel 3,90 cm²/m.

1. Linha ao lado do capitel (y = 6,30), Md = 40 kN·m/m, ø 10 (d = 0,16 − 0,025 − 0,005 = 0,130 m):
   5,8286x² − 1,89423x + 0,040 = 0 → x = (1,89423 − √(3,58811 − 0,93257))/11,6571 = 0,022703 m; As = 7,609 cm²/m.
   Com a altura do capitel (d = 0,230 m) sairiam só 4,08 cm²/m, 46 % a menos.
2. Linha ao lado com Md = 5 kN·m/m: fica a mínima da laje, 2,40, e não a do capitel, 3,90.
3. Linha que cruza o capitel com 45 kN·m/m no pilar e 40 na laje, depois da borda: manda a borda. No pilar, com d = 0,230:
   As ≈ 4,61; na borda, os 7,609 do item 1.
4. A mesma linha com 5 kN·m/m depois da borda: manda o pilar, com a altura do capitel.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fx
from estructo.lajes import lisa as ls

PAR = dm.ParametrosLaje(fck=30.0, cobrimento=0.025, bitolas=(10.0,), espacamentos=dm.SERIE_ESCRITORIO,
                        bitola_minima_negativo=6.3)
PAINEL = SimpleNamespace(h=0.16)
CAPITEL = (4.20, 4.20, 5.80, 5.80)


def _as_mao(md: float, d: float) -> float:
    k = 0.85 * 30 / 1.4 * 0.8
    x = (k * d - math.sqrt((k * d) ** 2 - 4 * 0.4 * k * md / 1000)) / (2 * 0.4 * k)
    return k * x / (500 / 1.15) * 1e4


def _linha(y: float, m: float) -> fx.Faixa:
    return fx.Faixa("x", y, 0.35, m)


def _camada(linha, *em_volta):
    return ls.camada_da_linha(linha, PAINEL, "x", PAR, CAPITEL, 0.26, list(em_volta))


def test_a_linha_ao_lado_do_capitel_leva_a_altura_da_laje():
    assert _as_mao(40.0, 0.130) == pytest.approx(7.609, abs=2e-3)
    cam = _camada(_linha(6.30, 40.0), _linha(6.30, 40.0))
    assert cam.d == pytest.approx(0.130) and cam.as_calc == pytest.approx(7.609, rel=5e-3)
    assert cam.as_efetiva >= 7.609 - 1e-3
    assert _camada(_linha(6.30, 5.0)).as_necessaria == pytest.approx(2.40)


def test_na_linha_do_capitel_vale_o_maior_entre_o_pilar_e_a_borda():
    borda = _camada(_linha(5.25, 45.0), _linha(5.25, 40.0))
    assert borda.md == pytest.approx(40.0) and borda.as_calc == pytest.approx(7.609, rel=5e-3)
    pilar = _camada(_linha(5.25, 45.0), _linha(5.25, 5.0))
    assert pilar.d == pytest.approx(0.230) and pilar.as_calc == pytest.approx(_as_mao(45.0, 0.230), rel=5e-3)
    assert _as_mao(45.0, 0.230) == pytest.approx(4.61, abs=0.02)


def test_a_linha_da_malha_dividida_usa_a_borda_da_faixa_em_que_esta():
    # a linha de 5,425 só existe no capitel; a de 5,25 tem 0,35 m e vai até 5,425
    assert _camada(_linha(5.425, 45.0), _linha(5.25, 40.0)).md == pytest.approx(40.0)
    assert _camada(_linha(5.60, 45.0), _linha(5.25, 40.0)).md == pytest.approx(45.0)


def test_modelo_de_lajes_especiais_como_as_faixas_do_tqs():
    """Laje lisa do Tipo (`tools.obra_padrao_lajes_tqs`): cada linha tem o aço que a seção dela pede, e longe do capitel a faixa é a mínima
    da laje (o TQS dá 2,40 em X), não a do capitel."""
    from estructo.lajes import processamento as lp
    from tools.obra_padrao_lajes_tqs import projeto_lajes
    proj = projeto_lajes(False)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    laje = next(iter(lp.processar_pavimento(proj, ed, pav.id).lajes.values()))
    do_p6 = [f for f in laje.faixas_pilar if (f.pilar, f.direcao) == ("P6", "x")]
    assert min(f.camada.as_necessaria for f in do_p6) == pytest.approx(2.40, abs=0.01)
    fck, d_laje = 30.0, 0.13
    for f in do_p6:
        for linha in f.alinhamentos:
            if not 4.20 <= linha.coord <= 5.80:
                assert f.camada.as_efetiva >= dm.as_flexao(linha.m, 0.16, d_laje, fck, 500.0) - 0.05, linha
    assert max(f.camada.d for f in do_p6) > 0.20
