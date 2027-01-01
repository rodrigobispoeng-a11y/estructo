"""«Numerar peças» (AS.2): guarda as marcas no projeto, diz o que mudou depois e compara duas peças. Sem Qt.

A fabricação já dá a cada peça a marca que ela terá (`aco.numeracao`); numerar é gravar o que ela mostra. Nada muda nas marcas ao numerar: o que
era provisório passa a valer.
"""
from __future__ import annotations

import copy
import re
from collections import Counter
from dataclasses import dataclass, replace

from estructo.aco import comparar_pecas as cp
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_nomes as nm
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
            saida.append(LinhaDaMarca(m.marca, mf.PECA, fb.nome_na_lista(m.peca), DO_ARQUIVO, m.quantidade, _descricao(ficha), "", tuple(m.elementos), ficha))
    saida += [LinhaDaMarca(m.marca, m.classe, FUNCAO_DA_CHAPA.get(m.ficha.get("funcao", ""), m.ficha.get("funcao", "")), FORA, 0,
                           _descricao(m.ficha) if m.ficha else "", "O número não se usa de novo", (), m.ficha or None) for m in n.fora_do_modelo]
    return sorted(saida, key=lambda x: (ORDEM.index(x.situacao), mf.CLASSES.index(x.classe), nu.ordem_da_marca(x.marca)))


def numerar(edificio, criterios=(), do_zero: bool = False):
    """A diferença que guarda as marcas de agora. `do_zero`: esquece as guardadas e numera a obra outra vez, desde o 1."""
    from estructo.modelo import comandos as cm
    f = fb.fabricacao(edificio, criterios, do_zero)
    n = f.numeracao
    obra = md.montar(edificio, criterios, f, do_zero=do_zero)
    nomes = obra.nomes if obra is not None else nm.Nomes()
    if not n.linhas and not nomes.grupos:
        raise cm.ComandoRecusado("não há peças de aço para numerar" + ("; as do arquivo IFC já têm a marca delas" if f.marcas else ""))
    marcas = [mf.MarcaFixa(x.marca, x.classe, x.forma, sorted(x.pecas),
                           x.fixa.ficha if x.situacao == nu.FIXA and x.fixa.ficha else cp.ficha(x.objeto, x.funcao)) for x in n.linhas]
    marcas += [mf.MarcaFixa(m.marca, m.classe, m.forma, [], m.ficha) for m in n.fora_do_modelo]
    marcas = _em_ordem(marcas)
    marcas += nm.guardar(edificio, nomes)
    quantas = Counter(x.classe for x in n.linhas)
    dos_perfis = f", {k} de perfil" if (k := quantas[mf.PERFIL]) else ""
    texto = f"{'Renumerar do zero' if do_zero else 'Numerar'}: {quantas[mf.PECA]} marcas de peça{dos_perfis} e {quantas[mf.CHAPA]} de chapa, {len(nomes.grupos)} detalhes típicos"
    try:
        dif = mf.guardar(edificio, texto, marcas=marcas)
    except cm.ComandoRecusado:
        raise cm.ComandoRecusado("as marcas já estão em dia com o modelo") from None
    # a peça que mudou e ficou com a marca sai dos avisos ao numerar; o desenho dela segue com ⚠ até ser refeito
    velhos = [x for m in n.mudadas for x in _marcar(edificio, m.classe, m.marca)]
    velhos += _marcar_tipicos(edificio, nomes)
    if do_zero:                    # o desenho segue com a peça, no lugar em que está na folha
        trocados = md.com_as_marcas_trocadas(edificio, fb.fabricacao(edificio, criterios), f)
        velhos = [x for x in velhos if x.id not in trocados]
        velhos += [cm.Entrada(d.id, "DocumentoDesenho", "", antes=copy.deepcopy(d), depois=copy.deepcopy(trocados[d.id])) for d in edificio.documentos if d.id in trocados]
    return replace(dif, alterados=(*dif.alterados, *velhos))


_MARCA = re.compile(r"[^\W\d_][\w./-]{0,15}")


def trocar_marca(edificio, classe: str, marca: str, nova: str, criterios=(), f: fb.Fabricacao | None = None):
    """A marca digitada à mão (D-3494): `classe` é «Peça», «Perfil» ou «Chapa». A antiga fica aposentada; os desenhos dela mudam de nome junto."""
    from estructo.modelo import comandos as cm
    nova = str(nova).strip()
    f = f or fb.fabricacao(edificio, criterios)
    n = f.numeracao
    linha = next((x for x in n.linhas if x.classe == classe and x.marca == marca), None)
    if linha is None:
        raise cm.ComandoRecusado(f"{marca} não é uma marca do modelo; a das peças do arquivo IFC não se troca")
    if nova == marca:
        raise cm.ComandoRecusado("a marca é a mesma")
    if not _MARCA.fullmatch(nova):
        raise cm.ComandoRecusado("a marca começa com letra e tem até 16 letras, números, hífens, pontos ou barras")
    if not n.numerada:
        raise cm.ComandoRecusado("numere as peças antes de trocar uma marca à mão")
    igual = nova.casefold()
    if any(m.casefold() == igual and m != marca for m in (*(x.marca for x in n.linhas), *(m.marca for m in f.marcas), *f.chapas.values())):
        raise cm.ComandoRecusado(f"{nova} já é a marca de outra peça ou chapa")
    volta = next((m for m in n.fora_do_modelo if m.marca.casefold() == igual), None)
    if volta is not None and (volta.classe, volta.forma) != (classe, linha.forma):
        raise cm.ComandoRecusado(f"{nova} já saiu em outra peça desta obra e não se usa de novo")
    marcas = [m for m in n.guardadas if m is not volta and m is not linha.fixa]
    if linha.fixa is not None:
        marcas.append(replace(linha.fixa, marca=nova))
        if igual != marca.casefold():                            # só a caixa das letras mudou: não há antiga a aposentar
            marcas.append(replace(linha.fixa, pecas=[]))
    else:
        marcas.append(mf.MarcaFixa(nova, classe, linha.forma, sorted(linha.pecas), cp.ficha(linha.objeto, linha.funcao)))
    dif = mf.guardar(edificio, f"Marca {marca} → {nova}", marcas=_em_ordem(marcas))
    dela = _desenhos(edificio, classe, marca, nova)
    # AS.2w: o desenho do conjunto diz a marca do perfil, e o do perfil, as dos conjuntos
    outros = [(mf.PECA, m.marca) for p in f.perfis for m in p.conjuntos if (classe, marca) == (mf.PERFIL, p.marca)] + \
             [(mf.PERFIL, p.marca) for p in f.perfis if classe == mf.PECA and any(m.marca == marca for m in p.conjuntos)]
    feitos = {x.id for x in dela}
    return replace(dif, alterados=(*dif.alterados, *dela, *(x for c, m in outros for x in _marcar(edificio, c, m) if x.id not in feitos)))


def _desenhos(edificio, classe: str, marca: str, nova: str) -> list:
    """O desenho da peça segue com ela, no lugar em que está na folha; o texto da marca nele muda ao gerar o detalhamento."""
    from estructo.modelo import comandos as cm
    saida = []
    for d in _da_marca(edificio, classe, marca):
        para = d.nome.removesuffix(marca) + nova
        if any(o.tipo == d.tipo and o.nome == para for o in edificio.documentos):
            raise cm.ComandoRecusado(f"já existe um desenho com o nome {para}; mude o nome dele antes")
        saida += cm.alterar(edificio, d.id, nome=para, desatualizado=True, aplicacao=_com_a_marca(d.aplicacao or {}, marca, nova)).alterados
    return saida


def _marcar(edificio, classe: str, marca: str) -> list:
    from estructo.modelo import comandos as cm
    return [x for d in _da_marca(edificio, classe, marca) if not d.desatualizado for x in cm.alterar(edificio, d.id, desatualizado=True).alterados]


def _marcar_tipicos(edificio, nomes: nm.Nomes) -> list:
    """AS.2c: pelo mesmo motivo, o desenho do nó e o da base que mudaram e ficaram com o nome, e os dois do nó que passou de um a outro."""
    from estructo.aplicacoes import metalica_bases as mb
    from estructo.aplicacoes.metalica_folha import TIPO
    from estructo.modelo import comandos as cm
    mudaram = {g.nome for g in nomes.grupos if g.mudou and g.classe != mf.TORRE} | {x for de, para, _q in nomes.passaram for x in (de, para)}
    base, no = nm.NOMES[mf.BASE], nm.NOMES[mf.NO]
    quais = {mb.nome_do_desenho(int(x.removeprefix(base))) if x.startswith(base) else f"Detalhe {x.removeprefix(no)}" for x in mudaram}
    return [x for d in edificio.documentos if d.tipo == TIPO and d.nome in quais and not d.desatualizado and not (d.aplicacao or {}).get("vista_id")
            for x in cm.alterar(edificio, d.id, desatualizado=True).alterados]


def _da_marca(edificio, classe: str, marca: str) -> list:
    """Os desenhos da marca: «VG1», «Chapa TP1» e «Perfil PF1», sem as vistas criadas."""
    from estructo.aplicacoes.metalica_conjuntos import nome_da_chapa
    from estructo.aplicacoes.metalica_folha import TIPO
    da_chapa, saida = nome_da_chapa(marca), []
    for d in edificio.documentos:
        dados = d.aplicacao or {}
        if d.tipo != TIPO or dados.get("vista_id") or (d.nome == da_chapa) != (classe == mf.CHAPA):
            continue
        if d.nome in (marca, da_chapa) or (dados.get("peca_simples") and dados.get("marca") == marca):
            saida.append(d)
    return saida


def _com_a_marca(dados: dict, marca: str, nova: str) -> dict:
    return {k: nova if v == marca else v for k, v in dados.items()}


def _em_ordem(marcas) -> list[mf.MarcaFixa]:
    return sorted(marcas, key=lambda m: (mf.CLASSES.index(m.classe), nu.ordem_da_marca(m.marca), not m.pecas))


def avisos_da_central(projeto, edificio) -> list:
    """As peças a rever, na Central: só da obra já numerada. ACO-05: mudou depois de numerada; ACO-06: sem marca guardada."""
    from estructo.avisos import AVISO, ESTRUTURA_METALICA, Aviso
    n = mf.da(edificio)
    if n is None or not n.marcas:
        return []
    f = fb.fabricacao(edificio, projeto.criterios)               # sem as fichas de `linhas`, que pesam numa obra grande
    saida, chapas, perfis = [], [], []
    for x in (*f.numeracao.mudadas, *f.numeracao.sem_marca):
        if x.classe == mf.CHAPA:
            chapas.append(x.marca)
            continue
        if x.classe == mf.PERFIL:
            perfis.append(x.marca)
            continue
        ident = next(iter(_ids(edificio, x.pecas[:1])), None)
        if x.situacao == nu.MUDOU:
            saida.append(Aviso("ACO-05", AVISO, f"{x.marca} ({x.funcao.lower()}) mudou depois de numerada: reveja a prancha já emitida. O que mudou está em "
                               "«Numerar peças».", ident, ESTRUTURA_METALICA))
        else:
            antes = f"era {', '.join(x.era)}" if x.era else "peça nova"
            saida.append(Aviso("ACO-06", AVISO, f"{x.marca} ({x.funcao.lower()}) está sem marca guardada ({antes}): use «Numerar peças».", ident,
                               ESTRUTURA_METALICA))
    if chapas:
        saida.append(Aviso("ACO-07", AVISO, f"chapas a rever em «Numerar peças»: {nu._lista(chapas)}.", None, ESTRUTURA_METALICA))
    if perfis:
        saida.append(Aviso("ACO-07", AVISO, f"perfis de conjuntos a rever em «Numerar peças»: {nu._lista(perfis)}.", None, ESTRUTURA_METALICA))
    return saida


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
