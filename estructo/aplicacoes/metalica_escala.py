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
from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_ligacoes as ml
from estructo.aplicacoes import ligacoes_verificadas as lv
from estructo.aplicacoes.metalica_folha import APLICACAO, CHAPAS, GABARITO, ITEM, QUADRO, TIPO
from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.desenho import projecao_metalica as pj
from estructo.desenho import verificacao as vf
from estructo.modelo import comandos as cm
from estructo.modelo import documentos_sob_demanda as sob_demanda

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


def escolhidas(edificio, ligacoes, bases, fixos: bool = False) -> dict[str, int]:
    """{nome do desenho de agora: escala escolhida}. `fixos` (AS.2b): os nomes estão guardados, e a escala segue o nome e não o lugar."""
    tipicos, saida = _tipicos(ligacoes, bases), {}
    for tipo, nome, dados in sob_demanda.campos(edificio.documentos, "tipo", "nome", "aplicacao"):
        if tipo != TIPO or not (n := (dados or {}).get(ESCOLHIDA)):
            continue
        if (lugar := dados.get(LUGAR)) and not (fixos and nome in tipicos):
            if not _TIPICO.fullmatch(nome or ""):              # a cópia de «Salvar como», com outro nome
                continue
            perto = min(((math.dist(lugar, p), x) for x, pontos in tipicos.items() for p in pontos), default=(math.inf, ""))
            if perto[0] > MESMO_LUGAR:                         # o nó saiu do modelo
                continue
            nome = perto[1]
        saida[nome] = int(n)
    return saida


def sem_a_escala(texto: str) -> str:
    return _DA_FOLHA.sub(r"\1", texto or "")


def interrupcoes(documentos) -> dict[str, tuple[float, float]]:
    """{nome do desenho da peça: a interrupção escolhida} (MET.30e)."""
    return {d.nome: tuple(x) for d in documentos if d.tipo == TIPO and (x := (d.aplicacao or {}).get("interrupcao"))}


def escolher(o, doc, nome: str) -> None:
    """A escala escolhida de `doc`, para o desenho que sai agora com o nome `nome` (a marca pode ter mudado)."""
    n = (doc.aplicacao or {}).get(ESCOLHIDA)
    o.escalas = {nome: int(n)} if n else {}
    x = (doc.aplicacao or {}).get("interrupcao")
    o.interrupcoes = {nome: tuple(x)} if x else {}


def marcar(docs, o, ligacoes, bases) -> None:
    """Grava a escolha nos desenhos feitos com ela."""
    tipicos = _tipicos(ligacoes, bases) if o.escalas else {}
    for d in docs:
        if d.nome in o.escalas:
            d.aplicacao[ESCOLHIDA] = d.escala
            if d.nome in tipicos:
                d.aplicacao[LUGAR] = [round(v, 1) for v in tipicos[d.nome][0]]


def _item(doc) -> str:
    dados = doc.aplicacao or {}
    return dados.get(ITEM) or doc.nome


def tem_escala(doc) -> bool:
    """O desenho da estrutura metálica que é refeito na escala pedida; o quadro de nós, as listas e a simbologia não têm escala."""
    from estructo.aplicacoes import trelicada_desenho as td
    dados = doc.aplicacao or {}
    if doc.tipo != TIPO or dados.get("tipo") != APLICACAO or dados.get(GABARITO):         # o gabarito é em tamanho real
        return False
    if dados.get(td.FOLHA_LAJES) == CHAPAS:                    # nela também vão as listas e a simbologia
        return "marca" in dados
    return doc.nome != QUADRO


def na_escala(edificio, criterios, doc, n: int, modelo: str = lv.SEM_CHAVE):
    """O documento novo, do modelo de agora, em 1:n; None se o modelo não dá esse desenho (a cópia de «Salvar como», o nó que saiu)."""
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_pilar as mpl
    from estructo.desenho.etapas_detalhamento import INTEIRA
    if not dd.ESCALA_MIN <= int(n) <= dd.ESCALA_MAX:
        raise cm.ComandoRecusado(f"escala de 1:{dd.ESCALA_MIN} a 1:{dd.ESCALA_MAX}, com N inteiro")
    e = copy.copy(edificio)
    vista = doc.aplicacao.get("vista_id")
    if vista:
        e.vistas_desenho = [replace(v, escala=int(n)) if v.id == vista else v for v in edificio.vistas_desenho]
        escolha = md.Escolha(vistas=frozenset({vista}))
    else:
        d = copy.copy(doc)
        d.aplicacao = {k: v for k, v in doc.aplicacao.items() if k != LUGAR} | {ESCOLHIDA: int(n)}
        if d.aplicacao.get("peca_simples") and (m := next((m for x, m in md.so_do_perfil(edificio, criterios) if x.id == doc.id), None)) is not None:
            d.nome = mj.nome_do_perfil(m.marca)                                          # AS.2w: a marca do perfil pode ter mudado
        e.documentos = [*(x for x in edificio.documentos if x.id != doc.id), d]          # por último: vale sobre as outras escolhas
        escolha = md.Escolha(desenhos=frozenset({_item(d)}))
    docs, _avisos = md.documentos(e, criterios, escolha, modelo=modelo, localizacao_na_folha=mpl.LOCALIZACAO in doc.aplicacao)
    novo = next((x for x in docs if (x.aplicacao.get("vista_id") == vista if vista else x.nome == d.nome)), None)
    if novo is not None:
        mj.marca_ate_detalhar(doc, novo)
    if novo is not None and INTEIRA in doc.aplicacao:
        novo.aplicacao[INTEIRA] = doc.aplicacao[INTEIRA]
    return novo


def diferenca(edificio, doc, novo, pranchas=None, **campos) -> cm.Diferenca:
    """Põe no projeto o desenho refeito, com as vistas das folhas na escala dele e no lugar em que cabem. `pranchas`: os critérios de
    pranchas; `campos`: outros do documento. Uma ação do desfazer."""
    mudou = cm.alterar(edificio, doc.id, escala=novo.escala, niveis=novo.niveis, objetos=novo.objetos, aplicacao=novo.aplicacao, **campos)
    vista = _da_vista_criada(edificio, doc, novo.escala)
    return vistas_junto(edificio, replace(mudou, descricao=f"Escala de {doc.nome} 1:{novo.escala}", alterados=mudou.alterados + vista), pranchas)


def _da_vista_criada(edificio, doc, n: int) -> tuple:
    vista = (doc.aplicacao or {}).get("vista_id")
    dono = next((d for d in edificio.documentos if d.aplicacao.get("vista_id") == vista), None)
    if dono is None or dono.nome != doc.nome or not any(v.id == vista for v in edificio.vistas_desenho):     # a cópia não manda na vista
        return ()
    return cm.alterar(edificio, vista, escala=int(n)).alterados


def editada(edificio, criterios, doc, campos: dict, pranchas=None, modelo: str = lv.SEM_CHAVE) -> cm.Diferenca:
    """O desenho editado (ou a cópia) noutra escala, com a escolha guardada para quando ele for refeito. `campos`: os do documento."""
    n = int(campos.get("escala", doc.escala))
    mudou_escala = n != doc.escala                      # só outra escala é uma escolha: cotar ou marcar não prende o desenho na de agora
    novo = na_escala(edificio, criterios, doc, n, modelo) if mudou_escala else doc
    dados = {k: v for k, v in campos.get("aplicacao", doc.aplicacao).items() if k not in (ESCOLHIDA, LUGAR)}
    if novo is not None:
        dados |= {k: novo.aplicacao[k] for k in (ESCOLHIDA, LUGAR) if k in novo.aplicacao}
    mudou = vf.alterar_detalhe(edificio, doc.id, **{**campos, "aplicacao": dados})
    if not mudou_escala:
        return mudou
    mudou = replace(mudou, descricao=f"Escala de {doc.nome} 1:{n}", alterados=mudou.alterados + _da_vista_criada(edificio, doc, n))
    return vistas_junto(edificio, mudou, pranchas)


def vistas_junto(edificio, dif: cm.Diferenca, pranchas=None) -> cm.Diferenca:
    """A diferença com as vistas das folhas na escala nova dos desenhos metálicos que ela muda: noutra escala, os textos sairiam de outro
    tamanho no papel. Vale para a troca pedida, o critério e o número que passou para outro nó."""
    trocas = [a for a in dif.alterados if a.tipo == "DocumentoDesenho" and a.depois.tipo == TIPO and a.antes.escala != a.depois.escala]
    if not trocas:
        return dif
    e, novas = copy.copy(edificio), []
    depois = {a.id: a.depois for a in dif.alterados if a.tipo == "DocumentoDesenho"}
    sai = {x.id for x in dif.apagados}
    e.documentos = [depois.get(d.id, d) for d in edificio.documentos if d.id not in sai]
    e.vistas_folha = [v for v in edificio.vistas_folha if v.id not in sai]
    for a in trocas:
        for v in [v for v in e.vistas_folha if v.documento_id == a.id]:
            mudou = _vista_na_folha(e, v, a.antes, a.depois, pranchas).alterados
            novas += mudou
            e.vistas_folha = [mudou[0].depois if mudou and x.id == v.id else x for x in e.vistas_folha]
    return replace(dif, alterados=dif.alterados + tuple(novas))


def _vista_na_folha(edificio, v, doc, novo, criterios) -> cm.Diferenca:
    """`edificio` já tem o desenho novo; `doc` é o de antes. A vista com o desenho novo: no mesmo centro; se ali ele sai da moldura ou passa por cima de outro, encostado por dentro da moldura ou, em
    último caso, no primeiro lugar livre. Sem lugar na folha, fica no mesmo centro e a folha avisa."""
    n = int(novo.escala)
    antes, depois = fl.caixa_no_papel(v, doc), fl.caixa_no_papel(replace(v, escala=n), novo)
    folha = next((f for f in edificio.folhas if f.id == v.folha_id), None)
    if antes is None or depois is None or folha is None:
        return fl.alterar_vista(edificio, v.id, escala=n)
    largura, altura = depois[2] - depois[0], depois[3] - depois[1]
    canto = [(antes[k] + antes[k + 2]) / 2 - t / 2 for k, t in ((0, largura), (1, altura))]
    e = copy.copy(edificio)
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


def trocar(edificio, criterios, documento_id: str, n: int, pranchas=None, modelo: str = lv.SEM_CHAVE) -> cm.Diferenca:
    """A escala do desenho na folha. O que foi editado ou verificado mantém a edição: a peça muda de tamanho e os textos acompanham."""
    doc = next(d for d in edificio.documentos if d.id == documento_id)
    if doc.verificacao == vf.GERADA and (feito := na_escala(edificio, criterios, doc, n, modelo)) is not None:
        return diferenca(edificio, doc, feito, pranchas)
    novo = copy.deepcopy(doc)
    try:
        cd.aplicar(novo, com_a_edicao(novo, n))
    except cd.ComandoRecusado as recusa:
        raise cm.ComandoRecusado(str(recusa)) from recusa
    return editada(edificio, criterios, doc, {"escala": novo.escala, "objetos": novo.objetos, "aplicacao": novo.aplicacao}, pranchas, modelo)


def com_a_edicao(doc, n: int) -> cd.DiferencaDocumento:
    """O desenho editado em 1:n: `projecao_metalica.definir_escala`, com o número certo onde o desenho diz a escala dele."""
    dif = pj.definir_escala(doc, n)
    velha, nova = int(doc.escala), round(float(n))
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
