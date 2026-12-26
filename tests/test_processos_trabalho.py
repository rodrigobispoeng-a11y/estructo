"""D-560: processos de trabalho do global sem travar a máquina (relato do Eng. Rodrigo, 23/11/2026).

Oráculo: contas feitas à mão com as regras do módulo (processadores lógicos − 1, até 6; teto = 0,6 × memória livre /
400 MB, truncado; mínimo 1). Os 400 MB e o teto de 6 são a decisão do Eng. Rodrigo de 24/11/2026 (D-560), depois da
medida no Predator; antes eram 1024 MB e sem teto."""
import subprocess
import sys

import pytest

from estructo import processos_trabalho as pt


@pytest.mark.parametrize("cpus, mem, esperado", [
    (16, None, 6),             # 16 lógicos, memória ilegível: 16 − 1 = 15, teto 6
    (16, 32768, 6),            # 32 GB livres: 0,6 × 32768 / 400 = 49,2 → 49; fica o teto 6
    (16, 4096, 6),             # 4 GB livres: 0,6 × 4096 / 400 = 6,1 → 6
    (16, 3000, 4),             # 3 GB livres: 0,6 × 3000 / 400 = 4,5 → 4
    (4, 8192, 3),              # 4 lógicos: 4 − 1 = 3 (abaixo do teto e da memória)
    (16, 600, 1),              # 600 MB livres: 0,6 × 600 / 400 = 0,9 → 0, mínimo 1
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


def test_processo_de_trabalho_na_prioridade_ociosa(monkeypatch):
    """D-980 (Eng. Rodrigo, 28/11/2026): prioridade ociosa nos processos de trabalho."""
    from concurrent.futures import ProcessPoolExecutor
    monkeypatch.delenv(pt.VARIAVEL_PRIORIDADE_NORMAL, raising=False)   # o conftest liga a prioridade normal
    with ProcessPoolExecutor(1, initializer=pt.preparar_processo_de_trabalho) as ex:
        prio = ex.submit(pt.prioridade_atual).result()
    if sys.platform == "win32":
        assert prio == pt.IDLE_PRIORITY_CLASS
    else:
        assert prio >= pt.NICE_OCIOSO


def test_prioridade_normal_nos_testes(monkeypatch):
    monkeypatch.setenv(pt.VARIAVEL_PRIORIDADE_NORMAL, "1")
    assert pt.baixar_prioridade() is False


@pytest.mark.parametrize("fixo, processadores, memoria, esperado", [
    (6, 16, 1697, 6),      # Predator em 24/11/2026: 1,7 GB livres; o automático daria 2, o fixo dá 6
    (6, 16, None, 6),
    (15, 4, 600, 15),      # o fixo vale como está: a escolha é do usuário
    (1, 16, 65536, 1),
    (0, 16, 1697, 2),      # 0 = automático: ⌊0,6 × 1697 / 400⌋ = ⌊2,55⌋ = 2
    (0, 16, None, 6),      # automático sem memória lida: min(6, 16 − 1)
    (16, 16, 1697, 2),     # fora da faixa 1 a 15 volta ao automático
    (-1, 16, 1697, 2),
])
def test_numero_fixo_das_configuracoes(fixo, processadores, memoria, esperado):
    # Eng. Rodrigo, 24/11/2026 (cartão «Critério com número fixo»): número fixo nas Configurações, sem olhar a memória
    assert pt.processos_escolhidos(fixo, processadores, memoria) == esperado


def test_maiores_primeiro_ordena_pela_grelha_e_mantem_o_empate():
    """RR.28: a tarefa da grelha com mais barras começa antes (LPT); sem grelha conta 0; empate na ordem dada.
    Oráculo à mão: barras A=3, B=10, C=None (0), D=10, E=1 → B, D (empate, ordem dada), A, E, C."""
    from types import SimpleNamespace as S
    from estructo import processos_trabalho as pt
    grelhas = {"A": S(barras=(1, 2, 3)), "B": S(barras=tuple(range(10))), "C": None,
               "D": S(barras=tuple(range(10))), "E": S(barras=(1,))}
    assert pt.maiores_primeiro(list("ABCDE"), grelhas.get) == list("BDAEC")
    assert pt.maiores_primeiro([], grelhas.get) == []
