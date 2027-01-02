"""Pacotes que o PyInstaller não consegue percorrer importando (G15.3, 02/01/2027).

O `collect_all` importa cada submódulo para descobrir os seguintes. O Mitsuba cria submódulos em tempo de execução, um dentro
do outro, e a procura não termina: no GitHub, 25 minutos até acabar a memória. Aqui a lista sai só dos arquivos da pasta.
"""
from __future__ import annotations

import importlib.util
from importlib.machinery import EXTENSION_SUFFIXES
from pathlib import Path

BINARIOS = {".pyd", ".dll", ".so", ".dylib"}
FORA = {".pyc", ".pyi", ".h", ".cuh", ".cmake"}          # só servem para compilar extensões


def pacote_inteiro(nome: str) -> tuple[list, list, list]:
    """(dados, binários, módulos) do pacote instalado, no formato do PyInstaller, sem importar nada."""
    raiz = Path(importlib.util.find_spec(nome).submodule_search_locations[0])
    dados, binarios, modulos = [], [], [nome]
    for arquivo in sorted(raiz.rglob("*")):
        if not arquivo.is_file() or arquivo.suffix in FORA:
            continue
        relativo = arquivo.relative_to(raiz.parent)
        (binarios if arquivo.suffix in BINARIOS else dados).append((str(arquivo), str(relativo.parent)))
        sufixo = next((s for s in (*EXTENSION_SUFFIXES, ".py") if arquivo.name.endswith(s)), None)
        partes = (*relativo.parent.parts, arquivo.name[:-len(sufixo)]) if sufixo else ()
        # «libmitsuba.so» também acaba em sufixo de extensão no Linux, mas é biblioteca, não módulo
        if partes and partes[-1] != "__init__" and all(p.isidentifier() for p in partes) and not partes[-1].startswith("lib"):
            modulos.append(".".join(partes))
        elif partes and partes[-1] == "__init__" and len(partes) > 2:
            modulos.append(".".join(partes[:-1]))
    return dados, binarios, modulos
