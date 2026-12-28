"""O que deste edifício está no modelo do Tekla (TK.2b, D-3214). Sem Qt.

O Tekla dá a cada peça um GUID que não muda quando ela é movida nem quando o modelo é salvo. O edifício guarda, em
`Edificio.ponte_tekla`, o GUID de cada peça que é dele, enviada ou feita no Tekla:

    {"envios": [marcas dos envios, em ordem],
     "pecas": {guid: {"ids": [identificação da peça], "envio": envio que a criou ou "", "marca": [geometria, seção] ou None}},
     "componentes": {guid: {"ligacao": id da ligação daqui, "parametros": os que o componente tinha quando ela foi igualada a ele}}}

A placa feita no Tekla que cobre vários painéis é de várias lajes: `ids` tem todas. Com isso a peça movida é a mesma, e a que sumiu foi apagada lá, não é elemento novo daqui. A `marca` só vai na peça feita no Tekla, que não
leva a dela gravada. Cada envio grava a sua marca na malha do modelo: num modelo fechado sem salvar ela não está, e o que só esse envio criou
não conta como apagado.
"""
from __future__ import annotations

import uuid

from estructo.tekla.curvas import completar
from estructo.tekla.marca import marca

MAXIMO_DE_ENVIOS = 50


def chave_da_peca(ident: str) -> tuple[str, str, int]:
    """(elemento, ocorrência, trecho) da identificação gravada na peça."""
    partes = str(ident or "").split(":")
    if len(partes) < 3:
        return "", "", 0
    trecho = partes[3].split("~")[0] if len(partes) > 3 else ""
    return partes[0], f"{partes[1]}:{partes[2].split('~')[0]}", int(trecho) if trecho.isdigit() else 0


def _marca_do_modelo(lido: dict) -> str:
    return next((str(m.get("envio") or "") for m in lido.get("malhas", ()) if m.get("id") == "Estructo"), "")


def pecas_do_modelo(guardado: dict, lido: dict) -> dict[str, dict]:
    """Do que o edifício guarda, as peças que o modelo aberto com certeza já teve; vazio se é outro modelo."""
    pecas, envios = (guardado or {}).get("pecas") or {}, (guardado or {}).get("envios") or []
    no_modelo, atual = {p.get("guid") for p in lido.get("pecas", ())}, _marca_do_modelo(lido)
    if atual not in envios and no_modelo.isdisjoint(pecas):
        return {}
    if atual and atual not in envios:                        # o modelo é mais novo que este arquivo do Estructo
        return dict(pecas)
    ate = set(envios[:envios.index(atual) + 1]) if atual else set()
    return {g: d for g, d in pecas.items() if not d.get("envio") or d["envio"] in ate}


def identificar(lido: dict, pecas: dict[str, dict]) -> dict:
    """A leitura com cada peça reconhecida pelo GUID (`vinculo`: os ids que o edifício guarda). A cópia feita no Tekla leva junto a identificação
    da original: aqui ela a perde (fica em `id_alheio` e `tipo_alheio`), e vale como peça feita lá."""
    itens = {i["nome"]: i for i in lido.get("perfis", ())}
    lido = {**lido, "pecas": [completar(p, itens.get(p.get("perfil"))) for p in lido.get("pecas", ())]}
    donos = {i: g for g, d in pecas.items() for i in d["ids"]}
    por_id: dict[str, list[dict]] = {}
    for p in lido.get("pecas", ()):
        if p.get("id"):
            por_id.setdefault(p["id"], []).append(p)
    originais = {}
    for ident, lista in por_id.items():
        do_guid = next((p for p in lista if p.get("guid") == donos.get(ident)), None)
        iguais_ao_envio = (p for p in lista if p.get("base") and marca(p)[0] == p["base"][0])
        originais[ident] = id(do_guid or next(iguais_ao_envio, lista[0]))
    saida = []
    for p in lido.get("pecas", ()):
        dela = pecas.get(p.get("guid"))
        ident = p.get("id") or ""
        propria = ident and originais[ident] == id(p) and (
            dela is None or chave_da_peca(ident)[0] in {chave_da_peca(i)[0] for i in dela["ids"]})
        if ident and not propria:
            p = {**p, "id": "", "tipo": "", "pavimento": "", "base": None, "id_alheio": ident, "tipo_alheio": p.get("tipo", "")}
        if dela is not None and not propria:
            p = {**p, "vinculo": dela["ids"], "base": dela.get("marca")}
        saida.append(p)
    return {**lido, "pecas": saida}


def nova_marca() -> str:
    return uuid.uuid4().hex[:12]


def guardar(guardado: dict, pecas: dict[str, dict], envio: str = "") -> dict:
    """O registro com estas peças; `envio`: a marca do envio que acabou de ser gravado."""
    envios = [*((guardado or {}).get("envios") or ()), *([envio] if envio else ())]
    return {**(guardado or {}), "envios": envios[-MAXIMO_DE_ENVIOS:], "pecas": pecas}


def ligada(ids: list[str], p: dict) -> dict:
    """O registro da peça feita no Tekla, como está agora."""
    return {"ids": ids, "envio": "", "marca": marca(p)}


def depois_do_envio(guardado: dict, lido: dict, dados: dict, feito: dict, envio: str) -> dict:
    """O registro depois de `gravar`: `dados` é o que foi enviado (`casar`) e `feito`, a resposta do Tekla."""
    antigas = pecas_do_modelo(guardado, lido)
    no_modelo = {p.get("guid") for p in lido.get("pecas", ())}
    mapa = feito.get("mapa") or {}
    do_envio = {*mapa, *dados.get("manter", ())}
    apagou = bool(feito.get("apagadas"))
    pecas = {g: d for g, d in antigas.items() if d.get("marca") is not None
             or d["ids"][0] not in mapa and not (apagou and d["ids"][0] not in do_envio)}
    pecas.update(dados.get("ligadas") or {})
    atual = _marca_do_modelo(lido)
    for ident, guid in mapa.items():
        antes = antigas.get(guid)
        pecas[guid] = {"ids": [ident], "envio": antes["envio"] if antes else atual if guid in no_modelo else envio, "marca": None}
    limpo = guardado if antigas else {}                      # outro modelo: o registro recomeça
    if atual and atual not in (limpo.get("envios") or ()):
        limpo = {**limpo, "envios": [*(limpo.get("envios") or ()), atual]}
    return guardar(limpo, pecas, envio)
