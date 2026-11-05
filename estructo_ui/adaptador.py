"""Adaptador entre objetos do domínio e o inspector (que lê e grava por chave)."""
from __future__ import annotations

from typing import Any, Callable


class Atributos:
    """Vê um objeto do domínio como dicionário: chave → caminho com pontos ("obra.nome").

    `conversores[chave] = (ler, gravar)` traduz tipos (ex.: lista de autores ↔ texto)."""

    def __init__(self, objeto: Any, mapa: dict[str, str],
                 conversores: dict[str, tuple[Callable[[Any], Any], Callable[[Any], Any]]] | None = None) -> None:
        self.objeto, self.mapa, self.conversores = objeto, mapa, conversores or {}

    def _alvo(self, chave: str) -> tuple[Any, str]:
        partes = self.mapa[chave].split(".")
        alvo = self.objeto
        for parte in partes[:-1]:
            alvo = getattr(alvo, parte)
        return alvo, partes[-1]

    def get(self, chave: str, padrao: Any = None) -> Any:
        if chave not in self.mapa:
            return padrao
        alvo, nome = self._alvo(chave)
        valor = getattr(alvo, nome)
        return self.conversores[chave][0](valor) if chave in self.conversores else valor

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def __setitem__(self, chave: str, valor: Any) -> None:
        alvo, nome = self._alvo(chave)
        setattr(alvo, nome, self.conversores[chave][1](valor) if chave in self.conversores else valor)


def lista_para_texto(lista: list[str]) -> str:
    return "; ".join(lista)


def texto_para_lista(texto: str) -> list[str]:
    return [parte.strip() for parte in str(texto).split(";") if parte.strip()]
