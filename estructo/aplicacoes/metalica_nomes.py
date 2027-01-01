"""O nome fixo dos detalhes típicos da estrutura metálica (AS.2b): «DET. 03» dos nós, «BASE 01» e «DETALHE 01» das torres. Sem Qt.

Quem diz quais nós são o mesmo continua sendo a geometria (`metalica_nos`, D-3240). Depois de «Numerar», o grupo fica com o número que a maioria
dos nós dele tinha; o grupo novo leva o próximo número livre, e número já usado não volta (D-3493). Sem numeração guardada, nada muda.

AS.2c: as espessuras das chapas vão na ficha da marca guardada, com folga (D-3495); o nó que ganha ou perde uma peça segue com o número (D-3496).
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from estructo.aco import numeracao as nu
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_nos as mn
from estructo.modelo import marcas_fixas as mf

NOMES = {mf.NO: mn.PREFIXO, mf.BASE: "BASE ", mf.TORRE: "DETALHE "}


def _das_pecas(pecas) -> str:
    return "+".join(p.elemento_id or next(iter(p.elementos), "") for p in pecas)


def _lugares(itens) -> list[str]:
    """[«id+id+id»] de cada item, na ordem dada; o segundo encontro das mesmas peças leva «#2», contado de baixo para cima."""
    vezes: Counter = Counter()
    saida = {}
    for k, (chave, ponto) in sorted(enumerate(itens), key=lambda i: (i[1][0], [round(float(c), -1) for c in reversed(i[1][1])])):
        vezes[chave] += 1
        saida[k] = chave + (f"{mf.SEPARADOR}{vezes[chave]}" if vezes[chave] > 1 else "")
    return [saida[k] for k in range(len(itens))]


def _do_no(n) -> str:
    # o calço do meio do X nasce em cada montagem, com outro id: o lugar é o das barras que ele une (MET.22b2)
    solto = n.tipo == mc.CRUZAMENTO and not n.em_tubo
    return "+".join(sorted(_das_pecas([p]) for p in (*(() if solto or any(v is n.apoio for v in n.vigas) else (n.apoio,)), *n.vigas)))


@dataclass
class Grupo:
    """Os nós, a base ou a torre de um número."""
    classe: str
    objeto: object
    lugares: list[str]
    forma: str
    numero: int = 0
    novo: bool = False
    mudou: bool = False
    ficha: dict = field(default_factory=dict)
    fixa: mf.MarcaFixa | None = None          # a guardada com este número
    mudanca: str = ""                         # o que mudou nas chapas

    @property
    def nome(self) -> str:
        return f"{NOMES[self.classe]}{self.numero:02d}"


@dataclass
class Nomes:
    grupos: list[Grupo] = field(default_factory=list)
    numerada: bool = False
    passaram: list[tuple[str, str, int]] = field(default_factory=list)      # (nome que tinham, nome de agora, quantos), os que ficaram iguais a outro
    faltam: bool = False             # as peças têm marca guardada, os detalhes típicos ainda não

    @property
    def mudados(self) -> list[str]:
        """«DET. 03 (chapa de 9,5 mm para 12,5 mm)» dos que mudaram e ficaram com o nome."""
        return [g.nome + (f" ({g.mudanca})" if g.mudanca else "") for g in self.grupos if g.mudou]

    @property
    def trocas(self) -> list[str]:
        return [f"{q} de {de} para {para}" for de, para, q in self.passaram]

    def avisos(self) -> list[str]:
        novos, mudados = [g.nome for g in self.grupos if g.novo], self.mudados
        if self.faltam:
            return ["os nomes dos detalhes típicos (DET., BASE) ainda são provisórios: numere de novo para guardar."]
        return [*([f"detalhes típicos que mudaram e continuam com o mesmo nome; reveja as pranchas já emitidas: {nu._lista(mudados)}."] if mudados else []),
                *([f"nós ou bases que ficaram iguais aos de outro detalhe; reveja as pranchas já emitidas: {nu._lista(self.trocas)}."] if self.passaram else []),
                *([f"detalhes típicos novos, com nome provisório até numerar de novo: {nu._lista(novos)}."] if novos else [])]


def _numero(m: mf.MarcaFixa) -> int:
    return int(m.marca.rsplit(" ", 1)[-1])


def _sem_par(chapas: list, outras: list) -> tuple[list, list]:
    """(as de `chapas` sem igual em `outras`, o que sobra de `outras`). As espessuras vêm em décimos: a de 1 1/2" ora é 37,5, ora 38,1."""
    sobram, sem = sorted(outras), []
    for aco, t in sorted(chapas):
        par = min((c for c in sobram if c[0] == aco), key=lambda c: abs(c[1] - t), default=None)
        if par is not None and abs(par[1] - t) < mn.MESMA_ESPESSURA + 0.05:
            sobram.remove(par)
        else:
            sem.append([aco, t])
    return sem, sobram


def _mudanca(antes: list, agora: list, beira_antes=(), beira_agora=()) -> str:
    """O que mudou nas chapas, [[aço, mm]]; vazio se são as mesmas. A da beira do nó só serve de par."""
    novas, sobram = _sem_par(agora, antes)
    novas, sobram = _sem_par(novas, list(beira_antes))[0], _sem_par(sobram, list(beira_agora))[0]
    if not sobram and not novas:
        return ""
    com_aco = bool(sobram and novas) and {c[0] for c in sobram} != {c[0] for c in novas}

    def texto(chapas) -> str:
        nomes = Counter(f"{t:.1f}".replace(".", ",").removesuffix(",0") + " mm" + (f" {aco}" if com_aco and aco else "") for aco, t in chapas)
        return " + ".join(f"{q}x {x}" if q > 1 else x for x, q in nomes.items())
    if not sobram or not novas:
        return f"chapa a mais: {texto(novas)}" if novas else f"chapa a menos: {texto(sobram)}"
    return f"chapa de {texto(sobram)} para {texto(novas)}"


def _confere(m: mf.MarcaFixa, g: Grupo) -> tuple[bool, str]:
    """(mesmos perfis e parafusos, o que mudou nas chapas). A obra numerada antes da AS.2c não tem ficha: só a forma se compara."""
    if not m.ficha or not g.ficha:
        return m.forma == g.forma, ""
    forma = "sem_chapas"                      # a da base, sem a espessura arredondada que a forma dela leva
    return m.ficha.get(forma, m.forma) == g.ficha.get(forma, g.forma), _mudanca(m.ficha["chapas"], g.ficha["chapas"], m.ficha.get("beira", ()), g.ficha.get("beira", ()))


def _donas(grupos: list[Grupo], guardadas: list[mf.MarcaFixa]) -> dict[str, mf.MarcaFixa]:
    """{lugar de agora: a marca que ele tinha}. O encontro que ganhou ou perdeu uma peça é o guardado que sumiu e tem mais peças em comum
    com ele: duas no nó, uma na base."""
    donas = {i: m for m in guardadas for i in m.pecas}
    aqui = {i for g in grupos for i in g.lugares}
    por_peca: dict[str, list[str]] = {}
    for i in sorted(donas.keys() - aqui):
        for peca in i.split(mf.SEPARADOR)[0].split("+"):
            por_peca.setdefault(peca, []).append(i)
    if not por_peca:
        return donas
    minimo = 2 if grupos and grupos[0].classe == mf.NO else 1
    for i in sorted(aqui - donas.keys()):
        comuns = Counter(j for peca in i.split(mf.SEPARADOR)[0].split("+") for j in por_peca.get(peca, ()))
        if comuns and max(comuns.values()) >= minimo:
            donas[i] = donas[min(comuns, key=lambda j: (-comuns[j], j))]
    return donas


def _resolver(grupos: list[Grupo], guardadas: list[mf.MarcaFixa], ocupados: set[int]) -> list[tuple[str, str, int]]:
    """Dá os números. `ocupados`: os que não se dão a grupo novo, também os de outra classe que divide a sequência.
    Devolve os lugares que passaram a um número que já era de outros (`Nomes.passaram`)."""
    donas, por_numero = _donas(grupos, guardadas), {_numero(m): m for m in guardadas}
    votos = []
    for k, g in enumerate(grupos):
        for numero, n in Counter(_numero(donas[i]) for i in g.lugares if i in donas).items():
            forma, chapas = _confere(por_numero[numero], g)
            votos.append((not forma, bool(chapas), -n, k, numero))
    dados: set[int] = set()
    for *_ordem, k, numero in sorted(votos):
        g = grupos[k]
        if not g.numero and numero not in dados:
            g.numero, g.fixa = numero, por_numero[numero]
            forma, g.mudanca = _confere(g.fixa, g)
            g.mudou = not forma or bool(g.mudanca)
            dados.add(numero)
    proximo = 1
    for g in grupos:
        if not g.numero:
            while proximo in ocupados:
                proximo += 1
            g.numero, g.novo = proximo, True
            ocupados.add(proximo)
    passaram = Counter((_numero(donas[i]), g.numero, donas[i].marca, g.nome) for g in grupos if not g.novo for i in g.lugares if i in donas)
    return [(de, para, q) for (a, b, de, para), q in sorted(passaram.items()) if a != b]


def fixar(edificio, torres: list, ligacoes: list[mn.Tipo], bases: list, do_zero: bool = False) -> Nomes:
    """Os grupos com os números deles, já escritos em `torres`, `ligacoes` (que fica na ordem dos números) e `bases`."""
    lugares = _lugares([(_do_no(n), n.ponto) for t in ligacoes for n in t.nos])
    dos_nos, k = [], 0
    for t in ligacoes:
        dos_nos.append(Grupo(mf.NO, t, lugares[k:k + len(t.nos)], nu.assinatura(mn.chave(t.nos[0])), t.numero,
                             ficha=dict(zip(("chapas", "beira"), mn.chapas(t.nos[0])))))
        k += len(t.nos)
    das_torres = [Grupo(mf.TORRE, t, [_das_pecas([p]) for p in (*t.pilares, *t.vigas)], "", t.numero) for t in torres]
    por_numero: dict[int, list] = {}
    for b in bases:
        por_numero.setdefault(b.numero, []).append(b)
    das_bases = [Grupo(mf.BASE, bs, ["+".join(sorted(_das_pecas([p]) for p in b.pilares)) for b in bs], nu.assinatura(_da_base(bs[0])), n,
                       ficha={"chapas": [["", round(float(z1 - z0), 1)] for _c, z0, z1 in bs[0].chapas], "sem_chapas": nu.assinatura(_da_base(bs[0])[:-1])})
                 for n, bs in sorted(por_numero.items())]
    saida = Nomes([*das_torres, *dos_nos, *das_bases])
    n = None if do_zero else mf.da(edificio)
    guardadas = [m for m in n.marcas if m.classe in NOMES] if n is not None else []
    if not guardadas:
        saida.faltam = n is not None and bool(n.marcas and saida.grupos)
        return saida
    saida.numerada = True
    for g in saida.grupos:
        g.numero = 0
    por = {c: [m for m in guardadas if m.classe == c] for c in NOMES}
    ocupados = {_numero(m) for m in (*por[mf.NO], *por[mf.TORRE])}          # a torre e o nó dividem a sequência: «Detalhe 01» é um desenho só
    _resolver(das_torres, por[mf.TORRE], ocupados)
    saida.passaram = _resolver(dos_nos, por[mf.NO], ocupados)
    saida.passaram += _resolver(das_bases, por[mf.BASE], {_numero(m) for m in por[mf.BASE]})
    for g in (*das_torres, *dos_nos):
        g.objeto.numero = g.numero
    for g in das_bases:
        for b in g.objeto:
            b.numero = g.numero
    ligacoes.sort(key=lambda t: t.numero)
    torres.sort(key=lambda t: t.numero)
    return saida


def _da_base(b) -> tuple:
    """O que se conta da base sem depender do lado em que ela está."""
    return (sorted(p.perfil for p in b.pilares), len(b.chumbadores), sorted(str(c[2]) for c in b.chumbadores),
            sorted(round(abs(z1 - z0)) for _c, z0, z1 in b.chapas))


def _marca(g: Grupo) -> mf.MarcaFixa:
    """A do grupo que não mudou segue como foi guardada: décimos de diferença não são revisão."""
    m = g.fixa if g.fixa is not None and not g.mudou and g.fixa.ficha else g
    return mf.MarcaFixa(g.nome, g.classe, m.forma, sorted(g.lugares), m.ficha)


def guardar(edificio, nomes: Nomes) -> list[mf.MarcaFixa]:
    """As entradas para o projeto: as de agora e as que saíram do modelo, para o número não voltar."""
    aqui = {(g.classe, g.nome): _marca(g) for g in nomes.grupos}
    n = mf.da(edificio) if nomes.numerada else None
    for m in n.marcas if n is not None else ():
        if m.classe in NOMES and (m.classe, m.marca) not in aqui:
            aqui[(m.classe, m.marca)] = mf.MarcaFixa(m.marca, m.classe, m.forma, [], m.ficha)
    return sorted(aqui.values(), key=lambda m: (mf.CLASSES.index(m.classe), _numero(m)))
