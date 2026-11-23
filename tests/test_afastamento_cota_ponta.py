"""Pedido do Eng. Rodrigo (23/11/2026 12h53): «verifique o afastamento do texto das cotas»; regra de 22/11: texto nunca
colado na linha. Oráculo à mão (cm de papel do detalhe da viga, texto de 0,2): a cota da ponta solta na posição
padrão fica 0,40 acima da barra; o texto vai 0,10 (1 mm) acima da barra e o topo dele (0,10 + 0,20 = 0,30) fica 0,10
(1 mm) abaixo da linha. Antes: 0,34, com 0,08 e 0,06 (0,6 mm, colado)."""
from __future__ import annotations

import pytest

from estructo.aplicacoes import viga_desenho as vd


def test_cota_da_ponta_com_1mm_de_cada_lado():
    assert vd.COTA_SOBRE_BARRA == pytest.approx(0.40)
    assert vd.AFASTA_COTA == pytest.approx(0.10)
    assert vd.COTA_SOBRE_BARRA - vd.AFASTA_COTA - vd.T == pytest.approx(0.10)


def test_cota_do_estilo_com_1mm():
    from estructo.desenho.cotas import ParametrosCota
    from estructo.estilo_planta import EstiloPlanta
    assert ParametrosCota().afastamento_texto_mm == pytest.approx(1.0)
    assert EstiloPlanta().cota_afastamento_texto_mm == pytest.approx(1.0)
