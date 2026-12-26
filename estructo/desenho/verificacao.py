"""P.7j (DOC-17 e DOC-22): o botão Verificar e o cadeado dos detalhes do projeto.

Ciclo da seção 11.3 do PLANEJAMENTO: o detalhe nasce «Gerada» (do processamento ou da aplicação); editado, passa a
«Editada»; o engenheiro confere e marca «Verificada» (símbolo verde e cadeado na miniatura). Editar de novo um detalhe
verificado volta-o a «Necessita verificação». Se o detalhe já está numa folha emitida, salvar a edição avisa antes
(DOC-22): a folha passa a «Atualizar detalhamento» (P.7g) e a revisão sai ao atualizar e confirmar.

Marcar como verificado não muda o desenho: não marca folha nenhuma para atualizar (`so_verificacao`).
Toda mudança passa por comandos de domínio (PLANEJAMENTO 10.1): `verificar` e `alterar_detalhe` devolvem a diferença.
"""
from __future__ import annotations

import copy
from dataclasses import fields

from estructo.desenho.documento import ESTADOS_VERIFICACAO
from estructo.modelo import comandos as cm

GERADA, EDITADA, NECESSITA, VERIFICADA = ESTADOS_VERIFICACAO
_FORA_DO_DESENHO = ("verificacao", "revisao", "desatualizado")   # campos que não mudam o desenho do detalhe


def _documento(edificio, documento_id: str):
    doc = next((d for d in edificio.documentos if d.id == documento_id), None)
    if doc is None:
        raise cm.ComandoRecusado("detalhe não encontrado no edifício")
    return doc


def travado(doc) -> bool:
    """Cadeado na miniatura (DOC-22): o detalhe verificado."""
    return getattr(doc, "verificacao", GERADA) == VERIFICADA


def verificar(edificio, documento_id: str) -> cm.Diferenca:
    """Verificar (DOC-17): o detalhe passa a verificado e detalhado."""
    doc = _documento(edificio, documento_id)
    if doc.verificacao == VERIFICADA:
        raise cm.ComandoRecusado(f"{doc.nome} já está verificado")
    return cm.alterar(edificio, documento_id, verificacao=VERIFICADA)


def estado_apos_edicao(estado: str) -> str:
    """Editar o desenho: o verificado volta a precisar de verificação; o gerado fica editado."""
    return {VERIFICADA: NECESSITA, GERADA: EDITADA}.get(estado, estado)


def alterar_detalhe(edificio, documento_id: str, **campos) -> cm.Diferenca:
    """A edição do detalhe pelo editor (objetos, níveis, escala, nome, aplicação), com a passagem do ciclo."""
    doc = _documento(edificio, documento_id)
    if "verificacao" not in campos and any(c not in _FORA_DO_DESENHO for c in campos):
        novo = estado_apos_edicao(doc.verificacao)
        if novo != doc.verificacao:
            campos["verificacao"] = novo
    if "objetos" in campos and (doc.aplicacao or {}).get("ancoras") and "originais" not in campos.get("aplicacao", {}):
        campos["aplicacao"] = _com_originais(doc, campos)
    return cm.alterar(edificio, documento_id, **campos)


def _com_originais(doc, campos: dict) -> dict:
    """MET.30b: o desenho da peça metálica guarda, do que a folha gerou, o que esta edição mudou: o refazer do modelo repõe a edição."""
    from estructo.aplicacoes import metalica_refazer as mr
    from estructo.desenho import projecao_metalica as pj
    depois = copy.copy(doc)
    for c, v in campos.items():
        setattr(depois, c, v)
    a = pj.sem_as_apagadas(depois.aplicacao, depois.objetos) or depois.aplicacao
    depois.aplicacao = a
    return {**a, "originais": mr.originais(doc, depois)}


def so_verificacao(antes, depois) -> bool:
    """A alteração do documento mexeu só no estado de verificação (não marca folhas, P.7g)."""
    if antes is None or depois is None:
        return False
    return all(getattr(antes, f.name) == getattr(depois, f.name)
               for f in fields(antes) if f.name not in _FORA_DO_DESENHO)


def folhas_emitidas_com(edificio, documento_id: str) -> list:
    """As folhas já emitidas (com alguma revisão) que mostram o detalhe, na ordem da lista de emissão."""
    com_vista = {v.folha_id for v in edificio.vistas_folha if v.documento_id == documento_id}
    return [f for f in edificio.folhas if f.id in com_vista and f.revisao >= 0]


def aviso_de_reedicao(edificio, documento_id: str) -> str:
    """DOC-22: o texto da caixa de diálogo ao salvar a edição de um detalhe verificado ou emitido; "" sem aviso."""
    doc = _documento(edificio, documento_id)
    emitidas = folhas_emitidas_com(edificio, documento_id)
    if not emitidas and not travado(doc):
        return ""
    partes = []
    if travado(doc):
        partes.append(f"{doc.nome} já foi verificado: salvar a edição volta-o a «{NECESSITA}».")
    if emitidas:
        lista = ", ".join(f"{f.titulo or '(sem título)'} ({f.rotulo_revisao})" for f in emitidas)
        partes.append(f"O detalhe já foi emitido em {lista}. Salvar marca a folha para atualizar o detalhamento e "
                      f"gera nova revisão na prancha ao atualizar e confirmar.")
    return " ".join(partes)
