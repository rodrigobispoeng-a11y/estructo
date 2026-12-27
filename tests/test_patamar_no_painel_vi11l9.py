"""VI.11l9: a marca de patamar de escada (`Laje.patamar`, D-4172) no painel da laje maciça."""
from estructo.lajes import balanco as bl
from estructo.modelo import Laje, Pavimento
from estructo_ui.janelas import elementos as jel


def test_a_macica_tem_a_marca_e_a_nervurada_nao():
    marca = next(p for p in jel.DESCRICAO_LAJE.propriedades if p.chave == "patamar")
    assert marca.rotulo == "Patamar" and marca.ajuda.startswith("Patamar de escada") and [v for _t, v in marca.opcoes] == [True, False]
    assert "patamar" not in [p.chave for p in jel.DESCRICAO_LAJE_NERVURADA.propriedades]
    assert "patamar" not in [p.chave for p in jel.DESCRICAO_LAJE_ALVEOLAR.propriedades]


def test_marcar_no_painel_tira_a_laje_do_balanco():
    """Laje de 4 × 1 m solta, sem viga: 100 % do contorno livre. Marcada como patamar, não é balanço."""
    laje = Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 1.0), (0.0, 1.0)], espessura=0.12)
    pav = Pavimento(nome="Tipo", lajes=[laje])
    painel = jel.AtributosLaje(laje, pav)
    assert painel["patamar"] is False and bl.fracao_livre(laje, pav) == 1.0
    painel["patamar"] = True
    assert laje.patamar is True and bl.fracao_livre(laje, pav) == 0.0
