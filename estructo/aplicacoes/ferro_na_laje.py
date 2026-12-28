"""TK.4e (D-3656): barras de fora do Estructo na planta de armação da laje, no lugar em que estão. Sem Qt.

A planta mostra uma barra do grupo, com as dobras rebatidas como as outras dela (na horizontal, para cima; na vertical, para a esquerda: a dobra que
desce vai para o outro lado), e a faixa da primeira à última barra, meio espaçamento além delas. A barra inclinada em relação à laje entra na direção
dela, com a faixa perpendicular (TK.4f, D-3658).
"""
from __future__ import annotations

import math
from dataclasses import replace
from itertools import product

from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho.comandos_documento import ComandoRecusado
from estructo.desenho.fonte_romans import largura_do_texto

PLANO = 0.010             # m: fora do plano da barra, ou desalinhada das outras
FRACOES = (0.75, 0.25, 0.8, 0.2, 0.7, 0.3, 0.9, 0.1, 0.6, 0.4, 0.5)       # onde a faixa cruza a barra
CANDIDATAS = 15
FOLGA_MM = 0.7            # em volta dos textos da barra, no papel


def direcao(a, b) -> tuple[float, float]:
    """A direção de a para b em planta, no sentido de leitura (para a direita ou, na vertical, para cima). A quase paralela a x ou a y fica paralela."""
    d = math.dist(a[:2], b[:2])
    if d < 1e-9:
        return 1.0, 0.0
    ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
    if abs(uy) * d <= PLANO:
        return 1.0, 0.0
    if abs(ux) * d <= PLANO:
        return 0.0, 1.0
    return (ux, uy) if ux > 0 else (-ux, -uy)


def ao_longo(q, u) -> float:
    return q[0] * u[0] + q[1] * u[1]


def ao_lado(q, u) -> float:
    """A coordenada na normal de `u`: para cima na barra horizontal e para a esquerda na vertical, como as dobras rebatidas da positiva."""
    return q[1] * u[0] - q[0] * u[1]


def no_plano(s: float, t: float, u) -> tuple[float, float]:
    """O ponto da planta que está a `s` ao longo de `u` e a `t` na normal."""
    return round(s * u[0] - t * u[1], 5), round(s * u[1] + t * u[0], 5)


def deitada(pontos) -> tuple[int, tuple[float, float], float]:
    """(trecho deitado mais longo, direção dele em planta, onde ele está na normal)."""
    k = max(range(len(pontos) - 1), key=lambda j: math.dist(pontos[j], pontos[j + 1]))
    a, b = pontos[k], pontos[k + 1]
    if abs(b[2] - a[2]) > PLANO:
        raise ComandoRecusado("o trecho mais longo da barra não está deitado na laje; lance-a no detalhe")
    u = direcao(a, b)
    if any(abs(ao_lado(q, u) - ao_lado(a, u)) > PLANO for q in pontos):
        raise ComandoRecusado("as dobras da barra não estão em pé; lance-a no detalhe")
    return k, u, (ao_lado(a, u) + ao_lado(b, u)) / 2


def altura(pontos) -> float:
    """O z do trecho mais longo."""
    k = max(range(len(pontos) - 1), key=lambda j: math.dist(pontos[j], pontos[j + 1]))
    return (pontos[k][2] + pontos[k + 1][2]) / 2


def alinhadas(a, b) -> bool:
    """Na mesma direção e com as pontas na mesma linha: cabem na mesma faixa."""
    (k, u, _t), (j, v, _w) = deitada(a), deitada(b)
    comprimento = math.dist(a[k], a[k + 1])
    return abs(u[0] * v[1] - u[1] * v[0]) * comprimento <= PLANO and all(
        abs(p - q) <= PLANO for p, q in zip(sorted(ao_longo(q, u) for q in a[k:k + 2]), sorted(ao_longo(q, u) for q in b[j:j + 2])))


def na_planta(doc, marca: int, eixos: list, bitola: float, aco: str, sem: str = "") -> fdz.Ferro:
    """O ferro que representa as barras `eixos` (m, no sistema da planta), onde o desenho está mais livre. `sem`: o id do ferro que ele substitui."""
    if not all(alinhadas(eixos[0], p) for p in eixos):
        raise ComandoRecusado("as barras não têm as pontas na mesma linha; lance-as no detalhe")
    _k, u, _t = deitada(eixos[0])
    deitadas = sorted(((deitada(p)[0], sum(ao_lado(q, u) for q in p) / len(p), p) for p in eixos), key=lambda q: q[1])
    onde = [q[1] for q in deitadas]
    n, vaos = len(onde), [b - a for a, b in zip(onde, onde[1:])]
    if n > 1 and (min(vaos) <= 0.001 or max(vaos) - min(vaos) > 0.2 * max(vaos)):
        raise ComandoRecusado("as barras não têm um espaçamento só; separe-as em grupos no Tekla ou lance-as no detalhe")
    s = round((onde[-1] - onde[0]) / (n - 1), 3) if n > 1 else 0.10

    def candidatos():
        # a do meio primeiro: no empate, fica a mais perto dela
        ordem = sorted(range(n), key=lambda j: abs(j - (n - 1) / 2))
        for i, j in enumerate(ordem[::max(1, math.ceil(n / CANDIDATAS))]):
            k, t, p = deitadas[j]
            pontos = [no_plano(ao_longo(q, u), t + q[2] - p[k][2], u) for q in p]
            a, b = sorted((ao_longo(p[k], u), ao_longo(p[k + 1], u)))
            for m, fr in enumerate(FRACOES):
                meio = a + fr * (b - a)
                pontas = [(meio, onde[0] - s / 2), (meio, onde[-1] + s / 2)] if n > 1 else [(meio, t)] * 2
                f = fdz.Ferro(pontos=pontos, bitola=float(bitola), aco=aco, marca=marca, tipo="generico",
                              faixa=[*sorted(no_plano(*q, u) for q in pontas), s, n], arcos=arcos_da(bitola))
                f.sem_espacamento = n == 1
                yield f, 0.01 * i + 0.001 * m
    return mais_livre(doc, candidatos(), {sem})


def arcos_da(bitola: float) -> list | None:
    return None if bitola >= ld.BITOLA_COM_ARCO else []


def mais_livre(doc, candidatos, sem: set[str]) -> fdz.Ferro:
    """Dos `candidatos` [(ferro, quanto ele custa de saída)], o que menos cruza o que já está na planta, com a chamada e a largura da faixa no melhor lugar.
    `sem`: os ids dos ferros que ele substitui."""
    textos, linhas = o_que_ja_ha(doc, sem)
    escala, candidatos, melhor = float(doc.escala), list(candidatos), None
    for f, _base in candidatos:
        if erros := fdz.validar_ferro(f):
            raise ComandoRecusado("; ".join(erros))
    for fora_do_meio in (False, True):                      # a chamada só sai do meio da barra se ali ela cruza alguma coisa
        if melhor is not None and melhor[0] < 1.0:
            break
        for f, base in candidatos:
            for q, (chamada, (lado, recuo)) in enumerate(product(_lugares_da_chamada(f, fora_do_meio), _lugares_da_largura(f, escala))):
                g = replace(f, **chamada, lado_texto_faixa=lado, recuo_texto_faixa_mm=recuo)
                custo = choques(g, escala, textos, linhas) + base + 0.0001 * q + 0.5 * fora_do_meio
                if melhor is None or custo < melhor[0]:
                    melhor = custo, g
    return melhor[1]


def _lugares_da_chamada(f, fora_do_meio: bool) -> list[dict]:
    """Os campos da chamada em cada lugar a experimentar. A da barra sem dobras pode ficar também embaixo dela."""
    if f.lado_chamada_laje or f.meio_chamada is not None:   # já tem o lugar dela
        return [] if fora_do_meio else [{}]
    lados = (0.0, -1.0) if len(f.pontos) == 2 else (0.0,)
    if not fora_do_meio:
        return [{"lado_chamada_laje": v} for v in lados]
    a, b = max(zip(f.pontos, f.pontos[1:]), key=lambda t: math.dist(*t))
    return [{"lado_chamada_laje": v, "meio_chamada": [p + fr * (q - p) for p, q in zip(a, b)], "vao_chamada": 2 * min(fr, 1 - fr) * math.dist(a, b)}
            for fr in (0.4, 0.6, 0.3, 0.7) for v in lados]


def _lugares_da_largura(f, escala: float) -> list[tuple[float, float]]:
    """(lado, recuo em mm) do texto «(L)» da faixa: junto da ponta direita, como nas outras, ou da esquerda, dos dois lados da linha."""
    if f.faixa[3] < 2:
        return [(1.0, 0.0)]
    largura = math.dist(*f.faixa[:2])
    outra = largura * 1000.0 / escala - 2 * fdz.recuo_texto_faixa_laje_mm(f) - largura_do_texto(f"({round(largura * 100)})", fdz._altura("texto.faixa"))
    return [(lado, recuo) for recuo in ((0.0, outra) if outra > 0 else (0.0,)) for lado in (1.0, -1.0)]


def o_que_ja_ha(doc, sem: set[str]) -> tuple[list, list]:
    """(caixas dos textos, trechos dos ferros e das faixas) da planta."""
    ferros = [o for o in doc.objetos if o.ferro is not None and o.id not in sem and not o.ferro.so_relacao]
    mm = float(doc.escala) / 1000.0
    textos = [_caixa(t, mm, True) for o in ferros for t in fdz.representacao(o.ferro, float(doc.escala), formato=fdz.FORMATO_LAJE).textos]
    textos += [_caixa(o.anotacao, mm, False) for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.pontos and o.anotacao.texto]
    return textos, [t for o in ferros for t in _trechos(o.ferro)]


def _caixa(t, mm: float, centro_base: bool, folga: float = 0.0) -> tuple:
    """(limites, cantos) do texto, com a `folga` (mm no papel) em volta."""
    cantos = ld._caixa_texto(t, mm, centro_base)
    if folga:
        c = [sum(p[k] for p in cantos) / len(cantos) for k in (0, 1)]
        u = math.cos(t.angulo), math.sin(t.angulo)
        cantos = [tuple(p[k] + folga * mm * (math.copysign(1.0, ao_longo(p, u) - ao_longo(c, u)) * u[k]
                                             + math.copysign(1.0, ao_lado(p, u) - ao_lado(c, u)) * (-u[1], u[0])[k]) for k in (0, 1)) for p in cantos]
    return ld._limites(cantos), cantos


def _trechos(f) -> list:
    pontos = [tuple(map(float, p)) for p in f.pontos]
    return [*zip(pontos, pontos[1:]), *([tuple(tuple(map(float, p)) for p in f.faixa[:2])] if f.faixa else [])]


def _tocam(p, q) -> bool:
    """Dois convexos (cantos em ordem, ou as pontas de um trecho) se sobrepõem: nenhum lado deles os separa."""
    for r in (p, q):
        for a, b in zip(r, [*r[1:], r[0]]):
            n = b[1] - a[1], a[0] - b[0]
            if math.hypot(*n) < 1e-12:
                continue
            s, t = ([v[0] * n[0] + v[1] * n[1] for v in w] for w in (p, q))
            if max(s) <= min(t) or max(t) <= min(s):
                return False
    return True


def _nos_limites(c, d) -> bool:
    return c[0] < d[2] and d[0] < c[2] and c[1] < d[3] and d[1] < c[3]


def _cruzam(caixa, a, b) -> bool:
    return ld._caixa_cruza_segmento(caixa[0], a, b, 0.0) and _tocam(caixa[1], (a, b))


def choques(f, escala: float, textos: list, linhas: list) -> float:
    mm = escala / 1000.0
    meus = [_caixa(t, mm, True, FOLGA_MM) for t in fdz.representacao(f, escala, formato=fdz.FORMATO_LAJE).textos]
    trechos = _trechos(f)

    def sobre(c, outras) -> int:
        return sum(_nos_limites(c[0], q[0]) and _tocam(c[1], q[1]) for q in outras)
    return (10 * sum(sobre(c, textos) for c in meus) + 3 * sum(_cruzam(c, a, b) for c in meus for a, b in linhas)
            + 3 * sum(_cruzam(c, a, b) for c in textos for a, b in trechos)
            + 5 * sum(sobre(c, meus[:k]) for k, c in enumerate(meus)) + 3 * sum(_cruzam(c, a, b) for c in meus for a, b in trechos)
            + 10 * sum(_sobre(t, q, 1.5 * mm) for t in trechos for q in linhas))


def _sobre(p, q, folga: float) -> bool:
    """Dois trechos na mesma direção, um em cima do outro."""
    d = math.dist(*p)
    if d < 1e-9 or math.dist(*q) < 1e-9:
        return False
    u = (p[1][0] - p[0][0]) / d, (p[1][1] - p[0][1]) / d
    if any(abs(ao_lado(r, u) - ao_lado(p[0], u)) >= folga for r in q):
        return False
    a = ao_longo(p[0], u)
    c, e = sorted(ao_longo(r, u) for r in q)
    return a < e and c < a + d
