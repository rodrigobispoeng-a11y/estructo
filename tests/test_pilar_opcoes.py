"""U.10e — opções do dimensionamento de pilares na Central de critérios (categoria Pilares).

Oráculos: os valores da norma como padrão (11.3.3.4.3: a = 0,015 m e b = 0,03; 17.3.5.3.2 na emenda; bitolas CA-50 da
NBR 7480 a partir de 10 mm), o M1d,mín com coeficientes maiores feito à mão e o efeito das opções no αb (U.5b/U.5c)
conferido à mão.
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from estructo.pilares.esbeltez import (
    CASO_D_MAIOR_EXTREMO,
    CASO_D_QUALQUER_EXTREMO,
    analisar_direcao,
    momento_minimo,
)
from estructo.pilares.opcoes import OpcoesPilar, chave_bitola, opcoes_dos_criterios


def test_padroes_iguais_aos_dos_motores():
    o = opcoes_dos_criterios()
    assert o == OpcoesPilar()
    assert o.m1d_min_coef == (0.015, 0.03) and o.caso_d == CASO_D_MAIOR_EXTREMO and o.emenda_traspasse
    assert o.bitolas == (10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0)
    for chave in ("pilares_m1d_min_parcela_fixa", "pilares_m1d_min_parcela_h"):
        d = cr.POR_CHAVE[chave]
        assert d.minimo == d.padrao                      # abaixo do valor da norma não é aceito
        assert not d.valido(d.padrao * 0.9)
    assert not cr.POR_CHAVE["pilares_gama_f_max_m0"].valido(1.4)   # abaixo de 1,5 o M0 cresce (contra a segurança, D-238)
    with pytest.raises(ValueError):
        momento_minimo(1000.0, 0.30, (0.010, 0.03))               # o motor também recusa abaixo da norma
    pilares = [d for d in cr.CATALOGO if d.chave.startswith("pilares_")]
    assert len(pilares) == 16 and all("Pilares" in d.elementos for d in pilares)


def test_sobrescritas_mudam_as_opcoes_e_o_calculo():
    sob = [Criterio("pilares_alfa_b_caso_d", 1.0), Criterio("pilares_m1d_min_altera_mb", 1.0),
           Criterio("pilares_m1d_min_parcela_fixa", 0.025), Criterio(chave_bitola(22.0), 0.0),
           Criterio(chave_bitola(40.0), 0.0), Criterio("pilares_emenda_traspasse", 0.0),
           Criterio("pilares_tolerancia_vertice", 1.5), Criterio("pilares_gama_f_max_m0", 1.6)]
    o = opcoes_dos_criterios(sob)
    assert o.caso_d == CASO_D_QUALQUER_EXTREMO and o.altera_mb_tqs and not o.emenda_traspasse
    assert o.m1d_min_coef == (0.025, 0.03) and o.fator_vertice == 1.5 and o.kw_cortante() == {"gama_f_max": 1.6}
    assert o.bitolas == (10.0, 12.5, 16.0, 20.0, 25.0, 32.0)
    assert o.kw_arranjo()["bitolas"] == o.bitolas and o.kw_lance()["m1d_min_coef"] == (0.025, 0.03)
    # à mão: M1d,mín = 1000·(0,025 + 0,03·0,30) = 34 kN·m (contra 24 com os valores da norma)
    assert momento_minimo(1000.0, 0.30, o.m1d_min_coef) == pytest.approx(34.0)
    assert momento_minimo(1000.0, 0.30) == pytest.approx(24.0)
    # αb com M_A = 30 > mín 24 e M_B = 10 < mín: padrão (maior extremo) 0,6 + 0,4·10/30 = 0,7333; com "qualquer
    # extremo" αb = 1; e com o mínimo maior (34 > M_A = 30) αb = 1 também no padrão
    kw = {"nd": 1000.0, "m_topo": 30.0, "m_base": 10.0, "h": 0.30, "inercia": 0.3 ** 4 / 12, "area": 0.09,
          "le": 3.0, "fcd": 21_428.6}
    assert analisar_direcao(**kw).alfa_b == pytest.approx(0.6 + 0.4 * 10 / 30)
    assert analisar_direcao(**kw, caso_d=o.caso_d).alfa_b == 1.0
    assert analisar_direcao(**kw, m1d_min_coef=o.m1d_min_coef).alfa_b == 1.0


def test_sem_bitola_recusa():
    sob = [Criterio(chave_bitola(b), 0.0) for b in OpcoesPilar().bitolas]
    with pytest.raises(ValueError):
        opcoes_dos_criterios(sob)


def test_sobrescrita_por_escopo_vale_a_mais_especifica():
    """Escritório < edifício < elemento (`criterios.valor_efetivo`); bitolas só por escritório e edifício."""
    sob = [Criterio("pilares_tolerancia_vertice", 1.5),
           Criterio("pilares_tolerancia_vertice", 1.75, escopo="edifício", alvo="E1"),
           Criterio("pilares_tolerancia_vertice", 2.0, escopo="elemento", alvo="P1"),
           Criterio(chave_bitola(12.5), 0.0, escopo="edifício", alvo="E1"),
           Criterio(chave_bitola(16.0), 0.0, escopo="elemento", alvo="P1")]   # escopo não aceito: ignorada
    assert opcoes_dos_criterios(sob).fator_vertice == 1.5
    assert opcoes_dos_criterios(sob, edificio="E2").fator_vertice == 1.5
    e1 = opcoes_dos_criterios(sob, edificio="E1")
    assert e1.fator_vertice == 1.75 and 12.5 not in e1.bitolas and 16.0 in e1.bitolas
    p1 = opcoes_dos_criterios(sob, edificio="E1", elemento="P1")
    assert p1.fator_vertice == 2.0 and 12.5 not in p1.bitolas and 16.0 in p1.bitolas
