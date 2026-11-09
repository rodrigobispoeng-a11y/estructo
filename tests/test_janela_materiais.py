"""C.4: janela de materiais com valores efetivos e origem de cada valor."""
import pytest

from estructo.modelo import Material, Obra, Projeto, validar
from estructo_ui.janelas.materiais import BIBLIOTECA_PADRAO, JanelaMateriais, valores_efetivos


def _projeto(*materiais):
    return Projeto(obra=Obra("X"), materiais=list(materiais))


def test_valores_efetivos_c30():
    v = {x.nome: x for x in valores_efetivos(BIBLIOTECA_PADRAO[1], "NBR 6118:2023 + Emenda 2026")}
    assert v["Ecs"].valor == pytest.approx(26838.40, abs=0.01)   # oráculo em test_materiais_6118
    assert v["γ"].valor == 25.0 and "8.2.2" in v["γ"].origem


def test_biblioteca_padrao_valida():
    projeto = _projeto(*BIBLIOTECA_PADRAO)
    assert not [p for p in validar(projeto) if p.caminho.startswith("materiais")]


def test_fck_fora_das_classes_e_erro():
    projeto = _projeto(Material("C15", "concreto", 15.0))
    assert any("C20 a C90" in p.mensagem for p in validar(projeto))


def test_janela_mostra_efetivos_e_origem(qtbot):
    j = JanelaMateriais(_projeto(*BIBLIOTECA_PADRAO[:2]))
    qtbot.addWidget(j)
    j.tabela.selectRow(1)
    linhas = {j.efetivos.item(r, 0).text(): (j.efetivos.item(r, 1).text(), j.efetivos.item(r, 3).text())
              for r in range(j.efetivos.rowCount())}
    assert linhas["Ecs"][0] == "26.838,4"
    assert linhas["Ecs"][1].startswith("NBR 6118:2023 8.2.8")   # D-01 resolvida: 8.2.8 igual na 2023


def test_modulo_digitado_vira_origem_usuario(qtbot):
    j = JanelaMateriais(_projeto(BIBLIOTECA_PADRAO[1]))
    qtbot.addWidget(j)
    m = j.tabela.modelo
    m.setData(m.index(0, 4), "28000")
    j.tabela.selectRow(0)
    ecs = next(j.efetivos.item(r, 3).text() for r in range(j.efetivos.rowCount()) if j.efetivos.item(r, 0).text() == "Ecs")
    assert "usuário" in ecs
    assert j.barra.botao_aplicar.isEnabled()


def test_resistencia_mudada_perde_origem_normativa(qtbot):
    projeto = _projeto(BIBLIOTECA_PADRAO[4])        # CA-50
    j = JanelaMateriais(projeto)
    qtbot.addWidget(j)
    m = j.tabela.modelo
    m.setData(m.index(0, 2), "550")
    assert j.materiais()[0].origens["resistencia"] == "usuário"
    assert j.materiais()[0].id == projeto.materiais[0].id


def test_biblioteca_so_inclui_o_que_falta(qtbot):
    j = JanelaMateriais(_projeto(BIBLIOTECA_PADRAO[1]))
    qtbot.addWidget(j)
    j.botao_padrao.click()
    nomes = [x.nome for x in j.materiais()]
    assert nomes.count("C30") == 1 and len(nomes) == 6
    j.botao_concreto.click()
    assert j.materiais()[-1].nome == "C30 (2)"


def test_pendencia_bloqueia_ok(qtbot):
    j = JanelaMateriais(_projeto(BIBLIOTECA_PADRAO[1]))
    qtbot.addWidget(j)
    m = j.tabela.modelo
    m.setData(m.index(0, 2), "95")
    assert "C20 a C90" in j.pendencias.text()
    assert not j.barra.botao_aplicar.isEnabled()


def test_janela_principal_aplica_materiais(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    projeto = _projeto()
    jp.definir_projeto(projeto)

    def exec_falso(self):
        self.incluir_biblioteca_padrao()
        return 1
    monkeypatch.setattr(JanelaMateriais, "exec", exec_falso)
    jp.registro.executar("projeto.materiais")
    assert len(projeto.materiais) == 6
    assert jp.nos["Materiais"].rowCount() == 6
    assert not jp.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    jp.pilha_configuracoes.undo()
    assert projeto.materiais == [] and jp.nos["Materiais"].rowCount() == 0


def test_material_novo_editado_vira_usuario(qtbot):
    # revisão C.4: material adicionado na janela e mudado à mão não guarda a origem normativa
    j = JanelaMateriais(_projeto())
    qtbot.addWidget(j)
    j.botao_concreto.click()
    j.botao_aco.click()
    m = j.tabela.modelo
    m.setData(m.index(0, 5), "24")
    m.setData(m.index(1, 2), "550")
    novos = j.materiais()
    assert novos[0].origens["peso_especifico"] == "usuário"
    assert novos[1].origens["resistencia"] == "usuário"
    assert novos[1].origens["peso_especifico"].startswith("NBR 6118")
