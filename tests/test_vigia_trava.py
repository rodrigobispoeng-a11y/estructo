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
    de_fora = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(90)"])   # outro python da máquina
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
    assert de_fora.poll() is None, "o vigia matou um python de fora da árvore do teste"
    de_fora.kill()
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


def _p(pid, ppid, inicio, nome="python.exe", cmd=""):
    return {"pid": pid, "ppid": ppid, "inicio": inicio, "memoria": 50 * 2**20, "nome": nome, "cmd": cmd}


def test_descendentes_pelo_pai_e_pela_hora_de_inicio():
    """Árvore montada à mão: 10 (o teste) → 11 → 12, e 13 → 14 fora dela. O 15 diz ser filho do 11, mas começou antes
    dele (órfão de outro programa com o PID reaproveitado, no Windows): fica de fora."""
    lista = [_p(10, 1, 100.0), _p(11, 10, 101.0), _p(12, 11, 102.0), _p(13, 1, 50.0), _p(14, 13, 60.0),
             _p(15, 11, 90.0, nome="outro.exe")]
    assert sorted(vt.descendentes([10], lista)) == [11, 12]
    assert vt.descendentes([99], lista) == []


def test_relato_mostra_linha_de_comando_so_dos_processos_da_rodada():
    raiz = str(vt.RAIZ)
    casa = os.path.expanduser("~")
    lista = [_p(20, 1, 100.0, cmd=f"{casa}/venv/python -m pytest {raiz}/tests/x.py --token=abc123 senha:xyz"),
             _p(21, 1, 100.0, cmd=r"C:/Programas/OBRA-SECRETA/python.exe roda.py --key=K"),
             _p(22, 1, 100.0, nome="bash", cmd=f"bash {raiz}/x.sh")]
    texto = vt.relato_dos_processos(lista, rodada={20, 22})
    assert "<repo>/tests/x.py" in texto and "~/venv/python" in texto
    assert "abc123" not in texto and "xyz" not in texto and "--token=***" in texto
    assert "OBRA-SECRETA" not in texto and "(fora desta rodada)" in texto     # de fora: só PID, pai, início, memória
    assert " 21 " in texto.replace("\n", " ")
    assert "x.sh" not in texto                                                # só os python
    if casa and len(casa) > 3:
        assert casa not in texto


def test_rodada_sobe_pelos_pais_python_e_desce_pelos_filhos():
    """runner (não python) → 30 pytest → 31 worker (o do vigia) → 32 filho do teste; 33 é outro python do runner e
    34 um python que começou antes do 30 com o pai dele reaproveitado: nenhum dos dois é da rodada."""
    lista = [_p(1, 0, 10.0, nome="Runner.Worker.exe"), _p(30, 1, 100.0), _p(31, 30, 101.0), _p(32, 31, 102.0),
             _p(33, 1, 100.5), _p(34, 30, 99.0)]
    assert vt.rodada_de(31, lista) == {30, 31, 32}
    assert vt.rodada_de(77, lista) == {77}
