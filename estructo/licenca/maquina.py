"""Identificação deste computador para a licença: SHA-256 de um identificador estável (nunca o identificador cru).

Windows: MachineGuid do registro (HKLM\\SOFTWARE\\Microsoft\\Cryptography), criado na instalação do Windows e mantido
nas atualizações. Fora do Windows (testes, desenvolvimento): /etc/machine-id, ou o nome do computador e o MAC.
"""
from __future__ import annotations

import hashlib
import platform
import sys
import uuid
from pathlib import Path

SAL = "estructo-licenca-v1"


def _identificador() -> str:
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                                winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as chave:
                return str(winreg.QueryValueEx(chave, "MachineGuid")[0])
        except OSError:
            pass
    for arquivo in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            texto = Path(arquivo).read_text(encoding="ascii").strip()
            if texto:
                return texto
        except OSError:
            continue
    return f"{platform.node()}-{uuid.getnode():012x}"


def id_maquina(identificador: str | None = None) -> str:
    """64 caracteres hexadecimais; o site só vê este hash."""
    bruto = identificador if identificador is not None else _identificador()
    return hashlib.sha256(f"{SAL}:{bruto}".encode()).hexdigest()


def nome_maquina() -> str:
    return platform.node() or "Computador"
