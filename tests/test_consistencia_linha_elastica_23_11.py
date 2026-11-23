"""Pedido do Eng. Rodrigo (23/11/2026 10h30): a Consistência da planta aponta o erro com uma linha elástica, do marcador
do erro até o cursor, que acompanha o mouse; o Esc solta."""
from __future__ import annotations

from estructo.modelo import elementos as el
from tests.test_cortes_edicao import _janela, _pixel


def test_consistencia_liga_a_linha_elastica_do_erro_ao_cursor(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    # viga solta, longe de pilares e vigas: C-04 (erro) com marcador no meio dela, (11; 10)
    solta = el.Viga("V99", pontos=[(10.0, 10.0), (12.0, 10.0)], b=0.20)
    tipo.vigas.append(solta)
    janela.atualizar_estado_do_projeto()
    janela.consistencia_da_planta()
    assert planta.alvo_erro is not None and planta.linha_erro.isVisible()
    (m,) = [m for m in planta.marcadores_consistencia if m.codigo == "C-04" and m.pavimento_id == tipo.id
            and solta.id in m.ids]
    assert planta.alvo_erro == m.ponto
    # acompanha o cursor: a linha vai do erro até o ponto do mouse
    pixel = _pixel(planta, 2.0, 3.0)
    planta.mover_cursor(pixel)
    caminho = planta.linha_erro.path()
    assert (caminho.elementAt(0).x, caminho.elementAt(0).y) == m.ponto
    fim, cursor = caminho.elementAt(1), planta.canvas.mapToScene(pixel.toPoint())   # o ponto do pixel do mouse
    assert (fim.x, fim.y) == (cursor.x(), cursor.y())
    planta.cancelar()                                    # Esc solta
    assert planta.alvo_erro is None and not planta.linha_erro.isVisible()
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
