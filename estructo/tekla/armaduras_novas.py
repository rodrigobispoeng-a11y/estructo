"""TK.4d (D-3653): as armaduras feitas no Tekla, nas peças do Estructo, viram posições novas do detalhe do elemento. Sem Qt.

A barra entra no desenho estendida, abaixo do detalhe, com as medidas e a chamada, na tabela de ferros e no 3D, no lugar em que está no Tekla. O
detalhe guarda de que armaduras de lá ela veio: nas voltas seguintes elas são comparadas, não trazidas outra vez, e o envio não as repete.

TK.4e (D-3656): na planta de armação da laje a barra entra no lugar dela, com a faixa (`aplicacoes.ferro_na_laje`), na positiva ou na negativa,
conforme a altura em que está.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from estructo.colisao.armadura_tekla import assinatura, feitas_no_tekla
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import posicao_forma as fx
from estructo.desenho.comandos_documento import ComandoRecusado
from estructo.tekla.vinculo import chave_da_peca, identificar

SEM_POSICAO_NOVA = {"estaca": "o detalhe é de um tipo de estaca"}
PLANO = 10.0              # mm: a barra dobrada num plano só
CURTA = 10.0              # mm
FORMAS = 6                # acima disto, a armadura é de comprimento variável


def posicao(doc, marca: int) -> str:
    """O nome da posição nas barras do edifício: as da positiva e as da negativa da laje têm numeração própria (`bim.exportar_ifc`)."""
    app = doc.aplicacao or {}
    if app.get("tipo") != "laje":
        return f"N{marca}"
    return f"N{marca} {'negativa' if app.get('face') == 'superior' else 'positiva'}"


def _da_posicao(edificio) -> dict[tuple[str, str], dict]:
    return {(d.id, posicao(d, m)): v for d in edificio.documentos for m, v in feitas_no_tekla(d).items() if v.get("guids")}


def ha(edificio) -> bool:
    return bool(_da_posicao(edificio))


def de_la(edificio, barras, donos: list[str], lido: dict, conhecidas: dict) -> dict[tuple[str, str], dict]:
    """As posições feitas no Tekla que seguem as armaduras de lá. A que o Estructo já enviou (a outro modelo, ou depois de apagada) é como as outras dele."""
    novas, la = _da_posicao(edificio), {r["guid"] for r in lido.get("armaduras", ())}
    if all(la & set(v["guids"]) for v in novas.values()):
        return novas
    nossas, enviadas = defaultdict(set), defaultdict(set)
    for r in lido.get("armaduras", ()):
        if r.get("id"):
            nossas[r["peca"]].add(r["nome"])
    for p in identificar(lido, conhecidas)["pecas"]:
        for i in [p["id"]] if p.get("id") else p.get("vinculo") or ():
            enviadas[chave_da_peca(i)[0]] |= nossas.get(p.get("guid"), set())
    elementos = defaultdict(set)
    for k, b in enumerate(barras):
        if (donos[k], b.posicao) in novas:
            elementos[donos[k], b.posicao].add(b.elemento_id)
    return {c: v for c, v in novas.items() if la & set(v["guids"]) or not any(c[1] in enviadas[e] for e in elementos[c])}


def do_envio(edificio, barras, donos: list[tuple[str, int]], lido: dict, conhecidas: dict, substituir: bool) -> tuple[list, list[str]]:
    """As barras que vão ao Tekla: as feitas lá já estão no modelo. As que foram apagadas lá só voltam com `substituir`; noutro modelo, vão todas."""
    from estructo.tekla.receber_armaduras import _donos
    if not ha(edificio):
        return barras, []
    de_quem = _donos(donos, len(barras))
    la = {r["guid"] for r in lido.get("armaduras", ())}
    ficam = {c for c, v in de_la(edificio, barras, de_quem, lido, conhecidas).items() if la & set(v["guids"]) or conhecidas and not substituir}
    nomes = {d.id: d.nome for d in edificio.documentos}
    lista = ", ".join(sorted(f"{nomes[d]} {n.split(' ')[0]}" for d, n in ficam))
    aviso = [f"Armaduras feitas no Tekla, que ficam como estão lá: {lista}."] if ficam else []
    return [b for k, b in enumerate(barras) if (de_quem[k], b.posicao) not in ficam], aviso


def trazidas(edificio, barras, donos: list[str], lido: dict, novas: dict, lugar) -> dict[tuple[str, str], dict]:
    """{(detalhe, posição): {lugar: `lugar` com as barras daqui e as de lá}} das `novas`, que já vieram antes."""
    from estructo.tekla.receber_armaduras import _Barra, _lidas, _onde
    saida, do_guid = defaultdict(dict), defaultdict(list)
    nomes = {d.id: d.nome for d in edificio.documentos}
    for k, b in enumerate(barras):
        chave = donos[k], b.posicao
        if chave in novas:
            q = saida[chave].setdefault(_onde(b), lugar())
            q.nomes.add(nomes[donos[k]])
            q.minhas.append(_Barra(b.posicao, "".join(c for c in b.aco if c.isdigit())[:2], round(float(b.bitola), 1),
                                   [tuple(1000.0 * c for c in p) for p in b.pontos], k))
    for chave in saida:
        for g in novas[chave]["guids"]:
            do_guid[g].append(chave)
    # a armadura de barras de mais de um comprimento virou mais de uma posição: cada barra é da posição e do lugar da mais parecida
    for r in lido.get("armaduras", ()):
        candidatas = [(m, q) for chave in do_guid.get(r["guid"], ()) for q in saida[chave].values() for m in q.minhas]
        for b in _lidas([r]) if candidatas else ():
            m, q = min(candidatas, key=lambda c: math.dist(c[0].centro, b.centro) + 3 * abs(c[0].comprimento - b.comprimento))
            b.nome = m.nome
            q.la.append(b)
    return saida


def acrescentar(edificio, barras, donos: list[str], lido: dict, conhecidas: dict, daqui: dict, novos: dict, volta) -> None:
    """As armaduras do Tekla que o edifício ainda não tem, como posições novas. `daqui`: as peças do
    edifício; `novos`: {id: detalhe já mudado nesta volta}, que as recebe."""
    import copy

    from estructo.tekla.receber_armaduras import _familia, _onde, _peca_mudou
    from estructo.tekla.marca import iguais, marca
    ja = {g for v in _da_posicao(edificio).values() for g in v["guids"]}
    por_peca = defaultdict(list)
    for r in lido.get("armaduras", ()):
        if not r.get("id") and r["guid"] not in ja:
            por_peca[r["peca"]].append(r)
    if not por_peca:
        return
    docs = {d.id: d for d in edificio.documentos}
    lugares = defaultdict(lambda: defaultdict(list))        # detalhe → lugar → índices das barras
    for k, b in enumerate(barras):
        lugares[donos[k]][_onde(b)].append(k)
    dos_elementos = defaultdict(list)
    for ident, onde in lugares.items():
        for elemento in {o[0] for o in onde}:
            dos_elementos[elemento].append(ident)
    do_detalhe, na_laje, sem = defaultdict(list), [], defaultdict(set)
    por_id = {p["id"]: p for p in daqui["pecas"]}
    for p in identificar(lido, conhecidas)["pecas"]:
        if p.get("guid") not in por_peca or not (p.get("id") or p.get("vinculo")):
            continue
        elementos = {chave_da_peca(i)[0] for i in ([p["id"]] if p.get("id") else p["vinculo"])}
        achados = [d for e in sorted(elementos) for d in dos_elementos.get(e, ())]
        if not achados:
            sem["o elemento ainda não tem detalhe aqui; gere o detalhamento e atualize de novo"].add(p["nome"])
            continue
        minha = por_id.get(p.get("id"))
        if _peca_mudou(p) and not (minha and iguais(marca(p), marca(minha))):
            sem["a peça também mudou no Tekla; traga a peça e atualize de novo"].add(p["nome"])
            continue
        da_laje = [d for d in achados if (docs[d].aplicacao or {}).get("tipo") == "laje"]
        if da_laje:
            na_laje += [(r, elementos, da_laje) for r in por_peca[p["guid"]]]
            continue
        tipo = (docs[achados[0]].aplicacao or {}).get("tipo")
        if tipo in SEM_POSICAO_NOVA:
            sem[SEM_POSICAO_NOVA[tipo]].add(p["nome"])
            continue
        do_detalhe[achados[0]] += [(r, elementos) for r in por_peca[p["guid"]]]
    for ident, rebars in do_detalhe.items():
        doc = copy.deepcopy(novos.get(ident) or docs[ident])
        familia = [novos.get(d.id) or d for d in _familia(edificio, docs[ident])]
        familia = [doc, *familia[1:]]                       # no pilar em várias pranchas a numeração é uma só
        for texto, nome, motivo in _no_detalhe(doc, docs[ident], barras, lugares[ident], rebars, familia):
            onde = f"{docs[ident].nome.split(' Lance')[0]} {nome}".strip()
            volta.linhas.append(("Só no Tekla", f"Armadura {texto} de {onde}: {motivo}") if motivo else ("Nova", f"Armadura de {onde}: {texto}"))
        novos[ident] = doc
    if na_laje:
        _nas_lajes(docs, barras, lugares, na_laje, novos, volta)
    volta.linhas += [("Só no Tekla", f"{', '.join(sorted(nomes))}: armaduras feitas no Tekla; {motivo}") for motivo, nomes in sem.items()]


def _no_detalhe(doc, original, barras, lugares: dict, rebars: list, familia: list) -> list[tuple[str, str, str]]:
    """Acrescenta a `doc` e devolve [(o que é, posição, por que não veio)]. `original`: o detalhe de que saíram as `barras`."""
    from estructo.tekla.receber_armaduras import _lidas, _locais, _no_sistema, _pares, _para_o_detalhe
    linhas, grupos, guids = [], defaultdict(lambda: defaultdict(list)), defaultdict(list)
    locais, modelos = _locais(original), {}
    levar, centros = {}, {o: [_centro(barras[k]) for k in ks] for o, ks in lugares.items()}
    for r, elementos in rebars:
        nome = r["nome"] or "sem nome"
        lidas = _lidas([r])
        try:
            if not lidas:
                raise ComandoRecusado("o Tekla não deu o eixo das barras")
            if any(b.comprimento < CURTA for b in lidas):
                raise ComandoRecusado("há barra sem comprimento")
            formas: list = []
            for b in lidas:
                if not any(mesma_forma(b, q) for q in formas):
                    formas.append(b)
            if len(formas) > FORMAS:
                raise ComandoRecusado("as barras têm comprimento variável; lance-a no detalhe")
            onde = min((o for o in lugares if o[0] in elementos), key=lambda o: min(math.dist(c, lidas[0].centro) for c in centros[o]))
            if onde not in levar:
                levar[onde] = _para_o_detalhe(locais, _espalhadas([barras[k] for k in lugares[onde]]))
            for b in lidas:
                chave = nome, b.aco, round(b.bitola, 1)
                chave = next((c for c in grupos if c[:3] == chave and mesma_forma(b, modelos[c])), (*chave, len(grupos)))
                modelos.setdefault(chave, b)
                grupos[chave][onde].append(_no_sistema(b, levar[onde]))
                if r["guid"] not in guids[chave]:
                    guids[chave].append(r["guid"])
        except ComandoRecusado as motivo:
            linhas.append((f"«{nome}»", "", str(motivo)))
    for chave, por_lugar in grupos.items():
        nome, aco, bitola, _a = chave
        try:
            la = next(iter(por_lugar.values()))
            if len(por_lugar) != len(lugares) or any(not _pares(la, q) for q in por_lugar.values()):
                raise ComandoRecusado("o detalhe vale para mais de um lugar, e a armadura não está igual em todos")
            marca = _acrescentar(doc, la, bitola, f"{aco}A", guids[chave], fx.ultima_marca(familia) + 1)
        except (ComandoRecusado, ValueError) as motivo:
            linhas.append((f"«{nome}»", "", str(motivo)))
            continue
        f = next(o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.marca == marca)
        espaco = f" c/{round(100 * f.espacamento_chamada, 1):g}" if f.espacamento_chamada else ""
        linhas.append((f"{len(la)} barra{'s' if len(la) > 1 else ''} ø{bitola:g}{espaco}".replace(".", ",") + f", C={fdz.comprimento_cm(f)}, feita no Tekla («{nome}»)",
                       f"N{marca}", ""))
    return linhas


def _nas_lajes(docs: dict, barras, lugares: dict, rebars: list, novos: dict, volta) -> None:
    """As das lajes, cada uma na planta da face em que está. `lugares`: {detalhe: {(laje, ocorrência): índices das barras}}."""
    import copy

    from estructo.aplicacoes import ferro_na_laje as fl
    from estructo.tekla.receber_armaduras import _lidas, _locais, _no_sistema, _pares, _para_o_detalhe
    levar, locais, grupos = {}, {}, defaultdict(lambda: defaultdict(list))

    def fora(nome, motivo):
        volta.linhas.append(("Só no Tekla", f"Armadura «{nome}» de {laje}: {motivo}"))
    for r, elementos, achados in rebars:
        nome, laje = r["nome"] or "sem nome", ""
        lidas = _lidas([r])
        try:
            if not lidas or any(b.comprimento < CURTA for b in lidas):
                raise ComandoRecusado("o Tekla não deu o eixo das barras" if not lidas else "há barra sem comprimento")
            ident, onde = min(((d, o) for d in achados for o in lugares[d] if o[0] in elementos),
                              key=lambda q: min(math.dist(_centro(barras[k]), lidas[0].centro) for k in _espalhadas(lugares[q[0]][q[1]])))
            geometria = next(v for v in docs[ident].aplicacao["lajes_3d"] if v["id"] == onde[0])
            laje = geometria["nome"]
            if (ident, onde) not in levar:
                locais.setdefault(ident, _locais(docs[ident]))
                levar[ident, onde] = _para_o_detalhe(locais[ident], _espalhadas([barras[k] for k in lugares[ident][onde]]))
            for b in lidas:
                daqui = _no_sistema(b, levar[ident, onde])
                eixo = [tuple(c / 1000.0 for c in q) for q in daqui.pontos]
                face = "superior" if fl.altura(eixo) > -float(geometria["h"]) / 2 else "inferior"
                chave = next((c for c in grupos if c[:5] == (onde[0], nome, b.aco, round(b.bitola, 1), face) and _na_mesma_faixa(c[5], (daqui, eixo))), None)
                chave = chave or (onde[0], nome, b.aco, round(b.bitola, 1), face, _Modelo(daqui, eixo, geometria, docs[ident]))
                grupos[chave][onde].append((daqui, r["guid"]))
        except ComandoRecusado as motivo:
            fora(nome, str(motivo))
    for (elemento, nome, aco, bitola, face, modelo), por_lugar in grupos.items():
        laje = modelo.laje["nome"]
        try:
            doc = next((d for d in docs.values() if (d.aplicacao or {}).get("tipo") == "laje" and d.aplicacao.get("face") == face
                        and d.pavimento_id == modelo.doc.pavimento_id and any(v["id"] == elemento for v in d.aplicacao.get("lajes_3d") or ())), None)
            if doc is None:
                raise ComandoRecusado(f"falta a planta da armadura {'negativa' if face == 'superior' else 'positiva'} da laje; gere o detalhamento")
            la = [b for b, _g in next(iter(por_lugar.values()))]
            onde_esta = {o for d in lugares for o in lugares[d] if o[0] == elemento}
            if set(por_lugar) != onde_esta or any(not _pares(la, [b for b, _g in q]) for q in por_lugar.values()):
                raise ComandoRecusado("a planta vale para mais de um pavimento, e a armadura não está igual em todos")
            novo = copy.deepcopy(novos.get(doc.id) or doc)
            feitos = []
            for grupo in _em_grupos(next(iter(por_lugar.values()))):
                guids = list(dict.fromkeys(g for q in por_lugar.values() for b, g in q if any(b.igual(c) for c in grupo)))
                feitos.append((_na_planta(novo, grupo, bitola, f"{aco}A", guids, laje), grupo))
        except (ComandoRecusado, ValueError) as motivo:
            fora(nome, str(motivo))
            continue
        novos[doc.id] = novo
        for f, la in feitos:
            volta.linhas.append(("Nova", _descrita(doc, f, len(la), bitola, laje, nome)))


def _descrita(doc, f, n: int, bitola: float, laje: str, nome: str) -> str:
    espaco = f" c/{round(100 * f.faixa[2], 1):g}" if n > 1 else ""
    return (f"Armadura de {doc.nome} N{f.marca}: na {laje}, {n} barra{'s' if n > 1 else ''} ø{bitola:g}{espaco}".replace(".", ",")
            + f", C={fdz.comprimento_cm(f)}, feita no Tekla («{nome}»)")


def _em_grupos(barras: list) -> list[list]:
    """As barras [(barra, guid)] de uma linha, separadas onde há um vão maior que os outros entre armaduras diferentes do Tekla."""
    d = max((0, 1), key=lambda k: max(b.centro[k] for b, _g in barras) - min(b.centro[k] for b, _g in barras))
    fila = sorted(barras, key=lambda q: q[0].centro[d])
    vaos = [q[0].centro[d] - p[0].centro[d] for p, q in zip(fila, fila[1:])]
    comum = sorted(vaos)[(len(vaos) - 1) // 2] if vaos else 0.0
    grupos = [[fila[0][0]]]
    for v, (_p, g), (b, h) in zip(vaos, fila, fila[1:]):
        if g != h and v > 1.5 * comum:
            grupos.append([])
        grupos[-1].append(b)
    return grupos


@dataclass(frozen=True, eq=False)
class _Modelo:
    """A primeira barra de um grupo, no sistema da planta (mm e m), com a laje e a planta de onde saíram as medidas."""
    barra: object
    eixo: list
    laje: dict
    doc: object


def _na_mesma_faixa(modelo: _Modelo, outra: tuple) -> bool:
    from estructo.aplicacoes import ferro_na_laje as fl
    return mesma_forma(modelo.barra, outra[0]) and abs(fl.altura(modelo.eixo) - fl.altura(outra[1])) <= fl.PLANO and fl.alinhadas(modelo.eixo, outra[1])


def _na_planta(doc, la: list, bitola: float, aco: str, guids: list[str], laje: str):
    from estructo.aplicacoes import ferro_na_laje as fl
    from estructo.desenho import documento as dd
    f = fl.na_planta(doc, fx.ultima_marca([doc]) + 1, _eixos(la), bitola, aco)
    nivel = next((o.nivel for o in doc.objetos if o.ferro is not None and o.ferro.faixa), 220)
    novo = dd.ObjetoDesenho(nivel, ferro=f)
    doc.objetos.append(novo)
    doc.armadura_tekla = {**(doc.armadura_tekla or {}), str(f.marca): {
        "assinatura": assinatura(doc, f.marca), "bitola": bitola, "aco": aco, "ferro": novo.id, "guids": guids, "elemento": laje,
        "barras": [[f"tk-{novo.id}-{k}", p] for k, p in enumerate(_eixos(la))]}}
    return f


def _eixos(la: list) -> list:
    return [[[c / 1000.0 for c in p] for p in b.pontos] for b in la]


def mesma_face(doc, marca: int, antes, agora) -> None:
    """Recusa a barra que passou do lado de baixo da laje para o de cima, ou o contrário: o lugar dela é a outra planta."""
    from estructo.aplicacoes import ferro_na_laje as fl
    nome = feitas_no_tekla(doc)[marca].get("elemento", "")
    h = next((1000.0 * float(v["h"]) for v in doc.aplicacao["lajes_3d"] if v["nome"] == nome), None)
    if h and (fl.altura(antes.pontos) > -h / 2) != (fl.altura(agora.pontos) > -h / 2):
        raise ComandoRecusado("a barra passou para a outra face da laje; apague-a nesta planta e atualize de novo, que ela entra na outra")


def refazer_na_planta(doc, marca: int, la: list, bitola: float, aco: str) -> None:
    """A posição feita no Tekla e já trazida à planta, com as barras como estão agora lá."""
    from estructo.aplicacoes import ferro_na_laje as fl
    chave, v = next((k, v) for k, v in doc.armadura_tekla.items() if v is feitas_no_tekla(doc)[marca])
    o = next(o for o in doc.objetos if o.id == v["ferro"])
    o.ferro = fl.na_planta(doc, marca, _eixos(la), bitola, aco, o.id)
    doc.armadura_tekla = {**doc.armadura_tekla, chave: {**v, "assinatura": assinatura(doc, marca), "bitola": bitola, "aco": aco,
                                                        "barras": [[f"tk-{o.id}-{k}", p] for k, p in enumerate(_eixos(la))]}}


def _acrescentar(doc, la: list, bitola: float, aco: str, guids: list[str], marca: int) -> int:
    from estructo.tekla.receber_armaduras import _passo_unico
    eixo = estendida(la[0].pontos)
    fx.acrescentar(doc, marca, eixo, bitola, aco, len(la), _passo_unico(la), e_estribo(la[0].pontos))
    ferro = next(o.id for o in doc.objetos if o.ferro is not None and o.ferro.marca == marca)
    doc.armadura_tekla = {**(doc.armadura_tekla or {}), str(marca): {
        "assinatura": assinatura(doc, marca), "bitola": bitola, "aco": aco, "ferro": ferro, "guids": guids,
        "barras": [[f"tk-{ferro}-{k}", [[c / 1000.0 for c in p] for p in b.pontos]] for k, b in enumerate(la)]}}
    return marca


def _centro(b) -> tuple:
    from estructo.tekla.armaduras import centro_e_comprimento
    return centro_e_comprimento([tuple(1000.0 * c for c in q) for q in b.pontos])[:3]


def _espalhadas(barras: list, n: int = 60) -> list:
    return barras[::max(1, len(barras) // n)]


def mesma_forma(a, b) -> bool:
    """Sem olhar o lugar nem o sentido: as medidas dos trechos e as distâncias entre as pontas de cada dobra."""
    def medidas(p):
        return [math.dist(q, r) for q, r in zip(p, p[1:])] + [math.dist(q, r) for q, r in zip(p, p[2:])]
    m = medidas(a.pontos)
    return len(a.pontos) == len(b.pontos) and any(all(abs(x - y) <= 5.0 for x, y in zip(m, medidas(p))) for p in (b.pontos, b.pontos[::-1]))


def _viradas(p) -> list[float]:
    u = [[(b[k] - a[k]) / math.dist(a, b) for k in range(3)] for a, b in zip(p, p[1:])]
    return [math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b)))))) for a, b in zip(u, u[1:])]


def e_estribo(p) -> bool:
    return len(p) >= 5 and (sum(_viradas(p)) >= 300.0 or math.dist(p[0], p[-1]) <= PLANO)


def estendida(pontos: list) -> list[tuple[float, float]]:
    """A barra no plano dela, em m, com o trecho mais longo deitado e as dobras para cima."""
    p = [pontos[0], *(q for q, v in zip(pontos[1:-1], _viradas(pontos)) if v > 0.5), pontos[-1]]
    k = max(range(len(p) - 1), key=lambda j: math.dist(p[j], p[j + 1]))
    d = math.dist(p[k], p[k + 1])
    e1 = [(b - a) / d for a, b in zip(p[k], p[k + 1])]

    def no_eixo(q):
        v = [b - a for a, b in zip(p[k], q)]
        t = sum(x * y for x, y in zip(v, e1))
        return t, [x - t * y for x, y in zip(v, e1)]
    r = max((no_eixo(q)[1] for q in p), key=lambda v: math.hypot(*v))
    if math.hypot(*r) <= PLANO:
        return [(0.0, 0.0), (math.dist(p[0], p[-1]) / 1000.0, 0.0)]
    e2 = [c / math.hypot(*r) for c in r]
    saida = []
    for q in p:
        t, v = no_eixo(q)
        y = sum(a * b for a, b in zip(v, e2))
        if math.dist(v, [y * c for c in e2]) > PLANO:
            raise ComandoRecusado("a barra é dobrada em mais de um plano; lance-a no detalhe")
        saida.append((round(t / 1000.0, 5), round(y / 1000.0, 5)))
    if e1[max(range(3), key=lambda j: abs(e1[j]))] < 0:
        saida = [(-x, y) for x, y in saida]
    return saida
