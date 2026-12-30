"""Vigia de teste preso (30/12/2026): encerra à força o processo do teste que passou do limite.

O `faulthandler_timeout` do pytest.ini (600 s) escreve a pilha e encerra o processo com `_exit`. Nos lentos da main
no notebook (Windows, 29 e 30/12/2026), dois processos do xdist pararam ao mesmo tempo esperando um processo filho
(o `ProcessPoolExecutor` do global e o visualizador da grelha). Depois da pilha escrita, a rodada não andou mais até
o limite de 210 min do job, sem «node down» do xdist: o `_exit` do faulthandler não encerrou o processo, ou os
filhos o seguraram.

Este vigia dispara 10 s antes do `faulthandler_timeout` (o mesmo limite, inclusive o `-o faulthandler_timeout=` da
rodada longa) e:
1. escreve no stderr o nome do teste, a pilha de todas as linhas e os processos python abertos na máquina;
2. mata a árvore de processos do próprio teste (os filhos dele e os descendentes destes) e o próprio processo, com
   TerminateProcess no Windows ou SIGKILL no Linux, que não dependem do processo cooperar.
O xdist vê o processo cair («worker crashed»), põe a falha no nome do teste e segue com os outros.

O repositório é público e o log do Actions também: dos processos de fora da rodada saem só PID, pai, início e
memória; a linha de comando sai só para os desta rodada (o pytest que abriu o worker e os descendentes dele), com a
pasta do repositório e
a do usuário trocadas por <repo> e ~ e com valor de chave, senha ou token apagado. A árvore que se mata é montada
daqui, pelo pai E pela hora de início (um PID de pai reaproveitado no Windows não puxa outro programa).

Plugin do pytest: o tests/conftest.py traz o gancho daqui. Só biblioteca padrão.
"""
from __future__ import annotations

import faulthandler
import json
import multiprocessing
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ANTES_DO_FAULTHANDLER_S = 10.0     # o vigia age antes da saída do faulthandler, que é a que trava
MINIMO_S = 5.0
RAIZ = Path(__file__).resolve().parents[1]

_SEGREDO = re.compile(r"(?i)\b(token|key|chave|senha|password|passwd|pwd|secret|segredo)(\s*[=:]\s*|\s+)(\S+)")


def limite_do_vigia(faulthandler_timeout: float) -> float | None:
    """Segundos até o vigia agir, a partir do `faulthandler_timeout` (0 ou vazio: sem limite, sem vigia)."""
    if not faulthandler_timeout or faulthandler_timeout <= 0:
        return None
    return max(faulthandler_timeout - ANTES_DO_FAULTHANDLER_S, min(faulthandler_timeout, MINIMO_S))


# ----------------------------------------------------------------------------------------------- processos da máquina
def processos() -> list[dict]:
    """Todos os processos: pid, ppid, inicio (segundos, comparável entre eles), memoria (bytes), nome e cmd."""
    if sys.platform == "win32":
        ps = ("Get-CimInstance Win32_Process | ForEach-Object { [pscustomobject]@{ pid=$_.ProcessId; "
              "ppid=$_.ParentProcessId; inicio=$(if ($_.CreationDate) { $_.CreationDate.ToFileTimeUtc() } else { 0 }); "
              "memoria=$_.WorkingSetSize; nome=$_.Name; cmd=$_.CommandLine } } | ConvertTo-Json -Compress")
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps],
                           capture_output=True, text=True, timeout=60, errors="replace", check=False)
        dados = json.loads(r.stdout or "[]")
        dados = dados if isinstance(dados, list) else [dados]
        return [{"pid": int(d["pid"]), "ppid": int(d["ppid"] or 0), "inicio": float(d["inicio"] or 0) / 1e7,
                 "memoria": int(d["memoria"] or 0), "nome": d["nome"] or "", "cmd": d["cmd"] or ""} for d in dados]
    lista = []
    pagina = os.sysconf("SC_PAGE_SIZE")
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            stat = (p / "stat").read_text()
            campos = stat[stat.rindex(")") + 2:].split()
            cmd = (p / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace").strip()
            lista.append({"pid": int(p.name), "ppid": int(campos[1]), "inicio": float(campos[19]) / 100.0,
                          "memoria": int(campos[21]) * pagina, "nome": stat[stat.index("(") + 1:stat.rindex(")")],
                          "cmd": cmd})
        except (OSError, ValueError, IndexError):
            continue                   # processo que terminou no meio da leitura
    return lista


def descendentes(raizes: list[int], lista: list[dict]) -> list[int]:
    """PIDs dos descendentes de `raizes` (sem elas), pelo pai E pela hora de início: um filho começa depois do pai.
    No Windows o PID de um pai que terminou volta a ser usado, e um órfão antigo de outro programa apontaria para o
    processo novo; a hora de início o deixa de fora."""
    por_pid = {p["pid"]: p for p in lista}
    achados: list[int] = []
    fila = [r for r in raizes if r in por_pid]
    while fila:
        pai = por_pid[fila.pop()]
        for p in lista:
            if p["ppid"] == pai["pid"] and p["pid"] != pai["pid"] and p["inicio"] >= pai["inicio"] \
                    and p["pid"] not in achados and p["pid"] not in raizes:
                achados.append(p["pid"])
                fila.append(p["pid"])
    return achados


def _limpar_cmd(cmd: str) -> str:
    casa = os.path.expanduser("~")
    for pasta, troca in ((str(RAIZ), "<repo>"), (casa, "~")):
        if pasta and len(pasta) > 3:
            cmd = re.sub(re.escape(pasta), troca, cmd, flags=re.IGNORECASE)
    return _SEGREDO.sub(lambda m: m.group(1) + m.group(2) + "***", cmd)


def rodada_de(pid: int, lista: list[dict]) -> set[int]:
    """Os processos desta rodada: sobe de `pid` pelos pais python (o worker do xdist → o pytest que o abriu), sempre
    com o pai mais velho que o filho, e junta todos os descendentes do mais alto."""
    por_pid = {p["pid"]: p for p in lista}
    topo = por_pid.get(pid)
    if topo is None:
        return {pid}
    while True:
        pai = por_pid.get(topo["ppid"])
        if pai is None or pai["pid"] == topo["pid"] or "python" not in pai["nome"].lower() \
                or pai["inicio"] > topo["inicio"]:
            break
        topo = pai
    return {topo["pid"], *descendentes([topo["pid"]], lista)}


def _em_epoch(inicio: float) -> float:
    if sys.platform == "win32":
        return inicio - 11_644_473_600.0          # FILETIME (desde 1601) → época do Unix
    with open("/proc/stat", encoding="ascii") as f:      # Linux: segundos desde o boot → época do Unix
        boot = next(float(linha.split()[1]) for linha in f if linha.startswith("btime"))
    return boot + inicio


def relato_dos_processos(lista: list[dict], rodada: set[int] | None = None) -> str:
    """Os processos python: PID, pai, início e memória de todos; a linha de comando (limpa) só dos desta rodada
    (`rodada`, de `rodada_de`; sem ela, de nenhum)."""
    rodada = rodada or set()
    linhas = ["      PID     PAI  INÍCIO (UTC)          MEMÓRIA  LINHA DE COMANDO"]
    for p in sorted((p for p in lista if "python" in p["nome"].lower()), key=lambda p: p["pid"]):
        inicio = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(_em_epoch(p["inicio"]))) if p["inicio"] else "?"
        cmd = _limpar_cmd(p["cmd"]) if p["pid"] in rodada else "(fora desta rodada)"
        linhas.append(f"{p['pid']:>9} {p['ppid']:>7}  {inicio}  {p['memoria'] / 2**20:>7.0f} MB  {cmd}")
    return "\n".join(linhas)


# ------------------------------------------------------------------------------------------------------- o vigia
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


def _matar(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGKILL if sys.platform != "win32" else signal.SIGTERM)   # Windows: TerminateProcess
    except OSError:
        pass                           # já saiu


def _encerrar_a_forca(lista: list[dict] | None) -> None:
    """Mata os filhos do teste, os descendentes deles e o próprio processo. Nada fora dessa árvore."""
    alvos = [f.pid for f in multiprocessing.active_children() if f.pid]
    if lista is not None:
        alvos += descendentes([os.getpid()], lista)        # inclui os filhos que não são do multiprocessing
    for pid in dict.fromkeys(reversed(alvos)):             # netos antes dos filhos
        if pid != os.getpid():
            _matar(pid)
    _matar(os.getpid())
    os._exit(1)                        # só se o de cima não encerrou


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
    lista = None
    try:
        lista = processos()
        texto = relato_dos_processos(lista, rodada_de(os.getpid(), lista))
    except Exception as erro:          # noqa: BLE001 (a lista é só diagnóstico: o vigia segue para o encerramento)
        texto = f"(lista dos processos falhou: {type(erro).__name__})"
    _escrever(fd, "\n----- processos python na máquina -----\n" + texto + "\n")
    _escrever(fd, "----- encerrando à força este processo e os filhos dele -----\n")
    _encerrar_a_forca(lista)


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


if __name__ == "__main__":             # o passo do workflow antes dos lentos: só a lista, sem matar nada
    print(relato_dos_processos(processos()))
