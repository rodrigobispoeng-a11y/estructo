"""O ferro como objeto do desenho (P.3d1): o dado que o documento do editor e o detalhe típico guardam. Sem Qt.

Um `Ferro` é o eixo da barra (poligonal em m do objeto, como as primitivas), a bitola, o aço, o uso, o pino, a marca
(N<marca>), a quantidade e, opcional, a faixa de distribuição ([início, fim, espaçamento], `distribuicao.Faixa`):
com faixa, a quantidade sai dela. `tipo` diz de que gerador o ferro veio ("reto", "estribo", "grampo") ou "generico";
os ganchos já estão no eixo (`tipos_ferro`). A geometria, o comprimento e a massa vêm da `barra.Barra` (P.3a).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, fields

from estructo.desenho import barra as br
from estructo.desenho import distribuicao as ds

TIPOS = ("generico", "reto", "estribo", "grampo")


@dataclass
class Ferro:
    pontos: list = field(default_factory=list)      # eixo, m
    bitola: float = 10.0                            # mm
    aco: str = "50A"
    uso: str = "longitudinal"
    fechada: bool = False
    pino: float | None = None                       # mm; None = o mínimo da norma
    marca: int = 1
    quantidade: int = 1                             # sem faixa
    faixa: list | None = None                       # [(x0, y0), (x1, y1), espaçamento m]
    tipo: str = "generico"


CAMPOS = tuple(f.name for f in fields(Ferro))


def _inteiro_positivo(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 1


def barra_de(f: Ferro) -> br.Barra:
    return br.Barra(pontos=tuple(tuple(p) for p in f.pontos), bitola=f.bitola, aco=f.aco, uso=f.uso,
                    fechada=f.fechada, pino=f.pino)


def faixa_de(f: Ferro) -> ds.Faixa | None:
    if f.faixa is None:
        return None
    if not (isinstance(f.faixa, (list, tuple)) and len(f.faixa) == 3):
        raise ValueError("faixa deve ser [início, fim, espaçamento]")
    p0, p1, s = f.faixa
    return ds.Faixa(inicio=tuple(p0), fim=tuple(p1), espacamento=s)


def validar_ferro(f: Ferro) -> list[str]:
    erros = []
    if not isinstance(f, Ferro):
        return ["ferro inválido"]
    try:
        barra_de(f)
    except (ValueError, TypeError) as e:
        erros.append(f"ferro N{f.marca}: {e}")
    if not _inteiro_positivo(f.marca):
        erros.append("marca do ferro deve ser inteiro positivo")
    if not _inteiro_positivo(f.quantidade):
        erros.append("quantidade do ferro deve ser inteiro positivo")
    if f.tipo not in TIPOS:
        erros.append(f"tipo de ferro desconhecido ({f.tipo})")
    try:
        faixa_de(f)
    except (ValueError, TypeError) as e:
        erros.append(f"ferro N{f.marca}: faixa: {e}")
    return erros


def quantidade_total(f: Ferro) -> int:
    fx = faixa_de(f)
    return fx.quantidade if fx is not None else f.quantidade


def pontos_de(f: Ferro) -> list:
    """Todos os pontos que andam numa transformação: o eixo e as pontas da faixa."""
    return list(f.pontos) + ([tuple(f.faixa[0]), tuple(f.faixa[1])] if f.faixa is not None else [])


def transformar(f: Ferro, func) -> None:
    """Aplica `func(ponto) → ponto` ao eixo e às pontas da faixa (mover, rodar, espelhar, escalar, estender). A bitola,
    o pino e o espaçamento ficam."""
    f.pontos = [tuple(func(tuple(p))) for p in f.pontos]
    if f.faixa is not None:
        f.faixa = [tuple(func(tuple(f.faixa[0]))), tuple(func(tuple(f.faixa[1]))), f.faixa[2]]


def _ponto_ok(p) -> bool:
    return (isinstance(p, (list, tuple)) and len(p) == 2
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in p))


def caixa(f: Ferro) -> tuple[float, float, float, float] | None:
    """Caixa do eixo e das pontas da faixa; pontos inválidos ficam de fora (o índice pode chamar antes da validação)."""
    try:
        pts = [p for p in pontos_de(f) if _ponto_ok(p)]
    except TypeError:
        return None
    if not pts:
        return None
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def de_dict(dados, caminho: str = "ferro") -> Ferro:
    """Leitura estrita (campo desconhecido é erro); pontos de lista viram tupla."""
    if not isinstance(dados, dict):
        raise ValueError(f"{caminho}: esperado objeto")
    desconhecidos = set(dados) - set(CAMPOS)
    if desconhecidos:
        raise ValueError(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
    f = Ferro(**dados)
    if isinstance(f.pontos, list):
        f.pontos = [tuple(p) if isinstance(p, list) else p for p in f.pontos]
    if isinstance(f.faixa, list) and len(f.faixa) == 3:
        f.faixa = [tuple(f.faixa[0]) if isinstance(f.faixa[0], list) else f.faixa[0],
                   tuple(f.faixa[1]) if isinstance(f.faixa[1], list) else f.faixa[1], f.faixa[2]]
    return f
