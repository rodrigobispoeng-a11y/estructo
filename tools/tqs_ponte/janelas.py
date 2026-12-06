"""PB.2b: nenhuma janela de erro do TQS fica aberta nas rodadas em segundo plano (pedido do Eng. Rodrigo, 05/12/2026).

Na rodada PB.2 (edifício com fundações) o FCARPIL e o PESPLER abriram caixas «arquivo não encontrado» no meio do
lote e ficaram esperando um clique. `VigiaDeJanelas` olha, a cada meio segundo, as CAIXAS DE MENSAGEM (MessageBox do
Windows: classe «#32770» com o texto no controle 0xFFFF e só textos e botões) dos programas do TQS iniciados depois
dela, ou da própria API do TQS dentro do Python da ponte; copia o título e os textos para o registro e fecha a caixa
(WM_CLOSE, o mesmo que o «OK»/«Cancelar» dela; se ela continuar, o botão padrão). O programa segue ou para, e o erro
aparece no ERROS.TXT e no registro, sem janela na tela.

Não fecha: janela de progresso, diálogo com campos (Salvar como, propriedades) nem nada de um TQS aberto pelo usuário
antes da rodada. Hipótese a conferir na rodada (D-1116): as caixas de erro do lote são MessageBox comuns.

Segundo plano (regra do Eng. Rodrigo, 05/12/2026, para TODAS as rodadas no TQS): as outras janelas de topo do lote
são minimizadas sem roubar o foco; primeiro plano (`segundo_plano=False`) só quando a rodada precisa controlar a tela.

Qualquer frente usa pela linha de comando, em volta do seu próprio script de rodada:
    python janelas.py [--registro ARQ] [--primeiro-plano] -- python minha_rodada.py ...
(devolve o código de saída do comando; as caixas fechadas vão para ARQ e para a saída).

Só Windows (ctypes, sem dependência nova); fora dele a vigia não faz nada. As regras (`e_caixa_de_mensagem`,
`e_do_lote`, `linha_do_registro`) são puras e testadas sem o TQS; as chamadas ao Windows não têm teste aqui.
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

CLASSE_DIALOGO = "#32770"
ID_TEXTO_MENSAGEM = 0xFFFF          # o controle de texto de toda MessageBox
CLASSES_DA_MENSAGEM = {"STATIC", "BUTTON"}
PASTA_TQS = "TQSW"                  # C:\TQSW\EXEC\...: todos os programas do TQS


def e_caixa_de_mensagem(classe: str, visivel: bool, filhos: list[tuple[str, int, str]]) -> bool:
    """MessageBox: diálogo visível com o texto no controle 0xFFFF e só textos e botões (janela de progresso tem barra;
    diálogo de arquivo tem campos)."""
    if not visivel or classe != CLASSE_DIALOGO or not filhos:
        return False
    if any(c.upper() not in CLASSES_DA_MENSAGEM for c, _, _ in filhos):
        return False
    return any(c.upper() == "STATIC" and i == ID_TEXTO_MENSAGEM for c, i, _ in filhos)


LANCADORES = ("PYTHON", "PYTHONW", "PY", "POWERSHELL", "PWSH", "CMD", "BASH", "NODE", "CLAUDE")


def e_do_lote(exe: str, pid: int, pid_proprio: int, criado_em: float, inicio: float,
              pais: dict[int, tuple[int, str]] | None = None) -> bool:
    """Do lote: a própria ponte (a API do TQS roda no Python dela) ou um programa do TQS (pela pasta do executável)
    iniciado por ela.

    Com a árvore de processos (`pais`: pid → (pid do pai, nome do executável)): descendente desta vigia é do lote; um
    programa do TQS que descende de OUTRO script (Python, PowerShell, cmd… vivo e que não é esta vigia) é de outra
    rodada que processa ao mesmo tempo e fica de fora (achado da frente CT-D4, 05/12/2026: 14 caixas fechadas, só 4 da
    rodada). Sem a árvore, ou sem lançador vivo no caminho (o TQS solta o gerenciador e o pai termina), vale o programa
    do TQS iniciado depois da vigia; um TQS que o usuário já tinha aberto fica de fora."""
    if pid == pid_proprio:
        return True
    partes = [p.upper() for p in Path(exe.replace("\\", "/")).parts]
    if PASTA_TQS not in partes:
        return False
    if pais:
        # a árvore inteira até a raiz: a vigia de fora (`janelas.py -- python montar…`) tem o script dela no meio do
        # caminho; parar no primeiro lançador deixava a caixa do PESPLER da rodada EST-PB6D na tela (06/12/2026)
        vistos, atual, outro = set(), pid, False
        while atual in pais and atual not in vistos:
            vistos.add(atual)
            atual = pais[atual][0]
            if atual == pid_proprio:
                return True
            if atual in pais and Path(pais[atual][1]).stem.upper() in LANCADORES:
                outro = True
        if outro:
            return False                        # lote de outro script
    return criado_em >= inicio - 1.0


def aviso_sem_janelas(minimizadas: int, segundo_plano: bool, tqs_novas: int = 1) -> str:
    """06/12/2026: a vigia passou o dia sem reconhecer o lote e só se via no «0 janela(s) minimizada(s)». Lote do TQS
    em segundo plano sempre tem janela a minimizar (o gerenciador): zero, com janela de programa do TQS aberta depois
    do início (`tqs_novas`), é sinal de vigia cega; sem janela nova do TQS (só leitura pela API) não avisa."""
    if segundo_plano and minimizadas == 0 and tqs_novas > 0:
        return ("AVISO: a vigia não minimizou nenhuma janela; se o comando processou no TQS, ela não reconheceu o lote "
                "e as caixas de erro podem ter ficado na tela")
    return ""


def linha_do_registro(exe: str, titulo: str, textos: list[str], quando: str) -> str:
    """«hh:mm:ss PROGRAMA.EXE | título | texto; texto» (uma linha por caixa fechada)."""
    prog = Path(exe.replace("\\", "/")).name.upper() or "?"
    corpo = "; ".join(" ".join(t.split()) for t in textos if t and t.strip())
    return f"{quando} {prog} | {titulo.strip()} | {corpo}"


class VigiaDeJanelas:
    """Contexto: `with VigiaDeJanelas(registro) as vigia: job.Execute()`; `vigia.fechadas` = linhas do registro.
    Nunca derruba quem a usa: erro do Windows na varredura é ignorado.

    Segundo plano (regra do Eng. Rodrigo, 05/12/2026: rodadas no TQS em segundo plano; primeiro plano só quando é
    preciso controlar a tela): cada janela de topo do lote que aparece (gerenciador, NGERCRIT, PortMix, EAG, editor)
    é minimizada UMA vez sem ativar (SW_SHOWMINNOACTIVE); se a pessoa a abrir de novo, fica aberta."""

    def __init__(self, registro: Path | None = None, intervalo: float = 0.5, segundo_plano: bool = True):
        self.registro = Path(registro) if registro else None
        self.segundo_plano = segundo_plano      # minimiza as janelas do lote sem tirar o foco (regra de 05/12)
        self.minimizadas: list[str] = []
        self._minimizadas: set[int] = set()
        self.intervalo = intervalo
        self.fechadas: list[str] = []
        self.inicio = time.time()
        self._parar = threading.Event()
        self._fio: threading.Thread | None = None
        self._vistas: set[int] = set()
        self._tqs_novas: set[int] = set()       # janelas de programas do TQS iniciados depois da vigia

    def __enter__(self):
        self.inicio = time.time()
        try:
            if self.registro and self.registro.is_file():
                self.registro.unlink()          # o registro é só desta rodada
        except OSError:
            pass
        if sys.platform == "win32":
            self._fio = threading.Thread(target=self._rodar, name="vigia-janelas-tqs", daemon=True)
            self._fio.start()
        return self

    def __exit__(self, *exc):
        self._parar.set()
        if self._fio:
            self._fio.join(timeout=5)
            if not self._fio.is_alive():
                self._varrer_sem_erro()         # a última caixa, aberta entre a varredura e o fim
        return False

    def _rodar(self):
        """Varredura a cada `intervalo` e, 06/12/2026 (caixas na tela do Eng. Rodrigo), um gancho de eventos do Windows
        (`SetWinEventHook`, EVENT_OBJECT_SHOW, fora de contexto): a varredura roda no instante em que uma janela
        aparece, e a caixa do lote é escondida antes de fechada. Sem o gancho, só a varredura."""
        gancho = _gancho_sem_erro(self._varrer_sem_erro)
        try:
            proxima = time.monotonic() + self.intervalo
            while not self._parar.wait(0.02 if gancho else self.intervalo):
                if gancho:
                    try:
                        gancho.despachar()
                    except Exception:           # noqa: BLE001 — gancho com defeito: segue só a varredura
                        gancho.soltar()
                        gancho = None
                        continue
                    if time.monotonic() < proxima:
                        continue
                    proxima = time.monotonic() + self.intervalo
                self._varrer_sem_erro()
        finally:
            if gancho:
                gancho.soltar()

    def _varrer_sem_erro(self):
        try:
            self.varrer()
        except Exception:                       # noqa: BLE001 — a vigia nunca derruba o lote
            pass

    def varrer(self) -> list[str]:
        """Fecha as caixas de mensagem do lote e minimiza as outras janelas dele; devolve as linhas novas do registro."""
        if sys.platform != "win32":
            return []
        import os
        novas = []
        pais = _pais_sem_erro()
        for hwnd, classe, exe, visivel, pid, criado_em, titulo, filhos, minimizada in _janelas():
            if PASTA_TQS in exe.upper().replace("/", "\\").split("\\") and criado_em >= self.inicio - 1.0:
                self._tqs_novas.add(hwnd)
            if not e_do_lote(exe, pid, os.getpid(), criado_em, self.inicio, pais):
                continue
            if e_caixa_de_mensagem(classe, visivel, filhos):
                if hwnd in self._vistas:        # caixa sem «Cancelar» ignora o WM_CLOSE: aperta o botão padrão
                    _apertar_ok(hwnd)
                    continue
                self._vistas.add(hwnd)
                linha = linha_do_registro(exe, titulo, [t for _, _, t in filhos], time.strftime("%H:%M:%S"))
                novas.append(linha)
                _esconder(hwnd)                 # some da tela já; o WM_CLOSE a fecha
                _fechar(hwnd)
            elif self.segundo_plano and a_minimizar(classe, visivel, minimizada, titulo) \
                    and hwnd not in self._minimizadas:
                self._minimizadas.add(hwnd)
                self.minimizadas.append(linha_do_registro(exe, titulo, [], time.strftime("%H:%M:%S")))
                _minimizar(hwnd)
        if novas:
            self.fechadas.extend(novas)
            for linha in novas:
                print(f"janela do TQS fechada: {linha}")
            if self.registro:
                with self.registro.open("a", encoding="utf-8") as f:
                    f.write("".join(f"{x}\n" for x in novas))
        return novas


def a_minimizar(classe: str, visivel: bool, minimizada: bool, titulo: str) -> bool:
    """Janela de topo do lote a minimizar: visível, ainda não minimizada, com título (as sem título são auxiliares) e
    que não é diálogo (diálogo com campos fica como está; caixa de mensagem é fechada)."""
    return visivel and not minimizada and bool(titulo.strip()) and classe != CLASSE_DIALOGO


# --- Windows (ctypes) ------------------------------------------------------------------------------------------------

_API = None


def _api():
    """user32/kernel32 com as assinaturas declaradas (HWND e HANDLE de 64 bits sem truncar)."""
    global _API
    if _API is None:
        import ctypes
        from ctypes import wintypes as w
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        PROC = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        for f, args, res in (
                (u32.EnumWindows, [PROC, w.LPARAM], w.BOOL),
                (u32.EnumChildWindows, [w.HWND, PROC, w.LPARAM], w.BOOL),
                (u32.GetWindowTextLengthW, [w.HWND], ctypes.c_int),
                (u32.GetWindowTextW, [w.HWND, w.LPWSTR, ctypes.c_int], ctypes.c_int),
                (u32.GetClassNameW, [w.HWND, w.LPWSTR, ctypes.c_int], ctypes.c_int),
                (u32.GetDlgCtrlID, [w.HWND], ctypes.c_int),
                (u32.GetWindowThreadProcessId, [w.HWND, ctypes.POINTER(w.DWORD)], w.DWORD),
                (u32.IsWindowVisible, [w.HWND], w.BOOL),
                (u32.IsIconic, [w.HWND], w.BOOL),
                (u32.GetWindow, [w.HWND, w.UINT], w.HWND),
                (k32.CreateToolhelp32Snapshot, [w.DWORD, w.DWORD], w.HANDLE),
                (k32.Process32FirstW, [w.HANDLE, ctypes.c_void_p], w.BOOL),
                (k32.Process32NextW, [w.HANDLE, ctypes.c_void_p], w.BOOL),
                (u32.ShowWindow, [w.HWND, ctypes.c_int], w.BOOL),
                (u32.PostMessageW, [w.HWND, w.UINT, w.WPARAM, w.LPARAM], w.BOOL),
                (k32.OpenProcess, [w.DWORD, w.BOOL, w.DWORD], w.HANDLE),
                (k32.QueryFullProcessImageNameW, [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)], w.BOOL),
                (k32.GetProcessTimes, [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4, w.BOOL),
                (k32.CloseHandle, [w.HANDLE], w.BOOL)):
            f.argtypes, f.restype = args, res
        _API = (ctypes, w, u32, k32, PROC)
    return _API


def _janelas():
    """(hwnd, classe, exe, visível, pid, início do processo em segundos epoch, título, filhos (classe, id, texto; só
    dos diálogos), minimizada) das janelas de topo visíveis."""
    ctypes, w, u32, k32, PROC = _api()

    def texto(h):
        n = u32.GetWindowTextLengthW(h)
        buf = ctypes.create_unicode_buffer(n + 1)
        u32.GetWindowTextW(h, buf, n + 1)
        return buf.value

    def classe(h):
        buf = ctypes.create_unicode_buffer(256)
        u32.GetClassNameW(h, buf, 256)
        return buf.value

    def processo(pid):
        h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return "", 0.0
        try:
            buf = ctypes.create_unicode_buffer(1024)
            n = w.DWORD(1024)
            exe = buf.value if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
            t = [w.FILETIME() for _ in range(4)]
            criado = 0.0
            if k32.GetProcessTimes(h, *(ctypes.byref(x) for x in t)):
                ft = (t[0].dwHighDateTime << 32) | t[0].dwLowDateTime     # 100 ns desde 1601
                criado = ft / 1e7 - 11644473600.0
            return exe, criado
        finally:
            k32.CloseHandle(h)

    processos: dict[int, tuple[str, float]] = {}       # pid → (executável, início), só nesta varredura
    topo = []
    cb_topo = PROC(lambda h, _: topo.append(h) or True)
    u32.EnumWindows(cb_topo, 0)
    saida = []
    for h in topo:
        if not u32.IsWindowVisible(h):
            continue
        pid = w.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value not in processos:
            processos[pid.value] = processo(pid.value)
        exe, criado = processos[pid.value]
        cls = classe(h)
        if cls != CLASSE_DIALOGO and u32.GetWindow(h, 4):     # GW_OWNER: janela com dona segue a dona
            continue
        filhos = []
        if cls == CLASSE_DIALOGO:
            cb = PROC(lambda f, _: filhos.append((classe(f), u32.GetDlgCtrlID(f) & 0xFFFF, texto(f))) or True)
            u32.EnumChildWindows(h, cb, 0)
        saida.append((h, cls, exe, True, pid.value, criado, texto(h), filhos, bool(u32.IsIconic(h))))
    return saida


def _pais_sem_erro() -> dict[int, tuple[int, str]] | None:
    try:
        return _pais()
    except Exception:                           # noqa: BLE001 — sem a árvore, vale o filtro pelo horário
        return None


def _pais() -> dict[int, tuple[int, str]]:
    """pid → (pid do pai, nome do executável) de todos os processos vivos (Toolhelp32)."""
    ctypes, w, u32, k32, PROC = _api()

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", w.DWORD), ("cntUsage", w.DWORD), ("th32ProcessID", w.DWORD),
                    ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", w.DWORD), ("cntThreads", w.DWORD),
                    ("th32ParentProcessID", w.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", w.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    snap = k32.CreateToolhelp32Snapshot(0x2, 0)          # TH32CS_SNAPPROCESS
    if not snap or snap == w.HANDLE(-1).value:
        raise OSError("sem a lista de processos")
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        pais = {}
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            pais[e.th32ProcessID] = (e.th32ParentProcessID, e.szExeFile)
            ok = k32.Process32NextW(snap, ctypes.byref(e))
        return pais
    finally:
        k32.CloseHandle(snap)


class _Gancho:
    """SetWinEventHook(EVENT_OBJECT_SHOW) fora de contexto: o Windows entrega o evento na fila desta thread, que o
    despacha em `despachar()`; o evento de uma janela de topo chama `ao_aparecer()`."""

    def __init__(self, ao_aparecer):
        import ctypes
        from ctypes import wintypes as w
        self.ctypes, self.w = ctypes, w
        self.u32 = ctypes.WinDLL("user32", use_last_error=True)
        PROC = ctypes.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)
        self.u32.SetWinEventHook.argtypes = [w.DWORD, w.DWORD, w.HMODULE, PROC, w.DWORD, w.DWORD, w.DWORD]
        self.u32.SetWinEventHook.restype = w.HANDLE
        self.u32.UnhookWinEvent.argtypes = [w.HANDLE]
        self.u32.PeekMessageW.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT]
        self.u32.TranslateMessage.argtypes = [ctypes.POINTER(w.MSG)]
        self.u32.DispatchMessageW.argtypes = [ctypes.POINTER(w.MSG)]
        self.u32.GetAncestor.argtypes, self.u32.GetAncestor.restype = [w.HWND, w.UINT], w.HWND

        def evento(_gancho, _ev, hwnd, id_objeto, id_filho, _fio, _tempo):
            # só a própria janela (OBJID_WINDOW = 0, CHILDID_SELF = 0) e só de topo (GA_ROOT = 2)
            if hwnd and id_objeto == 0 and id_filho == 0 and self.u32.GetAncestor(hwnd, 2) == hwnd:
                ao_aparecer()
        self._cb = PROC(evento)                 # referência viva enquanto o gancho existir
        self.h = self.u32.SetWinEventHook(0x8002, 0x8002, None, self._cb, 0, 0, 0)  # SHOW, fora de contexto
        if not self.h:
            raise OSError("SetWinEventHook falhou")
        self.msg = w.MSG()

    def despachar(self) -> None:
        while self.u32.PeekMessageW(self.ctypes.byref(self.msg), None, 0, 0, 1):        # PM_REMOVE
            self.u32.TranslateMessage(self.ctypes.byref(self.msg))
            self.u32.DispatchMessageW(self.ctypes.byref(self.msg))

    def soltar(self) -> None:
        self.u32.UnhookWinEvent(self.h)


def _gancho_sem_erro(ao_aparecer):
    if sys.platform != "win32":
        return None
    try:
        return _Gancho(ao_aparecer)
    except Exception:                           # noqa: BLE001 — sem o gancho, vale a varredura
        return None


def _esconder(hwnd) -> None:
    try:
        _api()[2].ShowWindow(hwnd, 0)                  # SW_HIDE
    except Exception:                           # noqa: BLE001 — esconder é cortesia; o WM_CLOSE vem logo depois
        pass


def _minimizar(hwnd) -> None:
    _api()[2].ShowWindow(hwnd, 7)                      # SW_SHOWMINNOACTIVE: minimiza sem ativar outra janela


def _fechar(hwnd) -> None:
    _api()[2].PostMessageW(hwnd, 0x0010, 0, 0)          # WM_CLOSE


def _apertar_ok(hwnd) -> None:
    _api()[2].PostMessageW(hwnd, 0x0111, 1, 0)          # WM_COMMAND, IDOK


def _rodar_repassando(cmd, extra) -> int:
    """Roda o comando e repassa a saída dele para a saída da vigia.

    Sem console (CREATE_NO_WINDOW) e com close_fds (padrão do Python no Windows), o filho não herda a saída redirecionada
    do pai e o que ele imprime se perdia (rodada PB.5). Com um tubo explícito a saída chega ao registro da rodada.
    """
    import subprocess
    if not extra:
        return subprocess.call(cmd)
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                          **extra) as proc:
        for linha in iter(proc.stdout.readline, b""):
            sys.stdout.write(linha.decode("utf-8", errors="replace"))
            sys.stdout.flush()
        return proc.wait()


def main(argv=None) -> int:
    """Roda um comando (o script de rodada de qualquer frente) dentro da vigia: segundo plano e sem caixas de erro."""
    import argparse
    import subprocess
    ap = argparse.ArgumentParser(description="Roda um comando com o TQS em segundo plano, fechando as caixas de erro")
    ap.add_argument("--registro", help="arquivo do registro das caixas fechadas (padrão: só a saída)")
    ap.add_argument("--primeiro-plano", action="store_true", help="não minimizar as janelas (rodada que controla a tela)")
    ap.add_argument("comando", nargs=argparse.REMAINDER, help="-- comando e argumentos")
    a = ap.parse_args(argv)
    cmd = a.comando[1:] if a.comando[:1] == ["--"] else a.comando
    if not cmd:
        ap.error("falta o comando depois de --")
    extra = {}
    if sys.platform == "win32" and not a.primeiro_plano:
        # segundo plano: o comando sobe sem janela de console (lançamento oculto da frente CT-D4, R4h)
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0                      # SW_HIDE
        extra = {"startupinfo": si, "creationflags": subprocess.CREATE_NO_WINDOW}
    with VigiaDeJanelas(a.registro, segundo_plano=not a.primeiro_plano) as vigia:
        codigo = _rodar_repassando(cmd, extra)
    print(f"vigia: {len(vigia.fechadas)} caixa(s) de erro fechada(s), {len(vigia.minimizadas)} janela(s) minimizada(s)")
    if aviso := aviso_sem_janelas(len(vigia.minimizadas), not a.primeiro_plano, len(vigia._tqs_novas)):
        print(aviso)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
