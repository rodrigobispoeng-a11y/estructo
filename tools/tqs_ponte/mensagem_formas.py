"""Por que a extração de fôrmas do TQS (FXEXTME) parou: o texto da mensagem, que o lote só mostra como «erro inesperado» (VI.11j).

Reprocessa só as fôrmas de um edifício EST-… já montado e, quando cada FXEXTME dele termina, lê da memória do processo as
frases de erro que ele preparou para a janela de mensagens do gerenciador (depurador do Windows, só leitura; como na D-1522).
Uso (Python do TQS, com psutil): python mensagem_formas.py EST-OBRAn-LIMPA2 [PASTA onde gravar todas as frases]
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as w
import os
import re
import sys
import threading
import time
from pathlib import Path

RAIZ = Path(r"C:\TQS")
FRASE = re.compile(rb"[\x20-\x7e\xa0-\xff]{12,400}")
FRASE_16 = re.compile(rb"(?:[\x20-\x7e\xa0-\xff]\x00){12,400}")
SINAIS = re.compile(r"erro|inv[aá]lid|n[aã]o (?:foi|pode|exist|encontr|tem|h[aá]|est|permit|conv)|menor (?:que|do)|maior (?:que|do)|m[ií]nim[oa] norm|"
                    r"m[aá]xim[oa] perm|sem apoio|indefinid|verifique|corrija|somente podem|imposs", re.I)
DEBUG_EXIT, DBG_CONTINUE, DBG_NOT_HANDLED = 5, 0x00010002, 0x80010001


class _Mem(ctypes.Structure):
    _fields_ = [("base", ctypes.c_void_p), ("aloc", ctypes.c_void_p), ("prot_aloc", w.DWORD), ("part", w.WORD),
                ("tam", ctypes.c_size_t), ("estado", w.DWORD), ("prot", w.DWORD), ("tipo", w.DWORD)]


class _Evento(ctypes.Structure):
    _fields_ = [("codigo", w.DWORD), ("pid", w.DWORD), ("tid", w.DWORD), ("dados", ctypes.c_byte * 164)]


def frases(k, proc) -> list[str]:
    achadas, end, info = {}, 0, _Mem()
    while k.VirtualQueryEx(proc, ctypes.c_void_p(end), ctypes.byref(info), ctypes.sizeof(info)):
        base = info.base or 0
        if info.estado == 0x1000 and info.tipo == 0x20000 and info.prot & 0x04 and info.tam < 64 << 20:   # privada, gravável
            buf, lidos = ctypes.create_string_buffer(info.tam), ctypes.c_size_t()
            if k.ReadProcessMemory(proc, ctypes.c_void_p(base), buf, info.tam, ctypes.byref(lidos)):
                bruto = buf.raw[:lidos.value]
                for m in FRASE.finditer(bruto):
                    achadas.setdefault(m.group().decode("cp1252", "replace").strip(), 0)
                for m in FRASE_16.finditer(bruto):
                    achadas.setdefault(m.group().decode("utf-16-le", "replace").strip(), 0)
        end = base + info.tam
        if end >= 0x7FFFFFFF0000:
            break
    return list(achadas)


def vigiar(pasta: str, parar: threading.Event) -> None:
    import psutil
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = w.HANDLE
    k.VirtualQueryEx.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
    k.VirtualQueryEx.restype = ctypes.c_size_t
    k.ReadProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
    vistos: set[int] = set()
    while not parar.is_set():
        for p in psutil.process_iter(["name"]):
            if (p.info["name"] or "").upper() != "FXEXTME.EXE" or p.pid in vistos:
                continue
            try:
                onde = p.cwd()
            except psutil.Error:
                continue
            vistos.add(p.pid)
            if not onde.upper().startswith(pasta.upper()):
                continue
            proc = k.OpenProcess(0x0410, False, p.pid)
            if not k.DebugActiveProcess(p.pid):
                print("sem acesso ao processo", ctypes.get_last_error(), flush=True)
                continue
            k.DebugSetProcessKillOnExit(False)
            ev = _Evento()
            while k.WaitForDebugEvent(ctypes.byref(ev), 120000):
                fim = ev.codigo == DEBUG_EXIT
                if fim:
                    codigo = ctypes.cast(ctypes.addressof(ev.dados) + 4, ctypes.POINTER(w.DWORD)).contents.value
                    print(f"== {Path(onde).name}: FXEXTME terminou com {codigo}", flush=True)
                    if codigo:
                        todas = frases(k, proc)
                        (Path(sys.argv[2] if len(sys.argv) > 2 else os.environ["TEMP"]) / f"{Path(onde).name}.frases.txt").write_text(
                            "\n".join(todas), encoding="utf-8")
                        for t in todas:
                            if SINAIS.search(t) and "\\" not in t:
                                print("  ", t[:400], flush=True)
                k.ContinueDebugEvent(ev.pid, ev.tid, DBG_NOT_HANDLED if ev.codigo == 1 and _segunda(ev) else DBG_CONTINUE)
                if fim:
                    break
            k.CloseHandle(proc)
        time.sleep(0.01)


def _segunda(ev) -> bool:
    """Exceção que não é o ponto de parada do próprio depurador vai de volta para o programa."""
    return ctypes.cast(ctypes.addressof(ev.dados) + 4, ctypes.POINTER(w.DWORD)).contents.value != 0x80000003


def main() -> int:
    nome = sys.argv[1]
    if not nome.startswith("EST-") or not (RAIZ / nome).is_dir():
        raise SystemExit("dê um edifício EST-… já montado")
    import montar_no_tqs as m
    _B, _M, X = m.importar_tqs()
    parar = threading.Event()
    t = threading.Thread(target=vigiar, args=(str(RAIZ / nome), parar), daemon=True)
    t.start()
    os.chdir(RAIZ / nome)
    with m._vigia(None):
        job = X.Job()
        job.EnterTask(X.TaskFolder(nome, X.TaskFolder.FOLDER_FRAMES))
        job.EnterTask(X.TaskGlobalProc(**{**dict.fromkeys(m.PROCESSAMENTO, 0), "floorPlan": 2}))
        job.Execute()
    parar.set()
    t.join(5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
