"""OBRA-3 R02, P11/P14/P15/P22 (Eng. Rodrigo, 08/12/2026 21h39 Cuiabá: «por que o último lance tem um comprimento de
arranque grande?»). No desenho do TQS o N4 ø10 C = 402,5 nasce na cobertura (325 cm) e sobe pelo ático (80 cm), que
não tem barra própria (T.10c2: a posição vale nos dois lances). A elevação desenhava o N4 de novo a partir do pé do
ático, com os 402 cm inteiros, muito acima do topo do pilar. Oráculo à mão: no lance de cima a barra só passa: entra na
seção (a lista do lance a tem) marcada como `continua`, e a do lance de baixo não. A importação marca a passagem
com a quantidade contada uma vez (4 barras em [4, 4]); a posição repetida lance a lance tem a soma (8 em [4, 4])."""
from estructo.aplicacoes import pilar_detalhe as pd
from estructo.pilares import armacao as ap


def test_barra_que_sobe_do_lance_de_baixo_nao_nasce_de_novo_na_elevacao():
    lances = [ap.LanceArmacao("03-COBERTURA", 13.95, 17.2, 0.19, 0.30, 4, 10.0, 5.0, 0.12, arranjo=(2, 2)),
              ap.LanceArmacao("04-ATICO", 17.2, 18.0, 0.19, 0.30, 4, 10.0, 5.0, 0.12, arranjo=(2, 2))]
    n4 = ap.PosicaoPilar(4, "longitudinal", 10.0, 402, 4, ["03-COBERTURA", "04-ATICO"], quantidades=[4, 4])  # 4: as mesmas
    arm = ap.ArmacaoPilar(posicoes=(n4,), traspasses_cm={})
    baixo, _e = pd._barras_do_lance(arm, lances, 0, 50, 0.0)
    cima, _e = pd._barras_do_lance(arm, lances, 1, 50, 0.0)
    assert [b.continua for b in baixo] == [False]
    assert [b.continua for b in cima] == [True] and cima[0].pos is n4


def test_posicao_repetida_lance_a_lance_segue_desenhada_em_cada_lance():
    """A mesma posição com barra própria em cada lance (300 cm de lance + 50 de traspasse = 350 cm: do pé do lance de
    baixo chega a 3,50, abaixo do meio do de cima, 4,50) continua nascendo em cada lance."""
    lances = [ap.LanceArmacao("01", 0.0, 3.0, 0.19, 0.30, 4, 10.0, 5.0, 0.12, arranjo=(2, 2)),
              ap.LanceArmacao("02", 3.0, 6.0, 0.19, 0.30, 4, 10.0, 5.0, 0.12, arranjo=(2, 2))]
    n2 = ap.PosicaoPilar(2, "longitudinal", 10.0, 350, 8, ["01", "02"], quantidades=[4, 4])
    arm = ap.ArmacaoPilar(posicoes=(n2,), traspasses_cm={})
    cima, _e = pd._barras_do_lance(arm, lances, 1, 50, 0.0)
    assert [b.continua for b in cima] == [False]


def test_barra_com_pe_acima_do_nivel_tambem_so_passa_no_lance_de_cima():
    """P22: o N6 com o pé 88 cm acima do Superior (grupo da emenda alternada) sobe pela Cobertura; lá só passa."""
    lances = [ap.LanceArmacao("03-HALL", 13.95, 16.2, 0.14, 0.30, 4, 10.0, 5.0, 0.12, arranjo=(2, 2)),
              ap.LanceArmacao("03-COBERTURA", 16.2, 17.2, 0.14, 0.30, 4, 10.0, 5.0, 0.12, arranjo=(2, 2))]
    n6 = ap.PosicaoPilar(6, "longitudinal", 10.0, 234, 4, ["03-HALL", "03-COBERTURA"], (88,), quantidades=[4, 4],
                         alternada=True)
    arm = ap.ArmacaoPilar(posicoes=(n6,), traspasses_cm={})
    baixo, _e = pd._barras_do_lance(arm, lances, 0, 50, 0.0)
    cima, _e = pd._barras_do_lance(arm, lances, 1, 50, 0.0)
    assert [b.continua for b in baixo] == [False] and baixo[0].cota_esq == 0.88
    assert [b.continua for b in cima] == [True]
