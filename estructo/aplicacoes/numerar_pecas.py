"""«Numerar peças» (AS.2): guarda as marcas no projeto, diz o que mudou depois e compara duas peças. Sem Qt.

A fabricação já dá a cada peça a marca que ela terá (`aco.numeracao`); numerar é gravar o que ela mostra. Nada muda nas marcas ao numerar: o que
era provisório passa a valer.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.aco import comparar_pecas as cp
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.modelo import marcas_fixas as mf
from estructo.modelo import pecas_soldadas as ps

DO_ARQUIVO, FORA = "Do arquivo IFC", "Fora do modelo"
ORDEM = (nu.MUDOU, nu.SEM_MARCA, FORA, nu.FIXA, DO_ARQUIVO)


@dataclass(frozen=True)
class LinhaDaMarca:
    marca: str
    classe: str                                       # peça ou chapa
    funcao: str
    situacao: str
    quantidade: int
    descricao: str
    mudanca: str = ""
    ids: tuple[str, ...] = ()                         # no modelo
    ficha: dict | None = None


def _ids(edificio, onde) -> tuple[str, ...]:
    """Os elementos do modelo destes lugares; o do conjunto metálico (tesoura) dá as barras dele."""
    macros = {c.id: c.barras for c in edificio.conjuntos_metalicos}
    saida: list[str] = []
    for chave in onde:
        ident, _s, repeticao = chave.split("/")[0].partition(mf.SEPARADOR)
        if ident in macros:                                   # só a tesoura desta repetição: «2|banzo…»
            saida += [i for k, i in macros[ident].items() if k.rpartition("|")[0] == repeticao]
        elif ident != fb.ARRUELA:
            saida.append(ident)
    return tuple(dict.fromkeys(saida))


def _todas(f: fb.Fabricacao, x: nu.Linha, ids: tuple[str, ...]) -> tuple[str, ...]:
    """Do conjunto soldado, também as peças soldadas na principal."""
    grupos = f.conjuntos.get(x.marca, ()) if x.classe == mf.PECA else ()
    return tuple(i for i in dict.fromkeys([*ids, *(i for g in grupos for i in g)]) if not i.startswith("tipica:"))      # as da ligação típica não estão no modelo


def _descricao(ficha: dict) -> str:
    if "chapa" in ficha:
        return "Ch " + cp._medidas(ficha["chapa"])
    partes = ficha.get("partes") or [{}]
    if not partes[0]:
        return ""
    nome = cp._nome(partes[0])
    if ficha["funcao"] in (fb.cj.TESOURA, fb.cj.PILAR):
        return f"{len(partes)} barras"
    chapas = sum(p["tipo"] == "Chapa" for p in partes[1:])
    outras = len(partes) - 1 - chapas
    comprimento = f", {cp._mm(partes[0]['medidas'][0])} mm" if partes[0]["tipo"] == "Perfil" and partes[0]["medidas"] else ""
    return nome + comprimento + (f" + {chapas} chapa{'s' if chapas > 1 else ''}" if chapas else "") + (f" + {outras} perfis" if outras else "")


FUNCAO_DA_CHAPA = {fb.BASE: "Chapa de base", fb.DE_TOPO: "Chapa de topo", fb.ENRIJECEDOR: "Enrijecedor", fb.DE_LIGACAO: "Chapa de ligação",
                   fb.ARRUELA: "Arruela", "CH": "Chapa"}


def linhas(edificio, criterios=(), f: fb.Fabricacao | None = None) -> list[LinhaDaMarca]:
    """Todas as marcas, as que pedem atenção na frente. `f`: a fabricação, se quem chama já a tem."""
    f = f or fb.fabricacao(edificio, criterios)
    n, saida = f.numeracao, []
    quantas = {marca: f.quantas[c] for c, marca in f.chapas.items()}
    for x in n.linhas:
        ficha = cp.ficha(x.objeto, x.funcao)
        if x.situacao == nu.MUDOU:
            mudanca = cp.resumo(cp.comparar(x.fixa.ficha, ficha)) if x.fixa.ficha else ""
        elif x.era:
            mudanca = f"Era {', '.join(x.era)}"
            antiga = next((m for m in n.guardadas if m.classe == x.classe and m.marca == x.era[0]), None)
            if antiga is not None and antiga.ficha:
                mudanca += ". " + cp.resumo(cp.comparar(antiga.ficha, ficha))
        elif x.situacao == nu.SEM_MARCA:
            mudanca = "Peça nova" if n.numerada and x.classe == mf.PECA else "Chapa nova" if n.numerada else ""
        else:
            mudanca = f"Quantidade: {len(x.fixa.pecas)} → {len(x.pecas)}" if len(x.fixa.pecas) != len(x.pecas) else ""
        quantidade = quantas.get(x.marca, len(x.pecas)) if x.classe == mf.CHAPA else len(x.pecas)
        saida.append(LinhaDaMarca(x.marca, x.classe, FUNCAO_DA_CHAPA.get(x.funcao, x.funcao) if x.classe == mf.CHAPA else x.funcao, x.situacao, quantidade,
                                  _descricao(ficha), mudanca, _todas(f, x, _ids(edificio, x.pecas)), ficha))
    daqui = {x.marca for x in n.linhas if x.classe == mf.PECA}
    for m in f.marcas:
        if m.marca not in daqui:
            ficha = cp.ficha(m.peca, m.peca.elemento)
            saida.append(LinhaDaMarca(m.marca, mf.PECA, m.peca.elemento, DO_ARQUIVO, m.quantidade, _descricao(ficha), "", tuple(m.elementos), ficha))
    saida += [LinhaDaMarca(m.marca, m.classe, FUNCAO_DA_CHAPA.get(m.ficha.get("funcao", ""), m.ficha.get("funcao", "")), FORA, 0,
                           _descricao(m.ficha) if m.ficha else "", "O número não se usa de novo", (), m.ficha or None) for m in n.fora_do_modelo]
    return sorted(saida, key=lambda x: (ORDEM.index(x.situacao), x.classe != mf.PECA, nu.ordem_da_marca(x.marca)))


def numerar(edificio, criterios=(), do_zero: bool = False):
    """A diferença que guarda as marcas de agora. `do_zero`: esquece as guardadas e numera a obra outra vez, desde o 1."""
    from estructo.modelo import comandos as cm
    f = fb.fabricacao(edificio, criterios, do_zero)
    n = f.numeracao
    if not n.linhas:
        raise cm.ComandoRecusado("não há peças de aço para numerar" + ("; as do arquivo IFC já têm a marca delas" if f.marcas else ""))
    marcas = [mf.MarcaFixa(x.marca, x.classe, x.forma, sorted(x.pecas),
                           x.fixa.ficha if x.situacao == nu.FIXA and x.fixa.ficha else cp.ficha(x.objeto, x.funcao)) for x in n.linhas]
    marcas += [mf.MarcaFixa(m.marca, m.classe, m.forma, [], m.ficha) for m in n.fora_do_modelo]
    marcas.sort(key=lambda m: (m.classe != mf.PECA, nu.ordem_da_marca(m.marca)))
    pecas = sum(x.classe == mf.PECA for x in n.linhas)
    texto = f"{'Renumerar do zero' if do_zero else 'Numerar'}: {pecas} marcas de peça e {len(n.linhas) - pecas} de chapa"
    try:
        return mf.guardar(edificio, texto, marcas=marcas)
    except cm.ComandoRecusado:
        raise cm.ComandoRecusado("as marcas já estão em dia com o modelo") from None


def _na_trelica(edificio, conjunto) -> bool:
    """A chapa soldada na tesoura entra na marca dela, que é a treliça inteira: não há principal a escolher."""
    barras = {i for c in edificio.conjuntos_metalicos if c.tipo in fb.EM_TRELICA for i in c.barras.values()}
    return not barras.isdisjoint(conjunto.ids)


def pecas_do_conjunto(edificio, ident: str) -> list[tuple[str, str, bool]]:
    """[(id, «V1, W 310 × 38,7», é a principal)] do conjunto soldado que leva a peça; vazia para a peça solta."""
    conjunto, todas = ps.conjunto_da(edificio, ident), ps.pecas(edificio)
    if conjunto is not None and _na_trelica(edificio, conjunto):
        return []
    return [(i, f"{todas[i][1].nome}, {ps.descricao(*todas[i])}", i == conjunto.principal) for i in conjunto.ids] if conjunto is not None else []


def trocar_principal(edificio, ident: str, criterios=(), f: fb.Fabricacao | None = None):
    """`ident` vira a principal do conjunto dela, e a peça igual, a dos outros conjuntos da mesma marca: a marca não se divide."""
    from estructo.modelo import comandos as cm
    f = f or fb.fabricacao(edificio, criterios)
    todas = ps.pecas(edificio)
    meu = ps.conjunto_da(edificio, ident)
    if meu is None:
        return ps.escolher_principal(edificio, ident)         # recusa, com o motivo
    if _na_trelica(edificio, meu):
        raise cm.ComandoRecusado("a peça está soldada numa treliça, que tem uma marca só")

    def iguais(c) -> list[str]:
        return [i for i in c.ids if ps.descricao(*todas[i]) == ps.descricao(*todas[ident])]
    k, irmas = iguais(meu).index(ident), [ident]
    for grupos in f.conjuntos.values():
        if any(ident in ids for ids in grupos):
            outros = {c.principal: c for ids in grupos for i in ids if (c := ps.conjunto_da(edificio, i)) is not None and c.principal != meu.principal}
            irmas += [iguais(c)[k] for c in outros.values() if len(iguais(c)) > k]
    return ps.escolher_principal(edificio, *irmas)


def da_peca(edificio, ident: str, criterios=(), f: fb.Fabricacao | None = None) -> list[LinhaDaMarca]:
    """As marcas de um elemento do modelo: a da peça ou do conjunto que o leva e, da chapa lançada, também a dela."""
    f = f or fb.fabricacao(edificio, criterios)
    chapa = any(c.id == ident for c in edificio.chapas_metalicas)
    return [x for x in linhas(edificio, criterios, f) if ident in x.ids and (x.classe == mf.PECA or chapa)]


def comparar(edificio, a: str, b: str, criterios=()) -> list[cp.Diferenca]:
    """O que a peça do elemento `b` tem de diferente da de `a`."""
    from estructo.modelo import comandos as cm
    f = fb.fabricacao(edificio, criterios)
    fichas = [next((x.ficha for x in da_peca(edificio, i, criterios, f) if x.ficha), None) for i in (a, b)]
    if None in fichas:
        raise cm.ComandoRecusado("a peça não tem detalhe de fabricação para comparar")
    return cp.comparar(*fichas)
