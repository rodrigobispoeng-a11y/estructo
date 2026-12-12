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


def test_mais_60_por_cento_de_transparencia_d1742():
    # D-1742 (Eng. Rodrigo, 10/12/2026 23h22 UTC: «adicione 60% de transparência»): mais 60 % sobre os 60 % de
    # antes. À mão: sobra 0,4 × 0,4 = 0,16 da cor → 84 %; #FFD400 → (255, 0,16·212 + 214,2 = 248,1 → 248,
    # 214,2 → 214) = #FFF8D6; #FF8000 → (255, 0,16·128 + 214,2 = 234,7 → 235, 214) = #FFEBD6
    assert clarear("#FFD400", 84) == "#FFF8D6"
    assert clarear("#FF8000", 84) == "#FFEBD6"


def test_menos_transparencia_com_o_mesmo_tom_d1742b():
    # D-1742b (Eng. Rodrigo, 11/12/2026 01h16 UTC: «diminua a transparência e troque o amarelo para ficar equivalente a
    # esse amarelo com transparência»): 20 %. À mão: cor = (alvo − 0,2·255)/0,8; #FFF8D6 → (255, (248 − 51)/0,8 =
    # 246,25 → 246 = F6, (214 − 51)/0,8 = 203,75 → 204 = CC) = #FFF6CC; #FFEBD6 → (255, 184/0,8 = 230 = E6, CC) = #FFE6CC.
    # Volta: 0,8·246 + 51 = 247,8 → 248; 0,8·204 + 51 = 214,2 → 214; 0,8·230 + 51 = 235
    c = CriteriosPranchas()
    assert (c.cor_protendida_planta_pdf, c.cor_listras_protendida_planta_pdf,
            c.transparencia_protendida_planta_pdf)[::2] == ("#FFF6CC", 20)
    assert clarear("#FFF6CC", 20) == "#FFF8D6" and clarear("#FFE6CC", 20) == "#FFEBD6"


def test_listras_mais_evidentes_d1800():
    # D-1800 (Eng. Rodrigo, 11/12/2026 02h42 UTC: «deixe mais evidente as linhas inclinadas na hachura de vigas
    # protendidas»): listras #FFA040. À mão, a 20 %: (255, 0,8·160 + 51 = 179 = B3, 0,8·64 + 51 = 102,2 → 102 = 66)
    c = CriteriosPranchas()
    assert c.cor_listras_protendida_planta_pdf == "#FFA040"
    assert clarear("#FFA040", 20) == "#FFB366"
