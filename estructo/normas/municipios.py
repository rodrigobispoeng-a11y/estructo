"""Municípios brasileiros no mapa de isopletas da NBR 6123 (VN.7, D-4013). Sem Qt.

`dados/municipios.csv`: nome, estado e coordenadas da sede (graus), de github.com/kelvins/municipios-brasileiros (licença MIT, dados do IBGE).

O DXF das isopletas não tem georreferência. A posição sai de um polinômio do 2º grau na latitude e na longitude, ajustado pelas divisas dos estados
do próprio desenho (`tools/bench/ajustar_mapa_isopletas.py`): em média as sedes ficam a 4 km do estado certo. Serve para achar as isopletas vizinhas."""
from __future__ import annotations

import csv
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from estructo.normas.isopletas import MapaIsopletas, Ponto, Sugestao

ARQUIVO = Path(__file__).with_name("dados") / "municipios.csv"
# termos 1, u, v, u², uv, v², com u = (longitude + 54)/20 e v = (latitude + 14)/20 → x e y do desenho
AJUSTE = ((730.096, 360.953), (52.330, -1.201), (0.704, 51.496), (-0.270, -0.606), (7.861, 1.829), (-3.508, -1.399))
PASSO, PASSOS = 0.25, 20                    # unidades do desenho (uma vale uns 40 km): quanto a sede na costa pode cair fora do contorno


@dataclass(frozen=True)
class Municipio:
    nome: str
    uf: str
    latitude: float
    longitude: float

    def __str__(self) -> str:
        return f"{self.nome}, {self.uf}"


def _simples(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFD", texto.casefold())
    return " ".join("".join(c if c.isalnum() else " " for c in sem_acento if not unicodedata.combining(c)).split())


@lru_cache(maxsize=1)
def municipios() -> tuple[tuple[str, Municipio], ...]:
    """(nome e estado sem acento, município), em ordem alfabética."""
    with ARQUIVO.open(encoding="utf-8", newline="") as arquivo:
        lidos = [Municipio(r["nome"], r["uf"], float(r["latitude"]), float(r["longitude"])) for r in csv.DictReader(arquivo, delimiter=";")]
    return tuple(sorted(((_simples(str(m)), m) for m in lidos), key=lambda par: par[0]))


def procurar(texto: str, maximo: int = 50) -> list[Municipio]:
    """Os que começam com o texto e, depois, os que o têm no meio. Sem diferença de acento nem de maiúscula."""
    chave = _simples(texto)
    if not chave:
        return []
    achados = [(not nome.startswith(chave), k, m) for k, (nome, m) in enumerate(municipios()) if chave in nome]
    return [m for _comeca, _k, m in sorted(achados, key=lambda a: a[:2])[:maximo]]


def no_mapa(latitude: float, longitude: float) -> Ponto:
    u, v = (longitude + 54.0) / 20.0, (latitude + 14.0) / 20.0
    termos = (1.0, u, v, u * u, u * v, v * v)
    return tuple(sum(t * c[k] for t, c in zip(termos, AJUSTE)) for k in (0, 1))


def posicao(mapa: MapaIsopletas, m: Municipio) -> Ponto | None:
    """O ponto da sede no desenho. A sede na costa que cai um pouco fora do contorno anda até ele; None quando fica longe demais."""
    x, y = no_mapa(m.latitude, m.longitude)
    x0, y0, x1, y1 = mapa.limites
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    distancia = max(((cx - x) ** 2 + (cy - y) ** 2) ** 0.5, 1e-9)
    for k in range(PASSOS + 1):
        t = min(k * PASSO / distancia, 1.0)
        ponto = (x + t * (cx - x), y + t * (cy - y))
        if mapa.dentro(ponto):
            return ponto
    return None


def sugerir(mapa: MapaIsopletas, m: Municipio) -> tuple[Ponto | None, Sugestao | None]:
    """O ponto da sede no desenho e as isopletas vizinhas."""
    ponto = posicao(mapa, m)
    return ponto, None if ponto is None else mapa.sugerir(ponto)
