"""Geometria plana sobre coordenadas geográficas e contorno das UFs do Brasil (C.12.3a). Sem Qt.

Funções puras usadas pelo mapa de isopletas do editor de vento (C.12.3):

- Distância de um ponto a uma polilinha e interseção de raio com segmento, numa projeção
  equirretangular LOCAL centrada no ponto consultado: x = R·Δλ·cos φ0, y = R·Δφ (λ longitude,
  φ latitude, em rad; R = raio médio da Terra). Referência: J. P. Snyder, "Map Projections — A
  Working Manual", USGS Professional Paper 1395 (1987), cap. 12 (projeção equirretangular). O
  erro cresce com a distância ao ponto central (da ordem de 1 % a algumas centenas de km nas
  latitudes do Brasil); serve para escolher a isopleta mais próxima e para a interpolação
  opcional, não para geodésia.
- Ponto em polígono pela regra par-ímpar (cruzamento de raio horizontal), com anéis internos
  (buracos). Referência: J. O'Rourke, "Computational Geometry in C", 2.ª ed. (1998), seção 7.4.
  Ponto exatamente sobre a divisa de duas UFs: fica com a primeira UF (ordem alfabética da sigla)
  que o contém pela regra; a divisa digitalizada tem precisão de cerca de 11 m.

Contorno das UFs: `estructo/dados/brasil_ufs.geojson`, derivado do Natural Earth
(ne_50m_admin_1_states_provinces, domínio público), com a origem e a licença no próprio arquivo e
em docs/inventario/LICENCAS.md.

Unidades: ângulos de entrada em graus decimais WGS84 (longitude, latitude), como no GeoJSON;
distâncias de saída em km (unidade de mapa; não é grandeza estrutural do ADR-0001).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

__all__ = [
    "RAIO_TERRA_KM", "Ponto", "ProjecaoLocal", "distancia_ponto_segmento", "distancia_ponto_polilinha",
    "intersecao_raio_segmento", "ponto_em_anel", "ponto_em_poligono", "Uf", "ContornoUfs",
    "ContornoInvalido", "CAMINHO_CONTORNO_PADRAO", "carregar_contorno_ufs", "contorno_padrao",
    "uf_do_ponto",
]

RAIO_TERRA_KM = 6371.0088   # raio médio da Terra (IUGG), km
CAMINHO_CONTORNO_PADRAO = Path(__file__).resolve().parent / "dados" / "brasil_ufs.geojson"
TAMANHO_MAX_CONTORNO = 5 * 1024 * 1024   # bytes; o arquivo distribuído tem cerca de 115 kB

Ponto = tuple[float, float]   # (lon, lat) em graus, ou (x, y) em km depois de projetado


@dataclass(frozen=True)
class ProjecaoLocal:
    """Projeção equirretangular local centrada em (lon0, lat0) (Snyder 1987, cap. 12). km."""
    lon0: float
    lat0: float

    def __call__(self, lon: float, lat: float) -> Ponto:
        k = math.radians(1.0) * RAIO_TERRA_KM
        # Diferença de longitude reduzida a [-180, 180) para não cruzar a antimeridiana.
        dlon = (lon - self.lon0 + 180.0) % 360.0 - 180.0
        return (dlon * k * math.cos(math.radians(self.lat0)), (lat - self.lat0) * k)


def distancia_ponto_segmento(p: Ponto, a: Ponto, b: Ponto) -> tuple[float, Ponto, float]:
    """Distância euclidiana de p ao segmento ab, o ponto mais próximo e o parâmetro t ∈ [0, 1]."""
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0.0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / l2))
    q = (ax + t * dx, ay + t * dy)
    return math.hypot(p[0] - q[0], p[1] - q[1]), q, t


def distancia_ponto_polilinha(p: Ponto, pontos: tuple[Ponto, ...] | list[Ponto]) -> tuple[float, Ponto, bool]:
    """Menor distância de p à polilinha, o ponto mais próximo e se ele é uma das extremidades.

    Polilinha com um só ponto: distância ao ponto (é extremidade)."""
    if len(pontos) == 1:
        q = pontos[0]
        return math.hypot(p[0] - q[0], p[1] - q[1]), q, True
    melhor = (math.inf, pontos[0], True)
    ultimo = len(pontos) - 2
    for i in range(len(pontos) - 1):
        d, q, t = distancia_ponto_segmento(p, pontos[i], pontos[i + 1])
        if d < melhor[0]:
            extremo = (i == 0 and t == 0.0) or (i == ultimo and t == 1.0)
            melhor = (d, q, extremo)
    return melhor


def intersecao_raio_segmento(origem: Ponto, direcao: Ponto, a: Ponto, b: Ponto) -> float | None:
    """Parâmetro s ≥ 0 do raio origem + s·direção onde ele cruza o segmento ab, ou None.

    Regra de Cramer no sistema origem + s·d = a + u·(b − a), u ∈ [0, 1]. Segmento paralelo ao
    raio: None (o raio que corre sobre a linha não a cruza)."""
    ex, ey = b[0] - a[0], b[1] - a[1]
    dx, dy = direcao
    det = ex * dy - ey * dx
    if det == 0.0:
        return None
    wx, wy = a[0] - origem[0], a[1] - origem[1]
    s = (ex * wy - ey * wx) / det
    u = (dx * wy - dy * wx) / det
    if s < 0.0 or u < 0.0 or u > 1.0:
        return None
    return s


def ponto_em_anel(lon: float, lat: float, anel) -> bool:
    """Regra par-ímpar (O'Rourke 1998, 7.4) para um anel fechado de (lon, lat)."""
    dentro = False
    n = len(anel)
    j = n - 1
    for i in range(n):
        xi, yi = anel[i][0], anel[i][1]
        xj, yj = anel[j][0], anel[j][1]
        if (yi > lat) != (yj > lat):
            x = xi + (lat - yi) * (xj - xi) / (yj - yi)
            if lon < x:
                dentro = not dentro
        j = i
    return dentro


def ponto_em_poligono(lon: float, lat: float, aneis) -> bool:
    """Polígono GeoJSON: o primeiro anel é o externo, os demais são buracos."""
    if not aneis or not ponto_em_anel(lon, lat, aneis[0]):
        return False
    return not any(ponto_em_anel(lon, lat, buraco) for buraco in aneis[1:])


@dataclass(frozen=True)
class Uf:
    """Unidade da Federação: sigla, nome e polígonos (cada um: tupla de anéis de (lon, lat))."""
    sigla: str
    nome: str
    poligonos: tuple
    limites: tuple[float, float, float, float]   # lon_min, lat_min, lon_max, lat_max

    def contem(self, lon: float, lat: float) -> bool:
        x0, y0, x1, y1 = self.limites
        if not (x0 <= lon <= x1 and y0 <= lat <= y1):
            return False
        return any(ponto_em_poligono(lon, lat, pol) for pol in self.poligonos)


class ContornoInvalido(ValueError):
    """Arquivo de contorno ilegível ou fora do formato esperado (mensagem com o caminho do campo)."""


@dataclass(frozen=True)
class ContornoUfs:
    """Contorno das UFs carregado de um GeoJSON (para desenhar o mapa e localizar pontos)."""
    ufs: tuple[Uf, ...]
    origem: str
    licenca: str
    limites: tuple[float, float, float, float]

    def uf_em(self, lon: float, lat: float) -> Uf | None:
        """UF que contém o ponto, ou None (fora do contorno: mar, outro país)."""
        if not (math.isfinite(lon) and math.isfinite(lat)):
            return None
        for uf in self.ufs:
            if uf.contem(lon, lat):
                return uf
        return None

    def por_sigla(self, sigla: str) -> Uf | None:
        return next((u for u in self.ufs if u.sigla == sigla), None)


def _coord(c, caminho: str) -> tuple[float, float]:
    if (not isinstance(c, list) or len(c) < 2
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in c[:2])):
        raise ContornoInvalido(f"{caminho}: coordenada deve ser [lon, lat] numérica.")
    try:
        lon, lat = float(c[0]), float(c[1])
    except OverflowError:   # inteiro JSON gigante (ex.: 10**400) não cabe em float
        raise ContornoInvalido(f"{caminho}: coordenada numérica fora do alcance.") from None
    if not (math.isfinite(lon) and math.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90):
        raise ContornoInvalido(f"{caminho}: coordenada fora de lon [-180, 180] e lat [-90, 90].")
    return lon, lat


def carregar_contorno_ufs(caminho=None) -> ContornoUfs:
    """Lê um GeoJSON de UFs (Polygon/MultiPolygon, propriedades `uf` e `nome`).

    Sem `caminho`: o contorno distribuído (Natural Earth). Erros de leitura ou de conteúdo viram
    `ContornoInvalido` com o caminho do campo; nunca exceção crua."""
    p = Path(caminho) if caminho is not None else CAMINHO_CONTORNO_PADRAO
    try:
        if p.stat().st_size > TAMANHO_MAX_CONTORNO:
            raise ContornoInvalido(f"{p.name}: arquivo maior que {TAMANHO_MAX_CONTORNO // 1024 // 1024} MB.")
        dados = json.loads(p.read_bytes().decode("utf-8-sig"))
    except ContornoInvalido:
        raise
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as e:
        raise ContornoInvalido(f"{p.name}: não foi possível ler o contorno ({type(e).__name__}).") from None
    if not isinstance(dados, dict) or dados.get("type") != "FeatureCollection":
        raise ContornoInvalido("type: esperado FeatureCollection.")
    feats = dados.get("features")
    if not isinstance(feats, list) or not feats:
        raise ContornoInvalido("features: lista vazia ou ausente.")
    ufs = []
    for i, f in enumerate(feats):
        base = f"features[{i}]"
        if not isinstance(f, dict):
            raise ContornoInvalido(f"{base}: esperado objeto Feature.")
        props = f.get("properties") if isinstance(f.get("properties"), dict) else {}
        sigla, nome = props.get("uf"), props.get("nome")
        if not isinstance(sigla, str) or not sigla.strip():
            raise ContornoInvalido(f"{base}.properties.uf: sigla ausente.")
        geom = f.get("geometry")
        if not isinstance(geom, dict) or geom.get("type") not in ("Polygon", "MultiPolygon"):
            raise ContornoInvalido(f"{base}.geometry.type: esperado Polygon ou MultiPolygon.")
        coords = geom.get("coordinates")
        if not isinstance(coords, list):
            raise ContornoInvalido(f"{base}.geometry.coordinates: ausente.")
        brutos = coords if geom["type"] == "MultiPolygon" else [coords]
        poligonos = []
        for j, pol in enumerate(brutos):
            if not isinstance(pol, list) or not pol:
                raise ContornoInvalido(f"{base}.geometry.coordinates[{j}]: polígono vazio.")
            aneis = []
            for k, anel in enumerate(pol):
                cam = f"{base}.geometry.coordinates[{j}][{k}]"
                if not isinstance(anel, list) or len(anel) < 4:
                    raise ContornoInvalido(f"{cam}: anel com menos de 4 pontos.")
                aneis.append(tuple(_coord(c, f"{cam}[{m}]") for m, c in enumerate(anel)))
            poligonos.append(tuple(aneis))
        xs = [c[0] for pol in poligonos for c in pol[0]]
        ys = [c[1] for pol in poligonos for c in pol[0]]
        ufs.append(Uf(sigla.strip(), str(nome or sigla).strip(), tuple(poligonos),
                      (min(xs), min(ys), max(xs), max(ys))))
    ufs.sort(key=lambda u: u.sigla)
    limites = (min(u.limites[0] for u in ufs), min(u.limites[1] for u in ufs),
               max(u.limites[2] for u in ufs), max(u.limites[3] for u in ufs))
    return ContornoUfs(tuple(ufs), str(dados.get("origem", "")), str(dados.get("licenca", "")), limites)


@lru_cache(maxsize=1)
def contorno_padrao() -> ContornoUfs:
    """Contorno distribuído (Natural Earth, domínio público), lido uma vez."""
    return carregar_contorno_ufs()


def uf_do_ponto(lon: float, lat: float, contorno: ContornoUfs | None = None) -> str | None:
    """Sigla da UF que contém (lon, lat), ou None fora do Brasil."""
    uf = (contorno or contorno_padrao()).uf_em(lon, lat)
    return uf.sigla if uf else None
