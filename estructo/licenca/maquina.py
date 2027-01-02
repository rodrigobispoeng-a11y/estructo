"""Identificação deste computador para a licença: SHA-256 de um identificador estável (nunca o identificador cru).

Windows: UUID da placa-mãe (SMBIOS, estrutura tipo 1), que continua o mesmo depois de formatar o computador: o teste de 15
dias vale uma vez por máquina (D-923). Placa sem UUID próprio: MachineGuid do registro
(HKLM\\SOFTWARE\\Microsoft\\Cryptography), criado na instalação do Windows. Fora do Windows (testes, desenvolvimento): /etc/machine-id, ou o nome do computador e o MAC.
"""
from __future__ import annotations

import hashlib
import platform
import sys
import uuid
from pathlib import Path

SAL = "estructo-licenca-v1"
# UUIDs de fábrica repetidos em muitas placas: não identificam o computador
UUID_GENERICOS = {"03000200-0400-0500-0006-000700080009", "12345678-1234-5678-90ab-cddeefaabbcc"}


def uuid_smbios(tabela: bytes) -> str | None:
    """UUID do sistema na tabela SMBIOS (DSP0134, 7.2: tipo 1, 16 bytes a partir do deslocamento 08h, com os três primeiros
    campos em little-endian). None se não houver, se for só zeros ou uns, ou se for um valor de fábrica repetido."""
    i = 0
    while i + 4 <= len(tabela):
        tipo, tamanho = tabela[i], tabela[i + 1]
        if tamanho < 4 or tipo == 127:
            return None
        if tipo == 1:
            bruto = tabela[i + 8:i + 24]
            if tamanho < 24 or len(bruto) < 16 or len(set(bruto)) == 1:
                return None
            texto = str(uuid.UUID(bytes_le=bruto))
            return None if texto in UUID_GENERICOS else texto
        fim = tabela.find(b"\0\0", i + tamanho)         # os textos da estrutura terminam em dois zeros
        if fim < 0:
            return None
        i = fim + 2
    return None


def _tabela_smbios() -> bytes:
    """GetSystemFirmwareTable («RSMB»): RawSMBIOSData, 8 bytes de cabeçalho e a tabela. Não pede administrador."""
    import ctypes
    ler = ctypes.windll.kernel32.GetSystemFirmwareTable
    provedor = 0x52534D42
    tamanho = ler(provedor, 0, None, 0)
    dados = ctypes.create_string_buffer(tamanho)
    lido = ler(provedor, 0, dados, tamanho)
    return dados.raw[8:lido]


def _identificador() -> str:
    if sys.platform == "win32":
        try:
            da_placa = uuid_smbios(_tabela_smbios())
            if da_placa:
                return da_placa
        except (OSError, AttributeError, ValueError):
            pass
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
