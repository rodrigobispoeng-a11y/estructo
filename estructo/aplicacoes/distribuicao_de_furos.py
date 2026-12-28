"""AS.7e: a distribuição de um grupo de furos, parafusos ou chumbadores já lançado. Sem Qt.

O grupo guarda o arranjo com que nasceu, as medidas e os eixos do plano dele (`ParafusosMetalicos.distribuicao`). O ponto de partida não se guarda:
sai dos lugares, que andam com as peças. Se os lugares já não são os que a distribuição dá, ela deixa de valer. A do grupo que não guarda nenhuma,
de um arquivo antigo, de outro programa ou de uma ligação, é reconhecida pelos lugares, quando eles fazem uma grade ou um círculo (D-3537).
"""
from __future__ import annotations

import math
from dataclasses import fields, replace

import numpy as np

from estructo.aplicacoes import lancar_pecas as lp
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps

DA_GRADE = ("linhas", "colunas")
CAMPOS = {lp.RETANGULAR: (*DA_GRADE, "passo_v", "passo_h"), lp.CANTO: ("sentido", *DA_GRADE, "passo_v", "passo_h", "borda_v", "borda_h"),
          lp.NO_RETANGULO: ("largura", "altura", *DA_GRADE, "medida", "passo_v", "passo_h", "borda_v", "borda_h"),
          lp.CIRCULAR: ("quantidade", "circulo", "inicio", "abertura")}
TODOS = tuple(dict.fromkeys(("arranjo", *(c for campos in CAMPOS.values() for c in campos))))
_INTEIROS = ("linhas", "colunas", "quantidade")
_TEXTOS = ("arranjo", "sentido", "medida")
TOLERANCIA = 2e-4                # m, do lugar guardado ao que a distribuição dá
MAIOR = 100.0                    # m
_DOS_VALORES = {f.name for f in fields(lp.ValoresDosParafusos)}


def em_uso(d: dict) -> tuple[str, ...]:
    """Os campos que contam nesta distribuição, na ordem da tela."""
    fora = {lp.PELA_BORDA: ("passo_v", "passo_h"), lp.PELO_PASSO: ("borda_v", "borda_h")}[d["medida"]] if d["arranjo"] == lp.NO_RETANGULO else ()
    return tuple(c for c in CAMPOS[d["arranjo"]] if c not in fora)


def da_vista(vista, pontos, v: lp.ValoresDosParafusos) -> dict:
    """O que o grupo lançado nesta vista guarda."""
    pontos = lp._em_pontos(pontos)  # noqa: SLF001
    d = {"arranjo": v.arranjo, **{c: getattr(v, c) for c in CAMPOS[v.arranjo] if c in _DOS_VALORES}}
    if v.arranjo == lp.NO_RETANGULO:
        d["largura"], d["altura"] = (round(abs(pontos[1][k] - pontos[0][k]), 7) for k in (0, 1))
    if v.arranjo == lp.CIRCULAR and v.circulo is None:
        dx, dy = (pontos[1][k] - pontos[0][k] for k in (0, 1))
        d["circulo"], d["inicio"] = round(2 * math.hypot(dx, dy), 7), round(math.degrees(math.atan2(dy, dx)), 7) + 0.0
    return {**d, "u": tuple(map(float, vista.u)), "v": tuple(map(float, vista.v))}


def _valores(d: dict, base: lp.ValoresDosParafusos = lp.ValoresDosParafusos()) -> lp.ValoresDosParafusos:
    return replace(base, **{c: x for c, x in d.items() if c in _DOS_VALORES})


def _no_plano(d: dict) -> np.ndarray:
    """Os lugares nos eixos dela, a partir do centro, do canto ou do canto de baixo do retângulo."""
    pontos = [(0.0, 0.0), (d["largura"], d["altura"])] if d["arranjo"] == lp.NO_RETANGULO else [(0.0, 0.0)]
    return np.array(lp.grade(pontos, _valores(d)), float)


def _eixos(d: dict) -> np.ndarray:
    return np.array([d["u"], d["v"]], float)


def _meio(d: dict) -> np.ndarray:
    """O centro do círculo ou da grade, no plano."""
    if d["arranjo"] == lp.CIRCULAR:
        return np.zeros(2)
    q = _no_plano(d)
    return (q.min(0) + q.max(0)) / 2


def _da_guardada(grupo: ps.ParafusosMetalicos) -> dict | None:
    d = grupo.distribuicao
    if not d:
        return None
    try:
        e, q, p = _eixos(d), _no_plano(d), np.array(grupo.lugares, float)
        if e.shape != (2, 3) or q.shape[0] != len(p) or np.abs(e @ e.T - np.eye(2)).max() > 1e-4 or np.abs(e @ np.array(grupo.direcao)).max() > 1e-3:
            return None
        return d if np.abs(p[0] + (q - q[0]) @ e - p).max() <= TOLERANCIA else None
    except (KeyError, TypeError, ValueError, ArithmeticError, cm.ComandoRecusado):        # de outra versão, ou mexida à mão no arquivo
        return None


def _direcoes(u, direcao) -> dict:
    """Os eixos do plano com o primeiro em `u`, para quem olha do lado da cabeça: a vertical para cima."""
    n = -np.array(direcao, float)
    u = np.array(u, float) - (np.array(u, float) @ n) * n
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    if abs(u[2]) > abs(v[2]) + 0.01:                         # a horizontal da vista é a mais deitada
        u, v = v, -u
    if v[2] < -0.01 or abs(v[2]) <= 0.01 and u @ (1.0, 0.618, 0.0) < 0:
        u, v = -u, -v
    return {"u": tuple((np.round(u, 9) + 0.0).tolist()), "v": tuple((np.round(v, 9) + 0.0).tolist())}


def _da_peca(edificio, grupo: ps.ParafusosMetalicos) -> dict:
    """Os eixos dos lados da peça que o grupo atravessa primeiro; sem peça, os do edifício."""
    d = np.array(grupo.direcao, float)
    ident = next((i for x in pa.pegas(edificio, grupo) for i in x.ids), None)
    if ident is not None:
        chapa = next((c for c in edificio.chapas_metalicas if c.id == ident), None)
        eixo = np.array(chapa.u, float) if chapa is not None else pa.prismas(edificio, {ident})[0].R[:, 0]
        if np.linalg.norm(np.cross(eixo, d)) > 0.1:
            return _direcoes(eixo, d)
    return _direcoes((1.0, 0.0, 0.0) if abs(d[0]) < 0.9 else (0.0, 1.0, 0.0), d)


def _iguais(valores) -> tuple[list[float], float] | None:
    """(as posições sem repetir, o passo) quando todos os vãos são iguais."""
    unicos = []
    for x in sorted(valores):
        if not unicos or x - unicos[-1] > TOLERANCIA:
            unicos.append(float(x))
    vaos = np.diff(unicos)
    if len(vaos) and np.ptp(vaos) > 2 * TOLERANCIA:
        return None
    return unicos, float(np.mean(vaos)) if len(vaos) else 0.0


def reconhecer(edificio, grupo: ps.ParafusosMetalicos) -> dict | None:
    """A grade ou o círculo que os lugares fazem; None quando não fazem nenhum dos dois."""
    p, w = np.array(grupo.lugares, float), np.array(grupo.direcao, float)
    padrao = lp.ValoresDosParafusos()
    um = {"arranjo": lp.RETANGULAR, "linhas": 1, "colunas": 1, "passo_v": padrao.passo_v, "passo_h": padrao.passo_h}
    if len(p) == 1:
        return um | _da_peca(edificio, grupo)
    if np.ptp(p @ w) > TOLERANCIA:                           # não estão num plano perpendicular a eles
        return None
    longe = np.linalg.norm(p - p[0], axis=1)
    longe[0] = math.inf
    perto = p[int(longe.argmin())] - p[0]                    # em toda grade, o vizinho mais próximo está na linha ou na coluna
    if longe.min() <= TOLERANCIA:
        return None
    eixos = _direcoes(perto, w)
    q = p @ _eixos(eixos).T
    xs, ys = (_iguais(q[:, k]) for k in (0, 1))
    if xs and ys and len(xs[0]) * len(ys[0]) == len(p) and len({(round(a / TOLERANCIA / 4), round(b / TOLERANCIA / 4)) for a, b in q}) == len(p):
        return um | {"linhas": len(ys[0]), "colunas": len(xs[0]), "passo_v": round(ys[1], 6) or padrao.passo_v,
                     "passo_h": round(xs[1], 6) or padrao.passo_h} | eixos
    if len(p) < 3:
        return None
    eixos = _da_peca(edificio, grupo)
    q = (p - p.mean(0)) @ _eixos(eixos).T
    raios, giros = np.hypot(*q.T), np.sort(np.arctan2(q[:, 1], q[:, 0]))
    if np.ptp(raios) > TOLERANCIA or np.abs(np.diff(giros) - 2 * math.pi / len(p)).max() * raios.mean() > 2 * TOLERANCIA:
        return None
    return {"arranjo": lp.CIRCULAR, "quantidade": len(p), "circulo": round(2 * float(raios.mean()), 5),
            "inicio": round(math.degrees(math.atan2(q[0][1], q[0][0])), 3) + 0.0, "abertura": 360.0} | eixos


def atual(edificio, grupo: ps.ParafusosMetalicos) -> dict | None:
    """A distribuição que os lugares do grupo têm hoje, guardada ou reconhecida; None quando são livres."""
    return _da_guardada(grupo) or reconhecer(edificio, grupo)


def da_ligacao(edificio, ident: str):
    """A ligação que criou o grupo: os lugares dele mudam nos valores dela."""
    return next((x for x in edificio.ligacoes_metalicas if ident in x.criadas.values()), None)


def _para_outra(d: dict, arranjo: str, n: int, minima: float) -> dict:
    """A distribuição `d` contada de outro jeito: entre grade, canto e retângulo os lugares são os mesmos; entre grade e círculo, um passa pelo outro.
    `minima`: m, a menor distância entre os do círculo, que cresce até ela, de 5 em 5 mm."""
    padrao = lp.ValoresDosParafusos()
    novo = {"arranjo": arranjo, "u": d["u"], "v": d["v"]}
    if arranjo == lp.CIRCULAR:
        q = _no_plano(d)
        lados = np.ptp(q, axis=0)
        n, circulo = max(n, 2), round(float(math.hypot(*lados)), 6) or padrao.circulo
        if circulo * math.sin(math.pi / n) < minima:
            circulo = round(math.ceil(minima / math.sin(math.pi / n) / 0.005) * 0.005, 6)
        return novo | {"quantidade": n, "circulo": circulo, "inicio": 0.0, "abertura": 360.0}
    if d["arranjo"] == lp.CIRCULAR:
        passo = max(0.02, round(d["circulo"] * math.sqrt(0.5) / 0.005) * 0.005)
        d = {"linhas": 2, "colunas": 2, "passo_v": round(passo, 6), "passo_h": round(passo, 6)}
    grade_ = {c: d[c] for c in DA_GRADE}
    passos = {c: d.get(c, getattr(padrao, c)) for c in ("passo_v", "passo_h")}
    bordas = {c: d.get(c, getattr(padrao, c)) for c in ("borda_v", "borda_h")}
    if d.get("arranjo") == lp.NO_RETANGULO:
        passos, bordas = _as_duas_medidas(d)
    novo |= grade_ | passos
    if arranjo == lp.RETANGULAR:
        return novo
    novo |= bordas
    if arranjo == lp.CANTO:
        return novo | {"sentido": d.get("sentido", padrao.sentido)}
    return novo | {"medida": lp.PELA_BORDA, "largura": round((d["colunas"] - 1) * passos["passo_h"] + 2 * bordas["borda_h"], 6),
                   "altura": round((d["linhas"] - 1) * passos["passo_v"] + 2 * bordas["borda_v"], 6)}


def _as_duas_medidas(d: dict) -> tuple[dict, dict]:
    """Os passos e as bordas que o retângulo tem hoje, a medida dada e a que sobra."""
    passos, bordas = {}, {}
    for eixo, lado, n in (("h", d["largura"], d["colunas"]), ("v", d["altura"], d["linhas"])):
        if d["medida"] == lp.PELA_BORDA:
            borda = d[f"borda_{eixo}"]
            passo = (lado - 2 * borda) / (n - 1) if n > 1 else d[f"passo_{eixo}"]
        else:
            passo = d[f"passo_{eixo}"]
            borda = (lado - (n - 1) * passo) / 2
        passos[f"passo_{eixo}"], bordas[f"borda_{eixo}"] = round(passo, 7), round(max(borda, 0.0), 7)
    return passos, bordas


def _conferidos(campos: dict) -> dict:
    saida = {}
    for c, x in campos.items():
        if c not in TODOS:
            raise cm.ComandoRecusado(f"a distribuição não tem {c}. Os campos são {', '.join(TODOS)}")
        if c in _TEXTOS:
            opcoes = {"arranjo": lp.ARRANJOS, "sentido": lp.SENTIDOS, "medida": lp.MEDIDAS_DO_RETANGULO}[c]
            if x not in opcoes:
                raise cm.ComandoRecusado(f"valor desconhecido: {x}. As opções são {', '.join(opcoes)}")
            saida[c] = x
        else:
            x = float(x)
            if not math.isfinite(x) or c in _INTEIROS and x != int(x) or c not in ("inicio", *_INTEIROS) and not 0.0 <= x <= (360.0 if c == "abertura" else MAIOR):
                raise cm.ComandoRecusado("medida ou quantidade fora do intervalo")
            saida[c] = int(x) if c in _INTEIROS else x
    return saida


def _do_grupo(g: ps.ParafusosMetalicos) -> lp.ValoresDosParafusos:
    objeto = lp.FUROS if g.so_furo else lp.CHUMBADORES if g.chumbador else lp.PARAFUSOS
    return lp.ValoresDosParafusos(diametro=g.diametro, objeto=objeto, furo=g.largura_do_furo)


def entre_eles(grupo: ps.ParafusosMetalicos) -> str:
    """A menor distância entre os centros, com o aviso quando é curta para parafusos; vazio com um só."""
    if len(grupo.lugares) < 2:
        return ""
    entre, minima = 1000.0 * lp.mais_perto(grupo.lugares), lp.menor_distancia(_do_grupo(grupo))
    curta = not grupo.so_furo and not grupo.chumbador and entre < minima - 0.05
    return f"{entre:.0f} mm" + (f", menos que 2,7 diâmetros ({minima:.0f} mm)" if curta else "")


def nova(edificio, grupo: ps.ParafusosMetalicos, campos: dict, base: ps.ParafusosMetalicos | None = None) -> dict:
    """Os campos `lugares` e `distribuicao` do grupo com as medidas novas. O centro fica no lugar; no arranjo a partir do canto, o canto. `base`: o
    grupo já com o diâmetro e o tipo que vão mudar junto."""
    campos = _conferidos(campos)
    ligacao = da_ligacao(edificio, grupo.id)
    if ligacao is not None:
        raise cm.ComandoRecusado(f"{grupo.nome} é da ligação {ligacao.nome}: mude os valores dela")
    antes, p = atual(edificio, grupo), np.array(grupo.lugares, float)
    if antes is not None:
        d, fixo = dict(antes), p[0] - _no_plano(antes)[0] @ _eixos(antes)                  # o ponto de partida, no espaço
    elif "arranjo" not in campos:
        raise cm.ComandoRecusado(f"{grupo.nome} não tem uma distribuição regular: escolha antes uma")
    else:                                                    # lugares livres: em volta do meio deles
        padrao = lp.ValoresDosParafusos()
        d = {"arranjo": lp.RETANGULAR, **{c: getattr(padrao, c) for c in CAMPOS[lp.RETANGULAR]}, **_da_peca(edificio, grupo)}
        q = p @ _eixos(d).T
        fixo = p[0] + ((q.min(0) + q.max(0)) / 2 - q[0]) @ _eixos(d)
    e, meio, arranjo = _eixos(d), _meio(d), campos.get("arranjo", d["arranjo"])
    mesmo = arranjo == d["arranjo"] and antes is not None
    if not mesmo:
        d = _para_outra(d, arranjo, len(p), lp.menor_distancia(_do_grupo(base or grupo)) / 1000.0)
    elif campos.get("medida", d.get("medida")) != d.get("medida"):
        passos, bordas = _as_duas_medidas(d)
        d |= passos | bordas
    fora = [c for c in campos if c != "arranjo" and c not in CAMPOS[arranjo]]
    if fora:
        raise cm.ComandoRecusado(f"«{arranjo}» não usa {', '.join(fora)}")
    d = d | campos
    if not (1 <= d.get("linhas", 1) <= 50 and 1 <= d.get("colunas", 1) <= 50 and 2 <= d.get("quantidade", 2) <= 100 and d.get("abertura", 1.0) > 0.0):
        raise cm.ComandoRecusado("medida ou quantidade fora do intervalo")
    if d == antes:
        return {}
    q = _no_plano(d)
    if not (mesmo and arranjo == lp.CANTO):
        fixo = fixo + (meio - _meio(d)) @ e
    lugares = [tuple((np.round(x, 6) + 0.0).tolist()) for x in fixo + q @ e]
    novo = replace(base or grupo, lugares=lugares, distribuicao=d)
    lp.conferir_distancias([tuple(x) for x in q], _valores(d, _do_grupo(novo)))
    if not novo.chumbador and not any(x.trechos for x in pa.pegas(edificio, novo)):
        raise cm.ComandoRecusado("não há peça de aço nesse lugar")
    return {"lugares": lugares, "distribuicao": d}


def entradas_das_bocas(edificio, mudados) -> list:
    """As chapas com as bocas escareadas nos lugares novos. `mudados`: [(grupo como está, lugares novos)]. As de cada grupo se acham na chapa de antes,
    porque o furo novo de um pode cair onde havia o de outro. Com bocas diferentes em cada furo, fica a de cada lugar que não mudou."""
    saida = []
    for c in edificio.chapas_metalicas if mudados else ():
        if not c.escareados:
            continue
        saem, entram = set(), []
        for grupo, lugares in mudados:
            antes, depois = (pa.furos_dos_parafusos(edificio, c, [x]) for x in (grupo, replace(grupo, lugares=list(lugares))))
            delas = [k for k, b in enumerate(c.escareados) if any(math.dist(b[:2], f[:2]) < 0.002 for f in antes)]
            if not delas:
                continue
            formas = sorted({tuple(c.escareados[k][2:]) for k in delas})
            todas = all(sum(math.dist(c.escareados[k][:2], f[:2]) < 0.002 for k in delas) == len(formas) for f in antes)
            saem.update(delas)
            entram += [(round(f[0], 6), round(f[1], 6), *forma) for forma in formas for f in depois] if todas else \
                [c.escareados[k] for k in delas if any(math.dist(c.escareados[k][:2], f[:2]) < 0.002 for f in depois)]
        novas = [*(b for k, b in enumerate(c.escareados) if k not in saem), *entram]
        if saem and novas != c.escareados:
            saida += cm.alterar(edificio, c.id, escareados=novas).alterados
    return saida


def mudar(edificio, ids, **campos) -> cm.Diferenca:
    """A diferença que muda as medidas ou o arranjo dos grupos. Medidas em m, ângulos em graus."""
    grupos, mudados = {g.id: g for g in edificio.parafusos_metalicos}, []
    ids = list(dict.fromkeys(ids))
    if not ids or any(i not in grupos for i in ids):
        raise cm.ComandoRecusado("escolha um grupo de furos, de parafusos ou de chumbadores")
    alterados = []
    for i in ids:
        if mudam := nova(edificio, grupos[i], campos):
            alterados += cm.alterar(edificio, i, **mudam).alterados
            mudados.append((grupos[i], mudam["lugares"]))
    if not alterados:
        raise cm.ComandoRecusado("nada a mudar: a distribuição já é essa")
    alterados += entradas_das_bocas(edificio, mudados)
    return cm.Diferenca(f"Distribuição de {grupos[ids[0]].nome}" if len(ids) == 1 else f"Distribuição de {len(ids)} grupos", edificio.id, alterados=tuple(alterados))
