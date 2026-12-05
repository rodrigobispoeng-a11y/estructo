"""IU.F3 (04/12/2026, «a interface deve ser extremamente fluida»): a janela guarda a conferência de cada documento de
desenho entre edições do modelo. Oráculo: a lista de problemas com o memorando é a mesma (igual, na mesma ordem) que
sem ele; um comando que mexe em documento (executar, desfazer, refazer) muda a `geracao_documentos` do histórico, e
um que não mexe (mover uma vista na folha) não muda."""
from __future__ import annotations

from estructo.desenho import documento as dd
from estructo.modelo import comandos as cm
from estructo.modelo import validar
from tests.test_folha_p7a import _doc
from tests.test_folha_p7c import _montar


def test_memorando_da_o_mesmo_resultado_e_so_cai_quando_documento_muda():
    projeto, ed, _folha, hist, s1, _executar = _montar()
    memo = {}
    assert validar(projeto, memo_documentos=memo) == validar(projeto)
    assert len(memo) == len(ed.documentos)
    g = hist.geracao_documentos
    hist.executar(cm.alterar(ed, s1.id, nome="S1 novo"))       # mexe em documento
    assert hist.geracao_documentos == g + 1
    hist.desfazer()
    assert hist.geracao_documentos == g + 2
    hist.refazer()
    assert hist.geracao_documentos == g + 3
    # documento com erro (escala fora da faixa): com o memorando esvaziado, o erro aparece igual
    s1.escala = 0
    memo.clear()                                   # o que a janela faz quando a geração muda
    com_erro = validar(projeto, memo_documentos=memo)
    assert com_erro == validar(projeto) and any("escala" in p.mensagem for p in com_erro)
    s1.escala = 50
    memo.clear()
    # uma vista movida na folha não mexe em documento: a geração fica e o memorando continua valendo
    from estructo.desenho import folha as fl
    hist.executar(fl.inserir_vista(ed, _folha.id, s1.id))
    v = ed.vistas_folha[0]
    hist.executar(cm.alterar(ed, v.id, posicao=(v.posicao[0] + 5.0, v.posicao[1])))
    assert hist.geracao_documentos == g + 3
    assert validar(projeto, memo_documentos=memo) == validar(projeto)


def test_documento_novo_no_lugar_de_outro_e_conferido():
    projeto, ed, _folha, _hist, _s1, _executar = _montar()
    memo = {}
    validar(projeto, memo_documentos=memo)
    ed.documentos.append(_doc("S99"))              # objeto novo: fora do memorando, conferido na hora
    assert validar(projeto, memo_documentos=memo) == validar(projeto)
    assert all(v[0] is d for d in ed.documentos for v in [memo[id(d)]])
    assert dd.validar(ed.documentos[-1]) == memo[id(ed.documentos[-1])][1]


def test_consistencia_do_processar_usa_o_mesmo_memorando():
    """IU.F8 (05/12/2026): o F5 refazia a conferência de todos os documentos (0,8 s no edifício do Eng. Rodrigo). Com o
    memorando da janela o resultado é o mesmo, e os documentos não são conferidos de novo."""
    from estructo.auditoria import consistencia
    projeto, ed, _folha, _hist, _s1, _executar = _montar()
    memo = {}
    assert consistencia(projeto, memo) == consistencia(projeto)
    assert len(memo) == len(ed.documentos)
    chamadas = []
    original = dd.validar
    dd.validar = lambda *a, **k: chamadas.append(1) or original(*a, **k)
    try:
        consistencia(projeto, None)
        assert len(chamadas) == len(ed.documentos)          # sem memorando: confere todos
        chamadas.clear()
        consistencia(projeto, memo)
        assert chamadas == []                               # com o memorando da janela: nenhum
    finally:
        dd.validar = original
