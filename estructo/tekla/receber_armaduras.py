"""TK.4c (D-3650): as armaduras enviadas pelo Estructo e mudadas no Tekla voltam para os detalhes do edifício. Sem Qt.

Cada barra lida é comparada com a que o Estructo enviaria agora. A posição vem quando a mudança cabe no desenho: outra bitola em todas as barras,
ou outra quantidade e outro espaçamento na faixa dela. O desenho, a relação de ferros e o 3D mudam juntos, e o detalhe fica «Editada», que o
processamento não refaz. O que não cabe é listado, com o que mudou, e fica como está. Um detalhe que vale para vários elementos (P1=P4, pavimento
repetido) só muda se todos mudaram igual.

TK.4d: vêm também a outra forma e o outro comprimento (D-3651), os estribos em mais de uma faixa (D-3652) e as armaduras feitas no Tekla, como
posições novas do detalhe (D-3653, `armaduras_novas`).
"""
from __future__ import annotations

import copy
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace

from estructo.colisao.armadura_tekla import assinatura, como_veio, feitas_no_tekla, partes, renumerada, so_estendida, vindas_do_tekla
from estructo.desenho import comandos_documento as cd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import posicao_forma as fx
from estructo.desenho import posicao_inteira as pi
from estructo.desenho.forma_no_desenho import no_desenho
from estructo.desenho.verificacao import estado_apos_edicao
from estructo.modelo import comandos as cmd
from estructo.tekla import armaduras_novas
from estructo.tekla.armaduras import _limpos, _numero, armaduras_do_edificio, armaduras_para_tekla, barras_do_grupo, base_do_grupo, centro_e_comprimento
from estructo.tekla.vinculo import chave_da_peca, identificar

TOL = 3.0                 # mm: o que o Tekla e o arredondamento mudam sozinhos
CANTO = 25.0              # mm: do vértice de uma barra ao eixo da outra
LIMITE = 10.0             # mm: a ponta da faixa andou
PARECIDOS = 0.5           # cm: os espaçamentos do estribo e do grampo da mesma faixa
IRREGULAR = 0.10          # até onde os vãos de uma faixa são um espaçamento só


class SoParte(cd.ComandoRecusado):
    """As barras da posição não mudaram todas do mesmo jeito: a parte que mudou pode virar posição nova (`partes`)."""


@dataclass
class Volta:
    documentos: list = field(default_factory=list)          # cmd.Entrada
    linhas: list[tuple[str, str]] = field(default_factory=list)
    conflitos: int = 0
    renumerados: set = field(default_factory=set)           # plantas de laje com outros números que os do Tekla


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
        return math.dist(self.centro, b.centro) <= tol and abs(self.comprimento - b.comprimento) <= 3 * tol and self._mesmo_caminho(b)

    def _mesmo_caminho(self, b: _Barra) -> bool:
        """Cada vértice de uma perto da outra: a aba virada para o outro lado quase não muda o centro."""
        folga = CANTO + 2 * max(self.bitola, b.bitola)          # o canto vivo daqui contra o arredondado de lá
        return all(any(_ate_o_trecho(v, p, q) <= folga for p, q in zip(caminho, caminho[1:]))
                   for pontos, caminho in ((self.pontos, b.pontos), (b.pontos, self.pontos)) for v in pontos)


def _ate_o_trecho(v, p, q) -> float:
    u = [y - x for x, y in zip(p, q)]
    d2 = sum(c * c for c in u)
    t = min(max(sum((z - x) * c for x, z, c in zip(p, v, u)) / d2, 0.0), 1.0) if d2 > 0 else 0.0
    return math.dist(v, [x + t * c for x, c in zip(p, u)])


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
        _d, perto = arvore.query(b.centro, k=min(12, len(minhas)))
        k = next((k for k in ([perto] if isinstance(perto, int) or not hasattr(perto, "__len__") else perto) if k in livres and minhas[k].igual(b)), None)
        if k is None:
            return False
        livres.discard(k)
    return True


def _mesma_armadura(minhas: list[_Barra], la: list[_Barra], nomes: bool = True) -> bool:
    """`nomes`: também com o mesmo número de posição."""
    por = defaultdict(lambda: ([], []))
    for k, lista in enumerate((minhas, la)):
        for b in lista:
            por[b.nome if nomes else "", b.aco, round(b.bitola, 1)][k].append(b)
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
    if len({r["base"] for r in rebars}) < len(rebars):      # uma foi repartida e outra pode ter sido apagada: a conta fecha por acaso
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
    lidas, vao, ficam = por_peca(armaduras, lido, conhecidas), [], defaultdict(lambda: ([], [], []))
    for a in armaduras:
        rebars = lidas.get(a["id"], ([],))[0]
        if not rebars or not mudou_no_tekla(a, rebars) or _mesma_armadura(_minhas(a), _lidas(rebars), nomes=False):
            vao.append(a)
        elif substituir:
            vao.append({**a, "refazer": True})
        else:
            q = ficam[chave_da_peca(a["id"])[:2]]
            q[0].append(a["nome"])
            q[1].extend(_minhas(a))
            q[2].extend(_lidas(rebars))
    # a que só passou para outra peça do mesmo elemento está igual: não há o que trazer
    ficam = {n for nomes, minhas, la in ficam.values() if not _mesma_armadura(minhas, la) for n in nomes}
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
    from estructo.tekla import barras_da_laje
    volta, da_peca = Volta(), defaultdict(lambda: ([], []))
    for r in lido.get("armaduras", ()):
        da_peca[r["peca"]][0 if r.get("id") else 1].append(r)
    if not da_peca or not edificio.documentos:
        return volta
    if not any(feitas for _n, feitas in da_peca.values()) and not armaduras_novas.ha(edificio) and not any(
            nossas and (not all(r.get("base") for r in nossas) or _outras_que_as_enviadas(nossas)) for nossas, _f in da_peca.values()):
        return volta                                        # todas como foram enviadas: não é preciso pôr as daqui no lugar para comparar
    donos, origem = [], {}
    todas, _ = armaduras_do_edificio(edificio, donos)
    de_quem = _donos(donos, len(todas))
    por, mudadas = defaultdict(lambda: defaultdict(_Lugar)), set()
    de_la = armaduras_novas.de_la(edificio, todas, de_quem, lido, conhecidas)
    da_ponte = [k for k, b in enumerate(todas) if (de_quem[k], b.posicao) not in de_la]
    barras, do_doc = [todas[k] for k in da_ponte], [de_quem[k] for k in da_ponte]
    armaduras, _ = armaduras_para_tekla(barras, sem_catalogo, catalogo, origem)
    lidas = por_peca(armaduras, lido, conhecidas)
    vieram = {d.id: {armaduras_novas.posicao(d, m) for m in (*vindas_do_tekla(d), *(m for m, v in feitas_no_tekla(d).items() if como_veio(d, m, v)))} for d in edificio.documentos}
    das_partes = {d.id: _partes_de(d) for d in edificio.documentos}
    daqui = {a["id"]: _minhas(a, origem[a["id"]]) for a in armaduras}
    casadas = barras_da_laje.casar(edificio, barras, do_doc, daqui, lidas)
    volta.linhas += dict.fromkeys(casadas.linhas)
    volta.renumerados = casadas.renumerados
    for a in armaduras:
        rebars, peca = lidas.get(a["id"], ([], {}))
        minhas = daqui[a["id"]]
        la = _com_o_nome_da_parte(_lidas(rebars), minhas, {q for m in minhas for q in das_partes[do_doc[m.indice]].items()})
        na_laje = chave_da_peca(a["id"])[0] in casadas.faces
        la = casadas.da_peca(a["id"], la)
        mudou = bool(rebars or la) and not _mesma_armadura(minhas, la)
        lado = a["id"] in casadas.mudou or bool(rebars) and mudou_no_tekla(a, rebars) if mudou else False
        aqui, intactas = (_mudadas_aqui(a, rebars), _intactas(rebars)) if mudou and rebars else (set(), set())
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
            lugar.faltam |= not rebars and not la
            if not mudou or lado is False or chave[1] in intactas and not na_laje or _mesma_armadura(p, q):
                lugar.la += p
                continue
            lugar.la += q
            mudadas.add(chave)
            lugar.conflito |= (chave[1] in aqui or chave[1] in das_partes[chave[0]]) and chave[1] not in vieram[chave[0]] or chave in casadas.conflitos
            lugar.peca_mudou |= _peca_mudou(peca)
        if novas:
            volta.linhas.append(("Só no Tekla", f"{a['nome']}: armaduras {', '.join(sorted(novas))}, com o nome de nenhuma posição do detalhe daqui"))
    # a barra que mudou de peça no mesmo elemento está igual no lugar todo
    mudadas = {c for c in mudadas if any(q.faltam or not _mesma_armadura(q.minhas, q.la) for q in por[c].values())}
    # as feitas lá e já trazidas são comparadas com as que estão no detalhe; as outras são posições novas, depois das mudanças
    trazidas = armaduras_novas.trazidas(edificio, todas, de_quem, lido, de_la, _Lugar)
    base, docs = len(barras), {d.id: d for d in edificio.documentos}
    for chave, lugares in trazidas.items():
        v = de_la[chave]
        editada = not como_veio(docs[chave[0]], _numero_da(chave[1]), v)
        if editada and all(_mesma_armadura([replace(m, bitola=round(v["bitola"], 1), aco=_classe(v["aco"])) for m in q.minhas], q.la) for q in lugares.values()):
            volta.linhas.append(("Confira", f"Armadura de {_nome_curto(docs[chave[0]], chave[1])}: feita no Tekla e editada aqui depois; lá continua como "
                                            "estava, e o 3D segue a quantidade e o lugar de lá. Mude no Tekla também"))
            continue
        for onde, lugar in lugares.items():
            por[chave][onde] = lugar
            for q in lugar.minhas:
                q.indice += base
            if not _mesma_armadura(lugar.minhas, lugar.la):
                mudadas.add(chave)
                lugar.conflito |= editada and bool(lugar.la)
    for d in edificio.documentos:                           # a parte que virou posição e depois foi editada aqui
        for m, v in partes(d).items():
            chave = d.id, armaduras_novas.posicao(d, m)
            if como_veio(d, m, v) or chave not in por or (d.aplicacao or {}).get("tipo") == "laje":      # na planta de laje, `casadas` já o disse
                continue
            if all(q.faltam or _mesma_armadura([replace(b, bitola=round(v["bitola"], 1), aco=_classe(v["aco"])) for b in q.minhas], q.la) for q in por[chave].values()):
                mudadas.discard(chave)
                volta.linhas.append(("Confira", f"Armadura de {_nome_curto(d, chave[1])}: era parte da N{v['de']} no Tekla e foi editada aqui depois; o 3D segue a "
                                                "quantidade e o lugar de lá até o envio seguinte"))
    novos = _aplicar(edificio, [*barras, *todas], por, mudadas, volta)
    armaduras_novas.acrescentar(edificio, todas, de_quem, lido, conhecidas, sem_catalogo, novos, volta)
    for ident, novo in novos.items():
        if novo != docs[ident]:
            novo.verificacao = estado_apos_edicao(novo.verificacao)
            volta.documentos.append(cmd.Entrada(ident, "DocumentoDesenho", "", antes=copy.deepcopy(docs[ident]), depois=novo))
    return volta


def _partes_de(doc) -> dict[str, str]:
    """{posição que veio de só parte das barras de outra: aquela}."""
    return {armaduras_novas.posicao(doc, m): armaduras_novas.posicao(doc, v["de"]) for m, v in partes(doc).items()}


def _com_o_nome_da_parte(la: list[_Barra], minhas: list[_Barra], partes: set[tuple[str, str]]) -> list[_Barra]:
    """As lidas, com o nome que a barra tem aqui: a que virou posição nova só muda de nome no Tekla no envio seguinte."""
    if not partes:
        return la
    nomes = defaultdict(set)
    for nova, de in partes:
        nomes[de] |= {nova, de}
    saida = []
    for b in la:
        cand = [m for m in minhas if m.nome in nomes[b.nome]] if b.nome in nomes else ()
        if cand:
            perto = min(cand, key=lambda m: (not ((m.bitola, m.aco) == (b.bitola, b.aco) and m.igual(b)), math.dist(m.centro, b.centro)))
            b = replace(b, nome=perto.nome)
        saida.append(b)
    return saida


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


def _aplicar(edificio, barras, por, mudadas, volta: Volta) -> dict:
    """{id: detalhe com o que veio}."""
    from estructo.tekla import faixas_da_laje
    from estructo.tekla.partes import separar
    docs, novos = {d.id: d for d in edificio.documentos}, {}
    comuns: dict = {}                                       # posições de uma chamada só, que precisam mudar juntas

    def copias(ident):
        return [copy.deepcopy(novos.get(d.id) or d) for d in _familia(edificio, docs[ident])]

    def mudar(ident, lugares: dict, mudanca) -> tuple[list, list, list]:
        """(os desenhos mudados, o que conferir, as partes que viraram posição); `mudanca` None: só parte das barras mudou."""
        notas: list = []
        if mudanca is not None:
            familia = copias(ident)
            try:
                _no_documento(familia, barras, lugares, mudanca, notas)
                return familia, notas, []
            except SoParte as motivo:
                inteira = motivo
        else:
            inteira = None
        familia, notas = copias(ident), []
        try:
            return familia, notas, separar(familia, barras, lugares, notas)
        except SoParte as motivo:
            raise cd.ComandoRecusado(str(inteira or motivo)) from None

    def veio(onde, lugares, notas, feitas):
        _veio(volta, onde, lugares, feitas)
        volta.linhas.extend(("Confira", f"Armadura de {onde}: {q}") for q in dict.fromkeys(notas))
    for chave in sorted(mudadas, key=lambda c: (docs[c[0]].nome, _numero_da(c[1]))):
        ident, nome = chave
        lugares = list(por[chave].values())
        onde = _nome_curto(docs[ident], nome)
        if any(q.conflito for q in lugares):
            volta.conflitos += 1
            volta.linhas.append(("Conflito", f"Armadura de {onde}: mudou no Tekla ({_descricao(lugares)}) e o detalhe também mudou aqui depois do envio; "
                                             "fica a do Estructo"))
            continue
        mudanca = None
        try:
            if any(q.peca_mudou for q in lugares):
                raise cd.ComandoRecusado("a peça também mudou no Tekla; traga a peça, processe e refaça o detalhe")
            if (docs[ident].aplicacao or {}).get("tipo") == "laje" and not so_estendida(docs[ident], _numero_da(nome)):
                if not re.match(r"N\d+ ", nome):
                    raise cd.ComandoRecusado("a tela e as vigotas saem do cálculo da laje; mude no detalhe")
                if ident in volta.renumerados:
                    raise cd.ComandoRecusado("o detalhe foi renumerado depois do envio; envie de novo ao Tekla ou mude no detalhe")
                familia = copias(ident)
                linhas = faixas_da_laje.mudar(familia[0], docs[ident], barras, _numero_da(nome), lugares)
                novos[ident] = familia[0]
                volta.linhas += [(q, f"Armadura de {onde}: {texto}") for q, texto in linhas]
                continue
            if (docs[ident].aplicacao or {}).get("tipo") == "laje":
                familia = copias(ident)
                _na_laje(familia[0], barras, _numero_da(nome), lugares)
                novos[ident] = familia[0]
                veio(onde, lugares, [], [])
                continue
            if not re.fullmatch(r"N\d+", nome):
                raise cd.ComandoRecusado("o detalhe é de um tipo de estaca; mude no detalhe")
            if renumerada(docs[ident], int(nome[1:])):
                raise cd.ComandoRecusado("o detalhe foi renumerado depois de receber barras do Tekla; mude no detalhe")
            try:
                mudanca = _mudanca(lugares)
            except SoParte:
                pass
            familia, notas, feitas = mudar(ident, {int(nome[1:]): lugares}, mudanca)
        except pi.ChamadaComum as comum:
            marcas = frozenset({int(nome[1:])} | comum.outras)
            comuns.setdefault((ident, marcas, mudanca[:2] if mudanca else None), []).append((onde, lugares, str(comum)))
            continue
        except (cd.ComandoRecusado, ValueError) as motivo:
            volta.linhas.append(_nao_veio(onde, lugares, str(motivo)))
            continue
        novos.update({d.id: d for d in familia})
        veio(onde, lugares, notas, feitas)
    for (ident, marcas, mudanca), vindas in comuns.items():
        try:
            if len(vindas) != len(marcas):
                raise cd.ComandoRecusado(vindas[0][2])
            familia, notas, feitas = mudar(ident, {int(onde.rpartition(" N")[2]): lugares for onde, lugares, _m in vindas}, (*mudanca, None) if mudanca else None)
        except (cd.ComandoRecusado, ValueError) as motivo:
            volta.linhas += [_nao_veio(onde, lugares, str(motivo)) for onde, lugares, _m in vindas]
            continue
        novos.update({d.id: d for d in familia})
        for onde, lugares, _m in vindas:
            veio(onde, lugares, notas, [p for p in feitas if onde.endswith(f" N{p.marca}")])
            notas = []
    return novos


def _nome_curto(doc, nome: str) -> str:
    """O detalhe e a posição; a planta da laje já diz no nome se é a positiva ou a negativa."""
    return f"{doc.nome.split(' Lance')[0]} {nome.split(' ')[0] if (doc.aplicacao or {}).get('tipo') == 'laje' else nome}"


def _na_laje(doc, barras, marca: int, lugares: list[_Lugar]) -> None:
    """A posição que veio do Tekla para a planta da laje mudou lá outra vez."""
    if any(q.faltam or not q.la for q in lugares):
        raise cd.ComandoRecusado("apague a posição no detalhe se for o caso")
    locais = _locais(doc)
    antes, agora, _s = _no_detalhe(locais, barras, lugares[0])
    armaduras_novas.mesma_face(doc, marca, antes[0], agora[0])
    aqui = [agora, *(_no_detalhe(locais, barras, q)[1] for q in lugares[1:])]
    if any(not _pares(aqui[0], q) for q in aqui[1:]):
        raise _diferentes(lugares)
    if len({(b.bitola, b.aco) for b in aqui[0]}) > 1 or any(not armaduras_novas.mesma_forma(aqui[0][0], b) for b in aqui[0]):
        raise cd.ComandoRecusado("as barras não mudaram todas igual no Tekla")
    armaduras_novas.refazer_na_planta(doc, marca, aqui[0], aqui[0][0].bitola, f"{aqui[0][0].aco}A")


def _nao_veio(onde: str, lugares, motivo: str) -> tuple[str, str]:
    return "Não veio", f"Armadura de {onde}: {_descricao(lugares)}. {motivo[:1].upper()}{motivo[1:]}"


def _veio(volta: Volta, onde: str, lugares, feitas=()) -> None:
    for p in feitas:
        if p.nova == p.marca:
            volta.linhas.append(("Muda", f"Armadura de {onde}: as outras {p.barras} barras mudaram ({p.texto})"))
            continue
        volta.linhas.append(("Muda", f"Armadura de {onde}: {p.barras} de {len(lugares[0].la)} barras mudaram ({p.texto}) e são agora a N{p.nova}"))
    if feitas and len(lugares[0].la) != len(lugares[0].minhas):
        volta.linhas.append(("Muda", f"Armadura de {onde}: {len(lugares[0].minhas)} → {len(lugares[0].la)} barras no total, com as que mudaram de número"))
    if not feitas:
        volta.linhas.append(("Muda", f"Armadura de {onde}: {_descricao(lugares)}"))
    a, b = (sum(q.bitola ** 2 for q in lista) for lista in (lugares[0].minhas, lugares[0].la))
    if b < 0.999 * a:
        volta.linhas.append(("Confira", f"Armadura de {onde}: a área de aço diminuiu {round(100 * (1 - b / a))} %; confira com a calculada no detalhe"))
    a, b = (max((q.comprimento for q in lista), default=0.0) for lista in (lugares[0].minhas, lugares[0].la))
    if abs(b - a) > 10.0:
        volta.linhas.append(("Confira", f"Armadura de {onde}: a barra ficou {round(abs(b - a) / 10)} cm mais {'longa; confira o cobrimento nas pontas' if b > a else 'curta; confira a ancoragem e as emendas'}"))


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
        return f"{len(x)} barra{'s' if len(x) > 1 else ''}" + (f" c/{round(_media(x) / 10, 1):g}".replace(".", ",") if s and s[1] - s[0] <= 2 * IRREGULAR * s[1] else "")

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
    s = _na_fila(lista) or [0.0]
    return (s[-1] - s[0]) / max(len(s) - 1, 1)


def _mudanca(lugares: list[_Lugar]) -> tuple:
    """(bitola, aço, as barras também mudaram de lugar, de forma ou de quantidade), igual em todos os lugares."""
    vistas = set()
    for q in lugares:
        if q.faltam:
            raise cd.ComandoRecusado("o detalhe vale para mais de um elemento, e nem todos têm as armaduras no Tekla")
        if not q.la:
            raise cd.ComandoRecusado("apague a posição no detalhe se for o caso")
        tipos = {(b.bitola, b.aco) for b in q.la}
        if len(tipos) > 1:
            raise SoParte("só parte das barras mudou de bitola; crie uma posição nova no detalhe")
        vistas.add((*tipos.pop(), not _pares(q.minhas, q.la)))
    if len(vistas) > 1:
        raise _diferentes(lugares)
    return vistas.pop()


def _diferentes(lugares: list[_Lugar]) -> cd.ComandoRecusado:
    nomes = ", ".join(sorted({n for q in lugares for n in q.nomes if not _mesma_armadura(q.minhas, q.la)}))
    return cd.ComandoRecusado(f"o detalhe vale para mais de um lugar, e a mudança ({nomes}) não está igual em todos")


def _forma(b: _Barra) -> list:
    return [tuple(c - d for c, d in zip(p, b.centro)) for p in b.pontos]


def _formas_da(b: _Barra) -> tuple:
    f = _forma(b)
    return f, f[::-1]


def _formas_de(barras) -> list:
    """As formas diferentes, sem olhar o lugar."""
    return list({tuple(round(c) for q in f for c in q): f for f in map(_forma, barras)}.values())


def _tem_a_forma(b: _Barra, formas: list, tol: float) -> bool:
    return any(len(f) == len(g) and all(math.dist(u, v) <= tol for u, v in zip(f, g)) for f in formas for g in _formas_da(b))


def _no_documento(familia: list, barras, lugares: dict[int, list[_Lugar]], mudanca: tuple, notas: list[str], locais: dict | None = None) -> None:
    """A mudança em cada desenho do detalhe; `lugares` tem mais de uma posição só quando elas dividem a chamada. `notas`: recebe o que conferir."""
    doc = familia[0]
    bitola, classe, _g = mudanca
    aco, marcas = f"{classe}A", set(lugares)
    eixos = {}
    for marca, vistos in lugares.items():
        if all(_pares(q.minhas, q.la) for q in vistos):
            continue
        locais = locais or _locais(doc)
        aqui = [_no_detalhe(locais, barras, q) for q in vistos]
        if any(not _pares(aqui[0][1], q[1]) for q in aqui[1:]):
            raise _diferentes(vistos)
        eixos[marca] = aqui[0]
        if sum(fdz.quantidade_total(o.ferro) for o in _ferros(familia, marca)) != len(vistos[0].minhas):
            raise cd.ComandoRecusado("o desenho tem outra quantidade de barras nesta posição; refaça o detalhe")
    textos = [fx.textos_de(d) for d in familia]
    velha = {(b.bitola, b.aco) for vistos in lugares.values() for b in vistos[0].minhas}
    if velha != {(bitola, classe)}:
        if len({b for b, _a in velha}) > 1:
            raise cd.ComandoRecusado("a posição tem mais de uma bitola no detalhe")
        if not any([pi.trocar_bitola(d, marcas, next(iter(velha))[0], bitola, aco) for d in familia]):
            raise cd.ComandoRecusado("a posição não está no desenho; refaça o detalhe")
    comuns, trechos = {}, {}
    levadas: dict = {}
    for marca, (minhas, la, _saida) in eixos.items():
        outra_forma = _trocar_forma(familia, marca, minhas, la)
        for ident, texto in _trocar_faixas(familia, marca, minhas, la, marcas, outra_forma, notas, levadas).items():
            comuns.setdefault(ident, []).append(texto)
    if levadas:
        raise _levadas_juntas(familia, marcas, levadas)
    if len(marcas) > 1:
        for d in familia:
            trechos.update(fx.chamadas_do_trecho_comum(d, marcas))
    comuns = {**{k: _chamada_comum(t[0], t[-1]) for k, t in comuns.items() if k not in trechos}, **trechos}
    for o in (o for d in familia for o in d.objetos if o.id in comuns):
        o.anotacao.texto = comuns[o.id]
    for d, antes in zip(familia, textos):
        fx.abrir_linhas(d, antes, trechos)
    guardadas, atuais = dict(doc.armadura_tekla or {}), {**partes(doc), **feitas_no_tekla(doc)}
    for marca in marcas:
        chave = next((k for k, v in guardadas.items() if v is atuais.get(marca)), str(marca))
        antes = guardadas.get(chave, {})
        eixo = eixos[marca][2] if marca in eixos else antes.get("barras")
        if marca in eixos and "ferro" in antes:             # não há barra modelo no detalhe: cada uma com o seu nome
            eixo = [[f"tk-{antes['ferro']}-{k}", p] for k, (_m, p) in enumerate(eixo)]
        guardadas[chave] = {**{k: antes[k] for k in ("ferro", "guids", "elemento", "de", "ids") if k in antes}, "assinatura": assinatura(doc, marca), "bitola": bitola, "aco": aco,
                            **({"barras": eixo} if eixo else {})}
    doc.armadura_tekla = guardadas


def _chamada_comum(a: str, b: str) -> str:
    """A chamada de duas posições: a mesma, ou com o menor espaçamento, se eles diferem no arredondamento (no Tekla cada grupo tem a extensão dele)."""
    if a == b:
        return a
    s = [pi._ESPACO.search(t) for t in (a, b)]
    if all(s) and pi._ESPACO.sub("", a) == pi._ESPACO.sub("", b):
        va, vb = (float(m.group(2).replace(",", ".")) for m in s)
        if abs(va - vb) <= PARECIDOS:
            return a if va < vb else b
    raise cd.ComandoRecusado("a chamada no desenho é comum a mais de uma posição, e elas não mudaram igual")


def _ferros(familia: list, marca: int) -> list:
    return [o for d in familia for o in pi.ferros_da_posicao(d, marca) if not o.ferro.vinculo]


def _trocar_forma(familia: list, marca: int, minhas: list[_Barra], la: list[_Barra]) -> bool:
    """A forma nova em cada ferro desenhado da posição. False se todas as barras têm uma das formas de antes."""
    pares = {}
    for b in la:
        m = min(minhas, key=lambda q: math.dist(q.centro, b.centro))
        chave = tuple(tuple(round(c) for q in _forma(x) for c in q) for x in (m, b))
        pares.setdefault(chave, (m, b))
    tol = TOL + max(b.bitola for b in (*minhas, *la)) / 2
    formas = _formas_de(m for m, _b in pares.values())
    outras = [not _tem_a_forma(b, formas, tol) for _m, b in pares.values()]
    if not any(outras):
        return False
    if not all(outras):
        raise SoParte("só parte das barras mudou de forma ou de comprimento; crie uma posição nova no detalhe")
    if so_estendida(familia[0], marca):
        if not all(armaduras_novas.mesma_forma(la[0], b) for b in la):
            raise cd.ComandoRecusado("as barras não mudaram todas igual no Tekla")
        fx.redesenhar(familia[0], marca, armaduras_novas.estendida(la[0].pontos), armaduras_novas.e_estribo(la[0].pontos))
        return True
    for d in familia:
        for o in [q for q in pi.ferros_da_posicao(d, marca) if not q.ferro.vinculo]:
            if fdz.e_estribo(o.ferro):
                raise cd.ComandoRecusado("a forma do estribo sai das medidas da peça; mude no detalhe")
            vistas = [no_desenho(m.pontos, b.pontos, o.ferro.pontos, float(o.ferro.ampliacao or 1.0)) for m, b in pares.values()]
            pontos, i = vistas[0]
            if any(j != i or len(p) != len(pontos) or any(math.dist(u, v) * 1000.0 > 2 * TOL for u, v in zip(p, pontos)) for p, j in vistas[1:]):
                raise SoParte("as barras da posição não mudaram todas igual; crie uma posição nova no detalhe")
            fx.trocar_forma(d, o.id, pontos, i)
    return True


def _levadas_juntas(familia: list, marcas: set[int], levadas: dict) -> cd.ComandoRecusado:
    """A faixa de outra posição, na mesma linha, andaria com a que mudou: as duas têm de vir juntas."""
    outras = {f"N{o.ferro.marca}" for d in familia for o in d.objetos if o.id in levadas} - {f"N{m}" for m in marcas}
    return pi.ChamadaComum(f"N{min(marcas)}", outras) if outras else cd.ComandoRecusado(fx.DIFERENTES)


def _trocar_faixas(familia: list, marca: int, minhas: list[_Barra], la: list[_Barra], juntas: set[int], outra_forma: bool, notas: list[str],
                   levadas: dict) -> dict[str, str]:
    """A quantidade, o espaçamento e os limites de cada faixa da posição. As barras são repartidas pelas faixas na ordem em que elas se seguem."""
    ferros = _ferros(familia, marca)
    if len(ferros) == 1 and so_estendida(familia[0], marca):            # sem faixa no desenho: a quantidade e o espaçamento estão na chamada
        f = ferros[0].ferro
        f.quantidade, f.espacamento_chamada = len(la), _passo_unico(la)
        return {}
    aqui, agora = _na_fila(minhas), _na_fila(la, minhas)
    if outra_forma and len(la) == len(minhas) and (aqui is None or agora is None or all(abs(a - b) <= 2 * TOL for a, b in zip(aqui, agora))):
        return {}
    if aqui is None or agora is None:
        raise SoParte("as barras não estão numa fila de espaçamento igual")
    fila = fx.faixas_em_fila(ferros)
    limites, k = [], 0
    for o in fila:
        n = fdz.quantidade_total(o.ferro)
        limites.append((aqui[k], aqui[k + n - 1], n))
        k += n
    trechos = _repartidas(agora, limites)
    aberto = 2 * max((q - p for p, q in zip(aqui, aqui[1:])), default=math.inf)     # mais que isto não é espaçamento: faltam barras
    if len(fila) > 1 and not all(map(_regular, trechos)):
        trechos = _outros_limites(agora, limites, aberto) or trechos
    if len(fila) > 1 and any(q - p > aberto for t in trechos for p, q in zip(t, t[1:])):
        raise cd.ComandoRecusado("uma das faixas ficou quase sem barras; mude as faixas no detalhe")
    if not all(map(_regular, trechos)):
        raise SoParte("as barras não estão numa fila de espaçamento igual" if len(fila) == 1 else
                      "numa das faixas as barras não ficaram com um espaçamento só; mude as faixas no detalhe")
    andam = _limites_que_andam(fila, limites, trechos, aberto)
    novas = {}
    for o, (a, b, n), t in zip(fila, limites, trechos):
        s0, s1 = (b - a) / (n - 1) if n > 1 else 0.0, (t[-1] - t[0]) / (len(t) - 1)
        igual = n > 1 and abs(s1 - s0) <= TOL
        if len(fila) > 1 and igual and len(t) == n and o.id not in andam:
            continue
        # com o mesmo espaçamento, fica o nominal do desenho
        novas[o.id] = len(t), float(fdz.faixa_de(o.ferro).espacamento) if igual else round(s1 / 1000.0, 3)
    for o, p, t, r in zip(fila, fila[1:], trechos, trechos[1:]):
        if r[0] - t[-1] > aberto:
            notas.append(f"há um trecho de {round((r[0] - t[-1]) / 10)} cm sem barras entre duas faixas; confira")
        elif o.id in andam and andam[o.id][1] and p.id in andam:
            d = math.dist(*o.ferro.faixa[:2])
            notas.append(f"o limite entre as faixas mudou de lugar ({round(100 * d)} → {round(100 * (d + andam[o.id][1] - andam[o.id][0]))} cm na faixa que acaba nele); "
                         "confira o trecho que ficou com menos aço")
    if len(fila) == 1 and len(juntas) == 1:
        d = next(d for d in familia if any(q is fila[0] for q in d.objetos))
        (n, s), = novas.values()
        pi.trocar_distribuicao(d, marca, n, s, andam.get(fila[0].id, (0.0, 0.0)), levadas)
        return {}
    comuns = {}
    for d in familia:
        daqui = {o.id: novas[o.id] for o in d.objetos if o.id in novas}
        if daqui:
            comuns.update(fx.trocar_faixas(d, marca, daqui, juntas, {i: p for i, p in andam.items() if i in daqui}, levadas))
    return comuns


def _regular(t: list[float]) -> bool:
    """As barras, em mm e em ordem, com um espaçamento só."""
    vaos = [q - p for p, q in zip(t, t[1:])]
    return bool(vaos) and max(vaos) > TOL and max(vaos) - min(vaos) <= 2 * IRREGULAR * max(vaos)


def _outros_limites(agora: list[float], limites: list[tuple], aberto: float) -> list[list[float]] | None:
    """As barras repartidas em faixas regulares, com os limites noutro lugar: os mais regulares e, entre eles, os mais perto dos de antes."""
    n, m = len(agora), len(limites)
    meios = [(b + a) / 2 for (_a, b, _n), (a, _b, _m) in zip(limites, limites[1:])]
    custo = {0: (0.0, ())}                                  # {barras já repartidas: (custo, onde cada faixa acabou)}
    for f in range(m):
        novo: dict = {}
        for i, (c, cortes) in custo.items():
            menor, maior = math.inf, 0.0
            for j in range(i + 2, n + 1):
                v = agora[j - 1] - agora[j - 2]
                menor, maior = min(menor, v), max(maior, v)
                if maior - menor > 2 * IRREGULAR * maior or maior > aberto:
                    break
                if maior <= TOL:                            # onde uma faixa acaba no estribo em que a outra começa
                    continue
                if f == m - 1 and j < n or j < n and agora[j] - agora[j - 1] > aberto:
                    continue
                fora = abs((agora[j - 1] + agora[j]) / 2 - meios[f]) if j < n else 0.0
                total = c + 1000.0 * (maior - menor) / maior + 0.01 * fora
                if j not in novo or total < novo[j][0]:
                    novo[j] = total, (*cortes, j)
        custo = novo
    if n not in custo:
        return None
    cortes = (0, *custo[n][1])
    return [agora[i:j] for i, j in zip(cortes, cortes[1:])]


def _limites_que_andam(fila: list, limites: list[tuple], trechos: list[list[float]], aberto: float) -> dict[str, tuple[float, float]]:
    """{ferro: quanto cada ponta da faixa dele anda, em m}. As faixas que se tocam no desenho continuam se tocando,
    se não ficou entre elas um trecho sem barras."""
    pontas = [[t[0] - a, t[-1] - b] for (a, b, _n), t in zip(limites, trechos)]
    for k, (o, p) in enumerate(zip(fila, fila[1:])):
        if min(math.dist(x, y) for x in o.ferro.faixa[:2] for y in p.ferro.faixa[:2]) < 1e-6 and trechos[k + 1][0] - trechos[k][-1] <= aberto:
            pontas[k][1] = pontas[k + 1][0] = (pontas[k][1] + pontas[k + 1][0]) / 2
    andam = [tuple(round(v / 1000.0, 4) if abs(v) > LIMITE else 0.0 for v in p) for p in pontas]
    return {o.id: p for o, p in zip(fila, andam) if any(p)}


def _repartidas(agora: list[float], limites: list[tuple]) -> list[list[float]]:
    """As barras de cada faixa. Onde uma acaba no estribo em que a outra começa, o repetido é da outra."""
    saida, resto = [], list(agora)
    for (_a, fim, _n), (ini, _b, _m) in zip(limites, limites[1:]):
        k = sum(v <= (fim + ini) / 2 + TOL for v in resto)
        if ini - fim <= TOL and k > 1 and resto[k - 1] - resto[k - 2] <= TOL:
            k -= 1
        saida.append(resto[:k])
        resto = resto[k:]
    return [*saida, resto]


def _na_fila(lista: list[_Barra], referencia: list[_Barra] | None = None) -> list[float] | None:
    """Onde cada barra está, em mm e em ordem, na reta das barras `referencia`; None se não estão numa reta paralela a ela."""
    reta = _reta(referencia or lista)
    if reta is None:
        return None
    s, lado = [], None
    for q in lista:
        t, r = reta(q)
        lado = lado or r
        if math.dist(r, lado) > 4 * TOL:
            return None
        s.append(t)
    return sorted(s)


def _onde_na_fila(lista: list[_Barra], referencia: list[_Barra]) -> list[float]:
    """Como `_na_fila`, na ordem da lista e sem olhar o desvio: a barra que mudou de forma tem o centro fora da reta."""
    reta = _reta(referencia)
    return [reta(q)[0] if reta else 0.0 for q in lista]


def _reta(ref: list[_Barra]):
    """A função que dá (a posição ao longo da reta das barras, o desvio dela); None se elas estão todas no mesmo lugar."""
    a = min(ref, key=lambda b: b.centro).centro
    b = max(ref, key=lambda q: math.dist(q.centro, a)).centro
    d = math.dist(a, b)
    if d < 1.0:
        return None
    u = [(q - p) / d for p, q in zip(a, b)]
    if u[max(range(3), key=lambda k: abs(u[k]))] < 0:
        u = [-c for c in u]

    def onde(q):
        v = [y - x for x, y in zip(a, q.centro)]
        t = sum(x * y for x, y in zip(u, v))
        return t, [x - t * c for x, c in zip(v, u)]
    return onde


def _passo_unico(lista: list[_Barra]) -> float | None:
    """O espaçamento, em m, das barras em fila regular."""
    s = _espacamento(lista)
    return round(_media(lista) / 1000.0, 3) if s and s[1] - s[0] <= 2 * IRREGULAR * s[1] else None


def _onde(b) -> tuple[str, str]:
    """O lugar do detalhe em que a barra está: o elemento e o pavimento, ou a ocorrência dele (`BarraIFC.chave`)."""
    return b.elemento_id, b.chave.split(":")[0]


def _modelo(b, locais: dict) -> str | None:
    """A barra do detalhe de onde esta saiu: o fim da `chave`, depois do lugar."""
    partes = b.chave.split(":")
    return next((q for q in (":".join(partes[k:]) for k in range(1, len(partes))) if q in locais), None)


def _locais(doc) -> dict:
    from estructo.colisao.colocacao import do_documento
    return {b.id: b for b in do_documento(doc).barras}


def _para_o_detalhe(locais: dict, daqui: list):
    """A função que leva um ponto do edifício (m) ao sistema do detalhe: o giro e o passo que levam o detalhe ao lugar das barras `daqui`, desfeitos."""
    return _giro_e_passo(_pares_do_detalhe(locais, daqui))


def _para_o_edificio(locais: dict, daqui: list):
    """A função contrária."""
    return _giro_e_passo([(q, p) for p, q in _pares_do_detalhe(locais, daqui)])


def _pares_do_detalhe(locais: dict, daqui: list) -> list[tuple]:
    pares = []
    for b in daqui:
        modelo = locais.get(_modelo(b, locais))
        if modelo is None or len(b.pontos) - len(modelo.pontos) not in (0, 1):
            raise cd.ComandoRecusado("a armadura deste detalhe segue uma peça quebrada em planta; mude no detalhe")
        pares += zip(modelo.pontos, b.pontos)
    return pares


def _giro_e_passo(pares: list[tuple]):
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
    return local


def _no_sistema(b: _Barra, local) -> _Barra:
    return replace(b, pontos=[tuple(1000.0 * c for c in local([v / 1000.0 for v in q])) for q in b.pontos])


def _no_detalhe(locais: dict, barras, lugar: _Lugar) -> tuple[list, list, list]:
    """No sistema do detalhe: as barras daqui, as lidas (mm) e, para guardar, [[barra modelo do detalhe, eixo em m]] das lidas."""
    local = _para_o_detalhe(locais, [barras[m.indice] for m in lugar.minhas])
    minhas, la = ([_no_sistema(b, local) for b in lista] for lista in (lugar.minhas, lugar.la))
    saida = []
    for b, q in zip(lugar.la, la):
        perto = min(lugar.minhas, key=lambda m: math.dist(m.centro, b.centro))
        saida.append([_modelo(barras[perto.indice], locais), [[c / 1000.0 for c in p] for p in q.pontos]])
    return minhas, la, saida
