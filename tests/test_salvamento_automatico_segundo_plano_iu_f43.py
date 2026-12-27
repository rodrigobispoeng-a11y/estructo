"""IU.F43 (11/12/2026, fluidez do salvar): o salvamento automático (J.23) gravava na linha da interface, a tela parada
0,85 s a cada intervalo na OBRA-7. Agora o texto do projeto sai noutra linha e só vale se nenhum comando mudou o
modelo no meio; a versão anterior e o arquivo novo são gravados noutra linha. Teste de tela e de arquivo, sem cálculo;
oráculos: o arquivo igual byte a byte ao do salvar na linha da interface, o conteúdo da versão anterior, as linhas em
que o texto e a gravação rodam, e o modelo editado no meio que não entra no arquivo."""
from __future__ import annotations

import copy
import threading
from pathlib import Path

import pytest


@pytest.fixture
def janela(qtbot, tmp_path):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                                     Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    caminho = tmp_path / ("Obra" + arquivo.EXTENSAO)
    arquivo.salvar(Projeto(obra=Obra("Obra", autores=["A"]), edificios=[e]), caminho)
    j.definir_projeto(arquivo.abrir(caminho), caminho)
    j.pavimento_atual = j.projeto.edificios[0].pavimentos[1].id
    return j


def _esperar(qtbot, j):
    qtbot.waitUntil(lambda: getattr(j, "_salvamento_automatico", None) is None, timeout=20000)


def test_preparar_gravacao_da_o_mesmo_arquivo_que_salvar(tmp_path):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import arquivo
    from estructo.modelo.elementos import Pilar
    pav = Pavimento("Térreo", 0.0, 3.0, "Térreo")
    e = Edificio("Torre", "Residencial", pavimentos=[pav])
    e.pilares.append(Pilar("P1", x=1.0, y=2.0, nasce_pavimento_id=pav.id, morre_pavimento_id=pav.id))
    p = Projeto(obra=Obra("Obra", autores=["A"]), edificios=[e])
    gravar = arquivo.preparar_gravacao(p, {})
    e.pilares.append(Pilar("P2", x=5.0, y=2.0, nasce_pavimento_id=pav.id, morre_pavimento_id=pav.id))         # mudou depois do retrato: não entra
    gravar(tmp_path / "a.estr")
    e.pilares.pop()
    arquivo.salvar(p, tmp_path / "b.estr")
    assert (tmp_path / "a.estr").read_bytes() == (tmp_path / "b.estr").read_bytes()
    assert [x.nome for x in arquivo.abrir(tmp_path / "a.estr").edificios[0].pilares] == ["P1"]


def test_salvamento_automatico_noutra_linha_igual_ao_da_tela(janela, qtbot, tmp_path, monkeypatch):
    from estructo.modelo import arquivo
    caminho = Path(janela.caminho_projeto)
    antes = caminho.read_bytes()
    linhas = []
    original = arquivo.preparar_gravacao
    monkeypatch.setattr(arquivo, "preparar_gravacao", lambda *a, **k: (linhas.append(threading.current_thread().name),
                                                                       original(*a, **k))[1])
    janela.inserir_pilar()
    assert janela.salvar_automatico(segundo_plano=True) is None
    assert janela._salvamento_automatico is not None and janela.ha_alteracoes()     # ainda gravando
    _esperar(qtbot, janela)
    assert linhas == ["salvamento-automatico"]
    assert not janela.ha_alteracoes() and "Salvo automaticamente" in janela.statusBar().currentMessage()
    assert caminho.read_bytes() == arquivo.salvar(janela.projeto, tmp_path / "ref.estr").read_bytes()
    versoes = sorted((tmp_path / "Obra_versoes").iterdir())
    assert [v.name for v in versoes] == ["Obra.0001" + arquivo.EXTENSAO] and versoes[0].read_bytes() == antes


def test_comando_no_meio_descarta_o_texto_e_tenta_de_novo(janela, qtbot, monkeypatch):
    """O usuário edita enquanto o texto é lido: nada é gravado (o retrato pode estar pela metade), o projeto continua
    alterado e o salvamento volta mais tarde, com o modelo novo."""
    from estructo.modelo import arquivo
    caminho = Path(janela.caminho_projeto)
    antes = caminho.read_bytes()
    pode_seguir = threading.Event()
    original = arquivo.preparar_gravacao

    def lento(*a, **k):
        pode_seguir.wait(10)
        return original(*a, **k)
    monkeypatch.setattr(arquivo, "preparar_gravacao", lento)
    monkeypatch.setattr(type(janela), "NOVA_TENTATIVA_SALVAMENTO_MS", 50)
    janela.inserir_pilar()
    janela.salvar_automatico(segundo_plano=True)
    janela.inserir_pilar()                                   # comando com o texto em curso
    pode_seguir.set()
    qtbot.waitUntil(lambda: not janela.ha_alteracoes(), timeout=20000)   # a nova tentativa grava os dois
    _esperar(qtbot, janela)
    assert caminho.read_bytes() != antes
    assert len(arquivo.abrir(caminho).edificios[0].pilares) == 2


def test_comando_durante_a_gravacao_fica_para_o_proximo(janela, qtbot, monkeypatch):
    """O texto valeu (retrato inteiro), mas houve comando enquanto o disco era gravado: o arquivo tem o retrato e o
    projeto continua alterado (nada marcado como salvo)."""
    from estructo_ui import versoes as ver
    from estructo.modelo import arquivo
    caminho = Path(janela.caminho_projeto)
    pode_seguir = threading.Event()
    original = ver.guardar_versao

    def lento(*a, **k):
        pode_seguir.wait(10)
        return original(*a, **k)
    monkeypatch.setattr(ver, "guardar_versao", lento)
    janela.inserir_pilar()
    janela.salvar_automatico(segundo_plano=True)
    qtbot.waitUntil(lambda: janela._salvamento_automatico.fase == "disco", timeout=20000)
    janela.inserir_pilar()
    pode_seguir.set()
    _esperar(qtbot, janela)
    assert len(arquivo.abrir(caminho).edificios[0].pilares) == 1
    assert janela.ha_alteracoes()


def test_ctrl_s_e_fechar_esperam_o_salvamento_em_curso(janela, qtbot, monkeypatch):
    from estructo.modelo import arquivo
    pode_seguir = threading.Event()
    original = arquivo.preparar_gravacao

    def lento(*a, **k):
        pode_seguir.wait(10)
        return original(*a, **k)
    monkeypatch.setattr(arquivo, "preparar_gravacao", lento)
    janela.inserir_pilar()
    janela.salvar_automatico(segundo_plano=True)
    s = janela._salvamento_automatico
    threading.Timer(0.2, pode_seguir.set).start()
    assert janela.salvar_projeto()                          # espera o automático e salva de novo
    assert janela._salvamento_automatico is None and not s.linha.is_alive()
    assert len(arquivo.abrir(janela.caminho_projeto).edificios[0].pilares) == 1
    janela.inserir_pilar()
    pode_seguir.clear()
    janela.salvar_automatico(segundo_plano=True)
    s = janela._salvamento_automatico
    pode_seguir.set()
    janela.close()
    assert not s.linha.is_alive() and janela._salvamento_automatico is None
    assert len(arquivo.abrir(janela.caminho_projeto).edificios[0].pilares) == 2


def test_falha_no_disco_vai_a_barra_sem_caixa(janela, qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from estructo.modelo import arquivo
    caixas = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: caixas.append(a))
    original = arquivo.preparar_gravacao

    def gravar_que_falha(*a, **k):
        original(*a, **k)

        def falha(_caminho):
            raise OSError("disco cheio")
        return falha
    monkeypatch.setattr(arquivo, "preparar_gravacao", gravar_que_falha)
    janela.inserir_pilar()
    janela.salvar_automatico(segundo_plano=True)
    _esperar(qtbot, janela)
    assert caixas == [] and "disco cheio" in janela.statusBar().currentMessage()
    assert janela.ha_alteracoes()


def test_configuracao_durante_a_gravacao_tambem_fica_para_o_proximo(janela, qtbot, monkeypatch):
    """26/12/2026: o estilo do 3D (configuração que não muda a revisão) trocado durante a gravação saía marcado como salvo sem estar no arquivo."""
    from estructo_ui.janelas.estilos_3d import SubstituirEstilo3D
    from estructo_ui import versoes as ver
    pode_seguir, original = threading.Event(), ver.guardar_versao
    monkeypatch.setattr(ver, "guardar_versao", lambda *a, **k: (pode_seguir.wait(10), original(*a, **k))[1])
    janela.inserir_pilar()
    janela.salvar_automatico(segundo_plano=True)
    qtbot.waitUntil(lambda: janela._salvamento_automatico.fase == "disco", timeout=20000)
    janela._configurar(SubstituirEstilo3D(janela.projeto, copy.deepcopy(janela.projeto.estilo_3d)))
    pode_seguir.set()
    _esperar(qtbot, janela)
    assert janela.ha_alteracoes()
