"""D.2J: modelador aberto pelo pavimento e aba Modelo (pedidos do Eng. Rodrigo em 07/11/2026,
MOD-01, MOD-03 e MOD-04 de docs/interface/PEDIDOS-07-11-2026.md). Teste de tela, sem cálculo."""
import pytest

from estructo.auditoria import consistencia
from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
from estructo_ui.janela_principal import TIPOS_SELECIONAVEIS, JanelaPrincipal
from estructo_ui.navegador import EditorEmConstrucao
from estructo_ui.ribbon import etapa


def _projeto(completo: bool = True) -> Projeto:
    p = Projeto(obra=Obra("Obra A", autores=["A"]))
    adicionar_edificio(p, Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88 if completo else -1.0, "Tipo", repeticoes=8)]))   # altura negativa: erro
    return p


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_aba_modelo_vem_primeiro_com_os_grupos_do_tqs():
    aba = etapa(2).abas[0]
    assert aba.nome == "Modelo"
    # IU.7 (Eng. Rodrigo, 28/11/2026): o grupo Pavimentos saiu; a troca fica na linha de contexto e na barra superior
    assert [g.nome for g in aba.grupos] == ["Planta", "Aço", "Pré-moldado", "Modificar", "Elementos", "Visualização", "Consistência",
                                            "Eixos"]   # R.13: Configurações dentro de Visualização; MET.20c: Aço só no metálico; PRE.9b
    ids = {i.id for g in aba.grupos for i in g.itens}
    assert {"modelagem.referencia", "modelo.referencias_visiveis", "modelagem.copiar_planta",
            "modelo.transformacao_global", "editar.filtro", "modelagem.consistencia",
            "modelo.processar_pavimento", "modelo.visualizacao_3d", "modelo.regerar"} <= ids
    assert not ids & {"modelo.pavimento_atual", "modelo.pavimento_acima", "modelo.pavimento_abaixo"}


def test_duplo_clique_no_pavimento_abre_o_modelador_na_aba_modelo(janela):
    janela.definir_projeto(_projeto())
    janela.trocar_etapa(1)
    torre = janela.nos["Edifícios"].child(0)
    tipo = janela.pavimentos_do_edificio(torre)[0]           # Tipo (×8)
    janela.arvore.doubleClicked.emit(tipo.index())
    editor = janela.abas_centrais.currentWidget()
    assert isinstance(editor, EditorEmConstrucao) and editor.alvo.modelador
    assert janela.etapa_atual == 2
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Modelo"
    assert janela.barra_topo.pavimento.currentData() == tipo.data()[2]   # vira o pavimento de trabalho


def test_pavimento_acima_e_abaixo(janela):
    janela.definir_projeto(_projeto())
    combo = janela.barra_topo.pavimento
    combo.setCurrentIndex(1)                                  # Térreo (lista de cima para baixo)
    janela.registro.executar("modelo.pavimento_acima")
    assert combo.currentIndex() == 0
    janela.registro.executar("modelo.pavimento_acima")       # não há acima: fica
    assert combo.currentIndex() == 0
    janela.registro.executar("modelo.pavimento_abaixo")
    assert combo.currentIndex() == 1


def test_filtro_de_selecao_por_tipo(janela):
    assert janela.filtro_selecao == set(TIPOS_SELECIONAVEIS) and janela.rotulo_filtro.isHidden()
    janela.definir_filtro_selecao(("Vigas",))
    assert janela.filtro_selecao == {"Vigas"}
    assert janela.rotulo_filtro.text() == "Seleção: só vigas" and not janela.rotulo_filtro.isHidden()
    janela.acoes_filtro["Pilares"].setChecked(True)
    assert janela.filtro_selecao == {"Pilares", "Vigas"}
    janela.definir_filtro_selecao(TIPOS_SELECIONAVEIS)
    assert janela.rotulo_filtro.isHidden()


def test_ligar_desligar_referencias_e_capturas(janela):
    janela.registro.executar("modelo.referencias_visiveis")
    assert janela.referencias_visiveis is False
    janela.registro.executar("modelo.referencias_visiveis")
    assert janela.referencias_visiveis is True
    janela.registro.executar("modelo.referencias_visiveis")
    janela.definir_filtro_selecao(("Vigas",))
    janela.definir_projeto(_projeto())                        # projeto novo volta ao estado padrão
    assert janela.referencias_visiveis is True and janela.filtro_selecao == set(TIPOS_SELECIONAVEIS)
    acao = janela.menu_capturas.actions()[9]                  # Perpendicular (J.19: os modos do AutoCAD)
    acao.setChecked(True)
    assert janela.capturas["Perpendicular"].isChecked()


def test_consistencia_separa_impedimentos_de_observacoes():
    impedimentos, observacoes = consistencia(_projeto(completo=False))
    assert any("pe_direito" in p.caminho for p in impedimentos)
    impedimentos, observacoes = consistencia(_projeto())
    assert impedimentos == []
    assert observacoes and all(p.severidade != "erro" for p in observacoes)


def test_processar_so_roda_sem_erros(janela, monkeypatch):
    from estructo_ui.janelas.processamento import JanelaProcessamento
    monkeypatch.setattr(JanelaProcessamento, "exec", lambda self: 1)
    janela.definir_projeto(_projeto(completo=False))
    assert janela.processar() is False
    assert "bloqueado" in janela.lista_processamento.item(janela.lista_processamento.count() - 1).text()
    assert janela.janela_consistencia.isVisible()          # 13/12/2026: a janela flutuante da consistência
    janela.definir_projeto(_projeto())
    abertas = []
    monkeypatch.setattr(JanelaProcessamento, "exec", lambda self: abertas.append((self.escopo(), self.planta.currentData())) or 1)
    janela.registro.executar("modelo.processar_pavimento")        # abre no pavimento de trabalho
    assert abertas == [("pavimento", janela.pavimento_atual)]
    assert janela.processar() is True                         # global: nunca processado, o plano roda
    # 22/11/2026 (pedido do Eng. Rodrigo): o plano aceito roda na janela de andamento; o painel registra o plano
    linhas = [janela.lista_processamento.item(k).text() for k in range(janela.lista_processamento.count())]
    assert any(t.startswith("Plano global:") for t in linhas)
