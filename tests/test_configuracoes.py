"""D.1: preferências do programa, janela de configurações, atalhos e recuperação automática."""
from PySide6.QtCore import QSettings

from estructo.modelo import Obra, Projeto
from estructo_ui import preferencias as pref
from estructo_ui.comandos import RegistroComandos
from estructo_ui.janelas.configuracoes import JanelaConfiguracoes


def _config(tmp_path, nome="c.ini"):
    return QSettings(str(tmp_path / nome), QSettings.Format.IniFormat)


def test_preferencias_padrao_e_ida_e_volta(tmp_path):
    c = _config(tmp_path)
    assert pref.ler(c) == pref.Preferencias()
    p = pref.Preferencias("SI", pasta_projetos="D:/obras", recuperacao=False, intervalo_recuperacao=10)
    pref.gravar(c, p)
    assert pref.ler(_config(tmp_path)) == p


def test_valor_invalido_volta_ao_padrao(tmp_path):
    c = _config(tmp_path)
    c.setValue("preferencias/perfil_unidades", "XYZ")
    c.setValue("preferencias/intervalo_recuperacao", "abc")
    c.setValue("preferencias/tema", "escuro")
    lidas = pref.ler(c)
    assert (lidas.perfil_unidades, lidas.intervalo_recuperacao, lidas.tema) == ("TQS", 5, "claro")


def _janela(qtbot, tmp_path, preferencias=None):
    registro = RegistroComandos(_config(tmp_path, "r.ini"))
    j = JanelaConfiguracoes(preferencias or pref.Preferencias(), registro)
    qtbot.addWidget(j)
    j.show()
    return j


def test_geral_mostra_unidades_do_perfil_tqs(qtbot, tmp_path):
    j = _janela(qtbot, tmp_path)
    unidades = {j.tabela_unidades.item(r, 0).text(): j.tabela_unidades.item(r, 1).text()
                for r in range(j.tabela_unidades.rowCount())}
    assert (unidades["Força"], unidades["Momento"], unidades["Peso específico"]) == ("tf", "tf·m", "tf/m³")
    assert unidades["Dimensão de seção"] == "cm"
    j.perfil.setCurrentIndex(j.perfil.findData("SI"))
    assert j.tabela_unidades.item(list(unidades).index("Força"), 1).text() == "kN"
    assert not j.barra.botao_aplicar.isEnabled()
    j.perfil.activated.emit(j.perfil.currentIndex())
    assert j.barra.botao_aplicar.isEnabled() and j.preferencias().perfil_unidades == "SI"


def _linha_do_comando(j, id_comando):
    return next(r for r, c in enumerate(j.comandos) if c.id == id_comando)


def test_atalho_repetido_bloqueia_e_troca_entre_comandos_funciona(qtbot, tmp_path):
    j = _janela(qtbot, tmp_path)
    novo, abrir = _linha_do_comando(j, "projeto.novo"), _linha_do_comando(j, "projeto.abrir")
    j.tabela_atalhos.item(novo, 2).setText("Ctrl+O")
    assert "Ctrl+O" in j.pendencias.text() and not j.barra.botao_aplicar.isEnabled()
    j.tabela_atalhos.item(abrir, 2).setText("Ctrl+N")   # troca: agora sem conflito
    assert j.conflitos() == [] and j.barra.botao_aplicar.isEnabled()
    j.aplicar_atalhos()
    assert (j.registro.atalho("projeto.novo"), j.registro.atalho("projeto.abrir")) == ("Ctrl+O", "Ctrl+N")
    j.restaurar_atalhos_padrao()
    assert j.atalhos()["projeto.novo"] == "Ctrl+N"


def test_janela_principal_grava_configuracoes(qtbot, monkeypatch, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal(_config(tmp_path, "u.ini"))
    qtbot.addWidget(jp)

    def aceitar(self):
        self.perfil.setCurrentIndex(self.perfil.findData("SI"))
        self.intervalo.setCurrentIndex(self.intervalo.findData(1))
        return 1

    monkeypatch.setattr(JanelaConfiguracoes, "exec", aceitar)
    jp.registro.executar("programa.configuracoes")
    assert jp.preferencias.perfil_unidades == "SI"
    assert pref.ler(jp.configuracoes).intervalo_recuperacao == 1
    assert jp.temporizador_recuperacao.isActive() and jp.temporizador_recuperacao.interval() == 60_000


def test_recuperacao_salva_so_com_alteracao_e_apaga_ao_salvar(qtbot, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    c = _config(tmp_path, "u.ini")
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(tmp_path / "rec")))
    jp = JanelaPrincipal(c)
    qtbot.addWidget(jp)
    projeto = Projeto(obra=Obra("Obra/1"))
    jp.definir_projeto(projeto)
    assert jp.salvar_recuperacao() is None          # nada alterado
    from estructo_ui.janelas.criterios import SubstituirCriterios
    from estructo.modelo import Criterio
    jp.pilha_desfazer.push(SubstituirCriterios(projeto, [Criterio("gama_c", 1.5)], projeto.norma))
    copia = jp.salvar_recuperacao()
    assert copia is not None and copia.exists() and copia.name == "Obra_1.recuperacao.estructo.json"
    assert jp.arquivos_de_recuperacao() == [copia]
    jp.caminho_projeto = str(tmp_path / ("p.estructo.json"))
    assert jp.salvar_projeto()
    assert not copia.exists()


def test_aviso_de_copias_na_abertura(qtbot, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    pasta = tmp_path / "rec"
    pasta.mkdir()
    (pasta / "X.recuperacao.estructo.json").write_text("{}", encoding="utf-8")
    c = _config(tmp_path, "u.ini")
    pref.gravar(c, pref.Preferencias(pasta_recuperacao=str(pasta)))
    jp = JanelaPrincipal(c)
    qtbot.addWidget(jp)
    textos = [jp.lista_ocorrencias.item(i).text() for i in range(jp.lista_ocorrencias.count())]
    assert any("cópia(s) de recuperação" in t for t in textos)


def test_novo_projeto_usa_perfil_das_preferencias(qtbot):
    from estructo_ui.janelas.projeto import AssistenteNovoProjeto
    a = AssistenteNovoProjeto(None, "SI")
    qtbot.addWidget(a)
    assert a.perfil.currentData() == "SI"


def test_processos_do_global_fixo_ida_e_volta(qtbot, tmp_path):
    # Eng. Rodrigo, 24/11/2026: «Processos do global» em Configurações › Geral, automático (0) ou 1 a 15
    c = _config(tmp_path)
    assert pref.ler(c).processos_global == 0
    pref.gravar(c, pref.Preferencias(processos_global=6))
    assert pref.ler(_config(tmp_path)).processos_global == 6
    c.setValue("preferencias/processos_global", 40)
    assert pref.ler(c).processos_global == 0          # fora das opções volta ao automático
    j = _janela(qtbot, tmp_path, pref.Preferencias(processos_global=6))
    assert j.processos_global.currentData() == 6
    j.processos_global.setCurrentIndex(j.processos_global.findData(0))
    assert j.preferencias().processos_global == 0
    assert j.processos_global.itemText(0).startswith("Automático")


def test_processar_global_usa_o_numero_fixo(monkeypatch):
    from estructo import execucao_global as eg
    from estructo import processos_trabalho as pt
    monkeypatch.setattr(pt, "memoria_livre_mb", lambda: 1697.0)
    assert eg.processos_disponiveis(6) == 6
    assert eg.processos_disponiveis(0) == pt.numero_de_processos(__import__("os").cpu_count(), 1697.0)


def test_apertar_a_combinacao_na_celula_grava_o_atalho(qtbot, tmp_path):
    """05/12/2026 (thread «LAYOUT E INTERFACE»): apertar a combinação na célula «Atalho» já grava; Delete apaga;
    as setas continuam navegando."""
    from PySide6.QtCore import Qt
    j = _janela(qtbot, tmp_path)
    j.abas.setCurrentIndex(j.abas.count() - 1)
    t = j.tabela_atalhos
    linha = next(r for r in range(t.rowCount()) if not t.item(r, 2).text())
    t.setFocus()
    t.setCurrentCell(linha, 2)
    qtbot.keyClick(t, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert t.item(linha, 2).text() == "Ctrl+Shift+K"
    assert j.barra.botao_aplicar.isEnabled() and j.atalhos_alterados() == {j.comandos[linha].id: "Ctrl+Shift+K"}
    qtbot.keyClick(t, Qt.Key.Key_F8)
    assert t.item(linha, 2).text() == "F8"
    qtbot.keyClick(t, Qt.Key.Key_Delete)
    assert t.item(linha, 2).text() == ""
    qtbot.keyClick(t, Qt.Key.Key_Down)                   # navegação: não vira atalho
    assert t.currentRow() == linha + 1 and t.item(linha, 2).text() == ""


def test_atalho_em_uso_pergunta_deixar_em_branco_ou_cancelar(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import Qt
    j = _janela(qtbot, tmp_path)
    t = j.tabela_atalhos
    novo, abrir = _linha_do_comando(j, "projeto.novo"), _linha_do_comando(j, "projeto.abrir")
    perguntas = []
    resposta = {"valor": False}
    monkeypatch.setattr(j, "perguntar_conflito", lambda seq, linha, outros: perguntas.append((seq, linha, outros))
                        or resposta["valor"])
    t.setFocus()
    t.setCurrentCell(novo, 2)
    qtbot.keyClick(t, Qt.Key.Key_O, Qt.KeyboardModifier.ControlModifier)     # Ctrl+O é do Abrir: Cancelar
    assert perguntas == [("Ctrl+O", novo, [abrir])]
    assert (t.item(novo, 2).text(), t.item(abrir, 2).text()) == ("Ctrl+N", "Ctrl+O")
    resposta["valor"] = True                                                  # Deixar em branco
    qtbot.keyClick(t, Qt.Key.Key_O, Qt.KeyboardModifier.ControlModifier)
    assert (t.item(novo, 2).text(), t.item(abrir, 2).text()) == ("Ctrl+O", "")
    assert j.conflitos() == [] and j.barra.botao_aplicar.isEnabled()


def test_cada_opcao_mudada_liga_o_ok(qtbot, tmp_path):
    """Revisão de 26/12: mudar só o tamanho do texto, a IA ou os comandos em construção deixava o OK desligado."""
    for nome in ("ocultar_em_construcao", "ia_ao_abrir", "vista_escura", "recuperacao", "salvamento"):
        j = _janela(qtbot, tmp_path)
        assert not j.barra.botao_aplicar.isEnabled()
        getattr(j, nome).click()
        assert j.barra.botao_aplicar.isEnabled(), nome
        getattr(j, nome).click()
        assert not j.barra.botao_aplicar.isEnabled(), nome
    for nome in ("tamanho_texto", "ia_nivel", "intervalo", "versoes", "processos_global"):
        j = _janela(qtbot, tmp_path)
        combo = getattr(j, nome)
        combo.setCurrentIndex((combo.currentIndex() + 1) % combo.count())
        combo.activated.emit(combo.currentIndex())
        assert j.barra.botao_aplicar.isEnabled(), nome
