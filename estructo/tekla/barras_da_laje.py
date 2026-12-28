"""TK.4f (D-3657): de que barra daqui é cada barra lida, nas plantas de laje que já receberam barras do Tekla. Sem Qt.

Até o envio seguinte, as barras têm no Tekla o número e a peça com que foram enviadas. Aqui a parte que mudou já é outra posição, o detalhe pode ter
sido renumerado, e a barra mais curta pode ter passado para a nervura ou para a laje vizinha. Por isso o que as liga é o lugar, em toda a planta:

1. a lida igual a uma daqui é ela, com qualquer número e em qualquer peça;
2. a que está como foi enviada, ou como veio da última vez, não mudou lá: se difere, mudou aqui;
3. só o resto mudou no Tekla, e é do ferro mais perto.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field, replace

from estructo.colisao.armadura_tekla import como_veio
from estructo.tekla import armaduras_novas
from estructo.tekla import receber_armaduras as ra
from estructo.tekla.vinculo import chave_da_peca

FORA = 300.0              # mm: quanto a barra que já tem par é mais longe que a que ainda não tem
OUTRA = 1e6               # a de outra posição só serve se não há da mesma


@dataclass
class Casadas:
    faces: dict = field(default_factory=lambda: defaultdict(set))        # {elemento: as faces que estão aqui}
    la: dict = field(default_factory=lambda: defaultdict(list))          # {peça: barras lidas dessas faces, com o nome daqui}
    mudou: set = field(default_factory=set)                 # as peças em que alguma mudou no Tekla
    conflitos: set = field(default_factory=set)             # (detalhe, posição)
    renumerados: set = field(default_factory=set)           # detalhes com outros números que os do Tekla
    linhas: list = field(default_factory=list)

    def da_peca(self, ident: str, la: list) -> list:
        """As lidas `la` da peça, com as destas faces trocadas pelas que são dela."""
        faces = self.faces.get(chave_da_peca(ident)[0], ())
        return [b for b in la if b.nome.rpartition(" ")[2] not in faces] + self.la.get(ident, []) if faces else la


def casar(edificio, barras, do_doc: list[str], minhas: dict[str, list], lidas: dict) -> Casadas:
    """`minhas`: {peça: as barras daqui, com o índice em `barras`}; `lidas`: `receber_armaduras.por_peca`."""
    saida = Casadas()
    for d in edificio.documentos:
        if (d.aplicacao or {}).get("tipo") == "laje" and any(not v.get("ferro") for v in (d.armadura_tekla or {}).values()):
            daqui = [(p, m) for p, lista in minhas.items() for m in lista if do_doc[m.indice] == d.id]
            if daqui:
                _na_planta(d, barras, daqui, lidas, saida)
    return saida


def _na_planta(d, barras, daqui: list, lidas: dict, saida: Casadas) -> None:
    from estructo.colisao.colocacao import do_documento
    face, elementos = armaduras_novas.posicao(d, 1).rpartition(" ")[2], {chave_da_peca(p)[0] for p, _m in daqui}
    grupos = {id(r): r for p, (rebars, _q) in lidas.items() if chave_da_peca(p)[0] in elementos for r in rebars if r["nome"].endswith(f" {face}")}
    la = [(b, bool(r.get("base")) and ra._como_foi(r)) for r in grupos.values() for b in ra._lidas([r])]
    if not la:
        return
    for e in elementos:
        saida.faces[e].add(face)
    coloc = do_documento(d)
    locais, por_ferro = {b.id: b for b in coloc.barras}, defaultdict(list)
    chaves = []                                             # (lugar, ferro) de cada uma daqui
    for k, (_p, m) in enumerate(daqui):
        b = barras[m.indice]
        chaves.append((b.chave.split(":")[0], (coloc.grupos.get(ra._modelo(b, locais)) or (m.nome,))[0]))
        por_ferro[chaves[-1]].append(k)
    iguais = _iguais([m for _p, m in daqui], [b for b, _c in la])            # {lida: daqui}
    livres = set(range(len(daqui))) - set(iguais.values())
    nomes = defaultdict(set)                                # os que as barras de cada ferro podem ter no Tekla, além do de agora
    for m, v in (d.armadura_tekla or {}).items():
        for i in v.get("ids") or ():
            nomes[i] |= {armaduras_novas.posicao(d, n) for n in (int(m), v.get("de")) if n}

    def da_posicao(k: int, i: int) -> bool:
        return la[i][0].nome == daqui[k][1].nome or la[i][0].nome in nomes[chaves[k][1]]

    def longe(k: int, i: int) -> float:
        m, b = daqui[k][1], la[i][0]
        custo = math.dist(m.centro, b.centro) + FORA * (k not in livres)
        if not renumerado and not da_posicao(k, i):         # a faixa que mudou de número aqui ainda está perto dela
            custo += FORA if k in livres and _na_mesma_direcao(m, b) else OUTRA
        return custo
    renumerado = any(not da_posicao(k, i) for i, k in iguais.items())
    if renumerado:
        saida.renumerados.add(d.id)
    paradas, editados = {i for i, (_b, foi) in enumerate(la) if foi and i not in iguais}, set()
    so_aqui = set()                                         # os ferros que só mudaram aqui
    for chave, antes, numero in _como_vieram(d, barras, daqui, chaves, locais):
        achadas = _iguais(antes, [b for b, _c in la])
        agora = [daqui[k][1] for k in por_ferro.get(chave, ())]
        if len(achadas) == len(antes):
            paradas |= set(achadas) - set(iguais)
            if not agora:
                saida.linhas.append(("Confira", f"Armadura de {ra._nome_curto(d, f'N{numero} {face}')}: {len(antes)} barras apagadas aqui depois de vir do Tekla continuam lá. "
                                                "Envie de novo ou apague no Tekla também"))
            elif not ra._mesma_armadura(agora, antes, nomes=False):
                so_aqui.add(chave)
                saida.linhas.append(("Confira", f"Armadura de {ra._nome_curto(d, agora[0].nome)}: editada aqui depois de vir do Tekla; lá continua como "
                                                "estava. Envie de novo ou mude no Tekla também"))
        elif agora and not ra._mesma_armadura(agora, antes, nomes=False):
            editados.add(chave)
    mudadas, das_paradas = defaultdict(list), set()
    for i, (b, _foi) in enumerate(la):
        if i in iguais:
            continue
        entre = livres if i in paradas else range(len(daqui))
        k = min(entre, key=lambda k: longe(k, i), default=None)
        if i in paradas:
            das_paradas |= {chaves[k]} if k is not None else set()
        else:
            mudadas[chaves[k]].append((k, b))
            if not renumerado and not da_posicao(k, i):
                editados.add(chaves[k])
    for i, k in iguais.items():
        saida.la[daqui[k][0]].append(replace(la[i][0], nome=daqui[k][1].nome))
    for chave, lista in mudadas.items():
        for k, b in lista:
            peca, m = daqui[k]
            saida.la[peca].append(replace(b, nome=m.nome))
            saida.mudou.add(peca)
            if chave in editados or chave in so_aqui or chave in das_paradas:
                saida.conflitos.add((d.id, m.nome))
    for k in livres:
        peca, m = daqui[k]
        if chaves[k] in mudadas:
            saida.mudou.add(peca)
        elif chaves[k] in so_aqui or chaves[k] in das_paradas:
            saida.la[peca].append(replace(m, indice=-1))
        else:                                               # apagada lá
            saida.mudou.add(peca)


def _na_mesma_direcao(a, b) -> bool:
    (ax, ay), (bx, by) = ([q - p for p, q in zip(*max(zip(x.pontos, x.pontos[1:]), key=lambda t: math.dist(*t)))][:2] for x in (a, b))
    return abs(ax * by - ay * bx) <= 0.1 * math.hypot(ax, ay) * math.hypot(bx, by)


def _iguais(minhas: list, la: list) -> dict[int, int]:
    """{lida: daqui}, uma a uma: com o mesmo aço, a mesma bitola, a mesma forma e no mesmo lugar."""
    from scipy.spatial import cKDTree
    saida, tipos = {}, defaultdict(lambda: ([], []))
    for n, lista in enumerate((minhas, la)):
        for k, b in enumerate(lista):
            tipos[b.aco, round(b.bitola, 1)][n].append(k)
    for daqui, dela in tipos.values():
        if not daqui or not dela:
            continue
        arvore, usadas = cKDTree([minhas[k].centro for k in daqui]), set()
        for i in dela:
            _d, perto = arvore.query(la[i].centro, k=min(12, len(daqui)))
            for j in [int(perto)] if len(daqui) == 1 or not hasattr(perto, "__len__") else map(int, perto):
                if j not in usadas and minhas[daqui[j]].igual(la[i]):
                    usadas.add(j)
                    saida[i] = daqui[j]
                    break
    return saida


def _como_vieram(d, barras, daqui: list, chaves: list, locais: dict) -> list[tuple[tuple, list, int]]:
    """[((lugar, ferro), as barras dele como vieram do Tekla, o número que tinha)] das posições editadas aqui depois, no sistema do edifício."""
    velhas = [(int(m), v) for m, v in (d.armadura_tekla or {}).items() if not v.get("ferro") and not como_veio(d, int(m), v)]
    if not velhas:
        return []
    dos_lugares = defaultdict(list)
    for (lugar, _f), (_p, m) in zip(chaves, daqui):
        dos_lugares[lugar].append(barras[m.indice])
    saida = []
    for lugar, lista in dos_lugares.items():
        no_edificio = ra._para_o_edificio(locais, lista[:200])
        for m, v in velhas:
            dos_ferros = defaultdict(list)
            for ident, eixo in v.get("barras") or ():
                dos_ferros[ident].append(ra._Barra("", ra._classe(v["aco"]), round(float(v["bitola"]), 1), [tuple(1000.0 * c for c in no_edificio(q)) for q in eixo]))
            saida += [((lugar, ident), dela, m) for ident, dela in dos_ferros.items()]
    return saida
