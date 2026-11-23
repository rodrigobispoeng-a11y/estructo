"""Pilar que continua e pilar que morre no modelador (pedido do Eng. Rodrigo, 22/11/2026 21h19 Cuiabá): «deixe como
padrão no modelador a hachura do pilar que continua com linhas vermelhas (espessura 1 px); para pilar que morre,
hachura sólida vermelha». Oráculo: o vermelho do esquema é o nível 1 (ACI 1), a mesma cor do contorno do pilar
(padrão de 21/11/2026 22h03); a hachura clara (variação de seção) segue no nível 11 de antes."""
from PySide6.QtCore import Qt

from tests.test_cortes_edicao import _janela


def test_pilar_que_continua_com_linhas_vermelhas_e_o_que_morre_cheio_vermelho(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    vermelho = planta.cor_parte("Pilar", "contorno")
    assert planta.parte("Pilar", "hachura_continua").nivel == planta.parte("Pilar", "morre").nivel == 1
    assert planta.parte("Pilar", "hachura_continua").espessura_px == 1
    passa = [f for f in planta.figuras if f.camada == "ativo" and f.tipo == "Pilar" and f.preenchimento == "hachura"]
    assert passa
    linhas = [filho for filho in planta.itens[passa[0].elemento_id][0].childItems() if filho.data(1) == "detalhe"]
    assert linhas and linhas[0].pen().color().name().upper() == vermelho.upper() and linhas[0].pen().widthF() == 1
    assert planta.cores["morre"].upper() == vermelho.upper()
    assert planta.cores["hachura_clara"].upper() == planta._cor_do_nivel(11).upper()
