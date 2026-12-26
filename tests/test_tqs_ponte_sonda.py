"""T.11a: sonda só de leitura da ponte Python do TQS (tools/tqs_ponte/sondar_v22.py).

Oráculo: PE sintético montado aqui, byte a byte, pelo formato público «PE Format» (Microsoft):
cabeçalho DOS com e_lfanew em 0x3C, cabeçalho COFF de 20 bytes, cabeçalho opcional PE32 com o
diretório de exportação na posição 96, uma seção .edata e a tabela de nomes. Nenhum arquivo do
TQS entra no teste.
"""
from __future__ import annotations

import importlib.util
import struct
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sondar_v22", RAIZ / "tools" / "tqs_ponte" / "sondar_v22.py")
sonda = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sonda)


def pe_sintetico(nomes: list[str], magia: int = 0x10B) -> bytes:
    """PE mínimo com uma seção (VA 0x1000, arquivo 0x200) que contém a tabela de exportação."""
    pe = 0x40
    tam_opcional = (96 if magia == 0x10B else 112) + 16 * 8
    tab_secoes = pe + 4 + 20 + tam_opcional
    raw, va = 0x200, 0x1000
    # conteúdo da seção: diretório (40 bytes), vetor de RVAs dos nomes, textos
    vetor = 40
    textos = vetor + 4 * len(nomes)
    corpo_nomes, rvas = b"", []
    for n in nomes:
        rvas.append(va + textos + len(corpo_nomes))
        corpo_nomes += n.encode("latin-1") + b"\0"
    diretorio = struct.pack("<IIHHIIIIIII", 0, 0, 0, 0, 0, 1, 0, len(nomes), 0, va + vetor, 0)
    secao = diretorio + struct.pack(f"<{len(nomes)}I", *rvas) + corpo_nomes
    dados = bytearray(raw + len(secao))
    dados[0:2] = b"MZ"
    struct.pack_into("<I", dados, 0x3C, pe)
    dados[pe:pe + 4] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", dados, pe + 4, 0x14C, 1, 0, 0, 0, tam_opcional, 0)
    opcional = pe + 24
    struct.pack_into("<H", dados, opcional, magia)
    struct.pack_into("<II", dados, opcional + (96 if magia == 0x10B else 112), va, len(secao))
    dados[tab_secoes:tab_secoes + 8] = b".edata\0\0"
    struct.pack_into("<IIII", dados, tab_secoes + 8, len(secao), va, len(secao), raw)
    dados[raw:] = secao
    return bytes(dados)


def test_normaliza_nomes_stdcall_de_32_bits():
    assert sonda.normalizar("_EDILIB_INICIAR@0") == "EDILIB_INICIAR"
    assert sonda.normalizar("_BASME_PILARES_CRIAR@20") == "BASME_PILARES_CRIAR"
    assert sonda.normalizar("INTME_ABRIRMODELOESP") == "INTME_ABRIRMODELOESP"


def test_le_a_tabela_de_exportacao_pe32_e_pe32_mais():
    nomes = ["_EDILIB_INICIAR@0", "_EDILIB_PLANTAS_CRIAR@4", "OUTRA"]
    for magia in (0x10B, 0x20B):
        assert sonda.exportacoes(pe_sintetico(nomes, magia)) == {
            "EDILIB_INICIAR", "EDILIB_PLANTAS_CRIAR", "OUTRA"}


def test_relatorio_aponta_funcao_ausente_e_classe_que_a_usa(tmp_path):
    exec_ = tmp_path / "EXEC"
    tqs = exec_ / "Python" / "TQS"
    tqs.mkdir(parents=True)
    (tqs / "TQSBuild.py").write_text(
        "class FloorsPlan ():\n"
        "    def Create (self):\n"
        "        self.m_building.m_edilib.EDILIB_PLANTAS_CRIAR (x)\n"
        "        self.m_building.m_edilib.EDILIB_PLANTAS_CRIAR_ACIMA (x)\n", encoding="latin-1")
    (tqs / "TQSModel.py").write_text(
        "class SMOCreate ():\n"
        "        self.m_model.m_eagme.BASME_PILARES_CRIAR (x)\n", encoding="latin-1")
    (exec_ / "NEDILIB.DLL").write_bytes(pe_sintetico(["_EDILIB_PLANTAS_CRIAR@4"]))
    (exec_ / "FINTME.DLL").write_bytes(pe_sintetico(["_BASME_PILARES_CRIAR@20"]))
    (exec_ / "TQS.EXE").write_bytes(b"MZ..." + "-RLST".encode("utf-16-le") + b"..-CMD:..")
    texto = sonda.sondar(str(exec_))
    assert "NEDILIB.DLL: 1 exportações; o pacote usa 2; faltam 1" in texto
    assert "FALTA EDILIB_PLANTAS_CRIAR_ACIMA" in texto and "TQSBuild.FloorsPlan" in texto
    assert "FINTME.DLL: 1 exportações; o pacote usa 1; faltam 0" in texto
    assert "-RLST sim, -CMD: sim, GERENCIADOR.DAT NÃO" in texto


def test_sonda_nao_grava_nada_na_pasta(tmp_path):
    exec_ = tmp_path / "EXEC"
    exec_.mkdir()
    antes = sorted(p.name for p in exec_.iterdir())
    sonda.sondar(str(exec_))
    assert sorted(p.name for p in exec_.iterdir()) == antes
