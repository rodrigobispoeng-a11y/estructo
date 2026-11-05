"""E.3: tools/sistema.py (registro do hardware de referência).

As coletas de Windows e Linux são simuladas com monkeypatch: os testes não dependem da máquina
em que rodam e conferem que nome de usuário, nome do computador, número de série e MAC nunca
aparecem no markdown.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]


def _carregar():
    spec = importlib.util.spec_from_file_location("tools_sistema", RAIZ / "tools" / "sistema.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


sistema = _carregar()

TOKENS = {
    "pastas": [r"C:\Users\fulano.silva", "/home/fulano"],
    "usuarios": ["fulano.silva", "fulano"],
    "maquinas": ["ESCRITORIO-FULANO"],
}

# Saída simulada do script PowerShell (Get-CimInstance). Inclui campos que o script não pede
# (número de série, MAC, usuário) para provar que não chegam ao relatório.
PS_PREDATOR = {
    "so": {"Caption": "Microsoft Windows 11 Pro", "Version": "10.0.22631",
           "BuildNumber": "22631", "OSArchitecture": "64 bits",
           "SerialNumber": "00330-80000-00000-AA123"},
    "versao_exibicao": "23H2",
    "ubr": 4317,
    "sistema": {"Manufacturer": "Acer", "Model": "Predator PH315-54",
                "TotalPhysicalMemory": 17_015_259_136, "UserName": r"ESCRITORIO-FULANO\fulano"},
    "cpu": [{"Name": "11th Gen Intel(R) Core(TM) i7-11800H @ 2.30GHz", "NumberOfCores": 8,
             "NumberOfLogicalProcessors": 16, "MaxClockSpeed": 2304,
             "ProcessorId": "BFEBFBFF000806D1"}],
    "memoria": [{"Capacity": 8_589_934_592, "Speed": 3200, "ConfiguredClockSpeed": 3200,
                 "SerialNumber": "MEMSERIAL01"},
                {"Capacity": 8_589_934_592, "Speed": 3200, "ConfiguredClockSpeed": 3200,
                 "SerialNumber": "MEMSERIAL02"}],
    "gpu": [{"Name": "Intel(R) UHD Graphics", "AdapterRAM": 1_073_741_824,
             "DriverVersion": "30.0.101.1191", "CurrentHorizontalResolution": 1920,
             "CurrentVerticalResolution": 1080, "CurrentRefreshRate": 144},
            {"Name": "NVIDIA GeForce RTX 3070 Laptop GPU", "AdapterRAM": 4_293_918_720,
             "DriverVersion": "31.0.15.3734"}],
    "gpu_registro": [{"DriverDesc": "NVIDIA GeForce RTX 3070 Laptop GPU",
                      "Memoria": 8_589_934_592},
                     {"DriverDesc": "Intel(R) UHD Graphics", "Memoria": None}],
    "discos": [{"DeviceId": "0", "FriendlyName": "SAMSUNG MZVL21T0HCLR-00BH1", "MediaType": "4",
                "BusType": "17", "Size": 1_024_209_543_168, "SerialNumber": "S6XXNA0R123456"},
               {"DeviceId": "1", "FriendlyName": "Pendrive de fulano", "MediaType": "0",
                "BusType": "7", "Size": 32_000_000_000}],
    "disco_projeto": 0,
    "energia": "GUID do Esquema de Energia: 381b4222-f694-41f0-9685-ff5bb260df2e  (Equilibrado)",
    "rede": {"MACAddress": "3C:52:82:AA:BB:CC"},
}


def _fixar_ambiente(monkeypatch, executar, textos=None):
    monkeypatch.setattr(sistema, "_executar", executar)
    monkeypatch.setattr(sistema, "_ler_texto", lambda caminho: (textos or {}).get(caminho))
    monkeypatch.setattr(sistema, "_espaco_livre", lambda pasta: (1_000_000_000_000, 400_000_000_000))
    monkeypatch.setattr(sistema, "_versao_qt", lambda: "6.12.0")
    monkeypatch.setattr(sistema, "_versao_pacote",
                        lambda nomes: {"PySide6-Essentials": "6.12.0"}.get(nomes[-1]))
    monkeypatch.setattr(sistema, "_tokens_pessoais", lambda: TOKENS)
    monkeypatch.setattr(sistema, "_monitores_qt", lambda: {
        "plataforma": "windows",
        "telas": [{"nome": "AUO B156HAN", "fabricante": "AUO", "largura": 1536, "altura": 864,
                   "dpr": 1.25, "dpi": 120.0, "hz": 144.0, "principal": True}]})


def _executar_windows(saida_ps):
    chamadas = []

    def executar(args, tempo=10.0):
        chamadas.append(list(args))
        if args[0] in ("powershell.exe", "pwsh.exe", "pwsh"):
            assert "-EncodedCommand" in args and "-NoProfile" in args
            assert tempo > 0
            return saida_ps
        if args[0] == "nvidia-smi":
            return "NVIDIA GeForce RTX 3070 Laptop GPU, 8192, 537.58\n"
        return None

    executar.chamadas = chamadas
    return executar


def test_windows_simulado_powershell(monkeypatch, tmp_path):
    executar = _executar_windows(json.dumps(PS_PREDATOR))
    _fixar_ambiente(monkeypatch, executar)
    nome, texto = sistema.gerar(Path("C:/Estructo"), sistema="Windows", tokens=TOKENS)

    assert nome == "acer-predator-ph315-54"
    assert texto.startswith("# Hardware: Acer Predator PH315-54\n")
    assert "Windows 11 Pro (23H2, build 22631.4317, 64 bits)" in texto
    assert "| 11th Gen Intel(R) Core(TM) i7-11800H @ 2.30GHz | 8 | 16 | 2,30 GHz" in texto
    assert "| RAM instalada | 16,0 GiB |" in texto
    assert "2 módulo(s), 3200 MT/s" in texto
    # VRAM real pelo nvidia-smi (AdapterRAM trunca em 4 GiB); Intel pelo WMI
    assert "| NVIDIA GeForce RTX 3070 Laptop GPU | 8,0 GiB | 537.58 |" in texto
    assert "| Intel(R) UHD Graphics | 1,0 GiB |" in texto
    assert "| SAMSUNG MZVL21T0HCLR-00BH1 | SSD, NVMe | 953,9 GiB | sim |" in texto
    assert "Unidade do projeto (C:): 372,5 GiB livres de 931,3 GiB." in texto
    assert "| Plano de energia | Equilibrado |" in texto
    assert "| AUO B156HAN | 1536 x 864 | 125 % | 1920 x 1080 | 120 | 144 | sim |" in texto
    assert "| PySide6 | 6.12.0 |" in texto and "| numpy | não instalado |" in texto
    # a letra da unidade do projeto vai para o Get-Partition
    import base64
    script = base64.b64decode(executar.chamadas[0][-1]).decode("utf-16-le")
    assert "Get-Partition -DriveLetter 'C'" in script
    assert "SerialNumber" not in script and "MACAddress" not in script and "UserName" not in script


def test_windows_vram_pelo_registro_sem_nvidia_smi(monkeypatch):
    ps = json.dumps(PS_PREDATOR)

    def executar(args, tempo=10.0):
        return ps if args[0] == "powershell.exe" else None

    _fixar_ambiente(monkeypatch, executar)
    _, texto = sistema.gerar(Path("D:/x"), sistema="Windows", tokens=TOKENS)
    assert "| NVIDIA GeForce RTX 3070 Laptop GPU | 8,0 GiB | 31.0.15.3734 |" in texto
    assert "Unidade do projeto (D:)" in texto


def _wmic_pipe(*itens: dict[str, str]) -> bytes:
    """Forma REAL do `wmic ... get ... /format:list` escrevendo em pipe: linhas terminadas em
    "\\r\\r\\n", duas linhas vazias antes de cada item e duas no fim, texto ANSI."""
    corpo = b""
    for item in itens:
        corpo += b"\r\r\n\r\r\n"
        corpo += b"".join(f"{k}={v}".encode("cp1252") + b"\r\r\n" for k, v in item.items())
    return corpo + b"\r\r\n\r\r\n"


def _wmic_arquivo(*itens: dict[str, str]) -> bytes:
    """Saída do wmic redirecionada para arquivo: UTF-16 LE com BOM e "\\r\\n"."""
    texto = "".join("\r\n\r\n" + "".join(f"{k}={v}\r\n" for k, v in item.items())
                    for item in itens) + "\r\n\r\n"
    return b"\xff\xfe" + texto.encode("utf-16-le")


WMIC = {
    "os": [{"BuildNumber": "22631", "Caption": "Microsoft Windows 11 Home",
            "OSArchitecture": "64 bits", "Version": "10.0.22631"}],
    "computersystem": [{"Manufacturer": "Acer", "Model": "Predator PH315-54",
                        "TotalPhysicalMemory": "17015259136"}],
    "cpu": [{"MaxClockSpeed": "2304", "Name": "Intel Core i7", "NumberOfCores": "8",
             "NumberOfLogicalProcessors": "16"}],
    "memorychip": [{"Capacity": "8589934592", "ConfiguredClockSpeed": "3200", "Speed": "3200"},
                   {"Capacity": "8589934592", "ConfiguredClockSpeed": "3200", "Speed": "3200"}],
    "path": [{"AdapterRAM": "4293918720", "CurrentHorizontalResolution": "",
              "CurrentRefreshRate": "", "CurrentVerticalResolution": "",
              "DriverVersion": "1.0", "Name": "GPU X"}],
}


@pytest.mark.parametrize("forma", [_wmic_pipe, _wmic_arquivo], ids=["pipe-crcrlf", "utf16-bom"])
def test_wmic_lista_forma_real(monkeypatch, forma):
    bruto = forma(*WMIC["memorychip"])
    monkeypatch.setattr(sistema, "_executar",
                        lambda args, tempo=10.0: sistema._decodificar(bruto))
    itens = sistema._wmic_lista(["memorychip"], "Capacity,Speed,ConfiguredClockSpeed")
    assert itens == WMIC["memorychip"]


@pytest.mark.parametrize("forma", [_wmic_pipe, _wmic_arquivo], ids=["pipe-crcrlf", "utf16-bom"])
def test_windows_reserva_wmic(monkeypatch, forma):
    def executar(args, tempo=10.0):
        if args[0] == "wmic":
            return sistema._decodificar(forma(*WMIC[args[1]]))
        return None  # PowerShell e nvidia-smi ausentes

    _fixar_ambiente(monkeypatch, executar)
    nome, texto = sistema.gerar(Path("C:/x"), sistema="Windows", tokens=TOKENS)
    assert nome == "acer-predator-ph315-54"
    assert texto.startswith("# Hardware: Acer Predator PH315-54\n")
    assert "Windows 11 Home (build 22631, 64 bits)" in texto
    assert "| wmic (reserva) |" in texto
    assert "| Intel Core i7 | 8 | 16 | 2,30 GHz" in texto
    assert texto.count("| Intel Core i7 |") == 1
    assert "| GPU X | 4,0 GiB | 1.0 |" in texto
    assert "| RAM instalada | 16,0 GiB |" in texto
    assert "2 módulo(s), 3200 MT/s" in texto


def test_windows_sem_nada_nao_quebra(monkeypatch):
    _fixar_ambiente(monkeypatch, lambda args, tempo=10.0: None)
    monkeypatch.setattr(sistema, "_monitores_qt", lambda: {"erro": "PySide6 ausente"})
    monkeypatch.setattr(sistema, "_versao_qt", lambda: None)
    nome, texto = sistema.gerar(Path("C:/x"), sistema="Windows", tokens=TOKENS)
    assert nome == "maquina"
    assert "Via Qt: não disponível (PySide6 ausente)." in texto
    assert "| Qt (em execução) | não instalado |" in texto


def test_windows_resolucao_reserva_sem_qt(monkeypatch):
    _fixar_ambiente(monkeypatch, _executar_windows(json.dumps(PS_PREDATOR)))
    _, texto = sistema.gerar(Path("C:/x"), sem_qt=True, sistema="Windows", tokens=TOKENS)
    assert "Via Qt: não disponível (não coletado (--sem-qt))." in texto
    assert "- 1920 x 1080 a 144 Hz (Intel(R) UHD Graphics)" in texto


CPUINFO = "".join(
    f"processor\t: {i}\nmodel name\t: AMD Ryzen 7 5800H with Radeon Graphics\n"
    f"physical id\t: 0\ncore id\t\t: {i // 2}\ncpu MHz\t\t: 1397.000\n\n" for i in range(16))


def test_linux_simulado(monkeypatch):
    textos = {
        "/etc/os-release": 'NAME="Ubuntu"\nPRETTY_NAME="Ubuntu 24.04.1 LTS"\n',
        "/proc/cpuinfo": CPUINFO,
        "/proc/meminfo": "MemTotal:       16303428 kB\nMemFree: 1 kB\n",
        "/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq": "4463000\n",
        "/sys/class/dmi/id/sys_vendor": "LENOVO\n",
        "/sys/class/dmi/id/product_name": "To be filled by O.E.M.\n",
    }
    lsblk = json.dumps({"blockdevices": [
        {"name": "loop0", "type": "loop", "rota": False, "size": 1000, "model": None, "tran": None},
        {"name": "zram0", "type": "disk", "rota": False, "size": 0, "model": None, "tran": None},
        {"name": "nvme0n1", "type": "disk", "rota": False, "size": 512_110_190_592,
         "model": "WD PC SN730", "tran": "nvme"},
        {"name": "sda", "type": "disk", "rota": True, "size": 1_000_204_886_016,
         "model": "ST1000LM035", "tran": "sata"}]})

    def executar(args, tempo=10.0):
        if args[0] == "lspci":
            return ("00:02.0 VGA compatible controller: Intel Corporation Device 9a60\n"
                    "01:00.0 3D controller: NVIDIA Corporation GA104M [GeForce RTX 3070 Mobile]\n"
                    "00:1f.6 Ethernet controller: Intel Corporation Ethernet 3c:52:82:aa:bb:cc\n")
        if args[0] == "findmnt":
            return "/dev/nvme0n1p2\n"
        if args[0] == "lsblk" and "PKNAME" in args:
            return "nvme0n1\n"
        if args[0] == "lsblk":
            return lsblk
        return None

    _fixar_ambiente(monkeypatch, executar, textos)
    nome, texto = sistema.gerar(Path("/home/fulano/estructo"), sistema="Linux", tokens=TOKENS)
    assert nome == "lenovo"
    assert "Ubuntu 24.04.1 LTS (kernel" in texto
    assert "| AMD Ryzen 7 5800H with Radeon Graphics | 8 | 16 | 4,46 GHz (máxima) |" in texto
    assert "| RAM instalada | 15,5 GiB |" in texto
    assert "| Intel Corporation Device 9a60 | não disponível |" in texto
    assert "GeForce RTX 3070 Mobile" in texto
    assert "Ethernet" not in texto
    assert "| WD PC SN730 | SSD, NVME | 476,9 GiB | sim |" in texto
    assert "| ST1000LM035 | HDD, SATA | 931,5 GiB |  |" in texto
    assert "loop0" not in texto and "zram" not in texto


def test_linux_sem_proc_nao_quebra(monkeypatch):
    _fixar_ambiente(monkeypatch, lambda args, tempo=10.0: None, {})
    monkeypatch.setattr(sistema, "_espaco_livre", lambda pasta: None)
    nome, texto = sistema.gerar(Path("/x"), sistema="Linux", tokens=TOKENS)
    assert nome == "maquina"
    assert "| não disponível | não disponível | não disponível | não disponível |" in texto
    assert "Unidade do projeto: espaço livre não disponível." in texto


# --- sanitização ------------------------------------------------------------------------------

def test_sanitizar_remove_usuario_pasta_computador_e_mac():
    texto = (r"C:\Users\fulano.silva\OneDrive\Estructo | /home/fulano/estructo | "
             "conta FULANO.SILVA | ESCRITORIO-FULANO | 3C:52:82:AA:BB:CC | 3c-52-82-aa-bb-cc")
    limpo = sistema.sanitizar(texto, TOKENS)
    for proibido in ("fulano", "FULANO", "ESCRITORIO", "3C:52", "3c-52"):
        assert proibido not in limpo
    assert "<pasta pessoal>" in limpo and "<usuário>" in limpo and "<computador>" in limpo
    assert "<MAC removido>" in limpo


def test_sanitizar_sublinhado_e_hifen_sao_separadores():
    tokens = {"pastas": [], "usuarios": ["rodrigo"], "maquinas": ["PC-RODRIGO"]}
    limpo = sistema.sanitizar("conta rodrigo_turbo, pasta Rodrigo.Backup, PC-RODRIGO, "
                              "rede RODRIGO-5G, rodrigoes", tokens)
    assert limpo == ("conta <usuário>_turbo, pasta <usuário>.Backup, <computador>, "
                     "rede <usuário>-5G, rodrigoes")


def test_sanitizar_so_palavra_inteira_e_preserva_modelo():
    tokens = {"pastas": [], "usuarios": ["ana"], "maquinas": ["PREDATOR"]}
    # "ana" dentro de "Banana" não é o usuário; versões com pontos não viram MAC
    assert sistema.sanitizar("Banana 31.0.15.3734", tokens) == "Banana 31.0.15.3734"
    # computador chamado como o modelo: o modelo não é apagado
    assert sistema.sanitizar("Acer Predator PH315-54", tokens,
                             preservar="Acer Predator PH315-54") == "Acer Predator PH315-54"
    assert sistema.sanitizar("PREDATOR", tokens) == "<computador>"


def test_relatorio_sem_dados_pessoais(monkeypatch):
    dados = json.loads(json.dumps(PS_PREDATOR))
    dados["discos"][1]["FriendlyName"] = "Pendrive de fulano.silva"
    _fixar_ambiente(monkeypatch, _executar_windows(json.dumps(dados)))
    _, texto = sistema.gerar(Path(r"C:\Users\fulano.silva\Estructo"), sistema="Windows",
                             tokens=TOKENS)
    for proibido in ("fulano", "ESCRITORIO-FULANO", "S6XXNA0R123456", "MEMSERIAL",
                     "00330-80000", "BFEBFBFF", "3C:52:82", "UserName", "SerialNumber"):
        assert proibido.lower() not in texto.lower(), proibido
    assert "Pendrive de <usuário>" in texto


@pytest.mark.parametrize("fabricante, modelo, esperado", [
    ("Acer", "Predator PH315-54", "acer-predator-ph315-54"),
    ("ASUSTeK COMPUTER INC.", "ROG Strix G15", "asustek-rog-strix-g15"),
    ("System manufacturer", "System Product Name", "maquina"),
    ("Dell Inc.", "não disponível", "dell"),
    ("", "Estação Ção/01", "estacao-cao-01"),
])
def test_nome_arquivo(fabricante, modelo, esperado):
    assert sistema.nome_arquivo(fabricante, modelo) == esperado


# --- formato --------------------------------------------------------------------------------

def test_formato_markdown(monkeypatch):
    _fixar_ambiente(monkeypatch, _executar_windows(json.dumps(PS_PREDATOR)))
    _, texto = sistema.gerar(Path("C:/x"), sistema="Windows", tokens=TOKENS)
    secoes = re.findall(r"^## (.+)$", texto, flags=re.MULTILINE)
    assert secoes == ["Sistema", "Processador", "Memória", "Placa(s) de vídeo", "Discos",
                      "Monitores", "Software"]
    assert re.search(r"^Coletado em \d{2}/\d{2}/\d{4} \d{2}:\d{2} \(UTC[+-]\d{4}\)", texto,
                     flags=re.MULTILINE)
    assert texto.endswith("\n") and "\r" not in texto
    # cada tabela: todas as linhas com o mesmo número de colunas do cabeçalho
    blocos = re.findall(r"((?:^\|.*\|$\n?)+)", texto, flags=re.MULTILINE)
    assert len(blocos) == 7
    for bloco in blocos:
        linhas = bloco.strip().splitlines()
        assert re.fullmatch(r"\|(?:---\|)+", linhas[1])
        colunas = {len(re.split(r"(?<!\\)\|", linha)) for linha in linhas}
        assert len(colunas) == 1, bloco


def test_celula_escapa_barra_vertical():
    assert sistema._celula("A | B") == r"A \| B"
    assert sistema._celula("") == ""
    assert sistema._celula(None) == "não disponível"


# --- linha de comando ---------------------------------------------------------------------

@pytest.fixture
def cli(monkeypatch, tmp_path):
    _fixar_ambiente(monkeypatch, _executar_windows(json.dumps(PS_PREDATOR)))
    monkeypatch.setattr(sistema.platform, "system", lambda: "Windows")
    monkeypatch.setattr(sistema, "RAIZ", tmp_path)
    return tmp_path


def test_cli_padrao_grava_em_docs_hardware(cli, capsys):
    assert sistema.main(["--pasta", "C:/x"]) == 0
    arquivo = cli / "docs" / "hardware" / "acer-predator-ph315-54.md"
    assert arquivo.read_text(encoding="utf-8").startswith("# Hardware: Acer Predator PH315-54")
    assert b"\r\n" not in arquivo.read_bytes()


def test_cli_saida_e_nome(cli):
    destino = cli / "outro" / "maquina.md"
    sistema.main(["--saida", str(destino), "--pasta", "C:/x"])
    assert destino.exists()
    sistema.main(["--nome", "Escritório 01", "--pasta", "C:/x"])
    assert (cli / "docs" / "hardware" / "escritorio-01.md").exists()


def test_cli_stdout_nao_grava(cli, capsys):
    sistema.main(["--stdout", "--pasta", "C:/x"])
    assert "# Hardware: Acer Predator PH315-54" in capsys.readouterr().out
    assert not (cli / "docs").exists()


def test_cli_sem_qt_nao_chama_qt(cli, monkeypatch):
    def proibido():
        raise AssertionError("Qt consultado com --sem-qt")
    monkeypatch.setattr(sistema, "_monitores_qt", proibido)
    sistema.main(["--stdout", "--sem-qt", "--pasta", "C:/x"])


# --- execução real (sem simulação) ------------------------------------------------------------

def test_executar_tempo_limite_e_comando_inexistente():
    assert sistema._executar([sys.executable, "-c", "import time; time.sleep(5)"], 0.3) is None
    assert sistema._executar(["comando-que-nao-existe-estructo"]) is None
    assert sistema._executar([sys.executable, "-c", "raise SystemExit(3)"]) is None
    assert sistema._executar([sys.executable, "-c", "print('olá')"]).strip() == "olá"


def test_decodificar_utf16_do_wmic():
    assert sistema._decodificar("Name=CPU\r\n".encode("utf-16")) == "Name=CPU\r\n"
    assert sistema._decodificar("Ção".encode("cp1252")) == "Ção"


def test_coleta_real_desta_maquina_nao_quebra(tmp_path):
    """Roda de verdade na plataforma atual (sem Qt) e confere que nada pessoal vazou."""
    nome, texto = sistema.gerar(tmp_path, sem_qt=True)
    assert re.fullmatch(r"[a-z0-9-]+", nome)
    assert texto.startswith("# Hardware: ")
    tokens = sistema._tokens_pessoais()
    for pasta in tokens["pastas"]:
        assert pasta not in texto
    modelo = texto.splitlines()[0].removeprefix("# Hardware: ")
    for grupo in ("usuarios", "maquinas"):
        for token in tokens[grupo]:
            if len(token) < 2 or (grupo == "maquinas" and token.lower() in modelo.lower()):
                continue  # mesma regra de sanitizar(): o modelo da máquina é preservado
            padrao = r"(?<![^\W_])" + re.escape(token) + r"(?![^\W_])"
            assert not re.search(padrao, texto, flags=re.IGNORECASE), (grupo, token)


def test_lista_embrulhada_pelo_powershell_51(monkeypatch):
    dados = json.loads(json.dumps(PS_PREDATOR))
    dados["cpu"] = {"value": dados["cpu"], "Count": 1}
    dados["gpu"] = dados["gpu"][1]  # um único objeto em vez de lista
    _fixar_ambiente(monkeypatch, _executar_windows(json.dumps(dados)))
    _, texto = sistema.gerar(Path("C:/x"), sistema="Windows", tokens=TOKENS)
    assert "| 11th Gen Intel(R) Core(TM) i7-11800H @ 2.30GHz | 8 | 16 |" in texto
    assert "RTX 3070" in texto


@pytest.mark.parametrize("estrago", [
    {"so": "Windows 11", "sistema": ["Acer", "Predator"], "cpu": "i7", "memoria": [1, 2],
     "gpu": 42, "gpu_registro": "x", "discos": [None, "SSD"], "disco_projeto": "zero",
     "energia": ["Alto", "desempenho"], "versao_exibicao": {"a": 1}, "ubr": "abc",
     "origem": None},
    {"so": None, "sistema": None, "cpu": None, "memoria": None, "gpu": None, "discos": None},
    {},
])
def test_windows_formato_inesperado_do_powershell(monkeypatch, estrago):
    _fixar_ambiente(monkeypatch, _executar_windows(json.dumps(estrago)))
    nome, texto = sistema.gerar(Path("C:/x"), sistema="Windows", tokens=TOKENS)
    assert nome == "maquina"
    assert texto.startswith("# Hardware: não disponível")
    # nvidia-smi simulado continua aparecendo
    assert "| NVIDIA GeForce RTX 3070 Laptop GPU | 8,0 GiB | 537.58 |" in texto


@pytest.mark.parametrize("saida", ['"texto solto"', "[1, 2, 3]", "não é json {", "null"])
def test_windows_powershell_nao_objeto_cai_no_wmic(monkeypatch, saida):
    def executar(args, tempo=10.0):
        if args[0] == "powershell.exe":
            return saida
        if args[0] == "wmic":
            return sistema._decodificar(_wmic_pipe(*WMIC[args[1]]))
        return None

    _fixar_ambiente(monkeypatch, executar)
    nome, texto = sistema.gerar(Path("C:/x"), sistema="Windows", tokens=TOKENS)
    assert nome == "acer-predator-ph315-54"
    assert "| wmic (reserva) |" in texto
