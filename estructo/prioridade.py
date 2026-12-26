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

import os
import sys
import threading
import time

LIMIAR_S = 0.008        # a tela ocupada há mais que isso está num bloco de verdade (um evento comum leva < 5 ms)
PASSO_S = 0.002         # de quanto em quanto a linha de fundo olha de novo (no começo da espera)
PASSO_MAX_S = 0.016     # IU.F89: ... e no máximo, com a tela ocupada há mais tempo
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
    global _instalada, _ocupada_desde, _ultima_batida, _ultima_entrada
    _instalada, _ocupada_desde, _ultima_batida, _ultima_entrada = False, None, None, None


def tela_acordou() -> None:
    global _ocupada_desde
    _ocupada_desde = time.perf_counter()


def tela_parada() -> None:
    global _ocupada_desde
    _ocupada_desde = None


# IU.F89 (14/12/2026, Eng. Rodrigo: «abrir os parâmetros de visualização trava a tela por alguns segundos»): os avisos
# do despachante não bastam. No despachante do glib (Linux) o `awake` chega depois de tratar os eventos; e em qualquer
# sistema a tela pode passar segundos em C++ que volta ao Python item a item (apagar uma cena: cada item pede o
# interpretador para se desligar do Python) com o laço «parado» entre um aviso e outro. A linha de fundo não cedia e a
# tela esperava a vez a cada item: na OBRA-7 o 1º clique depois de abrir o modelador levava 7 s e o OK dos parâmetros
# 1–9 s. Segunda leitura: uma batida da tela (um temporizador do laço de eventos, `BATIDA_S`); sem batida há mais de
# `LIMIAR_BATIDA_S`, a tela está ocupada, faça o que estiver fazendo (conta em Python, C++ ou espera do interpretador).
BATIDA_S = 0.008             # de quanto em quanto a tela bate (`estructo_ui.prioridade_tela`)
LIMIAR_BATIDA_S = 0.025      # sem batida há mais que isso: a tela está ocupada (o temporizador atrasou)
_ultima_batida: float | None = None     # None: sem batida instalada (só os avisos do despachante valem)


def bater() -> None:
    """A tela tratou o temporizador da batida: está livre agora."""
    global _ultima_batida
    _ultima_batida = time.perf_counter()


def parar_batida() -> None:
    global _ultima_batida
    _ultima_batida = None


# IU.F117 (15/12/2026, Eng. Rodrigo: modelador dentro da meta): enquanto o engenheiro trabalha (clique, tecla, roda ou
# movimento do mouse há menos de `CALMA_ENTRADA_S`), a tela conta como ocupada e as linhas de fundo param no próximo
# `ceder()`. A tela sozinha não bastava: entre dois eventos ela fica «parada» poucos milissegundos, a linha de fundo
# volta a contar, e o clique seguinte (e a pintura dele, que pede o interpretador a cada item pintado em Python)
# esperava por ela. Na OBRA-7, com o preparo das folhas rodando depois de abrir a obra, o clique que seleciona uma viga
# no TÉRREO ia de ~25 ms a 260–420 ms em 1 de cada 4; com a calma, 14–31 ms. As linhas de fundo andam nas pausas.
CALMA_ENTRADA_S = 0.25
_ultima_entrada: float | None = None     # None: sem os avisos de entrada (testes, scripts)


def entrada_do_usuario() -> None:
    """O engenheiro mexeu (mouse, teclado, roda): as linhas de fundo esperam `CALMA_ENTRADA_S`."""
    global _ultima_entrada
    _ultima_entrada = time.perf_counter()


def segundos_sem_entrada(agora: float | None = None) -> float | None:
    """IU.F127: segundos desde a última entrada do engenheiro (mouse, teclado, roda); None sem os avisos de entrada."""
    entrada = _ultima_entrada
    if entrada is None:
        return None
    return (time.perf_counter() if agora is None else agora) - entrada


def tela_ocupada(agora: float | None = None, calma: bool = True) -> bool:
    """A tela num bloco (acordada há mais de `LIMIAR_S` ou sem batida) ou, com `calma`, o engenheiro mexeu há menos de
    `CALMA_ENTRADA_S`."""
    if not _instalada:
        return False
    agora = time.perf_counter() if agora is None else agora
    inicio = _ocupada_desde
    if inicio is not None and agora - inicio > LIMIAR_S:
        return True
    entrada = _ultima_entrada
    if calma and entrada is not None and agora - entrada < CALMA_ENTRADA_S:
        return True
    batida = _ultima_batida
    return batida is not None and agora - batida > LIMIAR_BATIDA_S


# IU.F162 (22/12/2026, frente do modelador; 3D em dia ~270–300 ms depois de cada comando no notebook, com o recorte
# custando 8–16 ms de CPU): a conta que é a resposta do comando que acabou (o recorte da edição e as malhas dos poucos
# lotes que ele mudou) não espera a calma da entrada do IU.F117. A calma é para as contas longas (preparo das folhas,
# montar a cena, miniaturas), que tiravam a vez do clique seguinte por segundos; a resposta do comando leva poucos
# milissegundos e é o que o engenheiro espera ver. Ela continua cedendo à tela num bloco de verdade (a 2ª etapa da
# planta, uma pintura): só a espera fixa de `CALMA_ENTRADA_S` sai. ESTRUCTO_RESPOSTA_SEM_CALMA=0 volta ao de antes.
RESPOSTA_SEM_CALMA = os.environ.get("ESTRUCTO_RESPOSTA_SEM_CALMA", "1") != "0"


def resposta_do_comando(funcao, *args, **kwargs):
    """Roda `funcao` (numa linha de fundo) como resposta do comando: os `ceder()` dela não esperam a calma da entrada."""
    if not RESPOSTA_SEM_CALMA:
        return funcao(*args, **kwargs)
    antes = getattr(_local, "sem_calma", False)
    _local.sem_calma = True
    try:
        return funcao(*args, **kwargs)
    finally:
        _local.sem_calma = antes


# MET.22f (26/12/2026): a conta longa que o engenheiro pediu por um botão e espera (as chapas e os parafusos do 3D) disputava o interpretador
# com o preparo das folhas, que ninguém espera, e levava quase o dobro no relógio.
PEDIDA_MAX_S = 60.0                    # a conta que não avisou o fim (a janela fechou no meio) deixa de segurar o preparo
_pedidas: dict[object, float] = {}     # {quem pediu: até quando vale}


def pedir_a_vez(quem: object) -> None:
    """Até `largar_a_vez`, o preparo das folhas espera (`esperar_a_conta_pedida`)."""
    _pedidas[quem] = time.perf_counter() + PEDIDA_MAX_S


def largar_a_vez(quem: object) -> None:
    _pedidas.pop(quem, None)


def esperar_a_conta_pedida(interromper=lambda: False) -> None:
    """Chamado, fora de travas, entre um pedaço e outro pela linha de fundo que prepara o que ainda não foi pedido."""
    if not de_baixa_prioridade():
        return
    while _pedidas and max(tuple(_pedidas.values()), default=0.0) > time.perf_counter() and not interromper() and not _tela_esperando():
        time.sleep(0.05)


def _tela_esperando() -> bool:
    """A linha da tela parada numa espera do Python (o quadro mais interno dela é de threading, futures ou queue)."""
    quadro = sys._current_frames().get(_principal.ident)
    return quadro is not None and quadro.f_code.co_filename.endswith(_ESPERAS)


def ceder() -> float:
    """Chamado pela linha de fundo entre duas peças da conta: espera enquanto a tela estiver ocupada. Devolve o tempo
    esperado (s). Na linha da tela ou numa linha sem `baixa_prioridade`, não faz nada."""
    calma = not getattr(_local, "sem_calma", False)
    if not _instalada or not getattr(_local, "baixa", False) or not tela_ocupada(calma=calma):
        return 0.0
    inicio = time.perf_counter()
    limite = inicio + ESPERA_MAX_S
    passo = PASSO_S
    while True:
        if _tela_esperando():
            break
        time.sleep(passo)
        # IU.F89: cada volta pede o interpretador e tira a vez da tela (a tela solta o interpretador a cada 5 ms para
        # quem pede); com a tela num bloco longo, olha cada vez mais devagar, até `PASSO_MAX_S`
        passo = min(passo * 2, PASSO_MAX_S)
        agora = time.perf_counter()
        if agora > limite or not tela_ocupada(agora, calma):
            break
    return time.perf_counter() - inicio
