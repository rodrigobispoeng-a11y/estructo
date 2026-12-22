"""IU.F162 (22/12/2026, frente do modelador): o recorte da edição e as malhas dos poucos lotes de um comando são a
resposta dele e não esperam a calma da entrada do IU.F117 (no notebook o 3D ficava ~270 ms atrás do comando com o
recorte custando 8–16 ms de CPU); continuam cedendo à tela num bloco de verdade.

Oráculo: o relógio, como no teste do IU.F117. Depois de um aviso de entrada, `ceder()` dentro de
`resposta_do_comando` não espera; fora dele espera a calma; com a tela ocupada (acordada há mais que o limiar),
espera nos dois. A `Cena3D` manda o recorte da edição como resposta e a montagem da cena não."""
from __future__ import annotations

import threading
import time

import pytest

from estructo import cena3d as c3
from estructo import prioridade


@pytest.fixture
def tela():
    prioridade.instalar()
    yield
    prioridade.desinstalar()


def _cede_numa_linha_de_fundo(resposta: bool) -> float:
    esperou: list[float] = []

    def fundo():
        prioridade.baixa_prioridade()
        time.sleep(0.02)
        esperou.append(prioridade.resposta_do_comando(prioridade.ceder) if resposta else prioridade.ceder())

    t = threading.Thread(target=fundo)
    t.start()
    fim = time.perf_counter() + 5
    while not esperou and time.perf_counter() < fim:
        time.sleep(0.005)    # não `join`: a tela parada numa espera do Python faz a linha de fundo seguir (M11)
    t.join(5)
    return esperou[0]


def test_resposta_do_comando_nao_espera_a_calma_da_entrada(tela, monkeypatch):
    monkeypatch.setattr(prioridade, "CALMA_ENTRADA_S", 0.3)
    prioridade.tela_parada()
    prioridade.entrada_do_usuario()
    assert _cede_numa_linha_de_fundo(resposta=True) < 0.01
    prioridade.entrada_do_usuario()
    assert _cede_numa_linha_de_fundo(resposta=False) >= 0.2           # a conta longa segue esperando a calma


def test_resposta_do_comando_cede_a_tela_ocupada(tela, monkeypatch):
    monkeypatch.setattr(prioridade, "ESPERA_MAX_S", 0.15)
    prioridade.tela_acordou()                                          # a tela num bloco que não termina
    assert _cede_numa_linha_de_fundo(resposta=True) >= 0.1
    prioridade.tela_parada()


def test_desligada_volta_a_esperar_a_calma(tela, monkeypatch):
    monkeypatch.setattr(prioridade, "CALMA_ENTRADA_S", 0.3)
    monkeypatch.setattr(prioridade, "RESPOSTA_SEM_CALMA", False)
    prioridade.tela_parada()
    prioridade.entrada_do_usuario()
    assert _cede_numa_linha_de_fundo(resposta=True) >= 0.2


def test_marca_so_durante_a_resposta():
    vistos = []
    prioridade.resposta_do_comando(lambda: vistos.append(prioridade._local.sem_calma))
    assert vistos == [True] and not getattr(prioridade._local, "sem_calma", False)


def test_cena_manda_o_recorte_da_edicao_como_resposta(monkeypatch):
    from tests.test_cena3d_edicao_igual_abrir_iuf36 import _edificio
    from estructo.modelo import comandos as cm

    marcas: list[bool] = []
    original = c3.recortar_encontros

    def espia(prismas, somente=None):
        marcas.append(getattr(prioridade._local, "sem_calma", False))
        return original(prismas, somente)

    monkeypatch.setattr(c3, "recortar_encontros", espia)
    e = _edificio()
    cena = c3.Cena3D()
    cena.recorte_em_segundo_plano = True
    cena.carregar(e)
    cena.iniciar_recorte()
    cena.concluir_recorte(esperar=True)                               # a montagem: conta longa, com a calma
    dif = cm.mover(e, [e.pilares[0].id], 0.02, 0.0)
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    antes = len(marcas)
    cena.iniciar_recorte()
    cena.concluir_recorte(esperar=True)
    assert marcas[antes:] == [True]
    assert not any(marcas[:antes])
