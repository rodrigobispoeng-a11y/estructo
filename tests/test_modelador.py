"""C.14: Modelador (área de desenho maximizada, ribbon de inserção, seletor de pavimento) e a vista 3D
em divisão ou destacada em janela própria. Só layout e comportamento: nada altera o projeto."""
import pytest
from PySide6.QtCore import QRect, QSettings, Qt

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, arquivo_provisorio
from estructo_ui import modelador as md
from estructo_ui.janela_principal import VERSAO_LAYOUT, JanelaPrincipal
from estructo_ui.preferencias import GeometriaJanela, Preferencias
from estructo_ui.ribbon import ABAS, COMANDO_ABRIR_MODELADOR

LANCAMENTO_DAS_ABAS = ["vigas.lancar", "pilares.lancar", "lajes.lancar", "fundacoes.lancar",
                       "reservatorios.lancar", "muros.lancar"]


@pytest.fixture
def configuracoes(tmp_path):
    return QSettings(str(tmp_path / "estructo.ini"), QSettings.Format.IniFormat)


def _janela(qtbot, configuracoes):
    j = JanelaPrincipal(configuracoes)
    qtbot.addWidget(j)
    j.resize(1366, 768)
    j.show()
    return j


def _edificio():
    return Edificio("Aurora", "residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=3),
        Pavimento("Cobertura", 11.64, 3.0, "Cobertura")])


@pytest.fixture
def janela(qtbot, configuracoes):
    j = _janela(qtbot, configuracoes)
    j.definir_projeto(Projeto(obra=Obra("Aurora"), edificios=[_edificio()]))
    return j


def _estado_dos_paineis(j):
    return [(d.objectName(), d.isVisible(), d.isFloating(), j.dockWidgetArea(d), d.width(), d.height())
            for d in j.paineis()]


# --- C.14.1: entrar/sair do Modelador ------------------------------------------------------
def test_aba_modelagem_tem_abrir_modelador_no_registro(janela):
    modelagem = next(a for a in ABAS if a.nome == "Modelagem")
    assert modelagem.grupos[0].itens[0].id == COMANDO_ABRIR_MODELADOR
    c = janela.registro.obter(COMANDO_ABRIR_MODELADOR)
    assert (c.rotulo, c.aba) == ("Abrir Modelador", "Modelagem")
    assert janela.registro.atalho(COMANDO_ABRIR_MODELADOR) == "F11"
    assert janela.registro.implementado(COMANDO_ABRIR_MODELADOR)


def test_entrar_recolhe_paineis_e_ribbon_e_sair_restaura_exatamente(janela, qtbot):
    # layout do usuário diferente do padrão: Propriedades fechado, Projeto à direita, aba Lajes
    janela.painel_propriedades.hide()
    janela.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, janela.painel_projeto)
    janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index("Lajes"))
    qtbot.wait(10)
    antes = _estado_dos_paineis(janela)
    estado_antes = janela.saveState(VERSAO_LAYOUT)
    geometria_antes = janela.geometry()

    janela.ribbon.botoes[COMANDO_ABRIR_MODELADOR].click()
    assert janela.modelador_ativo
    assert all(not d.isVisible() for d in janela.paineis())
    assert not janela.ribbon.isVisible()
    assert janela.ribbon_modelador.isVisible()
    assert janela.barra_topo.ambiente.text() == "Modelador"
    assert janela.isMaximized()
    assert janela.barra_topo.isVisible() and janela.statusBar().isVisible()

    janela.registro.executar(md.COMANDO_3D_EMPILHADO)       # mudança de vista dentro do Modelador
    janela.ribbon_modelador.botoes[md.COMANDO_SAIR_MODELADOR].click()
    qtbot.wait(10)
    assert janela.area.modo_3d == md.LADO_A_LADO               # o 3D também volta como estava
    assert janela.area.divisor.orientation() == Qt.Orientation.Horizontal
    assert not janela.modelador_ativo
    assert not janela.ribbon_modelador.isVisible() and janela.ribbon.isVisible()
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Lajes"
    assert janela.barra_topo.ambiente.text() == "Lajes"
    assert not janela.isMaximized()
    assert janela.geometry() == geometria_antes
    assert _estado_dos_paineis(janela) == antes
    assert janela.saveState(VERSAO_LAYOUT) == estado_antes


def test_atalho_f11_alterna_e_projeto_nao_muda(janela):
    antes = arquivo_provisorio.para_dicionario(janela.projeto)
    janela.registro.executar(COMANDO_ABRIR_MODELADOR)
    assert janela.modelador_ativo
    janela.ribbon_modelador.seletor_pavimento.setCurrentIndex(1)
    janela.registro.executar(md.COMANDO_3D_DESTACAR)
    janela.registro.executar(md.COMANDO_3D_DEVOLVER)
    janela.registro.executar(COMANDO_ABRIR_MODELADOR)
    assert not janela.modelador_ativo
    assert janela.pilha_desfazer.count() == 0 and janela.pilha_desfazer.isClean()
    assert arquivo_provisorio.para_dicionario(janela.projeto) == antes


def test_fechar_no_modelador_grava_o_layout_de_fora(qtbot, configuracoes):
    j = _janela(qtbot, configuracoes)
    j.painel_propriedades.hide()
    j.entrar_no_modelador()
    j.close()
    j2 = _janela(qtbot, configuracoes)
    assert j2.painel_projeto.isVisible() and not j2.painel_propriedades.isVisible()
    assert j2.ribbon.isVisible() and not j2.modelador_ativo


def test_restaurar_layout_padrao_sai_do_modelador(janela):
    janela.entrar_no_modelador()
    janela.restaurar_layout_padrao()
    assert not janela.modelador_ativo
    assert all(d.isVisible() for d in janela.paineis()[:2])


def test_paineis_podem_ser_mostrados_no_modelador_e_somem_ao_sair(janela, qtbot):
    janela.painel_propriedades.hide()
    janela.entrar_no_modelador()
    janela.painel_propriedades.show()          # pelo menu Painéis da ribbon do Modelador
    janela.sair_do_modelador()
    assert not janela.painel_propriedades.isVisible()


# --- C.14.1: ribbon do Modelador ---------------------------------------------------------------
def test_ribbon_do_modelador_reaproveita_os_ids_das_abas(janela):
    botoes = janela.ribbon_modelador.botoes
    for id_ in LANCAMENTO_DAS_ABAS + ["modelagem.eixos", "modelagem.abertura", "modelagem.capturas",
                                      md.COMANDO_SELECIONAR, md.COMANDO_MEDIR, md.COMANDO_SAIR_MODELADOR,
                                      md.COMANDO_3D, "janela.paineis"]:
        assert id_ in botoes, id_
    ids_abas = {i.id for a in ABAS for g in a.grupos for i in g.itens}
    for id_ in LANCAMENTO_DAS_ABAS:                       # mesmo comando, nenhum id duplicado
        assert id_ in ids_abas
        assert janela.registro.obter(id_).aba != "Modelador"
    novos = [c.id for c in janela.registro.todos() if c.aba == "Modelador"]
    assert set(novos) == {md.COMANDO_SAIR_MODELADOR, md.COMANDO_SELECIONAR, md.COMANDO_MEDIR, md.COMANDO_3D,
                          md.COMANDO_3D_SO_PLANTA, md.COMANDO_3D_LADO_A_LADO, md.COMANDO_3D_EMPILHADO,
                          md.COMANDO_3D_DESTACAR, md.COMANDO_3D_DEVOLVER}
    assert len({c.id for c in janela.registro.todos()}) == len(janela.registro.todos())


def test_lancamento_no_modelador_passa_pelo_registro_e_esta_em_construcao(janela):
    janela.entrar_no_modelador()
    for id_ in LANCAMENTO_DAS_ABAS + [md.COMANDO_MEDIR, md.COMANDO_SELECIONAR]:
        janela.lista_comandos.clear()
        janela.ribbon_modelador.botoes[id_].click()
        assert janela.lista_comandos.item(0).text() == f"{janela.registro.obter(id_).rotulo}: comando em construção"
    assert janela.pilha_desfazer.count() == 0


def test_dica_mostra_rotulo_do_registro(janela):
    assert janela.ribbon_modelador.botoes["vigas.lancar"].toolTip() == "Viga — Lançar viga"
    assert "F11" in janela.ribbon_modelador.botoes[md.COMANDO_SAIR_MODELADOR].toolTip()


def test_vistas_em_construcao_aguardam_adr(janela):
    from PySide6.QtWidgets import QFrame, QLabel
    janela.entrar_no_modelador()
    for tipo, motor in (("planta", "motor vetorial 2D"), ("3d", "renderer 3D")):
        aviso = janela.findChild(QFrame, f"avisoConstrucao_{tipo}")
        textos = " ".join(r.text() for r in aviso.findChildren(QLabel))
        assert aviso.isVisible() and "em construção" in textos and motor in textos and "G02" in textos


# --- C.14.1: seletor de pavimento --------------------------------------------------------------
def test_seletor_lista_as_ocorrencias_do_edificio(janela):
    seletor = janela.ribbon_modelador.seletor_pavimento
    textos = [seletor.itemText(i) for i in range(seletor.count())]
    assert textos == ["Cobertura · N.O 11,64 m", "Tipo 3 · N.O 8,76 m", "Tipo 2 · N.O 5,88 m",
                      "Tipo 1 · N.O 3,00 m", "Térreo · N.O 0,00 m"]
    instancias = janela.projeto.edificios[0].instancias()
    assert [o.nome for o in janela.ribbon_modelador.ocorrencias()] == [i.nome for i in reversed(instancias)]
    assert janela.contexto_vistas.pavimento.nome == "Térreo"       # padrão: o mais baixo
    assert not janela.ribbon_modelador.linha_edificio.isVisibleTo(janela.ribbon_modelador)


def test_escolher_pavimento_sincroniza_planta_e_3d(janela):
    seletor = janela.ribbon_modelador.seletor_pavimento
    seletor.setCurrentIndex(1)
    assert janela.contexto_vistas.pavimento.nome == "Tipo 3"
    assert janela.vistas_esquerda.tabText(0) == "Planta • Tipo 3"
    assert janela.vistas_direita.tabText(0) == "3D • Tipo 3"
    assert "Pavimento: Tipo 3" in janela.area.vista_3d.rotulo_contexto.text()
    assert janela.pilha_desfazer.count() == 0


def test_sem_projeto_seletor_desabilitado(qtbot, configuracoes):
    j = _janela(qtbot, configuracoes)
    seletor = j.ribbon_modelador.seletor_pavimento
    assert not seletor.isEnabled() and seletor.currentText() == "Nenhum projeto aberto"
    j.definir_projeto(Projeto(obra=Obra("X")))
    assert seletor.currentText() == "Projeto sem edifício"


def test_varios_edificios_mostram_o_seletor_de_edificio(janela):
    outro = Edificio("Anexo", pavimentos=[Pavimento("Térreo", 0.0, 3.5, "Térreo")])
    janela.projeto.edificios.append(outro)
    janela.atualizar_estado_do_projeto()
    rm = janela.ribbon_modelador
    assert rm.linha_edificio.isVisibleTo(rm) and rm.seletor_edificio.count() == 2
    rm.seletor_edificio.setCurrentIndex(1)
    assert janela.contexto_vistas.pavimento.edificio_id == outro.id
    assert [rm.seletor_pavimento.itemText(i) for i in range(rm.seletor_pavimento.count())] == ["Térreo · N.O 0,00 m"]


def test_pavimento_escolhido_na_arvore_vira_o_ativo(janela):
    from PySide6.QtCore import QItemSelectionModel
    no = janela.nos["Pavimentos"].child(0)                 # edifício
    tipo = next(no.child(i) for i in range(no.rowCount()) if no.child(i).text().startswith("Tipo"))
    janela.arvore.selectionModel().select(tipo.index(), QItemSelectionModel.SelectionFlag.ClearAndSelect)
    assert janela.contexto_vistas.pavimento.nome == "Tipo 1"
    assert janela.ribbon_modelador.seletor_pavimento.currentText().startswith("Tipo 1")
    assert "Seleção: 1 item (Tipo (×3))" in janela.area.vista_planta.rotulo_contexto.text()


# --- C.14.2: modos do 3D -----------------------------------------------------------------------
def test_tres_modos_do_3d(janela):
    area = janela.area
    assert area.modo_3d == md.LADO_A_LADO and area.divisor.orientation() == Qt.Orientation.Horizontal
    janela.entrar_no_modelador()
    botao = janela.ribbon_modelador.botoes[md.COMANDO_3D]
    botao.click()                                           # alterna: esconde o 3D
    assert area.modo_3d == md.SO_PLANTA and not area.abas_3d.isVisible() and area.abas_planta.isVisible()
    assert botao.text() == "3D: oculto" and not botao.isChecked()
    botao.click()                                           # volta ao último modo com 3D
    assert area.modo_3d == md.LADO_A_LADO and area.abas_3d.isVisible()
    janela.ribbon_modelador.acoes_modo[md.EMPILHADO].trigger()
    assert area.modo_3d == md.EMPILHADO and area.divisor.orientation() == Qt.Orientation.Vertical
    assert area.abas_3d.isVisible() and botao.text() == "3D: empilhado" and botao.isChecked()
    assert janela.ribbon_modelador.acoes_modo[md.EMPILHADO].isChecked()
    janela.registro.executar(md.COMANDO_3D_DESTACAR)
    assert area.modo_3d == md.DESTACADO and not area.abas_3d.isVisible()
    assert area.janela_3d.isVisible() and area.janela_3d.isWindow()
    assert area.vista_3d.window() is area.janela_3d
    assert janela.isVisible() and janela.modelador_ativo     # a principal continua no Modelador
    janela.registro.executar(md.COMANDO_3D_SO_PLANTA)
    assert not area.janela_3d.isVisible() and area.modo_3d == md.SO_PLANTA
    assert area.vista_3d.window() is janela                  # a vista volta, só que oculta
    assert janela.pilha_desfazer.count() == 0


def test_destacar_e_devolver_sem_perder_estado(janela):
    area = janela.area
    janela.ribbon_modelador.seletor_pavimento.setCurrentIndex(2)       # Tipo 2
    janela.registro.executar(md.COMANDO_3D_EMPILHADO)
    vista = area.vista_3d
    janela.registro.executar(md.COMANDO_3D_DESTACAR)
    j3 = area.janela_3d
    assert j3.centralWidget() is vista
    assert j3.windowTitle() == "ESTRUCTO | 3D • Tipo 2"
    # pavimento escolhido na principal aparece na janela destacada
    janela.ribbon_modelador.seletor_pavimento.setCurrentIndex(0)
    assert "Pavimento: Cobertura" in vista.rotulo_contexto.text() and j3.windowTitle().endswith("Cobertura")
    j3.acao_devolver.trigger()                               # botão "Devolver à janela principal"
    assert area.modo_3d == md.EMPILHADO and not j3.isVisible()
    assert area.abas_3d.widget(0) is vista and area.abas_3d.tabText(0) == "3D • Cobertura"


def test_fechar_a_janela_3d_devolve_a_divisao(janela, qtbot):
    area = janela.area
    janela.registro.executar(md.COMANDO_3D_DESTACAR)
    area.janela_3d.close()
    assert area.modo_3d == md.LADO_A_LADO
    assert area.abas_3d.isVisible() and area.abas_3d.widget(0) is area.vista_3d
    janela.registro.executar(md.COMANDO_3D_DESTACAR)          # destacar de novo funciona
    assert area.janela_3d.isVisible() and area.janela_3d.centralWidget() is area.vista_3d


def test_atalhos_valem_na_janela_3d(janela):
    janela.registro.executar(md.COMANDO_3D_DESTACAR)
    acoes = janela.area.janela_3d.actions()
    assert janela.registro.qaction("editar.desfazer", janela) in acoes
    assert janela.registro.qaction(COMANDO_ABRIR_MODELADOR, janela) in acoes


# --- C.14.2: posição da janela 3D nas preferências ---------------------------------------------
def test_geometria_da_janela_3d_gravada_e_lida(configuracoes):
    p = Preferencias(configuracoes)
    assert p.ler_geometria_janela_3d() is None
    p.gravar_geometria_janela_3d(GeometriaJanela(1920, 40, 1200, 800, "MONITOR-2", True))
    assert p.ler_geometria_janela_3d() == GeometriaJanela(1920, 40, 1200, 800, "MONITOR-2", True)


@pytest.mark.parametrize("chave,valor", [("x", "abc"), ("largura", 5), ("altura", 10 ** 9), ("y", 1.5)])
def test_geometria_estragada_volta_ao_padrao(configuracoes, chave, valor):
    p = Preferencias(configuracoes)
    p.gravar_geometria_janela_3d(GeometriaJanela(10, 10, 800, 600, "A"))
    configuracoes.setValue(f"preferencias/janela_3d/{chave}", valor)
    assert p.ler_geometria_janela_3d() is None
    assert p.corrigidas_janela_3d == [f"janela_3d/{chave}"]


def test_tela_de_tipo_errado_vai_para_a_principal(configuracoes):
    p = Preferencias(configuracoes)
    p.gravar_geometria_janela_3d(GeometriaJanela(10, 10, 800, 600, "A"))
    configuracoes.setValue("preferencias/janela_3d/tela", 3)
    configuracoes.setValue("preferencias/janela_3d/maximizada", "talvez")
    g = p.ler_geometria_janela_3d()
    assert g is not None and g.tela == "" and g.maximizada is False


TELAS = {"PRINCIPAL": QRect(0, 0, 1920, 1040), "DIREITA": QRect(1920, 0, 1366, 728)}


def test_posicionar_no_monitor_gravado():
    r, nome = md.posicionar_janela(GeometriaJanela(2000, 50, 1000, 600, "DIREITA"), TELAS, "PRINCIPAL")
    assert nome == "DIREITA" and r == QRect(2000, 50, 1000, 600)


def test_posicionar_cabe_no_monitor_gravado():
    # janela maior que o monitor e saindo pela direita: encolhe e entra
    r, nome = md.posicionar_janela(GeometriaJanela(3000, 500, 2000, 900, "DIREITA"), TELAS, "PRINCIPAL")
    assert nome == "DIREITA" and r == QRect(1920, 0, 1366, 728)


def test_monitor_inexistente_abre_na_tela_principal():
    r, nome = md.posicionar_janela(GeometriaJanela(4000, 100, 1000, 600, "MONITOR-DESLIGADO"), TELAS, "PRINCIPAL")
    assert nome == "PRINCIPAL" and r == QRect(460, 220, 1000, 600)      # centrada na principal
    assert TELAS["PRINCIPAL"].contains(r)


def test_sem_gravacao_abre_na_tela_da_janela_principal():
    r, nome = md.posicionar_janela(None, TELAS, "PRINCIPAL", "DIREITA")
    assert nome == "DIREITA" and TELAS["DIREITA"].contains(r)
    assert (r.width(), r.height()) == (int(1366 * 0.6), int(728 * 0.7))


def test_janela_3d_lembra_posicao_e_volta_a_tela_principal(qtbot, configuracoes):
    from PySide6.QtGui import QGuiApplication
    j = _janela(qtbot, configuracoes)
    tela = QGuiApplication.primaryScreen()
    area_util = tela.availableGeometry()
    # monitor gravado não existe mais: abre na tela principal, dentro da área útil
    Preferencias(configuracoes).gravar_geometria_janela_3d(GeometriaJanela(5000, 3000, 400, 300, "MONITOR-SUMIU"))
    j.registro.executar(md.COMANDO_3D_DESTACAR)
    j3 = j.area.janela_3d
    assert j3.screen().name() == tela.name()
    assert area_util.contains(j3.geometry().center())
    # ao devolver, a posição (e o monitor atual) ficam gravados
    j3.setGeometry(QRect(area_util.left() + 10, area_util.top() + 20, 420, 310))
    j.registro.executar(md.COMANDO_3D_DEVOLVER)
    g = Preferencias(configuracoes).ler_geometria_janela_3d()
    assert (g.largura, g.altura, g.tela) == (420, 310, tela.name())
    # fechar o programa com o 3D destacado também grava
    j.registro.executar(md.COMANDO_3D_DESTACAR)
    assert j3.geometry().size().width() == 420
    j3.setGeometry(QRect(area_util.left() + 30, area_util.top() + 40, 450, 330))
    j.close()
    g = Preferencias(configuracoes).ler_geometria_janela_3d()
    assert (g.x, g.largura, g.altura) == (area_util.left() + 30, 450, 330)


def test_3d_destacado_antes_do_modelador_continua_destacado_ao_sair(janela):
    janela.registro.executar(md.COMANDO_3D_DESTACAR)
    janela.entrar_no_modelador()
    assert janela.area.janela_3d.isVisible()           # a janela 3D fica no outro monitor
    janela.registro.executar(md.COMANDO_3D_SO_PLANTA)
    janela.sair_do_modelador()
    assert janela.area.modo_3d == md.DESTACADO and janela.area.janela_3d.isVisible()


def test_pavimento_repetido_sem_altura_nao_impede_abrir(qtbot, configuracoes, tmp_path):
    """Revisão do C.14: altura ausente num pavimento repetido (o arquivo aceita) não derruba a
    abertura; o seletor explica e Ocorrências aponta o problema."""
    from estructo_ui.janela_principal import TEXTO_PAVIMENTOS_INVALIDOS
    e = Edificio("Aurora", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                       Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=3)])
    dados = arquivo_provisorio.para_dicionario(Projeto(obra=Obra("Aurora"), edificios=[e]))
    dados["projeto"]["edificios"][0]["pavimentos"][1]["altura"] = None
    import json
    caminho = tmp_path / "estragado.json"
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    projeto = arquivo_provisorio.abrir(caminho)
    assert projeto.edificios[0].pavimentos[1].altura is None      # o arquivo aceita
    j = _janela(qtbot, configuracoes)
    j.definir_projeto(projeto)                             # não lança
    seletor = j.ribbon_modelador.seletor_pavimento
    assert not seletor.isEnabled() and seletor.currentText() == TEXTO_PAVIMENTOS_INVALIDOS
    assert j.contexto_vistas.pavimento is None
    textos = [j.lista_ocorrencias.item(i).text() for i in range(j.lista_ocorrencias.count())]
    assert any("Tipo" in t for t in textos), textos
    j.entrar_no_modelador()                                # o Modelador abre do mesmo jeito
    assert j.modelador_ativo
