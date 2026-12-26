"""AUD (24/12/2026): a memória de cálculo do bloco escrevia «NÃO ATENDE» sem haver falha. Três causas, no passo «Bielas e
tirantes»: a faixa em duas camadas (duas peças) entrava com a área de uma camada só; o tirante mais forte era comparado com
a faixa mais fraca, de outra linha de estacas; e a escora horizontal entre estacas (D-480) entrava como biela, com θ = 0.

Oráculo à mão, com CA-50 (fyd = 500/1,15/10 = 43,478 kN/cm²), treliça escrita no teste:
- linha y = −0,6: T = 600 kN, As,nec = 13,80 cm²; faixa de 4 + 3 ø16 em duas camadas = 7·2,0106 = 14,07 cm² (uma camada
  tem 8,04 cm²): atende;
- linha y = +0,6: T = 200 kN, As,nec = 4,60 cm²; faixa de 4 ø12,5 = 4·1,2272 = 4,909 cm²: atende;
- governa a maior relação As,nec/As,ef: 13,80/14,07 = 0,981 contra 4,60/4,909 = 0,937;
- biela com θ = 45° (tg θ = 1) e escora entre as estacas com θ = 0: vale a biela.
"""
from __future__ import annotations

import math
from types import SimpleNamespace as NS

import pytest

from estructo import memoria as me
from estructo.fundacoes.blocos import bielas as bi
from estructo.fundacoes.blocos import memoria_bloco as mb
from estructo.fundacoes.blocos.armacao import Peca

FYD = 500 / 1.15 / 10
A16, A125 = math.pi * 1.6 ** 2 / 4, math.pi * 1.25 ** 2 / 4


def _item(t_forte=600.0, extra=(), pecas=None):
    """Quatro estacas em (±0,6; ±0,6), pilar no centro, z = 0,6·√2 (bielas a 45°)."""
    xy = ((-0.6, -0.6), (0.6, -0.6), (-0.6, 0.6), (0.6, 0.6))
    nos = [bi.No(f"E{i + 1}", (x, y, 0.0), "estaca", f"E{i + 1}") for i, (x, y) in enumerate(xy)]
    nos.append(bi.No("P1", (0.0, 0.0, 0.6 * math.sqrt(2)), "pilar", "P1"))
    barra = lambda i, j, tipo, f, th=None: bi.BarraResultado(bi.Barra(i, j, tipo), f, 1.2, th)
    barras = (barra(4, 0, "biela", -500.0, 45.0), barra(0, 1, "tirante", t_forte), barra(2, 3, "tirante", 200.0), *extra)
    trelica = bi.ResultadoBT(bi.ModeloBT(tuple(nos), tuple(b.barra for b in barras), 0.1, 0.8), "elástica", barras, 0.0)
    if pecas is None:
        pecas = (Peca("faixa x", 16.0, 4, None, (1, 1, 1), posicao=-0.6, camadas=2, camada=1),
                 Peca("faixa x", 16.0, 3, None, (1, 1, 1), posicao=-0.6, camadas=2, camada=2),
                 Peca("faixa x", 12.5, 4, None, (1, 1, 1), posicao=0.6))
    return NS(resultado=NS(combinacoes=[NS(combinacao="ELU1", trelica=trelica)], bloco=NS(fyk=500.0), tg_min=0.57),
              armacao=NS(pecas=pecas))


def _verif(item, nome):
    return next(b for b in mb._trelica(item).blocos if isinstance(b, me.Verificacao) and b.nome == nome)


def test_faixa_em_duas_camadas_soma_as_duas_e_cada_tirante_com_a_faixa_da_linha_dele():
    v = _verif(_item(), "Tirante em x")
    assert v.solicitante == pytest.approx(600 / FYD) and v.resistente == pytest.approx(7 * A16)
    assert v.situacao == me.ATENDE


def test_governa_a_linha_de_maior_relacao_e_nao_a_de_maior_forca():
    """Linha forte com 350 kN (8,05/14,07 = 0,57): governa a outra, 4,60/4,909 = 0,937."""
    v = _verif(_item(t_forte=350.0), "Tirante em x")
    assert v.solicitante == pytest.approx(200 / FYD) and v.resistente == pytest.approx(4 * A125)


def test_faixa_curta_continua_nao_atendendo():
    """T = 650 kN: As,nec = 14,95 cm² > 14,07 cm²."""
    assert _verif(_item(t_forte=650.0), "Tirante em x").situacao == me.NAO_ATENDE


def test_escora_horizontal_entre_estacas_nao_e_biela_inclinada():
    escora = bi.BarraResultado(bi.Barra(0, 3, "biela"), -80.0, 1.7, 0.0)
    v = _verif(_item(extra=(escora,)), "Inclinação da biela")
    assert v.resistente == pytest.approx(1.0) and v.situacao == me.ATENDE


def test_tirante_inclinado_nao_entra_na_faixa_de_x():
    """D-2072: o tirante da base do arranque vai à malha; não é comparado com a faixa em x."""
    inclinado = bi.BarraResultado(bi.Barra(0, 3, "tirante"), 900.0, 1.7)
    item = _item(extra=(inclinado,))
    assert _verif(item, "Tirante em x").solicitante == pytest.approx(600 / FYD)
    textos = [b.texto for b in mb._trelica(item).blocos if isinstance(b, me.Paragrafo)]
    assert any(t.startswith("Tirante inclinado em planta (ELU1)") and "20,70 cm²" in t for t in textos)
