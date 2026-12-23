"""Coleta de lixo só na linha da interface (estabilidade, 28/11/2026; `estructo_ui.coleta_lixo`).

Oráculo: o próprio coletor do Python. `gc.callbacks` é chamado a cada coleta, na linha que a faz; o teste anota a
linha de cada «start». Uma linha secundária que aloca ciclos acima do limiar da geração 0 dispara a coleta nela mesma
com a automática ligada (controle: prova que o teste enxerga o problema) e nunca dispara com o bloco protegido.
"""
from __future__ import annotations

import gc
import threading

import pytest

from estructo_ui import coleta_lixo


class _No:
    def __init__(self) -> None:
        self.eu = self          # ciclo: só o coletor de ciclos o desfaz


def _alocar_ciclos(n: int = 20_000) -> None:
    for _ in range(n):
        _No()


@pytest.fixture
def linhas_que_coletaram():
    linhas: list[str] = []

    def anotar(fase, _info):
        if fase == "start":
            linhas.append(threading.current_thread().name)

    gc.callbacks.append(anotar)
    try:
        yield linhas
    finally:
        gc.callbacks.remove(anotar)


def _rodar_em_linha(funcao) -> None:
    t = threading.Thread(target=funcao, name="calculo")
    t.start()
    t.join()


@pytest.fixture
def automatica_ligada():
    """O teste começa com a coleta automática ligada (como um processo sem `instalar`) e deixa como achou."""
    antes = gc.isenabled()
    gc.enable()
    yield
    if not antes:
        gc.disable()


def test_controle_sem_protecao_a_coleta_roda_na_linha_do_calculo():
    """Controle, num processo à parte e SEM Qt: com a automática ligada, a coleta acontece na linha que aloca. Aqui
    dentro não: com as janelas soltas pelos testes anteriores, a mesma coleta derrubou o processo de teste 3 vezes em
    3 (falha de segmentação depois de tests/test_configuracoes.py, 28/11/2026), que é a queda que se quer evitar."""
    import subprocess
    import sys
    codigo = ("import gc, threading\n"
              "class N:\n    def __init__(s): s.e = s\n"
              "linhas = []\n"
              "gc.callbacks.append(lambda f, i: f == 'start' and linhas.append(threading.current_thread().name))\n"
              "t = threading.Thread(target=lambda: [N() for _ in range(20000)], name='calculo')\n"
              "t.start(); t.join(); print('calculo' in linhas)\n")
    saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, timeout=60, check=True)
    assert saida.stdout.strip() == "True"


def test_com_o_bloco_protegido_nenhuma_coleta_na_linha_do_calculo(automatica_ligada, linhas_que_coletaram):
    with coleta_lixo.sem_coleta_automatica():
        _rodar_em_linha(_alocar_ciclos)
        assert gc.isenabled() is False
    assert "calculo" not in linhas_que_coletaram
    assert gc.isenabled() is True                       # religada ao fim, como estava


def test_coletar_se_preciso_so_na_linha_principal(automatica_ligada, linhas_que_coletaram):
    with coleta_lixo.sem_coleta_automatica():
        _alocar_ciclos()
        devolvido = []
        _rodar_em_linha(lambda: devolvido.append(coleta_lixo.coletar_se_preciso()))
        assert devolvido == [-1]                          # fora da linha principal não coleta
        assert "calculo" not in linhas_que_coletaram
        assert coleta_lixo.coletar_se_preciso() >= 0     # na principal, a geração que passou do limiar
    assert linhas_que_coletaram and set(linhas_que_coletaram) == {threading.main_thread().name}


def test_coletar_se_preciso_nao_coleta_abaixo_do_limiar(automatica_ligada):
    with coleta_lixo.sem_coleta_automatica():
        gc.collect()
        assert coleta_lixo.coletar_se_preciso() == -1


def test_em_segundo_plano_nao_coleta_na_linha_do_calculo(qapp, automatica_ligada, linhas_que_coletaram):
    from estructo_ui.janelas import em_segundo_plano
    assert em_segundo_plano.executar(lambda: (_alocar_ciclos(), 7)[1], "teste") == 7
    assert linhas_que_coletaram == [] or threading.main_thread().name in set(linhas_que_coletaram)
    assert all(nome == threading.main_thread().name for nome in linhas_que_coletaram)
    assert gc.isenabled() is True


def test_linha_do_global_tem_pilha_folgada(qapp):
    from estructo_ui.janelas.andamento import LinhaDoCalculo
    from estructo_ui.janelas.em_segundo_plano import PILHA
    linha = LinhaDoCalculo(None, None, ())
    assert linha.stackSize() == PILHA


def test_instalar_desliga_a_automatica_e_coleta_pelo_temporizador(qapp, qtbot, automatica_ligada,
                                                                    linhas_que_coletaram, monkeypatch):
    from PySide6.QtCore import QObject
    monkeypatch.setattr(coleta_lixo, "_instalado", None)
    dono = QObject()
    coletor = coleta_lixo.instalar(dono, intervalo_ms=20)
    try:
        assert coleta_lixo.instalar(dono) is coletor and gc.isenabled() is False
        _rodar_em_linha(_alocar_ciclos)
        assert "calculo" not in linhas_que_coletaram
        qtbot.waitUntil(lambda: threading.main_thread().name in linhas_que_coletaram, timeout=2000)
    finally:
        coletor.temporizador.stop()
        monkeypatch.setattr(coleta_lixo, "_instalado", None)
        gc.enable()


def test_coleta_espera_a_mao_parar_ate_os_limites(monkeypatch):
    """M2b (12/12/2026): com o mouse andando a coleta do temporizador espera; para quando a mão para, quando o contador
    de objetos novos passa do limite ou quando a espera passa do tempo."""
    estado: dict = {}
    assert coleta_lixo.adiar_coleta(estado, 0.0, mao_no_mouse=False) is False
    assert coleta_lixo.adiar_coleta(estado, 1.0, mao_no_mouse=True) is True
    assert coleta_lixo.adiar_coleta(estado, 1.0 + coleta_lixo.ADIAR_ATE_S / 2, mao_no_mouse=True) is True
    assert coleta_lixo.adiar_coleta(estado, 1.0 + coleta_lixo.ADIAR_ATE_S + 0.5, mao_no_mouse=True) is False
    assert coleta_lixo.adiar_coleta(estado, 30.0, mao_no_mouse=True) is True       # recomeça a contar
    monkeypatch.setattr(coleta_lixo, "ADIAR_ATE_OBJETOS", -1)
    assert coleta_lixo.adiar_coleta(estado, 30.5, mao_no_mouse=True) is False      # memória: coleta já


def _subir_contadores() -> None:
    """Contadores das gerações 1 e 2 acima do limiar 1, com ciclos sobrevivendo nas gerações novas."""
    vivos = []
    for g in (1, 1, 0, 0):
        vivos += [_No() for _ in range(200)]
        _alocar_ciclos(200)
        gc.collect(g)
    _alocar_ciclos(200)
    _subir_contadores.vivos = vivos


def test_completa_so_quando_os_novos_passam_de_um_quarto_dos_antigos(automatica_ligada, monkeypatch):
    """VE.13: com o contador da geração 2 acima do limiar, a coleta completa só sai quando os sobreviventes novos
    passam de 25 % dos objetos que já estavam na geração mais velha (a regra do coletor automático do Python);
    senão, sai a da geração 1. Oráculo: a regra `long_lived_pending > long_lived_total / 4` do CPython (gcmodule.c)."""
    with coleta_lixo.sem_coleta_automatica():
        gc.collect()
        limiares = gc.get_threshold()
        try:
            gc.set_threshold(10, 1, 1)
            monkeypatch.setattr(coleta_lixo, "_longas", 1_000_000)
            monkeypatch.setattr(coleta_lixo, "_pendentes", 10)
            _subir_contadores()
            assert gc.get_count()[2] > 1 and gc.get_count()[1] > 1
            assert coleta_lixo.coletar_se_preciso() == 1  # poucos novos: só a geração 1
            assert coleta_lixo._pendentes > 10            # os sobreviventes contam como novos
            monkeypatch.setattr(coleta_lixo, "_pendentes", 300_000)
            _subir_contadores()
            assert gc.get_count()[2] > 1
            assert coleta_lixo.coletar_se_preciso() == 2  # mais de 25 %: a completa
            assert coleta_lixo._pendentes == 0
            assert coleta_lixo._longas == len(gc.get_objects(2))
        finally:
            gc.set_threshold(*limiares)


def test_contagem_nao_quebra_a_tupla_que_outra_linha_monta():
    """23/12/2026: `len(gc.get_objects(k))` na linha da interface dava SystemError (tupleobject.c) no `tuple(...)` de um
    cálculo noutra linha: em 25 s, 855 erros na forma antiga e nenhum nesta."""
    import threading
    import time
    from estructo_ui import coleta_lixo
    erros, parar = [], threading.Event()

    def calculo():
        while not parar.is_set():
            try:
                tuple(k * 1.0 for k in range(12))
            except SystemError as erro:
                erros.append(erro)
    linha = threading.Thread(target=calculo)
    linha.start()
    fim = time.monotonic() + 3.0
    try:
        while time.monotonic() < fim:
            assert coleta_lixo._objetos(range(3)) > 0
    finally:
        parar.set()
        linha.join()
    assert not erros
