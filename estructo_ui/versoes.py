"""Salvamento automático incremental (J.23, pedido do Eng. Rodrigo, 11/11/2026 22h32). Sem Qt.

Antes de cada gravação automática, o arquivo do projeto como está em disco vira uma versão numerada, no estilo das
cópias do Revit: `Obra.estr` → `Obra_versoes/Obra.0001.estr`, `Obra.0002.estr`… (o número só cresce). Ficam as
`quantas` mais novas; as mais velhas saem (hipótese D-87). As versões ficam numa pasta só delas, ao lado do arquivo,
para a poda nunca alcançar um arquivo que o app não criou (um `Obra.2025.estr` do usuário na mesma pasta, p. ex.)."""
from __future__ import annotations

import re
import shutil
from pathlib import Path


def _padrao(caminho: Path) -> re.Pattern:
    return re.compile(re.escape(caminho.stem) + r"\.(\d{4,})" + re.escape(caminho.suffix) + r"$")


def pasta_versoes(caminho: str | Path) -> Path:
    caminho = Path(caminho)
    return caminho.parent / f"{caminho.stem}_versoes"


def versoes(caminho: str | Path) -> list[tuple[int, Path]]:
    """As versões numeradas do arquivo (na pasta de versões), da mais velha para a mais nova."""
    caminho = Path(caminho)
    padrao = _padrao(caminho)
    pasta = pasta_versoes(caminho)
    achadas = []
    if pasta.is_dir():
        for p in pasta.iterdir():
            m = padrao.match(p.name)
            if m and p.is_file():
                achadas.append((int(m.group(1)), p))
    return sorted(achadas)


def guardar_versao(caminho: str | Path, quantas: int) -> Path | None:
    """Copia o arquivo atual para a próxima versão numerada e apaga as que passam de `quantas`. None se o arquivo
    ainda não existe (primeira gravação) ou se `quantas` < 1."""
    caminho = Path(caminho)
    if quantas < 1 or not caminho.is_file():
        return None
    existentes = versoes(caminho)
    proximo = (existentes[-1][0] + 1) if existentes else 1
    pasta = pasta_versoes(caminho)
    pasta.mkdir(exist_ok=True)
    destino = pasta / f"{caminho.stem}.{proximo:04d}{caminho.suffix}"
    shutil.copy2(caminho, destino)
    for _, velha in versoes(caminho)[:-quantas]:
        velha.unlink(missing_ok=True)
    return destino
