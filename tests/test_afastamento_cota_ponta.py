"""Pedido do Eng. Rodrigo (23/11/2026 12h53): «verifique o afastamento do texto das cotas»; regra de 22/11: texto nunca
colado na linha. Oráculo à mão (cm de papel do detalhe da viga, texto de 0,2): a cota da ponta solta na posição
padrão fica 0,40 acima da barra. Desde 06/12/2026 (estilo de cota dos detalhes, o da seção do pilar, pedido do Eng.
Rodrigo) o valor fica do lado de fora da linha: base 0,10 (1 mm) acima dela, a 0,50 da barra. Antes (23/11 a 06/12):
entre a barra e a linha, 0,10 acima da barra e o topo 0,10 abaixo da linha."""
from __future__ import annotations

import pytest

from estructo.aplicacoes import viga_desenho as vd


def test_cota_da_ponta_com_1mm_da_linha():
    from types import SimpleNamespace
    from estructo.aplicacoes import pilar_detalhe as pd
    assert vd.COTA_SOBRE_BARRA == pytest.approx(0.40)
    assert vd.AFASTA_COTA == pytest.approx(0.10)
    det = pd._Det(50, 50, pd.ESTILOS[pd.MODELO_LANCE])
    vd._Viga._cota(SimpleNamespace(d=det), 1.0, 3.0, vd.COTA_SOBRE_BARRA, "41", 0.0)
    t = next(o.anotacao for o in det.objetos if o.anotacao is not None)
    assert t.pontos[0][1] / det.m == pytest.approx(0.40 + 0.10)


def test_cota_do_estilo_com_1mm():
    from estructo.desenho.cotas import ParametrosCota
    from estructo.estilo_planta import EstiloPlanta
    assert ParametrosCota().afastamento_texto_mm == pytest.approx(1.0)
    assert EstiloPlanta().cota_afastamento_texto_mm == pytest.approx(1.0)
