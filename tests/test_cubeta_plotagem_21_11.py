"""Pedidos do Eng. Rodrigo (21 e 22/11/2026): na plotagem (estado fôrmas) a linha interna da cubeta sai em cinza claro
(ACI 253) e a externa contínua em cinza médio (ACI 252)."""
from estructo.desenho import esquema_plotagem as ep


def test_cubeta_na_plotagem():
    e = ep.padrao()
    externa = e.propriedades("Cubeta", "contorno", "formas")
    interna = e.propriedades("Cubeta", "interno", "formas")
    assert (externa.nivel, externa.estilo_linha) == (252, "Contínua")
    assert interna.nivel == 253
    assert e.pena_impressa(252).cor == "#696969"
