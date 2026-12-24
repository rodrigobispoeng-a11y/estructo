"""Peso próprio da viga pré-moldada pela seção real, com a capa (PRE.6d, D-2921). Sem Qt.

A peça pesa a seção dela, com o dente e a alma engrossada das pontas; o concreto do local sobre ela pesa junto, porque a peça o
carrega ainda fresco. A parte da capa que ocupa o lugar de uma laje já está no peso da laje.
"""
from __future__ import annotations

import math

from estructo.geometria import poligonos as pg
from estructo.geometria import secoes_pecas as sp
from estructo.geometria.secao_composta import faixas_da_capa

Trecho = tuple[float, float, float]                 # s0, s1 (m, no eixo lançado) e a área que pesa (m²)


def areas_do_pavimento(edificio, pavimento_id: str, ocorrencia: int, criterios=()) -> dict[str, list[Trecho]]:
    """{id da viga: trechos} das vigas com seção de catálogo, dente ou capa nesta repetição. A peça retangular simples e a
    viga moldada no local ficam de fora: valem as regras de peso delas."""
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.modelo.pre_moldado import e_pre_moldado
    if not e_pre_moldado(edificio):
        return {}
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    folga = pc._criterio("pre_moldados_folga_viga", edificio, criterios)
    vista, planta, terminam, _indices = next(x for x in pc.leituras(edificio, pav) if ocorrencia in x[3])
    ids = {v.id for v in planta.vigas if pc.tem_secao_propria(v)}
    if not ids:
        return {}
    recebem = pc.que_recebem(vista, planta, terminam)
    saida: dict[str, list[Trecho]] = {}
    for viga, entrada, _recebem, auxiliar in pc.entradas_da_planta(vista, planta, terminam, ids):
        entrada = pc.com_as_vigas_de_apoio(viga, entrada, recebem, auxiliar)
        trechos = []
        for p, q, x0, x1, dentes, _fora in pc.vaos_da_viga(viga, entrada, recebem, folga, auxiliar):
            partes = pc.trechos_no_eixo(viga, entrada, x0, x1, dentes)
            for k, t in enumerate(partes):
                a, b = x0 + t.s0, x0 + t.s1
                trechos.append((a, b, t.area))
                # a capa vai de face a face dos apoios, por cima da folga da ponta
                a, b = min(p.s, a) if k == 0 else a, max(q.s, b) if k == len(partes) - 1 else b
                capa = _area_da_capa(viga, planta, entrada, t, (a + b) / 2)
                if capa > 0.0:
                    trechos.append((a, b, capa))
        if trechos:
            k = math.cos(entrada.inclinacao)                     # a rampa vem em verdadeira grandeza
            saida[viga.id] = [(a * k, b * k, area / k) for a, b, area in trechos]
    return saida


def area_media(trechos: list[Trecho], s0: float, s1: float) -> float:
    """m², média da área nos pedaços de `s0` a `s1` em que há peça; zero onde não há."""
    soma = coberto = 0.0
    cortes = sorted({s0, s1, *(s for t in trechos for s in t[:2] if s0 < s < s1)})
    for a, b in zip(cortes, cortes[1:]):
        meio = (a + b) / 2
        area = sum(t[2] for t in trechos if t[0] <= meio <= t[1])
        if area > 0.0:
            soma, coberto = soma + area * (b - a), coberto + b - a
    return soma / coberto if coberto > 0.0 else 0.0


def volume(trechos: list[Trecho]) -> float:
    return sum((b - a) * area for a, b, area in trechos)


def _area_da_capa(viga, planta, entrada, trecho, s: float) -> float:
    """m² da capa em `s` sem o que já está no volume da laje: a laje perde a caixa b × h da viga, com o topo no nível dela."""
    faixas = faixas_da_capa(viga, trecho.poligono)
    if not faixas:
        return 0.0
    largura, altura = entrada.secao(s)
    centro = _centro_da_caixa(viga, entrada, s, largura)                 # u, a partir do eixo lançado
    lados = (centro - largura / 2, centro + largura / 2)
    topo = max(v for _u, v in trecho.poligono) + sp.altura_da_capa(viga)         # a caixa que recorta a laje tem o topo no da capa
    u0, u1 = min(f[0] for f in faixas), max(f[1] for f in faixas)
    lajes = _lajes_na_secao(planta, viga, entrada, s, u0, u1)
    cortes = sorted({u for u in (*(f[k] for f in faixas for k in (0, 1)), *lados, *(u for x in lajes for u in x[:2])) if u0 <= u <= u1})
    total = 0.0
    for a, b in zip(cortes, cortes[1:]):
        meio = (a + b) / 2
        partes = [(z0, z1) for x0, x1, z0, z1 in lajes if x0 < meio < x1]
        if lados[0] < meio < lados[1]:
            partes = [q for z0, z1 in partes for q in ((z0, min(z1, topo - altura)), (max(z0, topo), z1))]
        for f0, f1, v0, v1 in faixas:
            if f0 < meio < f1:
                total += (b - a) * max(0.0, v1 - v0 - sum(max(0.0, min(v1, z1) - max(v0, z0)) for z0, z1 in partes))
    return total


def _centro_da_caixa(viga, entrada, s: float, largura: float) -> float:
    from estructo.geometria.solidos import deslocamento_do_centroide
    from estructo.modelo.elementos import excentricidade_do_trecho
    from estructo.modelo.pecas_pre_moldadas import _vertices
    return deslocamento_do_centroide(largura, viga.alinhamento,
                                     excentricidade_do_trecho(viga, sum(1 for x in _vertices(entrada) if x < s)))


def _lajes_na_secao(planta, viga, entrada, s: float, u0: float, u1: float) -> list[tuple[float, float, float, float]]:
    """(u0, u1, base, topo) das lajes que a seção transversal em `s` corta entre u0 e u1; cotas a partir do nível da viga."""
    from estructo.modelo import desnivel_do_nivel
    acumulado, eixo, corte = 0.0, [tuple(map(float, p)) for p in entrada.eixo], None
    alvo = s * math.cos(entrada.inclinacao)
    for p, q in zip(eixo, eixo[1:]):
        comp = math.dist(p, q)
        if comp > pg.TOL and (acumulado + comp >= alvo - 1e-9 or q == eixo[-1]):
            dx, dy = (q[0] - p[0]) / comp, (q[1] - p[1]) / comp
            corte = (p[0] + dx * (alvo - acumulado), p[1] + dy * (alvo - acumulado)), (-dy, dx)
            break
        acumulado += comp
    if corte is None:
        return []
    (x, y), (nx, ny) = corte
    vazios: dict[str, list] = {}
    for a in planta.aberturas:
        vazios.setdefault(a.laje_id, []).append(a.contorno)
    saida = []
    for laje in planta.lajes:
        if len(laje.contorno) < 3:
            continue
        aneis = [laje.contorno, *(f for f in (*(laje.furos or ()), *vazios.get(laje.id, ())) if len(f) >= 3)]
        us = {u0, u1}
        for anel in aneis:
            for a, b in zip(anel, (*anel[1:], anel[0])):
                da, db = ((c[0] - x) * -ny + (c[1] - y) * nx for c in (a, b))          # ao longo do eixo
                if da * db < 0.0:
                    k = da / (da - db)
                    us.add((a[0] + k * (b[0] - a[0]) - x) * nx + (a[1] + k * (b[1] - a[1]) - y) * ny)
        us = sorted(u for u in us if u0 <= u <= u1)
        topo = (desnivel_do_nivel(planta, getattr(viga, "nivel_auxiliar", 0)) - desnivel_do_nivel(planta, getattr(laje, "nivel_auxiliar", 0))
                - float(laje.rebaixo or 0.0))
        for a, b in zip(us, us[1:]):
            q = (x + nx * (a + b) / 2, y + ny * (a + b) / 2)
            if b - a > 1e-9 and pg.ponto_no_poligono(q, aneis[0]) != pg.FORA and all(
                    pg.ponto_no_poligono(q, f) == pg.FORA for f in aneis[1:]):
                saida.append((a, b, topo - float(laje.espessura), topo))
    return saida
