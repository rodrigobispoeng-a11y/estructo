"""A ponte com o Tekla Structures no computador do usuário (TK.1): acha o Tekla instalado, compila `ponte/PonteTekla.cs` contra as
bibliotecas dele (uma vez por versão, com o compilador do .NET do Windows) e chama os comandos. Sem Qt.

Fala com o Tekla aberto pela biblioteca oficial dele (Open API); não mexe na tela, no teclado nem no login.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

FONTE = Path(__file__).parent / "ponte" / "PonteTekla.cs"
BIBLIOTECAS = ("Tekla.Structures.dll", "Tekla.Structures.Model.dll", "Tekla.Structures.Catalogs.dll")
CSC = r"Microsoft.NET\Framework64\v4.0.30319\csc.exe"
SEM_JANELA = 0x08000000                    # CREATE_NO_WINDOW
TEMPO_CURTO, TEMPO_LONGO = 60, 3600        # s


class ErroDoTekla(RuntimeError):
    """O que dizer à pessoa quando a ponte não conclui."""


def disponivel() -> bool:
    return sys.platform == "win32"


def instalacoes() -> list[Path]:
    """As pastas `bin` do Tekla instaladas, da mais nova à mais antiga."""
    raiz = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tekla Structures"
    return sorted((p for p in raiz.glob("*/bin") if (p / BIBLIOTECAS[1]).is_file()), key=lambda p: _versao(p.parent.name), reverse=True)


def _versao(nome: str) -> tuple:
    return tuple(int(n) for n in nome.split(".") if n.isdigit())


def _aberto() -> Path | None:
    """A pasta do Tekla em execução: com mais de uma versão instalada, é com ela que se fala."""
    comando = "(Get-Process TeklaStructures -ErrorAction SilentlyContinue | Select-Object -First 1).Path"
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", comando], capture_output=True, text=True, timeout=20,
                           creationflags=SEM_JANELA)
    except (OSError, subprocess.TimeoutExpired):
        return None
    pasta = Path(r.stdout.strip()).parent if r.stdout.strip() else None
    return pasta if pasta is not None and (pasta / BIBLIOTECAS[1]).is_file() else None


def pasta_do_tekla() -> Path:
    if not disponivel():
        raise ErroDoTekla("A ponte com o Tekla só funciona no Windows.")
    pasta = _aberto() or next(iter(instalacoes()), None)
    if pasta is None:
        raise ErroDoTekla("O Tekla Structures não está instalado neste computador.")
    return pasta


def programa(pasta: Path, fonte: Path = FONTE) -> Path:
    """O executável da ponte, ou de outro `fonte` em C#, para esta versão do Tekla e desta versão do código."""
    marca = hashlib.sha256(fonte.read_bytes() + str(pasta).encode() + str((pasta / BIBLIOTECAS[1]).stat().st_mtime_ns).encode()).hexdigest()[:12]
    destino = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "Estructo" / "tekla" / f"{fonte.stem}-{marca}.exe"
    if destino.is_file():
        return destino
    csc = Path(os.environ.get("SystemRoot", r"C:\Windows")) / CSC
    if not csc.is_file():
        raise ErroDoTekla("Falta o .NET Framework 4 do Windows, que prepara a ponte com o Tekla.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    provisorio = destino.with_name(f"{destino.stem}-{os.getpid()}.exe")
    r = subprocess.run([str(csc), "/nologo", "/utf8output", "/optimize", "/platform:x64", f"/out:{provisorio}", "/r:System.Web.Extensions.dll",
                        *(f"/r:{pasta / b}" for b in BIBLIOTECAS), str(fonte)],
                       capture_output=True, encoding="utf-8", errors="replace", timeout=120, creationflags=SEM_JANELA)
    if r.returncode or not provisorio.is_file():
        raise ErroDoTekla(f"A ponte não foi preparada para esta versão do Tekla ({pasta.parent.name}): {r.stdout.strip()[:400]}")
    os.replace(provisorio, destino)
    return destino


def chamar(*argumentos: str, tempo: float = TEMPO_CURTO) -> str:
    pasta = pasta_do_tekla()
    try:
        r = subprocess.run([str(programa(pasta)), *argumentos], capture_output=True, encoding="utf-8", errors="replace", timeout=tempo,
                           env={**os.environ, "ESTRUCTO_TEKLA_BIN": str(pasta)}, creationflags=SEM_JANELA)
    except subprocess.TimeoutExpired:
        raise ErroDoTekla("O Tekla não respondeu. Veja se há uma janela dele aberta esperando resposta.") from None
    if r.returncode == 2:
        raise ErroDoTekla(r.stderr.strip())
    if r.returncode:
        raise ErroDoTekla("O Tekla recusou o pedido: " + (r.stderr.strip().splitlines() or ["sem explicação"])[0][:300])
    return r.stdout


def estado() -> dict:
    """{"ligado", "versao", "modelo", "pasta", "pecas", "elementos"} do Tekla aberto; `elementos` conta as peças de cada
    elemento do Estructo no modelo."""
    linhas = [t for t in chamar("info").splitlines() if t.startswith("{")]
    if not linhas:
        raise ErroDoTekla("O Tekla não respondeu.")
    return json.loads(linhas[-1])


def catalogo() -> dict:
    return _pela_pasta("catalogo", None)


def ler() -> dict:
    return _pela_pasta("ler", None)


def gravar(dados: dict) -> dict:
    return _pela_pasta("gravar", dados)


def componentes(dados: dict) -> dict:
    """Muda atributos de componentes do modelo: {"componentes": [{guid, mudou, antes, erro}]}."""
    return _pela_pasta("componentes", dados)


def _pela_pasta(comando: str, entrada: dict | None) -> dict:
    with tempfile.TemporaryDirectory(prefix="estructo-tekla-") as pasta:
        saida = Path(pasta) / "saida.json"
        argumentos = [comando]
        if entrada is not None:
            arquivo = Path(pasta) / "entrada.json"
            arquivo.write_text(json.dumps(entrada, ensure_ascii=False), encoding="utf-8")
            argumentos.append(str(arquivo))
        chamar(*argumentos, str(saida), tempo=TEMPO_LONGO)
        return json.loads(saida.read_text(encoding="utf-8"))
