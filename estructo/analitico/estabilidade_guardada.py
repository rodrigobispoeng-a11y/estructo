"""R.8 (22/12/2026): o relatório de estabilidade global (`estabilidade.do_edificio`: γz, FAVt, α e os deslocamentos
horizontais) calculado uma vez e guardado enquanto o modelo não mudar, para o Resumo estrutural mostrar o mesmo
resultado da tela «Estabilidade global» sem refazer a conta.

A chave é a do pórtico guardado (`execucao_global.chave_do_portico`: o conteúdo do modelo que a análise lê, os
critérios e os materiais); qualquer mudança no modelo muda a chave e o relatório antigo deixa de valer. Só na sessão.
Sem Qt."""
from __future__ import annotations

_SESSAO: dict[str, object] = {}
_SESSAO_MAXIMO = 4


def guardada(projeto, edificio):
    """O relatório do modelo como está agora, ou None."""
    from estructo import execucao_global as eg
    chave = eg.chave_do_portico(projeto, edificio)
    return None if chave is None else _SESSAO.get(chave)


def guardar(projeto, edificio, relatorio) -> None:
    from estructo import execucao_global as eg
    chave = eg.chave_do_portico(projeto, edificio)
    if chave is None or relatorio is None:
        return
    _SESSAO.pop(chave, None)
    _SESSAO[chave] = relatorio
    while len(_SESSAO) > _SESSAO_MAXIMO:
        _SESSAO.pop(next(iter(_SESSAO)))


def calcular(projeto, edificio):
    """O guardado, se o modelo não mudou; senão calcula com o pórtico do último global e guarda. Pode levar minutos:
    chamar fora da linha da interface."""
    from estructo import execucao_global as eg
    from estructo.analitico import estabilidade as es
    r = guardada(projeto, edificio)
    if r is None:
        r = es.do_edificio(projeto, edificio, eg.portico_transferido(projeto, edificio))
        guardar(projeto, edificio, r)
    return r


def esquecer() -> None:
    _SESSAO.clear()
