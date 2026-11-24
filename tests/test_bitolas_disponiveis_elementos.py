"""Revisão de otimização, item 6 (24/11/2026): as bitolas disponíveis do escritório (critério `bitolas_disponiveis`,
NBR 7480, Central › Armações) restringem a faixa de bitolas de TODOS os elementos pelo ponto único `ferros.filtrar`
(antes só pilares e muros). Regra: a faixa do elemento ∩ as disponíveis, na ordem da faixa; nada em comum = erro.

Oráculo (regra de conjunto, à mão): com o padrão do catálogo (todas as bitolas da NBR 7480 usadas pelo escritório),
cada faixa fica como era; sem a φ 16 no escritório, nenhuma faixa oferece 16.
"""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.desenho import ferros
from estructo.modelo import Criterio, Projeto

PADRAO = cr.POR_CHAVE["bitolas_disponiveis"].padrao
SEM_16 = tuple(b for b in PADRAO if b != 16.0)


def _faixas():
    from estructo.fundacoes.blocos import armacao as bar
    from estructo.fundacoes.estacas.fundacalc import armadura as farm
    from estructo.fundacoes.sapatas.sapatacalc import rules
    from estructo.vigas import parametros as vpm
    return {"vigas": vpm.BITOLAS_MM, "sapatas": rules.BITOLAS, "blocos": bar.Parametros().bitolas,
            "estacas": tuple(farm.BITOLAS_LONGITUDINAIS),
            "lajes": tuple(cr.POR_CHAVE["lajes_bitolas"].padrao),
            "nervuradas": tuple(cr.POR_CHAVE["lajes_nervurada_bitolas"].padrao),
            "treliçadas": tuple(cr.POR_CHAVE["lajes_trelicada_bitolas_adicional"].padrao)}


def test_filtrar():
    assert ferros.filtrar((8.0, 10.0, 12.5), None) == (8.0, 10.0, 12.5)
    assert ferros.filtrar((12.5, 8.0, 10.0), (10.0, 12.5)) == (12.5, 10.0)
    with pytest.raises(ValueError):
        ferros.filtrar((8.0, 10.0), (12.5,))


@pytest.mark.parametrize("elemento", list(_faixas()))
def test_padrao_nao_muda_nenhuma_faixa(elemento):
    faixa = _faixas()[elemento]
    assert ferros.filtrar(faixa, ferros.bitolas_disponiveis()) == tuple(faixa)


def test_escritorio_sem_16_vale_em_todos():
    from estructo.fundacoes.blocos import criterios as bcr
    from estructo.fundacoes.sapatas.sapatacalc import rules
    from estructo.vigas import processamento as vpr
    crit = [Criterio("bitolas_disponiveis", SEM_16)]
    proj = Projeto(criterios=crit)
    assert ferros.bitolas_disponiveis(proj) == SEM_16

    with rules.bitolas_permitidas(ferros.bitolas_disponiveis(proj)):
        assert 16.0 not in rules.bitolas() and 20.0 in rules.bitolas()
    assert 16.0 in rules.bitolas()                       # fora do contexto, como no app

    assert 16.0 not in bcr.parametros(crit).armacao().bitolas
    assert 16.0 in bcr.parametros().armacao().bitolas

    class _Ed:
        norma, id = "NBR 6118:2023", "E"

    class _Viga:
        id, tipo_estribo = "V1", "Automático"
    assert 16.0 not in vpr.parametros_armacao(proj, _Ed(), _Viga()).bitolas
    assert 16.0 in vpr.parametros_armacao(Projeto(), _Ed(), _Viga()).bitolas


def test_estaca_sem_16():
    """Estaca hélice Ø 50 com 1500 kN, que no padrão sai com φ 16: sem a 16 no escritório, sai com outra bitola."""
    from estructo.fundacoes.estacas import detalhe as de
    est = de.Estaca(0.50, 12.0, "Hélice contínua", 1500.0)
    _r, ra, _p = de.dimensionar(est)
    _r2, ra2, _p2 = de.dimensionar(est, disponiveis=SEM_16)
    assert ra2.armadura.phi_l_mm != 16.0
    assert ra2.armadura.phi_l_mm in SEM_16
    assert ra.armadura.phi_l_mm == 16.0
