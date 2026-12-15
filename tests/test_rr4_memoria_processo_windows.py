"""RR.4 (15/12/2026): o Emitir caía no Windows ao ler a memória do processo (EM.16) com «ctypes.ArgumentError:
argument 1: OverflowError: int too long to convert» (registro do notebook do Eng. Rodrigo, obra do Ronaldo).

Oráculo: a memória residente deste processo é positiva e menor que a da máquina, também depois de o `ctypes.windll`
compartilhado ter o GetCurrentProcess com restype HANDLE (o estado que derrubava a chamada)."""
from __future__ import annotations

import sys

import pytest

from estructo import processos_trabalho as pt


@pytest.mark.skipif(sys.platform != "win32", reason="chamada do Windows (psapi)")
def test_memoria_do_processo_no_windows_com_windll_alterado():
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    antes = k32.GetCurrentProcess.restype
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    try:
        mb = pt.memoria_deste_processo_mb()
    finally:
        k32.GetCurrentProcess.restype = antes
    assert mb is not None and 1.0 < mb < 1024 * 1024


def test_memoria_do_processo_e_um_numero():
    mb = pt.memoria_deste_processo_mb()
    assert mb is not None and mb > 1.0
