"""TK.4e (D-3654): só parte das barras de uma posição mudou fora do editor. A parte vira posição nova no detalhe. Sem Qt.

Se a parte é tudo o que um dos ferros desenhados conta (uma faixa de estribos, um lance, uma das pontas da viga), é ele que troca de número, com os
textos dele. Senão, a barra nova entra estendida abaixo do detalhe, dizendo no lugar de quais ela fica, e a posição de antes conta as que sobraram.
Como em `posicao_inteira`, as funções mudam o `doc` recebido, que é uma cópia, e recusam o que o desenho não pode mostrar.
"""
from __future__ import annotations

import copy
import math
import re

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import ferros as fe
from estructo.desenho import pecas_do_ferro as pf
from estructo.desenho import posicao_forma as fx
from estructo.desenho import posicao_inteira as pi

NO_CORTE = "o corte mostra as barras da posição juntas; mude no detalhe"
_BITOLA_SOLTA = re.compile(r"^[øØ]\s*[\d.,]+$")


def _na_faixa(doc, f):
    """A função que diz se um objeto está na linha da faixa de `f`."""
    a, b = (tuple(map(float, p)) for p in f.faixa[:2])
    d, mm = math.dist(a, b) or 1.0, float(doc.escala) / 1000.0
    tn = pf._tn(a, ((b[0] - a[0]) / d, (b[1] - a[1]) / d))

    def dentro(o) -> bool:
        pontos = (o.anotacao or o.primitiva).pontos
        return all(-5 * mm <= t <= d + 5 * mm and abs(n) <= (pf.FAIXA_TEXTO_PERTO_MM + 5.0) * mm for t, n in map(tn, pontos))
    return dentro


def _forma_de_outros(doc, o) -> bool:
    """O croqui desenhado com este ferro é também o das outras faixas da posição."""
    return o.ferro.forma_desenhada and any(not q.ferro.forma_desenhada for q in pi.ferros_da_posicao(doc, o.ferro.marca))


def renumerar(doc, trocas: list[tuple[str, int]]) -> None:
    """Os ferros `trocas` [(id, número novo)] deixam a posição deles, com as peças soltas que lhes pertencem. A chamada que também é de uma posição
    que não muda aqui é recusada."""
    por_id = {o.id: o for o in doc.objetos}
    objs = {i: por_id[i] for i, _n in trocas}
    numeros = {f"N{objs[i].ferro.marca}": f"N{n}" for i, n in trocas}
    com_croqui = {i for i, o in objs.items() if _forma_de_outros(doc, o)}
    antes = {m: sum(fdz.quantidade_total(o.ferro) for o in pi.ferros_da_posicao(doc, m) if not o.ferro.vinculo) for m in {o.ferro.marca for o in objs.values()}}
    membros = set(cd.membros_do_conjunto(doc, list(objs), False))
    membros |= {k for i in membros if por_id[i].anotacao is not None and por_id[i].anotacao.tipo == "Texto" for k in cd.bloco_do_texto(doc, i)}
    linhas = [_na_faixa(doc, objs[i].ferro) for i in com_croqui]
    for i in membros:
        o = por_id[i]
        if o.ferro is not None or not (minhas := set(cd.chaves_do_conjunto(o))) & set(numeros):
            continue
        if com_croqui and not any(na(o) for na in linhas):
            continue                                        # o croqui fica com as faixas que ele também mostra
        if o.primitiva is not None and o.primitiva.tipo == "Círculo" and doc.tipo == "armadura_viga":
            raise cd.ComandoRecusado(NO_CORTE)
        _renomear(o, numeros, minhas)
    # a chamada comum a duas posições, na linha da faixa
    for i, _n in trocas:
        f = objs[i].ferro
        na = _na_faixa(doc, f) if f.faixa else None
        for o in doc.objetos:
            donas = set(cd.chaves_do_conjunto(o))
            if na is None or o.anotacao is None or f"N{f.marca}" not in donas or len(donas) < 2 or not na(o):
                continue
            if donas - set(numeros):
                raise pi.ChamadaComum(f"N{f.marca}", donas - set(numeros))
            _renomear(o, numeros, donas)
    for i, n in trocas:
        o, m = objs[i], objs[i].ferro.marca
        if i in com_croqui:
            outro = next(q for q in pi.ferros_da_posicao(doc, m) if q.id not in objs and not q.ferro.forma_desenhada) if any(
                q.id not in objs and not q.ferro.forma_desenhada for q in pi.ferros_da_posicao(doc, m)) else None
            if outro is None:
                raise cd.ComandoRecusado("o croqui da posição é de todas as faixas; mude no detalhe")
            outro.ferro.pontos, outro.ferro.arcos, outro.ferro.forma_desenhada = list(o.ferro.pontos), copy.deepcopy(o.ferro.arcos), True
            o.ferro.forma_desenhada = False
        o.ferro.marca = n
        o.conjunto = cd.chave_conjunto(*[f"N{n}" if k == f"N{m}" else k for k in (o.conjunto or "").split(cd.SEPARADOR_CONJUNTO)]) if o.conjunto else o.conjunto
        for q in doc.objetos:
            if q.ferro is not None and (q.ferro.vinculo == i or q.id == o.ferro.vinculo):
                q.ferro.marca = n
    for m, total in antes.items():
        ficou = sum(fdz.quantidade_total(o.ferro) for o in pi.ferros_da_posicao(doc, m) if not o.ferro.vinculo)
        if ficou:
            pi._reescrever(doc, {m}, pi._QUANTOS, total, ficou)     # a do croqui, que conta todas as faixas
    for i, n in trocas:
        if not objs[i].ferro.forma_desenhada:
            _croqui_da_faixa(doc, objs[i], n)


def _renomear(o, numeros: dict[str, str], donas) -> None:
    o.conjunto = cd.chave_conjunto(*[numeros.get(k, k) for k in o.conjunto.split(cd.SEPARADOR_CONJUNTO)])
    if o.anotacao is not None and o.anotacao.texto:
        o.anotacao.texto = pi._POSICOES.sub(lambda m: numeros.get(m.group(0), m.group(0)), o.anotacao.texto)


def _croqui_da_faixa(doc, o, marca: int) -> None:
    """A forma da posição nova, que na faixa não aparece: a mesma barra, desenhada abaixo do detalhe e ligada à faixa (não conta na tabela)."""
    if any(q.ferro.forma_desenhada for q in pi.ferros_da_posicao(doc, marca)):
        return
    f = copy.deepcopy(o.ferro)
    f.quantidade, f.faixa, f.vinculo = fdz.quantidade_total(o.ferro), None, o.id
    f.forma_desenhada, f.cotas_trechos, f.chamada = True, True, None
    fx.por_abaixo(doc, dd.ObjetoDesenho(o.nivel, ferro=f, conjunto=f"N{marca}"))


def croquis_em_dia(doc, marcas: set[int]) -> None:
    """A quantidade na chamada do croqui ligado à faixa."""
    por_id = {o.id: o for o in doc.objetos}
    for o in doc.objetos:
        if o.ferro is not None and o.ferro.marca in marcas and o.ferro.vinculo in por_id and por_id[o.ferro.vinculo].ferro.faixa and o.ferro.faixa is None:
            o.ferro.quantidade = fdz.quantidade_total(por_id[o.ferro.vinculo].ferro)


def tirar(doc, ident: str, ficam: int) -> None:
    """O ferro sem faixa passa a contar `ficam` barras, com a chamada dele."""
    o = next(q for q in doc.objetos if q.id == ident)
    antes = fdz.quantidade_total(o.ferro)
    if o.ferro.grupos != 1:
        raise cd.ComandoRecusado("a posição está em mais de uma camada no desenho; mude no detalhe")
    o.ferro.quantidade = ficam
    por_id, chave = {q.id: q for q in doc.objetos}, f"N{o.ferro.marca}"
    for i in cd.membros_do_conjunto(doc, [ident], False):
        t = por_id[i].anotacao
        if t is None or t.tipo != "Texto" or (t.texto or "").strip() != chave:
            continue
        for k in cd.bloco_do_texto(doc, i):
            q = por_id.get(k)
            if q is not None and q.anotacao is not None and (q.anotacao.texto or "").strip() == str(antes):
                q.anotacao.texto = str(ficam)


def no_corte_da_viga(doc, marca: int, secao: list[tuple[float, float]], mudadas: dict[int, float]) -> None:
    """No corte da viga, as barras `mudadas` {índice: bitola} com o diâmetro novo e a chamada da camada com as duas bitolas. `secao`: (y, z) de cada barra
    da posição, em m."""
    circulos = [o for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo" and f"N{marca}" in cd.chaves_do_conjunto(o)]
    if not circulos:
        return
    ferro = pi.ferros_da_posicao(doc, marca)[0].ferro
    if len(circulos) != len(secao):
        raise cd.ComandoRecusado(NO_CORTE)

    def em_ordem(pontos):
        z0 = min(p[1] for p in pontos)
        passo = max(max(p[1] for p in pontos) - z0, 1e-6)
        return sorted(range(len(pontos)), key=lambda k: (round(20 * (pontos[k][1] - z0) / passo) if passo > 0.005 else 0, pontos[k][0]))
    centros = [tuple(map(float, o.primitiva.pontos[0])) for o in circulos]
    par = dict(zip(em_ordem(secao), em_ordem(centros)))
    camadas: dict = {}
    for k, bitola in mudadas.items():
        o = circulos[par[k]]
        velho = float(o.primitiva.raio)
        o.primitiva.raio = velho * bitola / float(ferro.bitola)
        for h in doc.objetos:                               # o preenchimento do círculo
            if h.anotacao is not None and h.anotacao.tipo == "Hachura" and h.anotacao.pontos and all(
                    abs(math.dist(tuple(map(float, p)), centros[par[k]]) - velho) < 0.2 * velho for p in h.anotacao.pontos):
                c = centros[par[k]]
                h.anotacao.pontos = [tuple(cc + (float(v) - cc) * bitola / float(ferro.bitola) for v, cc in zip(p, c)) for p in h.anotacao.pontos]
        camadas.setdefault(round(centros[par[k]][1], 3), []).append(bitola)
    for y, bitolas in camadas.items():
        _chamada_da_camada(doc, marca, y, [c for c in centros if abs(c[1] - y) < 0.002], bitolas)


def _chamada_da_camada(doc, marca: int, y: float, fila: list, bitolas: list[float]) -> None:
    guia = next((o.primitiva for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Linha" and f"N{marca}" in cd.chaves_do_conjunto(o)
                 and any(math.dist(tuple(map(float, p)), c) < 0.03 for p in o.primitiva.pontos for c in fila)), None)
    if guia is None or len(set(bitolas)) > 1:
        raise cd.ComandoRecusado(NO_CORTE)
    ponta = max((tuple(map(float, p)) for p in guia.pontos), key=lambda p: min(math.dist(p, c) for c in fila))
    textos = sorted((o for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and f"N{marca}" in cd.chaves_do_conjunto(o)
                     and abs(float(o.anotacao.pontos[0][1]) - ponta[1]) < 0.09 and 0.0 <= float(o.anotacao.pontos[0][0]) - ponta[0] < 0.6),
                    key=lambda o: float(o.anotacao.pontos[0][0]))
    linha = min((float(o.anotacao.pontos[0][1]) for o in textos), key=lambda v: abs(v - ponta[1]), default=0.0)    # a outra camada está logo acima
    textos = [o for o in textos if abs(float(o.anotacao.pontos[0][1]) - linha) < 0.01]
    if len(textos) != 2 or textos[0].anotacao.texto.strip() != str(len(fila)) or not _BITOLA_SOLTA.match(textos[1].anotacao.texto.strip()):
        raise cd.ComandoRecusado(NO_CORTE)
    n, nova = len(bitolas), f"ø {fe.texto_bitola(bitolas[0])}"
    if n == len(fila):
        textos[1].anotacao.texto = nova
    else:
        textos[0].anotacao.texto = str(len(fila) - n)
        textos[1].anotacao.texto += f" + {n} {nova}"


def acrescentar_parte(doc, modelo, marca: int, bitola: float, aco: str, quantas: int, passo: float | None, no_lugar: str, eixo=None, estribo=False) -> str:
    """A barra da posição nova, estendida abaixo do detalhe. `eixo`: a forma dela, se não é a do ferro `modelo`. Devolve o id."""
    if not any(abs(b - bitola) < 1e-6 for b in fe.BITOLAS.get(aco, ())):
        raise cd.ComandoRecusado(f"ø {bitola:g} não é bitola do CA-{aco[:2]}")
    if eixo is None:
        f = copy.deepcopy(modelo.ferro)
        f.bitola, f.aco, f.marca, f.quantidade, f.espacamento_chamada = float(bitola), aco, marca, int(quantas), passo
        f.faixa, f.vinculo, f.pino, f.grupos, f.forma_desenhada, f.cotas_trechos = None, "", None, 1, True, True
        f.chamada = f.meio_chamada = f.meio_reta = f.chamada_externa = None
        if abs(f.bitola - modelo.ferro.bitola) > 1e-6 and f.arcos:
            f.arcos = [[i, r * bitola / modelo.ferro.bitola] for i, r in f.arcos]
    else:
        f = fdz.Ferro(pontos=[tuple(p) for p in eixo], bitola=float(bitola), aco=aco, uso="estribo" if estribo else "longitudinal", marca=marca,
                      tipo="estribo" if estribo else "generico", quantidade=int(quantas), espacamento_chamada=passo, cotas_trechos=True)
    f.texto_adicional = no_lugar
    erros = fdz.validar_ferro(f)
    if erros:
        raise cd.ComandoRecusado("; ".join(erros))
    novo = dd.ObjetoDesenho(modelo.nivel, ferro=f, conjunto=f"N{marca}")
    fx.por_abaixo(doc, novo)
    return novo.id
