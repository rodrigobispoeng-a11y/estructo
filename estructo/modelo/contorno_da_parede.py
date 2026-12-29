"""AS.9z2: a parede de fechamento com o contorno em polígono fechado, desenhado na vista dela (pedido do Eng. Rodrigo de 29/12/2026). Sem Qt.

Os quatro primeiros pontos da macro continuam a ser o retângulo em volta, de que o resto do programa tira o lugar da parede; os seguintes são os vértices do
contorno. Aqui ficam a geometria dele, em (ao longo da parede, cota), e as barras que o fecham: longarinas cortadas no contorno e montantes nas bordas de pé.
"""
from __future__ import annotations

import math
from dataclasses import replace
from functools import cached_property

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.aberturas_metalicas import JUNTO, NO_APOIO
from estructo.modelo.conjuntos_metalicos import MINIMA, PERTO, ConjuntoInvalido, _escalar, _partes, _unitario

MESMO_X = 0.02               # m: vértices a menos disto na horizontal estão na mesma vertical
NA_LINHA = 0.05              # m, como em `macros_secundarias`
MENOR_AREA = 0.25            # m²


class Contorno:
    """O polígono fechado da parede. Cada vertical o corta num trecho só: o que falta no meio é uma abertura."""

    def __init__(self, vertices) -> None:
        from shapely.geometry import Polygon
        xs: list[float] = []
        for x in sorted(x for x, _z in vertices):
            if not xs or x - xs[-1] > MESMO_X:
                xs.append(x)
        self.vertices = [(min(xs, key=lambda q, x=x: abs(q - x)), z) for x, z in vertices]
        self.poligono = Polygon(self.vertices) if len(self.vertices) >= 3 else Polygon()
        if not self.poligono.is_valid:
            raise ConjuntoInvalido("o contorno da parede se cruza: marque os vértices em volta dela")
        if self.poligono.area < MENOR_AREA:
            raise ConjuntoInvalido("o contorno da parede é pequeno demais")
        self.trechos = [self._trecho(a, b) for a, b in zip(xs, xs[1:])]

    def _trecho(self, x0: float, x1: float) -> tuple[float, ...]:
        """(x0, x1, pé em x0, pé em x1, alto em x0, alto em x1)."""
        m, cortam = (x0 + x1) / 2, []
        for (a, za), (b, zb) in zip(self.vertices, (*self.vertices[1:], self.vertices[0])):
            if min(a, b) < m < max(a, b):
                def em(x, a=a, b=b, za=za, zb=zb):
                    return za + (zb - za) * (x - a) / (b - a)
                cortam.append((em(m), em(x0), em(x1)))
        if len(cortam) != 2:
            raise ConjuntoInvalido("o contorno passa duas vezes pela mesma vertical: contorne a parede inteira e marque o vão com a abertura")
        (_z, p0, p1), (_w, a0, a1) = sorted(cortam)
        return x0, x1, p0, p1, a0, a1

    @cached_property
    def x0(self) -> float:
        return self.trechos[0][0]

    @cached_property
    def x1(self) -> float:
        return self.trechos[-1][1]

    @cached_property
    def z0(self) -> float:
        return min(z for _x, z in self.vertices)

    @cached_property
    def z1(self) -> float:
        return max(z for _x, z in self.vertices)

    def _em(self, x: float) -> list[tuple[float, float]]:
        """(pé, alto) em `x`, de cada trecho que chega ali."""
        saida = []
        for a, b, p0, p1, a0, a1 in self.trechos:
            if a - 1e-9 <= x <= b + 1e-9:
                t = (x - a) / (b - a)
                saida.append((p0 + t * (p1 - p0), a0 + t * (a1 - a0)))
        return saida or self._em(min(max(x, self.x0), self.x1))

    def pe(self, x: float) -> float:
        return min(p for p, _a in self._em(x))

    def alto(self, x: float) -> float:
        return max(a for _p, a in self._em(x))

    @cached_property
    def bordas(self) -> list[float]:
        """Os x das bordas de pé: as duas pontas e onde o pé ou o alto dá um salto."""
        saida = [self.x0] if self.trechos[0][4] - self.trechos[0][2] > NA_LINHA else []
        for esq, dir_ in zip(self.trechos, self.trechos[1:]):
            if max(abs(esq[3] - dir_[2]), abs(esq[5] - dir_[4])) > NA_LINHA:
                saida.append(dir_[0])
        return [*saida, self.x1] if self.trechos[-1][5] - self.trechos[-1][3] > NA_LINHA else saida

    def corte(self, z: float, x0: float, x1: float) -> list[tuple[float, float]]:
        """Os trechos de [x0, x1] em que a cota `z` está dentro do contorno. Na borda deitada, dentro também."""
        saida: list[list[float]] = []
        for a, b, p0, p1, a0, a1 in self.trechos:
            de, ate = max(a, x0), min(b, x1)
            for zi, zf, sinal in ((p0, p1, 1.0), (a0, a1, -1.0)):                      # sinal·(z − borda) ≥ 0
                di, df = sinal * (z - zi) + 1e-9, sinal * (z - zf) + 1e-9
                if di < 0.0 and df < 0.0:
                    ate = de
                elif di < 0.0:
                    de = max(de, a + (b - a) * di / (di - df))
                elif df < 0.0:
                    ate = min(ate, a + (b - a) * di / (di - df))
            if ate - de > 1e-9:
                if saida and de - saida[-1][1] <= 1e-6:
                    saida[-1][1] = ate
                else:
                    saida.append([de, ate])
        return [(a, b) for a, b in saida]

    def area(self, x0: float, x1: float, z0: float, z1: float, vaos=()) -> float:
        """m² da parede neste retângulo, sem os `vaos` (x0, x1, z0, z1)."""
        from shapely.geometry import box
        if min(x1 - x0, z1 - z0) <= 0.0:
            return 0.0
        resta = self.poligono.intersection(box(x0, z0, x1, z1))
        for a, b, c, d in vaos:
            resta = resta.difference(box(a, c, b, d))
        return resta.area

    def contem(self, x0: float, x1: float, z0: float, z1: float) -> bool:
        from shapely.geometry import box
        return self.poligono.buffer(NA_LINHA, join_style="mitre").covers(box(x0, z0, x1, z1))

    def regiao(self, abaixo: float, acima: float, esq: float, dir_: float):
        """O da telha: desce `abaixo` do pé, sobe `acima` do alto e passa `esq` e `dir_` das pontas, com a inclinação da borda."""
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        feitos = []
        for a, b, p0, p1, a0, a1 in self.trechos:
            x0, x1 = a - (esq if a == self.x0 else 0.0), b + (dir_ if b == self.x1 else 0.0)
            pe, alto = ([(x, z0 + (z1 - z0) * (x - a) / (b - a)) for x in (x0, x1)] for z0, z1 in ((p0, p1), (a0, a1)))
            feitos.append(Polygon([(pe[0][0], pe[0][1] - abaixo), (pe[1][0], pe[1][1] - abaixo), (alto[1][0], alto[1][1] + acima),
                                   (alto[0][0], alto[0][1] + acima)]).buffer(0))
        return unary_union(feitos)


def do_fechamento(c, pe=None) -> Contorno | None:
    """O contorno da macro, em (ao longo a partir do primeiro canto, cota); None na parede retangular."""
    if c.tipo != cj.FECHAMENTO or len(c.pontos) <= 4:
        return None
    a, b = c.pontos[:2]
    u = _unitario((b[0] - a[0], b[1] - a[1], 0.0))
    return Contorno([(_escalar((q[0] - a[0], q[1] - a[1], 0.0), u), q[2]) for q in c.pontos[4:]])


def com_o_contorno(vista, pontos) -> list:
    """Os pontos da macro: o retângulo em volta, na vista, e os vértices, no plano dela. Os vértices repetidos saem."""
    nela = []
    for p in pontos:
        x, y, _d = vista.no_plano(p)
        if not nela or math.dist(nela[-1], (x, y)) > 1e-3:
            nela.append((x, y))
    if len(nela) > 1 and math.dist(nela[0], nela[-1]) <= 1e-3:
        nela.pop()
    if len(nela) < 3:
        raise ConjuntoInvalido("o contorno da parede tem pelo menos três vértices")
    (x0, y0), (x1, y1) = (tuple(f(q[k] for q in nela) for k in (0, 1)) for f in (min, max))
    caixa = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    retangulo = len(nela) == 4 and all(min(math.dist(q, w) for w in caixa) <= 1e-3 for q in nela) and all(min(math.dist(q, w) for w in nela) <= 1e-3 for q in caixa) \
        and all(min(abs(p[0] - q[0]), abs(p[1] - q[1])) <= 1e-3 for p, q in zip(nela, (*nela[1:], nela[0])))
    return [vista.no_espaco(*q) for q in (caixa if retangulo else [*caixa, *nela])]


# --- as barras ------------------------------------------------------------------------------------------------------
def barras(saida, r: str, v: dict, k: Contorno, pilares, abertos, travessas, tem_apoio, cotas_das_vigas, base: float, ponto, n) -> list:
    """As longarinas e os montantes dentro do contorno. `pilares`: os x deles, já em ordem; `travessas`: (x0, z0, x1, z1) das barras no plano da parede;
    `tem_apoio(x, z)`; `ponto(x, z)` → no espaço. Devolve, por vão, (x0, x1, as cotas das longarinas inteiras)."""
    for q in abertos:
        if not k.contem(q.x0, q.x1, max(q.z0, k.z0), q.z1):
            raise ConjuntoInvalido(f"{q.nome} passa do contorno da parede")
    pilares = [x for x in pilares if k.x0 - NO_APOIO <= x <= k.x1 + NO_APOIO]
    if not pilares:
        raise ConjuntoInvalido("o contorno não chega a nenhum pilar: a parede precisa de um para se apoiar")
    livres = [x for x in k.bordas if all(abs(x - p) > NO_APOIO for p in pilares)]
    apoios = sorted([*pilares, *livres])
    vaos = [(a, b) for a, b in zip(apoios, apoios[1:]) if b - a > NO_APOIO]
    if k.x0 < apoios[0] - NO_APOIO:                          # a ponta em bico, sem borda de pé: as longarinas acabam na borda inclinada
        vaos.insert(0, (k.x0, apoios[0]))
    if k.x1 > apoios[-1] + NO_APOIO:
        vaos.append((apoios[-1], k.x1))
    vaos = [vaos[i] for i in cj._vaos_escolhidos(v, len(vaos))]  # noqa: SLF001
    if not vaos:
        raise ConjuntoInvalido("marque a parede de pilar a pilar ou com uma borda de pé: as longarinas vão de um apoio ao outro")
    usados = {x for q in vaos for x in q}
    prumos: dict[float, str] = {x: "" for x in livres if x in usados}                   # x → perfil da ombreira; "" no montante
    trechos = []
    for x0, x1 in vaos:
        dentro = [q for q in abertos if x0 < (q.x0 + q.x1) / 2 < x1 and q.inteira]
        lados = {x: q.perfil for q in dentro for x in (q.x0, q.x1) if x0 + PERTO < x < x1 - PERTO}
        xs = [x0]
        for a, b in zip([x0, *sorted(lados)], [*sorted(lados), x1]):
            m = 1 if any(q.x0 <= (a + b) / 2 <= q.x1 for q in dentro) else _partes(b - a, v["vao_maximo"])
            xs += [a + (b - a) * i / m for i in range(1, m + 1)]
        abertos = [q if q.inteira else replace(q, x0=_encostado(q.x0, xs[1:-1]), x1=_encostado(q.x1, xs[1:-1])) for q in abertos]
        if cai := next((q for x in xs[1:-1] for q in abertos if not q.inteira and q.x0 + PERTO < x < q.x1 - PERTO), None):
            raise ConjuntoInvalido(f"{cai.nome} passa por um montante de fechamento; escolha ombreiras do pé ao alto da parede, mude a abertura ou "
                                   "aumente o vão da longarina")
        prumos |= {x: lados.get(x, "") for x in xs[1:-1]}
        trechos += zip(xs, xs[1:])
    if cai := next((q for x in livres for q in abertos if q.x0 + PERTO < x < q.x1 - PERTO), None):
        raise ConjuntoInvalido(f"{cai.nome} passa pela borda do contorno")

    def cotas_em(x: float) -> list[float]:
        """As cotas em que um montante acha apoio em `x`."""
        zs = [z0 + (z1 - z0) * (x - x0) / (x1 - x0) for x0, z0, x1, z1 in travessas if x0 - NA_LINHA <= x <= x1 + NA_LINHA]
        return sorted({*zs, *(z for z in cotas_das_vigas if tem_apoio(x, z))})
    for letra, xs in (("M", [x for x in prumos if not prumos[x]]), ("O", [x for x in prumos if prumos[x]])):
        for i, x in enumerate(sorted(xs), 1):
            pe, alto = k.pe(x), k.alto(x)
            if not tem_apoio(x, alto):                       # vai até a viga ou a barra de cima
                acima = [z for z in cotas_em(x) if z > alto - NA_LINHA]
                if not acima:
                    raise ConjuntoInvalido("o montante de fechamento precisa de uma viga ou barra no alto do contorno ou acima dele; lance-a antes, leve a "
                                           "borda até um pilar ou aumente o vão da longarina")
                alto = acima[0]
            if pe > base + NA_LINHA and not tem_apoio(x, pe):
                abaixo = [z for z in cotas_em(x) if z < pe + NA_LINHA]
                pe = abaixo[-1] if abaixo else base
            saida.por(f"{r}{letra}{i}", ponto(x, pe), ponto(x, alto), prumos[x] or v["perfil_montante"], bm.MONTANTE, (v["pe"] == "Articulado", True), n)
    return _longarinas(saida, r, v, k, trechos, abertos, travessas, ponto, n)


def _encostado(x: float, apoios) -> float:
    return min((a for a in apoios if abs(a - x) <= NO_APOIO), key=lambda a: abs(a - x), default=x)


def _na_borda(x: float, z: float, travessas) -> float | None:
    """Onde a longarina na cota `z` chega à barra inclinada que corre na borda, perto de `x`."""
    achados = [x0 + (x1 - x0) * (z - z0) / (z1 - z0) for x0, z0, x1, z1 in travessas if abs(z1 - z0) > 1e-6 and min(z0, z1) - 1e-6 <= z <= max(z0, z1) + 1e-6]
    perto = min((q for q in achados), key=lambda q: abs(q - x), default=None)
    return perto if perto is not None and abs(perto - x) <= max(NO_APOIO, 0.5) else None


def _longarinas(saida, r: str, v: dict, k: Contorno, trechos, abertos, travessas, ponto, n) -> list:
    primeira = k.z0 + v["primeira"]
    partes = _partes(max(k.z1 - primeira, PERTO), v["espacamento"])
    cotas = [primeira + i * (k.z1 - primeira) / partes for i in range(partes + 1)]
    inteiras, livre, sem = [], 0.0, 0
    for t, (x0, x1) in enumerate(trechos, 1):
        meio = [max(x0, k.x0), min(x1, k.x1)]
        pe = min(k.pe(meio[0] + 1e-6), k.pe(meio[1] - 1e-6), *(k.pe(x) for x, _z in k.vertices if meio[0] < x < meio[1]), k.pe(sum(meio) / 2))
        daqui = list(cotas)
        if pe > k.z0 + NA_LINHA and not any(pe <= z <= pe + v["primeira"] + 0.30 for z in daqui):
            daqui.append(pe + v["primeira"])                 # o pé que sobe tem a primeira longarina dele
        if v["topo"]:
            daqui += {z for a, b, _p, _q, z, w in k.trechos if abs(z - w) <= 1e-3 and min(b, x1) - max(a, x0) > MINIMA}
        filas = []                                           # (z, pedaços)
        for z in _sem_repetir(daqui):
            pedacos = []
            for a, b in k.corte(z, x0, x1):
                alto = k.alto((a + b) / 2)
                if alto - z <= PERTO and not v["topo"]:
                    continue
                # o contorno pode parar a até 15 cm do eixo do pilar: a longarina vai até ele
                a, b = x0 if a - x0 <= NO_APOIO else _na_borda(a, z, travessas), x1 if x1 - b <= NO_APOIO else _na_borda(b, z, travessas)
                if a is None or b is None:
                    sem += 1
                elif b - a >= MINIMA:
                    pedacos.append((max(a, x0), min(b, x1)))
            if pedacos:
                filas.append((z, pedacos))
        if not filas:
            raise ConjuntoInvalido("sobra um pedaço do contorno sem longarina que o prenda: baixe a primeira, diminua o espaçamento ou lance a barra da borda inclinada")
        aqui = [(q.x0, q.x1, q.z0, q.z1) for q in abertos if q.x1 > x0 and q.x0 < x1]
        for i, (z, pedacos) in enumerate(filas):
            de = k.z0 if i == 0 else (filas[i - 1][0] + z) / 2
            ate = k.z1 if i + 1 == len(filas) else (z + filas[i + 1][0]) / 2
            barras_da_fila = []                              # (a, b, de onde e até onde leva a parede)
            for j, (a, b) in enumerate(pedacos):
                esq = min(k.x0, x0) if j == 0 and a == x0 and x0 <= k.x0 + NO_APOIO else x0 if j == 0 else (pedacos[j - 1][1] + a) / 2
                dir_ = max(k.x1, x1) if j + 1 == len(pedacos) and b == x1 and x1 >= k.x1 - NO_APOIO else x1 if j + 1 == len(pedacos) else (b + pedacos[j + 1][0]) / 2
                cortados = _fora(a, b, [q for q in aqui if q[2] - JUNTO <= z <= q[3] + JUNTO])
                for m, (p, q) in enumerate(cortados):
                    barras_da_fila.append((p, q, esq if m == 0 and p == a else p, dir_ if m + 1 == len(cortados) and q == b else q))
            for sufixo, (a, b, esq, dir_) in zip(("", *"bcdefghijk"), barras_da_fila):
                saida.por(f"{r}L{i + 1}.{t}{sufixo}", ponto(a, z), ponto(b, z), v["perfil"], bm.LONGARINA, (True, True), n,
                          carga_permanente=round(v["permanente"] * k.area(esq, dir_, de, ate, aqui) / (b - a), 6))
        livre = max(livre, k.alto(sum(meio) / 2) - filas[-1][0])
        inteiras.append((x0, x1, [z for z, p in filas if len(p) == 1 and p[0][0] <= x0 + PERTO and p[0][1] >= x1 - PERTO]))
    if sem:
        saida.avisos.append(f"{sem} trecho{'s' if sem > 1 else ''} de longarina sem pilar, montante ou barra na borda em que se apoiar, que não {'entraram' if sem > 1 else 'entrou'}")
    if livre > v["espacamento"] + PERTO:
        saida.avisos.append(f"a telha fica com {livre:.2f} m livres acima da última longarina".replace(".", ","))
    return inteiras


def _sem_repetir(zs) -> list[float]:
    saida: list[float] = []
    for z in sorted(zs):
        if not saida or z - saida[-1] > NA_LINHA:
            saida.append(z)
    return saida


def _fora(x0: float, x1: float, vaos) -> list[tuple[float, float]]:
    """Os pedaços de [x0, x1] que sobram entre os `vaos`."""
    saida, x = [], x0
    for a, b, _c, _d in sorted(vaos):
        if a - x > PERTO:
            saida.append((x, a))
        x = max(x, b)
    return [*saida, (x, x1)] if x1 - x > PERTO else saida


def das_longarinas(edificio) -> dict:
    """{longarina: (contorno, ponto de onde ele conta em planta, rumo)} das paredes de contorno em polígono."""
    saida, por_id = {}, None
    for c in edificio.conjuntos_metalicos:
        if (k := do_fechamento(c)) is None:
            continue
        por_id = por_id or {b.id: b for b in edificio.barras_metalicas}
        a, b = c.pontos[:2]
        u = _unitario((b[0] - a[0], b[1] - a[1], 0.0))
        saida |= {i: (k, a[:2], u[:2]) for i in c.barras.values() if i in por_id and por_id[i].funcao == bm.LONGARINA}
    return saida
