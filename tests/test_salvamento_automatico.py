"""J.23 (pedidos do Eng. Rodrigo, 11/11/2026 22h32 e 22h33): salvamento automático incremental no intervalo das
configurações gerais e pergunta ao sair do modelador com alterações. Teste de tela e de arquivos, sem cálculo;
oráculo: os nomes e o conteúdo das versões escritos à mão."""
from pathlib import Path

import pytest

from estructo_ui import versoes as ver


def test_versoes_numeradas_crescem_e_guardam_as_ultimas(tmp_path):
    obra = tmp_path / "Obra.estr"
    assert ver.guardar_versao(obra, 3) is None                    # primeira gravação: nada a guardar
    for k in range(1, 6):
        obra.write_text(f"conteudo {k}")
        assert ver.guardar_versao(obra, 3).name == f"Obra.{k:04d}.estr"
    nomes = [p.name for _, p in ver.versoes(obra)]
    assert nomes == ["Obra.0003.estr", "Obra.0004.estr", "Obra.0005.estr"]
    pasta = tmp_path / "Obra_versoes"
    assert sorted(p.name for p in pasta.iterdir()) == nomes        # numa pasta só delas
    assert (pasta / "Obra.0005.estr").read_text() == "conteudo 5"
    (tmp_path / "Outra.0009.estr").write_text("x")                # versão de outro projeto não conta
    obra.write_text("conteudo 6")
    assert ver.guardar_versao(obra, 3).name == "Obra.0006.estr"
    assert (tmp_path / "Outra.0009.estr").exists()


def test_poda_nao_apaga_arquivos_do_usuario_com_nome_parecido(tmp_path):
    """Revisão do J.23: um projeto `Obra.2025.estr` ou uma cópia manual `Obra.0001.estr` na mesma pasta não são versões
    e continuam lá depois de muitas gravações, mesmo guardando só a última."""
    obra = tmp_path / "Obra.estr"
    alheios = {"Obra.2025.estr": "outro projeto", "Obra.0001.estr": "copia manual"}
    for nome, texto in alheios.items():
        (tmp_path / nome).write_text(texto)
    for k in range(1, 5):
        obra.write_text(f"conteudo {k}")
        assert ver.guardar_versao(obra, 1).name == f"Obra.{k:04d}.estr"
    for nome, texto in alheios.items():
        assert (tmp_path / nome).read_text() == texto
    assert [p.name for _, p in ver.versoes(obra)] == ["Obra.0004.estr"]


def test_projeto_com_ponto_no_nome(tmp_path):
    obra = tmp_path / "Obra.0003.estr"
    obra.write_text("a")
    destino = ver.guardar_versao(obra, 2)
    assert destino == tmp_path / "Obra.0003_versoes" / "Obra.0003.0001.estr" and obra.read_text() == "a"


def test_preferencias_do_salvamento_gravam_e_recusam_valor_fora(tmp_path):
    from PySide6.QtCore import QSettings
    from estructo_ui import preferencias as pref
    cfg = QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat)
    p = pref.Preferencias(salvamento_automatico=False, intervalo_salvamento=30, versoes_salvamento=10)
    pref.gravar(cfg, p)
    lido = pref.ler(cfg)
    assert (lido.salvamento_automatico, lido.intervalo_salvamento, lido.versoes_salvamento) == (False, 30, 10)
    cfg.setValue("preferencias/intervalo_salvamento", 7)
    assert pref.ler(cfg).intervalo_salvamento == 10                  # fora das opções: volta ao padrão


def test_janela_de_configuracoes_tem_o_salvamento(qtbot, tmp_path):
    from PySide6.QtCore import QSettings
    from estructo_ui.comandos import RegistroComandos
    from estructo_ui.janelas.configuracoes import JanelaConfiguracoes
    from estructo_ui.preferencias import Preferencias
    j = JanelaConfiguracoes(Preferencias(), RegistroComandos(QSettings(str(tmp_path / "r.ini"),
                                                                       QSettings.Format.IniFormat)))
    qtbot.addWidget(j)
    j.intervalo_salvamento.setCurrentIndex(j.intervalo_salvamento.findData(5))
    j.versoes.setCurrentIndex(j.versoes.findData(20))
    p = j.preferencias()
    assert (p.salvamento_automatico, p.intervalo_salvamento, p.versoes_salvamento) == (True, 5, 20)
    j.salvamento.setChecked(False)
    assert not j.intervalo_salvamento.isEnabled() and not j.preferencias().salvamento_automatico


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
    proj = Projeto(obra=Obra("Obra", autores=["A"]), edificios=[e])
    arquivo.salvar(proj, caminho)
    j.definir_projeto(arquivo.abrir(caminho), caminho)
    j.pavimento_atual = j.projeto.edificios[0].pavimentos[1].id
    return j


def test_salvar_automatico_grava_e_guarda_a_versao_anterior(janela):
    from estructo.modelo import arquivo
    caminho = Path(janela.caminho_projeto)
    assert janela.salvar_automatico() is None                       # nada alterado: não grava
    janela.inserir_pilar()
    versao = janela.salvar_automatico()
    assert versao is not None and versao.name == "Obra.0001" + arquivo.EXTENSAO
    assert not janela.ha_alteracoes()
    assert len(arquivo.abrir(caminho).edificios[0].pilares) == 1     # o arquivo tem o pilar
    assert len(arquivo.abrir(versao).edificios[0].pilares) == 0      # a versão é o de antes
    janela.barra_opcoes.comando = "modelagem.viga"                   # comando em curso: espera
    janela.inserir_pilar()
    assert janela.salvar_automatico() is None and janela.ha_alteracoes()
    janela.barra_opcoes.comando = None
    from types import SimpleNamespace
    planta = SimpleNamespace(comando="medir")                        # comando da própria planta (cota, medir)
    janela._plantas = lambda: [planta]
    assert janela.salvar_automatico() is None and janela.ha_alteracoes()
    del janela._plantas                                              # sem comando: grava
    assert janela.salvar_automatico() is not None


def test_erro_no_salvamento_automatico_nao_abre_caixa(janela, monkeypatch):
    from estructo.modelo import arquivo
    from PySide6.QtWidgets import QMessageBox
    caixas = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: caixas.append(a))
    def falha(*_a, **_k):
        raise OSError("disco cheio")
    monkeypatch.setattr(arquivo, "salvar", falha)
    janela.inserir_pilar()
    assert janela.salvar_automatico() is None
    assert caixas == [] and "disco cheio" in janela.statusBar().currentMessage()
    assert janela.ha_alteracoes()


def test_temporizador_segue_as_configuracoes(janela):
    from dataclasses import replace
    janela.preferencias = replace(janela.preferencias, salvamento_automatico=True, intervalo_salvamento=15)
    janela._configurar_recuperacao()
    assert janela.temporizador_salvamento.isActive() and janela.temporizador_salvamento.interval() == 15 * 60_000
    janela.preferencias = replace(janela.preferencias, salvamento_automatico=False)
    janela._configurar_recuperacao()
    assert not janela.temporizador_salvamento.isActive()


@pytest.mark.parametrize("resposta, fecha, salvo", [("salvar", True, True), ("fechar", True, False),
                                                     ("cancelar", False, False)])
def test_sair_do_modelador_com_alteracoes_pergunta(janela, monkeypatch, resposta, fecha, salvo):
    from estructo_ui.janela_principal import EditorEmConstrucao
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    indice = janela.abas_centrais.currentIndex()
    assert isinstance(janela.abas_centrais.widget(indice), EditorEmConstrucao)
    janela.inserir_pilar()
    perguntas = []
    monkeypatch.setattr(janela, "_perguntar_sair_do_modelador", lambda: perguntas.append(1) or resposta)
    antes = janela.abas_centrais.count()
    janela.fechar_editor(indice)
    assert perguntas == [1]
    assert (janela.abas_centrais.count() == antes - 1) == fecha
    assert (not janela.ha_alteracoes()) == salvo


def test_sair_do_modelador_sem_alteracoes_nao_pergunta(janela, monkeypatch):
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    monkeypatch.setattr(janela, "_perguntar_sair_do_modelador", lambda: pytest.fail("não devia perguntar"))
    antes = janela.abas_centrais.count()
    janela.fechar_editor(janela.abas_centrais.currentIndex())
    assert janela.abas_centrais.count() == antes - 1
