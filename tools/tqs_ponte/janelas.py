"""PB.2b: nenhuma janela de erro do TQS fica aberta nas rodadas em segundo plano (pedido do Eng. Rodrigo, 05/12/2026).

Na rodada PB.2 (edifício com fundações) o FCARPIL e o PESPLER abriram caixas «arquivo não encontrado» no meio do
lote e ficaram esperando um clique. `VigiaDeJanelas` olha, a cada meio segundo, as CAIXAS DE MENSAGEM (MessageBox do
Windows: classe «#32770» com o texto no controle 0xFFFF e só textos e botões) dos programas do TQS iniciados depois
dela, ou da própria API do TQS dentro do Python da ponte; copia o título e os textos para o registro e fecha a caixa
(WM_CLOSE, o mesmo que o «OK»/«Cancelar» dela; se ela continuar, o botão padrão). O programa segue ou para, e o erro
aparece no ERROS.TXT e no registro, sem janela na tela.

Não fecha: janela de progresso, diálogo com campos (Salvar como, propriedades) nem nada de um TQS aberto pelo usuário
antes da rodada. Hipótese a conferir na rodada (D-1116): as caixas de erro do lote são MessageBox comuns.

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


def e_do_lote(exe: str, pid: int, pid_proprio: int, criado_em: float, inicio: float) -> bool:
    """Do lote: a própria ponte (a API do TQS roda no Python dela) ou um programa do TQS (pela pasta do executável)
    iniciado depois da vigia; um TQS que o usuário já tinha aberto fica de fora."""
    if pid == pid_proprio:
        return True
    partes = [p.upper() for p in Path(exe.replace("\\", "/")).parts]
    return PASTA_TQS in partes and criado_em >= inicio - 1.0


def linha_do_registro(exe: str, titulo: str, textos: list[str], quando: str) -> str:
    """«hh:mm:ss PROGRAMA.EXE | título | texto; texto» (uma linha por caixa fechada)."""
    prog = Path(exe.replace("\\", "/")).name.upper() or "?"
    corpo = "; ".join(" ".join(t.split()) for t in textos if t and t.strip())
    return f"{quando} {prog} | {titulo.strip()} | {corpo}"


class VigiaDeJanelas:
    """Contexto: `with VigiaDeJanelas(registro) as vigia: job.Execute()`; `vigia.fechadas` = linhas do registro.
    Nunca derruba quem a usa: erro do Windows na varredura é ignorado."""

    def __init__(self, registro: Path | None = None, intervalo: float = 0.5):
        self.registro = Path(registro) if registro else None
        self.intervalo = intervalo
        self.fechadas: list[str] = []
        self.inicio = time.time()
        self._parar = threading.Event()
        self._fio: threading.Thread | None = None
        self._vistas: set[int] = set()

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
        while not self._parar.wait(self.intervalo):
            self._varrer_sem_erro()

    def _varrer_sem_erro(self):
        try:
            self.varrer()
        except Exception:                       # noqa: BLE001 — a vigia nunca derruba o lote
            pass

    def varrer(self) -> list[str]:
        """Fecha as caixas de mensagem do lote abertas agora; devolve as linhas novas do registro."""
        if sys.platform != "win32":
            return []
        import os
        novas = []
        for hwnd, classe, exe, visivel, pid, criado_em, titulo, filhos in _janelas():
            if not (e_caixa_de_mensagem(classe, visivel, filhos)
                    and e_do_lote(exe, pid, os.getpid(), criado_em, self.inicio)):
                continue
            if hwnd in self._vistas:            # caixa sem «Cancelar» ignora o WM_CLOSE: aperta o botão padrão
                _apertar_ok(hwnd)
                continue
            self._vistas.add(hwnd)
            linha = linha_do_registro(exe, titulo, [t for _, _, t in filhos], time.strftime("%H:%M:%S"))
            novas.append(linha)
            _fechar(hwnd)
        if novas:
            self.fechadas.extend(novas)
            for linha in novas:
                print(f"janela do TQS fechada: {linha}")
            if self.registro:
                with self.registro.open("a", encoding="utf-8") as f:
                    f.write("".join(f"{x}\n" for x in novas))
        return novas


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
                (u32.PostMessageW, [w.HWND, w.UINT, w.WPARAM, w.LPARAM], w.BOOL),
                (k32.OpenProcess, [w.DWORD, w.BOOL, w.DWORD], w.HANDLE),
                (k32.QueryFullProcessImageNameW, [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)], w.BOOL),
                (k32.GetProcessTimes, [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4, w.BOOL),
                (k32.CloseHandle, [w.HANDLE], w.BOOL)):
            f.argtypes, f.restype = args, res
        _API = (ctypes, w, u32, k32, PROC)
    return _API


def _janelas():
    """(hwnd, classe, exe, visível, pid, início do processo em segundos epoch, título, filhos (classe, id, texto))
    dos diálogos de topo."""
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

    topo = []
    cb_topo = PROC(lambda h, _: topo.append(h) or True)
    u32.EnumWindows(cb_topo, 0)
    saida = []
    for h in topo:
        if classe(h) != CLASSE_DIALOGO:
            continue
        pid = w.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        filhos = []
        cb = PROC(lambda f, _: filhos.append((classe(f), u32.GetDlgCtrlID(f) & 0xFFFF, texto(f))) or True)
        u32.EnumChildWindows(h, cb, 0)
        exe, criado = processo(pid.value)
        saida.append((h, CLASSE_DIALOGO, exe, bool(u32.IsWindowVisible(h)), pid.value, criado, texto(h), filhos))
    return saida


def _fechar(hwnd) -> None:
    _api()[2].PostMessageW(hwnd, 0x0010, 0, 0)          # WM_CLOSE


def _apertar_ok(hwnd) -> None:
    _api()[2].PostMessageW(hwnd, 0x0111, 1, 0)          # WM_COMMAND, IDOK
