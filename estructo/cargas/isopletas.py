"""Arquivo de isopletas da velocidade básica V0 e consulta ponto → V0 (C.12.3a). Sem Qt.

Direito autoral: a figura das isopletas da NBR 6123 é protegida e NÃO entra neste repositório,
nem digitalizada. O escritório digitaliza as isopletas do seu exemplar licenciado num arquivo
próprio, guardado fora do repositório (como o LAYERST.DAT), e o Estructo só lê esse arquivo. Os
testes usam isopletas SINTÉTICAS (linhas e valores inventados).

Formato (documentado em docs/formatos/isopletas.md): GeoJSON (RFC 7946) FeatureCollection, em
UTF-8, coordenadas [longitude, latitude] em graus WGS84. Membros obrigatórios no topo:
`norma` ("NBR 6123:1988" ou "NBR 6123:2023"), `fonte`, `digitalizado_por` e `data` (AAAA-MM-DD).
Cada Feature é uma isopleta: geometria LineString ou MultiLineString e propriedade `v0` em m/s
(número > 0). Leitura estrita: todo problema vira `ProblemaIsopletas` com o caminho do campo
(ex.: `features[3].properties.v0`) e a leitura termina em `IsopletasInvalidas`; nunca exceção
crua por conteúdo do arquivo.

Consulta (regra entre isopletas). O agente não sabe o que a NBR 6123 diz sobre a leitura de V0
entre duas isopletas; a regra adotada é uma HIPÓTESE CONSERVADORA registrada em docs/DUVIDAS.md
(`DUVIDA`, abaixo):

1. Distâncias medidas na projeção equirretangular local centrada no ponto (`estructo.geografia`).
2. Ponto a até `TOLERANCIA_SOBRE_LINHA_KM` (1 m) de uma isopleta: V0 = valor dessa isopleta (o
   maior, se houver mais de uma nessa distância).
3. Senão, a isopleta mais próxima (A) e a primeira isopleta (B) cruzada pelo raio que sai do
   ponto no sentido oposto a A (perpendicular a A quando o ponto mais próximo é interno a um
   segmento) são as duas que cercam o ponto. V0 = max(v_A, v_B) (padrão, `REGRA_MAIOR`).
   Alternativa disponível mas não padrão, NÃO conservadora: `REGRA_INTERPOLACAO`,
   V0 = v_A + (v_B − v_A) · d_A / (d_A + d_B), d = menor distância do ponto a cada linha.
4. Fora da cobertura das linhas, V0 = None com o motivo: (a) o ponto mais próximo de A é a
   extremidade de uma linha aberta (o ponto está além do fim das linhas); (b) o raio não cruza
   nenhuma isopleta (o ponto está além da isopleta extrema); (c) A e B têm o mesmo valor
   (interior de anel fechado ou faixa entre duas linhas distintas de mesmo valor): pode haver
   máximo local acima da linha, o valor interno é desconhecido (nas duas regras). A isopleta A vai nas candidatas
   para a tela mostrar, mas o valor não é adotado: fora da faixa das linhas a norma não foi
   conferida (DUVIDA).

Unidades: V0 em m/s (unidade da norma; ver `estructo.normas.vento_6123`), distâncias em km.
"""
from __future__ import annotations

import datetime as _dt
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from estructo.geografia import (
    ProjecaoLocal, distancia_ponto_polilinha, intersecao_raio_segmento,
)
from estructo.normas.vento_6123 import V0_MAXIMO_ISOPLETAS, V0_MINIMO_ISOPLETAS

__all__ = [
    "DUVIDA", "NORMAS_ACEITAS", "REGRA_MAIOR", "REGRA_INTERPOLACAO", "REGRAS",
    "TOLERANCIA_SOBRE_LINHA_KM", "TAMANHO_MAX_BYTES", "MAX_ISOPLETAS", "MAX_PONTOS",
    "ProblemaIsopletas", "IsopletasInvalidas", "Isopleta", "MapaIsopletas", "Candidata",
    "ConsultaV0", "ler_isopletas", "ler_isopletas_bytes",
]

DUVIDA = "D-16"   # docs/DUVIDAS.md: regra de leitura de V0 entre isopletas
NORMAS_ACEITAS = ("NBR 6123:1988", "NBR 6123:2023")
CAMPOS_OBRIGATORIOS = ("norma", "fonte", "digitalizado_por", "data")
REGRA_MAIOR = "maior"                 # padrão, conservadora
REGRA_INTERPOLACAO = "interpolacao"   # alternativa, não conservadora
REGRAS = (REGRA_MAIOR, REGRA_INTERPOLACAO)
TOLERANCIA_SOBRE_LINHA_KM = 0.001     # 1 m: um clique no mapa nunca cai aqui; só ponto exato
TAMANHO_MAX_BYTES = 20 * 1024 * 1024  # 20 MB: digitalização do mapa inteiro cabe com folga
MAX_ISOPLETAS = 10_000
MAX_PONTOS = 1_000_000
MAX_PROBLEMAS = 50                    # depois disso a leitura para de listar
_DATA = re.compile(r"\d{4}-\d{2}-\d{2}")
_CRS_ACEITOS = ("urn:ogc:def:crs:OGC:1.3:CRS84", "urn:ogc:def:crs:OGC::CRS84",
                "urn:ogc:def:crs:EPSG::4326", "EPSG:4326")


@dataclass(frozen=True)
class ProblemaIsopletas:
    caminho: str    # campo no arquivo, ex.: "features[2].geometry.coordinates[0][1]"; "" = arquivo
    mensagem: str

    def __str__(self) -> str:
        return f"{self.caminho}: {self.mensagem}" if self.caminho else self.mensagem


class IsopletasInvalidas(ValueError):
    """O arquivo não pôde ser lido ou não segue o formato. `problemas` lista todos os erros."""

    def __init__(self, arquivo: str, problemas):
        self.arquivo = arquivo
        self.problemas = tuple(problemas)
        lista = "; ".join(str(p) for p in self.problemas[:5])
        mais = f" (+{len(self.problemas) - 5})" if len(self.problemas) > 5 else ""
        super().__init__(f"Arquivo de isopletas {arquivo or '(sem nome)'} inválido: {lista}{mais}")


@dataclass(frozen=True)
class Isopleta:
    """Uma Feature do arquivo: valor V0 e partes (cada parte: tupla de (lon, lat))."""
    indice: int                  # posição em `features`
    v0: float                    # m/s
    partes: tuple[tuple[tuple[float, float], ...], ...]
    nome: str = ""               # propriedade opcional `nome`

    @property
    def rotulo(self) -> str:
        return self.nome or f"features[{self.indice}]"


@dataclass(frozen=True)
class Candidata:
    """Isopleta considerada na consulta."""
    v0: float                    # m/s
    distancia_km: float          # menor distância do ponto à linha
    indice: int                  # `Isopleta.indice`
    papel: str                   # "sobre a linha", "mais próxima", "do outro lado"


@dataclass(frozen=True)
class ConsultaV0:
    """Resultado da consulta. `v0` None = fora da cobertura (ver `motivo`)."""
    lon: float
    lat: float
    v0: float | None
    regra: str
    candidatas: tuple[Candidata, ...]
    distancias_por_valor: dict    # v0 (m/s) → menor distância (km) às isopletas desse valor
    origem: str                   # texto para `Vento.origens["v0"]`; "" sem valor
    motivo: str                   # explicação em palavras (com valor ou sem)
    hipotese: str = DUVIDA


@dataclass(frozen=True)
class MapaIsopletas:
    """Arquivo de isopletas lido e validado."""
    arquivo: str                 # nome do arquivo (sem pasta), para a origem
    norma: str
    fonte: str
    digitalizado_por: str
    data: str                    # AAAA-MM-DD
    isopletas: tuple[Isopleta, ...]
    avisos: tuple[ProblemaIsopletas, ...] = ()

    @property
    def valores(self) -> tuple[float, ...]:
        return tuple(sorted({i.v0 for i in self.isopletas}))

    @property
    def limites(self) -> tuple[float, float, float, float]:
        xs = [c[0] for i in self.isopletas for p in i.partes for c in p]
        ys = [c[1] for i in self.isopletas for p in i.partes for c in p]
        return (min(xs), min(ys), max(xs), max(ys))

    def consultar(self, lon: float, lat: float, regra: str = REGRA_MAIOR) -> ConsultaV0:
        """V0 no ponto (lon, lat), graus WGS84, pela regra do cabeçalho do módulo."""
        return _consultar(self, lon, lat, regra)


# --- leitura ---------------------------------------------------------------------------------

class _Duplicada(Exception):
    pass


def _sem_duplicadas(pares):
    d = {}
    for k, v in pares:
        if k in d:
            raise _Duplicada(k)
        d[k] = v
    return d


def _recusar_constante(nome):
    raise ValueError(f"constante {nome} não é JSON válido")


def _numero(v) -> bool:
    """Número JSON finito e representável em float. Inteiro gigante (ex.: 10**400) não cabe em
    float: `math.isfinite` lançaria OverflowError; aqui vira False (problema com o caminho)."""
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    try:
        return math.isfinite(float(v))
    except OverflowError:
        return False


def ler_isopletas(caminho) -> MapaIsopletas:
    """Lê o arquivo de isopletas. Erro de acesso ou de conteúdo: `IsopletasInvalidas`."""
    p = Path(caminho)
    try:
        tamanho = p.stat().st_size
        if tamanho > TAMANHO_MAX_BYTES:
            raise IsopletasInvalidas(p.name, [ProblemaIsopletas(
                "", f"arquivo com {tamanho / 1048576:.1f} MB; o limite é {TAMANHO_MAX_BYTES // 1048576} MB.")])
        dados = p.read_bytes()
    except OSError as e:
        raise IsopletasInvalidas(p.name, [ProblemaIsopletas(
            "", f"não foi possível abrir o arquivo ({e.strerror or type(e).__name__}).")]) from None
    return ler_isopletas_bytes(dados, p.name)


def ler_isopletas_bytes(dados: bytes, arquivo: str = "") -> MapaIsopletas:
    """Lê o conteúdo de um arquivo de isopletas (`arquivo` só para mensagens e origem)."""
    def falha(caminho: str, msg: str):
        raise IsopletasInvalidas(arquivo, [ProblemaIsopletas(caminho, msg)])

    if len(dados) > TAMANHO_MAX_BYTES:
        falha("", f"conteúdo maior que {TAMANHO_MAX_BYTES // 1048576} MB.")
    try:
        texto = dados.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        falha("", f"o arquivo não é UTF-8 (byte inválido na posição {e.start}).")
    try:
        raiz = json.loads(texto, object_pairs_hook=_sem_duplicadas, parse_constant=_recusar_constante)
    except _Duplicada as e:
        falha("", f"chave repetida num objeto JSON: {str(e.args[0])[:40]!r}.")
    except json.JSONDecodeError as e:
        falha("", f"JSON inválido na linha {e.lineno}, coluna {e.colno}: {e.msg}.")
    except (ValueError, RecursionError) as e:
        falha("", f"JSON inválido ({type(e).__name__}: {str(e)[:80]}).")

    erros: list[ProblemaIsopletas] = []
    avisos: list[ProblemaIsopletas] = []

    def erro(caminho, msg):
        if len(erros) < MAX_PROBLEMAS:
            erros.append(ProblemaIsopletas(caminho, msg))

    if not isinstance(raiz, dict):
        falha("", "o arquivo deve ser um objeto GeoJSON FeatureCollection.")
    if raiz.get("type") != "FeatureCollection":
        erro("type", "deve ser \"FeatureCollection\".")
    crs = raiz.get("crs")
    if crs is not None:
        nome_crs = crs.get("properties", {}).get("name") if isinstance(crs, dict) and isinstance(
            crs.get("properties"), dict) else None
        if nome_crs not in _CRS_ACEITOS:
            erro("crs", "só WGS84 em graus (CRS84 / EPSG:4326) é aceito; omita o membro crs ou "
                        "exporte em WGS84.")
    for campo in CAMPOS_OBRIGATORIOS:
        v = raiz.get(campo)
        if not isinstance(v, str) or not v.strip():
            erro(campo, "obrigatório (texto não vazio).")
    norma = raiz.get("norma")
    if isinstance(norma, str) and norma.strip() and norma.strip() not in NORMAS_ACEITAS:
        erro("norma", f"deve ser {' ou '.join(repr(n) for n in NORMAS_ACEITAS)}.")
    data = raiz.get("data")
    if isinstance(data, str) and data.strip():
        try:
            if not _DATA.fullmatch(data.strip()):
                raise ValueError
            _dt.date.fromisoformat(data.strip())
        except ValueError:
            erro("data", "use o formato AAAA-MM-DD com data existente.")

    feats = raiz.get("features")
    isopletas: list[Isopleta] = []
    total_pontos = 0
    if not isinstance(feats, list):
        erro("features", "deve ser uma lista de Features.")
        feats = []
    elif not feats:
        erro("features", "nenhuma isopleta no arquivo.")
    elif len(feats) > MAX_ISOPLETAS:
        erro("features", f"{len(feats)} isopletas; o limite é {MAX_ISOPLETAS}.")
        feats = []
    for i, f in enumerate(feats):
        if len(erros) >= MAX_PROBLEMAS:
            break
        base = f"features[{i}]"
        if not isinstance(f, dict):
            erro(base, "deve ser um objeto Feature.")
            continue
        if f.get("type") != "Feature":
            erro(f"{base}.type", "deve ser \"Feature\".")
        props = f.get("properties")
        v0 = None
        nome = ""
        if not isinstance(props, dict):
            erro(f"{base}.properties", "obrigatório, com a propriedade v0.")
        else:
            bruto = props.get("v0")
            if not _numero(bruto):
                erro(f"{base}.properties.v0", "obrigatório: número finito (m/s).")
            elif bruto <= 0:
                erro(f"{base}.properties.v0", "deve ser maior que zero (m/s).")
            else:
                v0 = float(bruto)
                if not V0_MINIMO_ISOPLETAS <= v0 <= V0_MAXIMO_ISOPLETAS:
                    avisos.append(ProblemaIsopletas(
                        f"{base}.properties.v0",
                        f"V0 = {v0:g} m/s fora da faixa {V0_MINIMO_ISOPLETAS:g} a {V0_MAXIMO_ISOPLETAS:g} m/s "
                        f"das isopletas da NBR 6123:1988; confira o valor digitalizado."))
            n = props.get("nome", "")
            nome = n.strip()[:80] if isinstance(n, str) else ""
        geom = f.get("geometry")
        partes_brutas = None
        if not isinstance(geom, dict):
            erro(f"{base}.geometry", "obrigatório: LineString ou MultiLineString.")
        elif geom.get("type") == "LineString":
            partes_brutas = [(f"{base}.geometry.coordinates", geom.get("coordinates"))]
        elif geom.get("type") == "MultiLineString":
            c = geom.get("coordinates")
            if not isinstance(c, list) or not c:
                erro(f"{base}.geometry.coordinates", "lista de linhas vazia ou ausente.")
            else:
                partes_brutas = [(f"{base}.geometry.coordinates[{j}]", p) for j, p in enumerate(c)]
        else:
            erro(f"{base}.geometry.type", "deve ser LineString ou MultiLineString.")
        partes = []
        for cam, linha in partes_brutas or []:
            if not isinstance(linha, list) or len(linha) < 2:
                erro(cam, "a linha precisa de pelo menos 2 pontos.")
                continue
            total_pontos += len(linha)
            if total_pontos > MAX_PONTOS:
                erro(cam, f"mais de {MAX_PONTOS} pontos no arquivo; simplifique a digitalização.")
                break
            pts = []
            for k, c in enumerate(linha):
                ck = f"{cam}[{k}]"
                if not isinstance(c, list) or len(c) not in (2, 3) or not all(_numero(v) for v in c):
                    erro(ck, "coordenada deve ser [longitude, latitude] numérica.")
                    break
                lon, lat = float(c[0]), float(c[1])
                if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
                    erro(ck, "fora de longitude [-180, 180] e latitude [-90, 90] (a ordem é [lon, lat]).")
                    break
                if not pts or pts[-1] != (lon, lat):   # pontos repetidos seguidos: um só
                    pts.append((lon, lat))
            else:
                if len(pts) < 2:
                    erro(cam, "a linha precisa de pelo menos 2 pontos distintos.")
                else:
                    partes.append(tuple(pts))
        if v0 is not None and partes and len(partes) == len(partes_brutas or []):
            isopletas.append(Isopleta(i, v0, tuple(partes), nome))

    if erros:
        raise IsopletasInvalidas(arquivo, erros)
    if len({i.v0 for i in isopletas}) < 2:
        avisos.append(ProblemaIsopletas(
            "features", "há só um valor de V0 no arquivo: a consulta só dá valor sobre as linhas."))
    return MapaIsopletas(arquivo, norma.strip(), raiz["fonte"].strip(), raiz["digitalizado_por"].strip(),
                         data.strip(), tuple(isopletas), tuple(avisos))


# --- consulta --------------------------------------------------------------------------------

def _fmt(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def _consultar(mapa: MapaIsopletas, lon: float, lat: float, regra: str) -> ConsultaV0:
    if regra not in REGRAS:
        raise ValueError(f"regra deve ser uma de {REGRAS}")
    try:
        lon, lat = float(lon), float(lat)
    except (OverflowError, TypeError, ValueError):
        return ConsultaV0(math.nan, math.nan, None, regra, (), {}, "", "coordenadas do ponto inválidas.")
    if not (math.isfinite(lon) and math.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90):
        return ConsultaV0(lon, lat, None, regra, (), {}, "", "coordenadas do ponto inválidas.")
    proj = ProjecaoLocal(lon, lat)
    p0 = (0.0, 0.0)
    # Partes projetadas, com a menor distância de cada uma ao ponto.
    projetadas = []   # (isopleta, pontos_xy, distancia, ponto_mais_proximo, extremo, fechada)
    for iso in mapa.isopletas:
        for parte in iso.partes:
            xy = tuple(proj(x, y) for x, y in parte)
            d, q, extremo = distancia_ponto_polilinha(p0, xy)
            projetadas.append((iso, xy, d, q, extremo, parte[0] == parte[-1] and len(parte) > 2))
    dist_valor: dict[float, float] = {}
    dist_iso: dict[int, float] = {}
    for iso, _, d, *_ in projetadas:
        dist_valor[iso.v0] = min(d, dist_valor.get(iso.v0, math.inf))
        dist_iso[iso.indice] = min(d, dist_iso.get(iso.indice, math.inf))
    ponto = f"lon {_fmt(round(lon, 4))}, lat {_fmt(round(lat, 4))}"
    sufixo = f"do arquivo {mapa.arquivo or '(sem nome)'} ({mapa.norma})"

    # 2. Sobre a linha.
    sobre = [t for t in projetadas if t[2] <= TOLERANCIA_SOBRE_LINHA_KM]
    if sobre:
        v0 = max(t[0].v0 for t in sobre)
        cands = tuple(sorted({(t[0].v0, t[0].indice): Candidata(t[0].v0, dist_iso[t[0].indice], t[0].indice,
                                                                  "sobre a linha") for t in sobre}.values(),
                             key=lambda c: (-c.v0, c.indice)))
        origem = (f"isopleta {_fmt(v0)} m/s {sufixo}, ponto sobre a linha ({ponto}) — regra entre "
                  f"isopletas: hipótese conservadora {DUVIDA}")
        return ConsultaV0(lon, lat, v0, regra, cands, dist_valor, origem,
                          f"ponto sobre a isopleta {_fmt(v0)} m/s.")

    iso_a, xy_a, d_a, q_a, extremo_a, fechada_a = min(projetadas, key=lambda t: t[2])
    cand_a = Candidata(iso_a.v0, d_a, iso_a.indice, "mais próxima")
    # 4a. Além da extremidade de uma linha aberta.
    if extremo_a and not fechada_a:
        return ConsultaV0(lon, lat, None, regra, (cand_a,), dist_valor, "",
                          f"fora da cobertura: o ponto está além da extremidade da isopleta "
                          f"{_fmt(iso_a.v0)} m/s mais próxima ({d_a:.1f} km); estenda as linhas no "
                          f"arquivo ou informe V0 manualmente ({DUVIDA}).")
    # 3. Raio no sentido oposto à isopleta mais próxima.
    direcao = (-q_a[0], -q_a[1])
    tol = max(1e-9, 1e-9 * d_a)
    melhor = None   # (s, entrada)
    for t in projetadas:
        xy = t[1]
        for k in range(len(xy) - 1):
            s = intersecao_raio_segmento(p0, direcao, xy[k], xy[k + 1])
            if s is not None and s * d_a > tol and (melhor is None or s < melhor[0]):
                melhor = (s, t)
    if melhor is None:
        return ConsultaV0(lon, lat, None, regra, (cand_a,), dist_valor, "",
                          f"fora da cobertura: o ponto está além da isopleta extrema {_fmt(iso_a.v0)} m/s "
                          f"({d_a:.1f} km), sem isopleta do outro lado; a regra fora da faixa das linhas "
                          f"não foi conferida na norma ({DUVIDA}); informe V0 manualmente.")
    iso_b = melhor[1][0]
    d_b = dist_iso[iso_b.indice]
    cand_b = Candidata(iso_b.v0, d_b, iso_b.indice, "do outro lado")
    va, vb = iso_a.v0, iso_b.v0
    baixo, alto = sorted((va, vb))
    if va == vb:
        # Mesmo valor dos dois lados (interior de anel fechado ou faixa entre duas linhas distintas
        # de mesmo valor): pode haver máximo local acima da linha; o valor interno é desconhecido.
        # HIPÓTESE CONSERVADORA (D-16, critério ainda não aprovado pelo Eng. Rodrigo): sem valor.
        return ConsultaV0(lon, lat, None, regra, (cand_a, cand_b), dist_valor, "",
                          f"região entre isopletas de mesmo valor {_fmt(va)} m/s: valor interno "
                          f"desconhecido — informe V0 manualmente ({DUVIDA}).")
    if regra == REGRA_MAIOR:
        v0 = alto
        origem = (f"isopletas {_fmt(baixo)} e {_fmt(alto)} m/s {sufixo} ({ponto}), maior valor "
                  f"adotado — hipótese conservadora {DUVIDA}")
        motivo = f"entre as isopletas {_fmt(baixo)} e {_fmt(alto)} m/s; adotado o maior valor."
    else:
        v0 = va + (vb - va) * d_a / (d_a + d_b)
        origem = (f"isopletas {_fmt(baixo)} e {_fmt(alto)} m/s {sufixo} ({ponto}), interpolação linear "
                  f"pela distância ({d_a:.1f} km e {d_b:.1f} km) = {_fmt(round(v0, 2))} m/s — "
                  f"alternativa NÃO conservadora, {DUVIDA}")
        motivo = (f"entre as isopletas {_fmt(baixo)} e {_fmt(alto)} m/s; interpolação linear pela "
                  f"distância (não conservadora).")
    return ConsultaV0(lon, lat, v0, regra, (cand_a, cand_b), dist_valor, origem, motivo)
