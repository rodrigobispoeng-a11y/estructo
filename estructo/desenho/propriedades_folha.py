"""Propriedades da folha no painel Propriedades (pedido do Eng. Rodrigo, 14/11/2026): com a aba da folha aberta e
nenhuma vista escolhida, o painel mostra o formato, os dados do carimbo, o pavimento, os elementos detalhados e o
pavimento de referência; embaixo, a marcação em vermelho de «Atualizar detalhamento» quando a folha mudou depois da
emissão. Este módulo só monta os textos (sem Qt); a tela desenha.

Pavimento de referência: lido como o pavimento (ou os pavimentos) de onde vêm os elementos detalhados na folha
(`DocumentoDesenho.pavimento_id`); os detalhes sem pavimento (pilares, fundações, contenções) contam como «Edifício».
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.desenho import carimbo as cb
from estructo.desenho.folha import FORMATOS_MM
from estructo.modelo.emissao import (
    ATUALIZAR,
    ROTULO_ATUALIZAR,
    descricao_das_alteracoes,
)

EDIFICIO = "Edifício (todos os pavimentos)"


@dataclass
class PropriedadesFolha:
    grupos: list = field(default_factory=list)       # [(título, [(rótulo, valor)])]
    elementos: list = field(default_factory=list)    # [(nome do documento, escala da vista 1:N)]
    pendente: bool = False                           # status Atualizar: a marcação vermelha embaixo
    aviso: str = ""                                  # o texto da marcação vermelha


def _nome_do_pavimento(edificio, pavimento_id: str) -> str:
    p = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    return p.nome if p is not None else EDIFICIO


def propriedades_da_folha(projeto, edificio, folha, criterios=None) -> PropriedadesFolha:
    c = criterios or projeto.criterios_pranchas
    dados = cb.dados_do_carimbo(projeto, edificio, folha, c)
    largura, altura = FORMATOS_MM[folha.formato]
    status = ROTULO_ATUALIZAR if folha.status == ATUALIZAR else folha.status
    documentos = {d.id: d for d in edificio.documentos}
    vistas = [v for v in edificio.vistas_folha if v.folha_id == folha.id and v.documento_id in documentos]
    elementos = [(documentos[v.documento_id].nome, v.escala) for v in vistas]
    referencias: list[str] = []
    for v in vistas:
        nome = _nome_do_pavimento(edificio, getattr(documentos[v.documento_id], "pavimento_id", ""))
        if nome not in referencias:
            referencias.append(nome)
    folha_grupo = [
        ("Formato", f"{folha.formato} ({largura:g} × {altura:g} mm)"),
        ("Conteúdo", folha.conteudo),
        ("Pavimento", _nome_do_pavimento(edificio, folha.pavimento_id)),
        ("Pavimento de referência", ", ".join(referencias) if referencias else "—"),
        ("Status", status),
    ]
    carimbo = [
        ("Obra", dados["obra"] or "—"), ("Cliente", dados["cliente"] or "—"), ("Local", dados["local"] or "—"),
        ("Responsáveis", dados["autores"] or "—"), ("Título", "\n".join(x for x in dados["titulo"] if x) or "—"),
        ("Escala", dados["escala"] or "—"), ("Data", dados["data"] or "—"), ("Concreto", dados["fck"]),
        ("Folha", dados["folha"]), ("Código", dados["codigo"]), ("Revisão", dados["revisao"]),
    ]
    pendente = folha.status == ATUALIZAR
    aviso = ""
    if pendente:
        descricao = descricao_das_alteracoes(folha.alteracoes)
        aviso = f"● {ROTULO_ATUALIZAR}: a folha {folha.rotulo_revisao} mudou depois da emissão" + (
            f". {descricao}." if descricao else ".")
    return PropriedadesFolha([("Folha", folha_grupo), ("Carimbo", carimbo)], elementos, pendente, aviso)
