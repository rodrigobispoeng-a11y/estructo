"""A lista de peças para o programa de produção da oficina (MET.31b), no formato de lista do DSTV: o arquivo que o Tekla Structures grava em
«Export > MIS» com a extensão `.xsr`. Sem Qt.

Uma linha por registro, com os campos separados por `#` e a letra do registro no primeiro:

- 0 a 9: cabeçalho (os separadores, a obra, o desenho e a data);
- H: a peça principal do conjunto, ou a peça solta; W: a que se solda nela; A: quantas W vão em cada H; N: o arquivo NC da peça de cima.

A ordem e o formato dos campos são os da página «DSTV-Export» da ajuda do Tekla Structures, com exemplos de arquivo (D-3273).
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

from estructo.aco.cnc_dstv import nome_do_perfil, simples

SEPARADOR, VAZIO, COMENTARIO = "#", "_", "@"
EXTENSAO = ".xsr"


@dataclass(frozen=True)
class PecaDaLista:
    marca: str
    perfil: str                                      # da chapa, só com a espessura
    comprimento: float                               # mm
    largura: float                                   # mm; 0 nos perfis
    aco: str
    massa: float                                     # kg de uma peça
    pintura: float                                   # m² de uma peça
    furos: int = 0
    texto: str = ""                                  # o que a peça é
    arquivo: str = ""                                # o NC dela, se vai junto


@dataclass(frozen=True)
class ConjuntoDaLista:
    marca: str
    quantidade: int
    principal: PecaDaLista
    medidas: tuple[float, float, float]              # mm: comprimento, largura e altura do conjunto pronto
    partes: tuple[tuple[PecaDaLista, int], ...] = field(default=())             # as outras peças e quantas vão em cada conjunto


def _campo(v) -> str:
    return simples(str(v)).replace(SEPARADOR, "-").strip()


def _registro(*campos) -> str:
    return SEPARADOR.join(map(_campo, campos))


def _mm(v: float) -> str:
    return f"{v:.1f}".removesuffix(".0")


def _peca(tipo: str, p: PecaDaLista, marca: str, quantidade: int) -> list[str]:
    """Do perfil ao depósito. «S»: a massa e a pintura são as dadas, e não as da tabela do perfil."""
    return [tipo, nome_do_perfil(p.perfil), _mm(p.comprimento), _mm(p.largura) if p.largura else "", marca, quantidade, p.aco, "", "", p.texto,
            *[""] * 5, "S", "S", f"{p.massa:.3f}", f"{p.pintura:.3f}", "", "", "", p.furos, "", ""]


def escrever(conjuntos: Iterable[ConjuntoDaLista], obra: str = "", quando: date | None = None) -> str:
    """O texto do arquivo, com `\\n` no fim das linhas. A mesma peça em vários conjuntos tem um W só e um A em cada um."""
    dia = quando.strftime("%d%m%Y") if quando else ""
    linhas = [f"0{SEPARADOR}{VAZIO}{COMENTARIO}", _registro(1, ""), _registro(2, obra), _registro(3, *[""] * 5), _registro(4, "", ""), _registro(5, ""),
              _registro(9, "", "", obra, "", "", "", dia, "", "", "", "")]
    escritas: set[str] = set()
    for c in conjuntos:
        linhas.append(_registro(*_peca("H", c.principal, c.marca, c.quantidade), *(f"{v / 1000 + 1e-9:.3f}" for v in c.medidas)))
        if c.principal.arquivo:
            linhas.append(_registro("N", c.principal.arquivo))
        for k, (p, n) in enumerate(c.partes, 1):
            nova = p.marca not in escritas
            if nova:
                escritas.add(p.marca)
                linhas.append(_registro(*_peca("W", p, p.marca, 1)))
            linhas.append(_registro("A", p.marca, n, c.marca, k))
            if nova and p.arquivo:
                linhas.append(_registro("N", p.arquivo))
    return "\n".join((*linhas, ""))
