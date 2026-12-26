"""TK.4c (D-3650): as armaduras enviadas pelo Estructo e mudadas no Tekla voltam para os detalhes do edifício. Sem Qt.

Cada barra lida é comparada com a que o Estructo enviaria agora. A posição vem quando a mudança cabe no desenho: outra bitola em todas as barras,
ou outra quantidade e outro espaçamento na faixa dela. O desenho, a relação de ferros e o 3D mudam juntos, e o detalhe fica «Editada», que o
processamento não refaz. O que não cabe é listado, com o que mudou, e fica como está. Um detalhe que vale para vários elementos (P1=P4, pavimento
repetido) só muda se todos mudaram igual.
"""
from __future__ import annotations

import copy
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field

from estructo.colisao.armadura_tekla import assinatura, vindas_do_tekla
from estructo.desenho import comandos_documento as cd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import posicao_inteira as pi
from estructo.desenho.verificacao import estado_apos_edicao
from estructo.modelo import comandos as cmd
from estructo.tekla.armaduras import _limpos, _numero, armaduras_do_edificio, armaduras_para_tekla, barras_do_grupo, base_do_grupo, centro_e_comprimento
from estructo.tekla.vinculo import chave_da_peca, identificar

TOL = 3.0                 # mm: o que o Tekla e o arredondamento mudam sozinhos
IRREGULAR = 0.10          # até onde os vãos de uma faixa são um espaçamento só


@dataclass
class Volta:
    documentos: list = field(default_factory=list)          # cmd.Entrada
    linhas: list[tuple[str, str]] = field(default_factory=list)
    conflitos: int = 0


@dataclass
class _Barra:
    nome: str
    aco: str
    bitola: float
    pontos: list
    indice: int = -1                                        # em `armaduras_do_edificio`; -1 na lida do Tekla

    def __post_init__(self):
        *self.centro, self.comprimento = centro_e_comprimento(self.pontos)

    def igual(self, b: _Barra) -> bool:
        """No mesmo lugar e com a mesma forma; a barra que trocou de bitola pode ter o eixo até meia bitola ao lado."""
        tol = TOL + max(self.bitola, b.bitola) / 2
        return math.dist(self.centro, b.centro) <= tol and abs(self.comprimento - b.comprimento) <= 3 * tol


def _classe(aco: str) -> str:
    return "".join(c for c in str(aco) if c.isdigit())[:2]


def _lidas(rebars) -> list[_Barra]:
    return [_Barra(str(r["nome"]), _classe(r["aco"]), _numero(r["bitola"]) or 0.0, _limpos([tuple(q) for q in b]))
            for r in rebars for b in r["barras"] if len(b) > 1]


def _pares(minhas: list[_Barra], la: list[_Barra]) -> bool:
    """Uma a uma, as mesmas barras no mesmo lugar."""
    if len(minhas) != len(la):
        return False
    from scipy.spatial import cKDTree
    livres, arvore = set(range(len(minhas))), cKDTree([b.centro for b in minhas])
    for b in la:
        _d, perto = arvore.query(b.centro, k=min(6, len(minhas)))
        k = next((k for k in ([perto] if isinstance(perto, int) or not hasattr(perto, "__len__") else perto) if k in livres and minhas[k].igual(b)), None)
        if k is None:
            return False
        livres.discard(k)
    return True


def _mesma_armadura(minhas: list[_Barra], la: list[_Barra]) -> bool:
    por = defaultdict(lambda: ([], []))
    for k, lista in enumerate((minhas, la)):
        for b in lista:
            por[b.nome, b.aco, round(b.bitola, 1)][k].append(b)
    return all(_pares(*q) for q in por.values())


def mudou_no_tekla(armadura: dict, rebars: list[dict]) -> bool | None:
    """As armaduras do Estructo nesta peça não são mais as enviadas; None: foram enviadas por uma versão que não guardava como."""
    if all(r.get("base") for r in rebars):
        return _outras_que_as_enviadas(rebars)
    if {r["id"] for r in rebars} != {armadura["marca"]}:
        return None
    return not _mesma_armadura(_minhas(armadura), _lidas(rebars))


def _outras_que_as_enviadas(rebars: list[dict]) -> bool:
    return len(rebars) != int(rebars[0]["base"].split("|")[0]) or any(not _como_foi(r) for r in rebars)


def _como_foi(r: dict) -> bool:
    n = int(r["base"].split("|")[0])
    return _mesma_base(r["base"], base_do_grupo(n, r["nome"], r["aco"], _numero(r["bitola"]) or 0.0, r["barras"] or [[(0, 0, 0)] * 2]))


def _intactas(rebars: list[dict]) -> set[str]:
    """As posições que estão no Tekla como foram enviadas. Com alguma barra apagada ou copiada lá, não dá para dizer quais são."""
    if not all(r.get("base") for r in rebars) or len(rebars) != int(rebars[0]["base"].split("|")[0]):
        return set()
    return {r["nome"] for r in rebars} - {q for r in rebars if not _como_foi(r) for q in (r["nome"], r["base"].split("|")[1])}


def _mesma_base(a: str, b: str) -> bool:
    p, q = a.split("|"), b.split("|")
    return len(p) == len(q) and p[:-4] == q[:-4] and all(abs(float(u) - float(v)) <= TOL for u, v in zip(p[-4:], q[-4:]))


def _minhas(armadura: dict, indices=None) -> list[_Barra]:
    return [_Barra(g["nome"], _classe(g["aco"]), round(g["diametro"], 1), pontos, indices[k][n] if indices else -1)
            for k, g in enumerate(armadura["barras"]) for n, pontos in enumerate(barras_do_grupo(g))]


def por_peca(armaduras: list[dict], lido: dict, conhecidas: dict) -> dict[str, tuple[list, dict]]:
    """{peça do Estructo: (armaduras dele lidas nela, a peça lida)}."""
    donas = defaultdict(list)
    for r in lido.get("armaduras", ()):
        if r.get("id"):
            donas[r["peca"]].append(r)
    saida, do_elemento = {}, defaultdict(list)
    for a in armaduras:
        do_elemento[chave_da_peca(a["id"])[:2]].append(a["id"])
    for p in identificar(lido, conhecidas)["pecas"]:
        if p.get("guid") not in donas:
            continue
        ids = [p["id"]] if p.get("id") else [i for v in p.get("vinculo") or () for i in do_elemento.get(chave_da_peca(v)[:2], ())]
        for i in ids:
            saida.setdefault(i, (donas[p["guid"]], p))
    return saida


def sem_as_mudadas(armaduras: list[dict], lido: dict, conhecidas: dict, substituir: bool) -> tuple[list[dict], list[str]]:
    """As armaduras do envio: a peça com barras mudadas no Tekla fica com as que tem, ou, com `substituir`, é refeita."""
    lidas, vao, ficam = por_peca(armaduras, lido, conhecidas), [], set()
    for a in armaduras:
        rebars = lidas.get(a["id"], ([],))[0]
        if not rebars or not mudou_no_tekla(a, rebars) or _mesma_armadura(_minhas(a), _lidas(rebars)):
            vao.append(a)
        elif substituir:
            vao.append({**a, "refazer": True})
        else:
            ficam.add(a["nome"])
    if not ficam:
        return vao, []
    nomes = sorted(ficam)
    mais = f" e mais {len(nomes) - 20}" if len(nomes) > 20 else ""
    return vao, [f"As armaduras de {', '.join(nomes[:20])}{mais} mudaram no Tekla e ficaram como estão lá. Traga as mudanças com «Atualizar pelo Tekla»."]


# --- a volta ----------------------------------------------------------------------------------------------------------
@dataclass
class _Lugar:
    """As barras de uma posição num dos lugares em que o detalhe está (elemento e ocorrência)."""
    minhas: list = field(default_factory=list)
    la: list = field(default_factory=list)
    nomes: set = field(default_factory=set)
    faltam: bool = False                                    # uma das peças não tem armadura nossa no Tekla
    peca_mudou: bool = False
    conflito: bool = False


def receber(edificio, lido: dict, sem_catalogo: dict, catalogo: dict | None, conhecidas: dict) -> Volta:
    """O que mudou nas armaduras do modelo lido, como alterações dos detalhes de `edificio`."""
    volta, da_peca = Volta(), defaultdict(lambda: ([], []))
    for r in lido.get("armaduras", ()):
        da_peca[r["peca"]][0 if r.get("id") else 1].append(r)
    if not any(nossas for nossas, _f in da_peca.values()) or not edificio.documentos:
        return volta
    feitas_la = {p["nome"] for p in identificar(lido, conhecidas)["pecas"] if (p.get("id") or p.get("vinculo")) and da_peca[p.get("guid")][1]}
    if feitas_la:
        volta.linhas.append(("Só no Tekla", f"{', '.join(sorted(feitas_la))}: armaduras feitas no Tekla; acrescente-as ao detalhe aqui se for o caso"))
    if not any(nossas and (not all(r.get("base") for r in nossas) or _outras_que_as_enviadas(nossas)) for nossas, _f in da_peca.values()):
        return volta                                        # todas como foram enviadas: não é preciso pôr as daqui no lugar para comparar
    donos, origem = [], {}
    barras, _ = armaduras_do_edificio(edificio, donos)
    armaduras, _ = armaduras_para_tekla(barras, sem_catalogo, catalogo, origem)
    lidas = por_peca(armaduras, lido, conhecidas)
    do_doc = _donos(donos, len(barras))
    vieram = {d.id: {f"N{m}" for m in vindas_do_tekla(d)} for d in edificio.documentos}
    por, mudadas = defaultdict(lambda: defaultdict(_Lugar)), set()
    for a in armaduras:
        rebars, peca = lidas.get(a["id"], ([], {}))
        minhas = _minhas(a, origem[a["id"]])
        la = _lidas(rebars)
        mudou = bool(rebars) and not _mesma_armadura(minhas, la)
        lado = mudou_no_tekla(a, rebars) if mudou else False
        aqui, intactas = (_mudadas_aqui(a, rebars), _intactas(rebars)) if mudou else (set(), set())
        aqui_e_la = defaultdict(lambda: ([], []))            # (posição do detalhe, lugar) → (as daqui, as do Tekla) nesta peça
        dona = {b.indice: ((do_doc[b.indice], b.nome), _onde(barras[b.indice])) for b in minhas}
        for b in minhas:
            aqui_e_la[dona[b.indice]][0].append(b)
        novas = set()
        if mudou and lado is not False:                     # senão, nada mudou lá: o próximo envio leva o que mudou aqui
            for b in la:
                perto = min((m for m in minhas if m.nome == b.nome), key=lambda m: math.dist(m.centro, b.centro), default=None)
                if perto is None:
                    novas.add(b.nome)
                else:
                    aqui_e_la[dona[perto.indice]][1].append(b)
        for (chave, onde), (p, q) in aqui_e_la.items():
            lugar = por[chave][onde]
            lugar.minhas += p
            lugar.nomes.add(a["nome"])
            lugar.faltam |= not rebars
            if not mudou or lado is False or chave[1] in intactas or _mesma_armadura(p, q):
                lugar.la += p
                continue
            lugar.la += q
            mudadas.add(chave)
            lugar.conflito |= chave[1] in aqui and chave[1] not in vieram[chave[0]]
            lugar.peca_mudou |= _peca_mudou(peca)
        if novas:
            volta.linhas.append(("Só no Tekla", f"{a['nome']}: armaduras {', '.join(sorted(novas))}, com o nome de nenhuma posição do detalhe daqui"))
    _aplicar(edificio, barras, por, mudadas, volta)
    return volta


def _mudadas_aqui(armadura: dict, rebars: list[dict]) -> set[str]:
    """As posições que não são mais as que foram enviadas a esta peça: cada armadura do Tekla guarda como foi."""
    if {r["id"] for r in rebars} == {armadura["marca"]}:
        return set()
    if not all(r.get("base") for r in rebars):
        return {g["nome"] for g in armadura["barras"]}
    agora = [g["base"].split("|", 1)[1] for g in armadura["barras"]]
    enviadas = [r["base"].split("|", 1)[1] for r in rebars]
    return {b.split("|")[0] for b in enviadas if not any(_mesma_base(b, c) for c in agora)}


def _peca_mudou(p: dict) -> bool:
    from estructo.tekla.marca import iguais, marca
    return bool(p.get("base")) and not iguais(marca(p), p["base"])


def _donos(donos, n: int) -> list[str]:
    saida = []
    for (ident, ini), fim in zip(donos, [i for _d, i in donos[1:]] + [n]):
        saida += [ident] * (fim - ini)
    return saida


def _aplicar(edificio, barras, por, mudadas, volta: Volta) -> None:
    docs, novos = {d.id: d for d in edificio.documentos}, {}
    comuns: dict = {}                                       # posições de uma chamada só, que precisam mudar juntas
    for chave in sorted(mudadas, key=lambda c: (docs[c[0]].nome, _numero_da(c[1]))):
        ident, nome = chave
        lugares = list(por[chave].values())
        onde = f"{docs[ident].nome.split(' Lance')[0]} {nome}"
        if any(q.conflito for q in lugares):
            volta.conflitos += 1
            volta.linhas.append(("Conflito", f"Armadura de {onde}: mudou no Tekla ({_descricao(lugares)}) e o detalhe também mudou aqui depois do envio; "
                                             "fica a do Estructo"))
            continue
        try:
            if any(q.peca_mudou for q in lugares):
                raise cd.ComandoRecusado("a peça também mudou no Tekla; traga a peça, processe e refaça o detalhe")
            if not re.fullmatch(r"N\d+", nome):
                raise cd.ComandoRecusado("o detalhe é de um tipo de estaca; mude no detalhe")
            mudanca = _mudanca(lugares)
            familia = [copy.deepcopy(novos.get(d.id) or d) for d in _familia(edificio, docs[ident])]
            try:
                _no_documento(familia, barras, {int(nome[1:])}, mudanca, lugares)
            except pi.ChamadaComum as comum:
                marcas = frozenset({int(nome[1:])} | comum.outras)
                comuns.setdefault((ident, marcas, mudanca[:2]), []).append((onde, lugares, str(comum)))
                continue
        except (cd.ComandoRecusado, ValueError) as motivo:
            volta.linhas.append(_nao_veio(onde, lugares, str(motivo)))
            continue
        novos.update({d.id: d for d in familia})
        _veio(volta, onde, lugares)
    for (ident, marcas, mudanca), vindas in comuns.items():
        try:
            if len(vindas) != len(marcas):
                raise cd.ComandoRecusado(vindas[0][2])
            familia = [copy.deepcopy(novos.get(d.id) or d) for d in _familia(edificio, docs[ident])]
            _no_documento(familia, barras, set(marcas), (*mudanca, None), vindas[0][1])
        except (cd.ComandoRecusado, ValueError) as motivo:
            volta.linhas += [_nao_veio(onde, lugares, str(motivo)) for onde, lugares, _m in vindas]
            continue
        novos.update({d.id: d for d in familia})
        for onde, lugares, _m in vindas:
            _veio(volta, onde, lugares)
    for ident, novo in novos.items():
        if novo != docs[ident]:
            novo.verificacao = estado_apos_edicao(novo.verificacao)
            volta.documentos.append(cmd.Entrada(ident, "DocumentoDesenho", "", antes=copy.deepcopy(docs[ident]), depois=novo))


def _nao_veio(onde: str, lugares, motivo: str) -> tuple[str, str]:
    return "Não veio", f"Armadura de {onde}: {_descricao(lugares)}. {motivo[:1].upper()}{motivo[1:]}"


def _veio(volta: Volta, onde: str, lugares) -> None:
    volta.linhas.append(("Muda", f"Armadura de {onde}: {_descricao(lugares)}"))
    a, b = (sum(q.bitola ** 2 for q in lista) for lista in (lugares[0].minhas, lugares[0].la))
    if b < 0.999 * a:
        volta.linhas.append(("Confira", f"Armadura de {onde}: a área de aço diminuiu {round(100 * (1 - b / a))} %; confira com a calculada no detalhe"))


def _familia(edificio, doc) -> list:
    """O detalhe e, no pilar em várias pranchas, as dos outros lances: as barras do 3D ficam todas na primeira."""
    if (doc.aplicacao or {}).get("tipo") != "pilar":
        return [doc]
    nome = doc.nome.split(" Lance")[0]
    return [doc, *(d for d in edificio.documentos if (d.aplicacao or {}).get("tipo") == "pilar_lance" and d.nome.split(" Lance")[0] == nome)]


def _numero_da(nome: str) -> int:
    n = re.search(r"\d+", nome)
    return int(n.group()) if n else 0


def _espacamento(lista: list[_Barra]) -> tuple[float, float] | None:
    """(menor, maior) vão, em mm, das barras em fila; None se não estão numa reta."""
    if len(lista) < 2:
        return None
    a = min(lista, key=lambda b: b.centro)
    b = max(lista, key=lambda q: math.dist(q.centro, a.centro))
    d = math.dist(a.centro, b.centro)
    if d < 1.0:
        return None
    u = [(q - p) / d for p, q in zip(a.centro, b.centro)]
    s = []
    for q in lista:
        v = [y - x for x, y in zip(a.centro, q.centro)]
        t = sum(x * y for x, y in zip(u, v))
        if math.dist(v, [t * c for c in u]) > 4 * TOL:
            return None
        s.append(t)
    s.sort()
    vaos = [y - x for x, y in zip(s, s[1:])]
    return min(vaos), max(vaos)


def _descricao(lugares: list[_Lugar]) -> str:
    """O que mudou, num texto curto: bitola, quantidade e espaçamento, comprimento."""
    q = next((q for q in lugares if not _mesma_armadura(q.minhas, q.la)), lugares[0])
    a, b = q.minhas, q.la
    if not b:
        return "apagada no Tekla"

    def bitolas(x):
        return " e ".join(f"ø{v:g}" for v in sorted({r.bitola for r in x})).replace(".", ",")

    def barras(x):
        s = _espacamento(x)
        return f"{len(x)} barras" + (f" c/{round(_media(x) / 10, 1):g}".replace(".", ",") if s and s[1] - s[0] <= 2 * IRREGULAR * s[1] else "")

    def comprimentos(x):
        c = sorted({round(r.comprimento / 10) for r in x})
        return f"{c[0]}" if c[0] == c[-1] else f"{c[0]} a {c[-1]}"
    partes = []
    if bitolas(a) != bitolas(b):
        partes.append(f"{bitolas(a)} → {bitolas(b)}")
    if barras(a) != barras(b):
        partes.append(f"{barras(a)} → {barras(b)}")
    if comprimentos(a) != comprimentos(b):
        partes.append(f"comprimento no eixo {comprimentos(a)} → {comprimentos(b)} cm")
    return "; ".join(partes) or "outra posição ou outra forma"


def _media(lista: list[_Barra]) -> float:
    a = min(lista, key=lambda b: b.centro)
    return max(math.dist(a.centro, b.centro) for b in lista) / max(len(lista) - 1, 1)


def _mudanca(lugares: list[_Lugar]) -> tuple:
    """(bitola, aço, None) ou (bitola, aço, (quantidade, espaçamento de antes e de agora em mm)), igual em todos os lugares."""
    vistas = []
    for q in lugares:
        if q.faltam:
            raise cd.ComandoRecusado("o detalhe vale para mais de um elemento, e nem todos têm as armaduras no Tekla")
        if not q.la:
            raise cd.ComandoRecusado("apague a posição no detalhe se for o caso")
        tipos = {(b.bitola, b.aco) for b in q.la}
        if len(tipos) > 1:
            raise cd.ComandoRecusado("só parte das barras mudou de bitola; crie uma posição nova no detalhe")
        (bitola, aco), = tipos
        if _pares(q.minhas, q.la):
            vistas.append((bitola, aco, None))
            continue
        formas = [_forma(b) for b in q.minhas]
        tol = TOL + bitola / 2
        if not all(any(len(f) == len(g) and all(math.dist(u, v) <= tol for u, v in zip(f, g)) for f in formas for g in _formas_da(b)) for b in q.la):
            raise cd.ComandoRecusado("a forma ou o comprimento da barra ainda não vêm; mude no detalhe")
        s, antes = _espacamento(q.la), _espacamento(q.minhas)
        if s is None or s[1] - s[0] > 2 * IRREGULAR * s[1]:
            raise cd.ComandoRecusado("as barras não estão numa fila de espaçamento igual")
        vistas.append((bitola, aco, (len(q.la), round(_media(q.minhas)) if antes else 0, round(_media(q.la)))))
    a = vistas[0]
    if any(v[:2] != a[:2] or (v[2] is None) != (a[2] is None) or v[2] and (v[2][0] != a[2][0] or abs(v[2][2] - a[2][2]) > 1) for v in vistas):
        nomes = ", ".join(sorted({n for q in lugares for n in q.nomes if not _mesma_armadura(q.minhas, q.la)}))
        raise cd.ComandoRecusado(f"o detalhe vale para mais de um lugar, e a mudança ({nomes}) não está igual em todos")
    return a


def _forma(b: _Barra) -> list:
    return [tuple(c - d for c, d in zip(p, b.centro)) for p in b.pontos]


def _formas_da(b: _Barra) -> tuple:
    f = _forma(b)
    return f, f[::-1]


def _no_documento(familia: list, barras, marcas: set[int], mudanca: tuple, lugares: list[_Lugar]) -> None:
    """A mudança em cada desenho do detalhe; `marcas` tem mais de uma posição só quando elas dividem a chamada e a bitola nova."""
    doc = familia[0]
    bitola, classe, faixa = mudanca
    aco = f"{classe}A"
    if faixa is not None and len(familia) > 1:
        raise cd.ComandoRecusado("a posição está em mais de um lance; mude no detalhe")
    eixos = _no_detalhe(doc, barras, lugares[0]) if faixa is not None else None
    if faixa is not None and sum(fdz.quantidade_total(o.ferro) for o in pi.ferros_da_posicao(doc, *marcas) if not o.ferro.vinculo) != len(lugares[0].minhas):
        raise cd.ComandoRecusado("o desenho tem outra quantidade de barras nesta posição; refaça o detalhe")
    velha = {(b.bitola, b.aco) for b in lugares[0].minhas}
    if velha != {(bitola, classe)}:
        if len({b for b, _a in velha}) > 1:
            raise cd.ComandoRecusado("a posição tem mais de uma bitola no detalhe")
        if not any([pi.trocar_bitola(d, marcas, next(iter(velha))[0], bitola, aco) for d in familia]):
            raise cd.ComandoRecusado("a posição não está no desenho; refaça o detalhe")
    if faixa is not None:
        (marca,), (n, s0, s1) = marcas, faixa
        if abs(s1 - s0) > TOL or not s0:
            passo = round(s1 / 1000, 3)
        else:                                               # o mesmo espaçamento: fica o nominal do desenho
            passo = next((float(o.ferro.faixa[2]) for o in pi.ferros_da_posicao(doc, marca) if o.ferro.faixa), s1 / 1000)
        pi.trocar_distribuicao(doc, marca, n, passo)
    guardadas = dict(doc.armadura_tekla or {})
    for marca in marcas:
        eixo = eixos or guardadas.get(str(marca), {}).get("barras")
        guardadas[str(marca)] = {"assinatura": assinatura(doc, marca), "bitola": bitola, "aco": aco, **({"barras": eixo} if eixo else {})}
    doc.armadura_tekla = guardadas


def _onde(b) -> tuple[str, str]:
    """O lugar do detalhe em que a barra está: o elemento e o pavimento, ou a ocorrência dele (`BarraIFC.chave`)."""
    return b.elemento_id, b.chave.split(":")[0]


def _modelo(b, locais: dict) -> str | None:
    """A barra do detalhe de onde esta saiu: o fim da `chave`, depois do lugar."""
    partes = b.chave.split(":")
    return next((q for q in (":".join(partes[k:]) for k in range(1, len(partes))) if q in locais), None)


def _no_detalhe(doc, barras, lugar: _Lugar) -> list:
    """[[barra modelo do detalhe, eixo em m]] das barras lidas, no sistema do detalhe: o giro e o passo que levam o detalhe ao lugar, desfeitos."""
    from estructo.colisao.colocacao import do_documento
    locais = {b.id: b for b in do_documento(doc).barras}
    pares = []
    for m in lugar.minhas:
        b = barras[m.indice]
        modelo = locais.get(_modelo(b, locais))
        if modelo is None or len(b.pontos) - len(modelo.pontos) not in (0, 1):
            raise cd.ComandoRecusado("a armadura deste detalhe segue uma peça quebrada em planta; mude no detalhe")
        pares += zip(modelo.pontos, b.pontos)
    n = len(pares)
    c, d = ([sum(p[k][i] for p in pares) / n for i in range(3)] for k in (0, 1))
    seno = sum((p[0] - c[0]) * (q[1] - d[1]) - (p[1] - c[1]) * (q[0] - d[0]) for p, q in pares)
    cosseno = sum((p[0] - c[0]) * (q[0] - d[0]) + (p[1] - c[1]) * (q[1] - d[1]) for p, q in pares)
    a = math.atan2(seno, cosseno)
    sa, ca = math.sin(a), math.cos(a)

    def local(q):
        x, y = q[0] - d[0], q[1] - d[1]
        return [round(c[0] + ca * x + sa * y, 6), round(c[1] - sa * x + ca * y, 6), round(q[2] - d[2] + c[2], 6)]
    if any(math.dist(local(q), p) > 0.002 for p, q in pares):
        raise cd.ComandoRecusado("a armadura deste detalhe segue uma peça quebrada em planta; mude no detalhe")
    saida = []
    for b in lugar.la:
        perto = min(lugar.minhas, key=lambda m: math.dist(m.centro, b.centro))
        saida.append([_modelo(barras[perto.indice], locais), [local([v / 1000.0 for v in q]) for q in b.pontos]])
    return saida
