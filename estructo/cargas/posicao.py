"""Onde cai uma carga lançada num ponto da planta (frente de cargas, 22/11/2026, pedido do Eng. Rodrigo; D-466).

Regra de bloqueio: a carga pontual só se lança na projeção de um elemento estrutural da planta que a recebe (pilar,
viga ou laje, D-461); nunca sobre furo de laje (vazio) ou abertura, nem diretamente sobre fundação (sapata ou bloco:
a carga chega à fundação pelo pilar). A carga de cobertura é a exceção (D-464: pode passar da estrutura, como um
beiral, e vai ao apoio mais próximo). Sem Qt.
"""
from __future__ import annotations

from estructo.geometria import poligonos as pg

PERMITIDOS = ("Pilar", "Viga", "Laje")


def _dentro(ponto, contorno) -> bool:
    pts = [tuple(map(float, q)) for q in contorno or ()]
    return len(pts) >= 3 and pg.ponto_no_poligono(ponto, pts) == pg.DENTRO


def _contornos_dos_pilares(edificio, pav):
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo.elementos import plantas_do_pilar
    ordem = sorted(edificio.pavimentos, key=lambda p: p.cota)
    ids = [p.id for p in ordem]
    abaixo = ids[ids.index(pav.id) - 1] if pav.id in ids and ids.index(pav.id) > 0 else None
    for pilar in edificio.pilares:
        plantas = [p.id for p in plantas_do_pilar(edificio, pilar)]
        ref = pav.id if pav.id in plantas else abaixo if abaixo in plantas else None
        lance = pilar.lance(ref) if ref is not None else None
        if lance is None:
            continue
        try:
            yield pilar, list(contorno_do_pilar(pilar, lance))
        except (TypeError, ValueError, IndexError):
            continue


def onde_cai(edificio, pav, ponto) -> tuple[str, str, str]:
    """(tipo, id, motivo): tipo em PERMITIDOS quando pode; senão "" e o motivo do bloqueio."""
    from estructo.modelo import blocos as bl
    from estructo.modelo import sapatas as sp
    ponto = (float(ponto[0]), float(ponto[1]))
    for a in getattr(pav, "aberturas", ()):
        if _dentro(ponto, a.contorno):
            return "", a.id, f"sobre a abertura {a.nome}"
    for laje in pav.lajes:
        for furo in laje.furos or ():
            if _dentro(ponto, furo):
                return "", laje.id, f"sobre um furo (vazio) da laje {laje.nome}"
    for pilar, contorno in _contornos_dos_pilares(edificio, pav):
        if len(contorno) >= 3 and pg.ponto_no_poligono(ponto, contorno) != pg.FORA:
            return "Pilar", pilar.id, ""
    for viga in pav.vigas:
        pts = [tuple(map(float, q)) for q in viga.pontos]
        if any(pg.distancia_ponto_segmento(ponto, a, b) <= float(viga.b) / 2 + pg.TOL for a, b in zip(pts, pts[1:])):
            return "Viga", viga.id, ""
    for f in getattr(pav, "sapatas", ()):
        try:
            if _dentro(ponto, sp.contorno_na_planta(f)):
                return "", f.id, f"diretamente sobre a fundação {f.nome} (a carga chega a ela pelo pilar)"
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
    for f in getattr(pav, "blocos", ()):
        try:
            if _dentro(ponto, bl.contorno_na_planta(f)):
                return "", f.id, f"diretamente sobre a fundação {f.nome} (a carga chega a ela pelo pilar)"
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
    for laje in pav.lajes:
        if len(laje.contorno) >= 3 and pg.ponto_no_poligono(ponto, [tuple(map(float, q)) for q in laje.contorno]) \
                != pg.FORA:
            return "Laje", laje.id, ""
    return "", "", "fora da projeção de pilar, viga ou laje desta planta"


def linha_sobre_vazio(pav, pontos, passo: float = 0.05) -> str:
    """D-466/D-467: motivo do bloqueio se a polilinha passa por dentro de uma abertura ou de um furo de laje; "" se não.
    Confere pontos a cada `passo` (m) e os vértices (a borda do vazio não bloqueia)."""
    import math
    vazios = [(f"a abertura {a.nome}", a.contorno) for a in getattr(pav, "aberturas", ())]
    vazios += [(f"um furo da laje {lj.nome}", f) for lj in pav.lajes for f in (lj.furos or ())]
    pts = [tuple(map(float, q)) for q in pontos]
    amostras = list(pts)
    for a, b in zip(pts, pts[1:]):
        n = max(1, math.ceil(math.dist(a, b) / passo))
        amostras += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n)]
    for nome, contorno in vazios:
        if any(_dentro(q, contorno) for q in amostras):
            return f"passa sobre {nome}"
    return ""


MENSAGEM_RESERVATORIO_FORA = "a carga deve estar contida inteiramente na laje"


def reservatorio_na_laje(pav, centro, diametro: float, n: int = 72) -> tuple[str, str]:
    """(id da laje, motivo): o círculo do reservatório (centro e diâmetro, m) tem de estar contido inteiramente numa
    laje da planta, fora de furo e de abertura (pedido do Eng. Rodrigo, 23/11/2026 10h33). Confere o centro e `n`
    pontos do contorno do círculo; a borda da laje não bloqueia. Sem laje: ("", MENSAGEM_RESERVATORIO_FORA)."""
    import math
    cx, cy, r = float(centro[0]), float(centro[1]), max(float(diametro), 0.0) / 2
    amostras = [(cx, cy)] + [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
                             for i in range(n)]
    vazios = [a.contorno for a in getattr(pav, "aberturas", ())]
    for laje in pav.lajes:
        contorno = [tuple(map(float, q)) for q in laje.contorno]
        if len(contorno) < 3:
            continue
        if all(pg.ponto_no_poligono(q, contorno) != pg.FORA for q in amostras) and not any(
                _dentro(q, v) for v in [*vazios, *(laje.furos or ())] for q in amostras):
            return laje.id, ""
    return "", MENSAGEM_RESERVATORIO_FORA
