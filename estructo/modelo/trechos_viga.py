"""Trecho de viga como no Modelador do TQS: o pedaço do eixo entre dois pontos seguidos (`pontos[i]` → `pontos[i+1]`).

Pedido do Eng. Rodrigo (13/12/2026, rodada no TQS V26 de 12/12): o clique no título da viga escolhe a viga inteira; o
clique na face ou na seção de um vão escolhe só aquele trecho, e o painel altera só ele. A seção do trecho fica em
`Viga.secoes_trecho` (D-411: b, h; D-798: "dfs"; D-2927: "exc"; todos no lugar do valor da viga), que o resto do
programa já lê.

Comando de domínio (nome estável, parâmetros serializáveis, PLANEJAMENTO 10.1): `alterar_trecho_viga`.
Sem Qt.
"""
from __future__ import annotations

import contextlib
import copy
import dataclasses
import math
from types import SimpleNamespace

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
    if (_entrada(viga, indice) or {}).get("inercia"):       # D-1622: a inércia própria do trecho não muda com a seção
        entrada["inercia"] = copy.deepcopy(_entrada(viga, indice)["inercia"])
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


# --- vão: o pedaço do eixo entre dois apoios (13/12/2026, correção do Eng. Rodrigo) ------------------------------------
# No TQS o clique na face escolhe o vão entre apoios, não o trecho entre dois vértices: uma viga reta por três pilares
# tem dois vãos e um vértice só em cada ponta. Aqui o vão termina nos vértices da poligonal e no meio de cada pilar que
# o eixo atravessa (o apoio, `impossivel_dimensionar.apoios_da_viga`). Apoio em outra viga ainda não divide o vão
# (hipótese registrada: o vão fica maior, nunca muda o que o engenheiro não escolheu fora dele).
TOL = 1e-6


def _abscissas_dos_vertices(pts) -> list[float]:
    s, saida = 0.0, [0.0]
    for a, b in zip(pts, pts[1:]):
        s += math.dist(a, b)
        saida.append(s)
    return saida


_MEMORIA: dict | None = None


@contextlib.contextmanager
def memoria():
    """IU.F114 (15/12/2026, selecionar com um clique ≤ 50 ms): dentro do bloco (uma ação da tela em que o modelo não
    muda, como o clique que seleciona uma viga), os vãos de cada viga são contados uma vez: o clique pedia os da mesma
    viga ~11 vezes (trecho, grips, painel de propriedades). Blocos aninhados usam a memória do de fora."""
    global _MEMORIA
    if _MEMORIA is not None:
        yield
        return
    _MEMORIA = {}
    try:
        yield
    finally:
        _MEMORIA = None


def cortes_dos_vaos(edificio, viga) -> list[float]:
    """Abscissas (m, ao longo do eixo, de 0 ao comprimento) que limitam os vãos: os vértices e o meio de cada pilar."""
    memo = _MEMORIA
    if memo is None:
        return _cortes_dos_vaos(edificio, viga)
    chave = (id(edificio), id(viga), tuple(tuple(map(float, p)) for p in viga.pontos))
    achado = memo.get(chave)
    if achado is None or achado[0] is not edificio or achado[1] is not viga:
        achado = memo[chave] = (edificio, viga, _cortes_dos_vaos(edificio, viga))
    return list(achado[2])


def _cortes_dos_vaos(edificio, viga) -> list[float]:
    from estructo.aplicacoes.impossivel_dimensionar import apoios_da_viga
    from estructo.modelo.comandos import localizar
    pts = [tuple(map(float, p)) for p in viga.pontos]
    if len(pts) < 2:
        return []
    vertices = _abscissas_dos_vertices(pts)
    try:
        _t, pav, _k, _v = localizar(edificio, viga.id)
        pav_id = pav if isinstance(pav, str) else getattr(pav, "id", "")
    except Exception:                                   # noqa: BLE001 (viga fora do edifício: só os vértices)
        pav_id = ""
    L = vertices[-1]
    # o pilar da ponta (o eixo começa ou acaba dentro dele) não divide: é o apoio do primeiro ou do último vão
    meios = [(s0 + s1) / 2 for s0, s1, _n in apoios_da_viga(edificio, pav_id, viga)
             if s0 > TOL and s1 < L - TOL] if pav_id else []
    cortes: list[float] = []
    for s in sorted(vertices + meios):
        if not cortes or s - cortes[-1] > TOL:
            cortes.append(s)
    return cortes


def vaos_da_viga(edificio, viga) -> list[tuple[float, float]]:
    """(s0, s1) de cada vão, em ordem ao longo do eixo."""
    c = cortes_dos_vaos(edificio, viga)
    return list(zip(c, c[1:]))


def _abscissa_do_ponto(pts, ponto) -> float:
    """Abscissa (m) da projeção de `ponto` no eixo (o trecho mais perto, como `trecho_no_ponto`)."""
    i = max(trecho_no_ponto(SimpleNamespace(pontos=pts), ponto), 0)
    a, b = pts[i], pts[i + 1]
    L = math.dist(a, b)
    t = 0.0 if L <= 0 else max(0.0, min(1.0, ((ponto[0] - a[0]) * (b[0] - a[0]) + (ponto[1] - a[1]) * (b[1] - a[1]))
                                         / (L * L)))
    return _abscissas_dos_vertices(pts)[i] + t * L


def vao_no_ponto(edificio, viga, ponto, vaos=None) -> int:
    """Índice do vão de `ponto` (m); −1 se a viga não tem eixo. No corte comum, o primeiro. `vaos`: os já
    calculados (`vaos_da_viga`), para o cursor não refazer a conta a cada movimento."""
    pts = [tuple(map(float, p)) for p in viga.pontos]
    vaos = vaos_da_viga(edificio, viga) if vaos is None else vaos
    if not vaos:
        return -1
    s = _abscissa_do_ponto(pts, tuple(ponto))
    return next((k for k, (s0, s1) in enumerate(vaos) if s <= s1 + TOL), len(vaos) - 1)


def ponto_na_abscissa(pts, s: float) -> tuple[float, float]:
    acum = _abscissas_dos_vertices(pts)
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        if s <= acum[i + 1] + TOL or i == len(pts) - 2:
            L = acum[i + 1] - acum[i]
            t = 0.0 if L <= 0 else (s - acum[i]) / L
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
    return pts[-1]


def trecho_da_abscissa(pts, s: float) -> int:
    """O trecho (pontos[i] → pontos[i+1]) que contém o meio de um vão em `s`."""
    acum = _abscissas_dos_vertices(pts)
    return next((i for i in range(len(pts) - 1) if s <= acum[i + 1] + TOL), len(pts) - 2)


def secao_do_vao(edificio, viga, indice: int, vaos=None) -> dict[str, float]:
    """`vaos`: os de `vaos_da_viga` já contados (IU.F115: a planta os guarda), para não refazer os apoios."""
    s0, s1 = (vaos_da_viga(edificio, viga) if vaos is None else vaos)[indice]
    return secao_do_trecho(viga, trecho_da_abscissa([tuple(p) for p in viga.pontos], (s0 + s1) / 2))


def extremos_do_vao(edificio, viga, indice: int, vaos=None) -> tuple[tuple[float, float], tuple[float, float]]:
    pts = [tuple(map(float, p)) for p in viga.pontos]
    s0, s1 = (vaos_da_viga(edificio, viga) if vaos is None else vaos)[indice]
    return ponto_na_abscissa(pts, s0), ponto_na_abscissa(pts, s1)


def dividir_no_vao(viga, s0: float, s1: float) -> tuple[list, list, int]:
    """Pontos e `secoes_trecho` com vértices (alinhados, a geometria não muda) em s0 e s1, e o índice do trecho que
    fica sendo exatamente o vão. O trecho dividido passa a seção dele às duas partes."""
    pts = [tuple(map(float, p)) for p in viga.pontos]
    secoes = {t["trecho"]: dict(t) for t in (viga.secoes_trecho or []) if isinstance(t, dict) and "trecho" in t}
    for s in (s0, s1):
        acum = _abscissas_dos_vertices(pts)
        if any(abs(s - a) <= TOL for a in acum):
            continue
        i = trecho_da_abscissa(pts, s)
        novo = ponto_na_abscissa(pts, s)
        pts.insert(i + 1, novo)
        secoes = {(k + 1 if k > i else k): v for k, v in secoes.items()}
        if i in secoes:
            secoes[i + 1] = dict(secoes[i])
        for k, v in secoes.items():
            v["trecho"] = k
    acum = _abscissas_dos_vertices(pts)
    indice = next(i for i, a in enumerate(acum) if abs(a - s0) <= TOL)
    return [list(p) for p in pts], [secoes[k] for k in sorted(secoes)], indice


def alterar_vao_viga(edificio, viga_id: str, indice: int, b: float | None = None, h: float | None = None,
                     dfs: float | None = None, exc: float | None = None):
    """Altera só o vão `indice` (0..n−1, entre apoios) da viga: põe vértices alinhados nas pontas do vão, quando
    faltam, e grava a seção no trecho que fica sendo o vão. Uma diferença (Ctrl+Z) pelo `alterar` (H.2)."""
    from estructo.modelo.comandos import ComandoRecusado, alterar, localizar
    tipo, _pav, _k, viga = localizar(edificio, viga_id)
    if tipo != "Viga":
        raise ComandoRecusado(f"{viga_id}: não é uma viga")
    vaos = vaos_da_viga(edificio, viga)
    if not (isinstance(indice, int) and not isinstance(indice, bool) and 0 <= indice < len(vaos)):
        raise ComandoRecusado(f"{viga.nome}: vão {indice + 1 if isinstance(indice, int) else indice} não existe "
                              f"(a viga tem {len(vaos)})")
    if dfs is not None and getattr(viga, "dfs_fim", None) is not None:
        raise ComandoRecusado(f"{viga.nome}: viga inclinada (DFS no fim) não tem desnível por trecho (D-798)")
    pontos, secoes, trecho = dividir_no_vao(viga, *vaos[indice])
    provisoria = copy.copy(viga)
    provisoria.pontos, provisoria.secoes_trecho = pontos, secoes
    nova = secoes_com_trecho(provisoria, trecho, b=b, h=h, dfs=dfs, exc=exc)
    campos = {"secoes_trecho": nova}
    if len(pontos) != len(viga.pontos):
        campos["pontos"] = pontos
    dif = alterar(edificio, viga_id, **campos)
    return type(dif)(f"Alterar {viga.nome} vão {indice + 1}", dif.edificio_id, criados=dif.criados,
                     alterados=dif.alterados, apagados=dif.apagados)


# --- PRE.6f (D-2927): o que a viga guarda por trecho ou por abscissa, ao dividir, unir e espelhar -----------------------
FOLGA_DESNIVEL = 1e-3        # m: diferença de desnível que ainda é a mesma reta
CAMPOS_DA_SECAO = ("b", "h", "dfs", "dfs_fim", "excentricidade", "alinhamento", "secoes_trecho", "cargas")
CAMPOS_DA_PECA = ("secao_peca", "peca_alma", "peca_bs", "peca_hs", "peca_ms", "peca_bi", "peca_hi", "peca_mi", "peca_macico")


def _entradas(viga) -> dict[int, dict]:
    return {t["trecho"]: t for t in viga.secoes_trecho or [] if isinstance(t, dict) and "trecho" in t}


def _sem_desnivel(entrada: dict) -> dict:
    """A entrada do trecho da viga inclinada: o desnível é o da viga, e o repetido no trecho deixaria de valer na outra parte."""
    return {k: v for k, v in entrada.items() if k != "dfs"}


def _numeradas(entradas) -> list[dict]:
    return [dict(copy.deepcopy(t), trecho=i) for i, t in enumerate(entradas) if t]


def _no_intervalo(cargas, s0: float, s1: float) -> list:
    """As cargas da viga no pedaço de s0 a s1, medidas a partir de s0; a da viga inteira segue inteira."""
    saida = []
    for c in cargas:
        if c.trecho is None:
            saida.append(copy.deepcopy(c))
            continue
        a, b = max(float(c.trecho[0]), s0), min(float(c.trecho[1]), s1)
        if b - a > TOL:
            saida.append(dataclasses.replace(copy.deepcopy(c), trecho=(a - s0, b - s0)))
    return saida


def _trecho_da_carga(c):
    """O trecho da carga; na exceção lida do arquivo, a carga é um dicionário."""
    return c.get("trecho") if isinstance(c, dict) else c.trecho


def _cargas_ao_contrario(cargas, total: float) -> list:
    saida = []
    for c in cargas:
        if (t := _trecho_da_carga(c)) is not None:
            t = (max(total - t[1], 0.0), total - t[0])
            c = {**c, "trecho": t} if isinstance(c, dict) else dataclasses.replace(c, trecho=t)
        saida.append(c)
    return saida


def ao_dividir(viga, corte: float, antes, depois) -> tuple[dict, dict]:
    """Os campos das duas partes de eixos `antes` e `depois` da viga cortada na abscissa `corte`: a seção de cada trecho, o
    desnível do topo no corte, na viga inclinada, e as cargas em trecho."""
    pts = [tuple(map(float, p)) for p in viga.pontos]
    total, entradas = pg.comprimento(pts), _entradas(viga)
    if viga.dfs_fim is not None:
        entradas = {i: _sem_desnivel(t) for i, t in entradas.items()}
    campos = []
    for eixo, s0, s1 in ((antes, 0.0, corte), (depois, corte, total)):
        acum = [s0 + s for s in _abscissas_dos_vertices(eixo)]
        campos.append({"secoes_trecho": _numeradas(entradas.get(trecho_da_abscissa(pts, (a + b) / 2)) for a, b in zip(acum, acum[1:])),
                       "cargas": _no_intervalo(viga.cargas, s0, s1)})
    if viga.dfs_fim is not None:
        no_corte = round(viga.dfs + (viga.dfs_fim - viga.dfs) * corte / total, 9)
        campos[0]["dfs_fim"] = campos[1]["dfs"] = no_corte
    return campos[0], campos[1]


def _desnivel_unido(vigas, nomes: str) -> dict:
    """`dfs` e `dfs_fim` da viga unida, com `vigas` = [(comprimento, desnível no início, no fim ou None)] na ordem do eixo."""
    from estructo.modelo.comandos import ComandoRecusado
    (l1, a, b), (l2, c, d) = vigas
    if b is None and d is None:
        return {}
    b, d = a if b is None else b, c if d is None else d
    na_reta = a + (d - a) * l1 / (l1 + l2)
    if max(abs(b - na_reta), abs(c - na_reta)) > FOLGA_DESNIVEL:
        raise ComandoRecusado(f"{nomes} não ficam na mesma reta inclinada: iguale o desnível no encontro e a inclinação antes de unir")
    return {"dfs": a, "dfs_fim": d}


def ao_unir(fica, sai, depois: bool, invertida: bool) -> tuple[dict, bool]:
    """Os campos da viga unida e se a seção muda no encontro (o vértice dele tem de ficar). A viga `sai` entra depois do fim
    ou antes do início da que `fica`, `invertida` se o sentido dela é o contrário. Cada trecho mantém a seção, o desnível, o
    lugar em planta e as cargas que tinha."""
    from estructo.geometria.solidos import deslocamento_do_centroide
    from estructo.modelo.comandos import ComandoRecusado
    from estructo.modelo.elementos import dfs_do_trecho, excentricidade_do_trecho
    nomes = f"{fica.nome} e {sai.nome}"
    if fica.nivel_auxiliar != sai.nivel_auxiliar:
        raise ComandoRecusado(f"{nomes} estão em níveis diferentes da planta: iguale o nível antes de unir")
    lado = {"Direita": "Esquerda", "Esquerda": "Direita"}[sai.peca_lado] if invertida else sai.peca_lado
    da_peca = CAMPOS_DA_PECA[:1] if fica.secao_peca == sai.secao_peca == "Retangular" else CAMPOS_DA_PECA
    if any(getattr(fica, c) != getattr(sai, c) for c in da_peca) or fica.secao_peca.startswith("L") and fica.peca_lado != lado:
        raise ComandoRecusado(f"{nomes} têm seções de peça diferentes: iguale a seção antes de unir")
    if (fica.dfs_fim is not None or sai.dfs_fim is not None) and any(
            abs(float(t.get("dfs", v.dfs)) - v.dfs) > 1e-9 for v in (fica, sai) for t in _entradas(v).values()):
        raise ComandoRecusado(f"{nomes}: uma é inclinada e a outra tem desnível por trecho; iguale o desnível antes de unir")
    if invertida:
        _sem_excecao_de_lado(fica, nomes)
    lf, ls = (pg.comprimento([tuple(map(float, p)) for p in v.pontos]) for v in (fica, sai))

    n, proprias = numero_de_trechos(sai), _entradas(sai)
    da_que_sai = []
    for i in range(n):
        t = proprias.get(i, {})
        b, h = float(t.get("b", sai.b)), float(t.get("h", sai.h))
        centro = deslocamento_do_centroide(b, sai.alinhamento, excentricidade_do_trecho(sai, i)) * (-1.0 if invertida else 1.0)
        entrada = {"b": b, "h": h}
        extras = {"dfs": dfs_do_trecho(sai, i) if sai.dfs_fim is None and fica.dfs_fim is None else fica.dfs,
                  "exc": round(centro - deslocamento_do_centroide(b, fica.alinhamento), 9)}
        entrada |= {k: v for k, v in extras.items() if abs(v - {"dfs": fica.dfs, "exc": fica.excentricidade}[k]) > 1e-9}
        if t.get("inercia"):
            entrada["inercia"] = t["inercia"]
        da_que_sai.append(entrada if len(entrada) > 2 or (b, h) != (fica.b, fica.h) else None)
    fora = {"trecho"} if fica.dfs_fim is None and sai.dfs_fim is None else {"trecho", "dfs"}
    da_que_fica = [{k: v for k, v in e.items() if k not in fora} if (e := _entradas(fica).get(i)) else None
                   for i in range(numero_de_trechos(fica))]
    if invertida:
        da_que_sai.reverse()
    trechos = da_que_fica + da_que_sai if depois else da_que_sai + da_que_fica
    k = len(da_que_fica if depois else da_que_sai)
    muda = trechos[k - 1] != trechos[k]

    d_sai = (sai.dfs, sai.dfs_fim) if not invertida or sai.dfs_fim is None else (sai.dfs_fim, sai.dfs)
    ordem = [(lf, fica.dfs, fica.dfs_fim), (ls, *d_sai)]
    campos = _desnivel_unido(ordem if depois else ordem[::-1], nomes)
    campos["secoes_trecho"] = trechos
    da_sai = _cargas_ao_contrario(copy.deepcopy(sai.cargas), ls) if invertida else copy.deepcopy(sai.cargas)
    campos["cargas"] = _cargas_unidas(*(((fica.cargas, lf), (da_sai, ls)) if depois else ((da_sai, ls), (fica.cargas, lf))))
    return campos, muda


def _sem_excecao_de_lado(viga, nomes: str) -> None:
    """Vigas desenhadas em sentidos contrários: a face e a excentricidade trocam de lado, e a exceção de seção, igual nas duas,
    daria outro lugar ou outra seção à que entra ao contrário. Só passa com o eixo no meio da seção, na viga e na exceção."""
    from estructo.modelo.comandos import ComandoRecusado
    for ocorrencia, campos in (viga.excecoes or {}).items():
        if not {*CAMPOS_DA_SECAO} & set(campos):
            continue
        for lado, exc in ((viga.alinhamento, viga.excentricidade),
                          (campos.get("alinhamento", viga.alinhamento), campos.get("excentricidade", viga.excentricidade))):
            if lado != "Eixo" or abs(exc or 0.0) > 1e-9:
                raise ComandoRecusado(f"{nomes} têm sentidos contrários e exceção de seção fora do eixo na ocorrência {ocorrencia}: "
                                      "tire a exceção antes de unir")


def fechar_uniao(campos: dict, encontro: int | None) -> dict:
    """Numera os trechos da viga unida; `encontro`: o vértice que saiu, com os dois trechos dele iguais."""
    trechos = list(campos["secoes_trecho"])
    if encontro is not None:
        del trechos[encontro]
    return {**campos, "secoes_trecho": _numeradas(trechos)}


def _cargas_unidas(primeira, segunda) -> list:
    """As cargas das duas vigas, [(cargas, comprimento)] na ordem do eixo, cada uma no pedaço em que estava. A que continua
    igual do outro lado do encontro é uma só."""
    (cargas_1, l1), (cargas_2, l2) = primeira, segunda
    saida = [dataclasses.replace(copy.deepcopy(c), trecho=c.trecho or (0.0, l1)) for c in cargas_1]
    for c in cargas_2:
        a, b = c.trecho or (0.0, l2)
        nova = dataclasses.replace(copy.deepcopy(c), trecho=(a + l1, b + l1))
        igual = next((i for i, x in enumerate(saida) if abs(x.trecho[1] - nova.trecho[0]) <= TOL and abs(nova.trecho[0] - l1) <= TOL
                      and dataclasses.replace(x, trecho=nova.trecho) == nova), None)
        if igual is None:
            saida.append(nova)
        else:
            saida[igual].trecho = (saida[igual].trecho[0], nova.trecho[1])
    return [dataclasses.replace(c, trecho=None) if c.trecho[0] <= TOL and c.trecho[1] >= l1 + l2 - TOL else c for c in saida]


def ao_espelhar(viga) -> None:
    """Troca, no lugar, as pontas do que a viga guarda por trecho, com os `pontos` já em ordem inversa, também nas exceções
    por ocorrência. O lado em planta não muda: a ordem inversa e o espelho se anulam."""
    def trocar(o, pontos) -> None:
        n = max(len(pontos) - 1, 0)
        limpa = _sem_desnivel if o.dfs_fim is not None else dict
        o.secoes_trecho = sorted((dict(limpa(t), trecho=n - 1 - t["trecho"]) if isinstance(t, dict) and "trecho" in t else t
                                  for t in o.secoes_trecho or []), key=lambda t: t.get("trecho", 0) if isinstance(t, dict) else 0)
        o.cargas = _cargas_ao_contrario(o.cargas, pg.comprimento([tuple(map(float, p)) for p in pontos]))
        if o.dfs_fim is not None:
            o.dfs, o.dfs_fim = o.dfs_fim, o.dfs
    campos = ("dfs", "dfs_fim", "secoes_trecho", "cargas")
    antes = {c: getattr(viga, c) for c in campos}
    trocar(viga, viga.pontos)
    for exc in viga.excecoes.values():
        if not isinstance(exc, dict) or not {*campos} & set(exc):
            continue
        o = SimpleNamespace(**{c: exc.get(c, antes[c]) for c in campos})
        trocar(o, exc.get("pontos") or viga.pontos)
        mudam = {*campos} & set(exc)
        if {"dfs", "dfs_fim"} & mudam and (o.dfs_fim is not None or antes["dfs_fim"] is not None):
            mudam |= {"dfs", "dfs_fim"}
        exc.update({c: getattr(o, c) for c in mudam})


def sem_excecao_para_dividir(viga) -> None:
    """O desnível da ponta, a seção por trecho e a carga em trecho de uma ocorrência não sabem em qual parte ficar."""
    from estructo.modelo.comandos import ComandoRecusado
    for ocorrencia, campos in (viga.excecoes or {}).items():
        inclinada = campos.get("dfs_fim", viga.dfs_fim) is not None and {"dfs", "dfs_fim"} & set(campos)
        em_trecho = any(_trecho_da_carga(c) is not None for c in campos.get("cargas") or [])
        if inclinada or em_trecho or "secoes_trecho" in campos:
            raise ComandoRecusado(f"{viga.nome} tem exceção de seção, desnível ou carga por trecho na ocorrência {ocorrencia}: tire a exceção antes")


def sem_excecao_para_unir(a, b) -> None:
    """A exceção vale na viga inteira: a de seção ou desnível só passa se for igual nas duas vigas, iguais também fora dela e sem
    seção por trecho nem inclinação; a de peça, capa ou nível, se for igual nas duas."""
    from estructo.modelo.comandos import ComandoRecusado

    def so(v, nomes) -> dict:
        return {o: x for o, c in (v.excecoes or {}).items() if (x := {k: c[k] for k in nomes if k in c})}
    da_peca = (*CAMPOS_DA_PECA, "peca_lado", "nivel_auxiliar", "capa_h", "capa_b", "capa_alma_h", "capa_alma_b", "capa_ligacao",
               "alca_ponta")
    if so(a, da_peca) != so(b, da_peca):
        raise ComandoRecusado(f"{a.nome} e {b.nome} têm exceções de peça, capa ou nível diferentes: iguale as exceções antes de unir")
    de_a, de_b = so(a, CAMPOS_DA_SECAO), so(b, CAMPOS_DA_SECAO)
    if (de_a or de_b) and (de_a != de_b or any(getattr(a, c) != getattr(b, c) for c in CAMPOS_DA_SECAO)
                           or a.secoes_trecho or a.dfs_fim is not None
                           or any({"dfs_fim", "secoes_trecho", "cargas"} & set(x) for x in de_a.values())):
        raise ComandoRecusado(f"{a.nome} e {b.nome} têm exceções de seção, desnível ou carga por ocorrência: tire as exceções antes de unir")
