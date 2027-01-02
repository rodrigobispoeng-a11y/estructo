"""U.10e — opções do dimensionamento de pilares na Central de critérios (categoria Pilares).

Oráculos: os valores da norma como padrão (11.3.3.4.3: a = 0,015 m e b = 0,03; 17.3.5.3.2 na emenda; bitolas CA-50 da
NBR 7480 a partir de 10 mm), o M1d,mín com coeficientes maiores feito à mão e o efeito das opções no αb (U.5b/U.5c)
conferido à mão.
"""
from dataclasses import replace

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from estructo.pilares.esbeltez import (
    CASO_D_MAIOR_EXTREMO,
    CASO_D_QUALQUER_EXTREMO,
    analisar_direcao,
    momento_minimo,
)
from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios

# D-2431: escritos com as resistências da classe (o padrão do kgf/cm² tem o próprio teste)
pytestmark = pytest.mark.usefixtures("pilares_materiais_classe_antes_d2431")


def test_padroes_iguais_aos_dos_motores():
    o = opcoes_dos_criterios()
    # D-2060/D-2062: a folga da bitola maior (10 %) e a tabela de estribos do escritório são padrão só nos critérios; a
    # classe fica com o menor peso e a 18.4.3 (calculadora direta e testes dos motores)
    assert (o.folga_bitola_maior, o.estribo_tabela) == (pytest.approx(0.10), True)
    # D-2021: ℓe da direção esbelta e 1,10·fcd no método geral do lance esbelto, idem (só nos critérios)
    assert (o.le_direcao_esbelta, o.segunda_ordem_1_10_fcd) == (True, True)
    # D-2433: um Nd por combinação (o da base), idem (só nos critérios)
    assert o.n_da_base is True
    # D-3131: o As do pilar tracionado × 2, idem (só nos critérios)
    assert o.fator_as_tracao == 2.0
    # D-4539: 30 cm entre barras, idem (só nos critérios; a classe fica com os 40 cm da 18.4.2.2)
    assert o.espacamento_maximo_mm == pytest.approx(300.0)
    assert replace(o, espacamento_maximo_mm=400.0, folga_bitola_maior=0.0, estribo_tabela=False, regra_atravessa_recusado=False,
                   le_direcao_esbelta=False, segunda_ordem_1_10_fcd=False, n_da_base=False,
                   esbelto_nm1r=False,                                                                   # D-3510, idem
                   envoltoria_com_2a_ordem=False,                                                        # D-3019, idem
                   fator_as_tracao=1.0) == OpcoesPilar()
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
    # Piso, não a conta exata (11/12/2026, fila de lotes): cada PR que soma um critério de pilares mudava esta linha e dois
    # PRs juntos no mesmo lote (#1436 e #1440) derrubavam o lote com «61 == 60». A lista do que entrou fica no catálogo.
    assert len(pilares) >= 58 and all("Pilares" in d.elementos for d in pilares)
    # U.13e3b: engarrafamento desligado por padrão, como no motor (`armar_pilar`)
    import inspect

    from estructo.pilares import armacao
    padrao = inspect.signature(armacao.armar_pilar).parameters["engarrafamento_inclinacao"].default
    assert cr.POR_CHAVE["pilares_engarrafamento_inclinacao"].padrao == padrao == 0.0
    # U.13e3f (D-317): o motor sozinho junta por padrão (prancha 011); o critério decide no fluxo do modelo (D-421)
    assert inspect.signature(armacao.armar_pilar).parameters["arranque_junto"].default is True
    # padrão (Eng. Rodrigo, 19/11/2026, D-421): separado, junto só até o pé-direito limite (2,00 m), qualquer bitola
    assert cr.POR_CHAVE["pilares_juntar_arranque"].padrao == armacao.ARRANQUE_PELOS_LIMITES
    assert cr.POR_CHAVE["pilares_juntar_arranque_pe_direito_max"].padrao == 2.0
    assert cr.POR_CHAVE["pilares_juntar_arranque_bitola_min"].padrao == 5.0
    assert cr.POR_CHAVE["pilares_juntar_arranque"].opcoes == armacao.JUNTAR_ARRANQUE_OPCOES
    assert cr.POR_CHAVE["pilares_juntar_arranque_bitola_min"].padrao == armacao.JUNTAR_ARRANQUE_BITOLA_MIN_MM
    assert cr.POR_CHAVE["pilares_juntar_arranque_pe_direito_max"].padrao == armacao.JUNTAR_ARRANQUE_PE_DIREITO_MAX
    # U.10b2n (D-228): regra do Eng. Rodrigo ligada; modo "Por lance" (K39 = 0) e 10 % por padrão
    assert (o.lance_superior_nao_excede, o.selecao_bitolas_lances, o.porcentagem_lances) == (True, "Por lance", 10.0)
    assert o.saltos_canto == 0 and o.kw_arranjo()["saltos_canto"] == 0           # padrão: bitola única
    assert o.bitolas_estribo == (5.0, 6.3, 8.0, 10.0) and o.passo_estribo == pytest.approx(10.0)   # U.10c2


def test_sobrescritas_mudam_as_opcoes_e_o_calculo():
    sob = [Criterio("pilares_alfa_b_caso_d", "qualquer_extremo"), Criterio("pilares_m1d_min_altera_mb", True),
           Criterio("pilares_m1d_min_parcela_fixa", 0.025),
           Criterio("pilares_bitolas_longitudinais", (10.0, 12.5, 16.0, 20.0, 25.0, 32.0, 40.0)),
           Criterio("bitolas_disponiveis", (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0)),   # sem 40
           Criterio("pilares_emenda_traspasse", False),
           Criterio("pilares_tolerancia_vertice", 1.5), Criterio("pilares_gama_f_max_m0", 1.6),
           Criterio("pilares_bitolas_estribos", (5.0, 6.3, 8.0, 12.5)),   # U.10c2: 12,5 fica (está no escritório)
           Criterio("pilares_passo_espacamento_estribos", 0.025), Criterio("pilares_bitolas_mistas_saltos", 2)]
    o = opcoes_dos_criterios(sob)
    assert o.saltos_canto == 2 and o.kw_arranjo()["saltos_canto"] == 2
    assert o.bitolas_estribo == (5.0, 6.3, 8.0, 12.5) and o.passo_estribo == pytest.approx(25.0)
    assert o.kw_estribo() == {"bitolas_t": o.bitolas_estribo, "passo": o.passo_estribo, "gama_f_max": 1.6,
                                "dispensa_pela_cortante": True, "tabela_bitola": True}     # D-2062
    assert o.caso_d == CASO_D_QUALQUER_EXTREMO and o.altera_mb_tqs and not o.emenda_traspasse
    assert o.m1d_min_coef == (0.025, 0.03) and o.fator_vertice == 1.5 and o.kw_cortante() == {"gama_f_max": 1.6,
                                                                                                   "dispensa_pela_cortante": True}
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
    # interseção vazia: o pilar só com 32 e 40 e o escritório sem eles
    sob = [Criterio("pilares_bitolas_longitudinais", (32.0, 40.0)),
           Criterio("bitolas_disponiveis", (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0))]
    with pytest.raises(ValueError):
        opcoes_dos_criterios(sob)


def test_sobrescrita_por_escopo_vale_a_mais_especifica():
    """Escritório < edifício < elemento (`criterios.valor_efetivo`); bitolas só por escritório e edifício."""
    sob = [Criterio("pilares_tolerancia_vertice", 1.5),
           Criterio("pilares_tolerancia_vertice", 1.75, escopo="edifício", alvo="E1"),
           Criterio("pilares_tolerancia_vertice", 2.0, escopo="elemento", alvo="P1"),
           Criterio("pilares_bitolas_longitudinais", (10.0, 16.0, 20.0), escopo="edifício", alvo="E1"),
           Criterio("pilares_bitolas_longitudinais", (20.0,), escopo="elemento", alvo="P1")]   # escopo não aceito
    assert opcoes_dos_criterios(sob).fator_vertice == 1.5
    assert opcoes_dos_criterios(sob, edificio="E2").fator_vertice == 1.5
    e1 = opcoes_dos_criterios(sob, edificio="E1")
    assert e1.fator_vertice == 1.75 and e1.bitolas == (10.0, 16.0, 20.0)
    p1 = opcoes_dos_criterios(sob, edificio="E1", elemento="P1")
    assert p1.fator_vertice == 2.0 and p1.bitolas == (10.0, 16.0, 20.0)
