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
from estructo.desenho import folha as fl
from estructo.desenho.folha import FORMATOS_MM, com_memoria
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
    # pedido de 25/11/2026: os elementos com erro, {nome: motivo}; a tela escreve «(com erro)» ao lado do nome
    com_erro: dict = field(default_factory=dict)
    # pedido de 28/11/2026: o elemento do modelo de cada detalhe com erro de verificação, {nome: id}; a tela liga o
    # «(com erro)» à página do elemento nos Relatórios (o conflito na folha não tem verificação e fica sem link)
    com_erro_ids: dict = field(default_factory=dict)


def _nome_do_pavimento(edificio, pavimento_id: str) -> str:
    p = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    return p.nome if p is not None else EDIFICIO


@com_memoria
def propriedades_da_folha(projeto, edificio, folha, criterios=None) -> PropriedadesFolha:
    c = criterios or projeto.criterios_pranchas
    dados = cb.dados_do_carimbo(projeto, edificio, folha, c)
    largura, altura = FORMATOS_MM[folha.formato]
    status = ROTULO_ATUALIZAR if folha.status == ATUALIZAR else folha.status
    documentos = fl.documentos_por_id(edificio)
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
    erros = _erros_dos_elementos(edificio, folha, c)
    return PropriedadesFolha([("Folha", folha_grupo), ("Carimbo", carimbo)], elementos, pendente, aviso,
                             {n: m for n, (m, _i) in erros.items()},
                             {n: i for n, (_m, i) in erros.items() if i})


def _ids_do_elemento(doc) -> set[str]:
    """Os ids do modelo ligados ao detalhe: os «…_id» da aplicação (viga_id, escada_id...)."""
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    return {v for k, v in ap.items() if k.endswith("_id") and isinstance(v, str) and v}


def _nome_base(nome: str) -> str:
    """«P1 Lances 1 - 6» → «P1»; «V1» → «V1»: o nome do elemento no começo do nome do detalhe."""
    return (nome or "").split(" ")[0].strip().upper()


def erros_dos_elementos(edificio, folha, criterios=None) -> dict[str, str]:
    """Pedido de 25/11/2026: os elementos detalhados da folha que têm erro, {nome do detalhe: motivo}. Erro é (1) o
    desenho em conflito na folha (fora da prancha, sobreposto ou no carimbo, que trava a emissão) e (2) erro ou erro
    grave da Central de avisos no elemento do detalhe (pelo id ligado ao detalhe ou, sem ele, pelo nome do elemento)."""
    return {n: m for n, (m, _i) in _erros_dos_elementos(edificio, folha, criterios).items()}


def _erros_dos_elementos(edificio, folha, criterios=None) -> dict[str, tuple[str, str | None]]:
    """{nome do detalhe: (motivo, id do elemento com o erro de verificação ou None no conflito na folha)}."""
    from estructo import avisos as av
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    documentos = fl.documentos_por_id(edificio)
    vistas = [v for v in edificio.vistas_folha if v.folha_id == folha.id and v.documento_id in documentos]
    saida: dict[str, str] = {}
    em_conflito = fl.vistas_em_conflito(edificio, folha, criterios)
    for v in vistas:
        if v.id in em_conflito:
            saida[documentos[v.documento_id].nome] = ("conflito na folha (fora, sobreposto ou no carimbo)", None)
    try:
        central = av.central_do_registro(getattr(edificio, "processamento", None))
        erros = [a for a in central.avisos() if a.gravidade in (av.ERRO, av.ERRO_GRAVE) and a.elemento_id]
    except Exception:  # noqa: BLE001 (sem registro de processamento: só os conflitos)
        erros = []
    if not erros:
        return saida
    nomes_do_id: dict[str, str] = {}
    for a in erros:
        try:
            nomes_do_id[a.elemento_id] = _nome_base(getattr(cm.localizar(edificio, a.elemento_id)[3], "nome", ""))
        except Exception:  # noqa: BLE001 (elemento apagado depois do processamento)
            nomes_do_id[a.elemento_id] = ""
    for v in vistas:
        doc = documentos[v.documento_id]
        ids = _ids_do_elemento(doc)
        for a in erros:
            if a.elemento_id in ids or (not ids and nomes_do_id[a.elemento_id]
                                        and nomes_do_id[a.elemento_id] == _nome_base(doc.nome)):
                if doc.nome not in saida:
                    saida[doc.nome] = (a.mensagem, a.elemento_id)
                elif saida[doc.nome][1] is None:            # em conflito e com erro: o link vai para a verificação
                    saida[doc.nome] = (saida[doc.nome][0], a.elemento_id)
                break
    return saida
