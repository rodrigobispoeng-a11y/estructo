"""ES.6 (28/11/2026, varredura de comandos da otimização geral): o Cancelar do processamento global não espera o trabalho
que já roda num processo. Achado da varredura: «Processar fundações» cancelado logo no início levou 516 s para
devolver a tela, preso no `shutdown(wait=True)` do executor. Oráculo: com uma tarefa de 60 s em curso,
`encerrar_processos` volta em poucos segundos e os processos de trabalho terminam."""
import time
from concurrent.futures import Future, ProcessPoolExecutor
from types import SimpleNamespace

from estructo.processos_trabalho import encerrar_processos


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
