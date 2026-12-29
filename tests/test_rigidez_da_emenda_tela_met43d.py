"""MET.43d: a emenda sozinha na lista de ligações."""
from __future__ import annotations

from test_ligacoes_do_projeto_tela_met29 import item_da, j  # noqa: F401 (fixture)
from test_rigidez_da_emenda_met43d import com_emenda, emendada


def test_botoes_com_so_a_emenda_escolhida(j, qtbot):  # noqa: F811
    g, *_ = emendada()
    com_emenda(g, 8.0)
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.arvore.setCurrentItem(item_da(lista, g.e.ligacoes_projeto[0].nome))
    qtbot.waitUntil(lista.botoes["rigidez"].isEnabled)
    assert lista.botoes["repetir"].isEnabled() and "na emenda" in lista.nota.text()
    lista.botoes["rigidez"].click()
    assert "em 1 emenda" in lista.aviso.text()
