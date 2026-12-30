"""Vigia de teste preso (tests/vigia_trava.py, 30/12/2026).

Oráculo: um teste que fica esperando um processo filho que dorme 120 s. Com `faulthandler_timeout = 8` o vigia tem
de agir em 8 − 10 → mínimo 5 s; a rodada do pytest (com xdist, como no CI) termina bem antes dos 120 s do filho, o
teste sai como queda do worker, a saída traz o aviso do vigia, a pilha e a lista dos processos, e o filho não fica
vivo. Sem o vigia, o filho prenderia o teste até o faulthandler (8 s) e, no Windows, até o fim do filho.
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

from tests import vigia_trava as vt

RAIZ = Path(__file__).resolve().parents[1]


def test_limite_do_vigia_fica_antes_do_faulthandler():
    assert vt.limite_do_vigia(600) == 590            # pytest.ini: 10 min por teste
    assert vt.limite_do_vigia(3600) == 3590          # rodada longa (-o faulthandler_timeout=3600)
    assert vt.limite_do_vigia(8) == 5                # limite curto: nunca abaixo de 5 s
    assert vt.limite_do_vigia(3) == 3                # nem depois do próprio faulthandler
    assert vt.limite_do_vigia(0) is None             # sem limite no pytest.ini: sem vigia


def test_teste_preso_no_processo_filho_cai_com_pilha_e_processos(tmp_path):
    (tmp_path / "pytest.ini").write_text("[pytest]\nfaulthandler_timeout = 8\nfaulthandler_exit_on_timeout = true\n",
                                         encoding="utf-8")
    pid_do_filho = tmp_path / "pid_do_filho.txt"
    (tmp_path / "test_preso.py").write_text(textwrap.dedent(f"""
        import multiprocessing, os, time
        from concurrent.futures import ProcessPoolExecutor

        def _dorme():
            open({str(pid_do_filho)!r}, "w").write(str(os.getpid()))
            time.sleep(120)

        def test_espera_o_filho():
            ex = ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"))
            ex.submit(_dorme).result()

        def test_vizinho_segue():
            assert True
    """), encoding="utf-8")
    relato = tmp_path / "vigia.txt"
    env = dict(os.environ, PYTHONPATH=str(RAIZ) + os.pathsep + os.environ.get("PYTHONPATH", ""),
               ESTRUCTO_VIGIA_ARQUIVO=str(relato))
    inicio = time.monotonic()
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tests.vigia_trava",
                        "-n", "2", str(tmp_path)], cwd=tmp_path, env=env, capture_output=True, text=True,
                       timeout=100, errors="replace", check=False)
    durou = time.monotonic() - inicio
    saida = r.stdout + r.stderr
    assert durou < 60, saida
    assert "1 failed, 1 passed" in saida, saida
    assert "crashed while running 'test_preso.py::test_espera_o_filho'" in saida, saida
    texto = relato.read_text(encoding="utf-8", errors="replace")   # o xdist no Linux não repassa o stderr do worker
    assert "VIGIA DE TESTE PRESO: test_preso.py::test_espera_o_filho" in texto, texto
    assert "processos python na máquina" in texto, texto
    assert "in test_espera_o_filho" in texto, texto                         # a pilha do teste preso
    assert "test_vizinho_segue" not in texto.split("processos python")[0], texto                        # o vigia não age no teste que passa
    pid = int(pid_do_filho.read_text())
    time.sleep(1)
    if sys.platform == "win32":
        lista = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True, check=False).stdout
        assert str(pid) not in lista
    else:
        try:
            os.kill(pid, 0)
            vivo = Path(f"/proc/{pid}/status").read_text().find("State:\tZ") < 0
        except ProcessLookupError:
            vivo = False
        assert not vivo, f"o filho {pid} ficou vivo"
