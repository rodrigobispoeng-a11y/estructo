"""ES.6 (28/11/2026, varredura de comandos da otimização geral): o Cancelar do processamento global não espera o trabalho
que já roda num processo. Achado da varredura: «Processar fundações» cancelado logo no início levou 516 s para
devolver a tela, preso no `shutdown(wait=True)` do executor. Oráculo: com uma tarefa de 60 s em curso,
`encerrar_processos` volta em poucos segundos e os processos de trabalho terminam."""
import multiprocessing
import os
import struct
import sys
import threading
import time
from concurrent.futures import Future, ProcessPoolExecutor
from multiprocessing import reduction
from types import SimpleNamespace

import pytest

from estructo.processos_trabalho import _soltar_linha_de_controle, encerrar_processos


def test_encerrar_nao_espera_a_tarefa_em_curso():
    ex = ProcessPoolExecutor(2)
    futuros = [ex.submit(time.sleep, 60) for _ in range(4)]       # 2 em curso, 2 na fila
    time.sleep(1.0)                                               # os processos já começaram as tarefas
    processos = list(ex._processes.values())
    inicio = time.monotonic()
    encerrar_processos(ex)
    assert time.monotonic() - inicio < 10.0
    assert processos and not any(p.is_alive() for p in processos)
    assert all(f.done() for f in futuros)


def test_encerrar_executor_parado():
    ex = ProcessPoolExecutor(1)
    assert ex.submit(abs, -3).result() == 3
    encerrar_processos(ex)
    encerrar_processos(ex)                                        # duas vezes não quebra


def test_futuro_em_curso_termina_mesmo_se_o_executor_nao_marcar():
    """Falha no Predator (Windows, 28/11/2026): a linha de controle do executor saiu sem marcar o futuro da tarefa
    interrompida. Aqui o executor falso não marca nada; `encerrar_processos` tem de terminar os futuros."""
    em_curso, na_fila = Future(), Future()
    em_curso.set_running_or_notify_cancel()                       # já começou: cancel() não basta
    ex = SimpleNamespace(_pending_work_items={0: SimpleNamespace(future=em_curso), 1: SimpleNamespace(future=na_fila)},
                         terminate_workers=lambda: None)
    encerrar_processos(ex)
    assert em_curso.done() and na_fila.done()
    assert na_fila.cancelled()
    assert em_curso.exception() is not None


def _para_no_meio_do_resultado():
    """Começa a mandar um resultado de 1 MB pela fila de resultados do próprio processo e para nos primeiros bytes."""
    quadro = sys._getframe()
    while "result_queue" not in quadro.f_locals:
        quadro = quadro.f_back
    fila = quadro.f_locals["result_queue"]
    fila._wlock.acquire()
    os.write(fila._writer.fileno(), struct.pack("!i", 2**20) + b"comeco")
    time.sleep(60)


def _linhas_terminam(executores, linhas, filas) -> bool:
    for ex in executores:
        encerrar_processos(ex)
    for linha in linhas:
        linha.join(10.0)
    vivas = [linha for linha in linhas if linha.is_alive()]
    for fila in filas:                                            # sem isto, a falha prenderia a própria suíte no fim
        fila._writer.close()
    return not vivas


@pytest.mark.skipif(sys.platform == "win32", reason="metade de mensagem escrita à mão: só no pipe do POSIX")
@pytest.mark.parametrize("quantos", [1, 2])
def test_programa_encerra_com_o_processo_terminado_no_meio_do_resultado(quantos):
    """CN.3 (26/12/2026): o Python, ao sair, espera a linha de controle de cada executor; ela ficava para sempre à espera
    do resto do resultado. Com dois executores (plantas e pórtico do global), os processos do segundo herdam (fork) a
    ponta de escrita do primeiro."""
    executores, linhas, filas = [], [], []
    for _ in range(quantos):
        ex = ProcessPoolExecutor(1)
        ex.submit(_para_no_meio_do_resultado)
        executores.append(ex)
        linhas.append(ex._executor_manager_thread)
        filas.append(ex._result_queue)
    time.sleep(1.5)                                               # as linhas de controle já leem a metade que chegou
    assert _linhas_terminam(executores, linhas, filas)


def test_linha_de_controle_termina_com_tarefa_em_curso():
    ex = ProcessPoolExecutor(2)
    for _ in range(4):
        ex.submit(time.sleep, 60)
    time.sleep(1.0)
    assert _linhas_terminam([ex], [ex._executor_manager_thread], [ex._result_queue])


@pytest.mark.skipif(sys.platform != "win32", reason="leitura cancelada: só no Windows")
def test_windows_solta_a_leitura_com_outra_ponta_de_escrita_aberta():
    """CN.3: medido no Windows em 26/12/2026, 3 de 40 cancelamentos ainda presos só com a ponta de escrita fechada. A outra
    ponta (`sobra`) faz o papel da que o `multiprocessing` guarda para o processo terminado enquanto abria."""
    leitura, escrita = multiprocessing.Pipe(duplex=False)
    sobra = reduction.DupHandle(escrita.fileno(), 0x40000000)     # GENERIC_WRITE
    erros = []

    def ler():
        try:
            leitura.recv()
        except (OSError, EOFError, RuntimeError) as erro:
            erros.append(erro)
    linha = threading.Thread(target=ler, daemon=True)
    linha.start()
    time.sleep(0.3)
    _soltar_linha_de_controle(linha, SimpleNamespace(_reader=leitura, _writer=escrita))
    assert not linha.is_alive() and erros
    assert sobra is not None


def test_futuro_recebe_o_resultado_que_ja_estava_na_fila(monkeypatch):
    """CN.3 (Windows, 26/12/2026): `encerrar_processos` marcava o futuro enquanto a linha de controle entregava o resultado
    dele, e ela morria com `InvalidStateError`."""
    falhas = []
    monkeypatch.setattr(threading, "excepthook", falhas.append)
    ex = ProcessPoolExecutor(1)
    futuro = ex.submit(bytes, 30_000_000)
    entregar = ex._executor_manager_thread.process_result_item

    def devagar(item):
        time.sleep(0.5)
        entregar(item)
    ex._executor_manager_thread.process_result_item = devagar
    while futuro._state == "PENDING" or ex._processes and not ex._result_queue._reader.poll():
        time.sleep(0.001)
    time.sleep(0.2)                                               # a linha já tem o resultado e ainda não o entregou
    linha = ex._executor_manager_thread
    encerrar_processos(ex)
    linha.join(5.0)
    assert futuro.done() and not falhas
