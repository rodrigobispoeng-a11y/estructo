"""Hachura da viga protendida na planta de fôrmas (Eng. Rodrigo, 09/12/2026, folha 012 da OBRA-3 R02: «hachura
amarela com listras laranjas com transparência de uns 60%»; D-1337)."""
from estructo import planta as pl
from estructo.desenho import esquema_plotagem as ep
from estructo.desenho.saida_folha import clarear
from estructo.modelo.pranchas import CriteriosPranchas
from test_cargas_k4a import _caso


def test_so_a_viga_protendida_leva_a_marca():
    _proj, ed, tipo, _laje = _caso()
    tipo.vigas[0].protensao = "Viga protendida"
    tipo.vigas[1].protensao = "Viga faixa protendida"
    marca = {f.nome: f.protendida for f in pl.figuras_da_planta(ed, tipo.id) if f.tipo == "Viga"}
    assert marca == {"V1": True, "V2": True, "V3": False, "V4": False}


def test_esquema_padrao_fundo_amarelo_e_listras_laranja_60():
    esquema = ep.padrao()
    fundo = esquema.propriedades("Viga", "protendida", "formas")
    listras = esquema.propriedades("Viga", "protendida_listras", "formas")
    assert (fundo.visivel, fundo.hachura_nivel, fundo.hachura_padrao, fundo.hachura_transparencia) == \
        (True, 2, "Sólida", 60)                               # ACI 2 = amarelo
    assert (listras.visivel, listras.hachura_nivel, listras.hachura_padrao, listras.hachura_transparencia) == \
        (True, 30, "Diagonal", 60)                            # ACI 30 = laranja


def test_cor_do_pdf_clareada_pela_transparencia():
    # à mão: 60 % de transparência sobre o branco = 0,4·cor + 0,6·255
    # #FFD400 → (255, 0,4·212 + 153 = 237,8 → 238, 153) = #FFEE99; #FF8000 → (255, 0,4·128 + 153 = 204,2 → 204, 153)
    assert clarear("#FFD400", 60) == "#FFEE99"
    assert clarear("#FF8000", 60) == "#FFCC99"
    assert clarear("#123456", 0) == "#123456" and clarear("#123456", 100) == "#FFFFFF"
    c = CriteriosPranchas()
    assert (c.cor_protendida_planta_pdf, c.cor_listras_protendida_planta_pdf,
            c.transparencia_protendida_planta_pdf) == ("#FFD400", "#FF8000", 84)


def test_mais_60_por_cento_de_transparencia_d1742():
    # D-1742 (Eng. Rodrigo, 10/12/2026 23h22 UTC: «adicione 60% de transparência»): mais 60 % sobre os 60 % de
    # antes. À mão: sobra 0,4 × 0,4 = 0,16 da cor → 84 %; #FFD400 → (255, 0,16·212 + 214,2 = 248,1 → 248,
    # 214,2 → 214) = #FFF8D6; #FF8000 → (255, 0,16·128 + 214,2 = 234,7 → 235, 214) = #FFEBD6
    assert CriteriosPranchas().transparencia_protendida_planta_pdf == 84
    assert clarear("#FFD400", 84) == "#FFF8D6"
    assert clarear("#FF8000", 84) == "#FFEBD6"
