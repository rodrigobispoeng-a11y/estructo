"""D-1441 (10/12/2026): catálogo de treliças do escritório no TQS (ARMTRE.DAT) e escolha da mais leve.

Oráculo: ARMTRE.DAT do TQS do escritório, «[Armações Treliçadas Puma]», igual nas 8 obras reais (colunas: nome, altura,
base, ø superior, ø diagonal, ø inferior, kg/m, passo):
    "TR16645", 16.00, 8.00, 6.00, 4.20, 5.00, .954, 20.00
    "TR16745", 16.00, 8.00, 7.00, 4.20, 5.00, 1.028, 20.00
e a TREFER.LST das obras (OBRA-1 Superior L105/L106/Cobertura L201/L202, OBRA-11 Superior L108/L111): o TQS arma as
lajes de enchimento 16 cm com a TR16645. Com o mesmo banzo inferior (ø5), a TR16645 pesa 0,954 contra 1,028 kg/m.
"""
from estructo.lajes import trelicada as tl


def _padrao():
    from estructo.criterios.catalogo import lajes as cl
    d = next(d for d in cl.CRITERIOS if d.chave == "lajes_trelicas")
    return d.padrao


def test_catalogo_do_escritorio_tem_as_trelicas_do_armtre():
    for nome in ("TR08634", "TR08635", "TR16645", "TR16646", "TR25756"):
        assert nome in _padrao()
    assert tl.massa_trelica("TR16645") == 0.954
    assert tl.massa_trelica("TR16646") == 1.100
    assert tl.massa_trelica("TR25756") == 1.602
    t = tl.trelica_do_nome("TR16645")
    assert (t.altura, t.phi_superior, t.phi_diagonal, t.phi_inferior) == (0.16, 6.0, 4.2, 5.0)
    # nos nomes do Belgo, o Belgo (D-449) na opção dele; o padrão desde a CT.1 (22/12/2026) é o catálogo do TQS V25
    assert tl.massa_trelica("TR12645", tl.PESO_BELGO) == 0.886
    assert tl.massa_trelica("TR12645") == 0.890


def test_enchimento_16_escolhe_a_tr16645_como_o_tqs():
    assert tl.escolher_trelica(_padrao(), 0.16).nome == "TR16645"
    # o catálogo Belgo sozinho continua com a TR16745
    assert tl.escolher_trelica(tl.CATALOGO_PADRAO, 0.16).nome == "TR16745"


def test_demais_alturas_iguais_ao_tqs():
    # 12 cm: TR12645 (banzo ø5) e não TR12646; 20 cm: TR20745; 25 cm: TR25756 (ø6, 1,602) e não TR25856 (ø6, 1,686)
    assert tl.escolher_trelica(_padrao(), 0.12).nome == "TR12645"
    assert tl.escolher_trelica(_padrao(), 0.20).nome == "TR20745"
    assert tl.escolher_trelica(_padrao(), 0.25).nome == "TR25756"
