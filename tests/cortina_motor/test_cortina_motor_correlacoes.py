"""As correlações do NSPT da cortina são as do SapataCalc (uma cópia só, 24/12/2026)."""
from estructo.fundacoes.cortinas.motor import sondagem_projeto as sp


def test_faixa_de_stroud_na_fonte_da_coesao():
    """Argila, N = 8: Su de Stroud (1974) de 4 a 6·N60, com N60 = 1,37·N: 4·1,37·8 = 43,8 e 6·1,37·8 = 65,8 kPa. Com N = 11,
    60,3 e 90,4: «60–90 kPa». A cópia antiga cortava o zero do inteiro e escrevia «6–9 kPa»."""
    fonte = lambda n: sp.CR.propriedades("Argila", n).fonte
    assert "44–66 kPa" in fonte(8) and "60–90 kPa" in fonte(11)
