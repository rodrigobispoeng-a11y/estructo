"""IU.F33 (fluidez, 11/12/2026): depois de um comando, a lista de Ocorrências usa a validação que o histórico guardou
(`Historico.problemas`) em vez de validar o projeto de novo; a lista sai igual à de validar inteiro."""
from __future__ import annotations

from estructo.modelo import comandos as cm
from tests.test_cortes_edicao import _janela


def _ocorrencias(janela):
    lista = janela.lista_ocorrencias
    return [(lista.item(i).text(), lista.item(i).toolTip()) for i in range(lista.count())]


def test_ocorrencias_sem_validar_de_novo_e_iguais(qtbot, monkeypatch):
    import estructo_ui.janela_principal as jp
    janela, planta, ed, tipo = _janela(qtbot)
    viga = tipo.vigas[0]
    chamadas = []
    original = jp.validar
    monkeypatch.setattr(jp, "validar", lambda *a, **k: (chamadas.append(1), original(*a, **k))[1])
    monkeypatch.setattr(cm, "VALIDACAO_QUE_VALE_GUARDAR_S", -1.0)    # o modelo de teste valida rápido demais
    assert janela._executar_dominio(cm.mover(ed, [viga.id], 0.05, 0.0))
    assert chamadas == []                                   # a do histórico
    curto = _ocorrencias(janela)
    janela.historico._validacao = None                      # sem a guardada: valida de novo
    janela.atualizar_estado_do_projeto()
    # MS.1 (11/12/2026): valida pelo histórico (`validar_agora`), que guarda para o próximo comando
    assert janela.historico._validacao is not None and _ocorrencias(janela) == curto
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
