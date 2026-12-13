"""Trecho de viga como no Modelador do TQS: o pedaço do eixo entre dois pontos seguidos (`pontos[i]` → `pontos[i+1]`).

Pedido do Eng. Rodrigo (13/12/2026, rodada no TQS V26 de 12/12): o clique no título da viga escolhe a viga inteira; o
clique na face ou na seção de um vão escolhe só aquele trecho, e o painel altera só ele. A seção do trecho fica em
`Viga.secoes_trecho` (D-411: b, h; D-798: "dfs"; "exc"), que o resto do programa já lê.

Comando de domínio (nome estável, parâmetros serializáveis, PLANEJAMENTO 10.1): `alterar_trecho_viga`.
Sem Qt.
"""
from __future__ import annotations

import copy
import math

from estructo.geometria import poligonos as pg

CAMPOS_TRECHO = ("b", "h", "dfs", "exc")


def numero_de_trechos(viga) -> int:
    return max(len(viga.pontos) - 1, 0)


def trecho_no_ponto(viga, ponto) -> int:
    """Índice (0..n−1) do trecho do eixo mais perto de `ponto` (m); −1 se a viga não tem trecho. No empate (ponto no
    vértice comum), o primeiro."""
    pts = [tuple(p) for p in viga.pontos]
    if len(pts) < 2:
        return -1
    distancias = [pg.distancia_ponto_segmento(tuple(ponto), a, b) for a, b in zip(pts, pts[1:])]
    return min(range(len(distancias)), key=lambda i: (round(distancias[i], 9), i))


def _entrada(viga, indice: int) -> dict | None:
    return next((t for t in (viga.secoes_trecho or []) if isinstance(t, dict) and t.get("trecho") == indice), None)


def secao_do_trecho(viga, indice: int) -> dict[str, float]:
    """b, h, dfs e exc (m) que valem no trecho: os dele em `secoes_trecho`, senão os da viga."""
    t = _entrada(viga, indice) or {}
    return {"b": float(t.get("b", viga.b)), "h": float(t.get("h", viga.h)),
            "dfs": float(t.get("dfs", viga.dfs)), "exc": float(t.get("exc", viga.excentricidade))}


def comprimento_do_trecho(viga, indice: int) -> float:
    a, b = viga.pontos[indice], viga.pontos[indice + 1]
    return math.dist(tuple(a), tuple(b))


def secoes_com_trecho(viga, indice: int, **campos) -> list[dict]:
    """A lista `secoes_trecho` nova com os `campos` (b, h, dfs, exc; m) no trecho `indice`. Valor igual ao da viga não
    fica guardado (o trecho volta a seguir a viga); o trecho que fica igual à viga sai da lista."""
    from estructo.modelo.comandos import ComandoRecusado
    n = numero_de_trechos(viga)
    if not (isinstance(indice, int) and not isinstance(indice, bool) and 0 <= indice < n):
        raise ComandoRecusado(f"{viga.nome}: trecho {indice + 1 if isinstance(indice, int) else indice} não existe "
                              f"(a viga tem {n})")
    estranhos = set(campos) - set(CAMPOS_TRECHO)
    if estranhos:
        raise ComandoRecusado(f"campos do trecho que não existem: {sorted(estranhos)}")
    for nome, valor in campos.items():
        if valor is None:
            continue
        if not (isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)):
            raise ComandoRecusado(f"{nome}: o valor do trecho é um número")
        if nome in ("b", "h") and valor <= 0:
            raise ComandoRecusado(f"{nome}: a seção do trecho é maior que zero")
    atual = secao_do_trecho(viga, indice)
    novo = {k: float(v) for k, v in campos.items() if v is not None}
    valores = {**atual, **novo}
    da_viga = {"b": viga.b, "h": viga.h, "dfs": viga.dfs, "exc": viga.excentricidade}
    entrada: dict = {"trecho": indice}
    # b e h andam juntos (D-411: a entrada tem os dois); dfs e exc só quando diferem da viga
    if abs(valores["b"] - da_viga["b"]) > 1e-9 or abs(valores["h"] - da_viga["h"]) > 1e-9:
        entrada["b"], entrada["h"] = valores["b"], valores["h"]
    for k in ("dfs", "exc"):
        if abs(valores[k] - float(da_viga[k])) > 1e-9:
            entrada[k] = valores[k]
    outras = [copy.deepcopy(t) for t in (viga.secoes_trecho or []) if not (isinstance(t, dict)
                                                                           and t.get("trecho") == indice)]
    if len(entrada) > 1:
        entrada.setdefault("b", valores["b"])           # D-411: a entrada sempre tem b e h
        entrada.setdefault("h", valores["h"])
        outras.append(entrada)
    return sorted(outras, key=lambda t: t.get("trecho", 0))


def alterar_trecho_viga(edificio, viga_id: str, indice: int, b: float | None = None, h: float | None = None,
                        dfs: float | None = None, exc: float | None = None):
    """Altera só o trecho `indice` (0..n−1) da viga: largura `b`, altura `h`, desnível do topo `dfs` (positivo para
    baixo) e excentricidade `exc`, em metros; None mantém. Uma diferença (Ctrl+Z) pelo `alterar` (H.2)."""
    from estructo.modelo.comandos import ComandoRecusado, alterar, localizar
    tipo, _pav, _k, viga = localizar(edificio, viga_id)
    if tipo != "Viga":
        raise ComandoRecusado(f"{viga_id}: não é uma viga")
    if dfs is not None and getattr(viga, "dfs_fim", None) is not None:
        raise ComandoRecusado(f"{viga.nome}: viga inclinada (DFS no fim) não tem desnível por trecho (D-798)")
    nova = secoes_com_trecho(viga, indice, b=b, h=h, dfs=dfs, exc=exc)
    dif = alterar(edificio, viga_id, secoes_trecho=nova)
    return type(dif)(f"Alterar {viga.nome} trecho {indice + 1}", dif.edificio_id, criados=dif.criados,
                     alterados=dif.alterados, apagados=dif.apagados)
