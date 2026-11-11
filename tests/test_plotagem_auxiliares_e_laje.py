"""Pedidos do Eng. Rodrigo de 11/11/2026: (10h01) a linha clara sobre a face da viga na plotagem era o contorno da
laje desenhado por cima da face; a laje passa a desenhar só as arestas que não estão sobre viga ou pilar. (10h02) no
modo de plotagem, Exibir › Auxiliares na plotagem mostra o que é do modelador e da verificação (eixo da viga, nós)."""
from estructo import planta as pl
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _fig(contorno, tipo="Laje", ident="X"):
    return pl.Figura(ident, tipo, ident, (tuple(contorno),))


def test_arestas_livres_da_laje_oraculo_manual():
    """Laje 4 × 3 com canto na origem; viga de 0,15 sob a aresta de baixo (faixa y de −0,15 a 0, a face em y = 0) e
    pilar no canto de cima à direita (3,8 a 4,2 × 2,8 a 3,2). Aresta de baixo: sobre a face → sai. Direita (x = 4, de
    y = 0 a 3): só o trecho de 2,8 a 3 cai no pilar → fica. Cima e esquerda: livres → ficam. Com a face 2 mm abaixo
    (y = −0,002, dentro da tolerância de 3 mm), a aresta de baixo continua saindo; a 5 mm, volta."""
    laje = _fig([(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)])
    viga = _fig([(-0.2, -0.15), (4.2, -0.15), (4.2, 0.0), (-0.2, 0.0)], "Viga", "V")
    pilar = _fig([(3.8, 2.8), (4.2, 2.8), (4.2, 3.2), (3.8, 3.2)], "Pilar", "P")
    livres = pl.arestas_livres_da_laje(laje, [viga, pilar])
    assert ((0.0, 0.0), (4.0, 0.0)) not in livres and len(livres) == 3
    perto = _fig([(-0.2, -0.15), (4.2, -0.15), (4.2, -0.002), (-0.2, -0.002)], "Viga", "V")
    assert len(pl.arestas_livres_da_laje(laje, [perto])) == 3
    longe = _fig([(-0.2, -0.15), (4.2, -0.15), (4.2, -0.005), (-0.2, -0.005)], "Viga", "V")
    assert len(pl.arestas_livres_da_laje(laje, [longe])) == 4


def test_laje_sem_contorno_sobre_a_viga_e_auxiliares_na_plotagem(janela_planta):  # noqa: F811
    from PySide6.QtCore import Qt
    janela, planta, ed, tipo = janela_planta
    planta.definir_estado_plotagem("formas")
    laje = next(f for f in planta.figuras if f.tipo == "Laje" and f.camada == "ativo")
    item = planta.itens[laje.elemento_id][0]
    assert item.pen().style() == Qt.PenStyle.NoPen                      # o contorno inteiro não é traçado
    filho = next(c for c in item.childItems() if c.data(1) == "linhas_laje")
    assert filho.path().elementCount() < 2 * sum(len(c) for c in laje.contornos)   # só parte das arestas
    eixos = lambda: [i for i in planta.cena.items() if i.data(1) == "eixo"]      # noqa: E731
    assert not eixos()                                                  # nas fôrmas o eixo da viga some
    planta.botao_auxiliares.setChecked(True)
    assert eixos()                                                      # com os auxiliares, aparece
    planta.botao_auxiliares.setChecked(False)
    assert not eixos()
    planta.definir_estado_plotagem("modelador")
    assert eixos()
