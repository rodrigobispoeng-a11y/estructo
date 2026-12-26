"""D-451 (Eng. Rodrigo, 22/11/2026): Mover com F, clique no ponto de referência (eixo do pilar) e «X,Y» digitado:
o pilar anda X,Y a partir do ponto clicado. Oráculo à mão: 200,100 cm = (2,00; 1,00) m."""
import pytest

from tests.test_lancamento import janela_planta  # noqa: F401


@pytest.mark.parametrize("texto", ["200,100", "200;100", "@200,100"])
def test_mover_pelo_ponto_de_referencia_e_x_y(janela_planta, texto):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    p0 = ed.pilares[0]
    x0, y0 = p0.x, p0.y
    janela._selecionar_do_3d(frozenset({p0.id}))
    planta.ponto_cursor, planta.cursor_na_planta = (x0, y0), True
    assert janela.executar_linha("m") and janela.executar_linha("f")
    planta.ponto_escolhido((x0, y0))                       # o eixo do pilar
    assert planta.digitar(texto)
    assert (p0.x - x0, p0.y - y0) == pytest.approx((2.0, 1.0)) and planta.comando is None
