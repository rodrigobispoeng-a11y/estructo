"""PRE.13f (D-3625): a armadura dos consolos junto da do pilar pré-moldado em «Ferros em 3D», no IFC e no Viewer. Sem Qt.

As barras são as do consolo calculado (`consolo_3d.barras_consolo`), levadas aos eixos da peça do pilar (`pilar_pre_3d`: origem no centro da
seção, x ao longo de b, y ao longo de h, z da ponta de baixo para cima). O pilar não muda de quantidade nem de bitola; o encaixe é o da montagem:
o tirante passa entre as barras do pilar, os laços vão por fora delas, e o estribo do pilar que cairia num ferro do consolo sobe ou desce."""
from __future__ import annotations

import math
from dataclasses import replace
from functools import lru_cache

import numpy as np

from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.colisao.distancia import segmentos
from estructo.colisao.ocorrencias import espacamento_minimo

PASSO = 0.001                    # m, da procura do lugar
CORDA = 0.0005                   # m, da flecha das cordas nas dobras
ENCOSTO = 0.002                  # m, das nervuras de duas barras encostadas
AO_LADO = 0.06                   # m, o quanto uma barra do tirante anda para o lado
ABAIXO = 0.06                    # m, o quanto a armadura de um consolo desce para cruzar a do outro
TOLERANCIA = 0.005               # m, no cobrimento, do laço que desce
NO_ESTRIBO = 0.07                # m, o quanto o estribo do pilar sobe ou desce


def dados(peca, armados: dict) -> list[dict]:
    """Os consolos dimensionados da `Peca` do pilar, em tipos simples; `armados`: {id do consolo: (nome, `ResultadoConsolo`)}."""
    from estructo.colisao.consolo_3d import barras_consolo
    from estructo.geometria.consolo_na_peca import do_pilar
    saida = []
    for x in do_pilar(peca):
        if x.id not in armados:
            continue
        nome, r = armados[x.id]
        us, vs = zip(*x.secao)
        centro = ((min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2)
        face = [sum(p[k] for p in x.face) / 2 - centro[k] for k in (0, 1)]
        barras, _hosp, contatos = barras_consolo(r)
        ordem = {b.id: k for k, b in enumerate(barras)}
        saida.append({"nome": nome, "origem": [*(round(v, 6) for v in face), round(x.base, 6)], "direcao": round(x.direcao, 9),
                      "medidas": [x.b, x.comprimento, x.h_ponta, x.h_misula], "cobrimento": float(r.dados.cobrimento),
                      "barras": [[_peca(b.id), b.marca, float(b.bitola), b.uso, b.fechada, [[float(v) for v in q] for q in b.pontos]]
                                 for b in barras],
                      "contatos": sorted(sorted(ordem[i] for i in par) for par in contatos)})
    return saida


def _peca(ident: str) -> str:
    return ident.partition("#")[2].rstrip("0123456789")


def bitola_do_laco(consolos) -> float:
    """mm, a do laço mais grosso, que recua as barras do pilar como o estribo; 0 sem consolo."""
    return max((bitola for c in consolos for peca, _m, bitola, *_r in c["barras"] if peca == "costura"), default=0.0)


def _toca(a: b3.Barra3D, outra: b3.Barra3D, livre: float = PASSO) -> bool:
    """Os eixos, com as dobras, ficam a menos que os dois raios com as nervuras e `livre` (m)?"""
    folga = (a.diametro() + outra.diametro()) / 2000.0 + livre - 1e-9
    (pa, qa), (pb, qb) = _eixo(a), _eixo(outra)
    if (np.maximum(pa, qa).max(0) + folga < np.minimum(pb, qb).min(0)).any() or (np.maximum(pb, qb).max(0) + folga < np.minimum(pa, qa).min(0)).any():
        return False
    return any(segmentos(p, q, r, s)[0] < folga for p, q in zip(pa.tolist(), qa.tolist()) for r, s in zip(pb.tolist(), qb.tolist()))


def _eixo(b: b3.Barra3D) -> tuple:
    """(pontas de início, pontas de fim) dos trechos retos e das dobras em cordas."""
    p0 = b.pontos[0]
    p, q = _forma(tuple(tuple(round(x - y, 7) for x, y in zip(p, p0)) for p in b.pontos), b.bitola, b.uso, b.fechada, b.papel)
    return p + p0, q + p0


@lru_cache(maxsize=256)
def _forma(pontos, bitola, uso, fechada, papel) -> tuple:
    partes = b3.capsulas(b3.Barra3D("", pontos, bitola=bitola, uso=uso, fechada=fechada, papel=papel), CORDA)
    return np.array([c.a for c in partes]), np.array([c.b for c in partes])


def _trechos(b: b3.Barra3D) -> list[tuple]:
    pontos = (*b.pontos, b.pontos[0]) if b.fechada else b.pontos
    return list(zip(pontos, pontos[1:]))


def _andar(b: b3.Barra3D, v) -> b3.Barra3D:
    return replace(b, pontos=tuple(tuple(p[k] + v[k] for k in range(3)) for p in b.pontos))


def _mais_perto(limite: float, primeiro: float = 0.0):
    """0, e daí para os dois lados, começando pelo lado de `primeiro`."""
    s = -1.0 if primeiro < 0 else 1.0
    yield 0.0
    for k in range(1, int(round(limite / PASSO)) + 1):
        yield s * k * PASSO
        yield -s * k * PASSO


def _no_lugar(c: dict, nome: str) -> list[tuple[str, b3.Barra3D]]:
    (x0, y0, z0), (co, si) = c["origem"], (math.cos(c["direcao"]), math.sin(c["direcao"]))
    saida = []
    for n, (peca, marca, bitola, uso, fechada, pontos) in enumerate(c["barras"], 1):
        saida.append((peca, b3.Barra3D(f"{nome} N{marca}#{n}", tuple((x0 + x * co - y * si, y0 + x * si + y * co, z0 + z) for x, y, z in pontos),
                                       bitola=bitola, uso=uso, papel="estribo" if uso == "estribo" else "longitudinal", fechada=fechada, marca=marca,
                                       elemento=nome, so_choque=peca == "pino")))
    return saida


def _assentar(c: dict, nome: str, fixas: list) -> list[b3.Barra3D]:
    """As barras de um consolo entre as `fixas` (do pilar e dos outros consolos). O tirante anda de lado, com o espaço da norma quando há lugar
    para ele; onde não basta, porque cruza o de um consolo da face vizinha, desce com a barra soldada nele. Sem lugar, a barra fica onde o detalhe
    a põe, e o aviso de colisão mostra."""
    lado = (-math.sin(c["direcao"]), math.cos(c["direcao"]), 0.0)
    pecas = _no_lugar(c, nome)
    ys = [pontos[0][1] for *_x, pontos in c["barras"]]
    por = {nome: [n for n, (p, _b) in enumerate(pecas) if p == nome] for nome in ("tirante", "solda", "pino", "costura", "construtiva")}
    barras = [b for _p, b in pecas]
    pinos = [barras[n] for n in por["pino"]]
    lacos, retas = [x for x in fixas if x.uso == "estribo"], [x for x in fixas if x.uso != "estribo"]     # a dobra encosta no laço do outro
    meia = max((abs(ys[n]) for n in por["tirante"]), default=0.0)

    def de_lado(n: int, b: b3.Barra3D, limite: float, obstaculos, livre: float = PASSO, soltos=(), encostam=()):
        for v in _mais_perto(AO_LADO, -ys[n]):
            q = _andar(b, tuple(v * i for i in lado))
            if abs(ys[n] + v) <= limite + 1e-9 and not any(_toca(q, x, livre) for x in obstaculos) and not any(_toca(q, x) for x in soltos) \
                    and not any(_toca(q, x, -ENCOSTO) for x in encostam):
                return q
        return None

    def tirantes(dz: float) -> dict | None:
        prontas = {n: _andar(barras[n], (0.0, 0.0, -dz)) for n in por["solda"]}
        if any(_toca(b, x) for b in prontas.values() for x in retas):
            return None
        feitos: list = []
        for n in por["tirante"]:
            b = _andar(barras[n], (0.0, 0.0, -dz))
            espacos = (espacamento_minimo(b.bitola, False) + PASSO, 0.015, 0.010, 0.005)      # o da norma ou o maior que couber
            q = de_lado(n, b, meia, [*retas, *feitos], PASSO, pinos, lacos)
            if q is None:
                return None
            q = next((q2 for livre in espacos if (q2 := de_lado(n, b, meia, [*retas, *feitos], livre, pinos, lacos)) is not None), q)
            feitos.append(q)
            prontas[n] = q
        return prontas
    for n, b in next((t for i in range(int(round(ABAIXO / PASSO)) + 1) if (t := tirantes(i * PASSO)) is not None), {}).items():
        barras[n] = b
    # os laços dos consolos opostos, um acima do outro com um diâmetro livre, o que o gancho pede; no próprio consolo, sem entrar nas barras
    suas = [x for x in fixas if x.elemento != fixas[0].elemento and x.uso != "estribo"]
    suas += [barras[n] for nome in ("tirante", "solda", "construtiva") for n in por[nome]]

    def cabe(b: b3.Barra3D) -> bool:
        return not any(_toca(b, x, b.diametro() / 1000.0 + PASSO) for x in lacos) and not any(_toca(b, x, -ENCOSTO) for x in suas)
    _larg, comprimento, _hp, h_misula = c["medidas"]
    tang = h_misula / comprimento

    def ate_a_misula(n: int) -> float:
        """m, o quanto o laço pode descer com o cobrimento da mísula até `TOLERANCIA` menor."""
        pontos, f = c["barras"][n][5], c["barras"][n][2] / 1000.0
        x, z = max(q[0] for q in pontos), pontos[0][2]
        return max((z - tang * x) - (c["cobrimento"] - TOLERANCIA + f / 2) * math.hypot(1.0, tang), 0.0)
    for n in por["costura"]:
        desce = ate_a_misula(n)
        barras[n] = next((q for v in _mais_perto(ABAIXO) if v >= -desce and cabe(q := _andar(barras[n], (0.0, 0.0, v)))), barras[n])
    em_volta = [*retas, *(barras[n] for n in por["tirante"])]
    for n in por["construtiva"]:
        barras[n] = de_lado(n, barras[n], abs(ys[n]), em_volta) or barras[n]
    return barras


def colocar(consolos, do_pilar: list) -> tuple[list, list, set]:
    """(barras, concreto, contatos esperados) dos consolos, com as barras em pé do pilar já no lugar em `do_pilar`."""
    barras, concreto, contatos, vezes = [], [], set(), {}
    # os de faces opostas um depois do outro: os tirantes deles dividem a mesma camada
    em_ordem = sorted(consolos, key=lambda c: (-round(c["origem"][2], 3), abs(math.sin(c["direcao"])) > 0.5))
    for c in em_ordem:
        vezes[c["nome"]] = vezes.get(c["nome"], 0) + 1
        nome = c["nome"] + (f" ({vezes[c['nome']]})" if vezes[c["nome"]] > 1 else "")       # o mesmo consolo em cada repetição do pavimento
        suas = _assentar(c, nome, [*do_pilar, *barras])
        contatos |= {frozenset((suas[i].id, suas[j].id)) for i, j in c["contatos"]}
        contatos |= {frozenset((a.id, x.id)) for a in suas for x in barras if (a.uso == "estribo") != (x.uso == "estribo")}      # dobra no laço
        barras += suas
        largura, comprimento, h_ponta, h_misula = c["medidas"]
        co, si = math.cos(c["direcao"]), math.sin(c["direcao"])
        x0, y0, z0 = c["origem"]
        concreto.append(hp.Prisma(f"Consolo {nome}", ((0.0, 0.0), (comprimento, h_misula), (comprimento, h_ponta + h_misula), (0.0, h_ponta + h_misula)),
                                  largura, origem=(x0 - si * largura / 2, y0 + co * largura / 2, z0), eixo_u=(co, si, 0.0), eixo_v=(0.0, 0.0, 1.0),
                                  cobrimento=c["cobrimento"]))
    return barras, concreto, contatos


def ocupado(barras, b: float, h: float, cobrimento: float) -> list[tuple[float, float]]:
    """[(z0, z1)] em que os ferros dos consolos cruzam a camada de estribo do pilar de seção b × h, com o raio deles."""
    faixas = []
    for x in barras:
        r = x.diametro() / 2000.0
        for p, q in _trechos(x):
            t0, t1 = 0.0, 1.0                                  # o pedaço de dentro da seção
            for k, meia in ((0, b / 2), (1, h / 2)):
                a, d = p[k], q[k] - p[k]
                if abs(d) < 1e-9:
                    t0, t1 = (t0, t1) if abs(a) <= meia else (1.0, 0.0)
                else:
                    u, v = sorted(((-meia - a) / d, (meia - a) / d))
                    t0, t1 = max(t0, u), min(t1, v)
            if t1 <= t0 or abs(q[2] - p[2]) > 0.9 * math.dist(p, q):      # fora, ou em pé, por dentro do estribo
                continue
            if abs(q[2] - p[2]) > 1e-6:                        # inclinada: só onde passa pela camada do estribo, junto da face
                perto = cobrimento + 0.02
                t0 = max(t0, t1 - perto / max(math.dist(p[:2], q[:2]), 1e-9)) if _na_face(p, q, t1, b, h) else t0
                t1 = min(t1, t0 + perto / max(math.dist(p[:2], q[:2]), 1e-9)) if not _na_face(p, q, t1, b, h) else t1
            zs = [p[2] + t * (q[2] - p[2]) for t in (t0, t1)]
            faixas.append((min(zs) - r, max(zs) + r))
    return sorted(faixas)


def _na_face(p, q, t: float, b: float, h: float) -> bool:
    x, y = (p[k] + t * (q[k] - p[k]) for k in (0, 1))
    return abs(abs(x) - b / 2) < 1e-6 or abs(abs(y) - h / 2) < 1e-6


def niveis_livres(niveis, faixas, abaixo, acima) -> list:
    """Os [(z, cinta)] dos estribos fora das `faixas`, o mais perto do lugar de cada um e sem encostar no anterior. `abaixo(cinta)` e
    `acima(cinta)`: m, do eixo do estribo às pontas da camada com os grampos."""
    if not faixas:
        return niveis
    saida, topo = [], -math.inf
    for z, cinta in niveis:
        lo, hi = abaixo(cinta) + PASSO, acima(cinta) + PASSO

        def livre(v, lo=lo, hi=hi, topo=topo):
            return v - lo >= topo and all(v - lo >= z1 or v + hi <= z0 for z0, z1 in faixas)
        z = next((z + v for v in _mais_perto(NO_ESTRIBO) if livre(z + v)), z)
        saida.append((z, cinta))
        topo = z + hi
    return saida
