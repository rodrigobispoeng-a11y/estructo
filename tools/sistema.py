"""Registro do hardware de referência em docs/hardware/<maquina>.md (item E.3).

Uso: python tools/sistema.py --nome predator-helios-300
     python tools/sistema.py --nome escritorio --saida docs/hardware

Lê só informações do sistema (processador, núcleos, memória, placa de vídeo, telas e versões),
sem dependência nova: biblioteca padrão, registro do Windows, PowerShell e o Qt já instalado.
Nada é enviado para fora da máquina. O arquivo gerado não traz o nome do computador nem o do
usuário: a máquina é identificada só pelo nome passado em --nome.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import platform
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
GIB = 1024**3
_TETO_WMI = 2**32 - 2**20  # 4 293 918 720 bytes = 0xFFF00000


@dataclass
class Tela:
    largura: int
    altura: int
    escala: float  # devicePixelRatio do Qt (1,0 = 100 %)
    hz: float


@dataclass
class Sistema:
    sistema: str
    processador: str
    nucleos_logicos: int
    memoria_bytes: int | None
    placas_video: list[tuple[str, int | None]] = field(default_factory=list)  # (nome, VRAM em bytes)
    telas: list[Tela] = field(default_factory=list)
    python: str = ""
    qt: str = ""
    pyside: str = ""


# ---------------------------------------------------------------- funções puras (testadas)

def slug(nome: str) -> str:
    """Nome de arquivo seguro: minúsculas, sem acento, palavras separadas por hífen."""
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")
    if not texto:
        raise ValueError("o nome da máquina precisa ter letras ou números")
    return texto


def gb(bytes_: int | None) -> str:
    """Bytes em GB binários (GiB), com uma casa e vírgula decimal, como no Windows."""
    if bytes_ is None:
        return "não identificada"
    return f"{bytes_ / GIB:.1f}".replace(".", ",") + " GB"


def memoria_de_meminfo(texto: str) -> int | None:
    """MemTotal do /proc/meminfo (em kB) para bytes."""
    achado = re.search(r"^MemTotal:\s+(\d+)\s+kB", texto, re.MULTILINE)
    return int(achado.group(1)) * 1024 if achado else None


def processador_de_cpuinfo(texto: str) -> str | None:
    achado = re.search(r"^model name\s*:\s*(.+)$", texto, re.MULTILINE)
    return achado.group(1).strip() if achado else None


def placas_de_json(texto: str) -> list[tuple[str, int | None]]:
    """Saída de `Get-CimInstance Win32_VideoController | Select Name, AdapterRAM | ConvertTo-Json`.

    AdapterRAM é um inteiro de 32 bits no WMI: acima de 4 GB ele satura ou volta errado, então
    valores de 4 GB menos 1 MB (0xFFF00000, o teto que o driver costuma devolver) ou mais viram
    "não identificada" em vez de um número enganoso.
    """
    if not texto.strip():
        return []
    dados = json.loads(texto)
    if isinstance(dados, dict):
        dados = [dados]
    placas = []
    for item in dados:
        ram = item.get("AdapterRAM")
        if not isinstance(ram, int) or ram <= 0 or ram >= _TETO_WMI:
            ram = None
        placas.append((str(item.get("Name", "")).strip(), ram))
    return placas


def formatar(nome: str, dados: Sistema, data: _dt.date) -> str:
    """Conteúdo do docs/hardware/<maquina>.md."""
    linhas = [
        f"# Hardware de referência: {nome}",
        "",
        f"Registrado em {data:%d/%m/%Y} por `tools/sistema.py` (item E.3 do ROADMAP). "
        "Metas de desempenho que dependem desta máquina: PLANEJAMENTO 1.2 e 14.4.",
        "",
        "| Item | Valor |",
        "|---|---|",
        f"| Sistema | {dados.sistema} |",
        f"| Processador | {dados.processador} |",
        f"| Núcleos lógicos | {dados.nucleos_logicos} |",
        f"| Memória | {gb(dados.memoria_bytes)} |",
    ]
    if dados.placas_video:
        for i, (placa, vram) in enumerate(dados.placas_video, start=1):
            rotulo = "Placa de vídeo" if len(dados.placas_video) == 1 else f"Placa de vídeo {i}"
            extra = f" ({gb(vram)} informados pelo WMI)" if vram else ""
            linhas.append(f"| {rotulo} | {placa}{extra} |")
    else:
        linhas.append("| Placa de vídeo | não identificada |")
    if dados.telas:
        for i, t in enumerate(dados.telas, start=1):
            rotulo = "Tela" if len(dados.telas) == 1 else f"Tela {i}"
            escala = f"{t.escala * 100:.0f} %"
            linhas.append(f"| {rotulo} | {t.largura} × {t.altura} px, escala {escala}, {t.hz:.0f} Hz |")
    else:
        linhas.append("| Tela | não identificada |")
    linhas += [
        f"| Python | {dados.python} |",
        f"| Qt / PySide6 | {dados.qt or '—'} / {dados.pyside or '—'} |",
        "",
        "A VRAM informada pelo WMI satura em 4 GB; a da placa dedicada vem da ficha do fabricante "
        "quando importa para um ensaio.",
        "",
    ]
    return "\n".join(linhas)


# ---------------------------------------------------------------- coleta (depende do sistema)

def _executar(comando: list[str]) -> str:
    try:
        return subprocess.run(comando, capture_output=True, encoding="utf-8", errors="replace",
                              timeout=30, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _memoria() -> int | None:
    if sys.platform == "win32":
        import ctypes

        class _Estado(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        estado = _Estado()
        estado.dwLength = ctypes.sizeof(_Estado)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):
            return int(estado.ullTotalPhys)
        return None
    try:
        return memoria_de_meminfo(Path("/proc/meminfo").read_text())
    except OSError:
        return None


def _processador() -> str:
    if sys.platform == "win32":
        try:
            import winreg

            chave = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                   r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return str(winreg.QueryValueEx(chave, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
    else:
        try:
            achado = processador_de_cpuinfo(Path("/proc/cpuinfo").read_text())
            if achado:
                return achado
        except OSError:
            pass
    return platform.processor() or "não identificado"


def _placas_video() -> list[tuple[str, int | None]]:
    if sys.platform != "win32":
        return []
    saida = _executar(["powershell", "-NoProfile", "-Command",
                       "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
                       "Get-CimInstance Win32_VideoController | "
                       "Select-Object Name, AdapterRAM | ConvertTo-Json"])
    try:
        return placas_de_json(saida)
    except (ValueError, json.JSONDecodeError):
        return []


def _telas_e_qt() -> tuple[list[Tela], str, str]:
    try:
        import PySide6
        from PySide6.QtCore import qVersion
        from PySide6.QtGui import QGuiApplication
    except ImportError:
        return [], "", ""
    app = QGuiApplication.instance() or QGuiApplication([])
    telas = []
    for tela in app.screens():
        tamanho = tela.size()
        escala = tela.devicePixelRatio()
        telas.append(Tela(round(tamanho.width() * escala), round(tamanho.height() * escala),
                          escala, tela.refreshRate()))
    return telas, qVersion(), PySide6.__version__


def coletar() -> Sistema:
    telas, qt, pyside = _telas_e_qt()
    return Sistema(
        sistema=f"{platform.system()} {platform.release()} ({platform.version()}, {platform.machine()})",
        processador=_processador(),
        nucleos_logicos=os.cpu_count() or 0,
        memoria_bytes=_memoria(),
        placas_video=_placas_video(),
        telas=telas,
        python=platform.python_version(),
        qt=qt,
        pyside=pyside,
    )


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--nome", required=True, help="nome da máquina no arquivo (ex.: predator-helios-300)")
    parser.add_argument("--saida", default=str(RAIZ / "docs" / "hardware"), help="pasta de saída")
    args = parser.parse_args(argv)
    try:
        arquivo = slug(args.nome)
    except ValueError as erro:
        parser.error(str(erro))
    destino = Path(args.saida) / f"{arquivo}.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(formatar(args.nome, coletar(), _dt.date.today()), encoding="utf-8")
    print(destino)
    return destino


if __name__ == "__main__":
    main()
