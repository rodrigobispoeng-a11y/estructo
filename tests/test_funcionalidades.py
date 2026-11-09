"""D.2B.6: funcionalidades por projeto (ACESSO-FERRAMENTAS 3.12 e regra 3.1.3)."""
import pytest
from PySide6.QtWidgets import QMessageBox

from estructo import funcionalidades as fn
from estructo.modelo import ERRO, AVISO, Edificio, Obra, Pavimento, Projeto, validar
from estructo.modelo.arquivo_provisorio import abrir, para_dicionario, de_dicionario, salvar
from estructo_ui.busca import buscar
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas.funcionalidades import JanelaFuncionalidades


def _projeto(**kw) -> Projeto:
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[Edificio("T", pavimentos=[Pavimento("P", 0.0, 3.0)])],
                   **kw)


# --- domínio --------------------------------------------------------------------------
def test_concreto_armado_sempre_ligado_e_padrao_do_projeto_novo():
    assert fn.OBRIGATORIAS == ("concreto_armado",)
    assert _projeto().funcionalidades == ["incendio"]
    assert fn.ligadas([]) == {"concreto_armado"}
    assert fn.ligadas(["protensao", "xyz"]) == {"concreto_armado", "protensao"}


def test_validacao():
    erros = [p.caminho for p in validar(_projeto(funcionalidades=["xyz", "concreto_armado", "sismo", "sismo"]))
             if p.severidade == ERRO]
    assert {"funcionalidades[0]", "funcionalidades[1]", "funcionalidades"} <= set(erros)


def test_trrf_so_e_cobrado_com_incendio_ligado():
    def avisos(p):
        return [x.caminho for x in validar(p) if x.severidade == AVISO]
    assert "incendio.trrf" in avisos(_projeto())
    assert "incendio.trrf" not in avisos(_projeto(funcionalidades=[]))


def test_arquivo_guarda_e_arquivo_antigo_recebe_o_padrao(tmp_path):
    p = _projeto(funcionalidades=["protensao"])
    assert abrir(salvar(p, tmp_path / "a.estructo.json")).funcionalidades == ["protensao"]
    dados = para_dicionario(_projeto())
    del dados["projeto"]["funcionalidades"]      # salvo antes da D.2B.6
    assert de_dicionario(dados).funcionalidades == ["incendio"]


# --- interface ------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_sem_projeto_tudo_a_vista(janela):
    janela.trocar_etapa(5)
    assert "Protensão" in janela.ribbon.nomes_das_abas()


def test_desligada_sai_do_ribbon_e_volta_ao_ligar(janela):
    janela.definir_projeto(_projeto(funcionalidades=[]))
    janela.trocar_etapa(5)
    assert "Protensão" not in janela.ribbon.nomes_das_abas()
    janela.trocar_etapa(2)
    assert "Instalações" not in janela.ribbon.nomes_das_abas()
    janela.ribbon.setCurrentIndex(2)   # Vigas: continua nela depois de ligar
    janela.trocar_etapa(1)
    assert janela.ribbon.botoes["projeto.incendio"].isHidden()
    janela.trocar_etapa(2)
    janela.ribbon.setCurrentIndex(2)
    janela.projeto.funcionalidades = ["instalacoes", "incendio"]
    janela.atualizar_estado_do_projeto()
    assert janela.ribbon.nomes_das_abas() == ["Modelo", "Pilares", "Vigas", "Lajes", "Fundações", "Instalações", "Desenho", "Ver"]
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Vigas"
    assert not janela.ribbon.botoes["projeto.incendio"].isHidden()


def test_busca_avisa_e_oferece_ativar(janela, monkeypatch):
    janela.definir_projeto(_projeto(funcionalidades=[]))
    cabos = next(r for r in buscar("cabos", janela.registro, janela.projeto) if r.alvo == ("protensao.cabos",))
    assert "Protensão desligada: escolha para ativar" in cabos.detalhe
    # recusar: nada muda
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.No))
    janela.executar_resultado(cabos)
    assert janela.projeto.funcionalidades == []
    assert "desligada neste projeto" in janela.statusBar().currentMessage()
    # aceitar: liga, executa (em construção) e pode desfazer
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    janela.executar_resultado(cabos)
    assert janela.projeto.funcionalidades == ["protensao"]
    assert janela.lista_comandos.item(janela.lista_comandos.count() - 1).text() == "Cabos: comando em construção"
    janela.trocar_etapa(5)
    assert "Protensão" in janela.ribbon.nomes_das_abas()
    assert not janela.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    janela.pilha_configuracoes.undo()
    assert janela.projeto.funcionalidades == []
    assert "Protensão" not in janela.ribbon.nomes_das_abas()


def test_janela_de_funcionalidades(qtbot, janela, monkeypatch):
    projeto = _projeto(funcionalidades=["incendio", "futura"])
    janela.definir_projeto(projeto)
    j = JanelaFuncionalidades(projeto)
    qtbot.addWidget(j)
    assert j.caixas["concreto_armado"].isChecked() and not j.caixas["concreto_armado"].isEnabled()
    assert not j.barra.botao_aplicar.isEnabled()
    j.caixas["incendio"].setChecked(False)
    j.caixas["sismo"].setChecked(True)
    assert j.funcionalidades() == ["sismo", "futura"]   # desconhecida do arquivo fica
    assert j.barra.botao_aplicar.isEnabled()

    def aceitar(self):
        self.caixas["protensao"].setChecked(True)
        return 1
    monkeypatch.setattr(JanelaFuncionalidades, "exec", aceitar)
    janela.registro.executar("projeto.funcionalidades")
    assert projeto.funcionalidades == ["incendio", "protensao", "futura"]
    assert not janela.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    janela.pilha_configuracoes.undo()
    assert projeto.funcionalidades == ["incendio", "futura"]


# --- revisão D.2B -----------------------------------------------------------------------
@pytest.mark.parametrize("valor", [None, [["x"]], "incendio", [1]])
def test_arquivo_com_tipo_errado_e_recusado(valor):
    from estructo.modelo.arquivo_provisorio import ArquivoInvalido
    dados = para_dicionario(_projeto())
    dados["projeto"]["funcionalidades"] = valor
    with pytest.raises(ArquivoInvalido, match="funcionalidades"):
        de_dicionario(dados)


def test_validar_nao_quebra_com_tipo_errado():
    for valor in (None, [["x"]], [1]):
        p = _projeto()
        p.funcionalidades = valor
        assert any(x.severidade == ERRO and x.caminho.startswith("funcionalidades") for x in validar(p))
        assert fn.ligadas(valor) == {"concreto_armado"}


def test_durabilidade_esconde_incendio_desligado(qtbot):
    from estructo_ui.janelas.durabilidade import JanelaDurabilidade
    p = _projeto(funcionalidades=[])
    p.incendio.trrf = 60
    j = JanelaDurabilidade(p)
    qtbot.addWidget(j)
    j.show()
    assert not j.grupo_incendio.isVisible()
    assert j.incendio().trrf == 60      # o que estava no projeto fica
    ligado = JanelaDurabilidade(_projeto())
    qtbot.addWidget(ligado)
    ligado.show()
    assert ligado.grupo_incendio.isVisible()
