"""Mapa de isopletas da velocidade básica do vento V0 (NBR 6123, figura das isopletas). Sem Qt.

O mapa vem de `dados/isopletas-nbr6123.dxf`, digitalizado pelo escritório do Eng. Rodrigo (DUVIDAS D-13).
O DXF é R12 em texto, só com LINE e TEXT, nas camadas:
- 55: contorno do Brasil (laços fechados);
- 54: divisas dos estados (trechos abertos);
- 56: isopletas (trechos abertos), cada uma rotulada por TEXT na camada 0 com a velocidade em m/s.
As coordenadas são as do desenho (sem georreferência): servem para localizar o clique, não para medir.

Clique no mapa: as vizinhas são a isopleta mais próxima do ponto e, das velocidades logo acima e logo abaixo
dela, a mais próxima; a sugestão é a **maior** das duas (hipótese conservadora, DUVIDAS D-13). O V0 só vai para o edifício quando o
usuário confirma. Fora do contorno, não há sugestão.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ARQUIVO_PADRAO = Path(__file__).with_name("dados") / "isopletas-nbr6123.dxf"
CAMADA_CONTORNO, CAMADA_DIVISAS, CAMADA_ISOPLETAS = "55", "54", "56"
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

    @property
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
        mais_perto: dict[float, float] = {}
        for iso in self.isopletas:
            d = _distancia_polilinha(p, iso.pontos)
            if d < mais_perto.get(iso.velocidade, math.inf):
                mais_perto[iso.velocidade] = d
        if len(mais_perto) < 2:
            return None
        # vizinhas: a isopleta mais próxima e, das velocidades logo acima e logo abaixo dela, a mais próxima
        ordem = sorted(mais_perto)
        v1 = min(mais_perto, key=mais_perto.get)
        k = ordem.index(v1)
        v2 = min((ordem[j] for j in (k - 1, k + 1) if 0 <= j < len(ordem)), key=mais_perto.get)
        (vmen, dmen), (vmai, dmai) = sorted(((v1, mais_perto[v1]), (v2, mais_perto[v2])))
        return Sugestao(vmen, vmai, dmen, dmai)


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
