"""A escala escolhida de um desenho da estrutura metálica (MET.28b, pedido do Eng. Rodrigo de 25/12/2026: «permita ajustar a escala do detalhe
mantendo a proporção de texto, cotas, tags, etc»). Sem Qt.

O desenho é refeito na escala nova, e não esticado: textos, cotas, etiquetas, setas e símbolos têm medida de papel e procuram lugar de novo em
volta da peça. A escolha fica em `aplicacao` do documento e vale nas próximas gerações. O detalhe típico é reconhecido pelo lugar de um nó dele,
porque o número muda com o modelo; os outros desenhos, pelo nome. A vista criada pelo projetista tem a escala nela mesma.
"""
from __future__ import annotations

import copy
import math
import re
from dataclasses import replace

from estructo.aplicacoes import metalica_bases as mb
from estructo.aplicacoes import metalica_ligacoes as ml
from estructo.aplicacoes.metalica_folha import APLICACAO, CHAPAS, ITEM, QUADRO, TIPO
from estructo.desenho import comandos_documento as cd
from estructo.desenho import folha as fl
from estructo.desenho import verificacao as vf
from estructo.modelo import comandos as cm

ESCOLHIDA, LUGAR = "escala_escolhida", "lugar"
MESMO_LUGAR = 300.0              # mm
_TIPICO = re.compile(r"(Detalhe|Base) \d+")
_DA_FOLHA = re.compile(r"(\bEsc(?:ala|\.)?:? 1[:/])(\d+)\b", re.IGNORECASE)       # «Escala: 1/10», «ESCALA 1:10», «Esc.: 1:10»
_DA_DOBRA = re.compile(r"(SEÇÃO DA DOBRA \(1:)([\d,]+)\)")                       # tem escala própria no mesmo desenho


def _tipicos(ligacoes, bases) -> dict[str, list]:
    """{nome do desenho típico: pontos (mm) dos nós que ele representa}."""
    saida = {ml.nome_do_desenho(d): [tuple(float(v) for v in n.ponto) for n in d.nos] for d in ligacoes}
    for b in bases:
        saida.setdefault(mb.nome_do_desenho(b.numero), []).append(tuple(float(v) for v in b.centro))
    return saida


def escolhidas(edificio, ligacoes, bases) -> dict[str, int]:
    """{nome do desenho de agora: escala escolhida}."""
    tipicos, saida = _tipicos(ligacoes, bases), {}
    for d in edificio.documentos:
        dados = d.aplicacao or {}
        if d.tipo != TIPO or not (n := dados.get(ESCOLHIDA)):
            continue
        nome = d.nome
        if lugar := dados.get(LUGAR):
            if not _TIPICO.fullmatch(nome):                    # a cópia de «Salvar como», com outro nome
                continue
            perto = min(((math.dist(lugar, p), x) for x, pontos in tipicos.items() for p in pontos), default=(math.inf, ""))
            if perto[0] > MESMO_LUGAR:                         # o nó saiu do modelo
                continue
            nome = perto[1]
        saida[nome] = int(n)
    return saida


def marcar(docs, o, ligacoes, bases) -> None:
    """Grava a escolha nos desenhos feitos com ela."""
    tipicos = _tipicos(ligacoes, bases) if o.escalas else {}
    for d in docs:
        if d.nome in o.escalas:
            d.aplicacao[ESCOLHIDA] = d.escala
            if d.nome in tipicos:
                d.aplicacao[LUGAR] = [round(v, 1) for v in tipicos[d.nome][0]]


def _item(doc) -> str:
    return (doc.aplicacao or {}).get(ITEM) or doc.nome


def tem_escala(doc) -> bool:
    """O desenho da estrutura metálica que é refeito na escala pedida; o quadro de nós, as listas e a simbologia não têm escala."""
    from estructo.aplicacoes import trelicada_desenho as td
    dados = doc.aplicacao or {}
    if doc.tipo != TIPO or dados.get("tipo") != APLICACAO:
        return False
    if dados.get(td.FOLHA_LAJES) == CHAPAS:                    # nela também vão as listas e a simbologia
        return "marca" in dados
    return doc.nome != QUADRO


def na_escala(edificio, criterios, doc, n: int):
    """O documento novo, do modelo de agora, em 1:n."""
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho.etapas_detalhamento import INTEIRA
    if not 1 <= int(n) <= 5000:
        raise cm.ComandoRecusado("escala: digite 1:N, com N de 1 a 5000")
    e = copy.copy(edificio)
    vista = doc.aplicacao.get("vista_id")
    if vista:
        e.vistas_desenho = [replace(v, escala=int(n)) if v.id == vista else v for v in edificio.vistas_desenho]
        escolha = md.Escolha(vistas=frozenset({vista}))
    else:
        d = copy.copy(doc)
        d.aplicacao = {k: v for k, v in doc.aplicacao.items() if k != LUGAR} | {ESCOLHIDA: int(n)}
        e.documentos = [*(x for x in edificio.documentos if x.id != doc.id), d]          # por último: vale sobre as outras escolhas
        escolha = md.Escolha(desenhos=frozenset({_item(doc)}))
    docs, _avisos = md.documentos(e, criterios, escolha)
    novo = next((x for x in docs if (x.aplicacao.get("vista_id") == vista if vista else x.nome == doc.nome)), None)
    if novo is None:
        raise cm.ComandoRecusado(f"{doc.nome} não existe mais no modelo; gere o detalhamento de novo antes de trocar a escala")
    if INTEIRA in doc.aplicacao:
        novo.aplicacao[INTEIRA] = doc.aplicacao[INTEIRA]
    return novo


def diferenca(edificio, doc, novo, pranchas=None) -> cm.Diferenca:
    """Põe no projeto o desenho refeito, com as vistas das folhas na escala dele e no lugar em que cabem. `pranchas`: os critérios de
    pranchas. Uma ação do desfazer."""
    n = int(novo.escala)
    partes = [cm.alterar(edificio, doc.id, escala=n, niveis=novo.niveis, objetos=novo.objetos, aplicacao=novo.aplicacao)]
    for v in edificio.vistas_folha:
        if v.documento_id == doc.id:
            partes.append(_vista_na_folha(edificio, v, doc, novo, pranchas))
    vista = novo.aplicacao.get("vista_id")
    if vista:
        partes.append(cm.alterar(edificio, vista, escala=n))
    return cm.Diferenca(f"Escala de {doc.nome} 1:{n}", edificio.id, alterados=tuple(a for p in partes for a in p.alterados))


def _vista_na_folha(edificio, v, doc, novo, criterios) -> cm.Diferenca:
    """A vista com o desenho novo: no mesmo centro; se ali ele sai da moldura ou passa por cima de outro, encostado por dentro da moldura ou, em
    último caso, no primeiro lugar livre. Sem lugar na folha, fica no mesmo centro e a folha avisa."""
    n = int(novo.escala)
    antes, depois = fl.caixa_no_papel(v, doc), fl.caixa_no_papel(replace(v, escala=n), novo)
    folha = next((f for f in edificio.folhas if f.id == v.folha_id), None)
    if antes is None or depois is None or folha is None:
        return fl.alterar_vista(edificio, v.id, escala=n)
    largura, altura = depois[2] - depois[0], depois[3] - depois[1]
    canto = [(antes[k] + antes[k + 2]) / 2 - t / 2 for k, t in ((0, largura), (1, altura))]
    e = copy.copy(edificio)
    e.documentos = [novo_com_id(novo, doc.id) if d.id == doc.id else d for d in edificio.documentos]
    e.vistas_folha = [replace(v, escala=n) if x.id == v.id else x for x in edificio.vistas_folha]

    def posicao(c) -> tuple:
        return tuple(v.posicao[k] + c[k] - depois[k] for k in (0, 1))

    def livre(c) -> bool:
        return not fl.conflitos_da_posicao(e, folha, v.id, posicao(c), criterios)
    m = fl.papel_da_folha(folha, criterios).moldura
    a = getattr(criterios, "afastamento_moldura", 5.0)
    dentro = [min(max(canto[k], m[k] + a), m[k + 2] - a - t) for k, t in ((0, largura), (1, altura))]
    onde = next((c for c in (canto, dentro) if livre(c)), None)
    if onde is None:
        e.vistas_folha = [x for x in edificio.vistas_folha if x.id != v.id]
        onde = fl.lugar_livre(e, folha, largura, altura, criterios) or canto
    return fl.alterar_vista(edificio, v.id, escala=n, posicao=posicao(onde))


def novo_com_id(doc, ident: str):
    novo = copy.copy(doc)
    novo.id = ident
    return novo


def trocar(edificio, criterios, documento_id: str, n: int, pranchas=None) -> cm.Diferenca:
    """A escala do desenho na folha. O que foi editado ou verificado mantém a edição: a peça muda de tamanho e os textos acompanham."""
    doc = next(d for d in edificio.documentos if d.id == documento_id)
    if doc.verificacao == vf.GERADA:
        return diferenca(edificio, doc, na_escala(edificio, criterios, doc, n), pranchas)
    novo = copy.deepcopy(doc)
    cd.aplicar(novo, com_a_edicao(novo, n))
    partes = [vf.alterar_detalhe(edificio, doc.id, escala=novo.escala, objetos=novo.objetos),
              *(_vista_na_folha(edificio, v, doc, novo, pranchas) for v in edificio.vistas_folha if v.documento_id == doc.id)]
    return cm.Diferenca(f"Escala de {doc.nome} 1:{novo.escala}", edificio.id, alterados=tuple(a for p in partes for a in p.alterados))


def com_a_edicao(doc, n: int) -> cd.DiferencaDocumento:
    """O desenho editado em 1:n: `definir_escala`, com o número certo onde o desenho diz a escala dele."""
    dif = cd.definir_escala(doc, n)
    velha, nova = int(doc.escala), int(round(float(n)))
    movidos = {a.id: a for a in dif.alterados}
    for o in doc.objetos:
        if o.anotacao is None:
            continue
        texto = _DA_FOLHA.sub(lambda m: f"{m[1]}{nova}" if int(m[2]) == velha else m[0], o.anotacao.texto or "")
        texto = _DA_DOBRA.sub(lambda m: f"{m[1]}{f'{float(m[2].replace(",", ".")) * nova / velha:.3g}'.replace('.', ',')})", texto)
        if texto != (o.anotacao.texto or ""):
            depois = copy.deepcopy(movidos[o.id].depois if o.id in movidos else o)
            depois.anotacao.texto = texto
            movidos[o.id] = cd.EntradaDocumento(o.id, antes=copy.deepcopy(o), depois=depois)
    return replace(dif, alterados=tuple(movidos.values()))


def no_editor(doc, novo) -> cd.DiferencaDocumento:
    """A troca do desenho inteiro pelo refeito, para o desfazer do editor."""
    return cd.DiferencaDocumento(f"Escala 1:{novo.escala}", doc.id,
                                 apagados=tuple(cd.EntradaDocumento(x.id, k, copy.deepcopy(x)) for k, x in enumerate(doc.objetos)),
                                 criados=tuple(cd.EntradaDocumento(x.id, k, copy.deepcopy(x)) for k, x in enumerate(novo.objetos)),
                                 propriedades=(("escala", doc.escala, novo.escala), ("aplicacao", copy.deepcopy(doc.aplicacao), copy.deepcopy(novo.aplicacao))))
