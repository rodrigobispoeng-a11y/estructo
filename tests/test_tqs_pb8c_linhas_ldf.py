"""PB.8c: comparador das linhas de fundação do LDF (original × ida), `tools/tqs_ponte/linhas_ldf.py`.

LDF inventados no formato do TQS V26 (os das obras ficam no material privado). Oráculo: as diferenças escritas à mão.
"""
from tools.tqs_ponte import linhas_ldf as ll

ORIGINAL = """GEOMETRIA
 4 100.0, 200.0
 7 300.0, 200.0
  P4 4 NAS AP8004
  P8004 'B4' 4 FUNDACAO RP4 SVENTO
  P905 'PB5' 7 NAS AP8116
  P8116 'BB5' 7 FUNDACAO RP905 SVENTO
FIM
DIMENSOES
  P4 R 19.000/40.000 ANG 90.000 BASE 9.500000,20.000000 HFUN 55.000
  P8004 R 70.000/70.000 ANG 180.000 BASE 23.126051,36.734744 EMCONTSOL FUNDACAO 1 1 14.0 30.0 1 70.00 70.00 -
    60.00 1 0 40.00 5.00 0.00 0.00 35.00 700.00 180.000 1.680 0.294
  P905 R 19.000/30.000 ANG 90.000 BASE 9.500000,15.000000 HFUN 45.000
  P8116 R 70.000/70.000 ANG 180.000 BASE 35.000000,35.000000 EMCONTSOL FUNDACAO 1 0 19.0 30.0 1 70.00 70.00 50.00 1 0 40.00 5.00 0.00 0.00 35.00 400.00 180.000 1.400 0.245
FIM
"""

IDA = """GEOMETRIA
 1 100.0, 200.0
 2 300.0, 200.0
  P4 1 NAS AP8001
  P8001 'B4' 1 FUNDACAO RP4 SVENTO
  P905 2 NAS AP8002
  P8002 'BB5' 2 FUNDACAO RP905 SVENTO
FIM
DIMENSOES
  P4 R 19.000/40.000 ANG 90.000 BASE 9.500000,20.000000 HFUN 55.000
  P8001 R 70.000/70.000 ANG 180.000 BASE 23.126051,36.734744 EMCONTSOL FUNDACAO 1 1 14.0 30.0 1 70.00 70.00 60.00 1 0 40.00 5.00 0.00 0.00 35.00 700.00 180.000 1.680 0.294
  P905 R 19.000/30.000 ANG 90.000 BASE 9.500000,15.000000 HFUN 45.000
  P8002 R 70.000/70.000 BASE 35.000000,35.000000 FUNDACAO 1 0 19.0 30.0 1 70.00 70.00 50.00 1 0 40.00 5.00 0.00 0.00 35.00 400.00 0.000 1.400 0.245
FIM
"""


def test_le_nos_fundacoes_continuacao_e_pilares_que_nascem():
    nos, el = ll.ler(ORIGINAL)
    assert nos == {4: (100.0, 200.0), 7: (300.0, 200.0)}
    assert el["P8004"].titulo == "B4" and el["P8004"].nascem == ["P4"]
    assert el["P8004"].dim.endswith("700.00 180.000 1.680 0.294") and " - " not in el["P8004"].dim
    assert el["P8116"].nascem == ["P905"]


def test_igual_a_menos_da_numeracao_e_diferencas_token_a_token():
    """B4 só muda o número do elemento e do nó: igual. BB5: a ida perde o ANG,
    o EMCONTSOL, o 17º número e o título do pilar P905."""
    rel = ll.comparar(ORIGINAL, IDA)
    assert "=  [B4] P8004/P8001" in rel
    bb5 = next(r for r in rel if r.startswith("!! [BB5]"))
    assert "pilar P905: título 'PB5' → ''" in bb5
    assert "[2] ANG 180.000 → ∅" in bb5 and "[7] EMCONTSOL → ∅" in bb5 and "180.000 → 0.000" in bb5
    assert rel[-1] == "2 fundações, 1 com diferença"


def test_diferenca_numerica_dentro_da_tolerancia():
    assert ll.diferencas("BASE 35.000,35.004", "BASE 35,35") == []
    assert ll.diferencas("FUNDACAO 1 0 86.60", "FUNDACAO 1 0 100.17") == ["[3] 86.60 → 100.17"]


def test_token_a_mais_nao_desalinha_o_resto():
    """O EMCONTSOL a mais na 1ª linha é uma diferença só (o diff posicional acusava todo o resto)."""
    a = "R 70/70 BASE 35,35 EMCONTSOL FUNDACAO 1 0 19.0 30.0"
    b = "R 70/70 BASE 35,35 FUNDACAO 1 0 19.0 30.0"
    assert ll.diferencas(a, b) == ["[5] EMCONTSOL → ∅"]


def test_fundacao_com_outro_titulo_e_outro_no_casa_pelos_pilares():
    """Bloco de quatro pilares: o título '0003' saiu '0001' e o nó é o de outro pilar; casa pelos pilares que nascem."""
    a = """GEOMETRIA
 6 0.0, 0.0
 20 0.0, 139.0
  P20 20 NAS AP8020
  P25 6 NAS AP8020
  P8020 '0003' 6 FUNDACAO RP25 RP20 SVENTO
FIM
DIMENSOES
  P8020 R 180.000/180.000 BASE 15.000000,20.500000 FUNDACAO 1 1 25.0 60.0
FIM
"""
    b = a.replace("'0003' 6", "'0001' 20").replace("BASE 15.000000,20.500000", "BASE 15.000000,159.500000")
    rel = ll.comparar(a, b)
    assert rel[0].startswith("!! [0003] P8020/P8020: título '0003' → '0001' | nó (0.0, 0.0) → (0.0, 139.0)")
    assert rel[-1] == "1 fundações, 1 com diferença"
