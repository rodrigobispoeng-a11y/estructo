"""GR.7: lajes dos pisos auxiliares no desenho da grelha nos níveis do TQS.

Oráculo: a configuração do editor de grelhas do TQS V26 (C:\\TQSW\\SUPORTE\\FORMAS\\PARGRE.DAT e PARGRE.COR, lidas só para
leitura no notebook em 16/12/2026; o texto não entra no repositório): barras do piso auxiliar inicial no nível 51 (até
o 61), rígidas geradas no 62 (até o 72), barras de plastificação no 73 (até o 83); cores 60, 70, 80… (barras),
50, 51, 52… (rígidas), 180, 190, 200… (plastificadas). Conferido nos GRE####.DWG com o FOR####M.GRE ao lado
(`tools/bench/niveis_lajes_gre.py`): modelo-padrão (Tipo) com os pisos 1 e 2 nos níveis 51/52, rígidas 62/63 e
plastificadas 73/74 (as do piso 2 na cota −1,40); obras reais com o piso 2 no 52 (−1,71) e os pisos 2 e 3 no 52/53
(−0,45 e −1,555). As lajes do piso do pavimento seguem no 233/237/238 qualquer que seja a espessura.
"""
from estructo.analitico import desenho_grelha as dg
from estructo.modelo import elementos as el


def test_niveis_do_piso_como_o_pargre_do_tqs():
    assert dg.niveis_do_piso(0) == (233, 237, 238)
    assert dg.niveis_do_piso(1) == (51, 62, 73)
    assert dg.niveis_do_piso(2) == (52, 63, 74)
    assert dg.niveis_do_piso(11) == (61, 72, 83)
    assert [dg.cor_do_nivel(n) for n in (51, 52, 53, 61)] == [60, 70, 80, 124]
    assert [dg.cor_do_nivel(n) for n in (62, 63, 68, 72)] == [50, 51, 40, 44]
    assert [dg.cor_do_nivel(n) for n in (73, 74, 83)] == [180, 190, 226]
    # cores medidas na tela do TQS (GR.6) valem também aqui
    assert dg.rgb_na_tela(51) == (192, 255, 0) and dg.rgb_na_tela(52) == (128, 255, 0)


def test_laje_do_piso_auxiliar_no_desenho_do_pavimento():
    from test_nivel_auxiliar_k9a2 import _caso
    proj, ed, tipo = _caso()
    tipo.lajes.append(el.Laje("LX", id="LX", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)],
                              espessura=0.12, nivel_auxiliar=1))
    d = dg.desenho_do_pavimento(proj, ed, tipo.id)
    niveis = {ln.nivel for ln in d.linhas}
    assert 51 in niveis                    # as barras da LX no nível do piso auxiliar 1
    assert dg.N_LAJE not in niveis         # nenhuma laje no piso do pavimento
    assert {t.nivel for t in d.textos} & {dg.N_LAJE}   # os textos das barras seguem no 233, como no TQS
