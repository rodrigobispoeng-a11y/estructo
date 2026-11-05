"""Cópias de recuperação automática do projeto aberto (D.1).

A janela principal grava, a cada intervalo das preferências, uma cópia do projeto **alterado e
ainda não salvo** na pasta de recuperação. Salvar normalmente, fechar sem salvar (decisão do
usuário) ou trocar de projeto apaga a cópia; ela só sobra se o programa terminar de forma
anormal. Na abertura, o programa lista as cópias que sobraram e oferece abri-las.

Cada cópia é o mesmo JSON provisório do projeto (`estructo.modelo.arquivo_provisorio`), com um
arquivo de informação ao lado (origem, obra e data), para a lista mostrar de onde veio.
Este módulo não importa Qt: é só arquivo.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from estructo.modelo import Projeto, arquivo_provisorio

SUFIXO_COPIA = ".recuperacao" + arquivo_provisorio.EXTENSAO      # ex.: "obra-1a2b3c.recuperacao.estructo.json"
SUFIXO_INFO = ".recuperacao-info.json"


@dataclass(frozen=True)
class CopiaRecuperacao:
    identificador: str
    caminho: Path
    origem: str | None      # arquivo do projeto quando a cópia foi feita; None se nunca foi salvo
    obra: str
    data: str               # ISO 8601, hora local


def identificador_para(caminho_projeto: str | os.PathLike | None, obra: str = "") -> str:
    """Nome estável da cópia: do caminho do projeto salvo, ou aleatório para projeto sem arquivo."""
    base = re.sub(r"[^A-Za-z0-9_-]+", "-", (Path(caminho_projeto).name.removesuffix(arquivo_provisorio.EXTENSAO)
                                            if caminho_projeto else obra) or "sem-nome").strip("-")[:40]
    if caminho_projeto:
        resumo = hashlib.sha1(str(Path(caminho_projeto).resolve()).encode("utf-8")).hexdigest()[:10]
    else:
        resumo = "novo-" + uuid.uuid4().hex[:10]
    return f"{base or 'sem-nome'}-{resumo}"


def _arquivos(pasta: Path, identificador: str) -> tuple[Path, Path]:
    return pasta / f"{identificador}{SUFIXO_COPIA}", pasta / f"{identificador}{SUFIXO_INFO}"


def gravar_copia(projeto: Projeto, pasta: str | os.PathLike, identificador: str,
                 origem: str | os.PathLike | None) -> Path:
    """Grava (substitui) a cópia. Gravação atômica do arquivo do projeto; OSError sobe para a tela."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    copia, info = _arquivos(pasta, identificador)
    arquivo_provisorio.salvar(projeto, copia)
    info.write_text(json.dumps({"origem": str(origem) if origem else None, "obra": projeto.obra.nome,
                                "data": datetime.now().isoformat(timespec="seconds")},
                               ensure_ascii=False), encoding="utf-8")
    return copia


def apagar_copia(pasta: str | os.PathLike, identificador: str) -> None:
    for arquivo in _arquivos(Path(pasta), identificador):
        try:
            arquivo.unlink(missing_ok=True)
        except OSError:
            pass   # cópia presa (antivírus, rede): sobra e será oferecida na próxima abertura


def listar_copias(pasta: str | os.PathLike) -> list[CopiaRecuperacao]:
    """Cópias que sobraram, da mais recente para a mais antiga. Informação ilegível não impede listar."""
    pasta = Path(pasta)
    if not pasta.is_dir():
        return []
    copias = []
    for copia in pasta.glob(f"*{SUFIXO_COPIA}"):
        identificador = copia.name.removesuffix(SUFIXO_COPIA)
        origem, obra = None, ""
        data = datetime.fromtimestamp(copia.stat().st_mtime).isoformat(timespec="seconds")
        try:
            dados = json.loads(_arquivos(pasta, identificador)[1].read_text(encoding="utf-8"))
            if isinstance(dados, dict):
                origem = dados.get("origem") if isinstance(dados.get("origem"), str) else None
                obra = dados.get("obra") if isinstance(dados.get("obra"), str) else ""
                data = dados.get("data") if isinstance(dados.get("data"), str) else data
        except (OSError, ValueError):
            pass
        copias.append(CopiaRecuperacao(identificador, copia, origem, obra, data))
    return sorted(copias, key=lambda c: c.data, reverse=True)


__all__ = ["CopiaRecuperacao", "identificador_para", "gravar_copia", "apagar_copia", "listar_copias",
           "SUFIXO_COPIA"]
