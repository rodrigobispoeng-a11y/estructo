"""PG.59 (23/12/2026): o processo de trabalho aberto por fork não copia a memória do pai ao recolher lixo."""
import gc
import multiprocessing
import sys
from concurrent.futures import ProcessPoolExecutor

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


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="só o Linux abre o filho por fork")
def test_coleta_no_filho_nao_copia_o_pai():
    _DO_PAI.append([[i] for i in range(500_000)])         # ~45 MB de listas
    try:
        with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("fork"),
                                 initializer=preparar_processo_de_trabalho) as ex:
            copiado, ciclos = ex.submit(_recolher).result(timeout=60)
    finally:
        _DO_PAI.clear()
    assert copiado < 10 and ciclos >= 1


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
