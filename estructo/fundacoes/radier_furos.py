"""SE.4d (24/12/2026, D-2852): o reforço em volta dos furos do radier. Sem Qt; m na planta, mm nas bitolas, cm² nas áreas.

A regra é a das lajes maciças (`lajes.furos`, D-508; NBR 6118:2023, 13.2.5.2 e 20.2), com o que muda na laje grossa:
1. Interrompida: a barra da malha ou de um reforço que atravessa o furo, ou cujo eixo fica a menos de um cobrimento da face dele. A malha
   cortada dobra na face do furo como na borda (D-2818); a do reforço termina ali em gancho.
2. Reposta: a As interrompida de cada face e direção, metade de cada lado do furo, no mínimo 2 barras, a partir de um cobrimento da face. As
   barras ficam na camada da malha, de uma a três por vão dela; a bitola é a maior das cortadas ou, se a faixa passar da espessura do radier
   (50 cm no mínimo), a primeira maior que cabe.
3. Comprimento: além de cada face do furo, al = d (17.4.2.2) mais o maior entre ℓb e o critério das lajes; gancho onde a borda ou outro furo
   chega antes.
4. Lado sem concreto para as barras (furo na borda, ou junto dela): tudo vai para o lado oposto.
5. Furos a menos de uma espessura (50 cm no mínimo) um do outro contam como um só: as barras contornam o conjunto. Mais
   longe, se as barras de um passam na faixa do outro, as duas dividem o vão da malha; sem espaço, os furos também se juntam.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, replace

from estructo.fundacoes import radier as ra

FAIXA_MINIMA = 0.50            # m: a largura da faixa de reforço de cada lado e a distância que junta dois furos, quando h é menor
FURO_PELA_CAIXA = 1.00         # m: até este tamanho, o furo que não é retangular corta a malha pelo retângulo em volta dele
MINIMO_DE_BARRAS = 2           # de cada lado, como na laje maciça (D-508)
POR_VAO = (1, 2, 3)            # barras do reforço em cada vão da malha
ESPACO_LIVRE = 0.025           # m, ou a bitola (18.3.2.2, brita de 19 mm): na beira do furo o vibrador entra pelo lado
TRECHO_MINIMO = 0.10           # m: a sobra menor entre o furo e a ponta do reforço cortado sai


@dataclass
class ReforcoDoFuro(ra.Reforco):
    """As barras de um lado do furo. `as_total` e `as_adotada` em cm² (não por metro)."""
    furo: tuple = ()                              # (x0, y0, x1, y1) do furo, ou do conjunto de furos próximos
    contornos: tuple = ()                         # os furos do conjunto
    lado: float = 0.0                             # −1 antes do furo, +1 depois
    interrompida: float = 0.0                     # cm², dos dois lados

    @property
    def as_adotada(self) -> float:
        return self.quantidade * ra._area(self.bitola)


def furos_da_laje(laje) -> list[list[tuple[float, float]]]:
    """Os furos que tocam o concreto, já unidos os sobrepostos; podem passar da borda."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    borda = Polygon([q[:2] for q in laje.contorno])
    furos = [Polygon([q[:2] for q in f]) for f in getattr(laje, "furos", None) or () if len(f) > 2]
    if not furos:
        return []
    junto = unary_union(furos)
    return [[(float(x), float(y)) for x, y in g.exterior.coords[:-1]] for g in getattr(junto, "geoms", [junto])
            if g.intersection(borda).area > 1e-6]


def caixa(furo) -> tuple[float, float, float, float]:
    xs, ys = [q[0] for q in furo], [q[1] for q in furo]
    return min(xs), min(ys), max(xs), max(ys)


def _st(cx, direcao: str) -> tuple[float, float, float, float]:
    """A caixa em (s0, s1, t0, t1): ao longo das barras e através delas."""
    return (cx[0], cx[2], cx[1], cx[3]) if direcao == "x" else (cx[1], cx[3], cx[0], cx[2])


def na_zona(furo, direcao: str, s: tuple[float, float], t: tuple[float, float]) -> bool:
    """O furo corta a zona (s, t) de um reforço."""
    s0, s1, t0, t1 = _st(caixa(furo), direcao)
    return s0 < s[1] - 1e-6 and s1 > s[0] + 1e-6 and t0 < t[1] - 1e-6 and t1 > t[0] + 1e-6


def _bordas_do_recorte(fora, furos, direcao: str) -> list[tuple]:
    """As bordas de fora do radier paralelas às barras, menos as dos extremos dele e as de um furo que chega à borda."""
    from shapely.geometry import Point, Polygon
    j = 1 if direcao == "x" else 0
    a, b = min(q[j] for q in fora), max(q[j] for q in fora)
    aneis = [Polygon(f).exterior for f in furos]
    return [(p, q) for p, q in zip(fora, fora[1:] + fora[:1]) if abs(p[j] - q[j]) < 1e-6 and a + 1e-6 < p[j] < b - 1e-6
            and not any(z.distance(Point((p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0)) < 1e-4 for z in aneis)]


def beiras(fora, furos, direcao: str, cobrimento: float) -> list[float]:
    """O t da barra da malha junto de cada borda de um recorte, a um cobrimento dela, no concreto."""
    from estructo.geometria import poligonos as pg
    j, saida = (1 if direcao == "x" else 0), set()
    for p, q in _bordas_do_recorte(fora, furos, direcao):
        meio = [(p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0]
        for lado in (-1.0, 1.0):
            ponto = list(meio)
            ponto[j] += lado * cobrimento
            if pg.ponto_no_poligono(tuple(ponto), fora) == pg.DENTRO:
                saida.add(round(ponto[j], 6))
    return sorted(saida)


def contornos_da_malha(contornos, furos, direcao: str, cobrimento: float) -> list[list[tuple[float, float]]]:
    """O concreto que as barras em `direcao` podem usar: cada furo, e a borda de um recorte paralela a elas, com um cobrimento. O furo redondo pequeno entra pelo
    retângulo em volta, para as barras dele saírem com um comprimento só."""
    recortes = _bordas_do_recorte(contornos[0], furos, direcao)          # as dos extremos já ficam a um cobrimento (`linhas_da_malha`)
    if not furos and not recortes:
        return contornos
    from shapely.geometry import MultiPoint, Polygon
    from shapely.ops import unary_union
    dx, dy = (0.0, cobrimento) if direcao == "x" else (cobrimento, 0.0)
    regiao = Polygon()
    for c in contornos:
        regiao = regiao.symmetric_difference(Polygon(c))
    furos = [f if max(c[2] - c[0], c[3] - c[1]) > FURO_PELA_CAIXA else [(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])]
             for f, c in ((f, caixa(f)) for f in furos)]
    varridos = [MultiPoint([(x + k * dx, y + k * dy) for x, y in (p, q) for k in (-1, 1)]).convex_hull
                for p, q in (*recortes, *(ab for f in furos for ab in zip(f, f[1:] + f[:1])))]
    return ra.aneis(regiao.difference(unary_union([*varridos, *(Polygon(f) for f in furos)])))


def _corta(cx, direcao: str, t: float, cobrimento: float) -> bool:
    _s0, _s1, t0, t1 = _st(cx, direcao)
    return t0 - cobrimento + 1e-9 < t < t1 + cobrimento - 1e-9


def linhas_do_reforco(r) -> list[float]:
    meio = (r.t[0] + r.t[1]) / 2.0
    return [meio + (k - (r.quantidade - 1) / 2.0) * r.espacamento for k in range(r.quantidade)]


def partes(r, cobrimento: float) -> list:
    """O reforço `r` repartido nos furos que cortam a zona dele (`r.furos`): as barras inteiras e os trechos até a face do furo, com gancho nela."""
    if not r.furos or r.quantidade < 1:
        return [r]
    grupos: list = []
    for t in linhas_do_reforco(r):
        trechos, a, gancho = [], r.s[0], r.ganchos[0]
        for s0, s1 in sorted(_st(cx, r.direcao)[:2] for cx in r.furos if _corta(cx, r.direcao, t, cobrimento)):
            trechos.append((a, s0 - cobrimento, gancho, True))
            a, gancho = max(a, s1 + cobrimento), True
        trechos.append((a, r.s[1], gancho, r.ganchos[1]))
        # o trecho que não chega à zona do momento só ancorava a barra: sai
        trechos = [z for z in trechos if z[1] - z[0] >= TRECHO_MINIMO and z[0] < r.zona[1] and z[1] > r.zona[0]]
        if grupos and grupos[-1][1] == trechos:
            grupos[-1][0].append(t)
        else:
            grupos.append(([t], trechos))
    meio = r.espacamento / 2.0
    return [replace(r, s=(a, b), t=(ts[0] - meio, ts[-1] + meio), quantidade=len(ts), ganchos=(g0, g1), furos=())
            for ts, trechos in grupos for a, b, g0, g1 in trechos]


def _conjuntos(furos, distancia: float) -> list[list]:
    """Os furos a menos de `distancia` um do outro, juntos."""
    from shapely.geometry import Polygon
    saida: list = []
    for f in furos:
        p = Polygon(f)
        juntos = [g for g in saida if any(p.distance(Polygon(z)) < distancia - 1e-9 for z in g)]
        saida = [g for g in saida if g not in juntos] + [[f, *(z for g in juntos for z in g)]]
    return saida


def _livre(borda, outros, cx, direcao: str, lado: float) -> float:
    """m de concreto ao lado do furo, em toda a extensão dele, até a borda ou até o meio do caminho para outro furo."""
    from shapely.geometry import Polygon, box
    s0, s1, t0, t1 = _st(cx, direcao)
    x0, y0, x1, y1 = borda.bounds
    s0, s1 = max(s0, x0 if direcao == "x" else y0), min(s1, x1 if direcao == "x" else y1)
    longe = (x1 - x0) + (y1 - y0)
    a, b = (t1, t1 + longe) if lado > 0 else (t0 - longe, t0)
    faixa = box(s0, a, s1, b) if direcao == "x" else box(a, s0, b, s1)

    def ate(resto) -> float:
        if resto.is_empty or resto.area < 1e-9:
            return longe
        q = _st(resto.bounds, direcao)
        return max(0.0, q[2] - t1 if lado > 0 else t0 - q[3])
    return min(ate(faixa.difference(borda)), *(ate(faixa.intersection(Polygon(f))) / 2.0 for f in outros), longe)


def _barras(as_nec: float, bitola: float, malha, por_vao: float, grossa: float, largura: float, livre: float, h: float, bitolas) -> tuple[float, float, int] | None:
    """(bitola, espaçamento, quantidade) que cabe em `livre` (m): a menor bitola em até `largura` ou, sem ela, a faixa mais estreita. `por_vao`:
    as barras de outros reforços que já passam em cada vão da malha, de bitola até `grossa`."""
    opcoes = []
    for phi in (b for b in sorted({bitola, *bitolas}) if b >= bitola and (b == bitola or b / 1000.0 <= h / 8.0)):
        n = max(MINIMO_DE_BARRAS, math.ceil(as_nec / ra._area(phi) - 1e-9))
        for k in POR_VAO:
            esp = malha.espacamento / k
            ocupada = (n - 1) * esp + phi / 1000.0
            if malha.espacamento / (1.0 + por_vao + k) - max(phi, grossa) / 1000.0 < max(ESPACO_LIVRE, max(phi, grossa) / 1000.0) - 1e-9 or ocupada > livre + 1e-9:
                continue
            if ocupada <= largura + 1e-9:
                return phi, esp, n
            opcoes.append((ocupada, phi, esp, n))
    return min(opcoes)[1:] if opcoes else None


def _lado(sinal: float, as_nec: float, bitola: float, malha, do_momento, dos_vizinhos, furo_st, livre: float, h: float, par, alem: float) -> tuple | None:
    """(lado, As, o t da beira da primeira barra, (bitola, espaçamento, quantidade)) de um lado do furo, ou None se não cabe."""
    s0, s1, t0, t1 = furo_st
    largura = max(h, FAIXA_MINIMA)
    beira = t1 + par.cobrimento if sinal > 0 else t0 - par.cobrimento
    a, b = sorted((beira, beira + sinal * largura))

    def passam(reforcos, folga: float) -> list:
        return [z for z in reforcos if z.quantidade and z.s[0] < s1 + folga and z.s[1] > s0 - folga and z.t[0] < b and z.t[1] > a]
    grupos = [passam(do_momento, 0.0), passam(dos_vizinhos, alem)]
    por_vao = sum(max((malha.espacamento / z.espacamento for z in g), default=0.0) for g in grupos)
    barras = _barras(as_nec, bitola, malha, por_vao, max(malha.bitola, *(z.bitola for g in grupos for z in g)) if any(grupos) else malha.bitola,
                     largura, livre, h, par.bitolas)
    return barras and (sinal, as_nec, beira, barras)


def _do_conjunto(laje, furos, conjunto, malhas, reforcos, par, alem_da_face: float, prontos) -> list[ReforcoDoFuro] | None:
    """As barras em volta de um conjunto de furos; `prontos`, as dos outros. None: só não cabem por causa delas."""
    from shapely.geometry import Polygon

    from estructo.fundacoes import radier_armacao as rar
    h, cob = float(laje.espessura), par.cobrimento
    contorno = [tuple(map(float, q[:2])) for q in laje.contorno]
    borda, contornos = Polygon(contorno), ra.contornos_livres(laje)
    caixas = [caixa(f) for f in conjunto]
    cx = tuple(f(c[k] for c in caixas) for k, f in enumerate((min, min, max, max)))
    outros = [f for f in furos if f not in conjunto]
    saida = []
    for malha in malhas:
        face, d = malha.face, malha.direcao
        do_momento, dos_vizinhos = ([r for r in lista if (r.face, r.direcao) == (face, d)] for lista in (reforcos, prontos))
        cortadas = defaultdict(int)
        for t in rar.linhas_da_malha(contornos, d, malha.espacamento, cob, beiras(contorno, furos, d, cob)):
            cortadas[malha.bitola] += any(_corta(c, d, t, cob) for c in caixas)
        for r in do_momento:
            for t in linhas_do_reforco(r):
                cortadas[r.bitola] += any(c in r.furos and _corta(c, d, t, cob) for c in caixas)
        as_int = sum(n * ra._area(phi) for phi, n in cortadas.items())
        if as_int <= 0.0:
            continue
        bitola = max(phi for phi, n in cortadas.items() if n)
        s0, s1, t0, t1 = _st(cx, d)
        livre = {sinal: _livre(borda, outros, cx, d, sinal) - 2.0 * cob for sinal in (-1.0, 1.0)}

        def passa_da_face(phi, malha=malha, face=face) -> float:
            return malha.d + max(ra.ancoragem(phi, par, face, h), alem_da_face)

        def lado(sinal, area, vizinhos, malha=malha, do_momento=do_momento, bitola=bitola, st=(s0, s1, t0, t1), livre=livre):
            return _lado(sinal, area, bitola, malha, do_momento, vizinhos, st, livre[sinal], h, par, passa_da_face(bitola))

        def dos_lados(vizinhos, as_int=as_int, lado=lado) -> list:
            lados = [z for z in (lado(sinal, as_int / 2.0, vizinhos) for sinal in (-1.0, 1.0)) if z]
            if len(lados) == 1:
                lados = [z for z in (lado(lados[0][0], as_int, vizinhos),) if z]
            return lados
        lados = dos_lados(dos_vizinhos)
        if dos_vizinhos and len(lados) < len(dos_lados([])):
            return None
        if not lados:
            saida.append(ReforcoDoFuro(face, d, (s0, s1), (t0, t1), 0.0, as_int, bitola, malha.espacamento, 0, avisos=[
                "o reforço do furo não cabe ao lado dele em uma camada: afaste o furo da borda ou arme em duas camadas"],
                furo=cx, contornos=tuple(conjunto), interrompida=as_int))
            continue
        k = 0 if d == "x" else 1
        for sinal, as_nec, beira, (phi, esp, n) in lados:
            fim = beira + sinal * ((n - 1) * esp + phi / 1000.0)
            t = tuple(sorted((beira, fim)))
            alem = passa_da_face(phi)
            a, b = ra._no_concreto([contorno, *outros], d, (max(s0, borda.bounds[k]) + min(s1, borda.bounds[k + 2])) / 2.0, t) or (s0, s1)
            s = max(a + cob, s0 - alem), min(b - cob, s1 + alem)
            saida.append(ReforcoDoFuro(face, d, s, t, 0.0, as_nec, phi, esp, n, (s[0] > s0 - alem + 1e-9, s[1] < s1 + alem - 1e-9),
                                       furo=cx, contornos=tuple(conjunto), lado=sinal, interrompida=as_int))
    return saida


def reforcar(laje, malhas, reforcos, par, alem_da_face: float) -> list[ReforcoDoFuro]:
    """As barras dos dois lados de cada furo, por face e direção. `reforcos`: os do momento, com os furos que os cortam (`Reforco.furos`). Os
    furos vizinhos cujas barras não cabem juntas no mesmo lugar passam a contar como um só."""
    from shapely.geometry import Polygon
    furos = furos_da_laje(laje)
    if not furos:
        return []
    conjuntos = _conjuntos(furos, max(float(laje.espessura), FAIXA_MINIMA))
    while True:
        prontos: list = []
        for k, conjunto in enumerate(conjuntos):
            novos = _do_conjunto(laje, furos, conjunto, malhas, reforcos, par, alem_da_face, prontos)
            if novos is None:
                break
            prontos += novos
        else:
            return prontos
        # com o mais perto dos que já têm as barras
        perto = min(range(k), key=lambda i: min(Polygon(f).distance(Polygon(g)) for f in conjunto for g in conjuntos[i]))
        conjuntos = [c for i, c in enumerate(conjuntos) if i not in (k, perto)] + [[*conjuntos[perto], *conjunto]]


__all__ = ["ReforcoDoFuro", "caixa", "contornos_da_malha", "furos_da_laje", "linhas_do_reforco", "na_zona", "partes", "reforcar"]
