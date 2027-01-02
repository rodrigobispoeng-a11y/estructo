"""Arquivo local da licença: %APPDATA%\\EstructoCalc\\licenca.json (D-920), com o comprovante assinado, o token de
renovação deste computador e a última abertura (para atrasar o relógio não estender a licença).

O arquivo não guarda senha. Apagá-lo só pede para entrar e instalar de novo; nenhum projeto depende dele.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from estructo.licenca.comprovante import FORMATO_INSTANTE, instante

NOME = "licenca.json"


def pasta_padrao() -> Path:
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "EstructoCalc"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "EstructoCalc"


@dataclass
class Guardado:
    comprovante: dict | None = None
    token: str = ""
    ultima_vista: datetime | None = None


def ler(pasta: Path | None = None) -> Guardado:
    caminho = (pasta or pasta_padrao()) / NOME
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        vista = dados.get("ultima_vista")
        return Guardado(dados.get("comprovante"), str(dados.get("token", "")),
                        instante(vista) if vista else None)
    except (OSError, ValueError, TypeError, AttributeError):
        return Guardado()


def gravar(guardado: Guardado, pasta: Path | None = None) -> Path:
    pasta = pasta or pasta_padrao()
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / NOME
    temporario = caminho.with_suffix(".tmp")
    temporario.write_text(json.dumps({
        "comprovante": guardado.comprovante, "token": guardado.token,
        "ultima_vista": guardado.ultima_vista.strftime(FORMATO_INSTANTE) if guardado.ultima_vista else None,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temporario, caminho)
    return caminho


def apagar(pasta: Path | None = None) -> None:
    try:
        ((pasta or pasta_padrao()) / NOME).unlink()
    except FileNotFoundError:
        pass
