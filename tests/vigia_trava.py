"""Vigia de teste preso (30/12/2026): encerra à força o processo do teste que passou do limite.

O `faulthandler_timeout` do pytest.ini (600 s) escreve a pilha e encerra o processo com `_exit`. Nos lentos da main
no notebook (Windows, 29 e 30/12/2026), dois processos do xdist pararam ao mesmo tempo esperando um processo filho
(o `ProcessPoolExecutor` do global e o visualizador da grelha). Depois da pilha escrita, a rodada não andou mais até
o limite de 210 min do job, sem «node down» do xdist: o `_exit` do faulthandler não encerrou o processo, ou os
filhos o seguraram.

Este vigia dispara 10 s antes do `faulthandler_timeout` (o mesmo limite, inclusive o `-o faulthandler_timeout=` da
rodada longa) e:
1. escreve no stderr o nome do teste, a pilha de todas as linhas e os processos python abertos na máquina, com a
   linha de comando (para achar a causa da trava);
2. mata os processos filhos do teste e o próprio processo com TerminateProcess (`taskkill /F /T` no Windows) ou
   SIGKILL, que não dependem do processo cooperar.
O xdist vê o processo cair («worker crashed»), põe a falha no nome do teste e segue com os outros.

Plugin do pytest: o tests/conftest.py traz os ganchos daqui. Só biblioteca padrão.
"""
from __future__ import annotations

import faulthandler
import multiprocessing
import os
import signal
import subprocess
import sys
import threading

import pytest

ANTES_DO_FAULTHANDLER_S = 10.0     # o vigia age antes da saída do faulthandler, que é a que trava
MINIMO_S = 5.0


def limite_do_vigia(faulthandler_timeout: float) -> float | None:
    """Segundos até o vigia agir, a partir do `faulthandler_timeout` (0 ou vazio: sem limite, sem vigia)."""
    if not faulthandler_timeout or faulthandler_timeout <= 0:
        return None
    return max(faulthandler_timeout - ANTES_DO_FAULTHANDLER_S, min(faulthandler_timeout, MINIMO_S))


def _saida(config) -> int:
    """O stderr de verdade: a cópia que o plugin faulthandler do pytest guarda antes da captura (fd 2 está capturado
    durante o teste e o que se escreve nele some com o processo)."""
    try:
        from _pytest.faulthandler import fault_handler_stderr_fd_key
        return config.stash[fault_handler_stderr_fd_key]
    except Exception:                  # noqa: BLE001 (outra versão do pytest: o fd 2 de sempre)
        return 2


def _escrever(fd: int, texto: str) -> None:
    dados = texto.encode("utf-8", "replace")
    try:
        os.write(fd, dados)
    except OSError:
        pass
    arquivo = os.environ.get("ESTRUCTO_VIGIA_ARQUIVO")   # cópia num arquivo (o teste do vigia; o xdist no Linux)
    if arquivo:
        with open(arquivo, "ab") as f:
            f.write(dados)


def processos_python() -> str:
    """Os processos python abertos na máquina, com pai, início e linha de comando."""
    if sys.platform == "win32":
        cmd = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
               ("Get-CimInstance Win32_Process -Filter \"name like 'python%'\" | "
                "Select-Object ProcessId,ParentProcessId,CreationDate,WorkingSetSize,CommandLine | "
                "Format-Table -AutoSize -Wrap | Out-String -Width 400")]
    else:
        cmd = ["ps", "-eo", "pid,ppid,etime,rss,args"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, errors="replace", check=False)
        linhas = r.stdout.splitlines()
        if sys.platform != "win32":
            linhas = linhas[:1] + [l for l in linhas[1:] if "python" in l]
        return "\n".join(linhas) + ("\n" + r.stderr if r.stderr.strip() else "")
    except Exception as erro:          # noqa: BLE001 (a lista é só diagnóstico: o vigia segue para o encerramento)
        return f"(lista dos processos falhou: {erro!r})"


def _encerrar_a_forca() -> None:
    for filho in multiprocessing.active_children():
        try:
            filho.kill()
        except Exception:              # noqa: BLE001,S110 (o filho já pode ter saído)
            pass
    if sys.platform == "win32":
        # /T leva junto os netos (os de fora do multiprocessing também); TerminateProcess não espera o processo
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(os.getpid())], capture_output=True, timeout=60, check=False)
    else:
        os.kill(os.getpid(), signal.SIGKILL)
    os._exit(1)                        # só se os de cima não encerraram


def disparar(nodeid: str, limite: float, fd: int = 2) -> None:
    _escrever(fd, f"\n\n===== VIGIA DE TESTE PRESO: {nodeid} passou de {limite:.0f} s (pid {os.getpid()}) =====\n")
    try:
        faulthandler.dump_traceback(file=fd, all_threads=True)
    except Exception:                  # noqa: BLE001,S110 (a pilha é só diagnóstico)
        pass
    arquivo = os.environ.get("ESTRUCTO_VIGIA_ARQUIVO")
    if arquivo:
        with open(arquivo, "a", encoding="utf-8") as f:
            faulthandler.dump_traceback(file=f, all_threads=True)
    _escrever(fd, "\n----- processos python na máquina -----\n" + processos_python() + "\n")
    _escrever(fd, "----- encerrando à força este processo e os filhos dele -----\n")
    _encerrar_a_forca()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    try:
        limite = limite_do_vigia(float(item.config.getini("faulthandler_timeout") or 0))
    except (ValueError, TypeError):
        limite = None
    relogio = None
    if limite is not None:
        relogio = threading.Timer(limite, disparar, args=(item.nodeid, limite, _saida(item.config)))
        relogio.daemon = True
        relogio.name = "vigia-de-teste-preso"
        relogio.start()
    try:
        yield
    finally:
        if relogio is not None:
            relogio.cancel()
