"""A chapa de aço dobrada (AS.7): do contorno aberto, com as linhas de dobra, para a peça no espaço. Sem Qt.

A chapa guarda o contorno como sai do corte e, para cada dobra, a linha, o ângulo e o raio interno, como o bloco KA do DSTV. A dobra ocupa uma
faixa com o comprimento do arco na linha média (decisão do Eng. Rodrigo na D-3272), metade de cada lado da linha. Fora das faixas a chapa é
plana: a região fixa, que fica no plano da chapa, e as abas, cada uma levada pelas dobras que a separam dela.

Coordenadas em m, nos eixos da chapa: x e y no contorno aberto, z na espessura. O lado que dobra é o da esquerda de quem anda na linha; o ângulo
positivo o leva para a frente.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np

FRENTE, ATRAS = "Frente", "Atrás"          # a face do chanfro de solda; a outra opção é nos dois lados
FACETA = math.radians(15.0)      # o arco da dobra em lados planos, na malha e nas vistas
AREA_NULA = 1e-9                 # m²
PERTO = 1e-7                     # m
ABA_MINIMA = 0.001               # m de trecho plano depois da dobra


class DobraInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Faixa:
    """Uma dobra na chapa aberta."""
    poligono: object
    corda: tuple                                     # a linha de dobra dentro da chapa
    e: np.ndarray                                    # ao longo da linha
    q: np.ndarray                                    # para o lado que dobra
    meia: float                                      # m, da linha à ponta do arco
    raio: float                                      # m, da linha média
    angulo: float                                    # rad, sem sinal
    sinal: float

    def distancia(self, p) -> float:
        return float((np.asarray(p, float)[:2] - self.corda[0]) @ self.q)

    @property
    def lados(self) -> np.ndarray:
        """As distâncias à linha em que o arco se parte em facetas."""
        return np.linspace(-self.meia, self.meia, max(2, math.ceil(self.angulo / FACETA - 1e-9)) + 1)

    def quadro(self, phi: float, meio: float) -> tuple[np.ndarray, np.ndarray]:
        """(R, o) da seção girada de `phi`: p = o + R·(d, ao longo, z − meio), com d contado a partir dela. `meio`: a cota da linha média."""
        c, s = math.cos(phi), self.sinal * math.sin(phi)
        ao_lado, normal = np.array([*(c * self.q), s]), np.array([*(-s * self.q), c])
        o = np.array([*(self.corda[0] + (self.raio * math.sin(phi) - self.meia) * self.q), meio + self.sinal * self.raio * (1 - math.cos(phi))])
        return np.column_stack([ao_lado, np.array([*self.e, 0.0]), normal]), o


class ChapaAberta:
    """As regiões planas e as faixas de dobra de um contorno, com o que leva cada uma ao lugar dela."""

    def __init__(self, contorno, dobras, z0: float, z1: float) -> None:
        from shapely.geometry import LineString, Point, Polygon
        from shapely.ops import unary_union
        self.z0, self.z1 = z0, z1
        self.meio, t = (z0 + z1) / 2, z1 - z0
        self.contorno = tuple((float(x), float(y)) for x, y in contorno)
        self.poligono = Polygon(self.contorno)
        x0, y0, x1, y1 = self.poligono.bounds
        longe = 2 * math.hypot(x1 - x0, y1 - y0) + 1.0
        self.faixas: list[Faixa] = []
        for ax, ay, bx, by, angulo, raio in dobras:
            a, b = np.array([ax, ay], float), np.array([bx, by], float)
            e = (b - a) / max(float(np.linalg.norm(b - a)), 1e-12)
            q, m = np.array([-e[1], e[0]]), (a + b) / 2
            corte = self.poligono.intersection(LineString([m - longe * e, m + longe * e]))
            corda = min((g for g in getattr(corte, "geoms", [corte]) if g.geom_type == "LineString" and g.length > PERTO), key=lambda g: g.distance(Point(m)),
                        default=None)
            if corda is None or corda.distance(Point(m)) > 1e-4:
                raise DobraInvalida("a linha de dobra está fora da chapa")
            p, r = sorted((np.array(c) for c in (corda.coords[0], corda.coords[-1])), key=lambda c: float(c @ e))
            medio = raio / 1000.0 + t / 2
            teta = math.radians(abs(angulo))
            meia = medio * teta / 2
            tira = Polygon([m - longe * e - meia * q, m + longe * e - meia * q, m + longe * e + meia * q, m - longe * e + meia * q])
            faixa = self._pedaco(self.poligono.intersection(tira), corda)
            ds = [float((np.array(c) - m) @ q) for c in faixa.exterior.coords]
            if min(ds) > -meia + PERTO or max(ds) < meia - PERTO:
                raise DobraInvalida("não sobra chapa plana depois da dobra: diminua o raio ou afaste a linha da borda")
            self.faixas.append(Faixa(faixa, (p, r), e, q, meia, medio, teta, math.copysign(1.0, angulo)))
        for k, f in enumerate(self.faixas):
            if any(f.poligono.intersection(g.poligono).area > AREA_NULA for g in self.faixas[:k]):
                raise DobraInvalida("as dobras ficam uma em cima da outra: afaste as linhas ou diminua o raio")
        resto = self.poligono
        if self.faixas:
            # a faixa engorda um nada para a diferença não deixar lascas
            resto = self.poligono.difference(unary_union([f.poligono.buffer(1e-10, join_style="mitre") for f in self.faixas]))
        self.planas = [g for g in getattr(resto, "geoms", [resto]) if g.area > AREA_NULA]
        self._montar()

    @staticmethod
    def _pedaco(g, corda):
        return max((p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon"), key=lambda p: p.intersection(corda).length)

    def _nas_pontas(self, f: Faixa, lado: float) -> list[int]:
        """As regiões planas que encostam na faixa do lado dado."""
        from shapely.geometry import LineString
        c = np.array(f.poligono.exterior.coords)
        achadas = []
        for a, b in zip(c, c[1:]):
            if abs(f.distancia(a) - lado) < PERTO and abs(f.distancia(b) - lado) < PERTO and np.linalg.norm(b - a) > PERTO:
                trecho = LineString([a, b]).buffer(1e-6)
                achadas += [k for k, g in enumerate(self.planas) if k not in achadas and g.intersection(trecho).area > 1e-13]
        return achadas

    def _montar(self) -> None:
        vizinhas = [(self._nas_pontas(f, -f.meia), self._nas_pontas(f, f.meia)) for f in self.faixas]
        for f, (antes, depois) in zip(self.faixas, vizinhas):
            if set(antes) & set(depois):
                raise DobraInvalida("a linha de dobra não separa a chapa em duas partes")
            if not antes or max((np.ptp([f.distancia(c) for c in self.planas[k].exterior.coords]) for k in depois), default=0.0) < ABA_MINIMA:
                raise DobraInvalida("não sobra chapa plana depois da dobra: diminua o raio ou afaste a linha da borda")
        movidas = {k for _a, depois in vizinhas for k in depois}
        fixas = [k for k in range(len(self.planas)) if k not in movidas]
        if len(fixas) != 1:
            raise DobraInvalida("as dobras não deixam uma parte da chapa parada")
        self.fixa = fixas[0]
        quadros: dict[int, tuple[np.ndarray, np.ndarray]] = {self.fixa: (np.eye(3), np.zeros(3))}
        self._da_faixa: dict[int, tuple[np.ndarray, np.ndarray]] = {}
        mudou = True
        while mudou:
            mudou = False
            for i, (f, (antes, depois)) in enumerate(zip(self.faixas, vizinhas)):
                pai = next((quadros[k] for k in antes if k in quadros), None)
                if i in self._da_faixa or pai is None:
                    continue
                self._da_faixa[i], mudou = pai, True
                R, o = f.quadro(f.angulo, self.meio)
                # de (x, y, z) para (d a partir do fim do arco, ao longo, z − meio)
                M = np.array([[*f.q, 0.0], [*f.e, 0.0], [0.0, 0.0, 1.0]])
                w = -np.array([float(f.corda[0] @ f.q) + f.meia, float(f.corda[0] @ f.e), self.meio])
                for k in antes:
                    quadros.setdefault(k, pai)
                for k in depois:
                    quadros[k] = (pai[0] @ R @ M, pai[1] + pai[0] @ (o + R @ w))
        if len(quadros) != len(self.planas) or len(self._da_faixa) != len(self.faixas):
            raise DobraInvalida("as dobras não deixam uma parte da chapa parada")
        self.quadros = [quadros[k] for k in range(len(self.planas))]

    # --- os pontos ----------------------------------------------------------------------------------------------------
    def onde(self, x: float, y: float) -> tuple[str, int]:
        """("plana" ou "faixa", índice) da região do ponto; fora da chapa, a mais perto."""
        from shapely.geometry import Point
        p = Point(x, y)
        _d, _ordem, tipo, k = min([(round(g.distance(p), 9), 0, "plana", k) for k, g in enumerate(self.planas)]
                                  + [(round(f.poligono.distance(p), 9), 1, "faixa", k) for k, f in enumerate(self.faixas)])
        return tipo, k

    def quadro_em(self, x: float, y: float) -> tuple[np.ndarray, np.ndarray]:
        """(R, o): p = o + R·(x, y, z) na região do ponto. Na faixa, o do plano que tangencia o arco ali."""
        if not self.faixas:
            return self.quadros[0]
        tipo, k = self.onde(x, y)
        if tipo == "plana":
            return self.quadros[k]
        f, (Rp, op) = self.faixas[k], self._da_faixa[k]
        d = f.distancia((x, y))
        R, o = f.quadro(min(f.angulo, max(0.0, (d + f.meia) / f.raio)), self.meio)
        M = np.array([[*f.q, 0.0], [*f.e, 0.0], [0.0, 0.0, 1.0]])
        w = -np.array([float(f.corda[0] @ f.q) + d, float(f.corda[0] @ f.e), self.meio])
        return Rp @ R @ M, op + Rp @ (o + R @ w)

    def ponto(self, x: float, y: float, z: float) -> np.ndarray:
        R, o = self.quadro_em(x, y)
        return o + R @ np.array([x, y, z])

    # --- o corpo ------------------------------------------------------------------------------------------------------
    def pedacos(self) -> list[tuple[object, np.ndarray, np.ndarray]]:
        """[(polígono aberto, R, o)] dos trechos retos: as regiões planas e as facetas dos arcos, cada uma no plano do meio dela."""
        from shapely.geometry import Polygon
        saida = [(g, *q) for g, q in zip(self.planas, self.quadros)]
        for f in self.faixas:
            for a, b in zip(f.lados, f.lados[1:]):
                g = f.poligono.intersection(Polygon(self._tira(f, a, b)))
                for p in getattr(g, "geoms", [g]):
                    if p.geom_type == "Polygon" and p.area > 1e-12:
                        m = f.corda[0] + (a + b) / 2 * f.q
                        c = p.representative_point()
                        s = float((np.array([c.x, c.y]) - m) @ f.e)
                        saida.append((p, *self.quadro_em(*(m + s * f.e))))
        return saida

    @staticmethod
    def _tira(f: Faixa, a: float, b: float) -> list:
        p, r = f.corda[0] - 1e3 * f.e, f.corda[1] + 1e3 * f.e
        return [p + a * f.q, r + a * f.q, r + b * f.q, p + b * f.q]

    def cortes(self) -> list[tuple[Faixa, float]]:
        """As retas que partem o contorno: as pontas e as facetas de cada arco."""
        return [(f, float(d)) for f in self.faixas for d in f.lados]

    def secao(self) -> list[tuple[float, float]] | None:
        """A seção da chapa dobrada, em m, se todas as dobras são paralelas: (ao longo da região fixa, altura)."""
        if not self.faixas or any(abs(float(f.e @ self.faixas[0].q)) > 1e-6 for f in self.faixas):
            return None
        q, e = self.faixas[0].q, self.faixas[0].e
        pontos = np.array(self.contorno) @ q
        paradas = sorted({round(float(v), 9) for v in (pontos.min(), pontos.max(), *(float(f.corda[0] @ q) + s * d for f in self.faixas
                                                                                    for s in [math.copysign(1.0, float(f.q @ q))] for d in f.lados))})
        lados = []
        for z in (self.z0, self.z1):
            lado = []
            for v in paradas:
                a, b = self._na_reta(q, e, v)
                p = self.ponto(*((a + b) / 2), z)
                lado.append((float(p[:2] @ q), float(p[2])))
            lados.append(lado)
        return [*lados[0], *lados[1][::-1]]

    def secoes(self) -> list[tuple[tuple, list[tuple[float, float]]]]:
        """AS.7b, com dobras em mais de uma direção: [((p, q), seção)], uma para cada conjunto de dobras paralelas que se seguem na chapa. A linha
        p–q é a do corte na chapa aberta e atravessa a maioria delas; a que ela não alcança ganha outra seção. Na seção, em m, a parte plana maior
        fica deitada. O corte acaba onde encontra uma dobra de outra direção."""
        n = len(self.faixas)
        lados = [{*self._nas_pontas(f, -f.meia), *self._nas_pontas(f, f.meia)} for f in self.faixas]
        grupos: list[set[int]] = []
        for i in range(n):
            junto = [g for g in grupos if any(lados[i] & lados[j] and abs(float(self.faixas[i].e @ self.faixas[j].q)) < 1e-6 for j in g)]
            grupos = [g for g in grupos if g not in junto] + [{i}.union(*junto)]
        saida = []
        for grupo in sorted(grupos, key=min):
            faltam = set(grupo)
            while faltam:
                f0 = self.faixas[min(faltam)]
                e, q = f0.e, f0.q
                vaos = {i: sorted(float(p @ e) for p in self.faixas[i].corda) for i in grupo}
                cs = sorted({x for v in vaos.values() for x in v})
                meios = [(a + b) / 2 for a, b in zip(cs, cs[1:]) if b - a > PERTO]
                meu = vaos[min(faltam)]
                # no meio do trecho comum, atravessando a dobra que falta; do corte que pega mais dobras, o do trecho maior
                c = max((m for m in meios if meu[0] < m < meu[1]), key=lambda m: (sum(a < m < b for i, (a, b) in vaos.items() if i in faltam),
                                                                                  sum(a < m < b for a, b in vaos.values()), -abs(m - sum(meu) / 2)))
                linha, pontos, passou = self._secao_em(e, q, c, float(f0.corda[0] @ q), grupo)
                saida.append((linha, pontos))
                faltam -= {min(faltam), *passou}
        return saida

    def _secao_em(self, e, q, c: float, v0: float, grupo) -> tuple[tuple, list, set[int]]:
        """O corte pela reta de cota `c` ao longo das dobras, no trecho em que está o ponto `v0`."""
        from shapely.geometry import LineString, Point
        from shapely.ops import unary_union
        reta = LineString([c * e - 1e3 * q, c * e + 1e3 * q]).intersection(self.poligono)
        outras = [f.poligono for i, f in enumerate(self.faixas) if i not in grupo]
        reta = reta.difference(unary_union(outras)) if outras else reta
        trecho = min((g for g in getattr(reta, "geoms", [reta]) if g.length > PERTO), key=lambda g: g.distance(Point(c * e + v0 * q)))
        v_a, v_b = sorted(float(np.array(p) @ q) for p in (trecho.coords[0], trecho.coords[-1]))
        minhas = {i: float(self.faixas[i].corda[0] @ q) for i in grupo if self.faixas[i].poligono.intersection(trecho).length > PERTO}
        paradas = sorted({v_a, v_b, *(m + math.copysign(1.0, float(self.faixas[i].q @ q)) * d for i, m in minhas.items() for d in self.faixas[i].lados)})
        planas = [k for k, g in enumerate(self.planas) if g.intersection(trecho).length > PERTO]
        R, o = self.quadros[max(planas, key=lambda k: self.planas[k].area)]
        lados = []
        for z in (self.z0, self.z1):
            p = [(np.array(self.ponto(*(c * e + min(v_b - 1e-9, max(v_a + 1e-9, v)) * q), z)) - o) @ R for v in paradas]
            lados.append([(float(x[:2] @ q), float(x[2])) for x in p])
        return (tuple(map(float, c * e + v_a * q)), tuple(map(float, c * e + v_b * q))), [*lados[0], *lados[1][::-1]], set(minhas)

    def _na_reta(self, q, e, v: float) -> tuple[np.ndarray, np.ndarray]:
        from shapely.geometry import LineString
        x0, x1 = np.min(np.array(self.contorno) @ q), np.max(np.array(self.contorno) @ q)
        w = min(x1 - 1e-7, max(x0 + 1e-7, v))
        g = self.poligono.intersection(LineString([w * q - 1e3 * e, w * q + 1e3 * e]))
        g = max((h for h in getattr(g, "geoms", [g]) if h.geom_type == "LineString"), key=lambda h: h.length)
        return tuple(np.array(c) + (v - w) * q for c in (g.coords[0], g.coords[-1]))


@lru_cache(maxsize=1024)
def _aberta(contorno: tuple, dobras: tuple, z0: float, z1: float) -> ChapaAberta:
    return ChapaAberta(contorno, dobras, z0, z1)


def aberta(c) -> ChapaAberta:
    """A de uma `ChapaMetalica`."""
    return _aberta(tuple(map(tuple, c.contorno)), tuple(map(tuple, c.dobras)), *c.faixa)


def no_edificio(c, R: np.ndarray, o: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """O quadro (R, o) da chapa nos eixos do edifício."""
    M = np.column_stack([c.u, c.v, c.normal]).astype(float)
    return M @ R, np.array(c.origem, float) + M @ o


def _t(v) -> tuple[float, float, float]:
    return tuple(round(float(x), 12) + 0.0 for x in v)


def regioes(c) -> list:
    """Cada região plana da chapa dobrada como uma chapa plana, com as mesmas coordenadas da chapa aberta."""
    if not c.dobras:
        return [c]
    from shapely.geometry import Point
    a = aberta(c)
    saida = []
    for g, q in zip(a.planas, a.quadros):
        R, o = no_edificio(c, *q)
        saida.append(replace(c, origem=_t(o), u=_t(R[:, 0]), v=_t(R[:, 1]), contorno=[tuple(p) for p in g.exterior.coords[:-1]], dobras=[], bordas=[],
                             aberturas=[x for x in c.aberturas if g.contains(Point(x[0]))]))
    return saida


# --- o corpo com chanfros de solda e dobras -----------------------------------------------------------------------------
def niveis(c) -> list[tuple[float, list[tuple[float, float]]]]:
    """[(z, contorno)] de trás para a frente: o contorno encolhe nos lados chanfrados. Todos com os mesmos vértices, na mesma ordem."""
    z0, z1 = c.faixa
    t, n = z1 - z0, len(c.contorno)
    recuos = [(z0, [0.0] * n), (z1, [0.0] * n)]
    alturas = {z0, z1}
    lados = []
    for lado, angulo, nariz, face in c.bordas:
        k = math.tan(math.radians(angulo))
        resto = t - nariz / 1000.0
        da_frente, de_tras = {FRENTE: (resto, 0.0), ATRAS: (0.0, resto)}.get(face, (resto / 2, resto / 2))
        lados.append((int(lado), k, z1 - da_frente, z0 + de_tras))
        alturas |= {round(z1 - da_frente, 9), round(z0 + de_tras, 9)}
    if c.biseis:                                             # MET.25m: o lado inclinado de uma face à outra
        return [(z, list(map(tuple, f))) for (z, _r), f in zip(recuos, c.nas_faces)]
    if not lados:
        return [(z, list(map(tuple, c.contorno))) for z, _r in recuos]
    saida = []
    for z in sorted(alturas):
        if saida and z - saida[-1][0] < 1e-6:
            continue
        r = [0.0] * n
        for lado, k, de, ate in lados:
            r[lado] = k * max(0.0, z - de, ate - z)
        saida.append((z, recuado(c.contorno, r)))
    return saida


def recuado(contorno, recuos) -> list[tuple[float, float]]:
    """O contorno com cada lado levado para dentro da distância dele (m)."""
    p = np.array(contorno, float)
    if not any(recuos):
        return [tuple(q) for q in p.tolist()]
    area = float((p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum())
    d = np.roll(p, -1, 0) - p
    d /= np.linalg.norm(d, axis=1)[:, None]
    dentro = np.column_stack([-d[:, 1], d[:, 0]]) * math.copysign(1.0, area)
    saida = []
    for k in range(len(p)):
        a, b, ra, rb = dentro[k - 1], dentro[k], recuos[k - 1], recuos[k]
        det = a[0] * b[1] - a[1] * b[0]
        if abs(det) < 1e-6:                                  # lados na mesma reta
            q = p[k] + max(ra, rb) * b
        else:
            q = p[k] + np.array([ra * b[1] - rb * a[1], a[0] * rb - b[0] * ra]) / det
        saida.append((float(q[0]), float(q[1])))
    return saida


@dataclass(frozen=True)
class Corpo:
    """Em m, nos eixos do edifício. `faces`: (contorno, vazios); as tampas, de trás e da frente, vêm antes dos lados."""
    faces: list
    linhas: list                                     # as arestas à vista: [(a, b)]
    volume: float


def escareado(x: float, y: float, furo: float, boca: float, angulo: float, face: str, z0: float, z1: float, n: int = 16) -> list[tuple[float, list]]:
    """AS.7b: os anéis do furo com a boca em cone, [(z, contorno)] de trás para a frente, em m; diâmetros em mm. Se o cone não cabe na espessura,
    ele sai pela outra face, com o furo já maior que o do parafuso."""
    t, k = z1 - z0, math.tan(math.radians(angulo / 2.0))
    fundo = (boca - furo) / 2000.0 / k

    def anel(r: float) -> list:
        return [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    da_face = [(0.0, boca / 2000.0), (fundo, furo / 2000.0), (t, furo / 2000.0)] if fundo < t - 1e-7 else [(0.0, boca / 2000.0), (t, boca / 2000.0 - t * k)]
    return [(z1 - d, anel(r)) for d, r in reversed(da_face)] if face == FRENTE else [(z0 + d, anel(r)) for d, r in da_face]


def corpo(c, vazios=()) -> Corpo:
    """O corpo da chapa com dobras, chanfros e os `vazios` dados, na chapa aberta, em m: o contorno, igual em toda a espessura, ou os anéis de um
    furo escareado (`escareado`)."""
    from shapely.geometry import Point, Polygon
    from shapely.geometry.polygon import orient
    a = aberta(c)
    M, origem = np.column_stack([c.u, c.v, c.normal]).astype(float), np.array(c.origem, float)
    camadas = niveis(c)
    vazios = [v if isinstance(v[0][1], list) else [(a.z0, v), (a.z1, v)] for v in vazios]

    def levar(p, z) -> np.ndarray:
        return origem + M @ a.ponto(float(p[0]), float(p[1]), z)
    faces, linhas = [], []

    def tampa(z: float, contorno) -> None:
        nivel = Polygon(contorno)
        for g, _R, _o in a.pedacos():
            corte = nivel if c.biseis else g.intersection(nivel) if c.bordas else g
            for p in getattr(corte, "geoms", [corte]):
                if p.geom_type != "Polygon" or p.area < 1e-12:
                    continue
                p = orient(p)
                dentro = [v[0 if z == camadas[0][0] else -1][1] for v in vazios if p.contains(Point(v[0][1][0]))]
                aneis = [[np.array(q) for q in p.exterior.coords[:-1]], *([np.array(q) for q in v] for v in dentro)]
                if z == camadas[0][0]:
                    aneis = [x[::-1] for x in aneis]
                m = p.representative_point()
                R, o = a.quadro_em(m.x, m.y) if len(a.faixas) == 0 or a.onde(m.x, m.y)[0] == "plana" else (None, None)
                # na região plana, um quadro só; na faceta, cada ponto na geratriz dele
                tres = [np.array([origem + M @ (o + R @ (*q, z)) if R is not None else levar(q, z) for q in x]) for x in aneis]
                faces.append((tres[0], tres[1:]))
    tampa(*camadas[0])
    tampa(*camadas[-1])
    # os lados, camada a camada, partidos nas facetas das dobras
    n, retas = len(c.contorno), a.cortes()
    base = [np.array(p, float) for p in c.contorno]
    cortados = []
    for i in range(n):
        p, q = base[i], base[(i + 1) % n]
        meus = []
        for f, d in retas:
            x, y = f.distancia(p) - d, f.distancia(q) - d
            if x * y < 0 and min(abs(x), abs(y)) > PERTO and f.poligono.distance(Point(p + x / (x - y) * (q - p))) < 1e-6:
                meus.append((x / (x - y), f, d))
        cortados.append([(f, d) for _t, f, d in sorted(meus, key=lambda m: m[0])])

    def do_lado(contorno, i: int, z: float) -> list[np.ndarray]:
        p, q = np.array(contorno[i]), np.array(contorno[(i + 1) % n])
        ts = [0.0]
        for f, d in cortados[i]:
            x, y = f.distancia(p) - d, f.distancia(q) - d
            t = x / (x - y) if abs(x - y) > 1e-12 else -1.0
            if not ts[-1] <= t <= 1.0:
                raise DobraInvalida("o chanfro chega à dobra: diminua a profundidade dele")
            ts.append(t)
        return [levar(p + t * (q - p), z) for t in (*ts, 1.0)]
    por_camada = [[do_lado(contorno, i, z) for i in range(n)] for z, contorno in camadas]
    for baixo, alto in zip(por_camada, por_camada[1:]):
        for i in range(n):
            for (p, q), (r, s) in zip(zip(baixo[i], baixo[i][1:]), zip(alto[i], alto[i][1:])):
                quadro = [p, q, s, r]
                quadro = [x for k, x in enumerate(quadro) if np.linalg.norm(x - quadro[k - 1]) > 1e-9]
                if len(quadro) < 3:
                    continue
                normal = np.cross(quadro[1] - quadro[0], quadro[2] - quadro[0])
                if len(quadro) == 4 and abs(float((quadro[3] - quadro[0]) @ normal)) > 1e-7 * max(float(np.linalg.norm(normal)), 1e-12):
                    faces += [(np.array(quadro[:3]), []), (np.array([quadro[0], *quadro[2:]]), [])]
                else:
                    faces.append((np.array(quadro), []))
    for v in vazios:
        for (z, de), (w, ate) in zip(v, v[1:]):
            for p, q, r, s in zip(de, (*de[1:], de[0]), ate, (*ate[1:], ate[0])):
                faces.append((np.array([levar(q, z), levar(p, z), levar(r, w), levar(s, w)]), []))
    # as linhas à vista
    for k, camada in enumerate(por_camada):
        nas_pontas = k in (0, len(por_camada) - 1)
        for i in range(n):
            if nas_pontas or any(np.linalg.norm(p - q) > 1e-6 for p, q in zip(_no_plano(camadas, k, i), _no_plano(camadas, k - 1, i))) \
                    or any(np.linalg.norm(p - q) > 1e-6 for p, q in zip(_no_plano(camadas, k, i), _no_plano(camadas, k + 1, i))):
                linhas += list(zip(camada[i], camada[i][1:]))
    for i in range(n):
        d0, d1 = base[i] - base[i - 1], base[(i + 1) % n] - base[i]
        giro = abs(math.atan2(d0[0] * d1[1] - d0[1] * d1[0], float(d0 @ d1)))
        if giro > math.radians(20.0):
            linhas += [(x[i][0], y[i][0]) for x, y in zip(por_camada, por_camada[1:])]
    for f in a.faixas:
        for d in (-f.meia, f.meia):
            c0, c1 = (p + d * f.q for p in f.corda)
            linhas += [(levar(c0, z), levar(c1, z)) for z in (a.z0, a.z1)]
    for v in vazios:
        linhas += [(levar(p, z), levar(q, z)) for z, anel in v for p, q in zip(anel, (*anel[1:], anel[0]))]
    return Corpo(faces, linhas, _volume(c, camadas, vazios))


def _no_plano(camadas, k: int, i: int) -> tuple[np.ndarray, np.ndarray]:
    c = camadas[k][1]
    return np.array(c[i]), np.array(c[(i + 1) % len(c)])


def _volume(c, camadas, vazios) -> float:
    from shapely.geometry import Polygon
    areas = [(z, Polygon(p).area) for z, p in camadas]
    inteiro = 0.0
    for (z, a), (w, b), (p, q) in zip(areas, areas[1:], [(x[1], y[1]) for x, y in zip(camadas, camadas[1:])]):
        meio = Polygon([((x[0] + y[0]) / 2, (x[1] + y[1]) / 2) for x, y in zip(p, q)]).area
        inteiro += (w - z) / 6 * (a + 4 * meio + b)          # exato: a área varia com o quadrado da altura
    for v in vazios:
        for (z, a), (w, b) in zip(v, v[1:]):
            m, n = Polygon(a).area, Polygon(b).area
            inteiro -= (w - z) / 3 * (m + n + math.sqrt(m * n))
    return inteiro


def oblongo(x: float, y: float, largura: float, comprimento: float, angulo: float, n: int = 8) -> list[tuple[float, float]]:
    """O contorno do furo oblongo (m) de centro (x, y): `largura` e `comprimento` totais em mm, `angulo` em graus a partir de x."""
    r, meia, g = largura / 2000.0, (comprimento - largura) / 2000.0, math.radians(angulo)
    c, s = math.cos(g), math.sin(g)
    pontos = [(sinal * meia + r * math.cos(b), r * math.sin(b)) for sinal, de in ((1.0, -math.pi / 2), (-1.0, math.pi / 2))
              for b in (de + math.pi * k / n for k in range(n + 1))]
    return [(x + c * p - s * q, y + s * p + c * q) for p, q in pontos]
