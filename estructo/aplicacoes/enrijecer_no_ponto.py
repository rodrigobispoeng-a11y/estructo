"""O enrijecedor posto no ponto clicado do perfil (MET.36b, pedido do Eng. Rodrigo de 26/12/2026). Sem Qt.

O cursor prende na altura de cada mesa das peças que chegam pela mesa do perfil, na alma das que chegam de topo ou por cima e no meio da peça; fora disso anda
na medida redonda que o zoom permite distinguir. A geometria do enrijecedor é a da macro (`geometria.ligacoes_metalicas`).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria.ligacoes_metalicas import gerar
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo.perfis_metalicos import perfil

CHEGA = 0.05                     # m, da ponta da outra peça à superfície desta
DE_ESQUADRO = 0.02               # cosseno


@dataclass(frozen=True)
class Marca:
    s: float                     # m, do começo da peça
    nome: str


@dataclass(frozen=True)
class Reta:
    """Os trechos alinhados de uma peça; a viga que se repete nos pavimentos tem uma por repetição."""
    inicio: tuple
    eixo: tuple
    comprimento: float
    marcas: tuple[Marca, ...]


@dataclass(frozen=True)
class Lugar:
    posicao: float               # mm, do começo da peça
    comprimento: float           # mm, da peça
    onde: str = ""               # em que prendeu
    ponto: tuple = ()            # m


def retas(edificio, ident: str) -> list[Reta]:
    """`LigacaoInvalida` na peça que não recebe enrijecedor."""
    obra = gl._Obra(edificio, lm.LigacaoMetalica(tipo=lm.ENRIJECEDORES, pecas=[ident]))  # noqa: SLF001
    saida = []
    for trechos, inicio, eixo in gl._linhas(obra, ident):  # noqa: SLF001
        fim = max(float((q.origem + q.s1 * eixo - inicio) @ eixo) for q in trechos)
        meio = gl._posicao(obra, ident, {"posicao": None}, gl.Feito(), trechos, inicio, eixo)  # noqa: SLF001
        lo, hi = (f(q.caixa[k] for q in trechos) for k, f in ((0, _menor), (1, _maior)))
        marcas = [m for q in pa.prismas(edificio, perto=(lo - CHEGA, hi + CHEGA), inteiras=True) if q.id != ident and q.nome
                  for m in _de_quem_chega(obra.nome(q.id), q, trechos, inicio, eixo) if 0.0 < m.s < fim]
        saida.append(Reta(_t(inicio), _t(eixo), fim, tuple(dict.fromkeys((Marca(meio, "no meio"), *marcas)))))
    return saida


def _menor(xs) -> np.ndarray:
    return np.min(list(xs), axis=0)


def _maior(xs) -> np.ndarray:
    return np.max(list(xs), axis=0)


def _de_quem_chega(nome: str, q, trechos, inicio, eixo) -> list[Marca]:
    """As mesas ou a alma da peça de esquadro com esta, no ponto em que ela chega ou passa."""
    w = q.R[:, 0]
    if abs(float(w @ eixo)) > DE_ESQUADRO or q.secao1:
        return []
    if perfil(q.nome).forma not in ("I", "U"):
        return []
    # onde a reta dela passa mais perto do eixo desta, e se ela existe ali
    t = min(max(float((inicio - q.origem) @ w), q.s0), q.s1)
    ponto = q.origem + t * w
    s = float((ponto - inicio) @ eixo)
    raio = max(float(np.linalg.norm(np.array(x.secao), axis=1).max()) for x in trechos)
    fora = float(np.linalg.norm(ponto - inicio - s * eixo))
    alto = float(np.linalg.norm(np.array(q.secao), axis=1).max())
    if fora > raio + alto + CHEGA:
        return []
    vs = [c[1] for c in q.secao]
    tf = perfil(q.nome).tf / 1000.0
    if abs(float(q.R[:, 2] @ eixo)) > 1.0 - DE_ESQUADRO:             # a altura dela corre nesta peça: a viga no pilar
        sinal = 1.0 if float(q.R[:, 2] @ eixo) > 0 else -1.0
        return [Marca(round(s + sinal * v, 6), f"na mesa de {onde} de {nome}") for v, onde in ((max(vs) - tf / 2, "cima"), (min(vs) + tf / 2, "baixo"))]
    if abs(float(q.R[:, 1] @ eixo)) > 1.0 - DE_ESQUADRO:             # a viga na viga, ou o pilar que nasce nela
        return [Marca(round(s, 6), f"na alma de {nome}")]
    return []


def lugar(rs: list[Reta], na_reta, passo: float, folga: float) -> Lugar | None:
    """`na_reta`: (início, eixo, comprimento) → (m ao longo dela, distância do cursor a ela em px), ou None na reta vista de topo. `passo` e `folga` em m."""
    achados = [(a[1], k, a[0]) for k, r in enumerate(rs) if (a := na_reta(r.inicio, r.eixo, r.comprimento)) is not None]
    if not achados:
        return None
    _d, k, s = min(achados)
    r = rs[k]
    marca = min(r.marcas, key=lambda m: abs(m.s - s), default=None)
    if marca is not None and abs(marca.s - s) <= folga:
        s, onde = marca.s, marca.nome
    else:
        s, onde = min(max(round(s / passo) * passo, 0.0), r.comprimento), ""
    return Lugar(round(1000 * s, 1), 1000 * r.comprimento, onde, tuple(o + s * e for o, e in zip(r.inicio, r.eixo)))


def _t(p) -> tuple:
    return tuple(float(c) for c in p)


def enrijecedor(edificio, ident: str, posicao: float, parametros: dict | None = None) -> lm.LigacaoMetalica:
    """A ligação nova, ainda fora do edifício."""
    return no_ponto(edificio, lm.ENRIJECEDORES, ident, posicao, parametros)


def no_ponto(edificio, tipo: str, ident: str, posicao: float, parametros: dict | None = None) -> lm.LigacaoMetalica:
    """O enrijecedor ou a abertura na alma (MET.42d) a `posicao` mm do começo da peça."""
    do_comeco = {"de": lm.NO_INICIO} if tipo == lm.ABERTURA else {}
    [x] = gl.candidatas(edificio, tipo, [ident], {**(parametros or {}), "posicao": posicao, **do_comeco})
    return x


__all__ = ["Lugar", "Marca", "Reta", "enrijecedor", "gerar", "lugar", "no_ponto", "retas"]
