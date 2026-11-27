"""Espaçamentos da folha à mão (pedido do Eng. Rodrigo, 25/11/2026). Sem Qt.

Os três números que arrumam os desenhos na folha, que já são critérios de pranchas do projeto
(`CriteriosPranchas.espacamento_horizontal`, `espacamento_vertical` e `afastamento_moldura`, em mm de papel), ganham
predefinições com nome, gravadas num arquivo da pasta das bibliotecas do escritório, para serem reutilizadas em outras
folhas e outros projetos. O arquivo é JSON: {"formato", "versao_formato", "predefinicoes": [{nome, horizontal,
vertical, borda}]}. Os limites são as `FAIXAS` dos critérios.
"""
from __future__ import annotations

import dataclasses
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

FORMATO = "estructo-espacamentos-folha"
VERSAO_FORMATO = 1
NOME_ARQUIVO = "espacamentos-folha.json"
CAMPOS = {"horizontal": "espacamento_horizontal", "vertical": "espacamento_vertical", "borda": "afastamento_moldura"}


@dataclass
class Espacamentos:
    nome: str = ""
    horizontal: float = 20.0        # mm entre desenhos lado a lado
    vertical: float = 20.0          # mm entre desenhos um sobre o outro
    borda: float = 10.0             # mm dos desenhos até a moldura


def dos_criterios(criterios, nome: str = "") -> Espacamentos:
    return Espacamentos(nome, *(float(getattr(criterios, c)) for c in CAMPOS.values()))


def nos_criterios(criterios, e: Espacamentos):
    """Os critérios com os espaçamentos dados (uma cópia), dentro das faixas dos critérios."""
    validar(e)
    return dataclasses.replace(criterios, **{c: float(getattr(e, k)) for k, c in CAMPOS.items()})


def validar(e: Espacamentos) -> None:
    from estructo.modelo.pranchas import FAIXAS
    for k, c in CAMPOS.items():
        v = getattr(e, k)
        lo, hi = FAIXAS[c]
        if not isinstance(v, (int, float)) or not (lo <= float(v) <= hi):
            raise ValueError(f"{k}: {v} fora de {lo:g} a {hi:g} mm")


def iguais(a: Espacamentos, b: Espacamentos) -> bool:
    return all(abs(float(getattr(a, k)) - float(getattr(b, k))) < 1e-9 for k in CAMPOS)


def abrir(caminho) -> list[Espacamentos]:
    """As predefinições gravadas (lista vazia se o arquivo não existe ou não é deste formato)."""
    caminho = Path(caminho)
    if not caminho.exists():
        return []
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        return []
    saida = []
    for d in dados.get("predefinicoes", []):
        try:
            e = Espacamentos(str(d["nome"]), float(d["horizontal"]), float(d["vertical"]), float(d["borda"]))
            validar(e)
        except (KeyError, TypeError, ValueError):
            continue
        saida.append(e)
    return saida


def gravar(caminho, predefinicoes: list[Espacamentos]) -> None:
    """Grava de forma atômica (arquivo temporário e troca), como a biblioteca de detalhes típicos."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    dados = {"formato": FORMATO, "versao_formato": VERSAO_FORMATO,
             "predefinicoes": [dataclasses.asdict(e) for e in predefinicoes]}
    fd, tmp = tempfile.mkstemp(dir=caminho.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def salvar_como(caminho, e: Espacamentos) -> list[Espacamentos]:
    """Acrescenta (ou substitui, pelo mesmo nome) a predefinição e grava. Devolve a lista nova."""
    validar(e)
    if not e.nome.strip():
        raise ValueError("dê um nome à predefinição")
    lista = [x for x in abrir(caminho) if x.nome.strip().casefold() != e.nome.strip().casefold()]
    lista.append(Espacamentos(e.nome.strip(), float(e.horizontal), float(e.vertical), float(e.borda)))
    gravar(caminho, lista)
    return lista
