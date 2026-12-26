"""MET.21h (pedido do Eng. Rodrigo, 25/12/2026, como o «Agrupar» do CYPE 3D): peças de aço que dividem as mesmas propriedades. Sem Qt.

O grupo é só o nome dele em cada peça (`grupo_perfil`); entram peças de um tipo só, e as barras, de uma função só. Mudar numa peça uma
das propriedades de `COMUNS` muda nas outras, na mesma ação: `espalhar` completa a diferença do comando antes de ela ser executada.
Posição, comprimento, nome e cargas continuam de cada peça, e também o que a viga ou o pilar tem de próprio numa ocorrência do
pavimento-tipo (`excecoes`)."""
from __future__ import annotations

import copy
import math
from dataclasses import replace

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.barras_de_aco import de_aco
from estructo.modelo.elementos import sincronizar_perfil

CAMPO = "grupo_perfil"
# do pilar também o perfil dos lances de cada planta
DA_POSICAO_DO_PERFIL = ("pos_plano", "pos_altura", "desloc_lateral", "desloc_altura")           # MET.32: as pontas são de cada peça
COMUNS = {"Viga": ("perfil", "engaste_inicio", "engaste_fim", "fixidez_inicio", "fixidez_fim"),
          "Pilar": ("vinculo", "base_articulada_portico"),
          "BarraMetalica": ("perfil", "funcao", "angulo", *DA_POSICAO_DO_PERFIL, "articulada_inicio", "articulada_fim", "so_tracao")}

# mudam sozinhas quando a peça gira, espelha, inverte o sentido, é dividida ou cortada (a ponta nova não é
# articulada): com a posição mudada na mesma ação, não passam às que ficaram paradas
DA_POSICAO = {"engaste_inicio", "engaste_fim", "fixidez_inicio", "fixidez_fim", "angulo", *DA_POSICAO_DO_PERFIL, "articulada_inicio",
              "articulada_fim"}


def pecas(edificio):
    """(tipo, elemento) de tudo que pode entrar num grupo."""
    yield from (("Pilar", p) for p in edificio.pilares)
    yield from (("Viga", v) for pav in edificio.pavimentos for v in pav.vigas)
    yield from (("BarraMetalica", b) for b in edificio.barras_metalicas)


def membros(edificio) -> dict[str, list]:
    """Nome do grupo → as peças de aço dele."""
    saida: dict[str, list] = {}
    for _t, x in pecas(edificio):
        if x.grupo_perfil and de_aco(x):
            saida.setdefault(x.grupo_perfil, []).append(x)
    return saida


def com_o_grupo(edificio, ids) -> set[str]:
    """`ids` com as outras peças dos grupos deles e com a outra diagonal dos X só à tração (D-3077)."""
    ids, grupos, pares = set(ids), membros(edificio), bm.pares_em_x(edificio)
    while True:
        mais = {x.id for lista in grupos.values() if any(x.id in ids for x in lista) for x in lista} | {pares[i] for i in ids if i in pares}
        if mais <= ids:
            return ids
        ids |= mais


def texto(edificio, elemento) -> str:
    """O que o painel Propriedades mostra: «G1 (6 peças)»."""
    nome = getattr(elemento, CAMPO, "")
    n = len(membros(edificio).get(nome, ())) if nome else 0
    return f"{nome} ({n} peça{'s' if n != 1 else ''})" if n else "—"


def _massa(x) -> float:
    nomes = [lance.perfil for lance in x.lances] if hasattr(x, "lances") else [x.perfil]
    return max((pf.catalogo()[n].massa for n in nomes if n in pf.catalogo()), default=0.0)


def _lances_com(pilar, perfis: dict[str, str]) -> list:
    """Os lances do pilar com o perfil de cada planta; o de concreto fica como está."""
    lances = copy.deepcopy(pilar.lances)
    for lance in lances:
        if lance.perfil and perfis.get(lance.pavimento_id):
            lance.perfil = perfis[lance.pavimento_id]
            sincronizar_perfil(lance)
    return lances


def agrupar(edificio, ids):
    """Comando: as peças de `ids` num grupo só. Valem as propriedades da peça de perfil mais pesado, para nenhuma ficar mais fraca. Quem já
    está num grupo traz o grupo inteiro."""
    from estructo.modelo import comandos as cm
    ids = com_o_grupo(edificio, ids)
    escolha = [(t, x) for t, x in pecas(edificio) if x.id in ids and de_aco(x)]
    if len(escolha) < 2:
        raise cm.ComandoRecusado("selecione duas ou mais peças em perfil de aço")
    if len({t for t, _x in escolha}) > 1:
        raise cm.ComandoRecusado("o grupo é de um tipo só: pilares, vigas ou barras")
    tipo = escolha[0][0]
    if tipo == "BarraMetalica" and len({x.funcao for _t, x in escolha}) > 1:
        raise cm.ComandoRecusado("as barras do grupo têm de ter a mesma função")
    usados = {x.grupo_perfil for _t, x in pecas(edificio) if x.grupo_perfil}
    nome = next((x.grupo_perfil for _t, x in escolha if x.grupo_perfil), "") or next(f"G{k}" for k in range(1, len(usados) + 2) if f"G{k}" not in usados)
    modelo = max((x for _t, x in escolha), key=_massa)
    comuns = {c: getattr(modelo, c) for c in COMUNS[tipo]}
    perfis: dict[str, str] = {}
    if tipo == "Pilar":
        for _t, x in escolha:
            for lance in x.lances:
                p, atual = pf.catalogo().get(lance.perfil), pf.catalogo().get(perfis.get(lance.pavimento_id, ""))
                if p is not None and (atual is None or p.massa > atual.massa):
                    perfis[lance.pavimento_id] = lance.perfil
    alterados = []
    for _t, x in escolha:
        campos = {**comuns, CAMPO: nome, **({"lances": _lances_com(x, perfis)} if perfis else {})}
        alterados += [e for e in cm.alterar(edificio, x.id, **campos).alterados if not cm.Diferenca(alterados=(e,)).sem_mudanca]
    if not alterados:
        raise cm.ComandoRecusado(f"as peças já formam o grupo {nome}")
    return cm.Diferenca(f"Agrupar {len(escolha)} peças em {nome}", edificio.id, alterados=tuple(alterados))


def desagrupar(edificio, ids):
    """Comando: as peças de `ids` saem do grupo e ficam com as propriedades que têm. O grupo que sobraria com uma peça só acaba."""
    from estructo.modelo import comandos as cm
    pares, saem = bm.pares_em_x(edificio), []
    ids = {*ids, *(pares[i] for i in ids if i in pares)}             # as duas diagonais do X saem juntas (D-3077)
    for lista in membros(edificio).values():
        fora = [x for x in lista if x.id in ids]
        if fora:
            saem += lista if len(lista) - len(fora) < 2 else fora
    if not saem:
        raise cm.ComandoRecusado("nenhuma das peças selecionadas está num grupo")
    alterados = [e for x in saem for e in cm.alterar(edificio, x.id, **{CAMPO: ""}).alterados]
    return cm.Diferenca(f"Desagrupar {len(saem)} peças", edificio.id, alterados=tuple(alterados))


def _saiu_do_lugar(antes, depois) -> bool:
    if hasattr(antes, "inicio"):
        velhos, novos = (antes.inicio, antes.fim), (depois.inicio, depois.fim)
    elif hasattr(antes, "pontos"):
        velhos, novos = antes.pontos, depois.pontos
    else:
        return False                                                 # do pilar nada do que é comum depende da posição
    return len(velhos) != len(novos) or any(math.dist(p, q) > 1e-6 for p, q in zip(velhos, novos))


def _virou_concreto(tipo: str, antes, depois) -> bool:
    if tipo != "Pilar":
        return not de_aco(depois)
    de_antes = {lance.pavimento_id for lance in antes.lances if lance.perfil}
    return not de_aco(depois) or any(not lance.perfil and lance.pavimento_id in de_antes for lance in depois.lances)


def _mudou(tipo: str, antes, depois) -> tuple[dict, dict]:
    """(campos comuns que mudaram, planta → perfil dos lances que mudaram)."""
    campos = {c: getattr(depois, c) for c in COMUNS[tipo] if getattr(antes, c) != getattr(depois, c)}
    if DA_POSICAO & set(campos) and _saiu_do_lugar(antes, depois):
        campos = {c: v for c, v in campos.items() if c not in DA_POSICAO}
    perfis = {}
    if tipo == "Pilar":
        velhos = {lance.pavimento_id: lance.perfil for lance in antes.lances}
        perfis = {lance.pavimento_id: lance.perfil for lance in depois.lances
                  if lance.perfil and velhos.get(lance.pavimento_id) not in (None, "", lance.perfil)}
    return campos, perfis


def espalhar(edificio, dif):
    """A diferença com a mudança das propriedades comuns levada às outras peças dos grupos (um Ctrl+Z desfaz tudo). A peça que deixa de ser
    de aço, ou o pilar com um lance que vira concreto, sai do grupo e as outras não mudam."""
    if not any(getattr(e.depois, CAMPO, "") for e in dif.alterados):
        return dif
    from estructo.modelo import comandos as cm
    alterados = list(dif.alterados)
    onde = {e.id: k for k, e in enumerate(alterados)}
    apagados = {e.id for e in dif.apagados}
    pedidos: dict[tuple[str, str], tuple[dict, dict]] = {}
    for k, e in enumerate(alterados):
        nome = getattr(e.depois, CAMPO, "")
        if e.tipo not in COMUNS or not nome:
            continue
        if _virou_concreto(e.tipo, e.antes, e.depois):
            depois = copy.deepcopy(e.depois)
            setattr(depois, CAMPO, "")
            alterados[k] = replace(e, depois=depois)
        elif getattr(e.antes, CAMPO) == nome:                    # quem entra agora no grupo não manda nele
            campos, perfis = _mudou(e.tipo, e.antes, e.depois)
            if campos or perfis:
                c, p = pedidos.setdefault((e.tipo, nome), ({}, {}))
                c.update({x: v for x, v in campos.items() if x not in c})
                p.update({x: v for x, v in perfis.items() if x not in p})
    if not pedidos:
        return replace(dif, alterados=tuple(alterados))
    for tipo, x in pecas(edificio):
        k = onde.get(x.id)
        agora = alterados[k].depois if k is not None else x
        pedido = pedidos.get((tipo, getattr(agora, CAMPO)))
        if pedido is None or x.id in apagados or not de_aco(agora):
            continue
        campos, perfis = pedido
        if k is None:
            novo = cm.alterar(edificio, x.id, **campos, **({"lances": _lances_com(x, perfis)} if perfis else {}))
            if not novo.sem_mudanca:
                alterados += novo.alterados
            continue
        depois = copy.deepcopy(agora)
        for c, v in campos.items():
            setattr(depois, c, copy.deepcopy(v))
        if perfis:
            depois.lances = _lances_com(depois, perfis)
        elif tipo == "Viga":
            sincronizar_perfil(depois)
        alterados[k] = replace(alterados[k], depois=depois)
    return replace(dif, alterados=tuple(alterados))
