"""Registro do hardware de referência (E.3): funções puras de tools/sistema.py e a gravação."""
from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from pathlib import Path

import pytest

_CAMINHO = Path(__file__).resolve().parents[1] / "tools" / "sistema.py"
_spec = importlib.util.spec_from_file_location("sistema", _CAMINHO)
sistema = importlib.util.module_from_spec(_spec)
sys.modules["sistema"] = sistema  # dataclasses precisam achar o módulo
_spec.loader.exec_module(sistema)


def test_slug_tira_acento_e_espaco():
    assert sistema.slug("Predator Helios 300") == "predator-helios-300"
    assert sistema.slug("  Máquina do Escritório #2 ") == "maquina-do-escritorio-2"


def test_slug_vazio_recusa():
    with pytest.raises(ValueError):
        sistema.slug(" --- ")


def test_gb_em_gib_com_virgula():
    # Oráculo manual: 16 GiB = 16 × 1024³ = 17 179 869 184 bytes.
    assert sistema.gb(17_179_869_184) == "16,0 GB"
    # 15,8 GiB, como o Windows mostra num notebook de 16 GB com memória reservada:
    # 15,8 × 1024³ = 16 965 120 819,2 → 16 965 120 819 bytes.
    assert sistema.gb(16_965_120_819) == "15,8 GB"
    assert sistema.gb(None) == "não identificada"


def test_memoria_do_meminfo():
    texto = "MemTotal:       16303448 kB\nMemFree:         1234 kB\n"
    assert sistema.memoria_de_meminfo(texto) == 16303448 * 1024
    assert sistema.memoria_de_meminfo("sem o campo") is None


def test_processador_do_cpuinfo():
    texto = "processor\t: 0\nmodel name\t: Intel(R) Core(TM) i7-10750H CPU @ 2.60GHz\n"
    assert sistema.processador_de_cpuinfo(texto) == "Intel(R) Core(TM) i7-10750H CPU @ 2.60GHz"


def test_placas_do_wmi_uma_ou_varias_e_vram_saturada():
    um = '{"Name": "NVIDIA GeForce RTX 3070 Laptop GPU", "AdapterRAM": 4293918720}'
    assert sistema.placas_de_json(um) == [("NVIDIA GeForce RTX 3070 Laptop GPU", None)]
    duas = ('[{"Name": "Intel(R) UHD Graphics", "AdapterRAM": 1073741824},'
            ' {"Name": "NVIDIA GeForce RTX 3070 Laptop GPU", "AdapterRAM": 4293918720}]')
    assert sistema.placas_de_json(duas) == [("Intel(R) UHD Graphics", 1073741824),
                                            ("NVIDIA GeForce RTX 3070 Laptop GPU", None)]
    assert sistema.placas_de_json("") == []


def _exemplo() -> "sistema.Sistema":
    return sistema.Sistema(
        sistema="Windows 11 (10.0.22631, AMD64)",
        processador="Intel(R) Core(TM) i7-10750H CPU @ 2.60GHz",
        nucleos_logicos=12,
        memoria_bytes=17_179_869_184,
        placas_video=[("Intel(R) UHD Graphics", 1_073_741_824), ("NVIDIA GeForce RTX 3070 Laptop GPU", None)],
        telas=[sistema.Tela(1920, 1080, 1.25, 144.0)],
        python="3.13.1", qt="6.12.0", pyside="6.12.0",
    )


def test_formatar_tabela_completa():
    texto = sistema.formatar("Predator Helios 300", _exemplo(), dt.date(2026, 11, 8))
    assert texto.startswith("# Hardware de referência: Predator Helios 300\n")
    assert "Registrado em 08/11/2026" in texto
    for linha in [
        "| Sistema | Windows 11 (10.0.22631, AMD64) |",
        "| Processador | Intel(R) Core(TM) i7-10750H CPU @ 2.60GHz |",
        "| Núcleos lógicos | 12 |",
        "| Memória | 16,0 GB |",
        "| Placa de vídeo 1 | Intel(R) UHD Graphics (1,0 GB informados pelo WMI) |",
        "| Placa de vídeo 2 | NVIDIA GeForce RTX 3070 Laptop GPU |",
        "| Tela | 1920 × 1080 px, escala 125 %, 144 Hz |",
        "| Python | 3.13.1 |",
        "| Qt / PySide6 | 6.12.0 / 6.12.0 |",
    ]:
        assert linha in texto.splitlines()


def test_formatar_sem_placa_nem_tela():
    dados = _exemplo()
    dados.placas_video, dados.telas = [], []
    linhas = sistema.formatar("x", dados, dt.date(2026, 1, 2)).splitlines()
    assert "| Placa de vídeo | não identificada |" in linhas
    assert "| Tela | não identificada |" in linhas


def test_main_grava_no_arquivo_do_nome(tmp_path, monkeypatch):
    monkeypatch.setattr(sistema, "coletar", _exemplo)
    destino = sistema.main(["--nome", "Predator Helios 300", "--saida", str(tmp_path)])
    assert destino == tmp_path / "predator-helios-300.md"
    texto = destino.read_text(encoding="utf-8")
    assert "| Memória | 16,0 GB |" in texto


def test_coleta_real_nao_quebra(qapp):
    # qapp primeiro: a coleta reaproveita a QApplication do pytest-qt em vez de criar outra.
    dados = sistema.coletar()
    assert dados.nucleos_logicos >= 1
    assert dados.processador
    texto = sistema.formatar("teste", dados, dt.date.today())
    assert "| Núcleos lógicos |" in texto
    # Privacidade: nem o nome do computador nem o do usuário vão para o arquivo.
    import getpass
    import platform
    for pessoal in (platform.node(), getpass.getuser()):
        if len(pessoal) >= 3:
            assert pessoal not in texto


def test_main_nome_invalido_sai_com_mensagem(tmp_path):
    with pytest.raises(SystemExit):
        sistema.main(["--nome", "  ", "--saida", str(tmp_path)])
