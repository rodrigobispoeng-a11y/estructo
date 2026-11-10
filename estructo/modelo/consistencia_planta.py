"""Consistência geométrica da planta (pedidos do Eng. Rodrigo de 10/11/2026 00h05 e 00h07). Sem Qt.

Regras (erros: impedem o processamento e recusam o comando que os cria):
- C-01 pilar encostado em outro pilar ou sobreposto a ele na mesma planta (seções com borda ou interior em comum);
- C-02 vigas sobre o mesmo alinhamento: trechos colineares de duas vigas com sobreposição de comprimento;
- C-03 laje sem apoio: nenhuma viga no contorno (fechamento de bordo não apoia) e nenhum pilar na laje;
- C-04 viga solta: nenhuma das pontas apoiada em pilar (ponta na seção) ou em outra viga (ponta a até b/2 do eixo
  dela). Viga secundária apoiada em viga vale (resposta ao Eng. Rodrigo, 10/11/2026 00h08); balanço com uma ponta
  apoiada vale.

Tolerância TOL_CONTATO = 1 mm (hipótese, D-48): encostar a menos de 1 mm conta como contato."""
from __future__ import annotations

import math

from estructo.geometria import poligonos as pg

TOL_CONTATO = 1e-3


def _secoes(edificio, pav) -> dict[str, tuple]:
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo.elementos import plantas_do_pilar
    saida = {}
    for p in edificio.pilares:
        lance = p.lance(pav.id)
        if lance is None or pav.id not in {x.id for x in plantas_do_pilar(edificio, p)}:
            continue
        try:
            sec = contorno_do_pilar(p, lance)
        except (TypeError, ValueError):
            continue
        if len(sec) >= 3 and not pg.problemas_poligono(list(sec)):
            saida[p.id] = sec
    return saida


def _distancia_poligonos(a, b) -> float:
    if pg.se_sobrepoem(a, b):
        return 0.0
    arestas = lambda c: [(c[k], c[(k + 1) % len(c)]) for k in range(len(c))]   # noqa: E731
    return min(min(pg.distancia_ponto_segmento(p, c, d) for p in a for c, d in arestas(b)),
               min(pg.distancia_ponto_segmento(p, c, d) for p in b for c, d in arestas(a)))


def pilares_encostados(edificio, pav) -> list[tuple[str, str]]:
    secoes = list(_secoes(edificio, pav).items())
    pares = []
    for i in range(len(secoes)):
        for j in range(i + 1, len(secoes)):
            if _distancia_poligonos(secoes[i][1], secoes[j][1]) <= TOL_CONTATO:
                pares.append((secoes[i][0], secoes[j][0]))
    return pares


def _trechos(v):
    pts = [tuple(map(float, p)) for p in v.pontos]
    return [(a, b) for a, b in zip(pts, pts[1:]) if math.dist(a, b) > pg.TOL]


def sobreposicao_colinear(a, b, c, d, tol: float = TOL_CONTATO) -> float:
    """Comprimento em comum de dois segmentos colineares (0 se não são colineares)."""
    comp = math.dist(a, b)
    u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
    for q in (c, d):
        if abs((q[0] - a[0]) * u[1] - (q[1] - a[1]) * u[0]) > tol:
            return 0.0
    tc = (c[0] - a[0]) * u[0] + (c[1] - a[1]) * u[1]
    td = (d[0] - a[0]) * u[0] + (d[1] - a[1]) * u[1]
    return max(0.0, min(comp, max(tc, td)) - max(0.0, min(tc, td)))


def vigas_sobrepostas(pav) -> list[tuple[str, str]]:
    vigas = [(v.id, _trechos(v)) for v in pav.vigas]
    pares = []
    for i in range(len(vigas)):
        for j in range(i + 1, len(vigas)):
            if any(sobreposicao_colinear(a, b, c, d) > TOL_CONTATO
                   for a, b in vigas[i][1] for c, d in vigas[j][1]):
                pares.append((vigas[i][0], vigas[j][0]))
    return pares


def vigas_soltas(edificio, pav) -> list[str]:
    secoes = list(_secoes(edificio, pav).values())
    soltas = []
    for v in pav.vigas:
        trechos = _trechos(v)
        if not trechos:
            continue
        pontas = (trechos[0][0], trechos[-1][1])

        def apoiada(p, v=v):
            if any(pg.ponto_no_poligono(p, s) != pg.FORA
                   or min(pg.distancia_ponto_segmento(p, s[k], s[(k + 1) % len(s)]) for k in range(len(s)))
                   <= TOL_CONTATO for s in secoes):
                return True
            return any(pg.distancia_ponto_segmento(p, c, d) <= o.b / 2 + TOL_CONTATO
                       for o in pav.vigas if o.id != v.id for c, d in _trechos(o))
        if not any(apoiada(p) for p in pontas):
            soltas.append(v.id)
    return soltas


def lajes_sem_apoio(edificio, pav) -> list[str]:
    vigas = {v.id for v in pav.vigas}
    secoes = list(_secoes(edificio, pav).values())
    saida = []
    for lj in pav.lajes:
        if len(lj.contorno) < 3 or pg.problemas_poligono([tuple(p) for p in lj.contorno]):
            continue
        if set(lj.vigas_contorno) & vigas:
            continue
        contorno = [tuple(map(float, p)) for p in lj.contorno]
        if any(pg.se_sobrepoem(s, contorno) for s in secoes):
            continue
        lados = [(contorno[k], contorno[(k + 1) % len(contorno)]) for k in range(len(contorno))]
        if any(sobreposicao_colinear(a, b, c, d) > TOL_CONTATO          # viga sobre um lado (laje desenhada)
               for v in pav.vigas for c, d in _trechos(v) for a, b in lados if math.dist(a, b) > pg.TOL):
            continue
        saida.append(lj.id)
    return saida
