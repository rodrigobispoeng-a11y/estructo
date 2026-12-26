"""Descrição declarativa das propriedades de um objeto (B.6). Sem Qt.

O inspector monta a tela a partir desta descrição: nenhum objeto ganha tela feita à mão.
Cada propriedade diz grupo, rótulo, tipo, grandeza física (ADR-0001) e limites.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

TEXTO, NUMERO, ESCOLHA, CALCULADO = "texto", "numero", "escolha", "calculado"


@dataclass(frozen=True)
class Propriedade:
    chave: str
    rotulo: str
    grupo: str = "Geral"
    tipo: str = TEXTO
    grandeza: str | None = None
    opcoes: tuple[tuple[str, Any], ...] = ()
    minimo: float | None = None
    maximo: float | None = None
    minimo_inclusivo: bool = True
    casas: int = 2
    obrigatorio: bool = True
    calcular: Callable[[dict[str, Any]], str] | None = None   # só para CALCULADO
    ajuda: str = ""            # explicação curta no ícone de ajuda ao lado do rótulo
    figura: str = ""           # ilustração da ajuda (nome em estructo_ui/ajuda/, sem extensão)
    botoes: tuple[tuple[str, str, str], ...] = ()   # (ação, ícone, dica) ao lado do campo
    em_bloco: Callable[[Sequence[dict[str, Any]]], Sequence[str]] | None = None      # MT.1: `calcular` de muitos objetos numa leitura só

    def __post_init__(self) -> None:
        if self.tipo not in (TEXTO, NUMERO, ESCOLHA, CALCULADO):
            raise ValueError(f"tipo de propriedade desconhecido: {self.tipo}")
        if self.tipo == NUMERO and not self.grandeza:
            raise ValueError(f"{self.chave}: propriedade numérica precisa de grandeza")
        if self.tipo == ESCOLHA and not self.opcoes:
            raise ValueError(f"{self.chave}: escolha sem opções")
        if self.tipo == CALCULADO and self.calcular is None:
            raise ValueError(f"{self.chave}: calculado sem função")

    @property
    def editavel(self) -> bool:
        return self.tipo != CALCULADO


@dataclass(frozen=True)
class DescricaoObjeto:
    tipo: str
    icone: str
    propriedades: tuple[Propriedade, ...] = field(default_factory=tuple)

    def grupos(self) -> list[str]:
        vistos: list[str] = []
        for p in self.propriedades:
            if p.grupo not in vistos:
                vistos.append(p.grupo)
        return vistos

    def do_grupo(self, grupo: str) -> list[Propriedade]:
        return [p for p in self.propriedades if p.grupo == grupo]


class _Misto:
    def __repr__(self) -> str:
        return "VALOR_MISTO"


VALOR_MISTO = _Misto()


def valores_comuns(descricao: DescricaoObjeto, objetos: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Valor de cada propriedade numa seleção: o comum a todos ou VALOR_MISTO."""
    if not objetos:
        return {}
    resultado: dict[str, Any] = {}
    for p in descricao.propriedades:
        if p.tipo == CALCULADO:
            textos = {p.calcular(o) for o in objetos} if p.em_bloco is None else set(p.em_bloco(objetos))
            resultado[p.chave] = textos.pop() if len(textos) == 1 else VALOR_MISTO
            continue
        valores = [o.get(p.chave) for o in objetos]
        resultado[p.chave] = valores[0] if all(v == valores[0] for v in valores) else VALOR_MISTO
    return resultado
