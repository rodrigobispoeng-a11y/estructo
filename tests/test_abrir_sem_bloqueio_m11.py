"""M11 (13/12/2026, Eng. Rodrigo: modelador sempre abaixo de 100 ms): o bloqueio logo depois de abrir a obra.

Oráculos independentes do código novo:
- conferência dos documentos feita na leitura: a lista de `validar(projeto)` sem memo nenhum (a conta de sempre);
- prioridade cooperativa: o relógio (a linha de fundo espera enquanto a tela está ocupada e volta quando ela para),
  o resultado da conta na própria linha da tela (mesmo resultado, prisma a prisma) e a ausência de espera mútua
  quando a tela espera a própria linha de fundo (`Future.result` volta antes do limite);
- coletor: as chamadas a `gc.freeze`/`gc.unfreeze` e a regra de só recongelar depois de uma coleta completa.
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from estructo import prioridade
from estructo.modelo import arquivo, validar
from estructo.modelo.comandos import Historico

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


# --- conferência dos documentos na leitura ------------------------------------------------------------------------
def test_leitura_confere_os_documentos_e_a_lista_e_a_mesma():
    from estructo_ui.principal.processamento import _ler_e_preparar
    from estructo.modelo.documentos_sob_demanda import pendentes_no_projeto
    aberto, memo = _ler_e_preparar(EXEMPLO)
    projeto = aberto.projeto
    # M10 (D-1950, 13/12/2026): os documentos chegam sem montar; a conferência de cada um vem com a montagem
    assert pendentes_no_projeto(projeto) == sum(len(e.documentos) for e in projeto.edificios) > 0
    sem_memo = validar(arquivo.abrir(EXEMPLO))                 # oráculo: a conta de sempre, noutra cópia do arquivo
    assert validar(projeto, memo_documentos=memo) == sem_memo
    documentos = [d for e in projeto.edificios for d in e.documentos]      # monta todos
    assert documentos, "o exemplo precisa ter documentos de desenho"
    assert validar(projeto, memo_documentos=memo) == sem_memo
    h = Historico(projeto)
    h.validar_agora(logo_a_seguir=True)
    assert h.problemas(memo) == sem_memo                       # o caminho da lista de ocorrências da janela


def test_janela_usa_o_memo_que_veio_da_leitura(qapp):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.principal.processamento import _ler_e_preparar
    aberto, memo = _ler_e_preparar(EXEMPLO)
    janela = JanelaPrincipal()
    try:
        janela.definir_projeto(aberto.projeto, str(EXEMPLO), memo)
        assert janela.memo_documentos() is memo
        janela.definir_projeto(arquivo.abrir(EXEMPLO), str(EXEMPLO))     # outro projeto: memo novo, vazio
        assert janela.memo_documentos() is not memo
    finally:
        janela.definir_projeto(None)
        janela.close()
        janela.deleteLater()


# --- prioridade cooperativa -----------------------------------------------------------------------------------------
@pytest.fixture
def tela():
    prioridade.instalar()
    yield
    prioridade.desinstalar()


def _numa_linha_de_fundo(funcao):
    with ThreadPoolExecutor(max_workers=1, initializer=prioridade.baixa_prioridade) as ex:
        return ex.submit(funcao)


def test_ceder_nao_faz_nada_sem_a_tela_na_linha_da_tela_e_em_linha_comum(tela):
    prioridade.desinstalar()
    prioridade.tela_acordou()
    with ThreadPoolExecutor(max_workers=1, initializer=prioridade.baixa_prioridade) as ex:
        assert ex.submit(prioridade.ceder).result(timeout=5) == 0.0        # sem a tela instalada
    prioridade.instalar()
    prioridade.tela_acordou()
    time.sleep(0.02)
    assert prioridade.ceder() == 0.0                                       # a própria linha da tela
    comum = []
    t = threading.Thread(target=lambda: comum.append(prioridade.ceder()))
    t.start()
    t.join(5)
    assert comum == [0.0]                                                  # linha sem `baixa_prioridade`


def test_linha_de_fundo_espera_a_tela_parar(tela):
    prioridade.tela_acordou()
    time.sleep(0.02)                                 # ocupada há mais que o limiar
    esperou = []
    pronta = threading.Event()

    def fundo():
        prioridade.baixa_prioridade()
        pronta.set()
        time.sleep(0.03)                             # a tela já saiu do `pronta.wait` (lá ela esperaria esta linha)
        esperou.append(prioridade.ceder())

    t = threading.Thread(target=fundo)
    t.start()
    pronta.wait(5)
    time.sleep(0.15)                                 # a tela trabalha (o quadro dela não é uma espera do Python)
    prioridade.tela_parada()
    t.join(5)
    assert esperou and 0.1 <= esperou[0] < prioridade.ESPERA_MAX_S


def test_sem_espera_mutua_quando_a_tela_espera_a_linha_de_fundo(tela):
    prioridade.tela_acordou()
    time.sleep(0.02)
    with ThreadPoolExecutor(max_workers=1, initializer=prioridade.baixa_prioridade) as ex:
        t0 = time.perf_counter()
        futuro = ex.submit(lambda: (time.sleep(0.03), prioridade.ceder())[1])
        esperou = futuro.result(timeout=5)           # a tela parada no `result`: a linha de fundo segue
        assert time.perf_counter() - t0 < 0.5
        assert esperou < 0.05


def test_espera_tem_limite(tela, monkeypatch):
    monkeypatch.setattr(prioridade, "ESPERA_MAX_S", 0.1)
    prioridade.tela_acordou()
    time.sleep(0.02)
    esperou = []

    def fundo():
        prioridade.baixa_prioridade()
        time.sleep(0.03)                             # a tela já saiu do `start` (lá ela esperaria esta linha)
        esperou.append(prioridade.ceder())

    t = threading.Thread(target=fundo)
    t.start()
    time.sleep(0.3)                                  # a tela nunca para e não espera ninguém do Python
    t.join(5)
    prioridade.tela_parada()
    assert esperou and 0.09 <= esperou[0] < 0.3


def test_conta_na_linha_de_fundo_que_cede_da_o_mesmo_resultado(tela):
    from estructo.geometria.encontros import _recortar_encontros
    from estructo.geometria.malha3d import _malha_de_prismas
    from estructo.geometria.solidos import solidos_do_edificio
    edificio = arquivo.abrir(EXEMPLO).edificios[0]
    na_tela = solidos_do_edificio(edificio)
    prismas = [p for lista in na_tela.values() for p in lista]
    recorte_na_tela = _recortar_encontros(prismas, None)
    malha_na_tela = _malha_de_prismas(prismas)

    def conta():
        s = solidos_do_edificio(edificio)
        return s, _recortar_encontros([p for lista in s.values() for p in lista], None), _malha_de_prismas(prismas)

    prioridade.tela_acordou()
    time.sleep(0.02)
    with ThreadPoolExecutor(max_workers=1, initializer=prioridade.baixa_prioridade) as ex:
        futuro = ex.submit(conta)
        time.sleep(0.1)                              # a tela ocupada: a conta espera parada
        assert not futuro.done()
        prioridade.tela_parada()
        solidos, recorte, malha = futuro.result(timeout=60)
    assert solidos == na_tela
    assert recorte == recorte_na_tela
    for campo in ("pontos", "triangulos", "arestas", "elemento"):
        assert (getattr(malha, campo) == getattr(malha_na_tela, campo)).all()


# --- coletor de lixo ------------------------------------------------------------------------------------------------
@pytest.fixture
def coletor(monkeypatch):
    from estructo_ui import coleta_lixo
    chamadas: list[str] = []
    monkeypatch.setattr(coleta_lixo, "_congelar_projetos", True)
    monkeypatch.setattr(coleta_lixo, "_houve_projeto", False)
    monkeypatch.setattr(coleta_lixo, "_recongelar", False)
    monkeypatch.setattr(coleta_lixo, "_instalado", coleta_lixo._instalado or object())
    monkeypatch.setattr(coleta_lixo.gc, "freeze", lambda: chamadas.append("freeze"))
    monkeypatch.setattr(coleta_lixo.gc, "unfreeze", lambda: chamadas.append("unfreeze"))
    monkeypatch.setattr(coleta_lixo.gc, "collect", lambda g=2: chamadas.append(f"collect{g}") or 0)
    # A coleta é de mentira: nenhum objeto vai para a geração mais velha, então a regra dos 25 % (VE.13) não segura
    # a completa seguinte.
    monkeypatch.setattr(coleta_lixo, "_longas", 0)
    monkeypatch.setattr(coleta_lixo, "_pendentes", 0)
    monkeypatch.setattr(coleta_lixo.gc, "get_objects", lambda g=None: [])
    return coleta_lixo, chamadas


def test_primeiro_projeto_congela_e_a_troca_so_recongela_depois_da_coleta_completa(coletor, monkeypatch):
    coleta_lixo, chamadas = coletor
    assert coleta_lixo.congelar_projeto(None) is False and chamadas == []      # sem projeto: nada
    assert coleta_lixo.congelar_projeto(object()) is True and chamadas == ["freeze"]
    assert coleta_lixo.congelar_projeto(object()) is False and chamadas == ["freeze", "unfreeze"]
    limiares = (700, 10, 10)
    monkeypatch.setattr(coleta_lixo.gc, "get_threshold", lambda: limiares)
    monkeypatch.setattr(coleta_lixo.gc, "get_count", lambda: (0, 0, 0))
    assert coleta_lixo.coletar_se_preciso() == -1 and chamadas[-1] == "unfreeze"   # abaixo dos limiares: nada
    monkeypatch.setattr(coleta_lixo.gc, "get_count", lambda: (701, 0, 0))
    # VE.14: com o recongelamento pendente, a coleta que ia sair (a da geração 0) já é a completa
    assert coleta_lixo.coletar_se_preciso() == 2
    assert chamadas[-2:] == ["collect2", "freeze"]             # depois da completa, o que sobrou está vivo
    assert coleta_lixo.coletar_se_preciso() == 0
    assert chamadas[-1] == "collect0"                          # recongela uma vez só; depois, a parcial de sempre


def test_sem_a_opcao_do_programa_nada_muda(coletor, monkeypatch):
    coleta_lixo, chamadas = coletor
    monkeypatch.setattr(coleta_lixo, "_congelar_projetos", False)
    assert coleta_lixo.congelar_projeto(object()) is False and chamadas == []


def test_coleta_adiada_durante_a_leitura(coletor, monkeypatch):
    coleta_lixo, chamadas = coletor
    monkeypatch.setattr(coleta_lixo.gc, "get_threshold", lambda: (700, 10, 10))
    monkeypatch.setattr(coleta_lixo.gc, "get_count", lambda: (701, 11, 11))
    with coleta_lixo.adiada():
        assert coleta_lixo.coletar_se_preciso() == -1
    assert chamadas == []
    assert coleta_lixo.coletar_se_preciso() == 2


def test_app_liga_a_prioridade_e_o_congelamento():
    texto = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")
    assert texto.index("coleta_lixo.congelar_projetos()") > texto.index("coleta_lixo.instalar(app)")
    assert "prioridade_tela.instalar()" in texto


# --- VE.14: resultados guardados do global e do visualizador ------------------------------------------------------
def test_resultados_guardados_congelam_uma_vez_depois_da_completa(coletor, monkeypatch):
    """VE.14: `congelar_resultados` só marca; o freeze sai logo depois da próxima coleta completa (o que sobrou está
    vivo), uma vez, e antes da contagem dos 25 % (VE.13), para o congelado não contar entre os antigos."""
    coleta_lixo, chamadas = coletor
    ordem: list[str] = []
    monkeypatch.setattr(coleta_lixo, "_contar_longas", lambda *a: ordem.append("contar"))
    monkeypatch.setattr(coleta_lixo.gc, "freeze", lambda: (chamadas.append("freeze"), ordem.append("freeze")))
    assert coleta_lixo.congelar_resultados() is True and chamadas == []
    monkeypatch.setattr(coleta_lixo.gc, "get_threshold", lambda: (700, 10, 10))
    monkeypatch.setattr(coleta_lixo.gc, "get_count", lambda: (0, 0, 0))
    assert coleta_lixo.coletar_se_preciso() == -1 and chamadas == []                # nenhum limiar: nada
    monkeypatch.setattr(coleta_lixo.gc, "get_count", lambda: (701, 0, 0))
    assert coleta_lixo.coletar_se_preciso() == 2                    # a parcial que ia sair vira a completa
    assert chamadas == ["collect2", "freeze"] and ordem == ["freeze", "contar"]
    assert coleta_lixo.coletar_se_preciso() == 0 and chamadas[-1] == "collect0"     # uma vez só


def test_resultados_sem_a_opcao_do_programa_nada_muda(coletor, monkeypatch):
    coleta_lixo, _chamadas = coletor
    monkeypatch.setattr(coleta_lixo, "_congelar_projetos", False)
    assert coleta_lixo.congelar_resultados() is False and coleta_lixo._recongelar is False

