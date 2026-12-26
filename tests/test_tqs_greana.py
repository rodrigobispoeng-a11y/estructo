"""E.9: extrator das reações de pilares do GREANA01.LST, em listagens sintéticas (nenhuma listagem real do TQS
entra no repositório; as reais ficam no `estructo-baselines`)."""
import pytest

from estructo.tqs import ValorLido, validar_fator
from estructo.tqs.greana import ler_greana, sem_cabecalho

CABECALHO = """TQS - CAD/TQS
Cliente: NOME DO CLIENTE FICTICIO
Endereco: RUA FICTICIA 123
Edificio: C:\\TQS\\OBRA-FICTICIA
"""

LST = CABECALHO + """Caso de carregamento:    1
=====================

Peso proprio

Reações nos apoio - Pilares - Sistema GLOBAL
=======================================================================

Pilar           Momento X          Momento Y           Forca Z
                   tfm                tfm                tf
P1                 -2.37              26.05              30.28
P 2                 1.00              -1.00              10.00
-----           ----------         ----------         --------
Total              -1.37              25.05              40.28

Caso de carregamento:    2
=====================

Acidental

Reacoes nos apoios - Pilares - Sistema GLOBAL
Pilar           Momento X          Momento Y           Forca Z
P1                  1,0                2,00              -5,000
P2                  0.50               0.50               3.00
Total               1.50               2.50              99.00
"""


@pytest.mark.parametrize("fim", ["\n", "\r\n"])
@pytest.mark.parametrize("codificacao", ["utf-8", "latin-1"])
def test_le_casos_reacoes_e_casas_impressas(fim, codificacao):
    lst = ler_greana(LST.replace("\n", fim).encode(codificacao))
    assert [c.numero for c in lst.casos] == [1, 2]
    c1, c2 = lst.casos
    assert (c1.titulo, c2.titulo) == ("Peso proprio", "Acidental")
    assert set(c1.reacoes) == {"P1", "P2"} and c1.nomes["P2"] == "P 2"
    assert c1.reacoes["P1"].fz == ValorLido(30.28, 2)
    assert c2.reacoes["P1"].mx == ValorLido(1.0, 1) and c2.reacoes["P1"].fz == ValorLido(-5.0, 3)
    assert c1.unidade_forca == "tf" and c2.unidade_forca == ""
    assert c1.total_confere and not c2.total_confere
    assert any("caso 2" in a and "não confere" in a for a in lst.avisos)
    assert any("caso 2" in a and "assumir tf" in a for a in lst.avisos)


def test_cabecalho_do_cliente_nunca_e_devolvido():
    assert "CLIENTE" not in sem_cabecalho(LST) and sem_cabecalho(LST).startswith("Caso de carregamento")
    lst = ler_greana(LST)
    texto = repr(lst)
    assert "CLIENTE" not in texto and "OBRA-FICTICIA" not in texto


def test_conversao_para_kn_com_o_fator_do_caso():
    c1 = ler_greana(LST).caso(1)
    p1 = c1.em_unidades_internas(9.80665)["P1"]
    # cálculo manual: 30,28 tf × 9,80665 = 294,1995 + 2,745862 = 296,945362 kN
    assert p1.fz == pytest.approx(296.945362, abs=1e-9)
    # -2,37 tf·m × 9,80665 = -23,2417605 kN·m
    assert p1.mx == pytest.approx(-23.2417605, abs=1e-9)
    # arredondamento da fonte (TOLERANCIAS 1): 2 casas → 0,005 tf → 0,005 × 9,80665 = 0,04903325 kN
    assert p1.atol_fz == pytest.approx(0.04903325, abs=1e-12)
    for ruim in (0, -9.8, float("nan"), float("inf"), True, "9.8", 1e6, 1.0):
        with pytest.raises(ValueError):
            c1.em_unidades_internas(ruim)


def test_listagem_em_kn_nao_aplica_fator():
    texto = ("Reações nos apoio - Pilares - Sistema GLOBAL\nPilar Momento X Momento Y Forca Z\n"
             "  kNm  kNm  kN\nP1 1.0 2.0 100.0\nTotal 1.0 2.0 100.0\n")
    c = ler_greana(texto).casos[0]
    assert c.unidade_forca == "kN" and c.titulo == ""
    assert c.em_unidades_internas(9.80665)["P1"].fz == pytest.approx(100.0)
    with pytest.raises(ValueError):          # o fator é validado mesmo quando não se aplica
        c.em_unidades_internas(float("nan"))


def test_valor_lido_e_fator():
    assert ValorLido.de_texto("-12,345") == ValorLido(-12.345, 3)
    assert ValorLido.de_texto("7").meia_unidade == pytest.approx(0.5)
    with pytest.raises(ValueError):
        ValorLido.de_texto("1.2.3")
    assert validar_fator(9.80665) == 9.80665


def test_caso_sem_titulo_e_sistema_local_e_repetido():
    texto = ("Caso de carregamento: 3\n=====\nReações nos apoio - Pilares - Sistema LOCAL\n"
             "P1 0 0 1.00\nP1 0 0 2.00\nTotal 0 0 2.00\n")
    lst = ler_greana(texto)
    c = lst.casos[0]
    assert (c.numero, c.titulo, c.sistema) == (3, "", "LOCAL")
    assert c.reacoes["P1"].fz.valor == 2.0
    assert any("LOCAL" in a for a in lst.avisos) and any("repetido" in a for a in lst.avisos)
    with pytest.raises(ValueError, match="LOCAL"):
        c.em_unidades_internas(9.80665, assumir_tf=True)


def test_sem_reacoes_e_erro():
    with pytest.raises(ValueError, match="Reações nos apoio"):
        ler_greana(b"Caso de carregamento: 1\n===\nTitulo\nnada aqui\n")


def test_unidade_entre_parenteses_e_unidade_nao_reconhecida():
    base = "Reações nos apoio - Pilares - Sistema GLOBAL\nPilar Momento X Momento Y Forca Z\n{}\nP1 1.0 2.0 100.0\n" \
           "Total 1.0 2.0 100.0\n"
    c = ler_greana(base.format("(kN.m) (kN.m) (kN)")).casos[0]
    assert c.unidade_forca == "kN" and c.em_unidades_internas(9.80665)["P1"].fz == pytest.approx(100.0)
    for ruim in ("tfm tfm kN", "(tfm) [kgf] (kN)", "kN"):
        lst = ler_greana(base.format(ruim))
        assert lst.casos[0].unidade_forca == "desconhecida" and any("não reconhecida" in a for a in lst.avisos)
        with pytest.raises(ValueError, match="não reconhecida"):
            lst.casos[0].em_unidades_internas(9.80665, assumir_tf=True)


def test_sem_unidade_so_converte_assumindo_tf():
    c = ler_greana("Reações nos apoio - Pilares - Sistema GLOBAL\nP1 0 0 1.00\nTotal 0 0 1.00\n").casos[0]
    with pytest.raises(ValueError, match="assumir_tf"):
        c.em_unidades_internas(9.80665)
    assert c.em_unidades_internas(9.80665, assumir_tf=True)["P1"].fz == pytest.approx(9.80665)


@pytest.mark.parametrize("ordem", ["global_primeiro", "local_primeiro"])
def test_caso_com_global_e_local_fica_com_a_global(ordem):
    glob = "Reações nos apoio - Pilares - Sistema GLOBAL\ntfm tfm tf\nP1 2.00 0 5.00\nTotal 2.00 0 5.00\n"
    loc = "Reações nos apoio - Pilares - Sistema LOCAL\ntfm tfm tf\nP1 -2.00 0 5.00\nTotal -2.00 0 5.00\n"
    corpo = glob + loc if ordem == "global_primeiro" else loc + glob
    lst = ler_greana("Caso de carregamento: 1\n===\nPP\n" + corpo)
    c = lst.casos[0]
    assert c.sistema == "GLOBAL" and c.reacoes["P1"].mx.valor == 2.0
    assert any("LOCAL" in a for a in lst.avisos)


def test_sem_total_nao_le_outras_tabelas():
    texto = ("Reações nos apoio - Pilares - Sistema GLOBAL\ntfm tfm tf\nP1 0 0 1.00\nP2 0 0 2.00\n\n"
             "Deslocamentos nos nos\n=====\nN12 0.1 0.2 0.3\n"
             "Reações nas vigas\nV1 0 0 9.00\n")
    lst = ler_greana(texto)
    assert set(lst.casos[0].reacoes) == {"P1", "P2"}
    assert any("Total" in a for a in lst.avisos)


def test_cabecalho_de_pagina_repetido_nao_vira_titulo_nem_dado():
    texto = ("Caso de carregamento: 1\n=====\nCliente: FULANO 1 2 3\nPeso proprio\n"
             "Reações nos apoio - Pilares - Sistema GLOBAL\ntfm tfm tf\nP1 0 0 1.00\n"
             "Cliente: FULANO 1 2 3\nP2 0 0 2.00\nTotal 0 0 3.00\n")
    lst = ler_greana(texto)
    c = lst.casos[0]
    # quebra de página no meio da tabela: o cabeçalho é pulado e a tabela continua até o Total
    assert c.titulo == "Peso proprio" and set(c.reacoes) == {"P1", "P2"} and "FULANO" not in repr(lst)
    assert c.total_confere


def test_quebra_de_pagina_com_titulos_de_coluna_e_secao_repetidos():
    cab = "Pilar Momento X Momento Y Forca Z\n tfm tfm tf\n"
    texto = ("Reações nos apoio - Pilares - Sistema GLOBAL\n" + cab + "P1 0 0 1.00\n"
             "Folha 2\n" + cab + "P2 0 0 2.00\n"
             "Reações nos apoio - Pilares - Sistema GLOBAL (continuação)\n" + cab + "P3 0 0 3.00\nTotal 0 0 6.00\n")
    lst = ler_greana(texto)
    c = lst.casos[0]
    # oráculo: 1,00 + 2,00 + 3,00 = 6,00 = Total
    assert set(c.reacoes) == {"P1", "P2", "P3"} and c.unidade_forca == "tf" and c.total_confere
    assert not any("LOCAL" in a for a in lst.avisos)
