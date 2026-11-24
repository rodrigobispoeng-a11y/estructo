"""D-560: processos de trabalho do global sem travar a máquina (relato do Eng. Rodrigo, 23/11/2026).

Oráculo: contas feitas à mão com as regras do módulo (processadores lógicos − 1; teto = 0,6 × memória livre / 1024 MB,
truncado; mínimo 1)."""
import subprocess
import sys

import pytest

from estructo import processos_trabalho as pt


@pytest.mark.parametrize("cpus, mem, esperado", [
    (16, None, 15),            # 16 lógicos, memória ilegível: 16 − 1
    (16, 32768, 15),           # 32 GB livres: 0,6 × 32768 / 1024 = 19,2 → 19; fica 15
    (16, 8192, 4),             # 8 GB livres: 0,6 × 8192 / 1024 = 4,8 → 4
    (16, 1024, 1),             # 1 GB livre: 0,6 → 0, mínimo 1
    (1, 65536, 1),             # um processador: 1 − 1 = 0, mínimo 1
    (None, None, 1),           # os.cpu_count() desconhecido
])
def test_numero_de_processos(cpus, mem, esperado):
    assert pt.numero_de_processos(cpus, mem) == esperado


def test_memoria_livre_legivel():
    m = pt.memoria_livre_mb()
    assert m is None or m > 0


def test_fios_passam_ao_processo_filho(monkeypatch):
    for v in pt.VARIAVEIS_FIOS:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MKL_NUM_THREADS", "3")     # valor do usuário é respeitado
    pt.limitar_fios_de_algebra()
    saida = subprocess.run([sys.executable, "-c",
                            "import os;print(os.environ['OPENBLAS_NUM_THREADS'], os.environ['MKL_NUM_THREADS'])"],
                           capture_output=True, text=True, check=True).stdout.split()
    assert saida == ["1", "3"]


def test_processo_de_trabalho_abaixo_do_normal(monkeypatch):
    from concurrent.futures import ProcessPoolExecutor
    monkeypatch.delenv(pt.VARIAVEL_PRIORIDADE_NORMAL, raising=False)   # o conftest liga a prioridade normal
    with ProcessPoolExecutor(1, initializer=pt.preparar_processo_de_trabalho) as ex:
        prio = ex.submit(pt.prioridade_atual).result()
    if sys.platform == "win32":
        assert prio == pt.BELOW_NORMAL_PRIORITY_CLASS
    else:
        assert prio >= pt.NICE_ABAIXO_DO_NORMAL


def test_prioridade_normal_nos_testes(monkeypatch):
    monkeypatch.setenv(pt.VARIAVEL_PRIORIDADE_NORMAL, "1")
    assert pt.baixar_prioridade() is False
