"""M11 (13/12/2026, Eng. Rodrigo: modelador sempre abaixo de 100 ms): as linhas de fundo cedem a vez à linha da tela.

O 3D, as malhas e as miniaturas são montados noutras linhas (MS.4, IU.F55), mas em Python: elas disputam o
interpretador (GIL) com a linha da tela. Ao abrir a OBRA-7 a tela fazia 1,1 s de conta num bloco que durava 1,8 s;
o resto era espera pela vez, porque o Python reparte o interpretador entre as linhas a cada 5 ms sem saber qual é a
da tela (medido com `time.thread_time` da linha da tela × o relógio).

Remédio: prioridade cooperativa. A tela avisa quando acorda para tratar eventos e quando volta a esperar
(`tela_acordou`/`tela_parada`, ligados ao despachante de eventos do Qt em `estructo_ui.prioridade_tela`). Uma linha
de fundo marcada com `baixa_prioridade()` chama `ceder()` entre uma peça e outra da sua conta: se a tela está
ocupada há mais de `LIMIAR_S`, espera (dormindo, sem o interpretador) até a tela parar. A conta e o resultado são os
mesmos; só muda a ordem em que as linhas andam.

Garantias contra espera mútua: a linha de fundo não espera se a linha da tela está parada esperando por alguém (num
`Future.result`, `Event.wait`, `join`: a tela espera justamente a conta desta linha) e nunca espera mais que
`ESPERA_MAX_S` de uma vez. `ceder()` só é chamado fora de travas. Sem Qt: sem a tela instalada (testes, processamento
global, scripts), `ceder()` não faz nada.
"""
from __future__ import annotations

import sys
import threading
import time

LIMIAR_S = 0.008        # a tela ocupada há mais que isso está num bloco de verdade (um evento comum leva < 5 ms)
PASSO_S = 0.002         # de quanto em quanto a linha de fundo olha de novo
ESPERA_MAX_S = 2.0      # nenhuma linha de fundo espera mais que isso de uma vez (garantia, não regra)

_local = threading.local()
_ocupada_desde: float | None = None      # quando a tela acordou e ainda não voltou a esperar eventos; None = parada
_instalada = False
_principal = threading.main_thread()

# arquivos das esperas do Python: a linha da tela parada num deles espera alguém (talvez a linha que cederia)
_ESPERAS = ("threading.py", "_base.py", "queue.py")


def baixa_prioridade() -> None:
    """Marca a linha atual como de fundo (inicializador dos executores do 3D, das malhas e das miniaturas)."""
    _local.baixa = True


def de_baixa_prioridade() -> bool:
    return bool(getattr(_local, "baixa", False))


def instalar() -> None:
    """A tela passou a avisar (`tela_acordou`/`tela_parada`); antes disso `ceder()` não espera nunca."""
    global _instalada
    _instalada = True


def desinstalar() -> None:
    global _instalada, _ocupada_desde
    _instalada, _ocupada_desde = False, None


def tela_acordou() -> None:
    global _ocupada_desde
    _ocupada_desde = time.perf_counter()


def tela_parada() -> None:
    global _ocupada_desde
    _ocupada_desde = None


def tela_ocupada(agora: float | None = None) -> bool:
    inicio = _ocupada_desde
    if not _instalada or inicio is None:
        return False
    return (time.perf_counter() if agora is None else agora) - inicio > LIMIAR_S


def _tela_esperando() -> bool:
    """A linha da tela parada numa espera do Python (o quadro mais interno dela é de threading, futures ou queue)."""
    quadro = sys._current_frames().get(_principal.ident)
    return quadro is not None and quadro.f_code.co_filename.endswith(_ESPERAS)


def ceder() -> float:
    """Chamado pela linha de fundo entre duas peças da conta: espera enquanto a tela estiver ocupada. Devolve o tempo
    esperado (s). Na linha da tela ou numa linha sem `baixa_prioridade`, não faz nada."""
    if not _instalada or not getattr(_local, "baixa", False) or not tela_ocupada():
        return 0.0
    inicio = time.perf_counter()
    limite = inicio + ESPERA_MAX_S
    while True:
        if _tela_esperando():
            break
        time.sleep(PASSO_S)
        agora = time.perf_counter()
        if agora > limite or not tela_ocupada(agora):
            break
    return time.perf_counter() - inicio
