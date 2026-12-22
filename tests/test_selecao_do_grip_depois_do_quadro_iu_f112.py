"""IU.F112 (15/12/2026, comandos ≤ 50 ms): o grip refaz a seleção do mesmo elemento só depois do quadro do clique (com a
planta em duas etapas). Oráculo: o caminho de sempre (sem as duas etapas, seleção na hora): depois do quadro, a mesma
seleção na janela, na planta e na árvore, e o mesmo título no painel de propriedades; outra seleção antes do quadro
não é desfeita."""
from __future__ import annotations

from tests.test_cortes_edicao import _janela
from tests.test_laje_sem_contorno import _viga


def _estado(janela, planta):
    sel = [i.data() for i in (janela.modelo_arvore.itemFromIndex(x)
                              for x in janela.arvore.selectionModel().selectedIndexes())]
    return janela._selecao_3d, planta.selecao, sel


def _grip(janela, planta, v1):
    x, y = v1.pontos[0]
    return janela._mover_vertice(planta, v1.id, 0, (x + 0.05, y))


def test_selecao_do_grip_igual_a_de_sempre_depois_do_quadro(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.show()
    qtbot.waitExposed(janela)
    v1 = _viga(tipo, "V1")
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert _grip(janela, planta, v1)
    assert not planta._etapa2_pendente                     # sem as duas etapas: tudo na hora
    sempre = _estado(janela, planta)
    assert sempre[0] == frozenset({v1.id}) and sempre[2]
    janela.pilha_desfazer.undo()
    qtbot.waitUntil(lambda: not planta._etapa2_pendente, timeout=2000)

    monkeypatch.setattr(type(planta), "redesenho_em_duas_etapas", True)
    janela._selecionar_do_3d(frozenset({v1.id}))
    chamadas = []
    original = janela._selecionar_do_3d
    monkeypatch.setattr(janela, "_selecionar_do_3d", lambda ids: (chamadas.append(ids), original(ids)))
    assert _grip(janela, planta, v1)
    assert planta._etapa2_pendente and janela._apos_alteracao_pendente
    assert chamadas == []                                  # antes do quadro: a seleção ainda não foi refeita
    qtbot.waitUntil(lambda: not janela._apos_alteracao_pendente and not planta._etapa2_pendente, timeout=2000)
    assert chamadas == [frozenset({v1.id})]
    assert _estado(janela, planta) == sempre


def test_outra_selecao_antes_do_quadro_fica(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.show()
    qtbot.waitExposed(janela)
    monkeypatch.setattr(type(planta), "redesenho_em_duas_etapas", True)
    v1 = _viga(tipo, "V1")
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert _grip(janela, planta, v1)
    assert janela._apos_alteracao_pendente
    v3 = _viga(tipo, "V3")
    janela._selecionar_do_3d(frozenset({v3.id}))         # o próximo clique chega antes do quadro
    qtbot.waitUntil(lambda: not janela._apos_alteracao_pendente, timeout=2000)
    assert janela._selecao_3d == frozenset({v3.id})
    assert planta.selecao == frozenset({v3.id})
