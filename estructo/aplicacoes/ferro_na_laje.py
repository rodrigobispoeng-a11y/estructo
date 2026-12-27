"""TK.4e (D-3656): barras de fora do Estructo na planta de armação da laje, no lugar em que estão. Sem Qt.

A planta mostra uma barra do grupo, com as dobras rebatidas como as outras dela (na horizontal, para cima; na vertical, para a esquerda: a dobra que
desce vai para o outro lado), e a faixa da primeira à última barra, meio espaçamento além delas.
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho.comandos_documento import ComandoRecusado
from estructo.desenho.fonte_romans import largura_do_texto

PLANO = 0.010             # m: fora do plano da barra, ou desalinhada das outras
FRACOES = (0.75, 0.25, 0.8, 0.2, 0.7, 0.3, 0.9, 0.1, 0.6, 0.4, 0.5)       # onde a faixa cruza a barra
CANDIDATAS = 15


def _deitada(pontos) -> tuple[int, int, float]:
    """(trecho deitado mais longo, direção dele: 0 = x, 1 = y, onde ele está na outra direção)."""
    k = max(range(len(pontos) - 1), key=lambda j: math.dist(pontos[j], pontos[j + 1]))
    a, b = pontos[k], pontos[k + 1]
    d = 0 if abs(b[0] - a[0]) >= abs(b[1] - a[1]) else 1
    if abs(b[2] - a[2]) > PLANO:
        raise ComandoRecusado("o trecho mais longo da barra não está deitado na laje; lance-a no detalhe")
    if any(abs(q[1 - d] - a[1 - d]) > PLANO for q in pontos):
        raise ComandoRecusado("a barra não é paralela aos lados da laje, ou as dobras não estão em pé; lance-a no detalhe")
    return k, d, (a[1 - d] + b[1 - d]) / 2


def altura(pontos) -> float:
    """O z do trecho mais longo."""
    k = max(range(len(pontos) - 1), key=lambda j: math.dist(pontos[j], pontos[j + 1]))
    return (pontos[k][2] + pontos[k + 1][2]) / 2


def alinhadas(a, b) -> bool:
    """Na mesma direção e com as pontas na mesma linha: cabem na mesma faixa."""
    (k, d, _t), (j, e, _u) = _deitada(a), _deitada(b)
    return d == e and all(abs(p - q) <= PLANO for p, q in zip(sorted((a[k][d], a[k + 1][d])), sorted((b[j][d], b[j + 1][d]))))


def na_planta(doc, marca: int, eixos: list, bitola: float, aco: str, sem: str = "") -> fdz.Ferro:
    """O ferro que representa as barras `eixos` (m, no sistema da planta), onde o desenho está mais livre. `sem`: o id do ferro que ele substitui."""
    if not all(alinhadas(eixos[0], p) for p in eixos):
        raise ComandoRecusado("as barras não têm as pontas na mesma linha; lance-as no detalhe")
    deitadas = sorted(((_deitada(p), p) for p in eixos), key=lambda q: q[0][2])
    onde = [q[0][2] for q in deitadas]
    n, vaos = len(onde), [b - a for a, b in zip(onde, onde[1:])]
    if n > 1 and (min(vaos) <= 0.001 or max(vaos) - min(vaos) > 0.2 * max(vaos)):
        raise ComandoRecusado("as barras não têm um espaçamento só; separe-as em grupos no Tekla ou lance-as no detalhe")
    s = round((onde[-1] - onde[0]) / (n - 1), 3) if n > 1 else 0.10
    textos, linhas = _o_que_ja_ha(doc, sem)
    melhor = None
    # a do meio primeiro: no empate, fica a mais perto dela
    ordem = sorted(range(n), key=lambda j: abs(j - (n - 1) / 2))
    for i, j in enumerate(ordem[::max(1, math.ceil(n / CANDIDATAS))]):
        (k, d, t), p = deitadas[j]
        lado = 1.0 if d == 0 else -1.0
        planta = [(q[d], t + lado * (q[2] - p[k][2])) for q in p]
        a, b = sorted((p[k][d], p[k + 1][d]))
        for m, fr in enumerate(FRACOES):
            meio = a + fr * (b - a)
            pontas = [(meio, onde[0] - s / 2), (meio, onde[-1] + s / 2)] if n > 1 else [(meio, t)] * 2
            f = fdz.Ferro(pontos=[_xy(q, d) for q in planta], bitola=float(bitola), aco=aco, marca=marca, tipo="generico",
                          faixa=[*(_xy(q, d) for q in pontas), s, n], arcos=None if bitola >= ld.BITOLA_COM_ARCO else [])
            f.sem_espacamento = n == 1
            erros = fdz.validar_ferro(f)
            if erros:
                raise ComandoRecusado("; ".join(erros))
            for q, (lado_texto, recuo) in enumerate(_lugares_da_largura(f, float(doc.escala))):
                f = replace(f, lado_texto_faixa=lado_texto, recuo_texto_faixa_mm=recuo)
                custo = _choques(f, float(doc.escala), textos, linhas) + 0.01 * i + 0.001 * m + 0.0001 * q
                if melhor is None or custo < melhor[0]:
                    melhor = custo, f
    return melhor[1]


def _lugares_da_largura(f, escala: float) -> list[tuple[float, float]]:
    """(lado, recuo em mm) do texto «(L)» da faixa: junto da ponta direita, como nas outras, ou da esquerda, dos dois lados da linha."""
    if f.faixa[3] < 2:
        return [(1.0, 0.0)]
    largura = math.dist(*f.faixa[:2])
    outra = largura * 1000.0 / escala - 2 * fdz.recuo_texto_faixa_laje_mm(f) - largura_do_texto(f"({round(largura * 100)})", fdz._altura("texto.faixa"))
    return [(lado, recuo) for recuo in ((0.0, outra) if outra > 0 else (0.0,)) for lado in (1.0, -1.0)]


def _xy(q, d: int) -> tuple[float, float]:
    return tuple(round(float(v), 5) for v in (q if d == 0 else q[::-1]))


def _o_que_ja_ha(doc, sem: str) -> tuple[list, list]:
    """(caixas dos textos, trechos dos ferros e das faixas) da planta."""
    ferros = [o for o in doc.objetos if o.ferro is not None and o.id != sem and not o.ferro.so_relacao]
    textos = ld.caixas_dos_textos(ferros, doc.escala)
    textos += [ld._caixa_da_anotacao(o.anotacao, float(doc.escala) / 1000.0) for o in doc.objetos
               if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.pontos and o.anotacao.texto]
    return textos, [t for o in ferros for t in _trechos(o.ferro)]


def _trechos(f) -> list:
    pontos = [tuple(map(float, p)) for p in f.pontos]
    return [*zip(pontos, pontos[1:]), *([tuple(tuple(map(float, p)) for p in f.faixa[:2])] if f.faixa else [])]


def _choques(f, escala: float, textos: list, linhas: list) -> float:
    mm = escala / 1000.0
    meus = [ld._limites(ld._caixa_texto(t, mm, True)) for t in fdz.representacao(f, escala, formato=fdz.FORMATO_LAJE).textos]
    trechos = _trechos(f)
    return (10 * sum(ld._sobrepostas(c, textos) for c in meus)
            + 3 * sum(ld._caixa_cruza_segmento(c, a, b, 0.0) for c in meus for a, b in linhas)
            + 3 * sum(ld._caixa_cruza_segmento(c, a, b, 0.0) for c in textos for a, b in trechos)
            + 5 * sum(ld._sobrepostas(c, meus[:k]) for k, c in enumerate(meus)) + 3 * sum(ld._caixa_cruza_segmento(c, a, b, 0.0) for c in meus for a, b in trechos)
            + 10 * sum(_sobre(t, q, 1.5 * mm) for t in trechos for q in linhas))


def _sobre(p, q, folga: float) -> bool:
    """Dois trechos na mesma direção, um em cima do outro."""
    for d in (0, 1):
        if abs(p[0][1 - d] - p[1][1 - d]) < 1e-6 and abs(q[0][1 - d] - q[1][1 - d]) < 1e-6:
            (a, b), (c, e) = (sorted((r[0][d], r[1][d])) for r in (p, q))
            return abs(p[0][1 - d] - q[0][1 - d]) < folga and a < e and c < b
    return False
