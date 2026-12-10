"""D-1548 (Eng. Rodrigo, 10/12/2026 12h04 UTC): «Cada laje fica em uma folha separada. Uma para a positiva e outra
para a negativa», «a não ser que a laje seja muito pequena. Mas nunca junta lajes de pavimento diferentes». Antes só o
pavimento com treliçadas (EO.4) saía em duas folhas; o de maciças juntava as duas plantas numa folha."""
from types import SimpleNamespace

from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes import trelicada_desenho as td
from estructo.desenho.gerar_folhas import SUFIXOS_FOLHA, _grupos_de_folha


def _doc(nome, **ap):
    return SimpleNamespace(id=nome, nome=nome, aplicacao=dict(ap))


def test_macicas_vao_a_positiva_e_a_negativa():
    pos, neg = _doc("pos", face=ld.dm.INFERIOR), _doc("neg", face=ld.dm.SUPERIOR)
    tela = _doc("tela mesa")                    # sem face: vai com a negativa, como a tela da treliçada
    docs = [pos, neg, tela]
    ld.separar_positiva_e_negativa(docs)
    grupos = _grupos_de_folha(docs)
    assert [(s, [d.nome for d in g]) for s, g in grupos] == [
        (SUFIXOS_FOLHA["positiva"], ["pos"]), (SUFIXOS_FOLHA["negativa"], ["neg", "tela mesa"])]


def test_uma_face_so_fica_numa_folha():
    docs = [_doc("pos", face=ld.dm.INFERIOR)]
    ld.separar_positiva_e_negativa(docs)
    assert _grupos_de_folha(docs) == [("", docs)]


def test_trelicadas_ja_marcadas_mantem_a_ordem_e_a_tela_vai_ao_fim_da_negativa():
    montagem, neg, aco = _doc("montagem"), _doc("neg", face=ld.dm.SUPERIOR), _doc("aço")
    td.marcar_folha(montagem, td.POSITIVA, 0)
    td.marcar_folha(neg, td.NEGATIVA, 0)
    td.marcar_folha(aco, td.NEGATIVA, 1)
    tela = _doc("tela mesa")
    docs = [montagem, neg, aco, tela]
    ld.separar_positiva_e_negativa(docs)
    assert [[d.nome for d in g] for _s, g in _grupos_de_folha(docs)] == [["montagem"], ["neg", "aço", "tela mesa"]]
