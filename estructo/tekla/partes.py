"""TK.4e (D-3654): só parte das barras de uma posição mudou no Tekla. A parte vira posição nova do detalhe, e a de antes fica com as outras. Sem Qt.

A barra lida é igual a uma das daqui, ou mudou de bitola, de aço ou de forma. As que mudaram do mesmo jeito são uma posição nova. Se são todas as de uma
faixa, de um lance ou de uma ponta da viga, é aquele ferro do desenho que muda de número; senão, a barra nova entra abaixo do detalhe.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace

from estructo.colisao.armadura_tekla import assinatura, feitas_no_tekla, partes as partes_do_detalhe, so_estendida
from estructo.desenho import comandos_documento as cd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import parte_da_posicao as pp
from estructo.desenho import posicao_forma as fx
from estructo.desenho import posicao_inteira as pi
from estructo.tekla import armaduras_novas
from estructo.tekla import receber_armaduras as ra

DE_OUTRO_JEITO = "as barras mudaram de jeitos diferentes; mude no detalhe"


@dataclass
class _Repartida:
    """As barras de uma posição num lugar, no sistema do detalhe: de que ferro do desenho é cada uma e como cada lida ficou."""
    minhas: list
    la: list
    saida: list                                             # como `_no_detalhe`: o que o 3D guarda de cada lida
    ferro_minha: list[int]
    ferro_la: list[int]
    tipo: list[tuple]                                       # (bitola, aço, forma) de cada lida; forma -1: a de antes


@dataclass
class Parte:
    """O que virou posição nova."""
    marca: int
    nova: int
    barras: int
    texto: str
    lugares: list = field(default_factory=list)


def separar(familia: list, barras, lugares: dict[int, list], notas: list[str]) -> list[Parte]:
    """Muda as cópias `familia` e devolve as partes. Sem partes: as barras que sobraram têm só outra distribuição. `lugares` tem mais de uma posição
    só quando elas dividem a chamada."""
    doc = familia[0]
    locais, prontas = ra._locais(doc), {}
    for marca, vistos in lugares.items():
        prontas[marca] = _repartir(familia, marca, vistos, barras, locais)
    ultima = max([fx.ultima_marca(familia), *map(int, doc.armadura_tekla or ())])
    trocas, partes, resto = [], [], {}
    for marca, (ferros, vistas) in prontas.items():
        v = vistas[0]
        de_antes = (v.minhas[0].bitola, v.minhas[0].aco, -1)
        fica = de_antes if de_antes in v.tipo else Counter(v.tipo).most_common(1)[0][0]
        no_ferro = [Counter(t for t, k in zip(v.tipo, v.ferro_la) if k == f) for f in range(len(ferros))]
        if any(not c for c in no_ferro):
            raise cd.ComandoRecusado("numa das faixas não ficou nenhuma barra; mude no detalhe")
        if fica != de_antes and any(len(c) > 1 for c in no_ferro):
            raise cd.ComandoRecusado(DE_OUTRO_JEITO)
        resto[marca] = fica, de_antes
        for tipo in sorted(set(v.tipo) - {fica}, key=str):
            ultima += 1
            inteiros = [f for f, c in enumerate(no_ferro) if set(c) == {tipo}]
            trocas += [(ferros[f].id, ultima) for f in inteiros]
            partes.append((marca, tipo, ultima, inteiros, [f for f, c in enumerate(no_ferro) if tipo in c and len(c) > 1]))
    _sem_vistas_do_pilar(doc, partes, prontas)
    for d in familia:
        daqui = {o.id for o in d.objetos}
        if any(i in daqui for i, _n in trocas):
            pp.renumerar(d, [(i, n) for i, n in trocas if i in daqui])
    # os ferros de que só parte das barras saiu
    _diminuir(familia, prontas, partes, resto, set(lugares))
    saida, inteiras = [], defaultdict(dict)
    for marca, tipo, nova, inteiros, mistos in partes:
        ferros, vistas = prontas[marca]
        sub = [_lugar(q, r, tipo, inteiros) for q, r in zip(lugares[marca], vistas)]
        if inteiros:
            inteiras[tipo[:2] + (tipo[2] >= 0,)][nova] = sub
        estendida = _por_abaixo(familia, ferros, vistas[0], marca, tipo, nova, mistos) if mistos else None
        v = vistas[0]
        n = v.tipo.count(tipo)
        saida.append((Parte(marca, nova, n, _o_que_mudou(v, tipo)), tipo, estendida if not inteiros else None))
    for sub in inteiras.values():
        juntas = _que_dividem_a_chamada(familia, set(sub))
        for grupo in juntas:
            _so_ela(familia, barras, {n: sub[n] for n in grupo}, notas, locais)
    for marca, (fica, de_antes) in resto.items():
        if fica != de_antes:                                # nenhuma ficou como era: a posição leva a mudança da maior parte
            ferros, vistas = prontas[marca]
            dela = [f for f in range(len(ferros)) if any(t == fica and k == f for t, k in zip(vistas[0].tipo, vistas[0].ferro_la))]
            _so_ela(familia, barras, {marca: [_lugar(q, r, fica, dela) for q, r in zip(lugares[marca], vistas)]}, notas, locais)
    _guardar(doc, prontas, saida, resto, trocas)
    for d in familia:
        pp.croquis_em_dia(d, {p.nova for p, *_ in saida})
    outras = [Parte(m, m, prontas[m][1][0].tipo.count(f), _o_que_mudou(prontas[m][1][0], f)) for m, (f, de_antes) in resto.items() if f != de_antes]
    return [*(p for p, *_ in saida), *outras]


# --- que barra mudou --------------------------------------------------------------------------------------------------
def _repartir(familia, marca: int, vistos: list, barras, locais: dict) -> tuple[list, list[_Repartida]]:
    if any(q.faltam for q in vistos):
        raise cd.ComandoRecusado("o detalhe vale para mais de um elemento, e nem todos têm as armaduras no Tekla")
    if so_estendida(familia[0], marca) or marca in _guids(familia[0]):
        raise cd.ComandoRecusado("as barras não mudaram todas igual no Tekla")
    aqui = [ra._no_detalhe(locais, barras, q) for q in vistos]
    if any(not ra._mesma_armadura(aqui[0][1], q[1]) for q in aqui[1:]):
        raise ra._diferentes(vistos)
    if len({(b.bitola, b.aco) for b in aqui[0][0]}) > 1:
        raise cd.ComandoRecusado("a posição tem mais de uma bitola no detalhe")
    ferros = ra._ferros(familia, marca)
    if sum(fdz.quantidade_total(o.ferro) for o in ferros) != len(aqui[0][0]):
        raise cd.ComandoRecusado("o desenho tem outra quantidade de barras nesta posição; refaça o detalhe")
    if len(ferros) > 1 and all(o.ferro.faixa for o in ferros):
        ferros = fx.faixas_em_fila(ferros)
        onde = ra._onde_na_fila
    else:
        eixo = 2 if (familia[0].aplicacao or {}).get("tipo") == "pilar" else 0
        ferros = sorted(ferros, key=lambda o: sum(p[min(eixo, 1)] for p in o.ferro.pontos) / len(o.ferro.pontos))

        def onde(lista, _ref):
            return [b.centro[eixo] for b in lista]
    return ferros, [_classificar(ferros, minhas, la, saida, onde) for minhas, la, saida in aqui]


def _guids(doc) -> set[int]:
    return {int(m) for m, v in (doc.armadura_tekla or {}).items() if v.get("guids")}


def _classificar(ferros: list, minhas: list, la: list, saida: list, onde) -> _Repartida:
    t, u = onde(minhas, minhas), onde(la, minhas)
    ordem, k, ferro_minha, trechos = sorted(range(len(minhas)), key=lambda i: t[i]), 0, [0] * len(minhas), []
    for f, o in enumerate(ferros):
        n = fdz.quantidade_total(o.ferro)
        for i in ordem[k:k + n]:
            ferro_minha[i] = f
        trechos.append((t[ordem[k]], t[ordem[k + n - 1]]))
        k += n
    if len(ferros) > 1 and not ferros[0].ferro.faixa and any(b[0] - a[1] <= ra.TOL for a, b in zip(trechos, trechos[1:])):
        raise cd.ComandoRecusado("não dá para dizer de que lugar do desenho é cada barra; mude no detalhe")
    tipo, novas = [], []
    tol = ra.TOL + max(b.bitola for b in (*minhas, *la)) / 2
    formas = ra._formas_de(minhas)
    for b in la:
        if ra._tem_a_forma(b, formas, tol):
            forma = -1
        else:
            forma = next((k for k, q in enumerate(novas) if armaduras_novas.mesma_forma(q, b)), len(novas))
            if forma == len(novas):
                novas.append(b)
        tipo.append((b.bitola, b.aco, forma))
    # a barra repetida, onde uma faixa acaba no estribo em que a outra começa, é da faixa em que as outras são como ela
    cabe = [[f for f, (a, b) in enumerate(trechos) if a - ra.TOL <= v <= b + ra.TOL] or
            [min(range(len(trechos)), key=lambda f: max(trechos[f][0] - v, v - trechos[f][1]))] for v in u]
    certas = defaultdict(Counter)
    for q, fs in zip(tipo, cabe):
        if len(fs) == 1:
            certas[fs[0]][q] += 1
    ferro_la, ja = [], defaultdict(set)
    for q, fs, v in zip(tipo, cabe, u):
        livres = [f for f in fs if (round(v), q) not in ja[f]] or fs
        f = max(livres, key=lambda f: certas[f][q] / max(sum(certas[f].values()), 1))
        ja[f].add((round(v), q))
        ferro_la.append(f)
    return _Repartida(minhas, la, saida, ferro_minha, ferro_la, tipo)


def _lugar(q, r: _Repartida, tipo: tuple, ferros: list[int]):
    """O lugar `q` só com as barras de `tipo` dos `ferros`."""
    return replace(q, minhas=[b for b, f in zip(q.minhas, r.ferro_minha) if f in ferros],
                   la=[b for b, t, f in zip(q.la, r.tipo, r.ferro_la) if t == tipo and f in ferros])


def _o_que_mudou(v: _Repartida, tipo: tuple) -> str:
    era, la = v.minhas[0], [b for b, t in zip(v.la, v.tipo) if t == tipo]
    texto = [f"ø{era.bitola:g} → ø{tipo[0]:g}".replace(".", ",")] if tipo[0] != era.bitola else []
    if tipo[1] != era.aco:
        texto.append(f"CA-{era.aco} → CA-{tipo[1]}")
    if tipo[2] >= 0:
        perto = min(v.minhas, key=lambda m: math.dist(m.centro, la[0].centro))
        a, b = (round(c / 10) for c in (perto.comprimento, la[0].comprimento))
        texto.append(f"comprimento no eixo {a} → {b} cm" if a != b else "outra forma")
    return ", ".join(texto)


# --- no desenho -------------------------------------------------------------------------------------------------------
def _sem_vistas_do_pilar(doc, partes: list, prontas: dict) -> None:
    if (doc.aplicacao or {}).get("tipo") == "pilar" and any(mistos and not fdz.e_estribo(prontas[m][0][0].ferro) for m, _t, _n, _i, mistos in partes):
        raise cd.ComandoRecusado("a seção do pilar mostra as barras do lance com um número só; mude no detalhe")


def _diminuir(familia: list, prontas: dict, partes: list, resto: dict, juntas: set[int]) -> None:
    """A quantidade dos ferros que ficaram com parte das barras deles, ou com outra distribuição."""
    comuns, levadas, textos = {}, {}, [fx.textos_de(d) for d in familia]
    for marca, (ferros, vistas) in prontas.items():
        v, (fica, de_antes) = vistas[0], resto[marca]
        if fica != de_antes:
            continue
        saem = {f for m, _t, _n, inteiros, _mi in partes if m == marca for f in inteiros}
        onde = ra._onde_na_fila(v.minhas, v.minhas), ra._onde_na_fila(v.la, v.minhas)
        for d in familia:
            daqui, novas, andam = {o.id for o in d.objetos}, {}, {}
            for f, o in enumerate(ferros):
                if f in saem or o.id not in daqui:
                    continue
                antes = sorted(t for t, k in zip(onde[0], v.ferro_minha) if k == f)
                agora = sorted(t for t, k, q in zip(onde[1], v.ferro_la, v.tipo) if k == f and q == fica)
                if len(antes) == len(agora) and all(abs(a - b) <= ra.TOL for a, b in zip(antes, agora)):
                    continue
                if o.ferro.faixa is None:
                    pp.tirar(d, o.id, len(agora))
                    continue
                if o.ferro.grupos != 1 or o.ferro.por_nervura:
                    raise cd.ComandoRecusado("a posição não tem uma faixa simples no desenho")
                mudaram = sum(k == f and q != fica for k, q in zip(v.ferro_la, v.tipo))
                novas[o.id], pontas = _faixa(antes, agora, mudaram, float(fdz.faixa_de(o.ferro).espacamento))
                if any(pontas):
                    andam[o.id] = pontas
            if novas:
                for i, texto in fx.trocar_faixas(d, marca, novas, juntas, andam, levadas).items():
                    comuns.setdefault(i, []).append(texto)
        _no_corte(familia[0], marca, v, partes, fica)
    if levadas:
        raise ra._levadas_juntas(familia, juntas, levadas)
    if len(juntas) > 1:
        for d in familia:
            for o in d.objetos:
                if o.id in comuns:
                    o.anotacao.texto = ra._chamada_comum(comuns[o.id][0], comuns[o.id][-1])
    for d, antes in zip(familia, textos):
        fx.abrir_linhas(d, antes)


def _faixa(antes: list[float], agora: list[float], mudaram: int, nominal: float) -> tuple[tuple[int, float], tuple[float, float]]:
    """((quantidade, espaçamento em m), quanto as pontas andam, em m) da faixa que ficou com as barras `agora`. As que não estão num espaçamento só
    continuam na faixa de antes, se as que faltam são as `mudaram`, que estão na posição nova."""
    if len(agora) < 2:
        raise cd.ComandoRecusado("numa das faixas ficou uma barra só; mude no detalhe")
    if not ra._regular(agora):
        if len(antes) - len(agora) > mudaram:
            raise cd.ComandoRecusado("as barras não estão numa fila de espaçamento igual")
        if any(min(abs(a - b) for a in antes) > ra.TOL for b in agora):
            raise cd.ComandoRecusado("as barras que não mudaram de bitola nem de forma também mudaram de lugar; mude no detalhe")
        return (len(agora), nominal), (0.0, 0.0)
    s0, s1 = (antes[-1] - antes[0]) / max(len(antes) - 1, 1), (agora[-1] - agora[0]) / (len(agora) - 1)
    pontas = tuple(round(v / 1000.0, 4) if abs(v) > ra.LIMITE else 0.0 for v in (agora[0] - antes[0], agora[-1] - antes[-1]))
    return (len(agora), nominal if abs(s1 - s0) <= ra.TOL else round(s1 / 1000.0, 3)), pontas


def _no_corte(doc, marca: int, v: _Repartida, partes: list, fica: tuple) -> None:
    if doc.tipo != "armadura_viga" or fdz.e_estribo(pi.ferros_da_posicao(doc, marca)[0].ferro) or not any(m == marca and mistos for m, _t, _n, _i, mistos in partes):
        return
    mudadas = {}
    livres = set(range(len(v.minhas)))
    for b, t in sorted(zip(v.la, v.tipo), key=lambda q: q[1] != fica):      # primeiro as que ficaram, que estão no lugar
        k = min(livres, key=lambda i: math.dist(v.minhas[i].centro, b.centro), default=None)
        if k is None:
            raise cd.ComandoRecusado(pp.NO_CORTE)
        livres.discard(k)
        if t[0] != fica[0]:
            mudadas[k] = t[0]
    pp.no_corte_da_viga(doc, marca, [(b.centro[1] / 1000.0, b.centro[2] / 1000.0) for b in v.minhas], mudadas)


def _por_abaixo(familia: list, ferros: list, v: _Repartida, marca: int, tipo: tuple, nova: int, mistos: list[int]) -> str:
    dela = [b for b, t, f in zip(v.la, v.tipo, v.ferro_la) if t == tipo and f in mistos]
    modelo = next((ferros[f] for f in mistos if ferros[f].ferro.forma_desenhada), ferros[mistos[0]])
    # as que saíram da posição; com mais de uma parte no mesmo ferro, as desta
    outras = any(t != tipo and f in mistos and t != (v.minhas[0].bitola, v.minhas[0].aco, -1) for t, f in zip(v.tipo, v.ferro_la))
    sairam = sum(f in mistos for f in v.ferro_minha) - sum(f in mistos and t != tipo for t, f in zip(v.tipo, v.ferro_la))
    quantas = len(dela) if outras or sairam < 1 else sairam
    eixo = armaduras_novas.estendida(dela[0].pontos) if tipo[2] >= 0 else None
    return pp.acrescentar_parte(familia[0], modelo, nova, tipo[0], f"{tipo[1]}A", len(dela), ra._passo_unico(dela) if modelo.ferro.faixa else None, f"(NO LUGAR DE {quantas} N{marca})", eixo,
                                armaduras_novas.e_estribo(dela[0].pontos))


def _que_dividem_a_chamada(familia: list, marcas: set[int]) -> list[set[int]]:
    grupos = [{m} for m in marcas]
    for o in (o for d in familia for o in d.objetos if o.anotacao is not None):
        juntas = {int(k[1:]) for k in cd.chaves_do_conjunto(o) if k[1:].isdigit()} & marcas
        if len(juntas) > 1:
            unidos = set().union(*(g for g in grupos if g & juntas))
            grupos = [*(g for g in grupos if not g & juntas), unidos]
    return grupos


def _so_ela(familia: list, barras, lugares: dict[int, list], notas: list[str], locais: dict) -> None:
    """A mudança da posição que agora é uma só, como em qualquer outra."""
    mudancas = {ra._mudanca(v)[:2] for v in lugares.values()}
    if len(mudancas) > 1:
        raise cd.ComandoRecusado("a chamada no desenho é comum a mais de uma posição, e elas não mudaram igual")
    ra._no_documento(familia, barras, lugares, (*mudancas.pop(), None), notas, locais)


def _guardar(doc, prontas: dict, partes: list, resto: dict, trocas: list) -> None:
    """O que o 3D precisa saber: o lugar de cada barra das posições novas e das que ficaram."""
    guardadas, atuais = dict(doc.armadura_tekla or {}), {**partes_do_detalhe(doc), **feitas_no_tekla(doc)}
    for marca, (ferros, vistas) in prontas.items():
        v = vistas[0]
        dela = [(p.nova, tipo, estendida) for p, tipo, estendida in partes if p.marca == marca]
        for m, tipo, estendida in [(marca, resto[marca][0], None), *dela]:
            eixos = [e for e, t in zip(v.saida, v.tipo) if t == tipo]
            chave = next((k for k, q in guardadas.items() if m == marca and q is atuais.get(m)), str(m))
            antes = guardadas.get(chave, {})
            registro = {"assinatura": assinatura(doc, m), "bitola": tipo[0], "aco": f"{tipo[1]}A", "barras": eixos}
            if ids := [i for i, n in trocas if n == m] if m != marca else [o.id for o in ferros if o.id not in dict(trocas)]:
                registro["ids"] = ids
            if m != marca:
                registro["de"] = atuais.get(marca, {}).get("de") or marca
                if estendida:
                    registro |= {"ferro": estendida, "barras": [[f"tk-{estendida}-{k}", p] for k, (_m, p) in enumerate(eixos)]}
            elif antes.get("de"):
                registro["de"] = antes["de"]
            guardadas[chave] = registro
    doc.armadura_tekla = guardadas
