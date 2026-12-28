"""R.8 (22/12/2026): o relatório de estabilidade global (`estabilidade.do_edificio`: γz, FAVt, α e os deslocamentos
horizontais) calculado uma vez e guardado enquanto o modelo não mudar, para o Resumo estrutural mostrar o mesmo
resultado da tela «Estabilidade global» sem refazer a conta.

A chave é a do pórtico guardado (`execucao_global.chave_do_portico`: o conteúdo do modelo que a análise lê, os
critérios e os materiais); qualquer mudança no modelo muda a chave e o relatório antigo deixa de valer. Só na sessão.
Sem Qt."""
from __future__ import annotations

from dataclasses import dataclass, replace

_SESSAO: dict[str, object] = {}
_SESSAO_MAXIMO = 4
_ETAPAS: dict[str, tuple] = {}               # PRE.10b2: a chave do último edifício com etapas de montagem → `DaEtapa`s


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


@dataclass(frozen=True)
class DaEtapa:
    """PRE.10b2: a estabilidade de uma etapa de montagem do pré-moldado."""
    nome: str
    relatorio: object = None                 # `estabilidade.RelatorioEstabilidade`; None com o `motivo`
    motivo: str = ""


SEM_HORIZONTAIS = "sem vento nem desaprumo nesta etapa: a estabilidade não é verificada"


def das_etapas(projeto, edificio) -> tuple[DaEtapa, ...]:
    """O relatório de cada etapa de montagem, com o pórtico, as cargas e o γf dela; guardado enquanto o modelo não mudar."""
    from estructo import execucao_global as eg
    from estructo.aplicacoes import etapas_no_calculo as ec
    if not ec.tem_etapas(edificio):
        return ()
    chave = eg.chave_do_portico(projeto, edificio)
    if chave is not None and chave in _ETAPAS:
        return _ETAPAS[chave]
    saida = tuple(_da_etapa(projeto, edificio, etapa) for etapa in edificio.pre_moldado.etapas)
    if chave is not None:
        _ETAPAS.clear()
        _ETAPAS[chave] = saida
    return saida


def _da_etapa(projeto, edificio, etapa) -> DaEtapa:
    from estructo.analitico import estabilidade as es
    from estructo.aplicacoes import etapas_no_calculo as ec
    if etapa.vento <= 0.0 and not etapa.desaprumo:
        return DaEtapa(etapa.nome, motivo=SEM_HORIZONTAIS)
    try:
        x = ec.projeto_da_etapa(projeto, edificio, etapa)
        r = es.do_edificio(x.projeto, x.edificio, ec.portico_da_etapa(x, extras=False).transferido)
    except Exception as erro:                # noqa: BLE001 (a etapa que não monta não esconde as outras, D-3615)
        return DaEtapa(etapa.nome, motivo=f"não calculada: {str(erro)[:160]}")
    if etapa.vento <= 0.0:                   # é escolha do projetista, não falta de dado
        r = replace(r, avisos=("sem vento nesta etapa: só o desaprumo", *(a for a in r.avisos if not a.startswith(("VENTO", "S11-SEM-VENTO")))))
    return DaEtapa(etapa.nome, r)


def esquecer() -> None:
    _SESSAO.clear()
    _ETAPAS.clear()
