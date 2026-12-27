"""TK.4d (D-3653): as armaduras feitas no Tekla, nas peças do Estructo, viram posições novas do detalhe do elemento. Sem Qt.

A barra entra no desenho estendida, abaixo do detalhe, com as medidas e a chamada, na tabela de ferros e no 3D, no lugar em que está no Tekla. O
detalhe guarda de que armaduras de lá ela veio: nas voltas seguintes elas são comparadas, não trazidas outra vez, e o envio não as repete.
"""
from __future__ import annotations

import math
from collections import defaultdict

from estructo.colisao.armadura_tekla import assinatura, feitas_no_tekla
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import posicao_forma as fx
from estructo.desenho.comandos_documento import ComandoRecusado
from estructo.tekla.vinculo import chave_da_peca, identificar

SEM_POSICAO_NOVA = {"laje": "na planta de armação da laje a barra tem lugar próprio; lance-a no detalhe", "estaca": "o detalhe é de um tipo de estaca"}
PLANO = 10.0              # mm: a barra dobrada num plano só
FORMAS = 6                # acima disto, a armadura é de comprimento variável


def _da_posicao(edificio) -> dict[tuple[str, str], dict]:
    return {(d.id, f"N{m}"): v for d in edificio.documentos for m, v in feitas_no_tekla(d).items()}


def ha(edificio) -> bool:
    return any(feitas_no_tekla(d) for d in edificio.documentos)


def separar(edificio, barras, donos: list[str]) -> list[int]:
    """Os índices das barras que são do Estructo, sem as que o detalhe recebeu feitas no Tekla."""
    novas = _da_posicao(edificio)
    return [k for k, b in enumerate(barras) if (donos[k], b.posicao) not in novas]


def do_envio(edificio, barras, donos: list[tuple[str, int]], lido: dict, conhecidas: dict, substituir: bool) -> tuple[list, list[str]]:
    """As barras que vão ao Tekla: as feitas lá já estão no modelo. As que foram apagadas lá só voltam com `substituir`; noutro modelo, vão todas."""
    from estructo.tekla.receber_armaduras import _donos
    novas = _da_posicao(edificio)
    if not novas:
        return barras, []
    la = {r["guid"] for r in lido.get("armaduras", ())}
    ficam = {c for c, v in novas.items() if la & set(v["guids"]) or conhecidas and not substituir}
    de_quem = _donos(donos, len(barras))
    nomes = {d.id: d.nome for d in edificio.documentos}
    lista = ", ".join(sorted(f"{nomes[d]} {n}" for d, n in ficam))
    aviso = [f"Armaduras feitas no Tekla, que ficam como estão lá: {lista}."] if ficam else []
    return [b for k, b in enumerate(barras) if (de_quem[k], b.posicao) not in ficam], aviso


def trazidas(edificio, barras, donos: list[str], lido: dict, lugar) -> dict[tuple[str, str], dict]:
    """{(detalhe, posição): {lugar: `lugar` com as barras daqui e as de lá}} das que já vieram antes."""
    from estructo.tekla.receber_armaduras import _Barra, _lidas, _onde
    novas, saida = _da_posicao(edificio), defaultdict(dict)
    if not novas:
        return saida
    nomes = {d.id: d.nome for d in edificio.documentos}
    por_guid = {r["guid"]: r for r in lido.get("armaduras", ())}
    for k, b in enumerate(barras):
        chave = donos[k], b.posicao
        if chave in novas:
            q = saida[chave].setdefault(_onde(b), lugar())
            q.nomes.add(nomes[donos[k]])
            q.minhas.append(_Barra(b.posicao, "".join(c for c in b.aco if c.isdigit())[:2], round(float(b.bitola), 1),
                                   [tuple(1000.0 * c for c in p) for p in b.pontos], k))
    for chave, lugares in saida.items():
        todas = list(lugares.values())
        for b in _lidas([{**por_guid[g], "nome": chave[1]} for g in novas[chave]["guids"] if g in por_guid]):
            min(todas, key=lambda q: min(math.dist(m.centro, b.centro) for m in q.minhas)).la.append(b)
    return saida


def acrescentar(edificio, barras, donos: list[str], lido: dict, conhecidas: dict, novos: dict, volta) -> None:
    """As armaduras do Tekla que o edifício ainda não tem, como posições novas. `novos`: {id: detalhe já mudado nesta volta}, que as recebe."""
    import copy

    from estructo.tekla.receber_armaduras import _familia, _onde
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
    do_detalhe, sem = defaultdict(list), defaultdict(set)
    for p in identificar(lido, conhecidas)["pecas"]:
        if p.get("guid") not in por_peca or not (p.get("id") or p.get("vinculo")):
            continue
        elementos = {chave_da_peca(i)[0] for i in ([p["id"]] if p.get("id") else p["vinculo"])}
        achados = [d for e in sorted(elementos) for d in dos_elementos.get(e, ())]
        if not achados:
            sem["o elemento ainda não tem detalhe aqui; gere o detalhamento e atualize de novo"].add(p["nome"])
            continue
        tipo = (docs[achados[0]].aplicacao or {}).get("tipo")
        if tipo in SEM_POSICAO_NOVA:
            sem[SEM_POSICAO_NOVA[tipo]].add(p["nome"])
            continue
        do_detalhe[achados[0]] += [(r, elementos) for r in por_peca[p["guid"]]]
    for ident, rebars in do_detalhe.items():
        doc = copy.deepcopy(novos.get(ident) or docs[ident])
        familia = [doc, *_familia(edificio, docs[ident])]    # no pilar em várias pranchas a numeração é uma só
        for texto, nome, motivo in _no_detalhe(doc, docs[ident], barras, lugares[ident], rebars, familia):
            onde = f"{docs[ident].nome.split(' Lance')[0]} {nome}".strip()
            volta.linhas.append(("Só no Tekla", f"Armadura {texto} de {onde}: {motivo}") if motivo else ("Nova", f"Armadura de {onde}: {texto}"))
        novos[ident] = doc
    volta.linhas += [("Só no Tekla", f"{', '.join(sorted(nomes))}: armaduras feitas no Tekla; {motivo}") for motivo, nomes in sem.items()]


def _no_detalhe(doc, original, barras, lugares: dict, rebars: list, familia: list) -> list[tuple[str, str, str]]:
    """Acrescenta a `doc` e devolve [(o que é, posição, por que não veio)]. `original`: o detalhe de que saíram as `barras`."""
    from estructo.tekla.receber_armaduras import _lidas, _locais, _no_sistema, _pares, _para_o_detalhe
    linhas, grupos, guids = [], defaultdict(lambda: defaultdict(list)), defaultdict(list)
    locais = _locais(original)
    levar, centros = {}, {o: [_centro(barras[k]) for k in ks] for o, ks in lugares.items()}
    for r, elementos in rebars:
        nome = r["nome"] or "sem nome"
        lidas = _lidas([r])
        try:
            if not lidas:
                raise ComandoRecusado("o Tekla não deu o eixo das barras")
            formas = {_assinatura(b) for b in lidas}
            if len(formas) > FORMAS:
                raise ComandoRecusado("as barras têm comprimento variável; lance-a no detalhe")
            onde = min((o for o in lugares if o[0] in elementos), key=lambda o: min(math.dist(c, lidas[0].centro) for c in centros[o]))
            if onde not in levar:
                levar[onde] = _para_o_detalhe(locais, _espalhadas([barras[k] for k in lugares[onde]]))
            for b in lidas:
                chave = nome, b.aco, round(b.bitola, 1), _assinatura(b)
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


def _acrescentar(doc, la: list, bitola: float, aco: str, guids: list[str], marca: int) -> int:
    from estructo.tekla.receber_armaduras import _passo_unico
    eixo = _estendida(la[0].pontos)
    fx.acrescentar(doc, marca, eixo, bitola, aco, len(la), _passo_unico(la), _e_estribo(la[0].pontos))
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


def _assinatura(b) -> tuple:
    """A forma, sem o lugar nem o sentido: as medidas dos trechos e as distâncias entre as pontas de cada dobra, de 5 em 5 mm."""
    p = b.pontos
    medidas = [round(math.dist(q, r) / 5.0) for q, r in zip(p, p[1:])], [round(math.dist(q, r) / 5.0) for q, r in zip(p, p[2:])]
    return min((tuple(medidas[0]), tuple(medidas[1])), (tuple(medidas[0][::-1]), tuple(medidas[1][::-1])))


def _viradas(p) -> list[float]:
    u = [[(b[k] - a[k]) / math.dist(a, b) for k in range(3)] for a, b in zip(p, p[1:])]
    return [math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b)))))) for a, b in zip(u, u[1:])]


def _e_estribo(p) -> bool:
    return len(p) >= 5 and sum(_viradas(p)) >= 300.0


def _estendida(pontos: list) -> list[tuple[float, float]]:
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
