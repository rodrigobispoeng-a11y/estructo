"""O nome fixo dos detalhes típicos da estrutura metálica (AS.2b): «DET. 03» dos nós, «BASE 01» e «DETALHE 01» das torres. Sem Qt.

Quem diz quais nós são o mesmo continua sendo a geometria (`metalica_nos`, D-3240). Depois de «Numerar», o grupo fica com o número que a maioria
dos nós dele tinha; o grupo novo leva o próximo número livre, e número já usado não volta (D-3493). Sem numeração guardada, nada muda.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from estructo.aco import numeracao as nu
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
    return "+".join(sorted(_das_pecas([p]) for p in (*(() if solto else (n.apoio,)), *n.vigas)))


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

    @property
    def nome(self) -> str:
        return f"{NOMES[self.classe]}{self.numero:02d}"


@dataclass
class Nomes:
    grupos: list[Grupo] = field(default_factory=list)
    numerada: bool = False
    faltam: bool = False             # as peças têm marca guardada, os detalhes típicos ainda não

    def avisos(self) -> list[str]:
        novos, mudados = [g.nome for g in self.grupos if g.novo], [g.nome for g in self.grupos if g.mudou]
        if self.faltam:
            return ["os nomes dos detalhes típicos (DET., BASE) ainda são provisórios: numere de novo para guardar."]
        return [*([f"detalhes típicos que mudaram e continuam com o mesmo nome; reveja as pranchas já emitidas: {nu._lista(mudados)}."] if mudados else []),
                *([f"detalhes típicos novos, com nome provisório até numerar de novo: {nu._lista(novos)}."] if novos else [])]


def _numero(m: mf.MarcaFixa) -> int:
    return int(m.marca.rsplit(" ", 1)[-1])


def _resolver(grupos: list[Grupo], guardadas: list[mf.MarcaFixa], ocupados: set[int]) -> None:
    """Dá os números. `ocupados`: os que não se dão a grupo novo, também os de outra classe que divide a sequência."""
    dona = {i: m for m in guardadas for i in m.pecas}
    votos = []
    for k, g in enumerate(grupos):
        for numero, n in Counter(_numero(dona[i]) for i in g.lugares if i in dona).items():
            igual = next(m for m in guardadas if _numero(m) == numero).forma == g.forma
            votos.append((-igual, -n, k, numero))
    dados: set[int] = set()
    formas = {_numero(m): m.forma for m in guardadas}
    for _igual, _n, k, numero in sorted(votos):
        if not grupos[k].numero and numero not in dados:
            grupos[k].numero, grupos[k].mudou = numero, formas[numero] != grupos[k].forma
            dados.add(numero)
    proximo = 1
    for g in grupos:
        if not g.numero:
            while proximo in ocupados:
                proximo += 1
            g.numero, g.novo = proximo, True
            ocupados.add(proximo)


def fixar(edificio, torres: list, ligacoes: list[mn.Tipo], bases: list, do_zero: bool = False) -> Nomes:
    """Os grupos com os números deles, já escritos em `torres`, `ligacoes` (que fica na ordem dos números) e `bases`."""
    lugares = _lugares([(_do_no(n), n.ponto) for t in ligacoes for n in t.nos])
    dos_nos, k = [], 0
    for t in ligacoes:
        dos_nos.append(Grupo(mf.NO, t, lugares[k:k + len(t.nos)], nu.assinatura(mn.chave(t.nos[0])), t.numero))
        k += len(t.nos)
    das_torres = [Grupo(mf.TORRE, t, [_das_pecas([p]) for p in t.pilares], "", t.numero) for t in torres]
    por_numero: dict[int, list] = {}
    for b in bases:
        por_numero.setdefault(b.numero, []).append(b)
    das_bases = [Grupo(mf.BASE, bs, ["+".join(sorted(_das_pecas([p]) for p in b.pilares)) for b in bs], nu.assinatura(_da_base(bs[0])), n)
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
    _resolver(dos_nos, por[mf.NO], ocupados)
    _resolver(das_bases, por[mf.BASE], {_numero(m) for m in por[mf.BASE]})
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


def guardar(edificio, nomes: Nomes) -> list[mf.MarcaFixa]:
    """As entradas para o projeto: as de agora e as que saíram do modelo, para o número não voltar."""
    aqui = {(g.classe, g.nome): mf.MarcaFixa(g.nome, g.classe, g.forma, sorted(g.lugares)) for g in nomes.grupos}
    n = mf.da(edificio) if nomes.numerada else None
    for m in n.marcas if n is not None else ():
        if m.classe in NOMES and (m.classe, m.marca) not in aqui:
            aqui[(m.classe, m.marca)] = mf.MarcaFixa(m.marca, m.classe, m.forma, [])
    return sorted(aqui.values(), key=lambda m: (mf.CLASSES.index(m.classe), _numero(m)))
