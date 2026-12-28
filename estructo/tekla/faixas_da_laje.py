"""TK.4f (D-3657): as barras do cálculo mudadas no Tekla voltam à planta de armação da laje. Sem Qt.

Na planta cada faixa é um ferro, e uma posição tem faixas em várias lajes. Cada barra lida é da faixa mais perto dela na laje, e só a faixa em que algo
mudou é refeita (`aplicacoes.faixas_da_laje`). As barras com outra bitola, outro aço ou outra forma são uma posição nova, se alguma ficou como era.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from estructo.aplicacoes import faixas_da_laje as fxl
from estructo.aplicacoes import ferro_na_laje as fl
from estructo.aplicacoes.laje_desenho import MARCA_FALTA
from estructo.colisao.colocacao import do_documento
from estructo.colisao.armadura_tekla import assinatura, feitas_no_tekla, partes, vindas_do_tekla
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import posicao_forma as fx
from estructo.desenho.comandos_documento import ComandoRecusado
from estructo.tekla import armaduras_novas
from estructo.tekla import receber_armaduras as ra

SEM_NUMERO = 100_000


@dataclass
class _Faixa:
    objeto: object                                          # na planta
    laje: str
    minhas: list                                            # `ra._Barra`, no sistema da planta (mm)
    la: list
    tipos: list                                             # (bitola, aço, forma) de cada lida; forma -1: a de antes


def mudar(doc, original, barras, marca: int, lugares: list) -> list[tuple[str, str]]:
    """Muda a planta `doc`, cópia de `original` (de que saíram as `barras`), e devolve as linhas da lista [(o que é, texto)]."""
    faixas = _faixas_que_mudaram(doc, original, barras, marca, lugares)
    if not faixas:
        raise ComandoRecusado("as barras passaram de uma laje para outra; mude no detalhe")
    formas: list = []
    for q in faixas:
        q.tipos = _tipos(q, formas)
    era = (faixas[0].minhas[0].bitola, faixas[0].minhas[0].aco, -1)
    mudadas = {q.objeto.id for q in faixas}
    da_posicao = [o for o in doc.objetos if o.ferro is not None and o.ferro.marca == marca]
    contagem = Counter(t for q in faixas for t in q.tipos)
    # a posição continua com as barras que são como antes; se nenhuma ficou, com a maior parte
    fica = era if era in contagem or any(o.id not in mudadas for o in da_posicao) else contagem.most_common(1)[0][0]
    atuais = {**partes(doc), **vindas_do_tekla(doc), **feitas_no_tekla(doc)}
    ultima, marcas = fx.ultima_marca([doc]), {fica: marca}
    for t in sorted(set(contagem) - {fica}, key=str):
        ultima += 1
        marcas[t] = ultima
    if fica != era or len(marcas) > 1:
        _sem_detalhe_a_parte(doc, marca)
    antigo, linhas, novas = atuais.get(marca, {}), [], []
    coloc = do_documento(doc)                               # com as posições que já mudaram nesta volta
    guardadas = [[g[0], [list(p) for p in b.pontos]] for b in coloc.barras if b.marca == marca and (g := coloc.grupos.get(b.id)) and g[0] not in mudadas]
    bitolas, lajes = ({i: x for i, x in (antigo.get(k) or {}).items() if i not in mudadas} for k in ("era", "lajes"))
    for q in faixas:
        o = q.objeto
        eixos, antes = _em_m(q.la), _em_m(q.minhas)
        if len(set(q.tipos)) == 1 and q.tipos[0][2] < 0 and ra._pares(q.minhas, q.la):
            fxl.trocar_bitola(o.ferro, *_do_aco(q.tipos[0])[:2])
            o.ferro.marca = marcas[q.tipos[0]]
            feitos, notas = [(o, range(len(eixos)))], []
        else:
            if motivo := fxl.so_troca_de_bitola(o.ferro):
                raise ComandoRecusado(motivo)
            trechos = _trechos(q, eixos)
            feitos, notas = fxl.refazer(doc, o, trechos, antes, eixos, {_do_aco(t): m for t, m in marcas.items()})
            _na_planta(doc, o.id, [r for r, _b in feitos])
        for r, quais in feitos:
            _distribuicao(doc, r, [eixos[i] for i in quais])
            novas += [(r.ferro.marca, r.id, eixos[i]) for i in quais]
            bitolas[r.id] = (antigo.get("era") or {}).get(o.id, era[0])
            lajes[r.id] = q.laje
        linhas += [("Confira", f"na {q.laje}, {n}") for n in notas]
    _guardar(doc, marca, marcas, antigo, guardadas, novas, bitolas, lajes)
    _firmar(doc, coloc, set(marcas.values()))
    return [*_o_que_mudou(faixas, era, fica, marcas), *dict.fromkeys(linhas), *_conferir(doc, marca, faixas)]


def _em_m(barras: list) -> list:
    return [[[c / 1000.0 for c in p] for p in b.pontos] for b in barras]


def _do_aco(tipo: tuple) -> tuple:
    return tipo[0], f"{tipo[1]}A", tipo[2]


# --- que barra mudou --------------------------------------------------------------------------------------------------
def _faixas_que_mudaram(doc, original, barras, marca: int, lugares: list) -> list[_Faixa]:
    coloc = do_documento(original)
    locais, da_laje = {b.id: b for b in coloc.barras}, defaultdict(list)
    for q in lugares:
        da_laje[barras[q.minhas[0].indice].elemento_id].append(q)
    por_id, saida = {o.id: o for o in doc.objetos}, []
    for vistos in da_laje.values():
        if all(ra._mesma_armadura(q.minhas, q.la) for q in vistos) and not any(q.faltam for q in vistos):
            continue
        if any(q.faltam for q in vistos):
            if all(q.faltam and ra._mesma_armadura(q.minhas, q.la) for q in vistos):
                continue                                    # esta laje não tem armaduras no Tekla
            raise ComandoRecusado("a planta vale para mais de um pavimento, e nem todos têm as armaduras no Tekla")
        if any(not q.la for q in vistos):
            raise ComandoRecusado("apague as barras da laje no detalhe se for o caso")
        aqui = [ra._no_detalhe(locais, barras, q) for q in vistos]
        if any(not ra._mesma_armadura(aqui[0][1], q[1]) for q in aqui[1:]):
            raise ra._diferentes(vistos)
        minhas, la, _s = aqui[0]
        modelos = [locais[ra._modelo(barras[m.indice], locais)] for m in minhas]
        laje, faixas = modelos[0].elemento, {}
        for m, b in zip(minhas, modelos):
            faixas.setdefault(coloc.grupos[b.id][0], _Faixa(None, laje, [], [], [])).minhas.append(m)
        h = next((1000.0 * float(v["h"]) for v in original.aplicacao["lajes_3d"] if v["nome"] == laje), None)
        _repartir(faixas, la)
        for ident, q in faixas.items():
            if ra._mesma_armadura(q.minhas, q.la):
                continue
            q.objeto = por_id[ident]
            if not q.la:
                raise ComandoRecusado(f"uma das faixas da {laje} ficou sem barras; apague-a no detalhe se for o caso")
            if fdz.quantidade_total(q.objeto.ferro) != len(q.minhas):
                raise ComandoRecusado("o desenho tem outra quantidade de barras nesta posição; refaça o detalhe")
            em_cima = {fl.altura(b.pontos) > -h / 2 for b in (*q.minhas, *q.la)} if h else ()
            if len(em_cima) > 1:
                raise ComandoRecusado("a barra passou para a outra face da laje; mude no detalhe")
            saida.append(q)
    return saida


def _repartir(faixas: dict[str, _Faixa], la: list) -> None:
    """Cada barra lida vai para a faixa da barra mais perto dela, de preferência na mesma direção."""
    from scipy.spatial import cKDTree
    todas = [(cKDTree([m.centro for m in q.minhas]), _rumo(q.minhas[0]), q) for q in faixas.values()]
    for b in la:
        u = _rumo(b)
        min(todas, key=lambda t: t[0].query(b.centro)[0] + 1e4 * (abs(u[0] * t[1][1] - u[1] * t[1][0]) > 0.1))[2].la.append(b)


def _rumo(b) -> tuple[float, float]:
    k = max(range(len(b.pontos) - 1), key=lambda j: math.dist(b.pontos[j], b.pontos[j + 1]))
    return fl.direcao(*(tuple(c / 1000.0 for c in p) for p in b.pontos[k:k + 2]))


def _tipos(q: _Faixa, formas: list) -> list[tuple]:
    """`formas`: as novas já vistas noutras faixas da posição, que recebe as desta."""
    if len({(b.bitola, b.aco) for b in q.minhas}) > 1:
        raise ComandoRecusado("a posição tem mais de uma bitola no detalhe")
    tol, de_antes, saida = ra.TOL + max(b.bitola for b in (*q.minhas, *q.la)) / 2, ra._formas_de(q.minhas), []
    for b in q.la:
        if ra._tem_a_forma(b, de_antes, tol):
            forma = -1
        else:
            forma = next((k for k, m in enumerate(formas) if armaduras_novas.mesma_forma(m, b)), len(formas))
            if forma == len(formas):
                formas.append(b)
        saida.append((b.bitola, b.aco, forma))
    return saida


def _trechos(q: _Faixa, eixos: list) -> list[fxl.Trecho]:
    grupos: dict = defaultdict(list)                        # (tipo, a barra que dá a linha das pontas) → índices
    for i, (t, p) in enumerate(zip(q.tipos, eixos)):
        chave = next((c for c in grupos if c[0] == t and fl.alinhadas(eixos[c[1]], p)), (t, i))
        grupos[chave].append(i)
    saida = []
    for (t, i0), quais in grupos.items():
        _k, u, _t = fl.deitada(eixos[i0])
        onde = {i: sum(fl.ao_lado(p, u) for p in eixos[i]) / len(eixos[i]) for i in quais}
        fila = sorted(quais, key=onde.get)
        saida += [fxl.Trecho(_do_aco(t), [fila[k] for k in c]) for c in fxl.corridas([onde[i] for i in fila])]
    if len(saida) > fxl.MAIS_FAIXAS:
        raise ComandoRecusado("as barras da faixa não ficaram igualmente espaçadas; mude no detalhe")
    return saida


def _sem_detalhe_a_parte(doc, marca: int) -> None:
    """O detalhe ampliado abaixo da planta (o do shaft, o da borda livre) diz a posição em textos soltos, que não acompanhariam."""
    nome = re.compile(rf"\bN{marca}\b")
    if any(o.anotacao is not None and nome.search(o.anotacao.texto or "") and not o.anotacao.texto.startswith(MARCA_FALTA) for o in doc.objetos):
        raise ComandoRecusado("a posição também está num detalhe ampliado da planta; mude no detalhe")


# --- na planta e no 3D ------------------------------------------------------------------------------------------------
def _na_planta(doc, ident: str, novos: list) -> None:
    k = next(i for i, o in enumerate(doc.objetos) if o.id == ident)
    doc.objetos[k:k + 1] = novos
    papeis = doc.aplicacao.get("papeis") or {}
    if ident in papeis:                                     # a conferência das lajes lê o papel de cada ferro
        doc.aplicacao["papeis"] = {**papeis, **{o.id: list(papeis[ident]) for o in novos}}


def _distribuicao(doc, o, eixos: list) -> None:
    """A primeira e a última barra da faixa, de onde o 3D sai se ela for editada depois."""
    dist = doc.aplicacao.get("distribuicao_3d") or {}
    if o.ferro.por_nervura or o.id in (doc.aplicacao.get("barras_3d") or {}):
        return
    u = fxl.direcao_do_ferro(o.ferro)
    meios = sorted(([sum(p[k] for p in e) / len(e) for k in (0, 1)] for e in eixos), key=lambda p: fl.ao_lado(p, u))
    doc.aplicacao["distribuicao_3d"] = {**dist, o.id: [meios[0], meios[-1]]}


def _guardar(doc, marca: int, marcas: dict, antigo: dict, guardadas: list, novas: list, bitolas: dict, lajes: dict) -> None:
    registros, vigentes = {}, {}
    for m, v in {**partes(doc), **vindas_do_tekla(doc), **feitas_no_tekla(doc)}.items():
        vigentes[str(m)] = v
    fora = [v for k, v in (doc.armadura_tekla or {}).items() if v is not antigo and all(v is not q for q in vigentes.values())]
    for t, m in marcas.items():
        ids = [o.id for o in doc.objetos if o.ferro is not None and o.ferro.marca == m and not o.ferro.so_relacao]
        dela = [*(guardadas if m == marca else ()), *([i, p] for n, i, p in novas if n == m)]
        registros[str(m)] = {"assinatura": assinatura(doc, m), "bitola": t[0], "aco": f"{t[1]}A", "ids": ids, "barras": dela,
                             **{k: {i: x for i, x in q.items() if i in ids} for k, q in (("era", bitolas), ("lajes", lajes))}}
        if m != marca:
            registros[str(m)]["de"] = antigo.get("de") or marca
        elif antigo.get("de"):
            registros[str(m)]["de"] = antigo["de"]
    saida, refeitos = {**vigentes, **registros}, {i for v in registros.values() for i in v["ids"]}
    fora = [v for v in fora if not refeitos & set(v.get("ids") or ())]
    for k, v in enumerate(fora):                            # as editadas aqui depois de vir, achadas pelos ids, num número que nenhum ferro tem
        saida[str(SEM_NUMERO + k)] = v
    doc.armadura_tekla = saida


def _firmar(doc, antes, marcas: set[int]) -> None:
    """As barras das outras posições que o 3D poria noutro lugar por causa desta mudança (as das duas lajes se desviam na viga comum) ficam onde estavam:
    no Tekla ninguém as mexeu. `antes`: a colocação de antes."""
    def dos_ferros(coloc) -> dict:
        saida = defaultdict(list)
        for b in coloc.barras:
            if b.marca is not None and b.marca not in marcas and coloc.grupos.get(b.id):
                saida[b.marca, coloc.grupos[b.id][0]].append(b)
        return saida
    eram, sao = dos_ferros(antes), dos_ferros(do_documento(doc))
    feitas = feitas_no_tekla(doc)
    mexidas = {m for (m, i), lista in eram.items() if m not in feitas and (m, i) in sao and any(
        len(a.pontos) != len(b.pontos) or any(math.dist(p, q) > 1e-5 for p, q in zip(a.pontos, b.pontos)) for a, b in zip(lista, sao[m, i]))}
    guardados = dict(doc.armadura_tekla or {})
    atuais = vindas_do_tekla(doc)
    for m in mexidas:
        v = atuais.get(m)
        chave = next((k for k, q in guardados.items() if q is v), str(m)) if v else str(m)
        if v is None and chave in guardados:                # o número é o de um registro de outra
            chave = str(1 + max(SEM_NUMERO, *map(int, guardados)))
        ferros = {i: lista for (k, i), lista in eram.items() if k == m}
        um = next(iter(ferros.values()))[0]
        guardados[chave] = {**(v or {}), "assinatura": assinatura(doc, m), "bitola": float(um.bitola), "aco": um.aco, "ids": sorted(ferros),
                            "barras": [[i, [list(p) for p in b.pontos]] for i, lista in ferros.items() for b in lista],
                            "era": (v or {}).get("era") or {}, "lajes": {i: lista[0].elemento for i, lista in ferros.items()}}
    doc.armadura_tekla = guardados


# --- a lista ----------------------------------------------------------------------------------------------------------
def _o_que_mudou(faixas: list[_Faixa], era: tuple, fica: tuple, marcas: dict) -> list[tuple[str, str]]:
    linhas, das_lajes = [], defaultdict(list)
    for q in faixas:
        das_lajes[q.laje].append(q)
    for laje, dela in das_lajes.items():
        minhas, la, tipos = ([x for q in dela for x in getattr(q, campo)] for campo in ("minhas", "la", "tipos"))
        outros = sorted(set(tipos) - {fica}, key=lambda t: marcas[t])
        for t in outros:
            n, texto = tipos.count(t), _mudanca(era, t, minhas, [b for b, r in zip(la, tipos) if r == t])
            linhas.append(("Muda", f"na {laje}, {n} de {len(la)} barras mudaram ({texto}) e são agora a N{marcas[t]}" if n < len(la) else
                           f"na {laje}, {n} barras mudaram ({texto}) e são agora a N{marcas[t]}"))
        if not outros:
            linhas.append(("Muda", f"na {laje}, {ra._descricao([ra._Lugar(minhas, la)])}"))
        elif fica != era and fica in tipos:
            linhas.append(("Muda", f"na {laje}, as outras {tipos.count(fica)} barras mudaram ({_mudanca(era, fica, minhas, [b for b, r in zip(la, tipos) if r == fica])})"))
        if outros and len(minhas) != len(la):
            linhas.append(("Muda", f"na {laje}, {len(minhas)} → {len(la)} barras no total, com as que mudaram de número"))
    return linhas


def _mudanca(era: tuple, tipo: tuple, minhas: list, la: list) -> str:
    texto = [f"ø{era[0]:g} → ø{tipo[0]:g}".replace(".", ",")] if tipo[0] != era[0] else []
    if tipo[1] != era[1]:
        texto.append(f"CA-{era[1]} → CA-{tipo[1]}")
    if tipo[2] >= 0:
        a, b = (round(q.comprimento / 10) for q in (min(minhas, key=lambda m: math.dist(m.centro, la[0].centro)), la[0]))
        texto.append(f"comprimento no eixo {a} → {b} cm" if a != b else "outra forma")
    return ", ".join(texto)


def _conferir(doc, marca: int, faixas: list[_Faixa]) -> list[tuple[str, str]]:
    linhas = []
    for q in faixas:
        a, b = (sum(m.bitola ** 2 for m in x) for x in (q.minhas, q.la))
        if b < 0.999 * a:
            linhas.append(("Confira", f"na {q.laje}, a área de aço de uma faixa diminuiu {round(100 * (1 - b / a))} %; confira com a calculada no detalhe"))
        c = [min(q.minhas, key=lambda m: math.dist(m.centro, b.centro)).comprimento - b.comprimento for b in q.la]
        if min(c) < -10.0:
            linhas.append(("Confira", f"na {q.laje}, há barras {round(-min(c) / 10)} cm mais longas; confira o cobrimento nas pontas"))
        if max(c) > 10.0:
            linhas.append(("Confira", f"na {q.laje}, há barras {round(max(c) / 10)} cm mais curtas; confira a ancoragem e as emendas"))
    if any(o.anotacao is not None and (o.anotacao.texto or "").startswith(MARCA_FALTA) and re.search(rf"\bN{marca}\b", o.anotacao.texto) for o in doc.objetos):
        linhas.append(("Confira", "a nota de aço insuficiente da planta é a do cálculo; confira com as barras de agora"))
    return list(dict.fromkeys(linhas))
