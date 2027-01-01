"""Ligar peças clicando nelas em ordem, como no Advance Steel (MET.36, pedido do Eng. Rodrigo de 26/12/2026): clica na peça 1, na peça 2 e Enter.

Aqui, sem Qt: o que falta clicar, que ligações servem às peças clicadas, qual delas recebe e por que duas peças não se ligam. Quem monta a ligação é
`geometria.ligacoes_metalicas`.
"""
from __future__ import annotations

import math

from estructo.geometria import ligacoes_de_contravento as lc
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import terca_no_apoio as tn
from estructo.geometria.no_do_banzo_u import com_elas, de_costas
from estructo.modelo.barras_metalicas import PILAR
from estructo.modelo.perfis_metalicos import perfil
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

DUPLOS = ("2L", "2UC", "2LU")     # os que se travejam sozinhos (MET.14l2h)
PRUMO = 0.98                      # seno com a horizontal a partir do qual a peça é pilar para a escolha do tipo
DEITADA = 0.02
DE_TRELICA = ("Contraventamento", "Banzo", "Banzo inferior", "Montante", "Diagonal", "Tirante")      # pedem chapa de nó
_NA_ORDEM = {lm.BASE: ("Clique no pilar",), lm.REFORCO: ("Clique no pilar",),
             lm.ENRIJECEDORES: ("Clique na peça que recebe os enrijecedores",),
             lm.TAMPA: ("Clique no perfil, perto da ponta que recebe a tampa",),
             lm.TRAVEJAMENTO: ("Clique na barra de perfil duplo ou no primeiro dos dois perfis paralelos",),
             lm.DUAS: ("Clique no apoio: o pilar ou a viga entre as duas", "Clique na viga de um lado", "Clique na viga do outro lado"),
             lm.JOELHO: ("Clique no pilar", "Clique na viga inclinada"), lm.CUMEEIRA: ("Clique numa das vigas da cumeeira", "Clique na outra viga"),
             lm.NO: ("Clique no pilar, na viga ou no banzo que recebe", "Clique numa das barras que chegam"),
             **{t: ("Clique na peça que recebe: o pilar ou a viga de apoio", "Clique na viga que chega") for t in lm.DE_PONTA},
             lm.CRUZAMENTO: ("Clique na barra que passa inteira", "Clique na barra que a cruza"),
             lm.EM_VOLTA: ("Clique no pilar", "Clique na primeira viga", "Clique na viga em esquadro com ela", "Clique na barra horizontal entre as duas"),
             lm.SOBRE: ("Clique no apoio: o pilar ou a viga de baixo", "Clique na viga que passa por cima"),
             **{t: ("Clique na peça a emendar",) for t in lm.DE_EMENDA},
             lm.SUPORTE: ("Clique na terça",), lm.SUPORTE_DA_LONGARINA: ("Clique na longarina",),
             lm.ENCONTRO: ("Clique no perfil a cortar", "Clique no perfil que ele encontra"),
             lm.NA_PONTA: ("Clique no perfil, perto da ponta a recortar",),
             lm.ABERTURA: ("Clique no perfil, no ponto da abertura",),
             lm.MONTADA: ("Clique num dos perfis do detalhe guardado",), "": ("Clique na primeira peça", "Clique na segunda peça")}


def passos(tipo: str) -> tuple[str, ...]:
    """Os cliques da macro, na ordem."""
    return _NA_ORDEM[tipo]


def passo(tipo: str, quantas: int) -> str:
    """O que falta clicar; vazio quando já dá para criar. `tipo` vazio: o programa escolhe a ligação."""
    pedidos = passos(tipo)
    return pedidos[quantas] if quantas < len(pedidos) else ""


def candidatas(edificio, tipo: str, ordem, parametros: dict | None = None) -> list[lm.LigacaoMetalica]:
    """As da macro. Quando as duas peças podem chegar uma na outra (o canto de duas vigas), a clicada primeiro é a que recebe."""
    ordem = list(ordem)
    novas = gl.candidatas(edificio, tipo, ordem, parametros)
    if tipo not in lm.DE_PONTA:
        return novas
    vez = {i: k for k, i in enumerate(ordem)}
    pares = {tuple(x.pecas[:2]) for x in novas}
    saida = [x for x in novas if (x.pecas[1], x.pecas[0]) not in pares or vez[x.pecas[1]] < vez[x.pecas[0]]]
    nomes: list[str] = []
    for x in saida:                                          # sem buraco na numeração das que saíram
        x.nome = lm.proximo_nome(edificio, tipo, nomes)
        nomes.append(x.nome)
    return saida


def servem(edificio, ordem, valores: dict | None = None) -> list[str]:
    """Os tipos de ligação que as peças clicadas formam, o mais usual primeiro. `valores`: tipo → parâmetros."""
    todas = ps.pecas(edificio)
    ordem = [i for i in ordem if i in todas and todas[i][0] != ps.CHAPA]
    if not ordem:
        return []
    saida = []
    for tipo in _preferidos([todas[i] for i in ordem]):
        for x in candidatas(edificio, tipo, ordem, (valores or {}).get(tipo)):
            try:
                gl.gerar(com_elas(edificio, de_costas(edificio, [x])), x)
            except LigacaoInvalida:
                continue
            saida.append(tipo)
            break
    return saida


def _preferidos(pecas) -> tuple[str, ...]:
    """A ordem em que se oferecem, pelas peças: em pé (P), deitada (V) ou inclinada (I)."""
    postura = [_postura(*p) for p in pecas]
    barras = sum(t == ps.BARRA for t, _o in pecas)
    if len(pecas) == 1:
        t, o = pecas[0]
        duplo = (lm.TRAVEJAMENTO,) if (q := ps.perfis_da_peca(t, o)) and q[0] and perfil(q[0]).forma in DUPLOS else ()
        return duplo + ((lm.BASE, lm.REFORCO) if t == ps.PILAR or t == ps.BARRA and o.funcao == PILAR else ())
    if len(pecas) > 2:
        nas_pontas = (lm.TOPO, lm.SIMPLES, *((lm.DUAS,) if len(pecas) == 3 else ()), lm.CANTONEIRAS, lm.VIGA_SOLDADA, lm.MESAS)
        return (*((lm.EM_VOLTA,) if len(pecas) == 4 else ()), lm.NO, *nas_pontas) if barras else nas_pontas
    if any(t == ps.BARRA and (o.funcao in DE_TRELICA or perfil(o.perfil).forma.endswith("L")) for t, o in pecas):
        return lm.CRUZAMENTO, lm.NO, lm.TALAS, lm.SIMPLES, lm.CANTONEIRAS, lm.TOPO, lm.VIGA_SOLDADA
    em_pe = "P" in postura
    if postura == ["P", "P"]:
        return lm.EMENDA_TOPO, lm.TALAS
    if "I" in postura:
        return (lm.JOELHO, lm.TOPO, lm.SIMPLES, lm.CANTONEIRAS, lm.VIGA_SOLDADA, lm.NO) if em_pe else \
            (lm.CUMEEIRA, lm.TALAS, lm.EMENDA_TOPO, lm.SIMPLES, lm.CANTONEIRAS, lm.TOPO, lm.VIGA_SOLDADA, lm.NO)
    return (lm.TOPO, lm.SIMPLES, lm.CANTONEIRAS, lm.VIGA_SOLDADA, lm.MESAS, lm.JOELHO, lm.NO) if em_pe else \
        (lm.TALAS, lm.EMENDA_TOPO, lm.SIMPLES, lm.CANTONEIRAS, lm.TOPO, lm.VIGA_SOLDADA, lm.NO)


def _postura(tipo: str, o) -> str:
    if tipo == ps.PILAR:
        return "P"
    if tipo == ps.VIGA:
        return "V"
    seno = abs(o.fim[2] - o.inicio[2]) / (math.dist(o.inicio, o.fim) or 1.0)
    return "P" if seno > PRUMO else "V" if seno < DEITADA else "I"


def porque_nao(edificio, tipo: str, ordem) -> str:
    """Por que as peças clicadas não formam a ligação."""
    todas = ps.pecas(edificio)
    nomes = [todas[i][1].nome for i in ordem]
    if tipo == lm.SUPORTE and (em_i := [todas[i][1].nome for i in ordem if tn.e_terca_em_i(*todas[i])]):
        return f"{_e(em_i[:3])}{f' e mais {len(em_i) - 3}' if len(em_i) > 3 else ''}: a terça de perfil I não leva chapa, ela se apoia pela mesa de baixo. Use «{lm.SOBRE}»"
    ja = [x for x in edificio.ligacoes_metalicas if set(x.pecas) == set(ordem)]
    if ja and not (tipo in (lm.ENRIJECEDORES, lm.NA_PONTA, lm.ABERTURA, lm.TAMPA) or tipo in lm.DE_EMENDA):
        return f"{_e(nomes)} já {'tem' if len(nomes) == 1 else 'estão ligadas por'} {_e([x.nome for x in ja])}; clique na chapa para mudar"
    if tipo == lm.CRUZAMENTO and len(ordem) == 2:
        if fora := next((todas[i][1].nome for i in ordem if todas[i][0] != ps.BARRA), ""):
            return f"{fora} não é uma barra: o cruzamento em X é ligação de contraventamentos"
        try:
            lc.normal_do_cruzamento(gl._Obra(edificio, lm.LigacaoMetalica(tipo=tipo, pecas=list(ordem))), *ordem)  # noqa: SLF001
        except LigacaoInvalida as erro:
            return str(erro)
    if tipo == lm.TRAVEJAMENTO:
        try:
            gl.gerar(edificio, lm.LigacaoMetalica(tipo=tipo, pecas=list(ordem)))
        except LigacaoInvalida as erro:
            return str(erro)
        return f"{_e(nomes)} já têm travejamento" if len(ordem) > 1 else f"{nomes[0]} já tem travejamento"
    if tipo == lm.DUAS and len(ordem) == 3:
        return f"{_e(nomes[1:])} não chegam a lados opostos de {nomes[0]}, ou uma delas já tem ligação ali"
    if len(ordem) != 2:
        return "estas peças não formam esta ligação, ou já a têm"
    if tipo in lm.DE_PONTA:
        motivos = []
        for i, j in (ordem, ordem[::-1]):
            if todas[i][0] == ps.PILAR:
                continue
            try:
                gl._encontros(gl._Obra(edificio, lm.LigacaoMetalica(tipo=tipo, pecas=[i, j])), i, j)  # noqa: SLF001
            except LigacaoInvalida as erro:
                motivos.append(str(erro))
        if not motivos:
            return "dois pilares não formam esta ligação"
        torta = next((m for m in motivos if "esquadro" in m), "")
        return torta or f"nenhuma ponta de {_e(nomes)} chega à outra peça"
    return {lm.JOELHO: f"{_e(nomes)} não formam um joelho: o topo do pilar e a ponta da viga têm de se encontrar",
            lm.CUMEEIRA: f"{_e(nomes)} não se encontram numa cumeeira"}.get(tipo, f"{_e(nomes)} não formam esta ligação")


def _e(nomes) -> str:
    return " e ".join(q for q in (", ".join(nomes[:-1]), nomes[-1]) if q)
