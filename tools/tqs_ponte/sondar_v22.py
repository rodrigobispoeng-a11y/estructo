"""Sonda SÓ DE LEITURA da instalação do TQS para a ida Estructo → TQS (T.11a).

Responde, sem carregar nenhuma DLL e sem gravar nada na pasta do TQS:

1. Quais funções que o pacote Python ``TQS`` (TQSBuild, TQSModel) chama existem nas DLLs da
   instalação (``NEDILIB.DLL``, ``ACESSOL.DLL``, ``FINTME.DLL``, ``EAGME.DLL``). Lê só a tabela de
   exportação do arquivo PE (formato público da Microsoft, «PE Format», seção «The .edata
   Section»); os nomes stdcall de 32 bits (``_NOME@N``) são normalizados para ``NOME``.
2. Se o ``TQS.EXE`` traz as opções de linha de comando que o ``TQSExec.Job`` usa
   (``-RLST`` e ``-CMD:``), procurando o texto em ASCII e em UTF-16.

Uso (qualquer Python 3, 32 ou 64 bits)::

    python sondar_v22.py C:\\TQSW\\EXEC [C:\\TQSW\\EXEC\\Python\\TQS] > sonda.txt

A saída é texto simples, para colar no ``docs/inventario/TQS-PONTE-PYTHON.md``.
"""
from __future__ import annotations

import os
import re
import struct
import sys

# DLL de cada «objeto» do pacote TQS (TQSBuild.Building, TQSModel.Model sem janela)
DLL_DO_OBJETO = {
    "m_edilib": "NEDILIB.DLL",
    "acessol": "ACESSOL.DLL",
    "m_eagme": "FINTME.DLL",  # TQSModel.Model(tqsjan=None) carrega FINTME; com janela, EAGME
}

OPCOES_TQS_EXE = ("-RLST", "-CMD:", "GERENCIADOR.DAT")


def normalizar(nome: str) -> str:
    """``_NOME@12`` → ``NOME`` (decoração stdcall de 32 bits); nomes puros ficam iguais."""
    m = re.fullmatch(r"_?([A-Za-z0-9_]+?)@\d+", nome)
    return m.group(1) if m else nome


def _rva_para_offset(secoes, rva: int) -> int:
    for va, vsize, raw_size, raw_ptr in secoes:
        if va <= rva < va + max(vsize, raw_size):
            return raw_ptr + (rva - va)
    raise ValueError(f"RVA {rva:#x} fora das seções")


def exportacoes(dados: bytes) -> set[str]:
    """Nomes exportados de um PE (32 ou 64 bits), já normalizados."""
    if dados[:2] != b"MZ":
        raise ValueError("não é um executável PE (sem MZ)")
    pe = struct.unpack_from("<I", dados, 0x3C)[0]
    if dados[pe:pe + 4] != b"PE\0\0":
        raise ValueError("assinatura PE ausente")
    coff = pe + 4
    n_secoes = struct.unpack_from("<H", dados, coff + 2)[0]
    tam_opcional = struct.unpack_from("<H", dados, coff + 16)[0]
    opcional = coff + 20
    magia = struct.unpack_from("<H", dados, opcional)[0]
    dir_dados = opcional + (96 if magia == 0x10B else 112)  # PE32 / PE32+
    rva_exp, tam_exp = struct.unpack_from("<II", dados, dir_dados)
    secoes = []
    tab = opcional + tam_opcional
    for i in range(n_secoes):
        vsize, va, raw_size, raw_ptr = struct.unpack_from("<IIII", dados, tab + 40 * i + 8)
        secoes.append((va, vsize, raw_size, raw_ptr))
    if rva_exp == 0 or tam_exp == 0:
        return set()
    exp = _rva_para_offset(secoes, rva_exp)
    n_nomes = struct.unpack_from("<I", dados, exp + 24)[0]
    end_nomes = _rva_para_offset(secoes, struct.unpack_from("<I", dados, exp + 32)[0])
    nomes = set()
    for i in range(n_nomes):
        o = _rva_para_offset(secoes, struct.unpack_from("<I", dados, end_nomes + 4 * i)[0])
        fim = dados.index(b"\0", o)
        nomes.add(normalizar(dados[o:fim].decode("latin-1")))
    return nomes


def chamadas_do_pacote(pasta_tqs: str) -> dict[str, dict[str, set[str]]]:
    """{dll: {função: {classes do pacote que a chamam}}} lido do código do pacote TQS."""
    resultado: dict[str, dict[str, set[str]]] = {}
    padrao = re.compile(r"\b(" + "|".join(DLL_DO_OBJETO) + r")\.([A-Z][A-Z0-9_]+)\s*\(")
    for arquivo in ("TQSBuild.py", "TQSModel.py"):
        caminho = os.path.join(pasta_tqs, arquivo)
        if not os.path.isfile(caminho):
            continue
        classe = "(módulo)"
        with open(caminho, encoding="latin-1") as f:
            for linha in f:
                m = re.match(r"class\s+(\w+)", linha)
                if m:
                    classe = f"{arquivo[:-3]}.{m.group(1)}"
                for obj, func in padrao.findall(linha):
                    dll = DLL_DO_OBJETO[obj]
                    resultado.setdefault(dll, {}).setdefault(func, set()).add(classe)
    return resultado


def opcoes_no_exe(dados: bytes) -> dict[str, bool]:
    achou = {}
    for opcao in OPCOES_TQS_EXE:
        ascii_ = opcao.encode("ascii")
        utf16 = opcao.encode("utf-16-le")
        achou[opcao] = any(x in dados or x.lower() in dados.lower() for x in (ascii_, utf16))
    return achou


def sondar(pasta_exec: str, pasta_tqs: str | None = None) -> str:
    pasta_tqs = pasta_tqs or os.path.join(pasta_exec, "Python", "TQS")
    linhas = [f"Sonda da ponte TQS (só leitura): {pasta_exec}"]
    chamadas = chamadas_do_pacote(pasta_tqs)
    if not chamadas:
        linhas.append(f"Pacote TQS não encontrado em {pasta_tqs}")
    for dll, funcoes in sorted(chamadas.items()):
        caminho = os.path.join(pasta_exec, dll)
        if not os.path.isfile(caminho):
            linhas.append(f"\n{dll}: AUSENTE na pasta")
            continue
        with open(caminho, "rb") as f:
            nomes = exportacoes(f.read())
        faltam = sorted(n for n in funcoes if n not in nomes)
        linhas.append(f"\n{dll}: {len(nomes)} exportações; o pacote usa {len(funcoes)}; "
                      f"faltam {len(faltam)}")
        for n in faltam:
            linhas.append(f"  FALTA {n:40s} {', '.join(sorted(funcoes[n]))}")
    exe = os.path.join(pasta_exec, "TQS.EXE")
    if os.path.isfile(exe):
        with open(exe, "rb") as f:
            achou = opcoes_no_exe(f.read())
        linhas.append("\nTQS.EXE: " + ", ".join(f"{k} {'sim' if v else 'NÃO'}" for k, v in achou.items()))
    else:
        linhas.append("\nTQS.EXE: AUSENTE na pasta")
    return "\n".join(linhas)


if __name__ == "__main__":  # pragma: no cover - uso na máquina do Eng. Rodrigo
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    print(sondar(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
