"""Registro de falhas e marcador de sessão (estabilidade, pedido do Eng. Rodrigo de 28/11/2026).

O atalho abre o programa pelo `pythonw.exe`, sem console: até aqui um erro do Python ia para lugar nenhum e uma queda
do Qt/VTK fechava a janela sem deixar rastro. Este módulo, instalado pelo `app.py` antes da janela principal:

- grava toda exceção não tratada (linha da interface, `threading` e `QThread`) em `registro/estructo-AAAA-MM-DD.log`,
  com a versão do programa, a hora e o rastro completo, e avisa a janela (`ao_erro`) para mostrar o aviso sem fechar;
- liga o `faulthandler` num arquivo próprio (`falhas-nativas.log`): numa queda nativa (violação de acesso em DLL do
  Qt, VTK ou driver), o Python ainda escreve o rastro de todas as linhas antes de o processo morrer;
- grava as mensagens críticas e fatais do Qt (`qInstallMessageHandler`);
- mantém o marcador `sessao-aberta.json` (processo, início, projeto aberto e cópia de recuperação) enquanto o programa
  está aberto. Fechamento normal apaga o marcador; se ao abrir ele ainda existe e o processo dele não vive mais, a
  sessão anterior terminou de forma inesperada (`sessao_anterior_interrompida`), e a janela oferece a recuperação.

Os registros com mais de `DIAS_GUARDADOS` dias são apagados na abertura.
"""
from __future__ import annotations

import datetime as _dt
import faulthandler
import json
import os
import sys
import threading
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

DIAS_GUARDADOS = 30
MARCADOR = "sessao-aberta.json"
NATIVAS = "falhas-nativas.log"
SAIDA = "saida-do-programa.log"
_SUBSTITUTAS: dict[str, object] = {}


def garantir_saidas(destino: str | os.PathLike | None = None) -> list[str]:
    """Dá um destino ao `sys.stdout` e ao `sys.stderr` quando valem None (o atalho abre pelo `pythonw.exe`, sem
    console). Queda de 01/12/2026: o import do Dr.Jit (render Mitsuba) escreve um aviso ao carregar e, sem saída,
    derruba o processo (Fatal Python error: Aborted) ao clicar em «Renderizar». Sem `destino`, vai para o nulo; com
    ele, as saídas que esta função já trocou passam para o arquivo (os avisos ficam no registro). Devolve os nomes
    das saídas trocadas agora."""
    trocadas = []
    for nome in ("stdout", "stderr"):
        atual = getattr(sys, nome)
        if atual is not None and _SUBSTITUTAS.get(nome) is not atual:
            continue
        try:
            novo = open(destino if destino is not None else os.devnull, "a", encoding="utf-8",   # noqa: SIM115
                        buffering=1, errors="replace")
        except OSError:
            if atual is not None:
                continue
            novo = open(os.devnull, "w", encoding="utf-8")   # noqa: SIM115 (fica aberto)
        setattr(sys, nome, novo)
        _SUBSTITUTAS[nome] = novo
        trocadas.append(nome)
        if atual is not None and atual is not novo:
            try:
                atual.close()
            except OSError:
                pass
    return trocadas


def pasta_padrao() -> Path:
    """Ao lado da pasta de recuperação, nos dados do usuário (fora do OneDrive)."""
    from PySide6.QtCore import QStandardPaths
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    return Path(base or Path.home() / ".estructo") / "registro"


def _agora() -> _dt.datetime:
    return _dt.datetime.now().astimezone()


def _versao() -> str:
    try:
        from estructo import versao
        return versao.atual().numero
    except Exception:   # noqa: BLE001 (o registro de falhas nunca pode falhar por causa da versão)
        return "?"


def _processo_vivo(pid: int) -> bool:
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        k32.GetExitCodeProcess.restype = wintypes.BOOL
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        k32.CloseHandle.restype = wintypes.BOOL
        h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            codigo = wintypes.DWORD()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(codigo))) and codigo.value == 259   # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@dataclass(frozen=True)
class SessaoInterrompida:
    """O que o marcador da sessão anterior guardava quando o programa fechou sem passar pelo fechamento normal."""
    inicio: str
    ultima_atividade: str
    projeto: str
    recuperacao: str
    versao: str


class RegistroDeFalhas:
    def __init__(self, pasta: str | os.PathLike) -> None:
        self.pasta = Path(pasta)
        self.ao_erro: Callable[[str, str], None] | None = None    # (resumo, caminho do registro), na linha da interface
        self._nativas = None
        self._antigos: tuple = ()
        self._marcador_dados: dict = {}

    # --- arquivos -------------------------------------------------------------------------------
    @property
    def arquivo_do_dia(self) -> Path:
        return self.pasta / f"estructo-{_agora():%Y-%m-%d}.log"

    @property
    def marcador(self) -> Path:
        return self.pasta / MARCADOR

    def escrever(self, titulo: str, texto: str) -> Path:
        self.pasta.mkdir(parents=True, exist_ok=True)
        destino = self.arquivo_do_dia
        with open(destino, "a", encoding="utf-8") as f:
            f.write(f"\n=== {_agora():%d/%m/%Y %H:%M:%S} — {titulo} (Estructo {_versao()}, processo {os.getpid()}, "
                    f"linha {threading.current_thread().name})\n{texto.rstrip()}\n")
        return destino

    def apagar_antigos(self, dias: int = DIAS_GUARDADOS) -> int:
        if not self.pasta.is_dir():
            return 0
        limite = _agora().timestamp() - dias * 86400
        n = 0
        for p in self.pasta.glob("estructo-*.log"):
            try:
                if p.stat().st_mtime < limite:
                    p.unlink()
                    n += 1
            except OSError:
                pass
        return n

    # --- exceções -------------------------------------------------------------------------------
    def registrar_excecao(self, tipo, valor, rastro, onde: str = "linha da interface") -> Path | None:
        texto = "".join(traceback.format_exception(tipo, valor, rastro))
        try:
            caminho = self.escrever(f"Erro inesperado ({onde})", texto)
        except OSError:
            caminho = None
        if self.ao_erro is not None and tipo is not None and not issubclass(tipo, KeyboardInterrupt):
            try:
                self.ao_erro(f"{tipo.__name__}: {valor}", str(caminho or ""))
            except Exception:   # noqa: BLE001 (o aviso nunca pode derrubar o programa)
                pass
        return caminho

    def _excepthook(self, tipo, valor, rastro) -> None:
        self.registrar_excecao(tipo, valor, rastro)
        if self._antigos and self._antigos[0] not in (None, sys.__excepthook__) and sys.stderr is not None:
            self._antigos[0](tipo, valor, rastro)
        elif sys.stderr is not None:
            sys.__excepthook__(tipo, valor, rastro)

    def _threading_hook(self, args) -> None:
        nome = args.thread.name if args.thread is not None else "?"
        self.registrar_excecao(args.exc_type, args.exc_value, args.exc_traceback, onde=f"linha {nome}")

    def _mensagem_qt(self, tipo, contexto, mensagem: str) -> None:
        from PySide6.QtCore import QtMsgType
        if tipo in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
            try:
                self.escrever("Mensagem crítica do Qt", mensagem)
            except OSError:
                pass
        if sys.stderr is not None:
            try:
                sys.stderr.write(mensagem + "\n")
            except (OSError, ValueError):
                pass

    # --- instalação -----------------------------------------------------------------------------
    def instalar(self, qt: bool = True) -> RegistroDeFalhas:
        """Liga os ganchos. Erro de disco ao preparar a pasta não impede o programa de abrir."""
        try:
            self.pasta.mkdir(parents=True, exist_ok=True)
            self.apagar_antigos()
            self._nativas = open(self.pasta / NATIVAS, "a", encoding="utf-8")   # noqa: SIM115 (fica aberto)
            self._nativas.write(f"\n=== {_agora():%d/%m/%Y %H:%M:%S} — sessão iniciada (Estructo {_versao()}, "
                                f"processo {os.getpid()})\n")
            self._nativas.flush()
            faulthandler.enable(self._nativas, all_threads=True)
            garantir_saidas(self.pasta / SAIDA)
        except OSError:
            self._nativas = None
        self._antigos = (sys.excepthook, threading.excepthook)
        sys.excepthook = self._excepthook
        threading.excepthook = self._threading_hook
        if qt:
            from PySide6.QtCore import qInstallMessageHandler
            qInstallMessageHandler(self._mensagem_qt)
        return self

    def desinstalar(self) -> None:
        if self._antigos:
            sys.excepthook, threading.excepthook = self._antigos
            self._antigos = ()
        if self._nativas is not None:
            faulthandler.disable()
            self._nativas.close()
            self._nativas = None

    # --- marcador de sessão ---------------------------------------------------------------------
    def sessao_anterior_interrompida(self) -> SessaoInterrompida | None:
        """Chamar ANTES de `abrir_sessao`. O marcador de um processo que já não existe = fechamento inesperado."""
        try:
            dados = json.loads(self.marcador.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(dados, dict) or _processo_vivo(int(dados.get("pid", 0) or 0)):
            return None
        return SessaoInterrompida(str(dados.get("inicio", "")), str(dados.get("ultima_atividade", "")),
                                  str(dados.get("projeto", "")), str(dados.get("recuperacao", "")),
                                  str(dados.get("versao", "")))

    def abrir_sessao(self) -> None:
        self._marcador_dados = {"pid": os.getpid(), "inicio": _agora().isoformat(timespec="seconds"),
                                "versao": _versao(), "projeto": "", "recuperacao": ""}
        self._gravar_marcador()

    def atualizar_sessao(self, projeto: str | None = None, recuperacao: str | None = None) -> None:
        if not self._marcador_dados:
            return
        if projeto is not None:
            self._marcador_dados["projeto"] = str(projeto)
        if recuperacao is not None:
            self._marcador_dados["recuperacao"] = str(recuperacao)
        self._gravar_marcador()

    def fechar_sessao(self) -> None:
        """Fechamento normal: o marcador some."""
        self._marcador_dados = {}
        try:
            self.marcador.unlink(missing_ok=True)
        except OSError:
            pass

    def _gravar_marcador(self) -> None:
        self._marcador_dados["ultima_atividade"] = _agora().isoformat(timespec="seconds")
        try:
            self.pasta.mkdir(parents=True, exist_ok=True)
            temporario = self.marcador.with_suffix(".tmp")
            temporario.write_text(json.dumps(self._marcador_dados, ensure_ascii=False), encoding="utf-8")
            os.replace(temporario, self.marcador)
        except OSError:
            pass


_atual: RegistroDeFalhas | None = None


def instalar(pasta: str | os.PathLike | None = None) -> RegistroDeFalhas:
    """No `app.py`, antes de montar a janela. Uma vez por processo."""
    global _atual
    if _atual is None:
        _atual = RegistroDeFalhas(pasta or pasta_padrao()).instalar()
    return _atual


def atual() -> RegistroDeFalhas | None:
    return _atual
