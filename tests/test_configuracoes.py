"""D.1: configurações do programa (preferências do usuário, atalhos, pastas, recuperação automática).

Tudo em QSettings no formato ini dentro do tmp_path (conftest); diálogos de arquivo neutralizados.
"""
import os
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

from estructo.modelo import Obra, Projeto, arquivo_provisorio
from estructo_ui import recuperacao
from estructo_ui.comandos import ConflitoDeAtalho, RegistroComandos, conflitos_de_atalho
from estructo_ui.desfazer import AlterarValor
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.configuracoes import ABAS_CONFIGURACOES, COL_SITUACAO, JanelaConfiguracoes
from estructo_ui.janelas.projeto import AssistenteNovoProjeto
from estructo_ui.janelas.recuperacao import ABRIR, DEPOIS, DESCARTAR, JanelaRecuperacao, caixa_confirmar_descarte
from estructo_ui import preferencias
from estructo_ui.preferencias import INTERVALO_PADRAO_MIN, Preferencias, valores_padrao


def pasta_documentos():
    return preferencias.pasta_documentos()      # a do conftest (tmp_path), não a real


@pytest.fixture
def configuracoes(tmp_path):
    return QSettings(str(tmp_path / "prefs.ini"), QSettings.Format.IniFormat)


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    return j


def _alterar_obra(j, nome="Alterada"):
    obra = j.projeto.obra
    j.pilha_desfazer.push(AlterarValor("Alterar obra", "obra", lambda: obra.nome,
                                       lambda v: setattr(obra, "nome", v), nome))


# --- preferências: persistência e leitura tolerante ---------------------------------------------
def test_padroes_sem_nada_gravado(configuracoes):
    v = Preferencias(configuracoes).ler()
    assert v == valores_padrao()
    assert v.perfil_unidades == "TQS" and v.idioma == "pt-BR" and v.tema == "claro"
    assert v.recuperacao_ativa and v.recuperacao_intervalo_min == INTERVALO_PADRAO_MIN
    assert set(v.pastas) == {"projetos", "bibliotecas", "exportacoes"}
    assert all(p == pasta_documentos() for p in v.pastas.values())


def test_gravar_e_reler_em_outra_sessao(configuracoes, tmp_path):
    novos = valores_padrao().com(perfil_unidades="SI", recuperacao_ativa=False, recuperacao_intervalo_min=3,
                                 recuperacao_pasta=str(tmp_path / "rec"),
                                 pastas={"projetos": str(tmp_path / "p"), "bibliotecas": str(tmp_path / "b"),
                                         "exportacoes": str(tmp_path / "e")})
    Preferencias(configuracoes).gravar(novos)
    outra_sessao = QSettings(configuracoes.fileName(), QSettings.Format.IniFormat)
    lidas = Preferencias(outra_sessao)
    assert lidas.ler() == novos
    assert lidas.corrigidas == []


def test_leitura_tolerante_volta_ao_padrao(configuracoes):
    lixo = {"perfil_unidades": "XYZ", "idioma": "en-US", "tema": "escuro", "recuperacao/ativa": "talvez",
            "recuperacao/intervalo_min": "abc", "recuperacao/pasta": "relativa/sem/raiz",
            "pastas/projetos": "", "pastas/bibliotecas": "12", "pastas/exportacoes": "nada"}
    for chave, valor in lixo.items():
        configuracoes.setValue(f"preferencias/{chave}", valor)
    configuracoes.sync()
    prefs = Preferencias(configuracoes)
    assert prefs.ler() == valores_padrao()
    assert sorted(prefs.corrigidas) == sorted(lixo)


@pytest.mark.parametrize("valor", ["0", "121", "-5", "2.5", "true"])
def test_intervalo_fora_da_faixa_volta_ao_padrao(configuracoes, valor):
    configuracoes.setValue("preferencias/recuperacao/intervalo_min", valor)
    assert Preferencias(configuracoes).ler().recuperacao_intervalo_min == INTERVALO_PADRAO_MIN


def test_gravar_recusa_valor_invalido(configuracoes):
    prefs = Preferencias(configuracoes)
    for mudanca in ({"perfil_unidades": "XYZ"}, {"tema": "escuro"}, {"idioma": "en-US"},
                    {"recuperacao_intervalo_min": 0}, {"recuperacao_pasta": "relativa"}):
        with pytest.raises(ValueError):
            prefs.gravar(valores_padrao().com(**mudanca))
    assert configuracoes.allKeys() == []


def test_pasta_inexistente_cai_em_documentos(configuracoes, tmp_path):
    prefs = Preferencias(configuracoes)
    existente = tmp_path / "proj"
    existente.mkdir()
    prefs.gravar(valores_padrao().com(pastas={"projetos": str(existente), "bibliotecas": str(tmp_path / "nao"),
                                              "exportacoes": str(existente)}))
    assert prefs.pasta_para_dialogo("projetos") == str(existente)
    assert prefs.pasta_para_dialogo("bibliotecas") == pasta_documentos()
    assert prefs.ler().pastas["bibliotecas"] == str(tmp_path / "nao")   # a preferência gravada fica


# --- atalhos no registro -----------------------------------------------------------------------
def test_comando_configuracoes_no_registro_com_atalho(qapp, configuracoes):
    r = RegistroComandos(configuracoes)
    c = r.obter("programa.configuracoes")
    assert (c.rotulo, c.aba, c.grupo) == ("Configurações", "Projeto", "Programa")
    assert r.atalho("programa.configuracoes") == "Ctrl+,"


def test_atalho_gravado_invalido_volta_ao_padrao(qapp, configuracoes):
    configuracoes.setValue("atalhos/modelagem.viga", "nao-e-atalho!!")
    configuracoes.setValue("atalhos/modelagem.pilar", "")     # vazio = sem atalho, de propósito
    r = RegistroComandos(configuracoes)
    assert r.atalho("modelagem.viga") == "V"
    assert r.atalho("modelagem.pilar") == ""


def test_conflitos_de_atalho():
    assert conflitos_de_atalho({"a": "Ctrl+S", "b": "ctrl+s", "c": "Ctrl+X", "d": ""}) == {"a": ["b"], "b": ["a"]}
    assert conflitos_de_atalho({"a": "", "b": ""}) == {}


def test_definir_atalhos_troca_entre_si_e_recusa_conflito(qapp, configuracoes):
    r = RegistroComandos(configuracoes)
    avisos = []
    r.atalhosAlterados.connect(lambda: avisos.append(1))
    # trocar os atalhos de Viga e Pilar entre si: um a um daria conflito; de uma vez, não
    r.definir_atalhos({"modelagem.viga": "P", "modelagem.pilar": "V"})
    assert (r.atalho("modelagem.viga"), r.atalho("modelagem.pilar")) == ("P", "V")
    assert avisos == [1]
    with pytest.raises(ConflitoDeAtalho, match="Desfazer"):
        r.definir_atalhos({"modelagem.laje": "Ctrl+Z"})
    assert r.atalho("modelagem.laje") == "L"       # nada gravado no conflito
    # voltar ao padrão apaga a chave (segue o padrão de versões futuras)
    r.definir_atalhos({"modelagem.viga": "V", "modelagem.pilar": "P"})
    assert not configuracoes.contains("atalhos/modelagem.viga")


# --- janela de configurações -------------------------------------------------------------------
def test_janela_mostra_abas_idioma_e_tema_escuro_em_construcao(qtbot, configuracoes):
    r = RegistroComandos(configuracoes)
    jc = JanelaConfiguracoes(valores_padrao(), r, perfil_do_projeto="SI")
    qtbot.addWidget(jc)
    assert [jc.abas.tabText(i) for i in range(jc.abas.count())] == list(ABAS_CONFIGURACOES)
    assert [jc.idioma.itemData(i) for i in range(jc.idioma.count())] == ["pt-BR"]
    i_escuro = jc.tema.findData("escuro")
    assert "em construção" in jc.tema.itemText(i_escuro)
    assert not jc.tema.model().item(i_escuro).isEnabled()
    assert jc.tema.currentData() == "claro"
    assert "SI" in jc.perfil_do_projeto.text()
    assert "tf" in jc.resumo_unidades.text()        # perfil TQS das preferências
    assert not jc.barra.botao_aplicar.isEnabled() and jc.barra.motivo.text() == "Nada alterado"
    assert jc.tabela_atalhos.rowCount() == len(r.todos())


def test_janela_detecta_conflito_e_impede_ok(qtbot, configuracoes):
    r = RegistroComandos(configuracoes)
    jc = JanelaConfiguracoes(valores_padrao(), r)
    qtbot.addWidget(jc)
    jc.mostrar_aba("Atalhos")
    jc.selecionar_comando("modelagem.viga")
    jc.editor_atalho.setKeySequence(QKeySequence("Ctrl+Z"))     # mesmo de Desfazer
    assert jc.atalhos_alterados() == {"modelagem.viga": "Ctrl+Z"}
    linha = jc._linha_de["modelagem.viga"]
    situacao = jc.tabela_atalhos.item(linha, COL_SITUACAO)
    assert "Conflito" in situacao.text() and "Desfazer" in situacao.text()     # texto, não só cor
    assert not situacao.icon().isNull()
    assert jc.estado_atalhos.nome_icone == "erro" and "repetido" in jc.estado_atalhos.texto.text()
    assert not jc.barra.botao_aplicar.isEnabled() and "atalhos repetidos" in jc.barra.motivo.text()
    # tirar o atalho de Desfazer resolve o conflito
    jc.definir_atalho_pendente("editar.desfazer", "")
    assert jc.conflitos() == {}
    assert jc.barra.botao_aplicar.isEnabled()
    # filtro
    jc.filtro.setText("refazer")
    visiveis = [r_ for r_ in range(jc.tabela_atalhos.rowCount()) if not jc.tabela_atalhos.isRowHidden(r_)]
    assert [jc.tabela_atalhos.item(r_, 0).text() for r_ in visiveis] == ["Refazer"]
    jc.restaurar_todos_os_padroes()
    assert jc.atalhos_alterados() == {}
    assert r.atalho("editar.desfazer") == "Ctrl+Z"     # a janela não grava nada antes do OK


def test_janela_pasta_relativa_impede_ok(qtbot, configuracoes):
    jc = JanelaConfiguracoes(valores_padrao(), RegistroComandos(configuracoes))
    qtbot.addWidget(jc)
    jc.pastas["projetos"].editor.setText("relativa")
    assert not jc.barra.botao_aplicar.isEnabled()
    assert jc.pastas["projetos"].estado.nome_icone == "erro"
    jc.recuperacao_ativa.setChecked(False)
    assert not jc.intervalo.isEnabled()


def test_comando_configuracoes_aplica_preferencias_e_atalhos(janela, monkeypatch, tmp_path):
    janela.definir_projeto(Projeto(obra=Obra("Teste")))
    pilha_antes = janela.pilha_desfazer.count()

    def exec_falso(self):
        self.perfil.setCurrentIndex(self.perfil.findData("SI"))
        self.intervalo.setValue(2)
        self.selecionar_comando("modelagem.viga")
        self.editor_atalho.setKeySequence(QKeySequence("Ctrl+Shift+V"))
        self.selecionar_comando("projeto.salvar")
        self.editor_atalho.setKeySequence(QKeySequence("F2"))
        assert self.barra.botao_aplicar.isEnabled()
        self.barra.botao_aplicar.click()
        return self.result()
    monkeypatch.setattr(JanelaConfiguracoes, "exec", exec_falso)
    acao_cfg = janela.registro.qaction("programa.configuracoes", janela)
    assert acao_cfg.shortcut().toString() == "Ctrl+,"
    acao_cfg.trigger()     # o comando passa pelo registro

    # preferências gravadas e relidas
    assert Preferencias(janela.configuracoes).ler().perfil_unidades == "SI"
    assert janela.temporizador_recuperacao.interval() == 2 * 60_000
    # atalhos aplicados no registro e nas QAction, no lugar certo
    viga = janela.registro.qaction("modelagem.viga", janela)
    salvar = janela.registro.qaction("projeto.salvar", janela)
    assert viga.shortcut().toString() == "Ctrl+Shift+V"
    assert viga in janela.actions() and viga not in janela.centralWidget().actions()
    assert viga.shortcutContext() == Qt.ShortcutContext.WindowShortcut
    assert salvar.shortcut().toString() == "F2"
    assert salvar in janela.centralWidget().actions()          # tecla simples: só nas vistas
    assert janela.ribbon.botoes["modelagem.viga"].toolTip() == "Viga (Ctrl+Shift+V)"
    assert "F2" in janela.barra_topo.botoes["projeto.salvar"].toolTip()
    # preferência não é dado do projeto: o projeto aberto segue com o perfil dele, sem passo de desfazer
    assert janela.projeto.perfil_unidades == "TQS"
    assert janela.pilha_desfazer.count() == pilha_antes
    assert "Configurações aplicadas" in janela.statusBar().currentMessage()


def test_cancelar_nao_muda_nada(janela, monkeypatch):
    def exec_falso(self):
        self.perfil.setCurrentIndex(self.perfil.findData("SI"))
        self.barra.botao_cancelar.click()
        return self.result()
    monkeypatch.setattr(JanelaConfiguracoes, "exec", exec_falso)
    assert janela.abrir_configuracoes() is False
    assert not janela.configuracoes.contains("preferencias/perfil_unidades")


def test_perfil_padrao_vale_para_projeto_novo_e_barra_sem_projeto(janela, qtbot):
    assert "tf" in janela.unidades.text()
    janela.aplicar_configuracoes(valores_padrao().com(perfil_unidades="SI"))
    assert "kN" in janela.unidades.text()
    a = AssistenteNovoProjeto(perfil_padrao="SI")
    qtbot.addWidget(a)
    assert a.projeto().perfil_unidades == "SI"
    criados = []

    def exec_falso(self):
        criados.append(self.perfil.currentData())
        return QDialog.DialogCode.Accepted
    import estructo_ui.janela_principal as jp
    original = jp.AssistenteNovoProjeto.exec
    jp.AssistenteNovoProjeto.exec = exec_falso
    try:
        janela.novo_projeto()
    finally:
        jp.AssistenteNovoProjeto.exec = original
    assert criados == ["SI"] and janela.projeto.perfil_unidades == "SI"


# --- pastas padrão nos diálogos de arquivo -----------------------------------------------------
def test_pastas_padrao_usadas_nos_dialogos(janela, monkeypatch, tmp_path):
    proj, bib = tmp_path / "projetos", tmp_path / "bibliotecas"
    proj.mkdir()
    bib.mkdir()
    janela.aplicar_configuracoes(valores_padrao().com(
        pastas={"projetos": str(proj), "bibliotecas": str(bib), "exportacoes": str(tmp_path)}))
    vistos = []
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (vistos.append(a[2]), ("", ""))[1]))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (vistos.append(a[2]), ("", ""))[1]))
    janela.abrir_projeto()
    janela.definir_projeto(Projeto(obra=Obra("Aurora")))
    janela.salvar_projeto()
    janela.aplicar_biblioteca()
    janela.salvar_biblioteca()
    assert vistos == [str(proj), str(proj / ("Aurora" + arquivo_provisorio.EXTENSAO)), str(bib),
                      str(bib / "biblioteca.estructo-biblioteca.json")]


# --- recuperação automática --------------------------------------------------------------------
def _copias(janela):
    # todas as cópias da pasta, inclusive as da própria sessão (viva)
    return recuperacao.listar_copias(janela.valores_preferencias.recuperacao_pasta, ignorar_sessoes_vivas=False)


def test_temporizador_grava_copia_e_salvar_apaga(janela, monkeypatch, tmp_path):
    t = janela.temporizador_recuperacao
    assert t.isActive() and t.interval() == INTERVALO_PADRAO_MIN * 60_000
    janela.definir_projeto(Projeto(obra=Obra("Aurora")))
    t.timeout.emit()
    assert _copias(janela) == []            # nada alterado: nada a recuperar
    _alterar_obra(janela, "Aurora II")
    t.timeout.emit()
    copias = _copias(janela)
    assert len(copias) == 1 and copias[0].obra == "Aurora II" and copias[0].origem is None
    assert arquivo_provisorio.abrir(copias[0].caminho).obra.nome == "Aurora II"
    destino = str(tmp_path / "aurora.estructo.json")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (destino, "")))
    assert janela.salvar_projeto()
    assert _copias(janela) == []
    # projeto salvo e alterado de novo: a cópia guarda a origem
    _alterar_obra(janela, "Aurora III")
    t.timeout.emit()
    assert [c.origem for c in _copias(janela)] == [destino]
    # desfazer até o estado salvo apaga a cópia no próximo tique
    janela.pilha_desfazer.undo()
    t.timeout.emit()
    assert _copias(janela) == []


def test_recuperacao_desativada_nao_grava(janela):
    janela.aplicar_configuracoes(valores_padrao().com(recuperacao_ativa=False))
    assert not janela.temporizador_recuperacao.isActive()
    janela.definir_projeto(Projeto(obra=Obra("X")))
    _alterar_obra(janela)
    assert janela.salvar_recuperacao() is None
    assert _copias(janela) == []


def test_fechar_normalmente_apaga_a_copia(janela):
    janela.definir_projeto(Projeto(obra=Obra("X")))
    _alterar_obra(janela)
    assert janela.salvar_recuperacao() is not None
    janela.close()                          # conftest: descartar alterações sem perguntar
    assert _copias(janela) == []


def test_pasta_de_recuperacao_configurada(janela, tmp_path):
    nova = tmp_path / "outra" / "rec"
    janela.definir_projeto(Projeto(obra=Obra("X")))
    _alterar_obra(janela)
    antiga = janela.salvar_recuperacao()
    janela.aplicar_configuracoes(valores_padrao().com(recuperacao_pasta=str(nova)))
    assert not antiga.exists()               # a cópia muda de pasta
    copia = janela.salvar_recuperacao()
    assert copia.parent == nova


def test_abertura_sem_copias_nao_avisa(janela, monkeypatch):
    monkeypatch.setattr(JanelaRecuperacao, "exec", lambda self: pytest.fail("não devia avisar"))
    assert janela.verificar_recuperacao() is None


def _copia_de_sessao_interrompida(pasta, tmp_path):
    """Sessão 1 salvou torre.estructo.json, editou, gravou a cópia e caiu (sem presença viva)."""
    origem = tmp_path / "torre.estructo.json"
    arquivo_provisorio.salvar(Projeto(obra=Obra("Torre")), origem)
    antes = time.time() - 120
    os.utime(origem, (antes, antes))          # original salvo antes da cópia
    projeto = Projeto(obra=Obra("Torre (não salva)"))
    recuperacao.gravar_copia(projeto, pasta, recuperacao.identificador_para(origem, sessao="0123456789ab"), origem)
    return origem


def test_abertura_avisa_e_abre_a_copia(janela, monkeypatch, tmp_path):
    origem = _copia_de_sessao_interrompida(janela.valores_preferencias.recuperacao_pasta, tmp_path)
    vistas = []

    def exec_falso(self):
        vistas.append([self.lista.item(i).text() for i in range(self.lista.count())])
        self.botao_abrir.click()
        return self.result()
    monkeypatch.setattr(JanelaRecuperacao, "exec", exec_falso)
    assert janela.verificar_recuperacao() == ABRIR
    assert "Torre (não salva)" in vistas[0][0] and origem.name in vistas[0][0]
    assert janela.projeto.obra.nome == "Torre (não salva)"
    assert janela.caminho_projeto == str(origem)
    assert not janela.pilha_desfazer.isClean()           # marcado como alterado
    assert len(_copias(janela)) == 1                      # fica até salvar
    # Revisão do D.1 (mudança de especificação por segurança dos dados): gravar sobre o original sem
    # perguntar só vale porque o original é MAIS ANTIGO que a cópia; se fosse mais novo, o programa
    # avisaria e ofereceria "Salvar como" (test_original_mais_novo_que_a_copia_avisa).
    monkeypatch.setattr(JanelaPrincipal, "_perguntar_original_mais_novo",
                        lambda self, c: pytest.fail("original mais antigo: não devia perguntar"))
    assert janela.salvar_projeto()
    assert arquivo_provisorio.abrir(origem).obra.nome == "Torre (não salva)"
    assert _copias(janela) == []


@pytest.mark.parametrize("escolha, restam", [(DESCARTAR, 0), (DEPOIS, 1)])
def test_abertura_descartar_ou_decidir_depois(janela, monkeypatch, tmp_path, escolha, restam):
    _copia_de_sessao_interrompida(janela.valores_preferencias.recuperacao_pasta, tmp_path)
    botao = {DESCARTAR: "botao_descartar", DEPOIS: "botao_depois"}[escolha]
    monkeypatch.setattr("estructo_ui.janelas.recuperacao.confirmar_descarte", lambda pai, copias: True)
    monkeypatch.setattr(JanelaRecuperacao, "exec", lambda self: getattr(self, botao).click())
    assert janela.verificar_recuperacao() == escolha
    assert janela.projeto is None
    assert len(_copias(janela)) == restam


def test_lista_de_copias_tolera_informacao_estragada(tmp_path):
    pasta = tmp_path / "rec"
    recuperacao.gravar_copia(Projeto(obra=Obra("A")), pasta, "a-1", None)
    (pasta / "a-1.recuperacao-info.json").write_text("{lixo", encoding="utf-8")
    copias = recuperacao.listar_copias(pasta)
    assert [c.identificador for c in copias] == ["a-1"] and copias[0].origem is None
    assert recuperacao.listar_copias(tmp_path / "nao-existe") == []


# --- revisão do D.1: segurança dos dados da recuperação ----------------------------------------
def test_copia_de_outra_sessao_nunca_e_sobrescrita_nem_apagada(janela, monkeypatch, tmp_path):
    """Sequência da revisão: sessão 1 cai com cópia de torre.estructo.json; sessão 2 escolhe "Decidir
    depois", abre o original e edita. A cópia da sessão 1 continua lá depois do tique, do salvar e do fechar."""
    pasta = janela.valores_preferencias.recuperacao_pasta
    origem = _copia_de_sessao_interrompida(pasta, tmp_path)
    antiga = _copias(janela)[0]
    conteudo = antiga.caminho.read_bytes()
    monkeypatch.setattr(JanelaRecuperacao, "exec", lambda self: self.botao_depois.click())
    assert janela.verificar_recuperacao() == DEPOIS
    assert janela.abrir_projeto(str(origem))
    _alterar_obra(janela, "Torre editada na sessão 2")
    janela.temporizador_recuperacao.timeout.emit()
    copias = {c.identificador: c for c in _copias(janela)}
    assert len(copias) == 2 and antiga.identificador in copias                  # nome próprio da sessão 2
    assert antiga.caminho.read_bytes() == conteudo                              # não sobrescrita
    assert janela.salvar_projeto()
    assert [c.identificador for c in _copias(janela)] == [antiga.identificador]  # salvar só apaga a da sessão 2
    assert antiga.caminho.read_bytes() == conteudo
    _alterar_obra(janela, "de novo")
    janela.temporizador_recuperacao.timeout.emit()
    janela.close()
    assert [c.identificador for c in _copias(janela)] == [antiga.identificador]  # fechar também não apaga
    assert antiga.caminho.read_bytes() == conteudo


def test_descartar_todas_pede_confirmacao(janela, monkeypatch, tmp_path):
    _copia_de_sessao_interrompida(janela.valores_preferencias.recuperacao_pasta, tmp_path)
    perguntas = []

    def nao(pai, copias):
        caixa, descartar = caixa_confirmar_descarte(pai, copias)
        perguntas.append(caixa.text())
        assert caixa.defaultButton() is not descartar and caixa.escapeButton() is not descartar
        assert descartar.text() == "Descartar 1 cópia(s)"
        caixa.deleteLater()
        return False                                       # usuário escolheu "Manter cópias"
    monkeypatch.setattr("estructo_ui.janelas.recuperacao.confirmar_descarte", nao)
    estados = []

    def exec_falso(self):
        self.botao_descartar.click()
        estados.append((self.escolha, self.result()))     # não confirmou: janela segue aberta
        self.botao_depois.click()
        return self.result()
    monkeypatch.setattr(JanelaRecuperacao, "exec", exec_falso)
    assert janela.verificar_recuperacao() == DEPOIS
    assert estados == [(DEPOIS, 0)]
    assert "1 cópia(s)" in perguntas[0] and "Torre (não salva)" in perguntas[0] and "torre.estructo.json" in perguntas[0]
    assert len(_copias(janela)) == 1                       # nada apagado


def _abrir_copia_e_mexer_no_original(janela, monkeypatch, tmp_path):
    origem = _copia_de_sessao_interrompida(janela.valores_preferencias.recuperacao_pasta, tmp_path)
    monkeypatch.setattr(JanelaRecuperacao, "exec", lambda self: self.botao_abrir.click())
    assert janela.verificar_recuperacao() == ABRIR
    # outra pessoa (ou outra instância) salva o original depois da cópia
    arquivo_provisorio.salvar(Projeto(obra=Obra("Torre salva depois")), origem)
    depois = time.time() + 60
    os.utime(origem, (depois, depois))
    return origem


def test_original_mais_novo_que_a_copia_avisa(janela, monkeypatch, tmp_path):
    origem = _abrir_copia_e_mexer_no_original(janela, monkeypatch, tmp_path)
    caixa, botoes = janela.caixa_original_mais_novo(str(origem))
    assert caixa.defaultButton() is botoes["como"] and botoes["como"].text() == "Salvar como…"
    assert "modificado depois da cópia" in caixa.text() and str(origem) in caixa.text()
    caixa.deleteLater()
    # Cancelar: nada gravado, cópia preservada
    monkeypatch.setattr(JanelaPrincipal, "_perguntar_original_mais_novo", lambda self, c: "cancelar")
    assert not janela.salvar_projeto()
    assert arquivo_provisorio.abrir(origem).obra.nome == "Torre salva depois"
    assert len(_copias(janela)) == 1
    # Salvar como: grava em outro arquivo, o original fica intacto, a cópia sai (conteúdo em disco)
    outro = str(tmp_path / "torre-recuperada.estructo.json")
    monkeypatch.setattr(JanelaPrincipal, "_perguntar_original_mais_novo", lambda self, c: "como")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (outro, "")))
    assert janela.salvar_projeto()
    assert janela.caminho_projeto == outro
    assert arquivo_provisorio.abrir(outro).obra.nome == "Torre (não salva)"
    assert arquivo_provisorio.abrir(origem).obra.nome == "Torre salva depois"
    assert _copias(janela) == []


def test_original_mais_novo_gravar_por_cima_so_com_escolha_explicita(janela, monkeypatch, tmp_path):
    origem = _abrir_copia_e_mexer_no_original(janela, monkeypatch, tmp_path)
    perguntas = []
    monkeypatch.setattr(JanelaPrincipal, "_perguntar_original_mais_novo",
                        lambda self, c: (perguntas.append(c), "sobrescrever")[1])
    assert janela.salvar_projeto()
    assert perguntas == [str(origem)]
    assert arquivo_provisorio.abrir(origem).obra.nome == "Torre (não salva)"


def test_segunda_instancia_nao_oferece_copia_de_instancia_aberta(qtbot, janela, monkeypatch):
    janela.definir_projeto(Projeto(obra=Obra("Aberta na instância 1")))
    _alterar_obra(janela)
    assert janela.salvar_recuperacao() is not None
    segunda = JanelaPrincipal()
    qtbot.addWidget(segunda)
    monkeypatch.setattr(JanelaRecuperacao, "exec", lambda self: pytest.fail("instância 1 está aberta"))
    assert segunda.verificar_recuperacao() is None
    # presença velha (instância 1 travou sem fechar): a cópia passa a ser oferecida
    pasta = Path(janela.valores_preferencias.recuperacao_pasta)
    presenca = pasta / f"{janela._sessao_recuperacao}{recuperacao.SUFIXO_PRESENCA}"
    velho = time.time() - 2 * recuperacao.PRESENCA_VALIDA_S
    os.utime(presenca, (velho, velho))
    monkeypatch.setattr(JanelaRecuperacao, "exec", lambda self: self.botao_depois.click())
    assert segunda.verificar_recuperacao() == DEPOIS
