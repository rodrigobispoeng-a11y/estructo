"""Mapa de isopletas da velocidade básica do vento V0 (NBR 6123, figura das isopletas). Sem Qt.

O mapa vem de `dados/isopletas-nbr6123.dxf`, digitalizado pelo escritório do Eng. Rodrigo (DUVIDAS D-13).
O DXF é R12 em texto, só com LINE e TEXT, nas camadas:
- 55: contorno do Brasil (laços fechados);
- 54: divisas dos estados (trechos abertos);
- 56: isopletas (trechos abertos), cada uma rotulada por TEXT na camada 0 com a velocidade em m/s.
As coordenadas são as do desenho (sem georreferência): servem para localizar o clique, não para medir.

Clique no mapa: as vizinhas são as duas isopletas que cercam o ponto (a mais próxima e a mais próxima do lado
oposto, por raios em volta do ponto; correção de 09/11/2026); a sugestão é a **maior** das duas (hipótese
conservadora, DUVIDAS D-13). Além da isopleta extrema, vale a mais próxima e a velocidade seguinte. O V0 só vai para o edifício quando o
usuário confirma. Fora do contorno, não há sugestão.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

ARQUIVO_PADRAO = Path(__file__).with_name("dados") / "isopletas-nbr6123.dxf"
CAMADA_CONTORNO, CAMADA_DIVISAS, CAMADA_ISOPLETAS = "55", "54", "56"
RAIOS = 72  # direções de busca das isopletas que cercam o ponto (a cada 5°)
CASAS = 3   # pontos com a mesma coordenada até 0,001 unidade do desenho são o mesmo nó

Ponto = tuple[float, float]


class MapaInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Isopleta:
    velocidade: float          # m/s
    pontos: tuple[Ponto, ...]  # polilinha aberta


@dataclass(frozen=True)
class Sugestao:
    menor: float
    maior: float
    distancia_menor: float
    distancia_maior: float

    @property
    def v0(self) -> float:
        return self.maior


@dataclass(frozen=True)
class MapaIsopletas:
    contornos: tuple[tuple[Ponto, ...], ...]
    divisas: tuple[tuple[Ponto, ...], ...]
    isopletas: tuple[Isopleta, ...]

    @property
    def limites(self) -> tuple[float, float, float, float]:
        xs = [x for c in self.contornos for x, _ in c]
        ys = [y for c in self.contornos for _, y in c]
        return min(xs), min(ys), max(xs), max(ys)

    @cached_property
    def envoltoria(self) -> tuple[Ponto, ...]:
        """Envoltória convexa do contorno e das divisas, fechada."""
        return _envoltoria([q for c in self.contornos + self.divisas for q in c])

    def dentro(self, p: Ponto) -> bool:
        """Ponto dentro do mapa. O contorno fechado do arquivo não cobre o Sul (SC e RS só estão nas divisas,
        camada 54), por isso vale a envoltória convexa do contorno e das divisas (DUVIDAS D-13): perto da costa
        o clique no mar ainda recebe sugestão, que o usuário só confirma se quiser."""
        return _dentro_poligono(p, self.envoltoria)

    def velocidades(self) -> list[float]:
        return sorted({i.velocidade for i in self.isopletas})

    def sugerir(self, p: Ponto) -> Sugestao | None:
        if not self.dentro(p):
            return None
        if len(self.velocidades()) < 2:
            return None
        # vizinhas = as isopletas que cercam o ponto (correção de 09/11/2026, pedido do Eng. Rodrigo):
        # raios em volta do ponto; a primeira isopleta cruzada por cada raio. Vizinha 1: a mais próxima;
        # vizinha 2: a mais próxima do lado oposto (raios a 90° ou mais). Entre duas isopletas de 30 m/s, as
        # duas vizinhas são 30. Sem isopleta do lado oposto (além da isopleta extrema), vale a regra antiga.
        cruzamentos = self._primeiros_cruzamentos(p)
        if cruzamentos:
            ang1, iso1 = min(cruzamentos, key=lambda c: c[2])[:2]
            # só a mesma velocidade ou a vizinha na escala do mapa (30, 35...): um raio que atravessa regiões
            # (litoral, por exemplo) e acha uma isopleta distante não é vizinha
            vs = self.velocidades()
            passo = min(b - a for a, b in zip(vs, vs[1:])) + 1e-9
            # do lado oposto e outra isopleta: uma curva voltada para o ponto é cruzada de novo pelos raios
            # laterais (revisão D.2S). Primeiro o cone de ±45° em volta da direção contrária; depois até 90°.
            opostos = []
            for limite in (3 * math.pi / 4, math.pi / 2):
                opostos = [c for c in cruzamentos if c[1] is not iso1 and abs(c[1].velocidade - iso1.velocidade) <= passo
                           and _diferenca_angular(c[0], ang1) >= limite - 1e-9]
                if opostos:
                    break
            if opostos:
                iso2 = min(opostos, key=lambda c: c[2])[1]
                (vmen, dmen), (vmai, dmai) = sorted(
                    ((i.velocidade, _distancia_polilinha(p, i.pontos)) for i in (iso1, iso2)))
                return Sugestao(vmen, vmai, dmen, dmai)
        mais_perto: dict[float, float] = {}
        for iso in self.isopletas:
            d = _distancia_polilinha(p, iso.pontos)
            if d < mais_perto.get(iso.velocidade, math.inf):
                mais_perto[iso.velocidade] = d
        # além da isopleta extrema: a mais próxima e, das velocidades logo acima e logo abaixo dela, a mais próxima
        ordem = sorted(mais_perto)
        v1 = min(mais_perto, key=mais_perto.get)
        k = ordem.index(v1)
        v2 = min((ordem[j] for j in (k - 1, k + 1) if 0 <= j < len(ordem)), key=mais_perto.get)
        (vmen, dmen), (vmai, dmai) = sorted(((v1, mais_perto[v1]), (v2, mais_perto[v2])))
        return Sugestao(vmen, vmai, dmen, dmai)

    def _primeiros_cruzamentos(self, p: Ponto, raios: int = RAIOS) -> list[tuple[float, Isopleta, float]]:
        """Para cada raio (ângulo), a primeira isopleta cruzada e a distância ao longo do raio."""
        saida = []
        for k in range(raios):
            ang = 2 * math.pi * k / raios
            d = (math.cos(ang), math.sin(ang))
            melhor = None
            for iso in self.isopletas:
                for a, b in zip(iso.pontos, iso.pontos[1:]):
                    t = _raio_segmento(p, d, a, b)
                    if t is not None and (melhor is None or t < melhor[1]):
                        melhor = (iso, t)
            if melhor is not None:
                saida.append((ang, melhor[0], melhor[1]))
        return saida


# --- leitura do DXF --------------------------------------------------------------------------
def _entidades(texto: str) -> list[dict[str, str]]:
    linhas = [l.strip() for l in texto.splitlines()]
    try:
        inicio = linhas.index("ENTITIES")
    except ValueError:
        raise MapaInvalido("DXF sem seção ENTITIES") from None
    entidades, atual = [], None
    for codigo, valor in zip(linhas[inicio + 1::2], linhas[inicio + 2::2]):
        if codigo == "0":
            if valor == "ENDSEC":
                break
            atual = {"tipo": valor}
            entidades.append(atual)
        elif atual is not None:
            atual.setdefault(codigo, valor)
    return entidades


def _no(x: str, y: str) -> Ponto:
    return (round(float(x), CASAS), round(float(y), CASAS))


def _cadeias(segmentos: list[tuple[Ponto, Ponto]]) -> list[tuple[Ponto, ...]]:
    """Junta segmentos que se tocam em polilinhas (abertas: de ponta a ponta; fechadas: o laço)."""
    vizinhos: dict[Ponto, list[Ponto]] = defaultdict(list)
    for a, b in segmentos:
        if a != b:
            vizinhos[a].append(b)
            vizinhos[b].append(a)
    usados: set[frozenset] = set()
    cadeias = []
    inicios = [n for n, v in vizinhos.items() if len(v) == 1] + list(vizinhos)
    for inicio in inicios:
        livres = [m for m in vizinhos[inicio] if frozenset((inicio, m)) not in usados]
        if not livres:
            continue
        cadeia, atual = [inicio], inicio
        while True:
            proximo = next((m for m in vizinhos[atual] if frozenset((atual, m)) not in usados), None)
            if proximo is None:
                break
            usados.add(frozenset((atual, proximo)))
            cadeia.append(proximo)
            atual = proximo
        cadeias.append(tuple(cadeia))
    return cadeias


def ler_mapa(caminho: str | Path = ARQUIVO_PADRAO) -> MapaIsopletas:
    texto = Path(caminho).read_text(encoding="latin-1")
    entidades = _entidades(texto)
    segmentos: dict[str, list[tuple[Ponto, Ponto]]] = defaultdict(list)
    rotulos: list[tuple[Ponto, float]] = []
    for e in entidades:
        try:
            if e["tipo"] == "LINE":
                segmentos[e.get("8", "")].append((_no(e["10"], e["20"]), _no(e["11"], e["21"])))
            elif e["tipo"] == "TEXT":
                rotulos.append(((float(e["10"]), float(e["20"])), float(e["1"].replace(",", "."))))
        except (KeyError, ValueError):
            continue    # entidade sem coordenada ou texto que não é número: não é do mapa
    contornos = tuple(c for c in _cadeias(segmentos[CAMADA_CONTORNO]) if len(c) > 3 and c[0] == c[-1])
    if not contornos:
        raise MapaInvalido(f"camada {CAMADA_CONTORNO}: contorno fechado não encontrado")
    cadeias = _cadeias(segmentos[CAMADA_ISOPLETAS])
    if not cadeias:
        raise MapaInvalido(f"camada {CAMADA_ISOPLETAS}: nenhuma isopleta")
    # Rótulos ficam logo além das pontas, e pontas vizinhas disputam o mesmo texto: o mais perto de cada ponta
    # erra. Cada texto rotula uma só ponta, pela atribuição de menor soma de distâncias; as duas pontas de uma
    # isopleta têm de concordar, senão o arquivo é recusado.
    pontas = [c[k] for c in cadeias for k in (0, -1)]
    escolha = _atribuicao([[math.dist(p, r) for r, _ in rotulos] for p in pontas])
    isopletas = []
    for k, cadeia in enumerate(cadeias):
        valores = {rotulos[j][1] for j in (escolha[2 * k], escolha[2 * k + 1]) if j is not None}
        if len(valores) != 1:
            raise MapaInvalido(f"isopleta com rótulos {sorted(valores) or 'ausentes'} nas pontas {cadeia[0]} e {cadeia[-1]}")
        isopletas.append(Isopleta(valores.pop(), cadeia))
    return MapaIsopletas(contornos, tuple(_cadeias(segmentos[CAMADA_DIVISAS])), tuple(isopletas))


def _atribuicao(custo: list[list[float]]) -> list[int | None]:
    """Atribuição de menor custo total (método húngaro, O(n³)): linha i → coluna escolhida, ou None quando
    há mais linhas que colunas. Matriz completada com custo alto para ficar quadrada."""
    linhas, colunas = len(custo), (len(custo[0]) if custo else 0)
    n = max(linhas, colunas)
    alto = 1e9
    a = [[(custo[i][j] if i < linhas and j < colunas else alto) for j in range(n)] for i in range(n)]
    u, v, par, caminho = [0.0] * (n + 1), [0.0] * (n + 1), [0] * (n + 1), [0] * (n + 1)
    for i in range(1, n + 1):
        par[0], j0 = i, 0
        minv, usado = [math.inf] * (n + 1), [False] * (n + 1)
        while True:
            usado[j0] = True
            i0, delta, j1 = par[j0], math.inf, 0
            for j in range(1, n + 1):
                if not usado[j]:
                    atual = a[i0 - 1][j - 1] - u[i0] - v[j]
                    if atual < minv[j]:
                        minv[j], caminho[j] = atual, j0
                    if minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(n + 1):
                if usado[j]:
                    u[par[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if par[j0] == 0:
                break
        while j0:
            j1 = caminho[j0]
            par[j0] = par[j1]
            j0 = j1
    resultado: list[int | None] = [None] * linhas
    for j in range(1, n + 1):
        i = par[j] - 1
        if i < linhas and j - 1 < colunas:
            resultado[i] = j - 1
    return resultado


# --- geometria -------------------------------------------------------------------------------
def _distancia_segmento(p: Ponto, a: Ponto, b: Ponto) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    comp2 = dx * dx + dy * dy
    t = 0.0 if comp2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / comp2))
    return math.dist(p, (ax + t * dx, ay + t * dy))


def _distancia_polilinha(p: Ponto, pontos: tuple[Ponto, ...]) -> float:
    return min(_distancia_segmento(p, a, b) for a, b in zip(pontos, pontos[1:]))


def _raio_segmento(p: Ponto, d: Ponto, a: Ponto, b: Ponto) -> float | None:
    """Distância t ≥ 0 ao longo do raio p + t·d (d unitário) até o segmento ab, ou None."""
    ex, ey = b[0] - a[0], b[1] - a[1]
    den = d[0] * ey - d[1] * ex
    if abs(den) < 1e-12:
        return None
    wx, wy = a[0] - p[0], a[1] - p[1]
    t = (wx * ey - wy * ex) / den
    u = (wx * d[1] - wy * d[0]) / den
    return t if t >= -1e-9 and -1e-9 <= u <= 1 + 1e-9 else None


def _diferenca_angular(a: float, b: float) -> float:
    d = abs(a - b) % (2 * math.pi)
    return min(d, 2 * math.pi - d)


def _envoltoria(pontos: list[Ponto]) -> tuple[Ponto, ...]:
    """Envoltória convexa (cadeia monótona de Andrew), fechada (último ponto = primeiro)."""
    pts = sorted(set(pontos))
    if len(pts) < 3:
        return tuple(pts)

    def giro(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    baixo, cima = [], []
    for q in pts:
        while len(baixo) >= 2 and giro(baixo[-2], baixo[-1], q) <= 0:
            baixo.pop()
        baixo.append(q)
    for q in reversed(pts):
        while len(cima) >= 2 and giro(cima[-2], cima[-1], q) <= 0:
            cima.pop()
        cima.append(q)
    casca = baixo[:-1] + cima[:-1]
    return tuple(casca + casca[:1])


def _dentro_poligono(p: Ponto, poligono: tuple[Ponto, ...]) -> bool:
    x, y = p
    dentro = False
    for (x1, y1), (x2, y2) in zip(poligono, poligono[1:]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            dentro = not dentro
    return dentro
