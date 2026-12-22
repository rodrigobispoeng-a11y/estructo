"""IU.F89 (14/12/2026, Eng. Rodrigo: «no modelador, abrir os parâmetros de visualização trava a tela por alguns
segundos»): as linhas de fundo (folhas, 3D) cedem a vez à tela também quando o aviso do despachante não chega a tempo,
e cedem dentro dos blocos do DXF e do recorte do 3D; o OK sem mudança não redesenha a planta.

Oráculos independentes do código novo:
- o relógio: sem batida da tela há mais que o limiar, a linha de fundo espera; a batida volta, ela segue;
- a sequência das esperas da linha de fundo escrita à mão (2, 4, 8, 16, 16 ms);
- o desenho do EM.9 feito na linha da tela (`_grupo_pelo_ezdxf`, oráculo do EM.9): o molde feito na linha de fundo,
  cedendo dentro dos blocos, sai com os mesmos itens, na mesma ordem;
- a malha do recorte feita na linha da tela, sem ceder.
"""
from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import pytest

from estructo import prioridade


@pytest.fixture
def tela():
    prioridade.instalar()
    yield
    prioridade.desinstalar()


def _fundo(funcao, resultado):
    def rodar():
        prioridade.baixa_prioridade()
        time.sleep(0.03)                              # a tela já saiu do `start` (lá ela esperaria esta linha)
        resultado.append(funcao())
    linha = threading.Thread(target=rodar)
    linha.start()
    return linha


def test_sem_batida_a_tela_esta_ocupada(tela):
    assert not prioridade.tela_ocupada()              # sem batida instalada, só os avisos do despachante valem
    prioridade.bater()
    assert not prioridade.tela_ocupada()
    agora = time.perf_counter()
    assert not prioridade.tela_ocupada(agora + prioridade.LIMIAR_BATIDA_S / 2)
    assert prioridade.tela_ocupada(agora + prioridade.LIMIAR_BATIDA_S + 0.001)
    prioridade.parar_batida()
    assert not prioridade.tela_ocupada(agora + 1.0)


def test_linha_de_fundo_espera_a_batida_voltar(tela):
    prioridade.bater()
    esperou = []
    linha = _fundo(prioridade.ceder, esperou)
    time.sleep(0.2)                                   # a tela num bloco longo: sem batida
    prioridade.bater()
    linha.join(5)
    assert esperou and 0.1 <= esperou[0] < prioridade.ESPERA_MAX_S


def test_espera_cada_vez_mais_devagar(tela, monkeypatch):
    passos = []

    class Relogio:
        perf_counter = staticmethod(time.perf_counter)

        @staticmethod
        def sleep(s):
            passos.append(round(s * 1000))
            time.sleep(s)

    monkeypatch.setattr(prioridade, "time", Relogio)
    monkeypatch.setattr(prioridade, "ESPERA_MAX_S", 0.04)
    prioridade.bater()
    resultado = []
    linha = _fundo(prioridade.ceder, resultado)
    while linha.is_alive():                           # a tela ocupada, sem esperar a linha (num `join` ela cederia)
        time.sleep(0.005)
    assert passos[:5] == [2, 4, 8, 16, 16]


def test_batida_ligada_pela_tela(qapp):
    from PySide6.QtCore import QEventLoop

    from estructo_ui import prioridade_tela
    prioridade_tela.desinstalar()
    assert prioridade_tela.instalar()
    try:
        # a batida vem do temporizador da tela: com o laço de eventos andando, ela aparece e se renova. Sem prazo
        # justo de relógio (o executor do CI para a linha por dezenas de ms): espera uma batida nova até 5 s
        inicio = time.perf_counter()
        fim = inicio + 5.0
        while time.perf_counter() < fim and (prioridade._ultima_batida or 0.0) <= inicio:
            qapp.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
            time.sleep(0.001)
        assert prioridade._ultima_batida is not None and prioridade._ultima_batida > inicio
        depois = time.perf_counter()
        while time.perf_counter() < depois + 5.0 and prioridade._ultima_batida <= depois:
            qapp.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
            time.sleep(0.001)
        assert prioridade._ultima_batida > depois           # e se renova (é periódica, não uma vez só)
    finally:
        prioridade_tela.desinstalar()
    assert prioridade._ultima_batida is None


def test_molde_feito_na_linha_de_fundo_cede_dentro_dos_blocos_e_sai_igual(qapp, monkeypatch):
    from estructo.desenho import saida_folha as sf
    from estructo_ui.folha import desenho_vista as dv
    from tests.test_folha_abre_na_hora_em9 import _assinatura   # GD.17: com a classe do Qt que desenha
    from tests.test_folha_abre_na_hora_em9 import _desenho_completo, _Doc, _Edificio, _semente
    ed = _Edificio()
    monkeypatch.setattr(dv, "chave_do_documento", lambda d, c=None, e=None: (d.id, d.revisao, id(e)))
    dv.esquecer_moldes()
    doc_dxf = _desenho_completo()
    monkeypatch.setattr(sf, "dxf_da_vista", lambda *a, **k: doc_dxf)
    dentro_do_bloco = []
    original = prioridade.ceder

    def ceder_contado():
        import traceback
        nomes = [q.name for q in traceback.extract_stack()]
        if "_ceder_se_fundo" in nomes and "draw_composite_entity" in nomes:
            dentro_do_bloco.append(1)
        return original()
    monkeypatch.setattr(prioridade, "ceder", ceder_contado)
    prioridade.instalar()
    try:
        prioridade.bater()
        resultado = []
        _semente(monkeypatch)
        linha = _fundo(lambda: dv.preparar_molde(_Doc(), None, ed), resultado)
        time.sleep(0.15)                              # a tela ocupada (sem batida): a linha espera no 1º ponto
        assert resultado == []
        while linha.is_alive():                       # a tela livre: bate até a linha acabar
            prioridade.bater()
            linha.join(0.005)
    finally:
        prioridade.desinstalar()
    assert resultado == [True]
    assert dentro_do_bloco                            # cedeu no meio de um bloco, não só entre entidades
    copia = dv.grupo_do_documento(_Doc(), edificio=ed)
    _semente(monkeypatch)
    oraculo = dv._grupo_pelo_ezdxf(_Doc(), edificio=ed)
    assert [_assinatura(i) for i in oraculo.childItems()] == [_assinatura(i) for i in copia.childItems()]
    dv.esquecer_moldes()


def test_recorte_cede_no_meio_e_sai_igual(tela, monkeypatch):
    import numpy as np

    from estructo.geometria import recorte_malha as rm
    from estructo.geometria.solidos import Prisma
    caixa = Prisma("m", "m", "Viga", "p", 0, ((0.0, 0.0), (4.0, 0.0), (4.0, 0.3), (0.0, 0.3)), (), 0.0, 0.5, False)
    furo = Prisma("c", "c", "Pilar", "p", 0, ((1.0, -0.1), (1.4, -0.1), (1.4, 0.4), (1.0, 0.4)), (), -0.1, 0.6, False)
    malha = rm.malha_do_solido(caixa)
    na_tela = rm.subtrair(*malha, [rm.cortador_do_prisma(furo)])
    chamadas = []
    original = prioridade.ceder
    monkeypatch.setattr(prioridade, "ceder", lambda: chamadas.append(1) or original())
    prioridade.bater()
    resultado = []
    linha = _fundo(lambda: rm.subtrair(*malha, [rm.cortador_do_prisma(furo)]), resultado)
    while linha.is_alive():
        prioridade.bater()
        linha.join(0.005)
    assert chamadas
    for a, b in zip(resultado[0], na_tela):
        assert np.array_equal(a, b)


def test_ok_sem_mudanca_nao_redesenha():
    from estructo_ui.janela_principal import JanelaPrincipal
    pedidos = []
    planta = SimpleNamespace(definir_parametros_visualizacao=pedidos.append)
    for alterado in (False, True):
        janela = SimpleNamespace(alterado=lambda a=alterado: a, valores=lambda: {"nomes": True})
        falsa = SimpleNamespace(_planta_de_trabalho=lambda: planta, executar_janela_parametros_planta=lambda p, j=janela: j)
        JanelaPrincipal.editar_parametros_planta(falsa, planta)
    assert pedidos == [{"nomes": True}]
