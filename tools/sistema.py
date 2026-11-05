"""Coleta os dados da máquina e grava docs/hardware/<maquina>.md (ROADMAP E.3).

O hardware de referência (PLANEJAMENTO, seção 13.5 / meta O3) é o notebook do Eng. Rodrigo
(Acer Predator Helios 300, RTX 3070 Laptop 8 GB, 16 GB de RAM, Windows 11). Este script
registra a configuração real da máquina em que as métricas de desempenho forem medidas.

Uso (na pasta do Estructo):
    python tools/sistema.py                    # grava docs/hardware/<maquina>.md
    python tools/sistema.py --stdout           # só mostra na tela
    python tools/sistema.py --saida outro.md   # grava em outro arquivo
    python tools/sistema.py --nome escritorio-01 --sem-qt

Alvo: Windows 11 (PowerShell 5.1 ou 7, Get-CimInstance; wmic como reserva). No Linux usa
/proc, /sys, lsblk e lspci. Nenhuma dependência obrigatória: PySide6 (monitores e versão do Qt)
e nvidia-smi (VRAM) são usados quando existem. Todo comando externo tem tempo-limite e, se
falhar, o campo sai como "não disponível".

Privacidade: o script não coleta nome de usuário, nome do computador, caminhos pessoais,
números de série, MAC nem IP. Por segurança, o texto final ainda passa por `sanitizar`, que
troca nome de usuário, nome do computador e pasta pessoal por marcadores e remove MACs.
"""
from __future__ import annotations

import argparse
import base64
import datetime as _dt
import getpass
import json
import os
import platform
import re
import shutil
import socket
import struct
import subprocess
import sys
import unicodedata
from importlib import metadata
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ND = "não disponível"
TEMPO_POWERSHELL = 45.0
TEMPO_COMANDO = 10.0
TEMPO_QT = 20.0

# Pacotes cujas versões interessam às medições (os que não existirem saem como "não instalado").
PACOTES = [
    ("PySide6", ("PySide6", "PySide6-Essentials")),
    ("shiboken6", ("shiboken6",)),
    ("numpy", ("numpy",)),
    ("scipy", ("scipy",)),
    ("ezdxf", ("ezdxf",)),
    ("pytest", ("pytest",)),
]

MODELOS_GENERICOS = {
    "", ND, "system product name", "to be filled by o.e.m.", "default string",
    "system manufacturer", "o.e.m.", "none", "not applicable", "not specified",
}

# Get-PhysicalDisk devolve números quando serializado em JSON.
TIPO_MIDIA = {"0": "não especificado", "3": "HDD", "4": "SSD", "5": "SCM"}
TIPO_BARRAMENTO = {
    "1": "SCSI", "2": "ATAPI", "3": "ATA", "6": "Fibre Channel", "7": "USB", "8": "RAID",
    "9": "iSCSI", "10": "SAS", "11": "SATA", "12": "SD", "13": "MMC", "15": "Virtual",
    "16": "Storage Spaces", "17": "NVMe",
}


# ---------------------------------------------------------------------------------------------
# Acesso ao sistema (pontos que os testes substituem)
# ---------------------------------------------------------------------------------------------

def _executar(args: list[str], tempo: float = TEMPO_COMANDO) -> str | None:
    """Roda um comando e devolve a saída padrão; None se não existir, falhar ou estourar o tempo."""
    opcoes = {}
    if os.name == "nt":
        opcoes["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              stdin=subprocess.DEVNULL, timeout=tempo, check=False, **opcoes)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    if proc.returncode != 0:
        return None
    return _decodificar(proc.stdout)


def _decodificar(dados: bytes) -> str:
    if dados.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in dados[:200]:
        return dados.decode("utf-16", errors="replace")
    for codificacao in ("utf-8", "cp1252"):
        try:
            return dados.decode(codificacao)
        except UnicodeDecodeError:
            continue
    return dados.decode("utf-8", errors="replace")


def _ler_texto(caminho: str) -> str | None:
    try:
        return Path(caminho).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _espaco_livre(pasta: Path) -> tuple[int, int] | None:
    """(total, livre) em bytes da unidade que contém `pasta`."""
    try:
        uso = shutil.disk_usage(pasta)
    except OSError:
        return None
    return uso.total, uso.free


def _versao_pacote(nomes: tuple[str, ...]) -> str | None:
    for nome in nomes:
        try:
            return metadata.version(nome)
        except metadata.PackageNotFoundError:
            continue
    return None


def _versao_qt() -> str | None:
    """Versão do Qt em execução (só importa QtCore; não abre janela)."""
    try:
        from PySide6 import QtCore  # noqa: PLC0415
    except Exception:  # noqa: BLE001 - sem Qt o script continua
        return None
    return QtCore.qVersion()


def _tokens_pessoais() -> dict[str, list[str]]:
    """Textos que identificam a pessoa ou a máquina e nunca podem ir para o relatório."""
    usuarios: set[str] = set()
    try:
        usuarios.add(getpass.getuser())
    except Exception:  # noqa: BLE001
        pass
    for variavel in ("USERNAME", "USER", "LOGNAME"):
        if os.environ.get(variavel):
            usuarios.add(os.environ[variavel])
    pastas = set()
    for variavel in ("USERPROFILE", "HOME"):
        if os.environ.get(variavel):
            pastas.add(os.environ[variavel])
    try:
        pastas.add(str(Path.home()))
    except RuntimeError:
        pass
    for pasta in list(pastas):
        nome = Path(pasta).name
        if nome:
            usuarios.add(nome)
    maquinas = {socket.gethostname()}
    if os.environ.get("COMPUTERNAME"):
        maquinas.add(os.environ["COMPUTERNAME"])
    return {
        "pastas": sorted(p for p in pastas if len(p) > 1),
        "usuarios": sorted(u for u in usuarios if u),
        "maquinas": sorted(m for m in maquinas if m),
    }


# ---------------------------------------------------------------------------------------------
# Sanitização
# ---------------------------------------------------------------------------------------------

_MAC = re.compile(r"\b[0-9A-Fa-f]{2}(?:[:-][0-9A-Fa-f]{2}){5}\b")


def sanitizar(texto: str, tokens: dict[str, list[str]] | None = None,
              preservar: str = "") -> str:
    """Remove dados pessoais do texto.

    `preservar` é o texto de fabricante/modelo: se o nome do computador aparece nele (ex.: o
    computador se chama "PREDATOR"), ele não é tratado como pessoal, para não apagar o modelo.
    """
    tokens = _tokens_pessoais() if tokens is None else tokens
    for pasta in sorted(tokens.get("pastas", []), key=len, reverse=True):
        for forma in {pasta, pasta.replace("\\", "/"), pasta.replace("/", "\\")}:
            texto = re.sub(re.escape(forma), "<pasta pessoal>", texto, flags=re.IGNORECASE)
    for maquina in sorted(tokens.get("maquinas", []), key=len, reverse=True):
        if preservar and maquina.lower() in preservar.lower():
            continue
        texto = _trocar_palavra(texto, maquina, "<computador>")
    for usuario in sorted(tokens.get("usuarios", []), key=len, reverse=True):
        texto = _trocar_palavra(texto, usuario, "<usuário>")
    return _MAC.sub("<MAC removido>", texto)


def _trocar_palavra(texto: str, palavra: str, marcador: str) -> str:
    """Troca `palavra` quando ela não está colada a letra ou dígito.

    "_", "-", ".", espaço etc. contam como separador: o usuário "rodrigo" é trocado em
    "rodrigo_turbo" e em "PC-RODRIGO", mas não em "rodrigoes".
    """
    if len(palavra) < 2:
        return texto
    padrao = r"(?<![^\W_])" + re.escape(palavra) + r"(?![^\W_])"
    return re.sub(padrao, marcador, texto, flags=re.IGNORECASE)


def nome_arquivo(fabricante: str, modelo: str) -> str:
    """Nome de arquivo a partir de fabricante e modelo (nunca do nome do computador)."""
    partes = []
    fab = (fabricante or "").strip()
    mod = (modelo or "").strip()
    if fab.lower() not in MODELOS_GENERICOS:
        partes.append(fab.split()[0] if fab else "")
    if mod.lower() not in MODELOS_GENERICOS:
        partes.append(mod)
    texto = " ".join(p for p in partes if p)
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")
    texto = re.sub(r"-{2,}", "-", texto)[:60].strip("-")
    return texto or "maquina"


# ---------------------------------------------------------------------------------------------
# Formatação
# ---------------------------------------------------------------------------------------------

def _num(valor) -> int | None:
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return int(valor)
    if isinstance(valor, list) and valor and all(isinstance(b, int) for b in valor):
        # REG_BINARY (algumas placas gravam qwMemorySize como bytes, little-endian)
        return int.from_bytes(bytes(b & 0xFF for b in valor), "little")
    texto = str(valor).strip()
    return int(texto) if texto.isdigit() else None


def _gib(n: int | None) -> str:
    if not n:
        return ND
    if n < 2**30:
        return f"{n / 2**20:.0f} MiB"
    return f"{n / 2**30:.1f} GiB".replace(".", ",")


def _lista(valor) -> list:
    if valor is None:
        return []
    if isinstance(valor, dict) and "value" in valor and "Count" in valor:
        valor = valor["value"]  # ConvertTo-Json do PowerShell 5.1 às vezes embrulha listas
    return valor if isinstance(valor, list) else [valor] if isinstance(valor, list) else [valor]


def _objeto(valor) -> dict:
    """Objeto JSON esperado; qualquer outro formato (texto, lista, número) vira vazio."""
    if isinstance(valor, list) and len(valor) == 1:
        valor = valor[0]
    return valor if isinstance(valor, dict) else {}


def _registros(valor) -> list[dict]:
    """Lista de objetos JSON; itens que não são objeto são descartados."""
    return [item for item in _lista(valor) if isinstance(item, dict)]


def _texto(valor) -> str:
    texto = "" if valor is None else str(valor).strip()
    return re.sub(r"\s+", " ", texto) or ND


# ---------------------------------------------------------------------------------------------
# Windows
# ---------------------------------------------------------------------------------------------

_SCRIPT_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'
Remove-TypeData System.Array -ErrorAction SilentlyContinue
$r = [ordered]@{}
$r.so = Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$r.versao_exibicao = $cv.DisplayVersion
$r.ubr = $cv.UBR
$r.sistema = Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, TotalPhysicalMemory
$r.cpu = @(Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed)
$r.memoria = @(Get-CimInstance Win32_PhysicalMemory | Select-Object Capacity, Speed, ConfiguredClockSpeed)
$r.gpu = @(Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM, DriverVersion, CurrentHorizontalResolution, CurrentVerticalResolution, CurrentRefreshRate)
$r.gpu_registro = @(Get-ItemProperty 'HKLM:\SYSTEM\ControlSet001\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0*' | Select-Object DriverDesc, @{n='Memoria';e={$_.'HardwareInformation.qwMemorySize'}})
$r.discos = @(Get-PhysicalDisk | Select-Object DeviceId, FriendlyName, @{n='MediaType';e={[string][int]$_.MediaType}}, @{n='BusType';e={[string][int]$_.BusType}}, Size)
$r.disco_projeto = (Get-Partition -DriveLetter '__LETRA__').DiskNumber
$r.energia = (powercfg /getactivescheme) -join ' '
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$r | ConvertTo-Json -Depth 4 -Compress
"""


def _powershell(script: str) -> str | None:
    codificado = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    for exe in ("powershell.exe", "pwsh.exe", "pwsh"):
        saida = _executar([exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                           "-EncodedCommand", codificado], TEMPO_POWERSHELL)
        if saida and saida.strip():
            return saida
    return None


def _wmic_lista(classe: list[str], campos: str) -> list[dict]:
    saida = _executar(["wmic", *classe, "get", campos, "/format:list"])
    if not saida:
        return []
    itens: list[dict] = []
    atual: dict = {}
    # wmic escrevendo em pipe termina as linhas com "\r\r\n"; splitlines() criaria linhas vazias
    # falsas entre "\r" e "\r\n" e quebraria cada campo num item. Só "\n" separa linhas, e só
    # linha realmente vazia separa itens.
    for linha in saida.replace("\r", "").split("\n"):
        linha = linha.strip().lstrip("\ufeff")
        if not linha:
            if atual:
                itens.append(atual)
                atual = {}
            continue
        if "=" in linha:
            chave, _, valor = linha.partition("=")
            atual[chave.strip()] = valor.strip()
    if atual:
        itens.append(atual)
    return itens


def _dados_windows(letra: str) -> dict:
    """Dados brutos do Windows: PowerShell (CIM) e, se falhar, wmic."""
    letra = letra if re.fullmatch(r"[A-Za-z]", letra or "") else "C"
    saida = _powershell(_SCRIPT_PS.replace("__LETRA__", letra.upper()))
    if saida:
        inicio = saida.find("{")
        try:
            dados = json.loads(saida[inicio:]) if inicio >= 0 else None
        except json.JSONDecodeError:
            dados = None
        if isinstance(dados, dict):
            dados["origem"] = "PowerShell (Get-CimInstance)"
            return dados
    so = _wmic_lista(["os"], "Caption,Version,BuildNumber,OSArchitecture")
    sistema = _wmic_lista(["computersystem"], "Manufacturer,Model,TotalPhysicalMemory")
    return {
        "origem": "wmic (reserva)" if (so or sistema) else ND,
        "so": so[0] if so else {},
        "sistema": sistema[0] if sistema else {},
        "cpu": _wmic_lista(["cpu"], "Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed"),
        "memoria": _wmic_lista(["memorychip"], "Capacity,Speed,ConfiguredClockSpeed"),
        "gpu": _wmic_lista(["path", "win32_videocontroller"],
                           "Name,AdapterRAM,DriverVersion,CurrentHorizontalResolution,"
                           "CurrentVerticalResolution,CurrentRefreshRate"),
        "discos": [],
    }


def _windows(pasta: Path) -> dict:
    unidade = re.match(r"([A-Za-z]):", str(pasta))
    letra = unidade.group(1) if unidade else "C"
    d = _dados_windows(letra)
    so = _objeto(d.get("so"))
    sis = _objeto(d.get("sistema"))
    nome_so = _texto(so.get("Caption")).replace("Microsoft ", "")
    detalhes = []
    if isinstance(d.get("versao_exibicao"), str) and d["versao_exibicao"].strip():
        detalhes.append(d["versao_exibicao"].strip())
    if so.get("BuildNumber"):
        ubr = _num(d.get("ubr"))
        build = str(so["BuildNumber"]) + (f".{ubr}" if ubr is not None else "")
        detalhes.append(f"build {build}")
    if so.get("OSArchitecture"):
        detalhes.append(str(so["OSArchitecture"]))
    sistema_op = nome_so + (f" ({', '.join(detalhes)})" if detalhes else "")

    cpus = []
    for c in _registros(d.get("cpu")):
        mhz = _num(c.get("MaxClockSpeed"))
        cpus.append({
            "modelo": _texto(c.get("Name")),
            "nucleos": _num(c.get("NumberOfCores")),
            "threads": _num(c.get("NumberOfLogicalProcessors")),
            "frequencia": f"{mhz / 1000:.2f} GHz (base informada pelo firmware)".replace(".", ",")
            if mhz else ND,
        })

    modulos = _registros(d.get("memoria"))
    instalada = sum(_num(m.get("Capacity")) or 0 for m in modulos)
    velocidades = sorted({_num(m.get("ConfiguredClockSpeed")) or _num(m.get("Speed"))
                          for m in modulos} - {None, 0})
    memoria = {
        "total": _gib(instalada or _num(sis.get("TotalPhysicalMemory"))),
        "utilizavel": _gib(_num(sis.get("TotalPhysicalMemory"))),
        "modulos": f"{len(modulos)} módulo(s)" + (
            f", {'/'.join(str(v) for v in velocidades)} MT/s" if velocidades else "")
        if modulos else ND,
    }

    vram_registro = {}
    for g in _registros(d.get("gpu_registro")):
        n = _num(g.get("Memoria"))
        if g.get("DriverDesc") and n:
            vram_registro[_texto(g["DriverDesc"])] = n
    gpus = []
    resolucoes = []
    for g in _registros(d.get("gpu")):
        nome = _texto(g.get("Name"))
        vram = vram_registro.get(nome) or _num(g.get("AdapterRAM"))
        gpus.append({"modelo": nome, "vram": _gib(vram),
                     "driver": _texto(g.get("DriverVersion"))})
        h, v = _num(g.get("CurrentHorizontalResolution")), _num(g.get("CurrentVerticalResolution"))
        if h and v:
            hz = _num(g.get("CurrentRefreshRate"))
            resolucoes.append(f"{h} x {v}" + (f" a {hz} Hz" if hz else "") + f" ({nome})")

    numero_projeto = _num(d.get("disco_projeto"))
    discos = []
    for k in _registros(d.get("discos")):
        tipo = TIPO_MIDIA.get(str(k.get("MediaType")), _texto(k.get("MediaType")))
        barramento = TIPO_BARRAMENTO.get(str(k.get("BusType")), _texto(k.get("BusType")))
        discos.append({
            "modelo": _texto(k.get("FriendlyName")),
            "tipo": f"{tipo}, {barramento}",
            "tamanho": _gib(_num(k.get("Size"))),
            "projeto": numero_projeto is not None and _num(k.get("DeviceId")) == numero_projeto,
        })

    energia = ND
    energia_bruta = d.get("energia")
    m = re.search(r"\(([^()]*)\)\s*$", energia_bruta) if isinstance(energia_bruta, str) else None
    if m:
        energia = m.group(1).strip()

    return {
        "fabricante": _texto(sis.get("Manufacturer")),
        "modelo": _texto(sis.get("Model")),
        "sistema_op": sistema_op,
        "origem": _texto(d.get("origem")),
        "cpus": cpus,
        "memoria": memoria,
        "gpus": gpus,
        "discos": discos,
        "unidade_projeto": f"{letra.upper()}:",
        "resolucoes_reserva": resolucoes,
        "energia": energia,
    }


# ---------------------------------------------------------------------------------------------
# Linux (não é a plataforma-alvo; só para o script não quebrar fora do Windows)
# ---------------------------------------------------------------------------------------------

def _linux(pasta: Path) -> dict:
    os_release = _ler_texto("/etc/os-release") or ""
    m = re.search(r'^PRETTY_NAME="?([^"\n]*)"?', os_release, flags=re.MULTILINE)
    sistema_op = f"{m.group(1) if m else 'Linux'} (kernel {platform.release()}, {platform.machine()})"

    cpuinfo = _ler_texto("/proc/cpuinfo") or ""
    blocos = [b for b in cpuinfo.split("\n\n") if b.strip()]
    modelo = ND
    pares = set()
    logicos = 0
    mhz_atual = None
    for bloco in blocos:
        campos = {}
        for linha in bloco.splitlines():
            if ":" in linha:
                chave, _, valor = linha.partition(":")
                campos[chave.strip()] = valor.strip()
        if "processor" not in campos:
            continue
        logicos += 1
        modelo = campos.get("model name", modelo)
        if "physical id" in campos and "core id" in campos:
            pares.add((campos["physical id"], campos["core id"]))
        if mhz_atual is None and campos.get("cpu MHz"):
            try:
                mhz_atual = float(campos["cpu MHz"])
            except ValueError:
                pass
    max_khz = _num((_ler_texto("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq") or "").strip())
    if max_khz:
        frequencia = f"{max_khz / 1e6:.2f} GHz (máxima)".replace(".", ",")
    elif mhz_atual:
        frequencia = f"{mhz_atual / 1000:.2f} GHz (no momento da coleta)".replace(".", ",")
    else:
        frequencia = ND
    cpus = [{"modelo": modelo, "nucleos": len(pares) or None, "threads": logicos or None,
             "frequencia": frequencia}]

    meminfo = _ler_texto("/proc/meminfo") or ""
    m = re.search(r"^MemTotal:\s+(\d+)\s+kB", meminfo, flags=re.MULTILINE)
    total = int(m.group(1)) * 1024 if m else None
    memoria = {"total": _gib(total), "utilizavel": _gib(total), "modulos": ND}

    gpus = []
    for linha in (_executar(["lspci"]) or "").splitlines():
        if re.search(r"VGA compatible|3D controller|Display controller", linha):
            nome = linha.split(": ", 1)[-1].strip()
            gpus.append({"modelo": _texto(nome), "vram": ND, "driver": ND})

    discos = []
    projeto = None
    origem = (_executar(["findmnt", "-n", "-o", "SOURCE", "-T", str(pasta)]) or "").strip()
    if origem.startswith("/dev/"):
        pai = (_executar(["lsblk", "-n", "-o", "PKNAME", origem]) or "").strip()
        projeto = pai or Path(origem).name
    lsblk = _executar(["lsblk", "-d", "-b", "-J", "-o", "NAME,TYPE,ROTA,SIZE,MODEL,TRAN"])
    try:
        dispositivos = json.loads(lsblk).get("blockdevices", []) if lsblk else []
    except (json.JSONDecodeError, AttributeError):
        dispositivos = []
    for k in dispositivos if isinstance(dispositivos, list) else []:
        if not isinstance(k, dict) or k.get("type") != "disk" or str(k.get("name", "")).startswith(("zram", "loop", "ram")) \
                or not _num(k.get("size")):
            continue
        rota = str(k.get("rota")).lower()
        tipo = "HDD" if rota in ("1", "true") else "SSD" if rota in ("0", "false") else ND
        barramento = (k.get("tran") or "").upper() or ND
        discos.append({"modelo": _texto(k.get("model")), "tipo": f"{tipo}, {barramento}",
                       "tamanho": _gib(_num(k.get("size"))),
                       "projeto": projeto is not None and k.get("name") == projeto})

    fabricante = _texto(_ler_texto("/sys/class/dmi/id/sys_vendor"))
    modelo_maquina = _texto(_ler_texto("/sys/class/dmi/id/product_name"))
    return {
        "fabricante": fabricante, "modelo": modelo_maquina, "sistema_op": sistema_op,
        "origem": "/proc, /sys, lspci, lsblk", "cpus": cpus, "memoria": memoria,
        "gpus": gpus, "discos": discos, "unidade_projeto": "sistema de arquivos do projeto",
        "resolucoes_reserva": [], "energia": ND,
    }


# ---------------------------------------------------------------------------------------------
# Comum
# ---------------------------------------------------------------------------------------------

def _nvidia_smi() -> list[dict]:
    saida = _executar(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                       "--format=csv,noheader,nounits"])
    gpus = []
    for linha in (saida or "").splitlines():
        partes = [p.strip() for p in linha.split(",")]
        if len(partes) >= 3 and partes[1].isdigit():
            gpus.append({"modelo": partes[0], "vram": _gib(int(partes[1]) * 2**20),
                         "driver": partes[2]})
    return gpus


_SCRIPT_QT = r"""
import json, sys
from PySide6.QtGui import QGuiApplication
app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
telas = []
for s in app.screens():
    g = s.geometry()
    dpr = s.devicePixelRatio()
    telas.append({"nome": s.model() or s.name(), "fabricante": s.manufacturer(),
                  "largura": g.width(), "altura": g.height(), "dpr": dpr,
                  "dpi": s.logicalDotsPerInch(), "hz": s.refreshRate(),
                  "principal": s is app.primaryScreen()})
print(json.dumps({"plataforma": app.platformName(), "telas": telas}))
"""


def _monitores_qt() -> dict:
    """Monitores via Qt num processo separado (se o Qt abortar, este script continua)."""
    if os.name != "nt" and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return {"erro": "sem sessão gráfica"}
    saida = _executar([sys.executable, "-c", _SCRIPT_QT], TEMPO_QT)
    if not saida:
        return {"erro": "PySide6 ausente ou sem acesso à tela"}
    try:
        dados = json.loads(saida.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        return {"erro": "resposta do Qt ilegível"}
    if dados.get("plataforma") in ("offscreen", "minimal"):
        return {"erro": f"Qt na plataforma {dados['plataforma']} (sem tela real)"}
    return dados


def coletar(pasta: Path | None = None, sem_qt: bool = False,
            sistema: str | None = None) -> dict:
    """Coleta tudo e devolve um dicionário já interpretado (sem dados pessoais)."""
    pasta = Path(pasta or RAIZ)
    sistema = sistema or platform.system()
    if sistema == "Windows":
        dados = _windows(pasta)
    elif sistema == "Linux":
        dados = _linux(pasta)
    else:
        dados = {"fabricante": ND, "modelo": ND, "sistema_op": f"{sistema} {platform.release()}",
                 "origem": ND, "cpus": [], "memoria": {"total": ND, "utilizavel": ND, "modulos": ND},
                 "gpus": [], "discos": [], "unidade_projeto": ND, "resolucoes_reserva": [],
                 "energia": ND}
    nvidia = _nvidia_smi()
    if nvidia:
        # nvidia-smi informa a VRAM real (Win32_VideoController trunca em 4 GiB).
        restantes = [g for g in dados["gpus"] if "nvidia" not in g["modelo"].lower()]
        dados["gpus"] = restantes + [dict(g, origem="nvidia-smi") for g in nvidia]
    espaco = _espaco_livre(pasta)
    dados["espaco"] = espaco
    dados["monitores"] = {"erro": "não coletado (--sem-qt)"} if sem_qt else _monitores_qt()
    dados["python"] = f"{platform.python_version()} ({platform.python_implementation()}, " \
                      f"{struct.calcsize('P') * 8} bits)"
    dados["pacotes"] = [(rotulo, _versao_pacote(nomes)) for rotulo, nomes in PACOTES]
    dados["qt"] = _versao_qt()
    dados["data"] = _dt.datetime.now().astimezone()
    return dados


def _celula(valor) -> str:
    texto = "" if valor == "" else _texto(valor)
    return texto.replace("|", "\\|")


def _tabela(cabecalho: list[str], linhas: list[list]) -> list[str]:
    saida = ["| " + " | ".join(cabecalho) + " |", "|" + "---|" * len(cabecalho)]
    saida += ["| " + " | ".join(_celula(c) for c in linha) + " |" for linha in linhas]
    return saida


def montar_markdown(d: dict) -> str:
    maquina = " ".join(p for p in (d["fabricante"], d["modelo"]) if p and p != ND) or ND
    data = d["data"]
    linhas = [
        f"# Hardware: {maquina}",
        "",
        f"Coletado em {data:%d/%m/%Y %H:%M} (UTC{data:%z}) por `tools/sistema.py` (ROADMAP E.3). "
        "Sem dados pessoais: nome de usuário, nome do computador, caminhos pessoais, números "
        "de série, MAC e IP não são coletados.",
        "",
        "## Sistema",
        "",
        *_tabela(["Item", "Valor"], [
            ["Fabricante e modelo", maquina],
            ["Sistema operacional", d["sistema_op"]],
            ["Plano de energia", d.get("energia", ND)],
            ["Fonte dos dados", d.get("origem", ND)],
        ]),
        "",
        "## Processador",
        "",
        *_tabela(["Modelo", "Núcleos", "Threads", "Frequência"],
                 [[c["modelo"], c["nucleos"], c["threads"], c["frequencia"]]
                  for c in d["cpus"]] or [[ND, ND, ND, ND]]),
        "",
        "## Memória",
        "",
        *_tabela(["Item", "Valor"], [
            ["RAM instalada", d["memoria"]["total"]],
            ["RAM visível ao sistema", d["memoria"]["utilizavel"]],
            ["Módulos", d["memoria"]["modulos"]],
        ]),
        "",
        "## Placa(s) de vídeo",
        "",
        *_tabela(["Modelo", "VRAM", "Driver"],
                 [[g["modelo"], g["vram"], g["driver"]] for g in d["gpus"]] or [[ND, ND, ND]]),
        "",
        "## Discos",
        "",
    ]
    if d.get("espaco"):
        total, livre = d["espaco"]
        linhas += [f"Unidade do projeto ({d['unidade_projeto']}): {_gib(livre)} livres de "
                   f"{_gib(total)}.", ""]
    else:
        linhas += [f"Unidade do projeto: espaço livre {ND}.", ""]
    linhas += _tabela(["Modelo", "Tipo", "Tamanho", "Contém o projeto"],
                      [[k["modelo"], k["tipo"], k["tamanho"], "sim" if k["projeto"] else ""]
                       for k in d["discos"]] or [[ND, ND, ND, ""]])
    linhas += ["", "## Monitores", ""]
    mon = d["monitores"]
    if mon.get("telas"):
        linhas += _tabela(
            ["Monitor", "Resolução lógica", "Escala", "Resolução física", "DPI lógico", "Hz",
             "Principal"],
            [[t.get("nome") or ND, f"{t['largura']} x {t['altura']}",
              f"{round(t['dpr'] * 100)} %",
              f"{round(t['largura'] * t['dpr'])} x {round(t['altura'] * t['dpr'])}",
              f"{t['dpi']:.0f}", f"{t['hz']:.0f}", "sim" if t.get("principal") else ""]
             for t in mon["telas"]])
        linhas.append("")
        linhas.append(f"Fonte: Qt ({mon.get('plataforma', ND)}).")
    else:
        linhas.append(f"Via Qt: {ND} ({mon.get('erro', ND)}).")
        if d.get("resolucoes_reserva"):
            linhas += ["", "Resolução informada pelo Windows (sem escala):", ""]
            linhas += [f"- {r}" for r in d["resolucoes_reserva"]]
    linhas += ["", "## Software", ""]
    linhas += _tabela(["Componente", "Versão"], [
        ["Python", d["python"]],
        ["Qt (em execução)", d.get("qt") or "não instalado"],
        *[[rotulo, versao or "não instalado"] for rotulo, versao in d["pacotes"]],
    ])
    linhas.append("")
    return "\n".join(linhas)


def gerar(pasta: Path | None = None, sem_qt: bool = False, sistema: str | None = None,
          tokens: dict[str, list[str]] | None = None) -> tuple[str, str]:
    """Devolve (nome_sugerido, markdown_sanitizado)."""
    d = coletar(pasta, sem_qt=sem_qt, sistema=sistema)
    modelo = f"{d['fabricante']} {d['modelo']}"
    tokens = _tokens_pessoais() if tokens is None else tokens
    texto = sanitizar(montar_markdown(d), tokens, preservar=modelo)
    nome = nome_arquivo(sanitizar(d["fabricante"], tokens, preservar=modelo),
                        sanitizar(d["modelo"], tokens, preservar=modelo))
    return nome, texto


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Registra o hardware desta máquina (ROADMAP E.3).")
    parser.add_argument("--saida", help="arquivo de saída (padrão: docs/hardware/<maquina>.md)")
    parser.add_argument("--stdout", action="store_true",
                        help="mostra na tela; sem --saida não grava arquivo")
    parser.add_argument("--nome", help="nome do arquivo em docs/hardware (sem .md)")
    parser.add_argument("--sem-qt", action="store_true", help="não consulta os monitores via Qt")
    parser.add_argument("--pasta", help="pasta cuja unidade é avaliada (padrão: a do projeto)")
    args = parser.parse_args(argv)

    nome, texto = gerar(Path(args.pasta) if args.pasta else None, sem_qt=args.sem_qt)
    if args.nome:
        nome = nome_arquivo("", args.nome)
    if args.stdout:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
        print(texto)
        if not args.saida:
            return 0
    destino = Path(args.saida) if args.saida else RAIZ / "docs" / "hardware" / f"{nome}.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8", newline="\n")
    print(f"Gravado: {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
