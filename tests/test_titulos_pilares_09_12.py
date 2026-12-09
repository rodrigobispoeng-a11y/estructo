"""Títulos de pilares próximos sem sobreposição na plotagem (OBRA-3 R02 folha 012, 09/12/2026: a entrega afasta o
título e liga com linha de chamada; o Estructo punha P104 sobre P2 e P107 sobre P7)."""
from estructo import planta as pl


def _pilar(ident, x, y, b=0.19, h=0.30, nome=None, movido=False):
    c = ((x, y), (x + b, y), (x + b, y + h), (x, y + h))
    return pl.Figura(ident, "Pilar", nome or ident, (c,), titulo=nome or ident, dimensao="19/30",
                     posicao_rotulo=(x + b, y), titulo_movido=movido)


def _caixa(f, k):
    return pl._caixa_titulo_pilar(f, f.posicao_rotulo, k)


def test_pilar_isolado_fica_onde_esta():
    figs = [_pilar("P1", 0, 0), _pilar("P2", 10, 0)]
    assert pl.afastar_titulos_de_pilares(figs, 50) == figs


def test_titulos_que_se_sobrepoem_sao_afastados_com_chamada():
    # P2 com o título caindo sobre P104 logo abaixo (como na OBRA-3): 1:50, título com ~7 mm = 0,35 m de altura
    p2, p104 = _pilar("P2", 0, 0, nome="P2"), _pilar("P104", 0.05, -0.30, b=0.14, h=0.25, nome="P104")
    k = 50 / 1000
    assert pl._tocam(_caixa(p2, k), _caixa(p104, k)) or pl._tocam(_caixa(p2, k), pl._caixa_de(p104.contornos))
    saida = {f.elemento_id: f for f in pl.afastar_titulos_de_pilares([p2, p104], 50)}
    caixas = [_caixa(f, k) for f in saida.values()]
    assert not pl._tocam(*caixas)                                  # nenhum título sobre outro
    for f in saida.values():                                       # nem sobre o outro pilar
        outro = next(g for g in saida.values() if g is not f)
        assert not pl._tocam(_caixa(f, k), pl._caixa_de(outro.contornos))
    movidos = [f for f in saida.values() if f.titulo_movido]
    assert movidos                                                 # como na entrega: o afastado ganha chamada
    for f in movidos:
        assert pl.linha_de_chamada(f, pl.altura_no_modelo(pl.DISTANCIA_CHAMADA_MM, 50)) is not None


def test_titulo_movido_pelo_grip_nao_e_mexido():
    p2, p104 = _pilar("P2", 0, 0), _pilar("P104", 0.05, -0.30, movido=True)
    saida = {f.elemento_id: f for f in pl.afastar_titulos_de_pilares([p2, p104], 50)}
    assert saida["P104"] == p104
