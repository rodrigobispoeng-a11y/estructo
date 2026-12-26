"""Cargas que vivem dentro de outro elemento (pedido do Eng. Rodrigo em 23/11/2026: toda carga lançada se seleciona,
arrasta, edita e apaga na planta). As cargas soltas (pontual, impacto, reservatório, cobertura) já têm ID próprio; as
que moram numa lista do elemento não têm:

- `Laje.cargas` (por área: a laje inteira, «adicional», ou só uma região, D-468);
- `Laje.cargas_lineares` (parede sobre a laje, K.4d);
- `Viga.cargas` (linear na viga inteira ou num trecho, D-467).

Na planta, cada uma ganha um ID derivado, `<id do dono>#carga:<lista>:<índice>`, como as cubetas da nervurada
(`enchimentos.id_da_cubeta`). As que a planta desenha juntas (as da laje inteira, num «CD» só; as da viga inteira, num
retângulo só) formam um objeto com os índices separados por vírgula (`L1#carga:cargas:0,2`). Os comandos daqui devolvem a `Diferenca` do dono alterado: o desfazer vale como em
qualquer outra ação do modelo. Sem Qt.
"""
from __future__ import annotations

import copy
from typing import Any, Iterable

SEPARADOR = "#carga:"
LISTAS = ("cargas", "cargas_lineares")
MENSAGEM_FORA = "a carga deve estar contida inteiramente na laje"


def id_da_carga(dono_id: str, lista: str, indice) -> str:
    """ID na planta; `indice` é um índice ou uma sequência deles (o grupo desenhado junto)."""
    indices = [indice] if isinstance(indice, int) else list(indice)
    return f"{dono_id}{SEPARADOR}{lista}:{','.join(str(int(k)) for k in indices)}"


def carga_do_id(ident: str) -> tuple[str, str, tuple[int, ...]] | None:
    """(id do dono, lista, índices); None se o ID não é de carga interna."""
    if SEPARADOR not in (ident or ""):
        return None
    dono, _, resto = ident.rpartition(SEPARADOR)
    lista, _, ks = resto.partition(":")
    partes = ks.split(",")
    if lista not in LISTAS or not partes or not all(k.isdigit() for k in partes):
        return None
    return dono, lista, tuple(int(k) for k in partes)


def separar(ids: Iterable[str]) -> tuple[list[str], list[str]]:
    """(IDs de cargas internas, os outros), na ordem."""
    ids = list(dict.fromkeys(ids))
    internas = [i for i in ids if carga_do_id(i) is not None]
    return internas, [i for i in ids if i not in internas]


def ids_da_laje(laje) -> list[str]:
    """Os objetos de carga da laje como a planta os desenha: as da laje inteira juntas, cada região, cada parede."""
    cargas = list(getattr(laje, "cargas", ()) or ())
    inteiras = [k for k, c in enumerate(cargas) if not getattr(c, "regiao", None)]
    saida = [id_da_carga(laje.id, "cargas", inteiras)] if inteiras else []
    saida += [id_da_carga(laje.id, "cargas", k) for k, c in enumerate(cargas) if getattr(c, "regiao", None)]
    saida += [id_da_carga(laje.id, "cargas_lineares", k)
              for k in range(len(getattr(laje, "cargas_lineares", ()) or ()))]
    return saida


def ids_da_viga(viga) -> list[str]:
    """As da viga inteira juntas (um retângulo só) e cada trecho."""
    cargas = list(getattr(viga, "cargas", ()) or ())
    inteiras = [k for k, c in enumerate(cargas) if getattr(c, "trecho", None) is None]
    saida = [id_da_carga(viga.id, "cargas", inteiras)] if inteiras else []
    return saida + [id_da_carga(viga.id, "cargas", k) for k, c in enumerate(cargas)
                    if getattr(c, "trecho", None) is not None]


def ids_do_pavimento(pavimento) -> list[str]:
    saida = []
    for laje in getattr(pavimento, "lajes", ()):
        saida += ids_da_laje(laje)
    for viga in getattr(pavimento, "vigas", ()):
        saida += ids_da_viga(viga)
    return saida


def localizar(edificio, ident: str) -> tuple[str, Any, str, tuple[int, ...], list]:
    """(pavimento_id, dono, lista, índices, cargas do objeto). Recusa se o ID não existe."""
    from estructo.modelo import comandos as cm
    partes = carga_do_id(ident)
    if partes is None:
        raise cm.ComandoRecusado(f"carga {ident} não existe")
    dono_id, lista, ks = partes
    tipo, pav_id, _, dono = cm.localizar(edificio, dono_id)
    cargas = getattr(dono, lista, None)
    if tipo not in ("Laje", "Viga") or not isinstance(cargas, list) or not all(0 <= k < len(cargas) for k in ks):
        raise cm.ComandoRecusado(f"carga {ident} não existe")
    return pav_id, dono, lista, ks, [cargas[k] for k in ks]


def _por_dono(ids: Iterable[str]) -> dict[str, dict[str, set[int]]]:
    saida: dict[str, dict[str, set[int]]] = {}
    for ident in ids:
        partes = carga_do_id(ident)
        if partes is not None:
            dono, lista, ks = partes
            saida.setdefault(dono, {}).setdefault(lista, set()).update(ks)
    return saida


def nome_da_carga(dono, lista: str, carga) -> str:
    if lista == "cargas_lineares":
        return f"parede sobre {dono.nome}"
    if type(dono).__name__ == "Viga":
        return f"carga na {dono.nome}"
    return f"carga em região de {dono.nome}" if getattr(carga, "regiao", None) else f"carga adicional de {dono.nome}"


# --- comandos -------------------------------------------------------------------------------------------------------
def entradas_apagar(edificio, ids: Iterable[str], fora: Iterable[str] = ()) -> list:
    """Entradas que tiram as cargas dos donos (os donos em `fora`, que saem inteiros, ficam de fora)."""
    from estructo.modelo import comandos as cm
    saida, fora = [], set(fora)
    for dono_id, listas in _por_dono(ids).items():
        if dono_id in fora:
            continue
        tipo, pav_id, _, dono = cm.localizar(edificio, dono_id)
        depois = copy.deepcopy(dono)
        for lista, indices in listas.items():
            setattr(depois, lista, [c for k, c in enumerate(getattr(dono, lista)) if k not in indices])
        saida.append(cm.Entrada(dono_id, tipo, pav_id, antes=copy.deepcopy(dono), depois=depois))
    return saida


def apagar(edificio, ids: Iterable[str]):
    from estructo.modelo import comandos as cm
    ids = [i for i in ids if carga_do_id(i) is not None]
    return cm.Diferenca(f"Apagar {len(ids)} carga(s)", edificio.id, alterados=tuple(entradas_apagar(edificio, ids)))


def _cabe(laje, lista: str, carga) -> bool:
    """A carga movida continua inteira sobre a laje (D-468 e K.4d: a parte de fora não teria onde apoiar)."""
    from estructo.modelo import elementos as el
    if lista == "cargas_lineares":
        contorno = laje.contorno if el._pontos_validos(laje.contorno) and len(laje.contorno) >= 3 else None
        if contorno is None:
            return False
        furos = [f for f in laje.furos if el._pontos_validos(f) and len(f) >= 3]
        return bool(el._linha_sobre_a_laje(carga.pontos, contorno, furos))
    return not el._problema_da_regiao(laje, carga.regiao)


def _anda(lista: str, carga) -> bool:
    """Só a parede e a carga em região têm posição própria na planta; a adicional (a laje inteira) e a da viga
    seguem o dono."""
    return lista == "cargas_lineares" or bool(getattr(carga, "regiao", None))


def entradas_mover(edificio, ids: Iterable[str], dx: float, dy: float, fora: Iterable[str] = ()) -> list:
    """Entradas que transladam as paredes e as regiões escolhidas. A carga que sai da laje dela e cai inteira noutra
    laje da mesma planta passa para essa laje; a que fica fora de toda laje recusa o comando com a mensagem do
    reservatório («a carga deve estar contida inteiramente na laje»)."""
    from estructo.modelo import comandos as cm
    fora = set(fora)
    depois: dict[str, Any] = {}             # id do dono -> cópia alterada
    antes: dict[str, tuple[str, str, Any]] = {}
    novas: dict[str, list[tuple[str, Any]]] = {}   # id da laje que recebe -> [(lista, carga)]
    tirar: dict[str, dict[str, set[int]]] = {}

    def copia(ident: str):
        if ident not in depois:
            tipo, pav_id, _, obj = cm.localizar(edificio, ident)
            antes[ident] = (tipo, pav_id, obj)
            depois[ident] = copy.deepcopy(obj)
        return depois[ident]

    for dono_id, listas in _por_dono(ids).items():
        if dono_id in fora:
            continue                         # o dono anda inteiro, com as cargas (comandos._transladar)
        tipo, pav_id, _, dono = cm.localizar(edificio, dono_id)
        for lista, indices in listas.items():
            for k in sorted(indices):
                if not 0 <= k < len(getattr(dono, lista)):
                    continue
                carga = copy.deepcopy(getattr(dono, lista)[k])
                if tipo != "Laje" or not _anda(lista, carga):
                    continue
                if lista == "cargas_lineares":
                    carga.pontos = [(round(x + dx, 6), round(y + dy, 6)) for x, y in carga.pontos]
                else:
                    carga.regiao = [(round(x + dx, 6), round(y + dy, 6)) for x, y in carga.regiao]
                if _cabe(dono, lista, carga):
                    getattr(copia(dono_id), lista)[k] = carga
                    continue
                pav = next(p for p in edificio.pavimentos if p.id == pav_id)
                destino = next((x for x in pav.lajes if x.id != dono_id and _cabe(x, lista, carga)), None)
                if destino is None:
                    raise cm.ComandoRecusado(MENSAGEM_FORA)
                tirar.setdefault(dono_id, {}).setdefault(lista, set()).add(k)
                novas.setdefault(destino.id, []).append((lista, carga))
    for dono_id, listas in tirar.items():
        obj = copia(dono_id)
        for lista, indices in listas.items():
            setattr(obj, lista, [c for k, c in enumerate(getattr(obj, lista)) if k not in indices])
    for laje_id, itens in novas.items():
        obj = copia(laje_id)
        for lista, carga in itens:
            getattr(obj, lista).append(carga)
    return [cm.Entrada(i, antes[i][0], antes[i][1], antes=copy.deepcopy(antes[i][2]), depois=d)
            for i, d in depois.items()]


def mover(edificio, ids: Iterable[str], dx: float, dy: float):
    from estructo.modelo import comandos as cm
    alterados = entradas_mover(edificio, ids, dx, dy)
    return cm.Diferenca(f"Mover {len(alterados)} carga(s)", edificio.id, alterados=tuple(alterados))


def substituir(edificio, ident: str, novas: list):
    """Troca as cargas do objeto pelas editadas (natureza, valor, descrição, origem, caso), no mesmo lugar da lista;
    índices a mais saem, cargas a mais vão para o fim."""
    from estructo.modelo import comandos as cm
    _, dono, lista, ks, _ = localizar(edificio, ident)
    cargas = copy.deepcopy(getattr(dono, lista))
    for k, nova in zip(ks, novas):
        cargas[k] = copy.deepcopy(nova)
    sobra = set(ks[len(novas):])
    cargas = [c for k, c in enumerate(cargas) if k not in sobra] + [copy.deepcopy(c) for c in novas[len(ks):]]
    return cm.alterar(edificio, dono.id, **{lista: cargas})
