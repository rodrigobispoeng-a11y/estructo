"""PG.59 (23/12/2026): o processo de trabalho aberto por fork não copia a memória do pai ao recolher lixo."""
import gc
import multiprocessing
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest

from estructo.processos_trabalho import preparar_processo_de_trabalho

_DO_PAI = []


def _so_do_filho_mb() -> float:
    with open("/proc/self/smaps_rollup", encoding="ascii") as f:
        return sum(int(x.split()[1]) for x in f if x.startswith("Private_Dirty")) / 1024


def _recolher():
    antes = _so_do_filho_mb()
    gc.collect()
    class No:
        pass
    a = No()
    a.eu = a                                  # um ciclo criado no filho continua sendo recolhido
    del a
    return _so_do_filho_mb() - antes, gc.collect()


def _medir() -> tuple[float, int]:
    _DO_PAI.append([[i] for i in range(500_000)])         # ~45 MB de listas
    with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("fork"),
                             initializer=preparar_processo_de_trabalho) as ex:
        return ex.submit(_recolher).result(timeout=60)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="só o Linux abre o filho por fork")
def test_coleta_no_filho_nao_copia_o_pai():
    # O pai é um Python novo, só com as listas: a página que o PAI escreve durante a medida também passa a contar como só do
    # filho (o pai fica com a cópia), e o processo da suíte, cheio do que os outros testes deixaram, passava dos 10 MB sozinho.
    raiz = Path(__file__).resolve().parents[1]
    codigo = ("import sys; sys.path[:0] = [%r, %r]; import %s as m; print(*m._medir())"
              % (str(raiz), str(Path(__file__).parent), Path(__file__).stem))
    r = subprocess.run([sys.executable, "-c", codigo], cwd=raiz, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    copiado, ciclos = r.stdout.split()[-2:]
    assert float(copiado) < 10 and int(ciclos) >= 1


def test_no_processo_principal_nao_congela():
    antes = gc.get_freeze_count()
    from estructo.processos_trabalho import congelar_herdados
    congelar_herdados()
    assert gc.get_freeze_count() == antes


def test_principal_congelado_so_enquanto_os_filhos_trabalham():
    from estructo.processos_trabalho import sem_copiar_o_principal
    antes = gc.get_freeze_count()
    with pytest.raises(ValueError), sem_copiar_o_principal():
        assert (gc.get_freeze_count() > antes) == sys.platform.startswith("linux")
        raise ValueError
    assert gc.get_freeze_count() == 0
