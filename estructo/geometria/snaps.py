"""Snaps da planta de lançamento (J.1, ADR-0006). Sem Qt.

O cursor é levado a um ponto notável do desenho quando passa perto dele (raio em metros do modelo, que a planta
calcula a partir do raio em pixels e do zoom):
- Ponto: vértices e pontos de inserção (cantos de pilar, pontas de eixo de viga, vértices de laje);
- Interseção: cruzamento de dois segmentos (eixos e faces);
- Perpendicular: pé da perpendicular baixada do ponto base sobre um segmento;
- No eixo: ponto mais perto do cursor sobre o eixo de uma viga (pedido de 10/11/2026: a viga que chega inclinada
  também se apoia no eixo da outra, onde a perpendicular não cai);
- Ortogonal: o cursor anda só nas duas direções da cruz (eixos x e y, ou girados) a partir do ponto base;
- Distância digitada: comprimento, deslocamento relativo (@dx;dy), ponto absoluto (x;y) ou polar (r<ângulo em graus).

J.19 (pedido de 11/11/2026 19h22): os modos de captura do AutoCAD (osnap): Extremidade, Ponto médio, Centro, Centro
geométrico, Nó, Quadrante, Interseção, Extensão, Inserção, Perpendicular, Tangente, Mais próximo, Interseção aparente e
Paralelo, mais No eixo e Ortogonal. Os de ponto (o ponto notável a até um raio do cursor) disputam pela distância, com
a ordem de SNAPS_DE_PONTO no empate; depois vêm Perpendicular e Tangente (pedem o ponto base), Extensão e Paralelo
(pelas linhas adquiridas: as que o cursor tocou por último), No eixo e Mais próximo; Centro e Centro geométrico também
acodem com o cursor sobre a curva ou o contorno desenhado (como no AutoCAD), se nada antes achou alvo e o Ortogonal não
está guiando; por fim, o Ortogonal. Fórmulas de geometria analítica: interseção paramétrica de segmentos e projeção ortogonal
(O'Rourke, Computational Geometry in C, 2ª ed., seções 1.5 e 7.2).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Iterable, Sequence

import numpy as np

Ponto = tuple[float, float]
Segmento = tuple[Ponto, Ponto]

TIPOS_SNAP = ("Extremidade", "Ponto médio", "Centro", "Centro geométrico", "Nó", "Quadrante", "Interseção", "Extensão",
              "Inserção", "Perpendicular", "Tangente", "Mais próximo", "Interseção aparente", "Paralelo", "No eixo",
              "Ortogonal")
# os de ponto, na ordem de desempate (a distância ao cursor decide primeiro)
SNAPS_DE_PONTO = ("Extremidade", "Interseção", "Ponto médio", "Centro", "Quadrante", "Nó", "Inserção",
                  "Centro geométrico", "Interseção aparente")
# J.19: nomes antigos (arquivos de configuração e testes de antes): "Ponto" ligava vértices, inserção e centros
APELIDOS_SNAP = {"Ponto": ("Extremidade", "Inserção", "Centro", "Quadrante", "Nó")}
MAX_ADQUIRIDAS = 4         # linhas adquiridas para Extensão, Paralelo e Interseção aparente (como o AutoCAD: poucas)
TOLERANCIA_PARALELO = math.radians(4.0)   # o cursor a até 4° da direção da linha adquirida
# J.15g3 (pedido de 11/11/2026 01h58): ponto mais perto do cursor sobre qualquer segmento das referências; a planta o
# liga só na posição final da cota (o clique define o alinhamento da linha de cota)
SOBRE_A_LINHA = "Sobre a linha"
EPS = 1e-12


@dataclass(frozen=True)
class Snap:
    tipo: str
    ponto: Ponto


# Círculo ou arco: (centro, raio, ângulo inicial, varredura) em rad; varredura 2π = círculo, negativa = horário
Circulo = tuple[Ponto, float, float, float]


@dataclass(frozen=True)
class Referencias:
    """O que a planta oferece aos snaps: pontos notáveis e segmentos."""
    pontos: tuple[Ponto, ...] = ()          # vértices e pontas (Extremidade)
    segmentos: tuple[Segmento, ...] = ()    # lados e linhas (Ponto médio, Interseção, Perpendicular, Mais próximo...)
    eixos: tuple[Segmento, ...] = ()        # trechos dos eixos das vigas (snap No eixo)
    circulos: tuple[Circulo, ...] = ()      # J.19: Centro, Quadrante, Tangente, Mais próximo
    curvas: tuple[Segmento, ...] = ()       # J.19: trechos das curvas (Interseção e Mais próximo, sem ponto médio)
    poligonos: tuple[tuple[Ponto, ...], ...] = ()   # J.19: contornos fechados (Centro geométrico, perto do centroide)
    insercoes: tuple[Ponto, ...] = ()       # J.19: ponto de inserção do pilar, do texto e do símbolo
    nos: tuple[Ponto, ...] = ()             # J.19: pontos de definição das cotas e marcas de nível
    centros: tuple[Ponto, ...] = ()         # J.19: centros avulsos (elipse)
    quadrantes: tuple[Ponto, ...] = ()      # J.19: quadrantes avulsos (vértices da elipse)
    desenhados: tuple[tuple[Ponto, ...], ...] = ()  # J.19: formas desenhadas e hachuras: o centroide acode também
    #                                                 com o cursor sobre o contorno (os elementos estruturais, não)
    medios_extra: tuple[Ponto, ...] = ()    # J.19: ponto médio das curvas (o meio do arco)
    _matriz: np.ndarray = field(default=None, repr=False, compare=False)
    _medios: tuple = field(default=None, repr=False, compare=False)
    _centroides: tuple = field(default=None, repr=False, compare=False)
    _desenhados_c: tuple = field(default=None, repr=False, compare=False)
    _conjunto: frozenset = field(default=None, repr=False, compare=False)
    _caixas: dict = field(default=None, repr=False, compare=False)
    # IU.F103: chave de `_sem_repetidos` → ponto, dos `pontos` (quando quem fez já tinha): `somar` junta sem refazer
    _chaves: dict = field(default=None, repr=False, compare=False)

    def matriz(self) -> np.ndarray:
        if self._matriz is None:
            object.__setattr__(self, "_matriz", np.asarray(self.pontos, dtype=float).reshape(-1, 2))
        return self._matriz

    def medios(self) -> tuple[Ponto, ...]:
        if self._medios is None:
            object.__setattr__(self, "_medios", tuple(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                                                      for a, b in self.segmentos))
        return self._medios

    def centroides(self) -> tuple[Ponto, ...]:
        if self._centroides is None:
            object.__setattr__(self, "_centroides", tuple(c for c in (centroide(p) for p in
                                                                      (*self.poligonos, *self.desenhados))
                                                          if c is not None))
        return self._centroides

    def desenhados_com_centroide(self) -> tuple[tuple[tuple[Ponto, ...], Ponto], ...]:
        if self._desenhados_c is None:
            object.__setattr__(self, "_desenhados_c", tuple((a, c) for a in self.desenhados
                                                            if (c := centroide(a)) is not None))
        return self._desenhados_c

    def conjunto_de_segmentos(self) -> frozenset:
        if self._conjunto is None:
            object.__setattr__(self, "_conjunto", frozenset(self.segmentos))
        return self._conjunto

    # --- M9 (2º diagnóstico de desempenho, 13/12/2026): triagem pelas caixas ------------------------------------
    # O cursor só pega o que está a até `raio` dele, e a distância a um segmento nunca é menor que a distância à caixa
    # dele: quem fica fora da caixa alargada de `raio` não passaria no teste exato. As listas abaixo são as de antes
    # sem esses (mesma ordem), e o teste exato continua o mesmo: o snap sai igual, sem percorrer 15 mil traços em
    # Python a cada movimento do mouse.
    def _caixas_de(self, nome: str) -> np.ndarray:
        if self._caixas is None:
            object.__setattr__(self, "_caixas", {})
        caixas = self._caixas.get(nome)
        if caixas is None:
            if nome in ("medios", "centroides", "nos"):
                pontos = {"medios": lambda: (*self.medios(), *self.medios_extra), "centroides": self.centroides,
                          "nos": lambda: self.nos}[nome]()
                m = np.asarray(pontos, dtype=float).reshape(-1, 2)
                caixas = np.hstack([m, m])
            else:
                caixas = _caixas_dos_segmentos(np.asarray(getattr(self, nome), dtype=float).reshape(-1, 4))
            self._caixas[nome] = caixas
        return caixas

    def _perto(self, nome: str, lista: Sequence, p: Ponto, raio: float) -> list:
        caixas = self._caixas_de(nome)
        if not len(caixas):
            return []
        r = raio * (1.0 + 1e-9) + 1e-12             # folga contra o arredondamento do teste exato
        x, y = p
        dentro = np.flatnonzero((caixas[:, 0] <= x + r) & (caixas[:, 2] >= x - r)
                                & (caixas[:, 1] <= y + r) & (caixas[:, 3] >= y - r))
        return [lista[i] for i in dentro.tolist()]

    def segmentos_perto(self, p: Ponto, raio: float) -> list[Segmento]:
        """Os segmentos (na ordem de `segmentos`) cuja caixa fica a até `raio` de `p`."""
        return self._perto("segmentos", self.segmentos, p, raio)

    def curvas_perto(self, p: Ponto, raio: float) -> list[Segmento]:
        return self._perto("curvas", self.curvas, p, raio)

    def eixos_perto(self, p: Ponto, raio: float) -> list[Segmento]:
        return self._perto("eixos", self.eixos, p, raio)

    def medios_perto(self, p: Ponto, raio: float) -> list[Ponto]:
        """Os pontos médios (dos segmentos e os extras, nessa ordem) a até `raio` de `p` em x e em y."""
        return self._perto("medios", (*self.medios(), *self.medios_extra), p, raio)

    def centroides_perto(self, p: Ponto, raio: float) -> list[Ponto]:
        return self._perto("centroides", self.centroides(), p, raio)

    def nos_perto(self, p: Ponto, raio: float) -> list[Ponto]:
        return self._perto("nos", self.nos, p, raio)


def _caixas_dos_segmentos(m: np.ndarray) -> np.ndarray:
    return np.column_stack([np.minimum(m[:, 0], m[:, 2]), np.minimum(m[:, 1], m[:, 3]),
                            np.maximum(m[:, 0], m[:, 2]), np.maximum(m[:, 1], m[:, 3])])


def guardar_matrizes(refs: Referencias, matriz: np.ndarray | None, segmentos: np.ndarray | None,
                     medios: tuple, centroides: tuple, m_centroides: np.ndarray | None) -> None:
    """IU.F111 (15/12/2026): deixa nas referências as contas preguiçosas da triagem do cursor já feitas por quem as
    montou juntando partes guardadas (`planta.referencias_de_snap`): `matriz` dos pontos (sem repetidos, na ordem de
    `pontos`), os `segmentos` em matriz (n, 4), os médios deles e os centros geométricos dos polígonos. Só vale para
    referências sem `desenhados` nem `medios_extra` (as listas das contas ficam só com as partes juntadas)."""
    if refs.desenhados or refs.medios_extra:
        raise ValueError("guardar_matrizes: referências com desenhados ou médios extras")
    caixas: dict = {}
    if matriz is not None:
        object.__setattr__(refs, "_matriz", matriz.reshape(-1, 2))
    elif not refs.pontos:
        object.__setattr__(refs, "_matriz", np.zeros((0, 2)))
    m = (segmentos if segmentos is not None else np.zeros((0, 4))).reshape(-1, 4)
    caixas["segmentos"] = _caixas_dos_segmentos(m)
    object.__setattr__(refs, "_medios", tuple(medios))
    md = (m[:, :2] + m[:, 2:]) / 2
    caixas["medios"] = np.hstack([md, md])
    object.__setattr__(refs, "_centroides", tuple(centroides))
    mc = (m_centroides if m_centroides is not None else np.zeros((0, 2))).reshape(-1, 2)
    caixas["centroides"] = np.hstack([mc, mc])
    object.__setattr__(refs, "_caixas", caixas)


def _juntar_matrizes(saida: Referencias, a: Referencias, b: Referencias, novos_de_b: list | None) -> None:
    """IU.F111: as contas preguiçosas de `a` (a planta, grande) que já estavam feitas passam para a soma juntando as de
    `b` (pequena); mesmos valores da conta feita na soma. `novos_de_b`: os pontos de `b` que entraram (na ordem)."""
    caixas: dict = {}
    if a._matriz is not None:
        if not b.pontos:
            object.__setattr__(saida, "_matriz", a._matriz)
        elif novos_de_b is not None:
            nb = np.asarray(novos_de_b, dtype=float).reshape(-1, 2)
            object.__setattr__(saida, "_matriz", np.concatenate([a._matriz, nb]) if len(nb) else a._matriz)
    if a._medios is not None:
        object.__setattr__(saida, "_medios", a._medios + b.medios())
    ca = a._caixas or {}
    if "segmentos" in ca:
        caixas["segmentos"] = np.concatenate([ca["segmentos"], b._caixas_de("segmentos")]) if b.segmentos \
            else ca["segmentos"]
    if "medios" in ca and not a.medios_extra and not b.medios_extra:
        caixas["medios"] = np.concatenate([ca["medios"], b._caixas_de("medios")]) if b.segmentos else ca["medios"]
    if not a.desenhados:              # a ordem é (polígonos de a, de b, desenhados de a, de b)
        if a._centroides is not None:
            object.__setattr__(saida, "_centroides", a._centroides + b.centroides())
        if "centroides" in ca:
            caixas["centroides"] = np.concatenate([ca["centroides"], b._caixas_de("centroides")]) \
                if (b.poligonos or b.desenhados) else ca["centroides"]
    if caixas:
        object.__setattr__(saida, "_caixas", caixas)


def normalizar_ativos(ativos: Iterable[str] | None) -> set[str]:
    """Os tipos ligados, com os nomes antigos trocados pelos de hoje (APELIDOS_SNAP)."""
    if ativos is None:
        return set(TIPOS_SNAP)
    saida: set[str] = set()
    for t in ativos:
        saida |= set(APELIDOS_SNAP.get(t, (t,)))
    return saida


def centroide(anel: Sequence[Ponto]) -> Ponto | None:
    """Centro geométrico (centroide da área) do polígono fechado: fórmula do polígono simples (shoelace; O'Rourke,
    Computational Geometry in C, 2ª ed., seção 1.3); sem área: None."""
    n = len(anel)
    if n < 3:
        return None
    a = cx = cy = 0.0
    for i in range(n):
        x0, y0 = anel[i]
        x1, y1 = anel[(i + 1) % n]
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    if abs(a) <= EPS:
        return None
    return cx / (3 * a), cy / (3 * a)


def _no_arco(ang: float, a0: float, varredura: float) -> bool:
    """O ângulo `ang` está no arco que parte de a0 e varre `varredura` (rad)?"""
    if abs(varredura) >= 2 * math.pi - 1e-12:
        return True
    if varredura >= 0:
        return (ang - a0) % (2 * math.pi) <= varredura + 1e-12
    return (a0 - ang) % (2 * math.pi) <= -varredura + 1e-12


def quadrantes_do_circulo(c: Circulo) -> list[Ponto]:
    """Pontos a 0°, 90°, 180° e 270° do centro que estão na curva."""
    (cx, cy), r, a0, v = c
    return [(cx + r * math.cos(k * math.pi / 2), cy + r * math.sin(k * math.pi / 2)) for k in range(4)
            if _no_arco(k * math.pi / 2, a0, v)]


def distancia_ao_circulo(p: Ponto, c: Circulo) -> float:
    (cx, cy), r, a0, v = c
    ang = math.atan2(p[1] - cy, p[0] - cx)
    if _no_arco(ang, a0, v):
        return abs(math.hypot(p[0] - cx, p[1] - cy) - r)
    pontas = [(cx + r * math.cos(a0), cy + r * math.sin(a0)), (cx + r * math.cos(a0 + v), cy + r * math.sin(a0 + v))]
    return min(math.dist(p, q) for q in pontas)


def mais_proximo_no_circulo(p: Ponto, c: Circulo) -> Ponto:
    (cx, cy), r, a0, v = c
    ang = math.atan2(p[1] - cy, p[0] - cx)
    if _no_arco(ang, a0, v) and math.hypot(p[0] - cx, p[1] - cy) > EPS:
        return cx + r * math.cos(ang), cy + r * math.sin(ang)
    pontas = [(cx + r * math.cos(a0), cy + r * math.sin(a0)), (cx + r * math.cos(a0 + v), cy + r * math.sin(a0 + v))]
    return min(pontas, key=lambda q: math.dist(p, q))


def _intersecao_exata(c: Ponto, trechos: Sequence[tuple[Segmento, bool]], circulos: Sequence[Circulo]) -> Ponto:
    """O cruzamento `c`, achado nos trechos retos que desenham as curvas, levado à circunferência de verdade: num raio
    de 4 m a corda de 5° passa a 4 mm do arco. `trechos` são os dois segmentos e se cada um é de curva. Interseção de
    reta com circunferência e de duas circunferências (geometria analítica elementar); devolve a mais perto de `c`,
    ou `c` quando a curva não é circunferência (elipse) ou as duas só se tangenciam."""
    formas = []
    for (a, b), de_curva in trechos:
        circ = next((q for q in circulos if abs(math.dist(a, q[0]) - q[1]) <= 1e-7
                     and abs(math.dist(b, q[0]) - q[1]) <= 1e-7), None) if de_curva else None
        if de_curva and circ is None:
            return c
        formas.append(((a, b), circ))
    formas.sort(key=lambda f: f[1] is None)                 # a circunferência primeiro
    (corda, (o, r, _a0, _v)), (reta, outra) = formas
    if outra is None:
        (x0, y0), (x1, y1) = reta
    else:                                                   # duas circunferências: a reta é o eixo radical
        (ox, oy), r2 = outra[0], outra[1]
        dx, dy = ox - o[0], oy - o[1]
        d2 = dx * dx + dy * dy
        if d2 <= EPS:
            return c
        t = (d2 + r * r - r2 * r2) / (2 * d2)
        x0, y0 = o[0] + t * dx, o[1] + t * dy
        x1, y1 = x0 - dy, y0 + dx
    ux, uy = x1 - x0, y1 - y0
    n = math.hypot(ux, uy)
    if n <= EPS:
        return c
    ux, uy = ux / n, uy / n
    s = (o[0] - x0) * ux + (o[1] - y0) * uy                 # pé da perpendicular do centro à reta
    pe = (x0 + s * ux, y0 + s * uy)
    h2 = r * r - math.dist(o, pe) ** 2
    if h2 <= 0:
        return c
    h = math.sqrt(h2)
    exato = min(((pe[0] + k * h * ux, pe[1] + k * h * uy) for k in (1, -1)), key=lambda q: math.dist(q, c))
    return exato if math.dist(exato, c) <= math.dist(*corda) else c


def tangentes(base: Ponto, c: Circulo) -> list[Ponto]:
    """Pontos de tangência das retas por `base` à circunferência (base fora dela): o ângulo α = acos(r/d) a partir da
    direção centro→base (geometria elementar: o raio é perpendicular à tangente). Só os que estão no arco."""
    (cx, cy), r, a0, v = c
    d = math.hypot(base[0] - cx, base[1] - cy)
    if d <= r + 1e-12:
        return []
    beta = math.atan2(base[1] - cy, base[0] - cx)
    alfa = math.acos(r / d)
    return [(cx + r * math.cos(beta + s * alfa), cy + r * math.sin(beta + s * alfa)) for s in (1, -1)
            if _no_arco(beta + s * alfa, a0, v)]


def intersecao_das_retas(a, b, c, d) -> Ponto | None:
    """Cruzamento das retas por a–b e por c–d (prolongadas); paralelas → None."""
    a, b, c, d = _p(a), _p(b), _p(c), _p(d)
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    escala = math.hypot(*r) * math.hypot(*s)
    if escala <= EPS or abs(den) <= 1e-9 * escala:
        return None
    t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den
    return a[0] + t * r[0], a[1] + t * r[1]


def projecao_na_reta(p: Ponto, a: Ponto, b: Ponto) -> tuple[Ponto, float] | None:
    """Pé da perpendicular de p na reta a–b (prolongada) e o parâmetro t (0 em a, 1 em b)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n2 = dx * dx + dy * dy
    if n2 <= EPS:
        return None
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n2
    return (a[0] + t * dx, a[1] + t * dy), t


def adquirir(cursor, refs: Referencias, raio: float, adquiridas: Sequence[Segmento] = (),
             maximo: int = MAX_ADQUIRIDAS) -> tuple[Segmento, ...]:
    """J.19: as linhas que o cursor tocou por último (a aquisição do AutoCAD, que marca a linha ao passar por ela):
    servem à Extensão, ao Paralelo e à Interseção aparente. A tocada agora vai para o fim; as mais antigas saem."""
    cursor = _p(cursor)
    existentes = refs.conjunto_de_segmentos()
    adquiridas = [s for s in adquiridas if s in existentes]     # a linha apagada (ou do outro pavimento) sai
    tocadas = [(_p(a), _p(b)) for a, b in refs.segmentos_perto(cursor, raio)
               if _distancia_segmento(cursor, _p(a), _p(b)) <= raio]
    if not tocadas:
        return tuple(adquiridas)
    tocada = min(tocadas, key=lambda s: _distancia_segmento(cursor, *s))
    lista = [s for s in adquiridas if s != tocada] + [tocada]
    return tuple(lista[-maximo:])


def _p(a) -> Ponto:
    return float(a[0]), float(a[1])


def intersecao(a, b, c, d) -> Ponto | None:
    """Cruzamento dos segmentos a–b e c–d (pontas incluídas); paralelos ou sem cruzamento → None."""
    a, b, c, d = _p(a), _p(b), _p(c), _p(d)
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    escala = math.hypot(*r) * math.hypot(*s)
    if escala <= EPS or abs(den) <= 1e-9 * escala:
        return None
    q = (c[0] - a[0], c[1] - a[1])
    t = (q[0] * s[1] - q[1] * s[0]) / den
    u = (q[0] * r[1] - q[1] * r[0]) / den
    tol = 1e-9
    if -tol <= t <= 1 + tol and -tol <= u <= 1 + tol:
        return a[0] + t * r[0], a[1] + t * r[1]
    return None


def pe_perpendicular(p, a, b) -> Ponto | None:
    """Pé da perpendicular de p sobre o segmento a–b; None se cair fora do trecho."""
    p, a, b = _p(p), _p(a), _p(b)
    dx, dy = b[0] - a[0], b[1] - a[1]
    n2 = dx * dx + dy * dy
    if n2 <= EPS:
        return None
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n2
    if not -1e-9 <= t <= 1 + 1e-9:
        return None
    return a[0] + t * dx, a[1] + t * dy


def _distancia_segmento(p: Ponto, a: Ponto, b: Ponto) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    n2 = dx * dx + dy * dy
    t = 0.0 if n2 <= EPS else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def ortogonal(base, cursor, angulo: float = 0.0) -> Ponto:
    """Projeta o cursor na direção da cruz (ângulo do eixo x local) mais próxima da direção base→cursor."""
    base, cursor = _p(base), _p(cursor)
    u = (math.cos(angulo), math.sin(angulo))
    v = (-u[1], u[0])
    d = (cursor[0] - base[0], cursor[1] - base[1])
    cu, cv = d[0] * u[0] + d[1] * u[1], d[0] * v[0] + d[1] * v[1]
    if abs(cu) >= abs(cv):
        return base[0] + cu * u[0], base[1] + cu * u[1]
    return base[0] + cv * v[0], base[1] + cv * v[1]


def na_distancia(base, alvo, distancia: float) -> Ponto:
    """Ponto a `distancia` de base na direção base→alvo."""
    base, alvo = _p(base), _p(alvo)
    dx, dy = alvo[0] - base[0], alvo[1] - base[1]
    n = math.hypot(dx, dy)
    if n <= 1e-9:
        raise ValueError("sem direção: o cursor está no ponto base")
    return base[0] + dx / n * distancia, base[1] + dy / n * distancia


_NUM = r"[-+]?\d+(?:[.,]\d+)?"


def _num(texto: str) -> float:
    return float(texto.replace(",", "."))


def ler_entrada(texto: str):
    """Valor digitado na planta. Ponto e vírgula separa as coordenadas (a vírgula, então, é decimal); sem ponto e vírgula,
    uma vírgula só separa X,Y como nos CADs (D-451) e o decimal é o ponto.
    "3,5" → ("distancia", 3.5); "@dx;dy" → ("relativo", (dx, dy)); "x;y" → ("coordenada", (x, y)), relativa ao
    ponto de referência quando há um (J.15f, pedido de 11/11/2026 01h48, como no TQS); "#x;y" → ("absoluto", (x, y));
    "r<graus" → ("polar", (r, rad)). Texto que não se lê → None."""
    t = (texto or "").strip().replace(" ", "")
    # 22/11/2026 (Eng. Rodrigo, D-451): «X,Y» no estilo dos CADs; sem «;», uma vírgula só separa as coordenadas
    # (decimal com ponto: «200.5,100»). Com «;», a vírgula continua decimal («2,5;3»)
    if ";" not in t and t.count(",") == 1 and "<" not in t:
        t = t.replace(",", ";")
    if m := re.fullmatch(rf"({_NUM})", t):
        d = _num(m[1])
        return ("distancia", d) if d > 0 else None
    if m := re.fullmatch(rf"@({_NUM});({_NUM})", t):
        return "relativo", (_num(m[1]), _num(m[2]))
    if m := re.fullmatch(rf"#({_NUM});({_NUM})", t):
        return "absoluto", (_num(m[1]), _num(m[2]))
    if m := re.fullmatch(rf"({_NUM});({_NUM})", t):
        return "coordenada", (_num(m[1]), _num(m[2]))
    if m := re.fullmatch(rf"@?({_NUM})<({_NUM})", t):
        r = _num(m[1])
        return ("polar", (r, math.radians(_num(m[2])))) if r > 0 else None
    return None


def ponto_digitado(entrada, base, cursor) -> Ponto:
    """Ponto da entrada lida (`ler_entrada`). Distância usa a direção base→cursor; relativo e polar, a base;
    coordenada (x;y), a base quando há uma, senão a origem (J.15f)."""
    tipo, valor = entrada
    if tipo == "absoluto" or (tipo == "coordenada" and base is None):
        return _p(valor)
    if tipo == "coordenada":
        tipo = "relativo"
    if base is None:
        raise ValueError("falta o ponto base")
    base = _p(base)
    if tipo == "relativo":
        return base[0] + valor[0], base[1] + valor[1]
    if tipo == "polar":
        r, a = valor
        return base[0] + r * math.cos(a), base[1] + r * math.sin(a)
    if cursor is None:
        raise ValueError("falta a direção")
    return na_distancia(base, cursor, valor)


def _mais_proximo(cursor: Ponto, pontos: Iterable[Ponto], raio: float) -> Ponto | None:
    melhor, dmin = None, raio
    for q in pontos:
        d = math.hypot(q[0] - cursor[0], q[1] - cursor[1])
        if d <= dmin:
            melhor, dmin = q, d
    return melhor


def _candidatos_de_ponto(cursor: Ponto, refs: Referencias, raio: float, ativos: set[str],
                         adquiridas: Sequence[Segmento]) -> list[tuple[float, int, Snap]]:
    """(distância ao cursor, ordem, snap) de cada ponto notável a até `raio` do cursor."""
    saida: list[tuple[float, int, Snap]] = []
    ordem = {t: k for k, t in enumerate(SNAPS_DE_PONTO)}

    def juntar(tipo: str, pontos: Iterable[Ponto], gatilho=None) -> None:
        for q in pontos:
            d = math.hypot(q[0] - cursor[0], q[1] - cursor[1]) if gatilho is None else gatilho
            if d <= raio:
                saida.append((d, ordem[tipo], Snap(tipo, _p(q))))

    if "Extremidade" in ativos and refs.pontos:
        m = refs.matriz()
        d = np.hypot(m[:, 0] - cursor[0], m[:, 1] - cursor[1])
        k = int(np.argmin(d))
        if d[k] <= raio:
            saida.append((float(d[k]), ordem["Extremidade"], Snap("Extremidade", _p(m[k]))))
    if "Ponto médio" in ativos:
        juntar("Ponto médio", refs.medios_perto(cursor, raio))
    perto: list[Segmento] = []
    n_retos = 0
    if {"Interseção", "Interseção aparente"} & ativos:
        perto = [(_p(a), _p(b)) for a, b in refs.segmentos_perto(cursor, raio)
                 if _distancia_segmento(cursor, _p(a), _p(b)) <= raio]
        n_retos = len(perto)
        perto += [(_p(a), _p(b)) for a, b in refs.curvas_perto(cursor, raio)
                  if _distancia_segmento(cursor, _p(a), _p(b)) <= raio]

    def _mesma_curva(i: int, j: int) -> bool:
        # trechos vizinhos da mesma curva se tocam na ponta comum: isso não é interseção
        return i >= n_retos and j >= n_retos and bool({perto[i][0], perto[i][1]} & {perto[j][0], perto[j][1]})
    if "Interseção" in ativos and len(perto) > 1:
        # P.1e3 (16 mil traços): o cruzamento de i e j fica a pelo menos max(dist i, dist j) do cursor, e só o candidato
        # mais perto vale (`resolver`). Os segmentos vão do mais perto ao mais longe e param quando nenhum par pode
        # bater o melhor já achado; os cruzamentos que sobram voltam na ordem dos pares (i, j) do laço completo, para
        # o desempate entre distâncias iguais ser o mesmo de antes.
        dist = [_distancia_segmento(cursor, a, b) for a, b in perto]
        fila = sorted(range(len(perto)), key=dist.__getitem__)
        melhor = min((c[0] for c in saida), default=raio)
        achados = []
        for jp, j in enumerate(fila):
            if dist[j] > melhor + 1e-9:
                break
            for i in fila[:jp]:
                a, b = (i, j) if i < j else (j, i)
                if _mesma_curva(a, b) or (c := intersecao(*perto[a], *perto[b])) is None:
                    continue
                if b >= n_retos and refs.circulos:          # a < b: curva em algum dos dois
                    c = _intersecao_exata(c, ((perto[a], a >= n_retos), (perto[b], True)), refs.circulos)
                d = math.hypot(c[0] - cursor[0], c[1] - cursor[1])
                if d <= raio:
                    achados.append(((a, b), c))
                    melhor = min(melhor, d)
        juntar("Interseção", (c for _par, c in sorted(achados, key=lambda x: x[0])))
    if "Centro" in ativos:
        juntar("Centro", [c[0] for c in refs.circulos] + list(refs.centros))
    if "Quadrante" in ativos:
        juntar("Quadrante", [q for c in refs.circulos for q in quadrantes_do_circulo(c)] + list(refs.quadrantes))
    if "Nó" in ativos:
        juntar("Nó", refs.nos_perto(cursor, raio))
    if "Inserção" in ativos:
        juntar("Inserção", refs.insercoes)
    if "Centro geométrico" in ativos and (refs.poligonos or refs.desenhados):
        juntar("Centro geométrico", refs.centroides_perto(cursor, raio))
    if "Interseção aparente" in ativos:
        linhas = list(dict.fromkeys([*perto[:n_retos], *((_p(a), _p(b)) for a, b in adquiridas)]))
        juntar("Interseção aparente", (c for i in range(len(linhas)) for j in range(i + 1, len(linhas))
                                       if (c := intersecao_das_retas(*linhas[i], *linhas[j])) is not None
                                       and intersecao(*linhas[i], *linhas[j]) is None))
    return saida


def resolver(cursor, refs: Referencias, raio: float, base=None, ativos: Iterable[str] | None = None,
             angulo_orto: float = 0.0, adquiridas: Sequence[Segmento] = ()) -> Snap | None:
    """Snap do cursor (None = ponto livre). `ativos` = tipos ligados (todos, se None); `adquiridas` = linhas tocadas
    por último (`adquirir`), para Extensão, Paralelo e Interseção aparente."""
    cursor = _p(cursor)
    ativos = normalizar_ativos(ativos)
    candidatos = _candidatos_de_ponto(cursor, refs, raio, ativos, adquiridas)
    if candidatos:
        return min(candidatos, key=lambda c: (round(c[0], 12), c[1]))[2]
    perto: list[Segmento] = []
    if "Perpendicular" in ativos and base is not None:
        perto = [(_p(a), _p(b)) for a, b in refs.segmentos_perto(cursor, raio)
                 if _distancia_segmento(cursor, _p(a), _p(b)) <= raio]
    if base is not None and "Perpendicular" in ativos and perto:
        pes = (pe_perpendicular(base, a, b) for a, b in perto)
        q = _mais_proximo(cursor, (p for p in pes if p is not None), raio)
        if q is not None:
            return Snap("Perpendicular", q)
    if base is not None and "Tangente" in ativos and refs.circulos:
        q = _mais_proximo(cursor, (t for c in refs.circulos for t in tangentes(_p(base), c)), raio)
        if q is not None:
            return Snap("Tangente", q)
    if "Extensão" in ativos and adquiridas:
        # prolongamento da linha adquirida além das pontas: o pé do cursor na reta, fora do trecho
        alvos = []
        for a, b in adquiridas:
            pr = projecao_na_reta(cursor, _p(a), _p(b))
            if pr is not None and not -1e-9 <= pr[1] <= 1 + 1e-9:
                alvos.append(pr[0])
        q = _mais_proximo(cursor, alvos, raio)
        if q is not None:
            return Snap("Extensão", q)
    if base is not None and "Paralelo" in ativos and adquiridas:
        bx, by = _p(base)
        dx, dy = cursor[0] - bx, cursor[1] - by
        if math.hypot(dx, dy) > EPS:
            for a, b in reversed(tuple(adquiridas)):
                ux, uy = b[0] - a[0], b[1] - a[1]
                n = math.hypot(ux, uy)
                if n <= EPS:
                    continue
                ux, uy = ux / n, uy / n
                ao_longo = dx * ux + dy * uy
                angulo = math.atan2(abs(dx * uy - dy * ux), abs(ao_longo))
                if angulo <= TOLERANCIA_PARALELO:
                    return Snap("Paralelo", (bx + ao_longo * ux, by + ao_longo * uy))
    if "No eixo" in ativos and refs.eixos:
        if base is not None and "Ortogonal" in ativos:
            # com o Ortogonal ligado, o ponto no eixo é onde o raio ortogonal o cruza (a direção não entorta)
            o = ortogonal(base, cursor, angulo_orto)
            alvos = (_raio_no_segmento(_p(base), o, _p(a), _p(b)) for a, b in refs.eixos_perto(o, raio))
            q = _mais_proximo(o, (t for t in alvos if t is not None), raio)
        else:
            q = _mais_proximo(cursor, (projecao_no_segmento(cursor, _p(a), _p(b))
                                       for a, b in refs.eixos_perto(cursor, raio)), raio)
        if q is not None:
            return Snap("No eixo", q)
    if "Mais próximo" in ativos:
        alvos = [projecao_no_segmento(cursor, _p(a), _p(b))
                 for a, b in (*refs.segmentos_perto(cursor, raio), *refs.curvas_perto(cursor, raio))]
        alvos += [mais_proximo_no_circulo(cursor, c) for c in refs.circulos]
        q = _mais_proximo(cursor, alvos, raio)
        if q is not None:
            return Snap("Mais próximo", q)
    if SOBRE_A_LINHA in ativos and refs.segmentos:
        q = _mais_proximo(cursor, (projecao_no_segmento(cursor, _p(a), _p(b))
                                   for a, b in refs.segmentos_perto(cursor, raio)), raio)
        if q is not None:
            return Snap(SOBRE_A_LINHA, q)
    # sobre a curva ou o contorno desenhado (como o AutoCAD): o centro dela; só quando o Ortogonal não está guiando e
    # nenhum modo de reta achou alvo (a tangente e o ponto mais próximo ficam sobre a mesma curva)
    if not (base is not None and "Ortogonal" in ativos):
        sobre: list[tuple[float, Snap]] = []
        if "Centro" in ativos:
            sobre += [(g, Snap("Centro", _p(c[0]))) for c in refs.circulos
                      if (g := distancia_ao_circulo(cursor, c)) <= raio]
        if "Centro geométrico" in ativos:
            for anel, c in refs.desenhados_com_centroide():
                g = min(_distancia_segmento(cursor, anel[i], anel[(i + 1) % len(anel)]) for i in range(len(anel)))
                if g <= raio:
                    sobre.append((g, Snap("Centro geométrico", c)))
        if sobre:
            return min(sobre, key=lambda x: x[0])[1]
    if base is not None and "Ortogonal" in ativos:
        return Snap("Ortogonal", ortogonal(base, cursor, angulo_orto))
    return None


def _raio_no_segmento(base: Ponto, por: Ponto, a: Ponto, b: Ponto) -> Ponto | None:
    """Cruzamento da reta base→por com o segmento a–b (pontas incluídas); None se paralelos ou fora do trecho."""
    d = (por[0] - base[0], por[1] - base[1])
    e = (b[0] - a[0], b[1] - a[1])
    det = d[0] * e[1] - d[1] * e[0]
    if abs(det) < EPS:
        return None
    rx, ry = a[0] - base[0], a[1] - base[1]
    s = (rx * d[1] - ry * d[0]) / det
    if not -EPS <= s <= 1 + EPS:
        return None
    return (a[0] + s * e[0], a[1] + s * e[1])


def projecao_no_segmento(p: Ponto, a: Ponto, b: Ponto) -> Ponto:
    """Ponto do segmento a–b mais perto de p (projeção ortogonal limitada ao trecho)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    comp2 = dx * dx + dy * dy
    if comp2 <= EPS:
        return a
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / comp2))
    return (a[0] + t * dx, a[1] + t * dy)


def _sem_repetidos(pontos: Iterable[Ponto]) -> tuple[Ponto, ...]:
    vistos: dict[tuple[float, float], Ponto] = {}
    for p in pontos:
        vistos.setdefault((round(p[0], 9), round(p[1], 9)), _p(p))
    return tuple(vistos.values())


def referencias(pontos: Sequence[Ponto] = (), segmentos: Sequence[Segmento] = (),
                eixos: Sequence[Segmento] = (), *, circulos: Sequence[Circulo] = (), curvas: Sequence[Segmento] = (),
                poligonos: Sequence[Sequence[Ponto]] = (), insercoes: Sequence[Ponto] = (),
                nos: Sequence[Ponto] = (), centros: Sequence[Ponto] = (),
                quadrantes: Sequence[Ponto] = (), desenhados: Sequence[Sequence[Ponto]] = (),
                medios_extra: Sequence[Ponto] = ()) -> Referencias:
    """Referências sem pontos repetidos (vértices comuns a dois elementos)."""
    return Referencias(_sem_repetidos(pontos), tuple((_p(a), _p(b)) for a, b in segmentos),
                       tuple((_p(a), _p(b)) for a, b in eixos),
                       tuple((_p(c), float(r), float(a0), float(v)) for c, r, a0, v in circulos),
                       tuple((_p(a), _p(b)) for a, b in curvas),
                       tuple(tuple(_p(q) for q in anel) for anel in poligonos if len(anel) >= 3),
                       _sem_repetidos(insercoes), _sem_repetidos(nos), _sem_repetidos(centros),
                       _sem_repetidos(quadrantes),
                       tuple(tuple(_p(q) for q in anel) for anel in desenhados if len(anel) >= 3),
                       _sem_repetidos(medios_extra))


def somar(a: Referencias, b: Referencias) -> Referencias:
    """As duas referências juntas (J.19: as da planta e as das linhas de construção, das anotações...).

    IU.F102 (15/12/2026): as duas já saíram de `referencias` (pontos sem repetidos, coordenadas em float, polígonos com
    3 ou mais vértices): só junta, sem refazer a conta das duas (o cursor somava as ~4 mil referências da planta
    duas vezes no primeiro movimento depois de cada comando). Mesmo resultado de `referencias` com as listas somadas."""
    novos: list | None = None
    if b.pontos:
        chaves = dict(a._chaves) if a._chaves is not None else _chaves_dos_pontos(a.pontos)
        novos = []
        for p in b.pontos:
            k = (round(p[0], 9), round(p[1], 9))
            if k not in chaves:
                chaves[k] = p
                novos.append(p)
        pontos = tuple(chaves.values())
    else:
        chaves, pontos = a._chaves, a.pontos
    saida = Referencias(pontos, a.segmentos + b.segmentos, a.eixos + b.eixos,
                        a.circulos + b.circulos, a.curvas + b.curvas, a.poligonos + b.poligonos,
                        _juntar_pontos(a.insercoes, b.insercoes), _juntar_pontos(a.nos, b.nos),
                        _juntar_pontos(a.centros, b.centros), _juntar_pontos(a.quadrantes, b.quadrantes),
                        a.desenhados + b.desenhados, _juntar_pontos(a.medios_extra, b.medios_extra))
    if chaves is not None:
        object.__setattr__(saida, "_chaves", chaves)
    _juntar_matrizes(saida, a, b, novos)
    return saida


def _chaves_dos_pontos(pontos) -> dict:
    chaves: dict = {}
    for p in pontos:
        chaves.setdefault((round(p[0], 9), round(p[1], 9)), p)
    return chaves


def _juntar_pontos(a: tuple[Ponto, ...], b: tuple[Ponto, ...]) -> tuple[Ponto, ...]:
    """`_sem_repetidos(a + b)` para `a` e `b` já sem repetidos (o primeiro de cada ponto fica, na ordem)."""
    if not b:
        return a
    if not a:
        return b
    vistos: dict = {}
    for p in a + b:
        vistos.setdefault((round(p[0], 9), round(p[1], 9)), p)
    return tuple(vistos.values())
