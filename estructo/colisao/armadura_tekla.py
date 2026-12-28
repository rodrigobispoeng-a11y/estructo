"""TK.4c (D-3650): as barras que o detalhe recebeu do Tekla, no 3D dele. Sem Qt.

`DocumentoDesenho.armadura_tekla` guarda, por posição, o que veio: a bitola e o aço e, se as barras mudaram de lugar ou de quantidade, o eixo de
cada uma no sistema do detalhe. A posição que foi editada depois à mão volta ao 3D de antes: a `assinatura` dela no desenho não confere mais.

    {"2": {"assinatura": [[bitola, quantidade, comprimento em cm], …], "bitola": 10.0, "aco": "50A", "barras": [[barra modelo, [[x, y, z], …]], …]}}

TK.4d (D-3653): a posição feita no Tekla tem também "ferro", o id dela no desenho, e "guids", as armaduras de lá. As barras dela só existem aqui e
ficam no 3D enquanto o ferro estiver no desenho. Na planta de lajes, "elemento" é o nome da laje delas (TK.4e, D-3656).

TK.4e (D-3654): a posição que era parte de outra tem "de", o número dela: até o envio seguinte, as barras ainda têm no Tekla o nome daquela. A que o
detalhe só mostra estendida tem também "ferro"; a que trocou o número de uma faixa ou de uma vista do desenho tem "ids", os ferros dela, e a que ficou
com as outras barras também: assim o registro vale depois de «Renumerar ferros».

TK.4f (D-3657): na planta de laje, a posição do cálculo mudada lá tem "barras" [[id do ferro, eixo], …] dos ferros dela, "era" {id do ferro: bitola de
antes}, porque as outras camadas continuam onde estavam, e "lajes" {id do ferro: nome da laje dele}. As que o 3D poria noutro lugar por causa da mudança
(a vizinha na viga comum) são guardadas do mesmo jeito.
"""
from __future__ import annotations

import math
from dataclasses import replace


def assinatura(doc, marca: int) -> list:
    from estructo.desenho import relacao_ferros as rf
    return _assinatura(f for _i, f in rf._ferros(doc) if f.marca == marca)


def _assinatura(ferros) -> list:
    from estructo.desenho import ferro_desenho as fdz
    return sorted([round(float(f.bitola), 2), fdz.quantidade_total(f), fdz.comprimento_cm(f)] for f in ferros)


def como_veio(doc, marca: int, v: dict) -> bool:
    """A posição não foi editada depois de vir do Tekla."""
    dela = _dela(doc, marca, v) if v.get("ids") else ()
    if _de_laje(doc) and v.get("ids"):                      # «Renumerar ferros» pode ter juntado a ela outra posição igual
        return _assinatura(dela) == [list(q) for q in v["assinatura"]]
    return assinatura(doc, dela[0].marca if dela else marca) == [list(q) for q in v["assinatura"]]


def vindas_do_tekla(doc) -> dict[int, dict]:
    """As posições que ainda estão como vieram do Tekla."""
    return {m: v for m, v in _sem_ferro_proprio(doc).items() if como_veio(doc, m, v)}


def _sem_ferro_proprio(doc) -> dict[int, dict]:
    """As posições que têm faixa ou vista no desenho. O número é o de quando vieram, que é o das barras do 3D, também se o detalhe foi renumerado."""
    registros = {int(m): v for m, v in (doc.armadura_tekla or {}).items() if not v.get("ferro")}
    if not _de_laje(doc) or not registros:
        return registros
    # na planta de laje, o 3D sai dos ferros, com o número de agora
    marcas = {o.id: o.ferro.marca for o in doc.objetos if o.ferro is not None}
    return {marcas[i]: v for v in registros.values() for i in v["ids"][:1] if i in marcas}


def _de_laje(doc) -> bool:
    return (getattr(doc, "aplicacao", None) or {}).get("tipo") == "laje"


def _como_vieram(doc) -> list[dict]:
    """Os registros da planta de laje que ainda valem; dois deles podem ter hoje o mesmo número."""
    return [v for m, v in (doc.armadura_tekla or {}).items() if not v.get("ferro") and como_veio(doc, int(m), v)]


def das_faixas(doc) -> dict:
    """O que o 3D da planta de laje precisa saber do que veio do Tekla: "feitas", os ferros das feitas lá; "ferros", os das posições que vieram, também se
    foram editadas depois; e, dos que estão como vieram, "era" {ferro: bitola do cálculo} e "lajes" {ferro: nome da laje dele}."""
    if not getattr(doc, "armadura_tekla", None):
        return {"feitas": (), "ferros": (), "era": {}, "lajes": {}}
    vindas = _como_vieram(doc)
    return {"feitas": {v["ferro"] for v in feitas_no_tekla(doc).values()}, "ferros": {i for v in doc.armadura_tekla.values() for i in v.get("ids") or ()},
            **{k: {i: q for v in vindas for i, q in (v.get(k) or {}).items()} for k in ("era", "lajes")}}


def partes(doc) -> dict[int, dict]:
    """{marca: o que veio} das posições que eram parte de outra e não foram apagadas (D-3654). No pilar, o ferro delas pode estar noutra prancha."""
    return {m: v for m, v in {**_sem_ferro_proprio(doc), **feitas_no_tekla(doc)}.items() if v.get("de") and (_dela(doc, m, v) or como_veio(doc, m, v))}


def _dela(doc, m: int, v: dict) -> list:
    """Os ferros da posição no desenho, achados pelo id se o registro o tem."""
    return [o.ferro for o in doc.objetos if o.ferro is not None and (o.id in v["ids"] if v.get("ids") else o.ferro.marca == m)]


def renumerada(doc, m: int) -> bool:
    """A posição veio do Tekla com outro número: o do desenho não é mais o das barras do 3D."""
    v = (doc.armadura_tekla or {}).get(str(m)) or {}
    return bool(v.get("ids")) and any(f.marca != m for f in _dela(doc, m, v))


def feitas_no_tekla(doc) -> dict[int, dict]:
    """{marca de agora: o que veio}: as posições feitas no Tekla que estão no desenho, também se ele foi renumerado."""
    novas = {v["ferro"]: v for v in (getattr(doc, "armadura_tekla", None) or {}).values() if v.get("ferro")}
    return {int(o.ferro.marca): novas[o.id] for o in doc.objetos if o.ferro is not None and o.id in novas} if novas else {}


def so_estendida(doc, marca: int) -> bool:
    """A posição que o detalhe só mostra estendida, abaixo dele: não tem faixa nem vista no desenho."""
    return marca in feitas_no_tekla(doc)


def aplicar(doc, colocacao):
    """A colocação com as posições que vieram do Tekla."""
    colocacao = _com_as_feitas_la(doc, colocacao)
    if _de_laje(doc):
        _nas_faixas(colocacao, [q for v in _como_vieram(doc) for q in v.get("barras") or ()])
        return colocacao
    vindas = vindas_do_tekla(doc)
    ferros: dict = {}
    for o in doc.objetos:
        if o.ferro is not None:
            ferros.setdefault(o.ferro.marca, []).append(o)
    # a parte que trocou o número de um ferro e depois foi editada não tem barras no 3D de antes: ficam as de lá, com a bitola de agora
    for m, v in partes(doc).items():
        if m not in vindas and not v.get("ferro"):
            f = _dela(doc, m, v)[0]
            vindas[m] = {**v, "bitola": float(f.bitola), "aco": f.aco}
    _sem_repetir(doc, colocacao, vindas)
    if not vindas:
        return colocacao
    por_id, usados, saida = {b.id: b for b in colocacao.barras}, set(), []
    da_marca: dict = {}
    for b in colocacao.barras:
        da_marca.setdefault(b.marca, b)
    for b in colocacao.barras:
        v = vindas.get(b.marca)
        if v is None:
            saida.append(b)
        elif not v.get("barras"):
            saida.append(replace(b, bitola=v["bitola"], aco=v["aco"], pino=None, envolvente=None))
    for m, v in vindas.items():
        for k, (modelo, pontos) in enumerate(v.get("barras") or ()):
            b = por_id.get(modelo) or por_id.get(modelo.rpartition(".")[0])
            if b is None or b.marca not in (m, v.get("de")):        # a posição repartida: a numeração das barras do 3D mudou
                b = da_marca.get(m) or da_marca.get(v.get("de"))
            if b is None:                                   # o detalhe foi refeito com outras barras
                continue
            ident = modelo if modelo not in usados else f"{modelo}.{k}"
            usados.add(ident)
            if b.marca == m and modelo in colocacao.grupos:
                colocacao.grupos.setdefault(ident, colocacao.grupos[modelo])
            else:
                colocacao.grupos[ident] = tuple(o.id for o in ferros.get(m, ()))
            saida.append(replace(b, id=ident, marca=m, pontos=tuple(tuple(q) for q in pontos), bitola=v["bitola"], aco=v["aco"], pino=None, envolvente=None,
                                 fechada=False))
    colocacao.barras = saida
    return colocacao


def _nas_faixas(colocacao, eixos: list) -> None:
    """As barras de cada ferro da planta de laje [[id do ferro, eixo]], no lugar em que estão no Tekla."""
    dela, novas = {}, {}
    for b in colocacao.barras:
        dela.setdefault(colocacao.grupos.get(b.id), []).append(b)
    for ferro, pontos in eixos:
        livres = dela.get((ferro,))
        if livres:
            c = _meio(pontos)
            b = min(livres, key=lambda q: math.dist(_meio(q.pontos), c))
            livres.remove(b)
            novas[b.id] = replace(b, pontos=tuple(tuple(q) for q in pontos))
    colocacao.barras = [novas.get(b.id, b) for b in colocacao.barras]


def _sem_repetir(doc, colocacao, vindas: dict) -> None:
    """A posição de que saiu uma parte e que depois foi editada à mão volta ao 3D de antes, que pode ter também as barras da parte: elas saem dali."""
    from estructo.desenho import ferro_desenho as fdz
    partes = [v for v in (*vindas.values(), *feitas_no_tekla(doc).values()) if v.get("de") and v["de"] not in vindas]
    for v in partes:
        do_3d = [b for b in colocacao.barras if b.marca == v["de"]]
        sobram = len(v["barras"])
        if (doc.aplicacao or {}).get("tipo") != "pilar":        # o pilar tem os outros lances noutra prancha, e o 3D dele sai do cálculo
            sobram = min(sobram, len(do_3d) - sum(fdz.quantidade_total(o.ferro) for o in doc.objetos
                                                  if o.ferro is not None and o.ferro.marca == v["de"] and not o.ferro.vinculo))
        for _id, pontos in v["barras"][:max(sobram, 0)]:
            c = _meio(pontos)
            perto = min(do_3d, key=lambda b: math.dist(_meio(b.pontos), c), default=None)
            if perto is not None:
                do_3d.remove(perto)
                colocacao.barras = [b for b in colocacao.barras if b is not perto]


def _meio(pontos) -> tuple:
    return tuple(sum(p[k] for p in pontos) / len(pontos) for k in range(3))


def _com_as_feitas_la(doc, colocacao):
    from estructo.colisao.barra3d import Barra3D
    ferros = {o.id: o.ferro for o in doc.objetos if o.ferro is not None}
    novas, feitas = [], feitas_no_tekla(doc)
    # o ferro delas no desenho não dá outras barras (na planta de laje, o 3D sai dos ferros)
    colocacao.barras = [b for b in colocacao.barras if b.marca not in feitas]
    for m, v in feitas.items():
        f = ferros[v["ferro"]]
        uso = "estribo" if f.uso == "estribo" else "longitudinal"
        for ident, pontos in v["barras"]:
            novas.append(Barra3D(ident, tuple(tuple(q) for q in pontos), float(f.bitola), f.aco, uso, papel=uso, marca=m, elemento=v.get("elemento", "")))
            colocacao.grupos[ident] = (v["ferro"],)
    if novas:
        colocacao.barras = [*colocacao.barras, *novas]
    return colocacao
