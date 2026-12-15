"""IU.F108 (15/12/2026, comandos ≤ 50 ms): com a planta em duas etapas (IU.F105), a árvore, o título e o painel de
propriedades se refazem logo depois do quadro do clique, não antes dele. Oráculos: sem as duas etapas (o de sempre) a
árvore muda na hora do comando; com elas, o estado final depois do quadro é o mesmo (os mesmos itens na árvore e o
mesmo título); a seleção trocada antes do quadro não é desfeita pela atualização adiada."""
from __future__ import annotations

from tests.test_cortes_edicao import _janela
from tests.test_laje_sem_contorno import _viga


def _nomes_na_arvore(janela) -> list:
    saida = []

    def andar(item):
        for k in range(item.rowCount()):
            filho = item.child(k)
            saida.append((filho.text(), filho.data()))
            andar(filho)
    andar(janela.nos["Edifícios"])
    return saida


def _com_duas_etapas(monkeypatch, planta):
    monkeypatch.setattr(type(planta), "redesenho_em_duas_etapas", True)


def test_arvore_igual_a_de_sempre_depois_do_quadro(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.show()
    qtbot.waitExposed(janela)
    v1 = _viga(tipo, "V1")
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert janela.apagar_selecao()
    assert not planta._etapa2_pendente                     # sem as duas etapas: tudo na hora
    sempre = _nomes_na_arvore(janela)
    titulo = janela.barra_topo.titulo.text()
    assert not any(d == ("viga", ed.id, tipo.id, v1.id) for _, d in sempre if isinstance(d, tuple))
    janela.pilha_desfazer.undo()
    qtbot.waitUntil(lambda: not planta._etapa2_pendente, timeout=2000)
    com_v1 = _nomes_na_arvore(janela)
    assert com_v1 != sempre

    _com_duas_etapas(monkeypatch, planta)
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert janela.apagar_selecao()
    assert planta._etapa2_pendente
    assert janela._apos_alteracao_pendente
    assert _nomes_na_arvore(janela) == com_v1             # antes do quadro: a árvore ainda é a de antes
    qtbot.waitUntil(lambda: not janela._apos_alteracao_pendente and not planta._etapa2_pendente, timeout=2000)
    assert _nomes_na_arvore(janela) == sempre             # depois: a mesma árvore do caminho de sempre
    assert janela.barra_topo.titulo.text() == titulo


def test_selecao_trocada_antes_do_quadro_fica(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.show()
    qtbot.waitExposed(janela)
    _com_duas_etapas(monkeypatch, planta)
    janela._selecionar_do_3d(frozenset({_viga(tipo, "V1").id}))
    assert janela.apagar_selecao()
    assert janela._apos_alteracao_pendente
    v3 = _viga(tipo, "V3")
    janela._selecionar_do_3d(frozenset({v3.id}))         # o próximo clique chega antes do quadro
    qtbot.waitUntil(lambda: not janela._apos_alteracao_pendente, timeout=2000)
    assert janela._selecao_3d == frozenset({v3.id})
    assert planta.selecao == frozenset({v3.id})
