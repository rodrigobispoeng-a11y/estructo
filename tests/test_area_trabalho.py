"""D.2R: área de trabalho maximizada (pedido do Eng. Rodrigo em 07/11/2026, com prints do Revit e do TQS
como referência de proporção) e aba "Modificar | Colocar <tipo>" ao iniciar um comando de criação, como no
Revit. Teste de tela, sem cálculo. Oráculo: o pedido e docs/interface/ACESSO-FERRAMENTAS.md 3.5 e 3.6."""
import pytest
from PySide6.QtCore import QSettings

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
from estructo_ui.comandos import RegistroComandos
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.ribbon import ALTURA_RIBBON, COMANDO_MODIFICAR, CONTEXTO_DO_COMANDO


def _projeto() -> Projeto:
    p = Projeto(obra=Obra("Obra A", autores=["A"]))
    adicionar_edificio(p, Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)]))
    return p


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _no_modelador(janela):
    janela.definir_projeto(_projeto())
    torre = janela.nos["Edifícios"].child(0)
    janela.arvore.expandAll()
    janela.arvore.doubleClicked.emit(janela.pavimentos_do_edificio(torre)[0].index())
    assert janela.no_editor()


def test_paineis_de_baixo_comecam_recolhidos_e_o_botao_alterna(janela):
    """13/12/2026 (Eng. Rodrigo): o botão da barra de estado é só o «!» com erros | avisos e abre a janela flutuante
    da consistência (como no TQS), não os painéis de baixo."""
    from estructo_ui.janelas.janela_consistencia import contagem
    assert not any(d.isVisible() for d in janela.paineis_inferiores())
    janela.definir_projeto(_projeto())
    n = janela.lista_ocorrencias.count()
    erros, avisos = contagem([janela.lista_ocorrencias.item(i) for i in range(n)])
    assert n > 0 and erros + avisos == n and janela.botao_ocorrencias.text() == f"! {erros} | {avisos}"
    janela.botao_ocorrencias.click()
    assert janela.janela_consistencia.isVisible() and not janela.painel_ocorrencias.isVisible()
    assert janela.janela_consistencia.lista.count() == n
    janela.botao_ocorrencias.click()
    assert not janela.janela_consistencia.isVisible()


def test_consistencia_abre_a_janela_flutuante_com_sair(janela):
    janela.definir_projeto(_projeto())
    janela.consistencia_da_planta()
    jc = janela.janela_consistencia
    assert jc.isVisible() and not jc.isModal() and not janela.painel_ocorrencias.isVisible()
    linha = jc.lista.currentRow()
    jc.botao_proximo.click()
    assert jc.lista.currentRow() == (linha + 1) % jc.lista.count()
    jc.botao_anterior.click()
    assert jc.lista.currentRow() == linha
    jc.botao_sair.click()
    assert not jc.isVisible()


@pytest.mark.parametrize("id_comando,aba", [("modelagem.pilar", "Modificar | Colocar pilar"),
                                            ("modelagem.viga", "Modificar | Colocar viga"),
                                            ("modelagem.laje", "Modificar | Colocar laje")])
def test_comando_de_criacao_mostra_aba_colocar_e_modificar_encerra(janela, id_comando, aba):
    _no_modelador(janela)
    antes = janela.ribbon.nomes_das_abas()
    janela.registro.executar(id_comando)
    assert janela.ribbon.contexto_atual == CONTEXTO_DO_COMANDO[id_comando]
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == aba
    assert janela.barra_opcoes.ativo
    janela.registro.executar(COMANDO_MODIFICAR)            # Modificar (ou Esc) encerra e volta
    assert not janela.barra_opcoes.ativo
    assert janela.ribbon.contexto_atual is None and janela.ribbon.nomes_das_abas() == antes


def test_enter_seleciona_o_pilar_mas_a_aba_colocar_fica_e_esc_volta(janela, qtbot):
    # Achado da revisão: Enter insere o pilar pelos dados (D.2K) e o seleciona; a aba Colocar tem de ficar
    # enquanto o comando corre, e o Esc tem de voltar à aba em que o usuário estava (3.5).
    from PySide6.QtCore import Qt
    _no_modelador(janela)
    janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index("Pilares"))
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()
    assert janela.ribbon.contexto_atual == "colocar_pilar" and janela.barra_opcoes.ativo
    qtbot.keyClick(janela, Qt.Key.Key_Escape)
    assert not janela.barra_opcoes.ativo
    # PLA-43 (09/11/2026, pedido do Eng. Rodrigo): com o pilar selecionado fica ativa a aba Pilares; a Modificar | Pilar
    # continua no ribbon
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Pilares"   # pilar inserido selecionado
    assert janela.ribbon.nomes_das_abas()[-1] == "Modificar | Pilar"
    assert "Modificar | Colocar pilar" not in janela.ribbon.nomes_das_abas()


def test_esc_com_selecao_limpa_nao_deixa_aba_de_selecao(janela, qtbot):
    from PySide6.QtCore import Qt
    _no_modelador(janela)
    janela.registro.executar("modelagem.pilar")
    janela.barra_opcoes.aceitar()                 # P1 inserido e selecionado
    janela.arvore.clearSelection()                # seleção limpa com o comando ativo
    qtbot.keyClick(janela, Qt.Key.Key_Escape)
    assert janela.ribbon.contexto_atual is None
    assert not any(n.startswith("Modificar |") for n in janela.ribbon.nomes_das_abas())


def test_dica_do_modificar_cita_o_esc(janela):
    from PySide6.QtWidgets import QToolButton
    from estructo_ui.ribbon import COMANDO_MODIFICAR
    botoes = [b for _c, pagina in janela.ribbon._contextuais.values()
              for b in pagina.findChildren(QToolButton, COMANDO_MODIFICAR)]
    assert len(botoes) == 3 and all("(Esc)" in b.toolTip() for b in botoes)


def test_modos_de_desenho_em_construcao(janela, qtbot):
    _no_modelador(janela)
    janela.registro.executar("modelagem.viga")
    # P.10 (13/11/2026): o botão em construção fica bloqueado; o registro (atalho, linha de comando) ainda avisa.
    # P.16a e P.16b ligaram «Linha» e «Em cadeia»; a P.17c, «Vários em janela» (pilar); a P.17f, o Perfil do solo;
    # Geotecnia › Memorial segue em construção
    assert janela.ribbon.botoes["colocar.viga.linha"].isEnabled()
    assert janela.ribbon.botoes["colocar.viga.cadeia"].isEnabled()
    assert janela.ribbon.botoes["colocar.pilar.janela"].isEnabled()
    assert not janela.ribbon.botoes["geotecnia.memorial"].isEnabled()
    with qtbot.waitSignal(janela.registro.emConstrucao) as sinal:
        janela.registro.executar("geotecnia.memorial")
    assert sinal.args == ["geotecnia.memorial"]


def test_modificar_e_um_so_comando_nas_tres_abas(qapp, tmp_path):
    r = RegistroComandos(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    assert [c.id for c in r.todos()].count(COMANDO_MODIFICAR) == 1
    assert set(r.obter(COMANDO_MODIFICAR).contexto) == set(CONTEXTO_DO_COMANDO.values())
    assert r.atalho("ver.minimizar_ribbon") == "Ctrl+F1" and r.atalho("ver.area_maxima") == "F11"


def test_ribbon_minimizado_fica_so_com_as_abas_e_abre_no_comando(janela):
    _no_modelador(janela)
    janela.minimizar_ribbon(True)
    assert janela.ribbon.height() < ALTURA_RIBBON / 2
    assert janela.configuracoes.value("interface/ribbon_minimizado", type=bool)
    janela.registro.executar("modelagem.pilar")          # aba Colocar aparece com o painel aberto
    assert janela.ribbon.height() == ALTURA_RIBBON
    janela.barra_opcoes.cancelar()
    assert janela.ribbon.height() < ALTURA_RIBBON / 2
    janela.minimizar_ribbon(False)
    assert janela.ribbon.height() == ALTURA_RIBBON


def test_fechar_em_area_maxima_nao_perde_os_paineis(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    _no_modelador(j)
    j.area_maxima()
    j.pilha_desfazer.setClean()
    j.close()
    nova = JanelaPrincipal()          # mesmas configurações (QSettings do teste)
    qtbot.addWidget(nova)
    nova.show()
    assert nova.painel_projeto.isVisible() and not nova.ribbon.minimizado


def test_area_maxima_esconde_e_devolve(janela):
    _no_modelador(janela)
    visiveis = {d for d in janela.paineis() if d.isVisible()}
    assert visiveis
    janela.registro.executar("ver.area_maxima")
    assert not any(d.isVisible() for d in janela.paineis()) and janela.ribbon.minimizado
    janela.registro.executar("ver.area_maxima")
    assert {d for d in janela.paineis() if d.isVisible()} == visiveis and not janela.ribbon.minimizado


def test_proporcao_da_area_de_trabalho_em_1920x1080(janela, qapp):
    # Referência (prints do Revit e do TQS em 1920×1080): vista central com cerca de metade da tela.
    # Meta do Estructo no modelador: ≥ 55 % com o layout padrão e ≥ 80 % com F11.
    _no_modelador(janela)
    janela.resize(1920, 1080)
    qapp.processEvents()
    def fracao():
        g = janela.centralWidget().geometry()
        return g.width() * g.height() / (1920 * 1080)
    assert fracao() >= 0.55
    janela.area_maxima()
    qapp.processEvents()
    assert fracao() >= 0.80
    janela.area_maxima()
    janela.resize(1366, 768)          # notebook do escritório: de 32 % para ≥ 44 % (medido 45 %)
    qapp.processEvents()
    g = janela.centralWidget().geometry()
    assert g.width() * g.height() / (1366 * 768) >= 0.44
